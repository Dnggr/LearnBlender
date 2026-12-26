"""Exports the fighter of the last lesson, proves the checks on the real files, measures how fast the walk is,
and proves the pictures of the Animator window against the texts and the script.

The bodies, the clips and the shapes are those of lesson 8-03.
Run it with `node scripts/run-blender.mjs solutions/8-04-fighter-in-unity.py`, then `npm run sync`.
"""

import importlib.util
import math
import re
import sys
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))

import acting  # noqa: E402
import animator  # noqa: E402
import common  # noqa: E402
import facts  # noqa: E402
import fighter  # noqa: E402
import rigging  # noqa: E402
import shipping  # noqa: E402
import studio  # noqa: E402

LESSON_ID = "8-04-fighter-in-unity"
FILE = "fighter.fbx"
# Where the steps put the camera of Unity: meters up and behind the fighter, and how far it looks down.
CAMERA_HIGH, CAMERA_AWAY, CAMERA_DOWN = 2, 4, 15
SCRIPT = Path(__file__).resolve().parents[1] / "lessons/assets" / LESSON_ID / "FighterMove.cs"
_spec = importlib.util.spec_from_file_location("clips_lesson", Path(__file__).with_name("8-03-animation-clips.py"))
clips_lesson = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(clips_lesson)
export, starter = clips_lesson.export, clips_lesson.starter


def prove_checks(lesson):
    proofs = studio.Proofs(lesson)
    good, bad = proofs.good, proofs.bad
    right = shipping.RIGGED
    with shipping.folder() as ship:
        clips_lesson.own()
        ship(FILE, **right)
        good("the fighter of the picture")
        ship(None)
        bad("no export", "fighter.fbx is", "Its size and", "Only the bones", "It holds", silent="No file")
        ship(FILE, **{**right, "bake_space_transform": True, "add_leaf_bones": True})
        bad("Add Leaf Bones is on", "Only the bones")
        ship(FILE, **{**right, "bake_anim": False})
        bad("no clips in the file", "It holds")
        ship(FILE)
        bad("the settings that Blender starts with", "Its size and", "Only the bones")
    return proofs


def ground_speed(plan) -> float:
    """How fast the floor goes by under the foot that stands, in meters in one second. That is how fast Unity must move the body."""
    common.reset_scene()
    rig = rigging.complete(plan=plan)
    acting.walk(rig)
    scene, seen = bpy.context.scene, []
    for frame in range(1, 26):
        scene.frame_set(frame)
        bpy.context.view_layer.update()
        seen.append([rig.matrix_world @ rig.pose.bones[name].tail for name in ("Foot.L", "Foot.R")])
    way = 0.0
    for before, now in zip(seen, seen[1:]):
        foot = min((0, 1), key=lambda side: before[side].z + now[side].z)
        way += now[foot].y - before[foot].y
    return way * scene.render.fps / (len(seen) - 1)


def camera_view(lesson) -> str:
    """The camera of the steps must have the whole fighter on its picture. In Unity it sees 60 degrees from top to bottom at first."""
    text = " ".join(step["text"] for step in lesson["steps"])
    studio.said(text, f"Position to 0, {CAMERA_HIGH}, {-CAMERA_AWAY}.\n- Set its Rotation to {CAMERA_DOWN}, 0, 0")
    common.reset_scene()
    rigging.complete()
    tall = bpy.data.objects["Fighter"].dimensions.z
    angles = [math.degrees(math.atan2(place - CAMERA_HIGH, CAMERA_AWAY)) + CAMERA_DOWN for place in (0, tall)]
    facts.expect("the fighter fits on the picture of the camera in Unity", all(-30 < angle < 30 for angle in angles), True)
    return f"the fighter of {tall:.2f} m is from {angles[0]:.0f} to {angles[1]:.0f} degrees in a picture from -30 to 30"


def prove_facts(lesson):
    text = SCRIPT.read_text()
    speed = float(re.search(r"float speed = ([\d.]+)f", text)[1])
    controller, pictures = animator.assert_animator(lesson)
    rows = next(step for step in lesson["steps"] if step["id"] == "s17")["panel"]["rows"]
    walks = [round(ground_speed(plan), 2) for plan in (fighter.FIGHTER, fighter.BRUTE)]
    return [
        camera_view(lesson),
        facts.expect("the speed in the script fits the walk of both fighters", [abs(speed - walk) < 0.1 for walk in walks], [True, True]),
        f"the feet go {walks} m in one second, and the script {speed} m",
        pictures,
        animator.assert_transforms(lesson),
        animator.assert_plays(controller, text),
        facts.expect("the script in the Inspector", {"title": rows[1]["header"], **{row["label"]: row["number"] for row in rows if "number" in row}}, animator.script_rows(text)),
    ]


if __name__ == "__main__":
    studio.write_lesson_files(LESSON_ID, starter, export, lambda lesson: [*prove_checks(lesson), *prove_facts(lesson)], {}, limits=(1_100_000, 0), near=0.02)
