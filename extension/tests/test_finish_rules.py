"""Tests of the rules of the last lesson: several rules in one check, paint with light and dark, and the place and the picture."""

import math
import tempfile
import unittest
from pathlib import Path

import bmesh
import bpy
import numpy as np
import scenes
from blearn import checker, finish_rules

BONES = ("Low", "Middle", "High")


def tower(name="Fighter", at=(0, 0, 0)):
    """Three boxes on each other, 1.8 m high. Each has a third of the picture from left to right, and the map of its sides runs up."""
    bm = bmesh.new()
    layer = bm.loops.layers.uv.new("UVMap")
    for part in range(3):
        made = bmesh.ops.create_cube(bm, size=1)["verts"]
        bmesh.ops.scale(bm, vec=(0.4, 0.3, 0.6), verts=made)
        bmesh.ops.translate(bm, vec=(0, 0, 0.3 + 0.6 * part), verts=made)
        for face in {face for vert in made for face in vert.link_faces}:
            for loop in face.loops:
                place = loop.vert.co
                loop[layer].uv = ((part + 0.1 + 0.8 * (place.x + place.y + 0.35) / 0.7) / 3, 0.05 + 0.9 * (place.z - 0.6 * part) / 0.6)
    return scenes._placed(bm, name, at)


def paint(obj, *columns, size=96):
    """A picture on the tower: for each of its boxes the colors from the bottom to the top."""
    pixels = np.ones((size, size, 4), dtype=np.float32)
    for part, colors in enumerate(columns):
        for number, color in enumerate(colors):
            rows = slice(size * number // len(colors), size * (number + 1) // len(colors))
            pixels[rows, size * part // 3 : size * (part + 1) // 3, :3] = color
    image = bpy.data.images.new("Paint", size, size)
    image.pixels.foreach_set(pixels.ravel())
    material = bpy.data.materials.new("Paint")
    node = material.node_tree.nodes.new("ShaderNodeTexImage")
    node.image = image
    material.node_tree.links.new(node.outputs["Color"], material.node_tree.nodes["Principled BSDF"].inputs["Base Color"])
    obj.data.materials.clear()
    obj.data.materials.append(material)
    return image


def wall(name, size, at):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1)
    bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    return scenes._placed(bm, name, at)


def on_bones(obj):
    """A rig with a bone in each box of the tower, and the tower follows it. No bone holds a point yet."""
    armature = bpy.data.armatures.new("Rig")
    rig = bpy.data.objects.new("Rig", armature)
    bpy.context.scene.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    for number, name in enumerate(BONES):
        bone = armature.edit_bones.new(name)
        bone.head, bone.tail = (0, 0, 0.6 * number), (0, 0, 0.6 * number + 0.5)
    bpy.ops.object.mode_set(mode="OBJECT")
    obj.parent = rig
    obj.modifiers.new("Armature", "ARMATURE").object = rig
    return armature


def hold(obj):
    """Each bone holds its own box."""
    for number, name in enumerate(BONES):
        obj.vertex_groups.new(name=name).add([vert.index for vert in obj.data.vertices if number <= vert.co.z / 0.61 <= number + 1], 1, "REPLACE")


RED, DARK, LIGHT, BLUE = (0.6, 0.2, 0.15), (0.4, 0.13, 0.1), (0.8, 0.3, 0.22), (0.15, 0.2, 0.6)


class FinishRuleTests(unittest.TestCase):
    def setUp(self):
        scenes.reset()

    def result(self, rule, **args):
        bpy.context.view_layer.update()
        return checker.check_now(bpy.context, {"rule": rule, **args})

    def good(self, rule, **args):
        self.assertEqual(self.result(rule, **args)[:2], (True, ""))

    def bad(self, words, rule, **args):
        ok, detail = self.result(rule, **args)[:2]
        self.assertFalse(ok)
        self.assertIn(words, detail)

    def test_light_and_dark(self):
        obj = tower()
        for colors in ((RED, DARK), (RED, LIGHT), (RED, RED, RED, DARK)):
            paint(obj, colors, colors, colors)
            self.good("shaded", name="Fighter")
        # Another color is no shade, and each part counts alone.
        for low, words in ((RED,), "lowest"), ((RED, BLUE), "lowest"), ((RED, tuple(value * 0.97 for value in RED)), "lowest"):
            paint(obj, low, (RED, DARK), (RED, DARK))
            self.bad(f"The {words} third is still flat", "shaded", name="Fighter")
        paint(obj, (RED, DARK), (RED, DARK), (BLUE,))
        self.bad("The highest third is still flat", "shaded", name="Fighter")

    def test_gray_and_black_paint(self):
        obj = tower()
        gray, dark, black = (0.5, 0.52, 0.55), (0.3, 0.31, 0.33), (0.05, 0.05, 0.06)
        paint(obj, (gray, dark), (black, dark), (dark, black))
        self.good("shaded", name="Fighter")
        paint(obj, (RED, DARK), (black,), (RED, DARK))
        self.bad("The middle third is still flat", "shaded", name="Fighter")

    def test_paint_that_is_not_there(self):
        tower()
        self.bad("", "shaded", name="Fighter")
        self.bad('No object named "Knight"', "shaded", name="Knight")

    def test_all_of_shows_the_first_fault_with_its_own_hint(self):
        obj = tower()
        obj.scale = (2, 2, 2)
        check = {"rule": "all_of", "label": "x", "hint": "all", "name": "Fighter", "parts": [
            {"rule": "scale_applied", "hint": "Apply it"}, {"rule": "triangles_at_most", "count": 10, "hint": "Fewer"}, {"rule": "object_exists", "name": "Knight"},
        ]}  # fmt: skip
        bpy.context.view_layer.update()
        self.assertEqual(finish_rules.at_fault(bpy.context, check)["hint"], "Apply it")
        self.assertIn("Scale", checker.check_now(bpy.context, check)[1])
        obj.scale = (1, 1, 1)
        bpy.context.view_layer.update()
        self.assertEqual(finish_rules.at_fault(bpy.context, check)["hint"], "Fewer")
        check["parts"][1]["count"] = 100
        # A part without a hint has the one of the whole check.
        self.assertEqual(finish_rules.at_fault(bpy.context, check)["hint"], "all")
        scenes._placed(bmesh.new(), "Knight", (0, 0, 0))
        bpy.context.view_layer.update()
        self.assertTrue(checker.check_now(bpy.context, check)[0])

    def test_bones_that_hold_nothing(self):
        obj = tower()
        armature = on_bones(obj)
        self.bad("0 bones move", "bones_used", rig="Rig", name="Fighter", least=3)
        hold(obj)
        self.good("bones_used", rig="Rig", name="Fighter", least=3)
        armature.bones["High"].use_deform = False
        self.bad("Only 2 bones move", "bones_used", rig="Rig", name="Fighter", least=3)
        self.bad("No armature named", "bones_used", rig="Bones", name="Fighter", least=3)

    def test_the_body_in_the_file_is_the_one_here(self):
        obj = tower()
        on_bones(obj)
        with tempfile.TemporaryDirectory(prefix="blearn-") as folder:
            bpy.ops.wm.save_as_mainfile(filepath=str(Path(folder) / "fighter.blend"))

            def export():
                bpy.ops.export_scene.fbx(filepath=str(Path(folder) / "fighter.fbx"), apply_scale_options="FBX_SCALE_ALL", add_leaf_bones=False)

            same = {"rule": "fbx_same_body", "file": "fighter.fbx", "name": "Fighter"}
            export()
            self.bad('24 points of "Fighter" follow no bone in "fighter.fbx"', **same)
            hold(obj)
            self.bad('24 points of "Fighter" follow no bone in "fighter.fbx"', **same)
            export()
            self.good(**same)
            # A part of the body moves, and its size stays.
            inside = next(vert for vert in obj.data.vertices if abs(vert.co.z - max(v.co.z for v in obj.data.vertices)) > 0.1 and vert.co.z > 0.1)
            inside.co.z += 0.05
            self.bad('"Fighter" has another shape in "fighter.fbx" than now', **same)
            inside.co.z -= 0.05
            self.good(**same)
            # A second map is for something else.
            obj.data.uv_layers.new(name="Second")
            export()
            self.good(**same)
            for corner in obj.data.uv_layers[0].data:
                corner.uv.x = 1 - corner.uv.x
            self.bad('"Fighter" has another UV map in "fighter.fbx" than now', **same)
            export()
            self.good(**same)
            for name in ("Second", "UVMap"):
                obj.data.uv_layers.remove(obj.data.uv_layers[name])
            export()
            obj.data.uv_layers.new(name="UVMap")
            self.bad('"Fighter" has another UV map in "fighter.fbx" than now', **same)

    def test_the_place(self):
        obj = tower()
        self.bad("There is no ground", "stands_in_arena", name="Fighter")
        ground = wall("Sand", (20, 20, 1), (0, 0, -0.5))
        self.bad("close 0% of the way", "stands_in_arena", name="Fighter")
        for number in range(8):
            angle = math.tau * number / 8
            wall(f"Pillar {number}", (2, 2, 4), (6 * math.cos(angle), 6 * math.sin(angle), 2))
        self.good("stands_in_arena", name="Fighter")
        obj.location.z = 0.2
        self.bad('hangs 20 cm above "Sand"', "stands_in_arena", name="Fighter")
        obj.location.z = -0.2
        self.bad('stands 20 cm deep in "Sand"', "stands_in_arena", name="Fighter")
        obj.location.z = 0
        # What a render leaves out is no place.
        ground.hide_render = True
        self.bad("There is no ground", "stands_in_arena", name="Fighter")

    def test_the_picture(self):
        self.bad("", "still_picture", long=100)
        with tempfile.TemporaryDirectory(prefix="blearn-") as folder:
            bpy.ops.wm.save_as_mainfile(filepath=str(Path(folder) / "show.blend"))
            self.bad("no rendered .png", "still_picture", long=100)

            def save(name, *size):
                image = bpy.data.images.new(name, *size)
                image.filepath_raw, image.file_format = str(Path(folder) / f"{name}.png"), "PNG"
                image.save()
                return image

            image = save("Small", 60, 40)
            bpy.data.images.remove(image)
            self.bad('"Small.png" is 60 x 40 pixels, and one side needs 100 or more', "still_picture", long=100)
            used = save("Paint", 200, 200)
            used.use_fake_user = True
            self.bad("Small.png", "still_picture", long=100)
            bpy.data.images.remove(save("Tall", 80, 120))
            self.good("still_picture", long=100)


if __name__ == "__main__":
    unittest.main()
