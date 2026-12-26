"""Animates the attack of lesson 7-07 as the steps do, proves the checks and exports the shapes and the clips.

Run it with `node scripts/run-blender.mjs solutions/7-07-attack.py`, then `npm run sync`.
"""

import sys
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))

import acting  # noqa: E402
import animating  # noqa: E402
import common  # noqa: E402
import facts  # noqa: E402
import fighter  # noqa: E402
import rigging  # noqa: E402
import studio  # noqa: E402

LESSON_ID = "7-07-attack"
# Without the follow-through and the hold, the sword stops in the air.
STIFF = (acting.BLOW[0], acting.BLOW[1], acting.BLOW[2], acting.BLOW[5])


def posed(spec: dict, plan=fighter.FIGHTER):
    acting.pose(rigging.complete(plan=plan), **spec)


def play(blow):
    acting.attack(rigging.complete(), blow)


def own(blow=acting.HEAVY_BLOW, **options):
    """The answer to the exercise. The fighter has its idle and its walk too."""
    rig = rigging.complete(plan=fighter.BRUTE)
    acting.idle(rig, stance=rigging.LUNGE)
    acting.walk(rig)
    acting.attack(rig, blow, **options)
    return rig


def at_step(name: str):
    """The fighter when the step with this shape is done."""
    rig = rigging.complete()
    acting.pose(rig, **acting.GUARD)
    acting.make(rig, "Attack", acting.ATTACK, name)


STAGES = {
    "guard": lambda: posed(acting.GUARD),
    **{name: lambda name=name: at_step(name) for name in ("wind_body", "wind", "strike_legs", "strike_body", "strike_arm", "strike", "follow_body", "follow")},
    "own": lambda: posed(rigging.LUNGE, fighter.BRUTE),
}
CLIPS = {
    "stiff": ("guard", lambda: play(STIFF), 1, 33, None),
    "attack": ("guard", lambda: play(acting.BLOW), 1, 33, None),
    "answer": ("own", own, 1, 41, None),
}


def export(path):
    acting.export(path, STAGES, CLIPS, apart=["own"], true_to=0.06)


def starter():
    """The fighter of lesson 7-06, with its idle and its walk. The idle plays."""
    common.reset_scene()
    rig = rigging.complete()
    acting.idle(rig)
    idle = rig.animation_data.action
    acting.walk(rig)
    rig.animation_data.action = idle
    bpy.context.scene.frame_set(1)
    return acting.kit()


def exercise(change=None, **options):
    common.reset_scene()
    rig = own(**options)
    if change:
        change(rig)
    return rig


def at(frames: dict):
    """The heavy blow with some poses at other frames, or None to leave one out."""
    return [(frames.get(frame, frame), spec) for frame, spec in acting.HEAVY_BLOW if frames.get(frame, frame)]


def _to_euler(rig, clip, name):
    """The first keyframe with the mode of a new rig stays, and does nothing. All of them are set again in XYZ Euler."""
    rig.animation_data.action = bpy.data.actions[clip]
    bone, frames = rig.pose.bones[name], animating.key_frames(rig)
    turns = []
    for frame in frames:
        bpy.context.scene.frame_set(frame)
        turns.append(bone.rotation_quaternion.copy())
    for curve in animating.curves_of(rig):
        if curve.data_path == f'pose.bones["{name}"].rotation_quaternion':
            for point in reversed(curve.keyframe_points[1:]):
                curve.keyframe_points.remove(point)
    bone.rotation_mode = "XYZ"
    for frame, turn in zip(frames, turns):
        bone.rotation_euler = turn.to_euler("XYZ")
        bone.keyframe_insert("rotation_euler", frame=frame)


def prove_checks(lesson):
    proofs = studio.Proofs(lesson)
    good, bad = proofs.good, proofs.bad
    exercise()
    good("the blow of the picture")
    exercise(lambda rig: setattr(rig.animation_data, "action", bpy.data.actions["Idle"]))
    good("while the idle plays")
    exercise(lambda rig: _to_euler(rig, "Attack", "Upper Arm.R"))
    good("the Rotation Mode of the arm changed late, and its keyframes set again")
    exercise(name="Blow")
    bad("the clip has another name", *[check["label"] for check in lesson["checks"] if check.get("action") == "Attack"])
    exercise(blow=[(frame, rigging.LUNGE if frame == 13 else spec) for frame, spec in acting.HEAVY_BLOW])
    bad("no wind-up", "The arm goes back", "The blow is fast")
    exercise(blow=[(frame, {**spec, "moves": rigging.LUNGE["moves"]}) for frame, spec in acting.HEAVY_BLOW])
    bad("the body stays behind", "The hips")
    exercise(blow=at({27: None}))
    bad("it goes back at once", "There are keyframes", "The body holds")
    exercise(blow=[*acting.HEAVY_BLOW[:-1], (41, acting.GUARD)])
    bad("it ends in another stance", "It ends in")
    exercise(blow=[(1, acting.GUARD), *acting.HEAVY_BLOW[1:]])
    bad("it begins in another stance", "It begins in")
    exercise(lambda rig: bpy.data.actions.remove(bpy.data.actions["Walk"]))
    bad("the walk is lost", "The clips")
    exercise(lambda rig: animating.set_range(1, 40))
    bad("the last frame is missing", "Start and End")
    return proofs


def prove_facts(_lesson):
    common.reset_scene()
    rig = rigging.complete()
    acting.attack(rig)
    ways = {}
    for one, other in ((1, 9), (9, 12), (12, 15), (15, 21)):
        places = []
        for frame in (one, other):
            bpy.context.scene.frame_set(frame)
            places.append(rig.pose.bones["Hand.R"].tail.copy())
        ways[f"{one} to {other}"] = round((places[1] - places[0]).length / (other - one) * 100)
    lines = [f"cm that the hand moves in each frame: {ways}"]
    lines.append(facts.expect("the strike is faster than the wind-up", ways["9 to 12"] > 2 * ways["1 to 9"], True))
    common.reset_scene()
    rig = starter()[1]
    lines.append(facts.expect("the clips in the starter file, and what plays", (sorted(action.name for action in bpy.data.actions), rig.animation_data.action.name), (["Idle", "Walk"], "Idle")))
    # After the X, the fighter keeps the pose of frame 1.
    before = rig.pose.bones["Hand.R"].matrix.copy()
    rig.animation_data.action = None
    bpy.context.view_layer.update()
    lines.append(facts.expect("the pose stays when the clip goes", round((rig.pose.bones["Hand.R"].matrix.translation - before.translation).length, 4), 0))
    return lines


if __name__ == "__main__":
    studio.write_lesson_files(LESSON_ID, starter, export, lambda lesson: [*prove_checks(lesson), *prove_facts(lesson), acting.prove_steps(lesson)], {}, limits=(1_100_000, 0), near=0.02)
