"""The rules of lesson 10-01: pictures behind a model, and a model that fits what is drawn on them.

A reference picture is an empty that shows an image. A check names its file, and gives places on it as shares of its
width and height, from the lower left corner. So a rule knows where in the world each drawn line lies, whatever the
learner did to the picture.
"""

import re
from math import cos, radians

import numpy
from mathutils import Vector

from . import arrays, rules
from .places import Fault, mesh_at, objects_at
from .rules import OK, Result

# What runs to the right and up in each view, and the key for that view.
VIEWS = {"front": (Vector((1, 0, 0)), Vector((0, 0, 1)), "Numpad 1"), "side": (Vector((0, 1, 0)), Vector((0, 0, 1)), "Numpad 3")}
STRAIGHT = cos(radians(1.5))


def _file_of(image) -> str:
    """The name of the picture's file. An image that was packed or never saved has its own name only."""
    return re.split(r"[\\/]", image.filepath)[-1] or image.name


def _shows(image, file: str) -> bool:
    """Whether an image is this file. A second download is called `front (1).png`, and a second image `front.png.001`."""
    stem = file.rsplit(".", 1)[0].lower()
    return image is not None and any(name.lower().startswith(stem) for name in (_file_of(image), image.name))


def _pictures(context, file: str) -> list:
    return [obj for obj in context.scene.objects if obj.type == "EMPTY" and obj.empty_display_type == "IMAGE" and getattr(obj.data, "bl_rna", None) and obj.data.bl_rna.identifier == "Image" and _shows(obj.data, file)]


def _on_a_mesh(context, file: str):
    """A mesh that wears the picture, as Add > Image > Mesh Plane makes it."""
    for obj in context.scene.objects:
        for slot in obj.material_slots if obj.type == "MESH" else ():
            tree = slot.material and slot.material.node_tree
            if tree and any(node.type == "TEX_IMAGE" and _shows(node.image, file) for node in tree.nodes):
                return obj
    return None


def _place(obj, across: float, up: float) -> Vector:
    """Where a place on the picture is in the world. Its longer side is as long as the Size of the empty."""
    wide, high = obj.data.size
    longest = max(wide, high)
    sides = (wide / longest, high / longest) if longest else (1.0, 1.0)  # the file is gone, and the drawings are square
    spot = [(share + offset) * side * obj.empty_display_size for share, offset, side in zip((across, up), obj.empty_image_offset, sides)]
    return obj.matrix_world @ Vector((*spot, 0))


def _way(obj, view: str) -> str:
    """What is wrong with how a picture stands, or ""."""
    corner = _place(obj, 0, 0)
    right, up = (_place(obj, *end) - corner for end in ((1, 0), (0, 1)))
    if min(right.length, up.length) < 1e-6:
        return "is too small to see"
    wanted_right, wanted_up, key = VIEWS[view]
    if right.normalized().dot(wanted_right) >= STRAIGHT and up.normalized().dot(wanted_up) >= STRAIGHT:
        return ""
    if right.normalized().dot(wanted_right) <= -STRAIGHT and up.normalized().dot(wanted_up) >= STRAIGHT:
        return f"is seen from its back in the view of {key}"
    return f"does not stand straight in the view of {key}"


def _found(context, file: str, view: str):
    """(picture, None), or (None, failure). Of several with this file, one that stands right is taken."""
    found = _pictures(context, file)
    if not found:
        mesh = _on_a_mesh(context, file)
        if mesh:
            return None, Fault(f'"{mesh.name}" is a mesh with the picture {file} on it, so it would be in your renders', objects_at(mesh))
        return None, (False, f"No reference picture {file} in this scene")
    wrong = {obj: _way(obj, view) for obj in found}
    right = next((obj for obj, problem in wrong.items() if not problem), None)
    if right:
        return right, None
    obj = found[0]
    return None, Fault(f'"{obj.name}" with {file} {wrong[obj]}', objects_at(obj))


def reference_pictures(context, front: str, side: str, behind: str = "") -> Result:
    """Both pictures are there as empties. One stands as Numpad 1 looks at it and the other as Numpad 3 does.

    With `behind`, the name of the model, they stand behind it too: at least three quarters of its depth is before them.
    """
    found = {}
    for view, file in (("front", front), ("side", side)):
        found[view], failure = _found(context, file, view)
        if failure:
            return failure
    if not behind:
        return OK
    with rules._open_shown(context, behind) as (model, bm, failure):
        if failure:  # the checks about the model itself say so
            return OK
        points = arrays.world(model, bm)[arrays.of(bm).used].astype(float)
        # Numpad 1 looks along +Y, and Numpad 3 looks along -X.
        for view, away, place in (("front", Vector((0, 1, 0)), "a larger Location Y"), ("side", Vector((-1, 0, 0)), "a smaller Location X")):
            obj = found[view]
            if obj.empty_image_depth == "BACK":  # Blender draws it behind everything, wherever it is
                continue
            along = points @ away
            near, far = float(along.min()), float(along.max())
            if _place(obj, 0.5, 0.5).dot(away) < far - (far - near) / 4:
                return Fault(f'"{obj.name}" is not behind "{behind}" in the view of {VIEWS[view][2]}. In the tab Object, give it {place}', objects_at(obj))
    return OK


def _centimeters(length: float) -> str:
    return f"{length * 100:.{0 if length > 0.02 else 1}f} cm"


def reference_lined_up(context, front: str, side: str, ground: float, top: float, middle: float = 0.5, high: float | None = None, within: float = 0.01) -> Result:
    """Both pictures have one size, one ground line, and the middle line of the front one runs through X 0.

    `ground` and `top` are the drawn lower and upper end of the model on both pictures, and `middle` is the middle line.
    With `high` it is as high as this, in meters. `within` is how far off a line may be, as a share of the drawn height.
    """
    found = {}
    for view, file in (("front", front), ("side", side)):
        found[view], failure = _found(context, file, view)
        if failure:
            return failure
    lines = {view: (_place(obj, middle, ground), _place(obj, middle, top)) for view, obj in found.items()}
    tall = {view: up.z - low.z for view, (low, up) in lines.items()}
    for view, obj in found.items():
        wide, up = ((_place(obj, *end) - _place(obj, 0, 0)).length for end in ((1, 0), (0, 1)))
        shape = obj.data.size[0] / obj.data.size[1] if obj.data.size[1] else 1
        if abs(wide / up / shape - 1) > 0.01:
            return Fault(f'"{obj.name}" is stretched: it was scaled along one axis only', objects_at(obj))
    if high and any(abs(tall[view] / high - 1) > 0.05 for view in tall):
        view = max(tall, key=lambda one: abs(tall[one] / high - 1))
        return Fault(f'What is drawn on "{found[view].name}" is {tall[view]:.2f} m high, needs {high:g} m', objects_at(found[view]))
    reach = within * max(tall.values()) + 1e-5
    front_low, side_low = lines["front"][0], lines["side"][0]
    apart = abs(tall["front"] - tall["side"])
    if apart > reach:
        larger, smaller = sorted(found, key=tall.get, reverse=True)
        return Fault(f'"{found[larger].name}" is larger than "{found[smaller].name}": the same drawing is {_centimeters(apart)} higher on it', objects_at(found[smaller], found[larger]))
    off = side_low.z - front_low.z
    if abs(off) > reach:
        return Fault(f'The ground line of "{found["side"].name}" is {_centimeters(abs(off))} {"higher" if off > 0 else "lower"} than that of "{found["front"].name}"', objects_at(found["side"]))
    if abs(front_low.x) > reach:
        return Fault(f'The middle line of "{found["front"].name}" is {_centimeters(abs(front_low.x))} to the {"right" if front_low.x > 0 else "left"} of the middle of the grid', objects_at(found["front"]))
    return OK


def _switched_off(context, obj) -> bool:
    """Whether a click in the viewport can't take the object: its own setting, that of a collection, or it is hidden."""
    if obj.hide_select or obj.hide_viewport or not obj.visible_get(view_layer=context.view_layer):
        return True

    def closed(collection, above=False):
        above = above or collection.hide_select
        if above and obj.name in collection.objects:
            return True
        return any(closed(child, above) for child in collection.children)

    return closed(context.scene.collection)


def reference_locked(context, front: str, side: str) -> Result:
    """A click does not select a picture."""
    loose = []
    for file in (front, side):
        found = _pictures(context, file)
        if not found:
            return False, f"No reference picture {file} in this scene"
        loose += [obj for obj in found if not _switched_off(context, obj)]
    if not loose:
        return OK
    names = " and ".join(f'"{obj.name}"' for obj in loose[:2])
    return Fault(f"A click still selects {names}", objects_at(*loose))


def _crossings(flat: numpy.ndarray, axis: int, levels: list) -> dict:
    """For each level along one axis, from low to high, the lowest and the highest place on the other, each with the number of the edge that is there.

    `flat` has the two ends of every edge, each as how far right and how high.
    """
    one, two = flat[:, 0], flat[:, 1]
    low, high = flat[:, :, axis].min(axis=1), flat[:, :, axis].max(axis=1)
    begin = numpy.searchsorted(levels, low)
    many = numpy.searchsorted(levels, high, "right") - begin
    edge = numpy.repeat(numpy.arange(len(flat)), many)
    number = begin[edge] + numpy.arange(len(edge)) - numpy.repeat(numpy.cumsum(many) - many, many)
    if not len(edge):
        return {}
    # An edge along the level has both of its ends there.
    level = (high - low < 1e-9)[edge]
    part = (numpy.array(levels)[number] - one[edge, axis]) / numpy.where(level, 1, two[edge, axis] - one[edge, axis])
    start, end = one[edge, 1 - axis], two[edge, 1 - axis]
    across = start + (end - start) * part
    spots = numpy.stack((numpy.where(level, start, across), numpy.where(level, end, across)), axis=1).ravel()
    number, edge = numpy.repeat(number, 2), numpy.repeat(edge, 2)
    found, first = numpy.unique(number, return_index=True)
    ends = []
    for way in (1, -1):
        order = numpy.lexsort((way * spots, number))
        ends.append(order[numpy.searchsorted(number[order], found)])
    return {int(found[place]): tuple((float(spots[end[place]]), int(edge[end[place]])) for end in ends) for place in numpy.argsort(first)}


def _border(flat: numpy.ndarray, steps: int = 80) -> list:
    """Points on the outer line of a flat picture of edges, each with its edge: the ends of every row and column."""
    border = []
    for axis in (0, 1):
        low, high = float(flat[:, :, axis].min()), float(flat[:, :, axis].max())
        levels = [low + (high - low) * (step + 0.5) / steps for step in range(steps)]
        for number, ends in _crossings(flat, axis, levels).items():
            for spot, edge in ends:
                border.append((Vector((spot, levels[number]) if axis else (levels[number], spot)), edge))
    return border


def _nearest(point: Vector, line: list) -> float:
    """How far a point is from a closed line of corners."""
    best = None
    for one, two in zip(line, [*line[1:], line[0]]):
        along = two - one
        share = max(0.0, min(1.0, (point - one).dot(along) / along.length_squared)) if along.length_squared else 0.0
        away = (point - one - along * share).length
        best = away if best is None else min(best, away)
    return best


def _inside(point: Vector, line: list) -> bool:
    odd = False
    for one, two in zip(line, [*line[1:], line[0]]):
        if (one.y > point.y) != (two.y > point.y) and point.x < one.x + (two.x - one.x) * (point.y - one.y) / (two.y - one.y):
            odd = not odd
    return odd


def _drop(obj, bm) -> float:
    """How far the front of the model lies further back near its left and right rim than in its middle, in the mean of 9 heights."""
    mesh, world = arrays.of(bm), arrays.world(obj, bm)
    # How far right, how high, and how far back.
    tree = rules._tree_of(world[:, (0, 2, 1)], mesh.corners, mesh.count)
    one, two = (world[ends].astype(float) for ends in (mesh.corners, mesh.corners[mesh.following]))
    low, high = float(one[:, 2].min()), float(one[:, 2].max())
    drops = []
    for step in range(1, 10):
        level = low + (high - low) * step / 10
        over = (one[:, 2] > level) != (two[:, 2] > level)
        start, end = one[over], two[over]
        across = start[:, 0] + (end[:, 0] - start[:, 0]) * (level - start[:, 2]) / (end[:, 2] - start[:, 2])
        left, right = float(across.min()), float(across.max())
        middle, half = (left + right) / 2, (right - left) / 2
        hits = [tree.ray_cast(Vector((middle + half * share, level, -1e4)), Vector((0, 0, 1)))[0] for share in (-0.85, 0, 0.85)]
        if all(hits):
            drops.append((hits[0].z + hits[2].z) / 2 - hits[1].z)
    return sum(drops) / len(drops) if drops else 0.0





def outline_fits(context, name: str, picture: str, view: str, outline: list, within: float, bulge: float = 0) -> Result:
    """Seen from this side, the edge of the model lies on the drawn outline, nowhere more than `within` meters off.

    `outline` are the corners of the drawing on its picture. Both ways count: what sticks out over the line, and what
    is drawn where the model has nothing. What lies inside the outline is not looked at. But with `bulge`, the left and
    the right rim must lie at least so many meters further back than the middle, which the outline can't show.
    """
    if len(outline) < 3:
        return False, "This check has no outline"
    with rules._open_shown(context, name) as (obj, bm, failure):
        if failure:
            return failure
        paper, failure = _found(context, picture, view)
        if failure:
            return failure
        right = VIEWS[view][0]

        def flatten(point):
            return Vector((point.dot(right), point.z))

        line = [flatten(_place(paper, *corner)) for corner in outline]
        # The two points of each edge that a face has.
        ends = arrays.edges(bm)[numpy.sort(arrays.edge_numbers(bm))]
        # Every point as `flatten` has it.
        world = arrays.world(obj, bm)
        seen = numpy.stack((world @ numpy.array(right, dtype=numpy.float32), world[:, 2]), axis=1).astype(float)
        flat = seen[ends]
        border = _border(flat)
        # The model has points on every row and column, so between two of them is a small gap.
        size = max(max(place[axis] for place, _edge in border) - min(place[axis] for place, _edge in border) for axis in (0, 1))
        over = max(border, key=lambda one: _nearest(one[0], line))
        far = _nearest(over[0], line)
        drawn = [one.lerp(two, step / 12) for one, two in zip(line, [*line[1:], line[0]]) for step in range(12)]
        gaps = [(min((place - spot).length for place, _edge in border), spot) for spot in drawn]
        short, spot = max(gaps, key=lambda gap: gap[0])
        short -= size / 80
        if max(far, short) <= within:
            if bulge and _drop(obj, bm) < bulge:
                return Fault("The outline fits, but the front is flat. Only the middle comes forward, and the left and the right rim lie as far back as the thin line of the drawing", objects_at(obj))
            return OK
        if far >= short:
            spot, off = over[0], far
            what = "inside" if _inside(spot, line) else "outside"
        else:
            off = short
            # The drawn line is inside the model where the model is too large.
            what = "outside" if _within(flat, spot) else "inside"
        near = sorted(border, key=lambda one: (one[0] - spot).length)
        verts = {min(ends[edge].tolist(), key=lambda vert: (Vector(seen[vert]) - spot).length) for _place, edge in near[:3]}
        # From this side the points behind one another are one. Those move together, as a box with X-ray takes them.
        behind = arrays.of(bm).used & numpy.any([numpy.linalg.norm(seen - seen[vert], axis=1) < 1e-3 for vert in verts], axis=0)
        verts = arrays.picked(bm.verts, behind)
        low = min(point.y for point in line)
        side = _side(spot, line, view)
        up = (spot.y - low) * 100
        return Fault(f"From the {view}, the model is {_centimeters(off)} {what} the drawn line {abs(up):.0f} cm {'above' if up > -0.5 else 'below'} its lower end, {side}", mesh_at(obj, bm, verts, shown=True))


def _within(flat: numpy.ndarray, spot: Vector) -> bool:
    """Whether the model lies on all four sides of a place, as seen in this view."""
    for axis in (0, 1):
        ends = _crossings(flat, axis, [spot[axis]]).get(0)
        if not ends or not ends[0][0] < spot[1 - axis] < ends[1][0]:
            return False
    return True


def _side(spot: Vector, line: list, view: str) -> str:
    """Where on the outline a place is, in words."""
    low, high = min(point.x for point in line), max(point.x for point in line)
    share = (spot.x - low) / max(high - low, 1e-9)
    if 0.4 < share < 0.6:
        return "in the middle"
    left, right = ("on the left", "on the right") if view == "front" else ("at the front", "at the back")
    return left if share < 0.5 else right


REFERENCE_RULES = {
    "reference_pictures": reference_pictures,
    "reference_lined_up": reference_lined_up,
    "reference_locked": reference_locked,
    "outline_fits": outline_fits,
}
rules.RULES |= REFERENCE_RULES
