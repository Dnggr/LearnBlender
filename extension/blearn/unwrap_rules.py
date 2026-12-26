"""The rules of lesson 10-03: the UV map of a whole character, in which two mirrored parts may share one place."""

from math import ceil, sqrt

from mathutils import Vector
from mathutils.kdtree import KDTree

from . import rules
from .places import Fault, mesh_at
from .rules import OK, Result

# How far the mirrored twin of a face may be from where it should be, in meters.
TWIN = 0.002


def uv_shared_only_by_twins(context, name: str, share: float = 0.02) -> Result:
    """No two faces share a place in the UV map, except the left and the right of a part, laid on each other exactly.

    A left and a right glove with the same picture on both are half the work and half the space. So a piece may lie on the
    piece that is its mirror image, if every face lies on its own twin. Any other overlap is a mistake.
    """
    with rules._open_uvs(context, name) as (obj, bm, uvs, failure):
        if failure:
            return failure
        hidden = {face for piece in _doubles(bm, uvs) for face in piece}
        triangles = []
        for face, corners in rules._uv_triangles(bm, uvs):
            area = rules._cross(corners[1] - corners[0], corners[2] - corners[0]) / 2
            if face not in hidden and abs(area) > 1e-10:
                triangles.append((face, [(point.x, point.y) for point in (corners if area > 0 else corners[::-1])], abs(area)))
        overlapping = rules._overlapping(triangles, share)
        if overlapping:
            return Fault(f"{_faces(len(overlapping), len(uvs))} on top of other faces in the UV map", mesh_at(obj, bm, overlapping))
        return OK


def uv_even_density(context, name: str, smallest: float = 0.7, largest: float = 1.6) -> Result:
    """Every piece of the UV map gets about as many pixels for a meter as the rest of the model.

    The middle of the model is what half of its surface has at most. A piece may be larger than that on purpose, such as a head with
    fine details, up to `largest` times. One below `smallest` times would be a blur beside its neighbor. Faces that are only a point are left to uv_area.
    """
    with rules._open_uvs(context, name) as (obj, bm, uvs, failure):
        if failure:
            return failure
        scales, empty = [], rules._without_room(bm, uvs)
        for piece in ([face for face in piece if face not in empty] for piece in _pieces(bm, uvs)):
            solid = sum(rules._area_normal([obj.matrix_world @ vert.co for vert in face.verts]).length for face in piece)
            flat = sum(abs(rules._uv_face_area(uvs[face])) for face in piece)
            if solid > 1e-9:
                scales.append((sqrt(flat / solid), piece, solid))
        if not scales:
            return False, "Every face is only a point in the UV map"
        usual = _middle([(scale, solid) for scale, _piece, solid in scales])
        small = [piece for scale, piece, _solid in scales if scale < smallest * usual]
        large = [piece for scale, piece, _solid in scales if scale > largest * usual]
        for wrong, how in ((small, "small"), (large, "large")):
            if wrong:
                what = "1 piece is" if len(wrong) == 1 else f"{len(wrong)} pieces are"
                return Fault(f"{what} too {how} in the UV map, compared with the rest of the model", mesh_at(obj, bm, [face for piece in wrong for face in piece]))
        return OK


def uv_margin(context, name: str, at_least: float = 0.002) -> Result:
    """Two pieces of the UV map lie at least this share of the picture apart, so no color runs over into the next piece.

    A piece that lies on its own mirrored twin has no gap to it and needs none. Faces that are only a point are left to uv_area.
    """
    with rules._open_uvs(context, name) as (obj, bm, uvs, failure):
        if failure:
            return failure
        hidden = rules._without_room(bm, uvs).union(*_doubles(bm, uvs))
        joined = rules._joined_edges(bm, uvs)
        cells, lines, step = {}, {}, at_least / 2
        near, owner = set(), {face: number for number, piece in enumerate(rules._uv_pieces(bm, joined)) for face in piece}
        for face, corners in uvs.items():
            if face in hidden:
                continue
            for edge, start, end in zip((loop.edge for loop in face.loops), corners, (*corners[1:], corners[0])):
                if edge in joined:
                    continue
                # Reset lays the faces on one pile. A line that is there already is not measured again.
                line = frozenset((round(at.x, 6), round(at.y, 6)) for at in (start, end))
                first = lines.setdefault(line, face)
                if first is not face:
                    if owner[first] != owner[face]:
                        near |= {first, face}
                    continue
                count = min(2000, max(1, ceil((end - start).length / step)))
                for part in range(count):
                    at = start.lerp(end, part / count)
                    cells.setdefault((int(at.x // at_least), int(at.y // at_least)), []).append((at, owner[face], face))
        for (column, row), points in cells.items():
            points = [point for point in points if point[2] not in near]  # one neighbor is enough
            if not points:
                continue
            around = [point for across in (-1, 0, 1) for up in (-1, 0, 1) for point in cells.get((column + across, row + up), ())]
            if len({piece for _at, piece, _face in around}) < 2:
                continue
            for at, piece, face in points:
                if face not in near and any(piece != its_piece and (at - other).length < 0.9 * at_least for other, its_piece, _its_face in around):
                    near.add(face)
        if near:
            return Fault("Two pieces of the UV map nearly touch, so the color of one would show on the edge of the other", mesh_at(obj, bm, near))
        return OK


def _pieces(bm, uvs: dict) -> list[list]:
    return rules._uv_pieces(bm, rules._joined_edges(bm, uvs))


def _faces(count: int, of: int) -> str:
    return "1 face lies" if count == 1 else f"{count} of {of} faces lie"


def _middle(found: list) -> float:
    """The value that has half of the weight below it."""
    half, so_far = sum(weight for _value, weight in found) / 2, 0.0
    for value, weight in sorted(found):
        so_far += weight
        if so_far > half:
            return value
    return max(value for value, _weight in found)


def _doubles(bm, uvs: dict) -> list[list]:
    """The pieces that lie on the piece that is their mirror image from left to right, each face on its twin. One of each two."""
    faces = list(bm.faces)
    middles = {face: face.calc_center_median() for face in faces}
    tree = KDTree(len(faces))
    for number, face in enumerate(faces):
        tree.insert(middles[face], number)
    tree.balance()

    def twin(face):
        _middle, number, off = tree.find((-middles[face].x, middles[face].y, middles[face].z))
        return faces[number] if off <= TWIN else None

    pieces = _pieces(bm, uvs)
    owner = {face: number for number, piece in enumerate(pieces) for face in piece}
    found, taken = [], set()
    for number, piece in enumerate(pieces):
        if number in taken:
            continue
        twins = {face: twin(face) for face in piece}
        others = {owner.get(other) for other in twins.values()}
        if None in others or len(others) != 1:
            continue
        other = others.pop()
        if other == number or other in taken or len(pieces[other]) != len(piece):
            continue
        if all(_lies_on(uvs[face], uvs[its]) for face, its in twins.items()):
            found.append(pieces[other])
            taken |= {number, other}
    return found


def _lies_on(corners: list, others: list) -> bool:
    """The middles of two faces are closer in the UV map than a quarter of the size of the face."""
    middle, other = (sum(places, Vector((0, 0))) / len(places) for places in (corners, others))
    return (middle - other).length <= 0.25 * sqrt(abs(rules._uv_face_area(corners))) + 1e-6


UNWRAP_RULES = {"uv_shared_only_by_twins": uv_shared_only_by_twins, "uv_even_density": uv_even_density, "uv_margin": uv_margin}
rules.RULES |= UNWRAP_RULES
