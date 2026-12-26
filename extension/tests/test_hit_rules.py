"""Tests of the rules of lesson 10-07: the hit point of a weapon and the frame of the blow, in the scene and in the .fbx."""

import shutil
import tempfile
import unittest
from math import radians
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

import scenes
from blearn import checker

HANDS = ["Hand.R", "Hand.L"]
THERE = {"rig": "Rig", "point": "Hit Point"}
# How far the hand is turned about X at some frames: back, in front, and on.
BLOW = ((1, 0), (9, -60), (12, 80), (15, 100), (33, 0))


def fighter():
    """Hips, and a hand at a height of 1.2 m with a sword of 0.8 m that points up. An attack swings it to the front."""
    data = bpy.data.armatures.new("Rig")
    rig = bpy.data.objects.new("Rig", data)
    bpy.context.scene.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    for name, low, high in (("Hips", 0.9, 1.1), ("Chest", 1.1, 1.2), ("Hand.R", 1.2, 1.3)):
        bone = data.edit_bones.new(name)
        bone.head, bone.tail = (0, 0, low), (0, 0, high)
    data.edit_bones["Chest"].parent = data.edit_bones["Hips"]
    data.edit_bones["Hand.R"].parent = data.edit_bones["Chest"]
    bpy.ops.object.mode_set(mode="OBJECT")
    sword = scenes.make_box(size=(0.06, 0.02, 0.8), name="Sword")
    sword.location = (0, 0, 1.6)
    hang(sword, rig, "Hand.R")
    clip(rig, "Attack", BLOW)
    return rig


def clip(rig, name, blow):
    hand = rig.pose.bones["Hand.R"]
    hand.rotation_mode = "XYZ"
    rig.animation_data_create().action = None
    for frame, angle in blow:
        hand.rotation_euler = (radians(angle), 0, 0)
        hand.keyframe_insert("rotation_euler", frame=frame)
    rig.animation_data.action.name = name
    rig.animation_data.action.use_fake_user = True
    bpy.context.scene.frame_set(1)
    return rig.animation_data.action


def hang(obj, above, bone=None):
    bpy.context.view_layer.update()
    here = obj.matrix_world.copy()
    obj.parent, obj.parent_type = above, "BONE" if bone else "OBJECT"
    obj.parent_bone = bone or ""
    bpy.context.view_layer.update()
    obj.matrix_world = here
    bpy.context.view_layer.update()


def add_point(at=(0, 0, 1.8), above="Sword", name="Hit Point"):
    ball = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(ball)
    ball.location = at
    if above:
        hang(ball, bpy.data.objects[above])
    return ball


def mark(name, frame):
    return bpy.context.scene.timeline_markers.new(name, frame=frame)


class HitRuleTests(unittest.TestCase):
    def setUp(self):
        scenes.reset()
        self.folder = Path(tempfile.mkdtemp(prefix="blearn-"))
        self.addCleanup(shutil.rmtree, self.folder)
        self.rig = fighter()

    def export(self, **options):
        bpy.ops.wm.save_as_mainfile(filepath=str(self.folder / "work.blend"))
        bpy.ops.export_scene.fbx(filepath=str(self.folder / "fighter.fbx"), apply_scale_options="FBX_SCALE_ALL", add_leaf_bones=False, use_armature_deform_only=True, **options)

    def check(self, rule, detail="", **options):
        [result] = checker.run_checks(bpy.context, {"checks": [{"rule": rule, "label": "", "hint": "Do this.", **options}]})
        self.assertEqual((result["ok"], result["detail"]), (not detail, detail))

    def test_the_point_hangs_on_the_hand(self):
        def held(detail=""):
            self.check("hit_point_held", detail, **THERE, bones=HANDS)

        held('No object named "Hit Point" in this scene')
        ball = add_point(name="Empty")
        held('No object named "Hit Point" in this scene. The empty "Empty" has another name')
        ball.name = "Hit Point"
        held()
        bpy.context.scene.frame_set(12)
        held()
        hang(ball, self.rig, "Hand.R")
        held()
        hang(ball, self.rig, "Chest")
        held('"Hit Point" hangs on the bone "Chest", and not on a hand')
        hang(ball, self.rig)
        held('"Hit Point" hangs on "Rig", and not on a hand')
        ball.parent = None
        held('"Hit Point" hangs on nothing, so it stays in the air when the weapon moves')

    def test_a_bone_can_be_the_point(self):
        bpy.context.view_layer.objects.active = self.rig
        bpy.ops.object.mode_set(mode="EDIT")
        bone = self.rig.data.edit_bones.new("Hit Point")
        bone.head, bone.tail, bone.parent = (0, 0, 1.8), (0, 0, 1.9), self.rig.data.edit_bones["Hand.R"]
        bpy.ops.object.mode_set(mode="OBJECT")
        mark("Attack", 12)
        self.export()
        self.check("hit_point_held", **THERE, bones=HANDS)
        self.check("hit_point_in_blade", **THERE, bones=HANDS)
        self.check("fbx_hit_point", file="fighter.fbx", **THERE, bones=HANDS)
        self.check("hit_lands", file="fighter.fbx", **THERE, action="Attack")

    def test_the_point_is_in_the_blade(self):
        def inside(detail=""):
            for mode in ("OBJECT", "EDIT"):
                bpy.context.view_layer.objects.active = bpy.data.objects["Sword"]
                bpy.ops.object.mode_set(mode=mode)
                self.check("hit_point_in_blade", detail, **THERE, bones=HANDS)
            bpy.ops.object.mode_set(mode="OBJECT")

        ball = add_point()
        inside()
        for place, detail in (
            ((0, 0, 1.3), '"Hit Point" is at the grip, 5 cm from the hand. "Sword" reaches 75 cm'),
            ((0.2, 0, 1.8), '"Hit Point" is 17 cm away from "Sword"'),
            ((0, 0, 2.3), '"Hit Point" is 30 cm away from "Sword"'),
        ):
            ball.matrix_world.translation = place
            bpy.context.view_layer.update()
            inside(detail)
        ball.matrix_world.translation = (0, 0, 2)
        bpy.context.view_layer.update()
        inside()
        ball.parent = None
        inside('"Hit Point" does not hang on a hand yet')

    def test_each_attack_has_a_marker(self):
        def marked(detail=""):
            self.check("hit_marked", detail, actions=["Attack", "Heavy"], later=4)

        marked('No marker in the Timeline has the name "Attack"')
        mark("Attack", 12)
        marked('No marker in the Timeline has the name "Heavy". There is "Attack" at 12')
        heavy = mark(" heavy", 20)
        marked('There is no action named "Heavy" in this file')
        clip(self.rig, "Heavy", BLOW)
        marked()
        for frame, detail in ((15, '"Heavy" hits at frame 15 and "Attack" at 12. "Heavy" must hit at frame 16 or later'), (40, 'The marker "Heavy" is at frame 40, and the clip goes from 1 to 33')):
            heavy.frame = frame
            marked(detail)
        heavy.frame = 16
        marked()
        mark("Heavy", 18)
        marked('2 markers have the name "Heavy", at the frames 16 and 18')

    def test_the_point_is_in_the_file(self):
        def arrived(detail=""):
            self.check("fbx_hit_point", detail, file="fighter.fbx", **THERE, bones=HANDS)

        ball = add_point()
        self.export()
        arrived()
        bpy.context.scene.frame_set(12)
        arrived()
        ball.location.z -= 0.2
        bpy.context.view_layer.update()
        arrived('"Hit Point" is 60 cm from the hand in "fighter.fbx", and 40 cm now. Export it again')
        self.export(object_types={"ARMATURE", "MESH"})
        arrived('"Hit Point" is not in "fighter.fbx"')
        hang(ball, self.rig)
        self.export()
        arrived('"Hit Point" does not hang on a hand in "fighter.fbx"')

    def test_the_blow_lands(self):
        def lands(detail="", action="Attack", **options):
            self.check("hit_lands", detail, file="fighter.fbx", **THERE, action=action, **options)

        add_point()
        clip(self.rig, "Heavy", [(1 + (frame - 1) * 2, angle) for frame, angle in BLOW])
        clip(self.rig, "Upward", [(1, 0), (12, 170), (16, 80), (33, 0)])
        self.export()
        lands('No marker in the Timeline has the name "Attack"')
        marker = mark("Attack", 12)
        lands()
        bpy.context.scene.frame_set(20)
        lands()
        marker.frame = 9
        lands('At frame 9 of "Attack", "Hit Point" is 52 cm behind the hips, needs 40 cm in front or more')
        marker.frame = 20
        lands('The blow is over at frame 20 of "Attack". The weapon is fastest just before frame 12')
        marker.frame = 12
        mark("Heavy", 23)
        lands(action="Heavy")
        lands('"Heavy" hits the same place as "Attack", from the same side', action="Heavy", unlike="Attack")
        mark("Upward", 16)
        lands(action="Upward", unlike="Attack")
        mark("Late", 5)
        lands('"Late" is not in "fighter.fbx"', action="Late")

    def test_a_fighter_that_looks_another_way(self):
        add_point()
        mark("Attack", 12)
        self.rig.rotation_euler.z = radians(180)
        self.export()
        self.check("hit_lands", '"Rig" is turned in "fighter.fbx", so the fighter does not look to the front, along -Y. In Object Mode, click it, press Alt + R, and export again', file="fighter.fbx", **THERE, action="Attack")

    def test_a_rig_that_is_turned_for_a_picture_after_the_export(self):
        add_point()
        marker = mark("Attack", 12)
        self.export()
        self.rig.rotation_euler.z = radians(-70)
        self.check("hit_lands", file="fighter.fbx", **THERE, action="Attack")
        marker.frame = 9
        self.check("hit_lands", 'At frame 9 of "Attack", "Hit Point" is 52 cm behind the hips, needs 40 cm in front or more', file="fighter.fbx", **THERE, action="Attack")

    def test_a_small_fighter_has_a_short_reach(self):
        add_point()
        marker = mark("Attack", 12)
        # All of it is 40 percent as large, and all scales are applied.
        size = Matrix.Scale(0.4, 4)
        self.rig.data.transform(size)
        bpy.data.objects["Sword"].data.transform(size)
        for name in ("Sword", "Hit Point"):
            thing = bpy.data.objects[name]
            thing.location *= 0.4
            thing.matrix_parent_inverse.translation *= 0.4
        self.export()
        self.check("hit_lands", file="fighter.fbx", **THERE, action="Attack")
        marker.frame = 9
        self.check("hit_lands", 'At frame 9 of "Attack", "Hit Point" is 21 cm behind the hips, needs 23 cm in front or more', file="fighter.fbx", **THERE, action="Attack")

    def test_an_empty_that_was_made_small_with_s(self):
        add_point().scale = (0.3, 0.3, 0.3)
        self.export()
        self.check("fbx_scale", file="fighter.fbx")
        bpy.data.objects["Sword"].scale = (1.2, 1.2, 1.2)
        self.export()
        self.check("fbx_scale", '"Sword" has the scale 1.2 in "fighter.fbx", needs 1. It comes from Blender: in Object Mode, click it, press Ctrl + A with the mouse over the viewport and choose Scale. Then export again', file="fighter.fbx")

    def test_a_point_that_stays_does_not_strike(self):
        add_point(at=(0, -0.8, 1.2), above="Rig")
        mark("Attack", 12)
        self.export()
        self.check("hit_lands", '"Hit Point" does not move in "Attack" in "fighter.fbx"', file="fighter.fbx", **THERE, action="Attack")

    def test_the_file_and_blender_agree_on_the_place(self):
        from blearn import hit_rules

        ball = add_point()
        self.export()
        moves = hit_rules._Moves(str(self.folder / "fighter.fbx"))
        for frame in (1, 9, 12, 20):
            bpy.context.scene.frame_set(frame)
            place = moves.place(moves.find("Hit Point"), moves.clip("Rig", "Attack"), (frame - 1) / 24)
            self.assertLess((place - Vector(ball.matrix_world.translation)).length, 0.002)


if __name__ == "__main__":
    unittest.main(argv=["blender"])
