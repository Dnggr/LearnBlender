"""Tests of the rules that read the UV map: uv_map, uv_seams, uv_area, uv_stretch, uv_no_overlap and uv_inside.

The UV maps are the ones Blender's own operators make, so the limits are tried on what a learner gets.
"""

import math
import time
import unittest

import bmesh
import bpy
from mathutils import Matrix, Vector

import scenes
from blearn import rules

NAME = "Barrel"
OK = (True, "")
RINGS = ((0.3, 0.0), (0.36, 0.3), (0.36, 0.7), (0.3, 1.0))
METHODS = ("ANGLE_BASED", "CONFORMAL", "MINIMUM_STRETCH")
RULES = {
    "uv_map": {},
    "uv_seams": {"at_most": 6},
    "uv_area": {},
    "uv_stretch": {},
    "uv_no_overlap": {},
    "uv_inside": {},
}
NO_SEAMS = 'No edge of "Barrel" is marked as a seam'
NOT_FOLLOWED = "The UV map does not follow the seams. The seams changed after Unwrap, or something else than Unwrap made the UV map"
OVERLAP = "Some faces lie on top of each other in the UV map"
OUTSIDE = "A part of the UV map lies outside the square"


def make_barrel(sides=12, rings=RINGS):
    bm = bmesh.new()
    levels = [
        [bm.verts.new((radius * math.cos(math.tau * side / sides), radius * math.sin(math.tau * side / sides), height)) for side in range(sides)]
        for radius, height in rings
    ]
    for low, high in zip(levels, levels[1:]):
        for side in range(sides):
            after = (side + 1) % sides
            bm.faces.new((low[side], low[after], high[after], high[side]))
    bm.faces.new(levels[0][::-1])
    bm.faces.new(levels[-1])
    mesh = bpy.data.meshes.new(NAME)
    bm.to_mesh(mesh)
    bm.free()
    obj = scenes.add_object(NAME, mesh)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    return obj


def is_rim(a, b):
    return abs(a.z - b.z) < 0.01 and (a.z < 0.01 or a.z > 0.99)


def is_upright(a, b, side=1):
    return abs(a.z - b.z) > 0.01 and abs(a.y) < 0.001 and abs(b.y) < 0.001 and a.x * side > 0 and b.x * side > 0


def good_seams(a, b):
    return is_rim(a, b) or is_upright(a, b)


def mark(obj, wanted):
    for edge in obj.data.edges:
        a, b = (obj.data.vertices[index].co for index in edge.vertices)
        edge.use_seam = bool(wanted(a, b))


def in_edit(obj, operator, faces=None, **options):
    """Run a UV operator on all faces, or on the ones with these numbers."""
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_mode(type="FACE")
    bm = bmesh.from_edit_mesh(obj.data)
    for face in bm.faces:
        face.select_set(faces is None or face.index in faces)
    bmesh.update_edit_mesh(obj.data)
    operator(**options)
    bpy.ops.object.mode_set(mode="OBJECT")


def unwrap(obj, faces=None, method="ANGLE_BASED"):
    in_edit(obj, bpy.ops.uv.unwrap, faces, method=method)


def move_uvs(obj, change, faces=None):
    layer = obj.data.uv_layers.active.data
    for face in obj.data.polygons:
        if faces is None or face.index in faces:
            for loop in face.loop_indices:
                layer[loop].uv = change(Vector(layer[loop].uv))


class UvRuleTests(unittest.TestCase):
    def setUp(self):
        scenes.reset()
        self.barrel = make_barrel()

    def failed(self):
        """The rules that fail, each with its message."""
        results = {rule: rules.RULES[rule](bpy.context, NAME, **options) for rule, options in RULES.items()}
        return {rule: detail for rule, (ok, detail) in results.items() if not ok}

    def unwrapped(self, seams=good_seams, method="ANGLE_BASED"):
        scenes.reset()
        self.barrel = make_barrel()
        mark(self.barrel, seams)
        unwrap(self.barrel, method=method)
        return self.barrel

    # What passes.

    def test_every_method_passes(self):
        for method in METHODS:
            self.unwrapped(method=method)
            self.assertEqual(self.failed(), {}, method)

    def test_other_clean_seams_pass(self):
        choices = {
            "two upright seams": lambda a, b: is_rim(a, b) or is_upright(a, b) or is_upright(a, b, -1),
            "both ends hang on the side": lambda a, b: is_upright(a, b) or (is_rim(a, b) and a.y + b.y <= 0.5),
            "every ring apart": lambda a, b: abs(a.z - b.z) < 0.01 or is_upright(a, b),
        }
        for what, seams in choices.items():
            for method in METHODS:
                self.unwrapped(seams, method)
                self.assertEqual(self.failed(), {}, f"{what}, {method}")

    def test_a_slit_that_stays_shut_passes(self):
        # Half of the seam between two flat faces: the UV map has nothing to open there.
        self.unwrapped(lambda a, b: good_seams(a, b) or (is_upright(a, b, -1) and max(a.z, b.z) < 0.5))
        self.assertEqual(self.failed(), {})

    def test_packed_again_and_turned_pass(self):
        self.unwrapped()
        in_edit(self.barrel, bpy.ops.uv.pack_islands, margin=0.02)
        self.assertEqual(self.failed(), {})
        turned = Matrix.Rotation(0.6, 2) @ Matrix.Scale(0.6, 2)
        middle = Vector((0.5, 0.5))
        move_uvs(self.barrel, lambda uv: turned @ (uv - middle) + middle)
        self.assertEqual(self.failed(), {})

    def test_mirrored_pieces_pass(self):
        self.unwrapped()
        move_uvs(self.barrel, lambda uv: Vector((1 - uv.x, uv.y)))
        self.assertEqual(self.failed(), {})

    def test_only_the_active_uv_map_counts(self):
        self.unwrapped()
        layers = self.barrel.data.uv_layers
        good = layers.active.name
        layers.new(name="Second", do_init=False)
        self.assertEqual(self.failed(), {})
        move_uvs_to = layers["Second"]
        layers.active = move_uvs_to
        move_uvs(self.barrel, lambda uv: Vector((0, 0)))
        self.assertIn("uv_area", self.failed())
        self.barrel.data.uv_layers.active = self.barrel.data.uv_layers[good]
        self.assertEqual(self.failed(), {})

    def test_moved_turned_and_evenly_scaled_objects_pass(self):
        self.unwrapped()
        self.barrel.matrix_world = Matrix.Translation((3, 1, 2)) @ Matrix.Rotation(1, 4, "X") @ Matrix.Scale(2.5, 4)
        bpy.context.view_layer.update()
        self.assertEqual(self.failed(), {})

    def test_edit_mode_gives_the_same_answers(self):
        self.unwrapped()
        bpy.ops.object.mode_set(mode="EDIT")
        self.assertEqual(self.failed(), {})
        bpy.ops.object.mode_set(mode="OBJECT")
        self.unwrapped(is_rim)
        before = self.failed()
        bpy.ops.object.mode_set(mode="EDIT")
        self.assertEqual(self.failed(), before)
        bpy.ops.object.mode_set(mode="OBJECT")

    # What fails.

    def test_no_uv_map(self):
        message = '"Barrel" has no UV map yet'
        self.assertEqual(self.failed(), dict.fromkeys(RULES, message))
        mark(self.barrel, good_seams)
        self.assertEqual(self.failed(), dict.fromkeys(RULES, message))

    def test_unwrapped_without_seams(self):
        for method in METHODS:
            self.unwrapped(lambda a, b: False, method)
            self.assertEqual(self.failed(), {"uv_seams": NO_SEAMS}, method)

    def test_seams_marked_after_unwrap(self):
        self.unwrapped(lambda a, b: False)
        mark(self.barrel, good_seams)
        self.assertEqual(self.failed(), {"uv_seams": NOT_FOLLOWED})

    def test_one_more_piece_marked_and_not_unwrapped_again(self):
        self.unwrapped(lambda a, b: is_upright(a, b) or (is_rim(a, b) and (a.z > 0.5 or a.y + b.y <= 0.5)))
        self.assertEqual(self.failed(), {})
        mark(self.barrel, good_seams)
        self.assertEqual(self.failed(), {"uv_seams": NOT_FOLLOWED})

    def test_other_ways_to_make_a_uv_map(self):
        for operator in ("smart_project", "cube_project", "lightmap_pack"):
            scenes.reset()
            self.barrel = make_barrel()
            in_edit(self.barrel, getattr(bpy.ops.uv, operator))
            self.assertEqual(self.failed()["uv_seams"], NO_SEAMS, operator)
            mark(self.barrel, good_seams)
            self.assertEqual(self.failed()["uv_seams"], NOT_FOLLOWED, operator)

    def test_seams_that_do_not_open_the_side(self):
        for what, seams in {
            "no upright seam": is_rim,
            "only the bottom cut off": lambda a, b: is_rim(a, b) and a.z < 0.5,
            "only the upright seam": is_upright,
            "an upright seam that stops short": lambda a, b: is_rim(a, b) or (is_upright(a, b) and max(a.z, b.z) < 0.71),
        }.items():
            for method in METHODS:
                self.unwrapped(seams, method)
                failed = self.failed()
                self.assertIn("uv_stretch", failed, f"{what}, {method}")
                self.assertRegex(failed["uv_stretch"], r"^A picture would be stretched on \d+ of 38 faces$")
                self.assertNotIn("uv_seams", failed)

    def test_too_many_pieces(self):
        self.unwrapped(lambda a, b: True)
        self.assertEqual(self.failed(), {"uv_seams": "The seams cut the model into 38 pieces, needs 6 or fewer"})

    def test_a_seam_across_a_flat_end(self):
        # Eight sides, and ends of three faces with a line from corner 1 to 6 and one from 2 to 5. An upright seam
        # at corner 1 runs on across both ends and comes back at corner 6.
        for corners, whole in {(0,): True, (0, 4): True, (1, 6): False, (1, 6, 3): False}.items():
            scenes.reset()
            self.barrel = make_barrel(sides=8)
            bm = bmesh.new()
            bm.from_mesh(self.barrel.data)
            bm.verts.ensure_lookup_table()
            for level in (0, len(RINGS) - 1):
                end = next(face for face in bm.faces if len(face.verts) == 8 and bm.verts[level * 8] in face.verts)
                low, _loop = bmesh.utils.face_split(end, bm.verts[level * 8 + 1], bm.verts[level * 8 + 6])
                rest = next(face for face in {end, low} if bm.verts[level * 8 + 3] in face.verts)
                bmesh.utils.face_split(rest, bm.verts[level * 8 + 2], bm.verts[level * 8 + 5])
            for edge in bm.edges:
                (one, level), (other, up) = ((vert.index % 8, vert.index // 8) for vert in edge.verts)
                if level != up:
                    edge.seam = one in corners
                else:
                    edge.seam = level in (0, len(RINGS) - 1) and (abs(one - other) in (1, 7) or {one, other} <= set(corners))
            bm.to_mesh(self.barrel.data)
            bm.free()
            self.assertEqual(len(self.barrel.data.polygons), 30)
            unwrap(self.barrel)
            self.assertEqual(rules.uv_seams(bpy.context, NAME, at_most=20), OK, corners)
            cut = (False, 'A seam runs across a flat end of "Barrel" and cuts it into pieces')
            self.assertEqual(rules.uv_seams(bpy.context, NAME, at_most=20, whole_ends=True), OK if whole else cut, corners)

    def test_a_rim_cut_twice_is_no_end(self):
        # A flat ring with a hole, in two halves, and a side whose flat parts are cut in two: both may be.
        scenes.reset()
        self.barrel = make_barrel(rings=(*RINGS[:2], (0.36, 0.5), *RINGS[2:], (0.2, 1.0), (0.2, 0.8)))
        mark(self.barrel, lambda a, b: abs(a.z - b.z) < 0.01 and abs(a.xy.length - b.xy.length) < 0.01 or abs(a.y) + abs(b.y) < 0.001)
        unwrap(self.barrel)
        self.assertEqual(rules.uv_seams(bpy.context, NAME, at_most=20, whole_ends=True), OK)

    def test_only_some_faces_unwrapped(self):
        self.barrel = make_barrel_with_seams()
        unwrap(self.barrel, faces=range(20))
        failed = self.failed()
        self.assertEqual(failed["uv_area"], "18 of 38 faces have no room in the UV map")
        self.assertNotIn("uv_stretch", failed)
        self.assertNotIn("uv_no_overlap", failed)

    def test_two_halves_unwrapped_one_after_the_other(self):
        self.barrel = make_barrel_with_seams()
        unwrap(self.barrel, faces=range(36))
        unwrap(self.barrel, faces=(36, 37))
        self.assertEqual(self.failed(), {"uv_no_overlap": OVERLAP})

    def test_pieces_moved_onto_each_other(self):
        self.unwrapped()
        move_uvs(self.barrel, lambda uv: uv * 0.5)
        self.assertEqual(self.failed(), {})
        layer = self.barrel.data.uv_layers.active.data
        cap = [Vector(layer[loop].uv) for loop in self.barrel.data.polygons[36].loop_indices]
        side = [Vector(layer[loop].uv) for loop in self.barrel.data.polygons[14].loop_indices]
        away = sum(side, Vector((0, 0))) / 4 - sum(cap, Vector((0, 0))) / 12
        move_uvs(self.barrel, lambda uv: uv + away, faces=(36,))
        self.assertIn("uv_no_overlap", self.failed())

    def test_all_faces_in_one_place(self):
        scenes.reset()
        bpy.ops.mesh.primitive_grid_add(x_subdivisions=60, y_subdivisions=60)
        grid = bpy.context.object
        grid.name = NAME
        for face in grid.data.polygons:
            for loop, uv in zip(face.loop_indices, ((0, 0), (1, 0), (1, 1), (0, 1))):
                grid.data.uv_layers.active.data[loop].uv = uv
        start = time.perf_counter()
        self.assertEqual(rules.uv_no_overlap(bpy.context, NAME), (False, OVERLAP))
        self.assertLess(time.perf_counter() - start, 5)

    def test_shrunk_to_a_dot(self):
        self.unwrapped()
        move_uvs(self.barrel, lambda uv: uv * 0.05)
        self.assertEqual(self.failed(), {"uv_area": "The pieces cover less than 1% of the square, so a picture on the model would be a blur"})
        move_uvs(self.barrel, lambda uv: Vector((0.5, 0.5)))
        self.assertEqual(self.failed()["uv_area"], "All faces lie on one point or one line in the UV map")

    def test_flattened_to_a_line(self):
        self.unwrapped()
        move_uvs(self.barrel, lambda uv: Vector((uv.x, 0.5)))
        self.assertEqual(self.failed()["uv_area"], "All faces lie on one point or one line in the UV map")

    def test_outside_the_square(self):
        self.unwrapped()
        move_uvs(self.barrel, lambda uv: uv + Vector((0.3, 0)))
        self.assertEqual(self.failed(), {"uv_inside": OUTSIDE})
        self.unwrapped()
        move_uvs(self.barrel, lambda uv: uv + Vector((1, 0)))
        self.assertEqual(self.failed(), {"uv_inside": OUTSIDE})

    def test_stretched_by_hand(self):
        self.unwrapped()
        move_uvs(self.barrel, lambda uv: Vector((uv.x, uv.y * 0.3)))
        self.assertEqual(self.failed(), {"uv_stretch": "A picture would be stretched on 38 of 38 faces"})

    def test_scale_that_was_not_applied(self):
        # Unwrap works on the mesh as it is without the scale of the object.
        self.barrel.scale = (1, 1, 3)
        bpy.context.view_layer.update()
        mark(self.barrel, good_seams)
        unwrap(self.barrel)
        self.assertEqual(self.failed(), {
            "uv_stretch": "The object was scaled in one direction and its scale is not applied, so a picture would be stretched with it",
        })
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        self.assertIn("uv_stretch", self.failed())
        unwrap(self.barrel)
        self.assertEqual(self.failed(), {})

    def test_a_primitive_has_a_uv_map_but_no_seams(self):
        for add in (bpy.ops.mesh.primitive_cylinder_add, bpy.ops.mesh.primitive_cube_add):
            scenes.reset()
            add()
            bpy.context.object.name = NAME
            self.assertEqual(self.failed(), {"uv_seams": NO_SEAMS})

    def test_a_large_mesh_is_fast(self):
        scenes.reset()
        rings = [(0.3 + 0.06 * math.sin(math.pi * step / 60), step / 60) for step in range(61)]
        self.barrel = make_barrel(96, rings)
        mark(self.barrel, good_seams)
        unwrap(self.barrel)
        start = time.perf_counter()
        self.assertEqual(self.failed(), {})
        self.assertLess(time.perf_counter() - start, 30)  # 3 s on a PC with nothing else to do


def make_barrel_with_seams():
    scenes.reset()
    barrel = make_barrel()
    mark(barrel, good_seams)
    return barrel
