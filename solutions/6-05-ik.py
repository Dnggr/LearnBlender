"""Gives the legs of the fire fighter of lesson 6-05 Inverse Kinematics, proves the checks and exports the lesson.

Run it with `node scripts/run-blender.mjs solutions/6-05-ik.py`, then `npm run sync`.
"""

import math
import sys
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))

import bones  # noqa: E402
import common  # noqa: E402
import facts  # noqa: E402
import rigging  # noqa: E402
import studio  # noqa: E402

LESSON_ID = "6-05-ik"


def scene(controls=2, ik=True, chain=2, angle: float | None = -90, flat=True, right=False, moves=(), turns=()):
    _body, rig = rigging.finished()
    if controls:
        rigging.add_leg_controls(rig, controls > 1)
    if ik and controls:
        reach = rigging.constrain(rig, "IK", "Lower Leg.L", "Foot IK.L", chain_count=chain)
        if angle is not None:
            reach.pole_target, reach.pole_subtarget, reach.pole_angle = rig, "Knee Pole.L", math.radians(angle)
        if flat:
            rigging.constrain(rig, "COPY_ROTATION", "Foot.L", "Foot IK.L")
        if right:
            rigging.symmetrize(rig)
    for bone, by in moves:
        rigging.move(rig, bone, by)
    for turn in turns:
        rigging.turn(rig, *turn)
    bpy.context.view_layer.update()
    return rig


def making(**done):
    """The handles on their way: see `rigging.add_leg_controls`."""
    _body, rig = rigging.finished()
    rigging.add_leg_controls(rig, **done)
    return rig


UP = [("Foot IK.L", (0, -0.25, 0.3))]
DOWN = [("Hips", (0, 0, -0.15))]
APART = [("Foot IK.L", (0, -0.2, 0)), ("Foot IK.R", (0, 0.15, 0))]
TURNED = [("Chest", "Z", 15), ("Upper Arm.L", "Z", -20), ("Upper Arm.R", "Z", 20)]
STAGES = {
    "rest": lambda: scene(controls=0),
    "sunk": lambda: scene(controls=0, moves=DOWN),
    "control": lambda: scene(controls=1, ik=False),
    "copied": lambda: making(foot=False),
    "grown": lambda: making(pole="grown"),
    "pole": lambda: scene(ik=False),
    "bent": lambda: scene(chain=0, angle=None, flat=False, moves=UP),
    "lifted": lambda: scene(angle=None, flat=False, moves=UP),
    "side": lambda: scene(angle=0, flat=False, moves=UP),
    "poled": lambda: scene(flat=False, moves=UP),
    "flat": lambda: scene(moves=UP),
    "crouch": lambda: scene(moves=DOWN),
    "own": lambda: scene(right=True, moves=[("Hips", (0, -0.05, -0.2)), ("Foot IK.L", (0.08, -0.28, 0)), ("Knee Pole.L", (0.12, -0.2, 0)), ("Foot IK.R", (-0.06, 0.2, 0)), ("Knee Pole.R", (-0.1, 0, 0))], turns=[("Spine", "X", 12), ("Chest", "Z", 15), ("Upper Arm.L", "Z", -50), ("Lower Arm.L", "Z", -60), ("Upper Arm.R", "Z", 40), ("Lower Arm.R", "Z", 55)]),
}


def export(path):
    rigging.export_rig(path, STAGES, [*rigging.PARENTS, *rigging.LEG_CONTROLS], loose=(rigging.HIPS, *rigging.LOOSE, *rigging.LEG_CONTROLS))


def starter():
    common.reset_scene()
    rigging.with_names(rigging.finished()[1])
    return [bpy.data.objects[name] for name in ("Fighter", "Rig")]


def exercise(change=None, **options):
    common.reset_scene()
    rig = scene(**{"right": True, "moves": [*DOWN, *APART], "turns": TURNED, **options})
    if change:
        change(rig)
    bpy.context.view_layer.update()
    return rig


def prove_checks(lesson):
    proofs = studio.Proofs(lesson)
    good, bad = proofs.good, proofs.bad
    rig = exercise()
    good("both legs, the hips low, a foot in front, the arms and the chest turned")
    facts.click(rig)
    bpy.ops.object.mode_set(mode="POSE")
    good("in Pose Mode")
    bpy.ops.object.mode_set(mode="OBJECT")
    exercise(moves=[*DOWN, ("Foot IK.L", (0, 0.1, 0)), ("Foot IK.R", (0, -0.1, 0))])
    good("the other foot in front, in two small steps")
    exercise(moves=DOWN)
    bad("only the hips low", "One foot is")
    exercise(turns=TURNED[:2])
    bad("an arm that was forgotten", "The chest and both arms")
    exercise(chain=0)
    bad("Chain Length 0 on both sides", "The left leg", "The right leg")
    exercise(angle=0)
    bad("knees that point to the side", "The left leg", "The right leg")
    exercise(moves=())
    bad("the fighter stands straight", "The hips", "One foot is")
    exercise(moves=[*DOWN, ("Foot IK.L", (0.6, -0.6, 0))])
    bad("a foot too far away", "The left leg")
    exercise(lambda rig: rig.pose.bones["Foot.R"].constraints.remove(rig.pose.bones["Foot.R"].constraints[0]))
    bad("the right foot copies nothing", "The right foot")
    exercise(lambda rig: setattr(rig.pose.bones["Upper Leg.L"].location, "x", 0.15))
    bad("the thigh was moved and not its pole", "Both legs")
    exercise(lambda rig: setattr(rig.data.bones["Foot IK.R"], "use_deform", True))
    bad("a control that deforms", "The four controls")
    return proofs


def by_hand(lesson):
    """The steps on the starter file, with Blender's own operators and the clicks of the text, each beside its picture."""
    walk = bones.Walk(lesson, STAGES, {"fighter": "Fighter"}, new={"Upper Leg.L.001": "Knee Pole.L"})
    facts.load_starter(lesson)
    rig = bpy.data.objects["Rig"]

    def rule(kind):
        """Shift + Ctrl + C and a row of its menu, for the bones that are selected."""
        bpy.ops.pose.constraint_add_with_targets(type=kind)
        return rig.pose.bones[rig.data.bones.active.name].constraints[-1]

    walk.step("shows its name")
    bones.click(rig)
    bones.tab("POSE")
    walk.step()
    bones.click_bone(rig, "Hips")
    bones.grab("Z", DOWN[0][1][2])
    walk.step(f"then Z, type {DOWN[0][1][2]} ")
    bpy.ops.pose.loc_clear()
    walk.step("Alt + G")
    bones.tab("EDIT")
    bones.click_bone(rig, "Foot.L")
    walk.step()
    bpy.ops.armature.duplicate()
    bones.rename(rig, "Foot IK.L")
    walk.step("Shift + D", "type the name Foot IK.L")
    bpy.ops.armature.parent_clear(type="CLEAR")
    walk.step("Alt + P", "Clear Parent")
    handle = rig.data.edit_bones.active
    handle.length, handle.use_deform = rigging.HANDLE, False
    walk.step(f"beside Length, type {rigging.HANDLE} ", "Turn off Deform")
    bones.click_tip(rig, "Upper Leg.L")
    walk.step()
    bones.extrude(rig, (0, -0.1, 0))
    walk.step("then Y, type -0.1 ")
    bones.click_bone(rig, rig.data.edit_bones.active.name)
    bones.rename(rig, "Knee Pole.L")
    walk.step("type the name Knee Pole.L")
    bpy.ops.armature.parent_clear(type="CLEAR")
    bones.grab("Y", -0.4)
    walk.step("Alt + P", "Clear Parent", "G, Y, -0.4 and Enter")
    rig.data.edit_bones.active.use_deform = False
    walk.step("turn off Deform")
    bones.tab("POSE")
    walk.step("Pose Mode")
    bones.click_bone(rig, "Foot IK.L", "Lower Leg.L")
    reach = rule("IK")
    walk.step("choose Inverse Kinematics")
    bones.click_bone(rig, "Foot IK.L")
    bones.grab("Z", UP[0][1][2])
    bones.grab("Y", UP[0][1][1])
    walk.step(f"G, Z, {UP[0][1][2]} and Enter", f"G, Y, {UP[0][1][1]} and Enter")
    bones.click_bone(rig, "Lower Leg.L")
    reach.chain_count = 2
    walk.step("Chain Length is 0", "the number, type 2 ")
    reach.pole_target, reach.pole_subtarget = rig, "Knee Pole.L"
    walk.step("Set Pole Target to Rig", "Set the Bone below it to Knee Pole.L")
    reach.pole_angle = math.radians(-90)
    walk.step("set Pole Angle to -90")
    bones.click_bone(rig, "Knee Pole.L")
    bones.grab("X", 0.2)
    bpy.ops.pose.loc_clear()
    walk.step("Alt + G")
    bones.click_bone(rig, "Foot IK.L", "Foot.L")
    rule("COPY_ROTATION")
    walk.step("choose Copy Rotation", "World Space")
    bones.click_bone(rig, "Foot IK.L")
    bpy.ops.pose.loc_clear()
    walk.step("Alt + G")
    bones.click_bone(rig, "Hips")
    bones.grab("Z", DOWN[0][1][2])
    walk.step(f"then Z, type {DOWN[0][1][2]} ")
    return walk.end()


def prove_facts(_lesson):
    keys = facts.Keys()
    common.reset_scene()
    rig = scene()
    lines = [
        facts.expect("the constraint in the menu", [item.name for item in bpy.types.Constraint.bl_rna.properties["type"].enum_items if item.identifier == "IK"], ["Inverse Kinematics"]),
        facts.expect("Shift + D in Edit Mode of an armature", keys.on("Armature", "D", shift=True), ["armature.duplicate_move"]),
        facts.expect("Shift + I in Pose Mode", keys.on("Pose", "I", shift=True), ["pose.ik_add"]),
        facts.expect("Chain Length at the start", bpy.types.KinematicConstraint.bl_rna.properties["chain_count"].name, "Chain Length"),
    ]
    for click in (False, True):
        common.reset_scene()
        rig = making(pole="grown")
        bpy.ops.object.mode_set(mode="EDIT")
        rigging.click_bone(rig, "Knee Pole.L", part="bone" if click else "tip")
        bpy.ops.armature.parent_clear(type="CLEAR")
        bpy.ops.transform.translate(value=(0, -0.4, 0))
        bone = rig.data.edit_bones["Knee Pole.L"]
        found = bone.parent and bone.parent.name, round(bone.length, 2)
        lines.append(facts.expect(f"the pole after Alt + P and G, {'all of it' if click else 'only its tip'} selected", found, (None, 0.1) if click else ("Upper Leg.L", 0.5)))
        bpy.ops.object.mode_set(mode="OBJECT")

    def places(**options):
        common.reset_scene()
        rig = scene(**options)
        return [bone.tail.copy() for bone in rig.pose.bones]

    still = places(ik=False)
    moved = [max((one - other).length for one, other in zip(still, places(**options))) for options in ({"chain": 0, "angle": None, "flat": False}, {})]
    lines.append(facts.expect("the rules move no bone by 1 mm as long as the handle is at the foot", max(moved) < 0.001, True))
    common.reset_scene()
    rig = scene()
    rigging.symmetrize(rig)
    for letter in "LR":
        reach = rig.pose.bones[f"Lower Leg.{letter}"].constraints[0]
        lines.append(facts.expect(f"after Symmetrize as it comes, Lower Leg.{letter}", (reach.subtarget, reach.pole_subtarget, reach.chain_count, round(math.degrees(reach.pole_angle))), (f"Foot IK.{letter}", f"Knee Pole.{letter}", 2, -90)))
    return lines


if __name__ == "__main__":
    studio.write_lesson_files(LESSON_ID, starter, export, lambda lesson: [*prove_checks(lesson), by_hand(lesson), *prove_facts(lesson)], {}, limits=(900_000, 0), near=0.02)
