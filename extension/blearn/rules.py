"""Check rules. Each one looks at the scene and says whether the exercise is right.

Rules only read. They never call an operator, switch mode or write to an object.
The rules about the saved file, at the end, also read the folder of the open file. They
never write there.
"""

import functools
import itertools
import math
import os
import re
from collections.abc import Callable, Iterable
from contextlib import contextmanager
from typing import NamedTuple

import bmesh
import bpy
import numpy
from mathutils import Matrix, Vector
from mathutils.geometry import barycentric_transform, box_fit_2d, closest_point_on_tri, convex_hull_2d, intersect_line_line, intersect_ray_tri
from mathutils.kdtree import KDTree
from mathutils.bvhtree import BVHTree

from . import arrays
from .places import Fault, Place, mesh_at, objects_at, place_of, together
from .press import kept, kept_open

# (ok, detail). detail is "" when ok, else one sentence for the user. A `Fault` is one too, and
# knows where the problem is, for the button Show me. See places.py.
Result = tuple[bool, str]

OK: Result = (True, "")


def object_exists(context, name: str, mesh: bool = False, shown: bool = False) -> Result:
    """An object with exactly this name must be in the scene. With `mesh`, it must be a mesh, and with `shown` not hidden.

    When there is none, the message names an object whose name is nearly the same, or whose
    mesh has the name: those are the two ways a rename goes wrong.
    """
    obj = context.scene.objects.get(name)
    if obj is None:
        missing = f'No object named "{name}" in this scene'
        near, words = _near_name(context, name)
        return Fault(f"{missing}. {words}" if near else missing, objects_at(near))
    if mesh and obj.type != "MESH":
        return Fault(not_a_mesh(context, name), objects_at(obj))
    if shown and not obj.visible_get(view_layer=context.view_layer):
        if not obj.hide_get(view_layer=context.view_layer):
            return False, _why_hidden(context, name)
        return False, f'"{name}" is there, but it is hidden. In Object Mode, press Alt + H with the mouse over the model'
    return OK


# What the other parts of the Add menu make, in the words of that menu.
_KINDS = {
    "CURVE": "a curve",
    "SURFACE": "a surface",
    "META": "a metaball",
    "FONT": "a text",
    "EMPTY": "an empty",
    "LIGHT": "a light",
    "CAMERA": "a camera",
}


def _near_name(context, name: str) -> tuple:
    """An object that was nearly given this name and what to say about it, or None and ""."""

    def plain(text: str) -> str:
        return "".join(text.split()).lower()

    for obj in context.scene.objects:
        if plain(obj.name) == plain(name):
            return obj, (
                f'There is one named "{obj.name}". The name must be the same letter for letter, '
                "with the same capital letters and spaces"
            )
    for obj in context.scene.objects:
        if obj.data is not None and obj.data.name == name:
            return obj, (
                f'The mesh inside "{obj.name}" has that name, but the object itself does not'
                if obj.type == "MESH"
                else f'The data inside "{obj.name}" has that name, but the object itself does not'
            )
    return None, ""


def scale_applied(context, name: str, tolerance: float = 0.001, modifiers: bool = False) -> Result:
    """With `modifiers` the mesh can be lines alone, because only its modifiers make the faces."""
    with (_open_shown if modifiers else _open_mesh)(context, name) as (obj, _bm, failure):
        if failure:
            return failure
        if all(abs(axis - 1.0) <= tolerance for axis in obj.scale):
            return OK
        if min(abs(axis) for axis in obj.scale) < 0.0005:
            # Applying this would leave the mesh flat for good.
            return False, f'The scale of "{name}" is 0, so it has no size. Press Alt + S in Object Mode'
        x, y, z = obj.scale
        return False, (
            f"Scale is ({x:.3f}, {y:.3f}, {z:.3f}). Apply it with Ctrl + A > Scale"
        )


def no_ngons(context, name: str, modifiers: bool = False) -> Result:
    with (_open_shown if modifiers else _open_mesh)(context, name) as (obj, bm, failure):
        if failure:
            return failure
        ngons = [face for face in bm.faces if len(face.verts) > 4]
        if not ngons:
            return OK
        faces = "1 face has" if len(ngons) == 1 else f"{len(ngons)} faces have"
        return Fault(f"{faces} more than 4 sides", mesh_at(obj, bm, ngons, modifiers))


def ground_contacts(context, name: str, count: int, min_length: float = 0.0, tolerance: float = 0.01) -> Result:
    """Count the separate places the object rests on.

    The floor is the object's own lowest point, so a table that was moved or
    lifted off the grid still passes. Vertices without a face are ignored: they
    are easy to leave behind and can't be seen on the finished model.

    With `min_length` the largest part of the underside must be that many metres above the floor.
    """
    with _open_mesh(context, name) as (obj, bm, failure):
        if failure:
            return failure
        heights = {
            vert: (obj.matrix_world @ vert.co).z for vert in bm.verts if vert.link_faces
        }
        floor = min(heights.values())
        touching = {vert for vert, z in heights.items() if z - floor <= tolerance}
        found = _count_groups(touching)
        if found == count:
            underside = _main_level(obj, bm, down=True) if min_length else None
            if underside is not None and underside - floor < min_length - tolerance:
                return Fault(f"The legs are only {underside - floor:.2f} m long, needs at least {min_length:g} m", mesh_at(obj, bm, touching))
            return OK
        places = "1 place" if found == 1 else f"{found} places"
        return Fault(f"Rests on {places}, needs {count}", mesh_at(obj, bm, touching))


def top_coverage(
    context,
    name: str,
    at_most: float,
    min_height: float = 0.0,
    along_long_side: bool = False,
    tolerance: float = 0.01,
) -> Result:
    """Limit how much of the object, seen from above, is at its highest level.

    A flat table top is all at one height, so it covers 100%. With a backrest,
    only the backrest's upper side is at the highest level. Like
    ground_contacts, this ignores vertices without a face.

    The limit has a slack of 0.1%, so rounding errors, which change when the
    object is rotated, can't decide a shape that is exactly at the limit.

    With `min_height` the highest part must be that many metres above the largest part that
    faces up, such as a seat. With `along_long_side` it must also run along a long side of the
    object, over at least half of its length: four posts are no backrest.
    """
    with _open_mesh(context, name) as (obj, bm, failure):
        if failure:
            return failure
        matrix = obj.matrix_world
        mirrored = matrix.determinant() < 0  # this turns the corner order round
        faces = {face: [matrix @ vert.co for vert in face.verts] for face in bm.faces}
        highest = max(corner.z for corners in faces.values() for corner in corners)
        total = top = 0.0
        at_the_top = []
        for face, corners in faces.items():
            normal = _area_normal(corners)
            area = normal.length
            up = -normal.z if mirrored else normal.z
            if up <= 0.5 * area:
                continue
            total += area
            if all(highest - corner.z <= tolerance for corner in corners):
                top += area
                at_the_top.append(face)
        if total == 0:
            return False, f'"{name}" has no faces that point up'
        if top / total <= at_most + 0.001:
            level = _main_level(obj, bm)
            tall = {vert for vert in bm.verts if vert.link_faces and (matrix @ vert.co).z > (level + highest) / 2}
            if highest - level < min_height - tolerance:
                return Fault(f"The highest part rises only {highest - level:.2f} m, needs at least {min_height:g} m", mesh_at(obj, bm, tall))
            problem = _not_along_long_side(obj, bm, tall) if along_long_side else ""
            if problem:
                return Fault(problem, mesh_at(obj, bm, tall))
            return OK
        # Rounded up and down, so the first number is always the larger one. The
        # 0.01 keeps a rounding error from turning 25% into 26%, or 29% into 28%.
        covered = math.ceil(100 * top / total - 0.01)
        limit = math.floor(100 * at_most + 0.01)
        return Fault(
            f"The highest part covers {covered}% of the object seen from above, "
            f"needs {limit}% or less",
            mesh_at(obj, bm, at_the_top),
        )


def _main_level(obj, bm, down: bool = False) -> float | None:
    """The height at which the faces that look up have half of their area below them, or those that look down.

    That is the seat of a bench, or its underside: the legs and the backrest are small beside it.
    """
    matrix = obj.matrix_world
    way = (-1 if matrix.determinant() < 0 else 1) * (-1 if down else 1)
    levels = []
    for face in bm.faces:
        corners = [matrix @ vert.co for vert in face.verts]
        normal = _area_normal(corners)
        if way * normal.z > 0.5 * normal.length:
            levels.append((sum(corner.z for corner in corners) / len(corners), normal.length))
    left = sum(area for _level, area in levels) / 2
    for level, area in sorted(levels):
        left -= area
        if left <= 0:
            return level
    return None


def _not_along_long_side(obj, bm, tall: set) -> str:
    """Why the tallest part does not run along a long side of the object, by its own X and Y, or "".

    An object that is about as wide as it is long has no long side, so there any side will do.
    """
    scale = obj.matrix_world.to_scale()

    def extent(verts, axis):
        places = [vert.co[axis] * abs(scale[axis]) for vert in verts]
        return max(places) - min(places)

    whole = [vert for vert in bm.verts if vert.link_faces]
    short, long = sorted((0, 1), key=lambda axis: extent(whole, axis))
    length = extent(whole, long)
    has_long_side = length > 1.2 * extent(whole, short)
    part = max(_groups(tall), key=lambda group: max(extent(group, 0), extent(group, 1)))
    lean_on = max(extent(part, 0), extent(part, 1)) >= 0.5 * extent(whole, short)
    if has_long_side and lean_on and extent(part, short) > extent(part, long):
        return "The highest part runs along a short side, not along a long one"
    found = extent(part, long) if has_long_side and lean_on else max(extent(part, 0), extent(part, 1))
    if found < 0.5 * length:
        return f"The highest part is only {found:.2f} m long, and the long side is {length:.2f} m. It must be in one piece and at least half as long"
    return ""


def top_parts(
    context,
    name: str,
    count: int,
    min_height: float = 0.0,
    tolerance: float = 0.01,
    modifiers: bool = False,
) -> Result:
    """Count the separate parts that reach the object's highest level.

    Four equal battlements on a wall are 4, and a flat top is 1. A part that is
    lower than the highest one does not count. The opposite of ground_contacts.

    With `min_height` the parts must also rise that many metres above the next
    level that faces up. Lines cut around a part add no such level, and neither
    does a slanted tip. See _top_rise.

    With `modifiers` the parts are counted on the mesh as the object's modifiers
    make it, so a half with a Mirror modifier counts on both sides. See _open_result.
    """
    with (_open_result if modifiers else _open_mesh)(context, name) as (obj, bm, failure):
        if failure:
            return failure
        found = len(_top_parts(obj, bm, tolerance))
        if found == count:
            rise = _top_rise(obj, bm, tolerance)
            if rise is None or rise >= min_height - tolerance:
                return OK
            return False, f"The parts at the top rise only {rise:.2f} m, needs at least {min_height:g} m"
        parts = "1 part reaches" if found == 1 else f"{found} separate parts reach"
        return False, f"{parts} the full height, needs {count}"


def top_parts_even(
    context,
    name: str,
    difference: float = 0.1,
    both_ends: bool = False,
    tolerance: float = 0.01,
) -> Result:
    """Check that the parts top_parts counts stand in an even row.

    They must all be equally wide, and so must the gaps between them. The parts
    are measured along the row, so the object can be turned. `difference` is how
    much narrower the narrowest may be than the widest: 0.1 is 10%.

    Widths matter as well as gaps. Cuts that were made together and then slid
    keep equal gaps, and only the first and last part show that they moved.

    With `both_ends` the row must also start and end where the object does. One
    cut too many leaves a flat strip at the end, with equal widths and gaps.
    """
    with _open_mesh(context, name) as (obj, bm, failure):
        if failure:
            return failure
        parts = _top_parts(obj, bm, tolerance)
        if len(parts) < 2:
            return False, "Only 1 part reaches the full height, so there is no spacing to measure"
        centers = [sum(part, Vector((0.0, 0.0, 0.0))) / len(part) for part in parts]
        first = max(centers, key=lambda center: (center - centers[0]).length)
        last = max(centers, key=lambda center: (center - first).length)
        row = (last - first).normalized()
        along = [[corner.dot(row) for corner in part] for part in parts]
        spans = sorted((min(part), max(part)) for part in along)
        widths = [end - start for start, end in spans]
        gaps = [after[0] - before[1] for before, after in zip(spans, spans[1:])]
        if min(gaps) <= tolerance:
            return False, "Some parts at the top touch each other, but there should be a gap between them"
        for what, sizes in (("parts at the top", widths), ("gaps at the top", gaps)):
            smallest, largest = min(sizes), max(sizes)
            if smallest < largest * (1 - difference):
                return False, (
                    f"The {what} are {smallest:.2f} m to {largest:.2f} m wide, "
                    "but should all be equally wide"
                )
        if both_ends:
            ends = [(obj.matrix_world @ vert.co).dot(row) for vert in bm.verts if vert.link_faces]
            flat = (spans[0][0] - min(ends) > tolerance) + (max(ends) - spans[-1][1] > tolerance)
            if flat:
                return False, (
                    f"The top is flat at {'both ends' if flat == 2 else 'one end'}, but should start "
                    "and end with a raised part. You need one cut fewer than strips, so count the strips"
                )
        return OK


def sunken_panels(context, name: str, count: int) -> Result:
    """Count the flat areas that lie deeper than everything around them.

    See _sunken_panels for what counts. They may be on any side of the object.
    """
    with _open_mesh(context, name) as (obj, bm, failure):
        if failure:
            return failure
        depths, problem = _sunken_panels(obj, bm)
        if problem:
            return False, problem
        found = len(depths)
        if found == count:
            return OK
        panels = "1 sunken panel" if found == 1 else f"{found} sunken panels"
        return False, f"Has {panels}, needs {count}"


def panel_depth(context, name: str, depth: float, tolerance: float = 0.01) -> Result:
    """Every sunken panel must be `depth` metres deep. sunken_panels checks how many there are."""
    with _open_mesh(context, name) as (obj, bm, failure):
        if failure:
            return failure
        depths, problem = _sunken_panels(obj, bm)
        if problem:
            return False, problem
        if not depths:
            return False, "There is no sunken panel to measure"
        worst = max(depths, key=lambda found: abs(found - depth))
        # The small extra keeps a rounding error from failing a panel exactly at the limit.
        if abs(worst - depth) <= tolerance + 1e-5:
            return OK
        panel = "The panel is" if len(depths) == 1 else "At least one panel is"
        return False, f"{panel} {worst:.3f} m deep, needs {depth:.3f} m"


def no_crossed_faces(context, name: str) -> Result:
    """No face may have edges that cross each other, as an inset that is too wide makes."""
    with _open_mesh(context, name) as (obj, bm, failure):
        if failure:
            return failure
        crossed = _crossed_faces(obj, bm)
        if not crossed:
            return OK
        faces = "1 face is" if len(crossed) == 1 else f"{len(crossed)} faces are"
        return Fault(f"{faces} folded over, with edges that cross", mesh_at(obj, bm, crossed))


def mirror_modifier(context, name: str, axis: str = "X") -> Result:
    """The object must have one Mirror modifier that is switched on and mirrors along `axis` only.

    `axis` is one or more of X, Y and Z. The other mirror rules measure the mesh
    against a plane through the object's origin, so the settings that move or
    cut that plane must be as Blender sets them: no Mirror Object, no Bisect,
    and Merge on at a small distance. Each message names something the panel shows.
    """
    with _open_mesh(context, name) as (obj, _bm, failure):
        if failure:
            return failure
        mirrors = [modifier for modifier in obj.modifiers if modifier.type == "MIRROR"]
        if not mirrors:
            return False, f'"{name}" has no Mirror modifier'
        if len(mirrors) > 1:
            return False, (
                f'"{name}" has {len(mirrors)} Mirror modifiers, needs 1. '
                "Click the X in the top row of a panel you don't need"
            )
        mirror = mirrors[0]
        if not mirror.show_viewport:
            return False, (
                "The Mirror modifier is switched off in the viewport. "
                "Click the icon called Realtime in the top row of its panel"
            )
        # A check in Edit Mode would otherwise see another mesh than one in Object Mode.
        if not mirror.show_in_editmode:
            return False, (
                "The Mirror modifier is switched off in Edit Mode. "
                "Click the icon called Edit Mode in the top row of its panel"
            )
        wanted = "".join(letter for letter in "XYZ" if letter in axis.upper())
        found = "".join(letter for letter, on in zip("XYZ", mirror.use_axis) if on)
        if found != wanted:
            along = " and ".join(found) or "no axis"
            needed = " and ".join(wanted)
            return False, (
                f"The Mirror modifier mirrors along {along}, needs {needed} only. In its row called Axis, "
                f"click the letters until only {needed} {'is' if len(wanted) == 1 else 'are'} highlighted"
            )
        if mirror.mirror_object is not None:
            return False, (
                f'The Mirror modifier has a Mirror Object, "{mirror.mirror_object.name}". '
                f'Clear that field, so the middle is at the origin of "{name}"'
            )
        if any(mirror.use_bisect_axis[number] for number in _axis_numbers(axis)):
            return False, "Bisect is on in the Mirror modifier. Switch it off, so nothing is cut away"
        if not mirror.use_mirror_merge:
            return False, (
                "Merge is off in the Mirror modifier, so the two halves touch but are not joined. "
                "Tick Merge in its panel"
            )
        if mirror.merge_threshold > 0.0101:
            return False, (
                f"The number beside Merge in the Mirror panel is {mirror.merge_threshold:.3g} m. "
                "Set it to 0.001 m, so only the points in the middle are joined"
            )
        return OK


def mirror_one_side(context, name: str, axis: str = "X", tolerance: float = 0.0005) -> Result:
    """Only one half may be modelled: the mesh must stay on one side of the mirror plane.

    The plane goes through the object's origin, square to `axis`, as the plane
    of a Mirror modifier does. Points within `tolerance` of it count as on it,
    in the object's own units. It is half of what Merge joins unless that is
    changed, because a point and its copy are twice as far apart. This looks at
    the mesh itself and not at the copy a modifier makes, and it ignores
    vertices that belong to no face.
    """
    with _open_mesh(context, name) as (obj, bm, failure):
        if failure:
            return failure
        for number in _axis_numbers(axis):
            along = {vert: vert.co[number] for vert in bm.verts if vert.link_faces}
            sides = [[vert for vert, at in along.items() if at * way > tolerance] for way in (-1, 1)]
            if all(sides):
                # The side with fewer points is the one that came across.
                return Fault(
                    f'Parts of "{name}" lie on both sides of the middle, '
                    "but only one half should be modelled",
                    mesh_at(obj, bm, min(sides, key=len)),
                )
        return OK


def mirror_joined(context, name: str, axis: str = "X", tolerance: float = 0.0005) -> Result:
    """The open side of the half must lie in the mirror plane, where the mirror closes it.

    An open side is a loop of edges with a face on one side only. A loop that
    touches the plane must lie in it all the way around, and at least one must
    touch it. A hole next to the open side is part of the same loop. Other holes in the mesh are not judged. See mirror_one_side for
    the plane and `tolerance`.
    """
    with _open_mesh(context, name) as (obj, bm, failure):
        if failure:
            return failure
        numbers = _axis_numbers(axis)

        def in_middle(vert):
            return any(abs(vert.co[number]) <= tolerance for number in numbers)

        loops = _open_loops(bm)
        if not loops:
            return False, f'"{name}" is closed all round, but a half needs an open side in the middle'
        touching = [loop for loop in loops if any(in_middle(vert) for vert in loop)]
        if not touching:
            along = [vert.co[numbers[0]] for vert in bm.verts if vert.link_faces]
            open_side = mesh_at(obj, bm, set().union(*loops))
            if min(along) < -tolerance and max(along) > tolerance:
                return Fault(f'The open side of "{name}" lies past the middle, so the two halves overlap', open_side)
            if min(abs(value) for value in along) > tolerance:
                return Fault(
                    f'The open side of "{name}" does not reach the middle, '
                    "so there is a gap between the two halves",
                    open_side,
                )
            return False, f'"{name}" is closed in the middle, but a half needs its open side there'
        beside = [vert for loop in touching for vert in loop if not in_middle(vert)]
        if beside:
            return Fault(
                f'The open side of "{name}" has points that are not in the middle, '
                "or a face next to it is missing",
                mesh_at(obj, bm, beside),
            )
        return OK


def mirror_no_inner_faces(
    context, name: str, axis: str = "X", tolerance: float = 0.001
) -> Result:
    """No face may lie flat in the mirror plane, where it ends up inside the mirrored model.

    Extruding a face that touches the middle makes one, unless Clipping is on.
    Faces without area, which a cancelled extrude leaves behind, can't be seen
    and are ignored. See mirror_one_side for the plane and `tolerance`.
    """
    with _open_mesh(context, name) as (obj, bm, failure):
        if failure:
            return failure
        inner = [
            face
            for face in bm.faces
            if face.calc_area() > 1e-8
            and any(all(abs(vert.co[number]) <= tolerance for vert in face.verts) for number in _axis_numbers(axis))
        ]
        if inner:
            return Fault(
                f'At least one face of "{name}" lies flat in the middle, '
                "hidden between the two halves",
                mesh_at(obj, bm, inner),
            )
        return OK


def face_count(context, name: str, count: int) -> Result:
    """The mesh must have exactly `count` faces, as a shape has that is only moved and not cut.

    The message never says how many there are. Faces that a cancelled tool left
    behind have no size or lie on top of others, so nobody can count them on the model.
    """
    with _open_mesh(context, name) as (_obj, bm, failure):
        if failure:
            return failure
        found = len(bm.faces)
        if found == count:
            return OK
        if found > count:
            return False, (
                f"Has more than {count} faces, and some of them may lie hidden on top of others"
            )
        return False, f"Has fewer than {count} faces"


def top_slope(
    context, name: str, drop: float, low: float | None = None, tolerance: float = 0.02
) -> Result:
    """The top of the object must be one flat slope that goes down `drop` metres.

    The top is every face that points up, see _top_faces. Its corners must lie in
    one plane, and the highest must be `drop` metres above the lowest. With `low`
    the lowest must also be that many metres above the object's own lowest point,
    which tells a ramp from a block whose edge went up instead of down.

    Heights are measured in the world, so the object can stand anywhere and be
    turned around the Z axis. Faces without area are ignored.

    Which way the faces point is not what this rule is about, so a mesh that is
    inside out is read the other way around: then its bottom is what points up.
    A top that was pushed down through the bottom also holds less than no
    space, so the first reading stands when it found a slope to talk about.

    Two faces with the same corners are what a cancelled extrude leaves. Nobody
    sees them, and one can point down where the other points up, so the top is
    then not called bent.
    """
    with _open_mesh(context, name) as (obj, bm, failure):
        if failure:
            return failure
        turned = obj.matrix_world.to_3x3()
        mirrored = -1.0 if turned.determinant() < 0 else 1.0  # this turns the corner order round
        corners, normals = [], []
        for face in bm.faces:
            points = [turned @ vert.co for vert in face.verts]
            normal = _area_normal(points) * mirrored
            if normal.length > 1e-8:
                corners.append(points)
                normals.append(normal)
        result = _slope_of(corners, normals, drop, low, tolerance)
        if not result[0] and _volume(corners, normals) < 0:
            other = _slope_of(corners, [-normal for normal in normals], drop, low, tolerance)
            if other[0] or result[1] in (_NO_TOP, _LEVEL_TOP):
                result = other
        if result[1] == _BENT_TOP:
            places = {frozenset(tuple(point) for point in points) for points in corners}
            if len(places) < len(corners):
                return False, "Some faces lie on top of each other, so the top can't be measured"
        return result


def no_intersecting_faces(context, name: str, modifiers: bool = False) -> Result:
    """No face may pass through another one, as the faces of a bevel that is too wide do.

    Faces that only touch, or that share an edge or a corner, are fine.
    """
    with (_open_shown if modifiers else _open_mesh)(context, name) as (obj, bm, failure):
        if failure:
            return failure
        crossing = _crossing_faces(*_welded(obj, bm))
        if crossing:
            return Fault("Some faces pass through each other", mesh_at(obj, bm, crossing, modifiers))
        return OK


def no_sharp_edges(
    context, name: str, max_angle: float = 80.0, min_width: float = 0.0, closed: bool = False
) -> Result:
    """No edge may be sharp: where two faces meet, the surface turns `max_angle` degrees at most.

    A box turns 90 degrees at each of its 12 edges. A bevel leaves turns of 45
    degrees, or 60 where two bevels meet at a corner. Angles are measured in the
    world, and an edge that points inward counts like one that points outward.

    With `min_width`, in metres, the surface may not turn that much within that
    distance either. A bevel that is too narrow to see then leaves its edge
    sharp, and so does a bevel so wide that only a sliver of a face is left.

    The rule reads the mesh. A modifier that is not applied changes what is shown
    and not the mesh, and the message says so. Edges where more than two faces meet
    are skipped, and so are edges with a face on one side only: a model that misses
    a face can pass, unless `closed` is on.
    """
    with _open_mesh(context, name) as (obj, bm, failure):
        if failure:
            return failure
        points, faces = _welded(obj, bm)
        crossing = _crossing_faces(points, faces)
        if crossing:
            return Fault("Some faces pass through each other, so the edges can't be judged", mesh_at(obj, bm, crossing))
        normals = _face_normals(obj, faces)
        sharp = _sharp_edges(faces, normals, max_angle)
        if sharp:
            place = mesh_at(obj, bm, _edges_at(obj, bm, sharp))
            if _modifiers_change_shape(context, obj, bm):
                return Fault(
                    "Some edges are still sharp in the mesh itself. "
                    "A modifier that is not applied only changes what you see",
                    place,
                )
            return Fault("Some edges are still sharp", place)
        narrow = _turns_within(points, faces, normals, max_angle, min_width) if min_width > 0 else None
        if narrow:
            return Fault(
                "Some edges still look sharp, because the bevel is too narrow to see "
                "or leaves only a thin strip of a side",
                mesh_at(obj, bm, _edges_at(obj, bm, narrow)),
            )
        rim = [edge for edge, beside in _faces_beside(faces).items() if len(beside) == 1] if closed else None
        if rim:
            return Fault("A face is missing, so the surface has a hole", mesh_at(obj, bm, _edges_at(obj, bm, rim)))
        return OK
def narrow_rings(
    context, name: str, count: int, at_most: float = 0.9, tolerance: float = 0.01, ends_widest: bool = False
) -> Result:
    """Count the rings around the object that are narrower than what is above and below them.

    A post with a waist has 1. A bottle has none, because nothing above its neck is
    wider. A ring is two or more levels next to each other that each reach at most
    `at_most` times as far from their middle as the widest level below them and the
    widest level above them. See _profiles for what a level is. Above and below are
    along the object's own Z axis, so the object may lean or lie on its side.
    Each separate part of the mesh is measured on its own, so a lid does not turn
    the neck under it into a ring.

    A single narrow level is a line and not a ring, and a ring that is squeezed to
    almost nothing is no ring either, from all sides or from two.

    Widths can't tell a ring that was scaled with -0.5 from one scaled with 0.5: its
    points are as far from the middle, on the other side. The faces above and below
    it then cross in the middle. So an edge that crosses over fails the whole model.
    A ring that was turned more than an eighth of the way around fails it too.

    With `ends_widest` no level may be wider than the top and the bottom. Without it, a
    ring also counts when the lines above and below it were made wider instead.
    """
    with _open_mesh(context, name) as (obj, bm, failure):
        if failure:
            return failure
        if any(not edge.link_faces and all(vert.link_faces for vert in edge.verts) for edge in bm.edges):
            return False, "Some faces were deleted and only their edges are left. Press Ctrl + Z until they are back"
        profiles, crossed, twisted = _profiles(obj, bm, tolerance)
        if profiles is None:
            return False, (
                "Some points are not level with the points next to them, so the rings can't "
                "be measured. Press Ctrl + Z until the lines around the model are level again"
            )
        if crossed:
            return False, (
                "A ring is turned inside out. Its points went through the middle to the other "
                "side, so the model is pinched above and below the ring. A minus sign before "
                "the number does that, as in -0.5. Press Ctrl + Z until the pinch is gone, "
                "then scale the ring with a number between 0 and 1"
            )
        if twisted:
            return False, (
                "A ring was turned, so the faces above and below it are twisted. "
                "Press Ctrl + Z until they are straight again, and scale the ring without turning it"
            )
        found = lines = 0
        shut = flat = aside = bulging = False
        for levels in profiles:
            widths = _widths(levels)
            bulging = bulging or max(widths[0], widths[-1]) < SAME_WIDTH * max(widths)
            middles = [sum(points[:own], Vector((0.0, 0.0))) / own for points, own in levels]
            # A cut on one side of a line gives it more points there, and that is not a move. The outline stays.
            outlines = [_middle_of_outline(points[:own], middle) for (points, own), middle in zip(levels, middles)]
            widest = _thickness(levels[widths.index(max(widths))][0])
            for ring in _narrow_runs(widths, at_most):
                if min(widths[number] for number in ring) <= SHUT_WIDTH * max(widths):
                    shut = True
                elif len(ring) == 1:
                    lines += 1
                elif min(
                    _thickness(levels[number][0]) / (widest * widths[number]) for number in ring
                ) < FLAT / max(widths):
                    flat = True
                elif all(
                    (
                        sum((centers[number] for number in ring), Vector((0.0, 0.0))) / len(ring)
                        - (centers[ring[0] - 1] + centers[ring[-1] + 1]) / 2
                    ).length > ASIDE * min(widths[ring[0] - 1], widths[ring[-1] + 1])
                    for centers in (middles, outlines)
                ):
                    aside = True
                else:
                    found += 1
        if found == count:
            if ends_widest and bulging:
                return False, (
                    "A line around the model is wider than the top and the bottom. "
                    "Press Ctrl + Z until it is as wide as before, then make a ring narrower instead"
                )
            return OK
        if found:
            rings = "1 narrow ring" if found == 1 else f"{found} narrow rings"
            return False, f"Has {rings}, needs {count}"
        if aside:
            return False, (
                "A ring was moved to one side, so it is not in the middle any more. "
                "Press Ctrl + Z until it is back, and scale it without moving it"
            )
        if shut:
            return False, (
                "A ring is squeezed shut or almost shut, so hardly anything is left of its width"
            )
        if flat:
            return False, (
                "A ring is squeezed flat from two sides, so it is much thinner one way than the other. "
                "Press Ctrl + Z until it is round again"
            )
        if lines > 1:
            return False, (
                "Some narrow lines have a wider line between them, so they don't make one ring. "
                "Press Ctrl + Z until those lines are as wide as before, "
                "then scale one whole ring of faces"
            )
        if lines:
            return False, (
                "Only one line around the model is narrower than the parts above and below it. "
                "A ring of faces has two. Press Ctrl + Z until that line is as wide as before, "
                "then scale one whole ring of faces"
            )
        return False, _why_no_ring(profiles)


def no_doubled_vertices(context, name: str, distance: float = 0.0001, modifiers: bool = False) -> Result:
    """No two vertices may be closer together than `distance`, as those of parts that are not joined are.

    The distance is measured in the mesh, as Merge by Distance does, and starts at that
    tool's own default. A vertex exactly that far away does not count, so a mesh that was
    just merged always passes. Vertices that belong to no face count too.
    """
    with (_open_shown if modifiers else _open_mesh)(context, name) as (obj, bm, failure):
        if failure:
            return failure
        places = arrays.of(bm).points
        close = arrays.close_together(places, distance)
        tree = arrays.tree_of(places, close)
        nearest = {number: tree.find_n(places[number], 2) for number in close.tolist()}
        doubled = [number for number, near in nearest.items() if len(near) == 2 and near[1][2] < distance * 0.99]
        if not doubled:
            return OK
        return Fault(
            "Some points lie on top of each other, so there are more than you see",
            mesh_at(obj, bm, arrays.picked(bm.verts, doubled), modifiers),
        )


def faces_outward(context, name: str, modifiers: bool = False) -> Result:
    """Every face must show its front to the outside, as Recalculate Outside leaves it.

    Judged for each separate part of the model by itself. Vertices in one place count as
    one, so a part that lies against the rest without being joined to it is judged with it.
    A part that is open encloses nothing, so its outside is a matter of opinion: there the
    rule only finds faces that disagree with most of the others. Use `no_holes` with it.
    A mirrored object is judged as Blender shows it.
    """
    with (_open_shown if modifiers else _open_mesh)(context, name) as (obj, bm, failure):
        if failure:
            return failure
        skin = arrays.surface(obj, bm)
        wrong = _faces_inward(skin, mirrored=obj.matrix_world.determinant() < 0)
        if not wrong.any():
            return OK
        place = mesh_at(obj, bm, arrays.picked(bm.faces, skin.faces[wrong]), modifiers)
        if wrong.all():
            return Fault("All faces look inward, so the model is inside out", place)
        return Fault("Some faces look inward, with their back to the outside", place)


def no_holes(context, name: str, modifiers: bool = False) -> Result:
    """The surface must be closed: exactly two faces meet at every edge.

    Vertices in one place count as one, so parts that touch without being joined leave no
    hole here. That is what `no_doubled_vertices` is for.
    """
    with (_open_shown if modifiers else _open_mesh)(context, name) as (obj, bm, failure):
        if failure:
            return failure
        skin = arrays.surface(obj, bm)
        sides = arrays.sides(skin)
        rim = sides.ends[sides.count == 1]
        if len(rim):
            place = mesh_at(obj, bm, _edges_at(obj, bm, rim), modifiers)
            return Fault("The surface has a hole or a gap in it", place)
        crowded = sides.ends[sides.count > 2]
        if len(crowded):
            return Fault(
                "More than two faces meet at some edges, "
                "so a face probably lies inside the model or on top of another one",
                mesh_at(obj, bm, _edges_at(obj, bm, crowded), modifiers),
            )
        hidden = _hidden_part(skin, sides)
        if len(hidden):
            return Fault("A separate part lies hidden inside the model", mesh_at(obj, bm, arrays.picked(bm.faces, hidden), modifiers))
        return OK


def _hidden_part(skin: arrays.Surface, sides: arrays.Sides) -> list[int]:
    """The faces of each closed part of a mesh that lies wholly inside another one. Every edge has two faces here."""
    owner = skin.owner
    piece = arrays.pieces(len(skin.faces), *owner[sides.pairs].T)
    parts = [numpy.flatnonzero(piece == number) for number in numpy.unique(piece)] if len(numpy.unique(piece)) <= 50 else []
    if len(parts) < 2:
        return []
    corners = [numpy.unique(skin.corners[numpy.isin(owner, part)]) for part in parts]
    boxes = [(skin.points[own].min(axis=0), skin.points[own].max(axis=0)) for own in corners]

    @functools.cache
    def tree(index: int) -> BVHTree:
        return _tree_of(skin.points, skin.corners[numpy.isin(owner, parts[index])], skin.count[parts[index]])

    def holds(outer: int, inner: int) -> bool:
        (low, high), (inner_low, inner_high) = boxes[outer], boxes[inner]
        if inner == outer or (inner_low < low).any() or (inner_high > high).any():
            return False
        # When their surfaces don't touch, all of the part is inside or none of it.
        some = corners[inner] if tree(outer).overlap(tree(inner)) else corners[inner][:1]
        return all(_is_inside(Vector(point), tree(outer)) for point in skin.points[some].tolist())

    inside = [skin.faces[part] for index, part in enumerate(parts) if any(holds(outer, index) for outer in range(len(parts)))]
    return numpy.concatenate(inside).tolist() if inside else []


def _tree_of(points, corners, count) -> BVHTree:
    """The tree of faces that are given as in `arrays.Mesh`."""
    numbers, ends = corners.tolist(), numpy.cumsum(count).tolist()
    return BVHTree.FromPolygons(points.tolist(), [numbers[start:end] for start, end in zip([0, *ends], ends)])


def no_loose_parts(context, name: str, modifiers: bool = False) -> Result:
    """No vertex and no edge may be left without a face."""
    with (_open_shown if modifiers else _open_mesh)(context, name) as (obj, bm, failure):
        if failure:
            return failure
        edges = [edge for edge in bm.edges if not edge.link_faces]
        loose = [vert for vert in bm.verts if not vert.link_edges]
        if loose:  # parts of one kind only can be selected, and a point is no edge
            loose += [vert for edge in edges for vert in edge.verts]
        if not loose and not edges:
            return OK
        return Fault("Some points or edges are loose: they belong to no face", mesh_at(obj, bm, loose or edges, modifiers))


def corners_in_place(context, name: str, places: list, tolerance: float = 0.002) -> Result:
    """The faces must still have a corner at each of `places`: the model must still be the one handed out.

    For an exercise that mends a model. `places` are the corners of that model in its mesh,
    each as x, y, z. Merging too far, deleting a part, moving a corner or building something
    else takes corners away from their places. Joining and cutting faces does not, and
    corners that a cut adds are fine.

    Measured in the mesh, so moving, turning and resizing the object change nothing. See
    `_fits`: a mesh that was moved, resized and turned, as Apply does it, still passes. One that
    was slanted, as moving one side does it, does not. A part added outside the model makes the
    rule fail. Vertices in one place count as one, and vertices without a face are ignored. `tolerance` is in the units of `places`.
    """
    with _open_mesh(context, name) as (_obj, bm, failure):
        if failure:
            return failure
        found = [vert.co for vert in bm.verts if vert.link_faces]
        if next(_fits(found, places, tolerance), None):
            return OK
        return False, "Some corners of the model are missing or not in their place"


def _fits(found: list, places: list, tolerance: float = 0.002):
    """The ways in which all of `places` lie on points of `found`: each a function from a place to its point.

    First the places are fitted to the box around the points, so a mesh that was moved or resized
    along its axes fits. Then they are turned: the two places that are furthest apart are laid on
    each two points that are as far apart, and a third place says how to turn around that line. At
    last come the ways that turn it and also resize it along one axis. See `_fits_stretched`.
    """
    if not found:
        return
    tree = KDTree(len(found))
    for number, point in enumerate(found):
        tree.insert(point, number)
    tree.balance()
    wanted = [Vector(place) for place in places]
    low, size = _box(wanted)
    found_low, found_size = _box(found)
    # How much the mesh was resized along each axis. A flat side has no size to compare.
    factors = [got / had if had > 1e-9 else 1.0 for got, had in zip(found_size, size)]
    if min(factors) > 1e-6:

        def to_box(place):
            return Vector(start + (value - first) * factor for value, first, start, factor in zip(place, low, found_low, factors))

        if all(tree.find(to_box(place))[2] <= tolerance * max(factors) for place in wanted):
            yield to_box
    # Comparing all points with each other takes too long for a large mesh.
    if len(found) > 2000:
        return
    turns = _fits_turned(found, wanted, tolerance)
    fit = next((fit for fit in turns if all(tree.find(fit(place))[2] <= 2 * tolerance * fit.scale for place in wanted)), None)
    if fit:
        yield fit
        return
    yield from _fits_stretched(found, wanted, tree, tolerance)


class _Turned:
    """A way to place a point that turns it, resizes it evenly and moves it."""

    def __init__(self, turn, scale: float, start: Vector, origin: Vector):
        self.matrix, self.scale, self.start, self.origin = turn * scale, scale, start.copy(), origin.copy()

    def __call__(self, place) -> Vector:
        return self.start + self.matrix @ (Vector(place) - self.origin)


def _fits_turned(found: list, wanted: list, tolerance: float, mirrored: bool = False):
    """The ways to turn `wanted` so that three far apart places of it lie on points of `found`. The rest may not."""
    spots = numpy.array([tuple(point) for point in wanted])
    points = numpy.array([tuple(point) for point in found])
    apart = numpy.linalg.norm(spots[:, None] - spots[None], axis=2)
    between = numpy.linalg.norm(points[:, None] - points[None], axis=2)
    if apart.max() < 1e-9 or between.max() < 1e-9:
        return
    scale = float(between.max() / apart.max())
    reach = tolerance * scale
    a, b = numpy.unravel_index(apart.argmax(), apart.shape)
    line = (spots[b] - spots[a]) / apart[a, b]
    c = int(numpy.linalg.norm(numpy.cross(spots - spots[a], line), axis=1).argmax())
    frame = _frame(wanted[a], wanted[b], wanted[c])
    if frame is None:
        return
    if mirrored:
        frame.col[2] = -frame.col[2]
    for first, second in numpy.argwhere(between >= between.max() - reach):
        # The three points may each be a little off, so what they place may be further off.
        near = (numpy.abs(between[first] - apart[a, c] * scale) <= 2 * reach) & (numpy.abs(between[second] - apart[b, c] * scale) <= 2 * reach)
        for third in numpy.flatnonzero(near):
            other = _frame(found[first], found[second], found[third])
            if other is not None:
                yield _Turned(other @ frame.transposed(), scale, found[first], wanted[a])


def _fits_stretched(found: list, wanted: list, tree, tolerance: float):
    """The ways to turn `wanted` and resize it along one axis or more, before or after the turn, that lay it on `found`.

    Both clouds are first pressed into a shape that is equally wide on all sides, which leaves
    only a turn between them. How wide they are is measured on the solid around each, so more
    points on the same surface change nothing. So `wanted` must have the outer corners of the
    model, or nothing is found.
    """
    round_wanted, round_found = _evened(wanted), _evened(found)
    if round_wanted is None or round_found is None:
        return
    (from_middle, press), (to_middle, press_found) = round_wanted, round_found
    even_wanted = [press @ (point - from_middle) for point in wanted]
    even_found = [press_found @ (point - to_middle) for point in found]
    spread = max(press.to_scale())
    for mirrored in (False, True):
        for turned in _fits_turned(even_found, even_wanted, min(tolerance * spread, 0.05), mirrored):
            # From the rough way to the closest one: which place goes to which point is known now.
            back = press_found.inverted()
            nearest = [tree.find(to_middle + back @ turned(place)) for place in even_wanted]
            before = numpy.array([(*point, 1.0) for point in wanted])
            after = numpy.array([tuple(point) for point, _index, _distance in nearest])
            solved = numpy.linalg.lstsq(before, after, rcond=None)[0].transpose()
            matrix = Matrix([tuple(float(value) for value in row[:3]) for row in solved])
            start = Vector([float(row[3]) for row in solved])
            if not any(_is_square_to_itself(way) for way in (matrix, matrix.transposed())):
                continue  # slanted

            def stretched(place, matrix=matrix, start=start):
                return start + matrix @ Vector(place)

            # The smallest stretch, or a moved corner would hide in the direction that was pulled most.
            smallest = float(numpy.linalg.svd(solved[:, :3], compute_uv=False).min())
            if all(tree.find(stretched(place))[2] <= tolerance * smallest for place in wanted):
                yield stretched
                return


def _is_square_to_itself(matrix) -> bool:
    """Whether the three columns stand square to each other, so that nothing is slanted."""
    ways = [column.normalized() for column in matrix.col]
    return all(abs(one.dot(other)) < 0.01 for one, other in itertools.combinations(ways, 2))


def _evened(points: list):
    """The middle of the solid around some points, and what makes that solid equally wide on all sides, or None when it is flat."""
    bm = bmesh.new()
    try:
        for point in points:
            bm.verts.new(point)
        if len(bm.verts) < 4:
            return None
        bmesh.ops.convex_hull(bm, input=bm.verts[:])
        inside = sum(points, Vector()) / len(points)
        corners = [[numpy.array(vert.co - inside) for vert in face.verts] for face in bm.faces if len(face.verts) == 3]
    finally:
        bm.free()
    volume, middle, spread = 0.0, numpy.zeros(3), numpy.zeros((3, 3))
    for a, b, c in corners:
        share = abs(float(numpy.dot(a, numpy.cross(b, c)))) / 6
        total = a + b + c
        volume += share
        middle += share * total / 4
        spread += share * (sum(numpy.outer(corner, corner) for corner in (a, b, c)) + numpy.outer(total, total)) / 20
    size = max((point - inside).length for point in points)
    if volume <= 1e-6 * size**3:
        return None
    middle /= volume
    spread = spread / volume - numpy.outer(middle, middle)
    sizes, ways = numpy.linalg.eigh(spread)
    if sizes.min() <= 0:
        return None
    press = Matrix([tuple(float(value) for value in row) for row in (ways / numpy.sqrt(sizes)) @ ways.transpose()])
    return inside + Vector([float(value) for value in middle]), press


def _frame(a, b, c):
    """The directions from a to b, across that toward c, and out of the plane of the three, or None in a line."""
    along = (b - a).normalized()
    out = along.cross(c - a)
    if out.length < 1e-6 * (b - a).length:
        return None
    out.normalize()
    return Matrix((along, out.cross(along), out)).transposed()


def round_shape(
    context, name: str, sides: int, radius: float, depth: float, tolerance: float = 0.02
) -> Result:
    """The object must be a cylinder with `sides` flat sides, of this radius and depth in metres.

    Measured from the mesh in the world, so it does not matter how it was made, how
    it is turned or whether its scale is applied. `radius` is the distance from the
    middle to a corner and `depth` the length, as in the Add Cylinder panel. Lines
    cut into the sides or the ends change nothing.
    """
    with _open_mesh(context, name) as (obj, bm, failure):
        if failure:
            return failure
        found = _cylinder_of(obj, *_welded(obj, bm))
        if found is None:
            return False, f'"{name}" is not an even cylinder with two flat ends'
        found_sides, found_radius, found_depth = found
        if found_sides != sides:
            return False, f'"{name}" has {found_sides} sides around it, needs {sides}'
        for what, measured, wanted in (("radius", found_radius, radius), ("depth", found_depth, depth)):
            # The small extra keeps a rounding error from failing a size exactly at the limit.
            if abs(measured - wanted) > tolerance + 1e-5:
                return False, f'"{name}" has a {what} of {measured:.2f} m, needs {wanted:.2f} m'
        return OK


def box_shape(context, name: str, size: list[float], tolerance: float = 0.02) -> Result:
    """The object must be a plain box with these three lengths in metres, in any order.

    Measured from the mesh in the world, like round_shape.
    """
    with _open_mesh(context, name) as (obj, bm, failure):
        if failure:
            return failure
        found = _box_of(*_welded(obj, bm))
        if found is None:
            return False, f'"{name}" is not a plain box'
        if _same_lengths(found, size, tolerance):
            return OK
        return False, f'"{name}" measures {_by(sorted(found))}, needs {_by(size)}'


def alike_objects(context, name: str, count: int, tolerance: float = 0.02) -> Result:
    """At least `count` visible objects must have the shape and size of this one, itself included.

    A copy counts, and so does the same shape added again, whatever its name is. A linked
    copy, as Alt + D makes, does not: it shares its mesh with the object it was made from.
    """
    with _open_mesh(context, name) as (obj, _bm, failure):
        if failure:
            return failure
    alike = _alike(context, name, tolerance)
    own, linked = [], []
    for other in alike:
        (linked if other != obj and other.data == obj.data else own).append(other)
    if len(own) >= count:
        return OK
    if linked and len(alike) >= count:
        return Fault(
            f'"{linked[0].name}" is a linked copy of "{name}". The two share one mesh, '
            "so a change to one changes the other too",
            objects_at(linked[0]),
        )
    hidden = _hidden_alike(context, name, tolerance)
    if hidden and len(own) + len(hidden) >= count:
        names = " and ".join(f'"{other.name}"' for other in hidden)
        one = len(hidden) == 1
        return False, (
            f"{names} {'is' if one else 'are'} hidden, so {'it does' if one else 'they do'} not count. "
            f"Move the mouse over the 3D viewport and press Alt + H to show {'it' if one else 'them'}"
        )
    found = len(own)
    objects = "1 object has" if found == 1 else f"{found} objects have"
    return False, f'{objects} the shape and size of "{name}", needs {count}'


def stands_free(context, name: str) -> Result:
    """This object, and those that are alike, may not overlap another visible mesh object.

    Objects that only touch are fine. Flat objects such as a ground plane are ignored.
    """
    with _open_mesh(context, name) as (_obj, _bm, failure):
        if failure:
            return failure
    own = _alike(context, name)
    others = [
        obj
        for obj in _visible_meshes(context)
        if obj not in own and any(_boxes_meet(one, obj) for one in own)
    ]
    # One of the two is drawn in further, or the sides of two crates in a row would lie in one
    # plane, where faces that cross can't be found.
    smaller = {obj: _solid_of(context, obj, 0.01) for obj in own}
    solids = {obj: _solid_of(context, obj, 0.005) for obj in [*own, *others]}
    pairs = [*itertools.combinations(own, 2), *itertools.product(own, others)]
    for one, other in pairs:
        if smaller[one] and solids[other] and _overlap(smaller[one], solids[other]):
            return Fault(f'"{one.name}" and "{other.name}" are in the same place or overlap', objects_at(one, other))
    return OK


# Every new file has these, and they are not part of a model.
_NOT_COUNTED = {"CAMERA", "LIGHT"}


def only_shades(modifier) -> bool:
    """Whether a modifier changes only the shading, as the one that Shade Auto Smooth adds.

    A Blender in another language translates the name of that modifier, but not the name of its node group.
    """
    if modifier.type in ("WEIGHTED_NORMAL", "NORMAL_EDIT"):
        return True
    return modifier.type == "NODES" and modifier.node_group is not None and modifier.node_group.name.startswith("Smooth by Angle")


def _shown_with_more(context, obj) -> bool:
    """Whether modifiers give the object another shape in the viewport, or only in the final picture."""
    if any(modifier.show_render and not modifier.show_viewport for modifier in obj.modifiers):
        return True
    with _open_mesh(context, obj.name) as (_obj, bm, failure):
        return not failure and _modifiers_change_shape(context, obj, bm)


def nothing_else(context, names: list[str], copies: dict[str, int] | None = None, plain: bool = False) -> Result:
    """The scene may hold only the objects with these names, and no camera or light counts.

    `copies` says how many more objects may be alike one of them: {"Crate": 1} allows one
    copy of the crate, whatever its name. A hidden object counts too, because hiding is
    not deleting. A hidden copy that is allowed is not too many: `alike_objects` asks to
    show it. With no copy of the crate, one of another named object counts: two names are
    swapped then, which other rules say. While one of the names is missing or not a mesh, this says only that:
    nobody can tell yet which objects are too many. With `plain`, none of the named objects
    may have a modifier that changes its shape, because an Array shows more objects than the
    scene has. One for the shading, like Smooth by Angle, may stay, and so may one that is off.
    """
    for name in names:
        problem = not_a_mesh(context, name)
        if problem:
            return False, problem
    kept = [context.scene.objects[name] for name in names]
    for name, allowed in (copies or {}).items():
        alike = [*_alike(context, name)[1:], *_hidden_alike(context, name)]
        others = [obj for obj in alike if obj not in kept]
        if not others:
            # With two names swapped, the copy is alike the other one. The names are wrong then, not the copy.
            others = [obj for other in names if other != name for obj in _alike(context, other)[1:] if obj not in kept]
        kept += others[:allowed]
    too_many = [obj for obj in context.scene.objects if obj.type not in _NOT_COUNTED and obj not in kept]
    extra = [
        f'"{obj.name}"' if obj.visible_get(view_layer=context.view_layer) else f'"{obj.name}" (hidden)'
        for obj in too_many
    ]
    changed = next((obj for obj in kept if plain and _shown_with_more(context, obj)), None)
    if not extra and changed:
        culprit = next((modifier for modifier in changed.modifiers if not only_shades(modifier)), changed.modifiers[0])
        return Fault(
            f'"{changed.name}" has a modifier, {culprit.name}, which can add more shapes. '
            "Click the object, open the Modifiers tab with the wrench icon and click the X on the modifier",
            objects_at(changed),
        )
    if not extra:
        return OK
    if len(extra) == 1:
        return Fault(f"{extra[0]} does not belong here", objects_at(*too_many))
    shown = extra[:3]
    more = len(extra) - len(shown)
    listed = ", ".join(shown) + f" and {more} more" if more else ", ".join(shown[:-1]) + f" and {shown[-1]}"
    return Fault(f"{len(extra)} objects do not belong here: {listed}", objects_at(*too_many))


RULES: dict[str, Callable[..., Result]] = {
    "object_exists": object_exists,
    "scale_applied": scale_applied,
    "no_ngons": no_ngons,
    "ground_contacts": ground_contacts,
    "top_coverage": top_coverage,
    "top_parts": top_parts,
    "top_parts_even": top_parts_even,
    "sunken_panels": sunken_panels,
    "panel_depth": panel_depth,
    "no_crossed_faces": no_crossed_faces,
    "mirror_modifier": mirror_modifier,
    "mirror_one_side": mirror_one_side,
    "mirror_joined": mirror_joined,
    "mirror_no_inner_faces": mirror_no_inner_faces,
    "face_count": face_count,
    "top_slope": top_slope,
    "no_intersecting_faces": no_intersecting_faces,
    "no_sharp_edges": no_sharp_edges,
    "no_doubled_vertices": no_doubled_vertices,
    "faces_outward": faces_outward,
    "no_holes": no_holes,
    "no_loose_parts": no_loose_parts,
    "corners_in_place": corners_in_place,
    "round_shape": round_shape,
    "box_shape": box_shape,
    "alike_objects": alike_objects,
    "stands_free": stands_free,
    "nothing_else": nothing_else,
    "narrow_rings": narrow_rings,
}


def not_a_mesh(context, name: str) -> str:
    """Say why there is no mesh object with this name, or "" when there is one."""
    obj = context.scene.objects.get(name)
    if obj is None:
        return f'No object named "{name}" in this scene'
    if obj.type == "MESH":
        return ""
    return f'"{name}" is {_KINDS.get(obj.type, "another kind of object")}, not a mesh'


def no_place(obj) -> str | None:
    """Why nothing about an object can be measured, or None. A place of a million kilometers was typed by mistake."""
    if all(abs(value) < 1e9 for row in obj.matrix_world for value in row):
        return None
    return f'"{obj.name}" is much too far away to measure it. Press Alt + G in Object Mode'


@kept_open
def _open_mesh(context, name: str):
    """Yield (obj, bm, None) for a mesh with faces, else (None, None, failure).

    Treat bm as read-only: in Edit Mode it is the mesh the user is editing.
    """
    problem = not_a_mesh(context, name)
    if problem:
        yield None, None, (False, problem)
        return
    obj = context.scene.objects[name]
    problem = no_place(obj)
    if problem:
        yield None, None, (False, problem)
        return

    # Ask the mesh, not obj.mode: a linked duplicate may be the one in Edit Mode.
    editing = obj.data.is_editmode
    bm = bmesh.from_edit_mesh(obj.data) if editing else bmesh.new()
    try:
        if not editing:
            bm.from_mesh(obj.data)
        if len(bm.faces) == 0:
            yield None, None, (False, f'"{name}" has no faces')
        else:
            yield obj, bm, None
    finally:
        if not editing:
            bm.free()


def _area_normal(corners: list[Vector]) -> Vector:
    """The normal of a face, as long as the face's area.

    Worked out from the corners because a face's own normal can be out of date
    in Edit Mode, and is not in world space.
    """
    first = corners[0]
    normal = Vector((0.0, 0.0, 0.0))
    for a, b in zip(corners[1:], corners[2:]):
        normal += (a - first).cross(b - first)
    return normal / 2


def _count_groups(verts: set) -> int:
    """Count groups of vertices joined by edges, using only the vertices given."""
    return len(_groups(verts))


def _groups(verts: set) -> list[list]:
    """Split vertices into groups joined by edges, using only the vertices given."""
    remaining = set(verts)
    groups = []
    while remaining:
        groups.append([])
        stack = [remaining.pop()]
        while stack:
            vert = stack.pop()
            groups[-1].append(vert)
            for edge in vert.link_edges:
                other = edge.other_vert(vert)
                if other in remaining:
                    remaining.remove(other)
                    stack.append(other)
    return groups


def _top_parts(obj, bm, tolerance: float) -> list[list[Vector]]:
    """The corners, in world space, of each separate part at the object's highest level.

    Vertices without a face are ignored.
    """
    corners = {vert: obj.matrix_world @ vert.co for vert in bm.verts if vert.link_faces}
    highest = max(corner.z for corner in corners.values())
    top = {vert for vert, corner in corners.items() if highest - corner.z <= tolerance}
    return [[corners[vert] for vert in group] for group in _groups(top)]


def _top_rise(obj, bm, tolerance: float) -> float | None:
    """How far the highest level is above the next one, or None when nothing else faces up.

    The next one is the highest level that faces up, or the height at which two
    parts at the top join, whichever is higher. A slanted tip belongs to its own
    part, so the slopes that lead down from the top are not a level. That goes on
    until a slope ends at a wall or at a level face.
    """
    matrix = obj.matrix_world
    mirrored = matrix.determinant() < 0  # this turns the corner order round
    corners = {vert: matrix @ vert.co for vert in bm.verts if vert.link_faces}
    highest = max(corner.z for corner in corners.values())
    top = {vert for vert, corner in corners.items() if highest - corner.z <= tolerance}

    levels, slopes = {}, set()
    for face in bm.faces:
        points = [corners[vert] for vert in face.verts]
        normal = _area_normal(points)
        up = -normal.z if mirrored else normal.z
        if up > 0.5 * normal.length:
            levels[face] = sum(point.z for point in points) / len(points)
        if 0.1 * normal.length < up < 0.999 * normal.length:
            slopes.add(face)

    own = {face for vert in top for face in vert.link_faces}
    stack = [face for face in own if face in slopes]
    while stack:
        for edge in stack.pop().edges:
            for face in edge.link_faces:
                if face in slopes and face not in own:
                    own.add(face)
                    stack.append(face)

    lower = [level for face, level in levels.items() if face not in own and highest - level > tolerance]
    joined = _height_where_joined(corners, _groups(top))
    if joined is not None:
        lower.append(joined)
    return highest - max(lower) if lower else None


def _height_where_joined(corners: dict, parts: list[list]) -> float | None:
    """The height of the highest way along edges from one of `parts` to another, at its lowest point.

    Between two battlements that is the height of the gap. `corners` gives the
    place of each vertex. None when there is no way, or only one part.
    """
    parent = {vert: vert for vert in corners}

    def find(vert):
        while parent[vert] != vert:
            parent[vert] = parent[parent[vert]]
            vert = parent[vert]
        return vert

    for part in parts:
        for vert in part:
            parent[vert] = part[0]
    ends = {part[0] for part in parts}
    if len(ends) < 2:
        return None
    edges = {edge for vert in corners for edge in vert.link_edges if edge.link_faces}
    lowest = lambda edge: min(corners[vert].z for vert in edge.verts)  # noqa: E731
    for edge in sorted(edges, key=lowest, reverse=True):
        first, second = (find(vert) for vert in edge.verts)
        if first == second:
            continue
        if first in ends and second in ends:
            return lowest(edge)
        # A joined group keeps the end of its part, so it is still known as one.
        if first in ends:
            first, second = second, first
        parent[first] = second
    return None


def _sunken_panels(obj, bm, parallel: float = 0.999) -> tuple[list[float], str]:
    """The depth in metres of each sunken panel, and why they can't be judged, or "".

    A panel is one or more joined faces in one plane, with a wall that rises
    from every edge around them. The depth is how high those walls climb, up to
    the next face that is parallel to the panel. A wall may be slanted or cut
    into several faces. Only what can be seen counts, see _visible_faces.

    A shape that can't be measured gets advice that is right however it was made,
    never a number that can't be seen on the model.
    """
    if _crossed_faces(obj, bm):
        return [], "Some faces are folded over, so the panels can't be judged"
    corners, neighbours, edges_at = _visible_faces(obj, bm)
    normals = _outward_normals(obj, corners)
    # Heights below this count as none: 1 mm, or less on a small object.
    sizes = [axis for points in corners.values() for point in points for axis in map(abs, point)]
    flat = min(0.001, 1e-4 * max(sizes, default=0.0))
    if _has_doubled_walls(corners, normals, edges_at, parallel):
        return [], (
            "Some walls lie on top of each other. Press Ctrl + Z until the front is flat, "
            "inset the faces, then push them in once"
        )

    depths = []
    seen = set()
    for start, up in normals.items():
        if start in seen:
            continue
        origin = corners[start][0]

        def heights(face):
            return [(point - origin).dot(up) for point in corners[face]]

        def in_plane(face):
            return normals[face].dot(up) > parallel and all(abs(h) <= flat for h in heights(face))

        floor = _spread([start], neighbours, in_plane)
        seen |= floor
        edges = [others for face in floor for others in neighbours[face]]
        around = set().union(*edges) - floor
        if not around or not all(edges):  # an edge without a neighbour is open
            continue
        if any(min(heights(face)) < -flat for face in around):
            continue
        if any(normals[face].dot(up) < -parallel for face in around):
            continue  # one of the two is reversed
        walls = _spread(around, neighbours, lambda face: abs(normals[face].dot(up)) <= parallel)
        depth = max(max(heights(face)) for face in walls)
        if depth <= flat:
            continue
        # The walls of a panel end at its rim. If they go on round to the far side of the
        # object and get higher on the way, this is a groove, such as a bevelled corner.
        if depth > max(max(heights(face)) for face in around) + flat and any(
            normals[other].dot(up) < -parallel
            for wall in walls
            for others in neighbours[wall]
            for other in others
        ):
            continue
        if _is_behind_the_back(corners, normals, start, flat):
            return [], (
                "A panel reaches the back or goes through it. Press Ctrl + Z until it is flat again, "
                "then press E and type a smaller number with a minus sign"
            )
        depths.append(depth)
    return depths, ""


def _outward_normals(obj, corners: dict) -> dict:
    """The direction out of the object at each face, also for a mirrored or inside out mesh.

    The outermost point in a direction must be on the outside, so the face
    there that is most square to that direction shows which way is out. Several
    directions vote, because a panel pushed through the back is outermost there.
    """
    mirrored = -1.0 if obj.matrix_world.determinant() < 0 else 1.0
    normals = {
        face: _area_normal(points).normalized() * mirrored for face, points in corners.items()
    }
    votes = 0
    for x, y, z in itertools.product((-1, 0, 1), repeat=3):
        if (x, y, z) == (0, 0, 0):
            continue
        direction = Vector((x, y, z)).normalized()
        reach = {face: max(p.dot(direction) for p in points) for face, points in corners.items()}
        furthest = max(reach.values(), default=0.0)
        square = [normals[face].dot(direction) for face, far in reach.items() if far > furthest - 1e-4]
        balance = max(square, default=0.0) + min(square, default=0.0)
        if abs(balance) > 1e-3:  # else two faces there disagree
            votes += 1 if balance > 0 else -1
    if votes < 0:
        return {face: -normal for face, normal in normals.items()}
    return normals


def _has_doubled_walls(corners: dict, normals: dict, edges_at: dict, parallel: float) -> bool:
    """Whether two faces that share an edge fold back on each other, so they overlap."""
    for (a, b), faces in edges_at.items():
        along = (b - a).normalized()

        def away(face):
            """From the edge to the middle of the face, square to the edge."""
            middle = sum(corners[face], Vector((0.0, 0.0, 0.0))) / len(corners[face]) - a
            return middle - along * middle.dot(along)

        for one, other in itertools.combinations(faces, 2):
            if normals[one].dot(normals[other]) < -parallel and away(one).dot(away(other)) > 0:
                return True
    return False


def _is_behind_the_back(corners: dict, normals: dict, floor, flat: float) -> bool:
    """Whether someone looking out of a panel from its floor sees the inside of the object's back.

    Counts the faces in front of the floor: one that is seen from its inside
    and has no outside after it is the back that the panel went through. A
    loose part, such as a knob on the panel, always has both.
    """
    points, up = corners[floor], normals[floor]
    # A little off the middle, so the line doesn't run exactly between two faces.
    weights = [1 + 0.37 * number for number in range(len(points))]
    start = sum((p * w for p, w in zip(points, weights)), Vector((0.0, 0.0, 0.0))) / sum(weights)
    start -= up * flat
    crossed = 0
    for face, (first, *rest) in corners.items():
        facing = normals[face].dot(up)
        if face is floor or abs(facing) < 1e-6:
            continue
        hits = 0
        for b, c in zip(rest, rest[1:]):
            if intersect_ray_tri(first, b, c, up, start, True) is not None:
                hits += 1 if (b - first).cross(c - first).dot(up) > 0 else -1
        # The parts of a face with a hollow outline cancel out, so any hit counts once.
        if hits:
            crossed += 1 if facing > 0 else -1
    return crossed < 0


def _visible_faces(obj, bm, same_place: float = 1e-5) -> tuple[dict, dict, dict]:
    """The corners of each face that has an area, its neighbours at each of its edges, and
    the faces at each edge, by the edge's two ends.

    Points in the same place count as one, and faces without area are left out.
    So what a cancelled extrude leaves behind, which nobody can see, does not
    come between the faces on its two sides. Everything has the size and direction
    it has in the world, but is measured from the object's origin, which keeps small
    distances exact when the object is far from the middle of the scene.
    """
    verts = [vert for vert in bm.verts if vert.link_faces]
    turned = obj.matrix_world.to_3x3()
    at = {vert: turned @ vert.co for vert in verts}
    tree = KDTree(len(verts))
    for number, vert in enumerate(verts):
        tree.insert(at[vert], number)
    tree.balance()
    place = {}
    for number, vert in enumerate(verts):
        if vert not in place:
            for _co, near, _distance in tree.find_range(at[vert], same_place):
                place.setdefault(verts[near], number)

    corners = {}
    for face in bm.faces:
        points = [at[vert] for vert in face.verts]
        if _area_normal(points).length > 1e-8:
            corners[face] = points
    edges = {
        face: {
            frozenset(ends)
            for ends in ((place[a], place[b]) for a, b in (edge.verts for edge in face.edges))
            if ends[0] != ends[1]
        }
        for face in corners
    }
    faces_at = {}
    for face, ends in edges.items():
        for edge in ends:
            faces_at.setdefault(edge, set()).add(face)
    neighbours = {face: [faces_at[edge] - {face} for edge in edges[face]] for face in corners}
    ends_at = {edge: tuple(at[verts[number]].copy().freeze() for number in edge) for edge in faces_at}
    return corners, neighbours, {ends_at[edge]: faces for edge, faces in faces_at.items()}


def _spread(start, neighbours: dict, belongs: Callable) -> set:
    """The faces in `start`, and every face joined to them by edges that `belongs`."""
    found = set(start)
    stack = list(found)
    while stack:
        for others in neighbours[stack.pop()]:
            for other in others:
                if other not in found and belongs(other):
                    found.add(other)
                    stack.append(other)
    return found


def _crossed_faces(obj, bm) -> list:
    matrix = obj.matrix_world
    return [face for face in bm.faces if _crosses_itself([matrix @ vert.co for vert in face.verts])]


def _crosses_itself(corners: list[Vector], margin: float = 0.001) -> bool:
    """Whether two edges of a face cross. Edges that only touch at an end do not."""
    edges = list(zip(corners, corners[1:] + corners[:1]))
    for i, (a, b) in enumerate(edges):
        for c, d in edges[i + 2 :]:
            nearest = intersect_line_line(a, b, c, d)
            if nearest is None:  # parallel, or an edge without length
                continue
            on_first, on_second = nearest
            if (on_first - on_second).length <= 1e-5 and all(
                margin < (point - start).dot(end - start) / (end - start).length_squared < 1 - margin
                for point, start, end in ((on_first, a, b), (on_second, c, d))
            ):
                return True
    return False


def _no_modifiers_now(context, shown) -> str | None:
    """Why Blender works out no modifiers for an object that has some, or None. It does so for one that is switched off in the viewport."""
    if shown.is_evaluated or not any(modifier.show_viewport for modifier in shown.modifiers):
        return None
    return f"{_why_hidden(context, shown.name)}. So its modifiers do nothing now"


@contextmanager
def _open_result(context, name: str):
    """Like _open_mesh, but for the mesh as the object's modifiers make it, the way it is shown.

    The mesh is a copy, so nothing of the user's is touched. Points in the same
    place are joined in it, because nobody can see that they are separate. In
    Edit Mode it holds the modifiers that are shown there.
    """
    problem = not_a_mesh(context, name)
    if problem:
        yield None, None, (False, problem)
        return
    obj = context.scene.objects[name]
    shown = obj.evaluated_get(context.evaluated_depsgraph_get())
    problem = _no_modifiers_now(context, shown)
    if problem:
        yield None, None, (False, problem)
        return
    bm = bmesh.new()
    try:
        bm.from_mesh(shown.to_mesh())
        shown.to_mesh_clear()
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
        if len(bm.faces) == 0:
            yield None, None, (False, f'"{name}" has no faces')
        else:
            yield obj, bm, None
    finally:
        bm.free()


def _axis_numbers(axis: str) -> list[int]:
    """0, 1 and 2 for the letters X, Y and Z in `axis`."""
    return [number for number, letter in enumerate("XYZ") if letter in axis.upper()]


def _open_loops(bm) -> list[set]:
    """The vertices of each open loop: edges with a face on one side only, joined end to end."""
    ends = {}
    for edge in bm.edges:
        if len(edge.link_faces) == 1:
            for vert in edge.verts:
                ends.setdefault(vert, []).append(edge.other_vert(vert))
    remaining = set(ends)
    loops = []
    while remaining:
        loops.append(set())
        stack = [remaining.pop()]
        while stack:
            vert = stack.pop()
            loops[-1].add(vert)
            for other in ends[vert]:
                if other in remaining:
                    remaining.remove(other)
                    stack.append(other)
    return loops


_NO_TOP = "No face points up, so there is no top to measure"
_LEVEL_TOP = "The top is level, so it does not slope yet"
_BENT_TOP = "The top is bent, so its corners do not lie on one flat slope"


def _slope_of(
    corners: list, normals: list, drop: float, low: float | None, tolerance: float
) -> Result:
    """Judge the top for top_slope. `normals` point out of each face and are as long as its area."""
    top = _top_faces(corners, normals, tolerance)
    if not top:
        return False, _NO_TOP
    across = sum((normals[face] for face in top), Vector((0.0, 0.0, 0.0))).normalized()
    points = [point for face in top for point in corners[face]]
    levels = [point.dot(across) for point in points]
    if max(levels) - min(levels) > tolerance:
        return False, _BENT_TOP

    digits = 2 if tolerance >= 0.01 else 3
    heights = [point.z for point in points]
    found = max(heights) - min(heights)
    if found <= tolerance:
        return False, _LEVEL_TOP
    # The small extra keeps a rounding error from failing a slope exactly at the limit.
    if abs(found - drop) > tolerance + 1e-5:
        return False, (
            f"The top goes down {found:.{digits}f} m from its high side to its low side, "
            f"needs {drop:.{digits}f} m"
        )
    if low is not None:
        floor = min(point.z for face_points in corners for point in face_points)
        above = min(heights) - floor
        if abs(above - low) > tolerance + 1e-5:
            return False, (
                f"The low side of the top is {above:.{digits}f} m above the lowest point of the object, "
                f"needs {low:.{digits}f} m"
            )
    return OK


def _top_faces(corners: list, normals: list, tolerance: float) -> list[int]:
    """The numbers of the faces that point up, given the direction out of each face.

    A face counts when it points up more than sideways, so a side that leans
    back is not part of the top. When those faces don't reach the highest point,
    the top itself is steeper than that. Then every face that points up at all
    counts. Walls that stand upright never do.
    """
    top = [face for face, normal in enumerate(normals) if normal.z > 0.7 * normal.length]
    if top:
        highest = max(point.z for points in corners for point in points)
        if max(point.z for face in top for point in corners[face]) >= highest - tolerance:
            return top
    return [face for face, normal in enumerate(normals) if normal.z > 0.05 * normal.length]


def _volume(corners: list, normals: list) -> float:
    """The space inside the faces, in cubic metres. Below zero means the mesh is inside out.

    Measured from the middle of all corners, so an open mesh gives a fair answer too.
    """
    points = [point for face_points in corners for point in face_points]
    if not points:
        return 0.0
    middle = sum(points, Vector((0.0, 0.0, 0.0))) / len(points)
    return sum((face[0] - middle).dot(normal) for face, normal in zip(corners, normals)) / 3


# Points closer together than this are in the same place.
_SAME_PLACE = 1e-5


def _welded(obj, bm) -> tuple[list[Vector], dict]:
    """The faces of a mesh, with the vertices that lie in one place counted as one point.

    Returns the points, and for each face the numbers of its points in order. A
    face without area, or with fewer than three points, is left out. Everything
    has the size and direction it has in the world, measured from the object's
    origin. Vertices without a face are ignored. A rule for sculpts uses
    `arrays.surface`, which is the same as arrays.
    """
    skin = arrays.surface(obj, bm)
    numbers, ends = skin.corners.tolist(), (skin.first + skin.count).tolist()
    rings = [numbers[start:end] for start, end in zip([0, *ends], ends)]
    return [Vector(point) for point in skin.points.tolist()], dict(zip(arrays.picked(bm.faces, skin.faces), rings))





def _edges_at(obj, bm, ends: Iterable[tuple[int, int]]) -> list:
    """The edges of a mesh between these pairs of points of `_welded`, the lower number first."""
    ends = {tuple(pair) for pair in numpy.asarray(ends).tolist()}
    pairs = numpy.sort(arrays.surface(obj, bm).spot[arrays.edges(bm)], axis=1).tolist()
    return [edge for edge, pair in zip(bm.edges, pairs) if tuple(pair) in ends and edge.link_faces]


def _face_normals(obj, faces: dict) -> dict:
    """The direction each face of `_welded` points in, in the world. Mirroring turns all of them."""
    turned = obj.matrix_world.to_3x3()
    return {
        face: _area_normal([turned @ vert.co for vert in face.verts]).normalized() for face in faces
    }


def _crossing_faces(points: list[Vector], faces: dict) -> list:
    """The faces that pass through another one. Faces that share an edge or a corner do not."""
    if not faces:
        return []
    tree = BVHTree.FromPolygons(points, list(faces.values()), epsilon=_SAME_PLACE)
    crossing = {number for pair in tree.overlap(tree) for number in pair}
    return [face for number, face in enumerate(faces) if number in crossing]


def _sharp_edges(faces: dict, normals: dict, max_angle: float) -> list:
    """The edges between two faces where the surface turns more than `max_angle` degrees, as pairs of points."""
    # At each edge, the normal of every face there. It is reversed for a face that goes
    # around the other way, so two faces that agree on what is outside give opposite ones.
    # That makes the turn the same when one of the two faces is inside out.
    beside = {}
    for face, ring in faces.items():
        for a, b in zip(ring, ring[1:] + ring[:1]):
            normal = normals[face] if a < b else -normals[face]
            beside.setdefault((min(a, b), max(a, b)), []).append(normal)
    limit = math.radians(max_angle) + 1e-4
    return [
        edge for edge, found in beside.items() if len(found) == 2 and math.pi - found[0].angle(found[1]) > limit
    ]


def _turns_within(
    points: list[Vector], faces: dict, normals: dict, max_angle: float, width: float
) -> set:
    """Where the surface turns more than `max_angle` degrees within `width` metres: the edges there, as pairs of points.

    Looks at the faces that come within half of `width` of the middle of a narrow
    face, or of the end of a short edge. So a face narrower than `width` doesn't
    hide that the faces on its two sides meet sharply. Which way a face points out
    is not used, only how far two faces are from lying flat together.

    Only narrow faces and short edges can hide such a turn, so a model without them
    takes no time. A turn between two faces that share an edge is for `_sharp_edges`.
    """
    rings = list(faces.values())
    # Faces that point the same way are of one kind: a cut-up flat face is hundreds of them.
    kinds = {}
    kind = [
        kinds.setdefault(tuple(round(value, 3) for value in normal), len(kinds))
        for normal in normals.values()
    ]
    directions = [Vector(rounded) for rounded in kinds]
    # The surface turns at the points where faces of two kinds meet. Only the faces
    # there are looked at, which leaves out the inside of every flat part.
    first_kind = {}
    turning = set()
    for ring, its_kind in zip(rings, kind):
        for number in ring:
            if first_kind.setdefault(number, its_kind) != its_kind:
                turning.add(number)
    at_a_turn = [index for index, ring in enumerate(rings) if not turning.isdisjoint(ring)]

    middles, edges = [], []  # and the edges around each middle
    short = {}
    for ring in rings:
        corners = [points[number] for number in ring]
        sides = [(min(a, b), max(a, b)) for a, b in zip(ring, ring[1:] + ring[:1])]
        lengths = [(b - a).length for a, b in zip(corners, corners[1:] + corners[:1])]
        for number, side, length in zip(ring, sides, lengths):
            if length < width:
                short.setdefault(number, []).append(side)
        # The area of a strip is its length times its width.
        if _area_normal(corners).length < width * max(lengths):
            middles.append(sum(corners, Vector()) / len(corners))
            edges.append(sides)
    middles += [points[number] for number in short]
    edges += short.values()
    if not middles or not at_a_turn:
        return set()

    tree = BVHTree.FromPolygons(points, [rings[index] for index in at_a_turn])
    limit = math.cos(math.radians(max_angle) + 1e-4)
    # When every face is within half the angle of the first one, no two are further apart.
    close = math.cos(math.radians(max_angle) / 2)

    def sharp_turn(found, reach):
        near = {kind[at_a_turn[index]] for _at, _normal, index, distance in found if distance <= reach}
        return any(
            abs(directions[one].dot(directions[other])) < limit
            for one, other in itertools.combinations(near, 2)
        )

    # A fine mesh has many middles close together. When nothing turns sharply within
    # a wider reach of one of them, the middles that the extra reach covers are done.
    beside = KDTree(len(middles))
    for number, middle in enumerate(middles):
        beside.insert(middle, number)
    beside.balance()
    done = [False] * len(middles)
    turns = set()
    for number, middle in enumerate(middles):
        if done[number]:
            continue
        found = tree.find_nearest_range(middle, width)
        first, *others = {kind[at_a_turn[index]] for _at, _normal, index, _distance in found} or [0]
        if all(abs(directions[first].dot(directions[other])) >= close for other in others):
            covered = width / 2
        elif not sharp_turn(found, width * 3 / 4):
            covered = width / 4
        else:
            if sharp_turn(found, width / 2):
                turns.update(edges[number])
            continue
        for _co, other, _distance in beside.find_range(middle, covered):
            done[other] = True
    return turns


def _modifiers_change_shape(context, obj, bm) -> bool:
    """Whether the object is shown in another shape than its mesh has, because of its modifiers.

    One that is switched off, or that only changes the shading, does not count.
    """
    if not obj.modifiers:
        return False
    shown = obj.evaluated_get(context.evaluated_depsgraph_get())
    mesh = shown.to_mesh()
    try:
        return len(mesh.vertices) != len(bm.verts) or any(
            (seen.co - vert.co).length > _SAME_PLACE for seen, vert in zip(mesh.vertices, bm.verts)
        )
    finally:
        shown.to_mesh_clear()


def _box(points: list[Vector]) -> tuple[Vector, Vector]:
    """The lowest corner and the size of the box around some points."""
    low = Vector(min(point[axis] for point in points) for axis in range(3))
    high = Vector(max(point[axis] for point in points) for axis in range(3))
    return low, high - low


def _faces_beside(faces: dict) -> dict:
    """At each edge of the faces of `_welded`: the faces there, and whether each runs along it upward."""
    beside = {}
    for face, ring in faces.items():
        for a, b in zip(ring, ring[1:] + ring[:1]):
            beside.setdefault((min(a, b), max(a, b)), []).append((face, a < b))
    return beside


def _faces_inward(skin: arrays.Surface, mirrored: bool) -> numpy.ndarray:
    """Which faces of a surface have their front on the inside. `mirrored` turns all of them round.

    Two faces that agree on what is outside run along their shared edge in opposite
    directions. That sorts each part into two sides, and its volume tells which one is
    right. A part that is open or flat has no inside, so there the larger side is right.
    Where more than two faces meet, the parts are judged apart, as open ones.
    """
    size, owner, sides = len(skin.faces), skin.owner, arrays.sides(skin)
    pairs = sides.pairs[owner[sides.pairs[:, 0]] != owner[sides.pairs[:, 1]]]
    one, other = owner[pairs].T
    turned = arrays.two_sides(size, one, other, sides.up[pairs[:, 0]] == sides.up[pairs[:, 1]])
    piece = arrays.pieces(size, one, other)
    closed = numpy.bincount(piece[owner], sides.count[sides.edge] != 2, size) == 0

    points = skin.points.astype(float)
    middle = arrays.total(piece[owner], points[skin.corners], size) / numpy.maximum(numpy.bincount(piece[owner], minlength=size), 1)[:, None]
    outward = (skin.normals * (points[skin.corners[skin.first]] - middle[piece])).sum(axis=1)
    volume = numpy.bincount(piece, numpy.where(turned == mirrored, outward, -outward), size) / 3
    area = numpy.bincount(piece, skin.areas, size)
    some, all_of_it = numpy.bincount(piece, turned, size), numpy.bincount(piece, minlength=size)
    # Whether the turned faces of a part are the wrong ones.
    wrong = numpy.where(closed & (abs(volume) > 1e-4 * area**1.5), volume > 0, 2 * some <= all_of_it)
    return turned == wrong[piece]


# A ring that is further out of the middle than this share of its neighbours' width was moved.
# S leaves it exactly in the middle, and from about here on the eye sees that it is not.
ASIDE = 0.05
# A level with at most this share of the widest one's width counts as squeezed shut.
SHUT_WIDTH = 0.05
# A ring is squeezed flat when it is this much thinner than it is wide, compared with the widest level.
FLAT = 0.35
# A level with more than this share of another one's width looks as wide as that one.
SAME_WIDTH = 0.99
# An edge crosses over when it ends more than a third of a turn around its level from where
# it starts on its own. The diagonal of a square post's side goes a quarter of a turn.
CROSSED_OVER = -0.5
# A ring is turned when even the straightest edge to it goes further round than this, an eighth of a turn.
TURNED_RING = math.radians(46)


def _profiles(
    obj, bm, tolerance: float
) -> tuple[list[list[tuple[list[Vector], int]]] | None, bool, bool]:
    """The levels of each separate part of the mesh, from the lowest up, whether an edge crosses over, and whether a level is turned.

    A level is the vertices of a part that are at one height along the object's own
    Z axis, within `tolerance`, or within 1% of the part's size when the part is so
    small that this is less. It is given as points seen along that axis, with the
    object's scale but without its rotation. First come the vertices, and the number
    says how many there are. After them come the places where an edge passes that
    height on its way between two other levels. So a level that is only squeezed from
    two sides is as wide as before, and a panel in a board is as wide as the board.
    Vertices without a face are ignored, and so is a part that lies exactly on
    another one, as a cancelled extrude leaves behind.

    A flat step is two levels at one height: first the line where the part below
    ends, then the line where the part above starts. So a spool has a narrow ring
    between its two ends, and so has a post whose narrow ring stands on a step.

    The levels are None when one is not whole: one of its vertices has fewer than two
    neighbours at its own height. That is what moving one side of a ring leaves
    behind, and such a shape has no width that means anything. A single vertex,
    such as the tip of a roof, is a level of its own. This is made for shapes that
    are stacked from lines around them, such as a post, a vase or a tower.

    An edge crosses over when it goes up from one side of its level to the other side
    of a higher one, each seen from the middle of the level's own vertices. Scaling a
    ring with a negative number does that to every edge above and below the ring, and
    so does turning the ring half way round.
    """
    matrix = _without_rotation(obj)
    at = {vert: matrix @ vert.co for vert in bm.verts if vert.link_faces}
    seen = set()
    profiles = []
    crossed = twisted = False
    for part in _groups(set(at)):
        places = frozenset(tuple(at[vert]) for vert in part)
        if places in seen:
            continue
        seen.add(places)
        size = max(max(axis) - min(axis) for axis in zip(*places))
        level_height = min(tolerance, 0.01 * size)
        part.sort(key=lambda vert: at[vert].z)
        levels = []
        for vert in part:
            if levels and at[vert].z - at[levels[-1][0]].z <= level_height:
                levels[-1].append(vert)
            else:
                levels.append([vert])
        height_of = {vert: number for number, level in enumerate(levels) for vert in level}
        higher = {}
        stacked = []
        for number, level in enumerate(levels):
            ends, starts = [], []
            for vert in level:
                below = beside = 0
                above = higher[vert] = []
                for edge in vert.link_edges:
                    other = height_of.get(edge.other_vert(vert))
                    if other is None:
                        continue
                    if other > number:
                        above.append(edge.other_vert(vert))
                    elif other < number:
                        below += 1
                    else:
                        beside += 1
                if beside < 2 and len(level) > 1:
                    return None, False, False
                if not above:
                    ends.append(vert)
                if not below:
                    starts.append(vert)
            # A flat step: every vertex either ends the part below or starts the part above.
            if ends and starts and len(ends) + len(starts) == len(level):
                stacked += [ends, starts]
            else:
                stacked.append(level)
        levels = stacked
        level_of = {vert: number for number, level in enumerate(levels) for vert in level}
        reach = [[at[vert] for vert in level] for level in levels]
        middles = [sum(points, Vector()).to_2d() / len(points) for points in reach]
        straightest = {}
        for number, level in enumerate(levels):
            for vert in level:
                for other in higher[vert]:
                    # Each edge once, from its lower end. It passes the levels in between.
                    low, high = at[vert], at[other]
                    out = low.to_2d() - middles[number]
                    to = high.to_2d() - middles[level_of[other]]
                    # A point in the middle of its level, such as a tip, is on no side.
                    if min(out.length, to.length) > 1e-6 * size:
                        crossed = crossed or out.dot(to) < CROSSED_OVER * out.length * to.length
                        pair = number, level_of[other]
                        straightest[pair] = min(straightest.get(pair, math.pi), out.angle(to))
                    for passed in range(number + 1, level_of[other]):
                        height = reach[passed][0].z
                        reach[passed].append(low.lerp(high, (height - low.z) / (high.z - low.z)))
        twisted = twisted or max(straightest.values(), default=0) > TURNED_RING
        profiles.append(
            [([p.to_2d() for p in points], len(level)) for level, points in zip(levels, reach)]
        )
    return profiles, crossed, twisted


def _without_rotation(obj) -> Matrix:
    """Turns a place in the object into one with the object's scale, but standing upright.

    Up is square to the object's own X and Y axes. So what is level in the object is
    level here, also when a stretched parent has slanted the object.
    """
    matrix = obj.matrix_world.to_3x3()
    across = matrix.col[0].normalized()
    up = matrix.col[0].cross(matrix.col[1]).normalized()
    return Matrix((across, up.cross(across), up)) @ matrix


def _widths(levels: list[tuple[list[Vector], int]]) -> list[float]:
    """How far each level reaches from the middle of its own vertices."""
    widths = []
    for points, own in levels:
        middle = sum(points[:own], Vector((0.0, 0.0))) / own
        widths.append(max((point - middle).length for point in points))
    return widths


def _middle_of_outline(points: list[Vector], otherwise: Vector) -> Vector:
    """The middle of the area inside the outline of some flat points, or `otherwise` when they have none."""
    corners = [points[number] for number in convex_hull_2d(points)] if len(points) > 2 else []
    middle, area = Vector((0.0, 0.0)), 0.0
    for one, other in zip(corners, corners[1:] + corners[:1]):
        share = (one - otherwise).cross(other - otherwise)
        middle += share * (one + other + otherwise) / 3
        area += share
    return middle / area if abs(area) > 1e-12 else otherwise


def _thickness(points: list[Vector]) -> float:
    """How far a level reaches from side to side where it is thinnest, as half of that."""
    middle = sum(points, Vector((0.0, 0.0))) / len(points)
    spread = [point - middle for point in points]
    xx = sum(point.x * point.x for point in spread)
    yy = sum(point.y * point.y for point in spread)
    xy = sum(point.x * point.y for point in spread)
    # The direction in which the points lie closest together.
    turn = 0.5 * math.atan2(2 * xy, xx - yy) + math.pi / 2
    across = [point.dot(Vector((math.cos(turn), math.sin(turn)))) for point in spread]
    return (max(across) - min(across)) / 2


def _why_no_ring(profiles: list[list[tuple[list[Vector], int]]]) -> str:
    """What a model without a narrow ring has instead, in one sentence for the user."""
    wider = hardly = lopsided = at_an_end = False
    for levels in profiles:
        widths = _widths(levels)
        wider = wider or bool(_narrow_runs([-width for width in widths], 1 / SAME_WIDTH))
        at_an_end = at_an_end or min(widths[0], widths[-1]) < SAME_WIDTH * max(widths)
        # Look from the middle of the widest level to 24 sides. How far does each level reach
        # there, compared with what is above and below it? A level is only listed for the
        # sides where it is part of a narrow ring.
        points, own = levels[widths.index(max(widths))]
        middle = sum(points[:own], Vector((0.0, 0.0))) / own
        shares: dict[int, list[float]] = {}
        for turn in range(24):
            side = Vector((math.cos(math.pi * turn / 12), math.sin(math.pi * turn / 12)))
            reach = [max((point - middle).dot(side) for point in points) for points, _own in levels]
            for run in _narrow_runs(reach, SAME_WIDTH):
                for number in run if len(run) > 1 else ():
                    limit = min(max(reach[:number]), max(reach[number + 1 :]))
                    shares.setdefault(number, []).append(reach[number] / limit if limit > 0 else 1.0)
        for found in shares.values():
            if len(found) == 24 and max(found) - min(found) <= 0.1:
                hardly = True
            else:
                lopsided = True
    if wider:
        return "A ring is wider than the parts above and below it, but it should be narrower"
    if lopsided:
        return (
            "A ring goes in further on some sides than on others. "
            "It must be narrower all the way around"
        )
    if hardly:
        return (
            "A ring is only a little narrower than the parts above and below it. "
            "Select all of it and scale it in further"
        )
    if at_an_end:
        return (
            "The narrow part reaches the very top or the very bottom. It needs a wider part above "
            "it and below it, in one piece with it"
        )
    return "No whole ring of faces is narrower than the parts above and below it"


def _narrow_runs(widths: list[float], at_most: float) -> list[list[int]]:
    """The runs of levels next to each other that are narrow, each as its numbers.

    A level is narrow when its width is at most `at_most` times the largest width
    below it and the largest width above it. The first and the last level never
    are. The small extra keeps a rounding error from deciding a level exactly at
    the limit. With the widths negated and 1 / `at_most`, the runs are the wide ones.
    """
    below, above = [], []
    for collected, order in ((below, widths), (above, widths[::-1])):
        largest = -math.inf
        for width in order:
            collected.append(largest)
            largest = max(largest, width)
    above.reverse()
    runs, run = [], []
    for number in range(1, len(widths) - 1):
        limit = at_most * min(below[number], above[number])
        if widths[number] <= limit + 1e-5 * abs(limit):
            run.append(number)
        elif run:
            runs.append(run)
            run = []
    if run:
        runs.append(run)
    return runs


# Materials. These rules read the node tree by following the wires back from the Material
# Output, never by the names of nodes: a learner's nodes are called "Noise Texture.001".


def material_on_faces(context, name: str) -> Result:
    """Every face of the object must have a material: the slot that it uses is not empty."""
    with _open_mesh(context, name) as (obj, bm, failure):
        if failure:
            return failure
        areas = _material_areas(obj, bm)
        if None not in areas:
            return OK
        if not any(slot.material for slot in obj.material_slots):
            return False, f'"{name}" has no material yet'
        slots = obj.material_slots
        return Fault(
            f'{"Some of the" if len(areas) > 1 else "The"} faces of "{name}" use a material slot that is empty',
            mesh_at(obj, bm, [face for face in bm.faces if not slots[min(face.material_index, len(slots) - 1)].material]),
        )


def material_texture(context, name: str) -> Result:
    """A texture must reach the colour of the surface, with or without other nodes on the way.

    With several materials, the one on the largest part of the object is judged.
    The colour is Base Color on a Principled BSDF and Color on a simpler shader such as
    Diffuse BSDF, which is a sensible material too.
    """
    with _open_mesh(context, name) as (obj, bm, failure):
        if failure:
            return failure
        tree, shaders, problem = _surface(obj, bm)
        if problem:
            return False, problem
        reached = [node for shader in shaders for node in _nodes_behind(_colour_input(shader)) if _is_texture(node)]
        problems = [_texture_problem(obj, texture) for texture in reached]
        if "" in problems:
            return OK
        if problems:
            return False, problems[0]
        return False, _where_the_texture_goes(tree, shaders)


def material_ramp(context, name: str, colors: int = 2, look: str | None = None) -> Result:
    """A Color Ramp between the texture and the surface must give it `colors` different colours.

    Black, white and gray don't count, because that is what a new Color Ramp has. More stops
    than `colors` may have them, for example a black one for the gaps between planks. With the
    look "wood", that many of them must be brown.
    """
    with _open_mesh(context, name) as (obj, bm, failure):
        if failure:
            return failure
        tree, shaders, problem = _surface(obj, bm)
        if problem:
            return False, problem
        trails = [step for shader in shaders for step in _trail_behind(_colour_input(shader))]
        found = [(node, groups, output) for node, groups, output in trails if node.bl_idname == _RAMP]
        ramps = [(node, groups) for node, groups, output in found if not _one_value(node, output)]
        if found and not ramps:
            return False, _alpha_problem(_colour_input(shaders[0]))
        if not ramps:
            place = f"between the texture and {_colour_input(shaders[0]).name}"
            unused = _unused_shader(tree, shaders, lambda node: node.bl_idname == _RAMP)
            if unused:
                return False, unused
            wired = [node for shader in shaders for node in _nodes_behind(_colour_input(shader), switched_off=True)]
            if any(node.bl_idname == _RAMP for node in wired):
                return False, f"There is a Color Ramp {place}, but it is switched off (muted) or left out by a mix node"
            if any(node.bl_idname == _RAMP for node in tree.nodes):
                return False, f"There is a Color Ramp in the material, but it is not {place}"
            return False, f"There is no Color Ramp {place}"
        problems = [_ramp_problem(ramp, groups, colors, look) for ramp, groups in ramps]
        return OK if "" in problems else (False, problems[0])


def material_setting(
    context, name: str, setting: str, at_least: float | None = None, at_most: float | None = None
) -> Result:
    """A number on the surface's shader, such as Metallic or Roughness, must lie within limits.

    A Diffuse BSDF is never metal and always matt, so it counts as Metallic 0 and Roughness 1.
    A Glossy or Metallic BSDF counts as Metallic 1.
    """
    with _open_mesh(context, name) as (obj, bm, failure):
        if failure:
            return failure
        _tree, shaders, problem = _surface(obj, bm)
        if problem:
            return False, problem
        for shader in shaders:
            fixed = _FIXED_SETTINGS.get((shader.bl_idname, setting))
            socket = shader.inputs.get(setting)
            if fixed is None and socket is None:
                return False, f"The material uses {_title(shader)}, which has no {setting}. Principled BSDF has it"
            if fixed is None and _live_links(socket):
                return False, f"A wire is connected to {setting}, so the number you set there is not used"
            value = socket.default_value if fixed is None else fixed
            # The slack is what the rounding in the message hides.
            low = at_least is not None and value < at_least - 0.0005
            high = at_most is not None and value > at_most + 0.0005
            if not low and not high:
                continue
            if fixed is not None:
                always = _FIXED_REASONS[setting, fixed]
                return False, f"The material uses {_title(shader)}, which {always}. Principled BSDF lets you choose"
            limit = f"{_number(at_least)} or more" if low else f"{_number(at_most)} or less"
            return False, f"{setting} is {_number(value)}, needs {limit}"
        return OK


RULES.update(
    {
        "material_on_faces": material_on_faces,
        "material_texture": material_texture,
        "material_ramp": material_ramp,
        "material_setting": material_setting,
    }
)

_RAMP = "ShaderNodeValToRGB"
# Shaders of a solid surface that light falls on. One that glows or lets light through is no surface to colour.
_SURFACE_SHADERS = {
    "ShaderNodeBsdfPrincipled",
    "ShaderNodeBsdfDiffuse",
    "ShaderNodeBsdfAnisotropic",
    "ShaderNodeBsdfMetallic",
    "ShaderNodeBsdfSheen",
    "ShaderNodeBsdfToon",
    "ShaderNodeSubsurfaceScattering",
}
_FIXED_SETTINGS = {
    ("ShaderNodeBsdfDiffuse", "Metallic"): 0.0,
    ("ShaderNodeBsdfDiffuse", "Roughness"): 1.0,
    ("ShaderNodeBsdfAnisotropic", "Metallic"): 1.0,
    ("ShaderNodeBsdfMetallic", "Metallic"): 1.0,
}
# What to say of a shader whose setting is always this.
_FIXED_REASONS = {
    ("Metallic", 0.0): "is never a metal",
    ("Metallic", 1.0): "makes it a metal",
    ("Roughness", 1.0): "is always dull",
}


@kept
def _material_areas(obj, bm) -> dict:
    """The area that each material covers, in the object's own space. None stands for no material."""
    slots = [slot.material for slot in obj.material_slots] or [None]
    # A number past the last slot shows the last one.
    number = numpy.minimum([face.material_index for face in bm.faces], len(slots) - 1)
    areas, found = numpy.bincount(number, arrays.areas(bm)), {}
    for slot in number[numpy.sort(numpy.unique(number, return_index=True)[1])].tolist():
        found[slots[slot]] = found.get(slots[slot], 0.0) + float(areas[slot])
    return found


def _surface(obj, bm) -> tuple:
    """The node tree of the object's main material and the shaders that reach its surface, or why there are none."""
    areas = {material: area for material, area in _material_areas(obj, bm).items() if material}
    if not areas:
        return None, [], f'"{obj.name}" has no material on its faces, so there is nothing to look at yet'
    tree, shaders, problem = _shaders_of(max(areas, key=areas.get))
    return tree, shaders, problem or _why_not_plain(shaders)


def _why_not_plain(shaders) -> str:
    """Why the colour of a surface can't be seen as it is set, or "": it is see-through, or it glows."""
    for shader in shaders:
        alpha, strength, glow = (shader.inputs.get(name) for name in ("Alpha", "Emission Strength", "Emission Color"))
        if alpha is not None and not alpha.is_linked and alpha.default_value < 0.1:
            return f"Alpha is {_number(alpha.default_value)}, so the material can't be seen. Set Alpha to 1"
        if strength is not None and not strength.is_linked and strength.default_value > 0.1:
            if glow.is_linked or max(glow.default_value[:3]) > 0.01:
                return f"The material glows. Under Emission, set Strength to 0, not {_number(strength.default_value)}"
    return ""


def _shaders_of(material) -> tuple:
    """The node tree of a material and the shaders that reach its surface, or why there are none."""
    tree = material.node_tree
    output = tree and _output_node(tree)
    if not output:
        return tree, [], "The material has no Material Output node, so nothing of it can be seen"
    behind = list(_nodes_behind(output.inputs["Surface"], through_shaders=True))
    if not behind:
        return tree, [], "No wire reaches Surface on the Material Output node, so the material is not used"
    shaders = [node for node in behind if node.bl_idname in _SURFACE_SHADERS]
    if shaders:
        return tree, shaders, ""
    first = behind[0]
    if any(socket.type == "SHADER" for socket in first.outputs):
        others = [node for node in behind if not any(socket.type == "SHADER" for socket in node.inputs)]
        return tree, [], f"The material uses {_title((others or behind)[0])} instead of Principled BSDF"
    return tree, [], (
        f"{_title(first)} is wired straight to the Material Output, so light and shadow don't work on it. "
        "A Principled BSDF belongs between them"
    )


def _output_node(tree):
    """The Material Output that is in use. A material can have one for each render engine."""
    return tree.get_output_node("EEVEE") or tree.get_output_node("CYCLES")


def _colour_input(shader):
    return shader.inputs.get("Base Color") or shader.inputs["Color"]


def _is_texture(node) -> bool:
    return node.bl_idname.startswith("ShaderNodeTex") and node.bl_idname != "ShaderNodeTexCoord"


def _number(value: float) -> str:
    """A number as short as it can be: 0.8, not 0.800."""
    return f"{round(value, 3) + 0.0:g}"


def _title(node) -> str:
    """What the node's title bar says."""
    return f'"{node.label or node.bl_label}"'


def _live_links(socket) -> list:
    return [link for link in socket.links if link.is_valid and not link.is_muted]


def _nodes_behind(socket, **options):
    """Every node whose result reaches an input socket, nearest first."""
    return (node for node, _groups, _output in _trail_behind(socket, **options))


def _trail_behind(socket, groups: tuple = (), through_shaders: bool = False, switched_off: bool = False):
    """Follow the wires back from an input socket.

    Yields each node with the group nodes it is inside of and the output that the wire starts at.
    Leaves out what a muted node or wire cuts off, the side of a mix node that its Factor
    leaves out, and what lies behind an output that gives one value everywhere. With
    `switched_off` those count too. With `through_shaders` it only follows shaders, so the
    nodes behind the colour of a shader are not part of it.
    """
    todo = [(socket, groups)]
    seen = set()
    while todo:
        socket, groups = todo.pop(0)
        for link in socket.links if switched_off else _live_links(socket):
            node, output = link.from_node, link.from_socket
            key = (node.as_pointer(), output.identifier, tuple(group.as_pointer() for group in groups))
            if key in seen:
                continue
            seen.add(key)
            if node.bl_idname == "NodeGroupInput":
                if groups:
                    todo += [(outer, groups[:-1]) for outer in groups[-1].inputs if outer.identifier == output.identifier]
                continue
            if node.mute and not switched_off:
                todo += [(inside.from_socket, groups) for inside in node.internal_links if inside.to_socket == output]
                continue
            if node.bl_idname == "ShaderNodeGroup":
                inside = node.node_tree.nodes if node.node_tree else ()
                ends = [end for end in inside if end.bl_idname == "NodeGroupOutput" and end.is_active_output]
                inputs = [inner for end in ends for inner in end.inputs if inner.identifier == output.identifier]
                todo += [(inner, (*groups, node)) for inner in inputs]
                continue
            if node.bl_idname != "NodeReroute":
                yield node, groups, output
            if _one_value(node, output) and not switched_off:
                continue
            inputs = [
                inner
                for inner in node.inputs
                if inner.enabled and (switched_off or not _factor_leaves_out(node, inner))
            ]
            if through_shaders:
                inputs = [inner for inner in inputs if inner.type == "SHADER"]
            todo += [(inner, groups) for inner in inputs]


def _one_value(node, output) -> bool:
    """Whether an output gives the same value everywhere, whatever comes in: Alpha on a Color Ramp whose stops are all as solid."""
    if node.bl_idname != _RAMP or output != node.outputs["Alpha"]:
        return False
    alphas = [stop.alpha for stop in node.color_ramp.elements]
    return max(alphas) - min(alphas) < 0.01


def _alpha_problem(colour) -> str:
    return (
        f"The wire to {colour.name} starts at Alpha on the Color Ramp, which is one number and has no colors. "
        "It must start at Color, the dot above it"
    )


def _unused_shader(tree, shaders: list, wanted) -> str:
    """Say so when a node that is looked for sits behind the colour of a shader that is not in use."""
    for node in tree.nodes:
        if node.bl_idname not in _SURFACE_SHADERS or node in shaders:
            continue
        if any(wanted(found) for found in _nodes_behind(_colour_input(node))):
            return (
                f"Your nodes are wired to a {node.label or node.bl_label} node that the material does not use. "
                f"Drag from {node.outputs[0].name} on that node to Surface on the Material Output"
            )
    return ""


def _factor_leaves_out(node, socket) -> bool:
    """Whether a mix node with a Factor of 0 or 1 shows nothing of this input."""
    if node.bl_idname == "ShaderNodeMix":
        plain = node.data_type != "RGBA" or node.blend_type == "MIX"
        is_first, is_second = socket.name == "A", socket.name == "B"
    elif node.bl_idname == "ShaderNodeMixShader":
        plain = True
        is_first, is_second = socket == node.inputs[1], socket == node.inputs[2]
    else:
        return False
    factor = next((inner for inner in node.inputs if inner.enabled and inner.name == "Factor"), None)
    if factor is None or factor.type != "VALUE" or factor.is_linked:
        return False
    return (is_second and factor.default_value <= 0) or (is_first and plain and factor.default_value >= 1)


def _texture_problem(obj, texture) -> str:
    """Why a texture that reaches the colour gives only one flat colour, or ""."""
    instead = "Use a texture that needs none, such as Noise Texture or Wave Texture"
    if texture.bl_idname in ("ShaderNodeTexImage", "ShaderNodeTexEnvironment") and texture.image is None:
        return f"{_title(texture)} has no image in it. {instead}"
    if texture.bl_idname == "ShaderNodeTexImage":
        if not texture.inputs["Vector"].is_linked and not obj.data.uv_layers:
            return (
                f'{_title(texture)} needs a UV map, and "{obj.name}" has none. {instead}'
            )
    scale = texture.inputs.get("Scale")
    if scale is not None and not scale.is_linked:
        value = abs(scale.default_value)
        if value == 0:
            return f"Scale on {_title(texture)} is 0, so the texture is one flat color. Set it to 5"
        # Without a wire into Vector the texture lies across the whole object once.
        if value < 0.1 and not texture.inputs["Vector"].is_linked:
            return f"Scale on {_title(texture)} is only {_number(value)}, so the texture looks like one flat color. Set it to 5"
    return ""


def _where_the_texture_goes(tree, shaders: list) -> str:
    """Say what is wrong when no texture reaches the colour of the surface."""
    for shader in shaders:
        colour = _colour_input(shader)
        if any(_one_value(node, output) for node, _groups, output in _trail_behind(colour)):
            return _alpha_problem(colour)
        if any(_is_texture(node) for node in _nodes_behind(colour, switched_off=True)):
            return (
                f"A texture is wired to {colour.name}, but something on the way is switched off (muted), "
                "or a mix node has a Factor that leaves the texture out"
            )
    ends = [(shader, socket) for shader in shaders for socket in shader.inputs]
    output = _output_node(tree)
    ends += [(output, socket) for socket in output.inputs if socket.name != "Surface"]
    for node, socket in ends:
        texture = next((found for found in _nodes_behind(socket) if _is_texture(found)), None)
        if texture:
            return f"{_title(texture)} is wired to {socket.name}, not to {_colour_input(shaders[0]).name}"
    unused = _unused_shader(tree, shaders, _is_texture)
    if unused:
        return unused
    texture = next((node for node in tree.nodes if _is_texture(node)), None)
    if texture:
        return f"{_title(texture)} is in the material, but no wire leads from it to {_colour_input(shaders[0]).name}"
    return "There is no texture node in the material yet"


def _ramp_problem(ramp, groups: tuple, colors: int, look: str | None = None) -> str:
    """Why a Color Ramp doesn't show enough colours of its own, or ""."""
    factor = ramp.inputs[0]
    if not any(_is_texture(node) for node in _nodes_behind(factor, groups=groups)):
        if _live_links(factor):
            return "No texture reaches Factor on the Color Ramp"
        return "Nothing is wired to Factor on the Color Ramp, so it gives one flat color"
    stops = [_seen_color(stop.color) for stop in ramp.color_ramp.elements]
    if len(stops) < colors:
        return (
            f"The Color Ramp has only {len(stops)} stop, so it gives one flat color. "
            "Press the + button on the Color Ramp node to add a stop"
        )
    own = [stop for stop in stops if max(stop) - min(stop) > 0.05]
    different = []
    for stop in own:
        if all(_color_distance(stop, other) > 0.1 for other in different):
            different.append(stop)
    if not own:
        return "The Color Ramp has only black, white or gray in it"
    if len(different) < colors:
        if len(own) < len(stops):
            return "The Color Ramp needs more colors of its own: a stop is still black, white or gray"
        return "The stops of the Color Ramp have almost the same color, so the texture hardly shows"
    if look == "wood" and sum(map(_is_brown, different)) < colors:
        return f"The Color Ramp needs {colors} browns, a dark one and a light one, and it has another color instead"
    # Textures give values around the middle, and few of them reach far to the ends.
    shown = [_seen_color(ramp.color_ramp.evaluate(0.2 + 0.03 * step)) for step in range(21)]
    if all(_color_distance(shown[0], color) < 0.05 for color in shown):
        return "The stops of the Color Ramp are so far to one side that only one color shows"
    return ""


def _seen_color(color) -> tuple:
    """A colour as the screen shows it, from 0 to 1.

    Blender keeps the amount of light instead, and there the dark colours lie close together.
    """
    return tuple(
        12.92 * value if value <= 0.0031308 else 1.055 * value ** (1 / 2.4) - 0.055
        for value in (min(1.0, max(0.0, channel)) for channel in color[:3])
    )


def _color_distance(one: tuple, other: tuple) -> float:
    return max(abs(a - b) for a, b in zip(one, other))


def _by(lengths) -> str:
    return " by ".join(f"{length:.2f}" for length in lengths) + " m"


def _same_lengths(found, wanted, tolerance: float) -> bool:
    return all(abs(a - b) <= tolerance + 1e-5 for a, b in zip(sorted(found), sorted(wanted), strict=True))


def _visible_meshes(context) -> list:
    return [
        obj
        for obj in context.scene.objects
        if obj.type == "MESH" and obj.visible_get(view_layer=context.view_layer)
    ]


def _directions(points: list[Vector], faces: dict) -> dict:
    """The area that faces each way, as {direction: [normal, area]}. Opposite ways are two."""
    found = {}
    for ring in faces.values():
        normal = _area_normal([points[number] for number in ring])
        area = normal.length
        normal.normalize()
        entry = found.setdefault(tuple(round(value, 3) + 0.0 for value in normal), [normal, 0.0])
        entry[1] += area
    return found


def _cylinder_of(obj, points: list[Vector], faces: dict) -> tuple[int, float, float] | None:
    """The number of sides, the radius and the depth of an even cylinder, or None for another shape."""
    if not faces:
        return None
    used = [points[number] for number in {number for ring in faces.values() for number in ring}]
    turned = obj.matrix_world.to_3x3()
    axes = [turned.col[number].normalized() for number in (2, 0, 1)]
    # With its rotation applied, the object's own axes say nothing. Then an end shows the
    # way. On a thin cylinder every side is larger, and the axis is square to two of those.
    ways = sorted(_directions(points, faces).values(), key=lambda entry: -entry[1])
    largest = [normal for normal, _area in ways[:5]]
    axes += largest
    # An opposite side says nothing and an end gives a wrong axis, so several are tried.
    crossed = [largest[0].cross(normal) for normal in largest[1:]]
    crossed = [axis for axis in crossed if axis.length > 0.05]
    axes += [axis.normalized() for axis in crossed[:3]]
    for axis in axes:
        found = _cylinder_along(axis, used, points, faces)
        if found:
            return found
    return None


def _cylinder_along(axis: Vector, used: list, points: list, faces: dict):
    """What `_cylinder_of` returns, for a cylinder that lies along `axis`."""
    along = [point.dot(axis) for point in used]
    low, high = min(along), max(along)
    depth = high - low
    if depth < 1e-4:
        return None
    side = axis.orthogonal().normalized()
    across = axis.cross(side)
    center = sum(used, Vector()) / len(used)
    flat = [((point - center).dot(side), (point - center).dot(across)) for point in used]
    slack = 1e-3 * max(math.hypot(*at) for at in flat) or 1e-6

    hull = _outline(flat, slack)
    corners = [
        Vector(at)
        for before, at, after in zip(hull[-1:] + hull[:-1], hull, hull[1:] + hull[:1])
        # A point on a straight side is no corner. A turn of 0.01 is one of 600 sides.
        if (Vector(at) - Vector(before)).normalized().cross((Vector(after) - Vector(at)).normalized()) > 0.01
    ]
    if len(corners) < 3:
        return None
    middle = sum(corners, Vector((0.0, 0.0))) / len(corners)
    radii = [(corner - middle).length for corner in corners]
    edges = [(b - a).length for a, b in zip(corners, corners[1:] + corners[:1])]
    radius = sum(radii) / len(radii)
    if max(radii) - min(radii) > 0.02 * radius or max(edges) - min(edges) > 0.02 * radius:
        return None

    # The sides are straight when no face stands on a slant, and closed when both ends are full.
    outline = sum(a.cross(b) for a, b in zip(corners, corners[1:] + corners[:1])) / 2
    ends = [0.0, 0.0]
    for ring in faces.values():
        normal = _area_normal([points[number] for number in ring])
        facing = abs(normal.normalized().dot(axis))
        if facing > 0.999:
            height = points[ring[0]].dot(axis)
            if min(height - low, high - height) > 1e-3 * depth:
                return None
            ends[height - low > high - height] += normal.length
        elif facing > 0.02:
            return None
    if any(abs(end - abs(outline)) > 0.02 * abs(outline) for end in ends):
        return None
    return len(corners), radius, depth


def _outline(points: list[tuple], slack: float) -> list[tuple]:
    """The points on the outside of a flat cloud, going round. Points closer than `slack` are one.

    mathutils has convex_hull_2d, but that leaves out corners where the outline turns little.
    """
    # The two ends of an upright edge are one point here, give or take a rounding error.
    apart = {(round(x / slack), round(y / slack)): (x, y) for x, y in points}
    ordered = sorted(apart.values())

    def half(way):
        found = []
        for x, y in way:
            while len(found) > 1:
                (ax, ay), (bx, by) = found[-2:]
                if (bx - ax) * (y - ay) - (by - ay) * (x - ax) > 0:
                    break
                found.pop()
            found.append((x, y))
        return found[:-1]

    hull = half(ordered) + half(reversed(ordered))
    return [at for at, before in zip(hull, hull[-1:] + hull[:-1]) if math.dist(at, before) > slack]


def _box_of(points: list[Vector], faces: dict) -> list[float] | None:
    """The three lengths of a plain box, or None for another shape. Lines cut into it change nothing."""
    ways = sorted(_directions(points, faces).values(), key=lambda entry: -entry[1])
    axes = []
    for normal, _area in ways:
        if all(abs(normal.dot(axis)) < 0.001 for axis in axes):
            axes.append(normal)
    if len(axes) != 3:
        return None
    used = {number for ring in faces.values() for number in ring}
    reach = [[points[number].dot(axis) for number in used] for axis in axes]
    lows, highs = [min(along) for along in reach], [max(along) for along in reach]
    lengths = [high - low for low, high in zip(lows, highs)]
    if min(lengths) < 1e-4:
        return None
    covered = {}
    for ring in faces.values():
        corners = [points[number] for number in ring]
        for number, axis in enumerate(axes):
            heights = [corner.dot(axis) for corner in corners]
            for end, level in enumerate((lows[number], highs[number])):
                if all(abs(height - level) < 1e-3 * lengths[number] for height in heights):
                    area = _area_normal(corners).length
                    covered[number, end] = covered.get((number, end), 0.0) + area
                    break
            else:
                continue
            break
        else:
            return None  # a face that is not on the outside of the box
    for number, length in enumerate(lengths):
        whole = math.prod(lengths) / length
        if any(abs(covered.get((number, end), 0.0) - whole) > 0.01 * whole for end in (0, 1)):
            return None
    return lengths


def _alike(context, name: str, tolerance: float = 0.02) -> list:
    """The visible mesh objects with the shape and size of this one. The first is the object itself."""
    obj = context.scene.objects[name]
    return [obj, *_alike_among(context, obj, _visible_meshes(context), tolerance)]


def _hidden_alike(context, name: str, tolerance: float = 0.02) -> list:
    """The copies of this object that H has hidden, which Alt + H shows. A linked copy is none."""
    obj = context.scene.objects[name]
    hidden = [
        other
        for other in context.scene.objects
        if other.type == "MESH" and other.data != obj.data and other.hide_get(view_layer=context.view_layer)
    ]
    return _alike_among(context, obj, hidden, tolerance)


def _alike_among(context, obj, others: list, tolerance: float) -> list:
    """Those of the other mesh objects that have the shape and size of this one."""
    wanted = _distances(context, obj)
    if not wanted:
        return []
    # Reading a fine mesh takes long, and one with many times the faces is not alike.
    most = 10 * max(len(obj.data.polygons), 10)
    return [
        other
        for other in others
        if other != obj
        and len(other.data.polygons) <= most
        and _alike_distances(wanted, _distances(context, other), tolerance)
    ]


def _alike_distances(one: list[float], other: list[float], tolerance: float) -> bool:
    return len(one) == len(other) and all(abs(a - b) <= tolerance for a, b in zip(one, other))


def _distances(context, obj) -> list[float]:
    """How far each point of the mesh is from the middle of all, sorted: the same however it is turned."""
    with _open_mesh(context, obj.name) as (_obj, bm, failure):
        if failure:
            return []
        points, faces = _welded(obj, bm)
    used = [points[number] for number in {number for ring in faces.values() for number in ring}]
    if not used:
        return []
    middle = sum(used, Vector()) / len(used)
    return sorted((point - middle).length for point in used)


def _solid_of(context, obj, margin: float) -> tuple[list[Vector], BVHTree] | None:
    """The points of an object in the world and its faces, or None when it is flat or has no faces.

    Drawn in by `margin` metres toward its middle, or less when it is small, so that objects
    that only touch do not overlap.
    """
    with _open_mesh(context, obj.name) as (_obj, bm, failure):
        if failure:
            return None
        points, faces = _welded(obj, bm)
    if not faces:
        return None
    # Only the points that faces use, numbered from 0.
    number_of = {number: i for i, number in enumerate({n for ring in faces.values() for n in ring})}
    used = [points[number] for number in number_of]
    low = Vector([min(axis) for axis in zip(*used)])
    high = Vector([max(axis) for axis in zip(*used)])
    smallest = min(high - low)
    if smallest < 0.001:
        return None
    middle = (low + high) / 2
    keep = 1 - 2 * min(margin, 0.05 * smallest) / smallest
    origin = obj.matrix_world.translation
    world = [origin + middle + (point - middle) * keep for point in used]
    rings = [[number_of[number] for number in ring] for ring in faces.values()]
    return [*world, origin + middle], BVHTree.FromPolygons(world, rings)


def _boxes_meet(one, other) -> bool:
    """Whether the boxes around two objects touch, so that a closer look is worth the time."""
    if one.data.is_editmode or other.data.is_editmode:
        return True  # the box may be from before the last change
    a, b = ([obj.matrix_world @ Vector(corner) for corner in obj.bound_box] for obj in (one, other))
    return all(
        max(p[axis] for p in a) >= min(p[axis] for p in b)
        and max(p[axis] for p in b) >= min(p[axis] for p in a)
        for axis in range(3)
    )


def _overlap(one: tuple, other: tuple) -> bool:
    """Whether two solids of `_solid_of` share some space."""
    for axis in range(3):
        a, b = ([point[axis] for point in solid[0]] for solid in (one, other))
        if max(a) <= min(b) or max(b) <= min(a):
            return False
    if one[1].overlap(other[1]):
        return True
    # Without faces that cross, one lies wholly inside the other or they are apart. The
    # last point is the middle, which settles it for two that are in the same place. The
    # middle of a ring or of an open mesh is not in it, so there it says nothing.
    return any(
        _is_inside(points[0], solid[1])
        or (_is_inside(points[-1], solid[1]) and _is_inside(points[-1], own[1]))
        for points, own, solid in ((one[0], one, other), (other[0], other, one))
    )


# Directions spread evenly over a ball. No edge or corner of a plain model lies in one of them.
_ALL_ROUND = [
    Vector((math.cos(turn) * across, math.sin(turn) * across, height))
    for turn, height in ((0.3 + 2.39996 * number, (2 * number + 1) / 24 - 1) for number in range(24))
    for across in [math.sqrt(1 - height**2)]
]


def _is_inside(point: Vector, tree: BVHTree) -> bool:
    """Whether the surface closes the point in, on three sides out of four at least.

    An open mesh, such as two walls and a floor, has no inside. Something in front of it is not
    in it, but something in a box without a lid is.
    """
    leaves = sum(_leaves_through(point, direction, tree) for direction in _ALL_ROUND)
    return leaves >= 0.75 * len(_ALL_ROUND)


def _leaves_through(point: Vector, direction: Vector, tree: BVHTree) -> bool:
    """Whether a line from the point leaves through the surface: it crosses it an odd number of times."""
    crossed = 0
    while crossed < 1000:
        hit, _normal, _index, _distance = tree.ray_cast(point, direction)
        if hit is None:
            break
        crossed += 1
        point = hit + direction * 1e-4
    return crossed % 2 == 1


# Rules for a whole object that was moved, turned or sized in Object Mode, such as a crate in a pile.
# They measure where the faces are in the world and never read the location, rotation or scale. So it
# makes no difference whether a transform was applied, or whether the work was done in Edit Mode.


def box_size(context, name: str, size: list[float], tolerance: float = 0.02) -> Result:
    """The object must be `size` metres big: its two sides on the ground, in any order, and its height.

    The sides are measured along the object itself, so it can be turned around the Z axis.
    """
    with _open_mesh(context, name) as (obj, bm, failure):
        if failure:
            return failure
        box = _standing_box(obj, bm)
        if box.tilted:
            # Its own axes still show the size, as long as the rotation is not applied.
            if _close(sorted(_own_size(obj, bm)), sorted(size), tolerance):
                return OK
            return False, f'"{name}" is tilted, so its size can\'t be measured'
        *ground, height = size
        tall = box.high - box.low
        if _close([*sorted(box.sides), tall], [*sorted(ground), height], tolerance):
            return OK
        return False, (
            f'"{name}" is {box.sides[0]:.2f} by {box.sides[1]:.2f} m and {tall:.2f} m high, '
            f"needs {ground[0]:.2f} by {ground[1]:.2f} m and {height:.2f} m high"
        )


def stands_on(
    context, name: str, other: str, off_center: float = 0.05, tolerance: float = 0.01
) -> Result:
    """The object must stand on top of `other`, with its middle over the middle of `other`.

    The middles may be `off_center` metres apart, seen from above.
    """
    box, below, failure = _two_boxes(context, name, other)
    if failure:
        return failure
    problems = []
    gap = box.low - below.high
    if abs(gap) > tolerance:
        level = "above" if gap > 0 else "below"
        problems.append(f'its underside is {abs(gap):.2f} m {level} the top of "{other}"')
    apart = (box.middle - below.middle).length
    if apart > off_center:
        problems.append(f'its middle is {apart:.2f} m to the side of the middle of "{other}"')
    if problems:
        return False, f'"{name}" does not stand on the middle of "{other}": {" and ".join(problems)}'
    return OK


def stands_beside(
    context, name: str, other: str, max_gap: float = 0.02, tolerance: float = 0.01, max_turn: float = 2.0
) -> Result:
    """The object must stand on the same level as `other` and against one of its sides.

    Any side will do. At least half of the object must be in front of that side,
    so touching no more than a corner is not enough. Its sides must run the same
    way as those of `other`, within `max_turn` degrees. Otherwise only one of its
    corners would touch the side.
    """
    box, beside, failure = _two_boxes(context, name, other)
    if failure:
        return failure
    rise = box.low - beside.low
    if abs(rise) > tolerance:
        level = "higher" if rise > 0 else "lower"
        return False, f'The underside of "{name}" is {abs(rise):.2f} m {level} than that of "{other}"'
    turn = _turn_between(box, beside)
    if turn > max_turn + 0.01:
        return False, (
            f'The sides of "{name}" are turned {turn:.0f} degrees from those of "{other}", '
            "so it can't stand flat against one of them"
        )
    # How far apart the two are along each side of `other`. Below zero they overlap.
    gaps, widths = [], []
    for axis, side in zip(beside.axes, beside.sides):
        along = [(corner - beside.middle).dot(axis) for corner in box.outline]
        gaps.append(max(min(along) - side / 2, -side / 2 - max(along)))
        widths.append(max(along) - min(along))
    nearest = gaps.index(max(gaps))
    if gaps[nearest] < -max_gap:
        return False, f'"{name}" goes {-gaps[nearest]:.2f} m into "{other}"'
    if -gaps[1 - nearest] < widths[1 - nearest] / 2 - tolerance:
        return False, f'"{name}" stands past a corner of "{other}" and not in front of one of its sides'
    if gaps[nearest] > max_gap:
        return False, f'There is a gap of {gaps[nearest]:.2f} m between "{name}" and "{other}"'
    return OK


def turned_from(context, name: str, other: str, degrees: float, tolerance: float = 2.0) -> Result:
    """The sides of the object must be turned `degrees` away from those of `other`, seen from above.

    The rule sees a box, which looks the same after every quarter turn. So the
    angle between the sides is 0 to 45 degrees, and 45, 135 and -45 are all the
    same. Which way it was turned makes no difference either.
    """
    box, still, failure = _two_boxes(context, name, other)
    if failure:
        return failure

    found, wanted = _turn_between(box, still), _between_sides(degrees)
    if abs(found - wanted) <= tolerance + 0.01:
        return OK
    if found < 0.5:
        return False, f'The sides of "{name}" run the same way as those of "{other}", needs a turn of {wanted:g} degrees'
    return False, f'The sides of "{name}" are turned {found:.0f} degrees from those of "{other}", needs {wanted:g}'


RULES |= {
    "box_size": box_size,
    "stands_on": stands_on,
    "stands_beside": stands_beside,
    "turned_from": turned_from,
}


class _StandingBox(NamedTuple):
    """The box around an object, in the world. It stands upright and is turned to fit the object."""

    tilted: bool  # the object does not rest on a flat side
    low: float
    high: float
    middle: Vector  # x and y
    axes: tuple[Vector, Vector]  # x and y, the way its two sides run
    sides: tuple[float, float]
    outline: list[Vector]  # x and y of the corners of the object, seen from above


def _standing_box(obj, bm, flat: float = 0.01) -> _StandingBox:
    """Fit the smallest upright box around an object. Vertices without a face are ignored.

    A tilted box rests on a corner or an edge. So the points at the lowest level,
    which may differ by `flat` metres, must cover half of what is seen from above.
    """
    points = [obj.matrix_world @ vert.co for vert in bm.verts if vert.link_faces]
    low, high = min(point.z for point in points), max(point.z for point in points)
    outline = _hull_outline(points)
    underside = _hull_outline([point for point in points if point.z - low <= flat])
    angle = -box_fit_2d(outline)
    axes = Vector((math.cos(angle), math.sin(angle))), Vector((-math.sin(angle), math.cos(angle)))
    middle, sides = Vector((0.0, 0.0)), []
    for axis in axes:
        along = [corner.dot(axis) for corner in outline]
        middle += axis * (min(along) + max(along)) / 2
        sides.append(max(along) - min(along))
    tilted = _outline_area(underside) < _outline_area(outline) / 2
    return _StandingBox(tilted, low, high, middle, axes, (sides[0], sides[1]), outline)


def _between_sides(angle: float) -> float:
    """A turn in degrees as a box shows it: 0 to 45, because every quarter turn looks the same."""
    return min(angle % 90, -angle % 90)


def _turn_between(box: _StandingBox, other: _StandingBox) -> float:
    """How many degrees the sides of two standing boxes are turned from each other, seen from above."""
    first, second = (math.degrees(math.atan2(found.axes[0].y, found.axes[0].x)) for found in (box, other))
    return _between_sides(first - second)


def _two_boxes(context, name: str, other: str) -> tuple:
    """The standing boxes of two objects and None, or the reason why they can't be compared as the third."""
    boxes = []
    for who in (name, other):
        with _open_mesh(context, who) as (obj, bm, failure):
            if failure:
                return None, None, failure
            boxes.append(_standing_box(obj, bm))
        if boxes[-1].tilted:
            return None, None, (False, f'"{who}" is tilted, so it does not stand flat')
    return *boxes, None


def _hull_outline(points: list[Vector]) -> list[Vector]:
    """The corners of the line around points that are seen from above."""
    flat = [point.to_2d() for point in points]
    return [flat[index] for index in convex_hull_2d(flat)]


def _outline_area(corners: list[Vector]) -> float:
    return abs(sum(a.cross(b) for a, b in zip(corners, [*corners[1:], *corners[:1]]))) / 2


def _own_size(obj, bm) -> list[float]:
    """How long the object is along its own three axes, in the world's metres."""
    points = [vert.co for vert in bm.verts if vert.link_faces]
    return [
        (max(point[axis] for point in points) - min(point[axis] for point in points)) * column.length
        for axis, column in enumerate(obj.matrix_world.to_3x3().col)
    ]


def _close(found: list[float], wanted: list[float], tolerance: float) -> bool:
    # The small extra keeps a rounding error from failing a size exactly at the limit.
    return all(abs(a - b) <= tolerance + 1e-5 for a, b in zip(found, wanted, strict=True))


# The rules about the saved file, for lesson 1-05.
#
# They read the name and folder of the open file, the names of the files beside it, and the
# names of the objects in one of those files. They never save, write, rename or delete a
# file, and they bring nothing from another file into this one.

_NEVER_SAVED = "This file was never saved, so it has no name yet"


def file_saved(context) -> Result:
    """The open file must have been saved at least once, so that it has a name and a folder."""
    return OK if context.blend_data.filepath else (False, _NEVER_SAVED)


def file_unchanged(context) -> Result:
    """The open file may have no changes that are not saved. A click on an object is a change too."""
    path = context.blend_data.filepath
    if not path:
        return False, _NEVER_SAVED
    if context.blend_data.is_dirty:
        return False, f'"{_file_name(path)}" has changes that are not saved yet'
    return OK


def file_later_version(context, first: str) -> Result:
    """The open file must be a later version of the file named `first`.

    That is a file with another name that starts the same way and ends in .blend, as Save
    Incremental makes it: "stack1.blend" for "stack.blend". Capital letters don't matter,
    because they don't on every computer.
    """
    path = context.blend_data.filepath
    if not path:
        return False, _NEVER_SAVED
    name = _file_name(path)
    plain, start = name.casefold(), _without_ending(first)
    if plain == first.casefold():
        return False, f'The open file is "{name}". That is the first version, not the second'
    if _is_backup(plain):
        return False, f'The open file is "{name}". That is a backup file of Blender, not a version you saved yourself'
    if plain.startswith(start.casefold()) and plain.endswith(".blend"):
        return OK
    return False, (
        f'The open file is "{name}". The name of the second version must start with "{start}" '
        f'and end in .blend, like "{start}1.blend"'
    )


def file_beside(context, file: str) -> Result:
    """A file with this name must be in the folder of the open file. It may be the open file itself."""
    path = context.blend_data.filepath
    if not path:
        return False, _NEVER_SAVED
    return OK if _beside(path, file) else (False, _no_file_beside(path, file))


def file_objects(context, file: str, has: list[str] | None = None, lacks: list[str] | None = None) -> Result:
    """The file with this name, beside the open file, must hold the objects in `has` and none of those in `lacks`.

    A name in `lacks` also counts when it is spelled with other capital letters or has a number like .001.

    Only the names of its objects are read. The open file itself can't be looked at this
    way, and what is on the screen may differ from what is on the disk.
    """
    path = context.blend_data.filepath
    if not path:
        return False, _NEVER_SAVED
    found = _beside(path, file)
    if not found:
        return False, _no_file_beside(path, file)
    name = _file_name(found)
    if _same_file(found, path):
        return False, f'"{name}" is the open file. Open your second version to have this checked'
    objects = _objects_in(context, found)
    if objects is None:
        return False, f'"{name}" could not be read as a Blender file'
    for wanted in has or []:
        if wanted not in objects:
            return False, f'"{name}" has no object named "{wanted}"'
    for unwanted in lacks or []:
        for found_name in sorted(objects):
            if _bare_name(found_name) == _bare_name(unwanted):
                return False, f'"{name}" already has an object named "{found_name}"'
    return OK


def _bare_name(name: str) -> str:
    """The name without the number Blender adds, its capital letters and the spaces around it: "barrel.001 " is a barrel too."""
    return re.sub(r"\.\d{3,}$", "", name.strip()).casefold()


_FILE_RULES = {
    "file_saved": file_saved,
    "file_unchanged": file_unchanged,
    "file_later_version": file_later_version,
    "file_beside": file_beside,
    "file_objects": file_objects,
}
RULES |= _FILE_RULES


def no_file_to_judge(context, check: dict) -> bool:
    """Whether a check about the file could not look at anything, so that its hint would be wrong advice.

    That is every such check but file_saved while the file has no name, and file_objects
    while its file is missing or is the open one.
    """
    rule = check["rule"]
    if rule not in _FILE_RULES or rule == "file_saved":
        return False
    path = context.blend_data.filepath
    if not path:
        return True
    if rule != "file_objects":
        return False
    found = _beside(path, check["file"])
    return not found or _same_file(found, path)


def _file_name(path: str) -> str:
    return os.path.basename(path)


def _same_file(one: str, other: str) -> bool:
    return os.path.normcase(os.path.abspath(one)) == os.path.normcase(os.path.abspath(other))


def _without_ending(name: str) -> str:
    return name[: -len(".blend")] if name.casefold().endswith(".blend") else name


def _is_backup(name: str) -> bool:
    """Blender names the file before the last save "name.blend1"."""
    start, dot, ending = name.rpartition(".")
    return bool(dot) and ending.startswith("blend") and ending[len("blend") :].isdigit()


def _beside(path: str, file: str) -> str:
    """The path of the file with this name in the folder of `path`, or "". Capital letters don't matter."""
    folder = os.path.dirname(path)
    try:
        names = os.listdir(folder)
    except OSError:
        return ""
    for name in sorted(names):
        if name.casefold() == file.casefold() and os.path.isfile(os.path.join(folder, name)):
            return os.path.join(folder, name)
    return ""


def _no_file_beside(path: str, file: str) -> str:
    folder = os.path.dirname(path)
    return f'No file named "{file}" in the folder "{os.path.basename(folder) or folder}", where the open file is'


def _objects_in(context, path: str) -> set[str] | None:
    """The names of the objects in a Blender file, or None when it can't be read.

    Blender lists the names without loading anything: nothing is asked for, so no object and
    no library comes into the open file, and it does not count as a change.
    """
    try:
        with context.blend_data.libraries.load(path) as (source, _target):
            return set(source.objects)
    except (OSError, ValueError, RuntimeError):
        return None
# Rules for lesson 1-01, about looking: which object is selected, whether anything was moved, and how
# the 3D viewport looks at the scene. A view is not part of the scene. It belongs to the 3D viewport
# whose Blearn tab the check was started from, so without a viewport the two view rules fail and say so.
# They are worked out by `side_seen`, `view_problem` and `view_fill`, which take plain values.


class View(NamedTuple):
    """How a 3D viewport looks at the scene."""

    kind: str  # "PERSP", "ORTHO" or "CAMERA"
    rotation: object  # a Quaternion: it turns the direction to the eye from Z to where it is
    location: Vector  # the point the view turns round
    distance: float  # from the eye to that point
    lens: float  # the focal length of the viewport, 50 mm in a new file
    quad: bool  # whether the viewport is split into four views


NO_VIEW = "This check needs the 3D viewport. Press Check my work in the Blearn tab of the 3D viewport"
# The directions to the eye, in the words of View > Viewpoint.
_SIDES = {
    "front": (Vector((0, -1, 0)), "the front"),
    "back": (Vector((0, 1, 0)), "the back"),
    "right": (Vector((1, 0, 0)), "the right"),
    "left": (Vector((-1, 0, 0)), "the left"),
    "top": (Vector((0, 0, 1)), "the top"),
    "bottom": (Vector((0, 0, -1)), "below"),
}
# Both sides of a viewport lens of 50 mm show 72 mm of its sensor, whether in perspective or not.
_VIEW_SENSOR = 72.0


def view_of(context) -> View | None:
    """The view of the 3D viewport that the context is in, or None when it is in none."""
    space = getattr(context, "space_data", None)
    if space is None or space.type != "VIEW_3D" or space.region_3d is None:
        return None
    view = space.region_3d
    return View(
        kind=view.view_perspective,
        rotation=view.view_rotation.copy(),
        location=view.view_location.copy(),
        distance=view.view_distance,
        lens=space.lens,
        quad=len(space.region_quadviews) > 0,
    )


def view_problem(view: View | None) -> str:
    """Why this view has no side and no distance to judge, or ""."""
    if view is None:
        return NO_VIEW
    if view.quad:
        return "The viewport is split into four views"
    if view.kind == "CAMERA":
        return "The viewport looks through the camera"
    return ""


def side_seen(rotation, tolerance: float = 10.0) -> str | None:
    """The side a view looks from, such as "front", or None when it looks from an angle.

    `tolerance` is how many degrees the eye may be away from straight in front of that side.
    """
    eye = rotation.normalized() @ Vector((0, 0, 1))
    for side, (direction, _words) in _SIDES.items():
        if eye.angle(direction) <= math.radians(tolerance):
            return side
    return None


def view_fill(radius: float, distance: float, lens: float) -> float:
    """The share of the view's longer side that a ball of this radius takes up, in the middle of the view."""
    if distance <= 0:
        return math.inf
    return 2 * radius * lens / (distance * _VIEW_SENSOR)


def _selected(context) -> list:
    layer = context.view_layer
    return [obj for obj in layer.objects if obj.select_get(view_layer=layer) and obj.visible_get(view_layer=layer)]


def _world_corners(obj) -> list[Vector]:
    """The corners of the box around the object, in the world."""
    return [obj.matrix_world @ Vector(corner) for corner in obj.bound_box]


def _span(points: list[Vector]) -> tuple[Vector, Vector]:
    return Vector(map(min, zip(*points))), Vector(map(max, zip(*points)))


def only_selected(context, name: str) -> Result:
    """The object with this name must be selected, and nothing else.

    A message never names the object, because finding it can be the exercise. Whether it is
    also the active object makes no difference: a box select leaves none active.
    """
    wanted = context.scene.objects.get(name)
    if wanted is None:
        return False, "The object to select is not in this scene"
    selected = _selected(context)
    if not selected:
        return False, "Nothing is selected"
    if len(selected) > 1:
        return False, f"{len(selected)} objects are selected, needs only one"
    if selected[0] != wanted and _bare_name(selected[0].name) == _bare_name(name):
        return False, f'"{selected[0].name}" is a copy of the right object, probably because the starter file was loaded twice. Press Delete with the mouse over the 3D viewport, then click the same place again'
    if selected[0] != wanted:
        return False, f'"{selected[0].name}" is selected, and that is not the right object'
    return OK


def objects_in_place(context, places: dict, tolerance: float = 0.01) -> Result:
    """Every named object must still fill the box it filled at the start.

    `places` maps a name to the lowest and the highest corner of the box around the object, in the
    world: {"Box": [[0, 0, 0], [1, 1, 1]]}. Moving, turning and resizing all change that box, in
    Object Mode and in Edit Mode. While an object is missing, this says only that.
    """
    missing = [name for name in places if context.scene.objects.get(name) is None]
    if missing:
        return False, f"{_listed(missing)} {'is' if len(missing) == 1 else 'are'} not in this scene any more"
    changed = []
    for name, (low, high) in places.items():
        found = _span(_world_corners(context.scene.objects[name]))
        if not all(_close(list(a), list(b), tolerance) for a, b in zip(found, (low, high))):
            changed.append(name)
    if changed:
        return Fault(
            f"{_listed(changed)} {'was' if len(changed) == 1 else 'were'} moved, turned or resized",
            objects_at(*(context.scene.objects[name] for name in changed)),
        )
    return OK


def _listed(names: list[str]) -> str:
    """Names in quotes, as "A", "B" and "C"."""
    quoted = [f'"{name}"' for name in names]
    return quoted[0] if len(quoted) == 1 else f"{', '.join(quoted[:-1])} and {quoted[-1]}"


def view_from(context, side: str, tolerance: float = 10.0) -> Result:
    """The 3D viewport must look at the scene straight from this side: front, back, left, right, top or bottom.

    It may be `tolerance` degrees away from it. Whether the view is in perspective, how far it
    is and what it looks at make no difference.
    """
    words = _SIDES[side][1]
    view = view_of(context)
    problem = view_problem(view)
    if problem:
        return False, problem
    found = side_seen(view.rotation, tolerance)
    if found == side:
        return OK
    seen = f"from {_SIDES[found][1]}" if found else "from an angle"
    return False, f"The view looks {seen}, needs straight from {words}"


def selection_fills_view(context, at_least: float = 0.25) -> Result:
    """What is selected must be in the middle of the 3D viewport and large in it, as after Frame Selected.

    The point the view turns around must lie inside the ball around the selection. That ball must
    take up `at_least` of the view's longer side. Frame Selected leaves it at about 0.75, so
    the default allows a view that is three times as far away.
    """
    view = view_of(context)
    problem = view_problem(view)
    if problem:
        return False, problem
    selected = _selected(context)
    if not selected:
        return False, "Nothing is selected"
    low, high = _span([corner for obj in selected for corner in _world_corners(obj)])
    radius = (high - low).length / 2
    if (view.location - (low + high) / 2).length > radius + 1e-4:
        return False, "What is selected is not in the middle of the view"
    if view_fill(radius, view.distance, view.lens) < at_least:
        return False, "What is selected is small in the view. The view is too far away"
    return OK


RULES |= {
    "only_selected": only_selected,
    "objects_in_place": objects_in_place,
    "view_from": view_from,
    "selection_fills_view": selection_fills_view,
}
# The rules of lesson 2-08, the Array modifier.

_ARRAY_GROUP = "Array"


def array_modifier(context, name: str, count: int) -> Result:
    """The object must have one Array modifier that is switched on and makes `count` copies in a line.

    Blender 5.2 has two: Array, which is a node group that Blender brings along, and
    Array (Legacy). Both pass. The other array rules measure what the modifier makes, so the
    settings that turn or resize each copy, or scatter them, must be as Blender sets them.
    Each message names something the panel shows. Where the copies stand and whether they are
    joined is left to array_in_a_row and array_one_piece.
    """
    with _open_mesh(context, name) as (obj, _bm, failure):
        if failure:
            return failure
        arrays = _arrays(obj)
        if not arrays:
            return False, f'"{name}" has no Array modifier'
        if len(arrays) > 1:
            return False, (
                f'"{name}" has {len(arrays)} Array modifiers, needs 1. '
                "Click the X in the top row of a panel you don't need"
            )
        array = arrays[0]
        if not array.show_viewport:
            return False, (
                "The Array modifier is switched off in the viewport. "
                "Click the icon called Realtime in the top row of its panel"
            )
        # A check in Edit Mode would otherwise see another mesh than one in Object Mode.
        if not array.show_in_editmode:
            return False, (
                "The Array modifier is switched off in Edit Mode. "
                "Click the icon called Edit Mode in the top row of its panel"
            )
        problem = _legacy_array_problem(array) if array.type == "ARRAY" else _node_array_problem(array)
        if problem:
            return False, problem
        found = _array_count(array)
        if found != count:
            return False, f"Count is {found} in the Array modifier, needs {count}"
        return OK


_RESHAPING = {"BEVEL", "BOOLEAN", "DECIMATE", "DISPLACE", "MIRROR", "REMESH", "SCREW", "SIMPLE_DEFORM", "SKIN", "SOLIDIFY", "SUBSURF", "WIREFRAME"}


def array_in_a_row(context, name: str, axis: str = "Z", tolerance: float = 0.002) -> Result:
    """Each copy must begin exactly where the one before it ends, along `axis` and along no other axis.

    `axis` is X, Y or Z of the object itself, so a model that was moved, turned or resized
    as a whole still passes. Measured on what the modifier makes: from the first copy to
    the last, the model must be as long as all copies together, and no wider than one. That
    holds for every way of setting the distance. `tolerance` is a share of the length of
    one copy. The distances in the messages are in the world's metres.
    """
    with _open_mesh(context, name) as (obj, bm, failure):
        if failure:
            return failure
        arrays = _arrays(obj)
        if len(arrays) != 1:
            return False, (
                f'"{name}" has no Array modifier, so there are no copies to measure'
                if not arrays
                else f'"{name}" has {len(arrays)} Array modifiers, so the copies can\'t be measured'
            )
        count = _array_count(arrays[0])
        if count is None or count < 2:
            return False, "The Array modifier makes no copies yet, so there is nothing to measure"
        # Rounded or thickened, one drum is another size than the four in the row are made of.
        other = next((modifier for modifier in obj.modifiers if modifier.type in _RESHAPING and modifier.show_viewport), None)
        _low, one = _box([vert.co for vert in bm.verts if vert.link_faces])
    with _shown_mesh(context, name) as (obj, shown, failure):
        if failure:
            return failure
        _low, whole = _box([vert.co for vert in shown.verts if vert.link_faces])
        along = _axis_numbers(axis)[0]
        steps = [(whole[number] - one[number]) / (count - 1) for number in range(3)]
        slack = [max(tolerance * one[number], 1e-6) for number in range(3)]
        moving = [number for number in range(3) if abs(steps[number]) > slack[number]]
        gap = steps[along] - one[along]
        if other and (moving != [along] or abs(gap) > slack[along]):
            return False, (
                f'The modifier "{other.name}" changes the shape of "{name}" too, so the copies can\'t be measured. '
                "Click the icon called Realtime in the top row of its panel to switch it off"
            )
        if not moving:
            return False, f'All copies of "{name}" lie in the same place'
        if moving != [along]:
            found = " and ".join("XYZ"[number] for number in moving)
            return False, f'The copies of "{name}" follow each other along {found}, needs {"XYZ"[along]} only'
        metres = abs(gap) * obj.matrix_world.to_3x3().col[along].length
        if gap > slack[along]:
            return False, f'There are gaps of {_length(metres)} between the copies of "{name}"'
        if gap < -slack[along]:
            return False, f'Each copy of "{name}" overlaps the one before it by {_length(metres)}'
        return OK


def array_one_piece(context, name: str) -> Result:
    """What the modifiers make of the object must be one piece: every face is joined to the others.

    Copies that only touch are separate pieces, because each has its own points. Merge in
    the Array modifier joins the points that lie in one place. Points are not joined here,
    so this sees whether Blender joined them.
    """
    with _shown_mesh(context, name) as (_obj, shown, failure):
        if failure:
            return failure
        pieces = _count_groups({vert for vert in shown.verts if vert.link_faces})
        if pieces == 1:
            return OK
        return False, f'"{name}" is {pieces} separate pieces, needs 1'


def array_no_inner_faces(context, name: str, distance: float = 0.0001) -> Result:
    """No face may be hidden inside the model, where one copy meets the next.

    A piece that is closed where the next copy joins on leaves its end faces inside the
    row. Once the points in one place count as one, such a face has more than two faces at
    every one of its edges, whether Merge is on or not. Copies that only touch along one
    edge hide nothing. Faces without area are ignored.
    """
    with _shown_mesh(context, name, weld=distance) as (obj, shown, failure):
        if failure:
            return failure

        def crowded(edge):
            return sum(face.calc_area() > 1e-8 for face in edge.link_faces) > 2

        inner = [face for face in shown.faces if face.calc_area() > 1e-8 and all(crowded(edge) for edge in face.edges)]
        if not inner:
            return OK
        return Fault(
            f'Faces of "{name}" are hidden inside it, where one copy meets the next',
            mesh_at(obj, shown, inner, shown=True),
        )


RULES.update(
    {
        "array_modifier": array_modifier,
        "array_in_a_row": array_in_a_row,
        "array_one_piece": array_one_piece,
        "array_no_inner_faces": array_no_inner_faces,
    }
)


def _length(metres: float) -> str:
    """A length as the user would say it: 0.25 m, and millimetres below a centimetre."""
    if metres >= 0.01:
        return f"{metres:.2f} m"
    return f"{metres * 1000:.0f} mm" if metres >= 0.001 else "less than 1 mm"


def _arrays(obj) -> list:
    """The Array modifiers of an object: the node group that Blender brings along, and Array (Legacy)."""
    return [modifier for modifier in obj.modifiers if modifier.type == "ARRAY" or _is_node_array(modifier)]


def _is_node_array(modifier) -> bool:
    """Whether a Geometry Nodes modifier runs Blender's own Array. A second one in a file is called Array.001."""
    if modifier.type != "NODES" or modifier.node_group is None:
        return False
    return modifier.node_group.name.split(".")[0] == _ARRAY_GROUP and _array_value(modifier, "Count") is not None


def _array_value(modifier, label: str):
    """The value of the field called `label` in the panel of a node Array, or None when there is none."""
    for item in modifier.node_group.interface.items_tree:
        if item.item_type == "SOCKET" and item.in_out == "INPUT" and item.name == label:
            try:
                value = getattr(modifier.properties.inputs, item.identifier).value
            except AttributeError:
                # Before Blender 5.2 a modifier kept these values as custom properties.
                try:
                    value = modifier[item.identifier]
                except (KeyError, TypeError):
                    return None
            return value if isinstance(value, (bool, int, float, str)) else tuple(value)
    return None


def _array_count(array) -> int | None:
    return array.count if array.type == "ARRAY" else _array_value(array, "Count")


def _node_array_problem(array) -> str:
    """What is set in the panel of a node Array so that the copies are not plain copies in a line, or ""."""
    shape = _array_value(array, "Shape")
    if shape != "Line":
        return (
            f"The first field of the Array panel says {shape}, needs Line. "
            "Click that field and choose Line, so the copies stand in a straight line"
        )
    if _array_value(array, "Realize Instances") is False:
        return (
            "Realize Instances is off in the Array modifier, so the copies are not mesh. "
            "Tick Realize Instances in its panel"
        )
    turned = any(abs(value) > 1e-4 for value in _array_value(array, "Rotation") or ())
    resized = any(abs(value - 1) > 1e-4 for value in _array_value(array, "Scale") or ())
    if turned or resized:
        what = "Rotation" if turned else "Scale"
        return (
            f"{what} is changed in the Array modifier, so every copy is {'turned' if turned else 'resized'}. "
            "In its panel, set the three numbers of Rotation to 0 and those of Scale to 1"
        )
    if _array_value(array, "Randomize"):
        return "Randomize is ticked in the Array modifier, so the copies are scattered. Untick Randomize in its panel"
    distance = _array_value(array, "Merge Distance")
    if _array_value(array, "Merge") and distance is not None and distance > 0.0101:
        return (
            f"The Distance under Merge in the Array panel is {distance:.3g} m. "
            "Set it to 0.001 m, so only the points that touch are joined"
        )
    return ""


def _legacy_array_problem(array) -> str:
    """The same for Array (Legacy)."""
    if array.fit_type != "FIXED_COUNT":
        return "Fit Type is not Fixed Count in the Array modifier. Choose Fixed Count, so that Count says how many copies there are"
    if array.use_object_offset:
        return "Object Offset is ticked in the Array modifier, so another object moves the copies. Untick it"
    if array.use_merge_vertices and array.merge_threshold > 0.0101:
        return (
            f"The Distance under Merge in the Array panel is {array.merge_threshold:.3g} m. "
            "Set it to 0.001 m, so only the points that touch are joined"
        )
    return ""


@contextmanager
def _shown_mesh(context, name: str, weld: float | None = None):
    """Yield (obj, bm, None) for the mesh as the object's modifiers make it, else (None, None, failure).

    Unlike _open_result, points in one place stay separate unless `weld` gives a distance:
    whether a modifier joined them is what array_one_piece asks.
    """
    problem = not_a_mesh(context, name)
    if problem:
        yield None, None, (False, problem)
        return
    obj = context.scene.objects[name]
    shown = obj.evaluated_get(context.evaluated_depsgraph_get())
    problem = _no_modifiers_now(context, shown)
    if problem:
        yield None, None, (False, problem)
        return
    bm = bmesh.new()
    try:
        bm.from_mesh(shown.to_mesh())
        shown.to_mesh_clear()
        if weld is not None:
            bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=weld)
        if len(bm.faces) == 0:
            yield None, None, (False, f'"{name}" has no faces')
        else:
            yield obj, bm, None
    finally:
        bm.free()
# Several materials on one object. These rules know a part by where it is and a material by what
# it looks like, never by the order of the slots or by a name.


def material_slots(context, name: str, count: int, or_more: bool = False) -> Result:
    """The object must have `count` material slots with another material in each, or at least that many with `or_more`.

    One material in two slots counts once.
    """
    with _open_mesh(context, name) as (obj, _bm, failure):
        if failure:
            return failure
        materials = [slot.material for slot in obj.material_slots]
        if not materials:
            return False, f'"{name}" has no material slot yet'
        if None in materials:
            return False, f"Slot {materials.index(None) + 1} from the top is empty"
        if len(materials) < count or (len(materials) > count and not or_more):
            return False, f'"{name}" has {len(materials)} material slot{"" if len(materials) == 1 else "s"}, needs {"at least " if or_more else ""}{count}'
        if len(set(materials)) < count:
            twice = next(material for material in materials if materials.count(material) > 1)
            return False, f'"{twice.name}" is in {materials.count(twice)} slots, so "{name}" has only {len(set(materials))} different material{"" if len(set(materials)) == 1 else "s"}, needs {"at least " if or_more else ""}{count}'
        return OK


def material_slots_used(context, name: str) -> Result:
    """Some face must use each slot that has a material. An empty slot is for `material_slots`."""
    with _open_mesh(context, name) as (obj, bm, failure):
        if failure:
            return failure
        slots = obj.material_slots
        if not slots:
            return False, f'"{name}" has no material slot yet'
        used = {min(face.material_index, len(slots) - 1) for face in bm.faces}
        for number, slot in enumerate(slots):
            if slot.material and number not in used:
                return False, f'No face uses "{slot.material.name}", in slot {number + 1} from the top'
        return OK


def material_look(context, name: str, part: str, at: list, look: str, places: list | None = None) -> Result:
    """Every face of one part of the object must have a material that looks like `look`: "iron" or "wood".

    A part is a piece of the mesh that no edge joins to the rest, as L selects it. It is the
    one whose middle lies at `at`, in the box around the whole mesh, from 0 to 1 along each
    axis. So moving, turning and resizing the object change nothing, and neither do cuts.
    `part` is what the message calls it. With `places`, the corners of the model as `corners_in_place`
    takes them, turning the mesh changes nothing either, as Apply > Rotation does.

    Iron is a metal with some gray in its colour, so the rusty iron of 3-01 is iron too. Wood
    is no metal, and at least half of its colours are brown.
    """
    metal = look == "iron"
    with _open_mesh(context, name) as (obj, bm, failure):
        if failure:
            return failure
        faces = _faces_of_part(bm, at, places)
        if not faces:
            return False, f"The {part} is not where it was in the starter file"
        slots = [slot.material for slot in obj.material_slots]
        uses_it = {}
        for face in faces:
            uses_it.setdefault(slots[min(face.material_index, len(slots) - 1)] if slots else None, []).append(face)
        materials = set(uses_it)
        some = len(materials) > 1
        who = f"Some faces of the {part}" if some else f"The {part}"
        if None in materials:
            return Fault(f"{who} {'have' if some else 'has'} no material", mesh_at(obj, bm, uses_it[None]))
        for material in sorted(materials, key=lambda found: found.name):
            place = mesh_at(obj, bm, uses_it[material])
            uses = f'{who} {"use" if some else "uses"} "{material.name}"'
            _tree, shaders, problem = _shaders_of(material)
            problem = problem or _why_not_plain(shaders)
            if problem:
                return Fault(f"{uses}. {problem}", place)
            for shader in shaders:
                value = _FIXED_SETTINGS.get((shader.bl_idname, "Metallic"))
                socket = shader.inputs.get("Metallic")
                if value is None and socket is not None and _live_links(socket):
                    return Fault(f"{uses}. A wire is connected to Metallic, so the number you set there is not used", place)
                if value is None:
                    value = socket.default_value if socket is not None else 0.0
                # The slack is what the rounding in the message hides.
                if metal and value < 0.8995:
                    return Fault(f"{uses}, which is not a metal: Metallic is {_number(value)}, needs 0.9 or more", place)
                if not metal and value > 0.1005:
                    return Fault(f"{uses}, which is a metal: Metallic is {_number(value)}, needs 0.1 or less", place)
                colors = _colors_behind(_colour_input(shader))
                if colors is None:
                    continue
                if metal and not any(map(_is_gray, colors)):
                    return Fault(f"{uses}, which is not gray", place)
                if not metal and sum(map(_is_brown, colors)) < max(1, len(colors) / 2):
                    return Fault(f"{uses}, which is not brown", place)
        return OK


RULES |= {
    "material_slots": material_slots,
    "material_slots_used": material_slots_used,
    "material_look": material_look,
}


def _faces_of_part(bm, at: list, places: list | None = None, reach: float = 0.04) -> set:
    """The faces of the pieces of the mesh whose middle lies at `at`. See `material_look`."""
    corners = [vert.co for vert in bm.verts if vert.link_faces]
    fit = next(_fits(corners, places), None) if places else None
    at_rest = Matrix()
    if fit:
        # Lay the mesh back as it was handed out, so the boxes around its parts are the same again.
        start = fit((0, 0, 0))
        at_rest = Matrix([fit(axis) - start for axis in Matrix.Identity(3)]).transposed().to_4x4()
        at_rest.translation = start
        at_rest.invert()
        corners = [at_rest @ corner for corner in corners]
    low, size = _box(corners)
    faces = set()
    for verts in _groups({vert for vert in bm.verts if vert.link_faces}):
        start, length = _box([at_rest @ vert.co for vert in verts])
        middle = start + length / 2
        if all(abs((middle[axis] - low[axis]) - at[axis] * size[axis]) <= reach * size[axis] + 1e-6 for axis in range(3)):
            faces.update(face for vert in verts for face in vert.link_faces)
    return faces


def _colors_behind(socket) -> list[tuple] | None:
    """The colours that can reach a colour socket, as the screen shows them. None when an image has a say in them.

    Those are the colour set on the socket, or what the nodes behind it hold: the strip of a
    Color Ramp, a colour field without a wire and an RGB node. A bare Noise Texture has none.
    """
    if not _live_links(socket):
        return [_seen_color(socket.default_value)]
    colors = []
    for node in _nodes_behind(socket):
        if node.bl_idname in ("ShaderNodeTexImage", "ShaderNodeTexEnvironment"):
            return None
        if node.bl_idname == _RAMP:
            # Textures give values around the middle, and few of them reach far to the ends.
            colors += [_seen_color(node.color_ramp.evaluate(0.2 + 0.06 * step)) for step in range(11)]
        elif node.bl_idname == "ShaderNodeRGB":
            colors.append(_seen_color(node.outputs[0].default_value))
        colors += [
            _seen_color(field.default_value)
            for field in node.inputs
            if field.enabled and field.type == "RGBA" and not field.is_linked and not _factor_leaves_out(node, field)
        ]
    return colors


def _is_gray(color: tuple) -> bool:
    return max(color) - min(color) <= 0.15


def _is_brown(color: tuple) -> bool:
    """Red, less green and even less blue: from a reddish brown to the colour of light wood. A bright orange is none."""
    red, green, blue = color
    return 0.06 <= red - blue <= 0.68 and 0.12 <= (green - blue) / (red - blue) <= 0.85 and red > green


# Collections, for lesson 1-04 and the project of level 1. These look at the collections of the scene, which are the
# ones the Outliner lists, and never at the shape of an object.


def collection_exists(context, collection: str) -> Result:
    """A collection with exactly this name must be in the scene."""
    problem = no_collection(context, collection)
    return (False, problem) if problem else OK


def collection_holds(context, collection: str, names: list[str]) -> Result:
    """The collection must hold exactly these objects, and each of them must be in no other collection.

    Only objects that are directly in it count, as the lines right under it in the Outliner.
    An object in a collection inside it is not in it. Up to two problems are named.
    """
    for problem in (no_collection(context, collection), *(not_a_mesh(context, name) for name in names)):
        if problem:
            return False, problem
    places = _scene_collections(context)
    found = places[collection][0]
    problems, wrong = [], []
    for name in names:
        homes = [place.name for place, _parents in places.values() if name in place.objects]
        others = [home for home in homes if home != collection]
        if collection not in homes:
            problems.append(f'"{name}" is not in "{collection}". It is in {_listed(others)}')
        elif others:
            problems.append(
                f'"{name}" is in "{collection}" and also in {_listed(others)}. '
                "An object belongs in one collection only"
            )
        if others:
            wrong.append(name)
    strangers = [name for name in sorted(obj.name for obj in found.objects) if name not in names]
    problems += [f'"{name}" is in "{collection}" and does not belong there' for name in strangers]
    if not problems:
        return OK
    more = len(problems) - 2
    return Fault(
        ". ".join(problems[:2]) + (f", and {more} more" if more > 0 else ""),
        objects_at(*(context.scene.objects[name] for name in [*wrong, *strangers])),
    )


def collections_apart(context, collections: list[str]) -> Result:
    """None of these collections may be inside another of them. Where else they are does not matter."""
    for name in collections:
        problem = no_collection(context, name)
        if problem:
            return False, problem
    places = _scene_collections(context)
    inside = []
    for name in collections:
        # The nearest one says it all: that one is named again when it is inside a third.
        around = next((parent for parent in reversed(places[name][1]) if parent in collections), None)
        if around:
            inside.append(f'"{name}" is inside "{around}"')
    return (False, ". ".join(inside)) if inside else OK


def all_shown(context, names: list[str] = (), collections: list[str] = ()) -> Result:
    """These objects, and these collections with the objects in them, must show in the 3D viewport.

    It names the first thing that hides one: a tick box without its tick, a closed eye, on the
    collection, on one it is inside or on an object, or a collection that is off in all viewports.
    """
    for problem in (*(not_a_mesh(context, name) for name in names), *(no_collection(context, name) for name in collections)):
        if problem:
            return False, problem
    for name in names:
        if not context.scene.objects[name].visible_get(view_layer=context.view_layer):
            return False, _why_hidden(context, name)
    for name in collections:
        problem = _hidden_collection(context, name)
        for obj in _scene_collections(context)[name][0].objects:
            problem = problem or _hidden_object(context, obj)
        if problem:
            return False, problem
    return OK


def _why_hidden(context, name: str) -> str:
    """Say what hides an object that doesn't show in the 3D viewport: its own line of the Outliner, or a collection."""
    homes = [home for home, (place, _parents) in _scene_collections(context).items() if name in place.objects]
    why = _hidden_object(context, context.scene.objects[name]) or next(filter(None, (_hidden_collection(context, home) for home in homes)), "")
    # An eye or a tick of a collection is named with the first object that it hides.
    return why if why.startswith(f'"{name}"') else f'"{name}" is hidden' + (f". {why}" if why else "")


def _hidden_object(context, obj) -> str:
    """Say what is switched off on the object's own line of the Outliner, or ""."""
    if obj.hide_get(view_layer=context.view_layer):
        return f'"{obj.name}" is hidden: the eye on its line is closed'
    if obj.hide_viewport:
        return f'"{obj.name}" is hidden: the screen on its line, Disable in Viewports, is off'
    return ""


def _hidden_collection(context, name: str) -> str:
    """Say what hides this collection of the scene: its own line of the Outliner or one it is inside. "" when nothing does."""
    for line in reversed(_layer_lines(context.view_layer.layer_collection, name)):
        own = line.collection.name
        # A tick is the collection's own: one inside a collection without a tick can still have its tick.
        problem = _hidden_line(line, with_tick=own == name)
        if problem:
            return problem if own == name else f'"{name}" is inside "{own}", and {problem}'
    return ""


def no_parents(context, names: list[str]) -> Result:
    """None of these objects may be the child of another object, as a drop on an object in the Outliner makes it."""
    for name in names:
        problem = not_a_mesh(context, name)
        if problem:
            return False, problem
    children = [obj for name in names if (obj := context.scene.objects[name]).parent is not None]
    if not children:
        return OK
    return Fault(
        ". ".join(
            f'"{obj.name}" is a child of "{obj.parent.name}": its line in the Outliner is under that object'
            for obj in children
        ),
        objects_at(*children),
    )


RULES |= {
    "collection_exists": collection_exists,
    "collection_holds": collection_holds,
    "collections_apart": collections_apart,
    "all_shown": all_shown,
    "no_parents": no_parents,
}


def no_collection(context, name: str) -> str:
    """Say why the scene has no collection with this name, or "" when it has one."""
    places = _scene_collections(context)
    if name in places:
        return ""
    missing = f'No collection named "{name}" in this scene'

    def plain(text: str) -> str:
        return "".join(text.split()).lower()

    for other in places:
        if plain(other) == plain(name):
            return (
                f'{missing}. There is one named "{other}". The name must be the same letter for letter, '
                "with the same capital letters and spaces"
            )
    # Ctrl + G makes a collection that no scene has. Its name is taken all the same.
    if context.blend_data.collections.get(name) is not None:
        return f'A collection named "{name}" is in this file, but not in this scene, so the Outliner does not list it'
    for other in places:
        # Blender puts a number behind a name that is taken.
        if other.rsplit(".", 1)[0] == name and other.rsplit(".", 1)[-1].isdigit():
            return f'{missing}. There is one named "{other}"'
    if context.scene.objects.get(name) is not None:
        return f"{missing}. An object has that name, but no collection has"
    return missing


def _scene_collections(context) -> dict:
    """Every collection of the scene by name, as (collection, the names of those it is inside, from the top).

    The Scene Collection itself is among them, with nothing above it. A collection that
    hangs in two places is taken where it is found first.
    """
    found = {}

    def walk(collection, parents: list):
        if collection.name in found:
            return
        found[collection.name] = (collection, parents)
        for child in collection.children:
            walk(child, [*parents, collection.name])

    walk(context.scene.collection, [])
    return found


def _layer_lines(line, name: str) -> list:
    """The lines of the Outliner from the Scene Collection down to this collection, or [] when it is not below."""
    if line.collection.name == name:
        return [line]
    for child in line.children:
        below = _layer_lines(child, name)
        if below:
            return [line, *below]
    return []


def _hidden_line(line, with_tick: bool) -> str:
    """Say what keeps the objects of this line of the Outliner out of the 3D viewport, or ""."""
    name = line.collection.name
    if with_tick and line.exclude:
        return f'"{name}" has no tick in its box, so Blender leaves out everything in it'
    if line.hide_viewport:
        return f'"{name}" is hidden: the eye on its line is closed'
    if line.collection.hide_viewport:
        return f'"{name}" is switched off in all viewports'
    return ""


# A pile of several named objects, for the project of level 1. `each` runs a rule above on every
# object of a list, so a pile of six needs one line in the panel and not six.


def objects_named(context, wanted: list[str]) -> Result:
    """Every one of these names must be on a mesh object of the scene.

    It says what object_exists says about the first one that is missing, and lists the rest.
    """
    problems = {name: result for name in wanted if not (result := object_exists(context, name, mesh=True))[0]}
    if not problems:
        return OK
    first, *others = problems
    return Fault(problems[first][1] + (f". Also missing: {_listed(others)}" if others else ""), problems[first].place)


def each(context, names: list[str], check: str, **arguments) -> Result:
    """The rule named `check` must pass for every one of these objects. Up to two problems are named."""
    problems, places = [], []
    for name in names:
        result = ok, detail = RULES[check](context, name=name, **arguments)
        if not ok:
            problems.append(detail if f'"{name}"' in detail else f'"{name}": {detail}')
            places.append(place_of(context, {"rule": check, "name": name, **arguments}, result))
    if not problems:
        return OK
    more = len(problems) - 2
    return Fault(". ".join(problems[:2]) + (f". And {more} more" if more > 0 else ""), together(places))


def own_meshes(context, names: list[str]) -> Result:
    """None of these objects may share its mesh with another object of the scene, as a copy made with Alt + D does."""
    for name in names:
        problem = not_a_mesh(context, name)
        if problem:
            return False, problem
    objects = context.scene.objects
    for name in reversed(names):
        # The later one of two in the list is called the copy. Nothing in the file tells which it is.
        shared = [obj.name for obj in objects if obj.name != name and obj.data == objects[name].data]
        if shared:
            first = next((other for other in names if other in shared), shared[0])
            return Fault(
                f'"{name}" is a linked copy of "{first}". The two share one mesh, '
                "so a change to one changes the other too",
                objects_at(objects[name]),
            )
    return OK


def stands_on_grid(context, name: str, tolerance: float = 0.01) -> Result:
    """The object must stand flat on the grid: its underside is at the height 0 of the world."""
    with _open_mesh(context, name) as (obj, bm, failure):
        if failure:
            return failure
        box = _standing_box(obj, bm)
    if box.tilted:
        return False, f'"{name}" is tilted, so it does not stand flat'
    if abs(box.low) <= tolerance + 1e-5:
        return OK
    level = "above" if box.low > 0 else "below"
    return False, f'The underside of "{name}" is {abs(box.low):.2f} m {level} the grid'


RULES |= {
    "objects_named": objects_named,
    "each": each,
    "own_meshes": own_meshes,
    "stands_on_grid": stands_on_grid,
}


# --- The level 2 project, a fire brazier ------------------------------------------------------
#
# These measure the model as it is shown, with its modifiers, so half a model with a Mirror
# modifier is judged like a whole one. They look at the shape and never at how it was made.
# With `modifiers=True` no_ngons, no_doubled_vertices, no_intersecting_faces, no_holes,
# faces_outward and no_loose_parts do the same.


@kept_open
def _open_shown(context, name: str):
    """Like _open_mesh, but for the mesh as the object's modifiers make it, with nothing merged.

    _open_result merges points in one place, which hides the ones a Mirror modifier without
    Merge leaves behind. Without modifiers this is the learner's own mesh.
    """
    obj = context.scene.objects.get(name)
    if not_a_mesh(context, name) or not any(modifier.show_viewport for modifier in obj.modifiers):
        with _open_mesh(context, name) as opened:
            yield opened
        return
    if obj.data.is_editmode and any(modifier.type == "DECIMATE" and modifier.show_viewport for modifier in obj.modifiers):
        yield None, None, (False, f'"{name}" is in Edit Mode, and Decimate does nothing there. Press Tab over the viewport')
        return
    shown = obj.evaluated_get(context.evaluated_depsgraph_get())
    problem = _no_modifiers_now(context, shown)
    if problem:
        yield None, None, (False, problem)
        return
    bm = bmesh.new()
    try:
        bm.from_mesh(shown.to_mesh())
        shown.to_mesh_clear()
        problem = no_place(obj)
        if problem or len(bm.faces) == 0:
            yield None, None, (False, problem or f'"{name}" has no faces')
        else:
            yield obj, bm, None
    finally:
        bm.free()


@kept
def _in_world(obj, bm) -> dict:
    """The place in the world of every vertex that a face uses."""
    return {vert: obj.matrix_world @ vert.co for vert in bm.verts if vert.link_faces}


def _hull(points: list) -> list[Vector]:
    """The corners of the line around some points, seen from above. Empty when they have no area."""
    flat = [Vector((point.x, point.y)) for point in points]
    if len(flat) < 3:
        return []
    corners = [flat[number] for number in convex_hull_2d(flat)]
    return corners if len(corners) >= 3 and _outline_area(corners) > 1e-6 else []


def stands_on_ground(context, name: str, tolerance: float = 0.01) -> Result:
    """The object must stand on the grid, at height 0, without falling over.

    The places it rests on must reach around its middle, seen from above. One flat foot does
    that and so do three legs. An edge or a corner does not. The middle is that of its surface.
    """
    with _open_shown(context, name) as (obj, bm, failure):
        if failure:
            return failure
        mesh, at = arrays.of(bm), arrays.world(obj, bm)
        points = at[mesh.used]
        lowest = float(points[:, 2].min())
        # The small extra keeps a rounding error from failing a height exactly at the limit.
        if abs(lowest) > tolerance + 1e-5:
            side = "above" if lowest > 0 else "below"
            return False, f"The lowest point is {abs(lowest):.3f} m {side} the grid"
        areas = numpy.linalg.norm(arrays.normals(at, mesh.corners, mesh.first, mesh.count), axis=1)
        middles = numpy.add.reduceat(at[mesh.corners].astype(float), mesh.first) / mesh.count[:, None]
        middle, total = Vector(areas @ middles), areas.sum()
        base = _hull([Vector(point) for point in points[points[:, 2].astype(float) - lowest <= tolerance].tolist()])
        # A square centimetre is still a point to stand on.
        if base and _outline_area(base) > 1e-4 and total > 0:
            spot = (middle / total).to_2d()
            sides = [(b - a).cross(spot - a) for a, b in zip(base, base[1:] + base[:1])]
            if min(sides) > 0 or max(sides) < 0:
                return OK
        return False, "It would fall over, because it does not rest on a flat foot under its middle"


def height_and_width(
    context, name: str, height: list[float], width: list[float], tolerance: float = 0.005
) -> Result:
    """The object must be `height` high and `width` wide, each as the least and the most in metres.

    The width counts from left to right and from front to back. These are the numbers that
    the sidebar shows as Dimensions, as long as the object is not turned.
    """
    with _open_shown(context, name) as (obj, bm, failure):
        if failure:
            return failure
        points = arrays.world(obj, bm)[arrays.of(bm).used]
        size = Vector(points.max(axis=0)) - Vector(points.min(axis=0))
        for what, found, (least, most) in (
            ("high", size.z, height),
            ("wide", min(size.x, size.y), width),
            ("wide", max(size.x, size.y), width),
        ):
            if not least - tolerance <= found <= most + tolerance:
                return False, f"It is {found:.2f} m {what}, needs {least:g} to {most:g} m"
        return OK


# At how many heights slim_stem looks at an object.
_SLICES = 60


def slim_stem(
    context, name: str, of_bowl: float = 0.6, of_foot: float = 0.8, length: float = 0.1
) -> Result:
    """Somewhere the object must be narrow, with a wider part above it and a wider part below it.

    The narrow part may be `of_bowl` times as wide as the widest part above it at most, and
    `of_foot` times as wide as the widest below it, for `length` metres of its height. The
    width at a height is that of a circle with the area inside the line around the object there,
    so round, square, turned and leaning models, and three legs, are all measured alike.
    """
    with _open_shown(context, name) as (obj, bm, failure):
        if failure:
            return failure
        at = _in_world(obj, bm)
        low = min(point.z for point in at.values())
        step = (max(point.z for point in at.values()) - low) / _SLICES
        no_stem = False, "No part of it is narrow like a stem"
        if step < 1e-6:
            return no_stem
        slices = [[] for _number in range(_SLICES)]
        for edge in bm.edges:
            if not edge.link_faces:
                continue
            a, b = sorted((at[vert] for vert in edge.verts), key=lambda point: point.z)
            # The slices lie at half a step, one and a half steps, and so on above the lowest point.
            first = max(0, math.ceil((a.z - low) / step - 0.5))
            last = min(_SLICES - 1, math.floor((b.z - low) / step - 0.5))
            for number in range(first, last + 1) if b.z - a.z > 1e-9 else ():
                height = low + (number + 0.5) * step
                slices[number].append(a.lerp(b, (height - a.z) / (b.z - a.z)))
        widths = []
        for points in slices:
            outline = _hull(points)
            widths.append(math.sqrt(4 * _outline_area(outline) / math.pi) if outline else 0.0)
        above = [max(widths[number + 1 :], default=0.0) for number in range(_SLICES)]
        below = [max(widths[:number], default=0.0) for number in range(_SLICES)]
        under_bowl = [0 < width <= of_bowl * most + 1e-6 for width, most in zip(widths, above)]
        slim = [fits and width <= of_foot * most + 1e-6 for fits, width, most in zip(under_bowl, widths, below)]
        needed = max(1, round(length / step) - 1)

        def longest(row):
            return max(len(list(run)) if fits else 0 for fits, run in itertools.groupby(row))

        if longest(slim) >= needed:
            return OK
        if longest(under_bowl) >= needed:
            return False, "The stem has no foot: nothing below it is clearly wider"
        if any(slim):
            return False, f"The narrow part is too short to be a stem, needs {length:g} m"
        return no_stem


def hollow_bowl(context, name: str, depth: float = 0.1, at_least: float = 0.15) -> Result:
    """The top must be a hollow that is open upward and `depth` metres deep, so that it can hold a fire.

    Looks straight down at many places. A place is in the hollow when, `depth` above what is
    seen there, the model is all the way around it. The hollow must take up the share
    `at_least` of the model seen from above, and lie in its upper part. Its form is free, and
    points or bars that rise from the rim change nothing.
    """
    with _open_shown(context, name) as (obj, bm, failure):
        if failure:
            return failure
        at = _in_world(obj, bm)
        numbers = {vert: number for number, vert in enumerate(at)}
        tree = BVHTree.FromPolygons(
            list(at.values()), [[numbers[vert] for vert in face.verts] for face in bm.faces]
        )
        low, size = _box(list(at.values()))
        top = low.z + size.z
        down, across = Vector((0, 0, -1)), 25
        # Not along the axes, where a ray can run exactly along the edge between two faces.
        around = [
            Vector((math.cos(0.1 + math.pi * turn / 8), math.sin(0.1 + math.pi * turn / 8), 0)) for turn in range(16)
        ]
        seen = []
        for i, j in itertools.product(range(across), repeat=2):
            x, y = low.x + size.x * (i + 0.5) / across, low.y + size.y * (j + 0.5) / across
            place = tree.ray_cast(Vector((x, y, top + 1)), down)[0]
            if place is not None:
                seen.append(place)

        def share(deep):
            """The part of the places seen that lie this deep in a hollow."""
            inside = 0
            for place in seen:
                if place.z >= low.z + 0.4 * size.z and place.z + deep < top:
                    start = place + Vector((0, 0, deep))
                    # One way out is allowed, for a rare ray that slips between two faces.
                    inside += sum(tree.ray_cast(start, way)[0] is None for way in around) <= 1
            return inside / len(seen) if seen else 0.0

        # A little less, so a hollow of exactly this depth does not end level with its rim.
        if share(depth - 0.005) >= at_least:
            return OK
        if share(0.01) < at_least:
            if share(depth - 0.005) > 0:
                return False, "The hollow in the top is too narrow for a fire"
            return False, "The top is not hollow, so it can't hold a fire"
        return False, f"The hollow in the top is not deep enough or too narrow, needs {depth:g} m of depth"


def face_budget(context, name: str, at_most: int) -> Result:
    """The object may have `at_most` faces, counted as it is shown, with its modifiers."""
    with _open_shown(context, name) as (obj, bm, failure):
        if failure:
            return failure
        found = len(bm.faces)
        if found <= at_most:
            return OK
        with _open_mesh(context, name) as (_obj, own, _failure):
            by_modifiers = own is not None and len(own.faces) < found
        made = " with its modifiers" if by_modifiers else ""
        return False, f"Has {found} faces{made}, needs {at_most} or fewer"


def one_piece(context, name: str) -> Result:
    """All faces must hang together. Points in one place count as one here."""
    with _open_shown(context, name) as (obj, bm, failure):
        if failure:
            return failure
        skin = arrays.surface(obj, bm)
        piece = arrays.pieces(len(skin.points), skin.corners, skin.corners[skin.following])[skin.corners[skin.first]]
        count = len(numpy.unique(piece))
        if count == 1:
            return OK
        if count == 0:
            return False, "It is so small or so flat that no face is left to look at"
        # The largest piece is the model, and the others have to be joined to it.
        model = numpy.bincount(piece, skin.areas).argmax()
        return Fault(
            f"It is made of {count} separate pieces that are not joined",
            mesh_at(obj, bm, arrays.picked(bm.faces, skin.faces[piece != model]), shown=True),
        )


def not_from_lesson(context, name: str, lesson: str, places: list) -> Result:
    """The object may not be the model that another lesson hands out, which has a corner at each of `places`.

    See corners_in_place: a model that was moved, resized or cut further is still that model.
    """
    with _open_mesh(context, name) as (_obj, _bm, failure):
        if failure:
            return failure
    if corners_in_place(context, name, places)[0]:
        return False, f"This is the model from the starter file of lesson {lesson}"
    return OK


RULES |= {
    "stands_on_ground": stands_on_ground,
    "height_and_width": height_and_width,
    "slim_stem": slim_stem,
    "hollow_bowl": hollow_bowl,
    "face_budget": face_budget,
    "one_piece": one_piece,
    "not_from_lesson": not_from_lesson,
}


# --- Subdivision Surface: lesson 2-09 --------------------------------------------------------


def subdivision_modifier(context, name: str, min_levels: int = 2, max_levels: int = 3) -> Result:
    """The object must have one Subdivision Surface modifier that is switched on and rounds the mesh.

    Levels Viewport must lie from `min_levels` to `max_levels`: lower shows its faces, and
    higher only costs time. Render must be at least Levels Viewport and no higher than
    `max_levels`, so a rendered picture is not rougher than the viewport. Each message
    names something the panel shows.
    """
    with _open_mesh(context, name) as (obj, _bm, failure):
        if failure:
            return failure
        found = [modifier for modifier in obj.modifiers if modifier.type == "SUBSURF"]
        if not found:
            return False, f'"{name}" has no Subdivision Surface modifier'
        if len(found) > 1:
            return False, (
                f'"{name}" has {len(found)} Subdivision Surface modifiers, needs 1. '
                "Click the X in the top row of a panel you don't need"
            )
        modifier = found[0]
        if not modifier.show_viewport:
            return False, (
                "The Subdivision Surface modifier is switched off in the viewport. "
                "Click the icon called Realtime in the top row of its panel"
            )
        # A check in Edit Mode would otherwise see another shape than one in Object Mode.
        if not modifier.show_in_editmode:
            return False, (
                "The Subdivision Surface modifier is switched off in Edit Mode. "
                "Click the icon called Edit Mode in the top row of its panel"
            )
        if modifier.subdivision_type != "CATMULL_CLARK":
            return False, (
                "The Subdivision Surface modifier is set to Simple, which cuts the faces but rounds nothing. "
                "Click Catmull-Clark at the top of its panel"
            )
        levels, render = modifier.levels, modifier.render_levels
        wanted = str(min_levels) if min_levels == max_levels else f"{min_levels} to {max_levels}"
        if levels < min_levels:
            return False, (
                f"Levels Viewport is {levels}, needs {wanted}. "
                f"Set it to {min_levels} in the panel of the Subdivision Surface modifier"
            )
        if levels > max_levels:
            return False, (
                f"Levels Viewport is {levels}, needs {wanted}. More only makes Blender slow. "
                f"Set it to {min_levels} in the panel of the Subdivision Surface modifier"
            )
        if render < levels:
            return False, (
                f"Render is {render} and Levels Viewport is {levels}, so a rendered picture would be "
                f"rougher than what you see. Set Render to {levels} in the panel of the Subdivision Surface modifier"
            )
        if render > max_levels:
            return False, (
                f"Render is {render}, needs {levels} like Levels Viewport. More only makes a render slow. "
                f"Set Render to {levels} in the panel of the Subdivision Surface modifier"
            )
        return OK


def shaded_smooth(context, name: str) -> Result:
    """Every face of the mesh must be shaded smooth, as Shade Smooth leaves it."""
    with _open_mesh(context, name) as (_obj, bm, failure):
        if failure:
            return failure
        flat = sum(not face.smooth for face in bm.faces)
        if flat == 0:
            return OK
        if flat == len(bm.faces):
            return False, f'"{name}" is shaded flat, so each small face of its surface shows'
        return False, f'Some faces of "{name}" are shaded flat and the others smooth'


def faces_at_most(context, name: str, count: int) -> Result:
    """The mesh itself, without what its modifiers make, may have `count` faces at most.

    A mesh under a Subdivision Surface modifier stays simple. One with hundreds of faces
    has had the modifier applied, and a second modifier on top of it does not undo that.
    """
    with _open_mesh(context, name) as (_obj, bm, failure):
        if failure:
            return failure
        if len(bm.faces) <= count:
            return OK
        return False, (
            f'The mesh of "{name}" has more than {count} faces. '
            "Under a Subdivision Surface modifier a mesh needs only a few"
        )


# What the two ends of an object are called along each of its own axes, and from where one looks along it.
_ENDS = {"X": ("left end", "right end", "the side"), "Y": ("front", "back", "the front"), "Z": ("underside", "top", "above")}


def tight_ends(context, name: str, axis: str = "Z", at: float = 0.1, at_least: float = 0.9) -> Result:
    """Both ends of the shape along `axis` must end flat, with a tight edge, and not in a dome.

    This measures the shape that is shown, with its modifiers. It cuts it across `axis`
    at the share `at` of its length from each end. A shape with tight ends is nearly as
    wide there as at its widest: the cut must cover the share `at_least` of the outline
    seen along the axis. A rounded end is much narrower so close to its tip. How the
    edge is held does not matter: a line close to it, a bevel or a crease all pass.
    `axis` is one of the object's own, so turning the object in Object Mode changes nothing.
    """
    with _open_result(context, name) as (_obj, bm, failure):
        if failure:
            return failure
        number = _axis_numbers(axis)[0]
        across = [other for other in range(3) if other != number]
        used = [vert for vert in bm.verts if vert.link_faces]
        low = min(vert.co[number] for vert in used)
        length = max(vert.co[number] for vert in used) - low
        full = _flat_outline([vert.co for vert in used], across)
        if length < 1e-6 or full is None:
            return False, f'"{name}" is flat, so it has no ends to look at'
        round_ends = []
        for end, share in zip(_ENDS[axis.upper()], (at, 1 - at)):
            level = low + share * length
            cut = [
                a.co.lerp(b.co, (level - a.co[number]) / (b.co[number] - a.co[number]))
                for a, b in (edge.verts for edge in bm.edges)
                if (a.co[number] - level) * (b.co[number] - level) < 0
            ]
            outline = _flat_outline(cut, across)
            if outline is None or _outline_area(outline) < at_least * _outline_area(full):
                round_ends.append(end)
        if not round_ends:
            return OK
        if len(round_ends) == 2:
            return False, f'The {round_ends[0]} and the {round_ends[1]} of "{name}" are still round, without a tight edge'
        return False, f'The {round_ends[0]} of "{name}" is still round, without a tight edge'


def round_sides(context, name: str, axis: str = "Z", at_most: float = 0.9, quarter_at_most: float = 0.94) -> Result:
    """Seen along `axis`, the shape must be round, without corners.

    The outline of the shape that is shown, seen along the axis, is compared with the
    smallest rectangle around it. A circle or an oval fills 79% of it and a box with tight
    edges nearly all, so the outline may fill the share `at_most` and no more. No quarter
    of the rectangle may be filled more than `quarter_at_most` either: a stone that is
    round at one end and square at the other has two corners.
    """
    with _open_result(context, name) as (_obj, bm, failure):
        if failure:
            return failure
        number = _axis_numbers(axis)[0]
        across = [other for other in range(3) if other != number]
        outline = _flat_outline([vert.co for vert in bm.verts if vert.link_faces], across)
        if outline is None:
            return False, f'"{name}" is flat, so it has no sides to look at'
        turn = Matrix.Rotation(box_fit_2d(outline), 2)
        turned = [turn @ corner for corner in outline]
        low, high = (Vector((pick(corner[n] for corner in turned) for n in range(2))) for pick in (min, max))
        box = (high.x - low.x) * (high.y - low.y)
        around = [corner - (low + high) / 2 for corner in turned]
        if _outline_area(outline) <= at_most * box and all(
            _outline_area(_half_of(_half_of(around, Vector((x, 0))), Vector((0, y)))) <= quarter_at_most * box / 4
            for x in (-1, 1)
            for y in (-1, 1)
        ):
            return OK
        return False, f'Seen from {_ENDS[axis.upper()][2]}, "{name}" has corners, but it should be round all the way around'


def _half_of(outline: list[Vector], way: Vector) -> list[Vector]:
    """The part of an outline that lies on the side of the origin that `way` points to."""
    part = []
    for a, b in zip(outline, [*outline[1:], *outline[:1]]):
        from_a, from_b = a.dot(way), b.dot(way)
        if from_a >= 0:
            part.append(a)
        if from_a * from_b < 0:
            part.append(a.lerp(b, from_a / (from_a - from_b)))
    return part


def _flat_outline(points: list[Vector], across: list[int]) -> list[Vector] | None:
    """The corners of the line around the points, seen along the axis that `across` leaves out. None without an area."""
    flat = [Vector((point[across[0]], point[across[1]])) for point in points]
    if len(flat) < 3:
        return None
    outline = [flat[index] for index in convex_hull_2d(flat)]
    return outline if len(outline) >= 3 and _outline_area(outline) > 1e-9 else None


RULES |= {
    "subdivision_modifier": subdivision_modifier,
    "shaded_smooth": shaded_smooth,
    "faces_at_most": faces_at_most,
    "tight_ends": tight_ends,
    "round_sides": round_sides,
}


# UV maps. A UV map gives every corner of every face a place on a flat square. These rules look at the
# map that is chosen in the list of UV maps, which is the one the UV Editor shows. A piece, or island,
# is faces that are still joined in it: they share an edge, and both ends of it are in the same places.


def uv_map(context, name: str) -> Result:
    """The mesh must have a UV map."""
    with _open_uvs(context, name) as (_obj, _bm, _uvs, failure):
        return failure or OK


def uv_seams(context, name: str, at_most: int, whole_ends: bool = False) -> Result:
    """There must be seams, the UV map must be cut along them, and into `at_most` pieces.

    The pieces are counted in the UV map, because a seam alone changes nothing there. A cut
    without a seam fails, and so do pieces that the seams part and the UV map does not. A seam
    that ends inside a piece may stay shut: what is flat already has nothing to open.

    With `whole_ends`, no seam may run across a flat end, such as the underside of a brazier. An
    upright line that crosses both ends comes back on the other side and cuts every band in two,
    and the number of pieces can still be small enough.
    """
    with _open_uvs(context, name) as (obj, bm, uvs, failure):
        if failure:
            return failure
        seams = numpy.array([edge.seam for edge in bm.edges])
        if not seams.any():
            return False, f'No edge of "{name}" is marked as a seam'
        mesh = arrays.of(bm)
        sides = arrays.sides(mesh)
        # The edges with two faces, and whether they are cut.
        between = arrays.edge_numbers(bm)[sides.edge[sides.pairs[:, 0]]]
        cut_elsewhere = between[~seams[between] & ~_uv_joined(bm, uvs)]
        pieces = arrays.split(_uv_piece(bm, uvs))
        by_seams = numpy.unique(arrays.pieces(len(bm.faces), *mesh.owner[sides.pairs[~seams[between]]].T))
        if len(cut_elsewhere) or len(pieces) != len(by_seams):
            return Fault(
                "The UV map does not follow the seams. The seams changed after Unwrap, "
                "or something else than Unwrap made the UV map",
                mesh_at(obj, bm, arrays.picked(bm.edges, cut_elsewhere)),
            )
        cut_ends = _cut_ends(bm, [arrays.picked(bm.faces, piece) for piece in pieces]) if whole_ends else None
        if cut_ends:
            return Fault(f'A seam runs across a flat end of "{name}" and cuts it into pieces', mesh_at(obj, bm, cut_ends))
        if len(pieces) > at_most:
            return False, f"The seams cut the model into {len(pieces)} pieces, needs {at_most} or fewer"
        return OK


def uv_area(context, name: str, at_least: float = 0.1) -> Result:
    """Every face must have room in the UV map, and all of them together `at_least` this share of the square.

    A face has no room when it is less than a twentieth as large, side by side, as the largest one
    would make it. Blender's Unwrap makes all faces nearly the same scale and fills 0.37 or more.
    """
    with _open_uvs(context, name) as (obj, bm, uvs, failure):
        if failure:
            return failure
        total = float(abs(_uv_areas(bm, uvs)).sum())
        if total < 1e-9:
            return False, "All faces lie on one point or one line in the UV map"
        empty = _without_room(bm, uvs)
        if empty.any():
            faces = "1 face has" if empty.sum() == 1 else f"{empty.sum()} of {len(empty)} faces have"
            return Fault(f"{faces} no room in the UV map", mesh_at(obj, bm, arrays.picked(bm.faces, empty)))
        if total < at_least:
            share = f"only {total:.0%}" if total >= 0.01 else "less than 1%"
            return False, f"The pieces cover {share} of the square, so a picture on the model would be a blur"
        return OK


def uv_stretch(context, name: str, at_most: float = 1.5) -> Result:
    """No face may be stretched or squeezed more than `at_most` times, compared with the rest of its piece.

    Each face is compared with itself in the UV map: how much longer and how much shorter do lines
    on it get? The scale of a piece as a whole does not count, nor how it is turned. A plain
    barrel of 12 sides gets to 1.2 at most with any clean set of seams, and to 1.8 at least when a
    seam is missing or stops short. Measured in the world, because Unwrap does
    not look at the scale of the object. Faces without room are left to uv_area.
    """
    with _open_uvs(context, name) as (obj, bm, uvs, failure):
        if failure:
            return failure
        stretched = _stretched_faces(bm, uvs, obj.matrix_world, at_most)
        if not stretched.any():
            return OK
        scale = obj.matrix_world.to_scale()
        if max(map(abs, scale)) > 1.001 * min(map(abs, scale)) and not _stretched_faces(bm, uvs, Matrix(), at_most).any():
            return Fault(
                "The object was scaled in one direction and its scale is not applied, "
                "so a picture would be stretched with it",
                objects_at(obj),
            )
        return Fault(f"A picture would be stretched on {stretched.sum()} of {len(stretched)} faces", mesh_at(obj, bm, arrays.picked(bm.faces, stretched)))


def uv_no_overlap(context, name: str, share: float = 0.02) -> Result:
    """No two faces may share a place in the UV map. Less than `share` of the smaller one is a rounding error."""
    with _open_uvs(context, name) as (obj, bm, uvs, failure):
        if failure:
            return failure
        overlapping = _overlapping(bm, uvs, share)
        if not overlapping:
            return OK
        return Fault("Some faces lie on top of each other in the UV map", mesh_at(obj, bm, arrays.picked(bm.faces, overlapping)))


def uv_inside(context, name: str, tolerance: float = 0.002) -> Result:
    """The whole UV map must lie in the square from 0 to 1, where the picture is."""
    with _open_uvs(context, name) as (obj, bm, uvs, failure):
        if failure:
            return failure
        low, high = -tolerance, 1 + tolerance
        outside = ((uvs.flat < low) | (uvs.flat > high)).any(axis=1)
        if not outside.any():
            return OK
        return Fault("A part of the UV map lies outside the square", mesh_at(obj, bm, arrays.picked(bm.faces, numpy.unique(arrays.of(bm).owner[outside]))))


RULES |= {
    "uv_map": uv_map,
    "uv_seams": uv_seams,
    "uv_area": uv_area,
    "uv_stretch": uv_stretch,
    "uv_no_overlap": uv_no_overlap,
    "uv_inside": uv_inside,
}


class _Uvs:
    """The places of the corners of each face in a UV map: `uvs[face]` for one face, `flat` for all, in the order of `arrays.of(bm).corners`."""

    def __init__(self, bm, layer):
        self.bm, self.layer = bm, layer

    def __getitem__(self, face) -> list[Vector]:
        return [loop[self.layer].uv.copy() for loop in face.loops]

    def __len__(self) -> int:
        return len(self.bm.faces)

    def items(self):
        return ((face, self[face]) for face in self.bm.faces)

    @functools.cached_property
    def flat(self) -> numpy.ndarray:
        values = itertools.chain.from_iterable(loop[self.layer].uv for face in self.bm.faces for loop in face.loops)
        return numpy.fromiter(values, numpy.float32).reshape(-1, 2).astype(float)


@kept_open
def _open_uvs(context, name: str, use: str = ""):
    """As _open_mesh, with the places of each face's corners in the UV map: (obj, bm, uvs, failure).

    That is the map that is clicked in the list, which Unwrap changes. With `use`, "color" or "normal", it is the one
    that lays that picture in a render: see `_map_in_render`.
    """
    with _open_mesh(context, name) as (obj, bm, failure):
        layer = None if failure else bm.loops.layers.uv.active
        if layer and use:
            wanted = _map_in_render(obj, bm, use)
            layer = bm.loops.layers.uv.get(wanted)
            if layer is None:
                failure = False, f'The UV Map node asks for "{wanted}", and "{name}" has no UV map with that name'
        if failure or layer is None:
            yield None, None, None, failure or (False, f'"{name}" has no UV map yet')
        else:
            yield obj, bm, _Uvs(bm, layer), None


def _map_in_render(obj, bm, use: str) -> str:
    """The name of the UV map that lays the picture of the color, or the normal map: the one with the camera, unless a UV Map node names another."""
    maps = obj.data.uv_layers
    in_render = next((layer.name for layer in maps if layer.active_render), maps[0].name)
    _tree, shaders, problem = _surface(obj, bm)
    for shader in [] if problem else shaders:
        start = _colour_input(shader) if use == "color" else shader.inputs.get("Normal")
        texture = next((node for node in _nodes_behind(start) if node.bl_idname == "ShaderNodeTexImage"), None) if start else None
        if texture:
            named = next((node.uv_map for node in _nodes_behind(texture.inputs["Vector"]) if node.bl_idname == "ShaderNodeUVMap"), "")
            return named or in_render
    return in_render


def _says_which_map(use: str):
    """For a rule that reads the UV map of a render: when it fails and another map is clicked in the list, say so.

    Unwrap and Reset change the clicked one, so without this the hint would not help.
    """

    def around(rule):
        @functools.wraps(rule)
        def judged(context, name, *arguments, **options):
            result = rule(context, name, *arguments, **options)
            if result[0]:
                return result
            with _open_mesh(context, name) as (obj, bm, failure):
                if failure or not obj.data.uv_layers:
                    return result
                shown, clicked = _map_in_render(obj, bm, use), obj.data.uv_layers.active.name
            if shown == clicked or obj.data.uv_layers.get(shown) is None:
                return result
            detail = (
                f'{result[1]}. A render uses the UV map "{shown}", and you work on "{clicked}". '
                f'In the Data tab, under UV Maps, click the camera beside "{clicked}"'
            )
            return Fault(detail, result.place) if isinstance(result, Fault) else (False, detail)

        return judged

    return around





@kept
def _uv_areas(bm, uvs: _Uvs) -> numpy.ndarray:
    """The area of each face in the UV map. Below 0 when it is mirrored."""
    mesh = arrays.of(bm)
    points = numpy.pad(uvs.flat, ((0, 0), (0, 1)))
    return arrays.normals(points, numpy.arange(len(points)), mesh.first, mesh.count)[:, 2]


@kept
def _uv_joined(bm, uvs: _Uvs) -> numpy.ndarray:
    """Whether the two faces of each edge are joined in the UV map too, for `arrays.sides(...).pairs`: both ends are in the same places."""
    mesh = arrays.of(bm)
    sides, following = arrays.sides(mesh), mesh.following
    one, other = sides.pairs.T
    # Two faces that agree on what is outside run along their edge in opposite directions.
    along = sides.up[one] == sides.up[other]
    ends = (one, numpy.where(along, other, following[other])), (following[one], numpy.where(along, following[other], other))
    return numpy.all([numpy.linalg.norm(uvs.flat[here] - uvs.flat[there], axis=1) <= 2e-5 for here, there in ends], axis=0)


@kept
def _uv_piece(bm, uvs: _Uvs) -> numpy.ndarray:
    """For each face the piece of the UV map that it is in, as `arrays.pieces` gives it."""
    mesh = arrays.of(bm)
    return arrays.pieces(len(mesh.count), *mesh.owner[arrays.sides(mesh).pairs[_uv_joined(bm, uvs)]].T)


def _joined_edges(bm, uvs: dict, same: float = 2e-5) -> set:
    """The edges between two faces that are joined in the UV map too: both ends are in the same places.

    `uvs` is a plain dict here. The solutions of 3-03 and 10-03 count pieces with it.
    """
    at = {(face, vert): uv for face, corners in uvs.items() for vert, uv in zip(face.verts, corners)}
    joined = set()
    for edge in bm.edges:
        if len(edge.link_faces) == 2:
            one, other = edge.link_faces
            if all((at[one, vert] - at[other, vert]).length <= same for vert in edge.verts):
                joined.add(edge)
    return joined


def _uv_pieces(bm, joined: set) -> list[list]:
    """The faces in groups that hang together through the edges in `joined`."""
    remaining = set(bm.faces)
    pieces = []
    for start in bm.faces:
        if start not in remaining:
            continue
        remaining.remove(start)
        piece, stack = [], [start]
        while stack:
            face = stack.pop()
            piece.append(face)
            for edge in face.edges:
                if edge in joined:
                    for other in edge.link_faces:
                        if other in remaining:
                            remaining.remove(other)
                            stack.append(other)
        pieces.append(piece)
    return pieces


def _cut_ends(bm, pieces: list[list]) -> list:
    """The faces of the flat ends that are cut into two or more pieces of their own.

    An end is faces in one plane without a hole. So a rim that two upright seams halve is not one,
    and neither is a flat part of a side, whose pieces go on around the corner.
    """
    cut = []
    flat = {edge for edge in bm.edges if len(edge.link_faces) == 2 and edge.calc_face_angle(math.pi) < 0.01}
    for end in _uv_pieces(bm, flat):
        inside = set(end)
        if sum(inside.issuperset(piece) for piece in pieces) < 2:
            continue
        edges = {edge for face in end for edge in face.edges}
        verts = {vert for face in end for vert in face.verts}
        if len(verts) - len(edges) + len(end) == 1:
            cut += end
    return cut


@kept
def _without_room(bm, uvs: _Uvs) -> numpy.ndarray:
    """Which faces are a point, a line or far smaller than the others in the UV map. Faces without an area have no size to compare."""
    areas = arrays.areas(bm)
    sized = areas > 1e-12
    scales = numpy.sqrt(abs(_uv_areas(bm, uvs)) / numpy.where(sized, areas, 1))
    return sized & (scales <= 0.05 * scales[sized].max(initial=0))





def _stretched_faces(bm, uvs: _Uvs, matrix, at_most: float) -> numpy.ndarray:
    """On which faces a line gets more than `at_most` times longer or shorter than in the rest of the piece."""
    longest, shortest, area = _lengthening(bm, uvs, matrix)
    measured, piece = ~numpy.isnan(longest) & ~_without_room(bm, uvs), _uv_piece(bm, uvs)
    solid, flat = (numpy.bincount(piece[measured], sizes[measured], len(piece)) for sizes in (area, area * longest * shortest))
    scale = numpy.sqrt(flat / numpy.where(solid > 0, solid, 1))[piece]
    return measured & ((longest > at_most * scale) | (shortest * at_most < scale))


def _lengthening(bm, uvs: _Uvs, matrix) -> tuple:
    """How many times longer lines on each face are in the UV map, where they get longest and where shortest, and its area.

    NaN for a face without a shape to compare. The best even stretch from the face to its corners in
    the UV map stands for all of it, so a round end with twelve corners is not judged by its slivers.
    """
    mesh = arrays.of(bm)
    size, owner = len(mesh.count), mesh.owner
    points = arrays.moved(matrix, mesh.points).astype(float)
    normals = arrays.normals(points, mesh.corners, mesh.first, mesh.count)
    area = numpy.linalg.norm(normals, axis=1)
    corners = points[mesh.corners]
    from_first = corners - corners[mesh.first][owner]
    lengths = (from_first**2).sum(axis=1)
    longest_side = numpy.maximum.reduceat(lengths, mesh.first)
    known = area > 1e-3 * longest_side
    # The first corner of each face that is furthest from where the face begins.
    ends = numpy.flatnonzero(lengths == longest_side[owner])
    ends = ends[numpy.unique(owner[ends], return_index=True)[1]]
    with numpy.errstate(all="ignore"):
        across = from_first[ends] / numpy.sqrt(longest_side)[:, None]
        up = numpy.cross(normals / area[:, None], across)
        out, flat = (places - (arrays.total(owner, places, size) / mesh.count[:, None])[owner] for places in (corners, uvs.flat))
        x, y = ((out * way[owner]).sum(axis=1) for way in (across, up))
        u, v = flat.T
        xx, xy, yy, xu, xv, yu, yv = (numpy.bincount(owner, one * other, size) for one, other in ((x, x), (x, y), (y, y), (x, u), (x, v), (y, u), (y, v)))
        whole = xx * yy - xy * xy
        known &= whole > 0
        # Where one metre along each of the face's own two axes ends up in the UV map.
        a, b = (xu * yy - yu * xy) / whole, (xv * yy - yv * xy) / whole
        c, d = (yu * xx - xu * xy) / whole, (yv * xx - xv * xy) / whole
        e, f, g = a * a + b * b, a * c + b * d, c * c + d * d
        spread = numpy.hypot((e - g) / 2, f)
        longest, shortest = numpy.sqrt((e + g) / 2 + spread), numpy.sqrt(numpy.maximum(0, (e + g) / 2 - spread))
    return numpy.where(known, longest, numpy.nan), numpy.where(known, shortest, numpy.nan), area


# With more pairs of triangles to look at than this, most of them lie on one pile.
_MOST_PAIRS = 30_000_000


def _overlapping(bm, uvs: _Uvs, share: float, without=None) -> list[int]:
    """The numbers of the faces with a triangle that lies on one of another face in the UV map. `without` says which faces are left out.

    The triangles go into the cells of a grid, so only the ones in the same cell are compared.
    """
    corners, face = arrays.triangles(bm)
    points = uvs.flat[corners]
    (ax, ay), (bx, by) = ((points[:, end] - points[:, 0]).T for end in (1, 2))
    area = (ax * by - ay * bx) / 2
    points[area < 0] = points[area < 0, ::-1]
    kept_ones = (abs(area) > 1e-10) & (True if without is None else ~without[face])
    points, face, area = points[kept_ones], face[kept_ones], abs(area[kept_ones])
    if not len(face):
        return []
    low, high = points.min(axis=1), points.max(axis=1)
    # Large ones in small cells would lie in all of them.
    whole = (high.max(axis=0) - low.min(axis=0)).max()
    cell = max(whole / math.sqrt(len(face)), (high - low).max(axis=1).mean(), 1e-9)
    first, last = (((ends - low.min(axis=0)) / cell).astype(int) for ends in (low, high))
    wide, tall = (last - first + 1).T
    number = numpy.repeat(numpy.arange(len(face)), wide * tall)
    step = numpy.arange(len(number)) - numpy.repeat(numpy.cumsum(wide * tall) - wide * tall, wide * tall)
    place = (first[number, 0] + step % wide[number]) * (last[:, 1].max() + 1) + first[number, 1] + step // wide[number]
    order = numpy.argsort(place, kind="stable")
    place, number = place[order], number[order]
    inside = numpy.unique(place, return_counts=True)[1]
    if (inside * (inside - 1) // 2).sum() > _MOST_PAIRS:
        return list(_overlapping_on_a_pile(list(zip(face.tolist(), points.tolist(), area.tolist())), share))
    found = set()
    of_face, (left, below), (right, above) = face[number], low[number].T.copy(), high[number].T.copy()
    start = numpy.arange(len(number))
    for further in range(1, inside.max()):
        # Each triangle in a cell and the one that is so many places further in the same cell. Boxes that don't meet are apart.
        start = start[: numpy.searchsorted(start, len(number) - further)]
        start = start[place[start + further] == place[start]]
        near = start
        for low_end, high_end in ((left, right), (below, above)):
            near = near[(low_end[near + further] < high_end[near]) & (low_end[near] < high_end[near + further])]
        near = near[of_face[near + further] != of_face[near]]
        one, other = _not_kept_apart(points, number[near + further], number[near])
        for pair in zip(one.tolist(), other.tolist()):
            its, others = ((int(face[number]), points[number].tolist(), float(area[number])) for number in pair)
            if not found.issuperset((its[0], others[0])) and _lie_on_each_other(its, others, share):
                found |= {its[0], others[0]}
    return sorted(found)


def _not_kept_apart(points, one, other) -> tuple:
    """The pairs of triangles that no side of one of them keeps apart. Neighbours in a piece always have such a side."""
    for corner in range(3):
        for turn in range(2):
            polygon, against = (points[one], points[other]) if turn else (points[other], points[one])
            start, end = polygon[:, corner, None], polygon[:, (corner + 1) % 3, None]
            way, reach = end - start, against - start
            meets = (way[..., 0] * reach[..., 1] - way[..., 1] * reach[..., 0] > 1e-9).any(axis=1)
            one, other = one[meets], other[meets]
    return one, other


def _overlapping_on_a_pile(triangles: list, share: float) -> set:
    """The same for triangles that lie in heaps, one after the other. Each one is its face, its corners and its area.

    Of a pile of a thousand, each is compared with one only: a face that was found needs no second partner.
    """
    points = [point for _face, corners, _area in triangles for point in corners]
    low = [min(point[axis] for point in points) for axis in (0, 1)]
    size = max(max(point[axis] for point in points) - low[axis] for axis in (0, 1))
    # Large ones in small cells would lie in all of them.
    usual = sum(max(max(along) - min(along) for along in zip(*corners)) for _face, corners, _area in triangles) / len(triangles)
    cell = max(size / math.sqrt(len(triangles)), usual, 1e-9)
    grid, found = {}, set()
    for triangle in triangles:
        face, corners, _area = triangle
        columns, rows = (
            range(int((min(along) - low[axis]) / cell), int((max(along) - low[axis]) / cell) + 1)
            for axis, along in enumerate(zip(*corners))
        )
        for column in columns:
            for row in rows:
                alone, paired = grid.setdefault((column, row), ([], []))
                for other in alone:
                    if _lie_on_each_other(triangle, other, share):
                        found |= {face, other[0]}
                if face not in found and any(_lie_on_each_other(triangle, other, share) for other in paired):
                    found.add(face)
                alone.append(triangle)
                paired += [other for other in alone if other[0] in found]
                alone[:] = [other for other in alone if other[0] not in found]
    return found


def _lie_on_each_other(one: tuple, other: tuple, share: float) -> bool:
    (face, corners, area), (other_face, clip, other_area) = one, other
    if face == other_face:
        return False
    # Two triangles that a side of one keeps apart. Neighbours in a piece always have such a side.
    for polygon, against in ((corners, clip), (clip, corners)):
        for (ax, ay), (bx, by) in zip(polygon, (*polygon[1:], polygon[0])):
            if all((bx - ax) * (y - ay) - (by - ay) * (x - ax) <= 1e-9 for x, y in against):
                return False
    # Cut the one with each side of the other. What is left is what they share.
    left = corners
    for (ax, ay), (bx, by) in zip(clip, (*clip[1:], clip[0])):
        cut = []
        sides = [(bx - ax) * (y - ay) - (by - ay) * (x - ax) for x, y in left]
        for index, (x, y) in enumerate(left):
            before = index - 1
            if (sides[index] >= 0) != (sides[before] >= 0):
                part = sides[before] / (sides[before] - sides[index])
                cut.append((left[before][0] + part * (x - left[before][0]), left[before][1] + part * (y - left[before][1])))
            if sides[index] >= 0:
                cut.append((x, y))
        left = cut
        if len(left) < 3:
            return False
    shared = abs(sum(a[0] * b[1] - a[1] * b[0] for a, b in zip(left, (*left[1:], left[0])))) / 2
    return shared > share * min(area, other_area)


# Pictures on a model, for lesson 3-04 and those after it. A picture is known by what it shows and
# never by the name of its file, which a browser changes when the file is saved twice.


def image_on_color(context, name: str, picture: list[str] | None = None) -> Result:
    """An Image Texture with a picture in it must reach the colour of the surface, laid by the UV map.

    `picture` says which picture: 16 colours as Hex codes, each the mean of one part of it, in rows
    of 4 from the lower left corner. `colors_of(pixels)` in solutions/common.py gives them.
    """
    with _open_mesh(context, name) as (obj, bm, failure):
        if failure:
            return failure
        tree, shaders, problem = _surface(obj, bm)
        if problem:
            return False, problem
        images, problem = _images_behind(tree, shaders)
        if problem:
            return False, problem
        problems = [_image_problem(obj, node, picture) or _not_as_colors(node.image) for node in images]
        return OK if "" in problems else (False, problems[0])


@_says_which_map("color")
def uv_whole_picture(context, name: str, tolerance: float = 0.01) -> Result:
    """Every face must show the whole picture, once. It may be turned or mirrored on a face.

    The picture goes on outside the square, so a face may lie on any whole square beside it.
    """
    with _open_uvs(context, name, "color") as (obj, bm, uvs, failure):
        if failure:
            return failure
        wrong = {face: corners for face, corners in uvs.items() if not _is_whole_square(corners, tolerance)}
        if not wrong:
            return OK
        where, place = f"{len(wrong)} of {len(uvs)} sides", mesh_at(obj, bm, wrong)
        areas = [area for face, area in zip(bm.faces, abs(_uv_areas(bm, uvs)).tolist()) if face in wrong]
        if all(area < 1e-6 for area in areas):
            return Fault(f"{where} show only one color of the picture", place)
        if all(area < 1 - tolerance for area in areas):
            return Fault(f"{where} show only a part of the picture", place)
        if all(area > 1 + tolerance for area in areas):
            return Fault(f"{where} show more than one copy of the picture", place)
        return Fault(f"{where} do not show the whole picture once", place)


RULES |= {
    "image_on_color": image_on_color,
    "uv_whole_picture": uv_whole_picture,
}

# The largest picture whose pixels a check reads. A larger one takes seconds.
_MAX_PIXELS = 2048 * 2048


def _images_behind(tree, shaders) -> tuple:
    """The Image Textures that reach the colour, or why there are none: (nodes, problem)."""
    reached = [node for shader in shaders for node in _nodes_behind(_colour_input(shader))]
    images = [node for node in reached if node.bl_idname == "ShaderNodeTexImage"]
    if images:
        return images, ""
    other = next((node for node in reached if _is_texture(node)), None)
    if other:
        return [], f"The color comes from {_title(other)}, not from an Image Texture"
    return [], _where_the_texture_goes(tree, shaders)


def _image_problem(obj, node, picture: list[str] | None = None) -> str:
    """Why an Image Texture does not put the wanted picture on the object, or ""."""
    image = node.image
    if image is None:
        return "The Image Texture has no picture in it yet"
    if image.source == "GENERATED" and not image.is_dirty and not image.packed_file:
        return f'"{image.name}" is a new picture, and nothing is in it yet'
    if not all(image.size):
        return f'Blender can\'t find the file of the picture "{image.name}"'
    if picture is not None and not _shows(image, picture):
        return f'"{image.name}" is not the picture for this exercise'
    if not _lies_on_uvs(node.inputs["Vector"]):
        return "A wire into Vector on the Image Texture moves the picture away from the UV map"
    if node.projection != "FLAT":
        return "The Image Texture is not set to Flat, so it does not follow the UV map"
    if not obj.data.uv_layers:
        return f'"{obj.name}" has no UV map yet, so the picture is only one color on it'
    return ""


def _not_as_colors(image) -> str:
    """Why the numbers of an image are not read as colors, or ""."""
    space = image.colorspace_settings
    return f'Color Space of "{image.name}" is {space.name}, so its colors come out wrong. On the Image Texture, set Color Space to sRGB' if space.is_data else ""


def _shows(image, picture: list[str], tolerance: float = 0.05) -> bool:
    """Whether an image has these mean colours in its 4 by 4 parts. See `image_on_color`."""
    width, height = image.size
    if width * height > _MAX_PIXELS or min(width, height) < 4 or image.channels < 3:
        return False
    parts = _mean_colors(image, 4)
    wanted = [[int(code[start : start + 2], 16) / 255 for start in (1, 3, 5)] for code in picture]
    return all(abs(a - b) <= tolerance for part, want in zip(parts, wanted, strict=True) for a, b in zip(part, want))


def _mean_colors(image, parts: int) -> list:
    """The mean colour of each of `parts` by `parts` parts of an image, in rows from the lower left corner."""
    width, height = image.size
    values = numpy.empty(width * height * image.channels, dtype=numpy.float32)
    image.pixels.foreach_get(values)
    values = values.reshape(height, width, image.channels)[:, :, :3]
    rows, columns = numpy.array_split(values, parts), range(parts)
    return [numpy.array_split(row, parts, axis=1)[column].mean(axis=(0, 1)).tolist() for row in rows for column in columns]


def _lies_on_uvs(vector) -> bool:
    """Whether the Vector of an Image Texture is the UV map: no wire at all, or one that starts at it."""
    links = _live_links(vector)
    if not links:
        return True
    node, output = links[0].from_node, links[0].from_socket
    if node.bl_idname == "ShaderNodeMapping":
        still = all(
            not node.inputs[name].is_linked and all(abs(value - plain) < 1e-4 for value in node.inputs[name].default_value)
            for name, plain in (("Location", 0), ("Rotation", 0), ("Scale", 1))
            if name in node.inputs and node.inputs[name].enabled
        )
        return still and bool(_live_links(node.inputs["Vector"])) and _lies_on_uvs(node.inputs["Vector"])
    if node.bl_idname == "NodeReroute":
        return _lies_on_uvs(node.inputs[0])
    return node.bl_idname == "ShaderNodeUVMap" or (node.bl_idname == "ShaderNodeTexCoord" and output.name == "UV")


def _is_whole_square(corners: list, tolerance: float) -> bool:
    """Whether the four corners of a face lie on the four corners of one square of the picture, one after the other."""
    if len(corners) != 4:
        return False
    if any(abs(value - round(value)) > tolerance for corner in corners for value in corner):
        return False
    places = [(round(corner.x), round(corner.y)) for corner in corners]
    return all(
        abs(ax - bx) + abs(ay - by) == 1 for (ax, ay), (bx, by) in zip(places, (*places[1:], places[0]))
    ) and len(set(places)) == 4


# A picture that the learner painted or baked, for lessons 3-05 to 3-08.


def _is_copy(obj, other) -> bool:
    """Whether two mesh objects have the same corners in the same places of their meshes, as after Shift + D or Alt + D."""
    if obj.data == other.data:
        return True
    if len(obj.data.vertices) != len(other.data.vertices):
        return False
    one, two = (numpy.empty(3 * len(mesh.vertices), dtype=numpy.float32) for mesh in (obj.data, other.data))
    obj.data.vertices.foreach_get("co", one)
    other.data.vertices.foreach_get("co", two)
    return bool((numpy.abs(one - two) <= _SAME_PLACE).all())


def image_own(context, name: str, use: str = "color", size: int = 0) -> Result:
    """The picture on the object must not be on another object of the scene too. A copy of the object itself may have it.

    `use` is "color" for the picture of its color, or "normal" for its normal map. With `size`, both sides
    of the picture must be that many pixels or more.
    """
    with _open_mesh(context, name) as (obj, bm, failure):
        if failure:
            return failure
        image, problem = _PICTURES[use](obj, bm)
        if problem:
            return False, problem
        for other in context.scene.objects:
            if other == obj or other.type != "MESH" or _is_copy(obj, other):
                continue
            for slot in other.material_slots:
                if slot.material and slot.material.node_tree and _uses_image(slot.material.node_tree, image):
                    return False, f'"{other.name}" uses the picture "{image.name}" too'
        if min(image.size) < size:
            return False, f'"{image.name}" is {image.size[0]} by {image.size[1]} pixels, needs {size} by {size} or more'
        return OK


def image_kept(context, name: str, use: str = "color", packed: bool = False) -> Result:
    """The picture on the object must be stored: packed into the Blender file, or in a file of its own, as it is now.

    `use` is as for `image_own`. With `packed`, only the Blender file will do.
    """
    with _open_mesh(context, name) as (obj, bm, failure):
        if failure:
            return failure
        image, problem = _PICTURES[use](obj, bm)
        if problem:
            return False, problem
        if image.is_dirty:
            return False, f'The picture "{image.name}" has changes that are not saved'
        if packed and not image.packed_file:
            return False, f'The picture "{image.name}" is not packed into the Blender file'
        if not image.packed_file and not os.path.isfile(bpy.path.abspath(image.filepath, library=image.library)):
            return False, f'The picture "{image.name}" is not saved'
        return OK


@_says_which_map("color")
def painted_colors(context, name: str, colors: int = 2, at_least: float = 0.05) -> Result:
    """The picture must show at least `colors` different colours on the object, each on `at_least` this share of it.

    Read where the faces lie in the UV map, so what is painted beside them does not count. Colours that
    look nearly alike are one.
    """
    with _open_uvs(context, name, "color") as (obj, bm, uvs, failure):
        if failure:
            return failure
        image, problem = _picture_on(obj, bm)
        if problem:
            return False, problem
        shares = _color_shares(_colors_on(image, bm, uvs))
        enough = [share for share in shares if share >= at_least]
        if len(enough) >= colors:
            return OK
        if len(shares) == 1 or shares[0] > 0.995:
            return False, f'"{name}" has only one color'
        if len(enough) < 2:
            return False, f"One color covers {shares[0]:.0%} of \"{name}\". A second one must cover {at_least:.0%} or more"
        return False, f'"{name}" has {len(enough)} colors that cover {at_least:.0%} or more of it, needs {colors}'


@_says_which_map("color")
def baked_colors(context, name: str, colors: list[str], tolerance: float = 0.05) -> Result:
    """The picture must show these colours where the object uses it, as a bake of its material does.

    Each colour is the mean over an equal share of the surface, in the order of the faces. Only where the
    faces lie in the UV map counts, so the size of the picture and what is beside them make no difference.
    `surface_colors(context, name, parts)` gives them.
    """
    with _open_uvs(context, name, "color") as (obj, bm, uvs, failure):
        if failure:
            return failure
        image, problem = _picture_on(obj, bm)
        if problem:
            return False, problem
        found = _colors_on(image, bm, uvs)
        if found.max() < 0.02:
            return False, f'"{image.name}" is all black'
        wanted = numpy.array([[int(code[start : start + 2], 16) / 255 for start in (1, 3, 5)] for code in colors])
        if numpy.abs(_part_means(found, len(colors)) - wanted).max() > tolerance:
            return False, f'"{image.name}" has other colors than the material that was baked'
        return OK


def surface_colors(context, name: str, parts: int = 16) -> list[str]:
    """What `baked_colors` needs as `colors`, read from the picture that is on the object now."""
    with _open_uvs(context, name, "color") as (obj, bm, uvs, failure):
        image, problem = (None, failure[1]) if failure else _picture_on(obj, bm)
        if problem:
            raise ValueError(problem)
        means = _part_means(_colors_on(image, bm, uvs), parts)
        return ["#" + "".join(f"{round(value * 255):02X}" for value in mean) for mean in means.tolist()]


def _part_means(colors, parts: int):
    return numpy.array([part.mean(axis=0) for part in numpy.array_split(colors, parts)])


RULES |= {
    "baked_colors": baked_colors,
    "image_own": image_own,
    "image_kept": image_kept,
    "painted_colors": painted_colors,
}


def _picture_on(obj, bm) -> tuple:
    """The image that gives the object its colour, or why there is none: (image, problem)."""
    tree, shaders, problem = _surface(obj, bm)
    if problem:
        return None, problem
    nodes, problem = _images_behind(tree, shaders)
    if problem:
        return None, problem
    problem = _image_problem(obj, nodes[0])
    return (None, problem) if problem else (nodes[0].image, "")


def _normals_on(obj, bm) -> tuple:
    """The image that gives the object its normal map, or why there is none: (image, problem)."""
    tree, shaders, problem = _surface(obj, bm)
    if problem:
        return None, problem
    problems = []
    for shader in shaders:
        image, problem = _normal_map_of(obj, tree, shader)
        if image:
            return image, ""
        problems.append(problem)
    return None, problems[0]


def _normal_map_of(obj, tree, shader) -> tuple:
    """The image that a shader gets its normals from through a Normal Map node, or why it gets none."""
    behind = list(_nodes_behind(shader.inputs["Normal"])) if "Normal" in shader.inputs else []
    node = next((node for node in behind if node.bl_idname == "ShaderNodeNormalMap"), None)
    if node is None:
        return None, _why_no_normal_map(tree, shader, behind)
    if node.space != "TANGENT":
        return None, "The Normal Map node is not set to Tangent Space"
    strength = node.inputs["Strength"]
    if not strength.is_linked and not 0.5 <= strength.default_value <= 2:
        return None, f"Strength on the Normal Map node is {_number(strength.default_value)}. Set it to 1"
    picture = next((found for found in _nodes_behind(node.inputs["Color"]) if found.bl_idname == "ShaderNodeTexImage"), None)
    if picture is None:
        return None, "No Image Texture is wired to Color on the Normal Map node"
    problem = _image_problem(obj, picture)
    if problem:
        return None, problem
    if not picture.image.colorspace_settings.is_data:
        return None, f'Color Space of "{picture.image.name}" is {picture.image.colorspace_settings.name}. A normal map needs Non-Color'
    return picture.image, ""


def _why_no_normal_map(tree, shader, behind: list) -> str:
    title = _title(shader)
    ignored = next((node for node in tree.nodes if node.bl_idname == "ShaderNodeNormalMap"), None)
    if ignored and ignored.mute:
        return "The Normal Map node is switched off (muted)"
    if behind and behind[0].bl_idname == "ShaderNodeTexImage":
        return f"The picture is wired straight to Normal on {title}. It needs a Normal Map node in between"
    if behind:
        return f"Normal on {title} gets its value from {_title(behind[0])}, not from a Normal Map node"
    if ignored:
        return f"The Normal Map node is in the material, but no wire leads from it to Normal on {title}"
    return "There is no Normal Map node in the material yet"


def normal_map(context, name: str) -> Result:
    """An Image Texture must reach Normal of the shader through a Normal Map node, as numbers and not as colors."""
    with _open_mesh(context, name) as (obj, bm, failure):
        if failure:
            return failure
        _image, problem = _normals_on(obj, bm)
        return (False, problem) if problem else OK


def _box_fits(bm, box: list) -> list:
    """The ways in which a box from corner to corner can have become the box of this mesh: see `_fits`.

    A box looks the same from more than one side, so there can be more than one way.
    """
    low, size = _box([Vector(corner) for corner in box])
    now, now_size = _box([vert.co for vert in bm.verts])

    def moved(place):
        return Vector(start + (at - first) * new / old for at, first, old, start, new in zip(place, low, size, now, now_size))

    found = [vert.co for vert in bm.verts if vert.link_faces]
    corners = [Vector(corner) for corner in itertools.product(*zip(low, low + size))]
    tree = KDTree(len(found))
    for number, point in enumerate(found):
        tree.insert(point, number)
    tree.balance()
    turned = [
        fit
        for fit in _fits_turned(found, corners, 0.002)
        if all(tree.find(fit(corner))[2] <= 0.004 * fit.scale for corner in corners)
    ]
    return [moved, *turned]


@_says_which_map("normal")
def baked_normals(
    context, name: str, places: list, source: str, tolerance: float = 0.12, box: list | None = None
) -> Result:
    """The normal map must hold the details of the model `source`, as a bake with Selected to Active makes it.

    `places` are points on the object, each as [x, y, z, "#RRGGBB"] in its own coordinates: the picture must have
    this color there. A mean over a part of the surface would not do, because the two sides of a bump cancel out.
    `normal_places(context, name, points)` gives them. `box` is the lowest and the highest corner of the mesh as it
    was handed out: the places then go along when its location, rotation or scale was applied.
    """
    with _open_uvs(context, name, "normal") as (obj, bm, uvs, failure):
        if failure:
            return failure
        image, problem = _normals_on(obj, bm)
        if problem:
            return False, problem
        points = [place[:3] for place in places]
        wanted = numpy.array([[int(place[3][start : start + 2], 16) / 255 for start in (1, 3, 5)] for place in places])
        best = None
        for fit in _box_fits(bm, box) if box else [Vector]:
            seen = _bytes_at(image, bm, uvs, [fit(point) for point in points])
            off = numpy.abs(seen - wanted).max(axis=1) > tolerance
            if best is None or off.sum() < best[1].sum():
                best = seen, off
        found, wrong = best
        if not wrong.any():
            return OK
        if found.max() < 0.02:
            return False, f'"{image.name}" is all black'
        if (numpy.abs(found - (0.5, 0.5, 1)).max(axis=1) < 0.03).all():
            return False, f'"{image.name}" is blue everywhere, so nothing of "{source}" is in it'
        if (numpy.abs(found - (0.5, 0.5, 0)).max(axis=1) < 0.05).mean() > 0.5:
            return False, f'"{image.name}" does not reach "{source}". Extrusion is too small'
        return False, f'"{image.name}" does not show the details of "{source}" at {wrong.sum()} of {len(places)} places'


def normal_places(context, name: str, points: list) -> list:
    """What `baked_normals` needs as `places`, read at these points from the normal map that is on the object now."""
    with _open_uvs(context, name, "normal") as (obj, bm, uvs, failure):
        image, problem = (None, failure[1]) if failure else _normals_on(obj, bm)
        if problem:
            raise ValueError(problem)
        found = _bytes_at(image, bm, uvs, points)
        return [[*point, "#" + "".join(f"{round(value * 255):02X}" for value in color)] for point, color in zip(points, found.tolist())]


def _bytes_at(image, bm, uvs: dict, points: list):
    """The numbers in the image at each of these points of the surface, as they are stored: the mean of 3 by 3 pixels."""
    width, height = image.size
    values = numpy.empty(width * height * image.channels, dtype=numpy.float32)
    image.pixels.foreach_get(values)
    values = values.reshape(height, width, image.channels)
    triangles = [
        ([loop.vert.co.copy() for loop in loops], [dict(zip(loops[0].face.loops, uvs[loops[0].face]))[loop].to_3d() for loop in loops])
        for loops in bm.calc_loop_triangles()
    ]
    found = []
    for point in map(Vector, points):
        solid, flat = min(triangles, key=lambda one: (closest_point_on_tri(point, *one[0]) - point).length_squared)
        place = barycentric_transform(closest_point_on_tri(point, *solid), *solid, *flat)
        column, row = int((place.x % 1) * width), int((place.y % 1) * height)
        near = numpy.ix_([(row + step) % height for step in (-1, 0, 1)], [(column + step) % width for step in (-1, 0, 1)])
        found.append(values[near][:, :, :3].mean(axis=(0, 1)))
    return numpy.array(found)


_PICTURES = {"color": _picture_on, "normal": _normals_on}

RULES |= {
    "baked_normals": baked_normals,
    "normal_map": normal_map,
}


def _uses_image(tree, image) -> bool:
    return any(
        getattr(node, "image", None) == image or (node.bl_idname == "ShaderNodeGroup" and node.node_tree and _uses_image(node.node_tree, image))
        for node in tree.nodes
    )


def _colors_on(image, bm, uvs: dict, points: int = 4000):
    """The colours of the image at about this many points, spread evenly over the surface: one row of three each."""
    width, height = image.size
    values = numpy.empty(width * height * image.channels, dtype=numpy.float32)
    image.pixels.foreach_get(values)
    values = values.reshape(height, width, image.channels)
    if image.is_float:
        values = numpy.where(values <= 0.0031308, values * 12.92, 1.055 * numpy.maximum(values, 0) ** (1 / 2.4) - 0.055)
    # Some faces of a mesh bring their own triangles: see `_Some` in paint_rules.py.
    corners = bm.triangles if hasattr(bm, "triangles") else arrays.triangles(bm)[0]
    mesh, count = arrays.of(uvs.bm), len(corners)
    solid = numpy.linalg.norm(arrays.normals(mesh.points, mesh.corners[corners].ravel(), numpy.arange(count) * 3, numpy.full(count, 3)), axis=1)
    share = numpy.cumsum(solid) / solid.sum()
    steps = (numpy.arange(points) + 0.5) / points
    chosen = uvs.flat[corners[numpy.minimum(numpy.searchsorted(share, steps), count - 1)]]
    # Two rows of numbers that fill the square evenly and are the same on every run.
    one, two = (numpy.arange(points) * 0.7548776662) % 1, (numpy.arange(points) * 0.5698402910) % 1
    over = one + two > 1
    one, two = numpy.where(over, 1 - one, one), numpy.where(over, 1 - two, two)
    places = chosen[:, 0] + (chosen[:, 1] - chosen[:, 0]) * one[:, None] + (chosen[:, 2] - chosen[:, 0]) * two[:, None]
    columns = numpy.floor((places[:, 0] % 1) * width).astype(int) % width
    rows = numpy.floor((places[:, 1] % 1) * height).astype(int) % height
    found = values[rows, columns]
    return found[:, :3] if image.channels >= 3 else numpy.repeat(found[:, :1], 3, axis=1)


def _color_shares(colors, alike: float = 0.15) -> list[float]:
    """How much each different colour covers, from the most to the least. Colours closer than `alike` count as one."""
    left, shares = colors, []
    while len(left) and len(shares) < 20:
        rough = numpy.rint(left * 15).astype(int)
        kinds, numbers, counts = numpy.unique(rough, axis=0, return_inverse=True, return_counts=True)
        most = left[numbers.reshape(-1) == counts.argmax()].mean(axis=0)
        near = numpy.abs(left - most).max(axis=1) <= alike
        if not near.any():
            break
        shares.append(float(near.sum()) / len(colors))
        left = left[~near]
    return sorted(shares, reverse=True)


# Rules for level 4: lights, the camera and the render. "left" and "right" are as the camera sees them.

_LIGHTS = {"AREA": "area light", "POINT": "point light", "SPOT": "spot light", "SUN": "sun"}
_NO_CAMERA = "The scene has no active camera"


def no_light(context, light: str) -> str:
    """Say why there is no light with this name that shines, or "" when there is one."""
    obj = context.scene.objects.get(light)
    if obj is None:
        _obj, near = _near_name(context, light)
        return f'No light named "{light}" in this scene' + (f". {near}" if near else "")
    if obj.type != "LIGHT":
        return f'"{light}" is {_KINDS.get(obj.type, "a mesh" if obj.type == "MESH" else "another kind of object")}, not a light'
    if not obj.visible_get(view_layer=context.view_layer):
        return f'"{light}" is hidden, so it gives no light'
    return _why_not_rendered(context, obj)


def _why_not_rendered(context, obj) -> str:
    """Say what keeps an object out of a render, or "" when it comes out.

    An eye that is closed does not: what H hides still comes out. A collection without its tick does, and so
    does one that is off in the render, with all that is inside it.
    """
    off = "is off in the render. Click the small camera on its line in the Outliner"
    if obj.hide_render:
        return f'"{obj.name}" {off}'
    reasons, left = [], [(context.view_layer.layer_collection, "")]
    while left:
        line, above = left.pop()
        name = line.collection.name
        above = above or (f'The collection "{name}" {off}' if line.collection.hide_render else "")
        if obj.name in line.collection.objects:
            # A tick is the collection's own: one inside a collection without a tick can still have its tick.
            reasons.append(above or (_hidden_line(line, with_tick=True) if line.exclude else ""))
        left += [(child, above) for child in line.children]
    return min(reasons, key=len, default="")


def light_exists(context, light: str, kinds: list[str] | None = None) -> Result:
    """A light with exactly this name must be there and not be hidden. `kinds` are the types it may have, as "AREA"."""
    problem = no_light(context, light)
    obj = context.scene.objects.get(light)
    if problem:
        near = _near_name(context, light)[0] if obj is None else obj if obj.type != "LIGHT" else None
        return Fault(problem, objects_at(near))
    kind = obj.data.type
    if kinds and kind not in kinds:
        return Fault(
            f'"{light}" is {_a(_LIGHTS[kind])}, needs {" or ".join(_a(_LIGHTS[wanted]) for wanted in kinds)}',
            objects_at(obj),
        )
    return OK


def _a(word: str) -> str:
    return f"{'an' if word[0] in 'aeiou' else 'a'} {word}"


def _lit(context, light: str, on: str) -> tuple:
    """The light, the middle of what it is for and how far that reaches, or why they can't be compared."""
    problem = no_light(context, light) or not_a_mesh(context, on)
    if problem:
        return None, None, 0.0, problem
    lamp = context.scene.objects[light]
    if lamp.data.type in ("AREA", "SPOT") and _shines_to(lamp).length < 0.5:
        return None, None, 0.0, f'The scale of "{light}" is 0, so it points nowhere. Press Alt + S in Object Mode'
    middle, reach = _middle_of(context.scene.objects[on])
    return lamp, middle, reach, ""


def _middle_of(obj) -> tuple[Vector, float]:
    """The middle of the box around an object in the world, and how far its corners are from there."""
    corners = [obj.matrix_world @ Vector(corner) for corner in obj.bound_box]
    low, size = _box(corners)
    middle = low + size / 2
    return middle, max((corner - middle).length for corner in corners)


def _shines_to(obj) -> Vector:
    """The direction in which a light points: down along its own Z axis."""
    return -obj.matrix_world.to_3x3().col[2].normalized()


def _way_to(obj, middle: Vector) -> Vector:
    """The direction from the model to where its light comes from. The place of a sun makes no difference."""
    if obj.data.type == "SUN":
        return -_shines_to(obj)
    return (obj.matrix_world.translation - middle).normalized()


def light_aimed(context, light: str, on: str) -> Result:
    """The light must point at the object: the line out of it must pass through the ball around the object.

    A point light shines all round, so it always does. A sun only has to shine down.
    """
    obj, middle, reach, problem = _lit(context, light, on)
    if problem:
        return False, problem
    if obj.data.type == "POINT":
        return OK
    if obj.data.type == "SUN":
        return OK if _shines_to(obj).z < -0.05 else (False, f'"{light}" does not shine down')
    way = middle - obj.matrix_world.translation
    if way.length < 1e-4:
        return False, f'"{light}" is inside "{on}"'
    off = _shines_to(obj).angle(way)
    # The corners of the box are further out than the model itself.
    if off <= max(math.atan2(0.7 * reach, way.length), math.radians(3)):
        return OK
    return False, f'"{light}" points {math.degrees(off):.0f} degrees past the middle of "{on}"'


def _from_camera(context, middle: Vector, way: Vector) -> float | None:
    """How far around the model a direction is, in degrees: 0 at the camera, 90 to its right, -90 to its left, 180 behind."""
    camera = context.scene.camera
    if camera is None:
        return None
    front = camera.matrix_world.translation - middle
    front.z = 0
    if front.length < 1e-4:
        return None
    front.normalize()
    right = Vector((-front.y, front.x))
    return math.degrees(math.atan2(way.x * right.x + way.y * right.y, way.x * front.x + way.y * front.y))


def light_from(
    context, light: str, on: str, side: str, around: list[float], raised: list[float] | None = None
) -> Result:
    """The light must come from one side of the object as the camera sees it.

    `side` is "left", "right" or "either". `around` is how far around the object it may be, in degrees from the
    camera: 45 is half way to the side and 180 is straight behind. `raised` is how high, as an angle over the
    middle of the object.
    """
    obj, middle, _reach, problem = _lit(context, light, on)
    if problem:
        return False, problem
    way = _way_to(obj, middle)
    turn = _from_camera(context, middle, way)
    # Moving a sun changes nothing, so its messages say what does.
    help_sun = ". A sun shines everywhere from the same side. Turn it with R" if obj.data.type == "SUN" else ""
    if turn is None:
        return False, f"{_NO_CAMERA}, so there is no left or right to compare with"
    where = "behind the model" if abs(turn) > 110 else "beside the model" if abs(turn) > 70 else "in front of the model"
    hand = "right" if turn > 0 else "left"
    low, high = around
    if side != "either" and side != hand and 5 < abs(turn) < 175:
        return False, f'"{light}" is on the {hand} as the camera sees it, needs the {side}{help_sun}'
    if not low - 0.5 <= abs(turn) <= high + 0.5:
        wanted = "behind the model" if low >= 100 else f"about {(low + high) / 2:.0f} degrees around it, seen from the camera"
        return False, f'"{light}" is {where}, {abs(turn):.0f} degrees around it, needs a place {wanted}{help_sun}'
    height = math.degrees(math.asin(max(-1.0, min(1.0, way.z))))
    if raised and not raised[0] - 0.5 <= height <= raised[1] + 0.5:
        return False, f'"{light}" is too {"low" if height < raised[0] else "high"}: it shines from {_height_words(height)}{help_sun}'
    return OK


def _height_words(height: float) -> str:
    if abs(height) < 1:
        return "level with the model"
    return f"{abs(height):.0f} degrees {'above' if height > 0 else 'below'} the middle of the model"


def _light_reaching(obj, middle: Vector) -> float:
    """How bright a white wall at `middle` would be that faces the light, where 1 is as white as it can get.

    Measured in renders of 5.2: a point light and a spot light of P watts give P / (4 * pi^2 * d^2) at d metres, an area
    light four times that straight ahead and less to the side, and a sun its strength / pi. All are linear.
    """
    data = obj.data
    color = Vector(data.color)
    if data.use_temperature:
        color = Vector(one * other for one, other in zip(color, data.temperature_color))
    power = data.energy * 2**data.exposure * color.dot(Vector((0.2126, 0.7152, 0.0722)))
    if data.type == "SUN":
        return power / math.pi
    way = middle - obj.matrix_world.translation
    if way.length < 1e-4:
        return 0.0
    if data.type == "AREA":
        ahead = max(0.0, _shines_to(obj).dot(way.normalized()))
        if not data.normalize:
            across = data.size_y if data.shape in ("RECTANGLE", "ELLIPSE") else data.size
            power *= data.size * across * (math.pi / 4 if data.shape in ("DISK", "ELLIPSE") else 1)
        return power * ahead / (math.pi**2 * way.length_squared)
    if data.type == "SPOT" and _shines_to(obj).angle(way) > data.spot_size / 2:
        return 0.0
    return power / (4 * math.pi**2 * way.length_squared)


def _points_past(obj, middle: Vector) -> float:
    """How many degrees a lamp that shines one way points past a place. A point light and a sun never do."""
    way = middle - obj.matrix_world.translation
    if obj.data.type not in ("AREA", "SPOT") or way.length < 1e-4:
        return 0.0
    return math.degrees(_shines_to(obj).angle(way))


def light_bright(context, light: str, on: str, at_least: float, at_most: float) -> Result:
    """What reaches the object from the light must be neither too little nor too much. See `_light_reaching`."""
    obj, middle, _reach, problem = _lit(context, light, on)
    if problem:
        return False, problem
    found = _light_reaching(obj, middle)
    if at_least * 0.99 <= found <= at_most * 1.01:
        return OK
    past = _points_past(obj, middle)
    if found < at_least and past > 45:
        return False, f'"{light}" points {past:.0f} degrees past the middle of "{on}", so little of its light gets there. Turn it first'
    if found <= 0:
        return False, f'No light of "{light}" reaches "{on}"'
    needs = "Strength" if obj.data.type == "SUN" else "At this distance, Power"
    better = _round_number(obj.data.energy * math.sqrt(at_least * at_most) / found)
    return False, f'"{light}" is too {"weak" if found < at_least else "strong"}. {needs} should be about {better}'


def _round_number(value: float) -> str:
    """A number with one or two digits that count: 137 becomes 140."""
    if value <= 0:
        return "0"
    step = 10 ** (math.floor(math.log10(value)) - 1)
    return _number(round(value / step) * step)


def light_weaker(context, light: str, than: str, on: str, at_least: float, at_most: float) -> Result:
    """The light that reaches the object from `light` must be a share of what reaches it from `than`."""
    obj, middle, _reach, problem = _lit(context, light, on)
    problem = problem or no_light(context, than)
    if problem:
        return False, problem
    main = _light_reaching(context.scene.objects[than], middle)
    if main <= 0:
        return False, f'No light of "{than}" reaches "{on}", so there is nothing to compare with'
    share = _light_reaching(obj, middle) / main
    if at_least * 0.99 <= share <= at_most * 1.01:
        return OK
    percent = f"{share * 100:.0f}%" if share < 10 else "more than ten times"
    limit = f"{at_most * 100:.0f}% or less" if share > at_most else f"{at_least * 100:.0f}% or more"
    return False, f'"{light}" gives "{on}" {percent} of the light of "{than}", needs {limit}'


def light_tone(context, light: str, tone: str) -> Result:
    """The color of the light must be "warm", so more red than blue, or "cold". Its Temperature counts too."""
    problem = no_light(context, light)
    if problem:
        return False, problem
    data = context.scene.objects[light].data
    color = Vector(data.color)
    if data.use_temperature:
        color = Vector(one * other for one, other in zip(color, data.temperature_color))
    red, _green, blue = color
    found = "warm" if red > 1.25 * blue else "cold" if blue > 1.15 * red else "white"
    if found == tone:
        return OK
    twin = next((obj.name for obj in context.scene.objects if obj.name != light and obj.data == data), None)
    return False, (
        f'"{light}" is {"almost white" if found == "white" else found}, needs a {tone} color'
        + (f'. It is a linked copy of "{twin}", so the two always have the same color. Delete it and add a new light' if twin else "")
    )


def only_lights(context, lights: list[str], world: float = 0.02) -> Result:
    """No other light may shine, and the world may be at most this bright.

    A lamp that is only hidden in the viewport counts, because it still shines in a render.
    """
    others = sorted(
        (obj for obj in context.scene.objects if obj.type == "LIGHT" and obj.name not in lights and obj.data.energy > 0 and not _why_not_rendered(context, obj)),
        key=lambda obj: obj.name,
    )
    if others:
        one = len(others) == 1
        shown = any(obj.visible_get(view_layer=context.view_layer) for obj in others)
        it = "it" if one else "them"
        what = (
            f". Delete {it}"
            if shown
            else f", because a hidden lamp still shines in a render. Click {it} in the Outliner and press Delete there"
        )
        return Fault(
            f"{_listed([obj.name for obj in others[:3]])} {'shines' if one else 'shine'} too{what}",
            objects_at(*others),
        )
    found = _world_brightness(context.scene.world)
    if found is None:
        return False, "The world has more than a plain color, so its light can't be measured"
    if found > world:
        return False, "The world gives light of its own, so the shadows are gray and not dark"
    return OK


def _world_brightness(world) -> float | None:
    """How much light the world gives, from 0. None when something is wired to its color or strength."""
    if world is None:
        return 0.0
    tree = world.node_tree
    output = tree and (tree.get_output_node("EEVEE") or tree.get_output_node("CYCLES"))
    if not output or not output.inputs["Surface"].is_linked:
        return 0.0
    node = output.inputs["Surface"].links[0].from_node
    if node.bl_idname != "ShaderNodeBackground" or any(socket.is_linked for socket in node.inputs if socket.name in ("Color", "Strength")):
        return None
    return node.inputs["Strength"].default_value * max(node.inputs["Color"].default_value[:3])


# The camera.


def camera_active(context, camera: str | None = None) -> Result:
    """The scene must have an active camera, the one that renders. With `camera`, it must be the one with this name."""
    active = context.scene.camera
    if active is None:
        return False, _NO_CAMERA
    if active.type != "CAMERA":
        return False, f'The scene renders through "{active.name}", which is not a camera'
    if camera and active.name != camera:
        return Fault(f'The active camera is "{active.name}", not "{camera}"', objects_at(context.scene.objects.get(camera)))
    return OK


def _active_camera(context) -> tuple:
    ok, detail = camera_active(context)
    if not ok:
        return None, detail
    camera = context.scene.camera
    if min(map(abs, camera.matrix_world.to_scale())) < 1e-6:
        return None, f'"{camera.name}" is flat, because a Scale is 0. Set it to 1'
    return camera, ""


def camera_lens(context, at_least: float, at_most: float) -> Result:
    """The active camera must be a perspective one, with a Focal Length in millimeters within these limits."""
    camera, problem = _active_camera(context)
    if problem:
        return False, problem
    data = camera.data
    if data.type != "PERSP":
        return False, f"The Type of the lens is {data.bl_rna.properties['type'].enum_items[data.type].name}, needs Perspective"
    # A lens draws the same picture on a sensor half as wide as one twice as long does.
    lens = data.lens * 36 / (data.sensor_height if data.sensor_fit == "VERTICAL" else data.sensor_width)
    if at_least - 0.05 <= lens <= at_most + 0.05:
        return OK
    return False, f"Focal Length is {_number(data.lens)} mm, needs {_number(at_least)} to {_number(at_most)} mm"


def _on_picture(context, camera, obj) -> tuple[Vector, Vector] | None:
    """The lowest corner and the size of an object on the picture, where 0 to 1 is the picture. None when part of it is behind the camera."""
    scene = context.scene
    # The corners of the picture, one unit in front of a lens or on the plane of an orthographic camera.
    corners = camera.data.view_frame(scene=scene)
    left, right = min(corner.x for corner in corners), max(corner.x for corner in corners)
    low, top = min(corner.y for corner in corners), max(corner.y for corner in corners)
    depth = -corners[0].z
    to_camera = camera.matrix_world.normalized().inverted() @ obj.matrix_world
    points = []
    # As it is shown, also in Edit Mode and with a Mirror that is not applied.
    with _open_shown(context, obj.name) as (_obj, bm, failure):
        places = [vert.co.copy() for vert in bm.verts] if not failure else [Vector(co) for co in obj.bound_box]
    for co in places:
        place = to_camera @ co
        if place.z >= -1e-4:
            return None
        scale = depth / -place.z if camera.data.type == "PERSP" else 1.0
        points.append(Vector(((place.x * scale - left) / (right - left), (place.y * scale - low) / (top - low))))
    if not points:
        return None
    first = Vector(min(point[axis] for point in points) for axis in range(2))
    last = Vector(max(point[axis] for point in points) for axis in range(2))
    return first, last - first


def camera_frames(context, name: str, fills: list[float], off_center: float = 0.15) -> Result:
    """The whole object must be on the picture of the active camera, large enough and near the middle.

    `fills` is the least and the most of the height or the width that the object may take up, whichever is more.
    `off_center` is how far its middle may be from the middle of the picture, as a share of that.
    """
    camera, problem = _active_camera(context)
    problem = problem or not_a_mesh(context, name) or _why_not_rendered(context, context.scene.objects[name])
    if problem:
        return False, problem
    found = _on_picture(context, camera, context.scene.objects[name])
    if found is None:
        return False, f'The camera does not look at "{name}": it is behind the camera or around it'
    low, size = found
    high = low + size
    if min(high) < 0 or max(low) > 1:
        return False, f'"{name}" is not on the picture'
    if min(low) < -0.002 or max(high) > 1.002:
        return False, f'"{name}" is cut off at the edge of the picture'
    share = max(size)
    if not fills[0] - 0.005 <= share <= fills[1] + 0.005:
        return False, (
            f'"{name}" fills {share * 100:.0f}% of the picture, needs {fills[0] * 100:.0f}% to {fills[1] * 100:.0f}%. '
            f"Move the camera {'closer' if share < fills[0] else 'back'}"
        )
    off = low + size / 2 - Vector((0.5, 0.5))
    if max(abs(off.x), abs(off.y)) > off_center + 0.005:
        side = ("right" if off.x > 0 else "left") if abs(off.x) >= abs(off.y) else ("top" if off.y > 0 else "bottom")
        return False, f'"{name}" is too far to the {side} of the picture'
    return OK


def camera_raised(context, name: str, at_least: float, at_most: float) -> Result:
    """The camera must look at the object from this high, as an angle in degrees over its middle. Below 0 is from below."""
    camera, problem = _active_camera(context)
    problem = problem or not_a_mesh(context, name)
    if problem:
        return False, problem
    middle, _reach = _middle_of(context.scene.objects[name])
    way = camera.matrix_world.translation - middle
    if way.length < 1e-4:
        return False, f'The camera is inside "{name}"'
    height = math.degrees(math.asin(max(-1.0, min(1.0, way.z / way.length))))
    if at_least - 0.5 <= height <= at_most + 0.5:
        return OK
    return False, f"The camera is too {'low' if height < at_least else 'high'}: it looks from {_height_words(height)}"


def camera_focus(context, name: str, f_stop: float) -> Result:
    """Depth of Field must be on and sharp at the object, with an F-Stop of at most `f_stop`.

    It may focus on another object that is as far away, such as an empty in the middle of this one.
    """
    camera, problem = _active_camera(context)
    problem = problem or not_a_mesh(context, name)
    if problem:
        return False, problem
    focus = camera.data.dof
    if not focus.use_dof:
        return False, "Depth of Field is off, so everything is sharp"
    middle, reach = _middle_of(context.scene.objects[name])
    to_camera = camera.matrix_world.normalized().inverted()
    ahead = -(to_camera @ middle).z
    if focus.focus_object is not None:
        # An empty that stands in the object is as good as the object itself.
        sharp = -(to_camera @ focus.focus_object.matrix_world.translation).z
        if focus.focus_object != context.scene.objects[name] and abs(sharp - ahead) > reach:
            return False, f'The camera focuses on "{focus.focus_object.name}", not on "{name}"'
    else:
        if abs(focus.focus_distance - ahead) > reach:
            return False, f'The camera is sharp at {_number(focus.focus_distance)} m, and "{name}" is {ahead:.1f} m away'
    if focus.aperture_fstop > f_stop + 0.005:
        return False, f"F-Stop is {_number(focus.aperture_fstop)}, needs {_number(f_stop)} or less for a soft background"
    return OK


# The render.

_ENGINES = {"BLENDER_EEVEE": "EEVEE", "CYCLES": "Cycles", "BLENDER_WORKBENCH": "Workbench"}


def render_engine(context, engine: str) -> Result:
    """The scene must render with this engine: "CYCLES" or "BLENDER_EEVEE"."""
    found = context.scene.render.engine
    if found == engine:
        return OK
    return False, f"Render Engine is {_ENGINES.get(found, found)}, needs {_ENGINES[engine]}"


def render_samples(context, at_least: int, at_most: int) -> Result:
    """The samples for the render, of the engine that is chosen, must be within these limits. Not those of the viewport."""
    scene = context.scene
    if scene.render.engine == "CYCLES":
        found, what = scene.cycles.samples, "Max Samples"
    elif scene.render.engine == "BLENDER_EEVEE":
        found, what = scene.eevee.taa_render_samples, "Samples"
    else:
        return False, f"{_ENGINES.get(scene.render.engine, scene.render.engine)} has no samples to set. Choose EEVEE or Cycles"
    if at_least <= found <= at_most:
        return OK
    return False, f"{what} under Render is {found}, needs {at_least} to {at_most}"


def render_denoised(context) -> Result:
    """Cycles must take the noise out of the render."""
    if context.scene.render.engine != "CYCLES":
        return False, "Only Cycles has this setting, and the render engine is another one"
    return OK if context.scene.cycles.use_denoising else (False, "Denoise under Render is off, so grains stay in the picture")


def render_size(context, width: int, height: int) -> Result:
    """The render must have this size in pixels, with the percentage counted in."""
    render = context.scene.render
    if (render.resolution_x, render.resolution_y) != (width, height):
        return False, f"Resolution is {render.resolution_x} x {render.resolution_y}, needs {width} x {height}"
    if render.resolution_percentage != 100:
        return False, f"The percentage under Resolution is {render.resolution_percentage}%, so the picture is smaller. Set it to 100%"
    return OK


def render_transparent(context, on: bool = True) -> Result:
    """Transparent, under Film, must be on, or off."""
    if context.scene.render.film_transparent == on:
        return OK
    return False, f"Transparent under Film is {'off' if on else 'on'}, needs {'on' if on else 'off'}"


def picture_saved(context, width: int, height: int, transparent: bool = False) -> Result:
    """A .png of this size must be in the folder of the open file. Its name does not matter.

    Only the first bytes of each file are read, which hold the size. With `transparent` the file must be able to
    hold see-through points.
    """
    path = context.blend_data.filepath
    if not path:
        return False, _NEVER_SAVED
    folder = os.path.dirname(path)
    others = []
    try:
        files = sorted(os.listdir(folder))
    except OSError:
        return False, f'The folder "{os.path.basename(folder) or folder}" of this file is not there any more. Save the file again'
    for file in files:
        size = _png_size(os.path.join(folder, file)) if file.casefold().endswith(".png") else None
        if size is None:
            continue
        if size[:2] != (width, height):
            others.append(f'"{file}" is {size[0]} x {size[1]}, needs {width} x {height}')
        elif transparent and not size[2]:
            others.append(f'"{file}" has no transparency. Save it with Color set to RGBA')
        else:
            return OK
    if others:
        return False, others[0]
    return False, f'There is no .png in the folder "{os.path.basename(folder) or folder}", where the open file is'


def _png_size(path: str) -> tuple[int, int, bool] | None:
    """The width and the height of a .png and whether it has an alpha channel, or None when it is no .png."""
    try:
        with open(path, "rb") as file:
            start = file.read(26)
    except OSError:
        return None
    if len(start) < 26 or start[:8] != b"\x89PNG\r\n\x1a\n" or start[12:16] != b"IHDR":
        return None
    return int.from_bytes(start[16:20]), int.from_bytes(start[20:24]), start[25] in (4, 6)


RULES |= {
    "light_exists": light_exists,
    "light_aimed": light_aimed,
    "light_from": light_from,
    "light_bright": light_bright,
    "light_weaker": light_weaker,
    "light_tone": light_tone,
    "only_lights": only_lights,
    "camera_active": camera_active,
    "camera_lens": camera_lens,
    "camera_frames": camera_frames,
    "camera_raised": camera_raised,
    "camera_focus": camera_focus,
    "render_engine": render_engine,
    "render_samples": render_samples,
    "render_denoised": render_denoised,
    "render_size": render_size,
    "render_transparent": render_transparent,
    "picture_saved": picture_saved,
}


def camera_clear(context, name: str) -> Result:
    """Nothing may stand between the active camera and the object, as a crate or the floor would.

    A line goes from the camera to the middle of each face that is turned to it. Parts of the object that hide
    others don't count, and a few faces may be covered. What counts is the render: a thing that is hidden in the
    viewport still comes out in it, and one that is off in the render does not.
    """
    camera, problem = _active_camera(context)
    if problem:
        return False, problem
    with _open_mesh(context, name) as (obj, bm, failure):
        if failure:
            return failure
        eye = camera.matrix_world.translation
        normals = obj.matrix_world.to_3x3().inverted_safe().transposed()
        flip = -1 if obj.matrix_world.determinant() < 0 else 1
        places = [obj.matrix_world @ face.calc_center_median() for face in bm.faces if flip * (normals @ face.normal).dot(eye - obj.matrix_world @ face.calc_center_median()) > 0]
    if not places:
        return False, f'The camera does not see "{name}"'
    depsgraph = context.evaluated_depsgraph_get()
    # What a line passes through: nothing of it comes out in the render.
    unseen = {other.name for other in context.scene.objects if not other.visible_camera or _why_not_rendered(context, other)}
    closed = []
    for other in context.scene.objects:
        if other.type == "MESH" and other.name != name and other.name not in unseen and not other.visible_get(view_layer=context.view_layer):
            with _open_mesh(context, other.name) as (_other, mesh, failure):
                if not failure:
                    mesh.verts.index_update()
                    closed.append((other.name, _world_tree(other, mesh)[0]))

    def first_on(way: Vector, reach: float) -> str:
        """The name of the first thing on a line from the camera that comes out in the render, or ""."""
        start = 0.0
        while start < reach:
            hit, at, _normal, _index, other, _matrix = context.scene.ray_cast(depsgraph, eye + way * start, way, distance=reach - start)
            if not hit:
                break
            if other.name not in unseen:
                return other.name
            start = max((at - eye).dot(way), start) + 1e-4
        return ""

    hidden, covered = 0, {}
    for place in places:
        way, reach = (place - eye).normalized(), (place - eye).length - 1e-3
        front = first_on(way, reach)
        if front in ("", name):
            front = next((other for other, tree in closed if tree.ray_cast(eye, way, reach)[0] is not None), front)
        if front not in ("", name):
            hidden += 1
            covered[front] = covered.get(front, 0) + 1
    if hidden <= 0.25 * len(places):
        return OK
    front = max(covered, key=covered.get)
    but = ". It is hidden in the viewport, but it still comes out in the render" if front in dict(closed) else ""
    return Fault(f'"{front}" is in front of "{name}" as the camera sees it{but}', objects_at(context.scene.objects.get(front)))


def hidden_in_render(context, name: str, or_gone: bool = False) -> Result:
    """The object must be there, and must not come out in a render. With `or_gone` it may also be deleted.

    An object that the camera does not see, or that cuts a hole in the picture, does not come out either: Camera
    and Holdout, in the panel Visibility of its Object tab.
    """
    if or_gone and name not in context.scene.objects:
        return OK
    problem = not_a_mesh(context, name)
    if problem:
        return False, problem
    obj = context.scene.objects[name]
    if not obj.visible_camera or obj.is_holdout or _why_not_rendered(context, obj):
        return OK
    return False, f'"{name}" comes out in the render'


RULES |= {"camera_clear": camera_clear, "hidden_in_render": hidden_in_render}


# Rules for level 5: a sculpted form, and the character that is built from it.

# The way to look at a model: where the eye is, and which way is to the right as it sees the model.
_LOOKS = {
    "front": (Vector((0, -1, 0)), Vector((1, 0, 0))),
    "back": (Vector((0, 1, 0)), Vector((-1, 0, 0))),
    "right": (Vector((1, 0, 0)), Vector((0, 1, 0))),
    "left": (Vector((-1, 0, 0)), Vector((0, -1, 0))),
}


@kept
def _world_tree(obj, bm) -> tuple[BVHTree, Vector, Vector]:
    """The surface of a mesh in the world, with the lowest and the highest corner of its box."""
    mesh, points = arrays.of(bm), arrays.world(obj, bm)
    return _tree_of(points, mesh.corners, mesh.count), *_world_box(obj, bm)


def _world_box(obj, bm) -> tuple[Vector, Vector]:
    """The lowest and the highest corner of the box around a mesh in the world."""
    points = arrays.world(obj, bm)
    return Vector(points.min(axis=0)), Vector(points.max(axis=0))


def _middle_across(obj, low: Vector, high: Vector) -> Vector:
    """The middle of a model from left to right and from front to back.

    It is the origin, where Symmetry and Mirror have their mirror. The middle of the box moves when one ear is missing.
    An origin far from there is not in the model at all: it was moved, or the location was applied. Then the box counts.
    """
    middle = obj.matrix_world.translation.copy()
    for axis in range(2):
        center = (low[axis] + high[axis]) / 2
        if abs(middle[axis] - center) > (high[axis] - low[axis]) / 4:
            middle[axis] = center
    return middle


def relief(context, name: str, kind: str, across: list[float], up: list[float], by: float, reach: float = 0.15, look: str = "front") -> Result:
    """Somewhere in a part of the model there must be a bump or a dent.

    `look` is the side it is seen from: "front", "back", "right" or "left". `across` is measured from the middle of
    the object and `up` from its lowest point, both in shares of its height. A bump rises over the places `reach` to
    its left and right. A dent lies under the places `reach` above and below it, so a ball has no dent anywhere.
    `by` is how far, as a share of the height too.
    """
    with _open_shown(context, name) as (obj, bm, failure):
        if failure:
            return failure
        bm.verts.index_update()
        tree, low, high = _world_tree(obj, bm)
    height = high.z - low.z
    if height < 1e-6:
        return False, f'"{name}" is flat'
    eye, right = _LOOKS[look]
    middle = _middle_across(obj, low, high)

    def depth(over, above) -> float | None:
        """How far toward the eye the surface lies there, or None beside the model."""
        start = Vector((middle.x, middle.y, low.z + above * height)) + right * over * height + eye * 10 * (high - low).length
        place, _normal, _index, _distance = tree.ray_cast(start, -eye)
        return None if place is None else (place - middle).dot(eye) / height

    best = None
    for column in range(13):
        for row in range(13):
            over, above = (low_ + (high_ - low_) * step / 12 for (low_, high_), step in ((across, column), (up, row)))
            steps = ((reach, 0), (-reach, 0)) if kind == "bump" else ((0, reach), (0, -reach))
            here, *around = [depth(over + one, above + two) for one, two in ((0, 0), *steps)]
            if here is None or None in around:
                continue
            found = here - sum(around) / 2 if kind == "bump" else sum(around) / 2 - here
            best = found if best is None else max(best, found)
    if best is None:
        return False, f'"{name}" has no surface there'
    if best >= by - 0.0005:
        return OK
    found = "nothing sticks out" if kind == "bump" else "nothing is pressed in"
    if best > 0.2 * by:
        what = "sticks out" if kind == "bump" else "is pressed in"
        found = f"it {what} by {_percent(best)} of the height"
    return Fault(f"From the {look}, {found} there, needs {_percent(by)}", _part_seen(context, name, across, up, look))


def _part_seen(context, name: str, across: list[float], up: list[float], look: str) -> Place | None:
    """The faces that are seen in a part of the model from one side. See `relief` for the numbers."""
    with _open_shown(context, name) as (obj, bm, failure):
        if failure:
            return None
        bm.verts.index_update()
        tree, low, high = _world_tree(obj, bm)
        eye, right = _LOOKS[look]
        middle, height = _middle_across(obj, low, high), high.z - low.z
        far = eye * 10 * (high - low).length

        def seen(over: float, above: float) -> int | None:
            place = Vector((middle.x, middle.y, low.z + above * height)) + right * over * height
            return tree.ray_cast(place + far, -eye)[2]

        # The large faces that reach into this part, and the small ones whose middle is in it.
        steps = [step / 12 for step in range(13)]
        found = {seen(across[0] + (across[1] - across[0]) * one, up[0] + (up[1] - up[0]) * two) for one in steps for two in steps}
        centers = arrays.moved(obj.matrix_world, arrays.middles(bm)).astype(float)
        over, above = (centers - middle) @ right / height, (centers[:, 2] - low.z) / height
        there = numpy.flatnonzero((across[0] <= over) & (over <= across[1]) & (up[0] <= above) & (above <= up[1]))
        found |= {number for number in there.tolist() if seen(over[number], above[number]) == number}
        return mesh_at(obj, bm, arrays.picked(bm.faces, sorted(found - {None})), shown=True)


def _percent(share: float) -> str:
    return f"{100 * share:.0f}%" if share >= 0.095 else f"{100 * share:.1f}%"


def symmetric(context, name: str, within: float = 0.01, share: float = 0.98) -> Result:
    """The left half must be a mirror image of the right half, across the X axis of the object.

    The mirror is at the origin, or in the middle of the mesh when the origin is somewhere else. `within` is how far
    apart the two sides may be, as a share of the largest size. `share` of the points must fit.
    """
    with _open_shown(context, name) as (obj, bm, failure):
        if failure:
            return failure
        mesh = arrays.of(bm)
        tree = BVHTree.FromBMesh(bm)
        low, high = mesh.points.min(axis=0).tolist(), mesh.points.max(axis=0).tolist()
        far = within * max(end - start for start, end in zip(low, high))
        # To look no further than needed is many times as fast.
        reach = far * 1.001 + 1e-9

        def alone(ends: float) -> list[int]:
            """The points that have no partner when both ends of the model add up to this along X."""
            mirrored = mesh.points.astype(float) * (-1, 1, 1) + (ends, 0, 0)
            left = numpy.flatnonzero(~arrays.surely_near(mirrored, mesh.points[mesh.used], far))
            found = ((number, tree.find_nearest(point, reach)[3]) for number, point in zip(left.tolist(), mirrored[left].tolist()))
            return [number for number, distance in found if distance is None or distance > far]

        off = alone(0)
        if len(off) > (1 - share) * len(mesh.points):
            off = min(off, alone(low[0] + high[0]), key=len)
        if len(off) <= (1 - share) * len(mesh.points):
            return OK
        return Fault(
            f"{100 * len(off) / len(mesh.points):.0f}% of the points have no partner on the other side",
            mesh_at(obj, bm, arrays.picked(bm.verts, off), shown=True),
        )


def proportion(context, name: str, of: str, to: str, at_least: float, at_most: float) -> Result:
    """One size of the object divided by another must be within these limits. `of` and `to` are "x", "y" or "z"."""
    with _open_shown(context, name) as (obj, bm, failure):
        if failure:
            return failure
        low, high = _world_box(obj, bm)
    words = {"x": "wide", "y": "deep", "z": "high"}
    one, other = ((high - low)["xyz".index(axis)] for axis in (of, to))
    if other < 1e-6:
        return False, f'"{name}" is flat'
    found = one / other
    if at_least - 0.005 <= found <= at_most + 0.005:
        return OK
    return False, f"It is {found:.2f} times as {words[of]} as it is {words[to]}, needs {at_least:g} to {at_most:g}"


RULES |= {"relief": relief, "symmetric": symmetric, "proportion": proportion}


def even_faces(context, name: str, size: float) -> Result:
    """The faces must be small and all of about one size, as Remesh leaves them.

    `size` is how long an edge in the middle of the list may be, as a share of the largest size of the object. One edge
    in ten may be longer than twice that middle one.
    """
    with _open_mesh(context, name) as (obj, bm, failure):
        if failure:
            return failure
        one, other = arrays.edges(bm).T
        places = arrays.of(bm).points
        length = numpy.linalg.norm(arrays.moved(obj.matrix_world.to_3x3(), places[other] - places[one]).astype(float), axis=1)
        lengths = numpy.sort(length).tolist()
        middle, long = lengths[len(lengths) // 2], lengths[len(lengths) * 9 // 10]
        place = mesh_at(obj, bm, arrays.picked(bm.edges, length > 2 * middle)) if long > 2 * middle else None
        low, high = _world_box(obj, bm)
    largest = max(high - low)
    if largest < 1e-6 or middle < 1e-9:
        return False, f'"{name}" has faces without a size'
    if middle > size * largest * 1.02:
        return False, f"An edge is {_percent(middle / largest)} of the whole length, needs at most {_percent(size)}"
    if long > 2 * middle:
        return Fault("Some faces are much larger than the others", place)
    return OK


RULES |= {"even_faces": even_faces}


def _side_by_side(cuts: list, way: Vector, gap: float) -> list:
    """Where the pieces of a level cut begin and end along `way`. Pieces that are less than `gap` apart are one."""
    parts = []
    for start, end in sorted((min(along), max(along)) for along in ([point.dot(way) for point in cut] for cut in cuts)):
        if parts and start <= parts[-1][1] + gap:
            parts[-1][1] = max(parts[-1][1], end)
        else:
            parts.append([start, end])
    return parts


def parts_at(context, name: str, up: float, count: int, at_least: float = 0.0, at_most: float = 10.0) -> Result:
    """Cut level at `up`, a share of its height, the object must be `count` parts side by side, seen from the front.

    So a body is two parts at its shins and three at its waist, where an arm hangs on each side. The widest part must
    be `at_least` to `at_most` wide, as shares of the height. A gap of less than half a percent of the height is none.
    """
    with _open_shown(context, name) as (obj, bm, failure):
        if failure:
            return failure
        mesh, points = arrays.of(bm), arrays.world(obj, bm)
        lowest, highest = float(points[:, 2].min()), float(points[:, 2].max())
        height = highest - lowest
        if height < 1e-6:
            return False, f'"{name}" is flat'
        # A little off a round share, so that the cut goes through no level row of points.
        level = lowest + (up + 1e-5) * height
        over = numpy.add.reduceat(points[mesh.corners, 2].astype(float) > level, mesh.first, dtype=int)
        there = numpy.flatnonzero((over > 0) & (over < mesh.count))
        cuts = []
        for start, size in zip(mesh.first[there].tolist(), mesh.count[there].tolist()):
            corners = [Vector(point) for point in points[mesh.corners[start : start + size]].tolist()]
            cuts.append([a.lerp(b, (level - a.z) / (b.z - a.z)) for a, b in zip(corners, corners[1:] + corners[:1]) if (a.z > level) != (b.z > level)])
        place = mesh_at(obj, bm, arrays.picked(bm.faces, there), shown=True)
    parts = _side_by_side(cuts, Vector((1, 0, 0)), 0.005 * height)
    where = "Just above the floor" if up < 0.06 else f"At {100 * up:.0f}% of its height"
    if len(parts) != count:
        ways = [Vector((math.cos(turn), math.sin(turn), 0)) for turn in (math.radians(15 * step) for step in range(1, 12))]
        if len(parts) < count and any(len(_side_by_side(cuts, way, 0.005 * height)) == count for way in ways):
            return Fault(
                f'"{name}" does not look to the front, so from there its parts hide each other. Press Numpad 1, then R and Z, and turn it until it looks at you',
                objects_at(context.scene.objects[name]),
            )
        if not parts:
            return Fault(f"{where} there is nothing of it, needs {count} part{'' if count == 1 else 's'}", place)
        return Fault(f"{where} it is {len(parts)} part{'' if len(parts) == 1 else 's'} wide, seen from the front, needs {count} side by side", place)
    widest = max(end - start for start, end in parts) / height
    if at_least - 0.002 <= widest <= at_most + 0.002:
        return OK
    needed = f"at least {_percent(at_least)}" if widest < at_least else f"at most {_percent(at_most)}"
    return Fault(f"{where} the widest part is {_percent(widest)} of the height, needs {needed}", place)


RULES |= {"parts_at": parts_at}


def only_quads(context, name: str) -> Result:
    """Every face must have four corners, as a mesh that bends needs it."""
    with _open_mesh(context, name) as (obj, bm, failure):
        if failure:
            return failure
        wrong = [face for face in bm.faces if len(face.verts) != 4]
        three = sum(len(face.verts) == 3 for face in wrong)
        place = mesh_at(obj, bm, wrong)
    if not wrong:
        return OK
    if three == len(wrong):
        return Fault(f"{three} face{'' if three == 1 else 's'} {'is a triangle' if three == 1 else 'are triangles'}, needs only faces with 4 corners", place)
    return Fault(f"{len(wrong)} face{' does' if len(wrong) == 1 else 's do'} not have 4 corners", place)


def hugs(context, name: str, target: str, within: float, covers: float) -> Result:
    """A light mesh must lie on a sculpt, and go around most of it.

    Each of its points may be `within` meters off the surface of `target`. At least the share `covers` of the points of
    `target` must have the light mesh within twice that.
    """
    with _open_shown(context, name) as (obj, bm, failure):
        if failure:
            return failure
        with _open_shown(context, target) as (under, sculpt, problem):
            if problem:
                return problem
            sculpt.verts.index_update()
            bm.verts.index_update()
            skin, _low, _high = _world_tree(under, sculpt)
            light, _low, _high = _world_tree(obj, bm)
            off = {vert: skin.find_nearest(obj.matrix_world @ vert.co)[3] for vert in bm.verts}
            clay = arrays.world(under, sculpt).tolist()
        far = max(off.values())
        place = mesh_at(obj, bm, [vert for vert, distance in off.items() if distance > within + 1e-5], shown=True)
    if far > within + 1e-5:
        return Fault(f'A point is {far:.3f} m away from the surface of "{target}", needs at most {within:g} m', place)
    # Enough of them to know, and not all of a sculpt with a million.
    some = clay[:: max(1, len(clay) // 2000)]
    near = sum(1 for point in some if light.find_nearest(point)[3] <= 2 * within) / len(some)
    if near < covers:
        return False, f'It covers {100 * near:.0f}% of "{target}", needs {100 * covers:.0f}%'
    return OK


def faces_off(context, name: str, target: str) -> Result:
    """The faces of a light mesh must look the same way as the sculpt under them.

    A tube that is open at both ends has no inside of its own, so `faces_outward` can't judge it. The sculpt can.
    """
    with _open_shown(context, name) as (obj, bm, failure):
        if failure:
            return failure
        with _open_shown(context, target) as (under, sculpt, problem):
            if problem:
                return problem
            if not bm.faces:
                return False, f'"{name}" has no faces'
            skin, _low, _high = _world_tree(under, sculpt)
            turn = obj.matrix_world.inverted_safe().transposed().to_3x3()
            # A negative scale turns the corners of the sculpt round, and with them the side its faces look to.
            sign = -1 if under.matrix_world.determinant() < 0 else 1
            inward = []
            for face in bm.faces:
                normal = skin.find_nearest(obj.matrix_world @ face.calc_center_median())[1]
                if sign * (turn @ face.normal).dot(normal) < 0:
                    inward.append(face)
            wrong, total = len(inward), len(bm.faces)
            place = mesh_at(obj, bm, inward, shown=True)
    if wrong == 0:
        return OK
    if wrong == total:
        return Fault(f'All faces look into "{target}", so the mesh is inside out', place)
    return Fault(f'{wrong} face{"" if wrong == 1 else "s"} look{"s" if wrong == 1 else ""} into "{target}", with the back to the outside', place)


def rings_between(context, name: str, low: float, high: float, count: int) -> Result:
    """Between two heights, as shares of its own height, an upright tube must have at least `count` rings of points."""
    with _open_mesh(context, name) as (obj, bm, failure):
        if failure:
            return failure
        mesh, levels = arrays.of(bm), arrays.world(obj, bm)[:, 2].astype(float)
        lowest, highest = float(levels[mesh.used].min()), float(levels[mesh.used].max())
        height = highest - lowest
        start, middle, end = (lowest + share * height for share in (low, (low + high) / 2 + 1e-5, high))
        # Two triangles are one side of the tube.
        bottom, top = (pick.reduceat(levels[mesh.corners], mesh.first) for pick in (numpy.minimum, numpy.maximum))
        sides = float((mesh.count[(top > middle) & (bottom <= middle)] - 2).sum()) / 2
        found = int((mesh.used & (start <= levels) & (levels <= end)).sum())
        place = mesh_at(obj, bm, arrays.picked(bm.faces, (bottom < end) & (top > start)))
    if sides == 0:
        return False, f'"{name}" is flat'
    rings = round(found / sides)
    if rings >= count:
        return OK
    return Fault(
        f"There {'is' if rings == 1 else 'are'} {rings} ring{'' if rings == 1 else 's'} between {100 * low:.0f}% and {100 * high:.0f}% of its height, needs {count}",
        place,
    )


def faces_between(context, name: str, at_least: int, at_most: int) -> Result:
    """The mesh must have a number of faces within these limits: a light mesh, and not a box."""
    with _open_mesh(context, name) as (_obj, bm, failure):
        if failure:
            return failure
        found = len(bm.faces)
    if at_least <= found <= at_most:
        return OK
    return False, f"It has {found} face{'' if found == 1 else 's'}, needs {at_least} to {at_most}"


def rings_round(context, name: str, across: list[float], up: list[float], count: int) -> Result:
    """Seen from the front, closed rings of faces must run around a place, as they do around an eye or a mouth.

    `across` is measured from the middle of the object and `up` from its lowest point, in shares of its height. What
    lies in the rings may be one face or a row of them. A plain grid has no such ring: there the four faces beside a
    face do not touch each other along an edge.
    """
    with _open_mesh(context, name) as (obj, bm, failure):
        if failure:
            return failure
        bm.verts.index_update()
        bm.faces.ensure_lookup_table()
        tree, low, high = _world_tree(obj, bm)
        height = high.z - low.z
        if height < 1e-6:
            return False, f'"{name}" is flat'
        middle = _middle_across(obj, low, high).x
        found = set()
        for one in range(5):
            for two in range(5):
                x = middle + height * (across[0] + (across[1] - across[0]) * one / 4)
                z = low.z + height * (up[0] + (up[1] - up[0]) * two / 4)
                hit = tree.ray_cast(Vector((x, low.y - 1, z)), Vector((0, 1, 0)))
                if hit[2] is not None:
                    # A closed mouth is a thin slit, so a ray can miss it. The faces beside the one it hits count too.
                    found |= {bm.faces[hit[2]], *(face for edge in bm.faces[hit[2]].edges for face in edge.link_faces)}
        best = max((_rings(row) for face in found for row in _rows(face)), default=0)
        place = mesh_at(obj, bm, found)
    if best >= count:
        return OK
    return Fault(f"There {'is' if best == 1 else 'are'} {best} closed ring{'' if best == 1 else 's'} of faces there, needs {count}", place)


def _rows(face):
    """The face alone, and every row of up to eight faces that it is in, both ways."""
    yield {face}
    if len(face.verts) != 4:
        return
    for start in range(2):
        ways = []
        for loop in (face.loops[start], face.loops[start + 2]):
            way, at = [], loop
            while len(way) < 7 and len(at.edge.link_loops) == 2:
                other = at.link_loop_radial_next
                if len(other.face.verts) != 4 or other.face is face or other.face in way:
                    break
                way.append(other.face)
                at = other.link_loop_next.link_loop_next
            ways.append(way)
        for left in range(len(ways[0]) + 1):
            for right in range(len(ways[1]) + 1):
                if 0 < left + right < 8:
                    yield {face, *ways[0][:left], *ways[1][:right]}


def _rings(inside: set) -> int:
    """How many closed rings of faces with four corners lie around these faces, one around the other."""
    inside, rings = set(inside), 0
    while rings < 10:
        rim = [edge for face in inside for edge in face.edges if sum(other in inside for other in edge.link_faces) == 1]
        beside = {face for edge in rim for face in edge.link_faces if face not in inside}
        touching = {face for edge in rim for vert in edge.verts for face in vert.link_faces if face not in inside}
        # In a ring, each face has one side on the rim, and there are as many as the rim has sides.
        if beside != touching or len(beside) != len(set(rim)) or any(len(face.verts) != 4 for face in beside):
            break
        inside |= beside
        rings += 1
    return rings


def _triangles(bm) -> int:
    return sum(len(face.verts) - 2 for face in bm.faces)


def triangles_at_most(context, name: str, count: int) -> Result:
    """A graphics card draws triangles, so a budget counts them: a face with 4 corners is two. Modifiers count too."""
    with _open_shown(context, name) as (_obj, bm, failure):
        if failure:
            return failure
        found = _triangles(bm)
    if found <= count:
        return OK
    return False, f"It has {found} triangles, needs at most {count}"


RULES |= {"triangles_at_most": triangles_at_most, "rings_round": rings_round, "faces_between": faces_between, "only_quads": only_quads, "faces_off": faces_off, "hugs": hugs, "rings_between": rings_between}
