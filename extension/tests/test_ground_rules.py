"""Tests of the rules about the ground of an arena, in Object Mode and in Edit Mode."""

import math
import unittest

import bmesh
import bpy

import scenes
from blearn import checker

SIZE = {"rule": "ground_size", "size": [20, 20]}
SHEET = {"rule": "one_sheet"}
FLAT = {"rule": "flat_middle", "radius": 4, "tolerance": 0.1}
HILLS = {"rule": "hills_round", "low": 2}
WAY = {"rule": "way_in", "width": 3}
SOFT = {"rule": "soft_slopes"}
ALL = (SIZE, SHEET, FLAT, HILLS, WAY, SOFT)


def bowl(x, y, up=3, reach=5, gate=3.0):
    """Hills at the edge, with an opening at the front that is `gate` wide on each side of the middle."""
    far = min(10 - abs(x), 10 - y, math.hypot(max(0, gate + reach - abs(x)), 10 + y))
    part = max(0, 1 - far / reach)
    return up * part * part * (3 - 2 * part)


def ground(height=bowl, size=20, squares=20, change=None):
    mesh = bpy.data.meshes.new("Arena")
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=squares, y_segments=squares, size=size / 2)
    for vert in bm.verts:
        vert.co.z = height(vert.co.x, vert.co.y)
    if change:
        change(bm)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new("Arena", mesh)
    bpy.context.scene.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.context.view_layer.update()
    return obj


class GroundRuleTests(unittest.TestCase):
    def setUp(self):
        scenes.reset()

    def ask(self, check):
        """The answer and its place, which must be the same in both modes."""
        check = {**check, "name": "Arena"}
        answer = checker.check_now(bpy.context, check)
        bpy.ops.object.mode_set(mode="EDIT")
        self.assertEqual(checker.check_now(bpy.context, check), answer)
        bpy.ops.object.mode_set(mode="OBJECT")
        return answer

    def right(self, *checks):
        for check in checks:
            passed, words, _place = self.ask(check)
            self.assertTrue(passed, (check["rule"], words))

    def wrong(self, words, check, kind=None):
        passed, said, place = self.ask(check)
        self.assertFalse(passed, check["rule"])
        self.assertIn(words, said)
        self.assertIsNotNone(place)
        if kind:
            self.assertEqual(place.kind, kind)
        return place

    def test_a_good_ground(self):
        ground()
        self.right(*ALL)

    def test_other_good_grounds(self):
        for options in ({"squares": 31}, {"squares": 10}, {"height": lambda x, y: bowl(x, y, up=4)}, {"height": lambda x, y: bowl(-y, x)}, {"height": lambda x, y: bowl(x, y) + 7}):
            scenes.reset()
            ground(**options)
            self.right(*ALL)

    def test_where_it_stands_does_not_matter(self):
        obj = ground()
        obj.location, obj.rotation_euler.z = (30, -8, 2), math.pi / 2
        bpy.context.view_layer.update()
        self.right(*ALL)

    def test_a_ring_that_falls_again_at_the_edge(self):
        ground(lambda x, y: bowl(x, y) if max(abs(x), abs(y)) < 9.5 else 0.6 * bowl(x, y))
        self.right(FLAT, HILLS)

    def test_triangles_and_a_modifier(self):
        obj = ground(change=lambda bm: bmesh.ops.triangulate(bm, faces=bm.faces[:]))
        self.right(*ALL)
        obj.modifiers.new("Soft", "SUBSURF")
        bpy.context.view_layer.update()
        self.right(SHEET, FLAT, HILLS, WAY, SOFT)

    def test_size(self):
        ground(size=16, height=lambda x, y: 0)
        self.wrong("16.0 x 16.0 m, needs 20 x 20 m", SIZE)
        bpy.context.object.scale = (1.25, 1.25, 1)
        bpy.context.view_layer.update()
        self.right(SIZE)

    def test_one_sheet(self):
        def flip(count):
            return lambda bm: [face.normal_flip() for face in bm.faces[:count]]

        for change, words, kind in (
            (flip(400), "All faces show the back", "FACE"),
            (flip(3), "3 faces show the back", "FACE"),
            (lambda bm: bmesh.ops.delete(bm, geom=[bm.faces[150]] if not bm.faces.ensure_lookup_table() else [], context="FACES"), "a hole", "VERT"),
        ):
            with self.subTest(words=words):
                scenes.reset()
                ground(change=change)
                self.wrong(words, SHEET, kind)

    def test_a_block_is_not_a_sheet(self):
        scenes.make_box(size=(20, 20, 1), name="Arena")
        bpy.context.view_layer.objects.active = bpy.data.objects["Arena"]
        self.wrong("face", SHEET)

    def test_flat_middle(self):
        ground(lambda x, y: 0.3 if (round(x), round(y)) == (2, 1) else bowl(x, y))
        place = self.wrong("goes up and down by 30 cm", FLAT, "VERT")
        self.assertEqual(len(place.parts), 1)
        scenes.reset()
        ground(lambda x, y: 0.08 if (round(x), round(y)) == (2, 1) else 0)
        self.right(FLAT)

    def test_hills(self):
        for height, words in (
            (lambda x, y: 0, "highest place is 0.0 m"),
            (lambda x, y: bowl(x, y, up=1.5), "highest place is 1.5 m"),
            (lambda x, y: 3 if x < -9 else 0, "Only 1 side has"),
            (lambda x, y: 3 if abs(x) > 9 else 0, "Only 2 sides have"),
            (lambda x, y: 3 if math.hypot(x + 10, y - 10) < 4 else 0, "No side has"),
        ):
            with self.subTest(words=words):
                scenes.reset()
                ground(height)
                self.wrong(words, HILLS)

    def test_way_in(self):
        for height, words in (
            (lambda x, y: bowl(x, y, gate=-5), "There is no way in"),
            (lambda x, y: 3 if max(abs(x), abs(y)) > 8 and not (y < 0 and abs(x) < 1.5) else 0, "The widest opening is about"),
            (lambda x, y: 3 if 5 < max(abs(x), abs(y)) < 8 else 0, "hills stand between it and the middle"),
        ):
            with self.subTest(words=words):
                scenes.reset()
                ground(height)
                self.wrong(words, WAY)

    def test_a_step_in_the_way(self):
        ground(lambda x, y: 0.48 * (round(max(abs(x), abs(y)) / 0.25) % 2) if max(abs(x), abs(y)) > 5 else 0, squares=80)
        self.wrong("steeper than 45 degrees", WAY, "FACE")

    def test_slopes(self):
        ground(lambda x, y: 4 if (round(x), round(y)) == (5, 5) else 0)
        self.assertEqual(len(self.wrong("4 faces are steeper than 60 degrees", SOFT, "FACE").parts), 4)
        scenes.reset()
        ground(lambda x, y: 1.3 * (abs(round(x)) % 2))
        self.wrong("turns by more than 60 degrees", SOFT, "EDGE")

    def test_small_or_missing(self):
        for check in ALL:
            passed, words, _place = checker.check_now(bpy.context, {**check, "name": "Arena"})
            self.assertFalse(passed)
            self.assertIn("No object named", words)
        ground(size=1)
        self.wrong("too small", HILLS)
        self.wrong("too small", WAY)
        bpy.context.object.scale = (1e6, 1e6, 1e6)
        bpy.context.view_layer.update()
        self.wrong("far too large", WAY)


if __name__ == "__main__":
    unittest.main()
