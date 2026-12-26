"""Makes the four clips of the project 7-08 as the steps do, proves the checks and exports the shapes and the clips.

Run it with `node scripts/run-blender.mjs solutions/7-08-clips-project.py`, then `npm run sync`.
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

LESSON_ID = "7-08-clips-project"
LEFT_OVER = "RigAction"
HIT = acting.stagger()
OWN_HIT = acting.stagger(rigging.LUNGE)


def posed(spec: dict, plan=fighter.FIGHTER):
    acting.pose(rigging.complete(plan=plan), **spec)


def play(plan, *clips):
    """Clips one after the other, as a game plays them."""
    whole = clips[0]
    for clip in clips[1:]:
        whole = acting.after(whole, clip)
    acting.attack(rigging.complete(plan=plan), whole)


def own(hit=OWN_HIT, name="Hit"):
    """The answer to the exercise: all four clips."""
    rig = rigging.complete(plan=fighter.BRUTE)
    acting.idle(rig, stance=rigging.LUNGE)
    acting.walk(rig)
    acting.attack(rig, acting.HEAVY_BLOW)
    acting.attack(rig, hit, name=name)
    return rig


STAGES = {
    "guard": lambda: posed(acting.GUARD),
    "hit": lambda: posed(HIT[1][1]),
    "own": lambda: posed(rigging.LUNGE, fighter.BRUTE),
}
CLIPS = {
    "reaction": ("guard", lambda: play(fighter.FIGHTER, HIT), 1, 16, None),
    "fight": ("guard", lambda: play(fighter.FIGHTER, acting.BLOW, HIT), 1, 48, None),
    "answer": ("own", lambda: play(fighter.BRUTE, acting.HEAVY_BLOW, OWN_HIT), 1, 56, None),
}


def export(path):
    acting.export(path, STAGES, CLIPS, apart=["own"], true_to=0.06)


def leave_one(rig):
    """A test that somebody forgot in the file: a key of the hips, and Fake User."""
    playing = rig.animation_data.action
    acting.new_action(rig, LEFT_OVER)
    acting.press_i(rig, 1, ["Hips"])
    acting.change(rig, moves=[("Hips", (0, 0, -0.3))])
    acting.press_i(rig, 10, ["Hips"])
    rig.animation_data.action = playing
    bpy.context.scene.frame_set(1)


def starter():
    """The fighter of lesson 7-07 with its three clips, and one more that nobody needs. The idle plays."""
    common.reset_scene()
    rig = rigging.complete()
    acting.walk(rig)
    acting.attack(rig)
    acting.idle(rig)
    leave_one(rig)
    return acting.kit()


def exercise(change=None, **options):
    common.reset_scene()
    rig = own(**options)
    if change:
        change(rig)
    return rig


def without_last_key(name: str):
    """A clip that does not come back to where it began."""

    def change(rig):
        rig.animation_data.action = bpy.data.actions[name]
        last = animating.key_frames(rig)[-1]
        for curve in animating.curves_of(rig):
            for point in [point for point in curve.keyframe_points if round(point.co.x) == last]:
                curve.keyframe_points.remove(point)

    return change


def prove_checks(lesson):
    proofs = studio.Proofs(lesson)
    good, bad = proofs.good, proofs.bad
    exercise()
    good("the four clips of the picture")
    exercise(lambda rig: setattr(rig.animation_data, "action", bpy.data.actions["Walk"]))
    good("while the walk plays")
    exercise(hit=[*OWN_HIT[:2], (22, OWN_HIT[2][1])])
    good("a longer hit")
    exercise(leave_one)
    bad("a clip is left over", "The file has these four clips")
    exercise(hit=[*OWN_HIT[:2], (16, acting.GUARD)])
    bad("the hit ends in another stance", "Hit ends")
    exercise(hit=[(1, acting.GUARD), *OWN_HIT[1:]])
    bad("the hit begins in another stance", "Hit begins")
    exercise(hit=[(1, rigging.LUNGE), (4, {"moves": OWN_HIT[1][1]["moves"], "turns": []}), (16, rigging.LUNGE)])
    bad("only the hips move", "The hit throws")
    exercise(hit=[(frame + 4, spec) for frame, spec in OWN_HIT])
    bad("the hit begins at frame 5", "The file has these four clips", "The hit throws")
    exercise(without_last_key("Walk"))
    bad("the walk does not close", "Walk is a loop")
    exercise(without_last_key("Attack"))
    bad("the attack stops in the air", "Attack ends")
    exercise(name="Ouch")
    bad("the hit has another name", "The file has the clip Hit", "The file has these four clips", "The hit throws", "Hit begins", "Hit ends")
    exercise(lambda rig: setattr(bpy.data.actions["Idle"], "use_fake_user", False))
    bad("the idle has no shield", "The file has the clip Idle")
    return proofs


def prove_facts(_lesson):
    rig = starter()[1]
    names = lambda: sorted(action.name for action in bpy.data.actions)  # noqa: E731
    lines = [facts.expect("the clips in the starter file", (names(), rig.animation_data.action.name), (["Attack", "Idle", LEFT_OVER, "Walk"], "Idle"))]
    # The step: choose the clip, click the shield, choose Idle again, clean up.
    rig.animation_data.action = bpy.data.actions[LEFT_OVER]
    rig.animation_data.action.use_fake_user = False
    rig.animation_data.action = bpy.data.actions["Idle"]
    bpy.ops.outliner.orphans_purge()
    lines.append(facts.expect("the clips after Purge Unused Data", names(), ["Attack", "Idle", "Walk"]))
    lines.append(facts.expect("Shift + Ctrl + S saves as", facts.Keys().on("Window", "S", ctrl=True, shift=True), ["wm.save_as_mainfile"]))
    return lines


def prove_timeline(lesson):
    """Does the steps with Blender's own keys and compares the Timeline of each."""
    step, rig, scene = animating.Following(lesson), bpy.data.objects["Rig"], bpy.context.scene
    facts.click(rig)
    step.at("s1")
    for name, end in (("Walk", 24), ("Attack", 33)):
        rig.animation_data.action = bpy.data.actions[name]
        scene.frame_end = end
    step.at("s2")
    rig.animation_data.action = bpy.data.actions["Idle"]
    scene.frame_end = 48
    step.at("s3")
    scene.frame_set(1)
    acting.enter_pose_mode(rig)
    rig.animation_data.action = None
    acting.pick_bones(rig)
    animating.insert_key(1)
    rig.animation_data.action.name = "Hit"
    animating.copy_diamond(1, 15)
    scene.frame_end = 16
    step.at("s4")
    acting.set_key(rig, 4, HIT[1][1], fresh=True)
    step.at("s5")
    step.at("s6")
    rig.animation_data.action = bpy.data.actions["Idle"]
    scene.frame_end = 48
    scene.frame_set(1)
    step.at("s8")
    return step.done()


if __name__ == "__main__":
    studio.write_lesson_files(LESSON_ID, starter, export, lambda lesson: [*prove_checks(lesson), *prove_facts(lesson), prove_timeline(lesson)], {}, limits=(1_100_000, 0), near=0.02)
