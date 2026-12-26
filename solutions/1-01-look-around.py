"""Builds the house and the boxes of lesson 1-01, proves what the lesson says about looking around and exports its shapes.

This lesson changes the view and the selection, and nothing in the scene. Blender has a 3D viewport
also without a window, and its view operators run there. So every view in this script is made by the
operator behind the key or the menu entry that the lesson names. A click needs a window, so `click`
selects the object directly. Dragging the gizmo and the mouse wheel can't be run here either.

Run it with `node scripts/run-blender.mjs solutions/1-01-look-around.py`, then `node scripts/sync-lessons.mjs`.
"""

import inspect
import json
import sys
import tempfile
import time
from contextlib import contextmanager
from math import radians
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))

import common  # noqa: E402
from blearn import rules  # noqa: E402

LESSON_ID = "1-01-look-around"
ASSETS = common.repo_root() / "lessons" / "assets" / LESSON_ID
MAX_BUILD_BYTES = 60_000

HOUSE, BOX_A, BOX_B, BOX_C, BOX_D = "House", "Box A", "Box B", "Box C", "Box D"
GROUPS = {"house": HOUSE, "box_a": BOX_A, "box_b": BOX_B, "box_c": BOX_C, "box_d": BOX_D}
# Where the middle of each box is on the ground. Box A stands in front of the door, and box D behind the house.
BOXES = {BOX_A: (-0.45, -2.0), BOX_B: (2.2, 0.0), BOX_C: (-2.2, 0.4), BOX_D: (0.4, 2.0)}
BOX_SIZE = 0.6
MARKED = BOX_D  # the box with the cross, on the side that looks away from the house
# Linear RGBA: what Solid shading shows.
COLORS = {
    "Wall": (0.80, 0.72, 0.55, 1.0),
    "Roof": (0.45, 0.08, 0.05, 1.0),
    "Door": (0.16, 0.07, 0.03, 1.0),
    "Window": (0.25, 0.55, 0.85, 1.0),
    "Chimney": (0.30, 0.27, 0.25, 1.0),
    "Wood": (0.48, 0.30, 0.13, 1.0),
    "Cross": (0.95, 0.95, 0.95, 1.0),
}
LAST_STEP = 26
LOAD_STEP = 11  # until then the scene has the gray cube of a new file, and from the step before nothing
# The steps after which Blender looks straight at a side, and the view the picture has there.
SIDE_STEPS = {17: "front", 18: "right", 19: "top", 20: "right"}


def expect(what, found, wanted):
    if found != wanted:
        common.fail(f"{what}: found {found}, expected {wanted}")
    return f"{what}: {found}"


def rounded(values, digits=3):
    return tuple(round(value, digits) + 0.0 for value in values)


# The models.


def block(low, high):
    """The corners and the six faces of a box, each face seen from outside."""
    (x0, y0, z0), (x1, y1, z1) = low, high
    points = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
    faces = [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    return points, faces


def roof():
    """A roof with its ridge along X, so it is a slope from the front and a triangle from the side."""
    x, y, low, high = 1.35, 1.05, 1.4, 2.3
    points = [(-x, -y, low), (x, -y, low), (x, y, low), (-x, y, low), (-x, 0, high), (x, 0, high)]
    faces = [(3, 2, 1, 0), (0, 1, 5, 4), (2, 3, 4, 5), (1, 2, 5), (3, 0, 4)]
    return points, faces


def material(name):
    made = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    shader = made.node_tree.nodes["Principled BSDF"]
    shader.inputs["Base Color"].default_value = COLORS[name]
    shader.inputs["Roughness"].default_value = 0.7
    made.diffuse_color = COLORS[name]
    return made


def add_object(name, parts, location=(0, 0, 0)):
    """A mesh object made of `parts`: (points, faces, material name) each. Its origin is on the ground."""
    points, faces, slots, used = [], [], [], []
    for part_points, part_faces, paint in parts:
        first = len(points)
        points += part_points
        faces += [tuple(first + vertex for vertex in face) for face in part_faces]
        if paint not in used:
            used.append(paint)
        slots += [used.index(paint)] * len(part_faces)
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(points, [], faces)
    if mesh.validate(verbose=True):
        common.fail(f"the mesh of {name} is not valid")
    for paint in used:
        mesh.materials.append(material(paint))
    mesh.polygons.foreach_set("material_index", slots)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    obj.location = location
    bpy.context.scene.collection.objects.link(obj)
    return obj


def cross_parts():
    """Two white bars on the back of a box, in the box's own coordinates. They stand 4 cm out of it."""
    half = BOX_SIZE / 2
    return [
        (*block((-0.2, half - 0.05, 0.24), (0.2, half + 0.04, 0.36)), "Cross"),
        (*block((-0.06, half - 0.05, 0.1), (0.06, half + 0.04, 0.5)), "Cross"),
    ]


def add_yard(cross=True):
    """The house and the four boxes, added to the scene and all selected, as Load starter file leaves them."""
    half = BOX_SIZE / 2
    house = add_object(
        HOUSE,
        [
            (*block((-1.2, -0.9, 0), (1.2, 0.9, 1.4)), "Wall"),
            (*roof(), "Roof"),
            (*block((-0.75, -0.96, 0), (-0.15, -0.8, 1.05)), "Door"),  # on the front, which is -Y
            (*block((1.1, -0.4, 0.55), (1.26, 0.4, 1.1)), "Window"),  # on the right side, which is +X
            (*block((0.5, 0.3, 1.6), (0.9, 0.7, 2.6)), "Chimney"),
        ],
    )
    boxes = []
    for name, (x, y) in BOXES.items():
        parts = [(*block((-half, -half, 0), (half, half, BOX_SIZE)), "Wood")]
        if cross and name == MARKED:
            parts += cross_parts()
        boxes.append(add_object(name, parts, (x, y, 0)))
    yard = [*boxes, house]
    for obj in yard:
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
    bpy.context.view_layer.update()
    return yard


def build_yard(cross=True):
    """A scene that holds only the house and the boxes."""
    common.reset_scene()
    return add_yard(cross)


def get(name):
    return bpy.data.objects[name]


# The 3D viewport, which Blender also has without a window.


def view_area():
    window = bpy.context.window_manager.windows[0]
    return window, next(area for area in window.screen.areas if area.type == "VIEW_3D")


@contextmanager
def in_viewport(region_type="WINDOW"):
    """The context of the 3D viewport: of its picture, or with "UI" of its sidebar, where the Blearn tab is."""
    window, area = view_area()
    region = next(region for region in area.regions if region.type == region_type)
    with bpy.context.temp_override(window=window, area=area, region=region):
        yield


def space():
    return view_area()[1].spaces.active


def view():
    return space().region_3d


def eye():
    """The direction from what the view looks at to the eye."""
    return view().view_rotation @ Vector((0, 0, 1))


def press(operator, **options):
    """A key or a menu entry that changes the view. Smooth View is off, so the view is there at once."""
    bpy.context.preferences.view.smooth_view = 0
    with in_viewport():
        result = getattr(bpy.ops.view3d, operator)(**options)
    if result != {"FINISHED"}:
        common.fail(f"view3d.{operator} gave {result}")


def viewpoint(side):
    """View > Viewpoint > Front and the others, which are Numpad 1, 3 and 7, and with Ctrl their opposites."""
    press("view_axis", type=side.upper())


def frame_selected():
    press("view_selected")


def frame_all():
    press("view_all", center=False)


def orbit(degrees=20.0, direction="ORBITLEFT"):
    press("view_orbit", type=direction, angle=radians(degrees))


def click(*names):
    """A click on an object, or Shift + Click on each one after the first. No name is a click on an empty place."""
    bpy.ops.object.select_all(action="DESELECT")
    for name in names:
        get(name).select_set(True)
        bpy.context.view_layer.objects.active = get(name)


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


def follow(last, starter):
    """The lesson's steps 1 to `last`, in the file that Blender starts with."""
    bpy.ops.wm.read_factory_settings()
    if last >= LOAD_STEP - 1:
        expect("the cube is selected before Delete", [obj.name for obj in bpy.context.selected_objects], ["Cube"])
        bpy.ops.object.delete(use_global=False, confirm=False)
        expect("mesh objects after Delete", [obj.name for obj in bpy.context.scene.objects if obj.type == "MESH"], [])
    if last >= LOAD_STEP:
        load_starter(starter)
    if last >= 12:
        frame_selected()
    # Steps 13 to 16 orbit, zoom and pan by hand, which leaves the view at an angle.
    if last >= 13:
        orbit(35)
    for step, side in SIDE_STEPS.items():
        # The click on the red ball of the gizmo in step 20 is the same operator as Numpad 3.
        if last >= step:
            viewpoint(side)
    if last >= 21:
        # A drag can only be made in a window. Numpad 4 turns the view the same way, but only the drag
        # goes back to perspective, which the setting Auto Perspective does.
        orbit()
        view().view_perspective = "PERSP"
    if last >= 22:
        click(BOX_A)
    if last >= 23:
        frame_selected()
    if last >= 24:
        orbit(60)
    if last >= 25:
        frame_all()
    if last >= 26:
        click()


def solve(starter=None):
    """The exercise, done as the last hint says. With a starter file, in the file the steps leave behind."""
    if starter:
        follow(LAST_STEP, starter)
    viewpoint("back")
    click(MARKED)
    frame_selected()


def run_checks(lesson):
    """Check my work, pressed in the Blearn tab of the 3D viewport."""
    with in_viewport("UI"):
        return common.run_checks(bpy.context, lesson)


def passes(lesson, what):
    results = run_checks(lesson)
    passed, total = common.summarize(results)
    if passed != total:
        failed = "; ".join(f"{result['rule']}: {result['detail']}" for result in results if not result["ok"])
        common.fail(f"{what} should pass and fails {failed}")
    return f"{what}: {passed}/{total} checks pass"


def only_failures(lesson, what, details):
    """The scene must fail exactly the checks in `details`: the rule to its message. Each has a hint."""
    results = run_checks(lesson)
    found = {result["rule"]: result["detail"] for result in results if not result["ok"]}
    if found != details:
        common.fail(f"{what} fails\n  {found}\nexpected\n  {details}")
    if not all(result["hint"] for result in results if not result["ok"]):
        common.fail(f"{what} fails a check without a hint")
    passed, total = common.summarize(results)
    return f"{what}: {passed}/{total} checks pass, fails " + "; ".join(f"{rule}: {detail}" for rule, detail in details.items())


# The build that the site draws.


def merged(name="Yard"):
    """The objects of this scene as one mesh in world coordinates. Returns it and the faces of each object."""
    points, faces, groups = [], [], {}
    for group, who in GROUPS.items():
        obj = get(who)
        first, before = len(points), len(faces)
        points += [obj.matrix_world @ vert.co for vert in obj.data.vertices]
        faces += [[first + vertex for vertex in face.vertices] for face in obj.data.polygons]
        groups[group] = list(range(before, len(faces)))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(points, [], faces)
    return mesh, groups


def add_cube():
    """The gray cube of a new file, for the steps before the house is there."""
    bpy.ops.mesh.primitive_cube_add(size=2)
    return bpy.context.object


def build_shape():
    """The mesh of the site with its shapes: the `cube`, `empty` when it is deleted, and the `yard`. What is not there is folded to a point."""
    # The picture on the site has no cross: finding it in Blender is the exercise.
    build_yard(cross=False)
    feet = {group: tuple(get(who).location) for group, who in GROUPS.items()}
    yard, groups = merged()
    points = [tuple(vert.co) for vert in yard.vertices]
    faces = [tuple(face.vertices) for face in yard.polygons]
    owner = {vertex: group for group, numbers in groups.items() for number in numbers for vertex in faces[number]}
    cube = add_cube().data
    corners = [tuple(vert.co) for vert in cube.vertices]
    groups["cube"] = list(range(len(faces), len(faces) + len(cube.polygons)))
    faces += [tuple(len(points) + vertex for vertex in face.vertices) for face in cube.polygons]
    mesh = bpy.data.meshes.new("Parts")
    mesh.from_pydata([*points, *corners], [], faces)
    shapes = {
        "yard": [*points, *[(0, 0, 0)] * len(corners)],
        "cube": [*(feet[owner[vertex]] for vertex in range(len(points))), *corners],
        "empty": [*(feet[owner[vertex]] for vertex in range(len(points))), *[(0, 0, 0)] * len(corners)],
    }
    return mesh, shapes, groups


def export_shapes(path):
    """Write build.json and prove that its shapes are what Blender builds. Returns summary lines."""
    common.export_build(path, *build_shape(), objects=[*GROUPS, "cube"])
    written = path.read_bytes()
    with tempfile.TemporaryDirectory() as folder:
        again = Path(folder) / path.name
        common.export_build(again, *build_shape(), objects=[*GROUPS, "cube"])
        if again.read_bytes() != written:
            common.fail(f"{path.name} differs between two exports of the same model")
    if len(written) > MAX_BUILD_BYTES:
        common.fail(f"{path.name} is {len(written)} bytes, the limit is {MAX_BUILD_BYTES}")
    build = json.loads(written)
    bpy.ops.wm.read_factory_settings()
    proofs = [f"shape cube equals the cube of a new file: {common.assert_shape_matches(build, 'cube', get('Cube').data)} faces"]
    # That Delete leaves no mesh object is proven in `follow`.
    proofs.append(f"shape empty has nothing, as after Delete: {common.assert_shape_matches(build, 'empty', bpy.data.meshes.new('Nothing'))} faces")
    build_yard(cross=False)
    proofs.append(f"shape yard equals Blender's: {common.assert_shape_matches(build, 'yard', merged()[0])} faces")
    flat = build["shapes"]["yard"]
    for group, who in GROUPS.items():
        drawn = {tuple(flat[vertex * 3 : vertex * 3 + 3]) for face in build["groups"][group] for vertex in build["faces"][face]}
        wanted = {rounded(get(who).matrix_world @ vert.co, 4) for vert in get(who).data.vertices}
        if drawn != wanted:
            common.fail(f"group {group} is not the {who}")
    return [
        *proofs,
        "each group is one object: " + ", ".join(f"{name} {len(faces)}" for name, faces in build["groups"].items()),
        f"two exports of {path.name} are the same {len(written)} bytes",
    ]


# What the lesson says about Blender.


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

    view3d, object_mode = "3D View", "Object Mode"
    wanted = [
        ("the middle mouse button orbits", view3d, "view3d.rotate", "MIDDLEMOUSE", "PRESS", (), {}),
        ("Shift + middle mouse button pans", view3d, "view3d.move", "MIDDLEMOUSE", "PRESS", (), {"shift": True}),
        ("the wheel zooms in", view3d, "view3d.zoom", "WHEELINMOUSE", "PRESS", (("delta", 1),), {}),
        ("the wheel zooms out", view3d, "view3d.zoom", "WHEELOUTMOUSE", "PRESS", (("delta", -1),), {}),
        ("two fingers on a touchpad orbit", view3d, "view3d.rotate", "TRACKPADPAN", "ANY", (), {}),
        ("Numpad 1 is Front", view3d, "view3d.view_axis", "NUMPAD_1", "PRESS", (("type", "FRONT"),), {}),
        ("Numpad 3 is Right", view3d, "view3d.view_axis", "NUMPAD_3", "PRESS", (("type", "RIGHT"),), {}),
        ("Numpad 7 is Top", view3d, "view3d.view_axis", "NUMPAD_7", "PRESS", (("type", "TOP"),), {}),
        ("Ctrl + Numpad 1 is Back", view3d, "view3d.view_axis", "NUMPAD_1", "PRESS", (("type", "BACK"),), {"ctrl": True}),
        ("Numpad 5 switches perspective", view3d, "view3d.view_persportho", "NUMPAD_5", "PRESS", (), {}),
        ("Numpad 0 is the camera", view3d, "view3d.view_camera", "NUMPAD_0", "PRESS", (), {}),
        ("Numpad . frames the selection", view3d, "view3d.view_selected", "NUMPAD_PERIOD", "PRESS", (), {}),
        ("Home frames everything", view3d, "view3d.view_all", "HOME", "PRESS", (("center", False),), {}),
        ("a click selects, and on nothing it deselects", view3d, "view3d.select", "LEFTMOUSE", "CLICK", (("deselect_all", True),), {}),
        ("N opens and closes the sidebar", "3D View Generic", "wm.context_toggle", "N", "PRESS", (("data_path", "space_data.show_region_ui"),), {}),
        ("Delete deletes without asking", object_mode, "object.delete", "DEL", "PRESS", (("use_global", False), ("confirm", False)), {}),
        ("G moves", object_mode, "transform.translate", "G", "PRESS", (), {}),
        ("Esc cancels a move", "Transform Modal Map", "CANCEL", "ESC", "PRESS", (), {}),
        ("a right click cancels a move", "Transform Modal Map", "CANCEL", "RIGHTMOUSE", "PRESS", (), {}),
        ("Ctrl + Z takes back", "Screen", "ed.undo", "Z", "PRESS", (), {"ctrl": True}),
        ("Ctrl + Alt + Q is Quad View", "Screen", "screen.region_quadview", "Q", "PRESS", (), {"ctrl": True, "alt": True}),
    ]
    for what, where, operator, key, value, properties, held in wanted:
        if not bound(where, operator, key, value, properties, **held):
            common.fail(f"the keymap does not have: {what}")
    # The number keys above the letters are no view keys. In Object Mode they do nothing, and in Edit Mode they
    # choose what a click selects, which is why the lesson says to leave Emulate Numpad off.
    def plain(where, key):
        return [name for name, pressed, *_rest in found[where] if pressed.get("type") == key and not any(pressed.get(held) for held in ("alt", "ctrl", "shift"))]

    for key in ("ONE", "THREE", "SEVEN"):
        uses = [name for where in (view3d, "3D View Generic", object_mode, "Object Non-modal", "Window", "Screen") for name in plain(where, key)]
        if uses:
            common.fail(f"the number key {key} above the letters does {uses} in Object Mode, expected nothing")
    expect("the number keys 1, 2 and 3 above the letters in Edit Mode", [plain("Mesh", key) for key in ("ONE", "TWO", "THREE")], [["mesh.select_mode"]] * 3)
    return [f"keymap of this Blender: {len(wanted)} keys of the lesson are in it, and the number keys above the letters do nothing in Object Mode"]


def prove_screen():
    """The names, the menus and the settings that the lesson describes. Returns summary lines."""
    from bl_pkg import bl_extension_ops, bl_extension_ui
    from bl_ui import space_info, space_topbar, space_userpref, space_view3d

    bpy.ops.wm.read_factory_settings()

    def after(menu, *parts):
        """The parts must come in this order in the source of the menu."""
        text, place = inspect.getsource(menu), -1
        for part in parts:
            place = text.find(part, place + 1)
            if place < 0:
                common.fail(f"{menu.__name__} does not have {part} in the order {parts}")

    def name_of(operator):
        module, function = operator.split(".")
        return getattr(getattr(bpy.ops, module), function).get_rna_type().name

    proofs = []
    for operator, name in {
        "view3d.view_all": "Frame All",
        "view3d.view_selected": "Frame Selected",
        "screen.region_quadview": "Toggle Quad View",
    }.items():
        expect(f"the name of {operator}", name_of(operator), name)
    after(space_view3d.VIEW3D_MT_view, '"show_region_ui"', 'text="Frame Selected"', '"view3d.view_all"', 'text="Perspective/Orthographic"', '"VIEW3D_MT_view_viewpoint"', '"VIEW3D_MT_view_navigation"', '"INFO_MT_area"')
    after(space_view3d.VIEW3D_MT_view_viewpoint, 'text="Camera"', 'text="Top"', 'text="Bottom"', 'text="Front"', 'text="Back"', 'text="Right"', 'text="Left"')
    after(space_view3d.VIEW3D_MT_view_navigation, 'text="Zoom In"', 'text="Zoom Out"')
    after(space_info.INFO_MT_area, '"screen.region_quadview"')
    after(space_view3d.VIEW3D_MT_object, '"object.delete", text="Delete"')
    after(space_topbar.TOPBAR_MT_edit, '"screen.userpref_show"', 'text="Preferences..."')
    after(space_topbar.TOPBAR_MT_file_new, '"wm.read_homefile", text="General"')
    labels = [menu.bl_label for menu in (space_view3d.VIEW3D_MT_view, space_view3d.VIEW3D_MT_view_viewpoint, space_view3d.VIEW3D_MT_view_navigation, space_info.INFO_MT_area, space_topbar.TOPBAR_MT_edit)]
    expect("the names of the menus", labels, ["View", "Viewpoint", "Navigation", "Area", "Edit"])
    expect("the name of show_region_ui", bpy.types.SpaceView3D.bl_rna.properties["show_region_ui"].name, "Sidebar")
    proofs.append("menus: View > Sidebar, Frame Selected, Frame All, Perspective/Orthographic, Viewpoint > Camera, Top, Bottom, Front, Back, Right and Left, Navigation > Zoom In, Area > Toggle Quad View, Object > Delete, Edit > Preferences, File > New > General")

    # Installing the extension: Preferences > Get Extensions, and the arrow after Repositories.
    sections = {item.identifier: item.name for item in bpy.types.Preferences.bl_rna.properties["active_section"].enum_items}
    expect("the sections Get Extensions and Input of Preferences", (sections["EXTENSIONS"], sections["INPUT"]), ("Get Extensions", "Input"))
    header = inspect.getsource(bl_extension_ui)
    place = header.find('text="Repositories"')
    if place < 0 or header.find('"USERPREF_MT_extensions_settings", text="", icon=\'DOWNARROW_HLT\'', place) < 0:
        common.fail("Get Extensions does not have an arrow after Repositories")
    after(bl_extension_ui.USERPREF_MT_extensions_settings, '"extensions.package_install_files", text="Install from Disk..."')
    expect("the name of the button that installs a file", bl_extension_ops.EXTENSIONS_OT_package_install_files.bl_label, "Install from Disk")
    proofs.append("Preferences: Get Extensions has a down arrow after Repositories, with Install from Disk in it")

    inputs, shown = bpy.context.preferences.inputs, bpy.context.preferences.view
    names = bpy.types.PreferencesInput.bl_rna.properties
    proofs.append(
        expect(
            "Preferences > Input, and both are off in a new Blender",
            [(names[key].name, getattr(inputs, key)) for key in ("use_mouse_emulate_3_button", "use_emulate_numpad")],
            [("Emulate 3 Button Mouse", False), ("Emulate Numpad", False)],
        )
    )
    expect("what Emulate 3 Button Mouse says", names["use_mouse_emulate_3_button"].description, "Emulate Middle Mouse with Alt+Left Mouse")
    expect("what Emulate Numpad says", names["use_emulate_numpad"].description, "Main 1 to 0 keys act as the numpad ones (useful for laptops)")
    after(space_userpref.USERPREF_PT_input_mouse, '"use_mouse_emulate_3_button"')
    after(space_userpref.USERPREF_PT_input_keyboard, '"use_emulate_numpad"')
    expect("the panels of those two", (space_userpref.USERPREF_PT_input_mouse.bl_context, space_userpref.USERPREF_PT_input_keyboard.bl_context), ("input", "input"))

    # What a new file shows.
    objects = sorted((obj.name, obj.type) for obj in bpy.context.scene.objects)
    proofs.append(expect("a new file has", objects, [("Camera", "CAMERA"), ("Cube", "MESH"), ("Light", "LIGHT")]))
    proofs.append(expect("  and selected in it", ([obj.name for obj in bpy.context.selected_objects], bpy.context.view_layer.objects.active.name), (["Cube"], "Cube")))
    proofs.append(expect("the welcome picture shows at the start", shown.show_splash, True))
    proofs.append(
        expect(
            "the gizmo and its buttons are on (Interactive Navigation, Navigation Controls, the viewport's gizmos)",
            (shown.mini_axis_type, shown.show_navigate_ui, space().show_gizmo, space().show_gizmo_navigate),
            ("GIZMO", True, True, True),
        )
    )
    proofs.append(expect("a new file shows the sidebar, the menu of the viewport and the text at the top left", (space().show_region_ui, space().show_region_header, space().overlay.show_text), (False, True, True)))
    proofs.append(expect("the first view is in perspective, at an angle, and not split", (view().view_perspective, rules.side_seen(view().view_rotation), len(space().region_quadviews)), ("PERSP", None, 0)))
    proofs.append(expect("orbiting keeps the view upright (Turntable), and Auto Perspective is on", (inputs.view_rotate_method, inputs.use_auto_perspective), ("TURNTABLE", True)))
    expect("what Auto Perspective says", names["use_auto_perspective"].description, "Automatically switch between orthographic and perspective when changing from top/front/side views")
    theme = bpy.context.preferences.themes[0].view_3d
    proofs.append(expect("the line around the object that was added last is lighter", sum(theme.object_active) > sum(theme.object_selected), True))

    # The words of this site and of the extension that the lesson repeats.
    web = common.repo_root() / "web" / "src"
    for file, words in {
        "components/lesson/StartScreen.tsx": ["Install the extension", 'href="/extension"'],
        "app/extension/page.tsx": ["Download for Blender", "Install from Disk", "Get Extensions"],
    }.items():
        text = (web / file).read_text(encoding="utf-8")
        missing = [word for word in words if word not in text]
        if missing:
            common.fail(f"{file} does not say {missing}")
    panel = (common.repo_root() / "extension" / "blearn" / "ui.py").read_text(encoding="utf-8")
    missing = [word for word in ('bl_category = "Blearn"', 'bl_label = "Load starter file"', 'bl_label = "Check my work"', 'bl_label = "Send to site"') if word not in panel]
    if missing:
        common.fail(f"the extension does not have {missing}")
    proofs.append("the site has Install the extension and Download for Blender, and the Blearn tab has Load starter file, Check my work and Send to site")
    return proofs


def facing(obj, paint):
    """The directions that the faces with this material look in, each once."""
    slot = [made.name for made in obj.data.materials].index(paint)
    return {rounded(obj.matrix_world.to_3x3() @ face.normal, 2) for face in obj.data.polygons if face.material_index == slot}


def prove_views(lesson, starter):
    """What each view of the steps shows of the house, with Blender's own view operators. Returns summary lines."""
    proofs = []
    follow(LOAD_STEP, starter)
    names = sorted(obj.name for obj in bpy.context.selected_objects)
    proofs.append(expect("selected after Load starter file", names, sorted(GROUPS.values())))
    proofs.append(expect("  and the active one, with the lighter line", bpy.context.view_layer.objects.active.name, BOX_A))
    start = (rounded(view().view_rotation, 4), round(view().view_distance, 2))
    frame_selected()
    low, high = rules._span([corner for obj in bpy.context.selected_objects for corner in rules._world_corners(obj)])
    proofs.append(expect("Frame Selected puts the middle of the house and the boxes in the middle of the view", rounded(view().view_location), rounded((low + high) / 2)))
    if not view().view_distance < start[1] * 0.6:
        common.fail(f"Frame Selected leaves the view at {view().view_distance:.1f} m, and it was at {start[1]} m")
    proofs.append(f"  and goes closer: from {start[1]} m to {view().view_distance:.1f} m, without turning the view")
    expect("the view after Frame Selected", rounded(view().view_rotation, 4), start[0])

    house = get(HOUSE)
    sides = {"front": ("Door", (0, -1, 0)), "right": ("Window", (1, 0, 0)), "top": ("Chimney", (0, 0, 1))}
    for side, (paint, direction) in sides.items():
        viewpoint(side)
        expect(f"the eye in {side}", rounded(eye(), 2), rounded(direction, 2))
        if rounded(direction, 2) not in facing(house, paint):
            common.fail(f"the {paint.lower()} does not face the {side} view")
        expect(f"the kind of view in {side}", view().view_perspective, "ORTHO")
    proofs.append("Front looks at the door, Right at the window and Top down on the chimney, each orthographic")
    # From the right, the roof is a triangle: its two gable faces look along X.
    proofs.append(expect("the faces of the roof that look to the right", sum(1 for normal in facing(house, "Roof") if normal == (1, 0, 0)), 1))
    proofs.append(expect("the highest point of the house is the chimney", max(facing_height(house, "Chimney")) == max(corner.z for corner in rules._world_corners(house)), True))

    viewpoint("right")
    orbit()
    proofs.append(expect("after an orbit the view looks at no side any more", rules.side_seen(view().view_rotation), None))
    before = view().view_perspective
    press("view_persportho")
    proofs.append(expect("Numpad 5 switches between orthographic and perspective", (before, view().view_perspective), ("ORTHO", "PERSP")))

    click(BOX_A)
    frame_selected()
    box = get(BOX_A)
    proofs.append(expect("Frame Selected on the box in front of the door turns the view around its middle", rounded(view().view_location), rounded(box.matrix_world @ Vector((0, 0, BOX_SIZE / 2)))))
    middle = rounded(view().view_location)
    orbit(60)
    proofs.append(expect("  and an orbit after that keeps this middle", rounded(view().view_location) == middle, True))
    near = view().view_distance
    frame_all()
    everything = rules._span([obj.matrix_world.translation for obj in bpy.context.scene.objects if obj.type in {"CAMERA", "LIGHT"}] + [corner for name in GROUPS.values() for corner in rules._world_corners(get(name))])
    inside = all(everything[0][axis] - 1 <= view().view_location[axis] <= everything[1][axis] + 1 for axis in range(3))
    if not inside or view().view_distance < near * 5:
        common.fail("Frame All does not show the whole scene")
    proofs.append(f"Frame All takes in the camera and the light: the view is {view().view_distance:.1f} m away, and was {near:.1f} m from the box")

    # The camera view, and the way out of it.
    press("view_camera")
    expect("Viewpoint > Camera", view().view_perspective, "CAMERA")
    press("view_camera")
    proofs.append(expect("Viewpoint > Camera twice leaves the camera", view().view_perspective, "PERSP"))
    press("view_camera")
    viewpoint("back")
    proofs.append(expect("a side from View > Viewpoint leaves the camera too", view().view_perspective, "ORTHO"))

    # The door is in front of box A's side of the house, and box D is the one behind it.
    expect("box A stands in front of the door", (BOXES[BOX_A][0], BOXES[BOX_A][1] < -0.96), (-0.45, True))
    behind = [name for name, (x, y) in BOXES.items() if y > 0.9 and abs(x) < 1.2]
    proofs.append(expect("the box behind the house", behind, [MARKED]))

    # In each step that names a side, the picture looks from the side that Blender looks from.
    for number, step in enumerate(lesson["steps"], 1):
        follow(number, starter)
        if number >= LOAD_STEP:
            shown = rules.side_seen(view().view_rotation)
            if shown != step.get("view"):
                common.fail(f"step {number} has the view {step.get('view')}, and Blender looks from {shown}")
        elif "view" in step:
            common.fail(f"step {number} has a view before the house is loaded")
    proofs.append(f"the picture of steps {sorted(SIDE_STEPS)} looks from the side that Blender looks from, and no other step looks straight at a side")
    return proofs


def seen_boxes():
    """The boxes of which the learner sees a corner or the middle of a side, from left to right in the view."""
    from bpy_extras.view3d_utils import location_3d_to_region_2d, region_2d_to_origin_3d

    scene, graph = bpy.context.scene, bpy.context.evaluated_depsgraph_get()
    region = next(region for region in view_area()[1].regions if region.type == "WINDOW")
    found = {}
    for name in BOXES:
        corners = rules._world_corners(get(name))
        low, high = rules._span(corners)
        middle = (low + high) / 2
        sides = [middle + Vector(way) * BOX_SIZE / 2 for way in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1))]
        for point in (*corners, *sides):
            pixel = location_3d_to_region_2d(region, view(), point)
            if pixel is None:
                continue
            start = region_2d_to_origin_3d(region, view(), pixel)
            hit, place, _normal, _face, obj, _matrix = scene.ray_cast(graph, start, (point - start).normalized())
            if hit and obj.name == name and (place - point).length < 0.1:
                found[name] = location_3d_to_region_2d(region, view(), middle).x
                break
    return sorted(found, key=found.get)


def prove_sight(lesson, starter):
    """Which boxes the learner sees where a text says so. Returns summary lines."""
    proofs = []
    follow(LOAD_STEP, starter)
    proofs.append(expect("boxes to see in the first view, one is behind the house", sorted(seen_boxes()), [BOX_A, BOX_B, BOX_D]))
    follow(21, starter)
    proofs.append(expect("the box on the left when step 22 says to click it", seen_boxes()[0], BOX_A))
    follow(LAST_STEP, starter)
    viewpoint("back")
    # In front of the house: nearer to the eye, and between its walls.
    walls = [corner.x for corner in rules._world_corners(get(HOUSE))]
    before = [name for name in seen_boxes() if BOXES[name][1] > 1 and min(walls) < BOXES[name][0] < max(walls)]
    proofs.append(expect("the box in front of the house from the back", before, [MARKED]))
    hint = lesson["hints"][2]
    order = [hint.index(words) for words in ("then Back", "Click it", "then Frame Selected")]
    proofs.append(expect("the last hint goes to the back, clicks and frames, in that order", order == sorted(order), True))
    # The button at the bottom right of the window with your folders has the name of its operator.
    package = bpy.ops.extensions.package_install_files.get_rna_type().name
    proofs.append(expect("the button that installs the file you clicked", package, "Install from Disk"))
    return proofs


def facing_height(obj, paint):
    slot = [made.name for made in obj.data.materials].index(paint)
    return [(obj.matrix_world @ obj.data.vertices[vertex].co).z for face in obj.data.polygons if face.material_index == slot for vertex in face.vertices]


def prove_starter(lesson, starter):
    """What the lesson says about the starter file and the cross. Returns summary lines."""
    from blearn import ui

    proofs = []
    # With the cube of a new file still there, the house stands inside it, and Load starter file says so.
    bpy.ops.wm.read_factory_settings()
    load_starter(starter)
    added = [get(name) for name in GROUPS.values()]
    proofs.append(expect("with the cube still there, Load starter file warns about", ui._overlapping_meshes(bpy.context, added), ["Cube"]))

    follow(12, starter)
    box = get(MARKED)
    slot = [made.name for made in box.data.materials].index("Cross")
    front = max((box.matrix_world @ box.data.vertices[vertex].co).y for face in box.data.polygons if face.material_index == slot for vertex in face.vertices)
    wood = max(corner.y for corner in (box.matrix_world @ Vector(c) for c in block((-0.3, -0.3, 0), (0.3, 0.3, 0.6))[0]))
    proofs.append(expect("the cross stands out of the back of its box by (m)", round(front - wood, 3), 0.04))
    others = [name for name in BOXES if name != MARKED and "Cross" in [made.name for made in get(name).data.materials]]
    proofs.append(expect("other boxes with a cross", others, []))
    back = Vector((0, 1, 0))
    proofs.append(expect("from the first view the back of a box is turned away", eye().dot(back) < 0, True))
    for side in ("front", "right", "top", "left", "bottom"):
        viewpoint(side)
        if eye().dot(back) > 0.01:
            common.fail(f"the cross shows in the {side} view")
    viewpoint("back")
    proofs.append(expect("of the six sides, only Back looks straight at the cross", rounded(eye(), 2), (0.0, 1.0, 0.0)))

    places = next(check["places"] for check in lesson["checks"] if check["rule"] == "objects_in_place")
    found = {name: [list(rounded(corner, 4)) for corner in rules._span(rules._world_corners(get(name)))] for name in GROUPS.values()}
    proofs.append(expect("the places in the lesson's check are those of the starter file", {name: [[float(v) for v in corner] for corner in box] for name, box in places.items()} == found, True))
    marked = next(check["name"] for check in lesson["checks"] if check["rule"] == "only_selected")
    expect("the box that the check wants selected", marked, MARKED)
    # No label, hint or text names the box, so the check does not give the answer away.
    texts = [check["label"] + check.get("hint", "") for check in lesson["checks"]] + [lesson["exercise"], *lesson["hints"]]
    if any(MARKED in text for text in texts):
        common.fail("a text of the exercise names the box with the cross")
    return proofs


def prove_selection(lesson, starter):
    """Every step and action outlines the objects that are selected in Blender then. Returns summary lines."""
    for number, step in enumerate(lesson["steps"], 1):
        follow(number, starter)
        common.assert_objects_selected(step, {**GROUPS, "cube": "Cube"}, f"step {number}")
        there = [obj.name for obj in bpy.context.scene.objects if obj.type == "MESH"]
        expect(f"the shape of step {number}", step["model"], "cube" if there == ["Cube"] else "yard" if there else "empty")
    actions = 0
    for hotspot in lesson["hotspots"]:
        shown = {}
        build_yard()
        click()
        for number, action in enumerate(hotspot.get("make", []), 1):
            if "select" in action:
                shown = {key: action[key] for key in ("select", "active") if key in action}
                click(*(GROUPS[group] for group in action["select"]))
            common.assert_objects_selected(shown, GROUPS, f"action {number} of {hotspot['id']}")
            actions += 1
    return [f"{len(lesson['steps'])} steps and {actions} actions select what is selected in Blender"]


# The checks of the exercise.

ANGLE = "The view looks from an angle, needs straight from the back"
NOT_MIDDLE = "What is selected is not in the middle of the view"
FAR = "What is selected is small in the view. The view is too far away"
NOT_RIGHT = '"{}" is selected, and that is not the right object'
MOVED = '"{}" was moved, turned or resized'


def wrong_results():
    """(what, how it is made after the steps, the checks that fail, how the hints mend it)."""

    def mend_selection():
        click(MARKED)
        frame_selected()

    def take_back(name, **values):
        def mend():
            for key, value in values.items():
                setattr(get(name), key, value)
            bpy.context.view_layer.update()

        return mend

    def moved(name, **values):
        def work():
            solve()
            for key, value in values.items():
                setattr(get(name), key, value)
            bpy.context.view_layer.update()
            frame_selected()

        return work

    def of(*steps):
        def work():
            for step in steps:
                step()

        return work

    back, framed = lambda: viewpoint("back"), frame_selected
    return [
        ("the right box selected and nothing else done", of(lambda: click(MARKED)), {"view_from": ANGLE, "selection_fills_view": NOT_MIDDLE}, of(back, framed)),
        ("the right box framed from the first angle", of(lambda: click(MARKED), framed), {"view_from": ANGLE}, back),
        ("the right box framed from the front, where its cross can't be seen", of(lambda: click(MARKED), lambda: viewpoint("front"), framed), {"view_from": "The view looks from the front, needs straight from the back"}, back),
        ("the right box from the top", of(lambda: click(MARKED), lambda: viewpoint("top"), framed), {"view_from": "The view looks from the top, needs straight from the back"}, back),
        ("the right box from the back, not framed", of(lambda: click(MARKED), back), {"selection_fills_view": NOT_MIDDLE}, framed),
        ("the right box framed, then Frame All", of(solve, frame_all), {"selection_fills_view": NOT_MIDDLE}, framed),
        ("the right box framed, then zoomed far out", of(solve, lambda: setattr(view(), "view_distance", view().view_distance * 6)), {"selection_fills_view": FAR}, framed),
        ("the right box framed, then orbited 30 degrees", of(solve, lambda: orbit(30)), {"view_from": ANGLE}, back),
        *(
            (f"{name}, a box without the cross, done the same way", of(lambda name=name: click(name), back, framed), {"only_selected": NOT_RIGHT.format(name)}, mend_selection)
            for name in (BOX_A, BOX_B, BOX_C)
        ),
        ("the house selected", of(lambda: click(HOUSE), back, framed), {"only_selected": NOT_RIGHT.format(HOUSE)}, mend_selection),
        ("the right box and the house selected", of(lambda: click(HOUSE, MARKED), back, framed), {"only_selected": "2 objects are selected, needs only one"}, mend_selection),
        (
            "everything still selected, as after Load starter file",
            of(lambda: click(*GROUPS.values()), back, framed),
            {"only_selected": "5 objects are selected, needs only one"},
            mend_selection,
        ),
        ("the view right and nothing selected", of(solve, click), {"only_selected": "Nothing is selected", "selection_fills_view": "Nothing is selected"}, mend_selection),
        ("the box moved 0.5 m with G", moved(MARKED, location=(0.9, 2.0, 0)), {"objects_in_place": MOVED.format(MARKED)}, of(take_back(MARKED, location=(0.4, 2.0, 0)), framed)),
        ("the box turned so that its cross faces the front view", moved(MARKED, rotation_euler=(0, 0, radians(180))), {"objects_in_place": MOVED.format(MARKED)}, take_back(MARKED, rotation_euler=(0, 0, 0))),
        ("the house moved out of the way", moved(HOUSE, location=(0, -4, 0)), {"objects_in_place": MOVED.format(HOUSE)}, take_back(HOUSE, location=(0, 0, 0))),
        ("the camera view", of(solve, lambda: press("view_camera")), {"view_from": "The viewport looks through the camera", "selection_fills_view": "The viewport looks through the camera"}, of(back, framed)),
    ]


def prove_checks(lesson, starter):
    """The exercise passes when it is done, and each wrong result fails. Returns one summary line for each proof."""
    proofs = []
    solve(starter)
    proofs.append(passes(lesson, "the exercise, done as the last hint says after the steps"))

    def variant(what, *work):
        follow(LAST_STEP, starter)
        for step in work:
            step()
        proofs.append(passes(lesson, what))

    variant("framed first, then Back", lambda: click(MARKED), frame_selected, lambda: viewpoint("back"))
    variant("  then switched to perspective with Numpad 5", solve, lambda: press("view_persportho"))
    variant("  then zoomed out two clicks of the wheel", solve, lambda: press("zoom", delta=-1), lambda: press("zoom", delta=-1))
    variant("  then zoomed in two clicks of the wheel", solve, lambda: press("zoom", delta=1), lambda: press("zoom", delta=1))
    variant("  then orbited 8 degrees to the side and 5 up", solve, lambda: orbit(8), lambda: orbit(5, "ORBITUP"))
    variant("found by orbiting half round and then Back", lambda: orbit(160), lambda: click(MARKED), frame_selected, lambda: viewpoint("back"))
    variant("the box selected without being the active object, as with a box select", solve, lambda: setattr(bpy.context.view_layer.objects, "active", None))

    # In a new file, with a fresh starter and the sidebar open.
    bpy.ops.wm.read_factory_settings()
    bpy.ops.object.delete(use_global=False, confirm=False)
    load_starter(starter)
    space().show_region_ui = True
    solve()
    proofs.append(passes(lesson, "in a new file with a fresh starter file"))

    for what, work, details, mend in wrong_results():
        follow(LAST_STEP, starter)
        work()
        proofs.append(only_failures(lesson, what, details))
        mend()
        proofs.append(passes(lesson, "  the same after doing what the hints say"))

    # Checked from a place without a 3D viewport, the two view checks say so.
    solve(starter)
    results = common.run_checks(bpy.context, lesson)
    found = {result["rule"]: result["detail"] for result in results if not result["ok"]}
    proofs.append(expect("checked without a 3D viewport, the view checks say", found, {"view_from": rules.NO_VIEW, "selection_fills_view": rules.NO_VIEW}))

    # Without the starter file.
    bpy.ops.wm.read_factory_settings()
    results = run_checks(lesson)
    missing = 'No object named "House" in this scene'
    found = [(result["rule"], result["detail"], bool(result["hint"])) for result in results if not result["ok"]]
    wanted = [
        ("object_exists", missing, True),
        ("objects_in_place", '"House", "Box A", "Box B", "Box C" and "Box D" are not in this scene any more', True),
        ("only_selected", "The object to select is not in this scene", False),
        ("view_from", ANGLE, True),
        ("selection_fills_view", FAR, True),  # the cube of the new file is selected, in the middle of the view
    ]
    proofs.append(expect("a new file without the starter fails (rule, message, has a hint)", found, wanted))

    # Doing the steps must not be enough to pass the exercise.
    follow(LAST_STEP, starter)
    proofs.append(only_failures(lesson, "the file as the steps leave it", {"only_selected": "Nothing is selected", "view_from": ANGLE, "selection_fills_view": "Nothing is selected"}))
    return proofs


def time_checks(lesson, starter):
    solve(starter)
    start = time.perf_counter()
    line = passes(lesson, "the checks, timed")
    seconds = time.perf_counter() - start
    if seconds > 5:
        common.fail(f"the checks took {seconds:.2f} s")
    return f"{line} in {seconds:.3f} s"


def check_hotspots(lesson):
    """Returns how many hotspots each shape of the steps has."""
    named = common.lesson_models(lesson)
    named |= {action["model"] for part in lesson["hotspots"] for action in part.get("make", []) if "model" in action}
    if named != {"cube", "empty", "yard"}:
        common.fail(f"the lesson names the shapes {sorted(named)}, and cube, empty and yard are built")
    build_yard(cross=False)
    obj = bpy.data.objects.new("Yard", merged()[0])
    bpy.context.scene.collection.objects.link(obj)
    counts = {"yard": common.assert_hotspots_on_surface(lesson, "yard", obj, max_distance=0.001)}
    counts["cube"] = common.assert_hotspots_on_surface(lesson, "cube", add_cube(), max_distance=0.001)
    return counts


def main():
    lesson = common.load_lesson(LESSON_ID)
    expect("the number of steps", len(lesson["steps"]), LAST_STEP)
    starter = ASSETS / lesson["starter"]
    old_starter = starter.read_bytes() if starter.exists() else None
    # Old exports would hide a file this script no longer writes.
    ASSETS.mkdir(parents=True, exist_ok=True)
    for old in ASSETS.glob("*"):
        old.unlink()

    common.save_starter(starter, build_yard())
    kept_starter = common.keep_if_same(starter, old_starter)
    build_file = ASSETS / "build.json"
    proofs = [
        *export_shapes(build_file),
        *prove_keys(),
        *prove_screen(),
        *prove_views(lesson, starter), *prove_sight(lesson, starter),
        *prove_starter(lesson, starter),
        *prove_selection(lesson, starter),
        *prove_checks(lesson, starter),
        time_checks(lesson, starter),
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
