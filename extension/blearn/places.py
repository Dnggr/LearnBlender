"""Where a problem is, for the button Show me.

A rule that knows the place fails with a `Fault` instead of a plain (False, detail). It works out both from the same
parts, so what it says and what is selected can't disagree. The rules in `WHOLE` are about one object or bone as a
whole, which their check already names.

A place counts only for the scene as it is at that moment. Show me runs the rule again and never uses an older one.
"""

from collections.abc import Iterable
from contextlib import contextmanager
from typing import NamedTuple

import bmesh
import bpy
from bmesh.types import BMEdge, BMFace, BMVert
from mathutils.kdtree import KDTree


class Place(NamedTuple):
    """What to select. The first object becomes the active one, and only it has parts."""

    objects: tuple[str, ...]
    kind: str = "OBJECT"  # or "VERT", "EDGE", "FACE" and "BONE"
    parts: tuple = ()  # the numbers in the mesh, or the names of the bones
    hidden: int = 0  # how many more parts are at fault and hidden in Edit Mode


class Fault(tuple):
    """A failed result that knows its place. It is (False, detail), like that of every other rule."""

    place: Place | None

    def __new__(cls, detail: str, place: Place | None):
        fault = super().__new__(cls, (False, detail))
        fault.place = place
        return fault


def objects_at(*objects) -> Place | None:
    """The place of whole objects. None among them doesn't count."""
    names = dict.fromkeys(obj.name for obj in objects if obj is not None)
    return Place(tuple(names)) if names else None


def bones_at(rig, names: Iterable[str]) -> Place | None:
    """The place of some bones of an armature. A name without a bone doesn't count."""
    if rig is None or rig.type != "ARMATURE":
        return None
    found = rig.data.edit_bones if rig.data.is_editmode else rig.data.bones
    names = tuple(dict.fromkeys(name for name in names if name in found))
    return Place((rig.name,), "BONE", names) if names else None


_KINDS = {BMVert: ("VERT", "verts"), BMEdge: ("EDGE", "edges"), BMFace: ("FACE", "faces")}


def mesh_at(obj, bm, parts: Iterable, shown: bool = False) -> Place | None:
    """The place of some faces, edges or points of `bm`, all of one kind.

    With `shown`, `bm` can be what the modifiers make of the mesh. Only the parts that the mesh itself has can be
    selected. So there is no place when a modifier made all of them.
    """
    parts = set(parts)
    if not parts:
        return None
    kind, which = _KINDS[type(next(iter(parts)))]
    if shown and any(modifier.show_viewport for modifier in obj.modifiers):
        with _own_mesh(obj) as own:
            return _place(obj, kind, _found_again(bm, parts, own, which))
    return _place(obj, kind, {number: part.hide for number, part in enumerate(getattr(bm, which)) if part in parts})


def points_at(obj, numbers: Iterable[int]) -> Place | None:
    """The place of some points of a mesh, by their numbers in it."""
    numbers = set(numbers)
    with _own_mesh(obj) as own:
        return _place(obj, "VERT", {number: vert.hide for number, vert in enumerate(own.verts) if number in numbers})


def _place(obj, kind: str, hidden: dict[int, bool]) -> Place | None:
    if not hidden:
        return None
    return Place((obj.name,), kind, tuple(number for number, hides in hidden.items() if not hides), sum(hidden.values()))


@contextmanager
def _own_mesh(obj):
    """The mesh of the object without its modifiers, to read."""
    if obj.data.is_editmode:
        yield bmesh.from_edit_mesh(obj.data)
        return
    bm = bmesh.new()
    try:
        bm.from_mesh(obj.data)
        yield bm
    finally:
        bm.free()


def _found_again(made, parts: set, own, which: str) -> dict[int, bool]:
    """The numbers in the mesh itself of parts of what the modifiers made, and whether each is hidden."""
    if all(len(getattr(made, kind)) == len(getattr(own, kind)) for kind in ("verts", "edges", "faces")):
        # The modifiers only move points, as an armature does, and leave their order.
        return {number: mine.hide for number, (part, mine) in enumerate(zip(getattr(made, which), getattr(own, which))) if part in parts}
    # A modifier that adds copies leaves the first one in its place.
    verts = list(own.verts)
    tree = KDTree(len(verts))
    for number, vert in enumerate(verts):
        tree.insert(vert.co, number)
    tree.balance()
    numbers = {mine: number for number, mine in enumerate(getattr(own, which))}
    found = {}
    for part in parts:
        spots = [{verts[number] for _co, number, _off in tree.find_range(vert.co, 1e-4)} for vert in _verts(part)]
        near = spots[0] if which == "verts" else {mine for vert in spots[0] for mine in getattr(vert, f"link_{which}")}
        for mine in near:
            corners = set(_verts(mine))
            if len(corners) == len(spots) and not any(corners.isdisjoint(spot) for spot in spots):
                found[numbers[mine]] = mine.hide
    return found


def _verts(part) -> list:
    return [part] if isinstance(part, BMVert) else list(part.verts)


def together(places: Iterable[Place | None]) -> Place | None:
    """One place for several problems: all the objects when each is about a whole one, or else the first place."""
    places = [place for place in places if place]
    if places and all(place.kind == "OBJECT" for place in places):
        return Place(tuple(dict.fromkeys(name for place in places for name in place.objects)))
    return places[0] if places else None


# The rules that are about one thing as a whole: how large it is, where it is or how it is set. Behind each is the key
# of the check that names it. A rule about a clip can be about a bone, or about the object when the check names none.
WHOLE = {
    **dict.fromkeys(("scale_applied", "round_shape", "box_shape", "box_size", "height_and_width", "proportion"), "name"),
    **dict.fromkeys(("stands_on", "stands_beside", "stands_on_grid", "stands_on_ground", "turned_from"), "name"),
    **dict.fromkeys(("pivot_below", "origin_below", "looks_front", "hidden_in_render", "material_on_faces"), "name"),
    **dict.fromkeys(("kit_size", "kit_origin", "kit_detail"), "name"),
    **dict.fromkeys(("hangs_on_bone", "only_modifiers", "follows_rig"), "name"),
    **dict.fromkeys(("light_aimed", "light_from", "light_bright", "light_weaker", "light_tone"), "light"),
    **dict.fromkeys(("camera_frames", "camera_lens", "camera_raised", "camera_focus"), "camera"),
    **dict.fromkeys(("bone_looks_at", "bone_copies", "bone_has_ik", "bone_limited", "bone_moved", "bones_front_back"), "bone"),
    **dict.fromkeys(("channel_moves", "travels", "turns", "soft_ends", "rises", "spins_evenly", "squash", "jump"), "bone"),
}
# What a check compares its object with. While that is missing, the problem is there and not at the object.
_COMPARED = {"other": "MESH", "on": "MESH", "than": "LIGHT", "rig": "ARMATURE"}
_COMPARED_BONES = ("bone", "source", "target", "pole")


def place_of(context, check: dict, result: tuple) -> Place | None:
    """Where the problem of a failed check is, or None when there is nothing sensible to select."""
    if isinstance(result, Fault):
        return result.place
    objects = context.scene.objects
    if check["rule"] not in WHOLE:
        return None
    if any(key in check and getattr(objects.get(check[key]), "type", None) != kind for key, kind in _COMPARED.items()):
        return None
    if check.get("action") and check["action"] not in bpy.data.actions:
        return None
    named = WHOLE[check["rule"]]
    if named == "camera":
        model = objects.get(check.get("name", ""))
        return None if "name" in check and (model is None or model.type != "MESH") else objects_at(context.scene.camera)
    rig = objects.get(check.get("rig") or check.get("object") or "")
    bones = [check[key] for key in _COMPARED_BONES if key in check]
    if len(getattr(bones_at(rig, bones), "parts", ())) < len(set(bones)):
        return None
    if named == "bone":
        return bones_at(rig, check.get("bones") or bones[:1]) or objects_at(rig)
    return objects_at(objects.get(check[named]))
