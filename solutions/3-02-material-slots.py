"""Builds the crate, the box and the hammer of lesson 3-02, does the steps, proves the checks and exports the shapes.

The steps give a wooden crate iron bands and a box a material of its own. The exercise asks for
a hammer of iron and wood. Every step that Blender can do without a window is done with the
operator behind its button or key.

Run it with `node scripts/run-blender.mjs solutions/3-02-material-slots.py`.
"""

import json
import math
import mmap
import sys
import tempfile
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))

import common  # noqa: E402
import panels  # noqa: E402
from blearn.rules import RULES  # noqa: E402

LESSON_ID = "3-02-material-slots"
ASSETS = common.repo_root() / "lessons" / "assets" / LESSON_ID
MAX_BUILD_BYTES = 40_000

# Half the width of the crate and the height of each line around it, from the floor up and into the lid.
CRATE_LINES = (
    (0.40, 0.0),
    (0.40, 0.12),
    (0.43, 0.12),
    (0.43, 0.22),
    (0.40, 0.22),
    (0.40, 0.58),
    (0.43, 0.58),
    (0.43, 0.68),
    (0.40, 0.68),
    (0.40, 0.80),
    (0.30, 0.80),
    (0.30, 0.76),
)
# What the faces between a line and the next one are.
CRATE_BANDS = (
    "wood", "band_edges", "lower_band", "band_edges", "wood", "band_edges", "upper_band", "band_edges", "wood", "wood", "wood",
)
LOWER, UPPER = 2, 6  # the lines under the wide faces of the two bands
BOX_SIZE, BOX_BORDER, BOX_DEPTH = 0.45, 0.07, 0.03
BOX_AT = (0.8, 0.05, 0.0)  # beside the crate, on the right in this page's picture
HAMMER_AT = (-0.8, -0.85, 0.0)  # left of the crate in a new file, so that the crate does not hide the ring
# The hammer: its head as cross-sections along X, and the two round parts as radius, foot and top.
HEAD_HEIGHT = 0.8
HEAD = ((-0.2, 0.07), (-0.16, 0.09), (0.16, 0.09), (0.2, 0.07))
HANDLE, RING = (0.03, 0.04, 0.96), (0.05, 0.0, 0.08)

WOOD, IRON, DARK_WOOD, GREEN, OLD_PAINT = "#8A5A2B", "#7A7D82", "#5A3417", "#3F6B4F", "#A33B2E"
# The moments of the lesson where the picture changes: the step that starts each one, and its shape.
STAGES = (("s1", "gray"), ("s5", "wooden"), ("s19", "banded"), ("s25", "dark"), ("s29", "finished"))
MODELS = tuple(name for _step, name in STAGES)
CRATE_GROUPS = ("wood", "lower_band", "upper_band", "band_edges")
BAND_GROUPS = CRATE_GROUPS[1:]

PRINCIPLED = "ShaderNodeBsdfPrincipled"


def expect(what, found, wanted) -> str:
    if found != wanted:
        common.fail(f"{what}: found {found}, expected {wanted}")
    return f"{what}: {found}"


# The starter.


def add_model(name, corners, faces, location, materials):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(corners, [], faces)
    mesh.update()
    for material in materials:
        mesh.materials.append(material)
    obj = bpy.data.objects.new(name, mesh)
    obj.location = location
    bpy.context.scene.collection.objects.link(obj)
    return obj


def tube(rings: list) -> list:
    """The faces between rings of as many corners each. The corners run round to the left, seen from the last ring."""
    size = len(rings[0])
    return [
        (size * ring + turn, size * ring + (turn + 1) % size, size * ring + size + (turn + 1) % size, size * ring + size + turn)
        for ring in range(len(rings) - 1)
        for turn in range(size)
    ]


def closed(rings: list) -> list:
    """The same with both ends closed by faces of four corners."""
    size, last = len(rings[0]), len(rings[0]) * (len(rings) - 1)
    ends = ((0, 1, 2, 3),) if size == 4 else ((0, 1, 2, 3), (0, 3, 4, 7), (4, 5, 6, 7))
    return [*tube(rings), *(end[::-1] for end in ends), *(tuple(last + corner for corner in end) for end in ends)]


def add_crate(wood):
    rings = [[(-r, -r, z), (r, -r, z), (r, r, z), (-r, r, z)] for r, z in CRATE_LINES]
    return add_model("Crate", sum(rings, []), closed(rings), (0, 0, 0), [wood])


def add_box(wood, paint):
    """A cube with each side inset and pushed in. Its second slot is one that no face uses."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=BOX_SIZE, matrix=Matrix.Translation((0, 0, BOX_SIZE / 2)))
    bm.normal_update()
    sides = bm.faces[:]
    bmesh.ops.inset_individual(bm, faces=sides, thickness=BOX_BORDER, use_even_offset=True)
    for face in bmesh.ops.extrude_discrete_faces(bm, faces=sides)["faces"]:
        inward = -BOX_DEPTH * face.normal
        for vert in face.verts:
            vert.co += inward
    bm.verts.index_update()
    corners = [vert.co.copy() for vert in bm.verts]
    faces = [[vert.index for vert in face.verts] for face in bm.faces]
    bm.free()
    return add_model("Box", corners, faces, BOX_AT, [wood, paint])


def add_hammer():
    """Three parts that share no corner: the head, the handle through it and a ring around the foot of the handle."""

    def round_part(radius, *heights):
        turns = [math.radians(22.5 + 45 * turn) for turn in range(8)]
        return [[(radius * math.cos(turn), radius * math.sin(turn), z) for turn in turns] for z in heights]

    head = [
        [(x, a * half, HEAD_HEIGHT + b * (half + 0.01)) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for x, half in HEAD
    ]
    corners, faces = [], []
    for rings in (head, round_part(*HANDLE), round_part(*RING)):
        start = len(corners)
        corners += sum(rings, [])
        faces += [tuple(start + corner for corner in face) for face in closed(rings)]
    return add_model("Hammer", corners, faces, HAMMER_AT, [])


def plain_material(name, color, roughness=0.8):
    material = bpy.data.materials.new(name)
    shader = shader_of(material)
    shader.inputs["Base Color"].default_value = common.linear_of(color)
    shader.inputs["Roughness"].default_value = roughness
    return material


def build_starter():
    common.reset_scene()
    wood = plain_material("Wood", WOOD)
    models = [add_crate(wood), add_box(wood, plain_material("Old paint", OLD_PAINT)), add_hammer()]
    bpy.context.view_layer.update()
    return models


def load_starter(path):
    """Load starter file: append the objects and select them, as the extension does."""
    with bpy.data.libraries.load(str(path), link=False) as (source, target):
        target.objects = source.objects
    for other in bpy.context.selected_objects:
        other.select_set(False)
    for obj in target.objects:
        bpy.context.collection.objects.link(obj)
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
    bpy.context.view_layer.update()
    return {obj.name: obj for obj in target.objects}


# What a learner does, each with the operator behind the key or the button.


def in_viewport():
    """Selecting a loop needs a 3D viewport to run in, also without a window."""
    window = bpy.context.window_manager.windows[0]
    area = next(area for area in window.screen.areas if area.type == "VIEW_3D")
    region = next(region for region in area.regions if region.type == "WINDOW")
    return bpy.context.temp_override(window=window, area=area, region=region)


def click(obj):
    for other in bpy.context.scene.objects:
        other.select_set(other is obj)
    bpy.context.view_layer.objects.active = obj


def do(what, result, wanted="FINISHED"):
    if result != {wanted}:
        common.fail(f"{what} gave {result}, expected {wanted}")


def tab(obj, mode):
    click(obj) if obj.mode == "OBJECT" else None
    do("Tab", bpy.ops.object.mode_set(mode=mode))
    expect("the mode after Tab", obj.mode, mode)


def press_3():
    """Face select. The operator does nothing when it is on already."""
    with in_viewport():
        bpy.ops.mesh.select_mode(type="FACE")


def select_all(action):
    """A, Alt + A or Ctrl + I."""
    with in_viewport():
        do(action, bpy.ops.mesh.select_all(action=action))


def edit_mesh(obj):
    bm = bmesh.from_edit_mesh(obj.data)
    for items in (bm.verts, bm.edges, bm.faces):
        items.ensure_lookup_table()
    return bm


def alt_click(obj, line, corner=1, add=False):
    """Alt + Click on the short upright line across a band, at a corner of the crate."""
    bm = edit_mesh(obj)
    edge = bm.edges.get((bm.verts[4 * line + corner], bm.verts[4 * line + 4 + corner]))
    with in_viewport():
        do("Alt + Click", bpy.ops.mesh.loop_select(object_index=0, edge_index=edge.index, extend=False, toggle=add))


def grow():
    with in_viewport():
        do("Ctrl + Numpad +", bpy.ops.mesh.select_more())


def press_l(obj, part):
    """L with the mouse over a part of the hammer: 0 is the head, 1 the handle and 2 the ring."""
    bm = edit_mesh(obj)
    # Blender numbers what is under the mouse: first the vertices, then the edges, then the faces.
    face = bm.verts[(0, 16, 32)[part]].link_faces[0]
    with in_viewport():
        do("L", bpy.ops.mesh.select_linked_pick(object_index=0, index=len(bm.verts) + len(bm.edges) + face.index))


def pick_bands(obj):
    press_3()
    alt_click(obj, LOWER)
    alt_click(obj, UPPER, add=True)
    grow()


def press_plus(obj):
    before = len(obj.material_slots)
    do("the plus button", bpy.ops.object.material_slot_add())
    expect("the new slot is empty and chosen", (len(obj.material_slots), obj.active_material_index, obj.active_material), (before + 1, before, None))


def press_minus(obj, row):
    obj.active_material_index = row
    do("the minus button", bpy.ops.object.material_slot_remove())


def press_new(obj):
    """New: Blender's own operator. The button then puts the new material in the chosen slot, or in a first one."""
    before = set(bpy.data.materials)
    do("New", bpy.ops.material.new())
    (material,) = set(bpy.data.materials) - before
    # Without the button, the operator keeps a user of its own. The button gives that one to the slot.
    material.user_clear()
    obj.active_material = material
    return material


def press_number(obj):
    """The number beside the name: a copy that only this object uses."""
    obj.active_material = obj.active_material.copy()
    return obj.active_material


def assign(obj, row, wanted="FINISHED"):
    """Click a row and press Assign."""
    obj.active_material_index = row
    do("Assign", bpy.ops.object.material_slot_assign(), wanted)


def shader_of(material):
    return next(node for node in material.node_tree.nodes if node.bl_idname == PRINCIPLED)


def set_look(material, color=None, metallic=None):
    shader = shader_of(material)
    if color:
        shader.inputs["Base Color"].default_value = common.linear_of(color)
    if metallic is not None:
        shader.inputs["Metallic"].default_value = metallic


def follow_steps(crate, box, seen=lambda step: None):
    """The steps in their order. `seen` is called after each one that the script looks at."""
    click(crate)  # s3
    seen("s3")
    expect("the slots of the crate at step s6", rows(crate), ["Wood"])
    seen("s6")
    press_plus(crate)  # s7
    seen("s7")
    iron = press_new(crate)  # s8
    expect("the name of the new material in a file with the default cube's", iron.name, "Material.001")
    iron.name = "Iron"  # s9
    seen("s9")
    seen("s10")
    set_look(iron, IRON)  # s11
    set_look(iron, metallic=1)  # s12
    seen("s12")
    tab(crate, "EDIT")  # s13
    seen("s13")
    press_3()  # s14
    seen("s14")
    alt_click(crate, LOWER)  # s15
    seen("s15")
    alt_click(crate, UPPER, add=True)  # s16
    seen("s16")
    grow()  # s17
    seen("s17")
    crate.active_material_index = 1  # s18
    seen("s18")
    assign(crate, 1)  # s19
    seen("s19")
    select_all("DESELECT")  # s20
    seen("s20")
    do("Select", bpy.ops.object.material_slot_select())  # s21
    seen("s21")
    tab(crate, "OBJECT")  # s22
    seen("s22")
    click(box)  # s23
    expect("the slots of the box at step s23", rows(box), ["Wood", "Old paint"])
    expect("the chosen row, and the number beside Wood", (box.active_material_index, box.active_material.users), (0, 2))
    seen("s23")
    seen("s24")
    set_look(box.active_material, DARK_WOOD)  # s25
    seen("s25")
    paint = press_number(box)  # s26
    expect("the copy", (paint.name, paint.users, crate.material_slots[0].material.name, crate.material_slots[0].material.users), ("Wood.001", 1, "Wood", 1))
    seen("s26")
    paint.name = "Green paint"  # s27
    seen("s27")
    seen("s28")
    set_look(paint, GREEN)  # s29
    seen("s29")
    box.active_material_index = 1  # s30
    seen("s30")
    press_minus(box, 1)  # s31
    seen("s31")


def rows(obj) -> list:
    return [slot.material and slot.material.name for slot in obj.material_slots]


# The shapes for the picture.


def build_shapes():
    """One mesh that holds the three models, in the coordinates of the world. The hammer is folded where it is not shown."""
    crate, box, hammer = build_starter()
    corners, faces, groups, spans = [], [], {}, {}

    def add(obj, group_of, matrix):
        start = len(corners)
        corners.extend(matrix @ vert.co for vert in obj.data.vertices)
        for face in obj.data.polygons:
            groups.setdefault(group_of(face), []).append(len(faces))
            faces.append([start + vertex for vertex in face.vertices])
        spans[obj.name] = range(start, len(corners))

    # The four sides of each band of the crate, then its underside and the floor of its lid.
    add(crate, lambda face: CRATE_BANDS[face.index // 4] if face.index < 4 * len(CRATE_BANDS) else "wood", crate.matrix_world)
    add(box, lambda face: "box", box.matrix_world)
    # Alone in its picture, so it stands in the middle.
    add(hammer, lambda face: "hammer_wood" if face.vertices[0] in range(16, 32) else "hammer_iron", Matrix())
    mesh = bpy.data.meshes.new("Parts")
    mesh.from_pydata([tuple(corner) for corner in corners], [], faces)
    mesh.update()
    folded = Vector((0, 0, 0))
    both = [folded if number in spans["Hammer"] else corner for number, corner in enumerate(corners)]
    alone = [corner if number in spans["Hammer"] else folded for number, corner in enumerate(corners)]
    return mesh, {**dict.fromkeys(MODELS, both), "hammer": alone}, groups


def world_mesh(*objects):
    """The faces of some objects as one mesh in world coordinates."""
    bm = bmesh.new()
    for obj in objects:
        part = obj.data.copy()
        part.transform(obj.matrix_world)
        bm.from_mesh(part)
    mesh = bpy.data.meshes.new("World")
    bm.to_mesh(mesh)
    bm.free()
    return mesh


def coats_of(obj, groups: dict) -> dict:
    """The paint of each group of faces, read from the material that its faces really use."""
    coats = {}
    for name, faces in groups.items():
        used = {obj.data.polygons[face].material_index for face in faces}
        if len(used) != 1:
            common.fail(f"the faces of {name} on {obj.name} use the slots {used}, expected one")
        coats[name] = common.paint_of(obj.material_slots[used.pop()].material, obj)
    return coats


def own_groups(groups: dict, *names, start=0) -> dict:
    return {name: [face - start for face in groups[name]] for name in names}


def stage_paints(starter, groups) -> dict:
    """What each group of faces looks like at each stage, read after the step that starts it."""
    paints, shape_of = {}, dict(STAGES)
    first_of_box = min(groups["box"])

    def look(shape):
        # In Edit Mode the faces of the mesh are not up to date. Tab out and in again changes no slot.
        mode = crate.mode
        if mode == "EDIT":
            bpy.ops.object.mode_set(mode="OBJECT")
        paints[shape] = {
            **coats_of(crate, own_groups(groups, *CRATE_GROUPS)),
            **coats_of(box, own_groups(groups, "box", start=first_of_box)),
        }
        if mode == "EDIT":
            bpy.ops.object.mode_set(mode="EDIT")

    crate, box, _hammer = learner_scene(starter)
    look("wooden")
    follow_steps(crate, box, lambda step: look(shape_of[step]) if step in shape_of else None)
    expect("the stages in their order", list(paints), list(MODELS[1:]))
    hammer = good_hammer(starter)
    first = min(groups["hammer_iron"])
    paints["hammer"] = coats_of(hammer, own_groups(groups, "hammer_iron", "hammer_wood", start=first))
    return paints


def learner_scene(starter):
    """A new Blender file, the cube deleted and the starter file loaded."""
    bpy.ops.wm.read_factory_settings()
    click(bpy.data.objects["Cube"])
    bpy.ops.object.delete()
    models = load_starter(starter)
    return models["Crate"], models["Box"], models["Hammer"]


def export_shapes(path, starter) -> list[str]:
    def export(target):
        paints = stage_paints(starter, build_shapes()[2])
        common.export_build(target, *build_shapes(), objects={"crate": CRATE_GROUPS, "box": ["box"]}, paints=paints)
        return paints

    paints = export(path)
    written = path.read_bytes()
    with tempfile.TemporaryDirectory() as folder:
        again = Path(folder) / path.name
        export(again)
        if again.read_bytes() != written:
            common.fail(f"{path.name} differs between two exports of the same model")
    if len(written) > MAX_BUILD_BYTES:
        common.fail(f"{path.name} is {len(written)} bytes, the limit is {MAX_BUILD_BYTES}")
    build = json.loads(written)
    crate, box, hammer = build_starter()
    if any(len(face.vertices) != 4 for model in (crate, box, hammer) for face in model.data.polygons):
        common.fail("a face of the starter does not have four corners")
    turned = [obj.name for obj in (crate, box, hammer) if RULES["faces_outward"](bpy.context, obj.name) != (True, "")]
    expect("the models with faces that look inward", turned, [])
    pair = world_mesh(crate, box)
    proofs = [f"shape {name} equals Blender's: {common.assert_shape_matches(build, name, pair)} faces" for name in MODELS]
    proofs.append(f"shape hammer equals Blender's: {common.assert_shape_matches(build, 'hammer', hammer.data)} faces")
    # The colors that the text names are the ones in the picture.
    colors = {shape: {name: (paint["color"], paint["metallic"]) for name, paint in coats.items()} for shape, coats in paints.items()}
    iron = dict.fromkeys(BAND_GROUPS, (IRON, 1))
    wooden = {**dict.fromkeys((*CRATE_GROUPS, "box"), (WOOD, 0))}
    expect("the colors of the stages", colors, {
        "wooden": wooden,
        "banded": {**wooden, **iron},
        "dark": {"wood": (DARK_WOOD, 0), **iron, "box": (DARK_WOOD, 0)},
        "finished": {"wood": (DARK_WOOD, 0), **iron, "box": (GREEN, 0)},
        "hammer": {"hammer_iron": (IRON, 1), "hammer_wood": (WOOD, 0)},
    })
    proofs += [f"{shape}: " + ", ".join(f"{name} {color}" for name, (color, _metal) in coats.items()) for shape, coats in colors.items()]
    sizes = ", ".join(f"{name} {len(faces)}" for name, faces in build["groups"].items())
    return [*proofs, f"faces in each group: {sizes}", f"two exports of {path.name} are the same {len(written)} bytes"]


def prove_steps(lesson, starter, build) -> list[str]:
    """Each step shows the stage, the mode and the selection that Blender has after it."""
    steps = {step["id"]: step for step in lesson["steps"]}
    shape_of, shown = dict(STAGES), None
    for step in lesson["steps"]:
        shown = shape_of.get(step["id"], shown)
        expect(f"the shape of step {step['id']}", step["model"], shown)
    crate, box, _hammer = learner_scene(starter)
    expect("Load starter file selects", sorted(obj.name for obj in bpy.context.selected_objects), ["Box", "Crate", "Hammer"])
    proofs = []

    panel = panels.Follow(lesson)

    def seen(name):
        panel.seen(name)
        step = steps[name]
        editing = crate.mode == "EDIT"
        expect(f"the mode at step {name}", step["mode"], "edit" if editing else "object")
        if not editing:
            proofs.append(common.assert_objects_selected(step, {"crate": "Crate", "box": "Box"}, f"step {name}"))
            return
        in_faces = tuple(bpy.context.tool_settings.mesh_select_mode) == (False, False, True)
        expect(f"the select mode at step {name}", step["selectMode"], "face" if in_faces else "vertex")
        found = {face.index for face in edit_mesh(crate).faces if face.select}
        # The faces of the crate have the same numbers in the build.
        wanted = {face for group in step.get("select", []) for face in build["groups"][group]}
        expect(f"step {name} highlights the faces that Blender does", sorted(wanted), sorted(found))
        proofs.append(f"step {name} highlights what is selected in Blender: {len(found)} faces")

    follow_steps(crate, box, seen)
    expect("the slots at the end", (rows(crate), rows(box)), (["Wood", "Iron"], ["Green paint"]))
    typed = {
        "s6": "Wood", "s8": "Material.001", "s9": "Iron", "s11": IRON[1:], "s12": "type 1 ", "s15": "four wide faces", "s23": "number 2",
        "s25": DARK_WOOD[1:], "s26": "Wood.001", "s27": "Green paint", "s29": GREEN[1:], "s30": "Old paint",
    }
    for step, words in typed.items():
        if words not in steps[step]["text"]:
            common.fail(f"step {step} does not say {words!r}")
    return [*proofs, panel.done(), f"the steps leave the crate with {rows(crate)} and the box with {rows(box)}"]


# The exercise.


def finish_hammer(hammer):
    """The last hint, word for word."""
    click(hammer)
    wood = press_new(hammer)
    wood.name = "Handle wood"
    set_look(wood, WOOD)
    press_plus(hammer)
    iron = press_new(hammer)
    iron.name = "Hammer iron"
    set_look(iron, IRON, 1)
    tab(hammer, "EDIT")
    press_3()
    select_all("DESELECT")
    press_l(hammer, 0)
    press_l(hammer, 2)
    assign(hammer, 1)
    tab(hammer, "OBJECT")
    return hammer


def good_hammer(starter):
    return finish_hammer(learner_scene(starter)[2])


def after_steps(starter):
    """The scene as the steps leave it. Returns the three models."""
    models = learner_scene(starter)
    follow_steps(*models[:2])
    return models


def slot_of_parts(hammer, slots):
    """Assign the head, the handle and the ring to these slots."""
    tab(hammer, "EDIT")
    press_3()
    for part, slot in enumerate(slots):
        select_all("DESELECT")
        press_l(hammer, part)
        assign(hammer, slot)
    tab(hammer, "OBJECT")


KEYS = {
    "An object named Hammer exists": "exists",
    "It is the hammer from the starter file": "shape",
    "Two slots, each with a material of its own": "slots",
    "Every slot is used by some faces": "used",
    "The head is iron": "head",
    "The ring at the lower end is iron": "ring",
    "The handle is wood": "handle",
}


def failed(lesson) -> dict:
    results = common.run_checks(bpy.context, lesson)
    if any(not result["hint"] for result in results if not result["ok"] and "No object named" not in result["detail"]):
        common.fail("a failed check has no hint")
    return {KEYS[result["label"]]: result["detail"] for result in results if not result["ok"]}


# The hints, followed to the letter. Each gets the hammer and the check's own message.


def row_with(hammer, kind) -> int | None:
    """The first row whose material looks like iron or wood to the learner."""
    for number, slot in enumerate(hammer.material_slots):
        if slot.material:
            inputs = shader_of(slot.material).inputs
            red, green, blue = inputs["Base Color"].default_value[:3]
            metal = inputs["Metallic"].default_value > 0.5
            if (kind == "iron" and metal and abs(red - blue) < 0.1) or (kind == "wood" and not metal and red > 1.5 * blue and red > green > blue):
                return number
    return None


def follow_look_hint(hammer, part, kind):
    if hammer.mode == "EDIT":
        tab(hammer, "OBJECT")
    row = row_with(hammer, kind)
    if row is None:
        click(hammer)
        press_plus(hammer)
        set_look(press_new(hammer), IRON if kind == "iron" else WOOD, 1 if kind == "iron" else None)
        row = len(hammer.material_slots) - 1
    tab(hammer, "EDIT")
    press_3()
    select_all("DESELECT")
    press_l(hammer, part)
    assign(hammer, row)
    tab(hammer, "OBJECT")


def unused_rows(hammer) -> list:
    used = {min(face.material_index, len(hammer.material_slots) - 1) for face in hammer.data.polygons}
    return [number for number in range(len(hammer.material_slots)) if number not in used]


def follow_hints(lesson, what) -> str:
    """Do what the hint of the first failed check says, look again, and go on until all pass."""
    done = []
    for _turn in range(12):
        found = failed(lesson)
        if not found:
            return f"  then the hints, one after another ({', '.join(done)}): all {len(lesson['checks'])} checks pass"
        hammer = bpy.context.scene.objects["Hammer"]
        # The parts first: then it is plain which row is not needed.
        key = next(key for key in ("shape", "head", "ring", "handle", "used", "slots") if key in found)
        done.append(key)
        if key == "shape":
            hammer.name = "Old"
            # Any other hammer loses its name too. The new crate and box get a number, which does not matter.
            for other in [obj for obj in bpy.context.scene.objects if obj.name.startswith("Hammer")]:
                other.name = "Other"
            load_starter(ASSETS / lesson["starter"])
        elif key in ("head", "ring"):
            follow_look_hint(hammer, 0 if key == "head" else 2, "iron")
        elif key == "handle":
            follow_look_hint(hammer, 1, "wood")
        else:
            click(hammer)
            spare = unused_rows(hammer)
            if not spare:
                common.fail(f"{what}: {found}, and no row can go")
            press_minus(hammer, spare[0])
    common.fail(f"{what}: the hints did not help: {done}, and now {failed(lesson)}")


def prove_correct(lesson, starter) -> list[str]:
    proofs = []

    def good(what):
        found = failed(lesson)
        if found:
            common.fail(f"{what} fails {found}")
        proofs.append(f"{what}: all {len(lesson['checks'])} checks pass")

    hammer = good_hammer(starter)
    good("the hammer of the last hint")
    hammer.location, hammer.rotation_euler, hammer.scale = (3, -2, 1), (0.3, 0.2, 0.7), (2, -1, 1.5)
    good("  moved, turned, stretched and mirrored")
    tab(hammer, "EDIT")
    good("  in Edit Mode")

    crate, _box, hammer = after_steps(starter)
    wood, iron = (slot.material for slot in crate.material_slots)
    click(hammer)
    for material in (iron, wood):
        press_plus(hammer)
        hammer.active_material = material  # the ball icon left of New
    slot_of_parts(hammer, (0, 1, 0))
    good("the two materials of the crate picked from the list, iron in the first slot")
    expect("the number beside Iron then", iron.users, 2)
    iron.name, wood.name = "Material.007", "Iron"
    good("  with other names")

    hammer = good_hammer(starter)
    wood = hammer.material_slots[0].material
    nodes, links = wood.node_tree.nodes, wood.node_tree.links
    diffuse = nodes.new("ShaderNodeBsdfDiffuse")
    diffuse.inputs["Color"].default_value = common.linear_of(WOOD)
    links.new(diffuse.outputs[0], nodes["Material Output"].inputs["Surface"])
    good("a Diffuse BSDF as the wood, which 3-01 accepts too")

    hammer = good_hammer(starter)
    for slot, texture, stops in (
        (0, "ShaderNodeTexWave", ((0, "#5A3417"), (1, "#A86F3C"))),
        (1, "ShaderNodeTexNoise", ((0.45, "#3C3F45"), (0.55, "#B5602D"))),
    ):
        material = hammer.material_slots[slot].material
        nodes, links = material.node_tree.nodes, material.node_tree.links
        ramp = nodes.new("ShaderNodeValToRGB")
        for stop, (place, color) in zip(ramp.color_ramp.elements, stops):
            stop.position, stop.color = place, common.linear_of(color)
        links.new(nodes.new(texture).outputs["Color"], ramp.inputs["Factor"])
        links.new(ramp.outputs["Color"], shader_of(material).inputs["Base Color"])
    good("the wood and the rusty iron of 3-01")
    return proofs


def prove_wrong(lesson, starter) -> list[str]:
    """Each wrong scene fails these checks, and the hints lead from it to a pass."""
    proofs = []

    def bad(what, *keys, **says):
        found = failed(lesson)
        expect(f"{what} fails", sorted(found), sorted([*keys, *says]))
        for key, words in says.items():
            expect(f"{what}, {key}", found[key], words)
        proofs.append(f"{what}: fails " + "; ".join(f"{key}: {detail}" for key, detail in found.items()))
        proofs.append(follow_hints(lesson, what))

    none = '"Hammer" has no material slot yet'
    learner_scene(starter)
    bad("the hammer as it comes", "head", "ring", "handle", slots=none, used=none)

    after_steps(starter)
    bad("the steps done and the hammer left alone", "head", "ring", "handle", slots=none, used=none)

    # Copying the steps must not be enough to pass the exercise.
    crate, _box, hammer = after_steps(starter)
    hammer.name, crate.name = "Tool", "Hammer"
    bad("the crate of the steps renamed Hammer", "head", "ring", "handle", shape="Some corners of the model are missing or not in their place")

    crate, _box, hammer = after_steps(starter)
    click(hammer)
    press_plus(hammer)
    hammer.active_material = crate.material_slots[1].material
    bad("iron on everything", slots='"Hammer" has 1 material slot, needs 2', handle='The handle uses "Iron", which is a metal: Metallic is 1, needs 0.1 or less')

    hammer = good_hammer(starter)
    slot_of_parts(hammer, (0, 0, 0))
    bad("two slots, and every face on the first", "head", "ring", used='No face uses "Hammer iron", in slot 2 from the top')

    hammer = good_hammer(starter)
    slot_of_parts(hammer, (0, 1, 0))
    bad("the materials swapped", "ring", head='The head uses "Handle wood", which is not a metal: Metallic is 0, needs 0.9 or more', handle='The handle uses "Hammer iron", which is a metal: Metallic is 1, needs 0.1 or less')

    hammer = good_hammer(starter)
    slot_of_parts(hammer, (1, 0, 0))
    bad("the ring forgotten", ring='The ring uses "Handle wood", which is not a metal: Metallic is 0, needs 0.9 or more')

    hammer = good_hammer(starter)
    slot_of_parts(hammer, (0, 0, 1))
    bad("the head forgotten", "head")

    hammer = good_hammer(starter)
    hammer.data.polygons[3].material_index = 0
    bad("one face of the head missed", head='Some faces of the head use "Handle wood", which is not a metal: Metallic is 0, needs 0.9 or more')

    hammer = good_hammer(starter)
    press_plus(hammer)
    bad("an empty third slot", slots="Slot 3 from the top is empty")

    hammer = good_hammer(starter)
    hammer.material_slots[1].material = None
    bad("an empty slot on the head and the ring", slots="Slot 2 from the top is empty", head="The head has no material", ring="The ring has no material")

    hammer = good_hammer(starter)
    press_plus(hammer)
    press_new(hammer).name = "Spare"
    bad("a third slot that no face uses", slots='"Hammer" has 3 material slots, needs 2', used='No face uses "Spare", in slot 3 from the top')

    hammer = learner_scene(starter)[2]
    click(hammer)
    wood = press_new(hammer)
    wood.name = "Handle wood"
    wood.diffuse_color = common.linear_of(WOOD)
    press_plus(hammer)
    iron = press_new(hammer)
    iron.name = "Hammer iron"
    iron.diffuse_color, iron.metallic = common.linear_of(IRON), 1
    slot_of_parts(hammer, (1, 0, 1))
    bad("the colors set only under Viewport Display", "head", "ring", handle='The handle uses "Handle wood", which is not brown')

    hammer = good_hammer(starter)
    set_look(hammer.material_slots[1].material, metallic=0)
    bad("gray without Metallic", "head", "ring")

    crate, _box, hammer = after_steps(starter)
    crate.active_material_index = 0
    slot_of_parts(crate_as_hammer(crate, hammer), (1, 0, 1))
    set_look(hammer.material_slots[0].material, GREEN)
    bad("green paint on the handle", handle=f'The handle uses "{hammer.material_slots[0].material.name}", which is not brown')

    # P > By Loose Parts: three objects instead of one with two slots.
    hammer = good_hammer(starter)
    tab(hammer, "EDIT")
    with in_viewport():
        do("P", bpy.ops.mesh.separate(type="LOOSE"))
    tab(hammer, "OBJECT")
    found = failed(lesson)
    if "shape" not in found or "used" not in found:
        common.fail(f"the hammer in three pieces fails only {found}")
    proofs.append(f"the hammer taken apart into three objects: fails {', '.join(found)}")
    proofs.append(follow_hints(lesson, "the hammer in pieces"))

    # The right work on the wrong object.
    crate, box, hammer = learner_scene(starter)
    follow_steps(crate, box)
    second = load_starter(starter)["Hammer.001"]
    finish_hammer(second)
    bad("the materials on Hammer.001", "head", "ring", "handle", slots=none, used=none)
    return proofs


def crate_as_hammer(crate, hammer):
    """Pick both materials of the crate for the hammer."""
    click(hammer)
    for slot in crate.material_slots:
        press_plus(hammer)
        hammer.active_material = slot.material
    return hammer


def prove_fixes(lesson, starter) -> list[str]:
    """The fixes in `mistakes` that change what the faces use, done with the operators they name."""
    proofs = []
    iron_faces = [face for number, name in enumerate(CRATE_BANDS) if name != "wood" for face in range(4 * number, 4 * number + 4)]

    def uses_iron(crate):
        return [face.index for face in crate.data.polygons if face.material_index == 1]

    def mended(what, crate):
        expect(what, uses_iron(crate), iron_faces)
        proofs.append(f"{what}: only the {len(iron_faces)} faces of the bands are iron")

    crate, _box, _hammer = after_steps(starter)
    mended("after the steps", crate)

    tab(crate, "EDIT")
    select_all("DESELECT")
    assign(crate, 0, wanted="CANCELLED")
    tab(crate, "OBJECT")
    mended("Assign with nothing highlighted does nothing", crate)

    tab(crate, "EDIT")
    select_all("SELECT")
    assign(crate, 1)
    select_all("SELECT")
    assign(crate, 0)
    select_all("DESELECT")
    pick_bands(crate)
    assign(crate, 1)
    tab(crate, "OBJECT")
    mended("every face assigned, then the fix", crate)

    tab(crate, "EDIT")
    pick_bands(crate)
    grow()
    assign(crate, 1)
    tab(crate, "OBJECT")
    proofs.append(f"grown twice, {len(uses_iron(crate)) - len(iron_faces)} faces of wood turn to iron")
    if uses_iron(crate) == iron_faces:
        common.fail("growing twice takes no wood")
    tab(crate, "EDIT")
    select_all("DESELECT")
    pick_bands(crate)
    select_all("INVERT")
    assign(crate, 0)
    tab(crate, "OBJECT")
    mended("  then the fix with Ctrl + I", crate)

    # Deselect does the opposite of Select.
    tab(crate, "EDIT")
    press_3()
    select_all("SELECT")
    crate.active_material_index = 1
    do("Deselect", bpy.ops.object.material_slot_deselect())
    left = sorted(face.index for face in edit_mesh(crate).faces if face.select)
    expect("Deselect leaves the wood", left, sorted(set(range(len(crate.data.polygons))) - set(iron_faces)))
    expect("the minus button can be pressed in Edit Mode", bpy.ops.object.material_slot_remove.poll(), False)
    tab(crate, "OBJECT")
    proofs.append("Deselect takes the faces of the slot out of the selection, and the minus button is off in Edit Mode")

    # The faces of a slot that is taken away.
    hammer = good_hammer(starter)
    press_plus(hammer)
    press_new(hammer)
    slot_of_parts(hammer, (2, 0, 1))
    press_minus(hammer, 2)
    expect("the slots after minus on the third", sorted({face.material_index for face in hammer.data.polygons if face.index < 14}), [1])
    proofs.append("a slot is taken away: its faces use the slot above it")

    # A click on New where a material is already makes a copy of it, so the plus button comes first.
    hammer = learner_scene(starter)[2]
    click(hammer)
    expect("New on an object without a slot makes one", (press_new(hammer).name, len(hammer.material_slots)), ("Material.001", 1))
    proofs.append("New on the bare hammer makes the first slot and its material")
    return proofs


def prove_facts(lesson, starter) -> list[str]:
    """What the lesson says about Blender's buttons, keys and menus, asked of this Blender."""
    proofs = []

    def note(what, found, wanted=True):
        proofs.append(expect(what, found, wanted))

    from bl_ui import properties_material, space_view3d

    source = Path(properties_material.__file__).read_text(encoding="utf-8")
    panel = source.split("class EEVEE_MATERIAL_PT_context_material", 1)[1].split("\nclass ", 1)[0]
    in_order = (
        'template_list("MATERIAL_UL_matslots"',
        '"object.material_slot_add", icon=\'ADD\'',
        '"object.material_slot_remove", icon=\'REMOVE\'',
        'template_ID(ob, "active_material", new="material.new")',
        "if ob.mode == 'EDIT':",
        'text="Assign"',
        'text="Select"',
        'text="Deselect"',
    )
    places = [panel.find(words) for words in in_order]
    note("the Material tab has, from the top, the list, plus, minus, New, and only in Edit Mode Assign, Select, Deselect", -1 not in places and places == sorted(places))

    menus = Path(space_view3d.__file__).read_text(encoding="utf-8")
    select = menus.split("class VIEW3D_MT_select_edit_mesh(", 1)[1].split("\nclass ", 1)[0]
    note("Select > More/Less in Edit Mode", '"VIEW3D_MT_edit_mesh_select_more_less", text="More/Less"' in select)
    more = menus.split("class VIEW3D_MT_edit_mesh_select_more_less(", 1)[1].split("\nclass ", 1)[0]
    note("  has More", '"mesh.select_more", text="More"' in more)

    path = Path(bpy.utils.resource_path("LOCAL")) / "scripts/presets/keyconfig/keymap_data/blender_default.py"
    keymap = bpy.utils.execfile(str(path))
    items = {name: data["items"] for name, _where, data in keymap.generate_keymaps(keymap.Params(select_mouse="LEFT"))}["Mesh"]

    def bound(operator, key, held=(), value="PRESS", **properties):
        for name, event, options in (item[:3] for item in items):
            pressed = {k for k in ("ctrl", "shift", "alt") if event.get(k)}
            given = dict((options or {}).get("properties", ()))
            if (name, event["type"], event["value"], pressed) == (operator, key, value, set(held)) and all(given.get(k) == v for k, v in properties.items()):
                return True
        return False

    note("Ctrl + Numpad + is Select More", bound("mesh.select_more", "NUMPAD_PLUS", ["ctrl"]))
    note("Alt + Click is Loop Select", bound("mesh.loop_select", "LEFTMOUSE", ["alt"], "CLICK"))
    note("  with Shift it adds", bound("mesh.loop_select", "LEFTMOUSE", ["alt", "shift"], "CLICK", toggle=True))
    note("L is Select Linked", bound("mesh.select_linked_pick", "L", deselect=False))
    note("Alt + A selects nothing", bound("mesh.select_all", "A", ["alt"], action="DESELECT"))
    note("Ctrl + I turns the selection around", bound("mesh.select_all", "I", ["ctrl"], action="INVERT"))

    # The tooltips of the two buttons that only Blender's own code draws.
    with open(bpy.app.binary_path, "rb") as program, mmap.mmap(program.fileno(), 0, access=mmap.ACCESS_READ) as code:
        for words in (b"Browse Material to be linked", b"Display number of users of this data (click to make a single-user copy)"):
            note(f'the button "{words.decode()}"', code.find(words) >= 0)

    crate, box, _hammer = learner_scene(starter)
    note("the crate and the box share", (crate.active_material is box.active_material, crate.active_material.users), (True, 2))
    note("nothing is highlighted in the starter", any(face.select for face in crate.data.polygons), False)
    colors = [common.hex_of(shader_of(bpy.data.materials[name]).inputs["Base Color"].default_value) for name in ("Wood", "Old paint")]
    note("the colors in the starter file", colors, [WOOD, OLD_PAINT])
    note("the fix names the color of the wood", any(WOOD[1:] in mistake["fix"] for mistake in lesson["mistakes"]))

    hammer = build_starter()[2]
    shape = next(check for check in lesson["checks"] if check["rule"] == "corners_in_place")
    own = [vert.co for vert in hammer.data.vertices]
    far = [place for place in shape["places"] if min((Vector(place) - corner).length for corner in own) > 1e-3]
    note("the corners in the check that the hammer does not have", far, [])
    # The middle of each part, in the box around the hammer.
    low = Vector(map(min, zip(*own)))
    size = Vector(map(max, zip(*own))) - low
    middles = {}
    for part, span in {"head": own[:16], "handle": own[16:32], "ring": own[32:]}.items():
        start, end = Vector(map(min, zip(*span))), Vector(map(max, zip(*span)))
        middles[part] = [round(((start + end) / 2 - low)[axis] / size[axis], 3) for axis in range(3)]
    said = {check["part"]: [round(value, 3) for value in check["at"]] for check in lesson["checks"] if "part" in check}
    note("the middle of each part of the hammer", said, middles)
    return proofs


def check_hotspots(lesson) -> dict:
    crate, box, _hammer = build_starter()
    pair = bpy.data.objects.new("Pair", world_mesh(crate, box))
    bpy.context.scene.collection.objects.link(pair)
    bpy.context.view_layer.update()
    return {name: common.assert_hotspots_on_surface(lesson, name, pair, 0.01) for name in sorted(common.lesson_models(lesson))}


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
        *export_shapes(build_file, starter),
        *prove_steps(lesson, starter, json.loads(build_file.read_bytes())),
        *prove_correct(lesson, starter),
        *prove_wrong(lesson, starter),
        *prove_fixes(lesson, starter),
        *prove_facts(lesson, starter),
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
