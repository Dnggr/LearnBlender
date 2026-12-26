"""The rules of level 4: lights, the camera and the render."""

import math
import os
import tempfile
import unittest

import bpy
from mathutils import Vector

import scenes
from blearn import checker, rules

OK = (True, "")
THING = "Thing"


def update():
    bpy.context.view_layer.update()


def add_light(name="Key", location=(-2, -2, 2.5), power=150.0, kind="AREA", at=(0, 0, 0.5)):
    data = bpy.data.lights.new(name, kind)
    data.energy = power
    obj = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(obj)
    obj.location = location
    obj.rotation_euler = (Vector(at) - Vector(location)).to_track_quat("-Z", "Y").to_euler()
    update()
    return obj


def add_camera(location=(0, -5, 0.5), at=(0, 0, 0.5), lens=50.0):
    obj = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
    bpy.context.scene.collection.objects.link(obj)
    obj.location, obj.data.lens = location, lens
    obj.rotation_euler = (Vector(at) - Vector(location)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.camera = obj
    update()
    return obj


class LightTests(unittest.TestCase):
    """A cube of 1 m on the grid, a camera in front of it and a light on the left."""

    def setUp(self):
        scenes.reset()
        scenes.make_box(name=THING, location=(0, 0, 0.5))
        self.camera = add_camera()
        self.key = add_light()

    def side(self, side="left", around=(20, 70), raised=(15, 60), light="Key"):
        return rules.light_from(bpy.context, light, THING, side, around, raised)

    def bright(self, low=0.5, high=4, light="Key"):
        return rules.light_bright(bpy.context, light, THING, low, high)

    def test_exists(self):
        self.assertEqual(rules.light_exists(bpy.context, "Key"), OK)
        self.assertEqual(rules.light_exists(bpy.context, "Key", ["AREA", "SPOT"]), OK)
        self.assertEqual(rules.light_exists(bpy.context, "Key", ["POINT"]), (False, '"Key" is an area light, needs a point light'))
        self.assertEqual(rules.light_exists(bpy.context, "Fill"), (False, 'No light named "Fill" in this scene'))
        self.assertIn('There is one named "Key"', rules.light_exists(bpy.context, "key")[1])
        self.assertEqual(rules.light_exists(bpy.context, THING), (False, '"Thing" is a mesh, not a light'))

    def test_hidden_light(self):
        self.key.hide_viewport = True
        update()
        self.assertEqual(rules.light_exists(bpy.context, "Key"), (False, '"Key" is hidden, so it gives no light'))
        self.key.hide_viewport = False
        self.key.hide_set(True)
        self.assertFalse(rules.light_exists(bpy.context, "Key")[0])

    def test_a_light_off_in_the_render(self):
        # Its eye is open, so "hidden" would send the learner to the wrong icon.
        self.key.hide_render = True
        update()
        self.assertEqual(rules.light_exists(bpy.context, "Key"),
                         (False, '"Key" is off in the render. Click the small camera on its line in the Outliner'))

    def test_a_light_without_a_size(self):
        self.key.scale = (0, 0, 0)
        update()
        self.assertEqual(rules.light_aimed(bpy.context, "Key", THING), (False, 'The scale of "Key" is 0, so it points nowhere. Press Alt + S in Object Mode'))
        self.key.data.type = "POINT"
        self.assertEqual(rules.light_aimed(bpy.context, "Key", THING), OK)

    def test_aimed(self):
        self.assertEqual(rules.light_aimed(bpy.context, "Key", THING), OK)
        self.key.rotation_euler = (0, 0, 0)
        update()
        ok, detail = rules.light_aimed(bpy.context, "Key", THING)
        self.assertFalse(ok)
        self.assertRegex(detail, r'"Key" points \d+ degrees past the middle of "Thing"')
        self.key.data.type = "POINT"
        self.assertEqual(rules.light_aimed(bpy.context, "Key", THING), OK)

    def test_a_sun_only_has_to_shine_down(self):
        add_light("Sun", (30, 40, -3), kind="SUN", at=(30, 40, -9))
        self.assertEqual(rules.light_aimed(bpy.context, "Sun", THING), OK)
        bpy.data.objects["Sun"].rotation_euler.x = math.pi
        update()
        self.assertEqual(rules.light_aimed(bpy.context, "Sun", THING), (False, '"Sun" does not shine down'))

    def test_side(self):
        self.assertEqual(self.side(), OK)
        self.assertEqual(self.side("either"), OK)
        self.assertEqual(self.side("right"), (False, '"Key" is on the left as the camera sees it, needs the right'))
        self.assertEqual(self.side(around=(120, 180))[1], '"Key" is in front of the model, 45 degrees around it, needs a place behind the model')
        self.assertIn('"Key" is too high: it shines from 35 degrees above', self.side(raised=(0, 20))[1])

    def test_side_goes_with_the_camera(self):
        # The camera walks around the model, and the light with it.
        for degrees in range(0, 360, 30):
            with self.subTest(degrees=degrees):
                turn = math.radians(degrees)
                for obj, (x, y) in ((self.camera, (0, -5)), (self.key, (-2, -2))):
                    obj.location.x = x * math.cos(turn) - y * math.sin(turn)
                    obj.location.y = x * math.sin(turn) + y * math.cos(turn)
                update()
                self.assertEqual(self.side(), OK)
                self.assertFalse(self.side("right")[0])

    def test_behind(self):
        for x in (-1, 0, 1):
            add_light(f"Rim {x}", (x, 2, 2))
            self.assertEqual(self.side("either", (120, 180), light=f"Rim {x}"), OK)
        self.assertFalse(self.side("left", (120, 180), light="Rim 1")[0])
        # Straight behind is neither left nor right.
        self.assertEqual(self.side("left", (120, 180), light="Rim 0"), OK)

    def test_a_sun_comes_from_where_it_is_turned(self):
        add_light("Sun", (0, 0, 0), kind="SUN", at=(2, 2, -2))
        self.assertEqual(self.side(light="Sun"), OK)
        ok, detail = self.side("right", light="Sun")
        self.assertFalse(ok)
        self.assertEqual(detail, '"Sun" is on the left as the camera sees it, needs the right. A sun shines everywhere from the same side. Turn it with R')

    def test_no_camera(self):
        bpy.context.scene.camera = None
        self.assertEqual(self.side(), (False, "The scene has no active camera, so there is no left or right to compare with"))

    def test_brightness_is_what_a_render_shows(self):
        # Measured in Cycles on a white plane: 100 W at 4 m.
        self.key.location, self.key.rotation_euler = (0, 0, 4.5), (0, 0, 0)
        for kind, power, wanted in (("POINT", 100, 0.1578), ("SPOT", 100, 0.1578), ("AREA", 100, 0.631), ("SUN", 1, 0.3173)):
            self.key.data.type = kind
            data = bpy.data.lights["Key"]
            data.energy = power
            update()
            self.assertAlmostEqual(rules._light_reaching(self.key, Vector((0, 0, 0.5))), wanted, delta=0.005)

    def test_bright(self):
        self.assertEqual(self.bright(), OK)
        for power, word in ((5, "weak"), (5000, "strong")):
            self.key.data.energy = power
            ok, detail = self.bright()
            self.assertFalse(ok)
            self.assertRegex(detail, rf'^"Key" is too {word}\. At this distance, Power should be about \d+$')
            # What the message says is right.
            self.key.data.energy = float(detail.rsplit(" ", 1)[1])
            self.assertEqual(self.bright(), OK)
        self.key.data.energy = 150 / 4
        self.key.data.exposure = 2
        self.assertEqual(self.bright(), OK)
        self.key.rotation_euler.x += math.pi
        update()
        self.assertEqual(self.bright()[1], '"Key" points 180 degrees past the middle of "Thing", so little of its light gets there. Turn it first')

    def test_bright_says_to_turn_a_lamp_before_it_gets_a_huge_power(self):
        self.key.rotation_euler.x += math.radians(80)
        update()
        self.assertRegex(self.bright()[1], r'^"Key" points \d+ degrees past the middle of "Thing"')

    def test_weaker(self):
        def share(low=0.1, high=0.5):
            return rules.light_weaker(bpy.context, "Fill", "Key", THING, low, high)

        self.assertEqual(share(), (False, 'No light named "Fill" in this scene'))
        fill = add_light("Fill", (2, -2, 2.5), 60)
        self.assertEqual(share(), OK)
        fill.data.energy = 150
        self.assertEqual(share(), (False, '"Fill" gives "Thing" 100% of the light of "Key", needs 50% or less'))
        fill.data.energy = 1
        self.assertEqual(share(), (False, '"Fill" gives "Thing" 1% of the light of "Key", needs 10% or more'))
        # Twice as far is a quarter of the light.
        fill.data.energy = 150
        fill.location = Vector((0, 0, 0.5)) + 2 * (fill.location - Vector((0, 0, 0.5)))
        update()
        self.assertEqual(share(0.24, 0.26), OK)

    def test_tone(self):
        def tone(wanted):
            return rules.light_tone(bpy.context, "Key", wanted)

        self.assertEqual(tone("warm"), (False, '"Key" is almost white, needs a warm color'))
        self.key.data.color = (1, 0.6, 0.3)
        self.assertEqual((tone("warm"), tone("cold")[1]), (OK, '"Key" is warm, needs a cold color'))
        self.key.data.color = (1, 1, 1)
        self.key.data.use_temperature = True
        for kelvin, wanted in ((3000, "warm"), (4000, "warm"), (6500, "white"), (9000, "cold"), (12000, "cold")):
            self.key.data.temperature = kelvin
            for word in ("warm", "cold"):
                with self.subTest(kelvin=kelvin, word=word):
                    self.assertEqual(tone(word)[0], word == wanted)

    def test_only(self):
        def only(*names):
            return rules.only_lights(bpy.context, list(names))

        self.assertEqual(only("Key"), OK)
        self.assertEqual(only("Fill"), (False, '"Key" shines too. Delete it'))
        self.key.data.energy = 0
        self.assertEqual(only("Fill"), OK)
        self.key.data.energy = 150
        # H does not switch a lamp off in a render.
        self.key.hide_set(True)
        self.assertEqual(only("Fill"), (False, '"Key" shines too, because a hidden lamp still shines in a render. Click it in the Outliner and press Delete there'))
        self.key.hide_set(False)
        self.key.hide_render = True
        self.assertEqual(only("Fill"), OK)

    def test_a_linked_copy_has_the_color_of_the_other(self):
        fill = add_light("Fill")
        fill.data = self.key.data
        self.key.data.color = (0.5, 0.7, 1)
        self.assertEqual(rules.light_tone(bpy.context, "Key", "cold"), OK)
        self.assertEqual(rules.light_tone(bpy.context, "Fill", "warm"),
                         (False, '"Fill" is cold, needs a warm color. It is a linked copy of "Key", so the two always have the same color. Delete it and add a new light'))

    def test_only_with_a_world(self):
        world = bpy.data.worlds.new("World")
        bpy.context.scene.world = world
        background = world.node_tree.nodes["Background"]
        for color, strength, ok in ((0.05, 1, False), (0.05, 0, True), (0, 1, True), (0.01, 1, True), (1, 0.5, False)):
            background.inputs["Color"].default_value = (color, color, color, 1)
            background.inputs["Strength"].default_value = strength
            with self.subTest(color=color, strength=strength):
                self.assertEqual(rules.only_lights(bpy.context, ["Key"])[0], ok)

    def test_hint_is_left_out_without_the_light(self):
        lesson = {
            "checks": [
                {"rule": "light_exists", "label": "A", "light": "Rim", "hint": "Add it"},
                {"rule": "light_tone", "label": "B", "light": "Rim", "tone": "cold", "hint": "Color"},
                {"rule": "light_weaker", "label": "C", "light": "Key", "than": "Rim", "on": THING, "at_least": 0, "at_most": 1, "hint": "Power"},
            ]
        }
        self.assertEqual([result["hint"] for result in checker.run_checks(bpy.context, lesson)], ["Add it", "", ""])


class CameraTests(unittest.TestCase):
    """A cube of 1 m, 5 m in front of a camera of 50 mm. The picture is as wide as it is high."""

    def setUp(self):
        scenes.reset()
        scenes.make_box(name=THING, location=(0, 0, 0.5))
        self.camera = add_camera()
        render = bpy.context.scene.render
        render.resolution_x = render.resolution_y = 1000

    def frames(self, low=0.2, high=0.9, off_center=0.15):
        update()
        return rules.camera_frames(bpy.context, THING, [low, high], off_center)

    def test_a_camera_without_a_size(self):
        camera = bpy.context.scene.camera
        camera.scale = (0, 0, 0)
        bpy.context.view_layer.update()
        flat = (False, f'"{camera.name}" is flat, because a Scale is 0. Set it to 1')
        self.assertEqual(rules.camera_frames(bpy.context, THING, [0.1, 1]), flat)
        self.assertEqual(rules.camera_focus(bpy.context, THING, 4), flat)

    def test_active(self):
        self.assertEqual(rules.camera_active(bpy.context), OK)
        self.assertEqual(rules.camera_active(bpy.context, "Shot"), (False, 'The active camera is "Camera", not "Shot"'))
        bpy.context.scene.camera = None
        for found in (rules.camera_active(bpy.context), rules.camera_lens(bpy.context, 50, 90), self.frames()):
            self.assertEqual(found, (False, "The scene has no active camera"))

    def test_lens(self):
        self.assertEqual(rules.camera_lens(bpy.context, 50, 90), OK)
        self.assertEqual(rules.camera_lens(bpy.context, 70, 100), (False, "Focal Length is 50 mm, needs 70 to 100 mm"))
        self.camera.data.type = "ORTHO"
        self.assertEqual(rules.camera_lens(bpy.context, 50, 90), (False, "The Type of the lens is Orthographic, needs Perspective"))

    def test_size_on_the_picture(self):
        # The front of the cube is 4.5 m away, where the picture is 4.5 * 36 / 50 m wide.
        share = 1 / (4.5 * 36 / 50)
        self.assertEqual(self.frames(share - 0.01, share + 0.01), OK)
        self.assertEqual(self.frames(0.5, 0.9), (False, '"Thing" fills 31% of the picture, needs 50% to 90%. Move the camera closer'))
        self.assertEqual(self.frames(0.1, 0.2), (False, '"Thing" fills 31% of the picture, needs 10% to 20%. Move the camera back'))

    def test_wide_and_high_pictures(self):
        share = 1 / (4.5 * 36 / 50)
        render = bpy.context.scene.render
        for wide, high in ((2000, 1000), (1000, 2000)):
            render.resolution_x, render.resolution_y = wide, high
            with self.subTest(wide=wide):
                self.assertEqual(self.frames(2 * share - 0.01, 2 * share + 0.01), OK)

    def test_the_shape_as_it_is_shown(self):
        # A ball fills less than its box, also in Edit Mode, and a Mirror that is not applied counts.
        bpy.data.objects.remove(bpy.context.scene.objects[THING])
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.5, location=(0, 0, 0.5))
        ball = bpy.context.object
        ball.name = THING
        self.camera.location, self.camera.data.lens = (0, -0.8, 0.5), 19
        found = self.frames()
        bpy.ops.object.mode_set(mode="EDIT")
        self.assertEqual(self.frames(), found, "differs in Edit Mode")
        bpy.ops.object.mode_set(mode="OBJECT")
        self.camera.location, self.camera.data.lens = (0, -5, 0.5), 50
        for vert in ball.data.vertices:
            vert.co.x += 0.5
        self.assertEqual(self.frames(off_center=0.05), (False, '"Thing" is too far to the right of the picture'))
        ball.modifiers.new("Mirror", "MIRROR")
        self.assertEqual(self.frames(off_center=0.05), OK)

    def test_agrees_with_blender(self):
        from bpy_extras.object_utils import world_to_camera_view

        self.camera.location, self.camera.rotation_euler = (3, -4, 3), (0.9, 0.1, 0.6)
        self.camera.data.shift_x, self.camera.data.shift_y = 0.1, -0.05
        bpy.context.scene.render.resolution_x = 1600
        update()
        thing = bpy.context.scene.objects[THING]
        points = [world_to_camera_view(bpy.context.scene, self.camera, thing.matrix_world @ vert.co) for vert in thing.data.vertices]
        low, size = rules._on_picture(bpy.context, self.camera, thing)
        for axis in range(2):
            self.assertAlmostEqual(low[axis], min(point[axis] for point in points), places=4)
            self.assertAlmostEqual(low[axis] + size[axis], max(point[axis] for point in points), places=4)

    def test_not_in_the_picture(self):
        for x, detail in ((0.8, "too far to the left of"), (1.5, "cut off at the edge of"), (6, "is not on the picture")):
            with self.subTest(x=x):
                self.camera.location.x = x
                self.assertIn(detail, self.frames()[1])
        self.camera.location = (0, 5, 0.5)
        self.assertIn("The camera does not look at", self.frames()[1])
        self.camera.location = (0, -5, 0.5)
        bpy.context.scene.objects[THING].hide_render = True
        self.assertEqual(self.frames(), (False, '"Thing" is off in the render. Click the small camera on its line in the Outliner'))

    def test_clear(self):
        def clear():
            update()
            return rules.camera_clear(bpy.context, THING)

        self.assertEqual(clear(), OK)
        # Behind the model, and in front of it but to one side.
        scenes.make_box(name="Back", location=(0, 3, 0.5))
        scenes.make_box(name="Side", location=(2.5, -2, 0.5))
        self.assertEqual(clear(), OK)
        wall = scenes.make_box(name="Wall", location=(0, -2, 0.5))
        self.assertEqual(clear(), (False, '"Wall" is in front of "Thing" as the camera sees it'))
        # What H hides still comes out in a render. What is off in the render does not.
        wall.hide_set(True)
        self.assertEqual(clear(), (False, '"Wall" is in front of "Thing" as the camera sees it. It is hidden in the viewport, but it still comes out in the render'))
        wall.hide_set(False)
        for setting, value in (("hide_render", True), ("visible_camera", False)):
            with self.subTest(setting=setting):
                setattr(wall, setting, value)
                self.assertEqual(clear(), OK)
                setattr(wall, setting, not value)
        self.assertFalse(clear()[0])
        wall.hide_render = True
        scenes.make_box((20, 20, 0.1), name="Floor", location=(0, 0, -0.05))
        self.assertEqual(clear(), OK)
        self.camera.location = (0, -4, -1)
        self.assertEqual(clear(), (False, '"Floor" is in front of "Thing" as the camera sees it'))
        bpy.context.view_layer.objects.active = bpy.context.scene.objects[THING]
        self.camera.location = (0, -4, 1)
        update()
        bpy.ops.object.mode_set(mode="EDIT")
        self.assertEqual(clear(), OK)

    def test_raised(self):
        def raised(low, high):
            update()
            return rules.camera_raised(bpy.context, THING, low, high)

        self.assertEqual(raised(-5, 5), OK)
        self.assertEqual(raised(10, 30), (False, "The camera is too low: it looks from level with the model"))
        self.camera.location.z = 5.5
        self.assertEqual(raised(40, 50), OK)
        self.assertEqual(raised(10, 30), (False, "The camera is too high: it looks from 45 degrees above the middle of the model"))

    def test_focus(self):
        def focus(f_stop=2.8):
            return rules.camera_focus(bpy.context, THING, f_stop)

        self.assertEqual(focus(), (False, "Depth of Field is off, so everything is sharp"))
        blur = self.camera.data.dof
        blur.use_dof = True
        blur.focus_distance = 5
        self.assertEqual(focus(), OK)
        blur.focus_distance = 10
        self.assertEqual(focus(), (False, 'The camera is sharp at 10 m, and "Thing" is 5.0 m away'))
        blur.focus_object = self.camera
        self.assertEqual(focus(), (False, 'The camera focuses on "Camera", not on "Thing"'))
        empty = bpy.data.objects.new("Focus", None)
        bpy.context.scene.collection.objects.link(empty)
        empty.location = (0.3, 0.2, 0.5)
        update()
        blur.focus_object = empty
        self.assertEqual(focus(), OK)
        empty.location.y = 2
        update()
        self.assertEqual(focus(), (False, 'The camera focuses on "Focus", not on "Thing"'))
        blur.focus_object = bpy.context.scene.objects[THING]
        self.assertEqual(focus(), OK)
        blur.aperture_fstop = 8
        self.assertEqual(focus(), (False, "F-Stop is 8, needs 2.8 or less for a soft background"))


class RenderTests(unittest.TestCase):
    def setUp(self):
        scenes.reset()
        self.scene = bpy.context.scene

    def test_engine_and_samples(self):
        self.assertEqual(rules.render_engine(bpy.context, "BLENDER_EEVEE"), OK)
        self.assertEqual(rules.render_engine(bpy.context, "CYCLES"), (False, "Render Engine is EEVEE, needs Cycles"))
        self.assertEqual(rules.render_denoised(bpy.context)[0], False)
        self.scene.eevee.taa_render_samples = 16
        self.assertEqual(rules.render_samples(bpy.context, 64, 256), (False, "Samples under Render is 16, needs 64 to 256"))
        self.scene.render.engine = "CYCLES"
        self.scene.cycles.samples = 4096
        self.assertEqual(rules.render_samples(bpy.context, 64, 256), (False, "Max Samples under Render is 4096, needs 64 to 256"))
        self.scene.cycles.samples = 128
        self.scene.cycles.use_denoising = True
        self.assertEqual((rules.render_samples(bpy.context, 64, 256), rules.render_denoised(bpy.context)), (OK, OK))
        self.scene.cycles.use_denoising = False
        self.assertEqual(rules.render_denoised(bpy.context), (False, "Denoise under Render is off, so grains stay in the picture"))

    def test_size_and_film(self):
        self.scene.render.resolution_x, self.scene.render.resolution_y = 1080, 1350
        self.assertEqual(rules.render_size(bpy.context, 1080, 1350), OK)
        self.assertEqual(rules.render_size(bpy.context, 1080, 1080), (False, "Resolution is 1080 x 1350, needs 1080 x 1080"))
        self.scene.render.resolution_percentage = 50
        self.assertIn("is 50%", rules.render_size(bpy.context, 1080, 1350)[1])
        self.assertEqual(rules.render_transparent(bpy.context), (False, "Transparent under Film is off, needs on"))
        self.assertEqual(rules.render_transparent(bpy.context, on=False), OK)

    def test_hidden_in_render(self):
        thing = scenes.make_box(name=THING)
        self.assertEqual(rules.hidden_in_render(bpy.context, THING), (False, '"Thing" comes out in the render'))
        thing.hide_render = True
        self.assertEqual(rules.hidden_in_render(bpy.context, THING), OK)
        thing.hide_render = False
        for setting, value in (("visible_camera", False), ("is_holdout", True)):
            setattr(thing, setting, value)
            self.assertEqual(rules.hidden_in_render(bpy.context, THING), OK, setting)
            setattr(thing, setting, not value)
        self.assertFalse(rules.hidden_in_render(bpy.context, "Wall")[0])
        self.assertEqual(rules.hidden_in_render(bpy.context, "Wall", or_gone=True), OK)
        box = bpy.data.collections.new("Box")
        self.scene.collection.children.link(box)
        self.scene.collection.objects.unlink(thing)
        box.objects.link(thing)
        box.hide_render = True
        self.assertEqual(rules.hidden_in_render(bpy.context, THING), OK)
        box.hide_render = False
        self.assertFalse(rules.hidden_in_render(bpy.context, THING)[0])
        # A collection without its tick, and one inside a collection that is off, do not render either. A closed eye does.
        line = bpy.context.view_layer.layer_collection.children["Box"]
        line.exclude = True
        self.assertEqual(rules.hidden_in_render(bpy.context, THING), OK)
        line.exclude = False
        line.hide_viewport = True
        self.assertFalse(rules.hidden_in_render(bpy.context, THING)[0])
        line.hide_viewport = False
        inner = bpy.data.collections.new("Inner")
        box.children.link(inner)
        box.objects.unlink(thing)
        inner.objects.link(thing)
        self.assertFalse(rules.hidden_in_render(bpy.context, THING)[0])
        box.hide_render = True
        self.assertEqual(rules.hidden_in_render(bpy.context, THING), OK)

    def test_saved_picture(self):
        def saved(width=8, height=6, transparent=False):
            return rules.picture_saved(bpy.context, width, height, transparent)

        self.assertEqual(saved(), (False, rules._NEVER_SAVED))
        with tempfile.TemporaryDirectory() as folder:
            bpy.ops.wm.save_as_mainfile(filepath=os.path.join(folder, "shot.blend"))
            self.assertIn("There is no .png in the folder", saved()[1])
            for name in ("Render.PNG", "notes.png"):
                with open(os.path.join(folder, name), "wb") as file:
                    file.write(b"no picture")
            self.assertIn("There is no .png in the folder", saved()[1])
            for alpha in (False, True):
                image = bpy.data.images.new("Shot", 8, 6, alpha=alpha)
                image.filepath_raw, image.file_format = os.path.join(folder, "final.png"), "PNG"
                settings = self.scene.render.image_settings
                settings.file_format, settings.color_mode = "PNG", "RGBA" if alpha else "RGB"
                image.save_render(image.filepath_raw, scene=self.scene)
                self.assertEqual(saved(), OK)
                self.assertEqual(saved(transparent=True)[0], alpha)
            self.assertEqual(saved(10, 6), (False, '"final.png" is 8 x 6, needs 10 x 6'))
            os.rename(folder, folder + "-moved")
            self.assertIn("is not there any more. Save the file again", saved()[1])
            os.rename(folder + "-moved", folder)
        scenes.reset()


if __name__ == "__main__":
    unittest.main()
