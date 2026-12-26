"""Rules about pictures that go to a game engine: .png files beside the open file, looked at where they lie on the model.

A picture is read into `temp_data` of Blender, so nothing comes into the open file. All values are the numbers in the
file, from 0 to 1, because these are what Unity gets.
"""

import os
import re
from functools import lru_cache, wraps

import bpy
import numpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import barycentric_transform, closest_point_on_tri

from . import arrays, rules
from .press import kept
from .rules import OK, Result

# How far a number may be from the one that is asked for.
NEAR = 0.09
BLUE = (0.5, 0.5, 1.0)


class _Picture:
    """The numbers of a .png, with the few names of `bpy.types.Image` that the helpers in rules.py use."""

    is_float, channels = False, 4

    def __init__(self, path: str):
        with bpy.data.temp_data() as data:
            image = data.images.load(path)
            # As they are in the file: no color space, and no color made darker by the alpha.
            image.colorspace_settings.name, image.alpha_mode = "Non-Color", "CHANNEL_PACKED"
            self.size = tuple(image.size)
            values = numpy.empty(len(image.pixels), dtype=numpy.float32)
            image.pixels.foreach_get(values)
            values = values.reshape(self.size[1], self.size[0], -1)
        if values.shape[2] < 3:  # a gray picture
            alpha = values[:, :, 1:2] if values.shape[2] == 2 else numpy.ones_like(values)
            values = numpy.concatenate([values[:, :, :1]] * 3 + [alpha], axis=2)
        self.values = values
        self.pixels = self

    def foreach_get(self, target):
        target[:] = self.values.reshape(-1)


@lru_cache(maxsize=1)  # one of 4096 pixels takes 256 MB, for as long as Blender is open
def _read(path: str, _changed: int, _bytes: int) -> _Picture:
    return _Picture(path)


def _picture(context, file: str, least: int) -> tuple[_Picture | None, str]:
    """The picture with this name beside the open file, or why there is none to look at."""
    path = context.blend_data.filepath
    if not path:
        return None, rules._NEVER_SAVED
    found = rules._beside(path, file)
    if not found:
        return None, rules._no_file_beside(path, file)
    size = rules._png_size(found)
    if size is None:
        return None, f'"{file}" is no .png inside. Save it again with File Format set to PNG'
    if min(size[:2]) < least:
        return None, f'"{file}" is {size[0]} x {size[1]}, needs {least} x {least} or more'
    state = os.stat(found)
    try:
        return _read(found, state.st_mtime_ns, state.st_size), ""
    except Exception:  # half a file
        return None, f'"{file}" can\'t be read. Save it again'


def _newer_copy(context, file: str) -> str:
    """A second image with the same name is "a.001" in Blender, and Save As offers "a.001.png". Then the old file stays as it was."""
    path = context.blend_data.filepath
    folder, (stem, ending) = os.path.dirname(path), os.path.splitext(file)
    old, copies = rules._beside(path, file), {}
    try:
        for name in os.listdir(folder):
            if re.fullmatch(re.escape(stem) + r"\.\d{3}" + re.escape(ending), name, re.IGNORECASE):
                copies[name] = os.stat(os.path.join(folder, name)).st_mtime_ns
        if copies and (not old or max(copies.values()) > os.stat(old).st_mtime_ns):
            return max(copies, key=copies.get)
    except OSError:
        pass
    return ""


def _names_the_copy(rule):
    """The rule, which says so when it fails and the right picture may be in a newer file with a number in its name."""

    @wraps(rule)
    def judge(context, file: str, *args, **settings) -> Result:
        ok, detail = rule(context, file, *args, **settings)
        if not ok and context.blend_data.filepath and (copy := _newer_copy(context, file)):
            return False, f'{detail}. But "{copy}" is newer: save that picture again, with the name "{file}"'
        return ok, detail

    return judge


@kept
def _tree(bm) -> BVHTree:
    bm.faces.index_update()
    return BVHTree.FromBMesh(bm)


def _numbers_at(picture: _Picture, bm, uvs: dict, points: list):
    """Red, green, blue and alpha at each of these points of the surface: the mean of 3 by 3 pixels."""
    width, height = picture.size
    tree, points = _tree(bm), [Vector(point) for point in points]
    nearest = [tree.find_nearest(point)[2] for point in points]
    mesh, (corners, face) = arrays.of(bm), arrays.triangles(bm)
    triangles = {
        number: [
            ([Vector(place) for place in mesh.points[mesh.corners[three]].tolist()], [Vector((*place, 0)) for place in uvs.flat[three].tolist()])
            for three in corners[numpy.searchsorted(face, number) : numpy.searchsorted(face, number, "right")]
        ]
        for number in set(nearest)
    }
    found = []
    for point, number in zip(points, nearest):
        solid, flat = min(triangles[number], key=lambda one: (closest_point_on_tri(point, *one[0]) - point).length_squared)
        if (solid[1] - solid[0]).cross(solid[2] - solid[0]).length > 1e-12:
            place = barycentric_transform(closest_point_on_tri(point, *solid), *solid, *flat)
        else:  # Extrude and a right click leave faces without an area
            place = min(zip(solid, flat), key=lambda corner: (corner[0] - point).length_squared)[1]
        column, row = int((place.x % 1) * width), int((place.y % 1) * height)
        near = numpy.ix_([(row + step) % height for step in (-1, 0, 1)], [(column + step) % width for step in (-1, 0, 1)])
        found.append(picture.values[near].mean(axis=(0, 1)))
    return numpy.array(found)


def _parts(context, name: str, picture: _Picture, parts: dict) -> tuple[dict, Result | None]:
    """The numbers of the picture on each part of the model, by the name of the part. A part has points `at`.

    They count from the middle of the model's lower side, so an origin at another place changes nothing.
    """
    with rules._open_uvs(context, name) as (_obj, bm, uvs, failure):
        if failure:
            return {}, failure
        mesh = arrays.of(bm)
        low, high = (Vector(pick(mesh.points[mesh.used], axis=0)) for pick in (numpy.min, numpy.max))
        foot = Vector(((low.x + high.x) / 2, (low.y + high.y) / 2, low.z))
        return {part: _numbers_at(picture, bm, uvs, [foot + Vector(point) for point in wanted["at"]]) for part, wanted in parts.items()}, None


def _hex(color) -> str:
    return "#" + "".join(f"{round(float(value) * 255):02X}" for value in color[:3])


def _off(color, one, other) -> float:
    """How far a color is from the way between two colors."""
    color, one, other = (numpy.array(value, dtype=float) for value in (color, one, other))
    way = other - one
    along = numpy.clip(numpy.dot(color - one, way) / max(numpy.dot(way, way), 1e-9), 0, 1)
    return float(numpy.abs(color - one - along * way).max())


def _bytes_of(code: str) -> list[float]:
    return [int(code[place : place + 2], 16) / 255 for place in (1, 3, 5)]


def picture_colors(context, file: str, name: str, parts: dict, least: int = 512) -> Result:
    """The picture must have the color of each part of the model, without light and shadow.

    A part has points `at` on the model and `colors`: one Hex code, or two for a pattern that goes from one to the other.
    """
    picture, problem = _picture(context, file, least)
    if problem:
        return False, problem
    found, failure = _parts(context, name, picture, parts)
    if failure:
        return failure
    for part, wanted in parts.items():
        ends = [_bytes_of(code) for code in wanted["colors"]]
        for color in found[part]:
            if _off(color[:3], ends[0], ends[-1]) <= NEAR:
                continue
            if color[:3].max() < 0.03:
                return False, f'"{file}" is black on the {part}. Put the color into Surface and bake with Combined. The bake type Diffuse leaves metal out'
            if numpy.abs(color[:3] - BLUE).max() <= NEAR:
                return False, f'"{file}" is light blue like a normal map on the {part}. Set Bake Type to Combined and bake it again'
            return False, f'"{file}" is {_hex(color)} on the {part}, needs about {" to ".join(wanted["colors"])}'
    return OK


def picture_packed(context, file: str, name: str, parts: dict, least: int = 512) -> Result:
    """The picture must have Metallic in its colors and Smoothness, which is 1 minus Roughness, in its alpha.

    A part has points `at` on the model, `metallic` and `smoothness`.
    """
    picture, problem = _picture(context, file, least)
    if problem:
        return False, problem
    found, failure = _parts(context, name, picture, parts)
    if failure:
        return failure
    alphas = {part: float(numbers[:, 3].mean()) for part, numbers in found.items()}
    smooth = {part: wanted["smoothness"] for part, wanted in parts.items()}
    if min(alphas.values()) > 0.98:
        return False, f'"{file}" has no Smoothness in it: its alpha is 1 everywhere. Bake it with Combined, with Mix Shader in Surface'
    if max(alphas.values()) < 0.02:
        return False, f'"{file}" is empty on "{name}". Bake it again'
    if all(abs(alphas[part] - 1 + smooth[part]) <= NEAR for part in parts):
        return False, f'The alpha of "{file}" is Roughness and not Smoothness. Metallic belongs in the first Shader of Mix Shader and Transparent BSDF in the second'
    for part, wanted in parts.items():
        for number in found[part]:
            metallic, alpha = float(number[:3].mean()), float(number[3])
            if abs(alpha - wanted["smoothness"]) > NEAR:
                return False, f'The alpha of "{file}" is {alpha:.2f} on the {part}, needs {wanted["smoothness"]:.2f}, which is 1 minus Roughness'
            if float(number[:3].max() - number[:3].min()) > NEAR:
                return False, f'"{file}" is {_hex(number)} on the {part}. Metallic is a gray, so a color is in it'
            if abs(metallic - wanted["metallic"]) > NEAR:
                if abs(metallic - wanted["metallic"] * wanted["smoothness"]) <= NEAR and wanted["metallic"] > 0.5:
                    return False, f'Metallic is {metallic:.2f} on the {part}, needs {wanted["metallic"]:.2f}. Make the picture again with a tick at 32-bit Float'
                return False, f'Metallic is {metallic:.2f} on the {part}, needs {wanted["metallic"]:.2f}'
    return OK


def picture_normals(context, file: str, name: str, least: int = 512, rough: float = 0.01) -> Result:
    """The picture must be a normal map of the model: mostly light blue, stored as plain numbers, and with bumps in it."""
    picture, problem = _picture(context, file, least)
    if problem:
        return False, problem
    with rules._open_uvs(context, name) as (_obj, bm, uvs, failure):
        if failure:
            return failure
        colors = rules._colors_on(picture, bm, uvs)
    middle = numpy.median(colors, axis=0)
    if numpy.abs(middle - (0.735, 0.735, 1.0)).max() < 0.06:
        return False, f'"{file}" is too pale, because Color Space was not Non-Color. Make the picture again, set Color Space to Non-Color, and then bake'
    if numpy.abs(middle - BLUE).max() > 0.08:
        return False, f'"{file}" is {_hex(middle)} on most of "{name}", and a normal map is light blue. Put BSDF into Surface and bake with Normal'
    if float(numpy.abs(colors[:, :2] - middle[:2]).mean()) < rough:
        return False, f'"{file}" is the same blue everywhere, so no bumps are in it. Normal of the group must go into Normal of Principled BSDF'
    return OK


TEXTURE_EXPORT_RULES = {rule.__name__: _names_the_copy(rule) for rule in (picture_colors, picture_packed, picture_normals)}

rules.RULES |= TEXTURE_EXPORT_RULES
