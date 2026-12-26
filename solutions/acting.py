"""The clips of the fighter in lessons 7-05 to 7-08: poses at frames, as the learner sets them in Pose Mode.

A pose is what `rigging.complete` takes: how far some bones move, and how they turn, both in the directions of the world.
"""

import bpy

import animating
import facts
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


def enter_pose_mode(rig):
    """A click on the rig, and Ctrl + Tab."""
    facts.click(rig)
    bpy.ops.object.mode_set(mode="POSE")


def pick_bones(rig, *names):
    """A click on a bone, and Shift + clicks on more. Without names it is A: all of them."""
    for bone in rig.pose.bones:
        bone.select = not names or bone.name in names


def set_key(rig, frame: int, spec: dict, fresh=False):
    """The learner goes to a frame, sets a pose, and presses A and I. With `fresh`, the pose starts from the rest pose."""
    bpy.context.scene.frame_set(frame)
    (pose if fresh else change)(rig, **spec)
    pick_bones(rig)
    animating.insert_key()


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
    """What a starter file needs: the body, its rig and what hangs on it. All bones are selected, because the Timeline shows the keyframes of no others, even in Object Mode."""
    pick_bones(bpy.data.objects["Rig"])
    return [bpy.data.objects[name] for name in ("Fighter", "Rig", "Sword", "Shield")]


def export(path, stages: dict, clips: dict, apart=None, between=None, true_to: float = 0.012):
    """The build.json of a lesson with the finished fighter."""
    handles = rigging.HANDLES
    rigging.export_rig(
        path, stages, [*rigging.PARENTS, *handles],
        loose=(rigging.HIPS, *rigging.LOOSE, *handles), props={"sword": "Sword", "shield": "Shield"}, clips=clips, apart=apart, between=between, true_to=true_to,
    )


def flipped(spec: dict) -> dict:
    """The same pose for the other side, as Paste Pose Flipped makes it."""

    def other(bone):
        return f"{bone[:-2]}.{'R' if bone.endswith('.L') else 'L'}" if bone.endswith((".L", ".R")) else bone

    return {
        "moves": [(other(bone), (-x, y, z)) for bone, (x, y, z) in spec["moves"]],
        "turns": [(other(bone), axis, angle if axis == "X" else -angle) for bone, axis, angle in spec["turns"]],
    }


def _swing(part: float, bend=12.0) -> list:
    """The arms and the chest in a walk: at 1 the right arm is in front, at -1 the left one."""
    return [
        ("Spine", "Z", 5 * part), ("Chest", "Z", 7 * part), ("Upper Arm.L", "Y", 30), ("Upper Arm.R", "Y", -30),
        ("Upper Arm.R", "X", -28 * part), ("Upper Arm.L", "X", 28 * part), ("Lower Arm.R", "X", -bend - 12 * part), ("Lower Arm.L", "X", -bend + 12 * part),
    ]  # fmt: skip


# One step of a walk, with the left foot in front. The other step is each pose flipped, 12 frames later.
CONTACT = {"moves": [("Hips", (0, 0, -0.07)), ("Foot IK.L", (0, -0.28, 0.02)), ("Foot IK.R", (0, 0.28, 0.06))], "turns": [("Foot IK.L", "X", -20), ("Foot IK.R", "X", 35), *_swing(1)]}
DOWN = {"moves": [("Hips", (0, 0, -0.11)), ("Foot IK.L", (0, -0.14, 0)), ("Foot IK.R", (0, 0.27, 0.12))], "turns": [("Foot IK.R", "X", 50), *_swing(0.7)]}
PASSING = {"moves": [("Hips", (0, 0, -0.03)), ("Foot IK.R", (0, 0.04, 0.15))], "turns": [("Foot IK.R", "X", 20), *_swing(0)]}
UP = {"moves": [("Hips", (0, 0, -0.02)), ("Foot IK.L", (0, 0.14, 0.01)), ("Foot IK.R", (0, -0.2, 0.12))], "turns": [("Foot IK.L", "X", 6), ("Foot IK.R", "X", -8), *_swing(-0.7)]}
STEP = ((1, CONTACT), (4, DOWN), (7, PASSING), (10, UP))


def walk(rig, step=STEP, name="Walk", half=12, both=True, close=True):
    """A walk in place. Without `both`, only the first step has keyframes."""
    new_action(rig, name)
    poses = [*step, *([(frame + half, flipped(spec)) for frame, spec in step] if both else [])]
    for frame, spec in poses:
        pose(rig, **spec)
        press_i(rig, frame)
    if close:
        copy_keys(rig, 1, 1 + 2 * half)
    animating.set_range(1, 2 * half)
    bpy.context.scene.frame_set(1)


GUARD = rigging.STANCE
# The sword goes back and up, and the whole body turns with it.
WIND_UP = {
    "moves": [("Hips", (0, 0.08, -0.17)), ("Foot IK.L", (0.07, -0.26, 0)), ("Knee Pole.L", (0.15, -0.2, 0)), ("Foot IK.R", (-0.08, 0.22, 0)), ("Knee Pole.R", (-0.2, 0, 0)), ("Look", (0.05, 0, -0.1))],
    "turns": [
        ("Spine", "Z", -18), ("Chest", "Z", -20), ("Chest", "X", -6), ("Flame", "X", -6),
        ("Upper Arm.R", "Y", 62), ("Upper Arm.R", "Z", 10), ("Lower Arm.R", "Y", 60), ("Hand.R", "Z", 60), ("Hand.R", "X", 0),
        ("Upper Arm.L", "Y", 5), ("Upper Arm.L", "Z", -55), ("Lower Arm.L", "Z", -50),
    ],
}
# The left foot steps to the front, and the sword cuts through the enemy.
STRIKE = {
    "moves": [("Hips", (0, -0.2, -0.2)), ("Foot IK.L", (0.08, -0.45, 0)), ("Knee Pole.L", (0.2, -0.35, 0)), ("Foot IK.R", (-0.08, 0.22, 0.03)), ("Knee Pole.R", (-0.2, 0, 0)), ("Look", (0.05, -0.2, -0.2))],
    "turns": [
        ("Foot IK.R", "X", 20), ("Spine", "X", 8), ("Chest", "X", 8), ("Spine", "Z", 16), ("Chest", "Z", 18), ("Flame", "X", 25),
        ("Upper Arm.R", "Z", 75), ("Upper Arm.R", "X", -12), ("Lower Arm.R", "Z", 10), ("Hand.R", "X", 75),
        ("Upper Arm.L", "Z", -5), ("Upper Arm.L", "Y", 20), ("Lower Arm.L", "Z", -60),
    ],
}
# The sword can't stop at once. It swings on, down to the left.
FOLLOW = {
    "moves": [("Hips", (0, -0.2, -0.23)), *STRIKE["moves"][1:]],
    "turns": [
        ("Foot IK.R", "X", 20), ("Spine", "X", 12), ("Chest", "X", 12), ("Spine", "Z", 26), ("Chest", "Z", 28), ("Flame", "X", 6),
        ("Upper Arm.R", "Z", 95), ("Upper Arm.R", "X", 14), ("Lower Arm.R", "Z", 25), ("Hand.R", "X", 100),
        ("Upper Arm.L", "Z", 0), ("Upper Arm.L", "Y", 25), ("Lower Arm.L", "Z", -50),
    ],
}
BLOW = ((1, GUARD), (9, WIND_UP), (12, STRIKE), (15, FOLLOW), (21, FOLLOW), (33, GUARD))


def attack(rig, blow=BLOW, name="Attack"):
    """One blow with the sword. It is no loop: it begins and ends in the guard."""
    new_action(rig, name)
    for frame, spec in blow:
        pose(rig, **spec)
        press_i(rig, frame)
    animating.set_range(1, blow[-1][0])
    bpy.context.scene.frame_set(1)


# A blow from above, for the broad fighter in its own stance.
RAISED = {
    "moves": [("Hips", (0, 0.06, -0.06)), *rigging.LUNGE["moves"][1:]],
    "turns": [
        ("Spine", "X", -8), ("Chest", "X", -14), ("Flame", "X", -10),
        ("Upper Arm.R", "Y", 105), ("Upper Arm.R", "X", -15), ("Hand.R", "Y", -105), ("Lower Arm.R", "X", -45), ("Hand.R", "X", -45),
        ("Upper Arm.L", "Z", -45), ("Lower Arm.L", "Z", -45),
    ],
}
CHOP = {
    "moves": [("Hips", (0, -0.16, -0.2)), ("Foot IK.L", (0.08, -0.42, 0)), *rigging.LUNGE["moves"][2:]],
    "turns": [
        ("Spine", "X", 11), ("Chest", "X", 12), ("Flame", "X", 30),
        ("Upper Arm.R", "Z", 78), ("Upper Arm.R", "X", -14), ("Lower Arm.R", "Z", 12), ("Hand.R", "X", 68),
        ("Upper Arm.L", "Z", 5), ("Lower Arm.L", "Z", -40),
    ],
}
LANDED = {
    "moves": [("Hips", (0, -0.17, -0.24)), *CHOP["moves"][1:]],
    "turns": [
        ("Spine", "X", 16), ("Chest", "X", 18), ("Flame", "X", 5),
        ("Upper Arm.R", "Z", 82), ("Upper Arm.R", "X", 12), ("Lower Arm.R", "Z", 12), ("Hand.R", "X", 95),
        ("Upper Arm.L", "Z", 10), ("Lower Arm.L", "Z", -35),
    ],
}
HEAVY_BLOW = ((1, rigging.LUNGE), (13, RAISED), (16, CHOP), (19, LANDED), (27, LANDED), (41, rigging.LUNGE))


# An enemy hits the fighter: the chest flies back, and the head comes after it.
THROWN = {
    "moves": [("Hips", (0.02, 0.17, -0.16)), *GUARD["moves"][1:-1], ("Look", (0.15, 0, 0.2))],
    "turns": [
        ("Spine", "X", -12), ("Chest", "X", -16), ("Spine", "Z", -14), ("Chest", "Z", -16), ("Flame", "X", -30),
        ("Upper Arm.R", "Y", 25), ("Upper Arm.R", "Z", 5), ("Lower Arm.R", "Y", 25), ("Hand.R", "Z", 40), ("Hand.R", "X", 20),
        ("Upper Arm.L", "Y", -15), ("Upper Arm.L", "Z", -35), ("Lower Arm.L", "Z", -45),
    ],
}


def stagger(stance=GUARD) -> tuple:
    """The hit begins and ends in the stance of the fighter."""
    look = [part for part in stance["moves"][1:] if part[0] != "Look"]
    return (1, stance), (4, {"moves": [THROWN["moves"][0], *look, THROWN["moves"][-1]], "turns": THROWN["turns"]}), (16, stance)


def after(first, second) -> tuple:
    """Two clips in one, as a game plays them one after the other. They meet in the same pose."""
    end = first[-1][0]
    return (*first, *((frame + end - 1, spec) for frame, spec in second[1:]))
