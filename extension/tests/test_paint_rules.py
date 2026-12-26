"""Tests of the rules about a painted picture: image_own, image_kept and painted_colors."""

import bpy
import numpy as np

from blearn import rules
from test_image_rules import OK, ImageCase, NAME, SIDE

BLUE, GOLD = (30, 80, 140), (225, 175, 65)
SIZE = 64


class PaintCase(ImageCase):
    def new(self, *paint, name="Paint"):
        """A new picture in Blender with these (rows, columns, color) painted on blue, on the crate."""
        bpy.ops.image.new(name=name, width=SIZE, height=SIZE)
        image = bpy.data.images[name]
        self.material(image)
        pixels = np.ones((SIZE, SIZE, 4), dtype=np.float32)
        pixels[:, :, :3] = np.array(BLUE) / 255
        for rows, columns, color in paint:
            pixels[rows, columns, :3] = np.array(color) / 255
        image.pixels.foreach_set(pixels.ravel())
        image.update()
        return image

    def ask(self, rule, **arguments):
        found = getattr(rules, rule)(bpy.context, NAME, **arguments)
        bpy.ops.object.mode_set(mode="EDIT")
        self.assertEqual(getattr(rules, rule)(bpy.context, NAME, **arguments), found, "differs in Edit Mode")
        bpy.ops.object.mode_set(mode="OBJECT")
        return found


class PaintedColorsTests(PaintCase):
    def test_two_colors_pass(self):
        self.new((slice(0, 16), slice(None), GOLD))
        self.assertEqual(self.ask("painted_colors"), OK)

    def test_one_color(self):
        self.new()
        self.assertEqual(self.ask("painted_colors"), (False, '"Crate" has only one color'))

    def test_a_dot(self):
        self.new((slice(0, 8), slice(0, 8), GOLD))
        self.fails(self.ask("painted_colors"), "One color covers 98%", "must cover 5% or more")

    def test_two_shades_of_one_color_are_one(self):
        self.new((slice(0, 32), slice(None), (40, 90, 150)))
        self.fails(self.ask("painted_colors"), "has only one color")

    def test_three_colors_asked_for(self):
        self.new((slice(0, 16), slice(None), GOLD))
        self.assertEqual(self.ask("painted_colors", colors=3), (False, '"Crate" has 2 colors that cover 5% or more of it, needs 3'))
        self.new((slice(0, 16), slice(None), GOLD), (slice(16, 32), slice(None), (250, 250, 250)), name="More")
        self.assertEqual(self.ask("painted_colors", colors=3), OK)

    def test_paint_beside_the_faces_does_not_count(self):
        self.new((slice(32, 64), slice(None), GOLD))
        self.lay(((0, 0), (1, 0), (1, 0.45), (0, 0.45)))
        self.fails(self.ask("painted_colors"), "has only one color")

    def test_faces_count_by_their_area_on_the_model(self):
        # Five of the six sides lie on the gold part, however small it is in the picture.
        self.new((slice(0, 8), slice(None), GOLD))
        self.lay(((0, 0), (1, 0), (1, 0.12), (0, 0.12)), range(5))
        self.lay(((0, 0.5), (1, 0.5), (1, 1), (0, 1)), (5,))
        self.assertEqual(self.ask("painted_colors", at_least=0.15), OK)
        self.fails(self.ask("painted_colors", at_least=0.2), "One color covers 83%")

    def test_a_picture_from_a_file(self):
        self.material(self.picture(SIDE))
        self.assertTrue(self.ask("painted_colors")[0])


class BakedColorsTests(PaintCase):
    def test_its_own_colors_pass_at_any_size(self):
        image = self.new((slice(0, 16), slice(None), GOLD))
        colors = rules.surface_colors(bpy.context, NAME)
        self.assertEqual(len(colors), 16)
        self.assertEqual(self.ask("baked_colors", colors=colors), OK)
        image.scale(SIZE * 2, SIZE * 2)
        self.assertEqual(self.ask("baked_colors", colors=colors), OK)

    def test_what_is_beside_the_faces_does_not_count(self):
        self.new((slice(32, 64), slice(None), GOLD))
        self.lay(((0, 0), (1, 0), (1, 0.45), (0, 0.45)))
        self.assertEqual(self.ask("baked_colors", colors=["#1E508C"] * 16), OK)

    def test_other_colors(self):
        self.new()
        self.assertEqual(self.ask("baked_colors", colors=["#808080"] * 16), (False, '"Paint" has other colors than the material that was baked'))

    def test_black(self):
        self.new((slice(None), slice(None), (0, 0, 0)))
        self.assertEqual(self.ask("baked_colors", colors=["#808080"] * 16), (False, '"Paint" is all black'))

    def test_no_picture(self):
        with self.assertRaises(ValueError):
            rules.surface_colors(bpy.context, NAME)


class ImageOwnTests(PaintCase):
    def test_own(self):
        self.new()
        self.assertEqual(self.ask("image_own"), OK)

    def test_shared_with_another_object(self):
        image = self.new()
        bpy.ops.mesh.primitive_cube_add()
        bpy.context.object.name = "Box"
        bpy.context.object.data.materials.append(self.crate.active_material)
        bpy.context.view_layer.objects.active = self.crate
        self.assertEqual(self.ask("image_own"), (False, '"Box" uses the picture "Paint" too'))
        bpy.data.objects["Box"].data.materials.clear()
        self.assertEqual(self.ask("image_own"), OK)
        other = bpy.data.materials.new("Other")
        other.node_tree.nodes.new("ShaderNodeTexImage").image = image
        bpy.data.objects["Box"].data.materials.append(other)
        self.fails(self.ask("image_own"), '"Box" uses')

    def test_a_copy_of_the_object_may_have_it(self):
        self.new()
        for mesh in (self.crate.data, self.crate.data.copy()):
            copy = self.crate.copy()
            copy.data = mesh
            copy.location.x += 3
            bpy.context.scene.collection.objects.link(copy)
        self.assertEqual(self.ask("image_own"), OK)

    def test_its_size(self):
        self.new()
        self.assertEqual(self.ask("image_own", size=SIZE), OK)
        self.assertEqual(self.ask("image_own", size=SIZE * 2), (False, '"Paint" is 64 by 64 pixels, needs 128 by 128 or more'))


class ImageKeptTests(PaintCase):
    def test_only_packed_will_do(self):
        image = self.picture(SIDE)
        self.material(image)
        self.assertEqual(self.ask("image_kept"), OK)
        self.assertEqual(self.ask("image_kept", packed=True), (False, 'The picture "crate.png" is not packed into the Blender file'))
        image.pack()
        self.assertEqual(self.ask("image_kept", packed=True), OK)

    def test_painted_then_packed_then_painted(self):
        image = self.new()
        self.assertEqual(self.ask("image_kept"), (False, 'The picture "Paint" has changes that are not saved'))
        image.pack()
        self.assertEqual(self.ask("image_kept"), OK)
        image.pixels[0] = 0.5
        self.fails(self.ask("image_kept"), "not saved")

    def test_a_file_of_its_own(self):
        image = self.new()
        image.filepath_raw, image.file_format = str(self.folder / "paint.png"), "PNG"
        image.save()
        self.assertEqual(self.ask("image_kept"), OK)
        (self.folder / "paint.png").unlink()
        self.assertEqual(self.ask("image_kept"), (False, 'The picture "Paint" is not saved'))

    def test_nothing_painted(self):
        bpy.ops.image.new(name="Untitled")
        self.material(bpy.data.images["Untitled"])
        for rule in ("image_kept", "image_own", "painted_colors"):
            self.fails(self.ask(rule), "nothing is in it yet")
