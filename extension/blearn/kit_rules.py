"""The rules of level 9 about a modular kit: pieces with sizes on a grid that meet without a gap.

A piece is a mesh object, and its linked copies are the visible objects with the same mesh. A piece is measured as the
box round what is shown of it, because the pieces of a kit meet at their boxes: detail that goes inwards changes nothing.
"""

import itertools
import math
from typing import NamedTuple

from mathutils import Vector

from . import rules
from .places import Fault, objects_at
from .rules import OK, Result

# How far two pieces may be from each other and still touch, in meters.
TOUCH = 0.002
# A larger space than this between two pieces is meant to be there.
NEAR = 0.45


class _Piece(NamedTuple):
    obj: object
    low: Vector
    high: Vector
    # How far it is turned from the axes of the world, in degrees.
    turned: float


def _box(points) -> tuple[Vector, Vector]:
    """The lowest and the highest corner of the box round some points."""
    low, size = rules._box(points)
    return low, low + size


def _family(context, name: str) -> list:
    """The named object and every visible linked copy of it. The object must be a mesh."""
    obj = context.scene.objects[name]
    return [obj, *(other for other in rules._visible_meshes(context) if other != obj and other.data == obj.data)]


def _height(obj) -> float:
    """How high the mesh is along its own Z axis, without modifiers."""
    return (max(corner[2] for corner in obj.bound_box) - min(corner[2] for corner in obj.bound_box)) * abs(obj.scale.z)


def _with_own_mesh(context, obj) -> list:
    """The visible objects that look like this piece and have another mesh, as Shift + D makes them."""
    if len(obj.data.polygons) > 5000:
        return []
    # A pillar that lies down can have the shape of a low wall. It is another piece of the kit all the same.
    tall = _height(obj)
    return [other for other in rules._alike(context, obj.name) if other.data != obj.data and abs(_height(other) - tall) < 0.02]


def _own_box(context, name: str) -> tuple:
    """The lowest and the highest corner of what is shown of an object, in its own axes, and why it can't be measured."""
    with rules._open_shown(context, name) as (_obj, bm, failure):
        if failure:
            return None, None, failure
        low, high = _box([vert.co for vert in bm.verts if vert.link_faces])
        return low, high, None


def _piece(context, obj) -> tuple:
    """A piece as it stands in the world, and why it can't be measured."""
    low, high, problem = _own_box(context, obj.name)
    if problem:
        return None, problem
    corners = [obj.matrix_world @ Vector(corner) for corner in itertools.product(*zip(low, high))]
    ways = [Vector(column).normalized() for column in obj.matrix_world.to_3x3().col]
    turned = max(math.degrees(math.acos(min(1.0, max(abs(value) for value in way)))) for way in ways)
    return _Piece(obj, *_box(corners), turned), None


def _pieces(context, names: list[str]) -> tuple:
    """Every piece of the kit, and why one can't be measured. A copy that is not linked is one too: that is for kit_copies."""
    found = []
    for name in names:
        if problem := rules.not_a_mesh(context, name):
            return None, (False, problem)
        named = context.scene.objects[name]
        for obj in (*_family(context, name), *(obj for obj in _with_own_mesh(context, named) if obj.name not in names)):
            piece, problem = _piece(context, obj)
            if problem:
                return None, problem
            found.append(piece)
    return found, None


def _meters(value: float) -> str:
    """A length with the decimals that it has, down to a millimeter."""
    return f"{value:.3f}".rstrip("0").rstrip(".")


def _by(lengths) -> str:
    return " x ".join(_meters(length) for length in lengths) + " m"


def kit_size(context, name: str, size: list[float], tolerance: float = TOUCH) -> Result:
    """The piece has these lengths along X, Y and Z. It may lie along Y as well: the first two can change places."""
    low, high, problem = _own_box(context, name)
    if problem:
        return problem
    found = [length * abs(scale) for length, scale in zip(high - low, context.scene.objects[name].scale)]
    for wanted in (size, [size[1], size[0], size[2]]):
        if all(abs(one - other) <= tolerance + 1e-5 for one, other in zip(found, wanted)):
            return OK
    return False, f'"{name}" is {_by(found)}, needs {_by(size)}'


def kit_origin(context, name: str, tolerance: float = TOUCH) -> Result:
    """The origin is in one of the four bottom corners of the piece."""
    low, high, problem = _own_box(context, name)
    if problem:
        return problem
    scale = context.scene.objects[name].scale
    if (high - low).length * max(map(abs, scale)) < 1e-6:
        return False, f'"{name}" has no size'
    away = [min(abs(low[axis]), abs(high[axis])) * abs(scale[axis]) for axis in (0, 1)]
    up = low.z * scale.z
    if abs(up) <= tolerance + 1e-5 and max(away) <= tolerance + 1e-5:
        return OK
    if abs(up) > tolerance + 1e-5:
        return False, f'The origin of "{name}" is {_meters(abs(up))} m {"above" if up < 0 else "below"} its underside, needs a bottom corner'
    return False, f'The origin of "{name}" is at the height of its underside, but {_meters(max(away))} m away from the nearest corner'


def kit_scale(context, names: list[str], tolerance: float = 0.001) -> Result:
    """No piece and no copy has a scale of its own."""
    for name in names:
        if problem := rules.not_a_mesh(context, name):
            return False, problem
        for obj in _family(context, name):
            if any(abs(axis - 1) > tolerance for axis in obj.scale):
                return Fault(f'"{obj.name}" has the scale ({", ".join(_meters(axis) for axis in obj.scale)}), needs 1 along each axis', objects_at(obj))
    return OK


def kit_copies(context, name: str, count: int) -> Result:
    """The piece is there `count` times or more, and all of them share one mesh."""
    if problem := rules.not_a_mesh(context, name):
        return False, problem
    family = _family(context, name)
    if others := _with_own_mesh(context, family[0]):
        return Fault(f'"{others[0].name}" looks like "{name}", but it has a mesh of its own', objects_at(others[0]))
    if len(family) >= count:
        return OK
    hidden = [obj for obj in context.scene.objects if obj.type == "MESH" and obj.data == family[0].data and obj not in family]
    if hidden and len(hidden) + len(family) >= count:
        return False, f'"{hidden[0].name}" is hidden, so it does not count. Press Alt + H in Object Mode'
    there = "is there once" if len(family) == 1 else f"is there {len(family)} times"
    return False, f'"{name}" {there}, needs {count} with its linked copies'


def kit_detail(context, name: str) -> Result:
    """The piece is more than a plain box."""
    with rules._open_shown(context, name) as (_obj, bm, failure):
        if failure:
            return failure
        # Cuts across a flat side show nothing, so only the ways that the faces look and where they lie count.
        flat = {(*(round(value, 2) for value in face.normal), round(face.normal.dot(face.verts[0].co), 3)) for face in bm.faces}
    if len(flat) > 6:
        return OK
    return False, f'"{name}" is still a plain box'


def kit_on_grid(context, names: list[str], step: float, tolerance: float = TOUCH) -> Result:
    """Every piece stands straight, with a side on a line of the grid along each axis.

    One side is enough. A piece with a wrong size fails kit_size, and it is not wrong twice.
    """
    pieces, problem = _pieces(context, names)
    if problem:
        return problem
    for piece in pieces:
        if piece.turned > 0.1:
            return Fault(f'"{piece.obj.name}" is turned by {_meters(round(piece.turned, 1))}° from the grid, needs quarter turns', objects_at(piece.obj))
    for piece in pieces:
        for axis, letter in enumerate("XYZ"):
            off = min(abs(value - round(value / step) * step) for value in (piece.low[axis], piece.high[axis]))
            if off > tolerance + 1e-5:
                return Fault(f'"{piece.obj.name}" is {_meters(off)} m beside a line of the grid along {letter}', objects_at(piece.obj))
    return OK


def _shared(one: _Piece, other: _Piece) -> list[float]:
    """How much two boxes have in common along each axis. Below 0 it is the space between them."""
    return [min(a, b) - max(c, d) for a, b, c, d in zip(one.high, other.high, one.low, other.low)]


def kit_fits(context, names: list[str]) -> Result:
    """Every piece touches another one with a side. No two overlap, and no small gap is left between two sides."""
    pieces, problem = _pieces(context, names)
    if problem:
        return problem
    if len(pieces) < 2:
        return False, "There is only one piece, so nothing can meet"
    for piece in pieces:
        if piece.turned > 0.1:
            return Fault(f'"{piece.obj.name}" is turned by {_meters(round(piece.turned, 1))}° from the grid, so its sides can\'t meet another piece', objects_at(piece.obj))
    beside = {number: set() for number in range(len(pieces))}
    gap = None
    for (one, a), (other, b) in itertools.combinations(enumerate(pieces), 2):
        shared = _shared(a, b)
        both = objects_at(a.obj, b.obj)
        if min(shared) > TOUCH:
            if max(map(abs, (*(a.low - b.low), *(a.high - b.high)))) <= TOUCH:
                return Fault(f'"{a.obj.name}" and "{b.obj.name}" are in the same place', both)
            return Fault(f'"{a.obj.name}" and "{b.obj.name}" overlap by {_meters(min(shared))} m', both)
        least = min(range(3), key=lambda axis: shared[axis])
        if min(value for axis, value in enumerate(shared) if axis != least) <= TOUCH:
            continue  # They are not in front of each other, or only an edge touches.
        if shared[least] >= -TOUCH - 1e-5:
            beside[one].add(other)
            beside[other].add(one)
        elif -shared[least] < NEAR and gap is None:
            gap = Fault(f'There is a gap of {_meters(-shared[least])} m between "{a.obj.name}" and "{b.obj.name}"', both)
    if gap:
        return gap
    groups, left = [], set(beside)
    while left:
        group, stack = set(), [min(left)]
        while stack:
            if (number := stack.pop()) not in group:
                group.add(number)
                stack += beside[number]
        groups.append(group)
        left -= group
    if len(groups) == 1:
        return OK
    apart = min(groups, key=lambda group: (len(group), min(group)))
    alone = [pieces[number].obj for number in sorted(apart)]
    if len(alone) == 1:
        return Fault(f'"{alone[0].name}" touches no other piece with a side', objects_at(*alone))
    return Fault(f"The pieces are in {len(groups)} groups that do not touch each other", objects_at(*alone))


def kit_between(context, name: str, other: str, reach: float = 0.5) -> Result:
    """At both ends of every piece `name` stands a piece `other`. How well they meet is for kit_fits."""
    pieces, problem = _pieces(context, [name])
    ends, more = _pieces(context, [other])
    if problem or more:
        return problem or more
    for piece in pieces:
        along = 0 if piece.high.x - piece.low.x >= piece.high.y - piece.low.y else 1
        across = 1 - along
        for side in (piece.low[along], piece.high[along]):
            for end in ends:
                shared = _shared(piece, end)
                near = min(abs(end.low[along] - side), abs(end.high[along] - side)) <= reach
                if near and shared[across] > TOUCH and shared[2] > TOUCH and end.obj != piece.obj:
                    break
            else:
                return Fault(f'"{piece.obj.name}" has no "{other}" at one of its ends', objects_at(piece.obj))
    return OK


KIT_RULES = {
    "kit_size": kit_size,
    "kit_origin": kit_origin,
    "kit_scale": kit_scale,
    "kit_copies": kit_copies,
    "kit_detail": kit_detail,
    "kit_on_grid": kit_on_grid,
    "kit_fits": kit_fits,
    "kit_between": kit_between,
}
rules.RULES |= KIT_RULES
