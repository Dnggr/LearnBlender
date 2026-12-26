"""Tests of the rules about the UV map of a character: twins that share a place, even density and the gap between pieces."""

import time
import unittest

import bmesh
import bpy

import scenes
from blearn import checker

NAME = "Pair"


def make_pair():
    """A body of 4 faces around the middle and a glove of 2 faces on each side of it, all flat and one tenth as large in the UV map."""
    bm = bmesh.new()
    layer = bm.loops.layers.uv.new("UVMap")
    squares = [(x, y) for x in (-1, 0) for y in (0, 1)] + [(x, y) for x in (3, -4) for y in (0, 1)]
    corners = {}
    for x, y in squares:
        face = bm.faces.new([corners.setdefault(at, None) or corners.__setitem__(at, bm.verts.new((*at, 0))) or corners[at] for at in ((x, y), (x + 1, y), (x + 1, y + 1), (x, y + 1))])
        for loop in face.loops:
            loop[layer].uv = (0.5 + loop.vert.co.x / 10, 0.4 + loop.vert.co.y / 10)
    mesh = bpy.data.meshes.new(NAME)
    bm.to_mesh(mesh)
    bm.free()
    obj = scenes.add_object(NAME, mesh)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    return obj


class UnwrapRuleTests(unittest.TestCase):
    def setUp(self):
        scenes.reset()
        self.pair = make_pair()

    def check(self, rule, words=None, place=None, **arguments):
        """In Object Mode and in Edit Mode. `words` is None when it must pass. `place` is how many faces Show me selects."""
        for mode in ("OBJECT", "EDIT"):
            bpy.ops.object.mode_set(mode=mode)
            ok, detail, where = checker.check_now(bpy.context, {"rule": rule, "label": "", "name": NAME, **arguments})
            bpy.ops.object.mode_set(mode="OBJECT")
            self.assertEqual(ok, words is None, detail)
            if words is not None:
                self.assertIn(words, detail)
            if place is not None:
                self.assertEqual((where.kind, len(where.parts)), ("FACE", place))

    def all_pass(self):
        for rule in ("uv_shared_only_by_twins", "uv_even_density", "uv_margin"):
            self.check(rule)

    def change(self, faces, to):
        layer = self.pair.data.uv_layers.active.data
        for face in faces:
            for loop in self.pair.data.polygons[face].loop_indices:
                layer[loop].uv = to(*layer[loop].uv)

    def lay_left_on_right(self, by=(0.0, 0.0)):
        self.change((6, 7), lambda u, v: (1 - u + by[0], v + by[1]))

    def test_pieces_side_by_side(self):
        self.all_pass()

    def test_the_left_glove_on_the_right_one(self):
        self.lay_left_on_right()
        self.all_pass()
        # Unwrap doesn't make both gloves quite the same.
        self.lay_left_on_right((0.005, 0.0))
        self.lay_left_on_right((0.005, 0.0))
        self.check("uv_shared_only_by_twins")

    def test_the_left_glove_moved_onto_the_right_one_but_not_mirrored(self):
        self.change((6, 7), lambda u, v: (u + 0.7, v))
        self.all_pass()  # each square on its twin, only turned around, and that is a picture that fits both

    def test_the_gloves_lie_askew(self):
        self.lay_left_on_right((0.05, 0.0))
        self.check("uv_shared_only_by_twins", "4 of 8 faces lie on top of other faces in the UV map", 4)

    def test_the_gloves_lie_upside_down(self):
        self.change((6, 7), lambda u, v: (1 - u, 1 - v))
        self.check("uv_shared_only_by_twins", "4 of 8 faces lie on top", 4)

    def test_a_glove_on_the_body(self):
        self.change((6, 7), lambda u, v: (u + 0.4, v))
        self.check("uv_shared_only_by_twins", "4 of 8 faces lie on top", 4)
        self.lay_left_on_right()
        self.change((4, 5, 6, 7), lambda u, v: (u - 0.35 if u > 0.5 else 1 - u - 0.35, v))
        self.check("uv_shared_only_by_twins", "lie on top")

    def test_one_piece_is_small_or_large(self):
        self.change((6, 7), lambda u, v: (u / 2, v / 2))
        self.check("uv_even_density", "1 piece is too small in the UV map", 2)
        self.change((6, 7), lambda u, v: (u * 4 + 0.5, v * 4 + 0.5))
        self.check("uv_even_density", "1 piece is too large in the UV map", 2)
        self.change((6, 7), lambda u, v: (u * 0.7, v * 0.7))
        self.check("uv_even_density")  # 1.4 times as large, as a face may be

    def test_two_small_pieces(self):
        self.change((4, 5, 6, 7), lambda u, v: (u / 2, v / 2))
        self.check("uv_even_density", "2 pieces are too small", 4)

    def test_density_is_measured_in_the_world(self):
        self.pair.scale = (3, 3, 3)
        self.all_pass()

    def test_pieces_that_nearly_touch(self):
        self.change((4, 5), lambda u, v: (u - 0.1999, v))
        self.check("uv_margin", "Two pieces of the UV map nearly touch")
        self.check("uv_shared_only_by_twins")
        self.change((4, 5), lambda u, v: (u + 0.0031, v))
        self.check("uv_margin")
        self.check("uv_margin", "nearly touch", at_least=0.01)

    def test_faces_without_room_are_not_judged(self):
        """As the gloves are after the steps, when only the body was unwrapped."""
        self.change((4, 5, 6, 7), lambda u, v: (0, 0))
        self.all_pass()
        self.change(range(8), lambda u, v: (0, 0))
        self.check("uv_even_density", "is only a point in the UV map")

    def test_no_uv_map(self):
        self.pair.data.uv_layers.remove(self.pair.data.uv_layers.active)
        for rule in ("uv_shared_only_by_twins", "uv_even_density", "uv_margin"):
            self.check(rule, "has no UV map yet")

    def test_a_large_mesh_is_fast(self):
        bpy.data.objects.remove(self.pair)
        bpy.ops.mesh.primitive_grid_add(x_subdivisions=150, y_subdivisions=150)
        self.pair = bpy.context.object
        self.pair.name = NAME
        start = time.perf_counter()
        self.all_pass()
        self.assertLess(time.perf_counter() - start, 40)

    def test_a_large_mesh_after_reset_is_fast(self):
        """Reset lays every face on the whole picture, so each point has all other faces beside it."""
        bpy.data.objects.remove(self.pair)
        bpy.ops.mesh.primitive_uv_sphere_add(segments=40, ring_count=20)
        self.pair = bpy.context.object
        self.pair.name = NAME
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.reset()
        bpy.ops.object.mode_set(mode="OBJECT")
        start = time.perf_counter()
        self.check("uv_margin", "nearly touch")
        self.assertLess(time.perf_counter() - start, 5)
