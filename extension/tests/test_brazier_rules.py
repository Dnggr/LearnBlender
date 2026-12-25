"""Tests of the rules of the level 2 project, the fire brazier, and of the mesh rules with `modifiers`."""

import unittest
from math import cos, pi, radians, sin

import bmesh
import bpy
from mathutils import Matrix

import scenes
from blearn import rules

OK = (True, "")
# Radius and height of each ring, from the foot up, over the rim and down into the bowl.
RINGS = ((0.35, 0), (0.35, 0.08), (0.13, 0.08), (0.13, 0.68), (0.48, 0.93), (0.48, 1.08), (0.39, 1.08), (0.23, 0.83))
SOLID = RINGS[:6]
FALLS = "It would fall over, because it does not rest on a flat foot under its middle"
NO_STEM = "No part of it is narrow like a stem"
NOT_HOLLOW = "The top is not hollow, so it can't hold a fire"


def make_brazier(rings=RINGS, sides=8, name="Brazier", half=False, first=0.0, matrix=None):
    """A mesh turned from rings, with faces of four corners. `half` keeps x >= 0, open in the middle."""
    bm = bmesh.new()
    loops = []
    for radius, z in rings:
        angles = [2 * pi * n / sides + first for n in range(sides)]
        loops.append([bm.verts.new((radius * cos(a), radius * sin(a), z)) for a in angles])
    for low, high in zip(loops, loops[1:]):
        for n in range(sides):
            bm.faces.new((low[n], low[n - sides + 1], high[n - sides + 1], high[n]))
    for n in range(sides // 2 - 1):
        for loop, step in ((loops[0], -1), (loops[-1], 1)):
            bm.faces.new([loop[i] for i in (n, n + 1, sides - 2 - n, sides - 1 - n)][::step])
    if half:
        geometry = [*bm.verts, *bm.edges, *bm.faces]
        bmesh.ops.bisect_plane(bm, geom=geometry, plane_co=(0, 0, 0), plane_no=(-1, 0, 0), clear_outer=True, dist=1e-5)
    if matrix is not None:
        bm.transform(matrix)
    bm.normal_update()
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = scenes.add_object(name, mesh)
    bpy.context.view_layer.update()
    return obj


class BrazierRuleTests(unittest.TestCase):
    def setUp(self):
        scenes.reset()

    def new(self, *args, **options):
        scenes.reset()
        return make_brazier(*args, **options)

    def run_rule(self, rule, **options):
        bpy.context.view_layer.update()
        return rules.RULES[rule](bpy.context, "Brazier", **options)

    def shape(self):
        size = {"height": [0.8, 1.5], "width": [0.6, 1.2]}
        return [self.run_rule(rule) for rule in ("stands_on_ground", "slim_stem", "hollow_bowl", "one_piece")] + [
            self.run_rule("height_and_width", **size)
        ]

    def test_a_brazier_passes_however_many_sides_it_has_and_wherever_it_stands(self):
        for sides in (4, 6, 8, 12, 32):
            obj = self.new(sides=sides)
            self.assertEqual(self.shape(), [OK] * 5, sides)
            obj.location = (3, -2, 0)
            obj.rotation_euler.z = radians(20)
            self.assertEqual(self.shape(), [OK] * 5, sides)

    def test_the_rules_leave_the_mesh_alone_and_read_it_in_edit_mode(self):
        obj = self.new()
        bpy.context.view_layer.objects.active = obj
        before = [tuple(vert.co) for vert in obj.data.vertices]
        bpy.ops.object.mode_set(mode="EDIT")
        self.assertEqual(self.shape(), [OK] * 5)
        self.assertEqual(self.run_rule("face_budget", at_most=62), OK)
        bpy.ops.object.mode_set(mode="OBJECT")
        self.assertEqual([tuple(vert.co) for vert in obj.data.vertices], before)

    def test_every_rule_says_when_there_is_no_such_mesh(self):
        for rule, options in (
            ("stands_on_ground", {}), ("slim_stem", {}), ("hollow_bowl", {}), ("one_piece", {}),
            ("height_and_width", {"height": [0, 1], "width": [0, 1]}), ("face_budget", {"at_most": 9}),
            ("not_from_lesson", {"lesson": "3-01", "places": [[0, 0, 0]]}), ("no_holes", {"modifiers": True}),
        ):  # fmt: skip
            self.assertEqual(self.run_rule(rule, **options), (False, 'No object named "Brazier" in this scene'))

    def test_stands_on_ground(self):
        obj = self.new()
        for z, found in (
            (0.01, OK), (-0.01, OK),
            (0.2, (False, "The lowest point is 0.200 m above the grid")),
            (-0.04, (False, "The lowest point is 0.040 m below the grid")),
        ):  # fmt: skip
            obj.location.z = z
            self.assertEqual(self.run_rule("stands_on_ground"), found)
        # Leaning on one edge of its foot.
        obj.rotation_euler.y = radians(20)
        obj.location.z = 0.35 * sin(radians(20))
        self.assertEqual(self.run_rule("stands_on_ground"), (False, FALLS))
        # On a point.
        self.new(rings=((0.001, 0), *RINGS[2:]))
        self.assertEqual(self.run_rule("stands_on_ground"), (False, FALLS))

    def test_three_legs_are_a_foot(self):
        bm = bmesh.new()
        for turn in range(3):
            bmesh.ops.create_cube(
                bm, size=0.1, matrix=Matrix.Rotation(2 * pi * turn / 3, 4, "Z") @ Matrix.Translation((0.4, 0, 0.05))
            )
        mesh = bpy.data.meshes.new("Brazier")
        bm.to_mesh(mesh)
        bm.free()
        scenes.add_object("Brazier", mesh)
        self.assertEqual(self.run_rule("stands_on_ground"), OK)
        self.assertEqual(self.run_rule("one_piece"), (False, "It is made of 3 separate pieces that are not joined"))

    def test_height_and_width(self):
        obj = self.new()
        limits = {"height": [0.8, 1.5], "width": [0.6, 1.2]}
        for scale, found in (
            ((1, 1, 1.5 / 1.08), OK),
            ((1, 1, 2), (False, "It is 2.16 m high, needs 0.8 to 1.5 m")),
            ((0.5, 1, 1), (False, "It is 0.48 m wide, needs 0.6 to 1.2 m")),
            ((1, 2, 1), (False, "It is 1.92 m wide, needs 0.6 to 1.2 m")),
        ):
            obj.scale = scale
            self.assertEqual(self.run_rule("height_and_width", **limits), found)

    def test_slim_stem(self):
        for what, rings, found in (
            ("no stem", ((0.48, 0), (0.48, 1.08), (0.39, 1.08), (0.3, 0.8)), (False, NO_STEM)),
            ("a cone", ((0.1, 0), (0.48, 1.08), (0.39, 1.08), (0.23, 0.83)), None),
            ("a pole under the bowl", ((0.13, 0), *RINGS[3:]), (False, "The stem has no foot: nothing below it is clearly wider")),
            ("a stem that is too thick", ((0.35, 0), (0.35, 0.08), (0.32, 0.08), (0.32, 0.68), *RINGS[4:]), (False, NO_STEM)),
            ("only a groove", ((0.48, 0), (0.48, 0.5), (0.1, 0.52), (0.1, 0.53), (0.48, 0.55), *RINGS[5:]),
             (False, "The narrow part is too short to be a stem, needs 0.1 m")),
            ("a foot without a bowl", RINGS[:4], (False, NO_STEM)),
        ):  # fmt: skip
            self.new(rings=rings)
            result = self.run_rule("slim_stem")
            if found is None:
                self.assertFalse(result[0], what)
            else:
                self.assertEqual(result, found, what)

    def test_hollow_bowl(self):
        shallow = (False, "The hollow in the top is not deep enough or too narrow, needs 0.1 m of depth")
        for what, rings, found in (
            ("solid", SOLID, (False, NOT_HOLLOW)),
            ("a rim that is only marked", (*RINGS[:7], (0.3, 1.08)), (False, NOT_HOLLOW)),
            ("0.05 deep", (*RINGS[:7], (0.36, 1.03)), shallow),
            ("exactly 0.1 deep", (*RINGS[:7], (0.36, 0.98)), OK),
            ("a small hole", (*RINGS[:6], (0.08, 1.08), (0.08, 0.83)), (False, "The hollow in the top is too narrow for a fire")),
            ("walls as thin as a sheet", (*RINGS[:6], (0.478, 1.08), (0.4, 0.95)), OK),
            ("a pointed hollow", (*RINGS[:7], (0.01, 0.8)), OK),
        ):  # fmt: skip
            self.new(rings=rings)
            self.assertEqual(self.run_rule("hollow_bowl"), found, what)

    def test_a_bowl_on_its_side_upside_down_or_closed_with_a_lid_is_not_hollow(self):
        obj = self.new()
        obj.rotation_euler.x = pi / 2
        self.assertEqual(self.run_rule("hollow_bowl"), (False, NOT_HOLLOW))
        obj.rotation_euler.x = pi
        self.assertEqual(self.run_rule("hollow_bowl"), (False, NOT_HOLLOW))
        obj.rotation_euler.x = 0
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        rim = [vert for vert in bm.verts if abs(vert.co.z - 1.08) < 1e-4 and vert.co.length < 1.16]
        bm.faces.new(sorted(rim, key=lambda vert: vert.index))
        bm.to_mesh(obj.data)
        bm.free()
        self.assertEqual(self.run_rule("hollow_bowl"), (False, NOT_HOLLOW))

    def test_points_that_rise_from_the_rim_do_not_close_or_open_the_bowl(self):
        obj = self.new()
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        rim = [face for face in bm.faces if face.normal.z > 0.9 and abs(face.calc_center_median().z - 1.08) < 1e-4]
        self.assertEqual(len(rim), 8)
        for face in bmesh.ops.extrude_discrete_faces(bm, faces=rim[::2])["faces"]:
            for vert in face.verts:
                vert.co.z += 0.15
        bm.to_mesh(obj.data)
        bm.free()
        self.assertEqual(self.shape(), [OK] * 5)

    def test_face_budget_counts_what_the_modifiers_make(self):
        obj = self.new()
        self.assertEqual(self.run_rule("face_budget", at_most=62), OK)
        self.assertEqual(self.run_rule("face_budget", at_most=61), (False, "Has 62 faces, needs 61 or fewer"))
        subdivision = obj.modifiers.new("Subdivision", "SUBSURF")
        subdivision.levels = 2
        self.assertEqual(
            self.run_rule("face_budget", at_most=500), (False, "Has 992 faces with its modifiers, needs 500 or fewer")
        )
        subdivision.show_viewport = False
        self.assertEqual(self.run_rule("face_budget", at_most=500), OK)

    def test_not_from_lesson(self):
        places = [[round(v, 4) for v in vert.co] for vert in self.new().data.vertices]
        said = (False, "This is the model from the starter file of lesson 3-01")
        self.assertEqual(self.run_rule("not_from_lesson", lesson="3-01", places=places), said)
        obj = self.new(matrix=Matrix.Diagonal((1.1, 1.1, 0.9, 1)))
        obj.location.x = 2
        self.assertEqual(self.run_rule("not_from_lesson", lesson="3-01", places=places), said)
        self.new(rings=(*RINGS[:3], (0.15, 0.68), *RINGS[4:]))
        self.assertEqual(self.run_rule("not_from_lesson", lesson="3-01", places=places), OK)

    def clean(self, **options):
        names = ("no_ngons", "no_doubled_vertices", "no_intersecting_faces", "no_holes", "faces_outward", "no_loose_parts")
        return {rule for rule in names if not self.run_rule(rule, **options)[0]}

    def test_half_a_brazier_with_a_mirror_is_a_whole_one(self):
        obj = self.new(half=True)
        self.assertEqual(self.clean(modifiers=True), {"no_holes"})
        mirror = obj.modifiers.new("Mirror", "MIRROR")
        self.assertEqual(self.shape(), [OK] * 5)
        self.assertEqual(self.clean(modifiers=True), set())
        # Without `modifiers` the rules read the mesh itself, as they always did.
        self.assertEqual(self.clean(), {"no_holes"})
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.mode_set(mode="EDIT")
        self.assertEqual(self.shape(), [OK] * 5)
        self.assertEqual(self.clean(modifiers=True), set())
        bpy.ops.object.mode_set(mode="OBJECT")
        mirror.use_mirror_merge = False
        self.assertEqual(self.clean(modifiers=True), {"no_doubled_vertices"})

    def test_a_floor_pushed_out_through_the_wall_is_found(self):
        self.new(rings=(*RINGS[:7], (0.39, 0.7)))
        self.assertEqual(self.clean(modifiers=True), {"no_intersecting_faces"})
        self.new()
        self.assertEqual(self.clean(modifiers=True), set())


if __name__ == "__main__":
    unittest.main()
