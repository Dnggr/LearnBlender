"""The studio of level 4: a painted brazier on a backdrop that curves up, lamps, a camera and the renders.

The brazier is that of lesson 3-01. Its paint is one material for each part, without pictures, so the starter
files stay small. The renders are what the page shows, because the viewer has a light of its own.
"""

import json
import math
import shutil
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector

import common
import facts

MODELS_OF = common.repo_root() / "lessons" / "assets" / "3-01-material-nodes" / "starter.blend"
# Where a lamp points and a camera looks: the middle of the brazier, a little above half its height.
MIDDLE = Vector((0, 0, 0.6))
PAINTS = {
    "Iron": ("#6B7078", 0.5),
    "Bronze": ("#B0763C", 0.4),
    "Embers": ("#D9481C", 0.8),
}
WIDTH, HEIGHT = 960, 720


def _material(name: str, color: str, roughness: float):
    material = bpy.data.materials.new(name)
    shader = material.node_tree.nodes["Principled BSDF"]
    shader.inputs["Base Color"].default_value = common.linear_of(color)
    shader.inputs["Roughness"].default_value = roughness
    return material


def add_brazier():
    """The brazier on the origin: iron, with a rim of bronze and embers on the floor of its bowl."""
    with bpy.data.libraries.load(str(MODELS_OF)) as (_there, here):
        here.objects = ["Brazier"]
    obj = here.objects[0]
    bpy.context.scene.collection.objects.link(obj)
    obj.data.materials.clear()
    for name, (color, roughness) in PAINTS.items():
        obj.data.materials.append(_material(name, color, roughness))
    for face in obj.data.polygons:
        low = min(obj.data.vertices[vertex].co.z for vertex in face.vertices)
        inside = low > 0.8 and face.normal.z > 0.9 and face.center.z < 1
        face.material_index = 2 if inside else 1 if low > 0.95 else 0
    return obj


def add_backdrop(color: str = "#7C7F86"):
    """A floor that curves up into a wall, so no line shows behind the model."""
    curve = [(3.5 + 1.5 * math.sin(turn), 1.5 - 1.5 * math.cos(turn)) for turn in (step * math.pi / 16 for step in range(9))]
    line = [(-5.0, 0.0), *curve, (5.0, 6.0)]
    mesh = bpy.data.meshes.new("Backdrop")
    mesh.from_pydata([(x, y, z) for y, z in line for x in (-7, 7)], [], [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(len(line) - 1)])
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    mesh.materials.append(_material("Paper", color, 0.9))
    obj = bpy.data.objects.new("Backdrop", mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def add_crates():
    """Two wooden crates behind the brazier, so a picture has something that is further away."""
    wood = _material("Wood", "#8A5A32", 0.7)
    crates = []
    for name, size, place, turn in (("Crate", 0.8, (-1.7, 1.6), 20), ("Small Crate", 0.55, (-0.8, 3.0), 50)):
        half = size / 2
        corners = [(x, y, z) for x in (-half, half) for y in (-half, half) for z in (0, size)]
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(corners, [], [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)])
        mesh.materials.append(wood)
        obj = bpy.data.objects.new(name, mesh)
        obj.location = (*place, 0)
        obj.rotation_euler.z = math.radians(turn)
        bpy.context.scene.collection.objects.link(obj)
        crates.append(obj)
    return crates


def set_world(color: str = "#050507", strength: float = 1.0):
    """A world that is almost black. Without lamps the studio is dark."""
    world = bpy.data.worlds.new("World")
    background = world.node_tree.nodes["Background"]
    background.inputs["Color"].default_value = common.linear_of(color)
    background.inputs["Strength"].default_value = strength
    bpy.context.scene.world = world
    return world


def add_camera(location=(0, -4.4, 1.4), rotation=(80, 0, 0), lens=60.0):
    obj = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
    obj.data.lens = lens
    obj.location = location
    obj.rotation_euler = [math.radians(angle) for angle in rotation]
    bpy.context.scene.collection.objects.link(obj)
    bpy.context.scene.camera = obj
    return obj


def add_light(name: str, location, rotation, power: float, size: float = 1.0, color: str = "#FFFFFF", kind: str = "AREA"):
    """A lamp with the numbers that the learner types."""
    data = bpy.data.lights.new(name, kind)
    data.energy = power
    if kind == "AREA":
        data.size = size
    data.color = common.linear_of(color)[:3]
    obj = bpy.data.objects.new(name, data)
    obj.location = location
    obj.rotation_euler = [math.radians(angle) for angle in rotation]
    bpy.context.scene.collection.objects.link(obj)
    return obj


THREE_LAMPS = {
    "Key": ((-2, -2, 2.5), (55, 0, -45), 150, 1, 4000),
    "Fill": ((2.5, -2, 1.5), (75, 0, 50), 40, 2, 9000),
    "Rim": ((1.5, 2, 2.5), (55, 0, 145), 100, 0.5, None),
}


def add_three_lamps() -> list:
    """The lamps as lesson 4-01 leaves them."""
    lamps = []
    for name, (location, rotation, power, size, temperature) in THREE_LAMPS.items():
        lamp = add_light(name, location, rotation, power, size)
        if temperature:
            lamp.data.use_temperature, lamp.data.temperature = True, temperature
        lamps.append(lamp)
    return lamps


def aim(location, at=MIDDLE) -> tuple:
    """The rotation in whole degrees that points a lamp or a camera at a place."""
    turn = (Vector(at) - Vector(location)).to_track_quat("-Z", "Y").to_euler()
    return tuple(round(math.degrees(angle)) + 0 for angle in turn)


def render(path: Path, engine: str = "BLENDER_EEVEE", samples: int = 32, quality: int = 82, size=(WIDTH, HEIGHT)) -> int:
    """Renders what the active camera sees to a .webp. Returns its size in bytes."""
    scene = bpy.context.scene
    render = scene.render
    render.engine = engine
    render.resolution_x, render.resolution_y = size
    if engine == "CYCLES":
        scene.cycles.samples = samples
    else:
        scene.eevee.taa_render_samples = samples
    old = render.filepath, render.image_settings.file_format, render.image_settings.quality
    render.image_settings.file_format, render.image_settings.quality = "WEBP", quality
    render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
    render.filepath, render.image_settings.file_format, render.image_settings.quality = old
    if not path.exists():
        common.fail(f"{path.name} was not rendered")
    return path.stat().st_size


# What the viewer draws of the studio: the brazier, and a small model of each lamp and camera.


def _solid(bm, corners, faces, matrix):
    verts = [bm.verts.new(matrix @ Vector(corner)) for corner in corners]
    for face in faces:
        bm.faces.new([verts[number] for number in face])


_BOX = [(x, y, z) for x in (-0.5, 0.5) for y in (-0.5, 0.5) for z in (-0.5, 0.5)]
_BOX_FACES = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]


def _box_at(bm, matrix, size, middle):
    _solid(bm, [tuple(one * other + place for one, other, place in zip(corner, size, middle)) for corner in _BOX], _BOX_FACES, matrix)


def lamp_shape(bm, matrix, size: float):
    """A flat panel as large as the area light, and an arrow that shows where it shines."""
    _box_at(bm, matrix, (size, size, 0.05), (0, 0, 0))
    _box_at(bm, matrix, (0.035, 0.035, 0.5), (0, 0, -0.275))
    ring = [(0.09, 0, -0.525), (0, 0.09, -0.525), (-0.09, 0, -0.525), (0, -0.09, -0.525)]
    _solid(bm, [*ring, (0, 0, -0.75)], [(0, 1, 2, 3), (1, 0, 4), (2, 1, 4), (3, 2, 4), (0, 3, 4)], matrix)


def camera_shape(bm, matrix, lens: float = 50.0):
    """A small camera: a body, and the pyramid that Blender draws for what it sees. A longer lens has a narrower one."""
    render = bpy.context.scene.render
    longest = max(render.resolution_x, render.resolution_y)
    x, y = (0.24 * 50 / lens * side / longest for side in (render.resolution_x, render.resolution_y))
    _box_at(bm, matrix, (0.22, 0.16, 0.3), (0, 0, 0.15))
    front = [(-x, -y, -0.4), (x, -y, -0.4), (x, y, -0.4), (-x, y, -0.4)]
    _solid(bm, [*front, (0, 0, 0.02)], [(3, 2, 1, 0), (0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)], matrix)


def export_studio(path: Path, stages: dict, lamps: dict, paints: dict, extra: dict | None = None, camera: str | None = "camera", slots: dict | None = None):
    """Writes build.json: the brazier, the lamps and the camera, each an object, in every stage.

    `stages` maps the name of a shape to a function that builds the scene. `lamps` maps a group to the name of its
    light. A light or camera that is not in the scene yet is folded to a point at its middle. `paints` maps a group to
    its color. `extra` maps a group to the name of one more mesh. `slots` maps a group to a material slot of the
    brazier: those faces are a part of their own.
    """
    parts = {"brazier": "Brazier", **(extra or {}), **lamps, **({camera: "Camera"} if camera else {})}
    placed, build = {}, None
    for shape, make in stages.items():
        common.reset_scene()
        make()
        bpy.context.view_layer.update()
        bm, groups, points = bmesh.new(), {}, []
        for group, name in parts.items():
            obj = bpy.context.scene.objects.get(name)
            first_face, first_point = len(bm.faces), len(bm.verts)
            if obj is not None and obj.type == "MESH":
                part = obj.data.copy()
                part.transform(obj.matrix_world)
                bm.from_mesh(part)
            elif group in (extra or {}) or group == "brazier":
                common.fail(f"{name} is not in {shape}")
            else:
                matrix = obj.matrix_world if obj else Matrix()
                if group == camera:
                    camera_shape(bm, matrix, obj.data.lens if obj else 50.0)
                else:
                    lamp_shape(bm, matrix, obj.data.size if obj else 1.0)
            bm.verts.ensure_lookup_table()
            bm.faces.ensure_lookup_table()
            bm.faces.index_update()
            groups[group] = list(range(first_face, len(bm.faces)))
            if group == "brazier":
                for name, slot in (slots or {}).items():
                    groups[name] = [face.index for face in bm.faces if face.material_index == slot]
                    groups[group] = [number for number in groups[group] if number not in groups[name]]
            fold = None if obj else Vector((0, 0, 0))
            points += [tuple(fold if fold is not None else vert.co) for vert in bm.verts[first_point:]]
        mesh = bpy.data.meshes.new("Studio")
        bm.to_mesh(mesh)
        bm.free()
        placed[shape] = points
        faces = [tuple(face.vertices) for face in mesh.polygons]
        if build is None:
            build = groups, faces
        elif build != (groups, faces):
            common.fail(f"{shape} has other faces than the first shape")
        last = mesh
    colors = {group: {"color": color, "metallic": 0, "roughness": 0.6} for group, color in paints.items()}
    common.export_build(path, last, placed, build[0], objects=[group for group in parts if not slots or group != "brazier"], paints={shape: colors for shape in placed})
    return parts


def said(where: str, *words: str):
    """The text of a lesson must hold each of these pieces."""
    for piece in words:
        if piece not in where:
            common.fail(f"the text does not say: {piece}")


def axes(what: str, numbers) -> str:
    """How a sentence gives three numbers: "Location X to 2, Y to -2 and Z to 2.5"."""
    return "{} X to {:g}, Y to {:g} and Z to {:g}".format(what, *numbers)


def in_list(what: str, numbers) -> str:
    """How a line of a list gives them: "Location: X 2, Y -2, Z 2.5"."""
    return f"{what}: " + ", ".join(f"{axis} {number:g}" for axis, number in zip("XYZ", numbers))


def listed(lesson: dict, key: str, *lines: str):
    """Each of these must be a whole line of the list in this step."""
    text = next(step["text"] for step in lesson["steps"] if step["id"] == key)
    for line in lines:
        if f"- {line}" not in text.split("\n"):
            common.fail(f"the list in step {key} has no line: {line}")


class Proofs(list):
    """Collects what a solution script proves about the checks of its lesson."""

    def __init__(self, lesson: dict):
        super().__init__()
        self.lesson = lesson

    def good(self, what: str):
        bpy.context.view_layer.update()
        self.append(facts.passes(self.lesson, what))

    def bad(self, what: str, *starts: str, silent=("No light", "No object", "There is no action")):
        """Exactly the checks whose labels start this way must fail. Each needs a hint, unless its detail starts with `silent`."""
        bpy.context.view_layer.update()
        labels = [check["label"] for check in self.lesson["checks"]]
        wanted = []
        for start in starts:
            found = [label for label in labels if label.startswith(start)]
            if len(found) != 1:
                common.fail(f"{start} is the start of {found}")
            wanted += found
        results = [result for result in common.run_checks(bpy.context, self.lesson) if not result["ok"]]
        if [result["label"] for result in results] != sorted(wanted, key=labels.index):
            common.fail(f"{what} fails\n  {[(result['label'], result['detail']) for result in results]}\nexpected\n  {wanted}")
        for result in results:
            if not result["hint"] and not result["detail"].startswith(silent):
                common.fail(f"{what}: {result['label']} has no hint")
        self.append(f"{what}: fails " + "; ".join(result["detail"] for result in results))


@contextmanager
def saved_with_picture(size):
    """Gives a function that saves the open file in a scratch folder with a rendered .png of `size` beside it."""
    folder = Path(tempfile.mkdtemp(prefix="blearn-"))

    def save(size=size, color="RGBA", picture=True):
        file = folder / "picture.png"
        file.unlink(missing_ok=True)
        if picture:
            image = bpy.data.images.new("picture", *size, alpha=True)
            settings = bpy.context.scene.render.image_settings
            settings.file_format, settings.color_mode = "PNG", color
            image.save_render(str(file))
            bpy.data.images.remove(image)
        bpy.ops.wm.save_as_mainfile(filepath=str(folder / "work.blend"))

    try:
        yield save
    finally:
        shutil.rmtree(folder)


def color_solid_view():
    """Give each material its own color in Solid view too. Without this, all of a starter file is gray there."""
    for material in bpy.data.materials:
        node = material.node_tree and material.node_tree.nodes.get("Principled BSDF")
        if node:
            glows = node.inputs["Emission Strength"].default_value > 0
            shown = node.inputs["Emission Color" if glows else "Base Color"]
            # A texture has no single color. The last one of its Color Ramp comes closest, and a picture gets the color of PAINTS.
            ramp = next((other.color_ramp for other in material.node_tree.nodes if other.type == "VALTORGB"), None)
            if not shown.is_linked:
                material.diffuse_color = shown.default_value
            elif ramp:
                material.diffuse_color = ramp.elements[-1].color
            elif material.name in PAINTS:
                material.diffuse_color = common.linear_of(PAINTS[material.name][0])


def write_lesson_files(lesson_id: str, make_starter, export, prove, renders: dict, limits=(80_000, 80_000), near=0.01):
    """The main part of a solution script from level 4 on: starter, shapes, proofs and renders, and the report of them.

    A lesson that starts from nothing has no `starter`, and then `make_starter` is not used.

    `export` gets the path of build.json, and `prove` the lesson and returns lines. `renders` maps a name to a function
    that builds the scene and returns the settings for `render`. `--no-renders` keeps the pictures that are there.
    """
    lesson = common.load_lesson(lesson_id)
    assets = common.repo_root() / "lessons" / "assets" / lesson_id
    assets.mkdir(parents=True, exist_ok=True)
    keep = "--no-renders" in sys.argv
    start_file = assets / lesson["starter"] if lesson.get("starter") else None
    old = start_file.read_bytes() if start_file and start_file.exists() else None
    for file in assets.glob("*"):
        # A script for Unity is written by hand, so it stays.
        if file.suffix != ".cs" and not (keep and file.suffix == ".webp"):
            file.unlink()
    if start_file:
        starter = make_starter()
        color_solid_view()
        common.save_starter(start_file, starter)
        kept = common.keep_if_same(start_file, old)
    build_file = assets / "build.json"
    export(build_file)
    build = json.loads(build_file.read_text())
    proofs = prove(lesson)
    common.reset_scene()
    counts = facts.check_hotspots(lesson, build, near)
    sizes = {}
    for name, make in ({} if keep else renders).items():
        sizes[name] = render(assets / f"{name}.webp", **(make() or {}))
    for what, size, limit in ((build_file.name, build_file.stat().st_size, limits[0]), *((name, size, limits[1]) for name, size in sizes.items())):
        if size > limit:
            common.fail(f"{what} is {size} bytes, the limit is {limit}")
    print(f"\nLesson {lesson_id}")
    for proof in proofs:
        print(f"  {proof}")
    print(f"  numbers on each shape: {counts}")
    print(f"  renders in bytes: {sizes or 'kept'}")
    if start_file:
        print(f"  {'kept' if kept else 'wrote'} {start_file.name}: {start_file.stat().st_size} bytes")
    print(f"  wrote {build_file.name}: {build_file.stat().st_size} bytes")
