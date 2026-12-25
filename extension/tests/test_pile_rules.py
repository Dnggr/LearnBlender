"""Tests of the rules that compare whole objects: box_size, stands_on, stands_beside and turned_from."""

import time
import unittest
from math import cos, radians, sin

import bmesh
import bpy
from mathutils import Matrix

import scenes
from blearn import checker, rules

OK = (True, "")
STEEP = '"{}" is tilted, so it does not stand flat'


def make_crate(name, size=1.0, location=(0, 0, 0), turn=0.0, tilt=0.0, applied=False):
    """A cube with its origin in the middle of its underside. `size` is its scale, or with `applied` its mesh."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation((0, 0, 0.5)))
    if applied:
        bm.transform(Matrix.Scale(size, 4))
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = scenes.add_object(name, mesh)
    obj.location = location
    obj.rotation_euler = (radians(tilt), 0, radians(turn))
    if not applied:
        obj.scale = (size,) * 3
    bpy.context.view_layer.update()
    return obj


class PileRuleTests(unittest.TestCase):
    """A low base of 1.5 m, a crate of 1 m on it that is turned, and a small one beside it."""

    def setUp(self):
        self.new_pile()

    def new_pile(self):
        scenes.reset()
        self.base = make_crate("Base", 1.5)
        self.top = make_crate("Top", 1, (0, 0, 1.5), turn=45)
        self.small = make_crate("Small", 0.5, (1, 0, 0))

    def move(self, obj, location):
        obj.location = location
        bpy.context.view_layer.update()

    def turn(self, obj, x=0, y=0, z=0):
        obj.rotation_euler = (radians(x), radians(y), radians(z))
        bpy.context.view_layer.update()

    def size(self, name, *size):
        return rules.box_size(bpy.context, name, size=list(size))

    def on(self):
        return rules.stands_on(bpy.context, "Top", "Base")

    def beside(self):
        return rules.stands_beside(bpy.context, "Small", "Base")

    def turned(self, degrees=45, **options):
        return rules.turned_from(bpy.context, "Top", "Base", degrees=degrees, **options)

    def all_results(self):
        return [
            self.size("Base", 1.5, 1.5, 1.5),
            self.size("Top", 1, 1, 1),
            self.size("Small", 0.5, 0.5, 0.5),
            self.on(),
            self.beside(),
            self.turned(),
        ]

    def test_pile_ok(self):
        self.assertEqual(self.all_results(), [OK] * 6)

    def test_pile_moved_turned_and_mirrored_ok(self):
        pile = [self.base, self.top, self.small]
        start = [obj.matrix_world.copy() for obj in pile]
        for turn in (0, 17, 30, 45, 90, 133, 200):
            for mirror in (1, -1):
                with self.subTest(turn=turn, mirror=mirror):
                    whole = (
                        Matrix.Translation((3, -7, 2))
                        @ Matrix.Rotation(radians(turn), 4, "Z")
                        @ Matrix.Diagonal((mirror, 1, 1, 1))
                    )
                    for obj, matrix in zip(pile, start):
                        obj.matrix_world = whole @ matrix
                    bpy.context.view_layer.update()
                    self.assertEqual(self.all_results(), [OK] * 6)

    def test_applied_transforms_change_nothing(self):
        for obj in (self.base, self.top, self.small):
            obj.data.transform(obj.matrix_world)
            obj.matrix_world = Matrix.Identity(4)
        bpy.context.view_layer.update()
        self.assertEqual(self.all_results(), [OK] * 6)

    def test_edit_mode_reads_live_mesh_and_changes_nothing(self):
        obj = self.small
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.mode_set(mode="EDIT")
        self.assertEqual(self.all_results(), [OK] * 6)
        bm = bmesh.from_edit_mesh(obj.data)
        for vert in bm.verts:
            vert.co.z *= 2
        before = [tuple(vert.co) for vert in bm.verts]
        found = self.size("Small", 0.5, 0.5, 0.5)
        self.assertEqual(
            found, (False, '"Small" is 0.50 by 0.50 m and 1.00 m high, needs 0.50 by 0.50 m and 0.50 m high')
        )
        self.assertEqual([tuple(vert.co) for vert in bmesh.from_edit_mesh(obj.data).verts], before)
        self.assertEqual(obj.mode, "EDIT")
        self.assertEqual(len(bpy.data.meshes), 3)

    def test_box_size(self):
        self.base.scale = (2, 1, 0.5)
        self.turn(self.base, z=33)
        self.assertEqual(self.size("Base", 1, 2, 0.5), OK)
        self.assertEqual(self.size("Base", 2, 1, 0.5), OK)
        self.assertFalse(self.size("Base", 2, 0.5, 1)[0])

    def test_box_size_tolerance(self):
        for size, expected in ((1.519, True), (1.481, True), (1.53, False), (1.47, False)):
            with self.subTest(size):
                self.base.scale = (size,) * 3
                bpy.context.view_layer.update()
                self.assertEqual(self.size("Base", 1.5, 1.5, 1.5)[0], expected)

    def test_box_size_of_a_turned_crate_with_its_rotation_applied(self):
        # The Item tab calls this one 1.41 m wide. It is not.
        self.top.data.transform(Matrix.Rotation(radians(45), 4, "Z"))
        self.turn(self.top)
        self.assertEqual(self.size("Top", 1, 1, 1), OK)
        self.assertEqual(self.turned(), OK)

    def test_box_size_tilted(self):
        self.turn(self.base, x=30)
        self.assertEqual(self.size("Base", 1.5, 1.5, 1.5), OK)
        self.assertEqual(self.size("Base", 1, 1, 1), (False, '"Base" is tilted, so its size can\'t be measured'))

    def test_box_size_ignores_loose_vertices(self):
        self.base.data.vertices.add(1)
        self.base.data.vertices[-1].co = (0, 0, 9)
        self.assertEqual(self.size("Base", 1.5, 1.5, 1.5), OK)

    def test_stands_on_wrong_places(self):
        start = '"Top" does not stand on the middle of "Base": '
        for location, detail in (
            ((0, 0, 0), 'its underside is 1.50 m below the top of "Base"'),
            ((0, 0, 1.6), 'its underside is 0.10 m above the top of "Base"'),
            ((0.3, 0, 1.5), 'its middle is 0.30 m to the side of the middle of "Base"'),
            (
                (0, 2, 1),
                'its underside is 0.50 m below the top of "Base" and '
                'its middle is 2.00 m to the side of the middle of "Base"',
            ),
        ):
            with self.subTest(location):
                self.move(self.top, location)
                self.assertEqual(self.on(), (False, start + detail))
        self.move(self.top, (0.03, 0.03, 1.505))
        self.assertEqual(self.on(), OK)

    def test_stands_beside_any_side(self):
        for location in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (1, 0.6, 0), (1.015, -0.75, 0)):
            with self.subTest(location):
                self.move(self.small, location)
                self.assertEqual(self.beside(), OK)

    def test_stands_beside_wrong_places(self):
        past = '"Small" stands past a corner of "Base" and not in front of one of its sides'
        for location, detail in (
            ((1.75, 0, 0), 'There is a gap of 0.75 m between "Small" and "Base"'),
            ((0, -1.1, 0), 'There is a gap of 0.10 m between "Small" and "Base"'),
            ((0.9, 0, 0), '"Small" goes 0.10 m into "Base"'),
            ((1, 1, 0), past),
            ((1, 0.85, 0), past),
            ((3, 3, 0), past),
            ((1, 0, 0.2), 'The underside of "Small" is 0.20 m higher than that of "Base"'),
            ((1, 0, -0.2), 'The underside of "Small" is 0.20 m lower than that of "Base"'),
        ):
            with self.subTest(location):
                self.move(self.small, location)
                self.assertEqual(self.beside(), (False, detail))

    def test_stands_beside_needs_a_side_against_the_side(self):
        # A turned crate touches with one corner. Its middle is then further away than 1 m.
        for turn, shown in ((45, 45), (20, 20), (-20, 20), (5, 5), (110, 20)):
            with self.subTest(turn):
                reach = 0.25 * (abs(sin(radians(turn))) + abs(cos(radians(turn))))
                self.move(self.small, (0.75 + reach, 0, 0))
                self.turn(self.small, z=turn)
                self.assertEqual(
                    self.beside(),
                    (
                        False,
                        f'The sides of "Small" are turned {shown} degrees from those of "Base", '
                        "so it can't stand flat against one of them",
                    ),
                )

    def test_stands_beside_allows_a_small_turn_and_quarter_turns(self):
        for turn in (0, 1.9, -1.9, 90, 180, 270, 91.5):
            with self.subTest(turn):
                self.turn(self.small, z=turn)
                self.assertEqual(self.beside(), OK)
        self.turn(self.small, z=2.5)
        self.assertFalse(self.beside()[0])
        self.assertEqual(rules.stands_beside(bpy.context, "Small", "Base", max_turn=3), OK)

    def test_stands_beside_follows_a_base_that_is_turned(self):
        # Both turned the same way, and the small one moved along the base's own side.
        for obj in (self.base, self.small):
            self.turn(obj, z=30)
        self.move(self.small, (cos(radians(30)), sin(radians(30)), 0))
        self.assertEqual(self.beside(), OK)
        self.turn(self.small, z=0)
        self.assertIn("turned 30 degrees", self.beside()[1])

    def test_stands_beside_names_the_level_before_the_turn(self):
        self.turn(self.small, z=45)
        self.move(self.small, (1.2, 0, 0.5))
        self.assertEqual(self.beside(), (False, 'The underside of "Small" is 0.50 m higher than that of "Base"'))

    def test_turned_looks_at_the_sides_only(self):
        for turn in (45, -45, 135, 225, 315, 765, 43.5, 46.5):
            with self.subTest(turn):
                self.turn(self.top, z=turn)
                self.assertEqual(self.turned(), OK)
        for turn in (30, -30, 60, 120, 300):
            with self.subTest(turn):
                self.turn(self.top, z=turn)
                self.assertEqual(self.turned(30), OK)
                self.assertEqual(
                    self.turned(), (False, 'The sides of "Top" are turned 30 degrees from those of "Base", needs 45')
                )

    def test_turned_not_at_all(self):
        detail = 'The sides of "Top" run the same way as those of "Base", needs a turn of 45 degrees'
        for turn in (0, 90, 180, 270, 360, -90):
            with self.subTest(turn):
                self.turn(self.top, z=turn)
                self.assertEqual(self.turned(), (False, detail))
        self.assertEqual(self.turned(90), OK)

    def test_tilted_objects_are_named(self):
        self.turn(self.top, y=45)
        self.assertEqual(self.on(), (False, STEEP.format("Top")))
        self.assertEqual(self.turned(), (False, STEEP.format("Top")))
        self.new_pile()
        self.turn(self.base, x=30, y=20)
        for found in (self.on(), self.turned(), self.beside()):
            self.assertEqual(found, (False, STEEP.format("Base")))

    def test_lying_on_another_side_is_not_tilted(self):
        self.turn(self.base, x=90)
        self.assertEqual(self.size("Base", 1.5, 1.5, 1.5), OK)
        self.assertNotIn("tilted", self.on()[1])

    def test_missing_and_not_a_mesh(self):
        bpy.data.objects.remove(self.base)
        for found in (self.on(), self.turned(), self.beside(), self.size("Base", 1, 1, 1)):
            self.assertEqual(found, (False, 'No object named "Base" in this scene'))
        scenes.add_object("Base")
        for found in (self.on(), self.turned(), self.beside(), self.size("Base", 1, 1, 1)):
            self.assertEqual(found, (False, '"Base" is not a mesh (type: EMPTY)'))

    def test_a_missing_object_to_compare_with_gives_no_hint(self):
        check = {"rule": "stands_on", "label": "On", "name": "Top", "other": "Base", "hint": "Lift it."}
        self.move(self.top, (0, 0, 0))
        self.assertEqual(checker.run_checks(bpy.context, {"checks": [check]})[0]["hint"], "Lift it.")
        bpy.data.objects.remove(self.base)
        self.assertEqual(checker.run_checks(bpy.context, {"checks": [check]})[0]["hint"], "")

    def test_fine_mesh_is_fast(self):
        bm = bmesh.new()
        bm.from_mesh(self.base.data)
        bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=99, use_grid_fill=True)
        bm.to_mesh(self.base.data)
        self.assertGreater(len(bm.faces), 50_000)
        bm.free()
        start = time.perf_counter()
        self.assertEqual(self.all_results(), [OK] * 6)
        self.assertLess(time.perf_counter() - start, 5)
