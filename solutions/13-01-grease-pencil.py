"""Draws the fire emblem of lesson 13-01 as the steps do and the emblem of the exercise, proves the checks and writes the shapes.

Run it with `node scripts/run-blender.mjs solutions/13-01-grease-pencil.py`, then `npm run sync`.

Layers, materials and colors go through Blender's operators. A brush needs a window, so the strokes come from points,
with a hand that is not quite steady (pencil.py). See "Grease Pencil for level 13" in ARCHITECTURE.md.
"""

import math
import sys
import time
from pathlib import Path

import bmesh
import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))

import animating  # noqa: E402
import common  # noqa: E402
import facts  # noqa: E402
import panels  # noqa: E402
import pencil  # noqa: E402
import studio  # noqa: E402

LESSON_ID = "13-01-grease-pencil"
PAINTS = {"Cloth": "#D2C096", "Pole": "#7A5230", "Shield Wood": "#B39A6E", "Rim": "#4A4E56"}
FIRE, GLOW, NIGHT = "#E0531F", "#F2B632", "#2B3A55"
SUN, STEEL, LEATHER = "#F2B632", "#AEB6C2", "#7A3E22"

FLAME = pencil.path(
    [
        [(0, 0.7), (-0.26, 0.76), (-0.4, 1.0), (-0.34, 1.34)],
        [(-0.34, 1.34), (-0.23, 1.16), (-0.16, 1.2), (-0.1, 1.42), (0.03, 1.7)],
        [(0.03, 1.7), (0.07, 1.42), (0.16, 1.22), (0.24, 1.2), (0.33, 1.42)],
        [(0.33, 1.42), (0.41, 1.05), (0.28, 0.77), (0, 0.7)],
    ],
    closed=True,
)
HEART = pencil.path([[(0, 0.78), (-0.17, 0.86), (-0.15, 1.04), (0, 1.32)], [(0, 1.32), (0.14, 1.06), (0.18, 0.88), (0, 0.78)]], closed=True)
RING = pencil.circle(0, 1.2, 0.66)
# The exercise: a sword in front of the sun, on the shield.
MIDDLE = 3.2
SUN_RING = pencil.circle(MIDDLE, 1.45, 0.52)
BLADE = pencil.straight([(MIDDLE - 0.07, 1.25), (MIDDLE + 0.07, 1.25), (MIDDLE + 0.07, 1.74), (MIDDLE, 1.87), (MIDDLE - 0.07, 1.74)])


def box(x: float, low: float, high: float) -> list:
    return pencil.straight([(MIDDLE - x, low), (MIDDLE + x, low), (MIDDLE + x, high), (MIDDLE - x, high)])


GUARD, GRIP = box(0.21, 1.17, 1.25), box(0.05, 1.03, 1.17)


# The starter


def plate(outline: list, front: float, back: float):
    """A flat piece with this outline from the front."""

    def build(bm):
        sides = [[bm.verts.new((x, y, z)) for x, z in outline] for y in (front, back)]
        bm.faces.new(sides[0])
        bm.faces.new(reversed(sides[1]))
        for i in range(len(outline)):
            bm.faces.new((sides[0][i - 1], sides[0][i], sides[1][i], sides[1][i - 1]))

    return build


def shield(grow: float) -> list:
    """The outline of a shield with a flat top and a tip below."""
    half = 0.6 + grow
    arc = [(half * math.cos(turn) ** 0.8, 1.35 - (0.85 + grow) * math.sin(turn)) for turn in (math.pi / 2 * i / 6 for i in range(6))]
    right = [(half, 2.1 + grow), *arc]
    return [(MIDDLE + x, z) for x, z in [*right, (0, 0.5 - grow), *((-x, z) for x, z in reversed(right))]]


def painted(name: str, parts: list):
    bm = bmesh.new()
    slots = [paint for paint, _build in parts]
    for number, (_paint, build) in enumerate(parts):
        before = set(bm.faces)
        build(bm)
        for face in set(bm.faces) - before:
            face.material_index = number
    mesh = bpy.data.meshes.new(name)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    for paint in slots:
        mesh.materials.append(studio._material(paint, PAINTS[paint], 0.8))
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def make_starter() -> list:
    """A banner that hangs on a pole, and a shield beside it. Both have their front 5 cm behind the origin, where a new drawing lies."""
    common.reset_scene()
    cloth = [(-0.8, 2.2), (-0.8, 0.2), (0, 0.32), (0.8, 0.2), (0.8, 2.2)]
    bar = lambda bm: (animating.box(bm, (-0.9, 0.045, 2.2), (0.9, 0.105, 2.26)), animating.box(bm, (-0.03, 0.075, 0), (0.03, 0.135, 2.2)))  # noqa: E731
    found = [
        painted("Banner", [("Cloth", plate(cloth, 0.05, 0.07)), ("Pole", bar)]),
        painted("Shield", [("Shield Wood", plate(shield(0), 0.05, 0.09)), ("Rim", plate(shield(0.05), 0.06, 0.1))]),
    ]
    bpy.context.view_layer.update()
    return found


# The steps


def drawing():
    return bpy.context.view_layer.objects.active


def frame_the_banner():
    facts.click(bpy.data.objects["Banner"])


def blank():
    pencil.add_drawing("Flame")


def draw_mode():
    bpy.ops.object.mode_set(mode="PAINT_GREASE_PENCIL")


def layer(name: str):
    drawing().data.layers.active = drawing().data.layers[name]


def new_layer(name: str):
    bpy.ops.grease_pencil.layer_add()
    drawing().data.layers.active.name = name


def name_sketch():
    drawing().data.layers.active.name = "Sketch"


def two_layers():
    new_layer("Ink")
    new_layer("Color")
    for _ in range(2):
        bpy.ops.grease_pencil.layer_move(direction="DOWN")


def sketch(points: list, seed: int):
    pencil.stroke(drawing(), "Sketch", pencil.by_hand(points, 0.012 * (seed > 0), seed), 0.02, 0.3, closed=seed == 0)


def ink(points: list, seed: int, thickness=0.04):
    """A line of the brush ends where it began, but it does not close. That of the tools Circle and Box does."""
    line = pencil.by_hand(points, 0.004 * (seed > 0), seed)
    pencil.stroke(drawing(), "Ink", line if seed == 0 else [*line, line[0]], thickness, closed=seed == 0)


def color(*outlines):
    pencil.fill(drawing(), "Color", *outlines)


def material(name: str, code: str):
    pencil.add_material(drawing(), name, code)


def hide_sketch():
    drawing().data.layers["Sketch"].hide = True


WALK = (
    ("s1", frame_the_banner, "start"),
    ("s2", blank, "banner"),
    ("s3", draw_mode, "banner"),
    ("s4", lambda: setattr(bpy.context.scene.tool_settings.gpencil_sculpt, "lock_axis", "AXIS_Y"), "banner"),
    ("s5", name_sketch, "banner"),
    ("s6", two_layers, "banner"),
    ("s7", lambda: layer("Sketch"), "banner"),
    ("s8", lambda: sketch(RING, 0), "ring"),
    ("s9", lambda: sketch(FLAME, 3), "sketch"),
    ("s10", lambda: None, "sketch"),
    ("s11", lambda: layer("Ink"), "sketch"),
    ("s12", lambda: (ink(RING, 0), ink(FLAME, 5)), "ink"),
    ("s13", hide_sketch, "clean"),
    ("s14", lambda: material("Fire", FIRE), "clean"),
    ("s15", lambda: (layer("Color"), color(FLAME)), "fire"),
    ("s16", lambda: (layer("Ink"), ink(HEART, 7)), "heart"),
    ("s17", lambda: (material("Glow", GLOW), layer("Color"), color(HEART)), "glow"),
    ("s18", lambda: (material("Night", NIGHT), color(RING, FLAME)), "night"),
    ("s19", lambda: bpy.ops.object.mode_set(mode="OBJECT"), "night"),
)


def walk(after=lambda _step, _shape: None):
    make_starter()
    for step, do, shape in WALK:
        do()
        bpy.context.view_layer.update()
        after(step, shape)


def emblem(ink_lines=(SUN_RING, BLADE, GUARD, GRIP), fills=((SUN, SUN_RING), (STEEL, BLADE), (LEATHER, GUARD), (LEATHER, GRIP)), thickness=0.04, name="Emblem", order=("Color", "Sketch", "Ink"), hide=True, shake=0.003, sketched=True, strength=1.0, y=0.0):
    """The emblem of the exercise on the starter, or one with something else about it."""
    make_starter()
    pencil.add_drawing(name)
    obj = drawing()
    obj.data.layers[0].name = order[0]
    draw_mode()
    for other in order[1:]:
        new_layer(other)
    if sketched and "Sketch" in order:
        for number, line in enumerate(ink_lines):
            pencil.stroke(obj, "Sketch", pencil.by_hand(line, 0.015, number + 20), 0.02, 0.3, y=y)
    if hide and "Sketch" in order:
        hide_sketch()
    if "Ink" in order:
        for number, line in enumerate(ink_lines):
            pencil.stroke(obj, "Ink", pencil.by_hand(line, shake, number + 1), thickness, strength, closed=True, y=y)
    for code, *outlines in fills if "Color" in order else ():
        if code not in obj.material_slots:
            material(code, code)
        obj.active_material_index = obj.material_slots.find(code)
        color(*outlines)
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.context.view_layer.update()
    return obj


# The shapes for the site. Each stroke has its own points in the build: a line that is not there yet is one point at its start.
LINES = {"sketch_ring": (24, 2), "sketch_flame": (22, 2), "ink_ring": (32, 3), "ink_flame": (32, 3), "ink_heart": (16, 3), "ink_grip": (8, 3)}
AREAS = {"fill_ring": (28, 0), "fill_flame": (32, 1), "fill_heart": (16, 2), "fill_grip": (8, 2)}
CLOSED = ("sketch_ring", "ink_ring", "ink_flame", "ink_heart", "ink_grip", "sketch_flame")
LAYERS = {"Sketch": ("sketch_ring", "sketch_flame"), "Ink": ("ink_ring", "ink_flame", "ink_heart", "ink_grip")}
STEP_FILLS, EMBLEM_FILLS = ("fill_flame", "fill_heart", "fill_ring"), ("fill_ring", "fill_flame", "fill_heart", "fill_grip")
STATIC = {"Banner": ("cloth", "pole"), "Shield": ("wood", "rim")}
OBJECTS = {"banner": ["cloth", "pole"], "shield": ["wood", "rim"], "drawing": [*LINES, *AREAS]}


def stroke_places(obj, fills: tuple) -> tuple[dict, dict]:
    """The points of each stroke that shows, and its color."""
    shown = pencil.shown_strokes(obj) if obj else {}
    places, colors = {}, {}
    for name, lines in shown.items():
        if name in LAYERS:
            for group, one in zip(LAYERS[name], lines):
                count, step = LINES[group]
                # A line of the brush comes back to its start. Its last point lies there, so the ribbon can close.
                closed = one if one["closed"] else {**one, "points": one["points"][:-1], "thickness": one["thickness"][:-1], "closed": True}
                places[group] = pencil.ribbon(closed, count, step * pencil.STEP)
                cloth = common.linear_of(PAINTS["Cloth"])
                line = obj.data.materials[one["material"]].grease_pencil.color
                colors[group] = common.hex_of([a * (1 - one["strength"]) + b * one["strength"] for a, b in zip(cloth, line)])
        else:
            seen = {}
            for one in lines:
                seen.setdefault(one["fill"], one)  # the later outlines of an area are its holes, and the flame lies over them
            for group, one in zip(fills, seen.values()):
                count, step = AREAS[group]
                places[group] = pencil.patch(one, count, step * pencil.STEP)
                colors[group] = common.hex_of(obj.data.materials[one["material"]].grease_pencil.fill_color)
    return places, colors


def static_places(shape: str) -> list:
    return [tuple(vert.co) if name == "Banner" or shape in ("start", "emblem") else (0.0, 0.1, 1.0) for name in STATIC for vert in bpy.data.objects[name].data.vertices]


def export(path):
    drawn, colors = {}, {}

    def take(_step, shape):
        if shape not in drawn:
            obj = drawing()
            drawn[shape], colors[shape] = stroke_places(obj if obj.type == "GREASEPENCIL" else None, STEP_FILLS)
            standing[shape] = static_places(shape)

    standing = {}
    walk(after=take)
    drawn["emblem"], colors["emblem"] = stroke_places(emblem(), EMBLEM_FILLS)
    standing["emblem"] = static_places("emblem")
    # Before a stroke is there, all its points lie in its first one.
    first = {group: tuple(round(value, 1) + 0.0 for value in next(places[group] for places in drawn.values() if group in places)[0]) for group in (*LINES, *AREAS)}
    # The grip is in no step. On the shield it would pull the view of the steps to the side.
    first |= {"ink_grip": (0.0, 0.0, 1.0), "fill_grip": (0.0, 0.0, 1.0)}
    shapes = {
        shape: standing[shape]
        + [place for group in LINES for place in drawn[shape].get(group, [first[group]] * 2 * LINES[group][0])]
        + [place for group in AREAS for place in drawn[shape].get(group, [first[group]] * AREAS[group][0])]
        for shape in drawn
    }
    faces, groups, start = [], {}, 0
    for name, parts in STATIC.items():
        mesh = bpy.data.objects[name].data
        for face in mesh.polygons:
            groups.setdefault(parts[face.material_index], []).append(len(faces))
            faces.append(tuple(start + vertex for vertex in face.vertices))
        start += len(mesh.vertices)
    for group, (count, _step) in LINES.items():
        made = pencil.ribbon_faces(start, count, group in CLOSED)
        groups[group] = list(range(len(faces), len(faces) + len(made)))
        faces += made
        start += 2 * count
    for group, (count, _step) in AREAS.items():
        groups[group] = [len(faces)]
        faces.append(tuple(range(start, start + count)))
        start += count
    mesh = bpy.data.meshes.new("Drawing")
    mesh.from_pydata(shapes["start"], [], faces)
    look = lambda code: {"color": code, "metallic": 0, "roughness": 1}  # noqa: E731
    still = {part: look(PAINTS[paint]) for part, paint in (("cloth", "Cloth"), ("pole", "Pole"), ("wood", "Shield Wood"), ("rim", "Rim"))}
    paints = {shape: {**still, **{group: look(code) for group, code in colors[shape].items()}} for shape in shapes}
    common.export_build(path, mesh, shapes, groups, objects=OBJECTS, paints=paints, apart=["start", "emblem"])


# The proofs


def prove_steps(lesson) -> list:
    steps = {step["id"]: step for step in lesson["steps"]}
    shown = panels.Follow(lesson)
    names = {"banner": "Banner", "shield": "Shield", "drawing": "Flame"}

    def look(name, shape):
        step = steps[name]
        if step["model"] != shape:
            common.fail(f"step {name} shows {step['model']}, and the walk is at {shape}")
        mode = {"OBJECT": "object", "PAINT_GREASE_PENCIL": "draw"}[bpy.context.mode]
        if step["mode"] != mode:
            common.fail(f"step {name} is in {step['mode']}, and Blender in {mode}")
        if mode == "object":
            common.assert_objects_selected(step, names, f"step {name}")
        shown.seen(name)

    walk(after=look)
    obj = drawing()
    text = {name: step["text"] for name, step in steps.items()}
    for name, *words in (("s7", "type 0.02", "type 0.3"), ("s11", "Size to 0.04 and Strength to 1"), ("s14", FIRE[1:]), ("s17", GLOW[1:]), ("s18", NIGHT[1:])):
        studio.said(text[name], *words)
    keys = facts.Keys()
    layers = [one.name for one in obj.data.layers]
    return [
        facts.expect("the layers from the back", layers, ["Color", "Sketch", "Ink"]),
        facts.expect("Shift + A in Object Mode opens", keys.on("Object Mode", "A", "PRESS", shift=True), ["VIEW3D_MT_add"]),
        facts.expect("the drawing is flat at Y", {round(point.position.y, 6) for one in obj.data.layers for stroke in pencil.drawing_of(one).strokes for point in stroke.points}, {0.0}),
        shown.done(),
    ]




def prove(lesson) -> list:
    proofs = studio.Proofs(lesson)
    proofs += prove_steps(lesson)
    labels = [check["label"] for check in lesson["checks"]]
    NAMED, LAYERED, LINED, FILLED, INSIDE, FLAT, OVER = labels
    # The drawing of the steps is another one, also with the name of the exercise.
    proofs.bad("the flame of the steps", *labels)
    drawing().name = "Emblem"
    proofs.bad("the flame with the name Emblem", LINED, OVER)

    moon = pencil.path([[(3.1, 1.9), (2.8, 1.6), (2.8, 1.2), (3.15, 0.95)], [(3.15, 0.95), (3.0, 1.2), (3.0, 1.6), (3.1, 1.9)]], closed=True)
    star = [pencil.circle(x, z, 0.09) for x, z in ((3.4, 1.7), (3.5, 1.3), (3.3, 1.1))]
    start = time.perf_counter()
    emblem()
    frame = bpy.context.scene.frame_current
    proofs.good("the sword and the sun")
    took = time.perf_counter() - start
    if took > 5 or bpy.context.scene.frame_current != frame:
        common.fail(f"the checks took {took:.1f} s")
    emblem((moon, *star), (("#E8E2C8", moon), ("#4060A0", star[0]), ("#A04040", star[1]), ("#A04040", star[2])), 0.03)
    proofs.good("a moon with three stars")
    emblem(shake=0.02)
    proofs.good("a hand that shakes a lot")
    emblem(thickness=0.075)
    proofs.good("thick lines")
    emblem(order=("Color", "Ink", "Sketch"))
    proofs.good("the sketch as the front layer, hidden")
    obj = emblem(y=0.0)
    obj.location.y, obj.scale = -0.05, (1, 1, 1)
    proofs.good("moved to the front in Object Mode")
    obj = emblem()
    obj.scale = (0.8,) * 3
    obj.location = (0.64, 0, 0.3)
    proofs.good("made smaller with S")
    obj = emblem()
    for one in pencil.drawing_of(obj.data.layers["Color"]).strokes:
        one.hide_stroke = False
    proofs.good("areas with a line of their own")
    obj = emblem()
    pencil.stroke(obj, "Ink", [(3.2, 1.4), (3.2001, 1.4)], 0.04)
    pencil.stroke(obj, "Color", [(3.2, 1.4), (3.201, 1.4), (3.2, 1.401)], 0.005, closed=True, fill=77, line=False)
    bpy.context.scene.frame_set(20)
    proofs.good("two slips of the hand, looked at in frame 20")

    emblem(name="GPencil")
    proofs.bad("no name", *labels)
    emblem(order=("Color", "Sketch", "Layer"))
    proofs.bad("the ink layer has no name", LAYERED, LINED, INSIDE, FLAT, OVER)
    emblem(order=("Ink", "Sketch", "Color"))
    proofs.bad("color in front of the ink", LAYERED)
    emblem(hide=False)
    proofs.bad("the sketch still shows", LAYERED)
    emblem(sketched=False)
    proofs.bad("no sketch", LAYERED)
    emblem(thickness=0.006)
    proofs.bad("thin lines", LINED)
    emblem(thickness=0.2)
    proofs.bad("very thick lines", LINED)
    emblem(strength=0.3)
    proofs.bad("pale ink", LINED)
    emblem((SUN_RING, BLADE, GUARD))
    proofs.bad("three lines", LINED)
    emblem(fills=())
    proofs.bad("no color", FILLED, INSIDE)
    emblem(fills=((SUN, SUN_RING), (SUN, BLADE), (SUN, GUARD)))
    proofs.bad("all in one color", FILLED)
    blot = pencil.straight([(2.7, 0.9), (3.7, 0.9), (3.7, 2.0), (2.7, 2.0)])
    emblem(fills=((SUN, blot), (STEEL, BLADE), (LEATHER, GUARD)))
    proofs.bad("the color ran out of the sun", INSIDE)
    obj = emblem()
    for point in pencil.drawing_of(obj.data.layers["Ink"]).strokes[1].points:
        point.position.y = -0.4 * (point.position.z - 1.2)
    proofs.bad("a line drawn in a turned view", FLAT)
    obj = emblem()
    obj.location.x = -1.5
    proofs.bad("beside the shield", OVER)
    obj = emblem()
    obj.location.y = 0.3
    proofs.bad("behind the shield", OVER)
    obj = emblem()
    obj.scale = (0.35,) * 3
    obj.location = (2.08, 0, 0.9)
    proofs.bad("very small", LINED, OVER)
    return proofs


if __name__ == "__main__":
    studio.write_lesson_files(LESSON_ID, make_starter, export, prove, {}, limits=(80_000, 0), near=0.012)
