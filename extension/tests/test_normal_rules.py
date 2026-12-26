"""Tests of the rules about a normal map: normal_map, baked_normals, and image_own and image_kept for one."""

import bpy
import numpy as np

from blearn import rules
from test_image_rules import NAME, OK, ImageCase

SIZE = 64
FLAT = (128, 128, 255)
LEFT, RIGHT = (60, 128, 230), (196, 128, 230)
# A place on the left and one on the right half of the front of the crate, which looks along -Y, and two on its edge.
POINTS = [[-0.2, -0.4, 0], [0.2, -0.4, 0], [-0.2, -0.4, 0.2], [0.2, -0.4, -0.2]]


class NormalCase(ImageCase):
    def setUp(self):
        super().setUp()
        # Each side of the cube shows the whole picture, with U along X on the front.
        front = next(face for face in self.crate.data.polygons if face.normal.y < -0.9)
        layer = self.crate.data.uv_layers.active.data
        for loop in front.loop_indices:
            at = self.crate.data.vertices[self.crate.data.loops[loop].vertex_index].co
            layer[loop].uv = (at.x / 0.8 + 0.5, at.z / 0.8 + 0.5)

    def relief(self, name="Relief", left=LEFT, right=RIGHT, space="Non-Color"):
        """A picture whose left half leans one way and whose right half leans the other way, packed."""
        image = bpy.data.images.new(name, SIZE, SIZE)
        image.colorspace_settings.name = space
        pixels = np.ones((SIZE, SIZE, 4), dtype=np.float32)
        pixels[:, : SIZE // 2, :3] = np.array(left) / 255
        pixels[:, SIZE // 2 :, :3] = np.array(right) / 255
        image.pixels.foreach_set(pixels.ravel())
        image.update()
        image.pack()
        return image

    def wired(self, image=None, through="ShaderNodeNormalMap"):
        """The material of the crate with this picture on Normal, through a node of this kind. Returns the tree and both nodes."""
        material = bpy.data.materials.new("Stone")
        self.crate.data.materials.clear()
        self.crate.data.materials.append(material)
        tree = material.node_tree
        picture = tree.nodes.new("ShaderNodeTexImage")
        picture.image = image or self.relief()
        node = tree.nodes.new(through)
        tree.links.new(picture.outputs["Color"], node.inputs["Color" if through == "ShaderNodeNormalMap" else "Height"])
        tree.links.new(node.outputs["Normal"], tree.nodes["Principled BSDF"].inputs["Normal"])
        return tree, picture, node

    def ask(self, rule, **arguments):
        found = getattr(rules, rule)(bpy.context, NAME, **arguments)
        bpy.ops.object.mode_set(mode="EDIT")
        self.assertEqual(getattr(rules, rule)(bpy.context, NAME, **arguments), found, "differs in Edit Mode")
        bpy.ops.object.mode_set(mode="OBJECT")
        return found


class NormalMapTests(NormalCase):
    def test_a_wired_normal_map_passes(self):
        self.wired()
        self.assertEqual(self.ask("normal_map"), OK)

    def test_a_reroute_on_the_way_passes(self):
        tree, picture, node = self.wired()
        dot = tree.nodes.new("NodeReroute")
        tree.links.new(picture.outputs["Color"], dot.inputs[0])
        tree.links.new(dot.outputs[0], node.inputs["Color"])
        self.assertEqual(self.ask("normal_map"), OK)

    def test_no_node(self):
        self.material(self.relief())
        self.assertEqual(self.ask("normal_map"), (False, "There is no Normal Map node in the material yet"))

    def test_no_wire_to_normal(self):
        tree, _picture, _node = self.wired()
        tree.links.remove(tree.nodes["Principled BSDF"].inputs["Normal"].links[0])
        self.fails(self.ask("normal_map"), 'no wire leads from it to Normal on "Principled BSDF"')

    def test_no_wire_to_color(self):
        tree, _picture, node = self.wired()
        tree.links.remove(node.inputs["Color"].links[0])
        self.assertEqual(self.ask("normal_map"), (False, "No Image Texture is wired to Color on the Normal Map node"))

    def test_the_picture_straight_on_normal(self):
        tree, picture, _node = self.wired()
        tree.links.new(picture.outputs["Color"], tree.nodes["Principled BSDF"].inputs["Normal"])
        self.fails(self.ask("normal_map"), "needs a Normal Map node in between")

    def test_a_bump_node(self):
        self.wired(through="ShaderNodeBump")
        self.fails(self.ask("normal_map"), 'gets its value from "Bump"')

    def test_switched_off(self):
        _tree, _picture, node = self.wired()
        node.mute = True
        self.assertEqual(self.ask("normal_map"), (False, "The Normal Map node is switched off (muted)"))

    def test_another_space(self):
        _tree, _picture, node = self.wired()
        node.space = "OBJECT"
        self.assertEqual(self.ask("normal_map"), (False, "The Normal Map node is not set to Tangent Space"))

    def test_strength(self):
        _tree, _picture, node = self.wired()
        node.inputs["Strength"].default_value = 0
        self.assertEqual(self.ask("normal_map"), (False, "Strength on the Normal Map node is 0. Set it to 1"))
        node.inputs["Strength"].default_value = 1.5
        self.assertEqual(self.ask("normal_map"), OK)

    def test_colors_in_place_of_numbers(self):
        self.wired(self.relief(space="sRGB"))
        self.assertEqual(self.ask("normal_map"), (False, 'Color Space of "Relief" is sRGB. A normal map needs Non-Color'))

    def test_no_picture_in_the_node(self):
        _tree, picture, _node = self.wired()
        picture.image = None
        self.fails(self.ask("normal_map"), "no picture in it yet")


class BakedNormalsTests(NormalCase):
    def setUp(self):
        super().setUp()
        self.wired()
        self.places = rules.normal_places(bpy.context, NAME, POINTS)

    def baked(self):
        return self.ask("baked_normals", places=self.places, source="Stone high")

    def test_its_own_numbers_pass_at_any_size(self):
        self.assertEqual([place[3] for place in self.places], ["#3C80E6", "#C480E6", "#3C80E6", "#C480E6"])
        self.assertEqual(self.baked(), OK)
        image = bpy.data.images["Relief"]
        image.scale(SIZE * 4, SIZE * 4)
        self.assertEqual(self.baked(), OK)

    def test_applied_location_and_scale(self):
        box = [[-0.4, -0.4, -0.4], [0.4, 0.4, 0.4]]
        self.assertEqual(self.ask("baked_normals", places=self.places, source="Stone high", box=box), OK)
        for vert in self.crate.data.vertices:
            vert.co = (2 * vert.co.x + 3, 2 * vert.co.y, 2 * vert.co.z + 0.4)
        self.fails(self.baked(), "at 2 of 4 places")
        self.assertEqual(self.ask("baked_normals", places=self.places, source="Stone high", box=box), OK)

    def test_applied_rotation(self):
        box = [[-0.4, -0.4, -0.4], [0.4, 0.4, 0.4]]
        for vert in self.crate.data.vertices:
            vert.co = (-vert.co.y, vert.co.x, vert.co.z)
        self.assertFalse(self.baked()[0])
        self.assertEqual(self.ask("baked_normals", places=self.places, source="Stone high", box=box), OK)

    def test_flat(self):
        self.wired(self.relief("Flat", FLAT, FLAT))
        self.assertEqual(self.baked(), (False, '"Flat" is blue everywhere, so nothing of "Stone high" is in it'))

    def test_black(self):
        self.wired(self.relief("Black", (0, 0, 0), (0, 0, 0)))
        self.assertEqual(self.baked(), (False, '"Black" is all black'))

    def test_too_far_away(self):
        self.wired(self.relief("Olive", (128, 128, 0), (128, 128, 0)))
        self.assertEqual(self.baked(), (False, '"Olive" does not reach "Stone high". Extrusion is too small'))

    def test_object_space_is_not_blamed_on_extrusion(self):
        self.wired(self.relief("Rainbow", (128, 0, 128), (128, 0, 128)))
        self.assertEqual(self.baked(), (False, '"Rainbow" does not show the details of "Stone high" at 4 of 4 places'))

    def test_the_wrong_way_round(self):
        # The mean over the front is the same as before, so only the places tell.
        self.wired(self.relief("Mirrored", RIGHT, LEFT))
        self.assertEqual(self.baked(), (False, '"Mirrored" does not show the details of "Stone high" at 4 of 4 places'))

    def test_half_of_it(self):
        self.wired(self.relief("Half", LEFT, FLAT))
        self.assertEqual(self.baked(), (False, '"Half" does not show the details of "Stone high" at 2 of 4 places'))

    def test_says_first_what_is_wrong_with_the_wires(self):
        self.material(self.relief("Loose"))
        self.assertEqual(self.baked(), (False, "There is no Normal Map node in the material yet"))


class PictureOfNormalsTests(NormalCase):
    def test_kept_and_own(self):
        _tree, picture, _node = self.wired()
        for rule in ("image_kept", "image_own"):
            self.assertEqual(self.ask(rule, use="normal"), OK)
            self.fails(self.ask(rule), "is wired to Normal, not to Base Color")
        picture.image.pixels[0] = 0.2
        picture.image.update()
        self.assertEqual(self.ask("image_kept", use="normal"), (False, 'The picture "Relief" has changes that are not saved'))

    def test_on_another_object_too(self):
        _tree, picture, _node = self.wired()
        bpy.ops.mesh.primitive_cube_add(size=1, location=(3, 0, 0))
        bpy.context.object.name = "Other"
        material = bpy.data.materials.new("Copy")
        material.node_tree.nodes.new("ShaderNodeTexImage").image = picture.image
        bpy.context.object.data.materials.append(material)
        bpy.context.view_layer.objects.active = self.crate
        self.assertEqual(self.ask("image_own", use="normal"), (False, '"Other" uses the picture "Relief" too'))
