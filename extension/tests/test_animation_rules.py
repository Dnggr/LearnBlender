"""Tests for the rules of level 7: keyframes, the range of the Timeline and loops."""

import math
import unittest

import bpy
from mathutils import Vector
from blearn import checker

import scenes

NAME = "Platform"


def platform(name=NAME):
    bpy.ops.mesh.primitive_cube_add(size=1)
    bpy.context.object.name = name
    return bpy.context.object


def key(obj, frame, **values):
    """Sets values and gives each a keyframe."""
    for channel, value in values.items():
        setattr(obj, channel, value)
        obj.keyframe_insert(channel, frame=frame)


class AnimationRuleTests(unittest.TestCase):
    def setUp(self):
        scenes.reset()

    def check(self, rule, wanted=None, **options):
        """The detail must be `wanted`, or the check must pass without it. The frame of the scene must stay."""
        frame = bpy.context.scene.frame_current
        [result] = checker.run_checks(bpy.context, {"checks": [{"rule": rule, "label": "", **options}]})
        self.assertEqual((result["ok"], result["detail"]), (wanted is None, wanted or ""))
        self.assertEqual(bpy.context.scene.frame_current, frame)

    def test_frame_range(self):
        self.check("frame_range", "Start is 1 and End is 250, needs 1 and 48", start=1, end=48)
        bpy.context.scene.frame_end = 48
        self.check("frame_range", start=1, end=48)

    def test_keys_at(self):
        self.check("keys_at", 'No object named "Platform" in this scene', object=NAME, frames=[1])
        obj = platform()
        self.check("keys_at", '"Platform" has no keyframes yet', object=NAME, frames=[1])
        key(obj, 1, location=(0, 0, 0))
        key(obj, 24, location=(3, 0, 0))
        self.check("keys_at", '"Platform" has no keyframe at frame 25. It has them at 1 and 24', object=NAME, frames=[1, 25])
        self.check("keys_at", '"Platform" has no Rotation keyframe at frame 1', object=NAME, frames=[1], channel="rotation_euler")
        key(obj, 25, rotation_euler=(0, 0, 1))
        self.check("keys_at", object=NAME, frames=[1, 25])
        self.check("keys_at", object=NAME, frames=[1, 24], channel="location")

    def test_keys_by_action_and_bone(self):
        obj = scenes_rig()
        obj.pose.bones["Arm"].keyframe_insert("location", frame=1)
        obj.animation_data.action.name = "Idle"
        # Another action plays now, so Idle is only stored.
        obj.animation_data.action = None
        obj.pose.bones["Leg"].keyframe_insert("location", frame=5)
        obj.animation_data.action.name = "Walk"
        self.check("keys_at", object="Rig", action="Idle", bones=["Arm"], frames=[1])
        self.check("keys_at", '"Leg" has no keyframe at frame 1', object="Rig", action="Idle", bones=["Arm", "Leg"], frames=[1])
        self.check("keys_at", object="Rig", bones=["Leg"], frames=[5])
        self.check("keys_at", 'There is no action named "Attack". There is "Idle", "Walk"', object="Rig", action="Attack", frames=[1])
        platform()
        bpy.data.actions.new("Empty")
        self.check("keys_at", '"Empty" has no keyframes of "Platform"', object=NAME, action="Empty", frames=[1])

    def test_loops(self):
        obj = platform()
        for frame, place, turn in ((1, 0, 0), (25, 2, math.pi), (49, 0, 2 * math.pi)):
            key(obj, frame, location=(place, 0, 0), rotation_euler=(0, 0, turn))
        self.check("loops", object=NAME, first=1, last=49)  # a full turn ends as it began
        self.check("loops", "Location, Rotation is not the same in frame 1 and in frame 25", object=NAME, first=1, last=25)
        key(obj, 49, location=(0.1, 0, 0))
        self.check("loops", "Location is not the same in frame 1 and in frame 49", object=NAME, first=1, last=49)

    def test_a_wait_is_still(self):
        obj = platform()
        for frame, height in ((1, 0), (25, 0)):
            key(obj, frame, location=(0, 0, height))
        self.check("loops", object=NAME, first=1, last=25, still=True)
        key(obj, 12, location=(0, 0, 0.03))  # it trembles
        self.check("loops", object=NAME, first=1, last=25, still=True)
        key(obj, 12, location=(0, 0, 0.4))
        self.check("loops", object=NAME, first=1, last=25)
        self.check("loops", '"Platform" does not wait: at frame 12 it is 0.40 m from where it was at frame 1. There is a keyframe at frame 12', object=NAME, first=1, last=25, still=True)

    def test_loops_with_quaternions(self):
        bone = scenes_rig().pose.bones["Arm"]
        for frame, turn in ((1, (1, 0, 0, 0)), (12, (0.7, 0.7, 0, 0)), (24, (-1, 0, 0, 0))):
            bone.rotation_quaternion = turn
            bone.keyframe_insert("rotation_quaternion", frame=frame)
        self.check("loops", object="Rig", first=1, last=24)  # the same turn with the other sign
        self.check("loops", 'Rotation of "Arm" is not the same in frame 1 and in frame 12', object="Rig", first=1, last=12)

    def test_channel_moves(self):
        obj = platform()
        key(obj, 1, location=(-1, 0, 0), rotation_euler=(0, 0, 0))
        key(obj, 49, location=(2, 0, 0), rotation_euler=(0, 0, math.pi / 2))
        move = {"object": NAME, "channel": "location", "axis": "X", "frames": [1, 49]}
        self.check("channel_moves", **move, least=3)
        self.check("channel_moves", "Location X changes by 3 m from frame 1 to 49, needs 4 m or more", **move, least=4)
        self.check("channel_moves", "Location X changes by 3 m from frame 1 to 49, needs -1 m or lower", **move, least=-1)
        self.check("channel_moves", **{**move, "frames": [49, 1]}, least=-3)
        self.check("channel_moves", "Location Z changes by 0 m from frame 1 to 49, needs 1 m or more", **{**move, "axis": "Z"}, least=1)
        self.check("channel_moves", **{**move, "channel": "rotation_euler", "axis": "Z"}, least=90)

    def test_travels(self):
        obj = platform()
        key(obj, 1, scale=(1, 1, 1))
        self.check("travels", '"Platform" is moved by 0.00 m from frame 1 to 9, needs 5 m or more', object=NAME, frames=[1, 9], least=5)
        key(obj, 1, location=(0, 0, 0))
        key(obj, 9, location=(-3, 4, 0))
        self.check("travels", object=NAME, frames=[1, 9], least=5)
        self.check("travels", '"Platform" is moved by 5.00 m from frame 1 to 9, needs 6 m or more', object=NAME, frames=[1, 9], least=6)

    def test_travels_counts_centimeters(self):
        obj = platform()
        obj.location = (0.7, 0, 1.3)
        obj.keyframe_insert("location", frame=1)
        way = {"object": NAME, "frames": [1, 9], "least": 0.01}
        for down, wanted in ((0.01, None), (0.006, '"Platform" is moved by 0.6 cm from frame 1 to 9, needs 1 cm or more')):
            key(obj, 9, location=(0.7, 0, 1.3 - down))
            self.check("travels", wanted, **way)

    def test_bones_that_turn_with_euler_angles(self):
        rig = scenes_rig()
        arm = rig.pose.bones["Arm"]
        blow = {"object": "Rig", "bone": "Arm", "frames": [1, 5], "least": 40}
        for mode, channel, turn in (("XYZ", "rotation_euler", (1, 0, 0)), ("ZXY", "rotation_euler", (0.6, 0, 0.6)), ("AXIS_ANGLE", "rotation_axis_angle", (1, 1, 0, 0))):
            if rig.animation_data:
                rig.animation_data.action = None
            arm.rotation_mode = mode
            key(arm, 1, **{channel: [0] * len(turn) if len(turn) == 3 else (0, 1, 0, 0)})
            self.check("turns", '"Arm" turns by 0° from frame 1 to 5, needs 40° or more', **blow)
            key(arm, 5, **{channel: turn})
            self.check("turns", **blow)
            self.check("same_pose", '"Arm" is at frame 5 not as in frame 1 of "Swing"', object="Rig", action=self.named(rig), frame=5, like="Swing", like_frame=1)

    def test_keyframes_from_before_the_rotation_mode_was_changed(self):
        rig = scenes_rig()
        arm = rig.pose.bones["Arm"]
        key(arm, 1, rotation_quaternion=(1, 0, 0, 0))
        arm.rotation_mode = "XYZ"
        key(arm, 1, rotation_euler=(0, 0, 0))
        key(arm, 5, rotation_euler=(1, 0, 0))
        self.check("turns", object="Rig", bone="Arm", frames=[1, 5], least=40)
        # In a clip that has only the old ones they still count.
        rig.animation_data.action.name = "New"
        rig.animation_data.action = None
        arm.rotation_mode = "QUATERNION"
        key(arm, 1, rotation_quaternion=(1, 0, 0, 0))
        key(arm, 5, rotation_quaternion=(0.7, 0.7, 0, 0))
        rig.animation_data.action.name = "Old"
        arm.rotation_mode = "XYZ"
        self.check("turns", object="Rig", bone="Arm", frames=[1, 5], least=40, action="Old")

    def test_a_wheel_and_a_coin(self):
        wheel = {"object": NAME, "frames": [1, 49], "turns": 1, "wheel": True}
        coin = '"Platform" turns over its edge like a coin, not like a wheel. Turn it around the axis that goes through its flat sides'
        flat = '"Platform" lies flat. It must stand on its edge'
        upright = math.pi / 2
        # Which way the disc was turned, whether that was applied, the axis of the spin, and what is said.
        for turn, applied, axis, wanted in (
            ((upright, 0, 0), True, 1, None),
            ((0, upright, 0), True, 0, None),
            ((upright, 0, 0), True, 2, coin),
            ((upright, 0, 0), False, 2, coin),
            ((upright, 0, 0), False, 1, None),
            ((0, 0, 0), True, 2, flat),
        ):
            with self.subTest(turn=turn, applied=applied, axis=axis):
                bpy.data.batch_remove(bpy.data.objects)
                bpy.ops.mesh.primitive_cylinder_add(radius=0.5, depth=0.1, rotation=turn)
                obj = bpy.context.object
                obj.name = NAME
                if applied:
                    bpy.ops.object.transform_apply(rotation=True)
                obj.keyframe_insert("rotation_euler", frame=1)
                obj.rotation_euler[axis] += 2 * math.pi
                obj.keyframe_insert("rotation_euler", frame=49)
                for curve in curves(obj):
                    for point in curve.keyframe_points:
                        point.interpolation = "LINEAR"
                self.check("spins_evenly", **{**wheel, "wheel": False})
                self.check("spins_evenly", wanted, **wheel)

    def named(self, rig):
        for old in [action for action in bpy.data.actions if action != rig.animation_data.action]:
            bpy.data.actions.remove(old)
        rig.animation_data.action.name = "Swing"
        return "Swing"

    def test_spins_evenly(self):
        obj = platform()
        spin = {"object": NAME, "frames": [1, 49], "turns": 1}
        key(obj, 1, location=(0, 0, 0))
        self.check("spins_evenly", '"Platform" has no Rotation keyframes', **spin)
        obj.rotation_mode = "QUATERNION"
        obj.keyframe_insert("rotation_quaternion", frame=1)
        self.check("spins_evenly", 'The keyframes of "Platform" are in the mode Quaternion, which knows no full turns. Set the mode under Rotation in the Item tab to XYZ Euler and set them again', **spin)
        obj.rotation_mode = "XYZ"
        key(obj, 1, rotation_euler=(0, 0, 0))
        key(obj, 49, rotation_euler=(0, -2 * math.pi, 0))
        self.check("spins_evenly", "It turns faster in one place and slower in another", **spin)
        for curve in curves(obj):
            for point in curve.keyframe_points:
                point.interpolation = "LINEAR"
        self.check("spins_evenly", **spin)
        self.check("spins_evenly", "It turns by 360° from frame 1 to 49, needs 720° or more", **{**spin, "turns": 2})

    def test_soft_ends(self):
        obj = platform()
        ends = {"object": NAME, "frames": [1, 49]}
        key(obj, 1, location=(0, 0, 0))
        self.check("soft_ends", '"Platform" does not move from frame 1 to 49', **ends)
        key(obj, 49, location=(3, 0, 0))
        self.check("soft_ends", **ends)
        for curve in curves(obj):
            curve.keyframe_points[1].handle_left_type = "VECTOR"
            curve.update()
        self.check("soft_ends", "It starts or stops hard at frame 49", **ends)
        for curve in curves(obj):
            curve.keyframe_points[0].interpolation = "LINEAR"
        self.check("soft_ends", "It starts or stops hard at frame 1 and 49", **ends)

    def test_squash(self):
        obj = platform()
        flat = {"object": NAME, "frame": 7, "at_most": 0.8}
        key(obj, 1, location=(0, 0, 0))
        self.check("squash", '"Platform" has no Scale keyframes', **flat)
        key(obj, 1, scale=(1, 1, 1))
        self.check("squash", "Scale Z is 1.00 at frame 7, needs 0.8 or less", **flat)
        key(obj, 7, scale=(1, 1, 0.7))
        self.check("squash", "At frame 7 it is smaller than before, because Scale X and Y are 1.00 and 1.00", **flat)
        key(obj, 7, scale=(1.2, 1.2, 0.7))
        self.check("squash", **flat)
        self.check("squash", "Scale Z is 0.70 at frame 7, needs 1.1 or more", object=NAME, frame=7, at_least=1.1)
        key(obj, 7, scale=(1.2, 1.2, 1.2))
        self.check("squash", "At frame 7 it is larger than before, because Scale X and Y are 1.20 and 1.20", object=NAME, frame=7, at_least=1.1)

    def test_squash_on_the_floor(self):
        """Who makes the pose at 26 before the copy at 24 has it at the height of the top of the jump."""
        obj = platform()
        flat = {"object": NAME, "frame": 26, "at_most": 0.75, "floor": 24}
        for frame, scale in ((24, (0.9, 0.9, 1.25)), (26, (1.3, 1.3, 0.6))):
            key(obj, frame, scale=scale)
        self.check("squash", **flat)
        for frame, height in ((17, 1.5), (24, 0), (26, 1.5)):
            key(obj, frame, location=(0, 0, height))
        self.check("squash", "It is 1.50 m above the floor at frame 26", **flat)
        key(obj, 26, location=(0, 0, 0))
        self.check("squash", **flat)

    def test_squash_of_an_object_with_a_scale_of_its_own(self):
        obj = platform()
        for size in ((1, 1, 0.8), (2, 2, 2), (1, 1, 1.4)):
            for frame, (across, high) in ((1, (1, 1)), (7, (1.2, 0.7)), (10, (0.9, 1.25))):
                key(obj, frame, scale=(across * size[0], across * size[1], high * size[2]))
            self.check("squash", object=NAME, frame=7, at_most=0.8)
            self.check("squash", object=NAME, frame=10, at_least=1.1)
        self.check("squash", "It is 1.25 times as high at frame 10 as at frame 1, needs 1.3 or more", object=NAME, frame=10, at_least=1.3)
        # Only Scale Z has keyframes: X and Y are what the object has.
        for curve in [curve for curve in curves(obj) if curve.array_index < 2]:
            curves(obj).remove(curve)
        obj.scale = (3, 3, 1)
        self.check("squash", "At frame 7 it is smaller than at frame 1, because Scale X and Y are 3.00 and 3.00", object=NAME, frame=7, at_most=0.8)

    def test_jump(self):
        obj = platform()
        hop = {"object": NAME, "frames": [10, 17, 24], "least": 1}
        key(obj, 1, scale=(1, 1, 1))
        self.check("jump", "It is 0.00 m above the floor at frame 17, needs 1 m or more", **hop)
        for frame, height in ((1, 0), (10, 0), (17, 1.5), (24, 0), (37, 0)):
            key(obj, frame, location=(0, 0, height))
        self.check("jump", "It is slow at the floor at frame 10 and 24, as if it were in water", **hop)
        curve = next(curve for curve in curves(obj) if curve.data_path == "location" and curve.array_index == 2)
        curve.keyframe_points[1].handle_right_type = "VECTOR"
        curve.update()
        self.check("jump", "It is slow at the floor at frame 24, as if it were in water", **hop)
        curve.keyframe_points[3].handle_left_type = "VECTOR"
        curve.update()
        self.check("jump", **hop)

    def test_action_kept(self):
        obj = platform()
        self.check("action_kept", 'There is no action named "Idle"', object=NAME, action="Idle")
        key(obj, 1, location=(0, 0, 0))
        self.check("action_kept", 'There is no action named "Idle". There is "PlatformAction"', object=NAME, action="Idle")
        obj.animation_data.action.name = "Idle"
        self.check("action_kept", '"Idle" has no Fake User, so Blender throws it away when nothing plays it', object=NAME, action="Idle")
        obj.animation_data.action.use_fake_user = True
        self.check("action_kept", object=NAME, action="Idle")
        obj.animation_data.action = None
        self.check("action_kept", object=NAME, action="Idle")

    def test_bones_that_hold_still_or_have_their_own_time(self):
        rig = scenes_rig()
        arm, leg = rig.pose.bones["Arm"], rig.pose.bones["Leg"]
        for bone in (arm, leg):
            for frame in (1, 49):
                bone.keyframe_insert("location", frame=frame)
                bone.keyframe_insert("rotation_quaternion", frame=frame)
        still = {"object": "Rig", "bones": ["Arm", "Leg"], "first": 1, "last": 49}
        apart = {"object": "Rig", "lead": "Leg", "least": 1, "first": 1, "last": 49}
        self.check("holds_still", **still)
        self.check("own_time", '0 bones move at other frames than "Leg", needs 1 or more. "Leg" has keyframes at 1 and 49', **apart)
        # A keyframe that changes nothing is no movement.
        arm.keyframe_insert("rotation_quaternion", frame=20)
        self.check("own_time", '0 bones move at other frames than "Leg", needs 1 or more. "Leg" has keyframes at 1 and 49', **apart)
        arm.rotation_quaternion = (0.9, 0.1, 0, 0)
        arm.keyframe_insert("rotation_quaternion", frame=20)
        self.check("own_time", **apart)
        self.check("holds_still", 'Rotation of "Arm" changes from frame 4 on', **still)
        self.check("holds_still", **{**still, "bones": ["Leg"]})

    def test_a_walk(self):
        rig = scenes_rig()
        bpy.context.view_layer.objects.active = rig
        bpy.ops.object.mode_set(mode="EDIT")
        # Two handles that point to the front and down, as copies of the feet do.
        for name, x in (("Foot.L", 0.2), ("Foot.R", -0.2)):
            bone = rig.data.edit_bones.new(name)
            bone.head, bone.tail = (x, 0, 0.1), (x * 1.2, -0.3, 0)
        bpy.ops.object.mode_set(mode="OBJECT")
        left, right = rig.pose.bones["Foot.L"], rig.pose.bones["Foot.R"]

        def put(bone, frame, by):
            matrix = bone.bone.matrix_local.copy()
            matrix.translation += Vector(by)
            bone.matrix = matrix
            bpy.context.view_layer.update()
            bone.keyframe_insert("location", frame=frame)

        walk = {"object": "Rig", "front": "Foot.L", "back": "Foot.R", "frame": 1, "least": 0.3}
        put(left, 1, (0.02, -0.2, 0))
        put(right, 1, (0, 0.05, 0))
        self.check("stride", '"Foot.L" is 25 cm in front of "Foot.R" at frame 1, needs 30 cm or more', **walk)
        put(right, 1, (0, 0.2, 0.05))
        self.check("stride", **walk)
        self.check("stride", '"Rig" has no bone named "Toe"', **{**walk, "back": "Toe"})
        put(left, 13, (0, 0.2, 0.05))
        put(right, 13, (0, -0.2, 0))
        self.check("mirrored", **{"object": "Rig", "frames": [1, 13]})
        put(right, 13, (0, -0.1, 0))
        self.check("mirrored", 'At frame 13, "Foot.R" is not as the other side at frame 1', **{"object": "Rig", "frames": [1, 13]})
        self.check("rises", '"Foot.R" is 5 cm lower at frame 13 than at 1, needs 8 cm higher or more', object="Rig", bone="Foot.R", frames=[1, 13], least=0.08)
        put(right, 13, (0, 0, 0.15))
        self.check("rises", object="Rig", bone="Foot.R", frames=[1, 13], least=0.08)

    def test_a_blow(self):
        rig = scenes_rig()
        arm = rig.pose.bones["Arm"]
        for name, start in (("Idle", (1, 0, 0, 0)), ("Attack", (math.cos(0.2), math.sin(0.2), 0, 0))):
            rig.animation_data_create().action = None
            arm.rotation_quaternion = start
            arm.keyframe_insert("rotation_quaternion", frame=1)
            arm.rotation_quaternion = (0, 0, 1, 0)
            arm.keyframe_insert("rotation_quaternion", frame=5)
            rig.animation_data.action.name = name
            rig.animation_data.action.use_fake_user = True
        meet = {"object": "Rig", "action": "Attack", "frame": 1, "like": "Idle", "like_frame": 1}
        self.check("same_pose", '"Arm" is at frame 1 not as in frame 1 of "Idle"', **meet)
        self.check("same_pose", **{**meet, "frame": 5, "like_frame": 5})
        self.check("same_pose", **{**meet, "frame": -1, "like_frame": -1})
        self.check("loops", 'Rotation of "Arm" is not the same in frame 1 and in frame 5', object="Rig", action="Idle")
        clips = {"object": "Rig", "actions": ["Idle", "Attack"]}
        self.check("only_clips", **clips)
        self.check("only_clips", 'There is one more action: "Attack"', object="Rig", actions=["Idle"])
        self.check("only_clips", '"Idle" begins at frame 1, needs 0', **clips, start=0)
        self.check("same_pose", 'There is no action named "Walk". There is "Attack", "Idle"', **{**meet, "like": "Walk"})
        self.check("turns", object="Rig", bone="Arm", frames=[1, 5], least=170, action="Idle")
        self.check("turns", '"Arm" turns by 0° from frame 5 to 9, needs 40° or more', object="Rig", bone="Arm", frames=[5, 9], least=40, action="Idle")

    def test_only_the_check_of_the_name_gives_advice_while_a_clip_is_missing(self):
        obj = platform()
        key(obj, 1, location=(0, 0, 0))
        name = {"rule": "action_kept", "label": "name", "hint": "Name it.", "object": NAME, "action": "Idle"}
        pose = {"rule": "keys_at", "label": "keys", "hint": "Press I.", "object": NAME, "action": "Idle", "frames": [9]}
        meet = {"rule": "same_pose", "label": "meet", "hint": "Paste it.", "object": NAME, "action": "PlatformAction", "frame": 1, "like": "Idle", "like_frame": 1}

        def hints(*checks):
            return [result["hint"] for result in checker.run_checks(bpy.context, {"checks": checks})]

        self.assertEqual(hints(name, pose, meet), ["Name it.", "", ""])
        obj.animation_data.action.name = "Idle"
        self.assertEqual(hints(name, pose), ["Name it.", "Press I."])
        self.assertEqual(hints({**name, "object": "Horse"}, {**pose, "object": "Horse"}), ["", ""])


def curves(obj):
    data = obj.animation_data
    return data.action.layers[0].strips[0].channelbag(data.action_slot).fcurves


def scenes_rig():
    """An armature with two bones."""
    obj = bpy.data.objects.new("Rig", bpy.data.armatures.new("Rig"))
    bpy.context.scene.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode="EDIT")
    for x, name in enumerate(("Arm", "Leg")):
        bone = obj.data.edit_bones.new(name)
        bone.head, bone.tail = (x, 0, 0), (x, 0, 1)
    bpy.ops.object.mode_set(mode="OBJECT")
    return obj
