"""A mesh as numpy arrays, for the rules that look at every part of a sculpt. A loop in Python takes seconds there.

The numbers of points and faces are those in the mesh. `Surface` has the points that lie in one place counted as one.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from itertools import chain
from typing import NamedTuple

import bmesh
import numpy as np
from mathutils.kdtree import KDTree

from .press import kept

# Points closer together than this are in the same place.
SAME_PLACE = 1e-5


@dataclass(frozen=True, eq=False)
class Faces:
    points: np.ndarray  # the place of each point
    corners: np.ndarray  # the point at each corner of the first face, then of the second one, and so on
    first: np.ndarray  # where the corners of each face begin
    count: np.ndarray  # how many corners each face has

    @property
    def owner(self) -> np.ndarray:
        """The face of each corner."""
        return np.repeat(np.arange(len(self.count)), self.count)

    @property
    def following(self) -> np.ndarray:
        """The next corner of the same face, for each corner."""
        following = np.arange(1, len(self.corners) + 1)
        following[self.first + self.count - 1] = self.first
        return following


@dataclass(frozen=True, eq=False)
class Mesh(Faces):
    """A mesh with its points in the object's own axes."""

    used: np.ndarray  # whether a face uses the point


@kept
def of(bm) -> Mesh:
    # The numbers in bm itself can be old in Edit Mode.
    bm.verts.index_update()
    points = np.fromiter(chain.from_iterable(vert.co for vert in bm.verts), np.float32, 3 * len(bm.verts)).reshape(-1, 3)
    corners = np.array([vert.index for face in bm.faces for vert in face.verts], dtype=np.int64)
    count = np.array([len(face.verts) for face in bm.faces], dtype=np.int64)
    used = np.zeros(len(points), dtype=bool)
    used[corners] = True
    return Mesh(points, corners, np.cumsum(count) - count, count, used)


@kept
def edges(bm) -> np.ndarray:
    """The numbers of the two points of each edge."""
    bm.verts.index_update()
    return np.array([(one.index, other.index) for one, other in (edge.verts for edge in bm.edges)], dtype=np.int64).reshape(-1, 2)


@kept
def edge_numbers(bm) -> np.ndarray:
    """The number in the mesh of each edge of `sides(of(bm))`."""
    mesh = of(bm)
    size = len(mesh.points)
    keys, ends = (np.sort(pairs, axis=1) @ (size, 1) for pairs in (edges(bm), sides(mesh).ends))
    order = np.argsort(keys)
    return order[np.searchsorted(keys, ends, sorter=order)]


@kept
def triangles(bm) -> tuple[np.ndarray, np.ndarray]:
    """The triangles that Blender splits the faces into: their corners, by the numbers in `of(bm).corners`, and their face."""
    mesh = of(bm)
    points = np.array([loop.vert.index for loops in bm.calc_loop_triangles() for loop in loops], dtype=np.int64).reshape(-1, 3)
    face = np.repeat(np.arange(len(mesh.count)), mesh.count - 2)
    # A point is only once in a face.
    size = len(mesh.points)
    keys = mesh.owner * size + mesh.corners
    order = np.argsort(keys)
    return order[np.searchsorted(keys, face[:, None] * size + points, sorter=order)], face


def moved(matrix, places) -> np.ndarray:
    """What `matrix @ place` gives for each of the places, to the last digit."""
    rows = np.array(matrix, dtype=np.float32)
    added = rows[:3, 3].astype(float) if len(rows) == 4 else 0.0
    return ((places[:, None, :] * rows[None, :3, :3]).astype(float).sum(axis=2) + added).astype(np.float32)


@kept
def world(obj, bm) -> np.ndarray:
    """The place in the world of each point."""
    return moved(obj.matrix_world, of(bm).points)


@kept
def areas(bm) -> np.ndarray:
    """`calc_area` of each face, in the object's own axes."""
    return np.fromiter((face.calc_area() for face in bm.faces), float, len(bm.faces))


@kept
def middles(bm) -> np.ndarray:
    """`calc_center_median` of each face, in the object's own axes."""
    return np.fromiter(chain.from_iterable(face.calc_center_median() for face in bm.faces), np.float32, 3 * len(bm.faces)).reshape(-1, 3)


def picked(parts: Iterable, chosen) -> list:
    """The faces, edges or points of a bmesh with these numbers. `chosen` can also say yes or no for each part."""
    chosen = np.asarray(chosen)
    numbers = np.flatnonzero(chosen) if chosen.dtype == bool else chosen
    if not len(numbers):
        return []
    parts = list(parts)
    return [parts[number] for number in numbers.tolist()]


def normals(points, corners, first, count) -> np.ndarray:
    """The normal of each face, as long as the face's area: `_area_normal` of rules.py for all of them."""
    face = np.repeat(np.arange(len(first)), count)
    place = np.arange(len(corners)) - first[face]
    middle = np.flatnonzero((place > 0) & (place < count[face] - 1))
    start = points[corners[first[face[middle]]]]
    crossed = np.cross(points[corners[middle]] - start, points[corners[middle + 1]] - start)
    return total(face[middle], crossed, len(first)) / 2


def total(groups, values, count: int) -> np.ndarray:
    """The sum of the values in each group, for one column or more."""
    if values.ndim == 1:
        return np.bincount(groups, values, count)
    return np.stack([np.bincount(groups, column, count) for column in values.T], axis=1)


def pieces(count: int, one, other) -> np.ndarray:
    """For each of `count` things the lowest number in its piece, when each of `one` is joined to the same place in `other`."""
    lowest = np.arange(count)
    while True:
        before = lowest.copy()
        ends = lowest[one], lowest[other]
        for end in ends:
            np.minimum.at(lowest, end, np.minimum(*ends))
        while (lowest[lowest] != lowest).any():
            lowest = lowest[lowest]
        if (lowest == before).all():
            return lowest


def split(piece) -> list[np.ndarray]:
    """The numbers of the things in each piece, as `pieces` gives them, in the order of the first thing of each."""
    order = np.argsort(piece, kind="stable")
    return np.split(order, np.flatnonzero(np.diff(piece[order])) + 1) if len(order) else []


def two_sides(count: int, one, other, differ) -> np.ndarray:
    """Sort things into two sides, so that each of `one` is on another side than the same place in `other` where they `differ`.

    The first thing of each piece is on the side False. Things that agree are taken together first, so a model with some
    turned faces is quick. Where that doesn't come out even, as on a Moebius strip, each thing is asked by itself.
    """
    groups = pieces(count, one[~differ], other[~differ])
    turned = _spread(count, groups[one[differ]], groups[other[differ]], [True] * int(differ.sum()))[groups]
    if ((turned[one] != turned[other]) == differ).all():
        return turned
    return _spread(count, one, other, differ.tolist())


def _spread(count: int, one, other, differ: list) -> np.ndarray:
    beside = {}
    for start, end, differs in zip(one.tolist(), other.tolist(), differ):
        beside.setdefault(start, []).append((end, differs))
        beside.setdefault(end, []).append((start, differs))
    turned = {}
    for start in sorted(beside):
        if start in turned:
            continue
        turned[start] = False
        piece = [start]
        for thing in piece:  # grows while it is read
            for near, differs in beside[thing]:
                if near not in turned:
                    turned[near] = turned[thing] != differs
                    piece.append(near)
    sides = np.zeros(count, dtype=bool)
    sides[list(turned)] = list(turned.values())
    return sides


def close_together(points, distance: float) -> np.ndarray:
    """The numbers of all points that may have another one within `distance`. Hardly any other is among them.

    The points go into boxes a bit larger than twice the distance. Two that are close can still lie in two boxes, but
    not in all of the eight ways to lay the boxes, each half a box beside the others.
    """
    found = np.zeros(len(points), dtype=bool)
    at = points.astype(float) / (2.5 * distance)
    for shift in np.ndindex(2, 2, 2):
        box = np.floor(at + np.array(shift) / 2).astype(np.int64)
        # One number for a box. When two boxes share one, a point too many is looked at.
        key = box @ np.array((73856093, 19349663 << 20, 83492791 << 34), dtype=np.int64)
        order = np.argsort(key)
        same = np.flatnonzero(key[order[1:]] == key[order[:-1]])
        found[order[same]] = found[order[same + 1]] = True
    return np.flatnonzero(found)


def surely_near(points, others, distance: float) -> np.ndarray:
    """Which points share a small box with one of the others, so that they are closer than `distance`. The rest may be too."""
    if distance <= 0:
        return np.zeros(len(points), dtype=bool)
    # From corner to corner such a box is 0.87 times the distance long.
    low = np.minimum(points.min(axis=0), others.min(axis=0))
    boxes, taken = (np.floor((some - low) / (distance / 2)).astype(np.int64) for some in (points, others))
    many = np.maximum(boxes.max(axis=0), taken.max(axis=0)) + 1
    step = np.array((1, many[0], many[0] * many[1]))
    return np.isin(boxes @ step, taken @ step)


def tree_of(points, numbers) -> KDTree:
    """A tree of the points with these numbers."""
    tree = KDTree(len(numbers))
    for number, point in zip(numbers.tolist(), points[numbers].tolist()):
        tree.insert(point, number)
    tree.balance()
    return tree


@dataclass(frozen=True, eq=False)
class Surface(Faces):
    """The faces of a mesh that have an area, with the points in one place counted as one. See `_welded` in rules.py.

    Its points are all that a face uses, as large as in the world and measured from the object's origin.
    """

    spot: np.ndarray  # for each point of the mesh the number in `points` that stands for it, or -1 without a face
    faces: np.ndarray  # the number in the mesh of each face
    normals: np.ndarray  # as long as the area of the face

    @property
    def areas(self) -> np.ndarray:
        return np.linalg.norm(self.normals, axis=1)


@kept
def surface(obj, bm) -> Surface:
    mesh = of(bm)
    points = moved(obj.matrix_world.to_3x3(), mesh.points[mesh.used])
    place = np.arange(len(points))
    close = close_together(points, SAME_PLACE)
    tree = tree_of(points, close)
    known = set()
    for number in close.tolist():
        if number not in known:
            for _co, near, _distance in tree.find_range(points[number], SAME_PLACE):
                if near not in known:
                    known.add(near)
                    place[near] = number
    spot = np.full(len(mesh.points), -1)
    spot[mesh.used] = place

    corners = spot[mesh.corners]
    owner = np.repeat(np.arange(len(mesh.count)), mesh.count)
    before = np.arange(-1, len(corners) - 1)
    before[mesh.first] += mesh.count
    stays = corners != corners[before]
    corners, count = corners[stays], np.bincount(owner[stays], minlength=len(mesh.count))
    # A face that goes to one point and back has no area either.
    faces = np.flatnonzero(count >= 3)
    corners, count = corners[np.repeat(count >= 3, count)], count[faces]
    sizes = normals(points, corners, np.cumsum(count) - count, count)
    whole = np.linalg.norm(sizes, axis=1) > 1e-8
    corners, count = corners[np.repeat(whole, count)], count[whole]
    return Surface(points, corners, np.cumsum(count) - count, count, spot, faces[whole], sizes[whole])


def outermost(points) -> np.ndarray:
    """The points without most of those that lie inside of others. What sticks out furthest in any direction is still there."""
    ways = np.array([way for way in np.ndindex(3, 3, 3) if way != (1, 1, 1)]) - 1
    bm = bmesh.new()
    try:
        for number in sorted({int((points @ way).argmax()) for way in ways}):
            bm.verts.new(points[number])
        if len(bm.verts) < 4:
            return points
        bmesh.ops.convex_hull(bm, input=bm.verts[:])
        middle = np.mean([vert.co for vert in bm.verts], axis=0)
        planes = [(np.array(face.calc_center_median()), np.array(face.normal)) for face in bm.faces]
    finally:
        bm.free()
    outside = np.zeros(len(points), dtype=bool)
    slack = 1e-4 * np.ptp(points, axis=0).max()
    for place, normal in planes:
        if (middle - place) @ normal > 0:
            normal = -normal
        # Between two planes that have no room the whole model is outside.
        outside |= (points - place) @ normal > -slack
    return points[outside]


class Sides(NamedTuple):
    """The edges of some faces, and each corner as the side of a face that begins there."""

    ends: np.ndarray  # the two points of each edge, the lower number first
    count: np.ndarray  # how many sides of faces lie on each edge
    edge: np.ndarray  # the edge of each side
    up: np.ndarray  # whether the side runs from the lower number to the higher one
    pairs: np.ndarray  # the two sides on each edge that has exactly two


@kept
def sides(skin: Faces) -> Sides:
    start, end = skin.corners, skin.corners[skin.following]
    size = len(skin.points)
    keys, first, edge, count = np.unique(np.minimum(start, end) * size + np.maximum(start, end), return_index=True, return_inverse=True, return_counts=True)
    order = np.argsort(edge, kind="stable")
    pairs = order[np.repeat(count == 2, count)].reshape(-1, 2)
    return Sides(np.stack((keys // size, keys % size), axis=1), count, edge, start < end, pairs[np.argsort(first[count == 2])])
