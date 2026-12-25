"""Check rules. Each one looks at the scene and says whether the exercise is right.

Rules only read. They never call an operator, switch mode or write to an object.
"""

import itertools
import math
from collections.abc import Callable
from contextlib import contextmanager
from typing import NamedTuple

import bmesh
from mathutils import Matrix, Vector
from mathutils.geometry import box_fit_2d, convex_hull_2d, intersect_line_line, intersect_ray_tri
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
    almost nothing is no ring either, from all sides or from two.

    Widths can't tell a ring that was scaled with -0.5 from one scaled with 0.5: its
    points are as far from the middle, on the other side. The faces above and below
    it then cross in the middle. So an edge that crosses over fails the whole model.
    """
    with _open_mesh(context, name) as (obj, bm, failure):
        if failure:
            return failure
        profiles, crossed = _profiles(obj, bm, tolerance)
        if profiles is None:
            return False, (
                "Some points are not level with the points next to them, so the rings can't "
                "be measured. Press Ctrl + Z until the lines round the model are level again"
            )
        if crossed:
            return False, (
                "A ring is turned inside out. Its points went through the middle to the other "
                "side, so the model is pinched above and below the ring. A minus sign before "
                "the number does that, as in -0.5. Press Ctrl + Z until the pinch is gone, "
                "then scale the ring with a number between 0 and 1"
            )
        found = lines = 0
        shut = flat = False
        for levels in profiles:
            widths = _widths(levels)
            widest = _thickness(levels[widths.index(max(widths))][0])
            for ring in _narrow_runs(widths, at_most):
                if min(widths[number] for number in ring) <= SHUT_WIDTH * max(widths):
                    shut = True
                elif len(ring) == 1:
                    lines += 1
                elif min(_thickness(levels[number][0]) for number in ring) < SHUT_WIDTH * widest:
                    flat = True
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
        if flat:
            return False, (
                "A ring is squeezed flat from two sides, so it is almost as thin as a sheet. "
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
                "Only one line round the model is narrower than the parts above and below it. "
                "A ring of faces has two. Press Ctrl + Z until that line is as wide as before, "
                "then scale one whole ring of faces"
            )
        return False, _why_no_ring(profiles)


def no_doubled_vertices(context, name: str, distance: float = 0.0001) -> Result:
    """No two vertices may be closer together than `distance`, as those of parts that are not joined are.

    The distance is measured in the mesh, as Merge by Distance does, and starts at that
    tool's own default. A vertex exactly that far away does not count, so a mesh that was
    just merged always passes. Vertices that belong to no face count too.
    """
    with _open_mesh(context, name) as (_obj, bm, failure):
        if failure:
            return failure
        tree = KDTree(len(bm.verts))
        for number, vert in enumerate(bm.verts):
            tree.insert(vert.co, number)
        tree.balance()
        limit = distance * 0.99
        for vert in bm.verts:
            nearest = tree.find_n(vert.co, 2)
            if len(nearest) == 2 and nearest[1][2] < limit:
                return False, "Some points lie on top of each other, so there are more than you see"
        return OK


def faces_outward(context, name: str) -> Result:
    """Every face must show its front to the outside, as Recalculate Outside leaves it.

    Judged for each separate part of the model by itself. Vertices in one place count as
    one, so a part that lies against the rest without being joined to it is judged with it.
    A part that is open encloses nothing, so its outside is a matter of opinion: there the
    rule only finds faces that disagree with most of the others. Use `no_holes` with it.
    A mirrored object is judged as Blender shows it.
    """
    with _open_mesh(context, name) as (obj, bm, failure):
        if failure:
            return failure
        points, faces = _welded(obj, bm)
        if obj.matrix_world.determinant() < 0:
            faces = {face: ring[::-1] for face, ring in faces.items()}
        wrong = _faces_inward(points, faces)
        if wrong == 0:
            return OK
        if wrong == len(faces):
            return False, "All faces look inwards, so the model is inside out"
        return False, "Some faces look inwards, with their back to the outside"


def no_holes(context, name: str) -> Result:
    """The surface must be closed: exactly two faces meet at every edge.

    Vertices in one place count as one, so parts that touch without being joined leave no
    hole here. That is what `no_doubled_vertices` is for.
    """
    with _open_mesh(context, name) as (obj, bm, failure):
        if failure:
            return failure
        _points, faces = _welded(obj, bm)
        meeting = [len(beside) for beside in _faces_beside(faces).values()]
        if 1 in meeting:
            return False, "The surface has a hole or a gap in it"
        if any(count > 2 for count in meeting):
            return False, (
                "More than two faces meet at some edges, "
                "so a face probably lies inside the model or on top of another one"
            )
        return OK


def no_loose_parts(context, name: str) -> Result:
    """No vertex and no edge may be left without a face."""
    with _open_mesh(context, name) as (_obj, bm, failure):
        if failure:
            return failure
        if any(not vert.link_faces for vert in bm.verts) or any(
            not edge.link_faces for edge in bm.edges
        ):
            return False, "Some points or edges are loose: they belong to no face"
        return OK


def corners_in_place(context, name: str, places: list, tolerance: float = 0.002) -> Result:
    """The faces must still have a corner at each of `places`: the model must still be the one handed out.

    For an exercise that mends a model. `places` are the corners of that model in its mesh,
    each as x, y, z. Merging too far, deleting a part, moving a corner or building something
    else takes corners away from their places. Joining and cutting faces does not, and
    corners that a cut adds are fine.

    Measured in the mesh, so moving, turning and resizing the object change nothing. The
    places are fitted to the box round the corners found, so a mesh that was moved, or
    resized along its axes, as Apply does it, still passes. One that was turned does not.
    A part added outside that box makes the rule fail. Vertices in one place count as one,
    and vertices without a face are ignored. `tolerance` is in the units of `places`.
    """
    with _open_mesh(context, name) as (_obj, bm, failure):
        if failure:
            return failure
        missing = False, "Some corners of the model are missing or not in their place"
        found = [vert.co for vert in bm.verts if vert.link_faces]
        wanted = [Vector(place) for place in places]
        if not found:
            return missing
        low, size = _box(wanted)
        found_low, found_size = _box(found)
        # How much the mesh was resized along each axis. A flat side has no size to compare.
        factors = [got / had if had > 1e-9 else 1.0 for got, had in zip(found_size, size)]
        if min(factors) < 1e-6:
            return missing
        tree = KDTree(len(found))
        for number, point in enumerate(found):
            tree.insert(point, number)
        tree.balance()
        reach = tolerance * max(factors)
        for place in wanted:
            fitted = Vector(
                start + (value - first) * factor
                for value, first, start, factor in zip(place, low, found_low, factors)
            )
            if tree.find(fitted)[2] > reach:
                return missing
        return OK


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


def _box(points: list[Vector]) -> tuple[Vector, Vector]:
    """The lowest corner and the size of the box round some points."""
    low = Vector(min(point[axis] for point in points) for axis in range(3))
    high = Vector(max(point[axis] for point in points) for axis in range(3))
    return low, high - low


def _faces_beside(faces: dict) -> dict:
    """At each edge of the faces of `_welded`: the faces there, and whether each runs along it upwards."""
    beside = {}
    for face, ring in faces.items():
        for a, b in zip(ring, ring[1:] + ring[:1]):
            beside.setdefault((min(a, b), max(a, b)), []).append((face, a < b))
    return beside


def _faces_inward(points: list[Vector], faces: dict) -> int:
    """How many faces of `_welded` have their front on the inside.

    Two faces that agree on what is outside run along their shared edge in opposite
    directions. That sorts each part into two sides, and its volume tells which one is
    right. A part that is open or flat has no inside, so there the larger side is right.
    Where more than two faces meet, the parts are judged apart, as open ones.
    """
    neighbours = {face: [] for face in faces}
    open_faces = set()
    for beside in _faces_beside(faces).values():
        if len(beside) != 2:
            open_faces.update(face for face, _up in beside)
        if len(beside) == 2:
            (one, up), (other, other_up) = beside
            neighbours[one].append((other, up == other_up))
            neighbours[other].append((one, up == other_up))

    wrong = 0
    turned = {}
    for start in faces:
        if start in turned:
            continue
        turned[start] = False
        part = [start]
        for face in part:  # grows while it is read
            for other, disagrees in neighbours[face]:
                if other not in turned:
                    turned[other] = turned[face] != disagrees
                    part.append(other)
        reversed_faces = sum(turned[face] for face in part)
        volume = area = 0.0
        if open_faces.isdisjoint(part):
            corners = [[points[number] for number in faces[face]] for face in part]
            normals = [
                -normal if turned[face] else normal
                for face, normal in zip(part, map(_area_normal, corners))
            ]
            volume = _volume(corners, normals)
            area = sum(normal.length for normal in normals)
        if abs(volume) <= 1e-4 * area**1.5:
            wrong += min(reversed_faces, len(part) - reversed_faces)
        else:
            wrong += reversed_faces if volume > 0 else len(part) - reversed_faces
    return wrong


# A level with at most this share of the widest one's width counts as squeezed shut.
SHUT_WIDTH = 0.05
# A level with more than this share of another one's width looks as wide as that one.
SAME_WIDTH = 0.99
# An edge crosses over when it ends more than a third of a turn round its level from where
# it starts on its own. The diagonal of a square post's side goes a quarter of a turn.
CROSSED_OVER = -0.5


def _profiles(
    obj, bm, tolerance: float
) -> tuple[list[list[tuple[list[Vector], int]]] | None, bool]:
    """The levels of each separate part of the mesh, from the lowest up, and whether an edge crosses over.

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
    are stacked from lines round them, such as a post, a vase or a tower.

    An edge crosses over when it goes up from one side of its level to the other side
    of a higher one, each seen from the middle of the level's own vertices. Scaling a
    ring with a negative number does that to every edge above and below the ring, and
    so does turning the ring half way round.
    """
    matrix = _without_rotation(obj)
    at = {vert: matrix @ vert.co for vert in bm.verts if vert.link_faces}
    seen = set()
    profiles = []
    crossed = False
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
                    return None, False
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
                    for passed in range(number + 1, level_of[other]):
                        height = reach[passed][0].z
                        reach[passed].append(low.lerp(high, (height - low.z) / (high.z - low.z)))
        profiles.append(
            [([p.to_2d() for p in points], len(level)) for level, points in zip(levels, reach)]
        )
    return profiles, crossed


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
        return False, (
            f'{"Some of the" if len(areas) > 1 else "The"} faces of "{name}" use a material slot that is empty'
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


def material_ramp(context, name: str, colors: int = 2) -> Result:
    """A Color Ramp between the texture and the surface must give it `colors` different colours.

    Black, white and grey don't count, because that is what a new Color Ramp has. More stops
    than `colors` may have them, for example a black one for the gaps between planks.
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
        problems = [_ramp_problem(ramp, groups, colors) for ramp, groups in ramps]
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
                return False, f"The material uses {_title(shader)}, which makes it a metal. Principled BSDF lets you choose"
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


def _material_areas(obj, bm) -> dict:
    """The area that each material covers, in the object's own space. None stands for no material."""
    slots = [slot.material for slot in obj.material_slots]
    areas = {}
    for face in bm.faces:
        # A number past the last slot shows the last one.
        material = slots[min(face.material_index, len(slots) - 1)] if slots else None
        areas[material] = areas.get(material, 0.0) + face.calc_area()
    return areas


def _surface(obj, bm) -> tuple:
    """The node tree of the object's main material and the shaders that reach its surface, or why there are none."""
    areas = _material_areas(obj, bm)
    areas.pop(None, None)
    if not areas:
        return None, [], f'"{obj.name}" has no material on its faces, so there is nothing to look at yet'
    tree = max(areas, key=areas.get).node_tree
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
    if scale is not None and not scale.is_linked and scale.default_value == 0:
        return f"Scale on {_title(texture)} is 0, so the texture is one flat color. Set it to 5"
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


def _ramp_problem(ramp, groups: tuple, colors: int) -> str:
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
        return "The Color Ramp has only black, white or grey in it"
    if len(different) < colors:
        if len(own) < len(stops):
            return "The Color Ramp needs more colors of its own: a stop is still black, white or grey"
        return "The stops of the Color Ramp have almost the same color, so the texture hardly shows"
    # Textures give values round the middle, and few of them reach far to the ends.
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


# Rules for a whole object that was moved, turned or sized in Object Mode, such as a crate in a pile.
# They measure where the faces are in the world and never read the location, rotation or scale. So it
# makes no difference whether a transform was applied, or whether the work was done in Edit Mode.


def box_size(context, name: str, size: list[float], tolerance: float = 0.02) -> Result:
    """The object must be `size` metres big: its two sides on the ground, in any order, and its height.

    The sides are measured along the object itself, so it can be turned round the Z axis.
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
    """The box round an object, in the world. It stands upright and is turned to fit the object."""

    tilted: bool  # the object does not rest on a flat side
    low: float
    high: float
    middle: Vector  # x and y
    axes: tuple[Vector, Vector]  # x and y, the way its two sides run
    sides: tuple[float, float]
    outline: list[Vector]  # x and y of the corners of the object, seen from above


def _standing_box(obj, bm, flat: float = 0.01) -> _StandingBox:
    """Fit the smallest upright box round an object. Vertices without a face are ignored.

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
    """The corners of the line round points that are seen from above."""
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


# UV maps. A UV map gives every corner of every face a place on a flat square. These rules look at the
# map that is chosen in the list of UV maps, which is the one the UV Editor shows. A piece, or island,
# is faces that are still joined in it: they share an edge, and both ends of it are in the same places.


def uv_map(context, name: str) -> Result:
    """The mesh must have a UV map."""
    with _open_uvs(context, name) as (_obj, _bm, _uvs, failure):
        return failure or OK


def uv_seams(context, name: str, at_most: int) -> Result:
    """There must be seams, the UV map must be cut along them, and into `at_most` pieces.

    The pieces are counted in the UV map, because a seam alone changes nothing there. A cut
    without a seam fails, and so do pieces that the seams part and the UV map does not. A seam
    that ends inside a piece may stay shut: what is flat already has nothing to open.
    """
    with _open_uvs(context, name) as (_obj, bm, uvs, failure):
        if failure:
            return failure
        if not any(edge.seam for edge in bm.edges):
            return False, f'No edge of "{name}" is marked as a seam'
        joined = _joined_edges(bm, uvs)
        cut_elsewhere = any(len(edge.link_faces) == 2 and not edge.seam and edge not in joined for edge in bm.edges)
        pieces = _uv_pieces(bm, joined)
        by_seams = _uv_pieces(bm, {edge for edge in bm.edges if len(edge.link_faces) == 2 and not edge.seam})
        if cut_elsewhere or len(pieces) != len(by_seams):
            return False, (
                "The UV map does not follow the seams. The seams changed after Unwrap, "
                "or something else than Unwrap made the UV map"
            )
        if len(pieces) > at_most:
            return False, f"The seams cut the model into {len(pieces)} pieces, needs {at_most} or fewer"
        return OK


def uv_area(context, name: str, at_least: float = 0.1) -> Result:
    """Every face must have room in the UV map, and all of them together `at_least` this share of the square.

    A face has no room when it is less than a twentieth as large, side by side, as the largest one
    would make it. Blender's Unwrap makes all faces nearly the same scale and fills 0.37 or more.
    """
    with _open_uvs(context, name) as (_obj, bm, uvs, failure):
        if failure:
            return failure
        areas = {face: abs(_uv_face_area(corners)) for face, corners in uvs.items()}
        total = sum(areas.values())
        if total < 1e-9:
            return False, "All faces lie on one point or one line in the UV map"
        empty = len(_without_room(bm, uvs))
        if empty:
            faces = "1 face has" if empty == 1 else f"{empty} of {len(areas)} faces have"
            return False, f"{faces} no room in the UV map"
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
        if not stretched:
            return OK
        scale = obj.matrix_world.to_scale()
        if max(map(abs, scale)) > 1.001 * min(map(abs, scale)) and not _stretched_faces(bm, uvs, Matrix(), at_most):
            return False, (
                "The object was scaled in one direction and its scale is not applied, "
                "so a picture would be stretched with it"
            )
        return False, f"A picture would be stretched on {len(stretched)} of {len(uvs)} faces"


def uv_no_overlap(context, name: str, share: float = 0.02) -> Result:
    """No two faces may share a place in the UV map. Less than `share` of the smaller one is a rounding error."""
    with _open_uvs(context, name) as (_obj, bm, uvs, failure):
        if failure:
            return failure
        triangles = []
        for face, corners in _uv_triangles(bm, uvs):
            area = _cross(corners[1] - corners[0], corners[2] - corners[0]) / 2
            if abs(area) > 1e-10:
                points = [(point.x, point.y) for point in (corners if area > 0 else corners[::-1])]
                triangles.append((face, points, abs(area)))
        return (False, "Some faces lie on top of each other in the UV map") if _any_overlap(triangles, share) else OK


def uv_inside(context, name: str, tolerance: float = 0.002) -> Result:
    """The whole UV map must lie in the square from 0 to 1, where the picture is."""
    with _open_uvs(context, name) as (_obj, _bm, uvs, failure):
        if failure:
            return failure
        low, high = -tolerance, 1 + tolerance
        if all(low <= value <= high for corners in uvs.values() for point in corners for value in point):
            return OK
        return False, "A part of the UV map lies outside the square"


RULES |= {
    "uv_map": uv_map,
    "uv_seams": uv_seams,
    "uv_area": uv_area,
    "uv_stretch": uv_stretch,
    "uv_no_overlap": uv_no_overlap,
    "uv_inside": uv_inside,
}


@contextmanager
def _open_uvs(context, name: str):
    """As _open_mesh, with the places of each face's corners in the UV map: (obj, bm, uvs, failure)."""
    with _open_mesh(context, name) as (obj, bm, failure):
        layer = None if failure else bm.loops.layers.uv.active
        if failure or layer is None:
            yield None, None, None, failure or (False, f'"{name}" has no UV map yet')
        else:
            yield obj, bm, {face: [loop[layer].uv.copy() for loop in face.loops] for face in bm.faces}, None


def _cross(a, b) -> float:
    return a.x * b.y - a.y * b.x


def _uv_face_area(corners: list) -> float:
    """The area of a face in the UV map. Below 0 when it is mirrored."""
    return sum(_cross(a - corners[0], b - corners[0]) for a, b in zip(corners[1:], corners[2:])) / 2


def _joined_edges(bm, uvs: dict, same: float = 2e-5) -> set:
    """The edges between two faces that are joined in the UV map too: both ends are in the same places."""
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


def _without_room(bm, uvs: dict) -> set:
    """The faces that are a point, a line or far smaller than the others in the UV map. Faces without an area have no size to compare."""
    scales = {}
    for face, corners in uvs.items():
        area = face.calc_area()
        if area > 1e-12:
            scales[face] = math.sqrt(abs(_uv_face_area(corners)) / area)
    largest = max(scales.values(), default=0.0)
    return {face for face, scale in scales.items() if scale <= 0.05 * largest}


def _uv_triangles(bm, uvs: dict):
    """Every triangle that Blender splits the faces into: its face and its three places in the UV map."""
    at = {loop: uv for face, corners in uvs.items() for loop, uv in zip(face.loops, corners)}
    for loops in bm.calc_loop_triangles():
        yield loops[0].face, [at[loop] for loop in loops]


def _stretched_faces(bm, uvs: dict, matrix, at_most: float) -> set:
    """The faces on which a line gets more than `at_most` times longer or shorter than in the rest of the piece."""
    empty = _without_room(bm, uvs)
    measured, sizes = [], {}
    for number, piece in enumerate(_uv_pieces(bm, _joined_edges(bm, uvs))):
        size = sizes[number] = [0.0, 0.0]
        for face in piece:
            found = None if face in empty else _lengthening([matrix @ vert.co for vert in face.verts], uvs[face])
            if found:
                longest, shortest, area = found
                measured.append((face, number, longest, shortest))
                size[0] += area
                size[1] += area * longest * shortest
    scales = {number: math.sqrt(flat / area) for number, (area, flat) in sizes.items() if area}
    return {
        face
        for face, number, longest, shortest in measured
        if longest > at_most * scales[number] or shortest * at_most < scales[number]
    }


def _lengthening(corners: list, flat: list) -> tuple | None:
    """How many times longer lines on a face are in the UV map, where they get longest and where shortest, and its area.

    None for a face without a shape to compare. The best even stretch from the face to its corners in
    the UV map stands for all of it, so a round end with twelve corners is not judged by its slivers.
    """
    normal = _area_normal(corners)
    area = normal.length
    longest_side = max(corners, key=lambda corner: (corner - corners[0]).length_squared) - corners[0]
    if area <= 1e-3 * longest_side.length_squared:
        return None
    across = longest_side.normalized()
    up = normal.normalized().cross(across)
    middle, flat_middle = sum(corners, Vector((0, 0, 0))) / len(corners), sum(flat, Vector((0, 0))) / len(flat)
    xx = xy = yy = xu = xv = yu = yv = 0.0
    for corner, place in zip(corners, flat):
        out, (u, v) = corner - middle, place - flat_middle
        x, y = out.dot(across), out.dot(up)
        xx, xy, yy = xx + x * x, xy + x * y, yy + y * y
        xu, xv, yu, yv = xu + x * u, xv + x * v, yu + y * u, yv + y * v
    whole = xx * yy - xy * xy
    if whole <= 0:
        return None
    # Where one metre along each of the face's own two axes ends up in the UV map.
    a, b = (xu * yy - yu * xy) / whole, (xv * yy - yv * xy) / whole
    c, d = (yu * xx - xu * xy) / whole, (yv * xx - xv * xy) / whole
    e, f, g = a * a + b * b, a * c + b * d, c * c + d * d
    spread = math.hypot((e - g) / 2, f)
    return math.sqrt((e + g) / 2 + spread), math.sqrt(max(0.0, (e + g) / 2 - spread)), area


def _any_overlap(triangles: list, share: float) -> bool:
    """Whether two triangles of different faces lie on each other. Each one is its face, its corners and its area.

    The triangles go into the cells of a grid, so only the ones in the same cell are compared.
    """
    if not triangles:
        return False
    points = [point for _face, corners, _area in triangles for point in corners]
    low = [min(point[axis] for point in points) for axis in (0, 1)]
    size = max(max(point[axis] for point in points) - low[axis] for axis in (0, 1))
    cell = max(size / max(1.0, math.sqrt(len(triangles))), 1e-9)
    grid = {}
    for number, (_face, corners, _area) in enumerate(triangles):
        columns, rows = (
            range(int((min(along) - low[axis]) / cell), int((max(along) - low[axis]) / cell) + 1)
            for axis, along in enumerate(zip(*corners))
        )
        for column in columns:
            for row in rows:
                here = grid.setdefault((column, row), [])
                for other in here:
                    if _lie_on_each_other(triangles[number], triangles[other], share):
                        return True
                here.append(number)
    return False


def _lie_on_each_other(one: tuple, other: tuple, share: float) -> bool:
    (face, corners, area), (other_face, clip, other_area) = one, other
    if face is other_face:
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
