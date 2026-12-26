"""The rules of lesson 9-06: many objects that take all their colors from one picture of colored squares."""

from math import floor

from mathutils import Vector

from . import rules
from .places import Fault, mesh_at, objects_at
from .rules import OK, Result

# How close to a border a corner may come, as a share of the picture. Closer, Blender mixes in the next color.
BORDER = 0.002


def one_palette(context, names: list[str], picture: list[str]) -> Result:
    """All faces of all these objects have one and the same material, and this picture is its Base Color.

    `picture` is what `image_on_color` knows a picture by.
    """
    first = None
    for name in names:
        with rules._open_mesh(context, name) as (obj, bm, failure):
            if failure:
                return failure
            areas = rules._material_areas(obj, bm)
            found = [material for material in areas if material]
            if not found:
                return Fault(f'"{name}" has no material yet', objects_at(obj))
            if len(areas) > 1:
                main = max(found, key=areas.get)
                slots = [slot.material for slot in obj.material_slots]
                others = [face for face in bm.faces if slots[min(face.material_index, len(slots) - 1)] != main]
                what = f"{len(found)} materials, needs 1" if None not in areas else "an empty material slot too"
                return Fault(f'"{name}" uses {what}', mesh_at(obj, bm, others))
            tree, shaders, problem = rules._surface(obj, bm)
            images, problem = ([], problem) if problem else rules._images_behind(tree, shaders)
            problems = [problem] if problem else [rules._image_problem(obj, node, picture) for node in images]
            if "" not in problems:
                return Fault(f'"{name}": {problems[0]}', objects_at(obj))
            if first is None:
                first = name, found[0]
            elif found[0] != first[1]:
                return Fault(f'"{name}" has the material "{found[0].name}", and "{first[0]}" has "{first[1].name}"', objects_at(obj))
    return OK


def palette_squares(context, name: str, across: int = 4) -> Result:
    """In the UV map every face lies inside one square of the palette, which has `across` squares each way.

    A face may be a point there or have a size. The picture goes on outside its square, so a whole square further is fine.
    """
    with rules._open_uvs(context, name) as (obj, bm, uvs, failure):
        if failure:
            return failure
        wrong = [face for face, corners in uvs.items() if not _in_one_square(corners, across)]
        if not wrong:
            return OK
        some = "1 face" if len(wrong) == 1 else f"{len(wrong)} of {len(uvs)} faces"
        verb = "lies" if len(wrong) == 1 else "lie"
        return Fault(f'{some} of "{name}" {verb} on a border of the palette, not inside one square', mesh_at(obj, bm, wrong))


def palette_colors(context, name: str, at_least: int, across: int = 4, share: float = 0.005) -> Result:
    """The object shows `at_least` squares of the palette. A color on less than `share` of the surface does not count."""
    with rules._open_uvs(context, name) as (_obj, bm, uvs, failure):
        if failure:
            return failure
        areas = {}
        for face, corners in uvs.items():
            if not _in_one_square(corners, across):
                continue  # it shows several, and palette_squares says so
            square = _square(corners, across)
            areas[square] = areas.get(square, 0.0) + face.calc_area()
        whole = sum(face.calc_area() for face in bm.faces)
        if sum(areas.values()) < whole / 2:
            return False, f'Most of "{name}" lies on several squares at once, so its colors can\'t be counted yet'
        count = sum(area > share * whole for area in areas.values())
        if count >= at_least:
            return OK
        return False, f'"{name}" shows {count} {"color" if count == 1 else "colors"} of the palette, needs {at_least}'


def palette_apart(context, name: str, parts: dict[str, list], across: int = 4) -> Result:
    """The loose parts of a model have other colors when they are of another kind.

    `parts` has a name for each loose part, with its kind and the middle of one of its faces: {"the beam": ["wood", [0, 0, 1.3]]}. Parts of
    one kind may share a color or not. The color of a part is the one that most of its surface has.
    """
    with rules._open_uvs(context, name) as (obj, bm, uvs, failure):
        if failure:
            return failure
        found = {}
        for part, (kind, place) in parts.items():
            nearest = min(bm.faces, key=lambda face: (face.calc_center_median() - Vector(place)).length)
            if (nearest.calc_center_median() - Vector(place)).length > 0.1:
                return False, f'"{name}" is another model: it has no part where {part} should be'
            faces = _loose_part(nearest)
            areas = {}
            for face in faces:
                if _in_one_square(uvs[face], across):
                    square = _square(uvs[face], across)
                    areas[square] = areas.get(square, 0.0) + face.calc_area()
            if not areas:  # with only some faces on a border, palette_squares says so
                return False, f'{part[0].upper()}{part[1:]} of "{name}" lies on several squares at once, so its color can\'t be compared yet'
            found[part] = kind, max(areas, key=areas.get), faces
        for one, (kind, color, _faces) in found.items():
            same = {other: faces for other, (another, its, faces) in found.items() if another != kind and its == color}
            if same:
                other = next(iter(same))
                return Fault(f'"{name}": {other} has the same color as {one}', mesh_at(obj, bm, same[other]))
    return OK


def _loose_part(face) -> set:
    """All faces that hang together with this one, as L selects them."""
    faces, stack = {face}, [face]
    while stack:
        for vert in stack.pop().verts:
            new = set(vert.link_faces) - faces
            faces |= new
            stack += new
    return faces


def _square(corners: list, across: int) -> tuple:
    """The square of the palette that the middle of these corners is in."""
    middle = sum((corner for corner in corners[1:]), corners[0]) / len(corners)
    return tuple(floor(value * across) % across for value in middle)


def _in_one_square(corners: list, across: int) -> bool:
    for axis in (0, 1):
        low, high = (pick(corner[axis] for corner in corners) for pick in (min, max))
        square = floor(low * across) / across
        if low < square + BORDER or high > square + 1 / across - BORDER:
            return False
    return True


PALETTE_RULES = {"one_palette": one_palette, "palette_squares": palette_squares, "palette_colors": palette_colors, "palette_apart": palette_apart}
rules.RULES |= PALETTE_RULES
