"""The rules of lesson 9-05: many copies of a small model that Geometry Nodes scatter over a piece of ground.

They judge what an object shows and not how its nodes are wired. A copy can be an instance or real mesh, after Realize
Instances or Apply. The ground is the widest piece of all that is shown. Every other piece is a copy.
"""

from typing import NamedTuple

import bmesh
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

from . import arrays, rules
from .places import Fault, mesh_at
from .press import kept_open
from .rules import OK, Result

# More copies than this are counted and not measured, so a slip such as Density 5000 doesn't hold Blender up.
MOST = 1500
# How far a foot must be inside a part of the ground to stand on it. A copy right at the edge is no mistake.
MARGIN = 0.05
# Two copies that are turned less than this against each other count as turned alike.
ALIKE = 15
# A copy smaller than this part of the largest one can't be seen.
TINY = 0.12
# A look at the ground starts this far over a copy.
HIGH, DOWN = 1000, Vector((0, 0, -1))


class _Piece(NamedTuple):
    """One piece of what an object shows."""

    points: object  # an array of places in the world, or None after MOST
    triangles: list  # the numbers of the points of each triangle, as Blender divides the faces
    looks: list  # the name of the material of each triangle
    own: list  # the face of each triangle, in the mesh that is shown. An instance has none there


class _Scatter(NamedTuple):
    """What an object shows, in the world."""

    obj: object
    bm: object  # the mesh that is shown, without the instances
    ground: _Piece | None  # None when only copies are left, or nothing at all
    tree: BVHTree | None  # of the ground
    copies: list[_Piece]  # those that are measured
    count: int
    triangles: int
    dots: int  # points without a model on them


def _width(points) -> float:
    """The area of the box around some points, seen from above."""
    size = points.max(axis=0) - points.min(axis=0)
    return float(size[0] * size[1])


def _names(mesh) -> list:
    """The materials of a mesh by the number that its faces have. Path.001 is Path from a starter that was loaded twice."""
    return [material.name.split(".")[0] if material else "" for material in mesh.materials] or [""]


def _world(matrix, local):
    matrix = np.array(matrix)
    return local @ matrix[:3, :3].T + matrix[:3, 3]


def _places(mesh):
    local = np.empty(len(mesh.vertices) * 3)
    mesh.vertices.foreach_get("co", local)
    return local.reshape(-1, 3)


def _cut(mesh) -> tuple:
    """The points, the face and the material of each triangle. A face that is not flat can be cut two ways, and the points of
    Distribute Points on Faces lie on the triangles that Blender chose."""
    names = _names(mesh)
    mesh.calc_loop_triangles()
    numbers = {}
    for what, wide in (("vertices", 3), ("polygon_index", 1), ("material_index", 1)):
        numbers[what] = np.empty(len(mesh.loop_triangles) * wide, dtype=np.int32)
        mesh.loop_triangles.foreach_get(what, numbers[what])
    looks = np.array(names, dtype=object)[np.minimum(numbers["material_index"], len(names) - 1)]
    return numbers["vertices"].reshape(-1, 3), numbers["polygon_index"], looks


def _instances(context, obj) -> list[_Piece]:
    found, meshes = [], {}
    for one in context.evaluated_depsgraph_get().object_instances:
        if not one.is_instance or one.object.type != "MESH" or one.parent is None or one.parent.original != obj:
            continue
        mesh = one.object.data
        key = mesh.as_pointer()
        if key not in meshes:
            triangles, _faces, looks = _cut(mesh)
            meshes[key] = _places(mesh), triangles.tolist(), looks.tolist()
        local, triangles, looks = meshes[key]
        if triangles:
            found.append(_Piece(_world(one.matrix_world, local) if len(found) < MOST else None, triangles, looks, []))
    return found


def _in_mesh(obj, bm, cut: tuple) -> list[_Piece]:
    """The pieces of a mesh that no edge joins, each with its points in the order of the mesh."""
    mesh, ends, faces = arrays.of(bm), arrays.edges(bm), list(bm.faces)
    joined = arrays.pieces(len(mesh.points), *ends[mesh.used[ends].all(axis=1)].T)
    numbers = np.flatnonzero(mesh.used)
    _lowest, home, sizes = np.unique(joined[numbers], return_inverse=True, return_counts=True)
    numbers = numbers[np.argsort(home, kind="stable")]
    # The place of each point in its own piece.
    first = np.cumsum(sizes) - sizes
    place = np.zeros(len(mesh.points), dtype=int)
    place[numbers] = np.arange(len(numbers)) - np.repeat(first, sizes)

    triangles, face, looks = cut
    piece_of = np.zeros(len(mesh.points), dtype=int)
    piece_of[numbers] = np.repeat(np.arange(len(sizes)), sizes)
    order = np.argsort(piece_of[triangles[:, 0]], kind="stable")
    ends = np.cumsum(np.bincount(piece_of[triangles[:, 0]], minlength=len(sizes))).tolist()
    triangles, looks, own = place[triangles[order]].tolist(), looks[order].tolist(), [faces[number] for number in face[order].tolist()]
    points = np.split(_world(obj.matrix_world, mesh.points[numbers]), first[1:])
    return [_Piece(some, triangles[start:end], looks[start:end], own[start:end]) for some, start, end in zip(points, [0, *ends], ends)]


@kept_open
def _open_scatter(context, name: str):
    """Yield (scatter, None), or (None, failure) when the object can't be looked at."""
    problem = rules.not_a_mesh(context, name)
    if problem:
        yield None, (False, problem)
        return
    obj = context.scene.objects[name]
    shown = obj.evaluated_get(context.evaluated_depsgraph_get())
    problem = rules.no_place(obj) or (rules._no_modifiers_now(context, shown) if obj.modifiers else None)
    if problem:
        yield None, (False, problem)
        return
    bm = bmesh.new()
    try:
        mesh = shown.to_mesh()
        cut = _cut(mesh)
        bm.from_mesh(mesh)
        shown.to_mesh_clear()
        pieces = [*_in_mesh(obj, bm, cut), *_instances(context, obj)]
        measured = [piece for piece in pieces if piece.points is not None]
        ground = max(measured, key=lambda piece: _width(piece.points), default=None)
        # In a mesh without a ground the widest piece is a copy, and much smaller than the learner's own mesh.
        if ground and len(obj.data.vertices) and _width(ground.points) < 0.8 * _width(_world(obj.matrix_world, _places(obj.data))):
            ground = None
        yield (
            _Scatter(
                obj,
                bm,
                ground,
                BVHTree.FromPolygons(ground.points.tolist(), ground.triangles) if ground else None,
                [piece for piece in measured if piece is not ground],
                len(pieces) - bool(ground),
                sum(len(piece.triangles) for piece in pieces),
                _bare_points(shown),
            ),
            None,
        )
    finally:
        bm.free()


def _bare_points(shown) -> int:
    geometry = shown.evaluated_geometry()
    cloud = geometry.pointcloud
    return len(cloud.points) if cloud else 0


def _many(number: int, one: str, more: str) -> str:
    return f"1 {one}" if number == 1 else f"{number} {more}"


def nodes_modifier(context, name: str) -> Result:
    """The object must have a Geometry Nodes modifier with a node group, switched on."""
    problem = rules.not_a_mesh(context, name)
    if problem:
        return False, problem
    found = [modifier for modifier in context.scene.objects[name].modifiers if modifier.type == "NODES"]
    if not found:
        return False, f'"{name}" has no Geometry Nodes modifier'
    if not any(modifier.node_group for modifier in found):
        return False, f'The Geometry Nodes modifier of "{name}" is empty: it has no node group yet'
    if not any(modifier.node_group and modifier.show_viewport for modifier in found):
        return False, f'The Geometry Nodes modifier of "{name}" is switched off in the viewport'
    return OK


def scatter_ground(context, name: str) -> Result:
    """The ground itself must still be there under the copies."""
    with _open_scatter(context, name) as (scatter, failure):
        if failure:
            return failure
        if scatter.ground:
            return OK
        left = _many(scatter.count, "copy is", "copies are") if scatter.count else _many(scatter.dots, "point is", "points are")
    return False, f'The ground of "{name}" is gone, and {"only " + left if scatter.count or scatter.dots else "nothing is"} left'


def scatter_count(context, name: str, other: str, at_least: int, at_most: int) -> Result:
    """There must be a number of copies within these limits, and all of them copies of `other`."""
    with _open_scatter(context, name) as (scatter, failure):
        if failure:
            return failure
        if scatter.count == 0:
            if scatter.dots:
                return False, f'"{name}" has {_many(scatter.dots, "point", "points")}, and no model stands on them'
            return False, f'There is no copy on "{name}"'
        if not at_least <= scatter.count <= at_most:
            return False, f'There {"is" if scatter.count == 1 else "are"} {_many(scatter.count, "copy", "copies")} on "{name}", needs {at_least} to {at_most}'
        model, failure = _model(context, other)
        if failure:
            return failure
        strange = len(scatter.copies) - len(_alike(scatter, model))
    if strange:
        return False, f'{_many(strange, "piece", "pieces")} on "{name}" {"is" if strange == 1 else "are"} not a copy of "{other}"'
    return OK


def _alike(scatter: _Scatter, model) -> list:
    """The points of each copy of a model. Such a copy has as many points and triangles as the model."""
    points, triangles = model
    return [piece.points for piece in scatter.copies if (len(piece.points), len(piece.triangles)) == (len(points), triangles)]


def _model(context, name: str):
    """The points of the model that is scattered, along its own axes, and how many triangles it has."""
    with rules._open_shown(context, name) as (_obj, bm, failure):
        if failure:
            return None, failure
        return (np.array([vert.co for vert in bm.verts]), sum(len(face.verts) - 2 for face in bm.faces)), None


def _missing(scatter: _Scatter, name: str) -> str:
    return f'The ground of "{name}" is gone, so no copy stands on it' if not scatter.ground else f'There is no copy on "{name}"'


def _gaps(scatter: _Scatter, points) -> list:
    """How high each point is above the ground. A point beside the ground has no number."""
    hits = [(point[2], scatter.tree.ray_cast(Vector((point[0], point[1], point[2] + HIGH)), DOWN)[0]) for point in points]
    return [height - hit.z for height, hit in hits if hit is not None]


def _below(scatter: _Scatter, points) -> list:
    """The face of the ground nearest to a copy, for Show me."""
    number = scatter.tree.find_nearest(Vector(points.mean(axis=0)))[2]
    return [scatter.ground.own[number]] if scatter.ground.own and number is not None else []


def _place(scatter: _Scatter, wrong: list):
    faces = [face for points in wrong for face in _below(scatter, points)]
    return mesh_at(scatter.obj, scatter.bm, faces, shown=True)


def scatter_on_ground(context, name: str) -> Result:
    """Every copy must touch the ground, with more of its height above it than below."""
    with _open_scatter(context, name) as (scatter, failure):
        if failure:
            return failure
        if not scatter.ground or not scatter.count:
            return False, _missing(scatter, name)
        beside, over, under = [], [], []
        for points in (piece.points for piece in scatter.copies):
            gaps = _gaps(scatter, points)
            tall = max(float(np.ptp(points[:, 2])), 1e-6)
            slack = max(0.02, 0.1 * tall)
            if gaps and min(gaps) < -0.6 * tall:
                under.append(points)
            elif gaps and min(gaps) <= slack:
                continue
            # At the rim of the ground the root of a copy can be just outside, where no ground is under it.
            elif min(scatter.tree.find_nearest(Vector(point))[3] for point in points) > slack:
                (over if gaps else beside).append(points)
        for wrong, one, more in (
            (beside, "stands beside the ground", "stand beside the ground"),
            (over, "floats over the ground", "float over the ground"),
            (under, "is sunk into the ground", "are sunk into the ground"),
        ):
            if wrong:
                return Fault(f'{len(wrong)} of {scatter.count} copies {one if len(wrong) == 1 else more}', None if wrong is beside else _place(scatter, wrong))
    return OK


def scatter_keeps_off(context, name: str, material: str) -> Result:
    """No copy may stand on the faces of the ground that have this material."""
    with _open_scatter(context, name) as (scatter, failure):
        if failure:
            return failure
        if not scatter.ground or not scatter.count:
            return False, _missing(scatter, name)
        shut = {number for number, look in enumerate(scatter.ground.looks) if look == material}
        if not shut:
            return False, f'No part of the ground has the material "{material}" now, so nobody can see where the copies must not stand'
        wrong = [piece.points for piece in scatter.copies if _stands_on(scatter, piece.points, shut)]
        if wrong:
            return Fault(f'{len(wrong)} of {scatter.count} copies {"stands" if len(wrong) == 1 else "stand"} on the part with the material "{material}"', _place(scatter, wrong))
    return OK


def _stands_on(scatter: _Scatter, points, faces: set) -> bool:
    """Whether the foot of a copy is inside these faces of the ground, and not only at their edge."""
    low, tall = points[:, 2].min(), np.ptp(points[:, 2])
    foot = points[points[:, 2] <= low + 0.25 * tall].mean(axis=0)
    for x, y in ((0, 0), (MARGIN, 0), (-MARGIN, 0), (0, MARGIN), (0, -MARGIN)):
        number = scatter.tree.ray_cast(Vector((foot[0] + x, foot[1] + y, foot[2] + HIGH)), DOWN)[2]
        if number not in faces:
            return False
    return True


def _turn(model, points):
    """How `model` is turned to become a copy, whatever size the copy has. The points are in the same order."""
    left, _sizes, right = np.linalg.svd((model - model.mean(axis=0)).T @ (points - points.mean(axis=0)))
    side = np.sign(np.linalg.det(left @ right)) or 1
    return (left @ np.diag((1, 1, side)) @ right).T


def _angle(turn) -> float:
    return float(np.degrees(np.arccos(np.clip((np.trace(turn) - 1) / 2, -1, 1))))


def scatter_varied(context, name: str, other: str, what: str) -> Result:
    """The copies must differ in their `what`: "turns" or "sizes"."""
    with _open_scatter(context, name) as (scatter, failure):
        if failure:
            return failure
        model, failure = _model(context, other)
        if failure:
            return failure
        copies = _alike(scatter, model)
        if len(copies) < 3:
            return False, f'There are too few copies of "{other}" on "{name}" to compare them'
        if what == "sizes":
            sizes = sorted(float(np.sqrt(((points - points.mean(axis=0)) ** 2).sum(axis=1).mean())) for points in copies)
            steps = 1
            start = sizes[0]
            for size in sizes:
                if size > start * 1.05:
                    steps, start = steps + 1, size
            if steps == 1:
                return False, "All copies have the same size"
            # Random Value starts at 0. Left like that, some copies are only specks that nobody sees.
            specks = sum(size < TINY * sizes[-1] for size in sizes)
            if specks:
                return False, f"{_many(specks, 'copy is', 'copies are')} so small that nobody sees {'it' if specks == 1 else 'them'}"
            if steps < 3 or sizes[-1] < 1.25 * sizes[0]:
                return False, "The copies are almost the same size: the largest is only {:.2f} times as large as the smallest".format(sizes[-1] / sizes[0])
            return OK
        turns = [_turn(model[0], points) for points in copies]
        kept = []
        for turn in turns:
            if all(_angle(turn @ one.T) > ALIKE for one in kept):
                kept.append(turn)
        if len(kept) == 1:
            return False, "All copies are turned the same way"
        most = max(_angle(one @ two.T) for number, one in enumerate(kept) for two in kept[:number])
        if len(kept) < 4 or most < 90:
            return False, f"The copies are turned almost the same way: at most {most:.0f} degrees lie between two of them"
    return OK


def scatter_upright(context, name: str, other: str, max_tilt: float = 40) -> Result:
    """The copies must stand as the model stands along its own Z axis, and may lean with the slope of the ground."""
    with _open_scatter(context, name) as (scatter, failure):
        if failure:
            return failure
        model, failure = _model(context, other)
        if failure:
            return failure
        copies = _alike(scatter, model)
        if not copies:
            return False, f'There is no copy of "{other}" on "{name}"'
        wrong = [points for points in copies if np.degrees(np.arccos(np.clip(_turn(model[0], points)[2, 2], -1, 1))) > max_tilt]
        if wrong:
            return Fault(f'{len(wrong)} of {scatter.count} copies {"lies on its side or hangs" if len(wrong) == 1 else "lie on their side or hang"} upside down', _place(scatter, wrong))
    return OK


def scatter_triangles(context, name: str, at_most: int) -> Result:
    """The ground and all its copies together, counted in triangles as a graphics card does."""
    with _open_scatter(context, name) as (scatter, failure):
        if failure:
            return failure
        found = scatter.triangles
        if not scatter.count:
            return False, _missing(scatter, name)
    if found <= at_most:
        return OK
    return False, f"The ground and its copies have {found} triangles together, needs at most {at_most}"


SCATTER_RULES = {
    "nodes_modifier": nodes_modifier,
    "scatter_ground": scatter_ground,
    "scatter_count": scatter_count,
    "scatter_on_ground": scatter_on_ground,
    "scatter_keeps_off": scatter_keeps_off,
    "scatter_varied": scatter_varied,
    "scatter_upright": scatter_upright,
    "scatter_triangles": scatter_triangles,
}
rules.RULES |= SCATTER_RULES
