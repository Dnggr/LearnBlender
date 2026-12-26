"""Tests for what Check my work keeps while it runs, and for the mesh as arrays."""

import random
import unittest

import bmesh
import bpy
import numpy
from blearn import arrays, checker, press, rules
from mathutils import Vector

import scenes

SKIN = {"rule": "faces_outward", "name": "Thing", "label": "Skin", "hint": "Hint"}
WHOLE = {"rule": "no_holes", "name": "Thing", "label": "Whole", "hint": "Hint"}


class PressTest(unittest.TestCase):
    def setUp(self):
        scenes.reset()
        self.box = scenes.make_box()

    def test_a_mesh_is_read_once_in_a_press(self):
        with press.one_press():
            with rules._open_mesh(bpy.context, "Thing") as (_obj, first, _failure):
                mesh = arrays.of(first)
            with press.one_press(), rules._open_mesh(bpy.context, "Thing") as (_obj, again, _failure):
                self.assertIs(again, first)
                self.assertIs(arrays.of(again), mesh)
            self.assertTrue(first.is_valid)
        self.assertFalse(first.is_valid)

    def test_nothing_is_kept_outside_a_press(self):
        with rules._open_mesh(bpy.context, "Thing") as (_obj, bm, _failure):
            self.assertIsNot(arrays.of(bm), arrays.of(bm))
        self.assertFalse(bm.is_valid)

    def test_the_next_press_sees_what_changed(self):
        lesson = {"checks": [SKIN, WHOLE]}
        self.assertEqual([one["ok"] for one in checker.run_checks(bpy.context, lesson)], [True, True])
        scenes.delete_faces(self.box, lambda face: face.normal.z > 0.5)
        self.assertEqual([one["ok"] for one in checker.run_checks(bpy.context, lesson)], [True, False])

    def test_a_press_that_fails_closes_its_meshes(self):
        with self.assertRaises(ValueError), press.one_press():
            with rules._open_mesh(bpy.context, "Thing") as (_obj, bm, _failure):
                raise ValueError
        self.assertFalse(bm.is_valid)
        self.assertIsNone(press._now)


class ArraysTest(unittest.TestCase):
    def setUp(self):
        self.bm = bmesh.new()
        self.addCleanup(self.bm.free)

    def test_the_numbers_are_those_of_the_mesh(self):
        bmesh.ops.create_uvsphere(self.bm, u_segments=12, v_segments=8, radius=1)
        self.bm.verts.new((5, 5, 5))
        mesh, faces, edges = arrays.of(self.bm), list(self.bm.faces), list(self.bm.edges)
        self.assertFalse(mesh.used[-1])
        for face, first, count in zip(faces, mesh.first, mesh.count):
            self.assertEqual([vert.index for vert in face.verts], mesh.corners[first : first + count].tolist())
        sides = arrays.sides(mesh)
        for number, ends in zip(arrays.edge_numbers(self.bm), sides.ends):
            self.assertEqual({vert.index for vert in edges[number].verts}, set(ends.tolist()))

    def test_a_mesh_without_faces_or_points(self):
        for _ in range(2):
            mesh = arrays.of(self.bm)
            self.assertEqual((len(mesh.corners), len(arrays.sides(mesh).ends), len(arrays.triangles(self.bm)[0])), (0, 0, 0))
            self.bm.verts.new((0, 0, 0))

    def test_pieces_have_the_number_of_their_lowest_part(self):
        self.assertEqual(arrays.pieces(6, numpy.array([5, 4]), numpy.array([4, 1])).tolist(), [0, 1, 2, 3, 1, 1])

    def test_what_sticks_out_stays_outermost(self):
        random.seed(1)
        points = numpy.array([[random.gauss(0, 1) for _axis in range(3)] for _ in range(3000)])
        outside = arrays.outermost(points)
        self.assertLess(len(outside), len(points))
        for _ in range(200):
            way = numpy.array(Vector([random.gauss(0, 1) for _axis in range(3)]).normalized())
            self.assertEqual((outside @ way).max(), (points @ way).max())

    def test_a_flat_model_has_only_outermost_points(self):
        points = numpy.array([[x, y, 0.0] for x in range(5) for y in range(5)])
        outside = arrays.outermost(points)
        self.assertEqual((outside.min(axis=0).tolist(), outside.max(axis=0).tolist()), ([0, 0, 0], [4, 4, 0]))


if __name__ == "__main__":
    unittest.main()
