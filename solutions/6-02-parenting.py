"""Binds the fire fighter of lesson 6-02 to its bones, gives it a sword and a shield, proves the checks and exports the lesson.

Run it with `node scripts/run-blender.mjs solutions/6-02-parenting.py`, then `npm run sync`.
"""

import math
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))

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
STAGES = {
    # Binding moves nothing, so this is also the body without weights.
    "rest": scene,
    "wave": lambda: turned(WAVE),
    "knee": lambda: turned(KNEE),
    "armed": lambda: scene(armed=True),
    "strike": lambda: turned((("Upper Arm.R", "Y", 60), ("Lower Arm.R", "Y", 25)), armed=True, hung=True),
    "own": lambda: turned(STANCE, armed=True, hung=True, shield=True),
}


def export(path):
    rigging.export_rig(path, STAGES, list(rigging.PARENTS), props={"sword": "Sword", "shield": "Shield"})


def starter():
    common.reset_scene()
    scene(bound=False)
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
    studio.write_lesson_files(LESSON_ID, starter, export, lambda lesson: [*prove_checks(lesson), *prove_facts(lesson)], {}, limits=(900_000, 0), near=0.02)
