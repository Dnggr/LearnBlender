"""Check rules. Each one looks at the scene and says whether the exercise is right.

Rules only read. They never call an operator, switch mode or write to an object.
"""

import itertools
import math
from collections.abc import Callable
from contextlib import contextmanager

import bmesh
from mathutils import Vector
from mathutils.geometry import intersect_line_line, intersect_ray_tri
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
    level that faces up. Lines cut round a part add no such level, and neither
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
        crossed = _count_crossed_faces(obj, bm)
        if crossed == 0:
            return OK
        faces = "1 face is" if crossed == 1 else f"{crossed} faces are"
        return False, f"{faces} folded over, with edges that cross"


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
    with _open_mesh(context, name) as (_obj, bm, failure):
        if failure:
            return failure
        for number in _axis_numbers(axis):
            along = [vert.co[number] for vert in bm.verts if vert.link_faces]
            if min(along) < -tolerance and max(along) > tolerance:
                return False, (
                    f'Parts of "{name}" lie on both sides of the middle, '
                    "but only one half should be modelled"
                )
        return OK


def mirror_joined(context, name: str, axis: str = "X", tolerance: float = 0.0005) -> Result:
    """The open side of the half must lie in the mirror plane, where the mirror closes it.

    An open side is a loop of edges with a face on one side only. A loop that
    touches the plane must lie in it all the way round, and at least one must
    touch it. A hole next to the open side is part of the same loop. Other holes in the mesh are not judged. See mirror_one_side for
    the plane and `tolerance`.
    """
    with _open_mesh(context, name) as (_obj, bm, failure):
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
            if min(along) < -tolerance and max(along) > tolerance:
                return False, f'The open side of "{name}" lies past the middle, so the two halves overlap'
            if min(abs(value) for value in along) > tolerance:
                return False, (
                    f'The open side of "{name}" does not reach the middle, '
                    "so there is a gap between the two halves"
                )
            return False, f'"{name}" is closed in the middle, but a half needs its open side there'
        if not all(in_middle(vert) for loop in touching for vert in loop):
            return False, (
                f'The open side of "{name}" has points that are not in the middle, '
                "or a face next to it is missing"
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
    with _open_mesh(context, name) as (_obj, bm, failure):
        if failure:
            return failure
        for number in _axis_numbers(axis):
            for face in bm.faces:
                flat = all(abs(vert.co[number]) <= tolerance for vert in face.verts)
                if flat and face.calc_area() > 1e-8:
                    return False, (
                        f'At least one face of "{name}" lies flat in the middle, '
                        "hidden between the two halves"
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
    "sunken_panels": sunken_panels,
    "panel_depth": panel_depth,
    "no_crossed_faces": no_crossed_faces,
    "mirror_modifier": mirror_modifier,
    "mirror_one_side": mirror_one_side,
    "mirror_joined": mirror_joined,
    "mirror_no_inner_faces": mirror_no_inner_faces,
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
    if _count_crossed_faces(obj, bm):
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
