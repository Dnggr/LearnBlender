"""Check rules. Each one looks at the scene and says whether the exercise is right.

Rules only read. They never call an operator, switch mode or write to an object.
"""

import math
from collections.abc import Callable
from contextlib import contextmanager

import bmesh
from mathutils import Vector

# (ok, detail). detail is "" when ok, else one sentence for the user.
Result = tuple[bool, str]

OK: Result = (True, "")


def object_exists(context, name: str) -> Result:
    if context.scene.objects.get(name) is None:
        return False, f'No object named "{name}" in this scene'
    return OK


def scale_applied(context, name: str, tolerance: float = 0.001) -> Result:
    with _open_mesh(context, name) as (obj, _bm, failure):
        if failure:
            return failure
        if all(abs(axis - 1.0) <= tolerance for axis in obj.scale):
            return OK
        x, y, z = obj.scale
        return False, (
            f"Scale is ({x:.3f}, {y:.3f}, {z:.3f}). Apply it with Ctrl+A > Scale"
        )


def no_ngons(context, name: str) -> Result:
    with _open_mesh(context, name) as (_obj, bm, failure):
        if failure:
            return failure
        ngons = sum(len(face.verts) > 4 for face in bm.faces)
        if ngons == 0:
            return OK
        faces = "1 face has" if ngons == 1 else f"{ngons} faces have"
        return False, f"{faces} more than 4 sides"


def ground_contacts(context, name: str, count: int, tolerance: float = 0.01) -> Result:
    """Count the separate places the object rests on.

    The floor is the object's own lowest point, so a table that was moved or
    lifted off the grid still passes. Vertices without a face are ignored: they
    are easy to leave behind and can't be seen on the finished model.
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
            return OK
        places = "1 place" if found == 1 else f"{found} places"
        return False, f"Rests on {places}, needs {count}"


def top_coverage(context, name: str, at_most: float, tolerance: float = 0.01) -> Result:
    """Limit how much of the object, seen from above, is at its highest level.

    A flat table top is all at one height, so it covers 100%. With a backrest,
    only the backrest's upper side is at the highest level. Like
    ground_contacts, this ignores vertices without a face.

    The limit has a slack of 0.1%, so rounding errors, which change when the
    object is rotated, can't decide a shape that is exactly at the limit.
    """
    with _open_mesh(context, name) as (obj, bm, failure):
        if failure:
            return failure
        matrix = obj.matrix_world
        mirrored = matrix.determinant() < 0  # this turns the corner order round
        faces = [[matrix @ vert.co for vert in face.verts] for face in bm.faces]
        highest = max(corner.z for corners in faces for corner in corners)
        total = top = 0.0
        for corners in faces:
            normal = _area_normal(corners)
            area = normal.length
            up = -normal.z if mirrored else normal.z
            if up <= 0.5 * area:
                continue
            total += area
            if all(highest - corner.z <= tolerance for corner in corners):
                top += area
        if total == 0:
            return False, f'"{name}" has no faces that point up'
        if top / total <= at_most + 0.001:
            return OK
        # Rounded up and down, so the first number is always the larger one. The
        # 0.01 keeps a rounding error from turning 25% into 26%, or 29% into 28%.
        covered = math.ceil(100 * top / total - 0.01)
        limit = math.floor(100 * at_most + 0.01)
        return False, (
            f"The highest part covers {covered}% of the object seen from above, "
            f"needs {limit}% or less"
        )


def top_parts(
    context, name: str, count: int, min_height: float = 0.0, tolerance: float = 0.01
) -> Result:
    """Count the separate parts that reach the object's highest level.

    Four equal battlements on a wall are 4, and a flat top is 1. A part that is
    lower than the highest one does not count. The opposite of ground_contacts.

    With `min_height` the parts must also rise that many metres above the next
    level that faces up. Lines cut round a part add no such level.
    """
    with _open_mesh(context, name) as (obj, bm, failure):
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


RULES: dict[str, Callable[..., Result]] = {
    "object_exists": object_exists,
    "scale_applied": scale_applied,
    "no_ngons": no_ngons,
    "ground_contacts": ground_contacts,
    "top_coverage": top_coverage,
    "top_parts": top_parts,
    "top_parts_even": top_parts_even,
}


def not_a_mesh(context, name: str) -> str:
    """Say why there is no mesh object with this name, or "" when there is one."""
    exists, detail = object_exists(context, name)
    if not exists:
        return detail
    obj = context.scene.objects[name]
    return "" if obj.type == "MESH" else f'"{name}" is not a mesh (type: {obj.type})'


@contextmanager
def _open_mesh(context, name: str):
    """Yield (obj, bm, None) for a mesh with faces, else (None, None, failure).

    Treat bm as read-only: in Edit Mode it is the mesh the user is editing.
    """
    problem = not_a_mesh(context, name)
    if problem:
        yield None, None, (False, problem)
        return
    obj = context.scene.objects[name]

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
    """How far the highest level is above the next one that faces up, or None without one."""
    matrix = obj.matrix_world
    mirrored = matrix.determinant() < 0  # this turns the corner order round
    levels = []
    for face in bm.faces:
        corners = [matrix @ vert.co for vert in face.verts]
        normal = _area_normal(corners)
        if (-normal.z if mirrored else normal.z) > 0.5 * normal.length:
            levels.append(sum(corner.z for corner in corners) / len(corners))
    highest = max((matrix @ vert.co).z for vert in bm.verts if vert.link_faces)
    lower = [level for level in levels if highest - level > tolerance]
    return highest - max(lower) if lower else None
