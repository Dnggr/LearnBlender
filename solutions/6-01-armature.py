"""Builds the skeleton of lesson 6-01 inside the fire fighter, proves the checks and exports the lesson.

Run it with `node scripts/run-blender.mjs solutions/6-01-armature.py`, then `npm run sync`.
"""

import sys
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))

import bones  # noqa: E402
import common  # noqa: E402
import facts  # noqa: E402
import rigging  # noqa: E402
import studio  # noqa: E402

LESSON_ID = "6-01-armature"
FLAME = rigging.FLAME
ENDS = bones.typed()
PARENTS = {name: parent for name, parent in rigging.PARENTS.items() if name != FLAME}  # what the steps make
ARM, LEG, LEFT = bones.ARM, bones.LEG, [*bones.ARM, *bones.LEG]


def stage(names, ends=None):
    def make():
        body = rigging.add_body()
        if names:
            facts.click(rigging.add_rig(ends or ENDS, names))
        return body

    return make


def posed():
    stage(list(PARENTS))()
    rig = bpy.data.objects["Rig"]
    rigging.turn(rig, "Upper Arm.L", "Y", -50)


MIDDLE = list(rigging.MIDDLE)
STRAIGHT = bones.typed(knee=False, elbow=False)
STAGES = {
    "body": stage(None),
    "one": stage(["Hips"], {"Hips": (Vector((0, 0, 0)), Vector((0, 0, 1)))}),
    "root": stage(["Hips"], {"Hips": (ENDS["Hips"][0], Vector((0, 0, 1)))}),
    "hips": stage(MIDDLE[:1]),
    "waist": stage(MIDDLE[:2]),
    "ribs": stage(MIDDLE[:3]),
    "spine": stage(MIDDLE),
    "shoulder": stage([*MIDDLE, *ARM[:1]], STRAIGHT),
    "upper": stage([*MIDDLE, *ARM[:2]], STRAIGHT),
    "fore": stage([*MIDDLE, *ARM[:3]], STRAIGHT),
    "arm": stage([*MIDDLE, *ARM], STRAIGHT),
    # The new bone starts at the root of Hips, between the legs.
    "thigh": stage([*MIDDLE, *ARM, LEG[0]], {**STRAIGHT, LEG[0]: (ENDS["Hips"][0], ENDS["Hips"][0] - Vector((0, 0, 0.38)))}),
    "upper_leg": stage([*MIDDLE, *ARM, *LEG[:1]], STRAIGHT),
    "shin": stage([*MIDDLE, *ARM, *LEG[:2]], STRAIGHT),
    "leg": stage([*MIDDLE, *LEFT], STRAIGHT),
    "knee": stage([*MIDDLE, *LEFT], bones.typed(elbow=False)),
    "bent": stage([*MIDDLE, *LEFT]),
    "rest": stage(list(PARENTS)),
    "posed": posed,
    "own": stage(list(ENDS)),
}


def export(path):
    rigging.export_rig(path, STAGES, [*PARENTS, FLAME])


def starter():
    common.reset_scene()
    return [rigging.add_body()]


def exercise(ends=None, parents=None, names=None):
    common.reset_scene()
    rigging.add_body()
    return rigging.add_rig(ends or ENDS, names, parents)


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
    bad("without the bone for the flame", "A bone named Flame", "Flame reaches up")
    ends = {name: tuple(end.copy() for end in pair) for name, pair in ENDS.items()}
    ends["Head"][1].z = ends[FLAME][0].z = ends[FLAME][1].z - 0.25
    ends[FLAME][1].z -= 0.3
    exercise(ends)
    bad("a bone for the flame that ends in the face", "Flame reaches up")
    exercise(parents={**rigging.PARENTS, FLAME: "Neck"})
    bad("the flame hangs on the neck", "A bone named Flame")
    exercise(names=[name for name in ENDS if not name.endswith(".R")])
    bad("only one side", "All 19 bones", "The bones hang", "Both sides")
    exercise(parents={**rigging.PARENTS, "Upper Leg.L": None})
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
    bad("no rig", "An armature named Rig", "All 19 bones", "The bones hang", "Both sides", "Every bone is inside", "Knees and elbows", "A bone named Flame", "Flame reaches up", silent="No object named")
    return proofs


def by_hand(lesson):
    """The steps of the lesson with Blender's own operators, each beside its picture. Then the checks and the third hint."""
    walk = bones.Walk(lesson, STAGES, {"fighter": "Fighter"}, new={"Bone": "Hips"})
    facts.click(rigging.add_body())
    walk.step()
    walk.step()
    bpy.ops.object.armature_add()
    rig = bpy.context.object
    walk.step("1 m high")
    rig.name = "Rig"
    walk.step("type Rig")
    rig.show_in_front = rig.data.show_names = True
    walk.step("In Front", "Names")
    bones.tab("EDIT")
    walk.step()
    bones.click_root(rig, "Bone")
    bones.grab("Z", 0.95)
    walk.step("type 0.95")
    bones.click_tip(rig, "Bone")
    bones.grab("Z", 0.08)
    walk.step("type 0.08")
    bones.rename(rig, "Hips")
    walk.step("type Hips")
    # Each time the new tip is the only thing that is selected, so nobody has to click before the next E.
    bones.extrude(rig, (0, 0, 0.16), "Spine")
    walk.step("E, Z, 0.16 and Enter", "Spine")
    bones.extrude(rig, (0, 0, 0.2), "Chest")
    walk.step("E, Z, 0.2 and Enter", "Chest")
    bones.extrude(rig, (0, 0, 0.1), "Neck")
    bones.extrude(rig, (0, 0, 0.21), "Head")
    walk.step("E, Z, 0.1 and Enter", "Neck", "E, Z, 0.21 and Enter", "Head")
    bones.click_tip(rig, "Chest")
    bones.extrude(rig, (0.2, 0, -0.01), "Shoulder.L")
    walk.step("Shoulder.L", near=0.05)
    bones.type_ends(rig, tail=bones.TIPS["Shoulder.L"])
    walk.step("beside X, type 0.22", "type 0 at Y and 1.42 at Z")
    for name, by in (("Upper Arm.L", (0.2, 0, -0.2)), ("Lower Arm.L", (0.2, 0, -0.1)), ("Hand.L", (0.1, 0, -0.1))):
        bones.extrude(rig, by, name)
        bones.type_ends(rig, tail=bones.TIPS[name])
        walk.step(name, bones.said(bones.TIPS[name]))
    bones.click_root(rig, "Hips")
    bones.extrude(rig, (0, 0, -0.38), "Upper Leg.L")
    if rig.data.edit_bones["Upper Leg.L"].parent:
        common.fail("a bone from the root of the hips has a parent already")
    walk.step("E, Z, -0.38 and Enter", "Upper Leg.L")
    bones.click_bone(rig, "Upper Leg.L")
    bones.grab("X", 0.09)
    bones.grab("Z", -0.05)
    walk.step("G, X, 0.09 and Enter", "G, Z, -0.05 and Enter")
    bones.click_tip(rig, "Upper Leg.L")
    bones.extrude(rig, (0, 0, -0.4), "Lower Leg.L")
    walk.step("E, Z, -0.4 and Enter", "Lower Leg.L")
    bones.extrude(rig, (0, -0.15, -0.1), "Foot.L")
    bones.type_ends(rig, tail=bones.TIPS["Foot.L"])
    walk.step("Foot.L", bones.said(bones.TIPS["Foot.L"]))
    bones.click_tip(rig, "Upper Leg.L")
    bones.grab("Y", bones.KNEE)
    walk.step(f"type {bones.KNEE}")
    bones.click_tip(rig, "Upper Arm.L")
    bones.grab("Y", bones.ELBOW)
    walk.step(f"type {bones.ELBOW}")
    bones.click_bone(rig, "Upper Leg.L", "Hips")
    bpy.ops.armature.parent_set(type="OFFSET")
    walk.step("Keep Offset")
    bpy.ops.armature.select_all(action="SELECT")
    bpy.ops.armature.symmetrize()
    walk.step("Symmetrize", "19 bones")
    bones.tab("OBJECT")
    walk.step()
    bones.tab("POSE")
    walk.step()
    bones.click_bone(rig, "Upper Arm.L")
    bones.turn("Y", -50)
    walk.step("Upper Arm.L")
    bpy.ops.pose.rot_clear()
    walk.step()
    found = {bone.name: bone.parent.name if bone.parent else None for bone in rig.data.bones}
    if found != PARENTS:
        common.fail(f"the steps make {found}")
    bones.tab("EDIT")
    bones.click_tip(rig, "Head")
    bones.extrude(rig, (0, 0.05, 0.1), FLAME)
    bones.type_ends(rig, tail=bones.TIPS[FLAME])
    studio.said(lesson["hints"][2], bones.said(bones.TIPS[FLAME]))
    bones.tab("OBJECT")
    return [walk.end(), facts.passes(lesson, "the skeleton of the steps with the bone of the third hint")]


def prove_facts(lesson):
    keys = facts.Keys()
    parent = bpy.ops.armature.parent_set.get_rna_type().properties["type"].enum_items
    return [
        *by_hand(lesson),
        # Then a click on Armature adds the bone at once. The row Single Bone is there only when an add-on, as Rigify, has more.
        facts.expect("Add > Armature is a menu while Rigify is off", bpy.types.VIEW3D_MT_armature_add.is_extended(), False),
        facts.expect("Shift + C", keys.on("3D View", "C", shift=True), ["view3d.view_all"]),
        facts.expect("F2", keys.on("Window", "F2"), ["TOPBAR_PT_name"]),
        facts.expect("Ctrl + P in Edit Mode", keys.on("Armature", "P", ctrl=True), ["armature.parent_set"]),
        facts.expect("E in Edit Mode", keys.on("Armature", "E"), ["armature.extrude_move"]),
        facts.expect("Ctrl + Tab", keys.on("Object Non-modal", "TAB", ctrl=True), ["view3d.object_mode_pie_or_toggle"]),
        facts.expect("Alt + R in Pose Mode", keys.on("Pose", "R", alt=True), ["pose.rot_clear"]),
        facts.expect("the menu of Ctrl + P", [item.name for item in parent], ["Connected", "Keep Offset"]),
        facts.expect("the row in the Armature menu", bpy.ops.armature.symmetrize.get_rna_type().name, "Symmetrize"),
    ]


if __name__ == "__main__":
    studio.write_lesson_files(LESSON_ID, starter, export, lambda lesson: [*prove_checks(lesson), *prove_facts(lesson)], {}, limits=(600_000, 0), near=0.02)
