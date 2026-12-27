"""Tests of the rules about what an exported .fbx holds. Every file is written by Blender's own export."""

import shutil
import tempfile
import unittest
from math import radians
from pathlib import Path

import bpy
from mathutils import Euler, Matrix

import scenes
from blearn import checker

CLEAN = {"apply_scale_options": "FBX_SCALE_ALL", "bake_space_transform": True}
RIGGED = {"apply_scale_options": "FBX_SCALE_ALL", "add_leaf_bones": False, "use_armature_deform_only": True}


def chest():
    """A box with its origin under it. The face at the front has the material "Lock"."""
    box = scenes.make_box(size=(0.9, 0.6, 0.5), name="Chest")
    box.data.transform(Matrix.Translation((0, 0, 0.25 - box.location.z)))
    box.location = (0, 0, 0)
    for name in ("Wood", "Lock"):
        box.data.materials.append(bpy.data.materials.new(name))
    for face in box.data.polygons:
        face.material_index = int(face.normal.y < -0.9)
    bpy.context.view_layer.update()
    return box


def fighter():
    """Two bones that move a box, a handle that moves nothing, and two clips."""
    data = bpy.data.armatures.new("Rig")
    rig = bpy.data.objects.new("Rig", data)
    bpy.context.scene.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    for name, low, high in (("Hips", 0, 1), ("Chest", 1, 2), ("Look", 3, 3.2)):
        bone = data.edit_bones.new(name)
        bone.head, bone.tail = (0, 0, low), (0, 0, high)
    data.edit_bones["Chest"].parent = data.edit_bones["Hips"]
    data.edit_bones["Look"].use_deform = False
    bpy.ops.object.mode_set(mode="OBJECT")
    for name, last in (("Idle", 25), ("Walk", 13)):
        rig.animation_data_create().action = None
        for frame in (1, last):
            rig.pose.bones["Hips"].location.x = frame / 100
            rig.pose.bones["Hips"].keyframe_insert("location", frame=frame)
        rig.animation_data.action.name = name
        rig.animation_data.action.use_fake_user = True
    return rig


class FbxRuleTests(unittest.TestCase):
    def setUp(self):
        scenes.reset()
        self.folder = Path(tempfile.mkdtemp(prefix="blearn-"))
        self.addCleanup(shutil.rmtree, self.folder)

    def save(self):
        bpy.ops.wm.save_as_mainfile(filepath=str(self.folder / "work.blend"))

    def export(self, **options):
        bpy.ops.export_scene.fbx(filepath=str(self.folder / "prop.fbx"), **options)

    def check(self, rule, detail="", hint="Do this.", **options):
        [result] = checker.run_checks(bpy.context, {"checks": [{"rule": rule, "label": "", "hint": "Do this.", **options}]})
        self.assertEqual((result["ok"], result["detail"]), (not detail, detail))
        if detail:
            self.assertEqual(result["hint"], hint)

    def test_without_a_file_only_its_own_check_gives_advice(self):
        chest()
        self.check("fbx_scale", "This file was never saved, so it has no name yet", hint="", file="prop.fbx")
        self.check("file_beside", "This file was never saved, so it has no name yet", file="prop.fbx")
        self.save()
        missing = f'No file named "prop.fbx" in the folder "{self.folder.name}", where the open file is'
        self.check("fbx_scale", missing, hint="", file="prop.fbx")
        self.check("file_beside", missing, file="prop.fbx")
        (self.folder / "prop.fbx").write_text("a letter")
        self.check("fbx_scale", '"prop.fbx" can\'t be read as an FBX file. Export it again', hint="", file="prop.fbx")

    def test_what_is_in_the_file(self):
        chest()
        scenes.make_box(size=(2, 2, 2), name="Cube")
        self.save()
        self.export()
        self.check("fbx_holds", '"prop.fbx" holds "Cube" too', file="prop.fbx", objects=["Chest"])
        self.check("fbx_holds", file="prop.fbx", objects=["Chest", "Cube"])
        self.check("fbx_holds", file="prop.fbx", objects=["Chest"], others=True)
        for name, data in (("Camera", bpy.data.cameras.new("Camera")), ("Light", bpy.data.lights.new("Light", "POINT"))):
            bpy.context.scene.collection.objects.link(bpy.data.objects.new(name, data))
        self.export()
        self.check("fbx_holds", '"prop.fbx" holds "Camera", "Light" too', file="prop.fbx", objects=["Chest"], others=True)
        self.check("fbx_holds", '"Sword" is not in "prop.fbx"', file="prop.fbx", objects=["Chest", "Sword"])

    def test_scale_and_turn_of_each_way_to_export(self):
        chest()
        self.save()
        self.export()
        self.check("fbx_scale", '"Chest" has the scale 100 in "prop.fbx", needs 1', file="prop.fbx")
        self.check("fbx_straight", '"Chest" is turned by -90° around X in "prop.fbx", needs 0', file="prop.fbx")
        self.export(apply_scale_options="FBX_SCALE_ALL")
        self.check("fbx_scale", file="prop.fbx")
        self.check("fbx_straight", '"Chest" is turned by -90° around X in "prop.fbx", needs 0', file="prop.fbx")
        self.export(**CLEAN)
        self.check("fbx_scale", file="prop.fbx")
        self.check("fbx_straight", file="prop.fbx")
        camera = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
        camera.rotation_euler = (1, 0, 1)
        bpy.context.scene.collection.objects.link(camera)
        self.export(**CLEAN)
        self.check("fbx_scale", file="prop.fbx")
        self.check("fbx_straight", file="prop.fbx")
        self.export(**CLEAN | {"global_scale": 0.01})
        self.check("fbx_scale", '"prop.fbx" makes everything 0.01 times as big as it is in Blender', file="prop.fbx")

    def test_the_size_in_the_file_is_the_size_now(self):
        obj = chest()
        self.save()
        for options in ({}, CLEAN, {"apply_scale_options": "FBX_SCALE_UNITS"}):
            self.export(**options)
            self.check("fbx_same_size", file="prop.fbx", name="Chest")
        bevel = obj.modifiers.new("Bevel", "BEVEL")
        bevel.width = 0.02
        bpy.context.view_layer.update()
        self.check("fbx_same_size", '"Chest" has 12 triangles in "prop.fbx", and 44 now. Export it again with Apply Modifiers on', file="prop.fbx", name="Chest")
        self.export()
        self.check("fbx_same_size", file="prop.fbx", name="Chest")
        obj.modifiers.remove(bevel)
        self.export()
        shortest = min(range(3), key=lambda axis: obj.dimensions[axis])
        obj.scale[shortest] = 0.5
        bpy.context.view_layer.update()
        self.check("fbx_same_size", '"Chest" is as long as in "prop.fbx", but wider or narrower now. Export it again', file="prop.fbx", name="Chest")
        obj.scale = (2, 2, 2)
        bpy.context.view_layer.update()
        self.check("fbx_same_size", '"Chest" is 0.9 m long in "prop.fbx", and 1.8 m now. Export it again', file="prop.fbx", name="Chest")
        self.check("fbx_same_size", 'No object named "Sword" in this scene', hint="", file="prop.fbx", name="Sword")

    def test_a_turn_after_the_export_makes_the_file_old(self):
        obj = chest()
        self.save()
        sign = {"file": "prop.fbx", "name": "Chest", "material": "Lock"}
        # The turn stands in the file once in the mesh and once in the object, and never applied.
        for options in (CLEAN, {}, {"apply_scale_options": "FBX_SCALE_ALL"}):
            for turn, words in ((0, "to the front"), (90, "to the right"), (180, "to the back")):
                obj.rotation_euler.z = radians(turn)
                bpy.context.view_layer.update()
                self.export(**options)
                self.check("fbx_same_size", **sign)
                obj.rotation_euler.z = radians(turn - 90)
                bpy.context.view_layer.update()
                now = {0: "to the left", 90: "to the front", 180: "to the right"}[turn]
                self.check("fbx_same_size", f'The faces with "Lock" look {words} in "prop.fbx", and {now} now. Export it again', **sign)
                obj.rotation_euler.z = radians(turn + 20)
                bpy.context.view_layer.update()
                self.check("fbx_same_size", '"Chest" was turned a little after the export. Export it again', **sign)
        obj.rotation_euler.z = 0
        bpy.context.view_layer.update()
        self.export(**CLEAN)
        obj.data.materials[1].name = "Gold"
        self.check("fbx_same_size", 'No face in "prop.fbx" has the material "Gold". Export it again', **sign | {"material": "Gold"})
        # Without such faces now, looks_front gives the advice.
        self.check("fbx_same_size", **sign)

    def test_bones(self):
        fighter()
        self.save()
        self.export()
        self.check("fbx_bones", '"prop.fbx" has 2 bones that you never made, such as "Chest_end"', file="prop.fbx", rig="Rig")
        self.export(add_leaf_bones=False)
        self.check("fbx_bones", '"prop.fbx" has 1 bone without a part of the body, such as "Look"', file="prop.fbx", rig="Rig")
        self.export(**RIGGED)
        self.check("fbx_bones", file="prop.fbx", rig="Rig")

    def test_clips(self):
        rig = fighter()
        self.save()
        both = {"file": "prop.fbx", "rig": "Rig", "actions": ["Idle", "Walk"]}
        self.export(**RIGGED)
        self.check("fbx_clips", **both)
        self.check("fbx_clips", '"prop.fbx" has "Walk" too', **{**both, "actions": ["Idle"]})
        self.check("fbx_clips", '"Hit" is not in "prop.fbx". It has "Idle", "Walk"', **{**both, "actions": ["Idle", "Walk", "Hit"]})
        rig.animation_data.action = bpy.data.actions["Walk"]
        rig.pose.bones["Hips"].keyframe_insert("location", frame=20)
        self.check("fbx_clips", '"Walk" is 13 frames long in "prop.fbx", and 20 now. Export it again', **both)
        self.export(**RIGGED, bake_anim=False)
        self.check("fbx_clips", '"Idle", "Walk" are not in "prop.fbx". It has no clips at all', **both)

    def swing(self, rig, bone="Chest", angles=(0, 40, -40, 0), action="Walk", mode="QUATERNION", move=(0, 0, 0, 0)):
        """Keyframes at 1, 5, 9 and 13 that turn a bone about X and move it along X."""
        rig.animation_data.action = bpy.data.actions[action]
        part = rig.pose.bones[bone]
        part.rotation_mode = mode
        for frame, angle, far in zip((1, 5, 9, 13), angles, move):
            turn = Euler((radians(angle), 0, 0))
            part.rotation_euler, part.rotation_quaternion, part.location = turn, turn.to_quaternion(), (far, 0, 0)
            part.keyframe_insert("rotation_quaternion" if mode == "QUATERNION" else "rotation_euler", frame=frame)
            part.keyframe_insert("location", frame=frame)

    def test_a_clip_that_was_changed_after_the_export(self):
        for mode in ("QUATERNION", "XYZ", "ZYX"):
            with self.subTest(mode):
                scenes.reset()
                rig = fighter()
                self.save()
                both = {"file": "prop.fbx", "rig": "Rig", "actions": ["Idle", "Walk"]}
                old = 'In "Walk", the bone "Chest" moves in another way now than in "prop.fbx". Export it again'
                self.swing(rig, mode=mode)
                self.export(**RIGGED)
                self.check("fbx_clips", **both)
                # The scene is on another frame and plays another clip.
                rig.animation_data.action = bpy.data.actions["Idle"]
                bpy.context.scene.frame_set(7)
                self.check("fbx_clips", **both)
                self.swing(rig, angles=(0, 43, -40, 0), mode=mode)
                self.check("fbx_clips", old, **both)
                self.swing(rig, angles=(0, 40.5, -40, 0), mode=mode)
                self.check("fbx_clips", **both)
                # As far as before, but to the other side.
                self.swing(rig, angles=(0, 40, 40, 0), mode=mode)
                self.check("fbx_clips", old, **both)
                self.swing(rig, move=(0, 0.1, 0, 0), mode=mode)
                self.check("fbx_clips", old, **both)
                self.export(**RIGGED)
                self.check("fbx_clips", **both)

    def test_a_first_pose_that_was_changed_after_the_export(self):
        rig = fighter()
        self.save()
        both = {"file": "prop.fbx", "rig": "Rig", "actions": ["Idle", "Walk"]}
        self.swing(rig, action="Idle", angles=(0, 0, 0, 0))
        self.swing(rig, angles=(10, 10, 10, 10))
        self.export(**RIGGED)
        self.check("fbx_clips", **both)
        self.swing(rig, angles=(30, 30, 30, 30))
        self.assertFalse(checker.run_checks(bpy.context, {"checks": [{"rule": "fbx_clips", "label": "", "hint": "", **both}]})[0]["ok"])

    def test_each_way_to_export_keeps_the_moves(self):
        rig = fighter()
        self.swing(rig, move=(0, 0.2, -0.2, 0))
        both = {"file": "prop.fbx", "rig": "Rig", "actions": ["Idle", "Walk"]}
        for size in (1, 2.5):
            rig.scale = (size,) * 3
            bpy.context.view_layer.update()
            self.save()
            for options in (
                {}, RIGGED, {"apply_scale_options": "FBX_SCALE_UNITS"}, {"global_scale": 1.0, "axis_forward": "Y", "axis_up": "Z"}, {"bake_space_transform": True},
                {"primary_bone_axis": "X", "secondary_bone_axis": "Y"}, {"bake_anim_simplify_factor": 0.0}, {"bake_anim_use_all_bones": False}, {"bake_anim_step": 0.5},
            ):
                with self.subTest(size=size, **options):
                    self.export(**options)
                    self.check("fbx_clips", **both)

    def test_moves_that_do_not_come_from_keyframes_alone(self):
        """A bone pulled by another, one that is joined to its parent, and one with keyframes for one axis only."""
        rig = fighter()
        both = {"file": "prop.fbx", "rig": "Rig", "actions": ["Idle", "Walk"]}
        self.save()
        self.swing(rig)
        pull = rig.pose.bones["Chest"].constraints.new("IK")
        pull.target, pull.subtarget, pull.chain_count = rig, "Look", 2
        self.export(**RIGGED)
        self.check("fbx_clips", **both)
        rig.pose.bones["Chest"].constraints.remove(pull)
        bpy.context.view_layer.objects.active = rig
        bpy.ops.object.mode_set(mode="EDIT")
        rig.data.edit_bones["Chest"].use_connect = True
        bpy.ops.object.mode_set(mode="OBJECT")
        self.swing(rig, move=(0, 0.3, 0, 0))
        self.export(**RIGGED)
        self.check("fbx_clips", **both)
        curves = bpy.data.actions["Walk"].layers[0].strips[0].channelbags[0].fcurves
        curves.remove(next(curve for curve in curves if curve.data_path.endswith("rotation_quaternion") and curve.array_index == 2))
        rig.pose.bones["Chest"].rotation_quaternion.y = 0.7
        self.export(**RIGGED)
        rig.pose.bones["Chest"].rotation_quaternion.y = 0
        self.check("fbx_clips", **both)

    BOTH = {"file": "prop.fbx", "rig": "Rig", "actions": ["Idle", "Walk"]}

    def walks(self, change, detail="", **options):
        """Export the clips after `change` was made to the rig and the curves of its walk, and check them at once."""
        scenes.reset()
        rig = fighter()
        self.swing(rig, move=(0, 0.2, -0.2, 0))
        change(rig, bpy.data.actions["Walk"].layers[0].strips[0].channelbags[0].fcurves)
        bpy.context.view_layer.update()
        self.save()
        self.export(**RIGGED | options)
        self.check("fbx_clips", detail, **self.BOTH)
        return rig

    def test_clips_that_were_just_exported(self):
        """Whatever is done to a rig or a clip, the file is up to date right after the export."""

        def slid(to, stretch=1):
            def change(_rig, curves):
                for curve in curves:
                    for key in curve.keyframe_points:
                        key.co.x = key.co.x * stretch + to
                    curve.update()

            return change

        def size(bone, values, inherit="FULL"):
            def change(rig, _curves):
                rig.data.bones["Chest"].inherit_scale = inherit
                for frame, value in zip((1, 5, 9, 13), values):
                    rig.pose.bones[bone].scale = value
                    rig.pose.bones[bone].keyframe_insert("scale", frame=frame)

            return change

        def under(by):
            def change(rig, _curves):
                rig.parent = bpy.data.objects.new("Root", None)
                bpy.context.scene.collection.objects.link(rig.parent)
                rig.parent.scale = (by,) * 3

            return change

        def muted(_rig, curves):
            for curve in curves:
                curve.mute = "Chest" in curve.data_path

        def pulled(rig, _curves):
            bpy.context.view_layer.objects.active = rig
            bpy.ops.object.mode_set(mode="EDIT")
            head = rig.data.edit_bones.new("Head")
            head.head, head.tail, head.parent = (0, 0, 2), (0, 0.1, 2.5), rig.data.edit_bones["Chest"]
            bpy.ops.object.mode_set(mode="OBJECT")
            rig.pose.bones["Look"].location = (1, 1, 0)
            pull = rig.pose.bones["Head"].constraints.new("IK")
            pull.target, pull.subtarget, pull.chain_count, pull.use_tail = rig, "Look", 1, False

        def driven(rig, _curves):
            rig.driver_add('pose.bones["Chest"].rotation_quaternion', 1).driver.expression = "0.5"

        def strip(rig, _curves):
            strip = rig.animation_data.nla_tracks.new().strips.new("Walk", 1, bpy.data.actions["Walk"])
            strip.use_reverse = True
            rig.animation_data.action = bpy.data.actions["Idle"]

        squashed, gone = ((1, 1, 1), (1.3, 0.6, 1.3), (0.7, 1.6, 0.7), (1, 1, 1)), ((1, 1, 1), (1, 1, 1), (0, 0, 0), (0, 0, 0))
        for name, change in {
            "ends between two frames": slid(0, 1.05), "starts between two frames": slid(0.5), "from frame 0": slid(-1), "from below 0": slid(-8), "from below 0, between two frames": slid(-7.3), "a scaled parent": under(0.1),
            "a bone that is scaled to nothing": size("Chest", gone), "a parent that is scaled to nothing": size("Hips", gone),
            "a mirrored bone": size("Chest", ((1, 1, 1), (-1, 1, 1), (1, 1, 1), (1, 1, 1))),
            "a squashed parent": size("Hips", squashed), "a squashed parent whose scale is not taken over": size("Hips", squashed, "NONE"),
            "muted curves": muted, "IK without Use Tail": pulled, "a driver on top of keyframes": driven, "a strip that runs backward": strip,
        }.items():
            with self.subTest(name):
                self.walks(change)
        with self.subTest("a small movement far away, which the export leaves out"):
            self.walks(lambda rig, _curves: self.swing(rig, move=(0, 8, 8.012, 8)))
        for step in (0.7, 2, 3):
            with self.subTest(step=step):
                self.walks(slid(0), bake_anim_step=step)
        with self.subTest("units of a centimeter"):
            self.walks(lambda _rig, _curves: setattr(bpy.context.scene.unit_settings, "scale_length", 0.01))
        # A change after the export is still seen in a file with fewer keyframes.
        self.swing(self.walks(slid(0), bake_anim_step=2), angles=(0, 60, -40, 0), move=(0, 0.2, -0.2, 0))
        self.check("fbx_clips", 'In "Walk", the bone "Chest" moves in another way now than in "prop.fbx". Export it again', **self.BOTH)

    def test_an_export_of_the_rest_position(self):
        self.walks(
            lambda rig, _curves: setattr(rig.data, "pose_position", "REST"),
            '"Rig" shows its rest position, and then the export leaves out how it moves. Click Pose Position in the Data tab of the Properties editor and export again',
        )

    def test_a_shape_that_was_changed_after_the_export(self):
        obj = chest()
        self.save()
        middle = obj.data.vertices[0].co.copy()
        obj.data.vertices[0].co = middle * 0.9
        bpy.context.view_layer.update()
        self.export(**CLEAN)
        self.check("fbx_same_size", file="prop.fbx", name="Chest")
        obj.data.vertices[0].co = middle * 0.7
        bpy.context.view_layer.update()
        self.check("fbx_same_size", '"Chest" is as big as in "prop.fbx", but has another shape now. Export it again', file="prop.fbx", name="Chest")

    def test_the_origin_is_under_the_object(self):
        obj = chest()
        self.check("pivot_below", name="Chest")
        obj.location = (1, 0, 0)
        self.check("pivot_below", '"Chest" is at (1.00, 0.00, 0.00), needs (0, 0, 0)', name="Chest")
        obj.location = (0, 0, 0)
        obj.data.transform(Matrix.Translation((0, 0, -0.25)))
        bpy.context.view_layer.update()
        self.check("pivot_below", 'The origin of "Chest" is 0.25 m above its underside', name="Chest")
        obj.data.transform(Matrix.Translation((0.3, 0, 0.25)))
        bpy.context.view_layer.update()
        self.check("pivot_below", 'The origin of "Chest" is 0.30 m from its middle along X', name="Chest")

    def test_edit_mode_shows_the_mesh_of_now(self):
        obj = chest()
        self.save()
        self.export(**CLEAN)
        twin = obj.copy()
        bpy.context.scene.collection.objects.link(twin)
        twin.location.x = 5
        # The one in Edit Mode may be the object itself, or a linked duplicate of it.
        for edited in (obj, twin):
            bpy.context.view_layer.objects.active = edited
            bpy.ops.object.mode_set(mode="EDIT")
            before = [tuple(vert.co) for vert in obj.data.vertices]
            bpy.ops.mesh.select_all(action="SELECT")
            bpy.ops.transform.rotate(value=3.14159265, orient_axis="Z")
            bpy.ops.transform.translate(value=(0, 0, 0.5))
            self.check("looks_front", 'The faces with "Lock" look to the back, seen with Numpad 1', name="Chest", material="Lock")
            self.check("pivot_below", 'The origin of "Chest" is 0.50 m below its underside', name="Chest")
            self.check("fbx_same_size", file="prop.fbx", name="Chest")
            bpy.ops.transform.resize(value=(2, 2, 2))
            self.check("fbx_same_size", '"Chest" is 0.9 m long in "prop.fbx", and 1.8 m now. Export it again', file="prop.fbx", name="Chest")
            # A check only reads: the mesh outside of Edit Mode is still the old one.
            self.assertEqual([tuple(vert.co) for vert in obj.data.vertices], before)
            bpy.ops.transform.resize(value=(0.5, 0.5, 0.5))
            bpy.ops.transform.translate(value=(0, 0, -0.5))
            bpy.ops.transform.rotate(value=3.14159265, orient_axis="Z")
            bpy.ops.object.mode_set(mode="OBJECT")

    def test_odd_meshes(self):
        self.save()
        mesh = bpy.data.meshes.new("Chest")
        obj = bpy.data.objects.new("Chest", mesh)
        bpy.context.scene.collection.objects.link(obj)
        bpy.context.view_layer.update()
        self.check("pivot_below", '"Chest" has no faces', name="Chest")
        self.check("looks_front", '"Chest" has no faces', name="Chest", material="Lock")

    def test_clips_at_another_frame_rate(self):
        fighter()
        bpy.context.scene.render.fps = 30
        self.save()
        self.export(**RIGGED)
        both = {"file": "prop.fbx", "rig": "Rig", "actions": ["Idle", "Walk"]}
        self.check("fbx_clips", **both)
        bpy.context.scene.render.fps = 24
        self.check("fbx_clips", 'All clips are faster in "prop.fbx" than now. Frame Rate was changed after the export. Export it again', **both)

    def test_the_origin_is_as_low_as_the_object(self):
        obj = chest()
        obj.location, obj.scale = (3, 0, 2), (1, 1, 0.6)
        bpy.context.view_layer.update()
        self.check("origin_below", name="Chest")
        for vert in obj.data.vertices:
            vert.co.z -= 0.2
        obj.scale.z = 1
        bpy.context.view_layer.update()
        self.check("origin_below", 'The origin of "Chest" is 0.20 m above its underside', name="Chest")

    def test_the_front(self):
        obj = chest()
        self.check("looks_front", name="Chest", material="Lock")
        self.check("looks_front", 'No face of "Chest" has a material named "Gold"', name="Chest", material="Gold")
        for turn, words in ((90, "look to the right, seen with Numpad 1"), (180, "look to the back, seen with Numpad 1"), (20, "look a little past the front")):
            obj.rotation_euler.z = turn * 3.14159265 / 180
            bpy.context.view_layer.update()
            self.check("looks_front", f'The faces with "Lock" {words}', name="Chest", material="Lock")
