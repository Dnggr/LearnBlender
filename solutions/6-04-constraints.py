"""Gives the bones of the fire fighter of lesson 6-04 their constraints, proves the checks and exports the lesson.

Run it with `node scripts/run-blender.mjs solutions/6-04-constraints.py`, then `npm run sync`.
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

LESSON_ID = "6-04-constraints"
KNEE, ANKLE = (0, 150), (-40, 30)


def limit(rig, bone, low, high):
    rigging.constrain(rig, "LIMIT_ROTATION", bone, use_limit_x=True, min_x=math.radians(low), max_x=math.radians(high), owner_space="LOCAL", use_transform_limit=True)


def scene(look=True, track="TRACK_NEGATIVE_Z", knees=(), feet=(), back=False, aim=(0, 0, 0), turns=()):
    _body, rig = rigging.finished()
    if look:
        rigging.add_look(rig)
        if track:
            rigging.constrain(rig, "DAMPED_TRACK", "Head", rigging.LOOK, track_axis=track)
    for bone in knees:
        limit(rig, bone, *KNEE)
    for bone in feet:
        limit(rig, bone, *ANKLE)
    if back:
        rigging.constrain(rig, "COPY_ROTATION", "Chest", "Spine", target_space="LOCAL", owner_space="LOCAL")
    if look and any(aim):
        rigging.move(rig, rigging.LOOK, aim)
    bpy.context.view_layer.update()
    for turn in turns:
        rigging.turn(rig, *turn)
    return rig


def early(done):
    _body, rig = rigging.finished()
    rigging.add_look(rig, done)
    return rig


ASIDE = (-0.4, 0, 0)
LEFT_KNEE = {"aim": ASIDE, "knees": ("Lower Leg.L",)}
ALL = {"knees": ("Lower Leg.L", "Lower Leg.R"), "feet": ("Foot.L", "Foot.R"), "back": True}
BOW = ("Spine", "X", 18)
STAGES = {
    "rest": lambda: rigging.finished()[1],
    # The same places, but Look is connected to Head in the first one, and they share a ball.
    "made": lambda: early(False),
    "free": lambda: early("free"),
    "look": lambda: scene(track=None),
    "fallen": lambda: scene(track="TRACK_Y"),
    "tracked": scene,
    "aside": lambda: scene(aim=ASIDE),
    "broken": lambda: scene(aim=ASIDE, turns=[("Lower Leg.L", "X", -60)]),
    "knee": lambda: scene(**LEFT_KNEE, turns=[("Lower Leg.L", "X", 75)]),
    "bow": lambda: scene(**LEFT_KNEE, back=True, turns=[("Lower Leg.L", "X", 75), BOW]),
    "own": lambda: scene(**ALL, aim=(0.35, 0, 0.15), turns=[BOW, ("Upper Leg.R", "X", -45), ("Lower Leg.R", "X", 60), ("Foot.R", "X", 15), ("Upper Leg.L", "X", 10), ("Lower Leg.L", "X", 20), ("Foot.L", "X", 10)]),
}


def export(path):
    rigging.export_rig(path, STAGES, [*rigging.PARENTS, rigging.LOOK], loose=(rigging.HIPS, *rigging.LOOSE, rigging.LOOK))


def starter():
    common.reset_scene()
    rigging.with_names(rigging.finished()[1])
    return [bpy.data.objects[name] for name in ("Fighter", "Rig")]


def exercise(change=None, **options):
    common.reset_scene()
    rig = scene(**{**ALL, "aim": (0.3, 0, 0), **options})
    if change:
        change(rig)
    bpy.context.view_layer.update()
    return rig


def prove_checks(lesson):
    proofs = studio.Proofs(lesson)
    good, bad = proofs.good, proofs.bad
    rig = exercise()
    good("all constraints")
    facts.click(rig)
    bpy.ops.object.mode_set(mode="POSE")
    good("in Pose Mode")
    bpy.ops.object.mode_set(mode="EDIT")
    good("in Edit Mode")
    bpy.ops.object.mode_set(mode="OBJECT")
    exercise(track="TRACK_Y")
    bad("the top of the head points at Look", "The face looks")
    exercise(lambda rig: setattr(rig.pose.bones["Head"].constraints[0], "influence", 0.5))
    bad("the influence is one half", "The face looks")
    exercise(knees=("Lower Leg.L",))
    bad("the right knee was forgotten", "The right knee")
    exercise(lambda rig: setattr(rig.pose.bones["Foot.L"].constraints[0], "owner_space", "WORLD"))
    bad("a limit in World Space", "The left foot")
    exercise(lambda rig: setattr(rig.pose.bones["Foot.R"].constraints[0], "max_x", 3))
    bad("a foot that turns too far", "The right foot")
    exercise(lambda rig: setattr(rig.pose.bones["Chest"].constraints[0], "target_space", "WORLD"))
    bad("the chest copies in World Space", "Chest turns")
    exercise(lambda rig: setattr(rig.data.bones[rigging.LOOK], "use_deform", True))
    bad("Look still deforms", "Look is")
    return proofs


def by_hand(lesson):
    """The steps on the starter file, with Blender's own operators and the clicks of the text, each beside its picture."""
    walk = bones.Walk(lesson, STAGES, {"fighter": "Fighter"}, new={"Head.001": rigging.LOOK})
    facts.load_starter(lesson)
    rig = bpy.data.objects["Rig"]

    def rule(kind):
        """Shift + Ctrl + C and a row of its menu, for the bones that are selected."""
        bpy.ops.pose.constraint_add_with_targets(type=kind)
        return rig.pose.bones[rig.data.bones.active.name].constraints[-1]

    def turn(degrees):
        bones.turn("X", degrees)
        walk.step(f"then X, type {degrees} ")

    walk.step("shows its name")
    bones.click(rig)
    bones.tab("EDIT")
    walk.step()
    bones.click_tip(rig, "Head")
    bones.extrude(rig, (0, -0.1, 0))
    walk.step("then Y, type -0.1 ")
    bones.click_bone(rig, rig.data.edit_bones.active.name)
    bones.rename(rig, rigging.LOOK)
    walk.step("type the name Look")
    bpy.ops.armature.parent_clear(type="CLEAR")
    walk.step("Alt + P", "Clear Parent")
    bones.grab("Y", -0.6)
    bones.grab("Z", -0.1)
    walk.step("G, Y, -0.6 and Enter", "G, Z, -0.1 and Enter")
    rig.data.edit_bones.active.use_deform = False
    walk.step("Turn off Deform")
    bones.tab("POSE")
    walk.step("Pose Mode")
    bones.click_bone(rig, rigging.LOOK, "Head")
    track = rule("DAMPED_TRACK")
    walk.step("choose Damped Track")
    track.track_axis = "TRACK_NEGATIVE_Z"
    walk.step("Click -Z")
    bones.click_bone(rig, rigging.LOOK)
    bones.grab("X", ASIDE[0])
    walk.step(f"then X, type {ASIDE[0]} ")
    bones.click_bone(rig, "Lower Leg.L")
    walk.step()
    turn(-60)
    bpy.ops.pose.rot_clear()
    walk.step("Alt + R")
    knee = rule("LIMIT_ROTATION")
    knee.owner_space = "LOCAL"
    walk.step("choose Limit Rotation", "Owner to Local Space")
    knee.use_limit_x, knee.min_x, knee.max_x, knee.use_transform_limit = True, *map(math.radians, KNEE), True
    walk.step(f"Min at {KNEE[0]}", f"beside Max, type {KNEE[1]} ", "Affect Transform")
    turn(75)
    turn(-100)
    turn(75)
    bones.click_bone(rig, "Spine", "Chest")
    back = rule("COPY_ROTATION")
    walk.step("choose Copy Rotation")
    back.target_space = back.owner_space = "LOCAL"
    walk.step("Local Space")
    bones.click_bone(rig, "Spine")
    turn(BOW[2])
    return walk.end()


def prove_facts(_lesson):
    keys = facts.Keys()
    common.reset_scene()
    rig = scene(**ALL)
    spine, chest = rig.pose.bones["Spine"], rig.pose.bones["Chest"]
    rigging.turn(rig, "Spine", "X", 20)
    bpy.context.view_layer.update()

    def angle(bone):
        matrix = bone.matrix @ bone.bone.matrix_local.inverted()
        return math.degrees(matrix.to_quaternion().angle)

    lines = [
        facts.expect("the chest leans twice as far as the spine", (round(angle(spine)), round(angle(chest))), (20, 40)),
        facts.expect("Shift + Ctrl + C in Pose Mode", keys.on("Pose", "C", shift=True, ctrl=True), ["pose.constraint_add_with_targets"]),
        facts.expect("Alt + P in Edit Mode of an armature", keys.on("Armature", "P", alt=True), ["armature.parent_clear"]),
        facts.expect("rows of its menu", [item.name for item in bpy.ops.armature.parent_clear.get_rna_type().properties["type"].enum_items], ["Clear Parent", "Disconnect Bone"]),
        facts.expect("the constraints in the menu", [item.name for item in bpy.types.Constraint.bl_rna.properties["type"].enum_items if item.identifier in ("DAMPED_TRACK", "COPY_ROTATION", "LIMIT_ROTATION")], ["Copy Rotation", "Limit Rotation", "Damped Track"]),
        facts.expect("Track Axis at the start", bpy.types.DampedTrackConstraint.bl_rna.properties["track_axis"].name, "Track Axis"),
    ]
    lines += [
        facts.expect("the row in Armature > Parent", facts.menu_rows("VIEW3D_MT_edit_armature_parent"), ["Make", "Clear"]),
        facts.expect("Alt + R in Pose Mode", keys.on("Pose", "R", alt=True), ["pose.rot_clear"]),
    ]

    def knee(*turns, limited=True, owner="LOCAL"):
        """R, X and a number on the left knee, one after the other, with the limit after the first when it has one."""
        common.reset_scene()
        rig = scene(aim=ASIDE, knees=("Lower Leg.L",) if limited else ())
        if limited:
            rig.pose.bones["Lower Leg.L"].constraints[0].owner_space = owner
        rigging.on_bone(rig, "Lower Leg.L")
        bone = rig.pose.bones["Lower Leg.L"]
        for degrees in turns:
            bpy.ops.transform.rotate(value=math.radians(degrees), orient_axis="X", orient_type="GLOBAL", constraint_axis=(True, False, False))
            bpy.context.view_layer.update()
        turned = bone.parent.matrix.inverted() @ bone.matrix
        rest = bone.parent.bone.matrix_local.inverted() @ bone.bone.matrix_local
        return round(math.degrees((rest.inverted() @ turned).to_euler().x)) + 0

    lines += [
        facts.expect("the knee after R, X, -60 without a limit", knee(-60, limited=False), -60),
        facts.expect("the knee after R, X, 75 / -100 / 75 with the limit", [knee(75), knee(75, -100), knee(75, -100, 75)], [75, 0, 75]),
        facts.expect("the leg turns away in World Space", abs(knee(owner="WORLD")) > 45, True),
    ]
    common.reset_scene()
    rig = scene(aim=ASIDE, turns=[("Lower Leg.L", "X", -60)])
    limit(rig, "Lower Leg.L", *KNEE)
    rigging.on_bone(rig, "Lower Leg.L")
    bpy.context.view_layer.update()
    bone = rig.pose.bones["Lower Leg.L"]
    lines.append(facts.expect("the turn that the limit hides", (round(angle(bone)), round(math.degrees(bone.matrix_basis.to_euler().x))), (0, -60)))
    return lines


if __name__ == "__main__":
    studio.write_lesson_files(LESSON_ID, starter, export, lambda lesson: [*prove_checks(lesson), by_hand(lesson), *prove_facts(lesson)], {}, limits=(900_000, 0), near=0.02)
