"""Tests of the rules about a rope that hangs, as a curve and as a mesh, in Object Mode and in Edit Mode."""

import unittest

import bpy

import scenes
from blearn import checker

NAME = {"name": "Rope"}


def curve(*places, depth=0.02, sides=1, pieces=8, caps=True, kind="AUTO", location=(0, 0, 0), name="Rope"):
    data = bpy.data.curves.new(name, "CURVE")
    data.dimensions = "3D"
    line = data.splines.new("BEZIER")
    line.bezier_points.add(len(places) - 1)
    for point, place in zip(line.bezier_points, places):
        point.co, point.handle_left_type, point.handle_right_type = place, kind, kind
    data.resolution_u, data.bevel_depth, data.bevel_resolution, data.use_fill_caps = pieces, depth, sides, caps
    obj = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(obj)
    obj.location = location
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.context.view_layer.update()
    return obj


LOW = (0, 0, 2), (0.7, 0, 1.15), (1.5, 0, 0.9), (2.3, 0, 1.15), (3, 0, 2)


class CurveRuleTests(unittest.TestCase):
    def setUp(self):
        scenes.reset()

    def ask(self, rule, **options):
        """The answer in Object Mode, in Edit Mode and for the mesh made from the curve. They must be the same."""
        check = {"rule": rule, **NAME, **options}
        answer = checker.check_now(bpy.context, check)[:2]
        bpy.ops.object.mode_set(mode="EDIT")
        self.assertEqual(checker.check_now(bpy.context, check)[:2], answer)
        bpy.ops.object.mode_set(mode="OBJECT")
        if bpy.context.view_layer.objects.active.type == "CURVE":
            bpy.ops.object.convert(target="MESH")
            self.assertEqual(checker.check_now(bpy.context, check)[0], answer[0])
        return answer

    def right(self, rule, **options):
        passed, words = self.ask(rule, **options)
        self.assertTrue(passed, words)

    def wrong(self, words, rule, **options):
        passed, said = self.ask(rule, **options)
        self.assertFalse(passed)
        self.assertIn(words, said)

    def test_thickness(self):
        for options in ({}, {"sides": 0}, {"sides": 6, "caps": False}):
            scenes.reset()
            curve(*LOW, **options)
            self.right("tube_thickness", low=0.03, high=0.06)
        for depth, words in ((0.01, "2.0 cm thick"), (0.05, "10.0 cm thick"), (0, "only a line")):
            scenes.reset()
            curve(*LOW, depth=depth)
            self.wrong(words, "tube_thickness", low=0.03, high=0.06)

    def test_thickness_of_a_ribbon(self):
        curve(*LOW, depth=0).data.extrude = 0.02
        bpy.context.view_layer.update()
        self.wrong("flat like a ribbon", "tube_thickness", low=0.03, high=0.06)

    def test_thickness_follows_the_scale(self):
        curve(*LOW).scale = (2, 2, 2)
        bpy.context.view_layer.update()
        self.wrong("8.0 cm thick", "tube_thickness", low=0.03, high=0.06)

    def test_hangs_down(self):
        curve(*LOW)
        self.right("hangs_down", sag=0.2)

    def test_hangs_the_other_way_round_and_across(self):
        curve(*((x * 0.6, x * 0.8, z) for x, _y, z in reversed(LOW)))
        self.right("hangs_down", sag=0.2)

    def test_hangs_wrong(self):
        for places, words, options in (
            (((0, 0, 2), (3, 0, 2)), "not lower", {}),
            (((0, 0, 2), (1.5, 0, 1.9), (3, 0, 2)), "lower than its ends", {}),
            (((0, 0, 1), (1.5, 0, 2), (3, 0, 1)), "not lower", {}),
            (((0, 0, 2), (0.3, 0, 1), (3, 0, 2)), "near one of its ends", {"kind": "VECTOR"}),
            (((0, 0, 2), (1.5, 0, 1), (3, 0, 2)), "straight lines", {"kind": "VECTOR"}),
            (((0, 0, 2), (0.8, 0, 1.2), (1.2, 0, 1.7), (1.6, 0, 1), (3, 0, 2)), "more than once", {}),
            (((0, 0, 1), (0.7, 0, 0.2), (1.5, 0, 0), (2.3, 0, 0.2), (3, 0, 1)), "on the ground", {}),
            (((0, 0, 1), (0, 0, 3)), "straight up", {"depth": 0}),
        ):
            with self.subTest(words=words, places=places):
                scenes.reset()
                curve(*places, **options)
                self.wrong(words, "hangs_down", sag=0.2)

    def test_touches(self):
        for x, words in ((3.02, None), (3.2, "from \"Right\"")):
            scenes.reset()
            scenes.make_box(size=(0.05, 0.05, 0.2), name="Left").location = (0, 0, 2)
            scenes.make_box(size=(0.05, 0.05, 0.2), name="Right").location = (x, 0, 2)
            curve(*LOW)
            if words:
                self.wrong(words, "touches", names=["Left", "Right"])
            else:
                self.right("touches", names=["Left", "Right"])

    def test_touches_a_thing_that_is_not_there(self):
        curve(*LOW)
        self.wrong('No object named "Left"', "touches", names=["Left"])

    def test_triangles(self):
        curve((0, 0, 2), (1.5, 0, 1), (3, 0, 2))
        self.right("triangle_budget", at_most=200)
        scenes.reset()
        curve(*LOW, pieces=12, sides=4)
        self.wrong("triangles, needs 200 or fewer", "triangle_budget", at_most=200)

    def test_ends(self):
        curve(*LOW)
        self.right("ends_closed")
        scenes.reset()
        curve(*LOW, caps=False)
        self.wrong("2 ends are open", "ends_closed")
        scenes.reset()
        curve(*LOW, depth=0)
        self.wrong("only a line", "ends_closed")

    def test_scale(self):
        curve(*LOW)
        self.right("size_applied")
        scenes.reset()
        curve(*LOW).scale.x = 1.5
        self.wrong("1.500", "size_applied")

    def test_no_model_to_measure(self):
        for rule, options in (("tube_thickness", {"low": 0.03, "high": 0.06}), ("hangs_down", {"sag": 0.2}), ("ends_closed", {}), ("triangle_budget", {"at_most": 200}), ("size_applied", {})):
            scenes.reset()
            passed, words = checker.check_now(bpy.context, {"rule": rule, **NAME, **options})[:2]
            self.assertFalse(passed)
            self.assertIn("No object named", words)
            bpy.context.scene.collection.objects.link(bpy.data.objects.new("Rope", bpy.data.lights.new("Rope", "POINT")))
            passed, words = checker.check_now(bpy.context, {"rule": rule, **NAME, **options})[:2]
            self.assertFalse(passed)
            self.assertIn("neither a curve nor a mesh", words)

    def test_an_empty_curve_or_mesh(self):
        for new in (lambda: bpy.data.curves.new("Rope", "CURVE"), lambda: bpy.data.meshes.new("Rope")):
            scenes.reset()
            data = new()
            bpy.context.scene.collection.objects.link(bpy.data.objects.new("Rope", data))
            passed, words = checker.check_now(bpy.context, {"rule": "hangs_down", **NAME, "sag": 0.2})[:2]
            self.assertFalse(passed)
            self.assertIn("Rope", words)

    def test_the_hint_shows_for_a_curve(self):
        curve(*LOW, depth=0.05)
        check = {"rule": "tube_thickness", **NAME, "low": 0.03, "high": 0.06, "hint": "Set Depth."}
        self.assertEqual(checker._hint(bpy.context, check, [check]), "Set Depth.")


if __name__ == "__main__":
    unittest.main()
