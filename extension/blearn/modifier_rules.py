"""The rules of level 11: models that a modifier makes of a simpler one.

The first ones are about a wall with a real thickness, as Solidify makes it from a thin sheet. They measure what is shown,
so it does not matter whether the modifier is still there, was applied, or was never used. A straight line goes from
each face into the wall and comes out on its other side: the way between is how thick the wall is there.

Some are about a model in a lattice. They compare the mesh with the lattice in its old shape, and look at the bend
in what is shown: the middle of the model at some heights is the line that must bend.

Those that start with `limb` are about something long that stands on the floor and can bend as far as it likes, such as a
horn. It is cut at even distances along its own surface, counted from its foot, so it does not matter which way it goes.

Some are about a rough stone and a cage. A stone is rough when many of its edges point inwards. A cage is looked
at from its middle in many directions: a bar is in some of them, and nothing in the others.

The last ones are for the project of the level: a model of several parts in one collection.
"""

import heapq
import math
from statistics import median
from typing import NamedTuple

import bmesh
import numpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

from . import arena_rules, fbx_rules, rules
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


def _bound(context, name: str) -> tuple:
    """The model, the Lattice modifier that bends it, the lattice, and a failure."""
    if problem := rules.not_a_mesh(context, name):
        return None, None, None, (False, problem)
    obj = context.scene.objects[name]
    found = [modifier for modifier in obj.modifiers if modifier.type == "LATTICE"]
    if not found:
        return None, None, None, Fault(f'"{name}" has no Lattice modifier', objects_at(obj))
    modifier = next((modifier for modifier in found if modifier.object), None)
    if modifier is None:
        return None, None, None, Fault(f'The Lattice modifier of "{name}" has no lattice yet, because its field Object is empty', objects_at(obj))
    return obj, modifier, modifier.object, None


def lattice_bound(context, name: str) -> Result:
    """A Lattice modifier on the model follows a lattice, is on, and works with at least half of its Strength."""
    obj, modifier, _cage, failure = _bound(context, name)
    if failure:
        return failure
    if not modifier.show_viewport:
        return Fault(f'The Lattice modifier of "{name}" is turned off in the viewport', objects_at(obj))
    if modifier.strength < 0.5:
        return Fault(f"Strength of the Lattice modifier is {modifier.strength:.2f}, so the lattice hardly bends the model", objects_at(obj))
    return OK


def lattice_fits(context, name: str, slack: float = 0.02, most: float = 2.0) -> Result:
    """The lattice in its old shape has the mesh inside it, and is at most `most` times as large in each direction."""
    obj, _modifier, cage, failure = _bound(context, name)
    if failure:
        return failure
    with rules._open_mesh(context, name) as (_obj, bm, problem):
        if problem:
            return problem
        into = cage.matrix_world.inverted_safe() @ obj.matrix_world
        points = [into @ vert.co for vert in bm.verts]
    rest = _old_shape(cage)
    out, side, large = 0.0, "", False
    for axis in range(3):
        low, high = (pick(point[axis] for point in rest) for pick in (min, max))
        first, last = (pick(point[axis] for point in points) for pick in (min, max))
        way = cage.matrix_world.col[axis].to_3d()
        size = way.length
        if last - first > 1e-6 and high - low > most * (last - first):
            large = True
        for over, sign in ((low - first, -1), (last - high, 1)):
            if over * size > max(slack, 0.01 * (high - low) * size, out):
                out, side = over * size, _side_of(way * sign)
    if out:
        return Fault(f'"{name}" sticks out of the lattice by {_cm(out)} at {side}', objects_at(cage))
    if large:
        return Fault(f'The lattice is more than {most:g} times as large as "{name}", so its points are too far from the model', objects_at(cage))
    return OK


def _old_shape(cage) -> list:
    """Where the points of a lattice were before anybody moved them, in its own space."""
    data = cage.data
    if cage.mode != "EDIT":
        return [point.co.copy() for point in data.points]
    # In its Edit Mode Blender works `co` out from the wrong list, and it is any number. Every lattice is a cube of 1 m at first,
    # and more points don't change that. Only Make Regular does, and that is seen again in Object Mode.
    sizes = [0.0 if count == 1 else 0.5 for count in (data.points_u, data.points_v, data.points_w)]
    return [Vector((x * sizes[0], y * sizes[1], z * sizes[2])) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]


def _side_of(way: Vector) -> str:
    axis = max(range(3), key=lambda axis: abs(way[axis]))
    return (("the right side", "the left side"), ("the back", "the front"), ("the top", "the bottom"))[axis][way[axis] < 0]


def loops_for_bend(context, name: str, parts: int) -> Result:
    """No face of the model reaches over more than one of `parts` equal parts of its height, so it can follow a bend."""
    points, faces, _tree_of, _open, failure = _tree(context, name)
    if failure:
        return failure
    low, high = _heights(points)
    longest = max(max(points[vert].z for vert in face) - min(points[vert].z for vert in face) for face in faces)
    if longest <= 1.3 * (high - low) / parts:
        return OK
    return Fault(f'Some faces of "{name}" are {_cm(longest)} high without a loop in between, so they stay straight', objects_at(context.scene.objects[name]))


def _heights(points: list) -> tuple[float, float]:
    return min(point.z for point in points), max(point.z for point in points)


@kept
def _spine(context, name: str) -> tuple[list, Result | None]:
    """The middle of what is shown at 9 heights, each with how wide the model is there. The top may be tilted, so it is left out."""
    points, faces, _tree_of, _open, failure = _tree(context, name)
    if failure:
        return [], failure
    low, high = _heights(points)
    if high - low < 1e-4:
        return [], Fault(f'"{name}" is flat', objects_at(context.scene.objects[name]))
    edges = {tuple(sorted(pair)) for face in faces for pair in zip(face, [*face[1:], face[0]])}
    line = []
    for number in range(9):
        height = low + (high - low) * (0.04 + 0.1 * number)
        cut = []
        for one, two in edges:
            a, b = points[one], points[two]
            if (a.z - height) * (b.z - height) < 0:
                cut.append(a.lerp(b, (height - a.z) / (b.z - a.z)))
        if not cut:
            return [], Fault(f'"{name}" has a gap in it', objects_at(context.scene.objects[name]))
        sides = [(min(point[axis] for point in cut), max(point[axis] for point in cut)) for axis in range(2)]
        line.append((Vector((sum(sides[0]) / 2, sum(sides[1]) / 2, height)), max(end - start for start, end in sides)))
    return line, None


def model_bent(context, name: str, share: float = 0.03) -> Result:
    """The middle of the model leaves the straight line from its foot to its top by this share of its height."""
    line, failure = _spine(context, name)
    if failure:
        return failure
    foot, top = line[0][0], line[-1][0]
    along = (top - foot).normalized()
    away = max((middle - foot).cross(along).length for middle, _wide in line)
    if away >= share * (top - foot).length:
        return OK
    obj = context.scene.objects[name]
    if obj.mode == "EDIT" and any(modifier.type == "LATTICE" and not modifier.show_in_editmode for modifier in obj.modifiers):
        return Fault(f'In its Edit Mode "{name}" is shown without the bend. Press Tab over the viewport and check again', objects_at(obj))
    leans = (top - foot).to_2d().length > 0.05 * (top - foot).length
    return Fault(f'"{name}" {"leans, but it is still straight" if leans else "is still straight"}: it bends by {_cm(away)}, and needs {_cm(share * (top - foot).length)}', objects_at(context.scene.objects[name]))


def bend_soft(context, name: str, steepest: float = 40.0, thinnest: float = 0.35) -> Result:
    """The model has no kink and no squashed place: the line of its middle turns by at most `steepest` degrees from one height to the next, and no height is thinner than this share of the usual width."""
    line, failure = _spine(context, name)
    if failure:
        return failure
    place = objects_at(context.scene.objects[name])
    ways = [two[0] - one[0] for one, two in zip(line, line[1:])]
    turn = max(one.angle(two) for one, two in zip(ways, ways[1:]))
    if turn > steepest * math.pi / 180:
        return Fault(f'"{name}" has a sharp kink of {turn * 180 / math.pi:.0f} degrees', place)
    if max(way.angle(Vector((0, 0, 1))) for way in ways) > 65 * math.pi / 180:
        return Fault(f'A part of "{name}" is bent so far that it lies almost flat', place)
    usual = median(wide for _middle, wide in line)
    if min(wide for _middle, wide in line) < thinnest * usual:
        return Fault(f'A part of "{name}" is squashed to less than {thinnest * 100:.0f}% of its usual width', place)
    return OK


def foot_flat(context, name: str, tolerance: float = 0.02) -> Result:
    """The lowest part of what is shown is on Z 0, and lies flat there with at least 60% of the width of the model above it."""
    points, _faces, _tree_of, _open, failure = _tree(context, name)
    if failure:
        return failure
    line, failure = _spine(context, name)
    if failure:
        return failure
    place, low = objects_at(context.scene.objects[name]), _heights(points)[0]
    if abs(low) > tolerance:
        return Fault(f'"{name}" {"floats" if low > 0 else "is in the ground"}: its lowest point is {_cm(abs(low))} {"above" if low > 0 else "below"} the floor', place)
    foot = [point for point in points if point.z < low + tolerance]
    wide = max(max(point[axis] for point in foot) - min(point[axis] for point in foot) for axis in range(2))
    if wide < 0.6 * line[0][1]:
        return Fault(f'"{name}" touches the floor with only a small part of its foot, so the foot is tilted or round', place)
    return OK


class _Cut(NamedTuple):
    """Where a limb is cut: the middle, and how thick it is there."""

    middle: Vector
    thick: float


def _ways(points: list, faces: list, start: set) -> list[float]:
    """How far each point is from the nearest one of `start`, along the edges. What is not joined to them is endlessly far."""
    beside: list[set] = [set() for _point in points]
    for face in faces:
        for one, two in zip(face, [*face[1:], face[0]]):
            beside[one].add(two)
            beside[two].add(one)
    far = [math.inf] * len(points)
    queue = [(0.0, vert) for vert in start]
    for vert in start:
        far[vert] = 0.0
    while queue:
        way, vert = heapq.heappop(queue)
        if way > far[vert]:
            continue
        for other in beside[vert]:
            longer = way + (points[other] - points[vert]).length
            if longer < far[other]:
                far[other] = longer
                heapq.heappush(queue, (longer, other))
    return far


def _foot(points: list, faces: list, low: set) -> set:
    """The widest patch of the points that touch the floor. The tip of a limb that bends down again can touch it too."""
    patch = {vert: vert for vert in low}

    def home(vert):
        while patch[vert] != vert:
            vert = patch[vert]
        return vert

    for face in faces:
        touching = [vert for vert in face if vert in low]
        for vert in touching[1:]:
            patch[home(vert)] = home(touching[0])
    patches: dict[int, set] = {}
    for vert in low:
        patches.setdefault(home(vert), set()).add(vert)

    def wide(verts):
        return max((points[one] - points[two]).length for one in list(verts)[:1] for two in verts)

    return max(patches.values(), key=wide)


def _cuts(points: list, faces: list, far: list[float], back: list[float]) -> tuple[list[_Cut], dict]:
    """The cuts at 5, 15, 25 ... 95% of the way from the foot to the tip, and the share of the way at each point."""
    share = {vert: far[vert] / ((far[vert] + back[vert]) or 1) for face in faces for vert in face}
    edges = {tuple(sorted(pair)) for face in faces for pair in zip(face, [*face[1:], face[0]])}
    cuts = []
    for number in range(10):
        at = 0.05 + 0.1 * number
        cut = []
        for one, two in edges:
            if share[one] > share[two]:
                one, two = two, one
            if share[one] < at <= share[two]:
                cut.append(points[one].lerp(points[two], (at - share[one]) / (share[two] - share[one])))
        middle = sum(cut, Vector()) / len(cut)
        cuts.append(_Cut(middle, 2 * sum((point - middle).length for point in cut) / len(cut)))
    return cuts, share


@kept
def _limb(context, name: str) -> tuple[list[_Cut], float, float, Result | None]:
    """The cuts at 5, 15, 25 ... 95% of a limb, how long it is, the longest part of it without a loop, and a failure."""
    points, faces, _tree_of, _open, failure = _tree(context, name)
    if failure:
        return [], 0, 0, failure
    place = objects_at(context.scene.objects[name])
    low = _heights(points)[0]
    used = {vert for face in faces for vert in face}
    foot = _foot(points, faces, {vert for vert in used if points[vert].z < low + 0.01})
    far = _ways(points, faces, foot)
    reached = [far[vert] for vert in used if far[vert] < math.inf]
    if len(reached) < len(used):
        return [], 0, 0, Fault(f'"{name}" has parts that are not joined', place)
    long = max(reached)
    if long < 0.02:
        return [], 0, 0, Fault(f'"{name}" is flat', place)
    # On the inside of a bend the way from the foot is shorter, and so is the way on to the tip. The share of the two
    # together is the same all around, so a cut at one share goes straight across.
    tip = max(used, key=lambda vert: far[vert])
    # The end can be a flat face. All of it is the tip, and not only the point that is farthest from the foot. Which way
    # the end looks gets clearer each time.
    first = points[next(iter(foot))]
    wide = max((points[vert] - first).length for vert in foot)
    end = {vert for vert in used if far[vert] > 0.6 * long and (points[vert] - points[tip]).length <= wide}
    for _time in range(3):
        cuts, _share = _cuts(points, faces, far, _ways(points, faces, end))
        before, last = ((cuts[at].middle - cuts[at - 1].middle).normalized() for at in (-2, -1))
        ahead = (2 * last - before).normalized()  # it goes on bending up to its end
        end = {tip} | {vert for vert in used if far[vert] > 0.6 * long and (points[vert] - points[tip]).dot(ahead) > -0.03 * long}
    cuts, share = _cuts(points, faces, far, _ways(points, faces, end))
    levels = sorted({0.0, 1.0, *share.values()})
    step = max(high - low for low, high in zip(levels, levels[1:]))
    return cuts, long, step, None


def limb_slim(context, name: str, times: float = 3.0) -> Result:
    """The limb is at least so many times as long as its foot is thick."""
    cuts, long, _step, failure = _limb(context, name)
    if failure:
        return failure
    if long >= times * cuts[0].thick:
        return OK
    return Fault(f'"{name}" is only {long / max(cuts[0].thick, 1e-6):.1f} times as long as its foot is thick', objects_at(context.scene.objects[name]))


def limb_tapers(context, name: str, share: float = 0.5) -> Result:
    """It gets thinner from the foot to the tip. Near the tip it has at most this share of the thickness of its foot."""
    cuts, _long, _step, failure = _limb(context, name)
    if failure:
        return failure
    place, foot, tip = objects_at(context.scene.objects[name]), cuts[0].thick, cuts[-1].thick
    if tip > share * foot:
        return Fault(f'The tip of "{name}" is {_cm(tip)} thick and its foot {_cm(foot)}, so it hardly gets thinner', place)
    if any(after.thick > 1.2 * min(before.thick for before in cuts[:number]) for number, after in enumerate(cuts) if number):
        return Fault(f'"{name}" gets thicker again on its way to the tip', place)
    return OK


def limb_bends(context, name: str, low: float, high: float) -> Result:
    """From the foot to the tip it turns by `low` to `high` degrees, all to one side."""
    cuts, _long, _step, failure = _limb(context, name)
    if failure:
        return failure
    ways = [after.middle - before.middle for before, after in zip(cuts, cuts[1:])]
    place = objects_at(context.scene.objects[name])
    if any(way.length < 1e-6 for way in ways):
        return Fault(f'"{name}" is squashed at one place', place)
    turns = [one.angle(two) for one, two in zip(ways, ways[1:])]
    around = [one.cross(two) for one, two in zip(ways, ways[1:])]
    whole = sum(around, Vector())
    # The cuts see only 80% of the way.
    turn = math.degrees(sum(angle if axis.dot(whole) >= 0 else -angle for angle, axis in zip(turns, around))) / 0.8
    if turn < low:
        return Fault(f'"{name}" bends by only {turn:.0f} degrees' if turn > 5 else f'"{name}" is still straight', place)
    if turn > high:
        return Fault(f'"{name}" bends by {turn:.0f} degrees, which is too far', place)
    return OK


def limb_smooth(context, name: str, parts: int = 6, sharpest: float = 50.0) -> Result:
    """It has at least so many parts with loops between them, and no kink."""
    cuts, _long, step, failure = _limb(context, name)
    if failure:
        return failure
    place = objects_at(context.scene.objects[name])
    if step > 1.2 / parts:
        return Fault(f'A part of "{name}" is {step * 100:.0f}% of its length without a loop in between, so it can\'t bend there', place)
    ways = [after.middle - before.middle for before, after in zip(cuts, cuts[1:])]
    kink = max((math.degrees(one.angle(two, 0)) for one, two in zip(ways, ways[1:])), default=0)
    if kink > sharpest:
        return Fault(f'"{name}" has a sharp kink of {kink:.0f} degrees', place)
    return OK


# Evenly spread directions, by the angle that puts the seeds in a sunflower.
_AROUND = [
    Vector((math.sqrt(1 - z * z) * math.cos(turn), math.sqrt(1 - z * z) * math.sin(turn), z))
    for number in range(400)
    for z, turn in [(1 - (2 * number + 1) / 400, number * math.pi * (3 - math.sqrt(5)))]
]


def _without_it(obj, kind: str, title: str) -> Fault | None:
    """In Edit Mode most modifiers don't show, and then nothing else is worth saying."""
    if obj.mode == "EDIT" and any(modifier.type == kind and not modifier.show_in_editmode for modifier in obj.modifiers):
        return Fault(f'In its Edit Mode "{obj.name}" is shown without {title}. Press Tab over the viewport and check again', objects_at(obj))
    return None


def _depths(points: list, around: list) -> numpy.ndarray | None:
    """How deep each point is under the tightest shape without dents that goes around the points of `around`. Outside it is below zero. None when that shape is flat."""
    spread = numpy.array(around) - numpy.mean(around, axis=0)
    if numpy.linalg.svd(spread, compute_uv=False)[-1] < 1e-5 * math.sqrt(len(spread)):
        return None
    bm = bmesh.new()
    try:
        for point in around:
            bm.verts.new(point)
        bmesh.ops.convex_hull(bm, input=bm.verts)
        # A face as thin as a hair doesn't know where it looks. It lies in the plane of its neighbors.
        faces = [face for face in bm.faces if face.calc_area() > 1e-4 * max(edge.calc_length() for edge in face.edges) ** 2]
        if len(faces) < 4:
            return None
        middle = sum((face.calc_center_median() for face in faces), Vector()) / len(faces)
        places, ways = [], []
        for face in faces:
            place, out = face.calc_center_median(), face.normal.copy()
            places.append(place)
            ways.append(out if out.dot(place - middle) >= 0 else -out)
    finally:
        bm.free()
    ways = numpy.array(ways)
    levels = (numpy.array(places) * ways).sum(axis=1)
    deep = [(levels - numpy.array(part) @ ways.T).min(axis=1) for part in (points[at : at + 2000] for at in range(0, len(points), 2000))]
    return numpy.concatenate(deep)


def rock_rough(context, name: str, share: float = 0.1, deep: float = 0.025, least: int = 100) -> Result:
    """The surface has bumps and dents, as Displace makes them.

    At least this share of the length of all edges points inwards, and the deepest dent is at least this share of the
    size of the model. A ball, a box and a ball that is only pressed crooked have no edge that points inwards.
    """
    with rules._open_shown(context, name) as (obj, bm, failure):
        if failure:
            return failure
        triangles = rules._triangles(bm)
        places = [obj.matrix_world @ vert.co for vert in bm.verts if vert.link_faces]
        flip = -1 if obj.matrix_world.determinant() < 0 else 1
        inwards = total = 0.0
        for edge in bm.edges:
            if len(edge.link_faces) != 2:
                continue
            length = (obj.matrix_world.to_3x3() @ (edge.verts[1].co - edge.verts[0].co)).length
            total += length
            if edge.calc_face_angle_signed(0) * flip < -math.radians(8):
                inwards += length
    place = objects_at(obj)
    if hidden := _without_it(obj, "DISPLACE", "Displace"):
        return hidden
    if not places:
        return False, f'"{name}" has no faces'
    if triangles < least:
        return Fault(f'"{name}" has only {triangles} triangles, too few to show bumps', place)
    size = max(max(point[axis] for point in places) - min(point[axis] for point in places) for axis in range(3))
    deeps = _depths(places, places)
    if deeps is None:
        return Fault(f'"{name}" is flat', place)
    dent = float(deeps.max())
    if total and inwards >= share * total and dent >= deep * size:
        return OK
    if inwards < 0.01 * total:
        return Fault(f'"{name}" is smooth: it has no dents', place)
    return Fault(f'"{name}" is hardly rough: its deepest dent is {_cm(max(dent, 0))}', place)


def _middle(points: list) -> Vector:
    return Vector([(min(point[axis] for point in points) + max(point[axis] for point in points)) / 2 for axis in range(3)])


def _free(points: list, tree: BVHTree) -> float:
    """In which share of all directions nothing is in the way, seen from the middle."""
    middle = _middle(points)
    return sum(tree.ray_cast(middle, way)[0] is None for way in _AROUND) / len(_AROUND)


def cage_open(context, name: str, share: float = 0.35) -> Result:
    """From its middle one looks out between the bars: at least this share of all directions is free, but not every one."""
    points, _faces, tree, _open, failure = _tree(context, name)
    if failure:
        return failure
    obj = context.scene.objects[name]
    if hidden := _without_it(obj, "WIREFRAME", "Wireframe"):
        return hidden
    free = _free(points, tree)
    if free == 1:
        return Fault(f'"{name}" has no bars around its middle', objects_at(obj))
    if free < 0.03:
        return Fault(f'"{name}" is closed on all sides, so nobody can look in', objects_at(obj))
    if free < share:
        return Fault(f'Only {free * 100:.0f}% of "{name}" is open, needs {share * 100:.0f}%', objects_at(obj))
    return OK


def cage_bars(context, name: str, low: float, high: float) -> Result:
    """Most bars are from `low` to `high` meters thick, in the world.

    It is measured from one face to the opposite one. A bar of Wireframe stands on its corner, and its Thickness goes
    from corner to corner, so it is 0.7 times as thick here.
    """
    wall, failure = _wall(context, name)
    if failure:
        return failure
    if hidden := _without_it(wall.obj, "WIREFRAME", "Wireframe"):
        return hidden
    place = objects_at(wall.obj)
    if wall.thick is None:
        return Fault(f'"{name}" is made of thin sheets, not of bars', place)
    points, _faces, tree, _open, _failure = _tree(context, name)
    if _free(points, tree) < 0.03:
        return Fault(f'"{name}" has no bars yet', place)
    if low <= wall.thick <= high:
        return OK
    return Fault(f'The bars of "{name}" are too {"thin" if wall.thick < low else "thick"}: {_cm(wall.thick)} from one face to the other', place)


_SIDES = (("right", Vector((1, 0, 0))), ("left", Vector((-1, 0, 0))), ("back", Vector((0, 1, 0))), ("front", Vector((0, -1, 0))), ("top", Vector((0, 0, 1))), ("bottom", Vector((0, 0, -1))))


def cage_holds(context, name: str, other: str) -> Result:
    """The model is inside the cage `other`, touches no bar, and is wider than each gap that it could fall through."""
    points, _faces, tree, _open, failure = _tree(context, name)
    if failure:
        return failure
    bars, sides, cage, _open, failure = _tree(context, other)
    if failure:
        return failure
    obj, around = context.scene.objects[name], context.scene.objects[other]
    if hidden := _without_it(around, "WIREFRAME", "Wireframe"):
        return hidden
    both = objects_at(obj, around)
    deeps = _depths([*points, _middle(points)], bars)
    if deeps is None:
        return Fault(f'"{other}" is flat, so nothing can be in it', objects_at(around))
    if (out := -float(deeps.min())) > 0:
        return Fault(f'"{name}" is outside of "{other}"' if deeps[-1] < 0 else f'"{name}" sticks out of "{other}" by {_cm(out)}', both)
    if tree.overlap(cage):
        return Fault(f'"{name}" touches the bars of "{other}"', both)
    # It leaves the middle of the model in a straight line. Points along all edges of the bars stand for the bars.
    corners = numpy.array(points)
    ways = numpy.array(_AROUND)
    across = corners @ ways.T
    thin = float((across.max(axis=0) - across.min(axis=0)).min()) / 2
    if thin < 1e-5:
        return Fault(f'"{name}" is flat', objects_at(obj))
    places = numpy.array(bars)
    ends = numpy.array(sorted({tuple(sorted(pair)) for face in sides for pair in zip(face, [*face[1:], face[0]])}))
    ends = ends[:: len(ends) // 10000 + 1]
    one, two = places[ends[:, 0]], places[ends[:, 1]]
    # At most about 20000 places, so that a very dense cage answers too.
    steps = min(max(2, math.ceil(float(numpy.linalg.norm(two - one, axis=1).max()) / (thin / 2))), max(2, 20000 // len(ends)))
    along = numpy.linspace(0, 1, steps)[:, None, None]
    spots = (one[None] * (1 - along) + two[None] * along).reshape(-1, 3) - corners.mean(axis=0)
    far = (spots**2).sum(axis=1)
    for way in ways:
        ahead = spots @ way
        before = ahead > 0
        if not before.any() or math.sqrt(max(0.0, float((far[before] - ahead[before] ** 2).min()))) > 0.9 * thin:
            side = max(_SIDES, key=lambda side: side[1].dot(Vector(way)))[0]
            return Fault(f'"{name}" can fall out of "{other}": a gap at the {side} is wider than the stone', both)
    return OK


def _tips(points: list, faces: list, far: list[float], long: float) -> list[tuple[int, set]]:
    """The ends of a limb with branches: the point that is farthest out in each, and all the points of that branch.

    It counts the points down from the farthest one. Where a branch meets a larger one it is an end of its own if it is
    long enough, which is a tenth of the whole limb.
    """
    beside: dict[int, set] = {}
    for face in faces:
        for one, two in zip(face, [*face[1:], face[0]]):
            beside.setdefault(one, set()).add(two)
            beside.setdefault(two, set()).add(one)
    owner, parts, tips = {}, {}, []
    for vert in sorted(beside, key=lambda vert: -far[vert]):
        near = sorted({owner[other] for other in beside[vert] if other in owner}, key=lambda top: -far[top])
        top = near[0] if near else vert
        for other in near[1:]:
            if far[other] - far[vert] > 0.1 * long:
                tips.append((other, set(parts[other])))
            for part in parts[other]:
                owner[part] = top
            parts[top] |= parts.pop(other)
        owner[vert] = top
        parts.setdefault(top, set()).add(vert)
    return tips + list(parts.items())


@kept
def _branches(context, name: str) -> tuple[list[float], float, Result | None]:
    """How thick each end of a limb with branches is, how thick its foot is, and a failure."""
    points, faces, _tree_of, _open, failure = _tree(context, name)
    if failure:
        return [], 0, failure
    place = objects_at(context.scene.objects[name])
    used = {vert for face in faces for vert in face}
    low = _heights([points[vert] for vert in used])[0]
    foot = _foot(points, faces, {vert for vert in used if points[vert].z < low + 0.01})
    far = _ways(points, faces, foot)
    if any(far[vert] == math.inf for vert in used):
        return [], 0, Fault(f'"{name}" has parts that are not joined', place)
    long = max(far[vert] for vert in used)
    if long < 0.02:
        return [], 0, Fault(f'"{name}" is flat', place)

    edges = {tuple(sorted(pair, key=lambda vert: far[vert])) for face in faces for pair in zip(face, [*face[1:], face[0]])}

    def thick(at: float, branch=None) -> float:
        cut = [points[one].lerp(points[two], (at - far[one]) / (far[two] - far[one])) for one, two in edges if far[one] < at <= far[two] and (branch is None or two in branch)]
        middle = sum(cut, Vector()) / len(cut)
        return 2 * sum((point - middle).length for point in cut) / len(cut)

    ends = [thick(far[top] - 0.03 * long, branch) for top, branch in _tips(points, faces, far, long)]
    return ends, thick(0.08 * long), None


def limb_tips(context, name: str, count: int = 3) -> Result:
    """It has at least so many ends besides its foot."""
    ends, _foot_thick, failure = _branches(context, name)
    if failure:
        return failure
    if len(ends) >= count:
        return OK
    return Fault(f'"{name}" has {len(ends)} {"end" if len(ends) == 1 else "ends"}, needs at least {count}', objects_at(context.scene.objects[name]))


def limb_tips_thin(context, name: str, share: float = 0.75) -> Result:
    """Each end is thinner than the foot."""
    ends, foot, failure = _branches(context, name)
    if failure:
        return failure
    worst = max(ends)
    if worst <= share * foot:
        return OK
    return Fault(f'An end of "{name}" is {_cm(worst)} thick and its foot {_cm(foot)}', objects_at(context.scene.objects[name]))


@kept
def _coil(context, name: str) -> tuple[int, bool, Vector, Result | None]:
    """How many turns a coil has, whether its wire is closed all around, a place on its axis, and a failure.

    Four half planes that start at the axis cut the coil. Each turn is one piece of such a cut. The axis is one of the
    object's own, through its origin or through its middle.
    """
    points, faces, _tree_of, _open, failure = _tree(context, name)
    if failure:
        return 0, False, Vector(), failure
    obj = context.scene.objects[name]
    best = (0, False, obj.matrix_world.translation)
    middle = Vector([(min(point[axis] for point in points) + max(point[axis] for point in points)) / 2 for axis in range(3)])
    turned = obj.matrix_world.to_3x3().normalized()
    for center in (obj.matrix_world.translation, middle):
        for axis in (2, 0, 1):
            along = [turned.col[(axis + number) % 3] for number in (1, 2)]
            flat = [((point - center).dot(along[0]), (point - center).dot(along[1])) for point in points]
            cuts = [_cut_pieces(flat, faces, math.radians(angle)) for angle in (20, 110, 200, 290)]
            found = min(len(cut) for cut in cuts), all(all(cut) for cut in cuts), center
            # A ring lies across the other two axes, where a cut runs along its wire and is not closed.
            best = max(best, found, key=lambda one: (one[1] and one[0] > 0, one[0]))
            if best[0] >= 3 and best[1]:
                return *best, None
    return *best, None


def _cut_pieces(flat: list, faces: list, angle: float) -> list[bool]:
    """The separate pieces in which a half plane from the axis cuts the faces, and whether each is a closed ring."""
    across, along = math.cos(angle), math.sin(angle)
    side = [x * along - y * across for x, y in flat]
    out = [x * across + y * along for x, y in flat]
    joined: dict[tuple, list] = {}
    for face in faces:
        cut = []
        for one, two in zip(face, [*face[1:], face[0]]):
            if (side[one] > 0) != (side[two] > 0):
                share = side[one] / (side[one] - side[two])
                if out[one] + share * (out[two] - out[one]) > 0:
                    cut.append((min(one, two), max(one, two)))
        if len(cut) == 2:
            joined.setdefault(cut[0], []).append(cut[1])
            joined.setdefault(cut[1], []).append(cut[0])
    pieces, seen = [], set()
    for start in joined:
        if start in seen:
            continue
        seen.add(start)
        stack, closed = [start], True
        while stack:
            edge = stack.pop()
            closed = closed and len(joined[edge]) == 2
            for other in joined[edge]:
                if other not in seen:
                    seen.add(other)
                    stack.append(other)
        pieces.append(closed)
    return pieces


def coil_turns(context, name: str, count: int = 3) -> Result:
    """It winds around an axis at least so many times."""
    turns, _closed, _center, failure = _coil(context, name)
    if failure:
        return failure
    if turns >= count:
        return OK
    place = objects_at(context.scene.objects[name])
    if not turns:
        return Fault(f'"{name}" does not wind around its middle', place)
    return Fault(f'"{name}" goes around {"once" if turns == 1 else f"{turns} times"}, needs at least {count} turns', place)


def coil_closed(context, name: str) -> Result:
    """Its wire is a closed shape all around, and no ribbon."""
    turns, closed, _center, failure = _coil(context, name)
    if failure:
        return failure
    if not turns:
        return Fault(f'"{name}" does not wind around its middle', objects_at(context.scene.objects[name]))
    if closed:
        return OK
    return Fault(f'"{name}" is a ribbon without a thickness', objects_at(context.scene.objects[name]))


def coil_outward(context, name: str) -> Result:
    """The faces of its wire look outward. The wire of a coil is open at both ends, so `faces_outward` can't tell.

    Both ends lie in a plane through the axis. Seen from the axis they enclose nothing, and the volume is right without them.
    """
    points, faces, _tree_of, _open, failure = _tree(context, name)
    if failure:
        return failure
    turns, closed, center, failure = _coil(context, name)
    if failure:
        return failure
    if not (turns and closed):
        return OK  # the other rules say what is wrong
    volume = 0.0
    for face in faces:
        first, *rest = (points[vert] - center for vert in face)
        volume += sum(first.dot(one.cross(two)) for one, two in zip(rest, rest[1:]))
    if volume > 0:
        return OK
    return Fault(f'The faces of "{name}" look inward', objects_at(context.scene.objects[name]))


# The modifiers that this level teaches, as Blender writes them.
TAUGHT = {"SOLIDIFY": "Solidify", "LATTICE": "Lattice", "SIMPLE_DEFORM": "Simple Deform", "SCREW": "Screw", "SKIN": "Skin", "DISPLACE": "Displace", "WIREFRAME": "Wireframe"}


def _idle(modifier) -> str:
    """Why a modifier changes nothing, or nothing if it works."""
    if not (modifier.show_viewport and modifier.show_render):
        return "is switched off"
    kind = modifier.type
    if kind == "SIMPLE_DEFORM":
        turns = modifier.deform_method in {"TWIST", "BEND"}
        if abs(modifier.angle if turns else modifier.factor) < 0.01:
            return f"has {'Angle' if turns else 'Factor'} at 0"
    elif kind == "DISPLACE" and abs(modifier.strength) < 1e-4:
        return "has Strength at 0"
    elif kind == "LATTICE" and (modifier.object is None or modifier.strength < 0.01):
        return "has no lattice at Object" if modifier.object is None else "has Strength at 0"
    elif kind in {"SOLIDIFY", "WIREFRAME"} and abs(modifier.thickness) < 1e-5:
        return "has Thickness at 0"
    return ""


def stack_kinds(context, collection: str, count: int = 4) -> Result:
    """The parts have at least so many different modifiers of this level, and each of those does something."""
    pieces, failure = arena_rules._pieces(context, collection)
    if failure:
        return failure
    there = [(obj, modifier) for obj in pieces for modifier in obj.modifiers if modifier.type in TAUGHT]
    works = {modifier.type for _obj, modifier in there if not _idle(modifier)}
    if len(works) >= count:
        return OK
    for obj, modifier in there:
        if modifier.type not in works:
            return Fault(f'{TAUGHT[modifier.type]} on "{obj.name}" {_idle(modifier)}, so it changes nothing', objects_at(obj))
    names = ", ".join(name for kind, name in TAUGHT.items() if kind in works)
    return False, f"There {'is' if len(works) == 1 else 'are'} {len(works)} of the modifiers of this level{': ' + names if names else ''}. It needs {count} different ones"


def _step(modifier) -> str:
    return modifier.deform_method if modifier.type == "SIMPLE_DEFORM" else modifier.type


# The first must be over the second, and what happens if it is not.
ORDER = (
    ("SKIN", "SUBSURF", "Skin must be above Subdivision. Skin makes the faces that Subdivision rounds"),
    ("TWIST", "BEND", "Twist must be above Bend. If not, the twist turns the bend out of its way"),
    ("TAPER", "BEND", "Taper must be above Bend. If not, it works on a model that is no longer straight"),
    ("SOLIDIFY", "WIREFRAME", "Solidify must be above Wireframe. If not, each bar gets a second wall"),
    ("SCREW", "SOLIDIFY", "Screw must be above Solidify. There is no sheet yet that could get thicker"),
)


def stack_order(context, collection: str) -> Result:
    """In no stack is a modifier over one that has to come first."""
    pieces, failure = arena_rules._pieces(context, collection)
    if failure:
        return failure
    for obj in pieces:
        steps = [_step(modifier) for modifier in obj.modifiers if not _idle(modifier)]
        for first, then, why in ORDER:
            if first in steps and then in steps and steps.index(then) < steps.index(first):
                return Fault(f'"{obj.name}": {why}', objects_at(obj))
    return OK


@kept
def _parts(context, collection: str) -> tuple[list, Result | None]:
    """The parts of a model as they are shown, or why they can't be measured."""
    pieces, failure = arena_rules._pieces(context, collection)
    if failure:
        return [], failure
    found = []
    for obj in pieces:
        part = arena_rules._thing(context, obj)
        if part is None:
            return [], Fault(f'"{obj.name}" has no faces', objects_at(obj))
        found.append(part)
    return found, None


def _near(one, two, near: float) -> bool:
    """Whether two parts touch, or nearly. What lies in the box of another counts too, such as a flame in a cage."""
    if any(one.low[axis] - near > two.high[axis] or two.low[axis] - near > one.high[axis] for axis in range(3)):
        return False
    for small, large in ((one, two), (two, one)):
        if all(large.low[axis] - 1e-4 <= small.low[axis] and small.high[axis] <= large.high[axis] + 1e-4 for axis in range(3)):
            return True
    if one.tree.overlap(two.tree):
        return True
    return any(other.tree.find_nearest(point, near)[0] is not None for some, other in ((one, two), (two, one)) for point in some.points)


def parts_joined(context, collection: str, near: float = 0.03) -> Result:
    """No part hangs in the air: from the one that stands lowest, all others can be reached over parts that touch."""
    parts, failure = _parts(context, collection)
    if failure:
        return failure
    held, open_ = [min(parts, key=lambda part: part.low.z)], list(parts)
    open_.remove(held[0])
    for part in held:
        more = [other for other in open_ if _near(part, other, near)]
        held += more
        open_ = [other for other in open_ if other not in more]
    if not open_:
        return OK
    more = f" and {len(open_) - 1} more" if len(open_) > 1 else ""
    return Fault(f'"{open_[0].obj.name}"{more} {"touch" if more else "touches"} no other part that is held', objects_at(*(part.obj for part in open_)))


def model_size(context, collection: str, height: list, width: float, over: float = 0.02, under: float = 0.1) -> Result:
    """All parts together stand on Z 0, are `height` from and to meters high and at most `width` wide. A stone may lie a bit in the ground."""
    parts, failure = _parts(context, collection)
    if failure:
        return failure
    low, high = (Vector([pick(getattr(part, end)[axis] for part in parts) for axis in range(3)]) for pick, end in ((min, "low"), (max, "high")))
    foot = min(parts, key=lambda part: part.low.z).obj
    if not -under <= low.z <= over:
        return Fault(f'The lowest part, "{foot.name}", {"starts" if low.z > 0 else "goes down to"} {abs(low.z) * 100:.0f} cm {"over" if low.z > 0 else "under"} the floor', objects_at(foot))
    size = high - low
    if not height[0] - 0.005 <= size.z <= height[1] + 0.005:
        return False, f"It is {size.z:.2f} m high, needs {height[0]:g} to {height[1]:g} m"
    if max(size.x, size.y) > width + 0.005:
        return False, f"It is {max(size.x, size.y):.2f} m wide, needs {width:g} m or less"
    return OK


def parts_closed(context, collection: str) -> Result:
    """Every part is closed and shows its outside. The wire of a Screw may be open at its two ends."""
    pieces, failure = arena_rules._pieces(context, collection)
    if failure:
        return failure
    for obj in pieces:
        turned = any(modifier.type == "SCREW" and not _idle(modifier) for modifier in obj.modifiers)
        for rule in (rules.faces_outward,) if turned else (rules.no_holes, rules.faces_outward):
            result = rule(context, obj.name, modifiers=True)
            if not result[0]:
                name = f'"{obj.name}"'
                detail = result[1] if name in result[1] else f"{name}: {result[1]}"
                return Fault(detail, objects_at(obj))
    return OK


def parts_fbx(context, file: str, collection: str) -> Result:
    """The file holds every part in its place, and each has the shape it has now: a new Bend keeps the place and the triangles."""
    held = arena_rules.arena_fbx(context, file, collection, [])
    if not held[0]:
        return held
    pieces, failure = arena_rules._pieces(context, collection)
    if failure:
        return failure
    for obj in pieces:
        result = fbx_rules.fbx_same_size(context, file, obj.name)
        if not result[0]:
            return Fault(result[1], objects_at(obj))
    return OK


def _glows(material) -> bool:
    """Whether its surface gives light of its own."""
    tree = material.node_tree
    output = tree and rules._output_node(tree)
    if not output:
        return False
    for node in rules._nodes_behind(output.inputs["Surface"], through_shaders=True):
        color, strength = (("Color", "Strength") if node.bl_idname == "ShaderNodeEmission" else ("Emission Color", "Emission Strength"))
        if color not in node.inputs or strength not in node.inputs:
            continue
        lit = rules._live_links(node.inputs[strength]) or node.inputs[strength].default_value > 0.01
        if lit and (rules._live_links(node.inputs[color]) or max(node.inputs[color].default_value[:3]) > 0.01):
            return True
    return False


def parts_colored(context, collection: str) -> Result:
    """Every part has a material on all its faces, and one of them glows."""
    pieces, failure = arena_rules._pieces(context, collection)
    if failure:
        return failure
    glows = False
    for obj in pieces:
        slots = [slot.material for slot in obj.material_slots]
        if not any(slots):
            return Fault(f'"{obj.name}" has no material yet', objects_at(obj))
        shown = obj.evaluated_get(context.evaluated_depsgraph_get()).data
        used = {min(face.material_index, len(slots) - 1) for face in getattr(shown, "polygons", ())} or set(range(len(slots)))
        if any(slots[number] is None for number in used):
            return Fault(f'Some faces of "{obj.name}" use a material slot that is empty', objects_at(obj))
        glows = glows or any(_glows(slots[number]) for number in used)
    return OK if glows else (False, "No part glows. Its material needs an Emission Strength above 0")


MODIFIER_RULES = {
    "wall_thick": wall_thick,
    "wall_even": wall_even,
    "wall_single": wall_single,
    "wall_outside": wall_outside,
    "wall_around": wall_around,
    "lattice_bound": lattice_bound,
    "lattice_fits": lattice_fits,
    "loops_for_bend": loops_for_bend,
    "model_bent": model_bent,
    "bend_soft": bend_soft,
    "foot_flat": foot_flat,
    "limb_slim": limb_slim,
    "limb_tapers": limb_tapers,
    "limb_bends": limb_bends,
    "limb_smooth": limb_smooth,
    "rock_rough": rock_rough,
    "cage_open": cage_open,
    "cage_bars": cage_bars,
    "cage_holds": cage_holds,
    "limb_tips": limb_tips,
    "limb_tips_thin": limb_tips_thin,
    "coil_turns": coil_turns,
    "coil_closed": coil_closed,
    "coil_outward": coil_outward,
    "stack_kinds": stack_kinds,
    "stack_order": stack_order,
    "parts_joined": parts_joined,
    "model_size": model_size,
    "parts_closed": parts_closed,
    "parts_fbx": parts_fbx,
    "parts_colored": parts_colored,
}
rules.RULES |= MODIFIER_RULES
