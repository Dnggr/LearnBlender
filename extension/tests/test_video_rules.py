"""Tests of the rules about a turntable and the video that comes out of it."""

import math
import tempfile
import time
import unittest
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector

import scenes
from blearn import checker, video_rules


def box(name, size, at):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1)
    bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    return scenes._placed(bm, name, at)


def keys(obj, channel, *pairs, linear=True):
    """A keyframe for each frame and value."""
    for frame, value in pairs:
        setattr(obj, channel, value)
        obj.keyframe_insert(channel, frame=frame)
    if linear:
        action = obj.animation_data.action
        for bag in action.layers[0].strips[0].channelbags:
            for curve in bag.fcurves:
                for point in curve.keyframe_points:
                    point.interpolation = "LINEAR"


def number(value, size=4):
    return value.to_bytes(size)


def part(name, *content):
    body = b"".join(content)
    return number(len(body) + 8) + name + body


def mp4(frames=48, ticks=24, width=960, height=540, codec=b"avc1", sound=False, listing_first=False):
    """The skeleton of an MPEG-4 file: the list of its pictures, and no pictures."""
    look = part(codec, bytes(24), number(width, 2), number(height, 2), bytes(50))
    table = part(b"stbl", part(b"stsd", bytes(4), number(1), look), part(b"stts", bytes(4), number(1), number(frames), number(1)))
    film = part(b"trak", part(b"tkhd", bytes(84)), part(b"mdia", part(b"mdhd", bytes(12), number(ticks), number(frames), bytes(4)), part(b"hdlr", bytes(8), b"vide", bytes(13)), part(b"minf", table)))
    music = part(b"trak", part(b"mdia", part(b"hdlr", bytes(8), b"soun", bytes(13)))) if sound else b""
    listing = part(b"moov", part(b"mvhd", bytes(100)), music, film)
    pictures = part(b"mdat", bytes(1000))
    return part(b"ftyp", b"isom", bytes(4)) + (listing + pictures if listing_first else pictures + listing)


class VideoRuleTests(unittest.TestCase):
    def setUp(self):
        scenes.reset()
        self.scene = bpy.context.scene
        self.scene.frame_start, self.scene.frame_end = 1, 48
        self.model = box("Model", (1, 0.6, 1.5), (0, 0, 0.75))
        self.empty = bpy.data.objects.new("Empty", None)
        self.camera = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
        for obj in (self.empty, self.camera):
            self.scene.collection.objects.link(obj)
        self.camera.location, self.camera.rotation_euler = (0, -6, 2), (math.radians(78), 0, 0)
        self.scene.camera = self.camera

    def hang(self, first=0, last=360, end=49, linear=True):
        self.camera.parent = self.empty
        keys(self.empty, "rotation_euler", (1, (0, 0, math.radians(first))), (end, (0, 0, math.radians(last))), linear=linear)
        self.scene.frame_set(1)

    def check(self, rule, detail="", **options):
        bpy.context.view_layer.update()
        frame = self.scene.frame_current
        [result] = checker.run_checks(bpy.context, {"checks": [{"rule": rule, "label": "", "hint": "Do this.", **options}]})
        self.assertEqual((result["ok"], result["detail"][: len(detail)] if detail else result["detail"]), (not detail, detail))
        self.assertEqual(self.scene.frame_current, frame)

    def turntable(self, round="", even=""):
        self.check("turntable_round", round, name="Model")
        self.check("turntable_even", even, name="Model")

    def edit(self):
        bpy.context.view_layer.objects.active = self.model
        bpy.ops.object.mode_set(mode="EDIT")

    # turntable_round and turntable_even

    def test_a_turntable_passes_in_both_modes_and_in_every_frame(self):
        self.hang()
        self.turntable()
        self.scene.frame_set(20)
        self.turntable()
        self.edit()
        self.turntable()

    def test_both_directions_two_turns_and_any_start_pass(self):
        for first, last in ((0, -360), (90, 450), (0, 720)):
            self.empty.animation_data_clear()
            self.hang(first, last)
            self.turntable()

    def test_other_ways_of_turning_pass(self):
        # A quaternion that turns in quarters.
        self.camera.parent = self.empty
        self.empty.rotation_mode = "QUATERNION"
        pairs = [(1 + 6 * step, (math.cos(math.radians(22.5) * step), 0, 0, math.sin(math.radians(22.5) * step))) for step in range(9)]
        keys(self.empty, "rotation_quaternion", *pairs)
        self.turntable()

    def test_a_model_that_turns_before_a_still_camera_passes(self):
        keys(self.model, "rotation_euler", (1, (0, 0, 0)), (49, (0, 0, 2 * math.pi)))
        self.scene.frame_set(7)
        self.turntable()

    def test_a_keyed_camera_with_track_to_passes(self):
        circle = [(1 + 2 * step, (6 * math.sin(math.radians(15) * step), -6 * math.cos(math.radians(15) * step), 2)) for step in range(25)]
        keys(self.camera, "location", *circle)
        rule = self.camera.constraints.new("TRACK_TO")
        rule.target, rule.track_axis, rule.up_axis = self.model, "TRACK_NEGATIVE_Z", "UP_Y"
        self.turntable()
        self.check("turntable_sees", name="Model", least=0.3)

    def test_nothing_that_turns(self):
        self.turntable('The camera does not go around "Model". "Camera" has no parent, so nothing turns it', 'The camera does not go around "Model"')

    def test_a_camera_that_turns_on_its_own_spot(self):
        keys(self.camera, "rotation_euler", (1, (1.3, 0, 0)), (49, (1.3, 0, 2 * math.pi)))
        self.turntable('The camera does not go around "Model"', 'The camera does not go around "Model"')

    def test_half_a_turn(self):
        self.hang(0, 180)
        self.turntable('The camera goes only 176° around "Model" from frame 1 to 48, needs 360°', "The camera jumps by 176° from frame 48 back to frame 1")

    def test_there_and_back(self):
        self.hang()
        keys(self.empty, "rotation_euler", (1, (0, 0, 0)), (40, (0, 0, 7)), (49, (0, 0, 6.2832)))
        self.check("turntable_round", "The camera goes back for a part of the way", name="Model")

    def test_an_empty_beside_the_model(self):
        self.empty.location.x = 3
        self.hang()
        self.check("turntable_round", 'The camera is 3.2 m from "Model" in one frame', name="Model")

    def test_soft_keyframes(self):
        self.hang(linear=False)
        self.turntable("", "The camera is slow at frame 1 and fast at frame")

    def test_the_same_picture_twice(self):
        self.hang(end=48)
        self.turntable("", "The picture of frame 48 is that of frame 1 again")

    def test_a_missing_step(self):
        self.scene.frame_end = 47
        self.hang()
        self.turntable("", "The camera jumps by 15° from frame 47 back to frame 1, and all other steps are 7.5°")

    def test_a_camera_that_climbs(self):
        self.hang()
        keys(self.empty, "location", (1, (0, 0, 0)), (49, (0, 0, 2)))
        self.check("turntable_even", "The camera is at another height or distance in frame 48 than in frame 1", name="Model")

    def test_what_can_not_be_followed_is_said(self):
        self.hang()
        self.empty.driver_add("rotation_euler", 2).driver.expression = "frame"
        self.turntable('"Empty" is moved by a driver', '"Empty" is moved by a driver')
        self.empty.driver_remove("rotation_euler", 2)
        self.camera.constraints.new("FOLLOW_PATH")
        self.turntable('"Camera" has the constraint "Follow Path"', '"Camera" has the constraint "Follow Path"')
        self.camera.constraints[0].mute = True
        self.turntable()

    def test_no_camera_and_no_model(self):
        self.scene.camera = None
        self.turntable("The scene has no active camera", "The scene has no active camera")
        self.scene.camera = self.camera
        self.model.name = "Other"
        self.turntable('No object named "Model"', 'No object named "Model"')

    def test_a_model_without_a_size(self):
        self.hang()
        self.model.scale.x = 0
        self.turntable('"Model" is flat, because a Scale is 0', '"Model" is flat, because a Scale is 0')

    # turntable_sees

    def test_a_model_in_the_picture_passes(self):
        self.hang()
        self.check("turntable_sees", name="Model", least=0.4)
        self.edit()
        self.check("turntable_sees", name="Model", least=0.4)

    def test_a_dense_model_is_fast(self):
        """Each point is looked at in each of 48 frames."""
        self.hang()
        mesh = bpy.data.meshes.new("Dense")
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1, matrix=Matrix.Diagonal((1, 0.6, 1.5, 1)))
        bmesh.ops.subdivide_edges(bm, edges=bm.edges, cuts=110, use_grid_fill=True)
        bm.to_mesh(mesh)
        bm.free()
        self.model.data = mesh
        start = time.perf_counter()
        self.check("turntable_sees", name="Model", least=0.4)
        self.assertLess(time.perf_counter() - start, 1.5)

    def test_too_small_and_too_near(self):
        self.hang()
        self.check("turntable_sees", 'In frame ', name="Model", least=0.9)
        self.camera.location = (0, -2.2, 1.2)
        self.check("turntable_sees", 'In frame 1 "Model" is cut off', name="Model", least=0.4)
        self.camera.location = (0, 6, 2)
        self.check("turntable_sees", 'In frame 1 "Model" is beside or behind the camera', name="Model", least=0.4)

    def test_only_one_side_is_cut_off(self):
        self.model.scale.y = 6
        bpy.context.view_layer.update()
        self.hang()
        self.check("turntable_sees", 'In frame ', name="Model", least=0.2)

    def test_something_in_front(self):
        self.hang()
        wall = box("Wall", (4, 0.2, 4), (0, 3, 1))
        self.check("turntable_sees", 'In frame 21 "Wall" is in front of "Model"', name="Model", least=0.4)
        wall.hide_render = True
        self.check("turntable_sees", name="Model", least=0.4)

    def test_a_thing_that_must_not_be_there(self):
        self.hang()
        self.check("turntable_sees", name="Model", least=0.4, without=["Brazier"])
        brazier = box("Brazier", (0.2, 0.2, 0.2), (0, 0, 1))
        self.check("turntable_sees", '"Brazier" is still in the video. ', name="Model", least=0.4, without=["Brazier"])
        brazier.hide_set(True)
        self.check("turntable_sees", '"Brazier" is still in the video, also when you hide it with H. ', name="Model", least=0.4, without=["Brazier"])
        brazier.hide_render = True
        self.check("turntable_sees", name="Model", least=0.4, without=["Brazier"])

    # A rig with a sword

    def rig(self):
        data = bpy.data.armatures.new("Rig")
        rig = bpy.data.objects.new("Rig", data)
        self.scene.collection.objects.link(rig)
        bpy.context.view_layer.objects.active = rig
        bpy.ops.object.mode_set(mode="EDIT")
        bone = data.edit_bones.new("Hand")
        bone.head, bone.tail = (0, 0, 0.8), (0, 0, 1)
        bpy.ops.object.mode_set(mode="OBJECT")
        self.model.parent = rig
        sword = box("Sword", (0.05, 0.05, 1), (0, 0, 0))
        sword.parent, sword.parent_type, sword.parent_bone = rig, "BONE", "Hand"
        hand = rig.pose.bones["Hand"]
        hand.rotation_mode = "XYZ"
        for frame, turn in ((1, 0), (20, 90), (33, 0)):
            hand.rotation_euler.x = math.radians(turn)
            hand.keyframe_insert("rotation_euler", frame=frame)
        rig.animation_data.action.name = "Attack"
        self.scene.frame_set(1)
        return rig, sword

    def test_a_thing_on_a_bone_is_followed(self):
        rig, sword = self.rig()
        self.hang()
        bpy.context.view_layer.update()
        hands = video_rules._Hands(rig)
        tip = sword.matrix_world @ Vector((0, 0, 0.5))
        moved = hands.moved(sword, 20, 1) @ tip
        self.scene.frame_set(20)
        bpy.context.view_layer.update()
        self.assertLess((sword.matrix_world @ Vector((0, 0, 0.5)) - moved).length, 1e-4)
        self.scene.frame_set(1)
        self.check("turntable_sees", name="Model", least=0.4)
        sword.scale.z = 4
        self.check("turntable_sees", 'In frame ', name="Model", least=0.4)

    def test_a_part_that_no_render_shows(self):
        _rig, sword = self.rig()
        self.hang()
        for obj in (sword, self.model):
            obj.hide_set(True)  # the eye in the Outliner: it still renders
            self.check("turntable_sees", name="Model", least=0.4)
            obj.hide_set(False)
            obj.hide_render = True
            self.check("turntable_sees", f'"{obj.name}" is not in the render, so the video does not show it. In the Outliner, click the camera icon beside "{obj.name}"', name="Model", least=0.4)
            obj.hide_render = False
        kit = bpy.data.collections.new("Kit")
        self.scene.collection.children.link(kit)
        kit.objects.link(sword)
        self.scene.collection.objects.unlink(sword)
        self.check("turntable_sees", name="Model", least=0.4)
        kit.hide_render = True
        self.check("turntable_sees", '"Sword" is not in the render, so the video does not show it. In the Outliner, click the camera icon beside its collection', name="Model", least=0.4)

    # clip_in_video

    def test_the_clip(self):
        rig, _sword = self.rig()
        clip = {"object": "Rig", "action": "Attack"}
        self.check("clip_in_video", **clip)
        self.scene.frame_end = 30
        self.check("clip_in_video", '"Attack" goes from frame 1 to 33, and the video from 1 to 30', **clip)
        self.scene.frame_end = 32  # the last picture is the first one again
        self.check("clip_in_video", **clip)
        action = rig.animation_data.action
        action.name = "Walk"
        self.check("clip_in_video", '"Rig" plays "Walk", needs "Attack"', **clip)
        action.name = "Attack"
        rig.animation_data.action = None
        self.check("clip_in_video", '"Rig" plays no clip, needs "Attack"', **clip)
        rig.animation_data.nla_tracks.new().strips.new("Attack", 1, action)
        self.scene.frame_end = 48
        self.check("clip_in_video", **clip)
        rig.data.pose_position = "REST"
        self.check("clip_in_video", '"Rig" stands in its Rest Position', **clip)
        rig.name = "Other"
        self.check("clip_in_video", 'No armature named "Rig"', **clip)

    # video_length and video_format

    def test_the_length(self):
        limits = {"seconds": [2, 4], "rates": [24, 30]}
        self.check("video_length", **limits)
        self.scene.frame_end = 24
        self.check("video_length", "24 frames at 24 fps are 1.0 seconds, needs 2 to 4", **limits)
        self.scene.render.fps = 60
        self.check("video_length", "Frame Rate is 60 fps, needs 24 to 30", **limits)
        self.scene.render.fps, self.scene.frame_step = 30, 2
        self.check("video_length", "Step under Frame Range is 2", **limits)

    def test_the_format(self):
        render = self.scene.render
        self.check("video_format", "Media Type is Image, needs Video")
        render.image_settings.media_type = "VIDEO"
        self.check("video_format", "Container is Matroska, needs MPEG-4")
        render.ffmpeg.format = "MPEG4"
        self.check("video_format")
        render.ffmpeg.codec = "AV1"
        self.check("video_format", "Video Codec is AV1, needs H.264")

    # video_beside

    def test_the_file(self):
        self.check("video_beside", "This file was never saved", width=960)
        with tempfile.TemporaryDirectory() as place:
            folder = Path(place)
            bpy.ops.wm.save_as_mainfile(filepath=str(folder / "work.blend"))
            self.check("video_beside", "There is no video in the folder", width=960)
            (folder / "turn.mkv").write_bytes(b"x")
            self.check("video_beside", '"turn.mkv" is no .mp4', width=960)
            for wrong, says in (
                (b"", "can't be played yet"),
                (b"\0" * 48, "can't be played yet"),
                (mp4()[:-40], "can't be played yet"),
                (mp4(width=480, height=270), "is 480 x 270, so it is a small test"),
                (mp4(frames=20), "has 20 pictures, and Start and End say 48"),
                (mp4(ticks=30), "plays 30 pictures in a second, and Frame Rate is 24 now"),
                (mp4(codec=b"hvc1"), "has the codec H.265, needs H.264"),
            ):
                (folder / "film.mp4").write_bytes(wrong)
                self.check("video_beside", f'"film.mp4" {says}', width=960)
            for right in (mp4(), mp4(sound=True), mp4(listing_first=True), mp4(frames=47), mp4(width=1920)):
                (folder / "Film 2.MP4").write_bytes(right)
                self.check("video_beside", width=960)

    def test_the_video_of_the_steps_does_not_count(self):
        with tempfile.TemporaryDirectory() as place:
            folder = Path(place)
            bpy.ops.wm.save_as_mainfile(filepath=str(folder / "work.blend"))
            (folder / "Turntable.mp4").write_bytes(mp4())
            asked = {"width": 960, "of_steps": "turntable.mp4"}
            self.scene.render.filepath = "//attack.mp4"
            self.check("video_beside", '"turntable.mp4" is the video of the steps', **asked)
            # Who films the fighter under this name again has the right one.
            for path in ("//turntable.mp4", "//turntable", str(folder / "turntable.mp4")):
                self.scene.render.filepath = path
                self.check("video_beside", **asked)
            self.scene.render.filepath = "//test.mp4"
            (folder / "attack.mp4").write_bytes(mp4())
            self.check("video_beside", **asked)

    def test_a_video_of_blender(self):
        with tempfile.TemporaryDirectory() as place:
            film = bpy.data.scenes.new("Film")
            film.sequence_editor_create().strips.new_effect("Plain", "COLOR", 1, frame_start=1, length=9)
            film.frame_end = 9
            render = film.render
            render.resolution_x, render.resolution_y, render.resolution_percentage = 64, 32, 100
            render.image_settings.media_type = "VIDEO"
            render.ffmpeg.format, render.filepath = "MPEG4", str(Path(place) / "film.mp4")
            bpy.ops.render.render(animation=True, scene="Film")
            self.assertEqual(video_rules._video(render.filepath), {"frames": 9, "rate": 24.0, "width": 64, "height": 32, "codec": "avc1"})


if __name__ == "__main__":
    unittest.main()
