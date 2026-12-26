"""Animates the idle of lesson 7-05 as the steps do, proves the checks and exports the shapes and the clips.

Run it with `node scripts/run-blender.mjs solutions/7-05-idle.py`, then `npm run sync`.
"""

import math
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

LESSON_ID = "7-05-idle"
OWN_BREATH = {"moves": [("Hips", (0.02, 0, -0.05))], "turns": [("Chest", "X", 6), ("Chest", "Y", 3)]}


def play(**options):
    acting.idle(rigging.complete(), **options)


def own(**options):
    """The answer to the exercise: the broad fighter, slower."""
    rig = rigging.complete(plan=fighter.BRUTE)
    acting.idle(rig, **{"stance": rigging.LUNGE, "breath": OWN_BREATH, "middle": 31, "last": 61, "flame": (16, 46), "sword": 39, **options})
    return rig


def low():
    rig = rigging.complete(**rigging.STANCE)
    acting.change(rig, **acting.BREATH)


STAGES = {"stance": lambda: rigging.complete(**rigging.STANCE), "low": low, "own": lambda: rigging.complete(plan=fighter.BRUTE, **rigging.LUNGE)}
CLIPS = {
    "breath": ("stance", lambda: play(flame=None, sword=None), 1, 49, 48),
    "fire": ("stance", lambda: play(sword=None), 1, 49, 48),
    "idle": ("stance", play, 1, 49, 48),
    "answer": ("own", own, 1, 61, 60),
}


def export(path):
    acting.export(path, STAGES, CLIPS, apart=["own"])


def starter():
    common.reset_scene()
    rigging.complete(**rigging.STANCE)
    return acting.kit()


def exercise(change=None, **options):
    common.reset_scene()
    rig = own(**options)
    if change:
        change(rig)
    return rig


def prove_checks(lesson):
    proofs = studio.Proofs(lesson)
    good, bad = proofs.good, proofs.bad
    rig = exercise()
    good("the broad fighter of the picture")
    facts.click(rig)
    bpy.ops.object.mode_set(mode="POSE")
    good("in Pose Mode")
    bpy.ops.object.mode_set(mode="OBJECT")
    exercise(sword=None)
    good("only the flame has its own time")
    exercise(name="RigAction")
    bad("no name", *[check["label"] for check in lesson["checks"][:-1]])
    exercise(lambda rig: setattr(rig.animation_data.action, "use_fake_user", False))
    bad("no Fake User", "The clip")
    exercise(flame=None, sword=None)
    bad("all parts at once", "At least one")
    exercise(breath={"turns": [("Chest", "X", 6)]})
    bad("the hips stand still", "The hips")
    exercise(breath={**OWN_BREATH, "moves": [("Hips", (0, 0, -0.05)), ("Foot IK.L", (0, -0.05, 0))]})
    bad("a foot slides", "Both feet")
    exercise(lambda rig: animating.set_range(1, 61))
    bad("a double picture", "The loop")

    def another_end(rig):
        acting.change(rig, turns=[("Chest", "X", 10)])
        acting.press_i(rig, 61, ["Chest"])

    exercise(another_end)
    bad("another pose at the end", "It ends")
    return proofs


def prove_facts(_lesson):
    keys = facts.Keys()
    common.reset_scene()
    rig = rigging.complete(**rigging.STANCE)
    facts.click(rig)
    bpy.ops.object.mode_set(mode="POSE")
    with facts.in_viewport():
        bpy.ops.pose.select_all(action="SELECT")
        bpy.ops.anim.keyframe_insert()
    action = rig.animation_data.action
    keyed = {curve.data_path.split('"')[1] for curve in animating.curves_of(rig)}
    lines = [
        facts.expect("I in Pose Mode", keys.on("Pose", "I"), ["anim.keyframe_insert"]),
        facts.expect("A in Pose Mode", keys.on("Pose", "A")[0], "pose.select_all"),
        facts.expect("the name that Blender gives, and Fake User", (action.name, action.use_fake_user, action.users), ("RigAction", False, 1)),
        facts.expect("bones with keyframes after A and I", len(keyed), len(rig.pose.bones)),
        facts.expect("only selected bones show in the Timeline", bpy.context.window_manager.windows[0].screen.areas[2].spaces.active.dopesheet.show_only_selected, True),
        facts.expect("the panel with the clip", (bpy.types.OBJECT_PT_animation.bl_label, bpy.types.OBJECT_PT_animation.bl_context), ("Animation", "object")),
    ]
    bpy.ops.object.mode_set(mode="OBJECT")
    # What the text promises: the feet stay while the hips go down.
    common.reset_scene()
    rig = rigging.complete()
    acting.idle(rig)
    places = []
    for frame in (1, 25):
        bpy.context.scene.frame_set(frame)
        places.append([tuple(rig.pose.bones[name].head) for name in ("Foot.L", "Foot.R", "Hips")])
    moved = [math.dist(one, other) for one, other in zip(*places)]
    lines.append(facts.expect("left foot, right foot and hips move by, in cm", [round(value * 100) for value in moved], [0, 0, 4]))
    return lines


def prove_timeline(lesson):
    """Does the steps with Blender's own keys and compares the Timeline of each."""
    step, rig = animating.Following(lesson), bpy.data.objects["Rig"]
    acting.enter_pose_mode(rig)
    bpy.context.scene.frame_end = 48
    step.at("s1")
    acting.pick_bones(rig)
    animating.insert_key(1)
    step.at("s2")
    rig.animation_data.action.name = "Idle"
    rig.animation_data.action.use_fake_user = True
    step.at("s3")
    acting.set_key(rig, 25, acting.BREATH)
    step.at("s4")
    animating.copy_diamond(1, 48)
    step.at("s5")
    for name, bone, axis, turns in (("s6", "Flame", "Y", ((13, 14), (37, -14))), ("s7", "Hand.R", "X", ((31, 10),))):
        acting.pick_bones(rig, bone)
        for frame, degrees in turns:
            bpy.context.scene.frame_set(frame)
            rigging.turn(rig, bone, axis, degrees)
            animating.insert_key()
        step.at(name)
    acting.pick_bones(rig, "Hips", "Flame", "Hand.R")
    with animating.over_timeline() as timeline:
        timeline.show_region_channels = timeline.dopesheet.show_expanded_summary = True
    step.at("s8")
    return step.done()


if __name__ == "__main__":
    studio.write_lesson_files(LESSON_ID, starter, export, lambda lesson: [*prove_checks(lesson), *prove_facts(lesson), prove_timeline(lesson)], {}, limits=(900_000, 0), near=0.02)
