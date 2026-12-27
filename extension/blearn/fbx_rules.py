"""The rules of level 8: a prop that is ready for Unity, and what is inside the .fbx that the learner exported.

The file is read again with the parser of Blender's own FBX add-on, so these rules see what Unity gets, whatever the
learner clicked in the export window. The file must be in the folder of the open .blend.
"""

import itertools
import os
from functools import lru_cache
from math import radians

import numpy as np
from mathutils import Euler, Vector

from . import rules
from .rules import OK, Result

# One second in an FBX file.
SECOND = 46186158000
# What an empty and an armature are in the file. A bone is a "LimbNode".
OBJECT_KINDS = {"Mesh", "Null", "Root", "Camera", "Light"}
SIDES = {"to the front": (0, -1, 0), "to the back": (0, 1, 0), "to the right": (1, 0, 0), "to the left": (-1, 0, 0), "up": (0, 0, 1), "down": (0, 0, -1)}
# Within 10 degrees, faces look the same way.
FACING = 0.985


class _File:
    """What an .fbx holds, with sizes in meters."""

    def __init__(self, path: str):
        from io_scene_fbx import parse_fbx

        root, _version = parse_fbx.parse(path)
        parts = {part.id: part for part in root.elems}
        # Everything in the file is in centimeters, times this.
        self.unit = _settings(parts[b"GlobalSettings"]).get("UnitScaleFactor", [1.0])[0]
        things = parts[b"Objects"].elems
        models = {thing.props[0] for thing in things if thing.id == b"Model"}
        above = {link.props[2] for link in parts[b"Connections"].elems if link.props[1] in models}
        names = {}
        self.objects, self.bones = {}, []
        for thing in things:
            if thing.id != b"Model":
                continue
            name, kind = _name(thing), thing.props[2].decode()
            names[thing.props[0]] = name
            if kind == "LimbNode":
                self.bones.append(name)
            elif kind in OBJECT_KINDS:
                settings = _settings(thing)
                self.objects[name] = {
                    "kind": kind,
                    "place": settings.get("Lcl Translation", [0.0] * 3),
                    "turn": settings.get("Lcl Rotation", [0.0] * 3),
                    "scale": settings.get("Lcl Scaling", [1.0] * 3),
                    "size": None,
                    "far": None,
                    "triangles": None,
                    "faces": {},
                    "map": None,
                    "loose": None,
                    "alone": thing.props[0] not in above,
                }
        shapes = {thing.props[0]: thing for thing in things if thing.id == b"Geometry"}
        held = _held(things, parts[b"Connections"].elems)
        colors = {thing.props[0]: _name(thing) for thing in things if thing.id == b"Material"}
        # The slots of an object, in the order of the lines that connect them.
        slots = {}
        for link in parts[b"Connections"].elems:
            if link.props[1] in colors:
                slots.setdefault(link.props[2], []).append(colors[link.props[1]])
        for link in parts[b"Connections"].elems:
            child, parent = link.props[1:3]
            if child in shapes and names.get(parent) in self.objects:
                thing = self.objects[names[parent]]
                thing["size"] = self._size(shapes[child], thing["scale"])
                thing["far"] = from_middle(np.array(_part(shapes[child], b"Vertices")).reshape(-1, 3) * thing["scale"] * self.unit / 100)
                thing["triangles"] = _triangles(shapes[child])
                thing["faces"] = _faces(shapes[child], slots.get(parent, []), thing["turn"])
                thing["map"] = _map(shapes[child])
                thing["loose"] = len(_part(shapes[child], b"Vertices")) // 3 - len(held.get(child, ()))
        self.clips = {_name(thing): _settings(thing).get("LocalStop", [0])[0] / SECOND for thing in things if thing.id == b"AnimationStack"}

    def _size(self, shape, scale) -> list[float]:
        """The lengths of the box around a mesh along its own axes."""
        points = next(part.props[0] for part in shape.elems if part.id == b"Vertices")
        return [(max(points[axis::3]) - min(points[axis::3])) * abs(scale[axis]) * self.unit / 100 for axis in range(3)]


def from_middle(points):
    """How far each point is from the middle of all points. The axes in the file are others, and this is the same in both."""
    return np.linalg.norm(points - points.mean(axis=0), axis=1) if len(points) else np.empty(0)


def _triangles(shape) -> int:
    """How many triangles the faces of a mesh make. The last corner of each face is written as a number below 0."""
    corners = next(part.props[0] for part in shape.elems if part.id == b"PolygonVertexIndex")
    return len(corners) - 2 * sum(corner < 0 for corner in corners)


def _faces(shape, slots: list[str], turn: list[float]) -> dict[str, Vector]:
    """Where the faces with each material look, as in Blender, where Z is up. In the file Y is up."""
    points = _part(shape, b"Vertices")
    points = [Vector(points[start : start + 3]) for start in range(0, len(points), 3)]
    layer = next((part for part in shape.elems if part.id == b"LayerElementMaterial"), None)
    numbers = _part(layer, b"Materials") if layer else []
    # One number stands for all faces, or each face has its own.
    each = layer and _part(layer, b"MappingInformationType") == b"ByPolygon"
    turned = Euler([radians(angle) for angle in turn]).to_matrix()
    ways, corners, face = {}, [], 0
    for corner in _part(shape, b"PolygonVertexIndex"):
        corners.append(points[corner if corner >= 0 else -corner - 1])
        if corner >= 0:
            continue
        number = numbers[face if each else 0] if numbers else 0
        if number < len(slots):
            x, y, z = turned @ rules._area_normal(corners)
            ways[slots[number]] = ways.get(slots[number], Vector()) + Vector((x, -z, y))
        corners, face = [], face + 1
    return ways


def _held(things, links) -> dict[int, set[int]]:
    """For each mesh, the points that follow a bone. A cluster holds those of one bone, and a skin holds the clusters of a mesh."""
    clusters = {thing.props[0]: thing for thing in things if thing.id == b"Deformer" and thing.props[2] == b"Cluster"}
    above = {link.props[1]: link.props[2] for link in links}
    held = {}
    for number, cluster in clusters.items():
        points = next((part.props[0] for part in cluster.elems if part.id == b"Indexes"), ())
        held.setdefault(above.get(above.get(number)), set()).update(points)
    return held


def _map(shape) -> list[tuple[float, float]] | None:
    """The place of each corner of each face in the first UV map, or None without a map."""
    layer = next((part for part in shape.elems if part.id == b"LayerElementUV"), None)
    if layer is None:
        return None
    places = _part(layer, b"UV")
    if not any(part.id == b"UVIndex" for part in layer.elems):
        return list(zip(places[::2], places[1::2]))
    return [(places[2 * number], places[2 * number + 1]) if number >= 0 else (0.0, 0.0) for number in _part(layer, b"UVIndex")]


def _part(thing, name: bytes):
    """What stands in a part of a part of the file."""
    return next(part.props[0] for part in thing.elems if part.id == name)


def _name(thing) -> str:
    return thing.props[1].split(b"\0")[0].decode("utf-8", "replace")


def _settings(thing) -> dict[str, list]:
    """The values in the settings of a part of the file."""
    found = next((part for part in thing.elems if part.id == b"Properties70"), None)
    return {line.props[0].decode(): list(line.props[4:]) for line in found.elems} if found else {}


@lru_cache(maxsize=4)
def _read(path: str, _changed: int, _bytes: int) -> _File:
    return _File(path)


def _file(context, file: str) -> tuple[_File | None, Result | None]:
    """An exported file beside the open one, and why there is none to look at."""
    path = context.blend_data.filepath
    if not path:
        return None, (False, rules._NEVER_SAVED)
    found = rules._beside(path, file)
    if not found:
        return None, (False, rules._no_file_beside(path, file))
    state = os.stat(found)
    try:
        return _read(found, state.st_mtime_ns, state.st_size), None
    except Exception:  # half a file, or another kind of file with this name
        return None, (False, f'"{file}" can\'t be read as an FBX file. Export it again')


def no_fbx_to_judge(context, check: dict) -> bool:
    """Whether a check about what is in an .fbx has none to look at. The check that it is there gives the advice then."""
    return check["rule"] in FBX_RULES and "file" in check and _file(context, check["file"])[0] is None


def _plain(number: float) -> str:
    return f"{number:.2f}".rstrip("0").rstrip(".")


def _bones(names) -> str:
    return "1 bone" if len(names) == 1 else f"{len(names)} bones"


def _listed(names) -> str:
    return ", ".join(f'"{name}"' for name in names)


def fbx_holds(context, file: str, objects: list[str], others: bool = False) -> Result:
    """The file holds these objects. It may hold more only with `others`, and never a camera or a light then."""
    found, problem = _file(context, file)
    if problem:
        return problem
    missing = [name for name in objects if name not in found.objects]
    if missing:
        return False, f'{_listed(missing)} {"is" if len(missing) == 1 else "are"} not in "{file}"'
    more = sorted(set(found.objects) - set(objects))
    if others:
        more = [name for name in more if found.objects[name]["kind"] in ("Camera", "Light")]
    if more:
        return False, f'"{file}" holds {_listed(more)} too'
    return OK


def fbx_scale(context, file: str) -> Result:
    """No object in the file may have a scale of its own, and the file must say that 1 is one meter."""
    found, problem = _file(context, file)
    if problem:
        return problem
    for name, thing in found.objects.items():
        # Their scale does nothing, and the learner would look for the fault in the camera. An empty on which nothing hangs is only a place.
        if thing["kind"] in ("Camera", "Light") or (thing["kind"] == "Null" and thing["alone"]):
            continue
        wrong = [axis for axis in thing["scale"] if abs(axis - 1) > 0.001]
        if wrong:
            obj = context.scene.objects.get(name)
            own = obj and all(abs(one - other) < 0.001 for one, other in zip(sorted(obj.scale), sorted(thing["scale"])))
            why = ". It comes from Blender: in Object Mode, click it, press Ctrl + A with the mouse over the viewport and choose Scale. Then export again" if own else ""
            return False, f'"{name}" has the scale {_plain(wrong[0])} in "{file}", needs 1{why}'
    if abs(found.unit - 100) > 0.1:
        return False, f'"{file}" makes everything {_plain(found.unit / 100)} times as big as it is in Blender'
    return OK


def fbx_straight(context, file: str) -> Result:
    """No object in the file may be turned. By default Blender turns all of them by 90 degrees, because its Z axis is up."""
    found, problem = _file(context, file)
    if problem:
        return problem
    for name, thing in found.objects.items():
        # As with their scale: cameras and lights are always turned in the file, and the learner would look at the model.
        if thing["kind"] in ("Camera", "Light"):
            continue
        wrong = [(axis, by) for axis, by in zip("XYZ", thing["turn"]) if abs(by) > 0.05]
        if wrong:
            axis, by = wrong[0]
            return False, f'"{name}" is turned by {_plain(by)}° around {axis} in "{file}", needs 0'
    return OK


def _box(context, name: str) -> tuple[Vector, Vector, Result | None]:
    """The lowest and the highest corner of a mesh along its own axes, as big as in the world, and why there is none.

    Not `obj.dimensions`, which is out of date in Edit Mode.
    """
    with rules._open_shown(context, name) as (obj, bm, failure):
        if failure:
            return None, None, failure
        size = obj.matrix_world.to_scale()
        places = [vert.co * size for vert in bm.verts]
        low, high = (Vector([pick(place[axis] for place in places) for axis in range(3)]) for pick in (min, max))
        return low, high, None


def fbx_same_size(context, file: str, name: str, tolerance: float = 0.02, material: str | None = None) -> Result:
    """The object is as big in the file as it is now, and has as many triangles. If not, it was changed after the export.

    With `material`, its faces with that material must also look the same way in the file as now: a sign that was turned
    after the export keeps its size.
    """
    found, problem = _file(context, file)
    if problem:
        return problem
    low, high, problem = _box(context, name)
    if problem:
        return problem
    thing = found.objects.get(name)
    if thing is None or thing["size"] is None:
        return False, f'"{name}" is not in "{file}"'
    # Sorted, because the axes in the file are others.
    there, here = sorted(thing["size"]), sorted(high - low)
    if all(abs(one - other) <= max(tolerance * other, 0.001) for one, other in zip(there, here)):
        with rules._open_shown(context, name) as (_obj, bm, _failure):
            now = rules._triangles(bm)
        if thing["triangles"] != now:
            return False, f'"{name}" has {thing["triangles"]} triangles in "{file}", and {now} now. Export it again with Apply Modifiers on'
        return _same_way(context, file, name, material, thing["faces"]) if material else OK
    if abs(there[-1] - here[-1]) > max(tolerance * here[-1], 0.001):
        return False, f'"{name}" is {_plain(there[-1])} m long in "{file}", and {_plain(here[-1])} m now. Export it again'
    return False, f'"{name}" is as long as in "{file}", but wider or narrower now. Export it again'


def _same_way(context, file: str, name: str, material: str, there: dict) -> Result:
    way, _failure = _way(context, name, material)
    if way is None or way.length < 1e-6:
        return OK  # looks_front says what is wrong with it
    if material not in there:
        return False, f'No face in "{file}" has the material "{material}". Export it again'
    if there[material].length < 1e-6 or there[material].normalized().dot(way.normalized()) > FACING:
        return OK
    was, now = _side(there[material]), _side(way)
    if was == now:
        return False, f'"{name}" was turned a little after the export. Export it again'
    return False, f'The faces with "{material}" look {was} in "{file}", and {now} now. Export it again'


def fbx_bones(context, file: str, rig: str) -> Result:
    """The file holds the bones that move the body, and no handles and no end bones."""
    found, problem = _file(context, file)
    if problem:
        return problem
    obj = context.scene.objects.get(rig)
    if obj is None or obj.type != "ARMATURE":
        return False, f'No armature named "{rig}" in this scene'
    ends = [name for name in found.bones if name.endswith("_end") and name not in obj.data.bones]
    if ends:
        return False, f'"{file}" has {_bones(ends)} that you never made, such as "{ends[0]}"'
    wanted = {bone.name for bone in obj.data.bones if bone.use_deform}
    handles = [name for name in found.bones if name in obj.data.bones and name not in wanted]
    if handles:
        return False, f'"{file}" has {_bones(handles)} without a part of the body, such as "{handles[0]}"'
    missing = sorted(wanted - set(found.bones))
    if missing:
        return False, f'"{missing[0]}" is not in "{file}". It has {len(found.bones)} of {len(wanted)} bones'
    return OK


def fbx_clips(context, file: str, rig: str, actions: list[str]) -> Result:
    """The file holds these clips and no others, and each is as long as it is now."""
    found, problem = _file(context, file)
    if problem:
        return problem
    # Blender writes the name of the object and a line before the name of the action.
    clips = {name.removeprefix(f"{rig}|"): seconds for name, seconds in found.clips.items()}
    missing = [name for name in actions if name not in clips]
    if missing:
        there = f"It has {_listed(sorted(clips))}" if clips else "It has no clips at all"
        return False, f'{_listed(missing)} {"is" if len(missing) == 1 else "are"} not in "{file}". {there}'
    others = sorted(set(clips) - set(actions))
    if others:
        return False, f'"{file}" has {_listed(others)} too'
    render = context.scene.render
    lengths = {}
    for name in actions:
        action = context.blend_data.actions.get(name)
        if action is None:
            return False, f'There is no action named "{name}" in this file'
        lengths[name] = action.frame_range[1] - action.frame_range[0], clips[name] * render.fps / render.fps_base
    shares = [there / frames for frames, there in lengths.values() if frames > 0]
    if len(shares) > 1 and abs(shares[0] - 1) > 0.02 and max(shares) - min(shares) < 0.02 * shares[0]:
        slower = "slower" if shares[0] > 1 else "faster"
        return False, f'All clips are {slower} in "{file}" than now. Frame Rate was changed after the export. Export it again'
    for name, (frames, there) in lengths.items():
        if abs(frames - there) > 0.5:
            return False, f'"{name}" is {round(there) + 1} frames long in "{file}", and {round(frames) + 1} now. Export it again'
    return OK


def pivot_below(context, name: str, tolerance: float = 0.02) -> Result:
    """The object is at the middle of the world, and its origin is at the middle of its underside. A game puts it there."""
    low, high, problem = _box(context, name)
    if problem:
        return problem
    obj = context.scene.objects[name]
    if obj.location.length > 0.001:
        x, y, z = obj.location
        return False, f'"{name}" is at ({x:.2f}, {y:.2f}, {z:.2f}), needs (0, 0, 0)'
    turn = obj.matrix_world.to_quaternion()
    corners = [turn @ Vector(corner) for corner in itertools.product(*zip(low, high))]
    bottom = min(corner.z for corner in corners)
    size = high - low
    big = max(size)
    if abs(bottom) > tolerance * big:
        return False, f'The origin of "{name}" is {abs(bottom):.2f} m {"above" if bottom < 0 else "below"} its underside'
    for axis, side in ((0, "X"), (1, "Y")):
        middle = (min(corner[axis] for corner in corners) + max(corner[axis] for corner in corners)) / 2
        if abs(middle) > max(tolerance * big, 0.05 * size[axis]):
            return False, f'The origin of "{name}" is {abs(middle):.2f} m from its middle along {side}'
    return OK


def origin_below(context, name: str, tolerance: float = 0.03) -> Result:
    """The origin is as high as the lowest point of the object, so that scaling keeps it on the floor. Where the object is does not matter."""
    low, high, problem = _box(context, name)
    if problem:
        return problem
    if abs(low.z) <= tolerance * (high.z - low.z):
        return OK
    return False, f'The origin of "{name}" is {abs(low.z):.2f} m {"above" if low.z < 0 else "below"} its underside'


def _way(context, name: str, material: str) -> tuple[Vector | None, Result | None]:
    """Where the faces with this material look, all together, and why that can't be said."""
    with rules._open_mesh(context, name) as (obj, bm, failure):
        if failure:
            return None, failure
        slots = [number for number, slot in enumerate(obj.material_slots) if slot.material and slot.material.name == material]
        faces = [rules._area_normal([vert.co for vert in face.verts]) for face in bm.faces if face.material_index in slots]
        if not faces:
            return None, (False, f'No face of "{name}" has a material named "{material}"')
        return obj.matrix_world.to_3x3().inverted_safe().transposed() @ sum(faces, Vector()), None


def _side(way: Vector) -> str:
    return max(SIDES, key=lambda side: way.dot(Vector(SIDES[side])))


def looks_front(context, name: str, material: str) -> Result:
    """The faces with this material must look to the front, against the Y axis. Unity makes that its forward."""
    way, failure = _way(context, name, material)
    if failure:
        return failure
    if way.length < 1e-6:
        return False, f'The faces with "{material}" look in opposite directions'
    if way.normalized().dot(Vector(SIDES["to the front"])) > FACING:
        return OK
    nearest = _side(way)
    if nearest == "to the front":
        return False, f'The faces with "{material}" look a little past the front'
    return False, f'The faces with "{material}" look {nearest}, seen with Numpad 1'


def fbx_levels(context, file: str, names: list[str]) -> Result:
    """In the file each of these has as many triangles as it has now, and they are as far from each other as now."""
    found, problem = _file(context, file)
    if problem:
        return problem
    missing = [name for name in names if name not in found.objects or found.objects[name]["triangles"] is None]
    if missing:
        return False, f'"{missing[0]}" is not in "{file}"'
    for name in names:
        with rules._open_shown(context, name) as (_obj, bm, failure):
            if failure:
                return failure
            now = rules._triangles(bm)
        there = found.objects[name]["triangles"]
        if there != now:
            return False, f'"{name}" has {there} triangles in "{file}", and {now} now. Export it again with Apply Modifiers on'
    first, *others = names
    objects = context.scene.objects
    for name in others:
        # Lengths, because the axes in the file are others.
        there = (Vector(found.objects[name]["place"]) - Vector(found.objects[first]["place"])).length * found.unit / 100
        now = (objects[name].matrix_world.translation - objects[first].matrix_world.translation).length
        if abs(there - now) > 0.001:
            return False, f'"{name}" is {_plain(there)} m away from "{first}" in "{file}", and {_plain(now)} m now. Export it again'
    return OK


FBX_RULES = {
    "fbx_holds": fbx_holds,
    "fbx_scale": fbx_scale,
    "fbx_straight": fbx_straight,
    "fbx_same_size": fbx_same_size,
    "fbx_levels": fbx_levels,
    "fbx_bones": fbx_bones,
    "fbx_clips": fbx_clips,
    "pivot_below": pivot_below,
    "origin_below": origin_below,
    "looks_front": looks_front,
}
rules.RULES |= FBX_RULES
