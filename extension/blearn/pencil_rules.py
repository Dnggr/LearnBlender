"""The rules of level 13: drawings with Grease Pencil.

They read the strokes of the data, never what a frame change would show, so the scene stays on the frame of the learner.
A hand with a mouse is not steady. So nothing here asks for a straight line, a closed outline or an exact place: counts,
sizes and distances have wide limits, and a tiny dot that a slip of the hand left counts as nothing.
"""

import os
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


class Shown(NamedTuple):
    """What a drawing shows from one keyframe to the next one."""

    first: int
    lines: list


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


def pencil_flat(context, name: str, layers: list | None = None) -> Result:
    """All lines of the layers must lie in one plane that faces the front view. Without `layers`, all lines in all frames."""
    obj, problem = _drawing(context, name)
    if problem:
        return problem
    points = []
    if layers is None:
        points = [line.points for shown in _film(obj) for line in shown.lines]
    for layer in layers or ():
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


def _same(one: list[Line], other: list[Line]) -> bool:
    """Whether two pictures are the same one, such as a copy that nobody has changed yet."""
    return len(one) == len(other) and all(a.points.shape == b.points.shape and numpy.abs(a.points - b.points).max() < 0.005 for a, b in zip(one, other))


@kept
def _film(obj) -> list[Shown]:
    """What the drawing shows over time, all layers with an open eye together. Two equal pictures in a row are one."""
    layers = [layer for layer in obj.data.layers if not (layer.hide or layer.parent_group and layer.parent_group.hide)]
    film = []
    for frame in sorted({key.frame_number for layer in layers for key in layer.frames}):
        lines = _ink([line for layer in layers for line in _lines(obj, layer, frame)])
        if not film or not _same(film[-1].lines, lines):
            film.append(Shown(frame, lines))
    return film


def _twins(obj, film: list[Shown]) -> list[tuple[int, int]]:
    """The keyframes that show the same lines as the one before them."""
    begins = {shown.first for shown in film}
    frames = sorted({key.frame_number for layer in obj.data.layers if not layer.hide for key in layer.frames})
    return [(max(first for first in begins if first <= frame), frame) for frame in frames if frame not in begins and frame > film[0].first]


def _drawn(film: list[Shown]) -> list[Shown]:
    return [shown for shown in film if shown.lines]


def _size(shown: Shown) -> float:
    points = numpy.concatenate([line.points for line in shown.lines])
    return float(numpy.linalg.norm(numpy.ptp(points, axis=0)))


def _filmed(context, name: str):
    """(object, its film, None), or (None, None, what is wrong)."""
    obj, problem = _drawing(context, name)
    if problem:
        return None, None, problem
    film = _film(obj)
    if not _drawn(film):
        return None, None, Fault("There is nothing drawn yet", objects_at(obj))
    return obj, film, None


def pencil_frames(context, name: str, at_least: int, lines: int = 1) -> Result:
    """There must be this many different drawings on the Timeline, and one of them needs this many lines."""
    obj, film, problem = _filmed(context, name)
    if problem:
        return problem
    here = objects_at(obj)
    different = []
    copies = []
    for shown in _drawn(film):
        twin = next((other for other in different if _same(other.lines, shown.lines)), None)
        if twin:
            copies.append((twin.first, shown.first))
        else:
            different.append(shown)
    if len(different) < at_least:
        only = f"There {'is' if len(different) == 1 else 'are'} {len(different)} different {'drawing' if len(different) == 1 else 'drawings'}, and {at_least} are needed"
        # Without a new keyframe, all lines go into the drawing that is there.
        copies += _twins(obj, film)
        more = f". Frames {copies[0][0]} and {copies[0][1]} show the same one, so change the lines in one of them" if copies else ". Go to a later frame and press Shift + I before you draw the next one"
        return Fault(only + more, here)
    most = max(len(shown.lines) for shown in different)
    if most < lines:
        return Fault(f"Your fullest drawing has {most} {'line' if most == 1 else 'lines'}, and one of them needs {lines} or more", here)
    return OK


def pencil_timing(context, name: str, high: int) -> Result:
    """No drawing may stand longer than `high` frames."""
    obj, film, problem = _filmed(context, name)
    if problem:
        return problem
    ends = [shown.first for shown in film[1:]] + [context.scene.frame_end + 1]
    for shown, end in zip(film, ends):
        if shown.lines and end - shown.first > high:
            more = "Move the next diamond closer" if shown is not film[-1] else "In a later frame, press Shift + I for an empty drawing"
            return Fault(f"The drawing of frame {shown.first} stands for {end - shown.first} frames, and {high} is the most. {more}", objects_at(obj))
    return OK


def pencil_grows(context, name: str, times: float) -> Result:
    """The largest drawing must be `times` as large as the first one."""
    obj, film, problem = _filmed(context, name)
    if problem:
        return problem
    here = objects_at(obj)
    drawn = _drawn(film)
    sizes = [_size(shown) for shown in drawn]
    largest = max(sizes)
    if largest < times * sizes[0]:
        return Fault(f"It does not grow enough: the drawing of frame {drawn[0].first} is {sizes[0]:.2f} m large, and the largest one {largest:.2f} m. Begin smaller, or draw the later ones larger", here)
    return OK


def pencil_gone(context, name: str, rest: int) -> Result:
    """The last keyframe must be empty, and the scene must end at most `rest` frames after it."""
    obj, film, problem = _filmed(context, name)
    if problem:
        return problem
    here = objects_at(obj)
    scene = context.scene
    if film[-1].lines:
        return Fault(f"The drawing of frame {film[-1].first} never goes away. In a later frame, press Shift + I and draw nothing", here)
    first, last = _drawn(film)[0].first, film[-1].first
    if scene.frame_start > first:
        return Fault(f"The loop starts in frame {scene.frame_start}, and your first drawing is in frame {first}. Set Start to {first}", here)
    if scene.frame_end < last:
        return Fault(f"The loop ends in frame {scene.frame_end}, before the empty drawing in frame {last}. Set End to {last + 2}", here)
    if scene.frame_end - last > rest:
        return Fault(f"After the last drawing the loop runs on for {scene.frame_end - last} frames. Set End to {last + 6} or so", here)
    return OK


def pencil_thickness(context, name: str) -> Result:
    """A Thickness modifier must be on and change the lines."""
    obj, problem = _drawing(context, name)
    if problem:
        return problem
    here = objects_at(obj)
    found = [modifier for modifier in obj.modifiers if modifier.type == "GREASE_PENCIL_THICKNESS"]
    if not found:
        return Fault("The drawing has no modifier Thickness", here)
    modifier = found[-1]
    if not (modifier.show_viewport and modifier.show_render):
        return Fault("The modifier Thickness is turned off. Click the small screen and the camera at its top", here)
    for shown in found:
        path = f'modifiers["{shown.name}"].thickness_factor'
        moves = any(abs(key.co.y - 1) > 0.05 for curve in _curves(obj) if curve.data_path == path for key in curve.keyframe_points)
        curve = shown.use_custom_curve and any(point.location[1] < 0.98 for point in shown.custom_curve.curves[0].points)
        if moves or curve or shown.use_uniform_thickness or abs(shown.thickness_factor - 1) > 0.05:
            return OK
    return Fault("The modifier Thickness is there and changes nothing. Set Thickness Factor to 3, or open Influence and tick Custom Curve", here)


def _curves(obj) -> list:
    data = obj.animation_data
    if not (data and data.action and data.action_slot):
        return []
    bags = [strip.channelbag(data.action_slot) for layer in data.action.layers for strip in layer.strips]
    return [curve for bag in bags if bag for curve in bag.fcurves]


def pencil_at(context, name: str, other: str, reach: float) -> Result:
    """Seen from the front, the middle of the largest drawing must be at most `reach` meters away from an object, and in front of it."""
    obj, film, problem = _filmed(context, name)
    if problem:
        return problem
    target = context.scene.objects.get(other)
    if target is None or target.type != "MESH" or not len(target.data.vertices):
        return False, f'There is no "{other}" in this scene. Load the starter file again'
    if problem := rules.no_place(target):
        return Fault(problem, objects_at(target))
    here = objects_at(obj)
    points = numpy.concatenate([line.points for line in max(_drawn(film), key=_size).lines])
    middle = (points.min(axis=0) + points.max(axis=0)) / 2
    corners = numpy.array([target.matrix_world @ vert.co for vert in target.data.vertices])
    low, high = corners.min(axis=0), corners.max(axis=0)
    away = float(numpy.linalg.norm(numpy.maximum(0, numpy.maximum(low - middle, middle - high))[[0, 2]]))
    if away > reach:
        return Fault(f"The drawing is {away:.1f} m away from the {other.lower()}. In Object Mode, click it, press G and move it there", here)
    if points[:, 1].max() > low[1] + 0.001:
        return Fault(f"The drawing is in or behind the {other.lower()}, so you can't see all of it. In Object Mode, press G, then Y, and move it to the front", here)
    return OK


# Line Art


# How dark the ink of far things may be, and how light, from 0 to 1 as a Hex code gives it.
BLACK, PALE = 0.1, 0.5


def _line_arts(context, name: str):
    """(drawing, its Line Art modifiers, None), or (None, None, what is wrong)."""
    obj, problem = _drawing(context, name)
    if problem:
        return None, None, problem
    found = [modifier for modifier in obj.modifiers if modifier.type == "LINEART"]
    if not found:
        return None, None, Fault("This drawing has no Line Art modifier. Add it with Shift + A > Grease Pencil > Object Line Art", objects_at(obj))
    here = objects_at(obj)
    on = [modifier for modifier in found if modifier.show_viewport and modifier.show_render]
    if not on:
        return None, None, Fault(f'The modifier "{found[0].name}" is turned off. Click the small screen and the camera at its top', here)
    return obj, on, None


def _lined_by(context, modifier) -> set:
    """The names of the meshes that a Line Art modifier makes lines for."""
    meshes = {obj.name for obj in context.scene.objects if obj.type == "MESH"}
    if modifier.source_type == "SCENE":
        return meshes
    if modifier.source_type == "OBJECT":
        return meshes & ({modifier.source_object.name} if modifier.source_object else set())
    if modifier.source_collection is None:
        return set()
    inside = {obj.name for obj in modifier.source_collection.all_objects}
    return meshes - inside if modifier.use_invert_collection else meshes & inside


def lineart_from(context, name: str, of: list, without: list = ()) -> Result:
    """The Line Art modifiers of a drawing must make lines for each object in `of`, and for none in `without`."""
    obj, found, problem = _line_arts(context, name)
    if problem:
        return problem
    here = objects_at(obj)
    for modifier in found:
        lined = _lined_by(context, modifier)
        if not lined:
            kind = "Object" if modifier.source_type == "OBJECT" else "Collection"
            return Fault(f'The field {kind} of the modifier "{modifier.name}" is empty, so it makes no lines', here)
        if extra := [other for other in without if other in lined]:
            return Fault(f'The modifier "{modifier.name}" also makes lines for "{extra[0]}". It has lines of its own, so set Source Type to Object and choose "{of[0]}"', here)
    together = set().union(*(_lined_by(context, modifier) for modifier in found))
    for wanted in of:
        if wanted not in context.scene.objects:
            return False, f'There is no "{wanted}" in this scene. Load the starter file again'
        if wanted not in together:
            return Fault(f'The modifier makes no lines for "{wanted}", but for "{sorted(together)[0]}". Change the field below Source Type', here)
    return OK


@kept
def _shown_lines(context, obj) -> list[Line]:
    """The strokes that a drawing shows now, with all its modifiers."""
    shown = obj.evaluated_get(context.evaluated_depsgraph_get())
    frame = context.scene.frame_current
    return [line for layer in shown.data.layers if not layer.hide for line in _lines(shown, layer, frame) if line.drawn]


def _width_on_picture(context, lines: list[Line]) -> float | None:
    """How thick the lines are in the middle of all, as a share of the height of the picture. None when all are outside of it."""
    scene = context.scene
    camera = scene.camera
    render = scene.render
    wide, high = render.resolution_x * render.pixel_aspect_x, render.resolution_y * render.pixel_aspect_y
    frame = numpy.array(camera.data.view_frame(scene=scene))
    turned = numpy.array(camera.matrix_world.normalized().inverted())
    left, right, low, top, deep = frame[:, 0].min(), frame[:, 0].max(), frame[:, 1].min(), frame[:, 1].max(), -frame[0, 2]
    widths = []
    for line in lines:
        seen = line.points @ turned[:3, :3].T + turned[:3, 3]
        far = -seen[:, 2] / deep if camera.data.type != "ORTHO" else numpy.ones(len(seen))
        ahead = -seen[:, 2] > camera.data.clip_start
        far = numpy.where(ahead, far, 1.0)
        x, y = seen[:, 0] / far, seen[:, 1] / far
        inside = ahead & (x >= left) & (x <= right) & (y >= low) & (y <= top)
        widths.extend(line.thickness[inside] / far[inside] / (top - low))
    return float(numpy.median(widths)) if widths and wide and high else None


def lineart_draws(context, name: str) -> Result:
    """The Line Art modifiers must really make lines, and the active camera must see them."""
    obj, found, problem = _line_arts(context, name)
    if problem:
        return problem
    here = objects_at(obj)
    if context.scene.camera is None:
        return False, "The scene has no active camera, and Line Art makes its lines for the camera. Click a camera and press Ctrl + Numpad 0, or choose View > Cameras > Set Active Object as Camera"
    layers = {layer.name for layer in obj.data.layers}
    for modifier in found:
        if modifier.target_layer not in layers:
            return Fault(f'The field Layer of the modifier "{modifier.name}" is empty. Choose the layer of the drawing there', here)
        if modifier.target_material is None or modifier.target_material.name not in obj.material_slots:
            return Fault(f'The field Material of the modifier "{modifier.name}" is empty. Choose the material of the drawing there', here)
    lines = [line for line in _shown_lines(context, obj) if line.length > 0.001]
    if not lines:
        return Fault("The modifier makes no lines. Tick Contour under Edge Types, and look through the camera: the model must be in its picture", here)
    if _width_on_picture(context, lines) is None:
        return Fault("All lines are outside of the picture. Look through the camera with Numpad 0", here)
    return OK


_KINDS = {"contour": "Contour", "crease": "Crease", "intersection": "Intersections", "material": "Material Borders"}


def lineart_kinds(context, name: str, kinds: list, without: list = ()) -> Result:
    """Together, the Line Art modifiers of a drawing must have these Edge Types on, and those in `without` off."""
    obj, found, problem = _line_arts(context, name)
    if problem:
        return problem
    here = objects_at(obj)
    for kind in kinds:
        if not any(getattr(modifier, f"use_{kind}") for modifier in found):
            return Fault(f"{_KINDS[kind]} is not ticked. Open Edge Types in the modifier and tick it", here)
    for kind in without:
        for modifier in found:
            if getattr(modifier, f"use_{kind}"):
                return Fault(f'{_KINDS[kind]} is still ticked in the modifier "{modifier.name}". Take the tick away, so that this model stays calm', here)
    return OK


def lineart_width(context, name: str, share: list) -> Result:
    """On the picture, the lines must be this thick: the least and the most, as shares of its height."""
    obj, _found, problem = _line_arts(context, name)
    if problem:
        return problem
    lines = _shown_lines(context, obj) if context.scene.camera else []
    wide = _width_on_picture(context, lines) if lines else None
    if wide is None:
        return False, "First the camera must see lines"
    if share[0] <= wide <= share[1]:
        return OK
    pixels = context.scene.render.resolution_y * context.scene.render.resolution_percentage / 100
    say = f"The lines are {wide * pixels:.1f} pixels thick, and {share[0] * pixels:.0f} to {share[1] * pixels:.0f} are good here. "
    return Fault(say + ("Set a higher Line Radius" if wide < share[0] else "Set a lower Line Radius"), objects_at(obj))


def lineart_ink(context, name: str) -> Result:
    """The lines must have a dark color that is not black."""
    obj, found, problem = _line_arts(context, name)
    if problem:
        return problem
    here = objects_at(obj)
    for modifier in found:
        material = modifier.target_material
        if material is None or material.grease_pencil is None:
            return Fault(f'The field Material of the modifier "{modifier.name}" is empty. Choose the material of the drawing there', here)
        color = _hex(material.grease_pencil.color)
        light = 0.3 * color[0] + 0.59 * color[1] + 0.11 * color[2]
        if max(color) < BLACK:
            return Fault('The lines are black. In the Material tab, click the color beside Base Color under Stroke and choose a dark color, such as 4A3B36', here)
        if light > PALE:
            return Fault("The lines are so light that nobody takes them for ink. Choose a darker color for Base Color under Stroke", here)
    return OK


# A comic panel


def _placed(context, points: numpy.ndarray) -> tuple[numpy.ndarray, numpy.ndarray]:
    """(where points are on the picture of the active camera, which of them are before it). 0 to 1 is the picture, from the lower left corner."""
    camera = context.scene.camera
    corners = numpy.array(camera.data.view_frame(scene=context.scene))
    low, high = corners[:, :2].min(axis=0), corners[:, :2].max(axis=0)
    turned = numpy.array(camera.matrix_world.normalized().inverted())
    seen = points @ turned[:3, :3].T + turned[:3, 3]
    ahead = -seen[:, 2] > max(camera.data.clip_start, 1e-4)
    far = numpy.where(ahead, seen[:, 2] / corners[0, 2], 1.0) if camera.data.type != "ORTHO" else numpy.ones(len(seen))
    return (seen[:, :2] / far[:, None] - low) / (high - low), ahead


def _filled_in(points: numpy.ndarray, closed: bool, pieces: int = 24) -> numpy.ndarray:
    """More points on a line: a straight one may have only its two ends."""
    ends = numpy.vstack([points, points[:1]]) if closed else points
    if len(ends) < 2:
        return ends
    steps = numpy.linspace(0, 1, pieces, endpoint=False)[None, :, None]
    return numpy.vstack([(ends[:-1, None] * (1 - steps) + ends[1:, None] * steps).reshape(-1, ends.shape[1]), ends[-1:]])


def _not_begun(context, obj) -> Fault | None:
    """A drawing is empty before its first keyframe, and nothing in the window says so."""
    frame = context.scene.frame_current
    begins = [key.frame_number for layer in obj.data.layers for key in layer.frames]
    if not begins or min(begins) <= frame:
        return None
    return Fault(f"This drawing begins in frame {min(begins)}, and you are in frame {frame}. Click it, choose Draw Mode, press Shift + I and draw a new one here", objects_at(obj))


def _on_the_picture(context, name: str):
    """(drawing, its lines now, None), or (None, None, what is wrong). There is a camera, and the drawing is in the render."""
    obj, problem = _drawing(context, name)
    if problem:
        return None, None, problem
    camera, problem = rules._active_camera(context)
    if not camera:
        return None, None, (False, problem)
    if problem := rules._why_not_rendered(context, obj):
        return None, None, Fault(problem, objects_at(obj))
    if early := _not_begun(context, obj):
        return None, None, early
    return obj, _ink(_shown_lines(context, obj)), None


def speed_lines(context, name: str, at_least: int, long: float) -> Result:
    """The picture must show this many lines of the drawing. Each is `long` times as long as the picture is high, or more."""
    obj, lines, problem = _on_the_picture(context, name)
    if problem:
        return problem
    render = context.scene.render
    wide = render.resolution_x * render.pixel_aspect_x / (render.resolution_y * render.pixel_aspect_y)
    short = 0
    counted = 0
    for line in lines:
        places, ahead = _placed(context, _filled_in(line.points, line.closed))
        inside = ahead & (places >= 0).all(axis=1) & (places <= 1).all(axis=1)
        if inside.sum() < 2:
            continue
        both = inside[1:] & inside[:-1]
        seen = float(numpy.linalg.norm(numpy.diff(places * (wide, 1), axis=0), axis=1)[both].sum())
        counted += seen >= long
        short += seen < long
    if counted >= at_least:
        return OK
    more = f". {short} more {'is' if short == 1 else 'are'} too short: a speed line is as long as {long:.0%} of the height of the picture or more" if short else ""
    return Fault(f"The picture shows {counted} long {'line' if counted == 1 else 'lines'} of this drawing, and it needs {at_least} or more{more}", objects_at(obj))


def panel_frame(context, name: str, reach: float, cover: float = 0.75) -> Result:
    """The drawing must have a line along each side of the picture, at most `reach` of its width or height away from the edge."""
    obj, lines, problem = _on_the_picture(context, name)
    if problem:
        return problem
    here = objects_at(obj)
    if not lines:
        return Fault("This drawing shows no line. Draw a box along the edge of the picture with the tool Box, and press Enter", here)
    found = [_placed(context, _filled_in(line.points, line.closed)) for line in lines]
    places = numpy.vstack([where[ahead] for where, ahead in found])
    places = places[(places >= 0).all(axis=1) & (places <= 1).all(axis=1)]
    for side, axis, end in (("left", 0, 0), ("right", 0, 1), ("lower", 1, 0), ("upper", 1, 1)):
        near = places[numpy.abs(places[:, axis] - end) <= reach]
        covered = len(set((near[:, 1 - axis] * 20).astype(int).clip(0, 19))) / 20
        if covered < cover:
            return Fault(f"The frame has no line along the {side} edge of the picture, or it is too far away from the edge. Look through the camera and draw it there", here)
    return OK


def flat_look(context, name: str) -> Result:
    """The render must show an object in flat colors: with Workbench and the light Flat, or with materials that take no soft light."""
    scene = context.scene
    if name not in scene.objects:
        return False, f'No object named "{name}" in this scene'
    if scene.render.engine == "BLENDER_WORKBENCH":
        look = scene.display.shading
        if look.light != "FLAT":
            return False, "Workbench still shades the bodies. In the Render tab, open Lighting and click Flat"
        if look.color_type not in {"MATERIAL", "TEXTURE", "VERTEX"}:
            return False, "All parts have one color now. In the Render tab, open Object Color and click Material"
        return OK
    obj = scene.objects[name]
    hard = {"EMISSION", "SHADERTORGB", "BSDF_TOON", "BACKGROUND"}
    for slot in obj.material_slots:
        nodes = slot.material.node_tree.nodes if slot.material and slot.material.node_tree else ()
        if not any(node.type in hard for node in nodes):
            return False, "The render has soft light and shade. In the Render tab, set Render Engine to Workbench, and click Flat under Lighting"
    return OK if obj.material_slots else (False, f'"{name}" has no material')


def other_moment(context, rig: str, seen: dict, count: int = 2, degrees: float = 25, posed: int = 4) -> Result:
    """The rig must have a pose, and not the one of the steps: `count` of the bones in `seen` are turned otherwise. `seen` has the turn of each bone there, as w, x, y, z."""
    bones = context.scene.objects.get(rig)
    if bones is None or bones.type != "ARMATURE":
        return False, f'There are no bones named "{rig}" in this scene. Load the starter file again'
    here = objects_at(bones)
    problem = rules.RULES["bones_posed"](context, rig, posed)
    if not problem[0]:
        return Fault(f"{problem[1]}. Choose a clip and a frame, or turn some bones in Pose Mode", here)
    other = 0
    for name, turn in seen.items():
        bone = bones.pose.bones.get(name)
        if bone is None:
            return Fault(f'There is no bone named "{name}"', here)
        now = numpy.array(bone.matrix_basis.to_quaternion())
        apart = 2 * numpy.degrees(numpy.arccos(min(1.0, abs(float(now @ numpy.array(turn))))))
        other += apart >= degrees
    if other >= count:
        return OK
    return Fault("This is still the blow of the steps. Choose another moment: another clip, another frame, or a pose of your own", here)


def panel_picture(context, long: int, widest: float) -> Result:
    """The picture must be at most `widest` times as wide as high, and a .png with that form lies beside the open file, `long` pixels or more along its longer side."""
    render = context.scene.render
    size = render.resolution_x * render.pixel_aspect_x, render.resolution_y * render.pixel_aspect_y
    form = size[0] / size[1]
    if form > widest * 1.01:
        return False, f"Resolution is {render.resolution_x} x {render.resolution_y}, so the picture is wider than it is high. In the Output tab, type 1080 and 1350"
    path = context.blend_data.filepath
    if not path:
        return False, rules._NEVER_SAVED
    folder = os.path.dirname(path)
    try:
        files = sorted(file for file in os.listdir(folder) if file.casefold().endswith(".png"))
    except OSError:
        return False, f'The folder "{os.path.basename(folder) or folder}" of this file is not there any more. Save the file again'
    say = ""
    for file in files:
        found = rules._png_size(os.path.join(folder, file))
        if not found or abs(found[0] / found[1] / form - 1) > 0.01:
            continue
        if max(found[:2]) >= long:
            return OK
        say = f'"{file}" is {found[0]} x {found[1]} pixels, and one side needs {long} or more'
    return False, say or "There is no rendered .png in this form beside the file yet. Press F12, then choose Image > Save As and save it in the folder of your .blend"


PENCIL_RULES = {
    "pencil_object": pencil_object,
    "pencil_layers": pencil_layers,
    "pencil_lines": pencil_lines,
    "pencil_fills": pencil_fills,
    "pencil_fill_inside": pencil_fill_inside,
    "pencil_flat": pencil_flat,
    "pencil_over": pencil_over,
    "pencil_frames": pencil_frames,
    "pencil_timing": pencil_timing,
    "pencil_grows": pencil_grows,
    "pencil_gone": pencil_gone,
    "pencil_thickness": pencil_thickness,
    "pencil_at": pencil_at,
    "lineart_from": lineart_from,
    "lineart_draws": lineart_draws,
    "lineart_kinds": lineart_kinds,
    "lineart_width": lineart_width,
    "lineart_ink": lineart_ink,
    "speed_lines": speed_lines,
    "panel_frame": panel_frame,
    "flat_look": flat_look,
    "other_moment": other_moment,
    "panel_picture": panel_picture,
}
rules.RULES |= PENCIL_RULES
