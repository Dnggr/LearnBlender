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

import bones as hand  # noqa: E402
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


def scene(meta=True, fit=True, generate=True, hidden=True, bound=True, sword=False, moves=(), turns=()):
    addon_utils.enable("rigify", default_set=True)
    body = rigging.add_body()
    blade = rigging.add_sword()
    blade.matrix_world = Matrix.Translation((-0.7, 0, 0.022)) @ Matrix.Rotation(math.radians(90), 4, "X")
    """`fit` is how many bones of FIT are in their place: all, a number of them, or False, and then the extra bones are still there."""
    if not meta:
        return None
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.scene.cursor.location = (0, 0, 0)
    bpy.ops.object.armature_basic_human_metarig_add()
    rig = bpy.context.object
    rig.show_in_front = True
    if fit is not False:
        with rigging.editing(rig) as bones:
            for name in EXTRA:
                bones.remove(bones[name])
            for name, ends in list(FIT.items())[: None if fit is True else fit]:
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
        rig.hide_set(hidden)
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


LIFT = [("foot_ik.L", (0, 0, 0.16))]
STEP = [("foot_ik.L", (0, -0.3, 0.16))]
CROUCH = [*STEP, ("torso", (0, 0, -0.14))]
WAVE = [*CROUCH, ("hand_ik.L", (0, 0, 0.45))]
# The shapes of the meta-rig on its way into the body, and the last bone that is right in each.
FITTED = {"clean": None, "low": "spine", "back": "spine.003", "neck": "spine.004", "head": "spine.006", "shoulder": "shoulder.L", "upper": "upper_arm.L", "arm": "hand.L", "thigh": "thigh.L", "shin": "shin.L", "toe": "toe.L"}
POSE = {"moves": [("torso", (0, 0.02, -0.16)), ("foot_ik.L", (0.06, -0.3, 0)), ("foot_ik.R", (-0.06, 0.22, 0)), ("hand_ik.R", (0.05, -0.12, 0.62)), ("hand_ik.L", (-0.22, -0.4, 0.16))], "turns": [("chest", "Z", 14), ("head", "Z", -10), ("hand_ik.R", "X", -25)]}
STAGES = {
    "body": lambda: scene(meta=False),
    "meta": lambda: scene(fit=False, generate=False),
    **{shape: (lambda last=last: scene(fit=[None, *FIT].index(last), generate=False)) for shape, last in FITTED.items()},
    "fit": lambda: scene(generate=False),
    "both": lambda: scene(hidden=False, bound=False),
    "rig": scene,
    "lift": lambda: scene(moves=LIFT),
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


def by_hand(lesson):
    """The steps on the starter file."""
    walk = hand.Walk(lesson, STAGES, {"fighter": "Fighter", "sword": "Sword"}, rig=RIG, loose=LOOSE, controls=CONTROLS, places={"the frame around the left foot": "foot_ik.L", "the box around the belly": "torso"})
    facts.load_starter(lesson)
    addon_utils.enable("rigify", default_set=True)
    body = bpy.data.objects["Fighter"]
    walk.step()
    walk.step()
    bpy.ops.object.armature_basic_human_metarig_add()
    meta = bpy.context.object
    walk.step("Armature > Rigify Meta-Rigs > Basic > Basic Human")
    meta.show_in_front = meta.data.show_names = True
    walk.step("In Front", "Names")
    hand.tab("EDIT")
    walk.step()
    # A box around each breast bone: from the front they point at you, and a click takes only the tip.
    boxed, clicked = EXTRA[:2], EXTRA[2:]
    rigging._select_ends(meta.data.edit_bones, {bone.name: [bone.name in boxed] * 2 for bone in meta.data.edit_bones})
    for name in clicked:
        rigging.click_bone(meta, name, shift=True)
    walk.step(*EXTRA)
    bpy.ops.armature.delete()
    walk.step()
    meta.data.use_mirror_x = True
    walk.step()

    def place(*names):
        """A click on each bone, and its numbers in the Item tab. What was typed must be in the text."""
        words = []
        for name in names:
            hand.click_bone(meta, name)
            root, tip = FIT[name]
            hand.type_ends(meta, head=root, tail=tip)
            words += [name, *(hand.said(end) for end in (root, tip) if end)]
        walk.step(*words)

    for names in (["spine"], ["spine.001", "spine.002", "spine.003"], ["spine.004"], ["spine.005", "spine.006"], ["shoulder.L"], ["upper_arm.L"], ["forearm.L", "hand.L"], ["thigh.L"], ["shin.L"], ["foot.L", "toe.L"], ["heel.02.L"]):
        place(*names)
    hand.tab("OBJECT")
    walk.step("Rigify")
    if bpy.ops.pose.rigify_generate() != {"FINISHED"}:
        common.fail("Rigify made no rig")
    rig = bpy.data.objects[RIG]
    walk.step("Press Generate Rig", "with the name rig")
    facts.click(meta)
    meta.hide_set(True)
    walk.step("metarig")
    hand.click(rig)
    rig.show_in_front = True
    walk.step("In Front")
    hand.tab("POSE")
    for layer in rig.data.collections_all:
        if layer.rigify_ui_title in ("(FK)", "(Tweak)"):
            layer.is_visible = False
    seen = {bone.name for bone in rig.pose.bones if any(layer.is_visible for layer in bone.bone.collections)}
    if set(CONTROLS) - seen:
        common.fail(f"with (FK) and (Tweak) off, these controls are hidden: {set(CONTROLS) - seen}")
    walk.step("(FK)", "(Tweak)")
    hand.tab("OBJECT")
    hand.click(body)
    hand.click(rig, shift=True)
    walk.step()
    bpy.ops.object.parent_set(type="ARMATURE_AUTO")
    walk.step("With Automatic Weights")
    hand.click(rig)
    hand.tab("POSE")
    hand.click_bone(rig, "foot_ik.L")
    walk.step("foot_ik.L")
    hand.grab("Z", 0.16)
    walk.step("then Z, type 0.16")
    hand.grab("Y", -0.3)
    walk.step("then Y, type -0.3")
    hand.click_bone(rig, "torso")
    hand.grab("Z", -0.14)
    walk.step("torso", "then Z, type -0.14")
    hand.click_bone(rig, "hand_ik.L")
    hand.grab("Z", 0.45)
    walk.step("hand_ik.L", "then Z, type 0.45")
    return [walk.end(), f"controls that (FK) and (Tweak) leave: {len(seen)}, and the page draws {len(CONTROLS)} of them: not " + ", ".join(sorted(seen - set(CONTROLS)))]


def prove_facts(_lesson):
    common.reset_scene()
    addon_utils.enable("rigify", default_set=True)
    basic, armature = facts.menu_rows("ARMATURE_MT_Basic_class"), facts.menu_rows("VIEW3D_MT_armature_add")
    scene()
    rig = bpy.data.objects[RIG]
    deform = [bone for bone in rig.data.bones if bone.use_deform]
    titles = {item.rigify_ui_title or item.name for item in rig.data.collections_all if item.rigify_ui_row > 0}
    apart = [bone.name for bone in deform if bone.parent and not bone.parent.use_deform and bone.parent.name != "root"]
    return [
        facts.expect("Add > Armature has", armature, ["Single Bone", "Rigify Meta-Rigs"]),
        facts.expect("Add > Armature > Rigify Meta-Rigs > Basic has", [row for row in basic if row == "Basic Human"], ["Basic Human"]),
        f"the finished rig has {len(rig.data.bones)} bones, and {len(deform)} of them move the body",
        facts.expect("rows with these buttons under Rig Layers", {"(FK)", "(Tweak)"} <= titles, True),
        facts.expect("the first letters of the bones that deform", {bone.name[:4] for bone in deform}, {"DEF-"}),
        facts.expect("some of them hang on helpers", len(apart) > 0, True),
        "these hang on helpers: " + ", ".join(sorted(apart)),
    ]


if __name__ == "__main__":
    studio.write_lesson_files(LESSON_ID, starter, export, lambda lesson: [*prove_checks(lesson), *by_hand(lesson), *prove_facts(lesson)], {}, limits=(1_100_000, 0), near=0.02)
