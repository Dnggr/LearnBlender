"""Tests for the pictures and UV maps that solutions/common.py exports for the site."""

import base64
import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "solutions"))

import common  # noqa: E402

RED, GREEN, BLUE = (255, 0, 0), (0, 255, 0), (0, 0, 255)


def quarters():
    """4 pixels each way: red and green in the bottom half, blue and red in the top half."""
    pixels = np.zeros((4, 4, 3), np.uint8)
    pixels[:2, :2], pixels[:2, 2:], pixels[2:, :2], pixels[2:, 2:] = RED, GREEN, BLUE, RED
    return pixels


class PictureTests(unittest.TestCase):
    def setUp(self):
        common.reset_scene()
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def refuses(self, message, action, *args, **kwargs):
        report = io.StringIO()
        with contextlib.redirect_stderr(report), self.assertRaises(SystemExit):
            action(*args, **kwargs)
        self.assertRegex(report.getvalue(), message)

    def textured(self):
        """A plane with a material that has the picture on Base Color."""
        common.write_png(self.folder / "quarters.png", quarters())
        bpy.ops.mesh.primitive_plane_add()
        plane = bpy.context.object
        material = bpy.data.materials.new("Paper")
        plane.data.materials.append(material)
        tree = material.node_tree
        node = tree.nodes.new("ShaderNodeTexImage")
        node.image = bpy.data.images.load(str(self.folder / "quarters.png"))
        shader = next(node for node in tree.nodes if node.bl_idname == "ShaderNodeBsdfPrincipled")
        tree.links.new(node.outputs["Color"], shader.inputs["Base Color"])
        return plane, material, node

    def test_a_png_file_opens_in_blender_with_the_same_pixels(self):
        path = self.folder / "quarters.png"
        self.assertTrue(common.write_png(path, quarters()))
        found = common.pixels_of(bpy.data.images.load(str(path)))
        np.testing.assert_array_equal(found, quarters())

    def test_the_same_picture_is_not_written_again(self):
        path = self.folder / "quarters.png"
        common.write_png(path, quarters())
        self.assertFalse(common.write_png(path, quarters()))
        self.assertTrue(common.write_png(path, quarters()[::-1]))
        self.assertTrue(common.write_png(path, quarters()[:, :2]))

    def test_a_small_picture_has_the_mean_of_the_pixels(self):
        small = common.picture_of(quarters(), 2)
        self.assertEqual(small["size"], 2)
        rows = [small["colors"][number] for number in base64.b64decode(small["pixels"])]
        self.assertEqual(rows, ["#FF0000", "#00FF00", "#0000FF", "#FF0000"])
        self.assertEqual(common.picture_of(quarters(), 1)["colors"], ["#804040"])

    def test_runs_say_the_same_as_pixels(self):
        wide = np.zeros((32, 32, 3), np.uint8)  # 1000 pixels of one color, so more than one run can hold
        wide[31, 8:] = 255
        for pixels, size in ((quarters(), 2), (wide, 32)):
            plain, short = common.picture_of(pixels, size), common.picture_of(pixels, size, runs=True)
            self.assertNotIn("pixels", short)
            self.assertEqual(short["colors"], plain["colors"])
            pairs = base64.b64decode(short["runs"])
            self.assertEqual(b"".join(bytes([pairs[i]]) * (pairs[i + 1] + 1) for i in range(0, len(pairs), 2)), base64.b64decode(plain["pixels"]))

    def test_a_picture_with_many_colors_gets_256_at_most(self):
        pixels = np.random.default_rng(1).integers(0, 256, (64, 64, 3), np.uint8)
        self.assertLessEqual(len(common.picture_of(pixels, 64)["colors"]), 256)

    def test_refuses_a_picture_that_does_not_fit(self):
        self.refuses("can't be made into", common.picture_of, quarters(), 3)
        self.refuses("can't be made into", common.picture_of, quarters()[:2], 2)

    def test_reads_a_material_with_an_image(self):
        plane, material, _node = self.textured()
        paint = common.paint_of(material, plane, image="paper", uv="flat")
        self.assertEqual(paint, {"image": "paper", "uv": "flat", "metallic": 0.0, "roughness": 0.5})

    def test_refuses_an_image_the_site_cannot_draw(self):
        plane, material, node = self.textured()
        self.refuses("names for the image and the map", common.paint_of, material, plane)
        node.interpolation = "Closest"
        self.refuses("interpolation", common.paint_of, material, plane, image="paper", uv="flat")
        node.interpolation = "Linear"
        node.image.colorspace_settings.name = "Non-Color"
        self.refuses("not a picture of colors", common.paint_of, material, plane, image="paper", uv="flat")
        node.image = None
        self.refuses("no image", common.paint_of, material, plane, image="paper", uv="flat")

    def export(self, **more):
        plane, material, node = self.textured()
        mesh = plane.data
        options = {
            "images": {"paper": common.picture_of(common.pixels_of(node.image), 2)},
            "uvs": {"flat": common.uvs_of(mesh)},
            "paints": {"plane": {"*": common.paint_of(material, plane, image="paper", uv="flat")}},
            **more,
        }
        common.export_build(self.folder / "build.json", mesh, {"plane": [vert.co for vert in mesh.vertices]}, {"all": [0]}, **options)
        return mesh, json.loads((self.folder / "build.json").read_text())

    def test_exports_a_picture_and_where_each_corner_lies_on_it(self):
        mesh, build = self.export()
        self.assertEqual(sorted(build["images"]), ["paper"])
        face, places = build["faces"][0], build["uvs"]["flat"][0]
        # The plane is 2 m wide, and its map fills the square.
        for corner, vertex in enumerate(face):
            at = mesh.vertices[vertex].co
            self.assertEqual(places[2 * corner : 2 * corner + 2], [(at.x + 1) / 2, (at.y + 1) / 2])

    def test_refuses_names_and_maps_that_do_not_fit(self):
        self.refuses("image paper", self.export, images={})
        self.refuses("uv flat", self.export, uvs={})
        self.refuses("a place for each corner", self.export, uvs={"flat": []})
        paper = common.picture_of(quarters(), 2)
        self.refuses("not all of the same size", self.export, images={"paper": paper, "large": common.picture_of(quarters(), 4)})


if __name__ == "__main__":
    unittest.main()
