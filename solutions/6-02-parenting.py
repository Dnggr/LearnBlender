"""Binds the fire fighter of lesson 6-02 to its bones, gives it a sword and a shield, proves the checks and exports the lesson.

Run it with `node scripts/run-blender.mjs solutions/6-02-parenting.py`, then `npm run sync`.
"""

import math
import re
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))

import bones  # noqa: E402
import common  # noqa: E402
import facts  # noqa: E402
import rigging  # noqa: E402
import studio  # noqa: E402

LESSON_ID = "6-02-parenting"
SWORD_X, SWORD_UP = -0.7, 1.0
# Where the props lie before the lesson.
LYING = {
    "Sword": Matrix.Translation((SWORD_X, 0, 0.022)) @ Matrix.Rotation(math.radians(90), 4, "X"),
    "Shield": Matrix.Translation((0.75, 0.1, -0.02)),
}
# How the shield sits on the lower arm: its back at the outer side of it.
ON_ARM = Matrix.Translation((0.545, 0.01, 1.195)) @ Matrix.Rotation(math.radians(50), 4, "Y")
# The pose of the exercise: bone, axis of the world, degrees. From the hips outward.
STANCE = (
    ("Spine", "Z", 12), ("Chest", "Z", 10), ("Head", "Z", -22), ("Flame", "X", 14),
    ("Upper Arm.R", "Y", 45), ("Upper Arm.R", "Z", 35), ("Lower Arm.R", "Y", 50), ("Hand.R", "X", -40),
    ("Upper Arm.L", "Y", 10), ("Upper Arm.L", "Z", -55), ("Lower Arm.L", "Z", -60),
    ("Upper Leg.L", "X", -28), ("Lower Leg.L", "X", 32), ("Upper Leg.R", "X", 16), ("Lower Leg.R", "X", 14),
)


def scene(bound=True, armed=False, hung=False, shield=False):
    body = rigging.add_body()
    rig = rigging.add_rig()
    sword, board = rigging.add_sword(), rigging.add_shield()
    sword.matrix_world, board.matrix_world = LYING["Sword"], LYING["Shield"]
    if bound:
        rigging.bind(body, rig)
    if armed:
        sword.location.z += SWORD_UP
    if shield:
        board.matrix_world = ON_ARM
    bpy.context.view_layer.update()
    if hung:
        rigging.hang(sword, rig, "Hand.R")
    if shield:
        rigging.hang(board, rig, "Lower Arm.L")
    return rig


def turned(turns, **options):
    rig = scene(**options)
    for turn in turns:
        rigging.turn(rig, *turn)
    return rig


WAVE = (("Upper Arm.L", "Y", -55), ("Lower Arm.L", "Y", -35))
KNEE = (*WAVE, ("Upper Leg.R", "X", -60), ("Lower Leg.R", "X", 75))
STRIKE = (("Upper Arm.R", "Y", 60), ("Lower Arm.R", "Y", 25))
STAGES = {
    # Binding moves nothing, so this is also the body without weights.
    "rest": scene,
    "raised": lambda: turned(WAVE[:1]),
    "wave": lambda: turned(WAVE),
    "thigh": lambda: turned(KNEE[:3]),
    "knee": lambda: turned(KNEE),
    "armed": lambda: scene(armed=True),
    "swing": lambda: turned(STRIKE[:1], armed=True, hung=True),
    "strike": lambda: turned(STRIKE, armed=True, hung=True),
    "own": lambda: turned(STANCE, armed=True, hung=True, shield=True),
}


def export(path):
    rigging.export_rig(path, STAGES, list(rigging.PARENTS), props={"sword": "Sword", "shield": "Shield"})


def starter():
    common.reset_scene()
    rigging.with_names(scene(bound=False))
    return [bpy.data.objects[name] for name in ("Fighter", "Rig", "Sword", "Shield")]


def exercise(change=None, stance=STANCE, **options):
    common.reset_scene()
    rig = turned(stance, **{"armed": True, "hung": True, "shield": True, **options})
    if change:
        change(rig)
    bpy.context.view_layer.update()
    return rig


def prove_checks(lesson):
    proofs = studio.Proofs(lesson)
    good, bad = proofs.good, proofs.bad
    rig = exercise()
    good("a fighter with sword and shield")
    facts.click(rig)
    bpy.ops.object.mode_set(mode="POSE")
    good("in Pose Mode")
    bpy.ops.object.mode_set(mode="OBJECT")
    exercise(bound=False)
    bad("the body is not bound", "The body follows")
    exercise(hung=False)
    bad("the sword hangs on nothing", "The sword hangs")
    exercise(lambda rig: setattr(bpy.data.objects["Shield"], "parent_bone", "Hand.L"))
    bad("the shield hangs on the hand", "The shield hangs")
    exercise(stance=STANCE[:3])
    bad("only the back is turned", "At least six bones")

    def far(_rig):
        bpy.data.objects["Shield"].matrix_world = Matrix.Translation((2, 0, 0)) @ bpy.data.objects["Shield"].matrix_world

    exercise(far)
    bad("the shield is far away", "The shield hangs")

    def empty(rig):
        body = bpy.data.objects["Fighter"]
        for group in body.vertex_groups:
            if group.name == "Head":
                group.remove(range(len(body.data.vertices)))
            elif group.name in ("Neck", "Flame"):
                group.remove(range(len(body.data.vertices)))

    exercise(empty)
    bad("a head that follows no bone", "The body follows")
    exercise(lambda rig: setattr(rig.data, "pose_position", "REST"))
    bad("the rest position is shown", "At least six bones")
    return proofs


def by_hand(lesson):
    """The steps on the starter file, with Blender's own operators, each beside its picture."""
    walk = bones.Walk(lesson, STAGES, {"fighter": "Fighter", "sword": "Sword", "shield": "Shield"})
    facts.load_starter(lesson)
    body, rig, sword, shield = (bpy.data.objects[name] for name in ("Fighter", "Rig", "Sword", "Shield"))
    walk.step("20 bones", "shows its name")
    bones.click(body)
    bones.click(rig, shift=True)
    walk.step()
    bpy.ops.object.parent_set(type="ARMATURE_AUTO")
    walk.step("With Automatic Weights")
    bones.click(body)
    walk.step("named Armature")
    walk.step("Vertex Groups")
    bones.click(rig)
    bones.tab("POSE")
    walk.step()

    def turn(bone, axis, degrees):
        bones.click_bone(rig, bone)
        bones.turn(axis, degrees)

    turn(*WAVE[0])
    walk.step("Upper Arm.L")
    turn(*WAVE[1])
    walk.step("Lower Arm.L")
    for bone, axis, degrees in KNEE[2:]:
        turn(bone, axis, degrees)
        walk.step(bone, f"then {axis}, type {degrees} ")
    bpy.ops.pose.select_all(action="SELECT")
    bpy.ops.pose.rot_clear()
    walk.step("Press A", "Alt + R")
    bones.tab("OBJECT")
    walk.step()
    bones.click(sword)
    bones.grab("Z", SWORD_UP)
    walk.step(f"type {SWORD_UP:g} ")
    bones.click(rig, shift=True)
    bones.tab("POSE")
    walk.step("Hold Shift")
    bones.click_bone(rig, "Hand.R")
    bpy.ops.object.parent_set(type="BONE")
    walk.step("Hand.R", "choose Bone")
    turn(*STRIKE[0])
    walk.step("Upper Arm.R")
    turn(*STRIKE[1])
    walk.step("Lower Arm.R")
    bones.tab("OBJECT")
    bones.click(rig)
    walk.step()
    return [walk.end(), *by_hints(lesson, rig, shield)]


def by_hints(lesson, rig, shield):
    """The numbers of the second and the third hint, after the steps. The fighter must pass with them."""
    place, stance = lesson["hints"][1:]
    bones.tab("POSE")
    bpy.ops.pose.select_all(action="SELECT")
    bpy.ops.pose.rot_clear()
    bones.tab("OBJECT")
    facts.click(shield)
    bones.turn("Y", 50)
    studio.said(place, "Y, 50.")
    for axis, value in (("X", -0.205), ("Y", -0.09), ("Z", 1.215)):
        bones.grab(axis, value)
        studio.said(place, f"{axis}, {value}.")
    bpy.context.view_layer.update()
    off = max(abs(one - other) for row, line in zip(shield.matrix_world, ON_ARM) for one, other in zip(row, line))
    bones.click(rig, shift=True)
    bones.tab("POSE")
    bones.click_bone(rig, "Lower Arm.L")
    bpy.ops.object.parent_set(type="BONE")
    told = [(bone, axis, float(degrees)) for bone, turns in re.findall(r"([A-Z][A-Za-z .]*?) ((?:[XYZ] -?\d+(?:, then )?)+)", stance.split(": ", 1)[1]) for axis, degrees in re.findall(r"([XYZ]) (-?\d+)", turns)]
    wanted = [turn for turn in STANCE if turn[0] not in ("Flame", "Hand.R")]
    if sorted(told) != sorted(wanted):
        common.fail(f"the third hint turns {told}, the picture {wanted}")
    for bone, axis, degrees in told:
        bones.click_bone(rig, bone)
        bones.turn(axis, degrees)
    bones.tab("OBJECT")
    return [facts.expect("the second hint puts the shield where the picture has it", off < 1e-4, True), facts.passes(lesson, "the steps and then the hints")]


def prove_facts(_lesson):
    keys = facts.Keys()
    common.reset_scene()
    rig = scene()
    body = bpy.data.objects["Fighter"]
    modifier = body.modifiers[0]
    parent = [item.name.strip() for item in bpy.ops.object.parent_set.get_rna_type().properties["type"].enum_items]
    fist = sum((Vector(bpy.data.objects["Rig"].data.bones["Hand.R"].head_local), Vector(bpy.data.objects["Rig"].data.bones["Hand.R"].tail_local)), Vector()) / 2
    lines = [
        facts.expect("what binding adds", (modifier.type, modifier.name, modifier.object.name, body.parent.name), ("ARMATURE", "Armature", "Rig", "Rig")),
        facts.expect("groups of points, one for each bone", sorted(group.name for group in body.vertex_groups), sorted(rigging.PARENTS)),
        facts.expect("Ctrl + P in Object Mode", keys.on("Object Mode", "P", ctrl=True), ["object.parent_set"]),
        facts.expect("Ctrl + P in Pose Mode", keys.on("Pose", "P", ctrl=True), ["object.parent_set"]),
        facts.expect("rows of its menu", [name for name in parent if name in ("With Automatic Weights", "Bone")], ["With Automatic Weights", "Bone"]),
        f"the grip is {(Vector((SWORD_X, 0, 0.022 + SWORD_UP)) - fist).length:.3f} m from the middle of Hand.R",
    ]
    sword = bpy.data.objects["Sword"]
    sword.location.z += SWORD_UP
    bpy.context.view_layer.update()
    before = sword.matrix_world.copy()
    rigging.hang(sword, rig, "Hand.R")
    bpy.context.view_layer.update()
    moved = max(abs(one - other) for row, line in zip(before, sword.matrix_world) for one, other in zip(row, line))
    lines.append(facts.expect("the sword stays where it is when it is hung on the bone", moved < 1e-4, True))
    return lines


if __name__ == "__main__":
    studio.write_lesson_files(LESSON_ID, starter, export, lambda lesson: [*prove_checks(lesson), *by_hand(lesson), *prove_facts(lesson)], {}, limits=(900_000, 0), near=0.02)
