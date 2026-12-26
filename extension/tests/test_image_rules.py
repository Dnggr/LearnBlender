"""Tests of the rules about a picture on a model: image_on_color and uv_whole_picture."""

import sys
import tempfile
import time
import unittest
from pathlib import Path

import bpy
from mathutils import Vector

import scenes
from blearn import rules

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "solutions"))

import common  # noqa: E402
import pictures  # noqa: E402

NAME = "Crate"
OK = (True, "")
SIDE = pictures.crate_side()
PICTURE = common.colors_of(SIDE)
SQUARE = ((0, 0), (1, 0), (1, 1), (0, 1))


class ImageCase(unittest.TestCase):
    def setUp(self):
        scenes.reset()
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        bpy.ops.mesh.primitive_cube_add(size=0.8)
        self.crate = bpy.context.object
        self.crate.name = NAME
        self.lay(SQUARE)

    def lay(self, corners, faces=None):
        """Give every face, or the ones with these numbers, these four places in the UV map."""
        layer = self.crate.data.uv_layers.active.data
        for face in self.crate.data.polygons:
            if faces is None or face.index in faces:
                for loop, place in zip(face.loop_indices, corners):
                    layer[loop].uv = place

    def picture(self, pixels=SIDE, name="crate.png"):
        common.write_png(self.folder / name, pixels)
        return bpy.data.images.load(str(self.folder / name))

    def material(self, image=None):
        """A new material with an Image Texture on Base Color. Returns its tree and that node."""
        material = bpy.data.materials.new("Planks")
        self.crate.data.materials.clear()
        self.crate.data.materials.append(material)
        tree = material.node_tree
        node = tree.nodes.new("ShaderNodeTexImage")
        node.image = image
        tree.links.new(node.outputs["Color"], tree.nodes["Principled BSDF"].inputs["Base Color"])
        return tree, node

    def image(self, **arguments):
        found = rules.image_on_color(bpy.context, NAME, picture=PICTURE, **arguments)
        bpy.ops.object.mode_set(mode="EDIT")
        self.assertEqual(rules.image_on_color(bpy.context, NAME, picture=PICTURE, **arguments), found, "differs in Edit Mode")
        bpy.ops.object.mode_set(mode="OBJECT")
        return found

    def whole(self):
        found = rules.uv_whole_picture(bpy.context, NAME)
        bpy.ops.object.mode_set(mode="EDIT")
        self.assertEqual(rules.uv_whole_picture(bpy.context, NAME), found, "differs in Edit Mode")
        bpy.ops.object.mode_set(mode="OBJECT")
        return found

    def fails(self, found, *words):
        ok, detail = found
        self.assertFalse(ok)
        for word in words:
            self.assertIn(word, detail)


class ImageOnColorTests(ImageCase):
    def test_the_picture_passes(self):
        self.material(self.picture())
        self.assertEqual(self.image(), OK)

    def test_the_picture_under_another_name_or_smaller_passes(self):
        for number, pixels in enumerate((SIDE, SIDE[::2, ::2], SIDE[1::4, 1::4])):
            self.material(self.picture(pixels, f"download ({number}).png"))
            self.assertEqual(self.image(), OK)

    def test_a_packed_picture_passes_without_its_file(self):
        image = self.picture()
        image.pack()
        Path(bpy.path.abspath(image.filepath)).unlink()
        image.reload()
        self.material(image)
        self.assertEqual(self.image(), OK)

    def test_another_picture_fails(self):
        for pixels in (pictures.bricks(), SIDE[::-1], SIDE[:, ::-1], SIDE // 2):
            self.material(self.picture(pixels.copy(), "bricks.png"))
            self.fails(self.image(), '"bricks', "is not the picture for this exercise")
            bpy.data.images.remove(bpy.data.images[0])

    def test_any_picture_from_a_file_passes_when_none_is_asked_for(self):
        self.material(self.picture(pictures.bricks()))
        self.assertEqual(rules.image_on_color(bpy.context, NAME), OK)

    def test_a_picture_read_as_numbers(self):
        image = self.picture()
        self.material(image)
        image.colorspace_settings.name = "Non-Color"
        self.fails(self.image(), 'Color Space of "crate.png" is Non-Color', "set Color Space to sRGB")

    def test_no_picture_yet(self):
        self.material()
        self.assertEqual(self.image(), (False, "The Image Texture has no picture in it yet"))

    def test_a_new_picture_of_blender(self):
        bpy.ops.image.new(name="Untitled")
        self.material(bpy.data.images["Untitled"])
        self.fails(self.image(), '"Untitled" is a new picture, and nothing is in it yet')

    def test_a_lost_file(self):
        image = self.picture()
        Path(bpy.path.abspath(image.filepath)).unlink()
        image.reload()
        self.material(image)
        self.assertEqual(self.image(), (False, 'Blender can\'t find the file of the picture "crate.png"'))

    def test_no_material_and_no_texture(self):
        self.fails(self.image(), "has no material")
        tree, node = self.material(self.picture())
        tree.links.clear()
        self.assertFalse(self.image()[0])
        tree.nodes.remove(node)
        self.assertFalse(self.image()[0])

    def test_a_wire_to_another_place(self):
        tree, node = self.material(self.picture())
        shader = tree.nodes["Principled BSDF"]
        tree.links.clear()
        tree.links.new(shader.outputs[0], tree.nodes["Material Output"].inputs["Surface"])
        tree.links.new(node.outputs["Color"], shader.inputs["Roughness"])
        self.fails(self.image(), "is wired to Roughness, not to Base Color")

    def test_another_texture(self):
        tree, _node = self.material()
        noise = tree.nodes.new("ShaderNodeTexNoise")
        tree.links.new(noise.outputs["Color"], tree.nodes["Principled BSDF"].inputs["Base Color"])
        self.assertEqual(self.image(), (False, 'The color comes from "Noise Texture", not from an Image Texture'))

    def test_a_muted_texture(self):
        _tree, node = self.material(self.picture())
        node.mute = True
        self.fails(self.image(), "switched off")

    def test_what_lays_the_picture(self):
        tree, node = self.material(self.picture())
        places = tree.nodes.new("ShaderNodeTexCoord")
        for output, passes in (("UV", True), ("Generated", False), ("Object", False)):
            tree.links.new(places.outputs[output], node.inputs["Vector"])
            self.assertEqual(self.image()[0], passes, output)
        mapping = tree.nodes.new("ShaderNodeMapping")
        tree.links.new(places.outputs["UV"], mapping.inputs["Vector"])
        tree.links.new(mapping.outputs["Vector"], node.inputs["Vector"])
        self.assertEqual(self.image(), OK)
        mapping.inputs["Scale"].default_value = (2, 2, 2)
        self.fails(self.image(), "A wire into Vector")

    def test_box_projection(self):
        _tree, node = self.material(self.picture())
        node.projection = "BOX"
        self.fails(self.image(), "not set to Flat")

    def test_no_uv_map(self):
        self.material(self.picture())
        self.crate.data.uv_layers.remove(self.crate.data.uv_layers[0])
        self.fails(self.image(), "has no UV map yet")

    def test_no_object(self):
        self.assertFalse(rules.image_on_color(bpy.context, "Box", picture=PICTURE)[0])

    def test_a_huge_picture_is_not_read(self):
        bpy.ops.image.new(name="Huge", width=8192, height=8192)
        started = time.perf_counter()
        self.assertFalse(rules._shows(bpy.data.images["Huge"], PICTURE))
        self.assertLess(time.perf_counter() - started, 0.5)


class WholePictureTests(ImageCase):
    def test_the_whole_picture_on_every_side(self):
        self.assertEqual(self.whole(), OK)

    def test_turned_mirrored_and_moved_by_whole_squares(self):
        self.lay((*SQUARE[1:], SQUARE[0]), (0, 1))
        self.lay(SQUARE[::-1], (2,))
        self.lay([(x + 1, y - 2) for x, y in SQUARE], (3,))
        self.assertEqual(self.whole(), OK)

    def test_the_map_of_the_render_counts(self):
        tree, node = self.material(self.picture())
        maps = self.crate.data.uv_layers
        first = maps.active.name
        maps.new(name="Second")
        maps.active = maps["Second"]
        self.lay(((0, 0), (0.5, 0), (0.5, 0.5), (0, 0.5)))
        self.assertEqual(self.whole(), OK)
        maps["Second"].active_render = True
        self.fails(self.whole(), "6 of 6 sides show only a part of the picture")
        self.assertNotIn("A render uses", self.whole()[1])
        maps.active = maps[first]
        self.fails(self.whole(), f'A render uses the UV map "Second", and you work on "{first}"', f'click the camera beside "{first}"')
        # A UV Map node goes before the camera.
        named = tree.nodes.new("ShaderNodeUVMap")
        tree.links.new(named.outputs["UV"], node.inputs["Vector"])
        named.uv_map = first
        self.assertEqual(self.whole(), OK)
        named.uv_map = "Gone"
        self.assertEqual(self.whole(), (False, 'The UV Map node asks for "Gone", and "Crate" has no UV map with that name'))

    def test_a_part_of_the_picture(self):
        self.lay([(x * 0.8, y * 0.8) for x, y in SQUARE])
        self.assertEqual(self.whole(), (False, "6 of 6 sides show only a part of the picture"))

    def test_several_copies(self):
        self.lay([(x * 2, y) for x, y in SQUARE], (4, 5))
        self.assertEqual(self.whole(), (False, "2 of 6 sides show more than one copy of the picture"))

    def test_moved_by_half(self):
        self.lay([(x + 0.5, y) for x, y in SQUARE], (1,))
        self.assertEqual(self.whole(), (False, "1 of 6 sides do not show the whole picture once"))

    def test_one_point(self):
        self.lay([(0, 0)] * 4)
        self.assertEqual(self.whole(), (False, "6 of 6 sides show only one color of the picture"))

    def test_corners_in_the_wrong_order(self):
        self.lay((SQUARE[0], SQUARE[2], SQUARE[1], SQUARE[3]), (0,))
        self.assertFalse(self.whole()[0])

    def test_a_cut_side(self):
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.mesh.subdivide()
        bpy.ops.object.mode_set(mode="OBJECT")
        self.assertEqual(self.whole(), (False, "24 of 24 sides show only a part of the picture"))

    def test_the_operators_of_blender(self):
        window = bpy.context.window_manager.windows[0]
        area = next(area for area in window.screen.areas if area.type == "VIEW_3D")
        region = next(region for region in area.regions if region.type == "WINDOW")
        for operator, options, passes in (("reset", {}, True), ("cube_project", {}, True), ("cube_project", {"cube_size": 1}, False), ("smart_project", {}, False)):
            bpy.ops.object.mode_set(mode="EDIT")
            bpy.ops.mesh.select_all(action="SELECT")
            with bpy.context.temp_override(window=window, area=area, region=region):
                getattr(bpy.ops.uv, operator)(**options)
            bpy.ops.object.mode_set(mode="OBJECT")
            self.assertEqual(self.whole()[0], passes, f"{operator} {options}")

    def test_no_uv_map(self):
        self.crate.data.uv_layers.remove(self.crate.data.uv_layers[0])
        self.fails(self.whole(), "has no UV map yet")
