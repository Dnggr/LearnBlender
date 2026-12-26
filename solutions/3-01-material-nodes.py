"""Builds the brazier and the crate of lesson 3-01, gives them their materials, proves the checks and exports the shapes.

The steps give the brazier rusty iron. The exercise asks for a wooden crate, so the iron must
fail it. Every material is made the way the steps, the hints and the fixes say: one node or
one wire at a time.

Run it with `node scripts/run-blender.mjs solutions/3-01-material-nodes.py`.
"""

import json
import math
import re
import sys
import tempfile
import time
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))

import common  # noqa: E402
import panels  # noqa: E402

LESSON_ID = "3-01-material-nodes"
ASSETS = common.repo_root() / "lessons" / "assets" / LESSON_ID
MAX_BUILD_BYTES = 60_000

# Radius and height of each ring of eight corners, from the foot up, over the rim and into the bowl.
RINGS = (
    (0.34, 0.0),
    (0.34, 0.08),
    (0.13, 0.18),
    (0.09, 0.62),
    (0.22, 0.70),
    (0.46, 0.96),
    (0.50, 1.10),
    (0.42, 1.10),
    (0.24, 0.84),
)
# The part of the brazier between a ring and the next one.
BANDS = ("foot", "foot", "stem", "bowl", "bowl", "bowl", "rim", "inside")
CRATE_SIZE = 0.8
CRATE_BORDER = 0.1
CRATE_DEPTH = 0.04
CRATE_AT = (0.9, 0.9, 0.0)  # beside the brazier, on the right in Blender's first view
# The brazier at each moment of the lesson where its material looks different: one shape under several names.
# Each is the step that makes it and the name its steps use, in the order of the lesson.
STAGES = (
    ("s1", "bare"),
    ("s10", "painted"),
    ("s11", "metal"),
    ("s12", "iron"),
    ("s20", "clouds"),
    ("s22", "ramp"),
    ("s24", "dark"),
    ("s26", "patches"),
    ("s28", "rust"),
    ("s31", "fine"),
    ("s32", "brazier"),
)
MODELS = tuple(name for _step, name in STAGES)
# The stages that have a material. Before them the brazier is the plain gray of the site.
PAINTED = MODELS[1:]

PRINCIPLED, OUTPUT = "ShaderNodeBsdfPrincipled", "ShaderNodeOutputMaterial"
NOISE, WAVE, CHECKER = "ShaderNodeTexNoise", "ShaderNodeTexWave", "ShaderNodeTexChecker"
RAMP = "ShaderNodeValToRGB"
DARK, LIGHT = "#5A3417", "#A86F3C"

NO_RAMP = "There is no Color Ramp between the texture and Base Color"


# The models.


def link(mesh, location=(0, 0, 0)):
    obj = bpy.data.objects.new(mesh.name, mesh)
    obj.location = location
    bpy.context.scene.collection.objects.link(obj)
    return obj


def add_brazier():
    corners = [
        (radius * math.cos(math.radians(22.5 + 45 * turn)), radius * math.sin(math.radians(22.5 + 45 * turn)), height)
        for radius, height in RINGS
        for turn in range(8)
    ]
    faces = [
        (8 * ring + turn, 8 * ring + (turn + 1) % 8, 8 * ring + 8 + (turn + 1) % 8, 8 * ring + 8 + turn)
        for ring in range(len(RINGS) - 1)
        for turn in range(8)
    ]
    # Three faces close each end, so that every face has four corners.
    closing = ((0, 1, 2, 3), (0, 3, 4, 7), (4, 5, 6, 7))
    last = 8 * (len(RINGS) - 1)
    faces += [corner[::-1] for corner in closing]
    faces += [tuple(last + number for number in corner) for corner in closing]
    mesh = bpy.data.meshes.new("Brazier")
    mesh.from_pydata(corners, [], faces)
    mesh.update()
    return link(mesh)


def add_crate(location=CRATE_AT):
    """A cube with each side inset and pushed in."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=CRATE_SIZE)
    for vert in bm.verts:
        vert.co.z += CRATE_SIZE / 2
    bm.normal_update()
    sides = bm.faces[:]
    bmesh.ops.inset_individual(bm, faces=sides, thickness=CRATE_BORDER, use_even_offset=True)
    for face in bmesh.ops.extrude_discrete_faces(bm, faces=sides)["faces"]:
        inward = -CRATE_DEPTH * face.normal
        for vert in face.verts:
            vert.co += inward
    mesh = bpy.data.meshes.new("Crate")
    bm.to_mesh(mesh)
    bm.free()
    return link(mesh, location)


def build_starter():
    """Start a new scene with the brazier and the crate, both without a material."""
    common.reset_scene()
    models = [add_brazier(), add_crate()]
    bpy.context.view_layer.update()
    return models


def click(obj):
    for other in bpy.context.scene.objects:
        other.select_set(other is obj)
    bpy.context.view_layer.objects.active = obj


# What a learner does in the Material tab and the Shader Editor.


linear, hex_code = common.linear_of, common.hex_of


def press_new(obj, name=None):
    """The New button: Blender's own operator, then the new material in the slot that is chosen, or in a new one."""
    click(obj)
    before = set(bpy.data.materials)
    if bpy.ops.material.new() != {"FINISHED"}:
        common.fail("the New button did nothing")
    (material,) = set(bpy.data.materials) - before
    # Without the button, the operator keeps a user of its own. The button gives that one to the slot.
    material.user_clear()
    obj.active_material = material
    if name:
        material.name = name
    return material


def node_of(material, kind):
    return next(node for node in material.node_tree.nodes if node.bl_idname == kind)


def add_node(material, kind):
    """Shift + A and the node's name. The new node is the active one."""
    node = material.node_tree.nodes.new(kind)
    material.node_tree.nodes.active = node
    return node


def wire(material, start, output, end, socket):
    """Drag from an output to an input. A wire that ends there already is replaced."""
    source = next(found for found in start.outputs if found.enabled and found.name == output)
    target = next(found for found in end.inputs if found.enabled and found.name == socket)
    return material.node_tree.links.new(source, target)


def pull_off(material, node, socket):
    for found in list(node.inputs[socket].links):
        material.node_tree.links.remove(found)


def drop_on_wire(material, node, target, socket):
    """Put a Color Ramp into the wire that ends at a socket."""
    old = target.inputs[socket].links[0]
    start, output = old.from_node, old.from_socket.name
    wire(material, node, "Color", target, socket)
    wire(material, start, output, node, "Factor")


def set_stop(ramp, number, color=None, position=None):
    stop = ramp.color_ramp.elements[number]
    if color:
        stop.color = linear(color)
    if position is not None:
        stop.position = position


def make_wood(crate, texture=WAVE, dark=DARK, light=LIGHT):
    """The last hint, word for word."""
    material = press_new(crate, "Wood")
    shader = node_of(material, PRINCIPLED)
    shader.inputs["Roughness"].default_value = 0.8
    pattern = add_node(material, texture)
    if texture == WAVE:
        pattern.bands_direction = "Z"
        pattern.inputs["Distortion"].default_value = 5
    wire(material, pattern, "Color", shader, "Base Color")
    ramp = add_node(material, RAMP)
    drop_on_wire(material, ramp, shader, "Base Color")
    set_stop(ramp, 0, dark)
    set_stop(ramp, 1, light)
    return material


def crate_scene():
    """The starter with the finished brazier in it. Returns the crate."""
    brazier, crate = build_starter()
    make_iron(brazier)
    click(crate)
    return crate


def wooden_crate(**settings):
    crate = crate_scene()
    return crate, make_wood(crate, **settings)


def make_iron(brazier, seen=lambda step, material: None):
    """The steps that change the material, in their order. The ids are those of the lesson's steps.

    `seen` is called with a step and the material after each step that changes it, and after those that show the Material tab.
    """
    click(brazier)
    seen("s6", None)
    material = press_new(brazier)  # s7
    material.name = "Old iron"
    seen("s8", material)
    seen("s9", material)
    shader = node_of(material, PRINCIPLED)
    shader.inputs["Base Color"].default_value = linear("#7A7D82")  # s10
    seen("s10", material)
    shader.inputs["Metallic"].default_value = 1  # s11
    seen("s11", material)
    shader.inputs["Roughness"].default_value = 0.2  # s12
    seen("s12", material)
    noise = add_node(material, NOISE)  # s18, s19
    seen("s19", material)
    wire(material, noise, "Color", shader, "Base Color")  # s20
    seen("s20", material)
    ramp = add_node(material, RAMP)  # s21
    seen("s21", material)
    drop_on_wire(material, ramp, shader, "Base Color")  # s22
    seen("s22", material)
    set_stop(ramp, 0, position=0.45)  # s24
    seen("s24", material)
    set_stop(ramp, 1, position=0.55)  # s26
    seen("s26", material)
    set_stop(ramp, 1, "#B5602D")  # s27, s28
    seen("s28", material)
    set_stop(ramp, 0, "#3C3F45")  # s30, s31
    seen("s31", material)
    noise.inputs["Scale"].default_value = 3  # s32
    seen("s32", material)
    return material


# What a material is, to compare two of them.


def described(material) -> dict:
    """The nodes of a material, their wires, the values that no wire replaces and the stops of its ramps."""
    values = {}
    for node in material.node_tree.nodes:
        for socket in node.inputs:
            if socket.enabled and not socket.is_linked and socket.type in ("VALUE", "RGBA"):
                value = socket.default_value
                values[f"{node.bl_label}.{socket.name}"] = hex_code(value) if socket.type == "RGBA" else round(value, 4)
        if node.bl_idname == RAMP:
            values[f"{node.bl_label}.stops"] = [(round(stop.position, 4), hex_code(stop.color)) for stop in node.color_ramp.elements]
    return {
        "nodes": sorted(node.bl_label for node in material.node_tree.nodes),
        "wires": sorted(
            (found.from_node.bl_label, found.from_socket.name, found.to_node.bl_label, found.to_socket.name)
            for found in material.node_tree.links
        ),
        "values": values,
    }


def compare(what, wanted: dict, material):
    found = described(material)
    if wanted != found:
        common.fail(f"{what}: expected\n  {wanted}\nand Blender has\n  {found}")


def prove_steps(lesson) -> list[str]:
    """The steps leave the material that the lesson describes, and each step that make_iron names is there."""
    brazier, _crate = build_starter()
    ids, changed, drawn = [step["id"] for step in lesson["steps"]], [], {}

    def look(step, material, last=None):
        """The pictures of the nodes from this step to the one before the next change."""
        changed.append(step)
        for key in ids[ids.index(step) : last]:
            drawn[key] = common.assert_nodes(lesson["steps"][ids.index(key)], material, f"step {key}")

    # A step shows what its own change leaves, and the steps after it, up to the next change, show the same.
    after = {"s12": "s18", "s19": "s20", "s20": "s21", "s21": "s22", "s22": "s24", "s24": "s26", "s26": "s28", "s28": "s31", "s31": "s32", "s32": None}

    panel = panels.Follow(lesson)

    def seen(step, material):
        panel.seen(step)
        if step in after:
            # The node hangs on the mouse in step 18 already.
            look("s18" if step == "s19" else step, material, after[step] and ids.index(after[step]))

    material = make_iron(brazier, seen)
    if changed != ["s12", "s18", *list(after)[2:]] or [key for key in ids if "nodes" in lesson["steps"][ids.index(key)]] != [key for key in ids if drawn.get(key)]:
        common.fail(f"the nodes were compared after {changed}, and not in every step that shows them")
    wanted = {
        "nodes": ["Color Ramp", "Material Output", "Noise Texture", "Principled BSDF"],
        "wires": [
            ("Color Ramp", "Color", "Principled BSDF", "Base Color"),
            ("Noise Texture", "Color", "Color Ramp", "Factor"),
            ("Principled BSDF", "BSDF", "Material Output", "Surface"),
        ],
    }
    found = described(material)
    if {key: found[key] for key in wanted} != wanted:
        common.fail(f"the steps leave\n  {found}")
    said = {
        "Principled BSDF.Metallic": 1.0,
        "Principled BSDF.Roughness": 0.2,
        "Noise Texture.Scale": 3.0,
        "Color Ramp.stops": [(0.45, "#3C3F45"), (0.55, "#B5602D")],
    }
    for name, value in said.items():
        if found["values"].get(name) != value:
            common.fail(f"after the steps {name} is {found['values'].get(name)}, the lesson says {value}")
    if "Principled BSDF.Base Color" in found["values"]:
        common.fail("Base Color still shows its own color, although a wire ends there")
    # Each number, name and Hex code that a step tells the learner to type is the one this script uses.
    typed = {"s8": "Old iron", "s10": "7A7D82", "s11": "type 1 ", "s12": "0.2", "s18": "Noise Texture", "s21": "Color Ramp", "s24": "0.45", "s26": "0.55", "s28": "B5602D", "s31": "3C3F45", "s32": "type 3 "}
    steps = {step["id"]: step["text"] for step in lesson["steps"]}
    for step, words in typed.items():
        if words not in steps.get(step, ""):
            common.fail(f"step {step} does not say {words!r}")
    return [f"the steps leave the brazier with {', '.join(wanted['nodes'])}, wired in a row, and the values of {len(typed)} steps",
            f"{sum(1 for count in drawn.values() if count)} steps show the nodes, and their names, values and wires are Blender's",
            panel.done()]


# The shapes for the picture.


def build_shapes():
    """One mesh that holds the brazier and the crate. Each shape folds the other one to a point."""
    brazier, crate = build_starter()
    offset = len(brazier.data.vertices)
    corners = [vert.co.copy() for model in (brazier, crate) for vert in model.data.vertices]
    faces = [list(face.vertices) for face in brazier.data.polygons]
    groups = {}
    for number, face in enumerate(brazier.data.polygons):
        if number < 8 * len(BANDS):
            name = BANDS[number // 8]
        else:
            name = "inside" if face.center.z > 0.5 else "under"
        groups.setdefault(name, []).append(number)
    for face in crate.data.polygons:
        normal, center = face.normal, face.center - Vector((0, 0, CRATE_SIZE / 2))
        out = max(abs(value) for value in center)
        if abs(out - CRATE_SIZE / 2) < 1e-4:
            name = "crate_frame"
        elif abs(abs(center.dot(normal)) - (CRATE_SIZE / 2 - CRATE_DEPTH)) < 1e-4 and center.cross(normal).length < 1e-4:
            name = "crate_panels"
        else:
            name = "crate_walls"
        groups.setdefault(name, []).append(len(faces))
        faces.append([offset + vertex for vertex in face.vertices])
    mesh = bpy.data.meshes.new("Parts")
    mesh.from_pydata([tuple(corner) for corner in corners], [], faces)
    mesh.update()
    folded = Vector((0, 0, 0))
    only_brazier = [corner if number < offset else folded for number, corner in enumerate(corners)]
    only_crate = [folded if number < offset else corner for number, corner in enumerate(corners)]
    return mesh, {**{name: only_brazier for name in MODELS}, "crate": only_crate}, groups


def stage_paints() -> dict:
    """What the brazier looks like at each stage, read from the material the steps make, and the crate of the last hint."""
    paints = {}
    shape_of = dict(STAGES)
    brazier, _crate = build_starter()
    make_iron(brazier, lambda step, material: step in shape_of and paints.update({shape_of[step]: {"*": common.paint_of(material, brazier, local=True)}}))
    if sorted(paints) != sorted(PAINTED):
        common.fail(f"the steps paint {sorted(paints)}, expected {sorted(PAINTED)}")
    crate, wood = wooden_crate()
    # The crate stands beside the brazier, and `build_shapes` takes both in their own coordinates.
    paints["crate"] = {"*": common.paint_of(wood, crate, local=True)}
    return paints


def prove_stages(lesson) -> list[str]:
    """Every step shows the stage that the brazier is in after it."""
    shape_of = dict(STAGES)
    shown = STAGES[0][1]
    for step in lesson["steps"]:
        shown = shape_of.get(step["id"], shown)
        if step["model"] != shown:
            common.fail(f"step {step['id']} shows {step['model']}, and the brazier is in the stage {shown} there")
    return [f"each of the {len(lesson['steps'])} steps shows its stage of the material: {', '.join(MODELS)}"]


def export_shapes(path) -> list[str]:
    paints = stage_paints()
    common.export_build(path, *build_shapes(), paints=paints)
    written = path.read_bytes()
    with tempfile.TemporaryDirectory() as folder:
        again = Path(folder) / path.name
        # Reading the paints starts a new scene, so they come before the mesh.
        paints_again = stage_paints()
        common.export_build(again, *build_shapes(), paints=paints_again)
        if again.read_bytes() != written:
            common.fail(f"{path.name} differs between two exports of the same model")
    if len(written) > MAX_BUILD_BYTES:
        common.fail(f"{path.name} is {len(written)} bytes, the limit is {MAX_BUILD_BYTES}")
    build = json.loads(written)
    brazier, crate = build_starter()
    if any(len(face.vertices) != 4 for model in (brazier, crate) for face in model.data.polygons):
        common.fail("a face of the starter does not have four corners")
    proofs = [
        f"shape {name} equals Blender's: {common.assert_shape_matches(build, name, model.data)} faces"
        for name, model in (*((name, brazier) for name in MODELS), ("crate", crate))
    ]
    sizes = ", ".join(f"{name} {len(faces)}" for name, faces in build["groups"].items())
    looks = [f"{name} is {paint['*']}" for name, paint in paints.items()]
    return [*proofs, *looks, f"faces in each group: {sizes}", f"two exports of {path.name} are the same {len(written)} bytes"]


# The checks.


def label_of(lesson, rule, setting=None):
    return next(
        check["label"] for check in lesson["checks"] if check["rule"] == rule and check.get("setting") == setting
    )


def fails(lesson, what, **details) -> str:
    """The scene must fail exactly these checks with exactly these messages. The two settings go by their own names."""
    results = common.run_checks(bpy.context, lesson)
    keys = {
        label_of(lesson, "material_setting", "Metallic"): "metallic",
        label_of(lesson, "material_setting", "Roughness"): "roughness",
    }
    found = {keys.get(result["label"], result["rule"]): result["detail"] for result in results if not result["ok"]}
    if found != details:
        common.fail(f"{what} says\n  {found}\nexpected\n  {details}")
    if not all(result["hint"] for result in results if not result["ok"]):
        common.fail(f"{what} fails a check without a hint")
    told = "; ".join(f"{rule}: {detail}" for rule, detail in details.items())
    return f"{what}: fails {told}"


def passes(lesson, what) -> str:
    passed, total = common.summarize(common.assert_checks(lesson, expect_failed=[]))
    return f"{what}: {passed}/{total} checks pass"


def all_four(message) -> dict:
    """What every material check says when the shader itself can't be found."""
    return dict.fromkeys(("material_texture", "material_ramp", "metallic", "roughness"), message)


def prove_correct(lesson) -> list[str]:
    """The wooden crate passes, however sensibly it is made."""
    proofs = []

    def good(what):
        proofs.append(passes(lesson, what))

    crate, _material = wooden_crate()
    good("crate as in the last hint")
    crate.location, crate.rotation_euler, crate.scale = (3, -2, 1), (0.3, 0.2, 0.7), (2, -1, 1.5)
    bpy.context.view_layer.update()
    good("  moved, turned, stretched and mirrored")
    with bpy.context.temp_override(active_object=crate, object=crate):
        bpy.ops.object.mode_set(mode="EDIT")
    good("  in Edit Mode")
    bpy.ops.object.mode_set(mode="OBJECT")

    for texture in (NOISE, CHECKER, "ShaderNodeTexVoronoi", "ShaderNodeTexBrick", "ShaderNodeTexMagic", "ShaderNodeTexGradient"):
        _crate, material = wooden_crate(texture=texture)
        good(f"crate with a {node_of(material, texture).bl_label}")

    _crate, material = wooden_crate()
    wire(material, node_of(material, WAVE), "Factor", node_of(material, RAMP), "Factor")
    good("wired from Factor on the texture")

    _crate, material = wooden_crate()
    mapping, place = add_node(material, "ShaderNodeMapping"), add_node(material, "ShaderNodeTexCoord")
    wire(material, place, "Object", mapping, "Vector")
    wire(material, mapping, "Vector", node_of(material, WAVE), "Vector")
    good("with Texture Coordinate and Mapping before the texture")

    _crate, material = wooden_crate()
    node_of(material, RAMP).color_ramp.elements.new(0.5).color = (0, 0, 0, 1)
    good("with a third, black stop")

    _crate, material = wooden_crate()
    second = add_node(material, RAMP)
    drop_on_wire(material, second, node_of(material, PRINCIPLED), "Base Color")
    good("with a second, untouched Color Ramp after the first")

    _crate, material = wooden_crate()
    mix, shader = add_node(material, "ShaderNodeMix"), node_of(material, PRINCIPLED)
    mix.data_type = "RGBA"
    mix.blend_type = "MULTIPLY"
    wire(material, node_of(material, RAMP), "Color", mix, "A")
    wire(material, add_node(material, NOISE), "Color", mix, "B")
    wire(material, mix, "Result", shader, "Base Color")
    good("with a Mix Color node after the Color Ramp")

    _crate, material = wooden_crate()
    knot = add_node(material, "NodeReroute")
    material.node_tree.links.new(node_of(material, RAMP).outputs["Color"], knot.inputs[0])
    material.node_tree.links.new(knot.outputs[0], node_of(material, PRINCIPLED).inputs["Base Color"])
    good("with a reroute in the wire")

    _crate, material = wooden_crate()
    diffuse = add_node(material, "ShaderNodeBsdfDiffuse")
    wire(material, node_of(material, RAMP), "Color", diffuse, "Color")
    wire(material, diffuse, "BSDF", node_of(material, OUTPUT), "Surface")
    material.node_tree.nodes.remove(node_of(material, PRINCIPLED))
    good("with a Diffuse BSDF instead of Principled BSDF")

    crate, material = wooden_crate()
    crate.data.materials.append(None)
    crate.data.materials.append(bpy.data.materials["Old iron"])
    good("with two more slots that no face uses")
    for face in crate.data.polygons[:3]:
        face.material_index = 2
    good("with Old iron on three small faces")

    _crate, material = wooden_crate()
    node_of(material, RAMP).label = "Browns"
    material.name = "Old iron.001"
    good("with a renamed node and another material name")
    return proofs


def prove_wrong(lesson) -> list[str]:
    """Each wrong scene gets a true sentence, and the hint that comes with it makes it pass."""
    proofs = []

    def bad(what, **details):
        proofs.append(fails(lesson, what, **details))

    def mended(what):
        proofs.append(passes(lesson, f"  then {what}"))

    nothing = '"Crate" has no material on its faces, so there is nothing to look at yet'

    crate = crate_scene()
    bad("crate as it comes", material_on_faces='"Crate" has no material yet', **all_four(nothing))
    make_wood(crate)
    mended("the last hint")

    brazier, crate = build_starter()
    make_wood(brazier)
    bad("the wood is on the brazier", material_on_faces='"Crate" has no material yet', **all_four(nothing))
    make_wood(crate)
    mended("the crate clicked and the last hint")

    # Copying the steps must not be enough to pass the exercise.
    brazier, crate = build_starter()
    make_iron(brazier)
    crate.name, brazier.name = "Box", "Crate"
    still_gray = "The Color Ramp needs more colors of its own: a stop is still black, white or gray"
    bad(
        "brazier renamed Crate",
        material_ramp=still_gray,
        metallic="Metallic is 1, needs 0.1 or less",
        roughness="Roughness is 0.2, needs 0.7 or more",
    )

    crate = crate_scene()
    crate.active_material = bpy.data.materials["Old iron"]
    bad(
        "Old iron chosen for the crate",
        material_ramp=still_gray,
        metallic="Metallic is 1, needs 0.1 or less",
        roughness="Roughness is 0.2, needs 0.7 or more",
    )

    crate = crate_scene()
    crate.data.materials.append(None)
    bad("one empty slot", material_on_faces='"Crate" has no material yet', **all_four(nothing))
    make_wood(crate)
    if len(crate.material_slots) != 1:
        common.fail("New made a second slot beside an empty one")
    mended("New, which fills the empty slot, and the last hint")

    # The plus button twice: the material is in the second slot, and the faces use the first.
    crate = crate_scene()
    crate.data.materials.append(None)
    crate.data.materials.append(None)
    crate.active_material_index = 1
    make_wood(crate)
    bad(
        "the material in a second slot, the first one empty",
        material_on_faces='The faces of "Crate" use a material slot that is empty',
        **all_four(nothing),
    )
    remove_slot(crate, 0)
    mended("the empty row clicked and minus")

    crate, material = wooden_crate()
    crate.data.materials.append(None)
    for face in crate.data.polygons[:9]:
        face.material_index = 1
    bad("some faces on an empty slot", material_on_faces='Some of the faces of "Crate" use a material slot that is empty')
    remove_slot(crate, 1)
    mended("the empty row clicked and minus")

    # Only a color, as in the first half of the steps.
    crate = crate_scene()
    material = press_new(crate, "Wood")
    shader = node_of(material, PRINCIPLED)
    shader.inputs["Base Color"].default_value = linear(LIGHT)
    shader.inputs["Roughness"].default_value = 0.8
    none = "There is no texture node in the material yet"
    bad("only a brown Base Color", material_texture=none, material_ramp=NO_RAMP)
    follow_texture_hint(material)
    follow_ramp_hint(material)
    mended("the hints of the texture and the ramp")

    # The texture node is there and does nothing.
    crate = crate_scene()
    material = press_new(crate, "Wood")
    node_of(material, PRINCIPLED).inputs["Roughness"].default_value = 0.8
    wave = add_node(material, WAVE)
    loose = '"Wave Texture" is in the material, but no wire leads from it to Base Color'
    bad("a texture without a wire", material_texture=loose, material_ramp=NO_RAMP)
    add_node(material, RAMP)
    beside = "There is a Color Ramp in the material, but it is not between the texture and Base Color"
    bad("a texture and a ramp without wires", material_texture=loose, material_ramp=beside)

    wire(material, wave, "Color", node_of(material, PRINCIPLED), "Base Color")
    bad("the texture wired past the ramp", material_ramp=beside)
    follow_ramp_hint(material)
    mended("the hint of the ramp")

    # The wire on the wrong dot.
    for socket in ("Roughness", "Metallic", "Normal", "Alpha", "Emission Color"):
        crate, material = wooden_crate()
        ramp, shader = node_of(material, RAMP), node_of(material, PRINCIPLED)
        pull_off(material, shader, "Base Color")
        wire(material, ramp, "Color", shader, socket)
        details = {"material_texture": f'"Wave Texture" is wired to {socket}, not to Base Color', "material_ramp": beside}
        if socket in ("Roughness", "Metallic"):
            details[socket.lower()] = f"A wire is connected to {socket}, so the number you set there is not used"
        bad(f"the ramp wired to {socket}", **details)
        pull_off(material, shader, socket)
        follow_texture_hint(material)
        mended(f"the wire dragged off {socket} and the hint of the texture")

    crate, material = wooden_crate()
    pull_off(material, node_of(material, PRINCIPLED), "Base Color")
    wire(material, node_of(material, RAMP), "Color", node_of(material, OUTPUT), "Displacement")
    bad(
        "the ramp wired to Displacement",
        material_texture='"Wave Texture" is wired to Displacement, not to Base Color',
        material_ramp=beside,
    )

    # Past the shader.
    crate, material = wooden_crate()
    wire(material, node_of(material, RAMP), "Color", node_of(material, OUTPUT), "Surface")
    straight = (
        '"Color Ramp" is wired straight to the Material Output, so light and shadow don\'t work on it. '
        "A Principled BSDF belongs between them"
    )
    bad("the ramp wired straight to Surface", **all_four(straight))
    follow_texture_hint(material)
    mended("the hint of the texture")

    # The shader deleted.
    crate, material = wooden_crate()
    material.node_tree.nodes.remove(node_of(material, PRINCIPLED))
    bad(
        "Principled BSDF deleted",
        **all_four("No wire reaches Surface on the Material Output node, so the material is not used"),
    )
    follow_texture_hint(material)
    dull = "Roughness is 0.5, needs 0.7 or more"
    bad("  then the hint of the texture", roughness=dull)
    node_of(material, PRINCIPLED).inputs["Roughness"].default_value = 0.8
    mended("the hint of Roughness")

    crate, material = wooden_crate()
    material.node_tree.nodes.remove(node_of(material, OUTPUT))
    bad(
        "Material Output deleted",
        **all_four("The material has no Material Output node, so nothing of it can be seen"),
    )
    follow_texture_hint(material)
    mended("the hint of the texture")

    for kind, title in (("ShaderNodeEmission", "Emission"), ("ShaderNodeBsdfTransparent", "Transparent BSDF")):
        crate, material = wooden_crate()
        other = add_node(material, kind)
        wire(material, node_of(material, RAMP), "Color", other, "Color")
        wire(material, other, other.outputs[0].name, node_of(material, OUTPUT), "Surface")
        bad(f"{title} on Surface", **all_four(f'The material uses "{title}" instead of Principled BSDF'))
        follow_texture_hint(material)
        mended("the hint of the texture")

    crate, material = wooden_crate()
    glossy = add_node(material, "ShaderNodeBsdfAnisotropic")
    glossy.inputs["Roughness"].default_value = 0.8
    wire(material, node_of(material, RAMP), "Color", glossy, "Color")
    wire(material, glossy, "BSDF", node_of(material, OUTPUT), "Surface")
    bad(
        "a Glossy BSDF",
        metallic='The material uses "Glossy BSDF", which makes it a metal. Principled BSDF lets you choose',
    )
    follow_texture_hint(material)
    mended("Principled BSDF wired as the hint of Metallic says")

    # The ramp.
    crate = crate_scene()
    material = press_new(crate, "Wood")
    shader = node_of(material, PRINCIPLED)
    shader.inputs["Roughness"].default_value = 0.8
    wire(material, add_node(material, WAVE), "Color", shader, "Base Color")
    bad("a texture without a ramp", material_ramp=NO_RAMP)
    follow_ramp_hint(material)
    mended("the hint of the ramp")

    crate, material = wooden_crate(dark="#000000", light="#FFFFFF")
    bad("an untouched ramp", material_ramp="The Color Ramp has only black, white or gray in it")
    follow_ramp_hint(material)
    mended("the hint of the ramp")

    for dark, light in ((DARK, "#FFFFFF"), ("#000000", LIGHT)):
        crate, material = wooden_crate(dark=dark, light=light)
        bad(f"a ramp from {dark} to {light}", material_ramp=still_gray)
        follow_ramp_hint(material)
        mended("the hint of the ramp")
    for dark, light in ((DARK, "#3A7A2A"), ("#B01010", "#1030C0"), (DARK, "#FF7A1E")):
        crate, material = wooden_crate(dark=dark, light=light)
        bad(
            f"a ramp from {dark} to {light}",
            material_ramp="The Color Ramp needs 2 browns, a dark one and a light one, and it has another color instead",
        )
        follow_ramp_hint(material)
        mended("the hint of the ramp")
    crate, material = wooden_crate(dark=DARK, light="#5F3819")
    bad(
        "two browns that look the same",
        material_ramp="The stops of the Color Ramp have almost the same color, so the texture hardly shows",
    )
    follow_ramp_hint(material)
    mended("the hint of the ramp")

    crate, material = wooden_crate()
    set_stop(node_of(material, RAMP), 1, position=0.05)
    bad(
        "both stops at the left end",
        material_ramp="The stops of the Color Ramp are so far to one side that only one color shows",
    )
    follow_ramp_hint(material)
    mended("the hint of the ramp")

    crate, material = wooden_crate()
    pull_off(material, node_of(material, RAMP), "Factor")
    bad(
        "nothing wired into the ramp",
        material_texture=loose,
        material_ramp="Nothing is wired to Factor on the Color Ramp, so it gives one flat color",
    )
    follow_texture_hint(material)
    mended("the hint of the texture")

    # The ramp in front of the texture.
    crate, material = wooden_crate()
    ramp, wave = node_of(material, RAMP), node_of(material, WAVE)
    pull_off(material, ramp, "Factor")
    wire(material, ramp, "Color", wave, "Scale")
    wire(material, wave, "Color", node_of(material, PRINCIPLED), "Base Color")
    bad("the ramp in front of the texture", material_ramp="Nothing is wired to Factor on the Color Ramp, so it gives one flat color")
    follow_ramp_hint(material)
    mended("the hint of the ramp")

    # Switched off.
    crate, material = wooden_crate()
    node_of(material, RAMP).mute = True
    bad(
        "the ramp muted with M",
        material_ramp="There is a Color Ramp between the texture and Base Color, but it is switched off (muted) or left out by a mix node",
    )
    follow_ramp_hint(material)
    mended("the hint of the ramp")
    off = (
        "A texture is wired to Base Color, but something on the way is switched off (muted), "
        "or a mix node has a Factor that leaves the texture out"
    )
    crate, material = wooden_crate()
    node_of(material, WAVE).mute = True
    bad("the texture muted with M", material_texture=off, material_ramp="No texture reaches Factor on the Color Ramp")
    node_of(material, WAVE).mute = False
    mended("M again")

    crate, material = wooden_crate()
    mix = add_node(material, "ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.inputs[0].default_value = 1
    wire(material, node_of(material, RAMP), "Color", mix, "A")
    wire(material, mix, "Result", node_of(material, PRINCIPLED), "Base Color")
    bad(
        "a Mix Color node whose Factor leaves the texture out",
        material_texture=off,
        material_ramp="There is a Color Ramp between the texture and Base Color, but it is switched off (muted) or left out by a mix node",
    )
    follow_texture_hint(material)
    mended("the hint of the texture")

    # Textures that show one flat color.
    crate, material = wooden_crate()
    node_of(material, WAVE).inputs["Scale"].default_value = 0
    bad("Scale 0", material_texture='Scale on "Wave Texture" is 0, so the texture is one flat color. Set it to 5')
    node_of(material, WAVE).inputs["Scale"].default_value = 5
    mended("5 typed there")

    crate, material = wooden_crate(texture="ShaderNodeTexImage")
    instead = "Use a texture that needs none, such as Noise Texture or Wave Texture"
    bad("an Image Texture without an image", material_texture=f'"Image Texture" has no image in it. {instead}')
    follow_texture_hint(material)
    mended("the hint of the texture")
    crate, material = wooden_crate(texture="ShaderNodeTexImage")
    node_of(material, "ShaderNodeTexImage").image = bpy.data.images.new("Planks", 8, 8)
    bad(
        "an Image Texture on a crate without a UV map",
        material_texture=f'"Image Texture" needs a UV map, and "Crate" has none. {instead}',
    )
    crate.data.uv_layers.new()
    mended("a UV map added")

    # The wire from the wrong dot of the ramp: Alpha is 1 everywhere, so the crate is white.
    crate, material = wooden_crate()
    wire(material, node_of(material, RAMP), "Alpha", node_of(material, PRINCIPLED), "Base Color")
    from_alpha = (
        "The wire to Base Color starts at Alpha on the Color Ramp, which is one number and has no colors. "
        "It must start at Color, the dot above it"
    )
    bad("the wire from Alpha on the ramp", material_texture=from_alpha, material_ramp=from_alpha)
    follow_texture_hint(material)
    mended("the hint of the texture")

    crate, material = wooden_crate()
    stops = node_of(material, RAMP).color_ramp.elements
    stops.remove(stops[1])
    bad(
        "a ramp with one stop left",
        material_ramp="The Color Ramp has only 1 stop, so it gives one flat color. "
        "Press the + button on the Color Ramp node to add a stop",
    )
    stops.new(1.0)
    follow_ramp_hint(material)
    mended("the + button and the hint of the ramp")

    # A second Principled BSDF took the place of the first one on Surface.
    crate, material = wooden_crate()
    other = add_node(material, PRINCIPLED)
    wire(material, other, "BSDF", node_of(material, OUTPUT), "Surface")
    unused = (
        "Your nodes are wired to a Principled BSDF node that the material does not use. "
        "Drag from BSDF on that node to Surface on the Material Output"
    )
    bad("a second Principled BSDF on Surface", material_texture=unused, material_ramp=unused, roughness=dull)
    wire(material, node_of(material, PRINCIPLED), "BSDF", node_of(material, OUTPUT), "Surface")
    mended("the wire that the message names")

    # The color and the numbers under Viewport Display, which only Solid view shows.
    crate = crate_scene()
    material = press_new(crate, "Wood")
    material.diffuse_color, material.roughness = linear(LIGHT), 0.9
    bad("only the color under Viewport Display", material_texture=none, material_ramp=NO_RAMP, roughness=dull)

    # The numbers.
    crate, material = wooden_crate()
    shader = node_of(material, PRINCIPLED)
    shader.inputs["Roughness"].default_value = 0.5
    bad("Roughness left alone", roughness=dull)
    shader.inputs["Roughness"].default_value = 0.8
    shader.inputs["Metallic"].default_value = 1
    bad("Metallic 1", metallic="Metallic is 1, needs 0.1 or less")
    shader.inputs["Metallic"].default_value = 0
    mended("the hint of Metallic")
    return proofs


def prove_fixes(lesson) -> list[str]:
    """The fixes in `mistakes` that change the brazier's material give back the material of the steps."""
    proofs = []

    brazier, _crate = build_starter()
    goal = described(make_iron(brazier))
    material = brazier.active_material
    material.node_tree.nodes.remove(node_of(material, PRINCIPLED))
    shader = add_node(material, PRINCIPLED)
    wire(material, shader, "BSDF", node_of(material, OUTPUT), "Surface")
    wire(material, node_of(material, RAMP), "Color", shader, "Base Color")
    shader.inputs["Metallic"].default_value, shader.inputs["Roughness"].default_value = 1, 0.2
    compare("the fix for the deleted Principled BSDF", goal, material)
    proofs.append("Principled BSDF deleted, then the fix: the brazier has the material of the goal")

    wire(material, node_of(material, RAMP), "Color", node_of(material, OUTPUT), "Surface")
    wire(material, shader, "BSDF", node_of(material, OUTPUT), "Surface")
    wire(material, node_of(material, RAMP), "Color", shader, "Base Color")
    compare("the fix for the ramp in Surface", goal, material)
    proofs.append("the ramp wired to Surface, then the fix: the brazier has the material of the goal")

    # The number 2 beside the name of a shared material.
    brazier, crate = build_starter()
    make_iron(brazier)
    crate.active_material = brazier.active_material
    expect("models that use Old iron", brazier.active_material.users, 2)
    crate.active_material = crate.active_material.copy()
    node_of(crate.active_material, PRINCIPLED).inputs["Metallic"].default_value = 0
    compare("the brazier after the crate got its own copy", goal, brazier.active_material)
    proofs.append("a shared material, then a copy for the crate: a change to the crate leaves the brazier alone")

    # The starter file loaded twice.
    old = crate_scene()
    crate = add_crate()
    expect("the second crate", crate.name, "Crate.001")
    make_wood(crate)
    proofs.append(fails(
        lesson,
        "the wood on Crate.001",
        material_on_faces='"Crate" has no material yet',
        **all_four('"Crate" has no material on its faces, so there is nothing to look at yet'),
    ))
    old.name = "Old crate"
    crate.name = "Crate"
    proofs.append(passes(lesson, "  then the first crate renamed Old crate and the second one Crate"))
    return proofs


def remove_slot(obj, index):
    """Click a row of the slot list and press the minus button."""
    click(obj)
    obj.active_material_index = index
    if bpy.ops.object.material_slot_remove() != {"FINISHED"}:
        common.fail("the minus button did nothing")


def follow_texture_hint(material):
    """The hint of material_texture: add what is missing and draw the three wires."""
    kinds = {node.bl_idname for node in material.node_tree.nodes}
    texture = node_of(material, WAVE) if WAVE in kinds else add_node(material, WAVE)
    ramp = node_of(material, RAMP) if RAMP in kinds else add_node(material, RAMP)
    shader = node_of(material, PRINCIPLED) if PRINCIPLED in kinds else add_node(material, PRINCIPLED)
    output = node_of(material, OUTPUT) if OUTPUT in kinds else add_node(material, OUTPUT)
    wire(material, texture, "Color", ramp, "Factor")
    wire(material, ramp, "Color", shader, "Base Color")
    wire(material, shader, "BSDF", output, "Surface")


def follow_ramp_hint(material):
    """The hint of material_ramp: the ramp in its place, a dark and a light brown, a stop near each end."""
    for node in material.node_tree.nodes:
        if node.bl_idname == RAMP:
            node.mute = False
            for found in list(node.outputs["Color"].links):
                material.node_tree.links.remove(found)
    follow_texture_hint(material)
    ramp = node_of(material, RAMP)
    set_stop(ramp, 0, DARK, 0.0)
    set_stop(ramp, 1, LIGHT, 1.0)


def expect(what, found, wanted) -> str:
    if found != wanted:
        common.fail(f"{what}: found {found}, expected {wanted}")
    return f"{what}: {found}"


def prove_facts(lesson) -> list[str]:
    """What the lesson says about Blender, asked of this Blender."""
    facts = []

    def note(what, found, wanted):
        facts.append(expect(what, found, wanted))

    bpy.ops.wm.read_factory_settings()
    note("the default cube is in the way of the brazier: its size", [round(v, 3) for v in bpy.data.objects["Cube"].dimensions], [2, 2, 2])
    screen = bpy.data.workspaces["Shading"].screens[0]
    areas = {area.type: area for area in screen.areas}
    view = areas["VIEW_3D"]
    note("the 3D viewport of Shading starts in", view.spaces[0].shading.type, "MATERIAL")
    note("  and is above the Shader Editor", view.y > areas["NODE_EDITOR"].y and areas["NODE_EDITOR"].ui_type == "ShaderNodeTree", True)
    layout = bpy.data.workspaces["Layout"].screens[0]
    solid = next(area for area in layout.areas if area.type == "VIEW_3D").spaces[0].shading
    note("the 3D viewport of Layout starts in, colored by", (solid.type, solid.color_type), ("SOLID", "MATERIAL"))
    names = [item.name for item in bpy.types.View3DShading.bl_rna.properties["type"].enum_items]
    note("the names in the round menu", names, ["Wireframe", "Solid", "Material Preview", "Rendered"])

    mesh = bpy.data.meshes.new("Facts")
    material = press_new(link(mesh))
    note("the New button in a new file calls the material", material.name, "Material.001")
    kinds = sorted(node.bl_idname for node in material.node_tree.nodes)
    note("the New button makes a material with the nodes", kinds, [PRINCIPLED, OUTPUT])
    left, right = node_of(material, PRINCIPLED), node_of(material, OUTPUT)
    note("  Principled BSDF is left of Material Output", left.location.x < right.location.x, True)
    shader = node_of(material, PRINCIPLED)
    note("  wired", shader.outputs["BSDF"].links[0].to_socket.name, "Surface")
    note("  Base Color, Metallic, Roughness", [round(shader.inputs["Base Color"].default_value[0], 3), *(round(shader.inputs[name].default_value, 3) for name in ("Metallic", "Roughness"))], [0.8, 0, 0.5])
    note("  Base Color as Hex", hex_code(shader.inputs["Base Color"].default_value), "#E7E7E7")
    ramp = add_node(material, RAMP).color_ramp
    note("a new Color Ramp goes", [(stop.position, hex_code(stop.color)) for stop in ramp.elements], [(0.0, "#000000"), (1.0, "#FFFFFF")])
    note("  Scale of a new Noise Texture", add_node(material, NOISE).inputs["Scale"].default_value, 5)
    wave = add_node(material, WAVE)
    note("  a new Wave Texture draws, along", (wave.wave_type, wave.bands_direction), ("BANDS", "X"))
    note("  its outputs, from the top", [socket.name for socket in wave.outputs], ["Color", "Factor"])
    note("  the outputs of a Noise Texture", [socket.name for socket in node_of(material, NOISE).outputs], ["Factor", "Color"])
    note("  the outputs of a Color Ramp", [socket.name for socket in node_of(material, RAMP).outputs], ["Color", "Alpha"])
    note("  the input of a Color Ramp", [socket.name for socket in node_of(material, RAMP).inputs], ["Factor"])
    for kind, title, menu in (
        (NOISE, "Noise Texture", "Texture"),
        (WAVE, "Wave Texture", "Texture"),
        (RAMP, "Color Ramp", "Color"),
        (PRINCIPLED, "Principled BSDF", "Shader"),
        (OUTPUT, "Material Output", "Output"),
    ):
        note(f"in the Add menu under {menu}", (title, kind in menu_nodes(menu)), (bpy.types.Node.bl_rna_get_subclass(kind).name, True))
    return facts


def menu_nodes(label: str) -> set[str]:
    """The nodes that a submenu of the Shader Editor's Add menu adds, read from Blender's own menu code."""
    from bl_ui import node_add_menu_shader

    source = Path(node_add_menu_shader.__file__).read_text(encoding="utf-8")
    part = source.split(f'    bl_label = "{label}"\n', 1)[1].split("\nclass ", 1)[0]
    return set(re.findall(r'"(ShaderNode\w+)"', part))


def measure_speed(lesson) -> str:
    """How long the checks take on a crate with many faces and a material with many nodes."""
    crate, material = wooden_crate()
    bm = bmesh.new()
    bm.from_mesh(crate.data)
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=31, use_grid_fill=True)
    bm.to_mesh(crate.data)
    bm.free()
    shader = node_of(material, PRINCIPLED)
    for _number in range(100):
        extra = add_node(material, "ShaderNodeHueSaturation")
        source = shader.inputs["Base Color"].links[0].from_node
        wire(material, source, "Color", extra, "Color")
        wire(material, extra, "Color", shader, "Base Color")
    start = time.perf_counter()
    passes(lesson, "large crate")
    seconds = time.perf_counter() - start
    if seconds > 5:
        common.fail(f"the checks take {seconds:.1f} s on {len(crate.data.polygons)} faces")
    print(f"  all checks on {len(crate.data.polygons)} faces and a chain of 100 more nodes: {seconds:.2f} s")
    return "the checks are fast enough on a large mesh with a long chain of nodes"


def check_hotspots(lesson) -> dict:
    brazier, _crate = build_starter()
    return {name: common.assert_hotspots_on_surface(lesson, name, brazier, 0.01) for name in sorted(common.lesson_models(lesson))}


def main():
    lesson = common.load_lesson(LESSON_ID)
    starter = ASSETS / lesson["starter"]
    old_starter = starter.read_bytes() if starter.exists() else None
    # Old exports would hide a file this script no longer writes.
    for old in ASSETS.glob("*"):
        old.unlink()

    common.save_starter(starter, build_starter())
    kept_starter = common.keep_if_same(starter, old_starter)
    build_file = ASSETS / "build.json"
    proofs = [
        *export_shapes(build_file),
        *prove_steps(lesson),
        *prove_stages(lesson),
        *prove_correct(lesson),
        *prove_wrong(lesson),
        *prove_fixes(lesson),
        measure_speed(lesson),
        *prove_facts(lesson),
    ]
    on_surface = check_hotspots(lesson)

    print(f"\nLesson {LESSON_ID}")
    for proof in proofs:
        print(f"  {proof}")
    for model, count in on_surface.items():
        print(f"  hotspots on the surface of {model}: {count}")
    print(f"  {'kept' if kept_starter else 'wrote'} {starter.name}: {starter.stat().st_size} bytes")
    print(f"  wrote {build_file.name}: {build_file.stat().st_size} bytes")


main()
