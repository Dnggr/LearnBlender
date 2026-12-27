"""Water, smoke and fire of level 12: the models they need, the clicks of the steps, and what the cache holds.

A bake needs the whole Blender: the bpy module has only a part of its fluid solver, and ends with an error there. With
`BLENDER` set to the whole program, `CAN_BAKE` is true and the solution scripts bake for real. Without it they write the
files of a cache by hand (`write_cache`). The water that the site shows is kept in `fluids.json`, because no two bakes
are quite the same. `--bake` makes it new.

The fountain and the trough are closed pieces with walls of 0.2 m and 0.15 m. A wall must be thicker than two cells
of the domain, or water gets through it.
"""

import gzip
import importlib.util
import json
import math
import pickle
import shutil
import tempfile
from contextlib import ExitStack, contextmanager
from pathlib import Path
from unittest import mock

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

import common
import facts
import ruins
import studio

CAN_BAKE = importlib.util.find_spec("openvdb") is not None
KEPT = Path(__file__).with_name("fluids.json")
SETTINGS = {"DOMAIN": "domain_settings", "FLOW": "flow_settings", "EFFECTOR": "effector_settings"}

WOOD, IRON = "#7A5230", "#3C3F45"
BARK, EARTH = "#5A4332", "#5E5A54"


def _ring(bm, half, z, middle=(0, 0)):
    (x, y), (a, b) = half, middle
    return [bm.verts.new((a + i * x, b + j * y, z)) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))]


def _lathe(bm, rings, middle=(0, 0)):
    """Rectangles, each joined to the next, with the first and the last closed. They may go down again, into a bowl."""
    loops = [_ring(bm, half, z, middle) for half, z in rings]
    for one, other in zip(loops, loops[1:]):
        for i in range(4):
            bm.faces.new((one[i], one[(i + 1) % 4], other[(i + 1) % 4], other[i]))
    bm.faces.new(loops[0][::-1])
    bm.faces.new(loops[-1])


def _box(bm, size, middle):
    bmesh.ops.create_cube(bm, size=1, matrix=Matrix.Translation(middle) @ Matrix.Diagonal((*size, 1)))


def fountain(name="Fountain"):
    """A basin of 2 x 2 m and a pillar behind it, with a spout over the water."""
    bm = bmesh.new()
    _lathe(bm, [((1, 1), 0), ((1, 1), 0.12), ((0.94, 0.94), 0.18), ((0.94, 0.94), 0.42), ((1, 1), 0.48), ((1, 1), 0.6), ((0.78, 0.78), 0.6), ((0.76, 0.76), 0.15)])
    back = (0, 1.25)
    _lathe(bm, [((0.4, 0.25), 0), ((0.4, 0.25), 0.3), ((0.32, 0.2), 0.38), ((0.32, 0.2), 1.6), ((0.4, 0.25), 1.68), ((0.4, 0.25), 1.8), ((0.2, 0.1), 1.95)], back)
    _box(bm, (0.24, 0.42, 0.14), (0, 0.87, 1.13))
    return ruins.new(name, bm)


def trough(name="Trough"):
    """A trough of 2.4 x 0.9 m on two feet."""
    bm = bmesh.new()
    _lathe(bm, [((1.14, 0.38), 0.2), ((1.2, 0.45), 0.8), ((1.05, 0.3), 0.8), ((1.0, 0.25), 0.35)])
    for x in (-0.75, 0.75):
        _box(bm, (0.25, 0.8, 0.2), (x, 0, 0.1))
    return ruins.new(name, bm, WOOD, "Wood")


def pipe(name="Pipe"):
    """A bent pipe out of the ground, with its mouth over one end of the trough."""
    bm = bmesh.new()
    line = [Vector((-1.6, 0, 0)), Vector((-1.6, 0, 1.15)), Vector((-1.5, 0, 1.3)), Vector((-1.35, 0, 1.35)), Vector((-1.05, 0, 1.35))]
    turns = [0, 22, 55, 78, 90]
    loops = [[bm.verts.new(point + Matrix.Rotation(math.radians(turn), 3, "Y") @ Vector((0.09 * math.cos(a), 0.09 * math.sin(a), 0))) for a in (i * math.tau / 8 for i in range(8))] for point, turn in zip(line, turns)]
    for one, other in zip(loops, loops[1:]):
        for i in range(8):
            bm.faces.new((one[i], one[(i + 1) % 8], other[(i + 1) % 8], other[i]))
    bm.faces.new(loops[0][::-1])
    bm.faces.new(loops[-1])
    return ruins.new(name, bm, IRON, "Iron")


def light_ball(name="Ball", radius=0.15, at=(0, 0.5, 1.2), around=10, rings=5):
    """A ball for the site. That of Blender has more faces, and puts them in another order each time."""
    bm = bmesh.new()
    middle = Vector(at)
    turns = [(math.pi * ring / rings, math.tau * side / around) for ring in range(1, rings) for side in range(around)]
    points = [bm.verts.new(middle + radius * Vector((math.sin(down) * math.cos(turn), math.sin(down) * math.sin(turn), math.cos(down)))) for down, turn in turns]
    top, bottom = bm.verts.new(middle + Vector((0, 0, radius))), bm.verts.new(middle - Vector((0, 0, radius)))
    for side in range(around):
        other = (side + 1) % around
        bm.faces.new((top, points[side], points[other]))
        for ring in range(0, len(points) - around, around):
            bm.faces.new((points[ring + side], points[ring + around + side], points[ring + around + other], points[ring + other]))
        bm.faces.new((bottom, points[len(points) - around + other], points[len(points) - around + side]))
    return ruins.new(name, bm, "#C8C8C8", "Ball", turned=False)


def ground(name="Ground", half=6):
    bm = bmesh.new()
    bm.faces.new([bm.verts.new((x * half, y * half, 0)) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
    return ruins.new(name, bm, EARTH, "Earth", turned=False)


def brazier(name="Brazier"):
    """The brazier of lesson 3-01, in iron."""
    obj = studio.add_brazier()
    obj.name = name
    obj.data.materials.clear()
    obj.data.materials.append(studio._material("Old iron", "#55504A", 0.6))
    return obj


def logs(name="Logs", count=5):
    """Logs that lean on each other, 0.6 m high."""
    bm = bmesh.new()
    for number in range(count):
        turn = Matrix.Rotation(math.tau * number / count + 0.2, 4, "Z")
        foot, head = turn @ Vector((0.46, 0.05, 0.07)), turn @ Vector((-0.07, 0.03, 0.56 + 0.02 * (number % 3)))
        along = head - foot
        place = Matrix.Translation((foot + head) / 2) @ along.to_track_quat("Z", "Y").to_matrix().to_4x4()
        bmesh.ops.create_cone(bm, cap_ends=True, segments=8, radius1=0.075, radius2=0.06, depth=along.length, matrix=place)
    return ruins.new(name, bm, BARK, "Bark")


def stones(name="Stones", count=9, radius=0.72):
    """A ring of stones around the logs."""
    bm = bmesh.new()
    for number in range(count):
        size = Vector((0.2 + 0.03 * (number % 3), 0.3 + 0.04 * (number % 2), 0.2 + 0.04 * (number % 4)))
        turn = Matrix.Rotation(math.tau * number / count, 4, "Z")
        place = turn @ Matrix.Translation((radius, 0, 0.45 * size.z)) @ Matrix.Rotation(0.25 * (number % 3 - 1), 4, "Z") @ Matrix.Diagonal((*size, 1))
        corners = bmesh.ops.create_cube(bm, size=1, matrix=place)["verts"]
        edges = list({edge for vert in corners for edge in vert.link_edges})
        bmesh.ops.bevel(bm, geom=edges, offset=0.06, segments=1, affect="EDGES")
    for vert in bm.verts:
        vert.co.z = max(vert.co.z, 0)
    return ruins.new(name, bm)


# --- The clicks of the steps --------------------------------------------------------------------------------------------


def fluid(obj, kind: str):
    """Physics tab > Fluid, and its Type. Returns the settings."""
    facts.click(obj)
    if not any(modifier.type == "FLUID" for modifier in obj.modifiers):
        bpy.ops.object.modifier_add(type="FLUID")
    modifier = next(modifier for modifier in obj.modifiers if modifier.type == "FLUID")
    if kind == "DOMAIN" and not CAN_BAKE:
        modifier.show_viewport = False  # the bpy module ends when it works out a domain of water. `by_hand` tells the rules
    modifier.fluid_type = kind
    return getattr(modifier, SETTINGS[kind])


def settings(obj):
    modifier = next(modifier for modifier in obj.modifiers if modifier.type == "FLUID")
    return getattr(modifier, SETTINGS[modifier.fluid_type])


def ball(name="Water", radius=0.15, at=(0, 0.5, 1.2)):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=radius, location=at)
    bpy.context.object.name = name
    return bpy.context.object


def cube(name="Domain", size=(3, 3, 2.2), at=(0, 0.25, 1.1)):
    bpy.ops.mesh.primitive_cube_add(location=at)
    bpy.context.object.name = name
    bpy.context.object.dimensions = size
    bpy.context.view_layer.update()
    return bpy.context.object


def liquid_domain(obj, divisions=48, end=60):
    """The box as the steps set it, up to the button Bake All."""
    domain = fluid(obj, "DOMAIN")
    domain.domain_type, domain.resolution_max = "LIQUID", divisions
    domain.cache_frame_end, domain.cache_type = end, "ALL"
    return domain


def gas_domain(obj, divisions=64, end=60, dissolve=20):
    domain = fluid(obj, "DOMAIN")
    domain.resolution_max, domain.cache_frame_end, domain.cache_type = divisions, end, "ALL"
    domain.use_dissolve_smoke, domain.dissolve_speed = bool(dissolve), dissolve or 5
    return domain


def volume_material(obj, density=5, blackbody=1, surface=False, name="Fire"):
    """The clicks in the Material tab: New, Surface > Remove, Volume > Principled Volume, and its two numbers."""
    obj.data.materials.clear()
    material = bpy.data.materials.new(name)
    obj.data.materials.append(material)
    tree = material.node_tree
    if not surface:
        tree.nodes.remove(tree.nodes["Principled BSDF"])
    shader = tree.nodes.new("ShaderNodeVolumePrincipled")
    shader.inputs["Density"].default_value, shader.inputs["Blackbody Intensity"].default_value = density, blackbody
    tree.links.new(shader.outputs["Volume"], tree.nodes["Material Output"].inputs["Volume"])
    return shader


def bake(obj):
    facts.click(obj)
    if bpy.ops.fluid.bake_all() != {"FINISHED"} or not settings(obj).has_cache_baked_any:
        common.fail(f"{obj.name} was not baked")


# --- A folder and a picture for the proofs ---------------------------------------------------------------------------


@contextmanager
def folder():
    place = Path(tempfile.mkdtemp(prefix="blearn-"))

    def save(name="work.blend"):
        bpy.ops.wm.save_as_mainfile(filepath=str(place / name))

    try:
        yield save, place
    finally:
        shutil.rmtree(place)


def photo(path, color=(1, 0.5, 0.15), part=0.1):
    """A .png with a patch of a color on black, as if it were rendered."""
    image = bpy.data.images.new("photo", 200, 120)
    pixels = np.zeros((120, 200, 4), "f4")
    pixels[..., 3] = 1
    pixels[: int(120 * part), :, :3] = color
    image.pixels.foreach_set(pixels.ravel())
    image.file_format, image.filepath_raw = "PNG", str(path)
    image.save()
    bpy.data.images.remove(image)


# --- The cache ----------------------------------------------------------------------------------------------------------


def folder_of(obj) -> Path:
    return Path(bpy.path.abspath(settings(obj).cache_directory))


def longest(obj) -> float:
    """The longest side of the domain. Its `dimensions` are those of the water once there is some."""
    points = [vert.co for vert in obj.data.vertices]
    return max((max(point[axis] for point in points) - min(point[axis] for point in points)) * obj.scale[axis] for axis in range(3))


def by_hand(rules):
    """While this is open, the rules look for files that `write_cache` made. Blender itself doesn't see them, and a domain that `fluid` switched off counts."""
    folder = lambda settings: bpy.path.abspath(settings.cache_directory) + "_by_hand"  # noqa: E731
    stack = ExitStack()
    stack.enter_context(mock.patch.object(rules, "_folder", folder))
    stack.enter_context(mock.patch.object(rules, "_is_baked", lambda _settings: True))
    stack.enter_context(mock.patch.object(rules, "_works", lambda obj, modifier: not obj.hide_viewport and (modifier.show_viewport or modifier.fluid_type == "DOMAIN")))
    stack.enter_context(mock.patch.object(rules, "read_gas", lambda path: pickle.loads(Path(path).read_bytes())))
    return stack


def write_gas(obj, low, high, burns=1.0, frames=None):
    """The files that a bake of gas leaves, with a block of fire between two corners in the world and smoke up to the top. See `by_hand`."""
    domain = settings(obj)
    size, cell = np.array(obj.dimensions), longest(obj) / domain.resolution_max
    count = np.ceil(size / cell - 0.01).astype(int)
    start = np.array(obj.matrix_world.translation) - size / 2
    cells = np.argwhere(np.ones(count))
    places = start + (cells + 0.5) * cell
    inside = lambda least, most: ((places > np.array(least)) & (places < np.array(most))).all(1)  # noqa: E731
    fire, smoke = cells[inside(low, high)], cells[inside(low, (*high[:2], start[2] + size[2]))]
    gas = {"flame": (fire, np.full(len(fire), burns)), "density": (smoke, np.full(len(smoke), 0.5)), "cell": cell, "count": count}
    folder = Path(f"{folder_of(obj)}_by_hand") / "data"
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)
    for frame in frames or range(domain.cache_frame_start, domain.cache_frame_end + 1):
        (folder / f"fluid_data_{frame:04}.vdb").write_bytes(pickle.dumps(gas))


def write_cache(obj, points, frames=None):
    """The files that a bake of water leaves, all with the same points, given in the world. See `by_hand`."""
    middle = obj.matrix_world.translation  # that of a cube is in its middle
    turned = np.array(obj.matrix_world.to_quaternion().inverted().to_matrix())
    small = (np.asarray(points, "f8") - np.array(middle)) @ turned.T / longest(obj)
    data = len(small).to_bytes(4, "little") + small.astype("<f4").tobytes() + bytes(8)
    folder, domain = Path(f"{folder_of(obj)}_by_hand") / "mesh", settings(obj)
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)
    packed = gzip.compress(data, 1)
    for frame in frames or range(domain.cache_frame_start, domain.cache_frame_end + 1):
        (folder / f"fluid_mesh_{frame:04}.bobj.gz").write_bytes(packed)


def water_of(obj, frame: int) -> tuple:
    """The points and triangles of the water that was baked, in the world."""
    data = gzip.decompress((folder_of(obj) / "mesh" / f"fluid_mesh_{frame:04}.bobj.gz").read_bytes())
    count = int.from_bytes(data[:4], "little")
    points = np.frombuffer(data, "<f4", count * 3, 4).reshape(-1, 3)
    at = 4 + count * 12
    at += 4 + 12 * int.from_bytes(data[at : at + 4], "little")
    faces = np.frombuffer(data, "<i4", int.from_bytes(data[at : at + 4], "little") * 3, at + 4).reshape(-1, 3)
    middle = np.array(obj.matrix_world.translation)
    return points * longest(obj) + middle, faces


def light(points, faces, most: int) -> dict:
    """A light copy of the water for the site, in centimeters."""
    mesh = bpy.data.meshes.new("Light")
    mesh.from_pydata(points.tolist(), [], faces.tolist())
    obj = bpy.data.objects.new("Light", mesh)
    bpy.context.scene.collection.objects.link(obj)
    modifier = obj.modifiers.new("Decimate", "DECIMATE")
    modifier.ratio = min(1, most / len(faces))
    shown = obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
    made = {"points": [round(value * 100) for vert in shown.vertices for value in vert.co], "faces": [vertex for face in shown.polygons for vertex in face.vertices]}
    bpy.data.objects.remove(obj)
    return made


def keep(name: str, made: dict):
    kept = json.loads(KEPT.read_text()) if KEPT.exists() else {}
    kept[name] = made
    KEPT.write_text("{\n" + ",\n".join(f"  {json.dumps(key)}: {json.dumps(value, separators=(',', ':'))}" for key, value in sorted(kept.items())) + "\n}\n")


def kept_water(name: str):
    """The water that the site shows, as an object."""
    made = json.loads(KEPT.read_text())[name]
    points, faces = made["points"], made["faces"]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([[value / 100 for value in points[i : i + 3]] for i in range(0, len(points), 3)], [], [faces[i : i + 3] for i in range(0, len(faces), 3)])
    # Two points can meet when they are rounded to centimeters.
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.001)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=0.001)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj
