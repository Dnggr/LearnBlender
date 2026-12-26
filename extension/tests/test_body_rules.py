"""Tests for the rules about the parts of a body: arms on both sides, feet to the front, a jaw and a mouth."""

import math
import time
import unittest

import bmesh
import bpy
from blearn import checker, rules
from mathutils import Matrix, Vector

import scenes
from test_sculpt_rules import inset, panel, tube

NAME = "Body"


def body(*boxes):
    """One mesh of boxes, each given by its lowest and its highest corner."""
    bm = bmesh.new()
    for low, high in boxes:
        low, high = Vector(low), Vector(high)
        bmesh.ops.create_cube(bm, size=1, matrix=Matrix.Translation((low + high) / 2) @ Matrix.Diagonal((*(high - low), 1)))
    mesh = bpy.data.meshes.new(NAME)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(NAME, mesh)
    bpy.context.scene.collection.objects.link(obj)
    bpy.context.view_layer.update()
    return obj


def change(obj, do):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.faces.ensure_lookup_table()
    do(bm)
    bm.to_mesh(obj.data)
    bm.free()


TRUNK = ((-0.2, -0.2, 0), (0.2, 0.2, 1.6))
LEFT, RIGHT = ((-0.5, -0.1, 0.6), (-0.2, 0.1, 0.8)), ((0.2, -0.1, 0.8), (0.5, 0.1, 1))


def legs(front, back):
    """Two legs, and feet that reach this far before and behind them. A chest lies over both."""
    boxes = [((-0.4, -0.2, 0.9), (0.4, 0.2, 1.8))]
    for x in (-0.3, 0.1):
        boxes += [((x, -0.1, 0.1), (x + 0.2, 0.1, 0.9)), ((x, -0.1 - front, 0), (x + 0.2, 0.1 + back, 0.1))]
    return body(*boxes)


class BodyRuleTests(unittest.TestCase):
    def setUp(self):
        scenes.reset()

    def check(self, rule, wanted=None, place=None, name=NAME, **options):
        for mode in ("OBJECT", "EDIT"):
            bpy.context.view_layer.objects.active = bpy.data.objects[name]
            bpy.ops.object.mode_set(mode=mode)
            ok, detail, where = checker.check_now(bpy.context, {"rule": rule, "label": "", "name": name, **options})
            bpy.ops.object.mode_set(mode="OBJECT")
            self.assertEqual((ok, detail), (wanted is None, wanted or ""))
            if place:
                self.assertEqual((where.kind, len(where.parts)), place)

    def test_an_arm_on_each_side(self):
        obj = body(TRUNK, LEFT, RIGHT)
        self.check("sticks_out_both", by=1.4)
        obj.location = (3, -2, 1)
        self.check("sticks_out_both", by=1.4)
        # Turned by a quarter, the arms go to the front and to the back.
        obj.rotation_euler.z = math.pi / 2
        self.check("sticks_out_both", "Nothing sticks out clearly to the left and the right, seen with Numpad 1", by=1.4)

    def test_an_arm_is_missing(self):
        body(TRUNK, ((-0.7, -0.1, 0.6), (-0.2, 0.1, 0.8)))
        # The whole is wide enough, so its width alone says nothing.
        self.assertTrue(rules.proportion(bpy.context, NAME, "x", "y", 1.6, 6)[0])
        self.check("sticks_out_both", "Nothing sticks out clearly to the right, seen with Numpad 1", by=1.4)

    def test_a_loose_point_is_no_part_of_the_body(self):
        obj = body(TRUNK, LEFT, RIGHT)
        obj.data.vertices.add(1)
        obj.data.vertices[-1].co = (9, 0, -50)
        self.check("sticks_out_both", by=1.4)

    def test_feet_to_the_front(self):
        obj = legs(0.2, 0)
        self.check("feet_to_front")
        obj.rotation_euler.z = math.pi
        self.check("feet_to_front", "Its feet point to the back. The front is the side you see with Numpad 1")

    def test_feet_that_say_nothing(self):
        for front, back in ((0, 0), (0.1, 0.1), (0.1, 0.12)):
            bpy.data.batch_remove(bpy.data.objects)
            legs(front, back)
            self.check("feet_to_front")

    def test_a_dense_body_is_fast(self):
        """No place between the ends of an edge is looked at in a sculpt, where an edge is shorter than a hair."""
        legs(0.3, 0.1)
        change(bpy.data.objects[NAME], lambda bm: bmesh.ops.subdivide_edges(bm, edges=bm.edges, cuts=100, use_grid_fill=True))
        change(bpy.data.objects[NAME], lambda bm: bm.edges.new((bm.verts.new((0, 9, -9)), bm.verts.new((0, 9, 9)))))
        start = time.thread_time()
        self.check("feet_to_front")
        self.assertLess(time.thread_time() - start, 2.5)

    def test_a_hole_in_a_tube(self):
        obj = tube(NAME, levels=6)
        self.check("tube_whole")
        middle = next(number for number, face in enumerate(obj.data.polygons) if abs(face.center.z - 0.5) < 0.05)
        change(obj, lambda bm: bmesh.ops.delete(bm, geom=[bm.faces[middle]], context="FACES"))
        self.check("tube_whole", "It is open in 3 places, needs 2 or fewer: its ends", ("EDGE", 4))

    def test_a_tube_with_one_end_closed(self):
        obj = tube(NAME, levels=6)
        change(obj, lambda bm: bmesh.ops.contextual_create(bm, geom=[edge for edge in bm.edges if edge.is_boundary and edge.verts[0].co.z > 0.9]))
        self.check("tube_whole")

    ROW = {"across": [-0.05, 0.05], "up": [0.4, 0.6], "count": 2}

    def test_one_mouth_of_three_faces(self):
        obj = panel()
        inset(obj, lambda center: abs(center.z - 0.5) < 0.05 and abs(center.x) < 0.25, 2)
        self.check("rings_round_one", name=obj.name, **self.ROW)

    def test_a_mouth_in_each_of_three_faces(self):
        obj = panel()
        inset(obj, lambda center: abs(center.z - 0.5) < 0.05 and abs(center.x) < 0.25, 0)
        bpy.ops.object.mode_set(mode="EDIT")
        for _ in range(2):
            bpy.ops.mesh.inset(thickness=0.03, use_individual=True)
        bpy.ops.object.mode_set(mode="OBJECT")
        self.assertTrue(rules.rings_round(bpy.context, obj.name, **self.ROW)[0])
        self.check("rings_round_one", "3 faces have rings of their own there. The rings must go around all of them together", ("FACE", 3), name=obj.name, **self.ROW)

    def test_a_mouth_without_rings(self):
        self.check("rings_round_one", "There are 0 closed rings of faces there, needs 2", name=panel().name, **self.ROW)

    def test_the_chin(self):
        heights = {"chin": [0.03, 0.2], "forehead": [0.7, 0.85]}
        head = ((-0.5, -0.5, 0.3), (0.5, 0.5, 1))
        for front, wanted in ((-0.6, None), (-0.49, None), (-0.4, "The chin lies 10% of the height behind the forehead. It must come as far forward, or further")):
            bpy.data.batch_remove(bpy.data.objects)
            body(head, ((-0.4, front, 0), (0.4, 0.4, 0.3)))
            self.check("chin_forward", wanted, **heights)


if __name__ == "__main__":
    unittest.main()
