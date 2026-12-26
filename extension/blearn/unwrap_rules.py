"""The rules of lesson 10-03: the UV map of a whole character, in which two mirrored parts may share one place."""

from collections import Counter
from math import ceil, sqrt

import numpy
from mathutils import Vector
from mathutils.kdtree import KDTree

from . import arrays, rules
from .places import Fault, mesh_at
from .press import kept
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
        overlapping = rules._overlapping(bm, uvs, share, without=_doubles(bm, uvs))
        if overlapping:
            return Fault(f"{_faces(len(overlapping), len(uvs))} on top of other faces in the UV map", mesh_at(obj, bm, arrays.picked(bm.faces, overlapping)))
        return OK


def uv_even_density(context, name: str, smallest: float = 0.7, largest: float = 1.6) -> Result:
    """Every piece of the UV map gets about as many pixels for a meter as the rest of the model.

    The middle of the model is what half of its surface has at most. A piece may be larger than that on purpose, such as a head with
    fine details, up to `largest` times. One below `smallest` times would be a blur beside its neighbor. Faces that are only a point are left to uv_area.
    """
    with rules._open_uvs(context, name) as (obj, bm, uvs, failure):
        if failure:
            return failure
        mesh, piece, shown = arrays.of(bm), rules._uv_piece(bm, uvs), ~rules._without_room(bm, uvs)
        areas = numpy.linalg.norm(arrays.normals(arrays.world(obj, bm), mesh.corners, mesh.first, mesh.count), axis=1)
        solid, flat = (numpy.bincount(piece[shown], sizes[shown], len(piece)) for sizes in (areas, abs(rules._uv_areas(bm, uvs))))
        scales = {number: sqrt(flat[number] / solid[number]) for number in numpy.flatnonzero(solid > 1e-9).tolist()}
        if not scales:
            return False, "Every face is only a point in the UV map"
        usual = _middle([(scale, float(solid[number])) for number, scale in scales.items()])
        small = [number for number, scale in scales.items() if scale < smallest * usual]
        large = [number for number, scale in scales.items() if scale > largest * usual]
        for wrong, how in ((small, "small"), (large, "large")):
            if wrong:
                what = "1 piece is" if len(wrong) == 1 else f"{len(wrong)} pieces are"
                return Fault(f"{what} too {how} in the UV map, compared with the rest of the model", mesh_at(obj, bm, arrays.picked(bm.faces, numpy.isin(piece, wrong) & shown)))
        return OK


def uv_margin(context, name: str, at_least: float = 0.002) -> Result:
    """Two pieces of the UV map lie at least this share of the picture apart, so no color runs over into the next piece.

    A piece that lies on its own mirrored twin has no gap to it and needs none. Faces that are only a point are left to uv_area.
    """
    with rules._open_uvs(context, name) as (obj, bm, uvs, failure):
        if failure:
            return failure
        mesh, piece_of = arrays.of(bm), rules._uv_piece(bm, uvs).tolist()
        cells, lines, step, near = {}, {}, at_least / 2, set()
        # The sides of faces that lie on the edge of a piece.
        rim = ~(rules._without_room(bm, uvs) | _doubles(bm, uvs))[mesh.owner]
        rim[arrays.sides(mesh).pairs[rules._uv_joined(bm, uvs)]] = False
        for face, start, end in zip(mesh.owner[rim].tolist(), uvs.flat[rim].tolist(), uvs.flat[mesh.following[rim]].tolist()):
            start, end = Vector(start), Vector(end)
            # Reset lays the faces on one pile. A line that is there already is not measured again.
            line = frozenset((round(at.x, 6), round(at.y, 6)) for at in (start, end))
            first = lines.setdefault(line, face)
            if first != face:
                if piece_of[first] != piece_of[face]:
                    near |= {first, face}
                continue
            count = min(2000, max(1, ceil((end - start).length / step)))
            for part in range(count):
                at = start.lerp(end, part / count)
                cells.setdefault((int(at.x // at_least), int(at.y // at_least)), []).append((at, piece_of[face], face))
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
            return Fault("Two pieces of the UV map nearly touch, so the color of one would show on the edge of the other", mesh_at(obj, bm, arrays.picked(bm.faces, sorted(near))))
        return OK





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


@kept
def _doubles(bm, uvs) -> numpy.ndarray:
    """Which faces are in a piece that lies on the piece that is its mirror image from left to right, each face on its twin. One of each two."""
    piece_of, middles = rules._uv_piece(bm, uvs), arrays.middles(bm)
    pieces = {int(piece[0]): piece for piece in arrays.split(piece_of)}
    sizes = Counter(len(piece) for piece in pieces.values())
    found, taken = numpy.zeros(len(piece_of), dtype=bool), set()
    if len(sizes) == len(pieces):
        return found
    tree = arrays.tree_of(middles, numpy.arange(len(middles)))
    corners = arrays.of(bm)
    flat = arrays.total(corners.owner, uvs.flat, len(piece_of)) / corners.count[:, None]
    room = 0.25 * numpy.sqrt(abs(rules._uv_areas(bm, uvs))) + 1e-6
    for number, piece in pieces.items():
        if number in taken or sizes[len(piece)] < 2:
            continue
        twins = _twins(tree, middles[piece])
        other = int(piece_of[twins[0]]) if twins else number
        if other == number or other in taken or len(pieces[other]) != len(piece) or (piece_of[twins] != other).any():
            continue
        # The middles of two faces are closer in the UV map than a quarter of the size of the face.
        if (numpy.linalg.norm(flat[piece] - flat[twins], axis=1) <= room[piece]).all():
            found[pieces[other]] = True
            taken |= {number, other}
    return found


def _twins(tree: KDTree, middles) -> list[int]:
    """The face at the mirrored place of each of these middles of faces, or nothing when one has none."""
    twins = []
    for x, y, z in middles.tolist():
        _middle, number, off = tree.find((-x, y, z))
        if off > TWIN:
            return []
        twins.append(number)
    return twins


UNWRAP_RULES = {"uv_shared_only_by_twins": uv_shared_only_by_twins, "uv_even_density": uv_even_density, "uv_margin": uv_margin}
rules.RULES |= UNWRAP_RULES
