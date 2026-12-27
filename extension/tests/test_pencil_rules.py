"""Tests of the rules about drawings with Grease Pencil. The solution scripts of level 13 try whole drawings."""

import math
import unittest

import bpy

import scenes
from blearn import checker, pencil_rules, show_me

NAME = {"name": "Emblem"}


def circle(x=0.0, z=1.0, radius=0.4, count=24, y=0.0):
    return [(x + radius * math.sin(2 * math.pi * i / count), y, z + radius * math.cos(2 * math.pi * i / count)) for i in range(count)]


def drawing(name="Emblem", layers=("Color", "Ink")):
    data = bpy.data.grease_pencils.new(name)
    for layer in layers:
        data.layers.new(layer).frames.new(1)
    obj = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    return obj


def stroke(obj, layer, points, thickness=0.04, strength=1.0, closed=True, fill=0, line=True, frame=1, material=0):
    drawn = next(key for key in obj.data.layers[layer].frames if key.frame_number == frame).drawing
    drawn.add_strokes([len(points)])
    made = drawn.strokes[-1]
    for point, place in zip(made.points, points):
        point.position, point.radius, point.opacity = place, thickness / 2, strength
    made.cyclic, made.fill_id, made.hide_stroke, made.material_index = closed, fill, not line, material
    bpy.context.view_layer.update()
    return made


def paint(obj, *colors):
    for color in colors:
        material = bpy.data.materials.new("Color")
        bpy.data.materials.create_gpencil_data(material)
        material.grease_pencil.fill_color = (*color, 1)
        obj.data.materials.append(material)


class PencilRuleTests(unittest.TestCase):
    def setUp(self):
        scenes.reset()

    def ask(self, rule, **options):
        scene = bpy.context.scene
        before = scene.frame_current, bpy.context.mode
        ok, detail = checker.check_now(bpy.context, {"rule": rule, **NAME, **options})[:2]
        self.assertEqual((scene.frame_current, bpy.context.mode), before)
        self.assertNotIn("could not run", detail)
        return ok, detail

    def good(self, rule, **options):
        self.assertEqual(self.ask(rule, **options), (True, ""))

    def bad(self, words, rule, **options):
        ok, detail = self.ask(rule, **options)
        self.assertFalse(ok)
        self.assertIn(words, detail)

    def test_the_name(self):
        self.bad('No object named "Emblem"', "pencil_object")
        obj = drawing("GPencil")
        self.bad('Your drawing has the name "GPencil"', "pencil_object")
        obj.name = "Emblem"
        self.good("pencil_object")
        obj.name = "Other"
        bpy.context.scene.collection.objects.link(bpy.data.objects.new("Emblem", bpy.data.meshes.new("Emblem")))
        for check in ({"rule": "pencil_object"}, {"rule": "pencil_lines", "layer": "Ink", "at_least": 1, "low": 0.02, "high": 0.08}, {"rule": "pencil_layers", "order": ["Ink"]}):
            self.bad("is not a drawing", **check)

    def test_the_layers(self):
        obj = drawing(layers=("Color", "Ink", "SKETCH"))
        layers = {"order": ["Ink", "Color"], "hidden": ["Sketch"], "shown": ["Ink"]}
        self.bad('"SKETCH" must have the name "Sketch"', "pencil_layers", **layers)
        obj.data.layers["SKETCH"].name = "Sketch"
        self.bad('"Sketch" is empty', "pencil_layers", **layers)
        stroke(obj, "Sketch", circle())
        self.bad('"Sketch" still shows', "pencil_layers", **layers)
        obj.data.layers["Sketch"].hide = True
        self.good("pencil_layers", **layers)
        self.bad('"Ink" lies in front of "Color"', "pencil_layers", order=["Color", "Ink"])
        obj.data.layers["Ink"].hide = True
        self.bad('"Ink" is hidden', "pencil_layers", **layers)
        self.bad('no layer "Glow"', "pencil_layers", order=["Glow"])

    def test_the_lines(self):
        obj = drawing()
        ink = {"layer": "Ink", "at_least": 2, "low": 0.02, "high": 0.08}
        self.bad("has 0 lines", "pencil_lines", **ink)
        for z in (1, 2):
            stroke(obj, "Color", circle(z=z))
        self.bad('There are more in "Color"', "pencil_lines", **ink)
        stroke(obj, "Ink", circle())
        stroke(obj, "Ink", [(0, 0, 0), (0.001, 0, 0)])
        self.bad("has 1 line,", "pencil_lines", **ink)
        # A tapered end or one that is not closed is fine.
        made = stroke(obj, "Ink", circle(z=2), closed=False)
        made.points[0].radius = made.points[-1].radius = 0.0001
        self.good("pencil_lines", **ink)
        # In frame 40 the drawing of frame 1 still shows.
        bpy.context.scene.frame_set(40)
        self.good("pencil_lines", **ink)
        bpy.context.scene.frame_set(0)
        self.bad("begins in frame 1", "pencil_lines", **ink)
        bpy.context.scene.frame_set(1)
        # The size of the object counts too.
        obj.scale = (0.2,) * 3
        bpy.context.view_layer.update()
        self.bad("too thin", "pencil_lines", **ink)
        obj.scale = (4,) * 3
        bpy.context.view_layer.update()
        self.bad("too thick", "pencil_lines", **ink)
        obj.scale = (1,) * 3
        for one in obj.data.layers["Ink"].frames[0].drawing.strokes:
            for point in one.points:
                point.opacity = 0.3
        bpy.context.view_layer.update()
        self.bad("pale", "pencil_lines", **ink)

    def test_the_areas(self):
        obj = drawing()
        paint(obj, (0, 0, 0), (0.7, 0.1, 0.02), (0.72, 0.1, 0.02))
        areas = {"layer": "Color", "at_least": 2, "colors": 2}
        stroke(obj, "Color", circle(), line=False, fill=1)
        stroke(obj, "Color", circle(radius=0.2), line=False, fill=1)
        self.bad("has 1 filled area,", "pencil_fills", **areas)
        stroke(obj, "Color", circle(radius=0.001), line=False, fill=2)
        self.bad("has 1 filled area,", "pencil_fills", **areas)
        stroke(obj, "Color", circle(z=2), fill=3)
        self.bad("only 1 color,", "pencil_fills", **areas)
        third = stroke(obj, "Color", circle(z=3), fill=4, material=1)
        self.good("pencil_fills", **areas)
        third.material_index = 0
        third.fill_color = (0.7, 0.1, 0.02, 1)  # a color of the stroke itself
        self.good("pencil_fills", **areas)
        self.bad('There are more in "Color"', "pencil_fills", **{**areas, "layer": "Ink"})
        for number in (1, 2):
            third.fill_color, third.material_index = (0, 0, 0, 0), number
            self.good("pencil_fills", **areas)
        self.bad("3 are needed", "pencil_fills", **{**areas, "colors": 3})

    def test_the_color_ends_at_the_ink(self):
        obj = drawing()
        ends = {"layer": "Color", "lines": "Ink"}
        self.bad("no filled area", "pencil_fill_inside", **ends)
        area = circle(radius=0.38)
        stroke(obj, "Color", area, line=False, fill=1)
        self.bad("no lines", "pencil_fill_inside", **ends)
        stroke(obj, "Ink", circle(count=9))  # few points, so the nearest one is far
        self.good("pencil_fill_inside", **ends)
        stroke(obj, "Color", circle(radius=1.5), line=False, fill=2)
        self.bad("does not end at the ink", "pencil_fill_inside", **ends)

    def test_flat_and_over_the_shield(self):
        obj = drawing()
        layers = {"layers": ["Ink", "Color"]}
        over = {"other": "Shield", **layers}
        self.bad("nothing drawn", "pencil_flat", **layers)
        self.bad('no "Shield"', "pencil_over", **over)
        mesh = bpy.data.meshes.new("Shield")
        mesh.from_pydata([(x, y, z) for x in (-0.6, 0.6) for y in (0.05, 0.1) for z in (0.4, 1.6)], [], [])
        board = bpy.data.objects.new("Shield", mesh)
        bpy.context.scene.collection.objects.link(board)
        bpy.context.view_layer.update()
        self.bad("nothing drawn", "pencil_over", **over)
        stroke(obj, "Ink", circle())
        self.good("pencil_flat", **layers)
        self.good("pencil_over", **over)
        for (x, y, z), size, words in (((3, 0, 0), 1, "not on the shield"), ((0, 0.2, 0), 1, "in or behind"), ((0, -2, 0), 1, "floats"), ((0, 0, 0.8), 0.2, "small"), ((0.4, 0, 0), 1, "over the edge")):
            obj.location, obj.scale = (x, y, z), (size,) * 3
            bpy.context.view_layer.update()
            self.bad(words, "pencil_over", **over)
        obj.location, obj.scale = (0, 0, 0), (1, 1, 1)
        stroke(obj, "Color", circle(y=-0.3))
        self.bad("30 cm deep", "pencil_flat", **layers)

    def test_odd_drawings_and_the_place(self):
        """No layer, no drawing on a layer, no size, a million kilometers away: a sentence each time, and Show me selects the drawing."""
        checks = [
            {"rule": "pencil_layers", "order": ["Ink"], "hidden": ["Sketch"]}, {"rule": "pencil_lines", "layer": "Ink", "at_least": 1, "low": 0.02, "high": 0.08},
            {"rule": "pencil_fills", "layer": "Color", "at_least": 1, "colors": 1}, {"rule": "pencil_fill_inside", "layer": "Color", "lines": "Ink"}, {"rule": "pencil_flat", "layers": ["Ink"]},
        ]  # fmt: skip
        bare = drawing(layers=())
        for check in checks:
            self.bad("no layers", **check)
            self.assertEqual(show_me.show(bpy.context, {**check, **NAME})[0], "INFO")
            self.assertTrue(bare.select_get())
        bare.data.layers.new("Ink")
        bare.data.layers.new("Color")
        for check in checks:
            self.assertFalse(self.ask(**check)[0])
        bpy.data.objects.remove(bare)
        obj = drawing()
        stroke(obj, "Ink", circle())
        stroke(obj, "Color", circle(), fill=1)
        for size in (0, 1e-7, 1e6, 1e12):
            obj.scale = (size,) * 3
            bpy.context.view_layer.update()
            for check in checks:
                self.ask(**check)

    def test_advice_stays_for_a_drawing(self):
        check = {"rule": "pencil_lines", "layer": "Ink", "at_least": 1, "low": 0.02, "high": 0.08, "label": "Lines", "hint": "Draw."}
        drawing()
        self.assertEqual(checker.run_checks(bpy.context, {"checks": [{**check, **NAME}]})[0]["hint"], "Draw.")
        self.assertTrue(pencil_rules.is_a_drawing(bpy.context, {**check, **NAME}))


if __name__ == "__main__":
    unittest.main()
