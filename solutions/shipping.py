"""What the solution scripts of level 8 share: props on their way to Unity, their shapes for the site and real exports."""

import contextlib
import io
import re
import shutil
import tempfile
from contextlib import contextmanager
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector

import animating
import common
import panels
import studio

# The settings of the export window that lesson 8-02 saves as a preset for props.
PROP = {"apply_scale_options": "FBX_SCALE_ALL", "bake_space_transform": True}
# Those of lesson 8-03, for a body with bones.
RIGGED = {"apply_scale_options": "FBX_SCALE_ALL", "object_types": {"ARMATURE", "MESH"}, "use_armature_deform_only": True, "add_leaf_bones": False}
ORIGIN = {"color": "#F0A030", "roughness": 1}


def add_origin(obj, size=0.045):
    """A small mark where the origin of an object is, as Blender's orange point."""
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=1, radius=size)
    mark = animating.made("Origin", bm, ORIGIN)
    mark.location = obj.matrix_world.translation
    return mark


def export(path: Path, stages: dict, parts: dict, paints: dict, slots: dict | None = None, shown: tuple = (), apart=None, strips: dict | None = None, **more):
    """Writes the build.json of a lesson with several objects.

    `stages` maps a shape to a function that builds the scene. `parts` maps a group to the name of its object, or to a
    name and a function that says for a face, in the axes of the object, whether it is in the group. The first group that
    fits a face gets it. An object that is not in a scene is folded to a point. `paints` maps a group to its color.
    `strips` maps the name of a group of edges to the group of faces that has them, as for a bevel. `more` goes to export_build.
    """
    named = {group: part if isinstance(part, tuple) else (part, None) for group, part in parts.items()}
    order = list(dict.fromkeys(name for name, _test in named.values()))
    meshes, scenes = {}, {}
    for shape, make in stages.items():
        common.reset_scene()
        make()
        bpy.context.view_layer.update()
        scenes[shape] = {}
        for name in order:
            obj = bpy.context.scene.objects.get(name)
            if obj is None:
                continue
            faces = [tuple(face.vertices) for face in obj.data.polygons]
            looks = [(Vector(face.center), Vector(face.normal), face.material_index) for face in obj.data.polygons]
            if meshes.setdefault(name, (faces, looks))[0] != faces:
                common.fail(f"{name} has other faces in {shape}")
            scenes[shape][name] = [tuple(obj.matrix_world @ vert.co) for vert in obj.data.vertices]
    if missing := [name for name in order if name not in meshes]:
        common.fail(f"{missing} is in no scene")
    faces, groups, first = [], {group: [] for group in named}, 0
    placed = {shape: [] for shape in stages}
    for name in order:
        sides, looks = meshes[name]
        for side, look in zip(sides, looks):
            group = next((group for group, (owner, test) in named.items() if owner == name and (test is None or test(*look))), None)
            if group is None:
                common.fail(f"a face of {name} is in no group: {look}")
            groups[group].append(len(faces))
            faces.append(tuple(first + vertex for vertex in side))
        count = max(max(side) for side in sides) + 1
        first += count
        for shape, there in scenes.items():
            placed[shape] += there.get(name, [(0.0, 0.0, 0.0)] * count)
    common.reset_scene()
    mesh = bpy.data.meshes.new("Props")
    mesh.from_pydata(placed[next(iter(placed))], [], faces)
    # An object of one group has the name of that group, and one of several its own.
    made = {name: [group for group, (owner, _test) in named.items() if owner == name] for name in order}
    whole = {own[0] if len(own) == 1 else name.lower(): own for name, own in made.items()}
    looks = {group: {"color": paint["color"], "metallic": paint.get("metallic", 0), "roughness": paint.get("roughness", 0.7)} for group, paint in paints.items()}
    if strips:
        numbers = {edge.key: edge.index for edge in mesh.edges}
        more["edge_groups"] = {name: sorted({numbers[key] for face in groups[group] for key in mesh.polygons[face].edge_keys}) for name, group in strips.items()}
    common.export_build(path, mesh, placed, groups, objects=whole, paints={shape: looks for shape in placed}, apart=apart, **more)


def crate(name="Test Crate", size=0.5, place=(0, 0)):
    bm = bmesh.new()
    animating.box(bm, (-size / 2, -size / 2, 0), (size / 2, size / 2, size))
    obj = animating.made(name, bm, {"color": "#8A5A32"})
    obj.location = (*place, 0)
    return obj


def prove_window(lesson, settings: dict) -> str:
    """Does in the export window what the texts of the steps say, and compares each picture of it with the page.

    From File > Export on, a step has the picture when its text names a setting, and the rings are round those that it
    names. In the end the window must have `settings`, with which the proofs export.
    """
    kinds = bpy.ops.export_scene.fbx.get_rna_type().properties
    names = {prop.name: name for name, prop in kinds.items() if name not in ("rna_type", "filepath")}
    choices = {(prop.name, item.name): item.identifier for prop in kinds if prop.type == "ENUM" for item in prop.enum_items}
    name = f"({'|'.join(map(re.escape, sorted(names, key=len, reverse=True)))})"
    now, is_open, shown = {}, False, 0

    def has(setting, value):
        if now.get(names[setting], kinds[names[setting]].default) != value:
            common.fail(f"{step['id']} says that {setting} is {value}, and in the window it is not")

    for step in lesson["steps"]:
        text = step["text"]
        is_open |= "File > Export > FBX (.fbx)" in text
        used = set()
        if is_open:
            for setting in re.findall(rf"\btick {name}", text, re.IGNORECASE):
                now[names[setting]] = True
                used.add(setting)
            for setting in re.findall(rf"\bturn {name} off", text, re.IGNORECASE):
                now[names[setting]] = False
                used.add(setting)
            for setting, choice in re.findall(rf"\b[Ss]et {name} to ([\w ]+)", text):
                now[names[setting]] = choices[setting, choice]
                used.add(setting)
            for setting, choice in re.findall(rf"{name} at (-?[XYZ] \w+)", text):
                has(setting, choices[setting, choice])
                used.add(setting)
            for setting, word in re.findall(rf"{name} (off|must be off|is ticked)", text):
                has(setting, word == "is ticked")
                used.add(setting)
            for one, more in re.findall(r"Click (\w+), hold Shift and click (\w+)", text):
                now["object_types"] = {choices["Object Types", one], choices["Object Types", more]}
                used |= {one, more}
            used |= {f"arrow of {panel}" for panel in re.findall(r"Open the panel (\w+)", text)}
            used |= {"plus"} if "lick the plus" in text else set()
        rings = panels.rings_of(step["panel"]) if step.get("panel", {}).get("tab") == panels.EXPORT_WINDOW else set()
        if used != rings:
            common.fail(f"{step['id']} uses {sorted(used)} in the export window, and the page has a ring round {sorted(rings)}")
        if used:
            shown += 1
            panels.assert_panel(step, f"step {step['id']}", now)
        is_open &= "click Export FBX" not in text
    if now != settings:
        common.fail(f"after the steps the export window has {now}, and the proofs export with {settings}")
    return f"{shown} steps show the export window as the add-on draws it, and in the end it has the settings of the proofs: {sorted(now)}"


@contextmanager
def folder():
    """A new folder for the .blend and the .fbx of a proof. It gives a function that saves and exports.

    That function gets the name of the .fbx, the objects to select and the settings of the export window.
    """
    where = Path(tempfile.mkdtemp(prefix="blearn-"))

    def ship(file: str | None, only: list | None = None, **settings):
        for old in where.glob("*.fbx"):
            old.unlink()
        bpy.ops.wm.save_as_mainfile(filepath=str(where / "work.blend"))
        if file is None:
            return
        for obj in bpy.context.scene.objects:
            obj.select_set(only is None or obj.name in only)
        with contextlib.redirect_stdout(io.StringIO()):
            bpy.ops.export_scene.fbx(filepath=str(where / file), use_selection=only is not None, **settings)

    try:
        yield ship
    finally:
        shutil.rmtree(where)


def brazier(times=(1, 1, 1)):
    """The brazier of the level 2 project with its origin under it, `times` as big along each axis."""
    obj = studio.add_brazier()
    for vert in obj.data.vertices:
        vert.co = [value * by for value, by in zip(vert.co, times)]
    return obj
