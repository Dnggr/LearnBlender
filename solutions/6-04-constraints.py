"""Gives the bones of the fire fighter of lesson 6-04 their constraints, proves the checks and exports the lesson.

Run it with `node scripts/run-blender.mjs solutions/6-04-constraints.py`, then `npm run sync`.
"""

import math
import sys
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))

import common  # noqa: E402
import facts  # noqa: E402
import rigging  # noqa: E402
import studio  # noqa: E402

LESSON_ID = "6-04-constraints"
LOOK = "Look"
KNEE, ANKLE = (0, 150), (-40, 30)


def add_look(rig, done=True):
    """The steps with Blender's own tools: a bone out of the tip of Head, without a parent, in front of the face."""
    with rigging.editing(rig) as bones:
        old = {bone.name for bone in bones}
        bpy.ops.armature.select_all(action="DESELECT")
        bones["Head"].select_tail = True
        bpy.ops.armature.extrude_move(TRANSFORM_OT_translate={"value": (0, -0.1, 0)})
        next(bone for bone in bones if bone.name not in old).name = LOOK
        if done:
            bpy.ops.armature.select_all(action="DESELECT")
            for part in ("select", "select_head", "select_tail"):
                setattr(bones[LOOK], part, True)
            bpy.ops.armature.parent_clear(type="CLEAR")
            bpy.ops.transform.translate(value=(0, -0.6, 0))
            bpy.ops.transform.translate(value=(0, 0, -0.1))
            bones[LOOK].use_deform = False


def limit(rig, bone, low, high):
    rigging.constrain(rig, "LIMIT_ROTATION", bone, use_limit_x=True, min_x=math.radians(low), max_x=math.radians(high), owner_space="LOCAL", use_transform_limit=True)


def scene(look=True, track="TRACK_NEGATIVE_Z", knees=(), feet=(), back=False, aim=(0, 0, 0), turns=()):
    _body, rig = rigging.finished()
    if look:
        add_look(rig)
        if track:
            rigging.constrain(rig, "DAMPED_TRACK", "Head", LOOK, track_axis=track)
    for bone in knees:
        limit(rig, bone, *KNEE)
    for bone in feet:
        limit(rig, bone, *ANKLE)
    if back:
        rigging.constrain(rig, "COPY_ROTATION", "Chest", "Spine", target_space="LOCAL", owner_space="LOCAL")
    if look and any(aim):
        rigging.move(rig, LOOK, aim)
    bpy.context.view_layer.update()
    for turn in turns:
        rigging.turn(rig, *turn)
    return rig


def early():
    _body, rig = rigging.finished()
    add_look(rig, done=False)
    return rig


ASIDE = (-0.4, 0, 0)
LEFT_KNEE = {"aim": ASIDE, "knees": ("Lower Leg.L",)}
ALL = {"knees": ("Lower Leg.L", "Lower Leg.R"), "feet": ("Foot.L", "Foot.R"), "back": True}
BOW = ("Spine", "X", 18)
STAGES = {
    "rest": lambda: rigging.finished()[1],
    "made": early,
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
    rigging.export_rig(path, STAGES, [*rigging.PARENTS, LOOK], loose=(rigging.HIPS, *rigging.LOOSE, LOOK))


def starter():
    common.reset_scene()
    rigging.finished()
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
    exercise(lambda rig: setattr(rig.data.bones[LOOK], "use_deform", True))
    bad("Look still deforms", "Look is")
    return proofs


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
    rigging.turn(rig, "Lower Leg.L", "X", -60)
    bpy.context.view_layer.update()
    lines.append(facts.expect("a knee turned by -60 stays straight", abs(angle(rig.pose.bones["Lower Leg.L"])) < 0.5, True))
    return lines


if __name__ == "__main__":
    studio.write_lesson_files(LESSON_ID, starter, export, lambda lesson: [*prove_checks(lesson), *prove_facts(lesson)], {}, limits=(900_000, 0), near=0.02)
