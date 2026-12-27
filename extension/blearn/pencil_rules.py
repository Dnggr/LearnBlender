"""The rules of level 13: drawings with Grease Pencil.

They read the strokes of the data, never what a frame change would show, so the scene stays on the frame of the learner.
A hand with a mouse is not steady. So nothing here asks for a straight line, a closed outline or an exact place: counts,
sizes and distances have wide limits, and a tiny dot that a slip of the hand left counts as nothing.
"""

from typing import NamedTuple

import bpy
import numpy

from . import rules
from .places import Fault, objects_at
from .press import kept
from .rules import OK, Result

# A line shorter than this (in meters) is a slip of the hand.
SHORT = 0.05
# A filled area smaller than this (in square meters) is one too.
SMALL = 0.001
# How far two colors must be from each other, from 0 to 1 for each of red, green and blue as Hex codes give them.
OTHER_COLOR = 0.12


class Line(NamedTuple):
    """One stroke, in the world."""

    points: numpy.ndarray  # n x 3
    thickness: numpy.ndarray  # in meters, at each point
    strength: numpy.ndarray  # at each point
    fill: int  # strokes with the same number other than 0 make one filled area
    drawn: bool  # whether the line itself shows, and not only its fill
    closed: bool
    color: tuple  # of the fill

    @property
    def length(self) -> float:
        return float(numpy.linalg.norm(numpy.diff(self.points, axis=0), axis=1).sum())


def _is_drawing(obj) -> bool:
    return obj is not None and obj.type == "GREASEPENCIL"


def is_a_drawing(context, check: dict) -> bool:
    """Whether this check is one of these and its object is a drawing, so that its hint makes sense."""
    name = check.get("name")
    return check["rule"] in PENCIL_RULES and isinstance(name, str) and _is_drawing(context.scene.objects.get(name))


def _quoted(names) -> str:
    return ", ".join(f'"{name}"' for name in names)


def _drawing(context, name: str):
    """(object, None), or (None, what is wrong)."""
    obj = context.scene.objects.get(name)
    if obj is None:
        return None, Fault(f'No object named "{name}" in this scene', None)
    if not _is_drawing(obj):
        return None, Fault(f'"{name}" is not a drawing. Add one with Shift + A, Grease Pencil > Blank, and give that the name', objects_at(obj))
    if problem := rules.no_place(obj):
        return None, Fault(problem, objects_at(obj))
    return obj, None


def _layer(obj, name: str):
    """(layer, None), or (None, what is wrong). An upper layer comes later in the data."""
    layer = next((layer for layer in obj.data.layers if layer.name == name), None)
    if layer:
        return layer, None
    near = next((layer.name for layer in obj.data.layers if layer.name.strip().lower().rstrip("s") == name.lower().rstrip("s")), None)
    if near:
        return None, f'The layer "{near}" must have the name "{name}", with the same large and small letters. Double-click its name in the panel Layers'
    there = [layer.name for layer in reversed(obj.data.layers)]
    return None, f'There is no layer "{name}". ' + (f"The drawing has {_quoted(there[:5])}" if there else "The drawing has no layers. Click the plus in the panel Layers")


def _hex(color) -> tuple:
    """A color of the scene as a Hex code gives it, from 0 to 1. Two dark colors are far apart there, as for the eye."""
    return tuple(12.92 * part if part <= 0.0031308 else 1.055 * min(part, 1) ** (1 / 2.4) - 0.055 for part in color[:3])


def _fill_color(obj, stroke) -> tuple:
    slots = obj.material_slots
    material = slots[stroke.material_index].material if stroke.material_index < len(slots) else None
    own = material.grease_pencil if material else None
    base = tuple(own.fill_color)[:3] if own else (0.0, 0.0, 0.0)
    # A color of its own, as the Color Attribute mode of a brush gives it, lies over that of the material.
    *over, amount = stroke.fill_color
    return tuple(under * (1 - amount) + above * amount for under, above in zip(base, over))


def _attribute(drawing, name: str, field: str, count: int, width: int, default: float) -> numpy.ndarray:
    values = numpy.full(count * width, default, dtype=numpy.float32)
    found = drawing.attributes.get(name)
    if found is not None and len(found.data) == count:
        found.data.foreach_get(field, values)
    return values.reshape(count, width) if width > 1 else values


@kept
def _lines(obj, layer, frame: int) -> list[Line]:
    """The strokes that a layer shows in a frame. It shows a drawing until its next keyframe."""
    key = layer.get_frame_at(frame)
    drawing = key.drawing if key else None
    if drawing is None or not len(drawing.strokes):
        return []
    ends = numpy.empty(len(drawing.curve_offsets), dtype=numpy.int32)
    drawing.curve_offsets.foreach_get("value", ends)
    count = int(ends[-1])
    matrix = numpy.array(obj.matrix_world @ layer.matrix_local)
    points = _attribute(drawing, "position", "vector", count, 3, 0.0) @ matrix[:3, :3].T + matrix[:3, 3]
    size = abs(float(numpy.linalg.det(matrix[:3, :3]))) ** (1 / 3)
    thickness = 2 * size * _attribute(drawing, "radius", "value", count, 1, 0.01)
    strength = _attribute(drawing, "opacity", "value", count, 1, 1.0) * layer.opacity
    found = []
    for stroke, start, end in zip(drawing.strokes, ends[:-1], ends[1:]):
        if end > start:
            found.append(Line(points[start:end], thickness[start:end], strength[start:end], stroke.fill_id, not stroke.hide_stroke, stroke.cyclic, _fill_color(obj, stroke)))
    return found


def _ink(lines: list[Line]) -> list[Line]:
    """The lines that one sees as lines."""
    return [line for line in lines if line.drawn and line.length >= SHORT]


def _area(points: numpy.ndarray) -> float:
    """The area inside an outline that lies in any plane."""
    middle = points - points.mean(axis=0)
    return float(numpy.linalg.norm(numpy.cross(middle, numpy.roll(middle, -1, axis=0)).sum(axis=0))) / 2


def _areas(lines: list[Line]) -> list[list[Line]]:
    """The filled areas. One with a hole has several outlines."""
    groups = {}
    for line in lines:
        if line.fill and len(line.points) > 2:
            groups.setdefault(line.fill, []).append(line)
    return [group for group in groups.values() if max(_area(line.points) for line in group) >= SMALL]


def pencil_object(context, name: str) -> Result:
    """There must be a drawing with this name."""
    if name not in context.scene.objects:
        others = [obj for obj in context.scene.objects if _is_drawing(obj)]
        if others:
            return Fault(f'No object named "{name}" in this scene. Your drawing has the name "{others[0].name}"', objects_at(others[0]))
    _obj, problem = _drawing(context, name)
    return problem or OK


def pencil_layers(context, name: str, order: list, hidden: list = (), shown: list = ()) -> Result:
    """The drawing must have the layers in `order`, the front one first. Those in `hidden` have a closed eye and a line, those in `shown` an open eye."""
    obj, problem = _drawing(context, name)
    if problem:
        return problem
    here = objects_at(obj)
    for wanted in (*order, *hidden):
        if missing := _layer(obj, wanted)[1]:
            return Fault(missing, here)
    layers = list(obj.data.layers)
    places = [layers.index(_layer(obj, wanted)[0]) for wanted in order]
    for front, back, first, second in zip(order, order[1:], places, places[1:]):
        if first < second:
            return Fault(f'"{back}" lies in front of "{front}". In the panel Layers, click "{back}" and then the arrow down until it is under "{front}"', here)
    for wanted in hidden:
        layer = _layer(obj, wanted)[0]
        if not any(_ink(_lines(obj, layer, key.frame_number)) for key in layer.frames):
            return Fault(f'The layer "{wanted}" is empty. Were its lines drawn in another layer?', here)
        if not (layer.hide or layer.parent_group and layer.parent_group.hide):
            return Fault(f'The layer "{wanted}" still shows. Click the eye behind its name in the panel Layers', here)
    for wanted in shown:
        if _layer(obj, wanted)[0].hide:
            return Fault(f'The layer "{wanted}" is hidden. Click the eye behind its name in the panel Layers', here)
    return OK


def _now(context, name: str, layer: str):
    """(object, what the layer shows in the frame of the scene, None), or (None, None, what is wrong)."""
    obj, problem = _drawing(context, name)
    if problem:
        return None, None, problem
    found, missing = _layer(obj, layer)
    if missing:
        return None, None, Fault(missing, objects_at(obj))
    frame = context.scene.frame_current
    lines = _lines(obj, found, frame)
    first = min((key.frame_number for key in found.frames), default=None)
    if not lines and first is not None and first > frame:
        return None, None, Fault(f'The layer "{layer}" begins in frame {first}, and you are in frame {frame}. Press Shift + Left Arrow and draw there', objects_at(obj))
    return obj, lines, None


def pencil_lines(context, name: str, layer: str, at_least: int, low: float, high: float) -> Result:
    """The layer must have this many lines, most of them from `low` to `high` meters thick and not pale."""
    obj, lines, problem = _now(context, name, layer)
    if problem:
        return problem
    here = objects_at(obj)
    ink = _ink(lines)
    if len(ink) < at_least:
        elsewhere = [other.name for other in obj.data.layers if other.name != layer and len(_ink(_lines(obj, other, context.scene.frame_current))) >= at_least]
        more = f'. There are more in "{elsewhere[0]}". Click the layer "{layer}" before you draw' if elsewhere else ""
        return Fault(f'The layer "{layer}" has {len(ink)} {"line" if len(ink) == 1 else "lines"}, and it needs {at_least} or more{more}', here)
    thick = float(numpy.median([numpy.median(line.thickness) for line in ink]))
    if not low * 0.98 <= thick <= high * 1.02:
        word = "thin" if thick < low else "thick"
        return Fault(f"The lines are {thick * 100:.2g} cm thick, which is too {word}. {low * 100:g} to {high * 100:g} cm is right", here)
    strong = float(numpy.median([numpy.median(line.strength) for line in ink]))
    if strong < 0.6:
        return Fault(f'The lines in "{layer}" are pale: their strength is {strong:.2f}. Set Strength to 1 at the top and draw them again', here)
    return OK


def pencil_fills(context, name: str, layer: str, at_least: int, colors: int) -> Result:
    """The layer must have this many filled areas, in this many different colors."""
    obj, lines, problem = _now(context, name, layer)
    if problem:
        return problem
    here = objects_at(obj)
    areas = _areas(lines)
    if len(areas) < at_least:
        elsewhere = [other.name for other in obj.data.layers if other.name != layer and len(_areas(_lines(obj, other, context.scene.frame_current))) > len(areas)]
        more = f'. There are more in "{elsewhere[0]}". Click the layer "{layer}" before you fill' if elsewhere else ""
        return Fault(f'The layer "{layer}" has {len(areas)} filled {"area" if len(areas) == 1 else "areas"}, and it needs {at_least} or more{more}', here)
    different = []
    for area in areas:
        color = _hex(area[0].color)
        if all(max(abs(a - b) for a, b in zip(color, other)) >= OTHER_COLOR for other in different):
            different.append(color)
    if len(different) < colors:
        return Fault(f"The areas have only {len(different)} {'color' if len(different) == 1 else 'colors'}, and {colors} are needed. Each color is a material of its own", here)
    return OK


def _gaps(points: numpy.ndarray, ink: numpy.ndarray) -> numpy.ndarray:
    """How far each point is from the nearest piece of ink. `ink` has the two ends of each piece."""
    start, way = ink[:, 0], ink[:, 1] - ink[:, 0]
    square = numpy.maximum((way**2).sum(axis=1), 1e-12)
    best = numpy.full(len(points), numpy.inf)
    for first in range(0, len(ink), 512):
        part = slice(first, first + 512)
        away = points[:, None] - start[None, part]
        along = numpy.clip((away * way[None, part]).sum(axis=2) / square[None, part], 0, 1)
        best = numpy.minimum(best, numpy.linalg.norm(away - along[..., None] * way[None, part], axis=2).min(axis=1))
    return best


def pencil_fill_inside(context, name: str, layer: str, lines: str, reach: float = 0.06, share: float = 0.3) -> Result:
    """The color must end at the ink: at most `share` of the edge of all areas is more than `reach` meters away from a line."""
    obj, filled, problem = _now(context, name, layer)
    if problem:
        return problem
    _obj, drawn, problem = _now(context, name, lines)
    if problem:
        return problem
    here = objects_at(obj)
    areas, ink = _areas(filled), _ink(drawn)
    if not areas:
        return Fault(f'The layer "{layer}" has no filled area yet', here)
    if not ink:
        return Fault(f'The layer "{lines}" has no lines yet', here)
    pieces = numpy.concatenate([numpy.stack((line.points[:-1], line.points[1:]), axis=1) for line in ink] + [line.points[None, [-1, 0]] for line in ink if line.closed])
    far = total = 0.0
    for line in (line for area in areas for line in area):
        around = numpy.concatenate((line.points, line.points[:1]))
        steps = numpy.linalg.norm(numpy.diff(around, axis=0), axis=1)
        places = numpy.concatenate([start + (end - start) * numpy.linspace(0, 1, max(2, min(30, int(step / 0.02) + 1)), endpoint=False)[:, None] for start, end, step in zip(around[:-1], around[1:], steps)])
        weight = steps.sum() / len(places)
        far += weight * int((_gaps(places, pieces) > reach).sum())
        total += steps.sum()
    if far > share * total:
        return Fault(f"The color does not end at the ink lines: {far / total:.0%} of its edge is somewhere else. Is there a gap in a line, or did the sketch still show when you filled?", here)
    return OK


def pencil_flat(context, name: str, layers: list) -> Result:
    """All lines of the layers must lie in one plane that faces the front view."""
    obj, problem = _drawing(context, name)
    if problem:
        return problem
    points = []
    for layer in layers:
        _obj, lines, problem = _now(context, name, layer)
        if problem:
            return problem
        points += [line.points for line in lines]
    if not points:
        return Fault("There is nothing drawn yet", objects_at(obj))
    depth = float(numpy.ptp(numpy.concatenate(points)[:, 1]))
    if depth > 0.02:
        return Fault(f"The drawing is not flat: seen from the right, it is {depth * 100:.0f} cm deep. Set the Drawing Plane to Front (X-Z) and draw it again", objects_at(obj))
    return OK


def pencil_over(context, name: str, other: str, layers: list, cover: float = 0.5, outside: float = 0.05) -> Result:
    """The drawing must lie in front of an object, inside its outline from the front, and be at least `cover` of its height or width."""
    obj, problem = _drawing(context, name)
    if problem:
        return problem
    board = context.scene.objects.get(other)
    if board is None or board.type != "MESH" or not len(board.data.vertices):
        return False, f'There is no "{other}" in this scene. Load the starter file again'
    if problem := rules.no_place(board):
        return Fault(problem, objects_at(board))
    points = []
    for layer in layers:
        _obj, lines, problem = _now(context, name, layer)
        if problem:
            return problem
        points += [line.points for line in lines]
    here = objects_at(obj)
    if not points:
        return Fault("There is nothing drawn yet", here)
    points = numpy.concatenate(points)
    corners = numpy.array([board.matrix_world @ vert.co for vert in board.data.vertices])
    low, high, first, last = points.min(axis=0), points.max(axis=0), corners.min(axis=0), corners.max(axis=0)
    if (high < first)[[0, 2]].any() or (low > last)[[0, 2]].any():
        return Fault(f'The drawing is not on the {other.lower()}. Look from the front and draw it there', here)
    over = float(max(*(first - low)[[0, 2]], *(high - last)[[0, 2]]))
    if over > outside:
        return Fault(f"The drawing goes {over * 100:.0f} cm over the edge of the {other.lower()}", here)
    if high[1] > first[1] + 0.001:
        return Fault(f"The drawing is in or behind the {other.lower()}, so you can't see all of it. In Object Mode, press G, then Y, and move it to the front", here)
    if first[1] - low[1] > 0.5:
        return Fault(f"The drawing floats {(first[1] - low[1]) * 100:.0f} cm in front of the {other.lower()}. In Object Mode, press G, then Y, and move it back", here)
    if not ((high - low)[[0, 2]] >= cover * (last - first)[[0, 2]]).any():
        return Fault(f"The drawing is small: it is {(high - low)[2] * 100:.0f} cm high, and the {other.lower()} {(last - first)[2] * 100:.0f} cm. Make it at least half as high or half as wide", here)
    return OK


PENCIL_RULES = {
    "pencil_object": pencil_object,
    "pencil_layers": pencil_layers,
    "pencil_lines": pencil_lines,
    "pencil_fills": pencil_fills,
    "pencil_fill_inside": pencil_fill_inside,
    "pencil_flat": pencil_flat,
    "pencil_over": pencil_over,
}
rules.RULES |= PENCIL_RULES
