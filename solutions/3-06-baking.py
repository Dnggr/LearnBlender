"""Builds the stool and the milestone of lesson 3-06, bakes both, proves the checks and exports the shapes.

The bakes are real: Cycles does them here with the same button and settings as in the lesson.

Run it with `node scripts/run-blender.mjs solutions/3-06-baking.py`, then `npm run sync`.
"""

import inspect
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

LESSON_ID = "3-06-baking"
ASSETS = common.repo_root() / "lessons" / "assets" / LESSON_ID
MAX_BUILD_BYTES = 330_000

SIZE, SMALL = 1024, 256
SAMPLES = 16
STONE_AT = (0.75, 0.1, 0.0)

# The wood of the stool and the stone of the milestone, as Color Ramp stops, with the Scale of their texture.
WOOD = ("ShaderNodeTexWave", 6.0, ((0.0, "#5A3417"), (1.0, "#A86F3C")), 0.8)
STONE = ("ShaderNodeTexNoise", 4.0, ((0.42, "#4F5B3A"), (0.58, "#8C8B84")), 0.9)


# The models.


def build_mesh(name, faces, location, seams_at=1e-5):
    """An object from faces that are lists of (corner, place in the UV map)."""
    mesh = bpy.data.meshes.new(name)
    corners = [corner for face in faces for corner, _place in face]
    ends, numbers = 0, []
    for face in faces:
        numbers.append(list(range(ends, ends + len(face))))
        ends += len(face)
    mesh.from_pydata(corners, [], numbers)
    layer = mesh.uv_layers.new(name="UVMap").data
    for loop, place in zip(layer, [place for face in faces for _corner, place in face]):
        loop.uv = place
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=seams_at)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.location = location
    bpy.context.scene.collection.objects.link(obj)
    return obj


SIDES = 24
SEAT, SEAT_LOW, SEAT_TOP = 0.24, 0.44, 0.5
LEG, LEG_AT = 0.05, 0.13


def add_stool():
    faces, k = [], 0.87

    def around(side, radius, z):
        turn = math.tau * side / SIDES
        return radius * math.cos(turn), radius * math.sin(turn), z

    edge = SEAT - 0.012
    for z, middle, mirror in ((SEAT_TOP, 0.23, 1), (SEAT_LOW, 0.68, -1)):
        ring = [around(side, edge, z) for side in range(SIDES)]
        faces.append([(at, (middle + mirror * k * at[0], 0.23 + k * at[1])) for at in ring])
    # The edge of the seat, as two strips of half a turn each. Up it: the lower slope, the side, the upper slope.
    rows = ((edge, SEAT_LOW, 0), (SEAT, SEAT_LOW + 0.012, 0.017), (SEAT, SEAT_TOP - 0.012, 0.053), (edge, SEAT_TOP, 0.07))
    step = math.tau * SEAT / SIDES * k
    for side in range(SIDES):
        half, place = divmod(side, SIDES // 2)
        for (low, z_low, v_low), (high, z_high, v_high) in zip(rows, rows[1:]):
            u, v = 0.02 + place * step, 0.45 + half * 0.075
            faces.append([
                (around(side, low, z_low), (u, v + v_low * k)),
                (around(side + 1, low, z_low), (u + step, v + v_low * k)),
                (around(side + 1, high, z_high), (u + step, v + v_high * k)),
                (around(side, high, z_high), (u, v + v_high * k)),
            ])
    for number, (x, y) in enumerate(((-1, -1), (1, -1), (1, 1), (-1, 1))):
        u, v, long = 0.02 + number * 0.2, 0.61, SEAT_LOW
        square = [(x * LEG_AT + LEG / 2 * a, y * LEG_AT + LEG / 2 * b) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        for side in range(4):
            one, two = square[side], square[(side + 1) % 4]
            left, right = u + side * LEG * k, u + (side + 1) * LEG * k
            faces.append([((*one, 0), (left, v)), ((*two, 0), (right, v)), ((*two, long), (right, v + 0.44 * k)), ((*one, long), (left, v + 0.44 * k))])
        for end, z in enumerate((0, long)):
            left, low = 0.74 + number * 0.06, 0.46 + end * 0.06
            faces.append([((*at, z), (left + LEG * k * a, low + LEG * k * b)) for at, (a, b) in zip(square, ((0, 0), (1, 0), (1, 1), (0, 1)))])
    return build_mesh("Stool", faces, (0, 0, 0))


HALF, HIGH, DEEP, ARC = 0.17, 0.5, 0.2, 10


def add_milestone():
    """A road stone with a round top: a front, a back, and a strip around its edge that is cut in two."""
    outline = [(-HALF, 0.0), (HALF, 0.0), (HALF, HIGH / 2)]
    outline += [(HALF * math.cos(math.pi * i / ARC), HIGH + HALF * math.sin(math.pi * i / ARC)) for i in range(ARC + 1)]
    outline += [(-HALF, HIGH / 2)]
    k, y = 1.15, DEEP / 2
    faces = [
        [((x, -y, z), (0.26 + k * x, 0.04 + k * z)) for x, z in outline],
        [((x, y, z), (0.74 - k * x, 0.04 + k * z)) for x, z in reversed(outline)],
    ]
    # The strip lies in the upper part, in rows of its own.
    k = 0.42
    along = 0.0
    for index, (x, z) in enumerate(outline):
        x2, z2 = outline[(index + 1) % len(outline)]
        long = math.hypot(x2 - x, z2 - z)
        u, v = 0.03 + along * k, 0.965 - DEEP * k
        faces.append([
            ((x, -y, z), (u, v)), ((x2, -y, z2), (u + long * k, v)), ((x2, y, z2), (u + long * k, v + DEEP * k)), ((x, y, z), (u, v + DEEP * k)),
        ])
        along += long
    return build_mesh("Milestone", faces, STONE_AT)


def add_material(obj, name, kind):
    texture, scale, stops, roughness = kind
    material = bpy.data.materials.new(name)
    obj.data.materials.append(material)
    tree = material.node_tree
    shader = tree.nodes["Principled BSDF"]
    shader.inputs["Roughness"].default_value = roughness
    ramp, pattern = tree.nodes.new("ShaderNodeValToRGB"), tree.nodes.new(texture)
    # In a row to the left of Principled BSDF, so that no node lies on another one.
    ramp.location, pattern.location = (-520, 100), (-750, 100)
    pattern.inputs["Scale"].default_value = scale
    if "Distortion" in pattern.inputs and texture == "ShaderNodeTexWave":
        pattern.inputs["Distortion"].default_value = 3.0
    for stop, (position, color) in zip(ramp.color_ramp.elements, stops):
        stop.position, stop.color = position, (*common.linear_of(color)[:3], 1)
    tree.links.new(pattern.outputs["Color"], ramp.inputs["Factor"])
    tree.links.new(ramp.outputs["Color"], shader.inputs["Base Color"])
    return material


def assert_clean_maps(*objects):
    """A bake needs a UV map in which nothing lies on anything else, inside the square."""
    for obj in objects:
        for rule in ("uv_no_overlap", "uv_inside"):
            passed, detail = rules.RULES[rule](bpy.context, obj.name)
            if not passed:
                common.fail(f"{obj.name}: {detail}")


def build_starter():
    common.reset_scene()
    stool, stone = add_stool(), add_milestone()
    add_material(stool, "Stool wood", WOOD)
    add_material(stone, "Old stone", STONE)
    # What stays of a new Blender file when the cube is deleted.
    lamp = bpy.data.objects.new("Light", bpy.data.lights.new("Light", "POINT"))
    lamp.data.energy, lamp.location = 1000, (4.08, 1.01, 5.9)
    bpy.context.scene.collection.objects.link(lamp)
    bpy.context.view_layer.update()
    return stool, stone


# The steps.


def add_image_node(obj, name, size=SIZE):
    """Shift + A > Texture > Image Texture, a click on empty space, then New on the node."""
    tree = obj.active_material.node_tree
    node = tree.nodes.new("ShaderNodeTexImage")
    before = set(bpy.data.images)
    bpy.ops.image.new(name=name, width=size, height=size)
    node.image = next(image for image in bpy.data.images if image not in before)
    tree.nodes.active = node
    return node


def set_bake(kind="DIFFUSE", direct=False, indirect=False, color=True):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = SAMPLES
    scene.cycles.bake_type = kind
    bake = scene.render.bake
    bake.use_pass_direct, bake.use_pass_indirect, bake.use_pass_color = direct, indirect, color


def press_bake(obj):
    facts.click(obj)
    return bpy.ops.object.bake(type=bpy.context.scene.cycles.bake_type)


def wire_to_color(node):
    tree = node.id_data
    tree.links.new(node.outputs["Color"], tree.nodes["Principled BSDF"].inputs["Base Color"])


def save_as(image, folder):
    image.filepath_raw, image.file_format = str(Path(folder) / f"{image.name}.png"), "PNG"
    image.save()


def bake(obj, name, size=SIZE, wired=True, folder=None, **settings):
    """All the steps on one model. Without a folder the picture is packed, as Save All Images does it."""
    node = add_image_node(obj, name, size)
    set_bake(**settings)
    press_bake(obj)
    if wired:
        wire_to_color(node)
    if folder:
        save_as(node.image, folder)
    else:
        node.image.pack()
    return node


def follow_steps(folder=None):
    stool, _stone = build_starter()
    return stool, bake(stool, "Stool baked", folder=folder)


def prove_nodes(lesson):
    """The pictures of the nodes, against the material of the stool after each step in the Shading workspace."""
    stool, _stone = build_starter()
    material, steps, drawn = stool.active_material, {step["id"]: step for step in lesson["steps"]}, 0

    def shows(*numbers):
        nonlocal drawn
        for number in numbers:
            if common.assert_nodes(steps[f"s{number}"], material, f"step s{number}") == 0:
                common.fail(f"step s{number} shows no nodes")
            drawn += 1

    shows(5)
    empty = material.node_tree.nodes.new("ShaderNodeTexImage")
    material.node_tree.nodes.active = empty
    shows(6)
    material.node_tree.nodes.remove(empty)
    node = add_image_node(stool, "Stool baked")
    shows(*range(7, 16))
    wire_to_color(node)
    shows(16, 17)
    if drawn != sum("nodes" in step for step in lesson["steps"]):
        common.fail(f"{drawn} steps were compared, and the lesson has more with nodes")
    return f"{drawn} steps show the nodes, and their names, values and wires are Blender's"


def prove_panels(lesson):
    """The Render tab under the steps, against Blender after each of them."""
    stool, _stone = build_starter()
    facts.click(stool)
    panel, scene = panels.Follow(lesson), bpy.context.scene
    scene.render.engine = "CYCLES"
    panel.seen("s9")
    scene.cycles.samples = SAMPLES
    panel.seen("s10")
    scene.cycles.bake_type = "DIFFUSE"
    panel.seen("s11")
    scene.render.bake.use_pass_direct = scene.render.bake.use_pass_indirect = False
    panel.seen("s12")
    panel.seen("s13")
    return panel.done()


def baked_stone(**settings):
    _stool, stone = build_starter()
    return stone, bake(stone, "Stone baked", **settings)


# The shapes for the picture.

PREVIEW = "s4"  # the step that goes to Shading, where Material Preview shows the wood
WIRED = "s16"  # the step that puts the picture on the stool
SOLID = ("s18", "s19", "s20")  # UV Editing and then Layout, which are in Solid view and leave pictures out


def build_shapes():
    stool, stone = build_starter()
    paints = {"nodes": {"*": common.paint_of(stool.active_material, stool)}}
    stool, node = follow_steps()
    images = {"stool": common.picture_of(common.pixels_of(node.image), SMALL)}
    paints["baked"] = {"*": common.paint_of(stool.active_material, stool, image="stool", uv="map")}
    stone, node = baked_stone()
    images["stone"] = common.picture_of(common.pixels_of(node.image), SMALL)
    paints["milestone"] = {"*": common.paint_of(stone.active_material, stone, image="stone", uv="map")}

    stool, stone = build_starter()
    first = [vertex.co.copy() for vertex in stool.data.vertices]
    second = [vertex.co.copy() for vertex in stone.data.vertices]
    faces = [list(face.vertices) for face in stool.data.polygons]
    groups = {"stool": list(range(len(faces)))}
    groups["stone"] = list(range(len(faces), len(faces) + len(stone.data.polygons)))
    faces += [[len(first) + vertex for vertex in face.vertices] for face in stone.data.polygons]
    mesh = bpy.data.meshes.new("Parts")
    mesh.from_pydata([tuple(at) for at in (*first, *second)], [], faces)
    mesh.update()
    uvs = {"map": [*common.uvs_of(stool.data), *common.uvs_of(stone.data)]}
    nowhere = Vector((0, 0, 0))
    wooden = [*first, *[nowhere] * len(second)]
    shapes = {"gray": wooden, "nodes": wooden, "baked": wooden, "milestone": [*[nowhere] * len(first), *second]}
    return (mesh, shapes, groups), {"paints": paints, "images": images, "uvs": uvs}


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
    ids, on_map = [step["id"] for step in lesson["steps"]], 0
    for step in lesson["steps"]:
        at = ids.index(step["id"])
        wanted = "gray" if step["id"] in SOLID or at < ids.index(PREVIEW) else "baked" if at >= ids.index(WIRED) else "nodes"
        if step["model"] != wanted:
            common.fail(f"step {step['id']} shows {step['model']}, and the stool is at {wanted}")
    # The file that the learner has: nothing in its meshes is selected.
    stool = next(obj for obj in facts.load_starter(lesson) if obj.name == "Stool")
    bake(stool, "Stool baked")
    facts.click(stool)
    bpy.ops.object.mode_set(mode="EDIT")
    for step in lesson["steps"]:
        on_map = common.assert_uv(build, step, stool, f"step {step['id']}") or on_map
    stool, stone = build_starter()
    count = common.assert_shape_matches(build, "baked", stool.data) + common.assert_shape_matches(build, "milestone", stone.data)
    return build, [
        f"shapes baked and milestone equal Blender's: {count} faces",
        f"the steps in UV Editing show the UV map of the {on_map} faces, the selection and the picture that Blender has",
        f"two exports of {path.name} are the same {len(written)} bytes",
    ]


# The exercise.


def prove_correct(lesson):
    proofs = []

    def good(what):
        proofs.append(facts.passes(lesson, what))

    stone, node = baked_stone()
    wanted = rules.surface_colors(bpy.context, "Milestone")
    check = next(check for check in lesson["checks"] if check["rule"] == "baked_colors")
    if check["colors"] != wanted:
        common.fail(f"baked_colors in the lesson needs colors = {json.dumps(wanted)}")
    good("milestone as in the last hint")
    follow_steps()
    bake(bpy.data.objects["Milestone"], "Stone baked")
    good("made after the steps, in the same file")
    baked_stone(size=2048)
    good("with a picture of 2048 pixels")
    with tempfile.TemporaryDirectory() as folder:
        stone, _node = baked_stone(folder=folder)
        good("saved as a file of its own")
        bpy.ops.object.mode_set(mode="EDIT")
        good("in Edit Mode")
        bpy.ops.object.mode_set(mode="OBJECT")
    stone, node = baked_stone()
    for other in list(stone.active_material.node_tree.nodes):
        if other.bl_idname in ("ShaderNodeTexNoise", "ShaderNodeValToRGB"):
            stone.active_material.node_tree.nodes.remove(other)
    good("with the old nodes deleted")
    return proofs


def prove_wrong(lesson):
    proofs = []

    def bad(what, **details):
        proofs.append(facts.fails(lesson, what, **details))

    def mended(what):
        proofs.append(facts.passes(lesson, f"  then {what}"))

    def nothing(message):
        return {rule: message for rule in ("image_on_color", "baked_colors", "image_own", "image_kept")}

    stool, _node = follow_steps()
    bpy.data.objects["Milestone"].name = "Old"
    stool.name = "Milestone"
    bad(
        "the stool of the steps, named Milestone",
        corners_in_place="Some corners of the model are missing or not in their place",
        baked_colors='"Stool baked" has other colors than the material that was baked',
    )

    _stool, stone = build_starter()
    bad("the milestone as it comes", **nothing(FROM_NOISE))
    node = bake(stone, "Stone baked", wired=False)
    bad("  then baked and not wired", **nothing(FROM_NOISE))
    wire_to_color(node)
    mended("the wire")

    _stool, stone = build_starter()
    node = add_image_node(stone, "Stone baked")
    wire_to_color(node)
    empty = '"Stone baked" is a new picture, and nothing is in it yet'
    bad("wired before the bake", **nothing(empty))
    set_bake()
    press_bake(stone)
    node.image.pack()
    bad("  then baked", baked_colors='"Stone baked" is all black')
    tree = stone.active_material.node_tree
    tree.links.new(tree.nodes["Color Ramp"].outputs["Color"], tree.nodes["Principled BSDF"].inputs["Base Color"])
    press_bake(stone)
    wire_to_color(node)
    bad("  then the old wire back, baked and wired", image_kept='The picture "Stone baked" has changes that are not saved')
    node.image.pack()
    mended("saved")

    baked_stone(direct=True, indirect=True)
    bad("with Direct and Indirect", baked_colors='"Stone baked" has other colors than the material that was baked')
    baked_stone(kind="NORMAL")
    bad("with the bake type Normal", baked_colors='"Stone baked" has other colors than the material that was baked')
    baked_stone(kind="COMBINED", direct=True, indirect=True)
    bad("with the bake type Combined", baked_colors='"Stone baked" has other colors than the material that was baked')
    baked_stone(direct=True, color=False)
    bad("with only Direct ticked", baked_colors='"Stone baked" has other colors than the material that was baked')

    stool, node = follow_steps()
    stone = bpy.data.objects["Milestone"]
    second = stone.active_material.node_tree.nodes.new("ShaderNodeTexImage")
    second.image = node.image
    wire_to_color(second)
    bad(
        "the picture of the stool on the milestone",
        baked_colors='"Stool baked" has other colors than the material that was baked',
        image_own='"Stool" uses the picture "Stool baked" too',
    )

    baked_stone(size=512)
    bad("with a picture of 512 pixels", image_own='"Stone baked" is 512 by 512 pixels, needs 1024 by 1024 or more')
    return proofs


FROM_NOISE = 'The color comes from "Noise Texture", not from an Image Texture'


# What the lesson says about Blender.


def prove_facts():
    import cycles.ui as cycles_ui

    expect = facts.expect
    panel = inspect.getsource(cycles_ui.CYCLES_RENDER_PT_sampling_render)
    scene = bpy.context.scene.cycles.bl_rna.properties
    baking = bpy.types.BakeSettings.bl_rna.properties
    proofs = [
        expect("the panel", (cycles_ui.CYCLES_RENDER_PT_bake.bl_label, cycles_ui.CYCLES_RENDER_PT_bake.bl_context), ("Bake", "render")),
        expect("it is closed at first", "DEFAULT_CLOSED" in cycles_ui.CYCLES_RENDER_PT_bake.bl_options, True),
        expect("the panel in it", cycles_ui.CYCLES_RENDER_PT_bake_influence.bl_label, "Influence"),
        expect("Influence is open at first", "DEFAULT_CLOSED" in getattr(cycles_ui.CYCLES_RENDER_PT_bake_influence, "bl_options", ()), False),
        expect("the ticks", [baking[f"use_pass_{key}"].name for key in ("direct", "indirect", "color")], ["Direct", "Indirect", "Color"]),
        expect("the types", [scene["bake_type"].name, scene["bake_type"].enum_items["DIFFUSE"].name], ["Bake Type", "Diffuse"]),
        expect("the button", bpy.ops.object.bake.get_rna_type().name, "Bake"),
        # With Noise Threshold on, as it is in a new file, the panel calls the samples Max Samples.
        expect("the samples of a new file", (scene["samples"].default, scene["use_adaptive_sampling"].default), (4096, True)),
        expect("their label", 'col.prop(cscene, "samples", text="Max Samples")' in panel, True),
        # The panel gives the field another name than the setting has.
        expect("the engine", 'text="Render Engine"' in inspect.getsource(bpy.types.RENDER_PT_context), True),
        expect("Save As", bpy.ops.image.save_as.get_rna_type().name, "Save As Image"),
    ]
    stool, _stone = build_starter()
    facts.click(stool)
    try:
        bpy.context.scene.render.engine = "BLENDER_EEVEE"
        bpy.ops.object.bake(type="DIFFUSE")
        common.fail("EEVEE can bake, and the lesson says that it can't")
    except RuntimeError as error:
        proofs.append(expect("a bake with EEVEE", "does not support baking" in str(error), True))
    set_bake()
    proofs.append(expect("a bake without an Image Texture", bpy.ops.object.bake(type="DIFFUSE"), {"CANCELLED"}))
    set_bake(color=False)
    try:
        bpy.ops.object.bake(type="DIFFUSE")
        common.fail("Blender bakes with nothing ticked under Influence")
    except RuntimeError as error:
        proofs.append(expect("a bake with nothing ticked is refused", "contributions to be enabled" in str(error), True))
    stool.active_material.node_tree.nodes["Principled BSDF"].inputs["Metallic"].default_value = 1
    node = bake(stool, "Metal")
    proofs.append(expect("the mean color of a bake with Metallic at 1", set(common.colors_of(common.pixels_of(node.image))), {"#000000"}))
    proofs += [prove_way_back(), *(facts.gray_in_solid_view(workspace, build_starter()[0].active_material) for workspace in ("UV Editing", "Layout"))]
    return proofs


def prove_way_back():
    """A bake over a picture that was saved: Ctrl + Z leaves the new colors, and Image > Reload brings the old ones."""
    expect = facts.expect

    def colors():
        return common.colors_of(common.pixels_of(bpy.data.images["Stool baked"]))

    with tempfile.TemporaryDirectory() as folder:
        stool, node = follow_steps(folder)
        old = colors()
        # The wood of the stool in another color, baked into the same picture.
        tree = stool.active_material.node_tree
        tree.nodes["Color Ramp"].color_ramp.elements[1].color = (0, 0.2, 1, 1)
        tree.links.new(tree.nodes["Color Ramp"].outputs["Color"], tree.nodes["Principled BSDF"].inputs["Base Color"])
        tree.nodes.active = node
        bpy.ops.ed.undo_push(message="Before")
        press_bake(stool)
        bpy.ops.ed.undo_push(message="Bake")
        new = colors()
        expect("Ctrl + Z", bpy.ops.ed.undo(), {"FINISHED"})
        expect("the bake changed the picture, and Ctrl + Z leaves it so", (new != old, colors() == new), (True, True))
        image = bpy.data.images["Stool baked"]
        with bpy.context.temp_override(edit_image=image):
            bpy.ops.image.reload()
        expect("Image > Reload brings the saved picture back", colors() == old, True)
    return "a bake stays after Ctrl + Z, and Image > Reload brings the saved picture back"


def main():
    lesson = common.load_lesson(LESSON_ID)
    ASSETS.mkdir(parents=True, exist_ok=True)
    starter = ASSETS / lesson["starter"]
    old_starter = starter.read_bytes() if starter.exists() else None
    # Old exports would hide a file this script no longer writes.
    for old in ASSETS.glob("*"):
        old.unlink()
    stool, stone = build_starter()
    assert_clean_maps(stool, stone)
    common.save_starter(starter, [stool, stone])
    kept_starter = common.keep_if_same(starter, old_starter)
    build_file = ASSETS / "build.json"
    build, proofs = export_shapes(build_file, lesson)
    proofs += [prove_nodes(lesson), prove_panels(lesson), *prove_correct(lesson), *prove_wrong(lesson), *prove_facts()]
    common.reset_scene()
    on_surface = facts.check_hotspots(lesson, build)

    print(f"\nLesson {LESSON_ID}")
    for proof in proofs:
        print(f"  {proof}")
    for model, count in on_surface.items():
        print(f"  hotspots on the surface of {model}: {count}")
    print(f"  {'kept' if kept_starter else 'wrote'} {starter.name}: {starter.stat().st_size} bytes")
    print(f"  wrote {build_file.name}: {build_file.stat().st_size} bytes")


main()
