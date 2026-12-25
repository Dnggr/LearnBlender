"""Lets the crystal of lesson 7-01 float as the steps do, proves the checks and exports the shapes and the clips.

Run it with `node scripts/run-blender.mjs solutions/7-01-keyframes.py`, then `npm run sync`.
"""

import math
import sys
from pathlib import Path

import bmesh
import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))

import animating  # noqa: E402
import common  # noqa: E402
import facts  # noqa: E402
import studio  # noqa: E402

LESSON_ID = "7-01-keyframes"
LOW, LIFT, MORE = 1.2, 0.5, 0.3
FIRST, TOP, LAST, END = 1, 25, 49, 48
# The exercise: a platform that goes to the other side in two seconds, and back.
SIDE, LEVEL, OVER, BACK = 1.5, 0.8, 49, 97
COLORS = {
    "crystal": {"color": "#FF7A2E", "roughness": 0.35},
    "pedestal": {"color": "#7E8694"},
    "platform": {"color": "#B8743A"},
    "ledge": {"color": "#6B7078"},
}
PARTS = {"crystal": "Crystal", "pedestal": "Pedestal", "platform": "Platform", "ledge": "Ledges"}


def _made(name: str, bm, color: str):
    mesh = bpy.data.meshes.new(name)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(studio._material(name, COLORS[color]["color"], COLORS[color].get("roughness", 0.7)))
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def _rings(bm, rings, sides: int):
    """Closes a stack of rings, from bottom to top. A ring is its radius and its height, and a radius of 0 is a tip."""
    made = []
    for radius, height in rings:
        turns = [2 * math.pi * (i + 0.5) / sides for i in range(sides)] if radius else [0]
        made.append([bm.verts.new((radius * math.sin(turn), radius * math.cos(turn), height)) for turn in turns])
    for lower, upper in zip(made, made[1:]):
        for i in range(sides):
            corners = [lower[i % len(lower)], lower[(i + 1) % len(lower)], upper[(i + 1) % len(upper)], upper[i % len(upper)]]
            bm.faces.new(list(dict.fromkeys(corners)))
    for ring in (made[0], made[-1]):
        if len(ring) > 1:
            bm.faces.new(ring)


def add_crystal():
    bm = bmesh.new()
    _rings(bm, ((0, -0.42), (0.24, -0.1), (0.24, 0.12), (0, 0.42)), 6)
    obj = _made("Crystal", bm, "crystal")
    obj.location.z = LOW
    return obj


def add_pedestal():
    bm = bmesh.new()
    _rings(bm, ((0.46, 0), (0.46, 0.12), (0.3, 0.2), (0.3, 0.46), (0.42, 0.54), (0.42, 0.66)), 8)
    return _made("Pedestal", bm, "pedestal")


def starter():
    common.reset_scene()
    return [add_crystal(), add_pedestal()]


def floating(keys: int = 3, more: bool = False):
    """The crystal after the steps: one, two or three keyframes, and the higher top."""
    crystal, _pedestal = starter()
    places = [(FIRST, LOW), (TOP, LOW + LIFT + (MORE if more else 0)), (LAST, LOW)][:keys]
    for frame, height in places:
        animating.key(crystal, frame, location=(0, 0, height))
    animating.set_range(1, END)
    bpy.context.scene.frame_set(places[-1][0])
    return crystal


def ledges():
    """What the platform goes between."""
    bm = bmesh.new()
    for x in (-SIDE - 0.95, SIDE + 0.95):
        for corner in bmesh.ops.create_cube(bm, size=1)["verts"]:
            corner.co = (x + corner.co.x * 0.7, corner.co.y * 1.2, (corner.co.z + 0.5) * LEVEL)
    return _made("Ledges", bm, "ledge")


def platform(around: bool = False, keys=((1, -SIDE), (OVER, SIDE), (BACK, -SIDE)), last: int = BACK - 1):
    """The answer to the exercise."""
    common.reset_scene()
    bpy.ops.mesh.primitive_cube_add(size=2, location=(-SIDE, 0, LEVEL - 0.1))
    obj = bpy.context.object
    obj.name, obj.scale = "Platform", (0.5, 0.5, 0.1)
    if around:
        ledges()
    for frame, x in keys:
        animating.key(obj, frame, location=(x, 0, LEVEL - 0.1))
    animating.set_range(1, last)
    bpy.context.scene.frame_set(1)
    return obj


def at(frame: int, make):
    def scene():
        make()
        bpy.context.scene.frame_set(frame)

    return scene


def lifted(height: float):
    """The crystal is moved, and not saved yet."""
    crystal = starter()[0]
    crystal.location.z = height


def export(path):
    show = animating.Show(PARTS, COLORS)
    show.shape("rest", starter)
    show.shape("up", lambda: lifted(LOW + LIFT))
    show.shape("higher", lambda: lifted(LOW + LIFT + MORE))
    show.clip("rise", "rest", lambda: floating(2), FIRST, TOP, obj="Crystal")
    show.clip("float", "rest", floating, FIRST, LAST, end=END, obj="Crystal")
    show.clip("float_high", "rest", lambda: floating(more=True), FIRST, LAST, end=END, obj="Crystal")
    with show.second_scene():
        show.clip("ride", "platform", lambda: platform(around=True), 1, BACK, end=BACK - 1, obj="Platform")
    show.write(path)


def prove_checks(lesson):
    proofs = studio.Proofs(lesson)
    good, bad = proofs.good, proofs.bad
    platform()
    good("a platform that goes and comes back")
    bpy.context.scene.frame_set(30)
    good("in the middle of the way")
    platform(keys=((1, SIDE), (OVER, -SIDE), (BACK, SIDE)))
    good("from right to left")
    platform(last=250)
    bad("End was not set", "2 seconds")
    platform(keys=((1, -SIDE), (OVER, SIDE)))
    bad("no way back", "There is a keyframe", "It ends")
    platform(keys=((1, -SIDE), (OVER, SIDE), (BACK, -SIDE + 0.4)))
    bad("it ends beside its start", "It ends")
    platform(keys=((1, -SIDE), (48, SIDE), (BACK, -SIDE)))
    bad("a keyframe one frame too early", "There is a keyframe")
    platform(keys=((1, 0), (OVER, 1), (BACK, 0)))
    bad("a short way", "It travels")
    platform().name = "Cube"
    bad("another name", "There is a keyframe", "It travels", "It ends", silent="No object")
    return proofs


def prove_facts(_lesson):
    keys = facts.Keys()
    crystal = floating()
    curve = animating.curve_of(crystal, "location", "Z")
    middle = curve.evaluate(13)
    theme = bpy.context.preferences.themes[0].user_interface.wcol_state
    prefs = bpy.context.window_manager.keyconfigs.get("Blender")
    layout = bpy.data.workspaces["Layout"].screens[0].areas
    lines = [
        facts.expect("a new file", (bpy.context.scene.render.fps, 1, 250), (24, *(bpy.types.Scene.bl_rna.properties[name].default for name in ("frame_start", "frame_end")))),
        facts.expect("the editor under the viewport of Layout", [area.ui_type for area in layout if area.type == "DOPESHEET_EDITOR"], ["TIMELINE"]),
        facts.expect("I in Object Mode", keys.on("Object Mode", "I"), ["anim.keyframe_insert"]),
        facts.expect("what I saves", sorted(bpy.context.preferences.edit.key_insert_channels - {"CUSTOM_PROPS"}), ["LOCATION", "ROTATION", "SCALE"]),
        facts.expect("Shift + Left Arrow", keys.on("Frames", "LEFT_ARROW", shift=True), ["screen.frame_jump"]),
        facts.expect("Down Arrow and Up Arrow", [keys.on("Frames", key) for key in ("DOWN_ARROW", "UP_ARROW")], [["screen.keyframe_jump"]] * 2),
        facts.expect("Blender fills in the frames", round(middle, 3), round(LOW + LIFT / 2, 3)),
        facts.expect("the crystal ends where it began", round(curve.evaluate(LAST) - curve.evaluate(FIRST), 4), 0),
        facts.expect("the action", crystal.animation_data.action.name, "CrystalAction"),
        f"field colors: animated {[round(c, 2) for c in theme.inner_anim]}, keyframe {[round(c, 2) for c in theme.inner_key]}, changed {[round(c, 2) for c in theme.inner_changed]}",
        f"keymap preferences: {prefs}",
    ]
    return lines


if __name__ == "__main__":
    studio.write_lesson_files(LESSON_ID, starter, export, lambda lesson: [*prove_checks(lesson), *prove_facts(lesson)], {}, limits=(80_000, 0), near=0.02)
