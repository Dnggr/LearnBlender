"""Rigs the fire fighter of lesson 6-07 from nothing to a stance, proves the checks and exports the lesson.

Run it with `node scripts/run-blender.mjs solutions/6-07-rigged-fighter.py`, then `npm run sync`.
"""

import math
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))

import bones  # noqa: E402
import common  # noqa: E402
import facts  # noqa: E402
import fighter  # noqa: E402
import rigging  # noqa: E402
import studio  # noqa: E402

LESSON_ID = "6-07-rigged-fighter"
ENDS = bones.typed()
MIDDLE = rigging.MIDDLE
# The weapons as the numbers of the steps leave them.
HELD = {
    "Sword": Matrix.Translation((-0.7, 0, 1.022)),
    "Shield": Matrix.Translation((0.545, 0.01, 1.195)) @ Matrix.Rotation(math.radians(50), 4, "Y"),
}
ASIDE = [("Look", (0.4, 0, 0))]
CROUCH = [("Hips", (0, 0, -0.15)), ("Foot IK.L", (0, 0, 0.15))]
GUARD = [("Hips", (0, 0, -0.15)), ("Foot IK.L", (0, -0.26, 0)), ("Foot IK.R", (0, 0.22, 0)), ("Knee Pole.L", (0.15, 0, 0)), ("Knee Pole.R", (-0.2, 0, 0))]
BODY = [("Spine", "Z", -12), ("Chest", "Z", -12)]
SWORD_ARM = [("Upper Arm.R", "Y", 45), ("Upper Arm.R", "Z", 25), ("Lower Arm.R", "Y", 55), ("Hand.R", "Z", 60), ("Hand.R", "X", 45)]
SHIELD_ARM = [("Upper Arm.L", "Z", -45), ("Lower Arm.L", "Z", -65)]


def made(**options):
    """The fighter of the steps, with its bones and weapons where the text puts them."""
    return lambda: rigging.complete(**{"ends": ENDS, "held": HELD, **options})


def bones_only(names, handles=(), **ends):
    """Some of the bones and handles, and the weapons on the ground."""
    def build():
        rig = rigging.complete(bones=names, handles=False, both=False, bound=False, look=False, armed=False, ends={**ENDS, **ends})
        if handles:
            rigging.add_leg_controls(rig, pole="Knee Pole.L" in handles)
        if "Look" in handles:
            rigging.add_look(rig, done=False)
    return build


ARM = [*MIDDLE, rigging.FLAME, *bones.ARM]
STAGES = {
    "body": made(bones=(), armed=False),
    "one": bones_only(["Hips"], Hips=(Vector((0, 0, 0)), Vector((0, 0, 1)))),
    "hips": bones_only(["Hips"]),
    "middle": bones_only(MIDDLE),
    "spine": bones_only([*MIDDLE, rigging.FLAME]),
    "arm": bones_only(ARM),
    "thigh": bones_only([*ARM, "Upper Leg.L"]),
    "left": bones_only(rigging.LEFT_AND_MIDDLE),
    "foot_handle": bones_only(rigging.LEFT_AND_MIDDLE, ["Foot IK.L"]),
    "pole": bones_only(rigging.LEFT_AND_MIDDLE, ["Foot IK.L", "Knee Pole.L"]),
    "third": bones_only(rigging.LEFT_AND_MIDDLE, ["Foot IK.L", "Knee Pole.L", "Look"]),
    "handles": made(both=False, bound=False, look=False, armed=False),
    "both": made(look=False, armed=False, stiff=False, clean=False),
    "red": made(look=False, armed=False),
    "tracked": made(armed=False),
    "look": made(armed=False, moves=ASIDE),
    "sword": made(held={**HELD, "Shield": rigging.LYING["Shield"]}),
    "armed": made(),
    "crouch": made(moves=CROUCH),
    "wide": made(moves=GUARD[:3]),
    "low": made(moves=GUARD),
    "turned": made(moves=GUARD, turns=BODY),
    "raised": made(moves=GUARD, turns=[*BODY, *SWORD_ARM]),
    "stance": made(moves=GUARD, turns=[*BODY, *SWORD_ARM, *SHIELD_ARM]),
    "own": lambda: rigging.complete(plan=fighter.BRUTE, **rigging.LUNGE),
}
WEIGHTS = {"red": "Foot.L"}


def export(path):
    rigging.export_rig(path, STAGES, [*rigging.PARENTS, *rigging.HANDLES], loose=(rigging.HIPS, *rigging.LOOSE, *rigging.HANDLES), weights=WEIGHTS, props={"sword": "Sword", "shield": "Shield"})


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
    common.reset_scene()
    STAGES["stance"]()
    good("the fighter of the steps in its stance")

    exercise(lambda rig: setattr(bpy.data.objects["Fighter"], "scale", (1.1, 1.1, 1.1)))
    bad("a scale that was not applied", "The scale", "Every bone")
    exercise(lambda rig: bpy.data.objects["Fighter"].modifiers.new("Mirror", "MIRROR"))
    bad("the Mirror is still there", "The body is whole")
    exercise(lambda rig: setattr(rig.pose.bones["Upper Leg.L"].location, "x", 0.15))
    bad("the thigh was moved and not its pole", "Both legs")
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


def by_hand(lesson):
    """The steps on the starter file, and then the checks. Only the paint is not a stroke of the brush."""
    walk = bones.Walk(lesson, STAGES, {"fighter": "Fighter", "sword": "Sword", "shield": "Shield"}, new={"Bone": "Hips"}, weights=WEIGHTS)
    facts.load_starter(lesson)
    body, sword, shield = (bpy.data.objects[name] for name in ("Fighter", "Sword", "Shield"))
    walk.step()
    bpy.ops.object.armature_add(location=(0, 0, 0))
    rig = bpy.context.object
    rig.name = "Rig"
    walk.step("Rig")
    rig.show_in_front = rig.data.show_names = True
    walk.step("In Front", "Names")

    def pull(axis, value):
        bones.grab(axis, value)
        return f"G, {axis}, {value:g} and Enter"

    def ends(name, head=None, tail=None):
        """E, a click somewhere near, F2, and the numbers of the Item tab. The new bone is still the active one."""
        bones.extrude(rig, (0.05, 0, -0.05), name)
        bones.type_ends(rig, head=head, tail=tail)
        return [name, *(bones.said(place) for place in (head, tail) if place is not None)]

    bones.tab("EDIT")
    bones.click_root(rig, "Bone")
    words = [pull("Z", 0.95)]
    bones.click_tip(rig, "Bone")
    words.append(pull("Z", 0.08))
    bones.rename(rig, "Hips")
    walk.step(*words, "Hips")
    words = []
    for name, up in (("Spine", 0.16), ("Chest", 0.2), ("Neck", 0.1), ("Head", 0.21)):
        bones.extrude(rig, (0, 0, up), name)
        words.append(f"E, Z, {up:g} and Enter. Name it {name}.")
    walk.step(*words)
    walk.step(*ends("Flame", tail=ENDS["Flame"][1]))
    bones.click_tip(rig, "Chest")
    walk.step(*(word for name in bones.ARM for word in ends(name, tail=ENDS[name][1])))
    bones.click_root(rig, "Hips")
    walk.step(*ends("Upper Leg.L", *ENDS["Upper Leg.L"]))
    bones.click_tip(rig, "Upper Leg.L")
    walk.step(*(word for name in bones.LEG[1:] for word in ends(name, tail=ENDS[name][1])))
    bones.click_bone(rig, "Upper Leg.L", "Hips")
    bpy.ops.armature.parent_set(type="OFFSET")
    walk.step("Upper Leg.L", "Keep Offset")
    bpy.ops.armature.select_all(action="SELECT")
    before = rig.data.edit_bones["Head"].z_axis.y
    bpy.ops.armature.calculate_roll(type="GLOBAL_POS_Y")
    after = rig.data.edit_bones["Head"].z_axis.y
    walk.step("Shift + N", "Global +Y Axis")

    def free(name):
        bpy.ops.armature.parent_clear(type="CLEAR")
        rig.data.edit_bones[name].use_deform = False

    bones.click_bone(rig, "Foot.L")
    bpy.ops.armature.duplicate()
    bones.rename(rig, "Foot IK.L")
    free("Foot IK.L")
    rig.data.edit_bones["Foot IK.L"].length = rigging.HANDLE
    walk.step("Foot IK.L", f"Length to {rigging.HANDLE}", "Clear Parent", "Deform")
    bones.click_tip(rig, "Upper Leg.L")
    bones.extrude(rig, (0, -0.1, 0))
    bones.click_bone(rig, rig.data.edit_bones.active.name)
    bones.rename(rig, "Knee Pole.L")
    free("Knee Pole.L")
    walk.step("Knee Pole.L", "E, Y, -0.1 and Enter", "Clear Parent", pull("Y", -0.4), "Deform")
    bones.click_tip(rig, "Head")
    bones.extrude(rig, (0, -0.1, 0))
    bones.click_bone(rig, rig.data.edit_bones.active.name)
    bones.rename(rig, "Look")
    walk.step("Look", "E, Y, -0.1 and Enter")
    free("Look")
    walk.step("Clear Parent", pull("Y", -0.6), pull("Z", -0.1), "Deform")

    def rule(kind, source, owner):
        bones.click_bone(rig, source, owner)
        bpy.ops.pose.constraint_add_with_targets(type=kind)
        return rig.pose.bones[owner].constraints[-1]

    bones.tab("POSE")
    reach = rule("IK", "Foot IK.L", "Lower Leg.L")
    walk.step("Inverse Kinematics")
    reach.chain_count, reach.pole_target, reach.pole_subtarget, reach.pole_angle = 2, rig, "Knee Pole.L", math.radians(-90)
    walk.step("Chain Length to 2", "Pole Target to Rig", "Knee Pole.L", "Pole Angle to -90")
    rule("COPY_ROTATION", "Foot IK.L", "Foot.L")
    walk.step("Copy Rotation")
    bones.click_bone(rig, "Foot IK.L")
    bones.grab("Z", 0.2)
    bpy.context.view_layer.update()
    if rig.pose.bones["Lower Leg.L"].head.y > -0.1:
        common.fail("the knee does not bend to the front")
    bpy.ops.pose.loc_clear()
    walk.step("Alt + G")
    bones.tab("EDIT")
    bpy.ops.armature.select_all(action="SELECT")
    bpy.ops.armature.symmetrize()
    walk.step("Symmetrize", f"{len(rig.data.edit_bones)} bones")
    bones.tab("OBJECT")
    bones.click(body)
    bones.click(rig, shift=True)
    bpy.ops.object.parent_set(type="ARMATURE_AUTO")
    walk.step("With Automatic Weights")
    bones.click(rig)
    bones.click(body, shift=True)
    bones.tab("WEIGHT_PAINT")
    for side, letter in ((1, "L"), (-1, "R")):
        rigging.paint(body, f"Foot.{letter}", (-1, -1, -1), (1, 1, ENDS["Foot.L"][0].z + 0.035), side)
    rigging.paint(body, "Head", (-1, -1, ENDS["Head"][0].z + 0.02), (1, 1, ENDS["Head"][1].z - 0.05))
    bones.click_bone(rig, "Head")
    bones.click_bone(rig, "Foot.L")
    walk.step("Weight Paint", "click Head", "click Foot.L")
    bpy.ops.object.vertex_group_limit_total(group_select_mode="ALL", limit=4)
    bpy.ops.object.vertex_group_normalize_all(group_select_mode="BONE_DEFORM", lock_active=False)
    walk.step("Limit Total", "Normalize All")
    bones.tab("OBJECT")
    bones.click(rig)
    bones.tab("POSE")
    rule("DAMPED_TRACK", "Look", "Head").track_axis = "TRACK_NEGATIVE_Z"
    walk.step("Damped Track", "Track Axis to -Z")
    bones.click_bone(rig, "Look")
    bones.grab("X", 0.4)
    walk.step("then X, type 0.4")
    bpy.ops.pose.loc_clear()
    walk.step("Alt + G")

    def hang(thing, bone):
        bones.click(rig, shift=True)
        bones.tab("POSE")
        bones.click_bone(rig, bone)
        bpy.ops.object.parent_set(type="BONE")
        walk.step(bone, "choose Bone")

    bones.tab("OBJECT")
    bones.click(sword)
    bones.grab("Z", 1)
    bones.turn("X", -90)
    walk.step("G, Z, 1 and Enter", "R, X, -90 and Enter")
    hang(sword, "Hand.R")
    bones.tab("OBJECT")
    bones.click(shield)
    bones.turn("Y", 50)
    walk.step("R, Y, 50 and Enter", *(pull(axis, value) for axis, value in (("X", -0.205), ("Y", -0.09), ("Z", 1.215))))
    hang(shield, "Lower Arm.L")

    def pose(*changes):
        words = []
        for name, axis, value in changes:
            if name not in words:
                bones.click_bone(rig, name)
            if name in rigging.HANDLES or name == "Hips":
                bones.grab(axis, value)
                words.append(f"G, {axis}, {value:g} and Enter")
            else:
                bones.turn(axis, value)
                words.append(f"R, {axis}, {value:g} and Enter")
            words.append(name)
        walk.step(*words)

    def moves(stage):
        return [(name, "XYZ"[index], value) for name, by in stage for index, value in enumerate(by) if value]

    pose(*moves(CROUCH))
    bpy.ops.pose.select_all(action="SELECT")
    bpy.ops.pose.loc_clear()
    bpy.ops.pose.rot_clear()
    pose(*moves(GUARD[:3]))
    pose(*moves(GUARD[3:]))
    pose(*BODY)
    pose(*SWORD_ARM)
    pose(*SHIELD_ARM)
    walk.step("Ctrl + S")
    proofs = studio.Proofs(lesson)
    proofs.good("the fighter of the steps, made by hand")
    return [walk.end(), *proofs, f"the back of Head points to Y {before:.0f} before Recalculate Roll and to {after:.0f} after it"]


def third_hint(lesson):
    """The numbers of the third hint, on the broad fighter in its rest pose."""
    rig = exercise(moves=(), turns=())
    hint, words = lesson["hints"][2], []
    for name, by in (("Hips", (0, 0, -0.14)), ("Foot IK.L", (0, -0.3, 0)), ("Foot IK.R", (0, 0.22, 0))):
        rigging.move(rig, name, by)
        words.append(name)
    for name, axis, degrees in (("Spine", "Z", 14), ("Chest", "Z", 14), ("Upper Arm.R", "Z", 70), ("Hand.R", "X", 65), ("Upper Arm.L", "Z", -30), ("Lower Arm.L", "Z", -75)):
        rigging.turn(rig, name, axis, degrees)
        words.append(f"{axis}, {degrees}")
    missing = [word for word in words if word not in hint]
    if missing:
        common.fail(f"the third hint does not say {missing}")
    proofs = studio.Proofs(lesson)
    proofs.good("the numbers of the third hint")
    return list(proofs)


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
    studio.write_lesson_files(LESSON_ID, starter, export, lambda lesson: [*prove_checks(lesson), *by_hand(lesson), *third_hint(lesson), *prove_facts(lesson)], {}, limits=(900_000, 0), near=0.02)
