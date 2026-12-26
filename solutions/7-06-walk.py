"""Animates the walk of lesson 7-06 as the steps do, proves the checks and exports the shapes and the clips.

Run it with `node scripts/run-blender.mjs solutions/7-06-walk.py`, then `npm run sync`.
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

LESSON_ID = "7-06-walk"
ROUGH = (acting.STEP[0], acting.STEP[2])


def heavy(spec: dict) -> dict:
    """The walk of the broad fighter: deeper, with the feet more apart."""
    return {"moves": [("Hips", (0, 0, -0.03)), ("Foot IK.L", (0.03, 0, 0)), ("Foot IK.R", (-0.03, 0, 0)), *spec["moves"]], "turns": [("Chest", "X", 8), *spec["turns"]]}


HEAVY = tuple((frame, heavy(spec)) for frame, (_old, spec) in zip((1, 5, 9, 13), acting.STEP))


def posed(spec: dict, only_feet=False):
    if only_feet:
        spec = {"moves": spec["moves"], "turns": [turn for turn in spec["turns"] if turn[0].startswith("Foot")]}
    acting.pose(rigging.complete(), **spec)


def play(**options):
    acting.walk(rigging.complete(), **options)


def own(**options):
    """The answer to the exercise. The fighter has its idle too."""
    rig = rigging.complete(plan=fighter.BRUTE)
    acting.idle(rig, stance=rigging.LUNGE)
    acting.walk(rig, **{"step": HEAVY, "half": 16, **options})
    return rig


STAGES = {
    "rest": rigging.complete,
    "feet": lambda: posed(acting.CONTACT, only_feet=True),
    "contact": lambda: posed(acting.CONTACT),
    "passing": lambda: posed(acting.PASSING),
    "other": lambda: posed(acting.flipped(acting.CONTACT)),
    "other_passing": lambda: posed(acting.flipped(acting.PASSING)),
    "down": lambda: posed(acting.DOWN),
    "up": lambda: posed(acting.UP),
    "other_up": lambda: posed(acting.flipped(acting.UP)),
    "own": lambda: acting.pose(rigging.complete(plan=fighter.BRUTE), **HEAVY[0][1]),
}
CLIPS = {"rough": ("contact", lambda: play(step=ROUGH), 1, 25, 24), "walk": ("contact", play, 1, 25, 24), "answer": ("own", own, 1, 33, 32)}


def export(path):
    acting.export(path, STAGES, CLIPS, apart=["own"], true_to=0.03)


def starter():
    """The fighter of lesson 7-05, with its idle."""
    common.reset_scene()
    acting.idle(rigging.complete())
    return acting.kit()


def exercise(change=None, **options):
    common.reset_scene()
    rig = own(**options)
    if change:
        change(rig)
    return rig


def without(name: str, spec: dict) -> dict:
    return {kind: [part for part in parts if part[0] != name] for kind, parts in spec.items()}


def prove_checks(lesson):
    proofs = studio.Proofs(lesson)
    good, bad = proofs.good, proofs.bad
    exercise()
    good("the heavy walk of the picture")
    exercise(step=(HEAVY[0], HEAVY[2]))
    good("only the four main poses")
    exercise(lambda rig: setattr(rig.animation_data, "action", bpy.data.actions["Idle"]))
    good("while the idle plays")
    exercise(name="Idle.001")
    bad("the clip has another name", *[check["label"] for check in lesson["checks"] if check.get("action") == "Walk"])
    exercise(lambda rig: bpy.data.actions.remove(bpy.data.actions["Idle"]))
    bad("the idle is lost", "The clip Idle")
    exercise(both=False)
    bad("only one step", "There are keyframes", "The right foot is lifted", "The other step", "The left foot is lifted")
    exercise(step=tuple((frame, without("Foot IK.R", spec)) for frame, spec in HEAVY))
    bad("one foot always on the floor", "Frame 1", "The right foot is lifted", "The left foot is lifted")
    exercise(lambda rig: animating.set_range(1, 33))
    bad("a double picture", "The loop")
    exercise(close=False)
    bad("no pose at the end", "There are keyframes", "It ends")
    return proofs


def prove_facts(_lesson):
    keys = facts.Keys()
    common.reset_scene()
    rig = rigging.complete()
    acting.pose(rig, **acting.CONTACT)
    facts.click(rig)
    bpy.ops.object.mode_set(mode="POSE")
    with facts.in_viewport():
        bpy.ops.pose.select_all(action="SELECT")
        bpy.ops.pose.copy()
        bpy.ops.pose.paste(flipped=True)
    bpy.context.view_layer.update()
    pasted = {bone.name: bone.matrix.copy() for bone in rig.pose.bones}
    bpy.ops.object.mode_set(mode="OBJECT")
    acting.pose(rig, **acting.flipped(acting.CONTACT))
    far = max((pasted[bone.name].translation - bone.matrix.translation).length for bone in rig.pose.bones)
    lines = [
        facts.expect("Paste Pose Flipped gives the poses of the script, in cm", round(far * 100, 1), 0.0),
        facts.expect("Ctrl + C and Shift + Ctrl + V", [keys.on("Pose", "C", ctrl=True), keys.on("Pose", "V", ctrl=True, shift=True)], [["pose.copy"], ["pose.paste"]]),
        facts.expect("Alt + G and Alt + R", [keys.on("Pose", "G", alt=True), keys.on("Pose", "R", alt=True)], [["pose.loc_clear"], ["pose.rot_clear"]]),
    ]
    body = bpy.data.objects["Fighter"]
    lowest = {}
    for name in ("contact", "down", "passing", "up"):
        common.reset_scene()
        STAGES[name]()
        bpy.context.view_layer.update()
        body = bpy.data.objects["Fighter"].evaluated_get(bpy.context.evaluated_depsgraph_get())
        lowest[name] = round(min((body.matrix_world @ vert.co).z for vert in body.data.vertices) * 100, 1)
    lines.append(f"lowest point of the body in cm: {lowest}")
    common.reset_scene()
    rig = rigging.complete()
    acting.idle(rig)
    rig.animation_data.action = None
    acting.press_i(rig, 1)
    lines.append(facts.expect("a new clip begins when nothing plays, and Idle stays", sorted(action.name for action in bpy.data.actions), ["Idle", "RigAction"]))
    return lines


def prove_timeline(lesson):
    """Does the steps with Blender's own keys and compares the Timeline of each."""
    step, rig = animating.Following(lesson), bpy.data.objects["Rig"]
    acting.enter_pose_mode(rig)
    bpy.context.scene.frame_end = 24
    rig.animation_data.action = None
    acting.pick_bones(rig)
    acting.pose(rig)
    step.at("s1")
    acting.pose(rig, **acting.CONTACT)
    step.at("s2")
    animating.insert_key(1)
    step.at("s3")
    rig.animation_data.action.name = "Walk"

    def flip(frame, to):
        """Ctrl + C at one frame, then Shift + Ctrl + V and I at another."""
        bpy.context.scene.frame_set(frame)
        with facts.in_viewport():
            bpy.ops.pose.copy()
            bpy.context.scene.frame_set(to)
            bpy.ops.pose.paste(flipped=True)
        animating.insert_key()

    acting.set_key(rig, 7, acting.PASSING, fresh=True)
    step.at("s4")
    flip(1, 13)
    step.at("s5")
    flip(7, 19)
    step.at("s5b")
    animating.copy_diamond(1, 24)
    step.at("s6")
    acting.set_key(rig, 4, acting.DOWN, fresh=True)
    step.at("s7")
    acting.set_key(rig, 10, acting.UP, fresh=True)
    step.at("s8")
    flip(4, 16)
    flip(10, 22)
    step.at("s8b")
    step.at("s9")
    return step.done()


if __name__ == "__main__":
    studio.write_lesson_files(LESSON_ID, starter, export, lambda lesson: [*prove_checks(lesson), *prove_facts(lesson), prove_timeline(lesson)], {}, limits=(1_100_000, 0), near=0.02)
