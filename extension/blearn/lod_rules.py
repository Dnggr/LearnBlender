"""The rules of lesson 9-07: lighter copies of a model for far away, and a simple shape that the player bumps into."""

from contextlib import contextmanager

import bmesh
from mathutils import Vector
from mathutils.bvhtree import BVHTree

from . import rules
from .places import Fault, mesh_at, objects_at
from .rules import OK, Result


def _size(low, high) -> float:
    """The longest side of a box."""
    return max(high - low)


def levels_lighter(context, names: list[str], at_most: list[float]) -> Result:
    """Each level has at most this share of the triangles of the first, and fewer than the one before it. Modifiers count.

    `names` starts with the model for close up, and `at_most` has a number for each of the others.
    """
    counts = {}
    for name in names:
        with rules._open_shown(context, name) as (_obj, bm, failure):
            if failure:
                return failure
            counts[name] = rules._triangles(bm)
    first, *others = names
    for before, name, share in zip(names, others, at_most):
        count, whole = counts[name], counts[first]
        needs = int(whole * share)
        # Decimate can miss its ratio by a triangle or two.
        if count > needs + 2:
            return Fault(f'"{name}" has {count} triangles, and "{first}" has {whole}. It needs at most {needs}', objects_at(context.scene.objects[name]))
        if count >= counts[before]:
            return Fault(f'"{name}" has {count} triangles, as many as "{before}" or more', objects_at(context.scene.objects[name]))
    return OK


def same_origin(context, names: list[str], tolerance: float = 0.001) -> Result:
    """The origins of all of them are in one place, and none is turned against the first."""
    for name in names:
        with rules._open_mesh(context, name) as (_obj, _bm, failure):
            if failure:
                return failure
    first, *others = (context.scene.objects[name] for name in names)
    turn = first.matrix_world.to_quaternion()
    for obj in others:
        away = (obj.matrix_world.translation - first.matrix_world.translation).length
        if away > tolerance:
            return Fault(f'"{obj.name}" is {away:.2f} m away from "{first.name}"', objects_at(obj))
        # The quaternions q and -q are the same turn.
        if abs(obj.matrix_world.to_quaternion().dot(turn)) < 0.99999:
            return Fault(f'"{obj.name}" is turned against "{first.name}"', objects_at(obj))
    return OK


def same_outline(context, name: str, target: str, within: float) -> Result:
    """The light model has the form of `target`: no point of one is further from the other than this share of its size.

    Both are compared from their own origins, so it does not matter whether they stand side by side.
    """
    with rules._open_shown(context, target) as (big, dense, failure):
        if failure:
            return failure
        with rules._open_shown(context, name) as (obj, bm, problem):
            if problem:
                return problem
            dense_tree, low, high = _own_tree(big, dense)
            light_tree, _low, _high = _own_tree(obj, bm)
            reach = within * _size(low, high)
            off = {vert: dense_tree.find_nearest(_own(obj) @ vert.co)[3] for vert in bm.verts if vert.link_faces}
            gone = {vert: light_tree.find_nearest(_own(big) @ vert.co)[3] for vert in dense.verts if vert.link_faces}
            far, lost = max(off.values()), max(gone.values())
            if max(far, lost) <= reach:
                return OK
            if far >= lost:
                place = mesh_at(obj, bm, [vert for vert, distance in off.items() if distance > reach], shown=True)
                return Fault(f'A corner of "{name}" is {far:.2f} m away from "{target}", needs at most {reach:.2f} m', place)
            place = mesh_at(big, dense, [vert for vert, distance in gone.items() if distance > reach], shown=True)
            return Fault(f'A part of "{target}" is missing in "{name}": it is {lost:.2f} m away, needs at most {reach:.2f} m', place)


def _own(obj):
    """From the mesh to meters, seen from the origin of the object."""
    matrix = obj.matrix_world.copy()
    matrix.translation = (0, 0, 0)
    return matrix


def _own_tree(obj, bm):
    bm.verts.index_update()
    matrix = _own(obj)
    points = [matrix @ vert.co for vert in bm.verts]
    tree = BVHTree.FromPolygons(points, [[vert.index for vert in face.verts] for face in bm.faces])
    used = [points[vert.index] for vert in bm.verts if vert.link_faces]
    low, high = (Vector([pick(point[axis] for point in used) for axis in range(3)]) for pick in (min, max))
    return tree, low, high


# A shape with less room than this share of its size cubed has no inside.
FLAT = 1e-6


def convex(context, name: str, at_most: int = 255, tolerance: float = 0.01, bent: float = 0.05) -> Result:
    """The model is closed, has no dents and has few triangles, so a Mesh Collider with Convex in Unity takes it as it is.

    Every corner must lie on the tightest shape around all of them, up to `tolerance`, a share of the size. Edges may run a
    little inside it, by `bent`: Convex Hull in Blender joins two triangles to a face with a bend.
    """
    ok, detail = result = rules.no_holes(context, name, modifiers=True)
    if not ok:
        return result if f'"{name}"' in detail else Fault(f'"{name}": {detail}', result.place if isinstance(result, Fault) else None)
    with rules._open_shown(context, name) as (obj, bm, failure):
        if failure:
            return failure
        count = rules._triangles(bm)
        if count > at_most:
            return Fault(f'"{name}" has {count} triangles, needs at most {at_most}', objects_at(obj))
        matrix = _own(obj)
        points = {vert: matrix @ vert.co for vert in bm.verts if vert.link_faces}
        _tree, low, high = _own_tree(obj, bm)
        size = _size(low, high)
        with _hull(list(points.values())) as hull:
            if abs(hull.calc_volume()) <= FLAT * size**3:
                return Fault(f'"{name}" is flat or has no size, so nothing can bump into it', objects_at(obj))
            skin = BVHTree.FromBMesh(hull)
        inside = {vert for vert, point in points.items() if skin.find_nearest(point)[3] > tolerance * size}
        for edge in bm.edges:
            if edge.link_faces and skin.find_nearest((points[edge.verts[0]] + points[edge.verts[1]]) / 2)[3] > bent * size:
                inside |= set(edge.verts)
        if inside:
            return Fault(f'"{name}" has a dent, so it is not convex', mesh_at(obj, bm, inside, shown=True))
    return OK


def wraps(context, name: str, target: str, within: float = 0.06, larger: float = 1.6) -> Result:
    """A simple shape goes round `target`, and is not much larger than it has to be.

    `within` is how far `target` may stick out of it, as a share of its size. `larger` is how much more room the shape may
    take than the tightest shape without dents. Both are compared from their own origins.
    """
    with rules._open_shown(context, target) as (big, dense, failure):
        if failure:
            return failure
        with rules._open_shown(context, name) as (obj, bm, problem):
            if problem:
                return problem
            tree, _low, _high = _own_tree(obj, bm)
            _tree, low, high = _own_tree(big, dense)
            reach = within * _size(low, high)
            points = {vert: _own(big) @ vert.co for vert in dense.verts if vert.link_faces}
            middle = sum((_own(obj) @ vert.co for vert in bm.verts), Vector()) / len(bm.verts)
            out = {}
            for vert, point in points.items():
                near, normal, _face, away = tree.find_nearest(point)
                # On the far side of the nearest face, seen from the middle of the shape. The normals may be flipped.
                if away > reach and (point - near).dot(normal) * (near - middle).dot(normal) > 0:
                    out[vert] = away
            if out:
                place = mesh_at(big, dense, list(out), shown=True)
                return Fault(f'"{target}" sticks out of "{name}" by {max(out.values()):.2f} m, needs at most {reach:.2f} m', place)
            room = _hull_volume([_own(obj) @ vert.co for vert in bm.verts if vert.link_faces])
            least = _hull_volume(list(points.values()))
        if least > 0 and room > larger * least:
            return Fault(f'"{name}" takes {room / least:.1f} times as much room as "{target}" needs. It must be at most {larger:g} times', objects_at(context.scene.objects[name]))
    return OK


@contextmanager
def _hull(points: list):
    """The tightest shape without dents around some points."""
    bm = bmesh.new()
    try:
        for point in points:
            bm.verts.new(point)
        made = bmesh.ops.convex_hull(bm, input=bm.verts[:])
        bmesh.ops.delete(bm, geom=list({*made["geom_interior"], *made["geom_unused"]}), context="VERTS")
        yield bm
    finally:
        bm.free()


def _hull_volume(points: list) -> float:
    with _hull(points) as bm:
        return abs(bm.calc_volume())


LOD_RULES = {
    "levels_lighter": levels_lighter,
    "same_origin": same_origin,
    "same_outline": same_outline,
    "convex": convex,
    "wraps": wraps,
}
rules.RULES |= LOD_RULES
