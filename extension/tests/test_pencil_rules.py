"""Tests of the rules about drawings with Grease Pencil. The solution scripts of level 13 try whole drawings."""

import math
import os
import tempfile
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

    def film(self, *sizes, first=1, step=2, name="Emblem"):
        """A drawing with a circle of each size, two frames apart. 0 is an empty drawing."""
        obj = drawing(name, layers=("Layer",))
        layer = obj.data.layers["Layer"]
        for number, size in enumerate(sizes):
            frame = first + step * number
            if frame != 1:
                layer.frames.new(frame)
            if size:
                stroke(obj, "Layer", circle(radius=size), frame=frame)
        bpy.context.scene.frame_start, bpy.context.scene.frame_end = 1, first + step * len(sizes)
        return obj

    def test_several_drawings(self):
        self.bad("No object named", "pencil_frames", at_least=3)
        obj = drawing(layers=("Layer",))
        self.bad("nothing drawn", "pencil_frames", at_least=3)
        bpy.data.objects.remove(obj)
        obj = self.film(0.1, 0.2, 0.3, 0)
        self.good("pencil_frames", at_least=3)
        self.bad("3 different drawings, and 4 are needed. Go to a later frame", "pencil_frames", at_least=4)
        self.bad("fullest drawing has 1 line,", "pencil_frames", at_least=3, lines=2)
        # A copy on a later frame is not a new drawing until it is changed.
        obj.data.layers[0].frames.copy(5, 9)
        self.bad("Frames 5 and 9 show the same one", "pencil_frames", at_least=4)
        stroke(obj, "Layer", circle(z=2), frame=9)
        self.good("pencil_frames", at_least=4, lines=2)
        # A hidden layer does not count.
        obj.data.layers[0].hide = True
        self.bad("nothing drawn", "pencil_frames", at_least=1)

    def test_the_timing(self):
        self.film(0.1, 0.2, 0.3, 0)
        self.good("pencil_timing", high=2)
        self.bad("frame 1 stands for 2 frames, and 1 is the most", "pencil_timing", high=1)
        obj = bpy.data.objects["Emblem"]
        obj.data.layers[0].frames.move(7, 12)
        self.bad("frame 5 stands for 7 frames", "pencil_timing", high=4)
        obj.data.layers[0].frames.remove(12)
        bpy.context.scene.frame_end = 30
        self.bad("press Shift + I for an empty drawing", "pencil_timing", high=4)
        # A second diamond with the same picture does not cut the time in two.
        obj.data.layers[0].frames.copy(5, 8)
        obj.data.layers[0].frames.new(10)
        self.bad("frame 5 stands for 5 frames", "pencil_timing", high=4)

    def test_it_grows_and_goes(self):
        obj = self.film(0.1, 0.12)
        self.bad("does not grow enough", "pencil_grows", times=1.5)
        self.bad("never goes away", "pencil_gone", rest=10)
        obj.data.layers[0].frames.new(5)
        self.good("pencil_gone", rest=10)
        for start, end, words in ((2, 6, "Set Start to 1"), (1, 4, "Set End to 7"), (1, 16, "runs on for 11 frames")):
            bpy.context.scene.frame_start, bpy.context.scene.frame_end = start, end
            self.bad(words, "pencil_gone", rest=10)
        stroke(obj, "Layer", circle(radius=0.4), frame=3)
        self.good("pencil_grows", times=1.5)

    def test_flat_in_all_frames(self):
        obj = self.film(0.1, 0.2, 0)
        bpy.context.scene.frame_set(5)
        self.good("pencil_flat")
        stroke(obj, "Layer", circle(y=0.3), frame=3)
        self.bad("30 cm deep", "pencil_flat")

    def test_the_thickness(self):
        obj = self.film(0.1)
        self.bad("no modifier", "pencil_thickness")
        thick = obj.modifiers.new("Thickness", "GREASE_PENCIL_THICKNESS")
        self.bad("changes nothing", "pencil_thickness")
        thick.use_custom_curve = True
        self.good("pencil_thickness")
        thick.use_custom_curve = False
        thick.keyframe_insert("thickness_factor", frame=1)
        self.bad("changes nothing", "pencil_thickness")
        thick.thickness_factor = 3
        thick.keyframe_insert("thickness_factor", frame=5)
        bpy.context.scene.frame_set(2)
        bpy.context.scene.frame_set(1)
        self.good("pencil_thickness")
        thick.show_viewport = False
        self.bad("turned off", "pencil_thickness")

    def test_the_place(self):
        obj = self.film(0.1, 0.3, 0)
        self.bad('no "Post"', "pencil_at", other="Post", reach=0.3)
        mesh = bpy.data.meshes.new("Post")
        mesh.from_pydata([(x, y, z) for x in (-0.1, 0.1) for y in (0.1, 0.3) for z in (0, 1.5)], [], [])
        bpy.context.scene.collection.objects.link(bpy.data.objects.new("Post", mesh))
        bpy.context.view_layer.update()
        self.good("pencil_at", other="Post", reach=0.3)
        obj.location.x = 1
        bpy.context.view_layer.update()
        self.bad("0.9 m away from the post", "pencil_at", other="Post", reach=0.3)
        obj.location = (0, 0.2, 0)
        bpy.context.view_layer.update()
        self.bad("in or behind the post", "pencil_at", other="Post", reach=0.3)

    def lined(self, **settings):
        """A cube before the camera with a Line Art drawing, and a ball without one."""
        for name, make, x in (("Box", bpy.ops.mesh.primitive_cube_add, 0), ("Ball", bpy.ops.mesh.primitive_uv_sphere_add, 3)):
            make(location=(x, 0, 0))
            bpy.context.object.name = name
        camera = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
        camera.location, camera.rotation_euler = (0, -10, 0), (math.radians(90), 0, 0)
        bpy.context.scene.collection.objects.link(camera)
        bpy.context.scene.camera = camera
        bpy.context.view_layer.objects.active = bpy.data.objects["Box"]
        bpy.ops.object.grease_pencil_add(type="LINEART_OBJECT")
        obj = bpy.context.object
        obj.name = "Emblem"
        for name, value in settings.items():
            setattr(obj.modifiers[0], name, value)
        bpy.context.view_layer.update()
        return obj, obj.modifiers[0]

    def test_what_gets_lines(self):
        drawing()
        self.bad("no Line Art modifier", "lineart_from", of=["Box"])
        bpy.data.objects.remove(bpy.data.objects["Emblem"])
        obj, art = self.lined()
        box = {"of": ["Box"], "without": ["Ball"]}
        self.good("lineart_from", **box)
        self.bad('no lines for "Ball", but for "Box"', "lineart_from", of=["Ball"])
        self.bad('no "Cone" in this scene', "lineart_from", of=["Cone"])
        art.source_object = None
        self.bad("field Object", "lineart_from", **box)
        art.source_type = "SCENE"
        self.bad('also makes lines for "Ball"', "lineart_from", **box)
        art.source_type = "COLLECTION"
        self.bad("field Collection", "lineart_from", **box)
        held = bpy.data.collections.new("Held")
        bpy.context.scene.collection.children.link(held)
        held.objects.link(bpy.data.objects["Ball"])
        art.source_collection = held
        self.bad('also makes lines for "Ball"', "lineart_from", **box)
        art.use_invert_collection = True
        self.good("lineart_from", **box)
        art.show_render = False
        self.bad("turned off", "lineart_from", **box)

    def test_the_camera_sees_the_lines(self):
        obj, art = self.lined()
        self.good("lineart_draws")
        art.use_contour = art.use_crease = art.use_intersection = False
        bpy.context.view_layer.update()
        self.bad("makes no lines", "lineart_draws")
        self.bad("First the camera", "lineart_width", share=[0.001, 0.9])
        art.use_contour = True
        art.target_layer = ""
        self.bad("field Layer", "lineart_draws")
        art.target_layer = "Layer"
        kept_material, art.target_material = art.target_material, None
        self.bad("field Material", "lineart_draws")
        self.bad("field Material", "lineart_ink")
        art.target_material = kept_material
        bpy.context.scene.camera = None
        self.bad("no active camera", "lineart_draws")
        self.bad("First the camera", "lineart_width", share=[0.001, 0.9])

    def test_the_kinds_of_lines(self):
        obj, art = self.lined()
        self.good("lineart_kinds", kinds=["contour", "crease"])
        self.bad("Material Borders is not ticked", "lineart_kinds", kinds=["contour", "material"])
        self.bad("Crease is still ticked", "lineart_kinds", kinds=[], without=["crease"])
        bpy.ops.object.modifier_copy(modifier=art.name)
        obj.modifiers[1].use_material, obj.modifiers[0].use_crease = True, False
        self.good("lineart_kinds", kinds=["contour", "crease", "material"])
        self.bad("Lineart.001", "lineart_kinds", kinds=[], without=["crease"])

    def test_the_width_on_the_picture(self):
        # A line of 0.1 m, 9 m away: a camera of 50 mm sees 36 / 50 * 9 * 1080 / 1920 = 3.645 m there from top to bottom.
        _obj, art = self.lined(radius=0.1, use_crease=False)
        share = 0.1 / 3.645
        self.good("lineart_width", share=[share * 0.8, share * 1.05])
        self.bad("Set a lower Line Radius", "lineart_width", share=[0.001, share * 0.8])
        self.bad("Set a higher Line Radius", "lineart_width", share=[share * 1.05, 0.5])
        bpy.context.scene.camera.data.lens = 70
        bpy.context.view_layer.update()
        self.good("lineart_width", share=[share * 1.2, share * 1.5])
        camera = bpy.context.scene.camera
        camera.data.type, camera.data.ortho_scale = "ORTHO", 16
        bpy.context.view_layer.update()
        self.good("lineart_width", share=[0.1 / 9 * 0.95, 0.1 / 9 * 1.05])

    def test_the_ink(self):
        obj, art = self.lined()
        self.bad("are black", "lineart_ink")
        for color, words in (((0.07, 0.04, 0.03, 1), None), ((0.02, 0.05, 0.2, 1), None), ((0.7, 0.6, 0.5, 1), "so light")):
            art.target_material.grease_pencil.color = color
            self.bad(words, "lineart_ink") if words else self.good("lineart_ink")

    def test_advice_stays_for_a_drawing(self):
        check = {"rule": "pencil_lines", "layer": "Ink", "at_least": 1, "low": 0.02, "high": 0.08, "label": "Lines", "hint": "Draw."}
        drawing()
        self.assertEqual(checker.run_checks(bpy.context, {"checks": [{**check, **NAME}]})[0]["hint"], "Draw.")
        self.assertTrue(pencil_rules.is_a_drawing(bpy.context, {**check, **NAME}))

    # A comic panel. The camera of 50 mm sees 7.2 x 4.05 m of the plane that the drawings lie on.

    def camera(self):
        camera = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
        camera.location, camera.rotation_euler = (0, -10, 0), (math.radians(90), 0, 0)
        bpy.context.scene.collection.objects.link(camera)
        bpy.context.scene.camera = camera
        bpy.context.view_layer.update()
        return camera

    def test_speed_lines(self):
        many = {"at_least": 3, "long": 0.2}
        self.bad('No object named "Emblem"', "speed_lines", **many)
        obj = drawing()
        self.bad("no active camera", "speed_lines", **many)
        camera = self.camera()
        self.bad("shows 0 long lines", "speed_lines", **many)
        for x in (-1, 0, 1):
            stroke(obj, "Ink", [(x, 0, 1), (x, 0, 3)], closed=False)
        self.good("speed_lines", **many)
        self.bad("shows 3 long lines", "speed_lines", at_least=4, long=0.2)
        # 1.02 of the 4.05 m are on the picture. The rest is past its edge.
        self.good("speed_lines", at_least=3, long=0.24)
        self.bad("3 more are too short: a speed line is as long as 27% of the height", "speed_lines", at_least=3, long=0.27)
        obj.hide_render = True
        self.bad("off in the render", "speed_lines", **many)
        obj.hide_render = False
        camera.rotation_euler.x = math.radians(-90)
        bpy.context.view_layer.update()
        self.bad("shows 0 long lines", "speed_lines", **many)

    def test_a_drawing_that_begins_later(self):
        self.camera()
        obj = drawing()
        stroke(obj, "Ink", [(0, 0, 1), (0, 0, 3)], closed=False)
        for layer in obj.data.layers:
            layer.frames.remove(1)
            layer.frames.new(9)
        self.bad("begins in frame 9, and you are in frame 1", "speed_lines", at_least=1, long=0.1)
        self.bad("begins in frame 9, and you are in frame 1", "panel_frame", reach=0.1)
        bpy.context.scene.frame_set(9)
        self.bad("shows 0 long lines", "speed_lines", at_least=1, long=0.1)

    def test_a_frame_around_the_picture(self):
        self.camera()
        obj = drawing()
        self.bad("shows no line", "panel_frame", reach=0.1)
        box = lambda x, z: [(-x, 0, -z), (x, 0, -z), (x, 0, z), (-x, 0, z)]  # noqa: E731
        stroke(obj, "Ink", box(2.8, 1.5))
        self.bad("no line along the left edge", "panel_frame", reach=0.1)
        self.good("panel_frame", reach=0.15, cover=0.6)
        stroke(obj, "Color", box(3.4, 1.9)[:3], closed=False)
        self.bad("no line along the left edge", "panel_frame", reach=0.1)
        stroke(obj, "Color", [(-3.4, 0, 1.9), (-3.4, 0, -1.9)], closed=False)
        self.bad("no line along the upper edge", "panel_frame", reach=0.1)
        stroke(obj, "Color", [(-3.4, 0, 1.9), (3.4, 0, 1.8)], closed=False)
        self.good("panel_frame", reach=0.1)

    def test_a_frame_past_the_edge(self):
        self.camera()
        stroke(drawing(), "Ink", [(-4, 0, -3), (4, 0, -3), (4, 0, 3), (-4, 0, 3)])
        self.bad("too far away from the edge", "panel_frame", reach=0.1)

    def test_flat_colors(self):
        self.bad('No object named "Emblem"', "flat_look")
        bpy.ops.mesh.primitive_cube_add()
        bpy.context.object.name = "Emblem"
        scene = bpy.context.scene
        scene.render.engine, look = "BLENDER_WORKBENCH", scene.display.shading
        look.light, look.color_type = "STUDIO", "MATERIAL"
        self.bad("click Flat", "flat_look")
        look.light = "FLAT"
        self.good("flat_look")
        look.color_type = "SINGLE"
        self.bad("one color", "flat_look")
        scene.render.engine = "BLENDER_EEVEE"
        self.bad("has no material", "flat_look")
        material = bpy.data.materials.new("Skin")
        bpy.context.object.data.materials.append(material)
        self.bad("soft light", "flat_look")
        material.node_tree.nodes.new("ShaderNodeEmission")
        self.good("flat_look")

    def test_another_moment(self):
        options = {"rig": "Rig", "seen": {"A": [0.7071, 0.7071, 0, 0], "B": [0.7071, 0, 0.7071, 0]}, "posed": 2}
        ask = lambda: checker.check_now(bpy.context, {"rule": "other_moment", **options})[:2]  # noqa: E731
        self.assertIn('no bones named "Rig"', ask()[1])
        bpy.ops.object.armature_add()
        rig = bpy.context.object
        rig.name = "Rig"
        bpy.ops.object.mode_set(mode="EDIT")
        rig.data.edit_bones[0].name = "A"
        bone = rig.data.edit_bones.new("B")
        bone.head, bone.tail = (1, 0, 0), (1, 0, 1)
        bpy.ops.object.mode_set(mode="OBJECT")
        self.assertIn("Choose a clip and a frame", ask()[1])

        def turn(name, x, y=0.0):
            bone = rig.pose.bones[name]
            bone.rotation_mode = "XYZ"
            bone.rotation_euler = math.radians(x), math.radians(y), 0
            bpy.context.view_layer.update()

        turn("A", 90)
        turn("B", 0, 90)
        self.assertIn("still the blow of the steps", ask()[1])
        turn("A", 20)
        self.assertIn("still the blow of the steps", ask()[1])
        turn("B", 0, -40)
        self.assertEqual(ask(), (True, ""))
        options["seen"] = {"C": [1, 0, 0, 0]}
        self.assertIn('no bone named "C"', ask()[1])

    def test_the_picture_beside_the_file(self):
        ask = lambda: checker.check_now(bpy.context, {"rule": "panel_picture", "long": 100, "widest": 1.0})[:2]  # noqa: E731
        render = bpy.context.scene.render
        self.assertIn("wider than it is high", ask()[1])
        render.resolution_x, render.resolution_y = 80, 100
        self.assertIn("never saved", ask()[1])
        with tempfile.TemporaryDirectory() as folder:
            bpy.ops.wm.save_as_mainfile(filepath=os.path.join(folder, "panel.blend"))
            self.assertIn("no rendered .png in this form", ask()[1])

            def picture(wide, high):
                image = bpy.data.images.new("Panel", wide, high)
                image.filepath_raw, image.file_format = os.path.join(folder, f"{wide}.png"), "PNG"
                image.save()

            picture(160, 90)
            self.assertIn("no rendered .png in this form", ask()[1])
            picture(40, 50)
            self.assertIn('"40.png" is 40 x 50 pixels', ask()[1])
            picture(120, 150)
            self.assertEqual(ask(), (True, ""))


if __name__ == "__main__":
    unittest.main()
