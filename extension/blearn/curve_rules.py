"""The rules of lesson 9-03: a rope that hangs, as a curve or as the mesh made from it.

A curve has no faces of its own. So these rules read what Blender makes of it, which is also what Object > Convert > Mesh
gives. They never look at its points and handles: every way to the right shape passes, also one without a curve.
"""

import math
from contextlib import contextmanager
from statistics import median

import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

from . import rules
from .places import Fault, objects_at
from .rules import OK, Result


def not_solid(context, name: str) -> str:
    """Say why nothing with this name can be measured here, or "" for a mesh and for a curve."""
    obj = context.scene.objects.get(name)
    if obj is not None and obj.type == "CURVE":
        return ""
    problem = rules.not_a_mesh(context, name)
    return problem.replace("not a mesh", "neither a curve nor a mesh") if obj is not None else problem


@contextmanager
def _open_solid(context, name: str):
    """Yield (obj, bm, None) for what is shown of a mesh or a curve, in world space, else (None, None, failure).

    The mesh is a copy. That of a curve without thickness has edges and no faces.
    """
    obj = context.scene.objects.get(name)
    problem = not_solid(context, name) or rules.no_place(obj)
    if problem:
        yield None, None, (False, problem)
        return
    shown = obj.evaluated_get(context.evaluated_depsgraph_get())
    if not shown.is_evaluated and (obj.type == "CURVE" or any(modifier.show_viewport for modifier in obj.modifiers)):
        yield None, None, (False, f"{rules._why_hidden(context, name)}. So it can't be measured now")
        return
    bm = bmesh.new()
    try:
        mesh = shown.to_mesh()
        if mesh is not None:
            bm.from_mesh(mesh)
            shown.to_mesh_clear()
        if not bm.edges:
            yield None, None, (False, f'"{name}" is empty: it has no line and no faces')
            return
        bm.transform(obj.matrix_world)
        yield obj, bm, None
    finally:
        bm.free()


def _way(bm) -> tuple[Vector, float, float]:
    """The direction in which the model is long, seen from above, and where it begins and ends along it."""
    points = [vert.co for vert in bm.verts]
    middle = sum(points, Vector()) / len(points)
    # The long axis of the points, by the angle of their spread.
    xx, yy, xy = (sum((point[a] - middle[a]) * (point[b] - middle[b]) for point in points) for a, b in ((0, 0), (1, 1), (0, 1)))
    angle = math.atan2(2 * xy, xx - yy) / 2
    way = Vector((math.cos(angle), math.sin(angle), 0))
    along = [way.dot(point) for point in points]
    return way, min(along), max(along)


def _cut(bm, way: Vector, at: float) -> list[Vector]:
    """Where the edges of the model go through an upright plane across its length."""
    found = []
    for edge in bm.edges:
        one, other = (way.dot(vert.co) - at for vert in edge.verts)
        if one * other <= 0 and one != other:
            found.append(edge.verts[0].co.lerp(edge.verts[1].co, one / (one - other)))
    return found


def _across(points: list[Vector]) -> tuple[float, float]:
    """The largest and the smallest width of some points in an upright plane, looked at from twelve sides."""
    side = max((point - points[0] for point in points), key=lambda way: way.xy.length)
    side = Vector((side.x, side.y, 0)).normalized() if side.xy.length > 1e-6 else Vector((1, 0, 0))
    widths = []
    for turn in range(12):
        look = side * math.cos(turn * math.pi / 12) + Vector((0, 0, math.sin(turn * math.pi / 12)))
        along = [look.dot(point) for point in points]
        widths.append(max(along) - min(along))
    return max(widths), min(widths)


def _cm(length: float) -> str:
    return f"{length * 100:.1f} cm"


def tube_thickness(context, name: str, low: float, high: float) -> Result:
    """The model must be a round bar between `low` and `high` thick. It is measured where it lies flattest."""
    with _open_solid(context, name) as (obj, bm, failure):
        if failure:
            return failure
        if not bm.faces:
            return Fault("It is only a line. It has no thickness yet", objects_at(obj))
        way, start, end = _way(bm)
        cuts = [_cut(bm, way, start + (end - start) * part / 20) for part in range(1, 20)]
        cuts = [points for points in cuts if len(points) > 2]
        if end - start < 1e-4 or not cuts:
            return Fault("It is so small or so flat that its thickness can't be measured", objects_at(obj))
        # A cut through a slope is higher than the bar is thick.
        flattest = min(cuts, key=lambda points: max(point.z for point in points) - min(point.z for point in points))
        thick, thin = _across(flattest)
        if thin < 0.4 * thick:
            return Fault(f"It is flat like a ribbon: {_cm(thick)} one way and {_cm(thin)} the other", objects_at(obj))
        # A bar with few sides is a little thinner between its corners.
        if low - 0.0005 <= thick <= high + 0.0005:
            return OK
        return Fault(f"It is {_cm(thick)} thick. It should be from {low * 100:g} to {high * 100:g} cm", objects_at(obj))


def hangs_down(context, name: str, sag: float) -> Result:
    """The middle must be at least `sag` lower than both ends, in one soft curve, and off the ground."""
    with _open_solid(context, name) as (obj, bm, failure):
        if failure:
            return failure
        here = objects_at(obj)
        way, start, end = _way(bm)
        if end - start < 1e-4:
            return Fault("It goes straight up or has no length, so it does not hang between two places", here)
        steps, heights = 40, []
        for step in range(steps + 1):
            # The two ends themselves can be flat faces, so the first and the last cut are a little inside.
            points = _cut(bm, way, start + (end - start) * min(max(step / steps, 0.01), 0.99))
            if not points:
                return Fault("It has a gap, so it does not reach from one end to the other", here)
            low, high = (pick(point.z for point in points) for pick in (min, max))
            heights.append((low + high) / 2)
        lowest = min(range(steps + 1), key=lambda step: heights[step])
        drop = min(heights[0], heights[-1]) - heights[lowest]
        if drop < sag - 0.0005:
            where = f"only {_cm(drop)} lower" if drop > 0.005 else "not lower"
            return Fault(f"Its lowest place is {where} than its ends. It should be {sag * 100:g} cm or more", here)
        if not 0.25 * steps <= lowest <= 0.75 * steps:
            return Fault("It is lowest near one of its ends, not in the middle", here)
        slack = 0.02 + 0.03 * drop
        down, up = heights[: lowest + 1], heights[lowest:]
        if any(later > min(down[: i + 1]) + slack for i, later in enumerate(down)) or any(later < max(up[: i + 1]) - slack for i, later in enumerate(up)):
            return Fault("It goes up and down more than once. A rope hangs in one curve", here)
        # In a hanging rope the quarters are far down already. Two straight lines are only half way down there.
        quarters = [(heights[side] - heights[round((side + lowest) / 2)]) / max(heights[side] - heights[lowest], 1e-6) for side in (0, steps)]
        if median(quarters) < 0.58:
            return Fault("It goes down in straight lines and has a sharp bend. A rope hangs in a soft curve", here)
        if min(vert.co.z for vert in bm.verts) < 0.02:
            return Fault("It lies on the ground or goes through it", here)
        return OK


def touches(context, name: str, names: list[str], gap: float = 0.015) -> Result:
    """The model must touch each of these objects, or be in it."""
    with _open_solid(context, name) as (obj, bm, failure):
        if failure:
            return failure
        points = []
        for edge in bm.edges:
            one, other = (vert.co for vert in edge.verts)
            pieces = min(200, max(1, math.ceil((other - one).length / 0.01)))
            points += [one.lerp(other, step / pieces) for step in range(pieces + 1)]
        apart = []
        for wanted in names:
            with _open_solid(context, wanted) as (there, other, failure):
                if failure:
                    return failure
                tree = BVHTree.FromBMesh(other)
                near = [hit[3] for hit in map(tree.find_nearest, points) if hit[3] is not None]
                if not near:
                    return False, f'"{wanted}" has no faces to touch'
                if min(near) > gap:
                    apart.append((there, min(near)))
    if not apart:
        return OK
    words = " and ".join(f'{_cm(distance)} away from "{there.name}"' for there, distance in apart)
    return Fault(f"It is {words}. It must touch both", objects_at(obj, *(there for there, _distance in apart)))


def triangle_budget(context, name: str, at_most: int) -> Result:
    """What a game draws of the model: a face with four corners is two triangles."""
    with _open_solid(context, name) as (obj, bm, failure):
        if failure:
            return failure
        found = sum(len(face.verts) - 2 for face in bm.faces)
        return OK if found <= at_most else Fault(f"It has {found} triangles, needs {at_most} or fewer", objects_at(obj))


def ends_closed(context, name: str) -> Result:
    """No open edge: nobody can look into the bar."""
    with _open_solid(context, name) as (obj, bm, failure):
        if failure:
            return failure
        if not bm.faces:
            return Fault("It is only a line, so it has no ends to close", objects_at(obj))
        # The faces on the ends of a curve have points of their own, in the same places.
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
        rims = rules._open_loops(bm)
        if not rims:
            return OK
        return Fault("1 end is open. You can look into it" if len(rims) == 1 else f"{len(rims)} ends are open. You can look into them", objects_at(obj))


def size_applied(context, name: str, tolerance: float = 0.001) -> Result:
    """Scale must be 1, as in scale_applied, for a curve too."""
    problem = not_solid(context, name)
    if problem:
        return False, problem
    obj = context.scene.objects[name]
    if all(abs(axis - 1) <= tolerance for axis in obj.scale):
        return OK
    return Fault("Scale is ({:.3f}, {:.3f}, {:.3f}). Apply it with Ctrl + A > Scale".format(*obj.scale), objects_at(obj))


CURVE_RULES = {
    "tube_thickness": tube_thickness,
    "hangs_down": hangs_down,
    "touches": touches,
    "triangle_budget": triangle_budget,
    "ends_closed": ends_closed,
    "size_applied": size_applied,
}
rules.RULES |= CURVE_RULES


def is_a_curve(context, check: dict) -> bool:
    """Whether this check is one of these and its object is a curve, so that its hint makes sense."""
    obj = context.scene.objects.get(check.get("name", ""))
    return check["rule"] in CURVE_RULES and isinstance(obj, bpy.types.Object) and obj.type == "CURVE"
