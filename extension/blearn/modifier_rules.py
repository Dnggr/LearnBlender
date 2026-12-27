"""The rules of level 11: models that a modifier makes of a simpler one.

The first ones are about a wall with a real thickness, as Solidify makes it from a thin sheet. They measure what is shown,
so it does not matter whether the modifier is still there, was applied, or was never used. A straight line goes from
each face into the wall and comes out on its other side: the way between is how thick the wall is there.
"""

from typing import NamedTuple

from mathutils import Vector
from mathutils.bvhtree import BVHTree

from . import rules
from .places import Fault, objects_at
from .press import kept
from .rules import OK, Result

# A way of less than this through a wall is no thickness, in meters. It is also how far a line starts under a face.
SKIN = 1e-4
# So many faces are measured of a dense mesh. They are spread over all of it.
MOST = 1500


class _Look(NamedTuple):
    """One line into the wall. `through` is how long it is in there, and `space` how far the next wall is behind that."""

    through: float | None
    space: float | None
    middle: bool
    area: float


class _Wall(NamedTuple):
    obj: object
    looks: list
    # Whether some edges have only one face.
    open: bool
    # The middle of each measured face with its area.
    middles: list

    @property
    def thick(self) -> float | None:
        """How thick most of the wall is, or None for a sheet."""
        found = sorted((look.through, look.area) for look in self.looks if look.middle and look.through)
        if sum(area for _through, area in found) < 0.3 * sum(look.area for look in self.looks if look.middle) or not found:
            return None
        return _from_below(found, 0.5)


def _from_below(found: list, share: float) -> float:
    """The length that this share of the area lies below, from sorted pairs of a length and its area."""
    left = share * sum(area for _length, area in found)
    for length, area in found:
        left -= area
        if left <= 0:
            return length
    return found[-1][0]


def _cm(length: float) -> str:
    return f"{length * 100:.1f}".rstrip("0").rstrip(".") + " cm"


@kept
def _tree(context, name: str) -> tuple:
    """What is shown of a mesh in the world: its points, its faces, a tree of them, whether it is open, and a failure."""
    with rules._open_shown(context, name) as (obj, bm, failure):
        if failure:
            return None, None, None, None, failure
        points = [obj.matrix_world @ vert.co for vert in bm.verts]
        faces = [[vert.index for vert in face.verts] for face in bm.faces]
        is_open = any(len(edge.link_faces) == 1 for edge in bm.edges)
    return points, faces, BVHTree.FromPolygons(points, faces), is_open, None


def _normal(corners: list) -> Vector:
    """The normal of a face by Newell's way, as long as the area is large."""
    total = Vector()
    for one, two in zip(corners, [*corners[1:], corners[0]]):
        total += one.cross(two) / 2
    return total


@kept
def _wall(context, name: str) -> tuple[_Wall | None, Result | None]:
    points, faces, tree, is_open, failure = _tree(context, name)
    if failure:
        return None, failure
    origin = points[faces[0][0]]
    sides = [_normal([points[vert] - origin for vert in face]) for face in faces]
    # A closed model that is inside out has a volume below zero. That is a mistake of its own.
    volume = sum((points[face[0]] - origin).dot(side) for face, side in zip(faces, sides))
    way = 1 if is_open or volume >= 0 else -1
    looks, middles = [], []
    for number in range(0, len(faces), max(1, len(faces) // MOST)):
        area = sides[number].length
        if area < 1e-9:
            continue
        into = -way * sides[number].normalized()
        corners = [points[vert] for vert in faces[number]]
        middle = sum(corners, Vector()) / len(corners)
        middles.append((middle, area))
        for place in (middle, *(middle.lerp(corner, 0.8) for corner in corners)):
            looks.append(_Look(*_look(tree, place, into, way), place is middle, area))
    if not looks:
        return None, (False, f'"{name}" has no faces with an area')
    return _Wall(context.scene.objects[name], looks, is_open, middles), None


def _look(tree: BVHTree, place: Vector, into: Vector, way: int) -> tuple[float | None, float | None]:
    out, normal, _face, far = tree.ray_cast(place + into * SKIN, into)
    # The line must come out of the wall. A face that looks towards it is the front of another one.
    if out is None or way * normal.dot(into) < 0.1:
        return None, None
    after = tree.ray_cast(out + into * SKIN, into)[3]
    return far + SKIN, None if after is None else after + SKIN


def _measured(context, name: str, high: float) -> tuple[_Wall | None, Result | None]:
    """The wall, or why there is none. An open sheet that goes around something has its other side far away."""
    wall, failure = _wall(context, name)
    if failure:
        return None, failure
    if wall.thick is None or (wall.open and wall.thick > high):
        return None, Fault(f'"{name}" is still a thin sheet without a thickness', objects_at(wall.obj))
    if _doubled(wall):
        return None, Fault(f'"{name}" has two walls, one on top of the other', objects_at(wall.obj))
    return wall, None


def _doubled(wall: _Wall, near: float = 0.025) -> bool:
    """Whether a second wall lies less than `near` behind the first one, or in the same place."""
    middles = [look for look in wall.looks if look.middle and look.through and look.through < 2.2 * wall.thick]
    double, seen = sum(look.area for look in middles if look.space and look.space < near), set()
    for middle, area in wall.middles:
        key = tuple(round(value, 4) for value in middle)
        double += area if key in seen else 0
        seen.add(key)
    return double > 0.2 * sum(look.area for look in middles)


def wall_thick(context, name: str, low: float, high: float) -> Result:
    """Most of the wall is from `low` to `high` meters thick, in the world."""
    wall, failure = _measured(context, name, high)
    if failure:
        return failure
    if low - 1e-4 <= wall.thick <= high + 1e-4:
        return OK
    scaled = [axis for axis in wall.obj.scale if abs(axis - 1) > 0.001]
    why = ". It has a scale of its own, and that changes the thickness too" if scaled else ""
    return Fault(f'The wall of "{name}" is {_cm(wall.thick)} thick, needs {_cm(low)} to {_cm(high)}{why}', objects_at(wall.obj))


def wall_even(context, name: str, high: float, share: float = 0.15) -> Result:
    """No part of the wall is thinner than the rest by more than this share. The narrow faces along its edges don't count."""
    wall, failure = _measured(context, name, high)
    if failure:
        return failure
    # A line from a rim, or from close to a corner, runs along the wall and not through it.
    found = sorted((look.through, look.area) for look in wall.looks if look.through and look.through < 2.2 * wall.thick)
    thin, thick = _from_below(found, 0.1), _from_below(found, 0.9)
    if thin >= (1 - share) * thick:
        return OK
    return Fault(f'The wall of "{name}" is {_cm(thick)} thick in some places and only {_cm(thin)} in others', objects_at(wall.obj))


def wall_single(context, name: str, high: float) -> Result:
    """There is one wall, not two with a gap between them or in one place. A wall can also be measured only then."""
    _wall_found, failure = _measured(context, name, high)
    return failure or OK


def wall_outside(context, name: str, other: str, slack: float = 0.004, share: float = 0.12) -> Result:
    """The wall lies on `other` and not in it. A small part of it may go in."""
    wall, failure = _wall(context, name)
    if failure:
        return failure
    _points, _faces, tree, _open, problem = _tree(context, other)
    if problem:
        return problem
    deep = [(_depth(tree, middle), area) for middle, area in wall.middles]
    inside = sum(area for depth, area in deep if depth > slack)
    if inside <= share * sum(area for _depth_of, area in deep):
        return OK
    return Fault(f'The wall of "{name}" goes {_cm(max(deep)[0])} into "{other}"', objects_at(wall.obj))


def _depth(tree: BVHTree, place: Vector) -> float:
    """How far a place is inside a closed model, or 0 outside of it."""
    near, _normal_there, _face, far = tree.find_nearest(place)
    if near is None or far < SKIN:
        return 0.0
    # The odd one out of three lines, because one of them can run exactly along an edge.
    votes = 0
    for way in (Vector((0.13, 0.31, 0.94)), Vector((-0.71, 0.29, -0.64)), Vector((0.37, -0.88, 0.3))):
        crossed, at, step = 0, place, way.normalized()
        while crossed < 60 and (hit := tree.ray_cast(at, step)[0]) is not None:
            crossed, at = crossed + 1, hit + step * 1e-5
        votes += crossed % 2
    return far if votes >= 2 else 0.0


def wall_around(context, name: str, other: str, part: str, lines: list, reach: float = 0.16) -> Result:
    """The model goes all the way around a part of `other`, such as a forearm.

    `lines` are the middle of that part, each as two places in the axes of `other`: one for the left and one for the
    right. `reach` is how far from it the model may be.
    """
    points, faces, tree, _open, failure = _tree(context, name)
    if failure:
        return failure
    if problem := rules.not_a_mesh(context, other):
        return False, problem
    obj, body = context.scene.objects[name], context.scene.objects[other]
    best = 0.0
    for line in lines:
        one, two = (body.matrix_world @ Vector(place) for place in line)
        along = (two - one).normalized()
        across = along.orthogonal().normalized()
        up = along.cross(across)
        ways = [across * a + up * b for a, b in ((1, 0), (0.87, 0.5), (0.5, 0.87), (0, 1), (-0.5, 0.87), (-0.87, 0.5), (-1, 0), (-0.87, -0.5), (-0.5, -0.87), (0, -1), (0.5, -0.87), (0.87, -0.5))]
        hits = [tree.ray_cast(one.lerp(two, share), way, reach)[0] is not None for share in (0.3, 0.5, 0.7) for way in ways]
        best = max(best, sum(hits) / len(hits))
    if best > 0.99:
        return OK
    if best < 0.05:
        return Fault(f'"{name}" is not around {part} of "{other}"', objects_at(obj))
    return Fault(f'"{name}" goes around only {best * 100:.0f}% of {part}', objects_at(obj))


MODIFIER_RULES = {
    "wall_thick": wall_thick,
    "wall_even": wall_even,
    "wall_single": wall_single,
    "wall_outside": wall_outside,
    "wall_around": wall_around,
}
rules.RULES |= MODIFIER_RULES
