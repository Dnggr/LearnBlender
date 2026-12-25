"""Rigs the fire fighter of lesson 6-07 from nothing to a stance, proves the checks and exports the lesson.

Run it with `node scripts/run-blender.mjs solutions/6-07-rigged-fighter.py`, then `npm run sync`.
"""

import math
import sys
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))

import common  # noqa: E402
import facts  # noqa: E402
import fighter  # noqa: E402
import rigging  # noqa: E402
import studio  # noqa: E402

LESSON_ID = "6-07-rigged-fighter"
NOTHING = {"bound": False, "look": False, "armed": False}
MIDDLE = (*rigging.MIDDLE, rigging.FLAME)
ASIDE = [("Look", (0.4, 0, 0))]
CROUCH = [("Hips", (0, -0.02, -0.16)), ("Foot IK.L", (0, -0.2, 0.12))]
STAGES = {
    "body": lambda: rigging.complete(bones=(), armed=False),
    "spine": lambda: rigging.complete(bones=MIDDLE, handles=False, both=False, **NOTHING),
    "left": lambda: rigging.complete(handles=False, both=False, **NOTHING),
    "handles": lambda: rigging.complete(both=False, **NOTHING),
    "both": lambda: rigging.complete(look=False, armed=False),
    "red": lambda: rigging.complete(look=False, armed=False),
    "look": lambda: rigging.complete(armed=False, moves=ASIDE),
    "armed": rigging.complete,
    "crouch": lambda: rigging.complete(moves=CROUCH),
    "stance": lambda: rigging.complete(**rigging.STANCE),
    "own": lambda: rigging.complete(plan=fighter.BRUTE, **rigging.LUNGE),
}


def export(path):
    rigging.export_rig(path, STAGES, [*rigging.PARENTS, *rigging.HANDLES], loose=(rigging.HIPS, *rigging.LOOSE, *rigging.HANDLES), weights={"red": "Foot.L"}, props={"sword": "Sword", "shield": "Shield"})


def starter():
    common.reset_scene()
    rigging.complete(bones=(), armed=False)
    return [bpy.data.objects[name] for name in ("Fighter", "Sword", "Shield")]


def exercise(change=None, **options):
    common.reset_scene()
    rig = rigging.complete(**{"plan": fighter.BRUTE, **rigging.LUNGE, **options})
    if change:
        change(rig)
    bpy.context.view_layer.update()
    return rig


def prove_checks(lesson):
    proofs = studio.Proofs(lesson)
    good, bad = proofs.good, proofs.bad
    rig = exercise()
    good("a broad fighter in a lunge")
    facts.click(rig)
    bpy.ops.object.mode_set(mode="POSE")
    good("in Pose Mode")
    bpy.ops.object.mode_set(mode="OBJECT")
    exercise(plan=fighter.FIGHTER, **rigging.STANCE)
    good("the fighter of the steps in its stance")

    exercise(lambda rig: setattr(bpy.data.objects["Fighter"], "scale", (1.1, 1.1, 1.1)))
    bad("a scale that was not applied", "The scale", "Every bone")
    exercise(lambda rig: bpy.data.objects["Fighter"].modifiers.new("Mirror", "MIRROR"))
    bad("the Mirror is still there", "The body is whole")
    exercise(stiff=False)
    bad("boots with the automatic weights", "The left boot", "The right boot")
    exercise(clean=False)
    bad("nobody limited the weights", "No point follows", "The weights of each")
    exercise(armed=False)
    bad("sword and shield lie on the ground", "The sword", "The shield")
    exercise(look=False)
    bad("the head looks at nothing", "The face")
    exercise(moves=(), turns=())
    bad("the rest pose", "The hips", "At least five")
    exercise(handles=False, look=False, moves=(), turns=())
    bad("a rig without handles", "The five handles", "The left leg", "The left foot", "The right leg", "The right foot", "The face", "The hips", "At least five")

    def angle(rig):
        rig.pose.bones["Lower Leg.R"].constraints[0].pole_angle = math.radians(90)

    exercise(angle)
    bad("a knee to the back", "The right leg")
    return proofs


def prove_facts(_lesson):
    common.reset_scene()
    rig = rigging.complete(plan=fighter.BRUTE)
    body = bpy.data.objects["Fighter"]
    triangles = sum(len(face.vertices) - 2 for face in body.data.polygons)
    deform = [bone.name for bone in rig.data.bones if bone.use_deform]
    heights = {}
    for plan in (fighter.FIGHTER, fighter.BRUTE):
        ends, top = rigging.skeleton(plan), max(vert.co.z for vert in rigging.add_body(plan).data.vertices)
        for name in ("Upper Leg.L", "Lower Leg.L", "Upper Arm.L"):
            heights.setdefault(name, []).append(round(ends[name][1].z / top, 2))
    return [
        facts.expect("bones that move the body", len(deform), 20),
        facts.expect("all bones", len(rig.data.bones), 25),
        f"triangles: {triangles}",
        f"height of knee, ankle and elbow in both fighters: {heights}",
    ]


if __name__ == "__main__":
    studio.write_lesson_files(LESSON_ID, starter, export, lambda lesson: [*prove_checks(lesson), *prove_facts(lesson)], {}, limits=(900_000, 0), near=0.02)
