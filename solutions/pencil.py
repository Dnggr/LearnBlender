"""Draws with Grease Pencil for level 13, and turns what Blender then shows into flat faces for the site.

A brush needs a window, so the strokes are made from points, with the attributes that a stroke of the brush in 5.2.6
has. The points are a hand that is good but not steady. All else, the layers, the materials and the modifiers, goes
through Blender's own operators.

On the site a line is a ribbon and a filled area is one face. Both come from the evaluated strokes, so a modifier shows
in them too. In Blender all lie in one plane and are drawn one over another. Here each lies a few millimeters in front
of the one before.
"""

import math
import random

import bpy
from mathutils import Vector

import common

# How far one layer of strokes stands in front of the one before it.
STEP = 0.003


# Drawing


def path(corners: list, steps: int = 12, closed: bool = False) -> list:
    """A soft line through a list of parts. Each part is a list of (x, z), and where two parts meet there is a sharp tip."""
    found = []
    for part in corners:
        around = [part[0], *part, part[-1]]
        for i in range(1, len(around) - 2):
            p0, p1, p2, p3 = around[i - 1 : i + 3]
            for k in range(steps):
                t = k / steps
                found.append(tuple(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t**3) for a, b, c, d in zip(p0, p1, p2, p3)))
    return found if closed else [*found, tuple(corners[-1][-1])]


def circle(x: float, z: float, radius: float, count: int = 96) -> list:
    """What the tool Circle leaves: 96 points."""
    return [(x + radius * math.sin(turn), z + radius * math.cos(turn)) for turn in (2 * math.pi * i / count for i in range(count))]


def straight(corners: list, steps: int = 8) -> list:
    """A closed outline with straight sides, as the tools Box and Polyline leave it."""
    return [(a[0] + (b[0] - a[0]) * k / steps, a[1] + (b[1] - a[1]) * k / steps) for a, b in zip(corners, [*corners[1:], corners[0]]) for k in range(steps)]


def by_hand(points: list, shake: float = 0.004, seed: int = 1) -> list:
    """The same line, drawn by a hand that is not steady. It wanders slowly and does not tremble."""
    dice = random.Random(seed)
    waves = [(dice.uniform(0, 6.3), dice.uniform(0.5, 1), dice.randint(2, 7)) for _ in range(6)]
    size = len(points)
    way = lambda i, first: sum(high * math.sin(start + beats * 6.283 * i / size) for start, high, beats in waves[first::2]) / 3  # noqa: E731
    return [(x + shake * way(i, 0), z + shake * way(i, 1)) for i, (x, z) in enumerate(points)]


def drawing_of(layer, frame: int = 1):
    return next(key for key in layer.frames if key.frame_number == frame).drawing


def stroke(obj, layer: str, points: list, thickness=0.04, strength: float = 1.0, closed: bool = False, fill: int = 0, line: bool = True, frame: int = 1, y: float = 0.0, material: int | None = None):
    """One stroke in the layer, with the chosen material. `thickness` is one number or one for each point, and `fill` a number that is not 0 for a filled one."""
    drawing = drawing_of(obj.data.layers[layer], frame)
    drawing.add_strokes([len(points)])
    made = drawing.strokes[-1]
    many = thickness if isinstance(thickness, (list, tuple)) else [thickness] * len(points)
    for point, (x, z), thick in zip(made.points, points, many, strict=True):
        point.position, point.radius, point.opacity = (x, y, z), thick / 2, strength
    made.cyclic, made.fill_id, made.hide_stroke = closed, fill, not line
    made.material_index = obj.active_material_index if material is None else material
    drawing.tag_positions_changed()
    obj.data.update_tag()
    return made


def fill(obj, layer: str, *outlines: list, frame: int = 1, material: int | None = None):
    """What a click of the tool Fill leaves: a closed stroke without a line for each outline, all with one new number."""
    used = max((one.fill_id for one in drawing_of(obj.data.layers[layer], frame).strokes), default=0)
    for outline in outlines:
        stroke(obj, layer, outline, 0.005, closed=True, fill=used + 1, line=False, frame=frame, material=material)


def add_drawing(name: str):
    """Shift + A > Grease Pencil > Blank, then F2."""
    bpy.ops.object.grease_pencil_add(type="EMPTY")
    obj = bpy.context.object
    obj.name = name
    return obj


def add_material(obj, name: str, fill_color: str):
    """The plus and New in the tab Material, the name, and the Base Color under Fill."""
    bpy.ops.object.material_slot_add()
    # The operator behind New gives a material to the field of the window that it was pressed in, and there is none here.
    material = bpy.data.materials.new(name)
    bpy.data.materials.create_gpencil_data(material)
    obj.active_material = material
    material.grease_pencil.fill_color = common.linear_of(fill_color)
    return material


# For the site


def shown_strokes(obj) -> dict:
    """What Blender shows of a drawing in this frame, with its modifiers: for each layer that is not hidden its strokes."""
    bpy.context.view_layer.update()
    data = obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    found = {}
    for layer in data.layers:
        key = layer.current_frame()
        if key and not layer.hide:
            found[layer.name] = [
                {
                    "points": [obj.matrix_world @ point.position for point in one.points],
                    "thickness": [2 * point.radius for point in one.points],
                    "strength": one.points[0].opacity * layer.opacity,
                    "closed": one.cyclic, "fill": one.fill_id, "line": not one.hide_stroke, "material": one.material_index,
                }
                for one in key.drawing.strokes
            ]  # fmt: skip
    return found


def _sharp(line: list, closed: bool) -> list:
    """The numbers of the points where a line has a tip or a corner."""
    size = len(line)
    found = []
    for i in range(0 if closed else 1, size if closed else size - 1):
        before, after = line[i] - line[i - 1], line[(i + 1) % size] - line[i]
        if before.length > 1e-6 and after.length > 1e-6 and before.angle(after) > 0.7:
            found.append(i)
    return found


def _picked(points: list, values: list, closed: bool, count: int) -> tuple[list, list]:
    """`count` places on a line, each with its thickness: all its tips and corners, and even distances between those."""
    line = [*points, points[0]] if closed else points
    many = [*values, values[0]] if closed else values
    lengths = [0.0]
    for start, end in zip(line, line[1:]):
        lengths.append(lengths[-1] + (end - start).length)
    stops = sorted({0, *_sharp(points, closed), len(line) - 1})
    room = count if closed else count - 1  # pieces between two places
    if len(stops) - 1 > room:
        common.fail(f"a line with {len(stops) - 1} parts needs more than {count} places")
    parts = [lengths[end] - lengths[start] for start, end in zip(stops, stops[1:])]
    share = [1] * len(parts)
    for _ in range(room - len(parts)):
        share[max(range(len(parts)), key=lambda i: parts[i] / share[i])] += 1
    wanted = [lengths[start] + part * i / pieces for start, part, pieces in zip(stops, parts, share) for i in range(pieces)]
    wanted += [] if closed else [lengths[-1]]
    places, thick, at = [], [], 0
    for way in wanted:
        while at < len(line) - 2 and lengths[at + 1] < way:
            at += 1
        over = min(1, (way - lengths[at]) / ((lengths[at + 1] - lengths[at]) or 1))
        places.append(line[at].lerp(line[at + 1], over))
        thick.append(many[at] + (many[at + 1] - many[at]) * over)
    return places, thick


def _short(place) -> tuple:
    """To the millimeter: nobody sees less, and the build has hundreds of them for each shape."""
    return tuple(round(value, 3) + 0.0 for value in place)


def ribbon(one: dict, count: int, depth: float) -> list:
    """The two sides of a line, point by point: left, right, left, right. `depth` is how far it stands in front."""
    points, thick = _picked(one["points"], one["thickness"], one["closed"], count)
    found = []
    for i, point in enumerate(points):
        ways = []
        if i or one["closed"]:
            ways.append((point - points[i - 1]).normalized())
        if i < count - 1 or one["closed"]:
            ways.append((points[(i + 1) % count] - point).normalized())
        way = (ways[0] + ways[-1]).normalized() if (ways[0] + ways[-1]).length > 1e-3 else ways[0]
        # At a corner the two sides lie further apart, so the line stays as thick as it is.
        wide = min(1.4, 1 / max(0.1, way.dot(ways[0])))
        side = Vector((-way.z, 0, way.x)) * (thick[i] / 2 * wide)
        found += [point + side - Vector((0, depth, 0)), point - side - Vector((0, depth, 0))]
    return [_short(place) for place in found]


def ribbon_faces(first: int, count: int, closed: bool) -> list:
    """The faces of a ribbon whose points begin with number `first`. They look at the front, to -Y."""
    return [(a, a + 1, b + 1, b) for i in range(count if closed else count - 1) for a, b in ((first + 2 * i, first + 2 * ((i + 1) % count)),)]


def patch(one: dict, count: int, depth: float) -> list:
    """The outline of a filled area, against the clock as seen from the front, so its face looks there."""
    points, _thick = _picked(one["points"], one["thickness"], True, count)
    turn = sum(a.x * b.z - b.x * a.z for a, b in zip(points, [*points[1:], points[0]]))
    points = points if turn > 0 else points[:1] + points[:0:-1]
    return [_short((point.x, point.y - depth, point.z)) for point in points]
