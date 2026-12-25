"""Rigs the fire fighter of lesson 6-07 from nothing to a stance, proves the checks and exports the lesson.

Run it with `node scripts/run-blender.mjs solutions/6-07-rigged-fighter.py`, then `npm run sync`.
"""

import math
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))

import common  # noqa: E402
import facts  # noqa: E402
import fighter  # noqa: E402
import rigging  # noqa: E402
import studio  # noqa: E402

LESSON_ID = "6-07-rigged-fighter"
MIDDLE = (*rigging.MIDDLE, rigging.FLAME)
LEFT = [name for name in rigging.PARENTS if not name.endswith(".R")]
CONTROLS = (*rigging.LEG_CONTROLS, rigging.LOOK)
LYING = {
    "Sword": Matrix.Translation((-0.7, 0, 0.022)) @ Matrix.Rotation(math.radians(90), 4, "X"),
    "Shield": Matrix.Translation((0.75, 0.1, -0.02)),
}


def in_hand(plan) -> dict:
    """The sword with its grip in the right glove, and the shield at the outside of the left lower arm."""
    ends = rigging.skeleton(plan)
    grip = ends["Hand.R"][0].lerp(ends["Hand.R"][1], 0.65)
    middle = ends["Lower Arm.L"][0].lerp(ends["Lower Arm.L"][1], 0.5)
    turn = math.radians(90 - plan["arm_turn"])
    away = Vector((math.sin(turn), 0, math.cos(turn))) * 0.035 * plan["arm_thick"]
    return {"Sword": Matrix.Translation(grip), "Shield": Matrix.Translation(middle + away) @ Matrix.Rotation(turn, 4, "Y")}


def symmetrize_all(rig):
    """A click on a left bone, then A and Armature > Symmetrize."""
    facts.click(rig)
    bpy.ops.object.mode_set(mode="EDIT")
    rigging.pick(rig, "Lower Leg.L")
    bpy.ops.armature.select_all(action="SELECT")
    bpy.ops.armature.symmetrize()
    bpy.ops.object.mode_set(mode="OBJECT")


def scene(bones=LEFT, handles=True, both=True, bound=True, stiff=True, clean=True, look=True, armed=True, moves=(), turns=(), plan=fighter.FIGHTER):
    """The fighter after a number of steps. Everything is built in the order of the lesson."""
    body = rigging.add_body(plan)
    held = in_hand(plan)
    things = [rigging.add_sword(), rigging.add_shield()]
    for thing in things:
        thing.matrix_world = (held if armed else LYING)[thing.name]
    if not bones:
        return None
    ends = rigging.skeleton(plan)
    rig = rigging.add_rig({name: ends[name] for name in bones})
    if handles:
        rigging.add_leg_controls(rig)
        rigging.add_look(rig)
        rigging.add_leg_rules(rig)
    if both:
        symmetrize_all(rig)
    if bound:
        rigging.bind(body, rig)
        if stiff:
            for side, letter in ((1, "L"), (-1, "R")):
                top = ends[f"Foot.{letter}"][0].z + 0.035
                rigging.paint(body, f"Foot.{letter}", (-1, -1, -1), (1, 1, top), side)
            rigging.paint(body, "Head", (-1, -1, ends["Head"][0].z + 0.02), (1, 1, ends["Head"][1].z - 0.05))
        if clean:
            rigging.clean_weights(body, rig)
    if look:
        rigging.constrain(rig, "DAMPED_TRACK", "Head", rigging.LOOK, track_axis="TRACK_NEGATIVE_Z")
    if armed:
        bpy.context.view_layer.update()
        rigging.hang(things[0], rig, "Hand.R")
        rigging.hang(things[1], rig, "Lower Arm.L")
    for bone, by in moves:
        rigging.move(rig, bone, by)
    for turn in turns:
        rigging.turn(rig, *turn)
    bpy.context.view_layer.update()
    return rig


NOTHING = {"bound": False, "look": False, "armed": False}
ASIDE = [("Look", (0.4, 0, 0))]
CROUCH = [("Hips", (0, -0.02, -0.16)), ("Foot IK.L", (0, -0.2, 0.12))]
STANCE = {
    "moves": [("Hips", (0, 0.02, -0.15)), ("Foot IK.L", (0.07, -0.26, 0)), ("Knee Pole.L", (0.15, -0.2, 0)), ("Foot IK.R", (-0.08, 0.22, 0)), ("Knee Pole.R", (-0.2, 0, 0)), ("Look", (0.05, 0, -0.1))],
    "turns": [
        ("Spine", "Z", -10), ("Chest", "Z", -10), ("Chest", "X", 6), ("Flame", "X", 14),
        ("Upper Arm.R", "Y", 45), ("Upper Arm.R", "Z", 25), ("Lower Arm.R", "Y", 55), ("Hand.R", "Z", 60), ("Hand.R", "X", 45),
        ("Upper Arm.L", "Y", 5), ("Upper Arm.L", "Z", -45), ("Lower Arm.L", "Z", -65),
    ],
}
LUNGE = {
    "moves": [("Hips", (0, -0.06, -0.14)), ("Foot IK.L", (0.08, -0.3, 0)), ("Knee Pole.L", (0.2, -0.2, 0)), ("Foot IK.R", (-0.1, 0.22, 0)), ("Knee Pole.R", (-0.25, 0, 0)), ("Look", (0, 0, -0.15))],
    "turns": [
        ("Spine", "X", 10), ("Spine", "Z", 14), ("Chest", "Z", 14), ("Flame", "X", 18),
        ("Upper Arm.R", "Z", 70), ("Upper Arm.R", "X", -10), ("Lower Arm.R", "Z", 15), ("Hand.R", "X", 65),
        ("Upper Arm.L", "Z", -30), ("Lower Arm.L", "Z", -75),
    ],
}
STAGES = {
    "body": lambda: scene(bones=(), armed=False),
    "spine": lambda: scene(bones=MIDDLE, handles=False, both=False, **NOTHING),
    "left": lambda: scene(handles=False, both=False, **NOTHING),
    "handles": lambda: scene(both=False, **NOTHING),
    "both": lambda: scene(look=False, armed=False),
    "red": lambda: scene(look=False, armed=False),
    "look": lambda: scene(armed=False, moves=ASIDE),
    "armed": scene,
    "crouch": lambda: scene(moves=CROUCH),
    "stance": lambda: scene(**STANCE),
    "own": lambda: scene(plan=fighter.BRUTE, **LUNGE),
}


def export(path):
    rigging.export_rig(path, STAGES, [*rigging.PARENTS, *CONTROLS], loose=(rigging.HIPS, *rigging.LOOSE, *CONTROLS), weights={"red": "Foot.L"}, props={"sword": "Sword", "shield": "Shield"})


def starter():
    common.reset_scene()
    scene(bones=(), armed=False)
    return [bpy.data.objects[name] for name in ("Fighter", "Sword", "Shield")]


def exercise(change=None, **options):
    common.reset_scene()
    rig = scene(**{"plan": fighter.BRUTE, **LUNGE, **options})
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
    exercise(plan=fighter.FIGHTER, **STANCE)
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
    rig = scene(plan=fighter.BRUTE)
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
