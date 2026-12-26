"""Tests of the rules about pictures for a game engine."""

import os
import tempfile
import time
import unittest
from pathlib import Path

import bpy
import numpy
from mathutils import Matrix

import scenes
from blearn import checker, texture_export_rules

SIDE = 64
IRON, WOOD, BOTTOM = (0.8, 0.8, 0.9), (0.6, 0.4, 0.2), (0.1, 0.1, 0.1)
# A square of one meter whose map is the whole picture: iron on the left and wood on the right.
AT = {"iron": [[-0.25, 0, 0], [-0.3, 0.2, 0]], "wood": [[0.25, 0, 0], [0.3, -0.2, 0]]}
COLORS = {"iron": {"at": AT["iron"], "colors": ["#CCCCE6"]}, "wood": {"at": AT["wood"], "colors": ["#996633"]}}
PACKED = {"iron": {"at": AT["iron"], "metallic": 1, "smoothness": 0.7}, "wood": {"at": AT["wood"], "metallic": 0, "smoothness": 0.2}}


class TextureExportRuleTests(unittest.TestCase):
    def setUp(self):
        scenes.reset()
        bpy.ops.mesh.primitive_plane_add(size=1)
        bpy.context.object.name = "Board"
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.place = Path(self.folder.name)
        bpy.ops.wm.save_as_mainfile(filepath=str(self.place / "board.blend"))

    def write(self, left, right, name="a.png", side=SIDE, kind="PNG"):
        """A picture with one color on each half, or an array of numbers for each."""
        numbers = numpy.ones((side, side, 4), dtype=numpy.float32)
        numbers[:, : side // 2, : len(left)] = left
        numbers[:, side // 2 :, : len(right)] = right
        self.write_numbers(numbers, name, kind)

    def write_numbers(self, numbers, name="a.png", kind="PNG"):
        image = bpy.data.images.new("Made", numbers.shape[1], numbers.shape[0], alpha=True)
        image.colorspace_settings.name, image.alpha_mode = "Non-Color", "CHANNEL_PACKED"
        image.pixels.foreach_set(numbers.astype(numpy.float32).ravel())
        image.filepath_raw, image.file_format = str(self.place / name), kind
        image.save()
        bpy.data.images.remove(image)

    def check(self, rule, expected, **settings):
        """Runs a rule. `expected` is a piece of its sentence, or "" when it must pass."""
        ok, detail = texture_export_rules.TEXTURE_EXPORT_RULES[rule](bpy.context, "a.png", "Board", least=SIDE, **settings)
        self.assertEqual(ok, not expected, detail)
        self.assertIn(expected, detail)

    def colors(self, expected=""):
        self.check("picture_colors", expected, parts=COLORS)

    def packed(self, expected=""):
        self.check("picture_packed", expected, parts=PACKED)

    def test_colors_right(self):
        self.write(IRON, WOOD)
        self.colors()

    def test_the_origin_is_somewhere_else(self):
        """As after Ctrl + A > Location, or with the origin in the middle."""
        self.write(IRON, WOOD)
        bpy.data.objects["Board"].data.transform(Matrix.Translation((1.3, 0.2, -0.4)))
        self.colors()

    def test_colors_between_two(self):
        self.write(IRON, WOOD)
        parts = {"wood": {"at": AT["wood"], "colors": ["#4D3319", "#E6994D"]}}
        self.check("picture_colors", "", parts=parts)
        self.check("picture_colors", "on the wood, needs about #4D3319 to #66401A", parts={"wood": {"at": AT["wood"], "colors": ["#4D3319", "#66401A"]}})

    def test_colors_wrong(self):
        self.write(WOOD, IRON)
        self.colors('"a.png" is #996633 on the iron, needs about #CCCCE6')

    def test_colors_black(self):
        self.write((0, 0, 0), WOOD)
        self.colors("is black on the iron")

    def test_colors_baked_as_a_normal_map(self):
        self.write((0.5, 0.5, 1), (0.5, 0.5, 1))
        self.colors("light blue like a normal map on the iron. Set Bake Type to Combined")

    def test_newer_copy_with_a_number(self):
        self.write(WOOD, IRON)
        os.utime(self.place / "a.png", (1, 1))
        self.write(IRON, WOOD, "a.001.png")
        self.colors('on the iron, needs about #CCCCE6. But "a.001.png" is newer: save that picture again, with the name "a.png"')
        # Not when the file itself is the newer one, and not when it is right.
        os.utime(self.place / "a.001.png", (0, 0))
        ok, detail = texture_export_rules.TEXTURE_EXPORT_RULES["picture_colors"](bpy.context, "a.png", "Board", parts=COLORS, least=SIDE)
        self.assertEqual((ok, "newer" in detail), (False, False))
        self.write(IRON, WOOD)
        self.write(WOOD, IRON, "a.002.png")
        self.colors()

    def test_only_a_copy(self):
        self.write(IRON, WOOD, "a.001.png")
        self.colors('But "a.001.png" is newer')

    def test_no_file(self):
        self.colors('"a.png"')

    def test_never_saved(self):
        scenes.reset()
        self.colors("never saved")

    def test_no_object(self):
        self.write(IRON, WOOD)
        bpy.data.objects["Board"].name = "Plank"
        self.colors('No object named "Board"')

    def test_no_map(self):
        self.write(IRON, WOOD)
        mesh = bpy.data.objects["Board"].data
        mesh.uv_layers.remove(mesh.uv_layers[0])
        self.colors("has no UV map yet")

    def test_too_small(self):
        self.write(IRON, WOOD, side=32)
        self.colors('"a.png" is 32 x 32, needs 64 x 64 or more')

    def test_not_a_png_inside(self):
        self.write(IRON, WOOD, kind="JPEG")
        self.colors("is no .png inside")

    def test_half_a_file(self):
        self.write(IRON, WOOD)
        file = self.place / "a.png"
        file.write_bytes(file.read_bytes()[:40])
        self.colors('"a.png"')

    def test_changed_file_is_read_again(self):
        self.write(WOOD, IRON)
        self.colors("on the iron")
        self.write(IRON, WOOD)
        self.colors()

    def test_nothing_comes_into_the_file(self):
        self.write(IRON, WOOD)
        before = len(bpy.data.images)
        self.colors()
        self.assertEqual(len(bpy.data.images), before)

    def test_a_face_without_an_area(self):
        self.write(IRON, IRON)
        board = bpy.data.objects["Board"]
        for vert in board.data.vertices:
            vert.co.y = 0
        self.check("picture_colors", "", parts={"iron": {"at": [[-0.5, 0, 0]], "colors": ["#CCCCE6"]}})

    def test_a_large_model_is_fast(self):
        self.write(IRON, WOOD)
        bpy.data.objects.remove(bpy.data.objects["Board"])
        bpy.ops.mesh.primitive_grid_add(x_subdivisions=250, y_subdivisions=250, size=1)
        bpy.context.object.name = "Board"
        parts = {"iron": {"at": [[-0.4 + number / 400, 0.2, 0] for number in range(120)], "colors": ["#CCCCE6"]}}
        start = time.perf_counter()
        self.check("picture_colors", "", parts=parts)
        self.assertLess(time.perf_counter() - start, 3)

    def test_edit_mode(self):
        self.write(IRON, WOOD)
        bpy.ops.object.mode_set(mode="EDIT")
        self.colors()

    def test_packed_right(self):
        self.write((1, 1, 1, 0.7), (0, 0, 0, 0.2))
        self.packed()

    def test_packed_colors_stay_under_a_low_alpha(self):
        self.write((1, 1, 1, 0.68), (0.05, 0.05, 0.05, 0.22))
        self.packed()

    def test_packed_wrong(self):
        for left, right, expected in (
            ((1, 1, 1), (0, 0, 0), "its alpha is 1 everywhere"),
            ((0, 0, 0, 0), (0, 0, 0, 0), "is empty"),
            ((1, 1, 1, 0.3), (0, 0, 0, 0.8), "is Roughness and not Smoothness"),
            ((0.7, 0.7, 0.7, 0.7), (0, 0, 0, 0.2), "tick at 32-bit Float"),
            ((0.4, 0.4, 0.4, 0.7), (0, 0, 0, 0.2), "Metallic is 0.40 on the iron, needs 1.00"),
            ((1, 1, 1, 0.7), (1, 1, 1, 0.2), "Metallic is 1.00 on the wood, needs 0.00"),
            ((1, 1, 1, 0.5), (0, 0, 0, 0.2), "is 0.50 on the iron, needs 0.70"),
            ((0.8, 0.8, 1, 0.7), (0, 0, 0, 0.2), "Metallic is a gray"),
        ):
            with self.subTest(expected):
                self.write(left, right)
                self.packed(expected)

    def test_normals(self):
        waves = numpy.sin(numpy.arange(SIDE) * 0.8) * 0.1
        numbers = numpy.ones((SIDE, SIDE, 4))
        numbers[:, :, 0], numbers[:, :, 1] = 0.5 + waves[None], 0.5
        self.write_numbers(numbers)
        self.check("picture_normals", "")
        for change, expected in (
            (lambda made: numpy.where(made <= 0.0031308, made * 12.92, 1.055 * made ** (1 / 2.4) - 0.055), "too pale"),
            (lambda made: made * (0, 0, 0, 1) + (0.5, 0.5, 1, 0), "the same blue everywhere"),
            (lambda made: made * (0.2, 1, 0.3, 1), "a normal map is light blue"),
        ):
            with self.subTest(expected):
                self.write_numbers(change(numbers))
                self.check("picture_normals", expected)

    def test_in_a_lesson(self):
        """The label, the detail and the advice come out as the add-on shows them."""
        lesson = {"checks": [{"rule": "picture_colors", "label": "Colors", "file": "a.png", "name": "Board", "least": SIDE, "parts": COLORS, "hint": "Bake again."}]}
        result = checker.run_checks(bpy.context, lesson)[0]
        self.assertEqual((result["ok"], result["hint"]), (False, "Bake again."))


if __name__ == "__main__":
    unittest.main()
