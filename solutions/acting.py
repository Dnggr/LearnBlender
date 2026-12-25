"""The clips of the fighter in lessons 7-05 to 7-08: poses at frames, as the learner sets them in Pose Mode.

A pose is what `rigging.complete` takes: how far some bones move, and how they turn, both in the directions of the world.
"""

import bpy

import animating
import rigging

CHANNELS = ("location", "rotation_quaternion", "scale")


def pose(rig, moves=(), turns=()):
    """A pose from nothing: all bones go to their rest pose first, as with A, Alt + G, Alt + R."""
    for bone in rig.pose.bones:
        bone.matrix_basis.identity()
        bone.location, bone.rotation_quaternion, bone.scale = (0, 0, 0), (1, 0, 0, 0), (1, 1, 1)
    change(rig, moves, turns)


def change(rig, moves=(), turns=()):
    """More of a pose, on top of what is there."""
    for bone, by in moves:
        rigging.move(rig, bone, by)
    for by in turns:
        rigging.turn(rig, *by)


def press_i(rig, frame: int, bones=None):
    """I in Pose Mode, with all bones selected or only some."""
    for bone in bones or rig.pose.bones.keys():
        for channel in CHANNELS:
            rig.pose.bones[bone].keyframe_insert(channel, frame=frame, group=bone)


def copy_keys(rig, frame: int, to: int, bones=None):
    """Shift + D over the Timeline: what was set at one frame comes again at another."""
    for curve in animating.curves_of(rig):
        if bones and not any(curve.data_path.startswith(f'pose.bones["{bone}"]') for bone in bones):
            continue
        if any(round(point.co.x) == frame for point in curve.keyframe_points):
            curve.keyframe_points.insert(to, curve.evaluate(frame))


def new_action(rig, name: str):
    """An empty action with a name. The learner gives the name later, and that ends the same."""
    data = rig.animation_data_create()
    data.action = bpy.data.actions.new(name)
    data.action.use_fake_user = True
    return data.action


BREATH = {"moves": [("Hips", (0, 0, -0.04))], "turns": [("Chest", "X", 5), ("Upper Arm.L", "Y", 4), ("Upper Arm.R", "Y", -4)]}


def idle(rig, stance=rigging.STANCE, breath=BREATH, middle=25, last=49, flame=(13, 37), sword=31, name="Idle"):
    """A clip in which the fighter waits. Without `flame` or `sword`, that part has no frames of its own."""
    new_action(rig, name)
    pose(rig, **stance)
    press_i(rig, 1)
    change(rig, **breath)
    press_i(rig, middle)
    copy_keys(rig, 1, last)
    for frame, lean in zip(flame or (), (14, -14)):
        bpy.context.scene.frame_set(frame)
        change(rig, turns=[("Flame", "Y", lean)])
        press_i(rig, frame, ["Flame"])
    if sword:
        bpy.context.scene.frame_set(sword)
        change(rig, turns=[("Hand.R", "X", 10)])
        press_i(rig, sword, ["Hand.R"])
    animating.set_range(1, last - 1)
    bpy.context.scene.frame_set(1)


def kit() -> list:
    """What a starter file needs: the body, its rig and what hangs on it."""
    return [bpy.data.objects[name] for name in ("Fighter", "Rig", "Sword", "Shield")]


def export(path, stages: dict, clips: dict, apart=None, between=None):
    """The build.json of a lesson with the finished fighter."""
    handles = rigging.HANDLES
    rigging.export_rig(
        path, stages, [*rigging.PARENTS, *handles],
        loose=(rigging.HIPS, *rigging.LOOSE, *handles), props={"sword": "Sword", "shield": "Shield"}, clips=clips, apart=apart, between=between,
    )
