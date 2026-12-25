"""Builds the skeleton of lesson 6-01 inside the fire fighter, proves the checks and exports the lesson.

Run it with `node scripts/run-blender.mjs solutions/6-01-armature.py`, then `npm run sync`.
"""

import sys
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))

import common  # noqa: E402
import facts  # noqa: E402
import rigging  # noqa: E402
import studio  # noqa: E402

LESSON_ID = "6-01-armature"
FLAME = "Flame"
ENDS = {**rigging.skeleton(), FLAME: (Vector((0, 0, 1.75)), Vector((0, 0.09, 1.93)))}
PARENTS = {**rigging.PARENTS, FLAME: "Head"}
LEFT = [f"{name}.L" for name in (*rigging.ARM, *rigging.LEG)]
ARM, LEG = LEFT[:4], LEFT[4:]


def straight() -> dict:
    """The arm and the leg before the elbow and the knee are bent."""
    ends = {bone: tuple(end.copy() for end in ENDS[bone]) for bone in ENDS}
    for upper, lower in (("Upper Arm.L", "Lower Arm.L"), ("Upper Leg.L", "Lower Leg.L")):
        ends[upper][1].y = ends[lower][0].y = 0
    return ends


def stage(names, ends=None):
    def make():
        body = rigging.add_body()
        if names:
            facts.click(rigging.add_rig(ends or ENDS, names, PARENTS))
        return body

    return make


def posed():
    stage(rigging.PARENTS)()
    rig = bpy.data.objects["Rig"]
    rigging.turn(rig, "Upper Arm.L", "Y", -50)
    rigging.turn(rig, "Lower Arm.L", "Y", -60)


MIDDLE = list(rigging.MIDDLE)
STAGES = {
    "body": stage(None),
    "one": stage(["Hips"], {"Hips": (Vector((0, 0, 0)), Vector((0, 0, 1)))}),
    "hips": stage(["Hips"]),
    "spine": stage(MIDDLE),
    "arm": stage([*MIDDLE, *ARM], straight()),
    "leg": stage([*MIDDLE, *LEFT], straight()),
    "bent": stage([*MIDDLE, *LEFT]),
    "rest": stage(list(rigging.PARENTS)),
    "posed": posed,
    "own": stage(list(ENDS)),
}


def export(path):
    rigging.export_rig(path, STAGES, list(ENDS), parents=PARENTS)


def starter():
    common.reset_scene()
    return [rigging.add_body()]


def exercise(ends=None, parents=None, names=None):
    common.reset_scene()
    rigging.add_body()
    return rigging.add_rig(ends or ENDS, names, parents or PARENTS)


def prove_checks(lesson):
    proofs = studio.Proofs(lesson)
    good, bad = proofs.good, proofs.bad
    rig = exercise()
    good("the skeleton with a bone for the flame")
    facts.click(rig)
    for mode in ("EDIT", "POSE"):
        bpy.ops.object.mode_set(mode=mode)
        good(f"in {mode.title()} Mode")
    bpy.ops.object.mode_set(mode="OBJECT")
    exercise(names=[name for name in ENDS if name != FLAME])
    bad("without the bone for the flame", "A bone named Flame")
    exercise(parents={**PARENTS, FLAME: "Neck"})
    bad("the flame hangs on the neck", "A bone named Flame")
    exercise(names=[name for name in ENDS if not name.endswith(".R")])
    bad("only one side", "All 19 bones", "The bones hang", "Both sides")
    exercise(parents={**PARENTS, "Upper Leg.L": None})
    bad("a leg that hangs on nothing", "The bones hang")
    ends = {name: tuple(end.copy() for end in pair) for name, pair in ENDS.items()}
    ends["Hand.L"][1].x += 0.2
    exercise(ends)
    bad("a hand that sticks out", "Both sides", "Every bone is inside")
    ends = {name: tuple(end.copy() for end in pair) for name, pair in ENDS.items()}
    for side in "LR":
        ends[f"Upper Leg.{side}"][1].z = ends[f"Lower Leg.{side}"][0].z = 0.75
    exercise(ends)
    bad("knees that are too high", "Knees and elbows")
    common.reset_scene()
    rigging.add_body()
    bad("no rig", "An armature named Rig", "All 19 bones", "The bones hang", "Both sides", "Every bone is inside", "Knees and elbows", "A bone named Flame", silent="No object named")
    return proofs


def by_hand():
    """The steps of the lesson with Blender's own operators, and the places of the bones that come out."""
    common.reset_scene()
    rigging.add_body()
    bpy.ops.object.armature_add()
    rig = bpy.context.object
    first = [tuple(end) for bone in rig.data.bones for end in (bone.head_local, bone.tail_local)]
    if first != [(0, 0, 0), (0, 0, 1)]:
        common.fail(f"a new armature has a bone from and to {first}")
    rig.name = "Rig"
    bpy.ops.object.mode_set(mode="EDIT")
    bones = rig.data.edit_bones

    def pick(bone, *ends):
        bpy.ops.armature.select_all(action="DESELECT")
        for end in ends:
            setattr(bones[bone], end, True)
        if len(ends) == 3:
            bones.active = bones[bone]

    whole = ("select", "select_head", "select_tail")

    def grow(name, by):
        old = {bone.name for bone in bones}
        bpy.ops.armature.extrude_move(TRANSFORM_OT_translate={"value": by})
        made = next(bone for bone in bones if bone.name not in old)
        made.name = name

    pick("Bone", "select_head")
    bpy.ops.transform.translate(value=(0, 0, 0.95))
    pick("Bone", "select_tail")
    bpy.ops.transform.translate(value=(0, 0, 0.08))
    bones["Bone"].name = "Hips"
    for name, by in (("Spine", 0.16), ("Chest", 0.2), ("Neck", 0.1), ("Head", 0.21)):
        grow(name, (0, 0, by))
    pick("Chest", "select_tail")
    for name in ARM:
        grow(name, straight()[name][1] - straight()[name][0])
    pick("Hips", "select_head")
    grow("Upper Leg.L", (0, 0, -0.38))
    if bones["Upper Leg.L"].parent:
        common.fail("a bone from the root of the hips has a parent already")
    pick("Upper Leg.L", *whole)
    bpy.ops.transform.translate(value=(0.09, 0, -0.05))
    pick("Upper Leg.L", "select_tail")
    for name in LEG[1:]:
        grow(name, straight()[name][1] - straight()[name][0])
    for upper, by in (("Upper Leg.L", -0.02), ("Upper Arm.L", 0.02)):
        pick(upper, "select_tail")
        bpy.ops.transform.translate(value=(0, by, 0))
    pick("Upper Leg.L", *whole)
    for part in whole:
        setattr(bones["Hips"], part, True)
    bones.active = bones["Hips"]
    bpy.ops.armature.parent_set(type="OFFSET")
    bpy.ops.armature.select_all(action="SELECT")
    bpy.ops.armature.symmetrize()
    found = {bone.name: (bone.parent.name if bone.parent else None, bone.head.copy(), bone.tail.copy()) for bone in bones}
    bpy.ops.object.mode_set(mode="OBJECT")
    if {name: parent for name, (parent, *_ends) in found.items()} != rigging.PARENTS:
        common.fail(f"the steps make {found}")
    off = max((one - other).length for name, (_parent, *ends) in found.items() for one, other in zip(ends, ENDS[name]))
    if off > 0.002:
        common.fail(f"the steps put a bone {off:.3f} m from where the site shows it")
    return f"the steps with Blender's own tools make these {len(found)} bones, at most {off * 1000:.1f} mm away"


def prove_facts(_lesson):
    keys = facts.Keys()
    parent = bpy.ops.armature.parent_set.get_rna_type().properties["type"].enum_items
    return [
        by_hand(),
        facts.expect("Ctrl + P in Edit Mode", keys.on("Armature", "P", ctrl=True), ["armature.parent_set"]),
        facts.expect("E in Edit Mode", keys.on("Armature", "E"), ["armature.extrude_move"]),
        facts.expect("Ctrl + Tab", keys.on("Object Non-modal", "TAB", ctrl=True), ["view3d.object_mode_pie_or_toggle"]),
        facts.expect("Alt + R in Pose Mode", keys.on("Pose", "R", alt=True), ["pose.rot_clear"]),
        facts.expect("the menu of Ctrl + P", [item.name for item in parent], ["Connected", "Keep Offset"]),
        facts.expect("the row in the Armature menu", bpy.ops.armature.symmetrize.get_rna_type().name, "Symmetrize"),
    ]


if __name__ == "__main__":
    studio.write_lesson_files(LESSON_ID, starter, export, lambda lesson: [*prove_checks(lesson), *prove_facts(lesson)], {}, limits=(600_000, 0), near=0.02)
