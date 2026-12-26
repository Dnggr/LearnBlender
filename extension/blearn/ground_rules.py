"""The rules of lesson 9-04: the ground of an arena, one sheet with hills around a flat middle and a way in.

All of them measure in the world, straight down from above. "The middle" is the middle of the ground as seen from above,
and heights count from the flat place there. So the ground may stand anywhere and at any height.
"""

import math
from statistics import median
from typing import NamedTuple

from mathutils import Vector
from mathutils.bvhtree import BVHTree

from . import rules
from .places import Fault, mesh_at, objects_at
from .rules import OK, Result

DOWN = Vector((0, 0, -1))


class _Ground(NamedTuple):
    corners: list
    normals: dict
    tree: BVHTree
    low: Vector
    high: Vector

    @property
    def middle(self) -> Vector:
        return (self.low + self.high) / 2

    def hit(self, x: float, y: float) -> tuple[float, float] | None:
        """The height of the ground at a place and its slope in degrees there, or None where there is no ground."""
        place, normal, _face, _far = self.tree.ray_cast(Vector((x, y, self.high.z + 1)), DOWN)
        return None if place is None else (place.z, _slope(normal))

    def level(self, radius: float) -> float | None:
        """The height of the middle, or None when there is no ground."""
        found = [spot[0] for spot in map(lambda way: self.hit(*(self.middle.xy + way)), _round(radius)) if spot]
        return median(found) if found else None


def _slope(normal: Vector) -> float:
    return math.degrees(math.acos(min(1, abs(normal.normalized().z))))


def _round(radius: float) -> list[Vector]:
    """Places on rings around the middle, and the middle."""
    rings = max(1, round(radius / 0.4))
    return [Vector((0, 0)), *(Vector((math.cos(turn * math.pi / 12), math.sin(turn * math.pi / 12))) * radius * ring / rings for ring in range(1, rings + 1) for turn in range(24))]


def _ground_of(obj, bm) -> _Ground:
    corners = [obj.matrix_world @ vert.co for vert in bm.verts]
    # The numbers in bm itself can be old in Edit Mode.
    numbers = {vert: number for number, vert in enumerate(bm.verts)}
    faces = [[numbers[vert] for vert in face.verts] for face in bm.faces]
    used = [corners[number] for number in {number for face in faces for number in face}]
    low, high = (Vector(pick(point[axis] for point in used) for axis in range(3)) for pick in (min, max))
    normals = {}
    for part, face in zip(bm.faces, faces):
        area = sum((corners[one].cross(corners[other]) for one, other in zip(face, face[1:] + face[:1])), Vector())
        normals[part] = area.normalized()
    return _Ground(corners, normals, BVHTree.FromPolygons(corners, faces), low, high)


def _meters(length: float) -> str:
    return f"{length:.1f} m"


def ground_size(context, name: str, size: list[float], tolerance: float = 0.2) -> Result:
    """The ground must be this long along X and Y. Its height does not count."""
    with rules._open_shown(context, name) as (obj, bm, failure):
        if failure:
            return failure
        ground = _ground_of(obj, bm)
        found = ground.high - ground.low
        if all(abs(found[axis] - size[axis]) <= tolerance for axis in (0, 1)):
            return OK
        return Fault(f"It is {found.x:.1f} x {found.y:.1f} m, needs {size[0]:g} x {size[1]:g} m", objects_at(obj))


def one_sheet(context, name: str) -> Result:
    """The ground must be one sheet without holes that shows its front to the sky everywhere."""
    with rules._open_shown(context, name) as (obj, bm, failure):
        if failure:
            return failure
        ground = _ground_of(obj, bm)
        down = [face for face, normal in ground.normals.items() if normal.z < -0.01]
        if down:
            words = "All faces show" if len(down) == len(bm.faces) else "1 face shows" if len(down) == 1 else f"{len(down)} faces show"
            return Fault(f"{words} the back to the sky. A game shows only the front, so you would look through the ground", mesh_at(obj, bm, down, shown=True))
        upright = [face for face, normal in ground.normals.items() if normal.z <= 0.01]
        if upright:
            return Fault(f"{len(upright)} faces stand upright like a wall, or have no size" if len(upright) > 1 else "1 face stands upright like a wall, or has no size", mesh_at(obj, bm, upright, shown=True))
        rims = sorted(rules._open_loops(bm), key=len)
        if not rims:
            return Fault("It has no edge, so it is a closed body and not a sheet", objects_at(obj))
        if len(rims) > 1:
            inner = [vert for rim in rims[:-1] for vert in rim]
            words = "a hole, or a part" if len(rims) == 2 else f"{len(rims) - 1} holes, or parts"
            return Fault(f"It has {words} that is not joined" if len(rims) == 2 else f"It has {words} that are not joined", mesh_at(obj, bm, inner, shown=True))
        return OK


def flat_middle(context, name: str, radius: float, tolerance: float = 0.1) -> Result:
    """In a circle around the middle the ground may go up and down by `tolerance` in all."""
    with rules._open_shown(context, name) as (obj, bm, failure):
        if failure:
            return failure
        ground = _ground_of(obj, bm)
        spots = [ground.hit(*(ground.middle.xy + way)) for way in _round(radius)]
        if not all(spots):
            return Fault("There is no ground in a part of the middle", objects_at(obj))
        # A single point can stand up between two of the places that were measured.
        inside = [corner.z for corner in ground.corners if (corner.xy - ground.middle.xy).length <= radius + 0.01]
        heights = [spot[0] for spot in spots]
        rise = max(heights + inside) - min(heights + inside)
        if rise <= tolerance + 0.0005:
            return OK
        level = median(heights)
        off = [vert for vert, corner in zip(bm.verts, ground.corners) if (corner.xy - ground.middle.xy).length <= radius + 0.01 and abs(corner.z - level) > tolerance / 2]
        words = f"{rise * 100:.0f} cm" if rise < 1 else _meters(rise)
        return Fault(f"Within {radius:g} m of the middle it goes up and down by {words}. It may be {tolerance * 100:g} cm", mesh_at(obj, bm, off, shown=True) or objects_at(obj))


def hills_round(context, name: str, low: float, sides: int = 3, within: float = 3.0, share: float = 0.7) -> Result:
    """On this many sides there must be hills at least `low` higher than the middle, along most of the edge or close to it."""
    with rules._open_shown(context, name) as (obj, bm, failure):
        if failure:
            return failure
        ground = _ground_of(obj, bm)
        level = ground.level(2.0)
        size = ground.high - ground.low
        if level is None or min(size.x, size.y) < 2 * within:
            return Fault("It is too small, or it has no middle", objects_at(obj))
        inward = [0.1 + (within - 0.1) * step / 8 for step in range(9)]
        found = []
        for side in range(4):
            along, across = (1, 0) if side < 2 else (0, 1)
            high = 0
            for step in range(1, 40):
                at = ground.low[along] + size[along] * step / 40
                tops = []
                for depth in inward:
                    beside = ground.high[across] - depth if side % 2 else ground.low[across] + depth
                    spot = ground.hit(beside, at) if across == 0 else ground.hit(at, beside)
                    tops += [spot[0] - level] if spot else []
                high += bool(tops) and max(tops) >= low - 0.05
            found.append(high / 39)
        done = sum(part >= share for part in found)
        if done >= sides:
            return OK
        top = ground.high.z - level
        if top < low - 0.05:
            return Fault(f"Its highest place is {_meters(max(top, 0))} over the middle. The hills should be {low:g} m or higher", objects_at(obj))
        words = "No side has" if done == 0 else "Only 1 side has" if done == 1 else f"Only {done} sides have"
        return Fault(f"{words} hills of {low:g} m along most of the edge. It should be {sides} sides", objects_at(obj))


def way_in(context, name: str, width: float, slope: float = 45.0, rise: float = 0.5) -> Result:
    """From the edge to the middle there must be a way this wide, nearly as low as the middle and nowhere steeper than `slope`."""
    with rules._open_shown(context, name) as (obj, bm, failure):
        if failure:
            return failure
        ground = _ground_of(obj, bm)
        level = ground.level(1.0)
        size = ground.high - ground.low
        if level is None or min(size.x, size.y) < 4:
            return Fault("It is too small, or it has no middle", objects_at(obj))
        if max(size.x, size.y) > 200:
            # The search below looks at every half meter.
            return Fault(f"It is {_meters(max(size.x, size.y))} long, so it is far too large to look for a way in", objects_at(obj))
        cell = 0.5
        across, along = (max(2, round(size[axis] / cell)) for axis in (0, 1))
        spots = {(i, j): ground.hit(ground.low.x + (i + 0.5) * size.x / across, ground.low.y + (j + 0.5) * size.y / along) for i in range(across) for j in range(along)}
        low = {at for at, spot in spots.items() if spot and abs(spot[0] - level) <= rise}
        easy = {at for at in low if spots[at][1] <= slope + 0.1}
        reach = max(0, math.ceil((width - cell) / 2 / cell - 0.01))
        near = [(i, j) for i in range(-reach, reach + 1) for j in range(-reach, reach + 1) if math.hypot(i, j) * cell <= width / 2]

        def leads_out(free: set) -> bool:
            """Whether someone as wide as the way gets from the middle to the edge. What is beyond the edge stops nobody."""
            wide = {(i, j) for i, j in free if all((i + x, j + y) in free or (i + x, j + y) not in spots for x, y in near)}
            start = [at for at in wide if math.hypot(at[0] - across / 2, at[1] - along / 2) * cell <= 1.5]
            seen, todo = set(start), start
            while todo:
                i, j = todo.pop()
                if i in (0, across - 1) or j in (0, along - 1):
                    return True
                for step in ((i + 1, j), (i - 1, j), (i, j + 1), (i, j - 1)):
                    if step in wide and step not in seen:
                        seen.add(step)
                        todo.append(step)
            return False

        if leads_out(easy):
            return OK
        if leads_out(low):
            heights = {face: (obj.matrix_world @ face.calc_center_median()).z for face in bm.faces}
            steep = [face for face, normal in ground.normals.items() if _slope(normal) > slope + 0.1 and abs(heights[face] - level) <= rise]
            return Fault(f"The way in is steeper than {slope:g} degrees in a place. The fighter can't walk up there", mesh_at(obj, bm, steep, shown=True) or objects_at(obj))
        rim = [(i, 0) for i in range(across)] + [(across - 1, j) for j in range(along)] + [(i, along - 1) for i in reversed(range(across))] + [(0, j) for j in reversed(range(along))]
        longest = run = 0
        for at in rim + rim:
            run = run + 1 if at in low else 0
            longest = max(longest, min(run, len(rim)))
        if longest * cell >= width:
            return Fault(f"The edge is low in a place, but hills stand between it and the middle. The way must be {width:g} m wide all along", objects_at(obj))
        if longest == 0:
            return Fault("There is no way in: the edge is high, or deep, on all sides", objects_at(obj))
        return Fault(f"The widest opening is about {_meters(longest * cell)}. It must be {width:g} m or wider", objects_at(obj))


def soft_slopes(context, name: str, steepest: float = 60.0, bend: float = 60.0) -> Result:
    """No face may be steeper than `steepest`, and no two faces side by side may turn by more than `bend`, as at a spike or a step."""
    with rules._open_shown(context, name) as (obj, bm, failure):
        if failure:
            return failure
        ground = _ground_of(obj, bm)
        steep = [face for face, normal in ground.normals.items() if _slope(normal) > steepest + 0.1]
        if steep:
            top = max(_slope(ground.normals[face]) for face in steep)
            words = "1 face is" if len(steep) == 1 else f"{len(steep)} faces are"
            return Fault(f"{words} steeper than {steepest:g} degrees, up to {top:.0f}. That is a spike or a wall, not a hill", mesh_at(obj, bm, steep, shown=True))
        sharp = []
        for edge in bm.edges:
            if len(edge.link_faces) == 2:
                one, other = (ground.normals[face] for face in edge.link_faces)
                if one.angle(other, 0) > math.radians(bend + 0.1):
                    sharp.append(edge)
        if sharp:
            words = "At 1 edge" if len(sharp) == 1 else f"At {len(sharp)} edges"
            return Fault(f"{words} the ground turns by more than {bend:g} degrees, as at a step", mesh_at(obj, bm, sharp, shown=True))
        return OK


GROUND_RULES = {
    "ground_size": ground_size,
    "one_sheet": one_sheet,
    "flat_middle": flat_middle,
    "hills_round": hills_round,
    "way_in": way_in,
    "soft_slopes": soft_slopes,
}
rules.RULES |= GROUND_RULES
