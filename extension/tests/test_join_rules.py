"""Tests of the rule about a hand that was joined to an arm."""

import math
import time
import unittest

import bmesh
import bpy
from mathutils import Matrix

import scenes
from blearn import checker

WRIST = (0.6, 0, 1.1)
DOWN = math.radians(40)


def hand(bm, side, size=1.0, turn=0.0, twist=0.0, cuts=3):
    """A palm of 0.1 by 0.05 by 0.2 m and a thumb to the front, at the end of the arm on this side."""
    way = Matrix.Diagonal((side, 1, 1, 1)) @ Matrix.Translation(WRIST) @ Matrix.Rotation(DOWN + turn, 4, "Y") @ Matrix.Rotation(twist, 4, "X") @ Matrix.Scale(size, 4)
    for middle, sizes in (((0.13, 0, 0), (0.2, 0.1, 0.05)), ((0.12, -0.09, 0), (0.05, 0.08, 0.05))):
        made = bmesh.ops.create_cube(bm, size=1, matrix=way @ Matrix.Translation(middle) @ Matrix.Diagonal((*sizes, 1)))
        edges = list({edge for vert in made["verts"] for edge in vert.link_edges})
        bmesh.ops.subdivide_edges(bm, edges=edges, cuts=cuts, use_grid_fill=True)


def body(left=True, **right):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1, matrix=Matrix.Translation((0, 0, 1)) @ Matrix.Diagonal((0.8, 0.2, 0.4, 1)))
    if left:
        hand(bm, 1)
    if right.pop("there", True):
        hand(bm, -1, **right)
    return scenes._placed(bm, "Fighter", (0, 0, 0))


class JoinRuleTests(unittest.TestCase):
    def setUp(self):
        scenes.reset()

    def check(self, detail="", kind="VERT"):
        bpy.context.view_layer.update()
        _ok, found, place = checker.check_now(bpy.context, {"rule": "hand_like_other", "label": "", "name": "Fighter", "wrist": list(WRIST)})
        self.assertEqual(found, detail)
        self.assertEqual(place.kind if place else None, kind if detail else None)
        return place

    def test_two_hands(self):
        obj = body()
        self.check()
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.mode_set(mode="EDIT")
        self.check()

    def test_a_little_larger_and_turned(self):
        body(size=1.3, turn=math.radians(20), twist=math.radians(25))
        self.check()

    def test_a_body_that_was_moved(self):
        body().location = (3, 1, 0)
        self.check()

    def test_an_origin_that_came_from_another_part(self):
        """The hand or the head was clicked last, and the object got its name back with F2."""
        for origin in ((-0.6, 0, 1.1), (0, 0, 1.5)):
            for twist, detail in ((0, ""), (math.pi, "The thumb of the right hand is at the back")):
                scenes.reset()
                obj = body(twist=twist)
                obj.data.transform(Matrix.Translation(origin).inverted())
                obj.location = origin
                self.check(detail)

    def test_no_hand(self):
        body(there=False)
        self.check('There is no hand on the right arm of "Fighter"', "OBJECT")

    def test_a_hand_of_the_first_size(self):
        body(size=10)
        self.check("The right hand reaches 237 cm past the wrist and the other one 24 cm, so it is much longer")

    def test_a_tiny_hand(self):
        body(size=0.6)
        self.check("The right hand reaches 14 cm past the wrist and the other one 24 cm, so it is much shorter")

    def test_a_hand_that_points_down(self):
        body(turn=math.radians(45))
        self.check("The right hand points another way than its arm")

    def test_a_hand_that_stands_up(self):
        body(turn=math.radians(-130))
        self.check("The right hand points another way than its arm")

    def test_no_hand_on_either_arm(self):
        body(there=False, left=False)
        self.check('There is no hand on the other arm of "Fighter" to compare with', "OBJECT")

    def test_a_thumb_at_the_back(self):
        body(twist=math.pi)
        self.check("The thumb of the right hand is at the back")

    def test_a_thumb_that_points_up(self):
        body(twist=math.radians(90))
        self.check("The thumb of the right hand does not point to the front")

    def test_the_place_is_the_right_hand(self):
        obj = body(twist=math.pi)
        place = self.check("The thumb of the right hand is at the back")
        self.assertTrue(all(obj.data.vertices[number].co.x < -0.6 for number in place.parts))


    def test_a_dense_body_is_fast(self):
        """Every point of one hand was compared with every point of the other arm."""
        obj = body(cuts=20)
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        for side in (1, -1):
            made = bmesh.ops.create_cube(bm, size=1, matrix=Matrix.Translation((0.53 * side, 0, 1.1)) @ Matrix.Diagonal((0.12, 0.08, 0.08, 1)))
            bmesh.ops.subdivide_edges(bm, edges=list({edge for vert in made["verts"] for edge in vert.link_edges}), cuts=60, use_grid_fill=True)
        bm.to_mesh(obj.data)
        bm.free()
        start = time.perf_counter()
        self.check()
        self.assertLess(time.perf_counter() - start, 5)


if __name__ == "__main__":
    unittest.main()
