"""Exports the fighter of lesson 8-03 with its four clips, proves the checks on the real files and writes the shapes.

Run it with `node scripts/run-blender.mjs solutions/8-03-animation-clips.py`, then `npm run sync`.
"""

import sys
from pathlib import Path

import bpy
from mathutils import Quaternion

sys.path.insert(0, str(Path(__file__).resolve().parent))

import acting  # noqa: E402
import common  # noqa: E402
import facts  # noqa: E402
import fighter  # noqa: E402
import panels  # noqa: E402
import rigging  # noqa: E402
import shipping  # noqa: E402
import studio  # noqa: E402

LESSON_ID = "8-03-animation-clips"
FILE = "fighter.fbx"
CLIP_NAMES = ["Idle", "Walk", "Attack", "Hit"]
HIT = acting.stagger()
OWN_HIT = acting.stagger(rigging.LUNGE)


def posed(spec: dict, plan=fighter.FIGHTER):
    acting.pose(rigging.complete(plan=plan), **spec)


def on(plan, move, *arguments):
    """The body of a plan, with one clip that plays."""
    return lambda: move(rigging.complete(plan=plan), *arguments)


STAGES = {"guard": lambda: posed(acting.GUARD), "own": lambda: posed(rigging.LUNGE, fighter.BRUTE)}
CLIPS = {
    "walk": ("stride", on(fighter.FIGHTER, acting.walk), 1, 25, None),
    "fight": ("guard", on(fighter.FIGHTER, acting.attack, acting.after(acting.BLOW, HIT)), 1, 48, None),
    "answer": ("own", on(fighter.BRUTE, acting.attack, acting.after(acting.HEAVY_BLOW, OWN_HIT)), 1, 56, None),
}


def stride():
    acting.walk(rigging.complete())
    bpy.context.scene.frame_set(1)


STAGES["stride"] = stride


def export(path):
    acting.export(path, STAGES, CLIPS, apart=["own"], true_to=0.06)


def clips(rig, stance=rigging.STANCE, blow=acting.BLOW, hit=HIT):
    """The four clips of the level 7 project. The idle plays."""
    acting.walk(rig)
    acting.attack(rig, blow)
    acting.attack(rig, hit, name="Hit")
    acting.idle(rig, stance=stance)
    bpy.context.scene.frame_set(1)
    return rig


def starter():
    common.reset_scene()
    clips(rigging.complete())
    return acting.kit()


def own():
    common.reset_scene()
    return clips(rigging.complete(plan=fighter.BRUTE), rigging.LUNGE, acting.HEAVY_BLOW, OWN_HIT)


def prove_checks(lesson):
    proofs = studio.Proofs(lesson)
    good, bad = proofs.good, proofs.bad
    right = shipping.RIGGED
    with shipping.folder() as ship:
        own()
        ship(FILE, **right)
        good("the fighter of the picture")
        ship(FILE, ["Fighter", "Rig", "Sword", "Shield"], **right)
        good("with Selected Objects")
        ship(FILE, **{**right, "add_leaf_bones": True})
        bad("Add Leaf Bones is on", "Only the bones")
        ship(FILE, **{**right, "use_armature_deform_only": False})
        bad("the handles came along", "Only the bones")
        ship(FILE, **{**right, "apply_scale_options": "FBX_SCALE_NONE"})
        bad("All Local", "In the file its scale")
        ship(FILE, **{**right, "bake_anim_use_all_actions": False, "bake_anim_use_nla_strips": False})
        bad("All Actions is off", "The file holds the four clips")
        ship(FILE, **{**right, "bake_anim": False})
        bad("Animation is off", "The file holds the four clips")
        ship(FILE, ["Rig"], **right)
        bad("only the rig", "The body and the rig")
        ship("fighter_animated.fbx", **right)
        bad("another name", "fighter.fbx is", "The body and the rig", "In the file its scale", "Only the bones", "The file holds the four clips", silent="No file")
        rig = own()
        acting.new_action(rig, "RigAction")
        acting.press_i(rig, 1, ["Hips"])
        rig.animation_data.action = bpy.data.actions["Idle"]
        ship(FILE, **right)
        bad("a clip that nobody needs", "The file holds the four clips", "Your .blend has")
        own()
        ship(FILE, **right)
        rig = bpy.data.objects["Rig"]
        rig.animation_data.action = bpy.data.actions["Hit"]
        acting.press_i(rig, 24, ["Hips"])
        bad("the hit became longer after the export", "The file holds the four clips")
        own()
        ship(FILE, **right)
        rig = bpy.data.objects["Rig"]
        rig.animation_data.action = bpy.data.actions["Attack"]
        bpy.context.scene.frame_set(12)
        rig.pose.bones["Chest"].rotation_quaternion = rig.pose.bones["Chest"].rotation_quaternion @ Quaternion((1, 0, 0), 0.2)
        acting.press_i(rig, 12, ["Chest"])
        bpy.context.scene.frame_set(1)
        bad("the chest leans further after the export", "The file holds the four clips")
    return proofs


def prove_facts(lesson):
    settings = bpy.ops.export_scene.fbx.get_rna_type().properties
    names = ("object_types", "use_armature_deform_only", "add_leaf_bones", "bake_anim_use_all_actions", "bake_space_transform")
    lines = [
        facts.expect("the panel Animation in the Object tab is closed at first", (bpy.types.OBJECT_PT_animation.bl_label, "DEFAULT_CLOSED" in bpy.types.OBJECT_PT_animation.bl_options), ("Animation", True)),
        facts.expect("the settings", [settings[name].name for name in names], ["Object Types", "Only Deform Bones", "Add Leaf Bones", "All Actions", "Apply Transform"]),
        facts.expect("their first values", [settings[name].default for name in names[1:]], [False, True, True, False]),
    ]
    starter()
    first = lesson["steps"][0]
    used = acting.follow(bpy.data.objects["Rig"], first["text"])
    lines.append(facts.expect("what step s1 uses of the panel Animation", used, panels.rings_of(first["panel"])))
    lines.append(f"step s1 shows the panel with the action, and its {panels.assert_panel(first, 'step s1')} rows are Blender's")
    from blearn import fbx_rules

    with shipping.folder() as ship:
        starter()
        ship(FILE, **shipping.RIGGED)
        path = str(Path(bpy.data.filepath).parent / FILE)
        found = fbx_rules._File(path)
        lines.append(facts.expect("the clips in the file, in seconds", {name: round(seconds, 2) for name, seconds in sorted(found.clips.items())}, {"Rig|Attack": 1.33, "Rig|Hit": 0.62, "Rig|Idle": 2.0, "Rig|Walk": 1.0}))
        for step in lesson["steps"]:
            listed = [row["item"] for row in step.get("panel", {}).get("rows", []) if "item" in row and step["panel"]["tab"] == "Inspector"]
            if listed:
                lines.append(facts.expect(f"the clips in the Inspector of step {step['id']}", listed, sorted(found.clips)))
        small = len(found.bones)
        ship(FILE, apply_scale_options="FBX_SCALE_ALL")
        lines.append(facts.expect("bones with the right settings, and with the first ones", (small, len(fbx_rules._File(path).bones)), (20, 35)))
    return lines


if __name__ == "__main__":
    studio.write_lesson_files(LESSON_ID, starter, export, lambda lesson: [*prove_checks(lesson), *prove_facts(lesson), shipping.prove_window(lesson, shipping.RIGGED)], {}, limits=(1_100_000, 0), near=0.02)
