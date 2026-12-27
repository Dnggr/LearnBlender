"""Tests of the rules of lesson 12-01: bodies that hold, bodies that do not overlap, and a fall that is saved as keyframes."""

import unittest
from math import radians

import bpy
from mathutils import Vector

import scenes
from blearn import checker, physics_rules

FALL = {"pieces": "Crate", "name": "Ball", "least": 3}
END = 60
HIT = 20


def body(obj, kind="ACTIVE", shape="CONVEX_HULL", mass=1.0):
    """Makes a rigid body. The operators need a window for it, and here only the settings count."""
    bpy.context.view_layer.objects.active = obj
    with bpy.context.temp_override(object=obj, active_object=obj, selected_objects=[obj], selected_editable_objects=[obj]):
        bpy.ops.rigidbody.object_add(type=kind)
    obj.rigid_body.collision_shape, obj.rigid_body.mass = shape, mass
    return obj


def box(name, size, at, **options):
    obj = scenes.make_box(size=size, name=name)
    obj.location = at
    return body(obj, **options)


def keys(obj, places, turns=()):
    """A keyframe in each frame from 1 to END, straight between (frame, place)s, as the bake makes them."""
    for frame in range(1, END + 1):
        for path, listed in (("location", places), ("rotation_euler", turns)):
            if not listed:
                continue
            before = max((one for one in listed if one[0] <= frame), key=lambda one: one[0])
            after = min((one for one in listed if one[0] >= frame), key=lambda one: one[0])
            part = (frame - before[0]) / (after[0] - before[0]) if after[0] > before[0] else 0
            setattr(obj, path, Vector(before[1]).lerp(Vector(after[1]), part))
            obj.keyframe_insert(path, frame=frame)


class PhysicsRulesTest(unittest.TestCase):
    def setUp(self):
        scenes.reset()
        bpy.context.scene.frame_end = END
        self.floor = box("Floor", (6, 6, 0.4), (0, 0, -0.2), kind="PASSIVE")
        self.crates = [box("Crate" + (f".{number:03}" if number else ""), (0.4, 0.4, 0.4), (0, 0, 0.2 + 0.4 * number)) for number in range(3)]
        self.ball = box("Ball", (0.4, 0.4, 0.4), (0, -2, 0.2), mass=10)

    def fall(self, roll=0.2, end_at=(0, 2.5, 0.2)):
        """The ball comes, and at HIT the two upper crates begin to fall."""
        keys(self.ball, [(1, (0, -2, 0.2)), (HIT, (0, -0.4, roll)), (END, end_at)])
        keys(self.crates[0], [(1, (0, 0, 0.2)), (END, (0, 0, 0.2))])
        for number, crate in enumerate(self.crates[1:], 1):
            above = 0.2 + 0.4 * number
            keys(crate, [(1, (0, 0, above)), (HIT, (0, 0, above)), (50, (0, 0.8 * number, 0.2)), (END, (0, 0.8 * number, 0.2))], [(1, (0, 0, 0)), (HIT, (0, 0, 0)), (50, (radians(90), 0, 0)), (END, (radians(90), 0, 0))])
        self.set_frame(1)

    def set_frame(self, frame):
        bpy.context.scene.frame_set(frame)

    def check(self, rule, detail="", **params):
        """The detail starts with this, or the check passes. The frame stays."""
        bpy.context.view_layer.update()
        frame = bpy.context.scene.frame_current
        passed, found = checker.check_now(bpy.context, {"rule": rule, "label": "", "hint": "", **params})[:2]
        self.assertEqual(bpy.context.scene.frame_current, frame)
        self.assertEqual(passed, not detail, found)
        self.assertTrue(found.startswith(detail), found)

    # body_holds

    def test_a_passive_floor_holds(self):
        self.check("body_holds", name="Floor")

    def test_a_floor_that_does_not_hold(self):
        self.floor.rigid_body.type = "ACTIVE"
        self.check("body_holds", '"Floor" is Active, so it falls too', name="Floor")
        self.floor.rigid_body.type, self.floor.rigid_body.collision_shape = "PASSIVE", "SPHERE"
        self.check("body_holds", '"Floor" has the Shape Sphere, which is not its real form', name="Floor")
        self.check("body_holds", 'No object named "Ramp"', name="Ramp")
        scenes.make_box(name="Ramp")
        self.check("body_holds", '"Ramp" is no rigid body', name="Ramp")

    def test_a_hollow_body_needs_the_shape_mesh(self):
        ramp = scenes.make_box(size=(2, 2, 2), name="Ramp")
        # a U: the middle of the top is pressed in
        import bmesh

        bm = bmesh.new()
        bm.from_mesh(ramp.data)
        top = max(bm.faces, key=lambda face: face.calc_center_median().z)
        bmesh.ops.inset_region(bm, faces=[top], thickness=0.2)
        for vert in top.verts:
            vert.co.z -= 1.5
        bm.to_mesh(ramp.data)
        bm.free()
        ramp.location.x = 10
        body(ramp, "PASSIVE")
        self.check("body_holds", '"Ramp" is hollow, and its Shape is Convex Hull', name="Ramp")
        ramp.rigid_body.collision_shape = "MESH"
        self.check("body_holds", name="Ramp")

    # bodies_apart

    def apart(self, detail="", least=3):
        self.check("bodies_apart", detail, pieces="Crate", names=["Floor", "Ball"], least=least)

    def test_bodies_that_touch_pass(self):
        self.apart()

    def test_bodies_in_each_other(self):
        self.crates[1].location.z -= 0.1
        self.apart('"Crate" is 10 cm inside "Crate.001" when the simulation starts')

    def test_a_crate_in_the_floor(self):
        self.crates[0].location.z = 0.12
        self.apart('"Crate" is 8 cm inside "Floor"')

    def test_too_few_crates(self):
        self.apart('There are 3 objects with a name that starts with "Crate", needs 6 or more', least=6)

    def test_the_first_frame_counts_after_the_bake(self):
        self.fall()
        self.set_frame(END)
        self.apart()

    # The fall.

    def test_a_good_fall_passes_in_any_frame(self):
        self.fall()
        for frame in (1, 30, END):
            self.set_frame(frame)
            self.check("fall_saved", **FALL)
            self.check("stands_first", **FALL)
            self.check("falls_down", **FALL)
            self.check("lies_on_ground", on="Floor", **FALL)
            self.check("fall_fits", shortest=48, longest=160, **FALL)

    def test_before_the_bake(self):
        not_yet = physics_rules.NOT_YET
        self.check("fall_saved", "Nothing is saved as keyframes yet", **FALL)
        self.check("stands_first", not_yet, **FALL)
        self.check("falls_down", not_yet, **FALL)
        self.check("lies_on_ground", not_yet, on="Floor", **FALL)
        self.check("fall_fits", not_yet, shortest=48, longest=160, **FALL)

    def test_wrong_settings_show_before_the_bake(self):
        self.ball.rigid_body.mass = 1
        self.check("falls_down", '"Ball" weighs 1 kg and a piece 1 kg', **FALL)
        self.crates[0].rigid_body.collision_shape = "SPHERE"
        self.check("lies_on_ground", '"Crate" has the Shape Sphere', on="Floor", **FALL)
        self.crates[1].rigid_body.type = "PASSIVE"
        self.check("fall_saved", '"Crate.001" is Passive', **FALL)
        scenes.make_box(name="Crate.009")
        self.check("fall_saved", '"Crate.009" is no rigid body', **FALL)

    def test_the_ball_without_keyframes(self):
        self.fall()
        self.ball.animation_data_clear()
        self.check("fall_saved", '"Ball" is not saved as keyframes yet', **FALL)

    def test_a_tower_that_falls_too_early(self):
        self.fall()
        self.ball.animation_data_clear()
        keys(self.ball, [(1, (0, -2.4, 0.2)), (END, (0, -2.0, 0.2))])
        self.check("stands_first", '"Crate.001" moves at frame', **FALL)

    def test_nothing_falls(self):
        for obj in (*self.crates, self.ball):
            keys(obj, [(1, obj.location.copy()), (END, obj.location.copy())])
        self.check("falls_down", "0 of 3 pieces are knocked down, needs 2 or more", **FALL)
        self.check("stands_first", **FALL)

    def test_a_crate_below_the_floor_or_in_the_air(self):
        self.fall()
        last = self.crates[2]
        last.animation_data_clear()
        keys(last, [(1, (0, 0, 1.0)), (HIT, (0, 0, 1.0)), (END, (4, 0, -3))])
        self.check("lies_on_ground", '"Crate.002" is below "Floor" at the end', on="Floor", **FALL)
        last.animation_data_clear()
        keys(last, [(1, (0, 0, 1.0)), (HIT, (0, 0, 1.0)), (END, (2, 0, 3))])
        self.check("lies_on_ground", '"Crate.002" is still in the air in the last frame', on="Floor", **FALL)

    def test_a_timeline_that_does_not_fit(self):
        self.fall()
        bpy.context.scene.frame_end = 250
        self.check("fall_fits", "Start is 1 and End is 250", shortest=48, longest=160, **FALL)
        bpy.context.scene.frame_end = 90
        self.check("fall_fits", "The keyframes go from 1 to 60", shortest=48, longest=160, **FALL)

    def test_only_one_check_gives_advice_before_the_bake(self):
        for rule in ("stands_first", "falls_down"):
            self.assertTrue(physics_rules.nothing_moved_yet(bpy.context, {"rule": rule, "label": "", "hint": "", **FALL}))
        self.assertFalse(physics_rules.nothing_moved_yet(bpy.context, {"rule": "fall_saved", **FALL}))
        self.ball.rigid_body.mass = 1
        self.assertFalse(physics_rules.nothing_moved_yet(bpy.context, {"rule": "falls_down", **FALL}))
