"""Check rules. Each one looks at the scene and says whether the exercise is right.

Rules only read. They never call an operator, switch mode or write to an object.
"""

import itertools
import math
from collections.abc import Callable
from contextlib import contextmanager

import bmesh
from mathutils import Matrix, Vector
from mathutils.geometry import intersect_line_line, intersect_ray_tri
from mathutils.kdtree import KDTree
from mathutils.bvhtree import BVHTree

# (ok, detail). detail is "" when ok, else one sentence for the user.
Result = tuple[bool, str]

OK: Result = (True, "")


def object_exists(context, name: str, mesh: bool = False) -> Result:
    """An object with exactly this name must be in the scene. With `mesh`, it must be a mesh.

    When there is none, the message names an object whose name is nearly the same, or whose
    mesh has the name: those are the two ways a rename goes wrong.
    """
    obj = context.scene.objects.get(name)
    if obj is None:
        missing = f'No object named "{name}" in this scene'
        near = _near_name(context, name)
        return False, f"{missing}. {near}" if near else missing
    if mesh and obj.type != "MESH":
        kind = _KINDS.get(obj.type, "another kind of object")
        return False, f'"{name}" is {kind}, not a mesh'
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


def _near_name(context, name: str) -> str:
    """What to say about an object that was nearly given this name, or ""."""

    def plain(text: str) -> str:
        return "".join(text.split()).lower()

    for obj in context.scene.objects:
        if plain(obj.name) == plain(name):
            return (
                f'There is one named "{obj.name}". The name must be the same letter for letter, '
                "with the same capital letters and spaces"
            )
    for obj in context.scene.objects:
        if obj.data is not None and obj.data.name == name:
            return (
                f'The mesh inside "{obj.name}" has that name, but the object itself does not'
                if obj.type == "MESH"
                else f'The data inside "{obj.name}" has that name, but the object itself does not'
            )
    return ""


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
    turned round the Z axis. Faces without area are ignored.

    Which way the faces point is not what this rule is about, so a mesh that is
    inside out is read the other way round: then its bottom is what points up.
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


def no_intersecting_faces(context, name: str) -> Result:
    """No face may pass through another one, as the faces of a bevel that is too wide do.

    Faces that only touch, or that share an edge or a corner, are fine.
    """
    with _open_mesh(context, name) as (obj, bm, failure):
        if failure:
            return failure
        if _faces_intersect(*_welded(obj, bm)):
            return False, "Some faces pass through each other"
        return OK


def no_sharp_edges(
    context, name: str, max_angle: float = 80.0, min_width: float = 0.0
) -> Result:
    """No edge may be sharp: where two faces meet, the surface turns `max_angle` degrees at most.

    A box turns 90 degrees at each of its 12 edges. A bevel leaves turns of 45
    degrees, or 60 where two bevels meet at a corner. Angles are measured in the
    world, and an edge that points inwards counts like one that points outwards.

    With `min_width`, in metres, the surface may not turn that much within that
    distance either. A bevel that is too narrow to see then leaves its edge
    sharp, and so does a bevel so wide that only a sliver of a face is left.

    The rule reads the mesh. A modifier that is not applied changes what is shown
    and not the mesh, and the message says so. Edges where more than two faces meet
    are skipped, and so are edges with a face on one side only: a model that misses
    a face can pass.
    """
    with _open_mesh(context, name) as (obj, bm, failure):
        if failure:
            return failure
        points, faces = _welded(obj, bm)
        if _faces_intersect(points, faces):
            return False, "Some faces pass through each other, so the edges can't be judged"
        normals = _face_normals(obj, faces)
        if _has_sharp_edge(faces, normals, max_angle):
            if _modifiers_change_shape(context, obj, bm):
                return False, (
                    "Some edges are still sharp in the mesh itself. "
                    "A modifier that is not applied only changes what you see"
                )
            return False, "Some edges are still sharp"
        if min_width > 0 and _turns_within(points, faces, normals, max_angle, min_width):
            return False, (
                "Some edges still look sharp, because the bevel is too narrow to see "
                "or leaves only a thin strip of a side"
            )
        return OK
def narrow_rings(
    context, name: str, count: int, at_most: float = 0.9, tolerance: float = 0.01
) -> Result:
    """Count the rings round the object that are narrower than what is above and below them.

    A post with a waist has 1. A bottle has none, because nothing above its neck is
    wider. A ring is two or more levels next to each other that each reach at most
    `at_most` times as far from their middle as the widest level below them and the
    widest level above them. See _profiles for what a level is. Above and below are
    along the object's own Z axis, so the object may lean or lie on its side.
    Each separate part of the mesh is measured on its own, so a lid does not turn
    the neck under it into a ring.

    A single narrow level is a line and not a ring, and a ring that is squeezed to
    almost nothing is no ring either.
    """
    with _open_mesh(context, name) as (obj, bm, failure):
        if failure:
            return failure
        profiles = _profiles(obj, bm, tolerance)
        if profiles is None:
            return False, (
                "Some points are not level with the points next to them, so the rings can't "
                "be measured. Press Ctrl + Z until the lines round the model are level again"
            )
        found = lines = 0
        shut = False
        for levels in profiles:
            widths = _widths(levels)
            for ring in _narrow_runs(widths, at_most):
                if min(widths[number] for number in ring) <= SHUT_WIDTH * max(widths):
                    shut = True
                elif len(ring) == 1:
                    lines += 1
                else:
                    found += 1
        if found == count:
            return OK
        if found:
            rings = "1 narrow ring" if found == 1 else f"{found} narrow rings"
            return False, f"Has {rings}, needs {count}"
        if shut:
            return False, (
                "A ring is squeezed shut or almost shut, so hardly anything is left of its width"
            )
        if lines > 1:
            return False, (
                "Some narrow lines have a wider line between them, so they don't make one ring. "
                "Press Ctrl + Z, then scale one whole ring of faces"
            )
        if lines:
            return False, (
                "Only one line round the model is narrower than the parts above and below it. "
                "A ring of faces has two. Press Ctrl + Z, then scale one whole ring of faces"
            )
        return False, _why_no_ring(profiles)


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
            return False, f'"{name}" has {found_sides} sides round it, needs {sides}'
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
        return False, (
            f'"{linked[0].name}" is a linked copy of "{name}". The two share one mesh, '
            "so a change to one changes the other too"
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
            return False, f'"{one.name}" and "{other.name}" are in the same place or overlap'
    return OK


# Every new file has these, and they are not part of a model.
_NOT_COUNTED = {"CAMERA", "LIGHT"}


def nothing_else(context, names: list[str], copies: dict[str, int] | None = None) -> Result:
    """The scene may hold only the objects with these names, and no camera or light counts.

    `copies` says how many more objects may be alike one of them: {"Crate": 1} allows one
    copy of the crate, whatever its name. A hidden object counts too, because hiding is
    not deleting. While one of the names is missing or not a mesh, this says only that:
    nobody can tell yet which objects are too many.
    """
    for name in names:
        problem = not_a_mesh(context, name)
        if problem:
            return False, problem
    kept = [context.scene.objects[name] for name in names]
    for name, allowed in (copies or {}).items():
        others = [obj for obj in _alike(context, name)[1:] if obj not in kept]
        kept += others[:allowed]
    extra = [
        f'"{obj.name}"' if obj.visible_get(view_layer=context.view_layer) else f'"{obj.name}" (hidden)'
        for obj in context.scene.objects
        if obj.type not in _NOT_COUNTED and obj not in kept
    ]
    if not extra:
        return OK
    if len(extra) == 1:
        return False, f"{extra[0]} does not belong here"
    shown = extra[:3]
    more = len(extra) - len(shown)
    listed = ", ".join(shown) + f" and {more} more" if more else ", ".join(shown[:-1]) + f" and {shown[-1]}"
    return False, f"{len(extra)} objects do not belong here: {listed}"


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
    "face_count": face_count,
    "top_slope": top_slope,
    "no_intersecting_faces": no_intersecting_faces,
    "no_sharp_edges": no_sharp_edges,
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
    origin. Vertices without a face are ignored.
    """
    verts = [vert for vert in bm.verts if vert.link_faces]
    turned = obj.matrix_world.to_3x3()
    points = [turned @ vert.co for vert in verts]
    tree = KDTree(len(verts))
    for number, point in enumerate(points):
        tree.insert(point, number)
    tree.balance()
    place = {}
    for number, vert in enumerate(verts):
        if vert not in place:
            for _co, near, _distance in tree.find_range(points[number], _SAME_PLACE):
                place.setdefault(verts[near], number)

    faces = {}
    for face in bm.faces:
        numbers = [place[vert] for vert in face.verts]
        ring = [number for i, number in enumerate(numbers) if number != numbers[i - 1]]
        if len(set(ring)) >= 3 and _area_normal([points[number] for number in ring]).length > 1e-8:
            faces[face] = ring
    return points, faces


def _face_normals(obj, faces: dict) -> dict:
    """The direction each face of `_welded` points in, in the world. Mirroring turns all of them."""
    turned = obj.matrix_world.to_3x3()
    return {
        face: _area_normal([turned @ vert.co for vert in face.verts]).normalized() for face in faces
    }


def _faces_intersect(points: list[Vector], faces: dict) -> bool:
    """Whether a face passes through another one. Faces that share an edge or a corner do not."""
    if not faces:
        return False
    tree = BVHTree.FromPolygons(points, list(faces.values()), epsilon=_SAME_PLACE)
    return bool(tree.overlap(tree))


def _has_sharp_edge(faces: dict, normals: dict, max_angle: float) -> bool:
    """Whether the surface turns more than `max_angle` degrees at an edge between two faces."""
    # At each edge, the normal of every face there. It is reversed for a face that goes
    # round the other way, so two faces that agree on what is outside give opposite ones.
    # That makes the turn the same when one of the two faces is inside out.
    beside = {}
    for face, ring in faces.items():
        for a, b in zip(ring, ring[1:] + ring[:1]):
            normal = normals[face] if a < b else -normals[face]
            beside.setdefault((min(a, b), max(a, b)), []).append(normal)
    limit = math.radians(max_angle) + 1e-4
    return any(
        len(found) == 2 and math.pi - found[0].angle(found[1]) > limit for found in beside.values()
    )


def _turns_within(
    points: list[Vector], faces: dict, normals: dict, max_angle: float, width: float
) -> bool:
    """Whether the surface turns more than `max_angle` degrees somewhere within `width` metres.

    Looks at the faces that come within half of `width` of the middle of a narrow
    face, or of the end of a short edge. So a face narrower than `width` doesn't
    hide that the faces on its two sides meet sharply. Which way a face points out
    is not used, only how far two faces are from lying flat together.

    Only narrow faces and short edges can hide such a turn, so a model without them
    takes no time. A turn between two faces that share an edge is `_has_sharp_edge`.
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

    middles = []
    short = set()
    for ring in rings:
        corners = [points[number] for number in ring]
        lengths = [(b - a).length for a, b in zip(corners, corners[1:] + corners[:1])]
        for number, length in zip(ring, lengths):
            if length < width:
                short.add(number)
        # The area of a strip is its length times its width.
        if _area_normal(corners).length < width * max(lengths):
            middles.append(sum(corners, Vector()) / len(corners))
    middles += [points[number] for number in short]
    if not middles or not at_a_turn:
        return False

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
    for number, middle in enumerate(middles):
        if done[number]:
            continue
        found = tree.find_nearest_range(middle, width)
        first, *others = {kind[at_a_turn[index]] for _at, _normal, index, _distance in found} or [0]
        if all(abs(directions[first].dot(directions[other])) >= close for other in others):
            covered = width / 2
        elif not sharp_turn(found, width * 3 / 4):
            covered = width / 4
        elif sharp_turn(found, width / 2):
            return True
        else:
            continue
        for _co, other, _distance in beside.find_range(middle, covered):
            done[other] = True
    return False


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
# A level with at most this share of the widest one's width counts as squeezed shut.
SHUT_WIDTH = 0.05
# A level with more than this share of another one's width looks as wide as that one.
SAME_WIDTH = 0.99


def _profiles(obj, bm, tolerance: float) -> list[list[tuple[list[Vector], int]]] | None:
    """The levels of each separate part of the mesh, from the lowest up.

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

    Returns None when a level is not whole: one of its vertices has fewer than two
    neighbours at its own height. That is what moving one side of a ring leaves
    behind, and such a shape has no width that means anything. A single vertex,
    such as the tip of a roof, is a level of its own. This is made for shapes that
    are stacked from lines round them, such as a post, a vase or a tower.
    """
    matrix = _without_rotation(obj)
    at = {vert: matrix @ vert.co for vert in bm.verts if vert.link_faces}
    seen = set()
    profiles = []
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
                    return None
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
        for number, level in enumerate(levels):
            for vert in level:
                for other in higher[vert]:
                    # Each edge once, from its lower end. It passes the levels in between.
                    low, high = at[vert], at[other]
                    for passed in range(number + 1, level_of[other]):
                        height = reach[passed][0].z
                        reach[passed].append(low.lerp(high, (height - low.z) / (high.z - low.z)))
        profiles.append(
            [([p.to_2d() for p in points], len(level)) for level, points in zip(levels, reach)]
        )
    return profiles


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
            "It must be narrower all the way round"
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
    wanted = _distances(context, obj)
    if not wanted:
        return [obj]
    # Reading a fine mesh takes long, and one with many times the faces is not alike.
    most = 10 * max(len(obj.data.polygons), 10)
    return [obj] + [
        other
        for other in _visible_meshes(context)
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

    Drawn in by `margin` metres towards its middle, or less when it is small, so that objects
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
    """Whether the boxes round two objects touch, so that a closer look is worth the time."""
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
    # last point is the middle, which settles it for two that are in the same place.
    return any(
        _is_inside(point, solid[1])
        for points, solid in ((one[0], other), (other[0], one))
        for point in (points[0], points[-1])
    )


def _is_inside(point: Vector, tree: BVHTree) -> bool:
    """Whether a line from the point leaves through the surface: it crosses it an odd number of times."""
    # A direction that no edge or corner of a plain model lies in.
    direction = Vector((0.5377, 0.3189, 0.7805)).normalized()
    crossed = 0
    while crossed < 1000:
        hit, _normal, _index, _distance = tree.ray_cast(point, direction)
        if hit is None:
            break
        crossed += 1
        point = hit + direction * 1e-4
    return crossed % 2 == 1
