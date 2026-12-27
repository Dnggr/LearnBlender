"""The rules of lesson 10-04: a whole character that is painted on one picture, and the file of that picture."""

import os
from array import array

import bpy
import numpy

from . import arrays, rules
from .places import Fault, mesh_at, objects_at
from .rules import OK, Result

# How far apart two tones must be in red, green or blue as the screen shows them, from 0 to 1. Closer, they look like one from some steps away.
APART = 0.1
# In the dark an eye tells smaller steps apart, down to this one. A part is dark when its brightest tone is below BRIGHT.
APART_DARK, BRIGHT = 0.05, 0.8


def one_painted_material(context, name: str) -> Result:
    """Every face has one and the same material, and its color comes from a picture."""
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
            what = "faces without a material too" if None in areas else f"{len(found)} materials, needs 1"
            return Fault(f'"{name}" has {what}', mesh_at(obj, bm, others))
        _image, problem = rules._picture_on(obj, bm)
        return Fault(problem, objects_at(obj)) if problem else OK


def picture_beside_file(context, name: str) -> Result:
    """The picture is a file of its own in the folder of the Blender file, or in a folder in there, as it is painted now."""
    with rules._open_mesh(context, name) as (obj, bm, failure):
        if failure:
            return failure
        image, problem = rules._picture_on(obj, bm)
        if problem:
            return False, problem
    called = f'The picture "{image.name}"'
    if not bpy.data.filepath:
        return False, "The Blender file is not saved yet, so it has no folder"
    if image.source != "FILE" or not image.filepath:
        return False, f"{called} is only inside the Blender file, not a file of its own"
    file = os.path.realpath(bpy.path.abspath(image.filepath, library=image.library))
    if not os.path.isfile(file):
        return False, f"The file of the picture, {os.path.basename(file)}, is not there"
    if image.is_dirty:
        return False, f"{called} has new paint that is not saved"
    home = os.path.realpath(os.path.dirname(bpy.data.filepath))
    try:
        inside = os.path.commonpath([home, file]) == home
    except ValueError:  # another drive of Windows
        inside = False
    return OK if inside else (False, f"{called} is in another folder than the Blender file")


def painted_parts(context, name: str, parts: list[dict], share: float = 0.004) -> Result:
    """Each of these parts of the model shows at least so many tones.

    A part is {"part": "The hair", "low": [x, y, z], "high": [x, y, z], "tones": 3}: the faces whose middle lies in that
    box, in the coordinates of the mesh. X counts from the middle to both sides. A tone counts when it covers `share` of the part.
    """
    with rules._open_uvs(context, name) as (obj, bm, uvs, failure):
        if failure:
            return failure
        image, problem = rules._picture_on(obj, bm)
        if problem:
            return Fault(problem, objects_at(obj))
        if image.size[0] * image.size[1] > 4 * rules._MAX_PIXELS:
            return False, f"The picture is {image.size[0]} by {image.size[1]} pixels. 2048 by 2048 is enough"
        read = _Read(image)
        for wanted in parts:
            middles = numpy.abs(arrays.middles(bm).astype(float) * (1, 0, 0)) + arrays.middles(bm) * (0, 1, 1)
            faces = arrays.picked(bm.faces, ((middles >= wanted["low"]) & (middles <= wanted["high"])).all(axis=1))
            if not faces:
                return False, f'"{name}" is another model: it has nothing in the place of {wanted["part"].lower()}'
            colors = rules._colors_on(read, _Some(bm, faces), uvs)
            shares = rules._color_shares(colors, _apart(colors))
            tones = sum(one >= share for one in shares)
            if tones < wanted["tones"]:
                has = "only one color" if tones < 2 else f"only {tones} tones, needs {wanted['tones']}"
                return Fault(f"{wanted['part']}: {has}", mesh_at(obj, bm, faces))
        return OK


def no_bare_paint(context, name: str, at_most: float = 0.01) -> Result:
    """No part of the model still shows the picture as New makes it, plain black. A picture that started in a color is never bare."""
    with rules._open_uvs(context, name) as (obj, bm, uvs, failure):
        if failure:
            return failure
        image, problem = rules._picture_on(obj, bm)
        if problem:
            return False, problem
        if max(image.generated_color[:3]) > 0.002 or image.size[0] * image.size[1] > 4 * rules._MAX_PIXELS:
            return OK
        bare = (rules._colors_on(image, bm, uvs, 8000) < 0.002).all(axis=1).mean()
        if bare > at_most:
            return False, f'{max(bare, 0.01):.0%} of "{name}" has no paint yet: it is plain black'
        return OK


# What these say about the paint can only be right when the material shows a picture. `shaded` is in finish_rules.
ABOUT_THE_PICTURE = {"painted_parts", "no_bare_paint", "picture_beside_file", "shaded"}


def no_picture_to_judge(context, check: dict) -> bool:
    """Whether a check about the paint has no picture to look at. The check of the material gives the advice then."""
    if check["rule"] not in ABOUT_THE_PICTURE:
        return False
    with rules._open_mesh(context, check["name"]) as (obj, bm, failure):
        return not failure and bool(rules._picture_on(obj, bm)[1])


def _apart(colors) -> float:
    """How far apart two tones of a part must be. The same paint at half the brightness has as many tones as before."""
    brightest = float(numpy.quantile(colors.max(axis=1), 0.98))
    return min(APART, max(APART_DARK, APART * brightest / BRIGHT))


class _Read:
    """The pixels of a picture, read once for many parts. It answers like the picture itself."""

    def __init__(self, image):
        self.size, self.channels, self.is_float = tuple(image.size), image.channels, image.is_float
        self.pixels = self
        self.values = array("f", bytes(4 * self.size[0] * self.size[1] * self.channels))
        image.pixels.foreach_get(self.values)

    def foreach_get(self, values):
        values[:] = self.values


class _Some:
    """Some faces of a mesh, for a rule that reads the picture on them."""

    def __init__(self, bm, faces):
        bm.faces.index_update()
        chosen = numpy.zeros(len(bm.faces), dtype=bool)
        chosen[[face.index for face in faces]] = True
        corners, face = arrays.triangles(bm)
        self.triangles = corners[chosen[face]]


FIGHTER_PAINT_RULES = {
    "one_painted_material": one_painted_material,
    "picture_beside_file": picture_beside_file,
    "painted_parts": painted_parts,
    "no_bare_paint": no_bare_paint,
}
rules.RULES |= FIGHTER_PAINT_RULES
