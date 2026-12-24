"""Check rules. Each one looks at the scene and says whether the exercise is right.

Rules only read. They never call an operator, switch mode or write to an object.
"""

import math
from collections.abc import Callable
from contextlib import contextmanager

import bmesh
from mathutils import Vector
from mathutils.geometry import intersect_line_line
from mathutils.kdtree import KDTree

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
        crossed = _count_crossed_faces(obj, bm)
        if crossed == 0:
            return OK
        faces = "1 face is" if crossed == 1 else f"{crossed} faces are"
        return False, f"{faces} folded over, with edges that cross"


RULES: dict[str, Callable[..., Result]] = {
    "object_exists": object_exists,
    "scale_applied": scale_applied,
    "no_ngons": no_ngons,
    "ground_contacts": ground_contacts,
    "top_coverage": top_coverage,
    "sunken_panels": sunken_panels,
    "panel_depth": panel_depth,
    "no_crossed_faces": no_crossed_faces,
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
    remaining = set(verts)
    groups = 0
    while remaining:
        groups += 1
        stack = [remaining.pop()]
        while stack:
            vert = stack.pop()
            for edge in vert.link_edges:
                other = edge.other_vert(vert)
                if other in remaining:
                    remaining.remove(other)
                    stack.append(other)
    return groups


def _sunken_panels(obj, bm, parallel: float = 0.999, flat: float = 0.001) -> tuple[list[float], str]:
    """The depth in metres of each sunken panel, and why they can't be judged, or "".

    A panel is one or more joined faces in one plane, with a wall that rises
    from every edge around them. The depth is how high those walls climb, up to
    the next face that is parallel to the panel. A wall may be slanted or cut
    into several faces. Only what can be seen counts, see _visible_faces.
    """
    if _count_crossed_faces(obj, bm):
        return [], "Some faces are folded over, so the panels can't be judged"
    corners, neighbours = _visible_faces(obj, bm)
    normals = {face: _area_normal(points) for face, points in corners.items()}
    # Which side is the outside: a mirrored or inside out mesh has its normals reversed.
    points = [point for face in corners.values() for point in face]
    middle = sum(points, Vector((0.0, 0.0, 0.0))) / max(1, len(points))
    volume = sum((corners[face][0] - middle).dot(normal) for face, normal in normals.items())
    outside = -1.0 if volume < 0 else 1.0
    normals = {face: normal.normalized() * outside for face, normal in normals.items()}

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
        walls = _spread(around, neighbours, lambda face: abs(normals[face].dot(up)) <= parallel)
        # A wall that folds straight back at its top has no border beside it.
        if any(
            normals[wall].dot(normals[other]) < -parallel
            for wall in walls
            for others in neighbours[wall]
            for other in others
        ):
            return [], "A sunken part has no border around it. Inset the face first, then push it in"
        depth = max(max(heights(face)) for face in walls)
        if depth > flat:
            depths.append(depth)
    return depths, ""


def _visible_faces(obj, bm, same_place: float = 1e-5) -> tuple[dict, dict]:
    """The corners of each face that has an area, and its neighbours at each of its edges.

    Points in the same place count as one, and faces without area are left out.
    So what a cancelled extrude leaves behind, which nobody can see, does not
    come between the faces on its two sides. Everything is in world space.
    """
    verts = [vert for vert in bm.verts if vert.link_faces]
    at = {vert: obj.matrix_world @ vert.co for vert in verts}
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
    return corners, {face: [faces_at[edge] - {face} for edge in edges[face]] for face in corners}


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


def _count_crossed_faces(obj, bm) -> int:
    matrix = obj.matrix_world
    return sum(_crosses_itself([matrix @ vert.co for vert in face.verts]) for face in bm.faces)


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
