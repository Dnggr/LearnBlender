"""Tests of the rules about one picture of colors for many objects."""

import unittest

import bmesh
import bpy
import numpy
from mathutils import Matrix

import scenes
from blearn import checker

ROW = ["#C80000", "#00C800", "#0000C8", "#C8C800"]
PICTURE = ROW + ["#646464", "#C86400", "#6400C8", "#00C8C8"] + ROW[::-1] + ["#FFFFFF", "#323232", "#96C864", "#6496C8"]


def palette_image(colors=PICTURE, size=16):
    image = bpy.data.images.new("palette.png", size, size)
    # Blender keeps the pixels of a picture with 8 bits as they are in the file.
    values = numpy.array([[int(code[at : at + 2], 16) / 255 for at in (1, 3, 5)] + [1.0] for code in colors]).reshape(4, 4, 4)
    image.pixels.foreach_set(values.repeat(size // 4, axis=0).repeat(size // 4, axis=1).astype(numpy.float32).ravel())
    image.update()
    return image


def palette_material(name="Palette", image=None):
    material = bpy.data.materials.new(name)
    tree = material.node_tree
    node = tree.nodes.new("ShaderNodeTexImage")
    node.image = image or palette_image()
    tree.links.new(node.outputs["Color"], tree.nodes["Principled BSDF"].inputs["Base Color"])
    return material


def prop(name, material, squares):
    """A box whose six faces lie on these squares of the palette, each as a point in the middle."""
    box = scenes.make_box(name=name)
    if material:
        box.data.materials.append(material)
    layer = (box.data.uv_layers.active or box.data.uv_layers.new()).data
    for face, (column, row) in zip(box.data.polygons, squares):
        for loop in face.loop_indices:
            layer[loop].uv = ((column + 0.5) / 4, (row + 0.5) / 4)
    return box


FOUR = [(0, 0), (1, 0), (2, 0), (3, 0), (0, 0), (1, 0)]


def add_to(uv, by):
    for value in uv:
        value.uv = (value.uv[0] + by[0], value.uv[1] + by[1])


class PaletteRuleTests(unittest.TestCase):
    def setUp(self):
        scenes.reset()
        self.material = palette_material()
        self.well = prop("Well", self.material, FOUR)
        self.bucket = prop("Bucket", self.material, [(1, 2)] * 6)

    def check(self, rule, words=None, place=None, **arguments):
        """In Object Mode and in Edit Mode. `words` is None when it must pass."""
        for mode in ("OBJECT", "EDIT"):
            bpy.context.view_layer.objects.active = self.well
            self.well.select_set(True)
            bpy.ops.object.mode_set(mode=mode)
            before = [tuple(loop.uv) for loop in self.well.data.uv_layers.active.data] if mode == "OBJECT" and self.well.data.uv_layers else None
            ok, detail, where = checker.check_now(bpy.context, {"rule": rule, "label": "", **arguments})
            self.assertEqual(ok, words is None, detail)
            if words is not None:
                self.assertIn(words, detail)
            if place is not None:
                self.assertEqual((where.kind, len(where.parts) or where.objects), place)
            if before:
                self.assertEqual(before, [tuple(loop.uv) for loop in self.well.data.uv_layers.active.data])
            bpy.ops.object.mode_set(mode="OBJECT")

    def one(self, words=None, place=None):
        self.check("one_palette", words, place, names=["Well", "Bucket"], picture=PICTURE)

    def squares(self, words=None, place=None):
        self.check("palette_squares", words, place, name="Well")

    def corners(self, face):
        layer = self.well.data.uv_layers.active.data
        return [layer[loop] for loop in self.well.data.polygons[face].loop_indices]

    def test_one_material(self):
        self.one()
        # A second slot that no face uses costs a game nothing that matters.
        self.well.data.materials.append(bpy.data.materials.new("Spare"))
        self.one()
        self.well.data.polygons[0].material_index = 1
        self.one('"Well" uses 2 materials, needs 1', ("FACE", 1))
        self.well.data.materials[1] = None
        self.one('"Well" uses an empty material slot too', ("FACE", 1))

    def test_a_material_of_its_own(self):
        self.bucket.data.materials[0] = palette_material("Mine", self.material.node_tree.nodes["Image Texture"].image)
        self.one('"Bucket" has the material "Mine", and "Well" has "Palette"', ("OBJECT", ("Bucket",)))

    def test_no_material_and_no_picture(self):
        self.bucket.data.materials.clear()
        self.one('"Bucket" has no material yet', ("OBJECT", ("Bucket",)))
        self.bucket.data.materials.append(self.material)
        tree = self.material.node_tree
        tree.links.remove(tree.nodes["Principled BSDF"].inputs["Base Color"].links[0])
        self.one("no wire leads from it to Base Color")

    def test_another_picture(self):
        self.material.node_tree.nodes["Image Texture"].image = palette_image(PICTURE[::-1])
        self.one("is not the picture for this exercise")

    def test_missing_object(self):
        bpy.data.objects.remove(self.bucket)
        self.one('No object named "Bucket"')

    def test_inside_the_squares(self):
        self.squares()
        # A face may have a size, and it may lie in the same picture one square further.
        for corner, by in zip(self.corners(0), ((-0.1, -0.1), (0.1, -0.1), (0.1, 0.1), (-0.1, 0.1))):
            corner.uv = (corner.uv[0] + by[0], corner.uv[1] + by[1])
        add_to(self.corners(1), (1, -2))
        self.squares()

    def test_across_a_border(self):
        self.corners(2)[0].uv = (0.05, 0.125)
        self.squares("1 face of \"Well\" lies on a border", ("FACE", 1))
        add_to(self.corners(3), (0.125, 0))
        self.squares("2 of 6 faces of \"Well\" lie on a border", ("FACE", 2))

    def test_no_uv_map(self):
        self.well.data.uv_layers.remove(self.well.data.uv_layers[0])
        self.squares('"Well" has no UV map yet')
        self.check("palette_colors", '"Well" has no UV map yet', name="Well", at_least=4)

    def test_parts_of_another_kind_have_another_color(self):
        obj = bpy.data.objects.new("Post", bpy.data.meshes.new("Post"))
        bm = bmesh.new()
        for x in range(3):
            bmesh.ops.create_cube(bm, size=0.5, matrix=Matrix.Translation((x, 0, 0)))
        bm.to_mesh(obj.data)
        bm.free()
        bpy.context.scene.collection.objects.link(obj)
        layer = obj.data.uv_layers.new().data
        parts = {"the wall": ["stone", [0, 0, 0.25]], "the post": ["wood", [1, 0, 0.25]], "the beam": ["wood", [2, 0, 0.25]]}

        def color(*squares):
            for face in obj.data.polygons:
                column = squares[round(face.center.x)]
                for loop in face.loop_indices:
                    layer[loop].uv = ((column + 0.5) / 4, 0.1)

        for squares, words in (((0, 1, 1), None), ((0, 1, 2), None), ((0, 1, 0), '"Post": the beam has the same color as the wall'), ((0.5, 1, 2), 'The wall of "Post" lies on several squares')):
            color(*squares)
            ok, detail, where = checker.check_now(bpy.context, {"rule": "palette_apart", "label": "", "name": "Post", "parts": parts})
            self.assertEqual((ok, detail.startswith(words or "")), (words is None, True), detail)
            if "same" in detail:
                self.assertEqual((where.kind, len(where.parts)), ("FACE", 6))
        color(0, 1, 1)
        parts["the beam"][1] = [2, 0, 1]
        self.assertEqual(checker.check_now(bpy.context, {"rule": "palette_apart", "label": "", "name": "Post", "parts": parts})[1], '"Post" is another model: it has no part where the beam should be')

    def test_colors(self):
        self.check("palette_colors", name="Well", at_least=4)
        self.check("palette_colors", '"Well" shows 4 colors of the palette, needs 5', name="Well", at_least=5)
        self.check("palette_colors", '"Bucket" shows 1 color of the palette, needs 2', name="Bucket", at_least=2)
        # The same square, one picture further.
        add_to(self.corners(1), (1, 0))
        self.check("palette_colors", '"Well" shows 4 colors', name="Well", at_least=5)

    def test_smears_are_no_colors(self):
        self.corners(3)[0].uv = (0.6, 0.6)
        self.check("palette_colors", '"Well" shows 3 colors', name="Well", at_least=4)
        for face in range(6):
            self.corners(face)[0].uv = (0.6, 0.6)
        self.check("palette_colors", 'Most of "Well" lies on several squares', name="Well", at_least=1)

    def test_a_tiny_face_is_no_color(self):
        bm = bmesh.new()
        bm.from_mesh(self.well.data)
        layer = bm.loops.layers.uv.active
        face = bm.faces.new([bm.verts.new(at) for at in ((5, 0, 0), (5.01, 0, 0), (5, 0.01, 0))])
        for loop in face.loops:
            loop[layer].uv = (0.875, 0.875)
        bm.to_mesh(self.well.data)
        bm.free()
        self.check("palette_colors", '"Well" shows 4 colors', name="Well", at_least=5)


if __name__ == "__main__":
    unittest.main()
