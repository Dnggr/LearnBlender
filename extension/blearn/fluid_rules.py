"""The rules of the fluid lessons of level 12: water that runs into something, and smoke and fire.

They read what a bake left on the disk. So they know the last frame of a simulation wherever the timeline stands, and
they never change the frame, play or bake anything.
"""

import colorsys
import gzip
import os
import re

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

from . import rules
from .places import Fault, objects_at
from .press import kept
from .rules import OK, Result

SETTINGS = {"DOMAIN": "domain_settings", "FLOW": "flow_settings", "EFFECTOR": "effector_settings"}
KINDS = {"LIQUID": "Liquid", "GAS": "Gas"}
FLOWS = {"SMOKE": "Smoke", "BOTH": "Fire + Smoke", "FIRE": "Fire", "LIQUID": "Liquid"}
BEHAVIORS = {"INFLOW": "Inflow", "OUTFLOW": "Outflow", "GEOMETRY": "Geometry"}
FITTING = {"LIQUID": ("LIQUID",), "GAS": ("SMOKE", "BOTH", "FIRE")}
# How far something may stick out of the domain, as a part of the domain's longest side. A foot that stands exactly on its floor passes.
STICKS_OUT = 0.01
# How many squares lie across the shorter side of a basin when its hollow is measured, and how deep a hollow is at least, in meters.
SQUARES, DEEP = 20, 0.03
# The files of one frame: the folder in the cache, and what the name begins with.
MESH, DATA = ("mesh", "fluid_mesh_"), ("data", "fluid_data_")


def _works(obj, modifier) -> bool:
    """The simulation leaves out what has its screen switched off. A closed eye and the camera change nothing. Tried in 5.2.6."""
    return modifier.show_viewport and not obj.hide_viewport


def _part(obj, kind: str):
    """The settings of a domain, a flow or an effector that works, or None."""
    for modifier in obj.modifiers:
        if modifier.type == "FLUID" and modifier.fluid_type == kind and _works(obj, modifier):
            return getattr(modifier, SETTINGS[kind])
    return None


def _parts(context, kind: str) -> list:
    return [(obj, settings) for obj in context.scene.objects if (settings := _part(obj, kind))]


def _switched_off(context, kind: str):
    """An object that would be this part, but its monitor sign is off: then the simulation doesn't see it."""
    for obj in context.scene.objects:
        if any(modifier.type == "FLUID" and modifier.fluid_type == kind for modifier in obj.modifiers) and not _part(obj, kind):
            return obj
    return None


def _missing(context, kind: str, nothing: str) -> Result:
    off = _switched_off(context, kind)
    if off:
        return Fault(f'"{off.name}" is switched off for the simulation. In the Physics tab, click the small screen beside Fluid. In the Outliner, its own screen must be on too', objects_at(off))
    return False, nothing


def _domain(context) -> tuple:
    """The one domain with its settings, or why there is none."""
    found = _parts(context, "DOMAIN")
    if not found:
        return None, None, _missing(context, "DOMAIN", "There is no fluid domain. It is a box with Fluid in the Physics tab, and with Domain as Type")
    if len(found) > 1:
        return None, None, Fault(f"There are {len(found)} domains: {_listed(obj for obj, _ in found)}. Keep one, and delete the others", objects_at(*(obj for obj, _ in found)))
    return *found[0], None


def _listed(objects) -> str:
    return ", ".join(f'"{obj.name}"' for obj in objects)


def _box(obj) -> tuple:
    """The box of the domain: its middle and its half size along its own axes, in its own units."""
    points = np.array([corner[:] for corner in obj.bound_box]) if obj.type != "MESH" or not len(obj.data.vertices) else _points(obj.data.vertices)
    return (points.min(0) + points.max(0)) / 2, (points.max(0) - points.min(0)) / 2


def _points(vertices) -> np.ndarray:
    points = np.empty(len(vertices) * 3, "f4")
    vertices.foreach_get("co", points)
    return points.reshape(-1, 3)


def _moved(points: np.ndarray, matrix) -> np.ndarray:
    matrix = np.array(matrix)
    return points @ matrix[:3, :3].T + matrix[:3, 3]


def _flat(domain) -> bool:
    return min(abs(axis) for axis in domain.scale) < 1e-6 or min(_box(domain)[1]) < 1e-6


def _outside(domain, obj) -> float:
    """How far an object sticks out of the domain, as a part of the domain's longest side."""
    middle, half = _box(domain)
    corners = _moved(np.array([corner[:] for corner in obj.bound_box]), domain.matrix_world.inverted() @ obj.matrix_world)
    scale = np.abs(domain.matrix_world.to_scale())
    return float(((np.abs(corners - middle) - half) * scale).max() / (2 * half * scale).max())


def _touches(domain, obj) -> bool:
    middle, half = _box(domain)
    corners = _moved(np.array([corner[:] for corner in obj.bound_box]), domain.matrix_world.inverted() @ obj.matrix_world)
    return bool(((corners.max(0) > middle - half) & (corners.min(0) < middle + half)).all())


def fluid_domain(context, kind: str = "LIQUID", holds: list = ()) -> Result:
    """Exactly one domain of this kind, and it goes around the named objects."""
    domain, settings, problem = _domain(context)
    if problem:
        return problem
    if settings.domain_type != kind:
        return Fault(f'Domain Type of "{domain.name}" is {KINDS[settings.domain_type]}, needs {KINDS[kind]}', objects_at(domain))
    if _flat(domain):
        return Fault(f'"{domain.name}" has no size in one direction, so there is no room for a simulation', objects_at(domain))
    for name in holds:
        obj = context.scene.objects.get(name)
        if obj is None:
            return rules.object_exists(context, name)
        out = _outside(domain, obj)
        if out > STICKS_OUT:
            return Fault(f'"{name}" sticks out of "{domain.name}". What is outside of the box does not exist for the simulation', objects_at(domain, obj))
    return OK


def fluid_flow(context, kind: str = "LIQUID", types: list = (), behaviors: list = ("INFLOW",)) -> Result:
    """Something in the domain gives water, or smoke and fire. Other flows, such as an outflow, may be there too."""
    domain, _settings, problem = _domain(context)
    if problem:
        return problem
    found = _parts(context, "FLOW")
    if not found:
        return _missing(context, "FLOW", "Nothing gives off water yet. Add an object, and set its Type to Flow in the Physics tab" if kind == "LIQUID" else "Nothing gives off smoke or fire yet. Set Type to Flow in the Physics tab of an object")
    problems = []
    for obj, flow in found:
        wanted = types or FITTING[kind]
        if flow.flow_type not in wanted:
            problems.append(Fault(f'Flow Type of "{obj.name}" is {FLOWS[flow.flow_type]}, needs {" or ".join(FLOWS[one] for one in wanted)}', objects_at(obj)))
        elif flow.flow_behavior not in behaviors:
            why = ". That gives water only once, at the first frame" if flow.flow_behavior == "GEOMETRY" and kind == "LIQUID" else ""
            problems.append(Fault(f'Flow Behavior of "{obj.name}" is {BEHAVIORS[flow.flow_behavior]}, needs {" or ".join(BEHAVIORS[one] for one in behaviors)}{why}', objects_at(obj)))
        elif flow.flow_behavior == "INFLOW" and not flow.use_inflow and not _animated(obj, "use_inflow"):
            problems.append(Fault(f'Use Flow of "{obj.name}" is off, so nothing comes out of it', objects_at(obj)))
        elif not _touches(domain, obj):
            problems.append(Fault(f'"{obj.name}" is outside of "{domain.name}". Move it into the box', objects_at(obj)))
        else:
            return OK
    return problems[0]


def _animated(obj, setting: str) -> bool:
    return bool(obj.animation_data and obj.animation_data.action and any(setting in curve.data_path for layer in obj.animation_data.action.layers for strip in layer.strips for bag in strip.channelbags for curve in bag.fcurves))


def fluid_effector(context, name: str) -> Result:
    """The named object stops the fluid."""
    obj = context.scene.objects.get(name)
    if obj is None:
        return rules.object_exists(context, name)
    kinds = {modifier.fluid_type for modifier in obj.modifiers if modifier.type == "FLUID"}
    if "EFFECTOR" not in kinds:
        other = next((kind.capitalize() for kind in kinds if kind != "NONE"), None)
        return Fault(f'Type of "{name}" is {other}, needs Effector' if other else f'"{name}" takes no part in the simulation, so the fluid goes right through it', objects_at(obj))
    settings = _part(obj, "EFFECTOR")
    if settings is None:
        return _missing(context, "EFFECTOR", "")
    if settings.effector_type != "COLLISION":
        return Fault(f'Effector Type of "{name}" is Guide, needs Collision', objects_at(obj))
    if not settings.use_effector and not _animated(obj, "use_effector"):
        return Fault(f'Use Effector of "{name}" is off', objects_at(obj))
    return OK


def fluid_size(context, divisions: list = (32, 96), frames: list = (40, 150)) -> Result:
    """Fine enough to look right, and small enough for a laptop."""
    domain, settings, problem = _domain(context)
    if problem:
        return problem
    least, most = divisions
    if not least <= settings.resolution_max <= most:
        why = "so the walls are thinner than its cells" if settings.resolution_max < least else "so a bake takes far too long"
        return Fault(f"Resolution Divisions is {settings.resolution_max}, {why}. It must be {least} to {most}", objects_at(domain))
    count = settings.cache_frame_end - settings.cache_frame_start + 1
    if not frames[0] <= count <= frames[1]:
        return Fault(f"The simulation is {count} frames long. In the panel Cache, Frame Start and End must give {frames[0]} to {frames[1]}", objects_at(domain))
    return OK


def _folder(settings) -> str:
    return bpy.path.abspath(settings.cache_directory)


@kept
def _files(context, which: tuple) -> dict:
    """The files of the domain's cache that hold a frame, by the number of the frame."""
    domain, settings, problem = _domain(context)
    if problem:
        return {}
    folder = os.path.join(_folder(settings), which[0])
    try:
        names = os.listdir(folder)
    except OSError:
        return {}
    found = {}
    for name in names:
        number = re.fullmatch(re.escape(which[1]) + r"(\d+)\..+", name)
        if number:
            found[int(number[1])] = os.path.join(folder, name)
    return found


def _which(settings) -> tuple:
    return MESH if settings.domain_type == "LIQUID" else DATA


def _is_baked(settings) -> bool:
    """What Blender itself says. While the learner only plays (Replay) there is no bake to speak of, and the files count."""
    return settings.cache_type == "REPLAY" or (settings.has_cache_baked_mesh if settings.domain_type == "LIQUID" else settings.has_cache_baked_data)


def fluid_baked(context) -> Result:
    """The whole simulation is on the disk, in the folder of the open file."""
    domain, settings, problem = _domain(context)
    if problem:
        return problem
    at = objects_at(domain)
    path = context.blend_data.filepath
    if not path:
        return False, "This file has never been saved, so the simulation has no place of its own"
    if settings.is_cache_baking_any:
        return Fault("The bake still runs. Wait until the bar at the bottom of the window is gone", at)
    if settings.domain_type == "LIQUID" and not settings.use_mesh:
        return Fault(f'Mesh of "{domain.name}" has no tick, so the water is only points. Free the bake, tick it and bake again', at)
    files = _files(context, _which(settings))
    first, last = settings.cache_frame_start, settings.cache_frame_end
    gone = [frame for frame in range(first, last + 1) if frame not in files]
    if not files or (not gone and not _is_baked(settings)):
        how = "Press Shift + Left Arrow, then Space, and let it play to the end" if settings.cache_type == "REPLAY" else "Click Bake All in the panel Cache" if settings.cache_type == "ALL" else "Click Bake Data and then Bake Mesh" if settings.domain_type == "LIQUID" else "Click Bake Data in the panel Cache"
        return Fault(f"Nothing is baked yet. {how}", at)
    if gone:
        return Fault(f"The bake has only {last - first + 1 - len(gone)} of {last - first + 1} frames. Frame {gone[0]} is missing. Free it, and bake again to the end", at)
    folder = os.path.dirname(os.path.realpath(path))
    cache = os.path.realpath(_folder(settings))
    if os.path.normcase(cache) != os.path.normcase(folder) and not os.path.normcase(cache).startswith(os.path.normcase(os.path.join(folder, ""))):
        return Fault(f'The cache is in "{cache}", and not beside your .blend. Free it, type //cache in the panel Cache, and bake again', at)
    return OK


def read_mesh(path: str) -> np.ndarray | None:
    """The points of the water in a file of the cache, where the longest side of the domain is 1 and its middle is 0."""
    try:
        if path.endswith(".bobj.gz"):
            with gzip.open(path) as file:
                count = int.from_bytes(file.read(4), "little")
                points = np.frombuffer(file.read(count * 12), "<f4")
            return points.reshape(-1, 3) if len(points) == count * 3 else None
    except (OSError, EOFError, ValueError):
        pass
    return None


@kept
def _last_water(context) -> np.ndarray | None:
    """The points of the water at the last frame, in the world."""
    domain, settings, problem = _domain(context)
    path = None if problem else _files(context, MESH).get(settings.cache_frame_end)
    points = read_mesh(path) if path else None
    if points is None or not len(points) or _flat(domain):
        return points
    middle, half = _box(domain)
    scale = np.abs(domain.matrix_world.to_scale())
    return _moved(points * (2 * half * scale).max() / scale + middle, domain.matrix_world)


class Hollow:
    """Where water can stand in an object: squares seen from above, each with its floor and the height at which it runs over."""

    def __init__(self, context, obj):
        shown = obj.evaluated_get(context.evaluated_depsgraph_get())
        mesh = shown.to_mesh()
        try:
            points = _moved(_points(mesh.vertices), obj.matrix_world)
            tree = BVHTree.FromPolygons([Vector(point) for point in points.tolist()], [tuple(face.vertices) for face in mesh.polygons]) if len(mesh.polygons) else None
        finally:
            shown.to_mesh_clear()
        self.low = points.min(0) if len(points) else np.zeros(3)
        size = points.max(0) - self.low if len(points) else np.zeros(3)
        self.step = max(min(size[0], size[1]) / SQUARES, max(size[0], size[1]) / 60, 1e-4)
        self.shape = tuple(int(np.ceil(side / self.step)) + 1 for side in size[:2])
        top, under = float(self.low[2] + size[2] + 1), float(self.low[2])
        self.floor = np.full(self.shape, under)
        if tree:
            for i in range(self.shape[0]):
                for j in range(self.shape[1]):
                    hit = tree.ray_cast(Vector((self.low[0] + (i + 0.5) * self.step, self.low[1] + (j + 0.5) * self.step, top)), Vector((0, 0, -1)))[0]
                    if hit:
                        self.floor[i, j] = hit.z
        self.rim = self._filled()
        self.inside = self.rim - self.floor > DEEP

    def _filled(self) -> np.ndarray:
        """The height to which each square fills up before the water finds a way over the edge."""
        import heapq

        rim, (wide, deep) = np.full(self.shape, np.inf), self.shape
        edge = [(self.floor[i, j], i, j) for i in range(wide) for j in range(deep) if i in (0, wide - 1) or j in (0, deep - 1)]
        for height, i, j in edge:
            rim[i, j] = height
        heapq.heapify(edge)
        while edge:
            height, i, j = heapq.heappop(edge)
            for a, b in ((i + 1, j), (i - 1, j), (i, j + 1), (i, j - 1)):
                if 0 <= a < wide and 0 <= b < deep and np.isinf(rim[a, b]):
                    rim[a, b] = max(height, self.floor[a, b])
                    heapq.heappush(edge, (rim[a, b], a, b))
        return rim

    def squares(self, points: np.ndarray) -> tuple:
        """The square under each point, and whether there is one."""
        at = np.floor((points[:, :2] - self.low[:2]) / self.step).astype(int)
        there = ((at >= 0) & (at < self.shape)).all(1)
        return at, there


def _around(squares: np.ndarray) -> np.ndarray:
    """The largest value among each square and its 8 neighbors."""
    low = False if squares.dtype == bool else -np.inf
    wide = np.pad(squares, 1, constant_values=low)
    return np.max([wide[1 + i : wide.shape[0] - 1 + i, 1 + j : wide.shape[1] - 1 + j] for i in (-1, 0, 1) for j in (-1, 0, 1)], 0)


def liquid_stays(context, name: str, full: float = 0.33, spill: float = 0.02) -> Result:
    """At the last frame the water stands in the hollow of the object, at least this high, and nearly none is anywhere else."""
    obj = context.scene.objects.get(name)
    if obj is None or obj.type != "MESH":
        return rules.object_exists(context, name, mesh=True)
    domain, settings, problem = _domain(context)
    if problem:
        return problem
    if settings.domain_type != "LIQUID":
        return False, "There is no water: the domain is one for smoke and fire"
    water, last = _last_water(context), settings.cache_frame_end
    if water is None:
        files = _files(context, MESH)
        if last in files and not files[last].endswith(".bobj.gz"):
            return Fault("The water is saved in another kind of file. In the panel Cache, free the bake, set the File Format of Mesh to Binary Object and bake again", objects_at(domain))
        return False, f"There is no water to look at: frame {last}, the last one, is not baked yet"
    if not len(water):
        return False, f"At frame {last} there is no water at all. Is the object that gives it in the box, and is it not inside of something solid?"
    hollow = Hollow(context, obj)
    if not hollow.inside.any():
        return Fault(f'"{name}" has no hollow that could hold water. It must stand upright', objects_at(obj))
    at, there = hollow.squares(water)
    near, place = _around(hollow.inside), np.zeros(len(water), bool)
    i, j = at[there].T
    height = water[there, 2]
    # Water that still falls into the hollow is not lost. Below the floor it is.
    place[there] = near[i, j] & (height > hollow.floor[i, j].clip(max=np.where(hollow.inside, hollow.floor, np.inf).min()) - 2 * hollow.step)
    top = float(hollow.rim[hollow.inside].max())
    lost = ~place & (water[:, 2] < top)
    share = float(lost.sum()) / len(water)
    if share > spill:
        return Fault(f'At frame {last}, {_percent(share)} of the water is outside of "{name}"', objects_at(obj, domain))
    surface = np.full(hollow.shape, -np.inf)
    np.maximum.at(surface, (i, j), np.where(height <= hollow.rim[i, j] + 0.02, height, -np.inf))
    # The water is never flat, so each square takes the highest water around it, and the mean of all is how much there is.
    surface = _around(surface)
    wet = hollow.inside & np.isfinite(surface)
    held = np.where(wet, (surface - hollow.floor).clip(0, hollow.rim - hollow.floor), 0).sum()
    level = float(held / (hollow.rim - hollow.floor)[hollow.inside].sum()) if wet.sum() > 0.6 * hollow.inside.sum() else 0.0
    if level < full - 0.005:
        what = f'"{name}" is {_percent(level)} full' if level else f'the water does not cover the floor of "{name}" yet'
        return Fault(f"At frame {last} {what}. It must be {_percent(full)} full", objects_at(obj))
    return OK


def _percent(part: float) -> str:
    return "less than 1%" if 0 < part < 0.01 else f"{round(part * 100)}%"


def liquid_look(context, roughness: float = 0.3) -> Result:
    """The water has a material of its own that is smooth, and that has a color or lets light through."""
    domain, _settings, problem = _domain(context)
    if problem:
        return problem
    materials = [slot.material for slot in domain.material_slots if slot.material]
    if not materials:
        return Fault(f'"{domain.name}" has no material. The water takes the one of the box', objects_at(domain))
    tree, shaders, problem = rules._shaders_of(materials[0])
    if problem and tree and any(node.bl_idname in ("ShaderNodeBsdfGlass", "ShaderNodeBsdfRefraction") for node in tree.nodes):
        return OK
    if problem:
        return False, problem
    for shader in shaders:
        rough, clear = shader.inputs.get("Roughness"), shader.inputs.get("Transmission Weight")
        if rough is not None and not rough.is_linked and rough.default_value > roughness + 0.0005:
            return False, f"Roughness is {rough.default_value:.2f}, so the water looks dull. It must be {roughness:g} or less"
        color = rules._colour_input(shader)
        if color.is_linked or (clear is not None and (clear.is_linked or clear.default_value >= 0.3)):
            continue
        _hue, much, _value = colorsys.rgb_to_hsv(*color.default_value[:3])
        if much < 0.2:
            return False, "Base Color of the water is a gray, so it looks like clay. Give it a blue or a green"
    return OK


FLUID_RULES = {
    "fluid_domain": fluid_domain,
    "fluid_flow": fluid_flow,
    "fluid_effector": fluid_effector,
    "fluid_size": fluid_size,
    "fluid_baked": fluid_baked,
    "liquid_stays": liquid_stays,
    "liquid_look": liquid_look,
}
rules.RULES |= FLUID_RULES
