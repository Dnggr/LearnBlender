"""Builds the two crate piles of lesson 1-02, proves its checks work and exports its shapes.

The steps build one pile. The exercise asks for another one, so the first must fail it.
Every move, turn and resize is made with the operator the lesson's keys start. Numbers in the
Item tab are set as properties, which is what typing them there does. A click needs a window,
so `click` selects the object directly.

Run it with `node scripts/run-blender.mjs solutions/1-02-move-rotate-scale.py`, then `node scripts/sync-lessons.mjs`.
"""

import json
import re
import sys
import tempfile
import time
from math import cos, degrees, radians, sin
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))

import common  # noqa: E402
from replay import Replay  # noqa: E402

LESSON_ID = "1-02-move-rotate-scale"
ASSETS = common.repo_root() / "lessons" / "assets" / LESSON_ID
MAX_BUILD_BYTES = 60_000

BLUE, RED, YELLOW = "Blue Crate", "Red Crate", "Yellow Crate"
CRATES = (BLUE, RED, YELLOW)
START = {BLUE: (0, 0, 0), RED: (0, -2, 0), YELLOW: (0, 2, 0)}
# Linear RGBA.
COLORS = {BLUE: (0.05, 0.20, 0.70, 1.0), RED: (0.70, 0.05, 0.03, 1.0), YELLOW: (0.85, 0.50, 0.02, 1.0)}

SIZE = 1.0
FRAME, SUNK = 0.1, 0.04  # the frame around each side of a crate, and how deep the boards lie in it
ROUND = ((-1, -1), (1, -1), (1, 1), (-1, 1))  # the corners of a crate, counterclockwise from above

# How Blender's first view looks at the scene, for a turn without an axis key.
FIRST_VIEW = Matrix.Rotation(1.1549, 3, "Z") @ Matrix.Rotation(1.1088, 3, "X")
# Where the mouse may take a crate that follows it, and where a pull on the green arrow may end.
LOOSE, PULLED = (0.4, 0.9, 0.35), 0.4
LAST_STEP = 22


def expect(what, found, wanted):
    if found != wanted:
        common.fail(f"{what}: found {found}, expected {wanted}")
    return f"{what}: {found}"


def rounded(values, digits=3):
    return tuple(round(value, digits) + 0.0 for value in values)


def crate_mesh(name):
    """A crate of 1 m with boards that lie a little deeper than their frame, on all four sides.

    Its origin is in the middle of its underside, so it stays on the ground when it is resized.
    """
    half = SIZE / 2
    points = [(x * half, y * half, z) for z in (0, SIZE) for x, y in ROUND]
    faces = [(3, 2, 1, 0), (4, 5, 6, 7)]
    for number in range(4):
        after = (number + 1) % 4
        corners = (number, after, after + 4, number + 4)
        x = Vector(points[after]) - Vector(points[number])
        inward = Vector((0, 0, 1)).cross(x)
        first = len(points)
        for corner, along, up in zip(corners, (1, -1, -1, 1), (1, 1, -1, -1)):
            points.append(
                tuple(Vector(points[corner]) + x * along * FRAME + Vector((0, 0, up * FRAME)) + inward * SUNK)
            )
        inner = tuple(range(first, first + 4))
        faces.append(inner)
        for i in range(4):
            j = (i + 1) % 4
            faces.append((corners[i], corners[j], inner[j], inner[i]))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(points, [], faces)
    if mesh.validate(verbose=True):
        common.fail("the mesh of a crate is not valid")
    return mesh


def build_starter():
    """Start a new scene holding only the three crates, all selected, as after Load starter file."""
    common.reset_scene()
    crates = []
    for name in CRATES:
        mesh = crate_mesh(name)
        material = bpy.data.materials.new(name)
        shader = material.node_tree.nodes["Principled BSDF"]
        shader.inputs["Base Color"].default_value = COLORS[name]
        shader.inputs["Roughness"].default_value = 0.6
        material.diffuse_color = COLORS[name]  # the colour Solid shading shows
        mesh.materials.append(material)
        crate = bpy.data.objects.new(name, mesh)
        crate.location = START[name]
        bpy.context.scene.collection.objects.link(crate)
        crate.select_set(True)
        bpy.context.view_layer.objects.active = crate
        crates.append(crate)
    bpy.context.view_layer.update()
    return crates


# What the learner does, with the operators that the keys start.


def get(name):
    return bpy.data.objects[name]


def click(name):
    """A click on a crate: only that one is selected."""
    bpy.ops.object.select_all(action="DESELECT")
    get(name).select_set(True)
    bpy.context.view_layer.objects.active = get(name)


def axis_lock(axis):
    return tuple(axis == each for each in "XYZ")


def press_g(amount, axis="X"):
    """G, an axis key, the number and Enter. Without an axis key the number goes to X."""
    value = [amount * on for on in axis_lock(axis)]
    done = bpy.ops.transform.translate(value=value, orient_type="GLOBAL", constraint_axis=axis_lock(axis))
    bpy.context.view_layer.update()
    return done


def press_r(angle, axis=None):
    """R, an axis key, the number and Enter. Without an axis key it turns around the line of sight."""
    matrix = Matrix.Identity(3) if axis else FIRST_VIEW
    done = bpy.ops.transform.rotate(
        value=radians(angle),
        orient_axis=axis or "Z",
        orient_type="GLOBAL",
        orient_matrix=matrix,
        orient_matrix_type="GLOBAL",
        constraint_axis=axis_lock(axis or "Z"),
    )
    bpy.context.view_layer.update()
    return done


def press_s(factor, axis=None):
    """S, the number and Enter, with an axis key for one direction."""
    lock = axis_lock(axis)
    value = [factor if axis is None or on else 1.0 for on in lock]
    done = bpy.ops.transform.resize(value=value, orient_type="GLOBAL", constraint_axis=lock)
    bpy.context.view_layer.update()
    return done


def apply(location=False, rotation=False, scale=False):
    """Ctrl + A and an item of the menu."""
    done = bpy.ops.object.transform_apply(location=location, rotation=rotation, scale=scale)
    bpy.context.view_layer.update()
    return done


def item_tab(name, location=None, rotation=None, dimensions=None):
    """Type numbers in the Item tab, one for X, Y and Z. None leaves a number alone. Rotation is in degrees."""
    click(name)
    crate = get(name)
    for key, typed in (("location", location), ("rotation_euler", rotation), ("dimensions", dimensions)):
        for number, value in enumerate(typed or ()):
            if value is None:
                continue
            bpy.context.view_layer.update()  # Blender does this between two numbers
            values = list(getattr(crate, key))
            values[number] = radians(value) if key == "rotation_euler" else value
            setattr(crate, key, values)
    bpy.context.view_layer.update()


def take_back(slip):
    """Do `slip`, then press Ctrl + Z once. The crates must be as they were, with the same ones selected.

    Blender keeps no history by itself without a window, so the moments before and after
    the slip are stored here, as a window would.
    """

    def state():
        return [
            (name, get(name).select_get(), [rounded(row) for row in get(name).matrix_world], rounded(get(name).scale))
            for name in CRATES
        ]

    bpy.ops.ed.undo_push(message="Before")
    before = state()
    slip()
    bpy.ops.ed.undo_push(message="Slip")
    if state() == before:
        common.fail("the slip changed nothing, so there is nothing to take back")
    expect("Ctrl + Z ends", bpy.ops.ed.undo(), {"FINISHED"})
    bpy.context.view_layer.update()
    expect("the crates after Ctrl + Z", state(), before)


def follow(last):
    """The lesson's steps 1 to `last`, from the crates of the starter file."""
    crates = build_starter()
    if last >= 6:
        click(YELLOW)
    # Steps 7 and 8 start a move and cancel it, and step 10 takes back the lift of step 9. Both change nothing.
    if last == 9 or last >= 11:
        press_g(1, "Z")
    if last >= 12:
        press_g(-2, "Y")
    if last >= 13:
        press_r(30, "Z")
    if last >= 14:
        press_s(0.5)
    if last >= 16:
        apply(scale=True)
    if last >= 17:
        click(RED)
    if last >= 19:
        press_g(PULLED, "Y")
    if last >= 20:
        item_tab(RED, location=(None, -1.5, None))
    return crates


def loose():
    """The yellow crate while it follows the mouse, in step 7."""
    crates = follow(6)
    bpy.ops.transform.translate(value=LOOSE, orient_type="GLOBAL")
    return crates


def red_alone(*, placed):
    """The part Crate pulled closer: only the red crate is moved."""
    crates = build_starter()
    click(RED)
    press_g(PULLED, "Y")
    if placed:
        item_tab(RED, location=(None, -1.5, None))
    return crates


def do_red(turn=0):
    click(RED)
    press_s(1.5)
    apply(scale=True)
    if turn:
        press_r(turn, "Z")


def do_blue(turn=45):
    click(BLUE)
    press_g(1.5, "Z")
    press_g(-2, "Y")
    if turn:
        press_r(turn, "Z")


def do_yellow(*moves):
    """Resize the yellow crate and bring it to the side of the red one, as the last hint does or with `moves`."""
    click(YELLOW)
    press_s(0.5)
    apply(scale=True)
    for amount, axis in moves or ((-4, "Y"), (1, "X")):
        press_g(amount, axis)


def corner_touches(angle):
    """The yellow crate, turned, with one corner against the side of the red one."""
    reach = 0.25 * (sin(radians(angle)) + cos(radians(angle)))
    do_yellow((-4, "Y"), (0.75 + reach, "X"))
    press_r(angle, "Z")


def build_pile(red=do_red, blue=do_blue, yellow=do_yellow):
    """The exercise, made as the last hint says. Another function, or None, replaces the work on a crate."""
    crates = build_starter()
    for work in (red, blue, yellow):
        if work:
            work()
    bpy.context.view_layer.update()
    return crates


# The lesson's shapes, as Blender builds them.
MODELS = {
    "start": lambda: follow(4),
    "loose": loose,
    "lifted": lambda: follow(9),
    "over": lambda: follow(12),
    "turned": lambda: follow(13),
    "small": lambda: follow(16),
    "dragged": lambda: follow(19),
    "stack": lambda: follow(LAST_STEP),
    "red_dragged": lambda: red_alone(placed=False),
    "red_placed": lambda: red_alone(placed=True),
    "pile": build_pile,
}
GROUPS = {"blue": BLUE, "red": RED, "yellow": YELLOW}


def merged(name="Crates"):
    """The three crates of this scene as one mesh in world coordinates. Returns it and the faces of each crate."""
    points, faces, groups = [], [], {}
    for group, crate in GROUPS.items():
        obj = get(crate)
        first, before = len(points), len(faces)
        points += [obj.matrix_world @ vert.co for vert in obj.data.vertices]
        faces += [[first + vertex for vertex in face.vertices] for face in obj.data.polygons]
        groups[group] = list(range(before, len(faces)))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(points, [], faces)
    return mesh, groups


def build_shapes():
    # Building a model empties the scene, so the positions are copied before the next is built.
    shapes = {}
    for name, build_model in MODELS.items():
        build_model()
        shapes[name] = [tuple(vert.co) for vert in merged()[0].vertices]
    MODELS["start"]()
    mesh, groups = merged()
    return mesh, shapes, groups


def crate_paints():
    """The paint of each crate in every shape, read from the materials of the starter file."""
    build_starter()
    paint = {group: common.paint_of(get(crate).active_material) for group, crate in GROUPS.items()}
    return {shape: dict(paint) for shape in MODELS}


def export_shapes(path):
    """Write build.json and prove that its shapes are what Blender builds. Returns summary lines."""
    # Reading the paints starts a new scene, so they come before the mesh.
    paints = crate_paints()
    common.export_build(path, *build_shapes(), objects=list(GROUPS), paints=paints)
    written = path.read_bytes()
    with tempfile.TemporaryDirectory() as folder:
        again = Path(folder) / path.name
        paints_again = crate_paints()
        common.export_build(again, *build_shapes(), objects=list(GROUPS), paints=paints_again)
        if again.read_bytes() != written:
            common.fail(f"{path.name} differs between two exports of the same model")
    if len(written) > MAX_BUILD_BYTES:
        common.fail(f"{path.name} is {len(written)} bytes, the limit is {MAX_BUILD_BYTES}")

    build = json.loads(written)
    proofs = []
    for name, build_model in MODELS.items():
        build_model()
        proofs.append(f"shape {name} equals Blender's: {common.assert_shape_matches(build, name, merged()[0])} faces")

    # Each group is exactly one crate: all its corners are where that object is.
    flat = build["shapes"]["stack"]
    MODELS["stack"]()
    for group, crate in GROUPS.items():
        drawn = {tuple(flat[vertex * 3 : vertex * 3 + 3]) for face in build["groups"][group] for vertex in build["faces"][face]}
        wanted = {rounded(get(crate).matrix_world @ vert.co, 4) for vert in get(crate).data.vertices}
        if drawn != wanted:
            common.fail(f"group {group} is not the {crate}")
    return [
        *proofs,
        "each group is one crate: " + ", ".join(f"{name} {len(faces)}" for name, faces in build["groups"].items()),
        "the picture has the colours of the starter's materials: " + ", ".join(f"{group} {paint['color']}" for group, paint in paints["start"].items()),
        f"two exports of {path.name} are the same {len(written)} bytes",
    ]


def reach(name):
    """How far a crate reaches along X, Y and Z."""
    points = [get(name).matrix_world @ vert.co for vert in get(name).data.vertices]
    return [rounded((min(p[axis] for p in points), max(p[axis] for p in points)), 2) for axis in range(3)]


def shown(name):
    """The numbers of the Item tab: location, rotation in degrees, scale and dimensions."""
    crate = get(name)
    turn = rounded((degrees(angle) for angle in crate.rotation_euler), 2)
    return rounded(crate.location), turn, rounded(crate.scale), rounded(crate.dimensions)


def is_flat(name):
    return abs(get(name).matrix_world.to_3x3().col[2].normalized().z) > 0.9999


def prove_facts():
    """What the lesson says about Blender, tried in this version. Returns summary lines."""
    bpy.ops.wm.read_factory_settings()
    scene = bpy.context.scene
    facts = [
        expect("moves follow the world's axes in a new file", scene.transform_orientation_slots[0].type, "GLOBAL"),
        expect("several objects are resized around the middle between them", scene.tool_settings.transform_pivot_point, "MEDIAN_POINT"),
        expect("the gray cube is selected in a new file", [obj.name for obj in bpy.context.selected_objects], ["Cube"]),
    ]
    one, half = (1.0,) * 3, (0.5,) * 3
    level = (0.0, 0.0, 30.0)

    follow(6)
    facts.append(expect("selected after step 6", [obj.name for obj in bpy.context.selected_objects], [YELLOW]))
    follow(9)
    facts.append(expect("the yellow crate after step 9 reaches", reach(YELLOW), [(-0.5, 0.5), (1.5, 2.5), (1, 2)]))
    follow(12)
    facts.append(expect("the yellow crate after step 12 reaches", reach(YELLOW), [(-0.5, 0.5), (-0.5, 0.5), (1, 2)]))
    follow(13)
    facts.append(expect("the yellow crate is flat after step 13", is_flat(YELLOW), True))
    follow(14)
    facts.append(expect("Item tab after step 14", shown(YELLOW), ((0, 0, 1), level, half, half)))
    facts.append(expect("  and the crate stands at", reach(YELLOW)[2], (1, 1.5)))
    before = [rounded(get(YELLOW).matrix_world @ vert.co) for vert in get(YELLOW).data.vertices]
    apply(scale=True)
    facts.append(expect("Item tab after step 16", shown(YELLOW), ((0, 0, 1), level, one, half)))
    after = [rounded(get(YELLOW).matrix_world @ vert.co) for vert in get(YELLOW).data.vertices]
    facts.append(expect("  and the crate looks the same", after == before, True))
    follow(19)
    facts.append(expect("the red crate after step 19 stands at", rounded(get(RED).location), (0, -1.6, 0)))
    follow(LAST_STEP)
    facts.append(expect("the red crate after step 20 ends at Y", reach(RED)[1][1], -1))
    facts.append(expect("  and the blue crate starts at Y", reach(BLUE)[1][0], -0.5))

    # Step 16, why Scale should be 1: how much is cut off an edge by a bevel of 0.02 m, with and without the scale applied.
    for applied, wanted in ((False, 0.01), (True, 0.02)):
        build_starter()
        click(YELLOW)
        press_s(0.5)
        if applied:
            apply(scale=True)
        crate = get(YELLOW)
        right = max(vert.co.x for vert in crate.data.vertices)
        top = max(vert.co.z for vert in crate.data.vertices)
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="DESELECT")
        bpy.ops.mesh.select_mode(type="EDGE")
        bm = bmesh.from_edit_mesh(crate.data)
        next(e for e in bm.edges if all(v.co.x == right and v.co.z == top for v in e.verts)).select_set(True)
        bpy.ops.mesh.bevel(offset=0.02, affect="EDGES")
        bpy.ops.object.mode_set(mode="OBJECT")
        left_over = max(vert.co.x for vert in crate.data.vertices if vert.co.z == top)
        cut = round((right - left_over) * crate.scale.x, 3)
        facts.append(expect(f"a bevel of 0.02 m, scale {'applied' if applied else 'not applied'}, cuts off", cut, wanted))

    build_starter()
    click(YELLOW)
    press_g(1)
    facts.append(expect("G, 1 without an axis key moves the crate to", rounded(get(YELLOW).location), (1, 2, 0)))
    build_starter()
    click(YELLOW)
    press_r(30)
    facts.append(expect("the crate is flat after R, 30 without Z", is_flat(YELLOW), False))
    build_starter()
    click(YELLOW)
    press_s(0.5)
    press_s(0.5)
    facts.append(expect("S, 0.5 twice makes it", rounded(get(YELLOW).dimensions), (0.25,) * 3))
    for what, options in (("Location", {"location": True}), ("All Transforms", dict.fromkeys(("location", "rotation", "scale"), True))):
        follow(14)
        apply(**options)
        facts.append(expect(f"the origin after Ctrl + A > {what}", rounded(get(YELLOW).location), (0, 0, 0)))
    for what, options in (("Scale", {"scale": True}), ("Rotation", {"rotation": True}), ("Rotation & Scale", {"rotation": True, "scale": True})):
        follow(14)
        apply(**options)
        facts.append(expect(f"the origin after Ctrl + A > {what}", rounded(get(YELLOW).location), (0, 0, 1)))
    build_starter()
    bpy.ops.object.select_all(action="DESELECT")
    facts.append(expect("G with nothing selected can start", bpy.ops.transform.translate.poll() and press_g(1), {"CANCELLED"}))
    return facts


def prove_keys():
    """The keys the lesson names, read from the keymap that this Blender builds. Returns summary lines."""
    path = Path(bpy.utils.resource_path("LOCAL")) / "scripts/presets/keyconfig/keymap_data/blender_default.py"
    keymap = bpy.utils.execfile(str(path))
    # Blender's own defaults, which select with the left button.
    found = {name: data["items"] for name, _where, data in keymap.generate_keymaps(keymap.Params(select_mouse="LEFT"))}

    def bound(where, operator, key, value="PRESS", properties=(), **held):
        event = {"type": key, "value": value, **held}
        for name, pressed, options, *_rest in found[where]:
            pressed = {k: v for k, v in pressed.items() if k not in ("repeat", "any")}
            if (name, pressed, dict((options or {}).get("properties", ()))) == (operator, event, dict(properties)):
                return True
        return False

    object_mode, modal, view = "Object Mode", "Transform Modal Map", "3D View"
    wanted = [
        ("Delete deletes without asking", object_mode, "object.delete", "DEL", "PRESS", (("use_global", False), ("confirm", False)), {}),
        ("N opens and closes the sidebar", "3D View Generic", "wm.context_toggle", "N", "PRESS", (("data_path", "space_data.show_region_ui"),), {}),
        ("T opens and closes the toolbar", "3D View Generic", "wm.context_toggle", "T", "PRESS", (("data_path", "space_data.show_region_toolbar"),), {}),
        ("Numpad . frames the selection", view, "view3d.view_selected", "NUMPAD_PERIOD", "PRESS", (), {}),
        ("the middle mouse button turns the view", view, "view3d.rotate", "MIDDLEMOUSE", "PRESS", (), {}),
        ("G moves", object_mode, "transform.translate", "G", "PRESS", (), {}),
        ("R rotates", object_mode, "transform.rotate", "R", "PRESS", (), {}),
        ("S scales", object_mode, "transform.resize", "S", "PRESS", (), {}),
        ("X keeps a move to X", modal, "AXIS_X", "X", "PRESS", (), {}),
        ("Y keeps a move to Y", modal, "AXIS_Y", "Y", "PRESS", (), {}),
        ("Z keeps a move to Z", modal, "AXIS_Z", "Z", "PRESS", (), {}),
        ("Enter keeps a move", modal, "CONFIRM", "RET", "PRESS", (), {}),
        ("a left click keeps a move", modal, "CONFIRM", "LEFTMOUSE", "PRESS", (), {}),
        ("Esc cancels a move", modal, "CANCEL", "ESC", "PRESS", (), {}),
        ("a right click cancels a move", modal, "CANCEL", "RIGHTMOUSE", "PRESS", (), {}),
        ("Ctrl + A opens the Apply menu", object_mode, "wm.call_menu", "A", "PRESS", (("name", "VIEW3D_MT_object_apply"),), {"ctrl": True}),
        ("Ctrl + Z takes back", "Screen", "ed.undo", "Z", "PRESS", (), {"ctrl": True}),
        ("with the Move tool, a pull beside the arrows moves freely", "3D View Tool: Move", "transform.translate", "LEFTMOUSE", "CLICK_DRAG", (("release_confirm", True),), {}),
    ]
    for what, where, operator, key, value, properties, held in wanted:
        if not bound(where, operator, key, value, properties, **held):
            common.fail(f"the keymap does not have: {what}")
    if any(name == "transform.translate" for name, *_rest in found["3D View Tool: Select Box"]):
        common.fail("with Select Box, a pull should select and not move")
    return [f"keymap of this Blender: {len(wanted)} keys of the lesson are in it"]


def prove_screen():
    """The names, the menus, the toolbar and the first view that the lesson describes. Returns summary lines."""
    import inspect

    from bl_ui import space_topbar, space_view3d
    from bl_ui.space_toolsystem_toolbar import VIEW3D_PT_tools_active

    bpy.ops.wm.read_factory_settings()

    def source(menu):
        return inspect.getsource(menu)

    def after(text, *parts):
        """The parts must come in this order."""
        place = -1
        for part in parts:
            place = text.find(part, place + 1)
            if place < 0:
                common.fail(f"the menu does not have {part} in the order {parts}")

    proofs = []
    names = {
        "transform.translate": "Move",
        "transform.rotate": "Rotate",
        "view3d.view_all": "Frame All",
        "ed.undo": "Undo",
    }
    for operator, name in names.items():
        module, function = operator.split(".")
        expect(f"the name of {operator}", getattr(getattr(bpy.ops, module), function).get_rna_type().name, name)
    transform = source(space_view3d.VIEW3D_MT_transform_base)
    after(transform, '"transform.translate"', '"transform.rotate"', '"transform.resize", text="Scale"')
    whole = source(space_view3d.VIEW3D_MT_object)
    after(whole, '"VIEW3D_MT_transform_object"', '"VIEW3D_MT_object_apply"', '"object.delete", text="Delete"')
    expect("the name of the Transform menu", space_view3d.VIEW3D_MT_transform_base.bl_label, "Transform")
    expect("the name of the Apply menu", space_view3d.VIEW3D_MT_object_apply.bl_label, "Apply")
    apply_menu = source(space_view3d.VIEW3D_MT_object_apply)
    after(apply_menu, 'text="Location"', 'text="Rotation"', 'text="Scale"', 'text="All Transforms"', 'text="Rotation & Scale"')
    view_menu = source(space_view3d.VIEW3D_MT_view)
    after(view_menu, '"show_region_toolbar"', '"show_region_ui"', 'text="Frame Selected"', '"view3d.view_all"')
    space = bpy.types.SpaceView3D.bl_rna.properties
    expect("the name of show_region_ui", space["show_region_ui"].name, "Sidebar")
    after(source(space_topbar.TOPBAR_MT_file_new), '"wm.read_homefile", text="General"')
    after(source(space_topbar.TOPBAR_MT_edit), '"ed.undo"')
    expect("the name of the Edit menu", space_topbar.TOPBAR_MT_edit.bl_label, "Edit")
    proofs.append("menus: Edit > Undo, Object > Delete, Transform > Move, Rotate and Scale, Apply > Scale, View > Sidebar, Frame Selected and Frame All, File > New > General")
    proofs.append(expect("the names in the Item tab", [bpy.types.Object.bl_rna.properties[key].name for key in ("location", "scale", "dimensions")], ["Location", "Scale", "Dimensions"]))

    def label(item):
        # One tool has a label. A button that holds several is a tuple of them.
        return item.label if hasattr(item, "label") else [tool.label for tool in item]

    tools = [label(item) for item in VIEW3D_PT_tools_active.tools_from_context(bpy.context, mode="OBJECT") if item is not None]
    proofs.append(expect("the first buttons of the toolbar", [tool if isinstance(tool, str) else tool[:2] for tool in tools[:5]], [["Tweak", "Select Box"], "Cursor", "Move", "Rotate", ["Scale", "Scale Cage"]]))

    units = bpy.context.scene.unit_settings
    proofs.append(expect("a new file measures in", (units.system, units.length_unit, units.system_rotation), ("METRIC", "METERS", "DEGREES")))
    theme = bpy.context.preferences.themes[0].view_3d
    lighter = sum(theme.object_active) > sum(theme.object_selected)
    proofs.append(expect("the line around the crate that was added last is lighter", lighter, True))

    area = next(area for area in bpy.data.screens["Layout"].areas if area.type == "VIEW_3D")
    view = area.spaces.active
    proofs.append(expect("a new file shows the toolbar, and the sidebar", (view.show_region_toolbar, view.show_region_ui), (True, False)))
    overlay = view.overlay
    proofs.append(expect("it shows the red and the green line, and the origins", (overlay.show_axis_x, overlay.show_axis_y, overlay.show_object_origins), (True, True, True)))
    # Where the crates are in Blender's first view: to the right is positive, and further away is larger.
    seen = {name: view.region_3d.view_matrix @ Vector((*START[name][:2], 0.5)) for name in CRATES}
    order = sorted(CRATES, key=lambda name: seen[name].x)
    proofs.append(expect("the crates in the first view, from left to right", order, [RED, BLUE, YELLOW]))
    proofs.append(expect("  and from near to far", sorted(CRATES, key=lambda name: -seen[name].z), [RED, BLUE, YELLOW]))
    return proofs


def load_starter(path):
    """What Load starter file does: the objects of the file, added to this scene and selected."""
    with bpy.data.libraries.load(str(path), link=False) as (source, target):
        target.objects = source.objects
    bpy.ops.object.select_all(action="DESELECT")
    for obj in target.objects:
        bpy.context.collection.objects.link(obj)
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
    bpy.context.view_layer.update()


def new_file_with(starter):
    bpy.ops.wm.read_factory_settings()
    bpy.data.objects.remove(bpy.data.objects["Cube"])
    load_starter(starter)


def prove_colours():
    """The crates of the loaded starter file are blue, red and yellow in a new file's 3D viewport. Returns summary lines.

    A new file shows Solid shading with the colour of the material, which is Viewport Display > Color, and Material
    Preview shows Base Color. Both must be the crate's colour. Background mode has no picture to look at.
    """
    # Layout is the workspace a new file opens in.
    areas = [area for area in bpy.data.screens["Layout"].areas if area.type == "VIEW_3D"]
    if not areas:
        common.fail("a new file has no 3D viewport to read the shading from")
    shading = areas[0].spaces[0].shading
    proofs = [expect("a new file's 3D viewport shows", (shading.type, shading.color_type), ("SOLID", "MATERIAL"))]
    seen = {}
    for name in CRATES:
        slots = get(name).material_slots
        if len(slots) != 1 or slots[0].material is None:
            common.fail(f"the {name} of the starter file needs exactly one material")
        material = slots[0].material
        if {face.material_index for face in get(name).data.polygons} != {0}:
            common.fail(f"not every face of the {name} has its material")
        solid = rounded(material.diffuse_color, 4)
        base = rounded(material.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value, 4)
        if solid != rounded(COLORS[name], 4) or base != solid:
            common.fail(f"the {name} is {solid} in Solid view and {base} in Material Preview, expected {COLORS[name]} in both")
        seen[name] = common.hex_of(material.diffuse_color)
    if len(set(seen.values())) != len(CRATES):
        common.fail(f"the crates need three different colours, found {seen}")
    return [*proofs, "in Solid view and in Material Preview: " + ", ".join(f"{name} {color}" for name, color in seen.items())]


def prove_starter(starter):
    """What steps 1 to 4 say about the starter file, in Blender's own new file. Returns summary lines."""
    new_file_with(starter)
    one = (1.0,) * 3
    return [
        *prove_colours(),
        expect("selected after Load starter file", sorted(obj.name for obj in bpy.context.selected_objects), sorted(CRATES)),
        expect("  and the active one, with the lighter line", bpy.context.view_layer.objects.active.name, BLUE),
        *(
            expect(f"Item tab of the {name}", shown(name), (rounded(START[name]), (0, 0, 0), one, one))
            for name in CRATES
        ),
    ]


def prove_selection(lesson, starter):
    """Every step and action outlines the crates that are selected in Blender then. Returns summary lines."""
    for number, step in enumerate(lesson["steps"], 1):
        if number < 4:
            common.reset_scene()  # the crates are loaded in step 4
        elif number < 6:
            new_file_with(starter)  # which crate is active depends on the file
        elif step["model"] == "loose":
            loose()
        else:
            follow(number)
        common.assert_objects_selected(step, GROUPS, f"step {number}")
    actions = 0
    for hotspot in lesson["hotspots"]:
        # An action that gives no selection keeps the one before it. The first starts with none.
        shown, model = {}, "start"
        clicked = RED if hotspot["id"] == "beside" else YELLOW
        for number, action in enumerate(hotspot.get("make", []), 1):
            if "select" in action:
                shown = {key: action[key] for key in ("select", "active") if key in action}
            model = action.get("model", model)
            if model == "start":
                # The shape of the starter file, after the click that every part begins with.
                build_starter()
                click(clicked)
            else:
                MODELS[model]()
            common.assert_objects_selected(shown, GROUPS, f"action {number} of {hotspot['id']}")
            actions += 1
    return [f"{len(lesson['steps'])} steps and {actions} actions select what is selected in Blender"]


def prove_texts(lesson, build):
    """Types what the texts say, one step after the other, and compares each picture. Returns a summary line."""
    build_starter()
    replay = Replay(lesson, build)
    replay.step(6, lambda: click(YELLOW))
    # A window stores these moments by itself.
    bpy.ops.ed.undo_push(message="Click")
    replay.step(9)
    bpy.ops.ed.undo_push(message="Lift")
    replay.step(10, bpy.ops.ed.undo)
    expect("Ctrl + Z leaves selected", [obj.name for obj in bpy.context.selected_objects], [YELLOW])
    # In step 12 the top of the blue crate and the underside of the yellow one lie in one place.
    replay.step(11).step(12, doubled=True).step(13).step(14)
    replay.step(16, lambda: apply(scale=True)).step(17, lambda: click(RED)).step(19, lambda: press_g(PULLED, "Y"))
    typed = float(re.search(r"Location Y .*?Type (-?[\d.]+\d)", replay.steps["s20"]["text"])[1])
    replay.step(20, lambda: item_tab(RED, location=(None, typed, None)))
    return replay.line()


def passes(lesson, what):
    passed, total = common.summarize(common.assert_checks(lesson, expect_failed=[]))
    return f"{what}: {passed}/{total} checks pass"


def only_failures(lesson, what, details):
    """The scene must fail exactly the checks in `details`: (rule, crate) to the message."""
    results = common.run_checks(bpy.context, lesson)
    found = {
        (check["rule"], check["name"]): result["detail"]
        for check, result in zip(lesson["checks"], results, strict=True)
        if not result["ok"]
    }
    if found != details:
        common.fail(f"{what} fails\n  {found}\nexpected\n  {details}")
    if not all(result["hint"] for result in results if not result["ok"]):
        common.fail(f"{what} fails a check without a hint")
    passed, total = common.summarize(results)
    failed = "; ".join(f"{name} {rule}: {detail}" for (rule, name), detail in details.items())
    return f"{what}: {passed}/{total} checks pass, fails {failed}"


# The messages of the checks.
NEEDS = {RED: 1.5, BLUE: 1.0, YELLOW: 0.5}


def size_of(name, size, needs=None):
    needs = needs or NEEDS[name]
    return {
        ("box_size", name): f'"{name}" is {size:.2f} by {size:.2f} m and {size:.2f} m high, '
        f"needs {needs:.2f} by {needs:.2f} m and {needs:.2f} m high"
    }


def scale_of(name, *scale):
    x, y, z = scale if len(scale) == 3 else scale * 3
    return {("scale_applied", name): f"Scale is ({x:.3f}, {y:.3f}, {z:.3f}). Apply it with Ctrl + A > Scale"}


def off(*problems):
    return {("stands_on", BLUE): f'"{BLUE}" does not stand on the middle of "{RED}": {" and ".join(problems)}'}


def too_low(gap):
    return f'its underside is {gap:.2f} m below the top of "{RED}"'


def too_high(gap):
    return f'its underside is {gap:.2f} m above the top of "{RED}"'


def aside(gap):
    return f'its middle is {gap:.2f} m to the side of the middle of "{RED}"'


def turn_of(angle):
    return {("turned_from", BLUE): f'The sides of "{BLUE}" are turned {angle} degrees from those of "{RED}", needs 45'}


STRAIGHT = {("turned_from", BLUE): f'The sides of "{BLUE}" run the same way as those of "{RED}", needs a turn of 45 degrees'}


def not_flat(angle):
    return {
        ("stands_beside", YELLOW): f'The sides of "{YELLOW}" are turned {angle} degrees from those of "{RED}", '
        "so it can't stand flat against one of them"
    }


CORNER = {("stands_beside", YELLOW): f'"{YELLOW}" stands past a corner of "{RED}" and not in front of one of its sides'}


def gap_of(gap):
    return {("stands_beside", YELLOW): f'There is a gap of {gap:.2f} m between "{YELLOW}" and "{RED}"'}


def into(depth):
    return {("stands_beside", YELLOW): f'"{YELLOW}" goes {depth:.2f} m into "{RED}"'}


def level_of(gap):
    level = "higher" if gap > 0 else "lower"
    return {("stands_beside", YELLOW): f'The underside of "{YELLOW}" is {abs(gap):.2f} m {level} than that of "{RED}"'}


def tilted(rule, name, who):
    return {(rule, name): f'"{who}" is tilted, so it does not stand flat'}


def in_order(*steps):
    """One function that does several things."""

    def work():
        for step in steps:
            step()

    return work


# What the hints of the checks say, done literally in the Item tab.


def hint_size(name):
    item_tab(name, rotation=(0, 0, None))
    item_tab(name, dimensions=(NEEDS[name],) * 3)
    apply(scale=True)


def hint_stands_on():
    hint_size(RED)
    hint_size(BLUE)
    x, y, z = get(RED).location
    item_tab(BLUE, location=(x, y, z + 1.5))


def hint_turned():
    item_tab(RED, rotation=(0, 0, 0))
    item_tab(BLUE, rotation=(0, 0, 45))


def hint_beside():
    for name in (RED, YELLOW):
        hint_size(name)
        item_tab(name, rotation=(0, 0, 0))
    x, y, z = get(RED).location
    item_tab(YELLOW, location=(x + 1, y, z))


def follow_hints(lesson, what):
    """Do what the hint of each failed check says, from the first to the last, until every check passes."""
    todo = {
        "box_size": hint_size,
        "stands_on": lambda _name: hint_stands_on(),
        "turned_from": lambda _name: hint_turned(),
        "stands_beside": lambda _name: hint_beside(),
        "scale_applied": lambda name: (click(name), apply(scale=True)),
    }
    for rounds in range(1, 13):
        results = common.run_checks(bpy.context, lesson)
        failed = next((check for check, result in zip(lesson["checks"], results) if not result["ok"]), None)
        if failed is None:
            return rounds - 1
        todo[failed["rule"]](failed["name"])
    common.fail(f"{what}: the hints don't lead to a pile that passes, {failed['rule']} of {failed['name']} still fails")


def wrong_piles():
    """What a beginner gets wrong: a description, how to build it, and the messages."""

    def work(name, *steps):
        return lambda: (click(name), [step() for step in steps])

    def g(amount, axis="X"):
        return lambda: press_g(amount, axis)

    def r(angle, axis=None):
        return lambda: press_r(angle, axis)

    def s(factor):
        return lambda: press_s(factor)

    def scale_only():
        apply(scale=True)

    all_in_one = in_order(build_starter, s(1.5))  # nothing was clicked, so all three are selected
    untouched = {
        **size_of(RED, 1), **size_of(YELLOW, 1), **off(too_low(1), aside(2)), **STRAIGHT, **gap_of(3),
    }
    blue_place = in_order(g(1.5, "Z"), g(-2, "Y"))
    blue_done = in_order(blue_place, r(45, "Z"))
    return [
        ("starter crates that were not touched", {"red": None, "blue": None, "yellow": None}, untouched),
        # Resizing
        ("red crate not resized", {"red": None}, {**size_of(RED, 1), **off(too_high(0.5)), **gap_of(0.25)}),
        ("scale of the red crate not applied", {"red": work(RED, s(1.5))}, scale_of(RED, 1.5)),
        ("S, 1.5 twice", {"red": work(RED, s(1.5), s(1.5), scale_only)}, {**size_of(RED, 2.25), **off(too_low(0.75)), **into(0.375 + 1e-9)}),
        ("15 typed instead of 1.5", {"red": work(RED, s(15), scale_only)}, {**size_of(RED, 15), **off(too_low(13.5)), **into(6.75)}),
        (
            "red crate resized upward only",
            {"red": lambda: (click(RED), press_s(1.5, "Z"), scale_only())},
            {
                ("box_size", RED): f'"{RED}" is 1.00 by 1.00 m and 1.50 m high, needs 1.50 by 1.50 m and 1.50 m high',
                **gap_of(0.25),
            },
        ),
        (
            "yellow crate not resized",
            {"yellow": work(YELLOW, g(-4, "Y"), g(1))},
            {**size_of(YELLOW, 1), **into(0.25)},
        ),
        (
            "scale of the yellow crate not applied",
            {"yellow": work(YELLOW, s(0.5), g(-4, "Y"), g(1))},
            scale_of(YELLOW, 0.5),
        ),
        ("blue crate resized too", {"blue": work(BLUE, s(1.5), scale_only, blue_done)}, size_of(BLUE, 1.5)),
        (
            "all three resized at once",
            {"red": all_in_one, "blue": None, "yellow": None},
            {
                **size_of(BLUE, 1.5), **size_of(YELLOW, 1.5), **off(too_low(1.5), aside(3)), **STRAIGHT, **gap_of(4.5),
                **scale_of(RED, 1.5), **scale_of(BLUE, 1.5), **scale_of(YELLOW, 1.5),
            },
        ),
        # Moving
        ("blue crate lifted by 1 m, as in the steps", {"blue": work(BLUE, g(1, "Z"), g(-2, "Y"), r(45, "Z"))}, off(too_low(0.5))),
        ("blue crate not lifted", {"blue": work(BLUE, g(-2, "Y"), r(45, "Z"))}, off(too_low(1.5))),
        ("blue crate only lifted", {"blue": work(BLUE, g(1.5, "Z"), r(45, "Z"))}, off(aside(2))),
        ("Z left out", {"blue": work(BLUE, g(1.5), g(-2, "Y"), r(45, "Z"))}, off(too_low(1.5), aside(1.5))),
        ("minus sign left out", {"blue": work(BLUE, g(1.5, "Z"), g(2, "Y"), r(45, "Z"))}, off(aside(4))),
        ("blue crate too far to one side", {"blue": work(BLUE, g(1.5, "Z"), g(-2.3, "Y"), r(45, "Z"))}, off(aside(0.3))),
        ("yellow crate not moved", {"yellow": work(YELLOW, s(0.5), scale_only)}, gap_of(3)),
        ("yellow crate beside the line of the red one", {"yellow": lambda: do_yellow((-2, "Y"), (1, "X"))}, CORNER),
        ("yellow crate still apart", {"yellow": lambda: do_yellow((-4, "Y"), (1.2, "X"))}, gap_of(0.2)),
        ("yellow crate too close", {"yellow": lambda: do_yellow((-4, "Y"), (0.8, "X"))}, into(0.2)),
        ("yellow crate inside the red one", {"yellow": lambda: do_yellow((-4, "Y"))}, into(1)),
        ("yellow crate at a corner", {"yellow": lambda: do_yellow((-3, "Y"), (1, "X"))}, CORNER),
        ("yellow crate lifted", {"yellow": lambda: do_yellow((-4, "Y"), (1, "X"), (1, "Z"))}, level_of(1)),
        ("yellow crate below the grid", {"yellow": lambda: do_yellow((-4, "Y"), (1, "X"), (-0.5, "Z"))}, level_of(-0.5)),
        # Turning
        ("blue crate not turned", {"blue": lambda: do_blue(0)}, STRAIGHT),
        ("blue crate turned 90 degrees", {"blue": lambda: do_blue(90)}, STRAIGHT),
        ("blue crate turned 30 degrees, as in the steps", {"blue": lambda: do_blue(30)}, turn_of(30)),
        ("R, 45 twice", {"blue": work(BLUE, blue_done, r(45, "Z"))}, STRAIGHT),
        (
            "Z left out when turning",
            {"blue": work(BLUE, blue_place, r(45))},
            {**tilted("stands_on", BLUE, BLUE), **tilted("turned_from", BLUE, BLUE)},
        ),
        (
            "red crate tilted",
            {"red": work(RED, s(1.5), scale_only, r(20))},
            {**tilted("stands_on", BLUE, RED), **tilted("turned_from", BLUE, RED), **tilted("stands_beside", YELLOW, RED)},
        ),
        ("yellow crate tilted", {"yellow": lambda: (do_yellow(), press_r(30))}, tilted("stands_beside", YELLOW, YELLOW)),
        (
            "wrong crate turned",
            {"blue": lambda: do_blue(0), "yellow": lambda: (do_yellow(), press_r(45, "Z"))},
            {**STRAIGHT, **not_flat(45)},
        ),
        # Only a corner of the yellow crate touches the red one.
        ("yellow crate turned 45 degrees, a corner against the red one", {"yellow": lambda: corner_touches(45)}, not_flat(45)),
        ("yellow crate turned 20 degrees, a corner against the red one", {"yellow": lambda: corner_touches(20)}, not_flat(20)),
        ("yellow crate turned 5 degrees by accident", {"yellow": lambda: corner_touches(5)}, not_flat(5)),
        (
            "red crate turned and not the blue one",
            {"red": lambda: do_red(45), "blue": lambda: do_blue(0)},
            not_flat(45),
        ),
    ]


def prove_checks(lesson, starter):
    """The pile passes, and each wrong one fails. Returns one summary line for each proof."""
    build_pile()
    proofs = [passes(lesson, "pile, made as the last hint says")]

    new_file_with(starter)
    bpy.ops.mesh.primitive_monkey_add(location=(0, -2, 1.5))  # an object that has nothing to do with it
    for work in (do_red, do_blue, do_yellow):
        work()
    proofs.append(passes(lesson, "pile from the starter file, beside a camera, a light and another mesh"))

    for what, moves in (
        ("right", [(-3, "Y")]),
        ("left", [(-5, "Y")]),
        ("back", [(-4, "Y"), (-1, "X")]),
        ("front, at the end of the side", [(-4.5, "Y"), (1, "X")]),
    ):
        build_pile(yellow=lambda moves=moves: do_yellow(*moves))
        proofs.append(passes(lesson, f"yellow crate against the {what}"))

    for angle in (-45, 135, 315):
        build_pile(blue=lambda angle=angle: do_blue(angle))
        proofs.append(passes(lesson, f"blue crate turned {angle} degrees"))

    def by_hand():
        """Pulled with the tools: a little off everywhere."""
        do_red()
        click(BLUE)
        bpy.ops.transform.translate(value=(0.02, -1.98, 1.505))
        press_r(44, "Z")
        do_yellow((-3.9, "Y"), (1.01, "X"))

    build_pile(red=by_hand, blue=None, yellow=None)
    proofs.append(passes(lesson, "pile that is a little off, as with the tools"))

    build_starter()
    item_tab(RED, dimensions=(1.5,) * 3)
    apply(scale=True)
    item_tab(BLUE, location=(0, -2, 1.5), rotation=(0, 0, 45))
    item_tab(YELLOW, location=(1, -2, 0), dimensions=(0.5,) * 3)
    apply(scale=True)
    proofs.append(passes(lesson, "pile typed in the Item tab"))

    for what, options in (("All Transforms", (True, True, True)), ("Rotation & Scale", (False, True, True))):
        build_pile()
        for name in CRATES:
            click(name)
            apply(*options)
        proofs.append(passes(lesson, f"pile with {what} applied to every crate"))

    def in_edit_mode(name, factor):
        click(name)
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.transform.resize(value=(factor,) * 3, center_override=get(name).location)

    build_pile(red=None, yellow=None)
    in_edit_mode(RED, 1.5)
    bpy.ops.object.mode_set(mode="OBJECT")
    in_edit_mode(YELLOW, 0.5)
    get(YELLOW).location = (1, -2, 0)
    bpy.context.view_layer.update()
    proofs.append(passes(lesson, "crates resized in Edit Mode, and still in Edit Mode"))
    bpy.ops.object.mode_set(mode="OBJECT")

    whole = Matrix.Translation((4, -3, 1)) @ Matrix.Rotation(0.7, 4, "Z") @ Matrix.Diagonal((-1, 1, 1, 1))
    build_pile()
    for name in CRATES:
        get(name).matrix_world = whole @ get(name).matrix_world
    bpy.context.view_layer.update()
    bpy.ops.object.select_all(action="SELECT")
    apply(scale=True)
    proofs.append(passes(lesson, "whole pile moved, turned and mirrored, with the scale applied"))

    for what, changes, details in wrong_piles():
        build_pile(**changes)
        proofs.append(only_failures(lesson, what, details))
        rounds = follow_hints(lesson, what)
        proofs.append(passes(lesson, f"  the same after following {rounds} hint{'' if rounds == 1 else 's'}"))

    # The origin is no longer under the crate, so its Location can't be copied. Then the hints say to start again.
    def origin_lost():
        click(RED)
        apply(True, True, True)
        press_s(1.5)
        apply(scale=True)

    build_pile(red=origin_lost)
    what = "All Transforms applied to the red crate before resizing it"
    proofs.append(only_failures(lesson, what, {**off(aside(1)), **CORNER}))
    if "start again in a new file" not in next(c["hint"] for c in lesson["checks"] if c["rule"] == "stands_on"):
        common.fail("the hint of stands_on does not say what to do when the origin is lost")

    build_pile()
    bpy.data.objects.remove(get(RED))
    missing = f'No object named "{RED}" in this scene'
    results = common.run_checks(bpy.context, lesson)
    found = [(result["rule"], result["detail"], bool(result["hint"])) for result in results if not result["ok"]]
    wanted = [("object_exists", missing, True)]
    wanted += [(rule, missing, False) for rule in ("box_size", "stands_on", "turned_from", "stands_beside", "scale_applied")]
    proofs.append(expect("red crate deleted fails (rule, message, has a hint)", found, wanted))

    # Copying the steps must not be enough to pass the exercise.
    follow(LAST_STEP)
    proofs.append(
        only_failures(
            lesson,
            "the pile of the steps",
            {
                **size_of(RED, 1), **off(too_low(1), aside(1.5)), **STRAIGHT,
                **level_of(1),
            },
        )
    )
    return proofs


def prove_fixes(lesson):
    """The fixes in the mistakes, done literally, must lead back to a pile that passes. Returns summary lines."""
    proofs = []

    def mended(what, before, slip, after):
        """`slip` goes wrong, Ctrl + Z takes it back, and `after` does it right."""
        build_starter()
        before()
        take_back(slip)
        after()
        proofs.append(passes(lesson, what))

    mended(
        "all three resized at once, Ctrl + Z, then one by one",
        lambda: None,
        lambda: press_s(1.5),
        in_order(do_red, do_blue, do_yellow),
    )
    mended(
        "Z left out of a move, Ctrl + Z, then with Z",
        in_order(do_red, do_yellow, lambda: click(BLUE)),
        lambda: press_g(1.5),
        lambda: (press_g(1.5, "Z"), press_g(-2, "Y"), press_r(45, "Z")),
    )
    mended(
        "minus sign left out, Ctrl + Z, then with it",
        in_order(do_red, do_yellow, lambda: click(BLUE), lambda: press_g(1.5, "Z")),
        lambda: press_g(2, "Y"),
        lambda: (press_g(-2, "Y"), press_r(45, "Z")),
    )
    mended(
        "Z left out of a turn, Ctrl + Z, then with Z",
        in_order(do_red, do_yellow, lambda: do_blue(0)),
        lambda: press_r(45),
        lambda: press_r(45, "Z"),
    )
    mended(
        "crate slid freely with the Move tool, Ctrl + Z, then along Y",
        in_order(do_red, do_yellow, lambda: click(BLUE), lambda: press_g(1.5, "Z")),
        lambda: bpy.ops.transform.translate(value=(0.4, -1.1, 0.3)),
        lambda: (press_g(-2, "Y"), press_r(45, "Z")),
    )
    mended(
        "S, 1.5 twice, Ctrl + Z, then the scale applied",
        in_order(do_blue, do_yellow, lambda: click(RED), lambda: press_s(1.5)),
        lambda: press_s(1.5),
        lambda: apply(scale=True),
    )
    mended(
        "All Transforms applied, Ctrl + Z, then Scale",
        in_order(do_blue, do_yellow, lambda: click(RED), lambda: press_s(1.5)),
        lambda: apply(True, True, True),
        lambda: apply(scale=True),
    )

    build_starter()
    do_red()
    do_yellow()
    do_blue(0)
    press_r(45)
    item_tab(BLUE, rotation=(0, 0, None))
    proofs.append(expect("a tilted crate is flat after 0 for X and Y under Rotation", is_flat(BLUE), True))
    return proofs


def time_checks(lesson):
    """How long the checks take when every crate has many faces. Returns a summary line."""
    build_pile()
    for name in CRATES:
        bm = bmesh.new()
        bm.from_mesh(get(name).data)
        bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=30, use_grid_fill=True)
        bm.to_mesh(get(name).data)
        bm.free()
    bpy.context.view_layer.update()
    faces = sum(len(get(name).data.polygons) for name in CRATES)
    start = time.perf_counter()
    line = passes(lesson, f"pile with {faces} faces")
    seconds = time.perf_counter() - start
    if seconds > 5:
        common.fail(f"the checks took {seconds:.2f} s on {faces} faces")
    print(f"  the checks took {seconds:.2f} s on {faces} faces")
    return line


def check_hotspots(lesson):
    """Returns how many hotspots each shape in the steps and the goal has."""
    named = common.lesson_models(lesson) | {lesson["exerciseModel"]}
    named |= {action["model"] for part in lesson["hotspots"] for action in part.get("make", []) if "model" in action}
    if named != set(MODELS):
        common.fail(f"the lesson names the shapes {sorted(named)}, and {sorted(MODELS)} are built")
    counts = {}
    for model in sorted(common.lesson_models(lesson)):
        MODELS[model]()
        obj = bpy.data.objects.new("Crates", merged()[0])
        bpy.context.scene.collection.objects.link(obj)
        bpy.context.view_layer.update()
        counts[model] = common.assert_hotspots_on_surface(lesson, model, obj, max_distance=0.001)
    return counts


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
        *prove_keys(),
        *prove_screen(),
        *prove_facts(),
        *prove_starter(starter),
        *prove_selection(lesson, starter),
        prove_texts(lesson, json.loads(build_file.read_text(encoding="utf-8"))),
        *prove_checks(lesson, starter),
        *prove_fixes(lesson),
        time_checks(lesson),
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
