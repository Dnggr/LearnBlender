"""Gives the lid of the chest in lesson 7-02 its timing as the steps do, proves the checks and exports the shapes and the clips.

Run it with `node scripts/run-blender.mjs solutions/7-02-timing.py`, then `npm run sync`.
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

LESSON_ID = "7-02-timing"
WIDE, DEEP, HIGH = 1.1, 0.7, 0.5
OPEN, OVER = -100, -120
END = 96
# The keyframes of the starter, and those after each step: frame and degrees.
SLOW = ((1, 0), (49, OPEN))
FAST = ((1, 0), (13, OPEN))
HEAVY = ((1, 0), (13, OVER), (19, OPEN))
HELD = (*HEAVY, (61, OPEN))
SHUT = (*HELD, (69, 0))
TWICE = tuple((1 + (frame - 1) / 2, turn) for frame, turn in SHUT)
# The exercise: down, wait, up, wait, down again.
SPIKES = ((1, -1.1), (25, -1.1), (28, 0), (52, 0), (76, -1.1))
COLORS = {
    "chest": {"color": "#9A5F34"},
    "lid": {"color": "#B8743A"},
    "lock": {"color": "#C9CED6", "roughness": 0.4},
    "gold": {"color": "#F2B632", "roughness": 0.35},
    "spikes": {"color": "#C9CED6", "roughness": 0.4},
    "floor": {"color": "#6B7078"},
}
PARTS = {"chest": "Chest", "lid": "Lid", "lock": "Lock", "gold": "Gold", "spikes": "Spikes", "floor": "Floor"}


def _made(name: str, bm, color: str):
    mesh = bpy.data.meshes.new(name)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(studio._material(name, COLORS[color]["color"], COLORS[color].get("roughness", 0.7)))
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def _box(bm, low, high):
    for corner in bmesh.ops.create_cube(bm, size=1)["verts"]:
        corner.co = [(one + other) / 2 + value * (other - one) for one, other, value in zip(low, high, corner.co)]


def add_chest():
    """A chest without a lid: four walls and a floor."""
    x, y, wall = WIDE / 2, DEEP / 2, 0.07
    bm = bmesh.new()
    _box(bm, (-x, -y, 0), (x, y, 0.08))
    _box(bm, (-x, -y, 0.08), (x, -y + wall, HIGH))
    _box(bm, (-x, y - wall, 0.08), (x, y, HIGH))
    _box(bm, (-x, -y + wall, 0.08), (-x + wall, y - wall, HIGH))
    _box(bm, (x - wall, -y + wall, 0.08), (x, y - wall, HIGH))
    return _made("Chest", bm, "chest")


def add_lid():
    """The lid is half a barrel. Its origin is at the hinge, so R turns it as a hinge does."""
    x, half, steps = WIDE / 2 + 0.03, DEEP / 2 + 0.03, 6
    outline = [(half * math.cos(math.pi * i / steps) - DEEP / 2, 0.01 + 0.3 * math.sin(math.pi * i / steps)) for i in range(steps + 1)]
    bm = bmesh.new()
    ends = [[bm.verts.new((side, y, z)) for y, z in outline] for side in (-x, x)]
    for i in range(steps + 1):
        j = (i + 1) % (steps + 1)
        bm.faces.new((ends[0][i], ends[0][j], ends[1][j], ends[1][i]))
    for end in ends:
        bm.faces.new(end)
    lid = _made("Lid", bm, "lid")
    lid.location = (0, DEEP / 2, HIGH)
    bm = bmesh.new()
    _box(bm, (-0.09, -DEEP - 0.09, -0.1), (0.09, -DEEP - 0.02, 0.12))
    lock = _made("Lock", bm, "lock")
    lock.parent = lid
    return lid, lock


def add_gold():
    """What is in the chest: a heap of coins."""
    bm = bmesh.new()
    tall = [(-0.3, 0.05, 0.34), (0, -0.02, 0.44), (0.3, 0.03, 0.36), (-0.16, -0.14, 0.33), (0.17, -0.15, 0.35)]
    for x, y, top in tall:
        made = bmesh.ops.create_cone(bm, cap_ends=True, segments=8, radius1=0.17, radius2=0.09, depth=top - 0.08)["verts"]
        for corner in made:
            corner.co.x += x
            corner.co.y += y
            corner.co.z += (top + 0.08) / 2
    return _made("Gold", bm, "gold")


def turned(lid, keys, last: int = END):
    lid.animation_data_clear()
    for frame, turn in keys:
        # A keyframe can lie between two frames, after S in the Timeline.
        lid.rotation_euler.x = math.radians(turn)
        for channel in ("location", "rotation_euler", "scale"):
            lid.keyframe_insert(channel, frame=frame)
    animating.set_range(1, last)
    bpy.context.scene.frame_set(1)


def chest(keys=SLOW):
    common.reset_scene()
    parts = [add_chest(), *add_lid(), add_gold()]
    turned(parts[1], keys)
    return parts


def starter():
    return chest()


def standing(turn: float):
    lid = chest()[1]
    lid.animation_data_clear()
    lid.rotation_euler.x = math.radians(turn)


def spikes(keys=SPIKES, last: int = 75, name="Spikes"):
    """The answer to the exercise, in a hole of the floor."""
    common.reset_scene()
    bm = bmesh.new()
    for x in (-0.55, 0, 0.55):
        for y in (-0.55, 0, 0.55):
            for corner in bmesh.ops.create_cone(bm, cap_ends=True, segments=6, radius1=0.16, radius2=0, depth=1)["verts"]:
                corner.co.x += x
                corner.co.y += y
                corner.co.z += 0.5
    obj = _made(name, bm, "spikes")
    bm = bmesh.new()
    for low, high in (((-1.4, -1.4), (1.4, -0.85)), ((-1.4, 0.85), (1.4, 1.4)), ((-1.4, -0.85), (-0.85, 0.85)), ((0.85, -0.85), (1.4, 0.85))):
        _box(bm, (*low, -0.25), (*high, 0))
    _made("Floor", bm, "floor")
    for frame, height in keys:
        animating.key(obj, frame, location=(0, 0, height))
    animating.set_range(1, last)
    bpy.context.scene.frame_set(1)
    return obj


def export(path):
    show = animating.Show(PARTS, COLORS)
    show.shape("closed", chest)
    show.shape("over", lambda: standing(OVER))
    show.shape("open", lambda: standing(OPEN))
    show.way("closed", "over", lambda part: standing(OVER * part), 0.2, 0.4, 0.6, 0.8)
    show.way("open", "closed", lambda part: standing(OPEN * (1 - part)), 0.2, 0.4, 0.6, 0.8)
    for name, keys, last in (("slow", SLOW, 73), ("fast", FAST, 49), ("heavy", HEAVY, 49), ("held", HELD, 61), ("shut", SHUT, END), ("twice", TWICE, END)):
        show.clip(name, "closed", lambda keys=keys: chest(keys), 1, last, obj="Lid")
    with show.second_scene():
        show.clip("trap", "spikes", spikes, 1, 76, end=75, obj="Spikes")
    show.write(path)


def prove_checks(lesson):
    proofs = studio.Proofs(lesson)
    good, bad = proofs.good, proofs.bad
    spikes()
    good("the trap of the picture")
    spikes(((1, -1), (25, -1), (28, 1), (52, 1), (76, -1)))
    good("longer spikes")
    spikes(last=250)
    bad("End was not set", "The loop")
    spikes(((1, -1.1), (28, 0), (52, 0), (76, -1.1)))
    bad("it does not wait in the floor", "There is a keyframe", "They wait 1 second in", "They shoot up")
    spikes(((1, -1.1), (25, -1.1), (28, 0), (52, -0.4), (76, -1.1)))
    bad("they sink too early", "They wait 1 second above")
    spikes(((1, -1.1), (25, -1.1), (37, 0), (52, 0), (76, -1.1)))
    bad("they rise slowly", "There is a keyframe", "They shoot up", "They wait 1 second above")
    spikes(((1, -1.1), (25, -1.1), (28, 0), (52, 0), (76, -1.3)))
    bad("they end too low", "They end")
    spikes(((1, 0), (25, 0), (28, -1.1), (52, -1.1), (76, 0)))
    bad("upside down", "They shoot up")
    return proofs


def prove_facts(_lesson):
    keys = facts.Keys()
    lid = chest(SHUT)[1]
    curve = animating.curve_of(lid, "rotation_euler", "X")
    held = [round(math.degrees(curve.evaluate(frame))) for frame in (19, 30, 45, 61)]
    lines = [
        facts.expect("the lid does not move between two equal keyframes", held, [OPEN] * 4),
        facts.expect("G in the Timeline", keys.on("Dopesheet", "G"), ["transform.transform"]),
        facts.expect("S in the Timeline", keys.on("Dopesheet", "S"), ["transform.transform"]),
        facts.expect("Shift + D in the Timeline", keys.on("Dopesheet", "D", shift=True), ["action.duplicate_move"]),
        facts.expect("A in the Timeline", keys.on("Dopesheet", "A", value="PRESS"), ["action.select_all"]),
        facts.expect("X in the Timeline", keys.on("Dopesheet", "X"), ["DOPESHEET_MT_delete"]),
        facts.expect("the rows of that menu", facts.menu_rows("DOPESHEET_MT_delete")[0], "Delete Keyframes"),
        facts.expect("the frames after S and 0.5", [frame for frame, _turn in TWICE], [1, 7, 10, 31, 35]),
    ]
    return lines


if __name__ == "__main__":
    studio.write_lesson_files(LESSON_ID, starter, export, lambda lesson: [*prove_checks(lesson), *prove_facts(lesson)], {}, limits=(280_000, 0), near=0.02)
