"""Makes the rig of lesson 6-06 with Rigify, proves the checks and exports the lesson.

Run it with `node scripts/run-blender.mjs solutions/6-06-rigify.py`, then `npm run sync`.
"""

import math
import sys
from pathlib import Path

import addon_utils
import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))

import common  # noqa: E402
import facts  # noqa: E402
import rigging  # noqa: E402
import studio  # noqa: E402

LESSON_ID = "6-06-rigify"
META, RIG = "metarig", "rig"
EXTRA = ("breast.L", "breast.R", "pelvis.L", "pelvis.R")
# Where the bones of the meta-rig belong in the fighter: root and tip of each, and the left side only.
FIT = {
    "spine": ((0, 0, 0.95), (0, 0, 1.08)), "spine.001": (None, (0, 0, 1.24)), "spine.002": (None, (0, 0, 1.34)), "spine.003": (None, (0, 0, 1.44)),
    "spine.004": ((0, 0, 1.44), (0, 0, 1.49)), "spine.005": (None, (0, 0, 1.54)), "spine.006": (None, (0, 0, 1.75)),
    "shoulder.L": ((0.03, 0, 1.44), (0.2, 0, 1.43)), "upper_arm.L": ((0.22, 0, 1.42), (0.44, 0.02, 1.24)), "forearm.L": (None, (0.61, 0, 1.1)), "hand.L": (None, (0.75, 0, 0.98)),
    "thigh.L": ((0.09, 0, 0.9), (0.09, -0.02, 0.52)), "shin.L": (None, (0.09, 0, 0.12)), "foot.L": (None, (0.1, -0.12, 0.03)), "toe.L": (None, (0.11, -0.21, 0.03)),
    "heel.02.L": ((0.04, 0.07, 0), (0.14, 0.07, 0)),
}
LEFT = [name[:-2] for name in ("shoulder.L", "upper_arm.L", "forearm.L", "hand.L", "thigh.L", "shin.L", "foot.L", "toe.L", "heel.02.L")]
BONES = [f"spine{number}" for number in ("", *(f".00{digit}" for digit in range(1, 7)))] + [f"{name}.{side}" for side in "LR" for name in LEFT] + list(EXTRA)
LOOSE = ["spine", "spine.004", *(f"{name}.{side}" for side in "LR" for name in ("shoulder", "upper_arm", "thigh", "heel.02")), *EXTRA]
CONTROLS = ["root", "torso", "hips", "chest", "neck", "head", *(f"{name}.{side}" for side in "LR" for name in ("hand_ik", "foot_ik", "foot_heel_ik", "upper_arm_ik", "thigh_ik"))]
GRIP = Matrix.Translation((-0.68, 0, 1.04))


def scene(meta=True, fit=True, generate=True, bound=True, sword=False, moves=(), turns=()):
    addon_utils.enable("rigify", default_set=True)
    body = rigging.add_body()
    blade = rigging.add_sword()
    blade.matrix_world = Matrix.Translation((-0.7, 0, 0.022)) @ Matrix.Rotation(math.radians(90), 4, "X")
    if not meta:
        return None
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.scene.cursor.location = (0, 0, 0)
    bpy.ops.object.armature_basic_human_metarig_add()
    rig = bpy.context.object
    rig.show_in_front = True
    if fit:
        with rigging.editing(rig) as bones:
            for name in EXTRA:
                bones.remove(bones[name])
            for name, ends in FIT.items():
                for flip, letter in ((1, ".L"), (-1, ".R")):
                    if letter == ".R" and not name.endswith(".L"):
                        continue
                    bone = bones[name.replace(".L", letter)]
                    for end, place in zip(("head", "tail"), ends):
                        if place:
                            setattr(bone, end, (flip * place[0], *place[1:]))
    if generate:
        facts.click(rig)
        if bpy.ops.pose.rigify_generate() != {"FINISHED"}:
            common.fail("Rigify made no rig")
        rig.hide_set(True)
        rig = bpy.data.objects[RIG]
        if bound:
            rigging.bind(body, rig)
        if sword:
            blade.matrix_world = GRIP
            bpy.context.view_layer.update()
            rigging.hang(blade, rig, "hand_ik.R")
    for bone, by in moves:
        rigging.move(rig, bone, by)
    for turn in turns:
        rigging.turn(rig, *turn)
    bpy.context.view_layer.update()
    return rig


STEP = [("foot_ik.L", (0.02, -0.3, 0.16))]
CROUCH = [*STEP, ("torso", (0, -0.05, -0.14))]
WAVE = [*CROUCH, ("hand_ik.L", (-0.05, -0.25, 0.6))]
POSE = {"moves": [("torso", (0, 0.02, -0.16)), ("foot_ik.L", (0.06, -0.3, 0)), ("foot_ik.R", (-0.06, 0.22, 0)), ("hand_ik.R", (0.05, -0.12, 0.62)), ("hand_ik.L", (-0.22, -0.4, 0.16))], "turns": [("chest", "Z", 14), ("head", "Z", -10), ("hand_ik.R", "X", -25)]}
STAGES = {
    "body": lambda: scene(meta=False),
    "meta": lambda: scene(fit=False, generate=False),
    "fit": lambda: scene(generate=False),
    "rig": scene,
    "step": lambda: scene(moves=STEP),
    "crouch": lambda: scene(moves=CROUCH),
    "wave": lambda: scene(moves=WAVE),
    "own": lambda: scene(sword=True, **POSE),
}


def export(path):
    def made(make):
        def build():
            make()
            meta = bpy.data.objects.get(META)
            if meta and meta.hide_get():
                bpy.data.objects.remove(meta)
        return build

    rigging.export_rig(path, {name: made(make) for name, make in STAGES.items()}, BONES, loose=LOOSE, rig=META, props={"sword": "Sword"}, controls=(RIG, CONTROLS))


def starter():
    common.reset_scene()
    scene(meta=False)
    return [bpy.data.objects[name] for name in ("Fighter", "Sword")]


def exercise(change=None, **options):
    common.reset_scene()
    rig = scene(**{"sword": True, **POSE, **options})
    if change:
        change(rig)
    bpy.context.view_layer.update()
    return rig


def without(name):
    return {"moves": [move for move in POSE["moves"] if move[0] != name]}


def prove_checks(lesson):
    proofs = studio.Proofs(lesson)
    good, bad = proofs.good, proofs.bad
    rig = exercise()
    good("the fighter lifts the sword")
    facts.click(rig)
    bpy.ops.object.mode_set(mode="POSE")
    good("in Pose Mode")
    bpy.ops.object.mode_set(mode="OBJECT")
    exercise(fit=False, moves=(), turns=(), sword=False)
    bad("made from bones that nobody moved", "The joints", "The sword", "The body is", "One foot", "The other foot", "The right hand")
    exercise(bound=False)
    bad("the body was not bound", "The body follows")
    exercise(sword=False)
    bad("the sword lies on the ground", "The sword")
    exercise(**without("torso"))
    bad("no crouch", "The body is")
    exercise(**without("foot_ik.R"))
    bad("one foot stays", "The other foot")
    exercise(**without("hand_ik.R"))
    bad("the hand is down", "The right hand")
    return proofs


def prove_facts(_lesson):
    common.reset_scene()
    addon_utils.enable("rigify", default_set=True)
    basic = facts.menu_rows("ARMATURE_MT_Basic_class")
    scene()
    rig = bpy.data.objects[RIG]
    deform = [bone for bone in rig.data.bones if bone.use_deform]
    titles = {item.rigify_ui_title or item.name for item in rig.data.collections_all if item.rigify_ui_row > 0}
    apart = [bone.name for bone in deform if bone.parent and not bone.parent.use_deform and bone.parent.name != "root"]
    return [
        facts.expect("Add > Armature > Basic has", [row for row in basic if row == "Basic Human"], ["Basic Human"]),
        f"the finished rig has {len(rig.data.bones)} bones, and {len(deform)} of them move the body",
        facts.expect("rows with these buttons under Rig Layers", {"(FK)", "(Tweak)"} <= titles, True),
        facts.expect("the first letters of the bones that deform", {bone.name[:4] for bone in deform}, {"DEF-"}),
        facts.expect("some of them hang on helpers", len(apart) > 0, True),
        "these hang on helpers: " + ", ".join(sorted(apart)),
    ]


if __name__ == "__main__":
    studio.write_lesson_files(LESSON_ID, starter, export, lambda lesson: [*prove_checks(lesson), *prove_facts(lesson)], {}, limits=(900_000, 0), near=0.02)
