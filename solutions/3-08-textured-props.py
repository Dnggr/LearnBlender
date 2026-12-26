"""Builds the brazier and the crate of lesson 3-08, follows the plan, proves the checks and exports the shapes.

Both models are those of lesson 3-01, read from its starter file. `plan` does every step with the operators that its
text starts. solutions/painting.py paints, because a script has no mouse.

Run it with `node scripts/run-blender.mjs solutions/3-08-textured-props.py`, then `npm run sync`.
"""

import importlib.util
import json
import math
import sys
import tempfile
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))

import common  # noqa: E402
import facts  # noqa: E402
import panels  # noqa: E402
from blearn import rules  # noqa: E402
from painting import Canvas, new_slot, save_all_images  # noqa: E402

LESSON_ID = "3-08-textured-props"
ASSETS = common.repo_root() / "lessons" / "assets" / LESSON_ID
MODELS_OF = common.repo_root() / "lessons" / "assets" / "3-01-material-nodes" / "starter.blend"
MAX_BUILD_BYTES = 220_000  # most of it is the two pictures

SIZE, SMALL = 1024, 256
IRON, BRONZE, EMBERS = "#70757D", "#A8703A", "#D9481C"
DARK, LIGHT = "#5A3417", "#A86F3C"

# Radius and height of the rings of the brazier where a seam runs: the lower edge of the foot, the end of
# the foot, the end of the stem, the outer and the inner edge of the rim, and the floor of the bowl.
RINGS = ((0.34, 0.0), (0.13, 0.18), (0.09, 0.62), (0.5, 1.1), (0.42, 1.1), (0.24, 0.84))
RINGS_OF = {"low_rings": (1, 2), "rim_rings": (3, 4), "floor_ring": (5,), "under_ring": (0,)}
CRATE = 0.8
# The angles of the upright lines of the stem. The first four end at the floor of the bowl. The others run on across
# it and across the underside, and come back on the other side.
GOOD_LINES, WRONG_LINES = (-67.5, -112.5, 67.5, 112.5), (-22.5, -157.5, 22.5, 157.5)

# The parts of the picture that are objects in Blender.
OBJECTS = {"brazier": ["foot", "stem", "bowl", "rim", "inside", "under", "floor"], "crate": ["crate_faces"]}

# The shape that the page shows from each of these steps on.
STAGES = {
    "s1": "start", "s2g": "cut", "s3c": "cut_floor", "s3f": "marked", "s5b": "iron", "s6c": "painted", "s7": "marked",
    "s7b": "metal", "s7g": "embers", "s8": "marked", "s8e": "crate_marked", "s9": "embers", "s9c": "waves", "s9d": "wood",
    "s10e": "baked", "s11": "crate_marked", "s11c": "baked",
}  # fmt: skip
BRAZIER_SEAMS = ["upright", *RINGS_OF]
SEAMS = {
    "cut": ["upright", "low_rings", "rim_rings"],
    "cut_floor": ["upright", "low_rings", "rim_rings", "floor_ring"],
    **dict.fromkeys(("marked", "iron", "painted", "metal", "embers"), BRAZIER_SEAMS),
    **dict.fromkeys(("crate_marked", "waves", "wood", "baked"), [*BRAZIER_SEAMS, "crate_uprights", "crate_low"]),
}



# The models.


def build_starter():
    common.reset_scene()
    with bpy.data.libraries.load(str(MODELS_OF)) as (_there, here):
        here.objects = ["Brazier", "Crate"]
    for obj in here.objects:
        bpy.context.scene.collection.objects.link(obj)
    bpy.context.view_layer.update()
    return here.objects


def ring_of(at):
    """Which of the rings a corner of the brazier lies on, or None."""
    return next((ring for ring, (radius, z) in enumerate(RINGS) if math.hypot(math.hypot(at.x, at.y) - radius, at.z - z) < 1e-3), None)


def part_of(face):
    """The part of the brazier that a face belongs to."""
    heights = {round(vert.z, 3) for vert in face}
    if len(heights) == 1 and heights != {1.1}:
        return "under" if heights == {0} else "floor"
    middle = sum(face, Vector((0, 0, 0))) / len(face)
    out, z = math.hypot(middle.x, middle.y), middle.z
    if z < 0.18:
        return "foot"
    if z < 0.62:
        return "stem"
    if abs(z - 1.1) < 1e-3:
        return "rim"
    # The wall inside the bowl is steeper and lies nearer to the middle.
    return "inside" if z > 0.84 and out < 0.24 + (z - 0.84) * 0.18 / 0.26 + 1e-3 else "bowl"


def parts_of(brazier):
    corners = [vertex.co for vertex in brazier.data.vertices]
    parts = {}
    for face in brazier.data.polygons:
        parts.setdefault(part_of([corners[vertex] for vertex in face.vertices]), []).append(face.index)
    sizes = {name: len(faces) for name, faces in parts.items()}
    if sizes != {"foot": 16, "stem": 8, "bowl": 24, "rim": 8, "inside": 8, "under": 3, "floor": 3}:
        common.fail(f"the parts of the brazier are {sizes}")
    return parts


def on_ring(*rings):
    """An edge of one of these rings, for the functions below."""

    def fits(a, b):
        # A line across the floor or the underside has its ends further apart than a side of the ring.
        side = 2 * RINGS[ring_of(a)][0] * math.sin(math.pi / 8) if ring_of(a) is not None else 0
        return ring_of(a) in rings and ring_of(a) == ring_of(b) and (a - b).length < side + 1e-3

    return fits


def on_line(angle):
    """An edge of the upright line at an angle, on the outside and in the bowl."""
    return lambda a, b: all(abs((math.degrees(math.atan2(at.y, at.x)) - angle + 180) % 360 - 180) < 0.1 for at in (a, b))


def crate_corner(a, b):
    """One of the four upright edges at the corners of the crate."""
    return abs(a.z - b.z) > 0.7 and all(abs(abs(value) - CRATE / 2) < 1e-4 for at in (a, b) for value in at[:2])


def crate_low(*sides):
    """An outer edge of the crate's underside, on these sides: x and y as -1, 0 or 1."""

    def fits(a, b):
        middle = (a + b) / 2
        return max(a.z, b.z) < 0.01 and any((middle.xy - Vector(side) * CRATE / 2).length < 1e-3 for side in sides)

    return fits


def edge_groups_of(crate, line):
    """The edges of the brazier and of the crate that the steps select, by the names of the build."""
    ours = {"upright": on_line(line), **{name: on_ring(*rings) for name, rings in RINGS_OF.items()}}
    return ours, {"crate_uprights": crate_corner, "crate_low": crate_low((1, 0), (-1, 0), (0, 1))}


# What the learner does.


def press(operator, **options):
    """A key or a menu row in the 3D viewport, which must do something."""
    with facts.in_viewport():
        if operator(**options) != {"FINISHED"}:
            common.fail(f"{operator.idname()} did nothing")


def mode(name):
    if bpy.context.object.mode != name:
        press(bpy.ops.object.mode_set, mode=name)


def select_mode(name):
    """1, 2 or 3. The number of the mode that is on does nothing."""
    if tuple(bpy.context.tool_settings.mesh_select_mode) != tuple(name == kind for kind in ("VERT", "EDGE", "FACE")):
        press(bpy.ops.mesh.select_mode, type=name)


def alt_click(obj, wanted, shift=False):
    """Alt + Click on the first edge that `wanted` accepts."""
    bm = bmesh.from_edit_mesh(obj.data)
    number = next(edge.index for edge in bm.edges if wanted(*(vert.co for vert in edge.verts)))
    press(bpy.ops.mesh.loop_select, object_index=0, edge_index=number, toggle=shift)


def click(obj, kind, wanted, shift=False):
    """A click on one part and Shift + Click on the others: the `edges` or `faces` whose corners `wanted` accepts."""
    if not shift:
        bpy.ops.mesh.select_all(action="DESELECT")
    bm = bmesh.from_edit_mesh(obj.data)
    for item in getattr(bm, kind):
        if wanted(*(vert.co for vert in item.verts)):
            item.select_set(True)
    bmesh.update_edit_mesh(obj.data)


def click_part(obj, part):
    click(obj, "faces", lambda *corners: part_of(corners) == part)


def mark():
    """Ctrl + E > Mark Seam."""
    press(bpy.ops.mesh.mark_seam, clear=False)


def select_all():
    press(bpy.ops.mesh.select_all, action="SELECT")


def unwrap():
    """A, then U > Unwrap Angle Based."""
    select_all()
    press(bpy.ops.uv.unwrap, method="ANGLE_BASED")


def middle_lines(brazier) -> list[float]:
    """The angles of the two upright lines in the middle of the stem, seen from the front, from left to right."""
    corners = {round(math.degrees(math.atan2(at.y, at.x)), 1): at.x for vertex in brazier.data.vertices if ring_of(at := vertex.co) == 1}
    seen = [angle for angle in corners if angle < 0]
    return sorted(sorted(seen, key=lambda angle: abs(corners[angle]))[:2], key=corners.get)


# The plan.


def cut_brazier(brazier, line):
    """Steps 2 to 4 of the plan. `line` is the angle of the upright line."""
    facts.click(brazier)
    mode("EDIT")
    yield "s2", "UV Editing"
    select_all()
    yield "s2b", "UV Editing"
    select_mode("EDGE")
    yield "s2c", "UV Editing"
    stem = lambda a, b: on_line(line)(a, b) and {ring_of(a), ring_of(b)} == {1, 2}  # noqa: E731
    alt_click(brazier, stem)
    yield "s2d", "UV Editing"
    for step, name in (("s2e", "low_rings"), ("s2f", "rim_rings")):
        for ring in RINGS_OF[name]:
            alt_click(brazier, on_ring(ring), shift=True)
        yield step, "UV Editing"
    mark()
    yield "s2g", "UV Editing"
    for part, (faces, ring, marked) in {"floor": ("s3", "s3b", "s3c"), "under": ("s3d", "s3e", "s3f")}.items():
        select_mode("FACE")
        click_part(brazier, part)
        yield faces, "UV Editing"
        press(bpy.ops.mesh.region_to_loop)
        yield ring, "UV Editing"
        mark()
        yield marked, "UV Editing"
    yield "s3g", "UV Editing"
    unwrap()
    yield "s4", "UV Editing"
    yield "s4b", "UV Editing"


def paint_brazier(brazier):
    mode("TEXTURE_PAINT")
    yield "s5", "Texture Paint"
    image = new_slot(brazier, "Brazier paint", IRON, SIZE)
    yield "s5b", "Texture Paint"
    material = brazier.active_material
    material.name = "Iron"
    material.node_tree.nodes["Principled BSDF"].inputs["Metallic"].default_value = 1
    yield "s5c", "Texture Paint"
    mesh = brazier.data
    mesh.use_paint_mask = True
    if not all(face.select for face in mesh.polygons):
        common.fail("not all faces are selected when the paint mask goes on, so the numpad key does not show the brazier up close")
    yield "s6", "Texture Paint"
    press(bpy.ops.paint.face_select_all, action="DESELECT")
    parts = parts_of(brazier)
    for part in ("foot", "rim"):
        mesh.polygons[parts[part][0]].select = True
        press(bpy.ops.paint.face_select_linked)
    yield "s6b", "Texture Paint"
    canvas = Canvas(brazier, SIZE, IRON)
    canvas.paint(BRONZE, [face.index for face in mesh.polygons if face.select])
    canvas.fill_image(image)
    yield "s6c", "Texture Paint"
    mesh.use_paint_mask = False
    yield "s6d", "Texture Paint"


def add_embers(brazier):
    mode("OBJECT")
    yield "s7", "Layout"
    yield "s7b", "Layout"
    press(bpy.ops.object.material_slot_add)
    # New puts the material into the empty slot, which without a window it can't find.
    material = brazier.active_material = bpy.data.materials.new("Embers")
    material.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*common.linear_of(EMBERS)[:3], 1)
    yield "s7c", "Layout"
    mode("EDIT")
    select_mode("FACE")
    press(bpy.ops.mesh.select_all, action="DESELECT")
    yield "s7d", "Layout"
    click_part(brazier, "floor")
    yield "s7e", "Layout"
    press(bpy.ops.mesh.select_more)
    yield "s7f", "Layout"
    brazier.active_material_index = 1
    press(bpy.ops.object.material_slot_assign)
    mode("OBJECT")
    yield "s7g", "Layout"


def cut_crate(crate):
    facts.click(crate)
    mode("EDIT")
    yield "s8", "UV Editing"
    select_all()
    select_mode("EDGE")
    yield "s8b", "UV Editing"
    click(crate, "edges", crate_corner)
    yield "s8c", "UV Editing"
    # From below, X points to the right and the back is at the lower edge of the view.
    for side in ((1, 0), (-1, 0), (0, 1)):
        click(crate, "edges", crate_low(side), shift=True)
    yield "s8d", "UV Editing"
    mark()
    yield "s8e", "UV Editing"
    unwrap()
    yield "s8f", "UV Editing"


def bake_crate(crate):
    """The wood from nodes, and the bake."""
    mode("OBJECT")
    yield "s9", "Shading"
    material = bpy.data.materials.new("Wood")
    crate.data.materials.append(material)
    tree = material.node_tree
    shader = tree.nodes["Principled BSDF"]
    shader.inputs["Roughness"].default_value = 0.8
    yield "s9b", "Shading"
    wave = tree.nodes.new("ShaderNodeTexWave")
    tree.nodes.active = wave
    wave.bands_direction = "Z"
    wave.inputs["Distortion"].default_value = 5
    tree.links.new(wave.outputs["Color"], shader.inputs["Base Color"])
    yield "s9c", "Shading"
    ramp = tree.nodes.new("ShaderNodeValToRGB")
    tree.nodes.active = ramp
    tree.links.new(wave.outputs["Color"], ramp.inputs["Factor"])
    tree.links.new(ramp.outputs["Color"], shader.inputs["Base Color"])
    for stop, color in zip(ramp.color_ramp.elements, (DARK, LIGHT)):
        stop.color = (*common.linear_of(color)[:3], 1)
    yield "s9d", "Shading"
    node = tree.nodes.new("ShaderNodeTexImage")
    node.image = bpy.data.images.new("Crate baked", SIZE, SIZE)
    tree.nodes.active = node
    yield "s10", "Shading"
    scene = bpy.context.scene
    scene.render.engine, scene.cycles.samples = "CYCLES", 16
    yield "s10b", "Shading"
    scene.cycles.bake_type = "DIFFUSE"
    bake = scene.render.bake
    bake.use_pass_direct = bake.use_pass_indirect = False
    yield "s10c", "Shading"
    if bpy.ops.object.bake(type=scene.cycles.bake_type) != {"FINISHED"}:
        common.fail("Blender did not bake the crate")
    yield "s10d", "Shading"
    tree.links.new(node.outputs["Color"], shader.inputs["Base Color"])
    yield "s10e", "Shading"


# Where the pictures are saved. It is gone when the script ends.
FOLDER = tempfile.TemporaryDirectory()


def save_as(name):
    """Image > Save As in the UV Editor."""
    image = bpy.data.images[name]
    image.filepath_raw, image.file_format = str(Path(FOLDER.name) / f"{name}.png"), "PNG"
    image.save()


def save_pictures():
    mode("EDIT")
    save_as("Crate baked")
    yield "s11", "UV Editing"
    save_as("Brazier paint")
    yield "s11b", "UV Editing"
    mode("OBJECT")
    yield "s11c", "Layout"
    yield "s11d", "Layout"


def plan(brazier, crate, line):
    """The steps in their order. Gives the id of each one when it is done, and the workspace it ends in."""
    yield "s1", "Layout"
    yield from cut_brazier(brazier, line)
    yield from paint_brazier(brazier)
    yield from add_embers(brazier)
    yield from cut_crate(crate)
    yield from bake_crate(crate)
    yield from save_pictures()


def follow_steps(seen=lambda step, place, brazier, crate: None, until="s11d", line=GOOD_LINES[0]):
    """The plan up to one of its steps, and then Object Mode. `seen` is called after each."""
    brazier, crate = build_starter()
    for step, place in plan(brazier, crate, line):
        seen(step, place, brazier, crate)
        if step == until:
            break
    else:
        common.fail(f"the plan has no step {until}")
    if bpy.context.object:
        mode("OBJECT")
    return brazier, crate


# The shapes for the picture.


def colors_on(brazier) -> dict:
    """The color that each part of the brazier has in its picture."""
    canvas = Canvas(brazier, SIZE, IRON)
    canvas.pixels = common.pixels_of(bpy.data.images["Brazier paint"])
    return {name: canvas.color_of(faces) for name, faces in parts_of(brazier).items()}


def build_shapes():
    paints, images, uvs = {}, {}, {}

    def seen(step, _place, brazier, crate):
        if step in ("s5b", "s6c"):
            # Texture Paint shows only the picture, so nothing looks like metal there.
            paints[STAGES[step]] = {name: {"color": color, "metallic": 0, "roughness": 0.5} for name, color in colors_on(brazier).items()}
        elif step == "s7b":
            real = common.paint_of(brazier.material_slots[0].material, brazier, image="brazier", uv="map")
            look = {key: real[key] for key in ("metallic", "roughness")}
            paints["metal"] = {name: {"color": color, **look} for name, color in colors_on(brazier).items()}
            images["brazier"] = common.picture_of(common.pixels_of(bpy.data.images["Brazier paint"]), SMALL)
        elif step == "s7g":
            embers = common.paint_of(brazier.material_slots[1].material)
            paints["embers"] = {**paints["metal"], "floor": embers, "inside": embers}
        elif step in ("s9c", "s9d"):
            paints[STAGES[step]] = {**paints["embers"], "crate_faces": common.paint_of(crate.active_material, crate)}
        elif step == "s10e":
            images["crate"] = common.picture_of(common.pixels_of(bpy.data.images["Crate baked"]), SMALL)
            paints["baked"] = {**paints["embers"], "crate_faces": common.paint_of(crate.active_material, crate, image="crate", uv="map")}

    brazier, crate = follow_steps(seen)
    uvs["map"] = [*common.uvs_of(brazier.data), *common.uvs_of(crate.data)]
    groups = parts_of(brazier)
    first = [vertex.co.copy() for vertex in brazier.data.vertices]
    alone = [vertex.co.copy() for vertex in crate.data.vertices]
    beside = [at + crate.location for at in alone]
    faces = [list(face.vertices) for face in brazier.data.polygons]
    groups["crate_faces"] = list(range(len(faces), len(faces) + len(crate.data.polygons)))
    faces += [[len(first) + vertex for vertex in face.vertices] for face in crate.data.polygons]
    mesh = bpy.data.meshes.new("Parts")
    mesh.from_pydata([tuple(at) for at in (*first, *beside)], [], faces)
    mesh.update()
    ours, theirs = edge_groups_of(crate, GOOD_LINES[0])
    edges = {}
    for edge in mesh.edges:
        ends = list(edge.vertices)
        mine = max(ends) < len(first)
        a, b = (first[vertex] if mine else alone[vertex - len(first)] for vertex in ends)
        for name, wanted in (ours if mine else theirs).items():
            if wanted(a, b):
                edges.setdefault(name, []).append(edge.index)
    # Both models stand there all the time. The stages differ in their seams and in what the faces look like.
    shapes = {shape: [*first, *beside] for shape in dict.fromkeys(STAGES.values())}
    return (mesh, shapes, groups), {"paints": paints, "images": images, "uvs": uvs, "edge_groups": edges, "objects": OBJECTS, "seams": SEAMS}


def in_scene(*objects):
    """The meshes of some objects as one, with their corners where they are in the scene."""
    bm = bmesh.new()
    for obj in objects:
        obj.update_from_editmode()
        part = obj.data.copy()
        part.transform(obj.matrix_world)
        bm.from_mesh(part)
    mesh = bpy.data.meshes.new("Scene")
    bm.to_mesh(mesh)
    bm.free()
    return mesh


def export_shapes(path, lesson):
    parts, more = build_shapes()
    common.export_build(path, *parts, **more)
    written = path.read_bytes()
    with tempfile.TemporaryDirectory() as folder:
        again = Path(folder) / path.name
        parts, more = build_shapes()
        common.export_build(again, *parts, **more)
        if again.read_bytes() != written:
            common.fail(f"{path.name} differs between two exports of the same model")
    if len(written) > MAX_BUILD_BYTES:
        common.fail(f"{path.name} is {len(written)} bytes, the limit is {MAX_BUILD_BYTES}")
    build = json.loads(written)
    proofs = [f"two exports of {path.name} are the same {len(written)} bytes"]
    views = {name: facts.workspace(name) for name in ("Layout", "UV Editing", "Texture Paint", "Shading")}
    modes = {name: view[0] for name, view in views.items()}
    facts.expect("the modes of the workspaces", modes, {"Layout": "OBJECT", "UV Editing": "EDIT", "Texture Paint": "TEXTURE_PAINT", "Shading": "OBJECT"})
    steps = {step["id"]: step for step in lesson["steps"]}
    names = {"brazier": "Brazier", "crate": "Crate"}
    done, stage, counts = [], None, dict.fromkeys(("objects", "uv", "nodes", "edit"), 0)

    def matches(key, place, brazier, crate):
        """The page shows this step as Blender is now."""
        nonlocal stage
        step, what = steps[key], f"step {key}"
        done.append(key)
        stage = STAGES.get(key, stage)
        active = {"brazier": brazier, "crate": crate}.get(step.get("active"), brazier)
        found = {"OBJECT": "object", "EDIT": "edit", "TEXTURE_PAINT": "paint"}[active.mode]
        if (step["model"], step["mode"]) != (stage, found):
            common.fail(f"{what} shows {step['model']} in {step['mode']} mode, and the plan is at {stage} in {found} mode")
        if ("uv" in step) != (place == "UV Editing"):
            common.fail(f"{what} ends in the workspace {place}, and the page shows it {'with' if 'uv' in step else 'without'} the UV Editor")
        if key == "s7b":
            views["Layout"] = ("OBJECT", "MATERIAL", "MATERIAL")
        materials = [slot.material for obj in (brazier, crate) for slot in obj.material_slots]
        # Solid view has the picture in Texture Paint, and elsewhere the plain gray that every new material has there.
        colored = bool(materials) and views[place][1:] != ("SOLID", "MATERIAL")
        if colored != (stage in build["paints"]) or any(tuple(round(value, 2) for value in one.diffuse_color[:3]) != (0.8, 0.8, 0.8) for one in materials):
            common.fail(f"{what} shows {stage}, and the view in {place} is {views[place][1:]}")
        metal = {paint["metallic"] for part, paint in build["paints"].get(stage, {}).items() if part == "stem"}
        if metal and metal != {1 if views[place][1] == "MATERIAL" else 0}:
            common.fail(f"{what} shows Metallic {metal} in {views[place]}")
        if step["mode"] == "object" and key != "s1":
            common.assert_objects_selected(step, names, what)
            counts["objects"] += 1
        if step["mode"] == "edit":
            kinds = bpy.context.scene.tool_settings.mesh_select_mode
            facts.expect(f"the select mode of {what}", step["selectMode"], next(kind for kind, on in zip(("vertex", "edge", "face"), kinds) if on))
            active.update_from_editmode()
            flat = build["shapes"][stage]
            points = [Vector(flat[start : start + 3]) for start in range(0, len(flat), 3)]
            common.assert_seams(build, stage, in_scene(brazier, crate))
            common._assert_uv_selection(build, step, active.data, active.matrix_world, points, what)
            counts["edit"] += 1
            counts["uv"] += "uv" in step
            common.assert_uv(build, step, active, what, bpy.data.images["Brazier paint"] if key == "s11b" else None)
        if "nodes" in step:
            common.assert_nodes(step, crate.active_material, what)
            counts["nodes"] += 1
        elif place == "Shading" and key != "s9":
            common.fail(f"{what} is about the nodes and has no picture of them")

    panel = panels.Follow(lesson)

    def seen(key, *now):
        matches(key, *now)
        panel.seen(key)

    follow_steps(seen)
    if done != list(steps):
        common.fail(f"the plan does the steps {done}, and the lesson has {list(steps)}")
    count = common.assert_shape_matches(build, "baked", in_scene(bpy.data.objects["Brazier"], bpy.data.objects["Crate"]))
    proofs += [
        f"every shape equals Blender's: {count} faces",
        f"all {len(done)} steps have the shape, the mode and the colors of Blender's view. {counts['edit']} have the seams and the selection of Edit Mode and "
        f"{counts['objects']} the selected object, {counts['uv']} have the UV Editor and {counts['nodes']} the nodes",
        panel.done(),
    ]
    facts.load_starter(lesson)
    proofs.append(common.assert_objects_selected(steps["s1"], names, "step s1, after the button"))
    return build, proofs


# The exercise.


def failing(lesson) -> dict:
    """What fails now: the object and the rule, with the message."""
    results = common.run_checks(bpy.context, lesson)
    # When a name is missing, only the first check says what to do.
    if any(not result["ok"] and not result["hint"] and not result["detail"].startswith("No object named") for result in results):
        common.fail(f"a check fails without a hint: {results}")
    return {
        f"{check.get('name', 'both')} {check['rule']}": result["detail"]
        for check, result in zip(lesson["checks"], results, strict=True)
        if not result["ok"]
    }


def fails(lesson, what, **details) -> str:
    """Exactly these checks fail. The keys are written as Brazier__uv_seams."""
    found = failing(lesson)
    wanted = {key.replace("__", " "): detail for key, detail in details.items()}
    if set(found) != set(wanted) or any(detail is not None and found[key] != detail for key, detail in wanted.items()):
        common.fail(f"{what} says\n  {json.dumps(found, indent=1)}\nexpected\n  {json.dumps(wanted, indent=1)}")
    return f"{what}: fails " + "; ".join(f"{key}: {detail}" for key, detail in found.items())


def add_other_brazier(sides=12):
    """A brazier of the learner's own: another number of sides, other sizes, a ring on the stem."""
    rings = ((0.4, 0), (0.4, 0.1), (0.1, 0.2), (0.1, 0.45), (0.15, 0.5), (0.1, 0.55), (0.1, 0.7), (0.55, 1.0), (0.55, 1.2), (0.45, 1.2), (0.3, 0.9))
    bm = bmesh.new()
    rows = [[bm.verts.new((r * math.cos(math.tau * i / sides), r * math.sin(math.tau * i / sides), z)) for i in range(sides)] for r, z in rings]
    for low, high in zip(rows, rows[1:]):
        for i in range(sides):
            bm.faces.new((low[i], low[(i + 1) % sides], high[(i + 1) % sides], high[i]))
    bm.faces.new(rows[0][::-1])
    bm.faces.new(rows[-1])
    for i in range(sides):
        for row in (0, 2, 6, 8, 9, 10):
            bm.edges.get((rows[row][i], rows[row][(i + 1) % sides])).seam = True
    for low, high in zip(rows, rows[1:]):
        bm.edges.get((low[0], high[0])).seam = True
    mesh = bpy.data.meshes.new("Brazier")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new("Brazier", mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj, 2 * sides


def finish_own(own, second, embers):
    """The rest of the work on a brazier that the learner built: unwrap, paint, coal and the saved picture. `second` and `embers` are faces."""
    facts.click(own)
    mode("EDIT")
    unwrap()
    mode("OBJECT")
    image = new_slot(own, "Own paint", "#30343C", SIZE)
    canvas = Canvas(own, SIZE, "#30343C")
    canvas.paint("#C09040", second)
    canvas.fill_image(image)
    mode("OBJECT")
    bpy.ops.object.material_slot_add()
    own.material_slots[1].material = bpy.data.materials.new("Coal")
    for face in embers:
        own.data.polygons[face].material_index = 1
    save_all_images()


def brazier_of_2_11():
    """The brazier that lesson 2-11 builds, in a file where the starter of this lesson was loaded and its brazier deleted."""
    spec = importlib.util.spec_from_file_location("fire_brazier", Path(__file__).with_name("2-11-fire-brazier.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    own = module.follow(done=True)
    with bpy.data.libraries.load(str(ASSETS / "starter.blend")) as (_there, here):
        here.objects = ["Brazier", "Crate"]
    if here.objects[0].name != "Brazier.001":
        common.fail(f"the second brazier is called {here.objects[0].name}")
    bpy.data.objects.remove(here.objects[0])
    bpy.context.scene.collection.objects.link(here.objects[1])
    for _step in cut_crate(here.objects[1]):
        pass
    mode("OBJECT")
    for _step in bake_crate(here.objects[1]):
        pass
    return own


def cut_2_11(own, angle):
    """The hint on the brazier of 2-11: one upright line, and a ring wherever its shape changes direction, which is everywhere."""
    facts.click(own)
    mode("EDIT")
    select_mode("EDGE")

    def level(a, b):
        return abs(a.z - b.z) < 1e-4 and abs(a.xy.length - b.xy.length) < 1e-3 and abs(math.degrees(a.xy.angle(b.xy)) - 45) < 0.1

    heights = sorted({round(vertex.co.z, 3) for vertex in own.data.vertices})
    floor = max(z for z in heights if any(face.normal.z > 0.99 and abs(face.center.z - z) < 1e-3 and face.center.xy.length < 0.05 for face in own.data.polygons))
    alt_click(own, lambda a, b: on_line(angle)(a, b) and min(a.z, b.z) > 0.2 and max(a.z, b.z) < 0.6)
    while True:
        bm = bmesh.from_edit_mesh(own.data)
        rest = [edge for edge in bm.edges if not edge.select and level(*(vert.co for vert in edge.verts)) and edge.verts[0].co.z > heights[0] + 1e-3 and abs(edge.verts[0].co.z - floor) > 1e-3]
        if not rest:
            break
        press(bpy.ops.mesh.loop_select, object_index=0, edge_index=rest[0].index, toggle=True)
    mark()
    for z in (floor, heights[0]):
        select_mode("FACE")
        click(own, "faces", lambda *corners, z=z: all(abs(at.z - z) < 1e-3 for at in corners))
        press(bpy.ops.mesh.region_to_loop)
        mark()
    mode("OBJECT")
    foot = [face.index for face in own.data.polygons if face.center.z < 0.09]
    return foot, [face.index for face in own.data.polygons if abs(face.center.z - floor) < 1e-3]


def pieces_of(name) -> int:
    """How many pieces the UV map has, as the check counts them."""
    _passed, detail = rules.uv_seams(bpy.context, name, at_most=0)
    return int(detail.split()[6])


ACROSS = 'A seam runs across a flat end of "Brazier" and cuts it into pieces'


def prove_correct(lesson):
    proofs = []
    for line in GOOD_LINES:
        follow_steps(line=line)
        proofs.append(facts.passes(lesson, f"the finished plan with the upright line at {line} degrees, {pieces_of('Brazier')} pieces"))
    follow_steps()
    mode("EDIT")
    proofs.append(facts.passes(lesson, "in Edit Mode"))
    mode("OBJECT")

    brazier, _crate = follow_steps()
    bpy.data.objects.remove(brazier)
    own, foot = add_other_brazier()
    finish_own(own, range(foot), [len(own.data.polygons) - 1])
    proofs.append(facts.passes(lesson, f"with a brazier of 12 sides that the learner built, {pieces_of('Brazier')} pieces"))

    # From the front, the stem of the brazier of 2-11 has one line in the middle. That is a good one.
    for angle, whole in ((-90, True), (-135, True), (45, True), (90, True), (-45, False), (0, False), (135, False), (180, False)):
        own = brazier_of_2_11()
        finish_own(own, *cut_2_11(own, angle))
        what = f"with the brazier of 2-11, a ring at every bend and the line at {angle} degrees, {pieces_of('Brazier')} pieces"
        proofs.append(facts.passes(lesson, what) if whole else fails(lesson, what, Brazier__uv_seams=ACROSS))

    brazier, crate = follow_steps(until="s8f")
    image = new_slot(crate, "Crate paint", "#8A5A32", SIZE)
    canvas = Canvas(crate, SIZE, "#8A5A32")
    canvas.paint("#50555C", [face.index for face in crate.data.polygons if len(crate.data.polygons) and face.area < 0.06])
    canvas.fill_image(image)
    bpy.ops.object.mode_set(mode="OBJECT")
    save_all_images()
    proofs.append(facts.passes(lesson, "with a crate that is painted and not baked"))
    return proofs


NO_MATERIAL = '"{}" has no material on its faces, so there is nothing to look at yet'
NO_MAP = '"{}" has no UV map yet'


def nothing_on(name) -> dict:
    message = NO_MATERIAL.format(name)
    return {f"{name}__{rule}": message for rule in ("image_on_color", "painted_colors", "image_own", "image_kept")}


def prove_wrong(lesson):
    proofs = []
    # Every stage of the plan before the last one fails.
    left = []
    for step in list(STAGES)[:-1]:
        follow_steps(until=step)
        left.append(len(failing(lesson)))
    if sorted(left, reverse=True) != left or left[-1] == 0:
        common.fail(f"the stages of the plan fail {left} checks")
    proofs.append(f"the stages before the last one fail {', '.join(map(str, left))} checks")

    # A wrong upright line, and everything else as in the plan. Then what Common mistakes says.
    for line in WRONG_LINES:
        brazier, _crate = follow_steps(line=line)
        facts.expect("the number of pieces alone does not show it", rules.uv_seams(bpy.context, "Brazier", at_most=20), (True, ""))
        # L takes only a part of the foot and of the rim then, so there can be too little bronze as well.
        found = failing(lesson)
        if found.get("Brazier uv_seams") != ACROSS or not set(found) <= {"Brazier uv_seams", "Brazier painted_colors"}:
            common.fail(f"the plan with the upright line at {line} degrees says {found}")
        proofs.append(f"the plan with the upright line at {line} degrees, {pieces_of('Brazier')} pieces: fails " + "; ".join(found.values()))
        facts.click(brazier)
        mode("EDIT")
        select_all()
        press(bpy.ops.mesh.mark_seam, clear=True)
        mode("OBJECT")
        for step, _place in cut_brazier(brazier, GOOD_LINES[0]):
            if step == "s4":
                break
        mode("OBJECT")
        proofs.append(facts.expect("  then as Common mistakes says", (pieces_of("Brazier"), "Brazier uv_seams" in failing(lesson)), (7, False)))

    follow_steps(until="s10e")
    unsaved = 'The picture "{}" has changes that are not saved'
    proofs.append(
        fails(lesson, "nothing saved", Brazier__image_kept=unsaved.format("Brazier paint"), Crate__image_kept=unsaved.format("Crate baked"))
    )

    follow_steps()
    bpy.data.objects["Brazier"].name = "Old"
    proofs.append(fails(lesson, "no brazier", both__objects_named=None, **{f"Brazier__{rule}": None for rule in BRAZIER_RULES}))

    brazier, crate = follow_steps()
    crate.data.materials.clear()
    crate.data.materials.append(brazier.material_slots[0].material)
    proofs.append(
        fails(
            lesson,
            "the iron of the brazier on the crate",
            Brazier__image_own='"Crate" uses the picture "Brazier paint" too',
            Crate__image_own='"Brazier" uses the picture "Brazier paint" too',
        )
    )

    brazier, _crate = follow_steps()
    brazier.data.materials.pop(index=1)
    proofs.append(fails(lesson, "without embers", Brazier__material_slots='"Brazier" has 1 material slot, needs 2'))

    brazier, _crate = follow_steps()
    for face in brazier.data.polygons:
        face.material_index = 0
    proofs.append(fails(lesson, "embers that are not assigned", Brazier__material_slots_used='No face uses "Embers", in slot 2 from the top'))

    _brazier, crate = follow_steps()
    facts.click(crate)
    bpy.ops.object.mode_set(mode="EDIT")
    with facts.in_viewport():
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.reset()
    bpy.ops.object.mode_set(mode="OBJECT")
    proofs.append(fails(lesson, "Reset on the crate", Crate__uv_seams=None, Crate__uv_no_overlap=None))

    brazier, _crate = build_starter()
    for step, _place in cut_brazier(brazier, GOOD_LINES[0]):
        if step == "s2d":
            break
    mark()
    unwrap()
    mode("OBJECT")
    found = failing(lesson)
    proofs.append(facts.expect("a brazier with only the upright cut fails uv_stretch", "Brazier uv_stretch" in found, True))
    return proofs


BRAZIER_RULES = (
    "uv_seams", "uv_stretch", "uv_no_overlap", "uv_inside", "image_on_color",
    "painted_colors", "image_own", "material_slots", "material_slots_used", "image_kept",
)  # fmt: skip


def prove_facts(lesson):
    """What the plan says about Blender that no lesson before it says."""
    expect = facts.expect
    listed = tuple(check["rule"] for check in lesson["checks"] if check.get("name") == "Brazier")
    expect("the checks of the brazier", listed, BRAZIER_RULES)
    brazier, crate = build_starter()
    proofs = [expect("the two lines in the middle of the stem, from left to right", middle_lines(brazier), [GOOD_LINES[1], GOOD_LINES[0]])]
    keys = facts.Keys()
    for held in ({"alt": True}, {"alt": True, "shift": True}):
        expect(f"a click with {list(held)}", keys.on("Mesh", "LEFTMOUSE", **held), ["mesh.loop_select"])

    def edges_of(obj, wanted=lambda edge: edge.select):
        return {edge.index for edge in bmesh.from_edit_mesh(obj.data).edges if wanted(edge)}

    def planned(fits):
        return edges_of(brazier, lambda edge: fits(*(vert.co for vert in edge.verts)))

    # Frame Selected with nothing selected leaves the view as it is, so the plan presses A first.
    area = next(area for area in bpy.context.window_manager.windows[0].screen.areas if area.type == "VIEW_3D")
    view = area.spaces.active.region_3d

    def closer() -> bool:
        view.view_distance = 15
        with facts.in_viewport():
            bpy.ops.view3d.view_selected()
        return view.view_distance < 3

    facts.click(brazier)
    near = [closer()]
    mode("EDIT")
    near.append(closer())
    select_all()
    near.append(closer())
    mode("TEXTURE_PAINT")
    near.append(closer())
    brazier.data.use_paint_mask = True
    near.append(closer())
    brazier.data.use_paint_mask = False
    wanted = [True, False, True, False, True]
    proofs.append(expect("Frame Selected gets close in Object Mode, in Edit Mode before and after A, and in Texture Paint without and with the mask", near, wanted))

    mode("EDIT")
    select_mode("EDGE")
    for line in (*GOOD_LINES, *WRONG_LINES):
        alt_click(brazier, lambda a, b, line=line: on_line(line)(a, b) and {ring_of(a), ring_of(b)} == {1, 2})
        found, whole = edges_of(brazier), planned(on_line(line))
        expect(f"Alt + Click on the line at {line} degrees", (len(found), found == whole), (8, True) if line in GOOD_LINES else (18, False))
    proofs.append(f"Alt + Click takes 8 edges at {GOOD_LINES} degrees. At {WRONG_LINES} it runs on across the floor and the underside and takes 18")
    for name, part in (("under_ring", "under"), ("floor_ring", "floor")):
        alt_click(brazier, on_ring(*RINGS_OF[name]))
        expect(f"Alt + Click goes around the {part}", edges_of(brazier) == planned(on_ring(*RINGS_OF[name])), False)
    proofs.append("Alt + Click does not go around the floor or the underside")
    expect("the menu has it", "Boundary of Selected" in facts.menu_rows("VIEW3D_MT_edit_mesh_select_loops"), True)
    expect("the menu of Ctrl + E", {"Mark Seam", "Clear Seam"} <= set(facts.menu_rows("VIEW3D_MT_edit_mesh_edges")), True)
    mode("OBJECT")

    facts.click(crate)
    mode("EDIT")
    corner = next(iter(edges_of(crate, lambda edge: crate_corner(*(vert.co for vert in edge.verts)))))
    press(bpy.ops.mesh.edgering_select, object_index=0, edge_index=corner)
    proofs.append(expect("Ctrl + Alt + Click on a corner of the crate selects edges", len(edges_of(crate)), 20))
    mode("OBJECT")

    follow_steps()
    proofs.append(expect("pieces of the brazier and of the crate", (pieces_of("Brazier"), pieces_of("Crate")), (7, 1)))

    # A bake into the wrong picture, and Image > Reload after that.
    image = bpy.data.images["Brazier paint"]
    before = common.pixels_of(image)
    facts.click(bpy.data.objects["Brazier"])
    tree = image_node = bpy.data.materials["Iron"].node_tree
    image_node = next(node for node in tree.nodes if node.type == "TEX_IMAGE")
    tree.nodes.active = image_node
    ember = bpy.data.materials["Embers"].node_tree
    ember.nodes.active = ember.nodes.new("ShaderNodeTexImage")
    ember.nodes.active.image = image
    bpy.ops.object.bake(type="DIFFUSE")
    changed = bool((common.pixels_of(image) != before).any())
    image.reload()
    proofs.append(expect("a bake changes the picture of the brazier, and Reload brings the saved one back", (changed, bool((common.pixels_of(image) == before).all())), (True, True)))

    return proofs


def main():
    lesson = common.load_lesson(LESSON_ID)
    ASSETS.mkdir(parents=True, exist_ok=True)
    starter = ASSETS / lesson["starter"]
    old_starter = starter.read_bytes() if starter.exists() else None
    # Old exports would hide a file this script no longer writes.
    for old in ASSETS.glob("*"):
        old.unlink()
    common.save_starter(starter, build_starter())
    kept_starter = common.keep_if_same(starter, old_starter)
    build_file = ASSETS / "build.json"
    build, proofs = export_shapes(build_file, lesson)
    proofs += [*prove_correct(lesson), *prove_wrong(lesson), *prove_facts(lesson)]
    common.reset_scene()
    on_surface = facts.check_hotspots(lesson, build)

    print(f"\nLesson {LESSON_ID}")
    for proof in proofs:
        print(f"  {proof}")
    for model, count in on_surface.items():
        print(f"  hotspots on the surface of {model}: {count}")
    print(f"  {'kept' if kept_starter else 'wrote'} {starter.name}: {starter.stat().st_size} bytes")
    print(f"  wrote {build_file.name}: {build_file.stat().st_size} bytes")


# Lesson 4-04 uses the finished props, so it imports this file.
if __name__ == "__main__":
    main()
