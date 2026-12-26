"""Follows lesson 1-05 with real files, proves its checks work and exports its shapes.

The lesson is about saving, which changes nothing in the model. So the steps change a small
pile between the saves, and each picture is the scene in the file that the step talks about.
This script saves, opens and lists those files the way the steps say, and checks after every
step which files are in the folder and what is in each.

Every file goes into a new folder that this script makes in the temporary folder and removes
at the end. It never calls File > Recover, and Blender without a window writes no session
file and no auto save, so the recovery files of the person at this computer are not touched.

Blender clears "has unsaved changes" when its window handles the news of a save or of an
opened file. Without a window that never happens. `Window` keeps that one flag the way a
window would, and the checks are run with it.

Run it with `node scripts/run-blender.mjs solutions/1-05-saving.py`, then `node scripts/sync-lessons.mjs`.
"""

import importlib.util
import inspect
import json
import os
import re
import shutil
import sys
import tempfile
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))

import common  # noqa: E402
from replay import Replay  # noqa: E402

LESSON_ID = "1-05-saving"
ASSETS = common.repo_root() / "lessons" / "assets" / LESSON_ID
MAX_BUILD_BYTES = 60_000

ROUND = 32  # the sides a new cylinder has
LAST_STEP = 25

SAVED = "The scene is saved in a file"
SECOND = "The open file is your second version"
BESIDE = "stack.blend is in the same folder"
INSIDE = "stack.blend has the crate and not the barrel"
CRATE = "An object named Crate exists"
BARREL = "An object named Barrel exists"
FREE = "The barrel is not inside another object"
UNCHANGED = "Every change is saved"
FILE_CHECKS = [SAVED, SECOND, BESIDE, INSIDE, UNCHANGED]

NEVER = "This file was never saved, so it has no name yet"
IS_FIRST = 'The open file is "stack.blend". That is the first version, not the second'
IS_OPEN = '"stack.blend" is the open file. Open your second version to have this checked'
HAS_BARREL = '"stack.blend" already has an object named "Barrel"'
NO_CRATE = '"stack.blend" has no object named "Crate"'
OTHER_NAME = 'The open file is "{}". The name of the second version must start with "stack" and end in .blend, like "stack1.blend"'
NOT_BESIDE = 'No file named "stack.blend" in the folder "{}", where the open file is'
CHANGED = '"{}" has changes that are not saved yet'


def expect(what, found, wanted):
    if found != wanted:
        common.fail(f"{what}: found {found}, expected {wanted}")
    return f"{what}: {found}"


class Window:
    """What a Blender window knows and Blender without a window does not: whether the scene has unsaved changes."""

    changed = False

    class Data:
        def __getattr__(self, name):
            return Window.changed if name == "is_dirty" else getattr(bpy.data, name)

    blend_data = Data()

    def __getattr__(self, name):
        return getattr(bpy.context, name)


WINDOW = Window()


# The folder the learner saves into. A new one for every run through the steps.
ROOT = Path(tempfile.mkdtemp(prefix="blearn-1-05-"))
FOLDER = ROOT / "Documents"


def empty_folder(folder=FOLDER):
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)
    return folder


def files(folder=FOLDER):
    return sorted(os.listdir(folder))


def inside(name, folder=FOLDER):
    """The mesh objects in a file on the disk. The camera and the light of a new file are in all of them."""
    # Blender does not list the file that is open, so it lists a copy of it.
    look = str(shutil.copy(folder / name, ROOT / "look.blend"))
    with bpy.data.libraries.load(look) as (source, _target):
        found = sorted(source.objects)
    os.remove(look)
    expect(f"the camera and the light are in {name}", [n for n in found if n in {"Camera", "Light"}], ["Camera", "Light"])
    return [n for n in found if n not in {"Camera", "Light"}]


def open_name():
    return os.path.basename(bpy.data.filepath)


# What the learner's keys do, with the operators those keys start.


def update():
    bpy.context.view_layer.update()


def changed():
    """Everything the learner does to the scene is a change that is not saved yet, also a click."""
    Window.changed = True
    update()


def new_file():
    """File > New > General."""
    bpy.ops.wm.read_factory_settings()
    Window.changed = False


def save_as(name, folder=FOLDER):
    """Ctrl + S in a scene without a file, or Shift + Ctrl + S: the folder, the name and the blue button."""
    bpy.ops.wm.save_as_mainfile(filepath=str(folder / name))
    Window.changed = False


def save():
    """Ctrl + S in a scene that has a file."""
    if not bpy.data.filepath:
        common.fail("Ctrl + S without a file opens the Blender File View window: use save_as")
    bpy.ops.wm.save_mainfile()
    Window.changed = False


def save_incremental():
    """File > Save Incremental. It is gray in a scene without a file."""
    if not bpy.data.is_saved:
        common.fail("Save Incremental is gray while the scene has no file")
    bpy.ops.wm.save_mainfile(incremental=True)
    Window.changed = False


def open_file(name, folder=FOLDER):
    """File > Open or File > Open Recent."""
    bpy.ops.wm.open_mainfile(filepath=str(folder / name))
    Window.changed = False


def meshes():
    return [obj for obj in bpy.context.scene.objects if obj.type == "MESH"]


def names():
    return sorted(obj.name for obj in meshes())


def picked():
    """The names of the selected objects, and of the active one."""
    active = bpy.context.view_layer.objects.active
    return sorted(obj.name for obj in bpy.context.selected_objects), active and active.name


def click(name):
    bpy.ops.object.select_all(action="DESELECT")
    obj = bpy.context.scene.objects[name]
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    changed()
    return obj


def copy_up():
    """Shift + D, Z, 2 and Enter."""
    bpy.ops.object.duplicate_move(TRANSFORM_OT_translate={"value": (0, 0, 2), "constraint_axis": (False, False, True)})
    changed()
    return bpy.context.object


def add_cylinder(**settings):
    """Shift + A, Mesh, Cylinder, then the panel in the corner."""
    bpy.ops.mesh.primitive_cylinder_add(**settings)
    changed()
    return bpy.context.object


def rename(name):
    """F2, the name and Enter."""
    bpy.context.object.name = name
    changed()


def delete(*unwanted):
    """Click an object and press Delete."""
    for name in unwanted:
        click(name)
        bpy.ops.object.delete(confirm=False)
    changed()


def lift(z):
    """G, Z, a number and Enter."""
    bpy.ops.transform.translate(value=(0, 0, z), constraint_axis=(False, False, True))
    changed()


def follow(last):
    """Do the lesson's steps 1 to `last`. What each step says about the scene and the files is checked here.

    After step 9 and step 22 the scene is the one in the file that the step's picture shows.
    """

    def check(step, objects, selected, name, on_disk, star=False):
        expect(f"mesh objects after step {step}", names(), objects)
        expect(f"selected after step {step}", picked(), ([selected] if selected else [], selected))
        expect(f"the open file after step {step}", open_name(), name)
        expect(f"files in the folder after step {step}", files(), on_disk)
        expect(f"unsaved changes after step {step}", Window.changed, star)

    empty_folder()
    # Steps 1 to 5: a new file, and the window in which the folder and the name are chosen.
    new_file()
    check(1, ["Cube"], "Cube", "", [])
    expect("a new file has a file", bpy.data.is_saved, False)
    if last >= 6:
        save_as("crates.blend")
        check(6, ["Cube"], "Cube", "crates.blend", ["crates.blend"])
    if last >= 7:
        copy_up()
        check(7, ["Cube", "Cube.001"], "Cube.001", "crates.blend", ["crates.blend"], star=True)
        expect("the file still has", inside("crates.blend"), ["Cube"])
    if last >= 8:
        save()
        check(8, ["Cube", "Cube.001"], "Cube.001", "crates.blend", ["crates.blend", "crates.blend1"])
        expect("crates.blend after the second save", inside("crates.blend"), ["Cube", "Cube.001"])
        expect("crates.blend1 after the second save", inside("crates.blend1"), ["Cube"])
    if last == 9:
        # The picture of step 9 is the backup file.
        open_file("crates.blend1")
        check(9, ["Cube"], "Cube", "crates.blend1", ["crates.blend", "crates.blend1"])
        return
    if last >= 10:
        add_cylinder(location=(3, 0, 0))
        check(10, ["Cube", "Cube.001", "Cylinder"], "Cylinder", "crates.blend", ["crates.blend", "crates.blend1"], star=True)
    two_files = ["crates.blend", "crates.blend1", "crates1.blend"]
    if last >= 11:
        save_incremental()
        check(11, ["Cube", "Cube.001", "Cylinder"], "Cylinder", "crates1.blend", two_files)
        expect("crates.blend after Save Incremental", inside("crates.blend"), ["Cube", "Cube.001"])
        expect("crates1.blend", inside("crates1.blend"), ["Cube", "Cube.001", "Cylinder"])
    if last >= 12:
        delete("Cube.001")
        check(12, ["Cube", "Cylinder"], None, "crates1.blend", two_files, star=True)
    with_backup = ["crates.blend", "crates.blend1", "crates1.blend", "crates1.blend1"]
    if last >= 13:
        save()
        check(13, ["Cube", "Cylinder"], None, "crates1.blend", with_backup)
        expect("crates1.blend with the mistake", inside("crates1.blend"), ["Cube", "Cylinder"])
        expect("crates1.blend1", inside("crates1.blend1"), ["Cube", "Cube.001", "Cylinder"])
    if last >= 14:
        open_file("crates.blend")
        check(14, ["Cube", "Cube.001"], "Cube.001", "crates.blend", with_backup)
    # Step 15 opens the window of File > Open, and step 16 shows the backup files in it.
    if last >= 17:
        open_file("crates1.blend1")
        check(17, ["Cube", "Cube.001", "Cylinder"], "Cylinder", "crates1.blend1", with_backup)
    # Step 18 opens the window of Save As. The file is still the backup.
    at_the_end = [*with_backup, "crates2.blend"]
    if last >= 19:
        save_as("crates2.blend")
        check(19, ["Cube", "Cube.001", "Cylinder"], "Cylinder", "crates2.blend", at_the_end)
    if last >= 20:
        click("Cube.001")
        check(20, ["Cube", "Cube.001", "Cylinder"], "Cube.001", "crates2.blend", at_the_end, star=True)
    tall = ["Cube", "Cube.001", "Cube.002", "Cylinder"]
    if last >= 21:
        copy_up()
        check(21, tall, "Cube.002", "crates2.blend", at_the_end, star=True)
    if last == 22:
        # Don't Save: the picture is the file, which has no third crate.
        open_file("crates2.blend")
        check(22, ["Cube", "Cube.001", "Cylinder"], "Cylinder", "crates2.blend", at_the_end)
        return
    # Step 23: Last Session is the scene as it was when Blender closed, so it is the scene of step 21.
    if last >= 24:
        save()
        check(24, tall, "Cube.002", "crates2.blend", [*at_the_end, "crates2.blend1"])
        expect("crates2.blend at the end", inside("crates2.blend"), tall)


def tower(folder=FOLDER, first="stack.blend", name_cube=True, barrel_at=2.0, name_barrel=True):
    """The exercise the way the last hint gives it, with other choices where they are given."""
    empty_folder(folder)
    new_file()
    if name_cube:
        click("Cube")
        rename("Crate")
    save_as(first, folder)
    add_cylinder(location=(0, 0, barrel_at))
    if name_barrel:
        rename("Barrel")
    save_incremental()


def tower_scene():
    """Only the scene of the exercise, for its picture."""
    new_file()
    click("Cube")
    rename("Crate")
    add_cylinder(location=(0, 0, 2))
    rename("Barrel")


# The lesson's shapes, as Blender builds them. The export and the hotspots are checked against these.
MODELS = {
    "one": lambda: follow(6),
    "two": lambda: follow(8),
    "three": lambda: follow(19),
    "broken": lambda: follow(13),
    "tall": lambda: follow(LAST_STEP),
    "tower": tower_scene,
}

# Which object each part of the site's mesh is, in each shape. A part that is not named has
# no object there. It is folded to a point where it stands in the other shapes.
PARTS = {"crate": 0, "top": 0, "barrel": ROUND, "third": 0}
OBJECTS = {
    "one": {"crate": "Cube"},
    "two": {"crate": "Cube", "top": "Cube.001"},
    "three": {"crate": "Cube", "top": "Cube.001", "barrel": "Cylinder"},
    "broken": {"crate": "Cube", "barrel": "Cylinder"},
    "tall": {"crate": "Cube", "top": "Cube.001", "barrel": "Cylinder", "third": "Cube.002"},
    "tower": {"crate": "Crate", "barrel": "Barrel"},
}
FOLDED = {"top": (0, 0, 2), "barrel": (3, 0, 0), "third": (0, 0, 4)}


def joined():
    """Every mesh object of the scene as one mesh in world coordinates."""
    bm = bmesh.new()
    for obj in meshes():
        part = obj.data.copy()
        part.transform(obj.matrix_world)
        bm.from_mesh(part)
        bpy.data.meshes.remove(part)
    mesh = bpy.data.meshes.new("Joined")
    bm.to_mesh(mesh)
    bm.free()
    return mesh


def corners_of(obj, sides):
    """Where the vertices of a part go, in the order of the site's mesh."""
    verts = obj.data.vertices
    if not sides:
        # The cube of a new file has its corners in another order than one from the Add menu.
        verts = sorted(verts, key=lambda vert: tuple(vert.co))
    return [tuple(obj.matrix_world @ vert.co) for vert in verts]


def build_shapes():
    """The site's mesh with one loose part for each object, the positions in each shape, and the groups."""
    placed = {}
    for shape, build_model in MODELS.items():
        build_model()
        scene = bpy.context.scene.objects
        placed[shape] = {part: corners_of(scene[name], PARTS[part]) for part, name in OBJECTS[shape].items()}
        expect(f"mesh objects in {shape}", names(), sorted(OBJECTS[shape].values()))

    common.reset_scene()
    bm = bmesh.new()
    groups, counts = {}, {}
    for part, sides in PARTS.items():
        if sides:
            bpy.ops.mesh.primitive_cylinder_add(vertices=sides)
        else:
            bpy.ops.mesh.primitive_cube_add()
        obj = bpy.context.object
        before = len(bm.faces)
        if not sides:
            # In the order of `corners_of`.
            cube = bmesh.new()
            cube.from_mesh(obj.data)
            cube.verts.sort(key=lambda vert: 4 * vert.co.x + 2 * vert.co.y + vert.co.z)
            cube.to_mesh(obj.data)
            cube.free()
        bm.from_mesh(obj.data)
        groups[part] = list(range(before, len(bm.faces)))
        counts[part] = len(obj.data.vertices)
    mesh = bpy.data.meshes.new("Parts")
    bm.to_mesh(mesh)
    bm.free()
    shapes = {
        shape: [point for part in PARTS for point in (parts[part] if part in parts else [FOLDED[part]] * counts[part])]
        for shape, parts in placed.items()
    }
    return mesh, shapes, groups


def assert_faces_outward(build, shape):
    """Every face the site draws must point away from the middle of its object, or it is not drawn from there."""
    flat = build["shapes"][shape]
    points = [Vector(flat[start : start + 3]) for start in range(0, len(flat), 3)]
    for part, faces in build["groups"].items():
        corners = {vertex for face in faces for vertex in build["faces"][face]}
        middle = sum((points[vertex] for vertex in corners), Vector()) / len(corners)
        for face in faces:
            first, *rest = (points[vertex] for vertex in build["faces"][face])
            normal = sum(((a - first).cross(b - first) for a, b in zip(rest, rest[1:])), Vector())
            if normal.length > 1e-6 and normal.dot(first - middle) <= 0:
                common.fail(f"face {face} of {part} is inside out in {shape}")


def export_shapes(path):
    """Write build.json and prove that its shapes are what Blender builds. Returns summary lines."""
    common.export_build(path, *build_shapes(), objects=list(PARTS))
    written = path.read_bytes()
    again = ROOT / path.name
    common.export_build(again, *build_shapes(), objects=list(PARTS))
    if again.read_bytes() != written:
        common.fail(f"{path.name} differs between two exports of the same model")
    if len(written) > MAX_BUILD_BYTES:
        common.fail(f"{path.name} is {len(written)} bytes, the limit is {MAX_BUILD_BYTES}")
    build = json.loads(written)

    proofs = []
    for shape, build_model in MODELS.items():
        build_model()
        faces = common.assert_shape_matches(build, shape, joined())
        assert_faces_outward(build, shape)
        # Each object must be exactly its own group, because a part's card turns that group orange.
        for part, name in OBJECTS[shape].items():
            alone = {**build, "faces": [build["faces"][face] for face in build["groups"][part]]}
            for obj in meshes():
                if obj.name != name:
                    bpy.data.objects.remove(obj)
            common.assert_shape_matches(alone, shape, joined())
            build_model()
        proofs.append(f"shape {shape} equals Blender's: {faces} faces, {len(OBJECTS[shape])} objects")
    return [*proofs, f"two exports of {path.name} are the same {len(written)} bytes"]


# The keys the lesson names: the keymap, the key with what is held, and what it must start.
PICTURES = {"show_save_modified_images_dialog": True}
KEYS = (
    ("Window", "Ctrl S", "wm.save_mainfile", PICTURES),
    ("Window", "Ctrl Shift S", "wm.save_as_mainfile", PICTURES),
    ("Window", "Ctrl Alt S", "wm.save_mainfile", {"incremental": True, **PICTURES}),
    ("Window", "Ctrl O", "wm.open_mainfile", {}),
    ("Window", "Ctrl Shift O", "wm.call_menu", {"name": "TOPBAR_MT_file_open_recent"}),
    ("Window", "Ctrl Q", "wm.quit_blender", {}),
    ("Window", "F2", "wm.call_panel", {"name": "TOPBAR_PT_name", "keep_open": False}),
    ("File Browser Main", "LEFTMOUSE DOUBLE_CLICK", "file.select", {"open": True, "deselect_all": True}),
    ("Object Mode", "Shift A", "wm.call_menu", {"name": "VIEW3D_MT_add"}),
    ("Object Mode", "Shift D", "object.duplicate_move", {}),
    ("Object Mode", "DEL", "object.delete", {"use_global": False, "confirm": False}),
    ("Object Mode", "G", "transform.translate", {}),
    ("Screen", "Ctrl Z", "ed.undo", {}),
    ("3D View Generic", "N", "wm.context_toggle", {"data_path": "space_data.show_region_ui"}),
)
# What the lesson calls the menus, as Blender's own interface code names them.
LABELS = (
    ("TOPBAR_MT_file", "File"),
    ("TOPBAR_MT_file_recover", "Recover"),
    ("TOPBAR_MT_file_export", "Export"),
    ("VIEW3D_MT_add", "Add"),
    ("VIEW3D_MT_mesh_add", "Mesh"),
    ("VIEW3D_MT_object", "Object"),
)
# A menu or a panel, and a piece of its code that makes the entry the lesson names.
ENTRIES = (
    ("TOPBAR_MT_file", 'menu("TOPBAR_MT_file_new", text="New"'),
    ("TOPBAR_MT_file_new", 'operator("wm.read_homefile", text="General"'),
    ("TOPBAR_MT_file", 'operator("wm.open_mainfile", text="Open..."'),
    ("TOPBAR_MT_file", 'menu("TOPBAR_MT_file_open_recent")'),
    ("TOPBAR_MT_file", 'menu("TOPBAR_MT_file_recover")'),
    ("TOPBAR_MT_file", 'operator("wm.save_mainfile", text="Save"'),
    ("TOPBAR_MT_file", 'operator("wm.save_as_mainfile", text="Save As...")'),
    ("TOPBAR_MT_file", 'save_incremental = sub.operator("wm.save_mainfile", text="Save Incremental")'),
    ("TOPBAR_MT_file", "save_incremental.incremental = True"),
    # Save Incremental is gray until the scene has a file.
    ("TOPBAR_MT_file", "sub.enabled = context.blend_data.is_saved"),
    ("TOPBAR_MT_file", 'menu("TOPBAR_MT_file_export"'),
    ("TOPBAR_MT_file", 'operator("wm.quit_blender", text="Quit"'),
    ("TOPBAR_MT_file_recover", 'operator("wm.recover_last_session", text="Last Session")'),
    ("TOPBAR_MT_file_recover", 'operator("wm.recover_auto_save", text="Auto Save...")'),
    # The funnel at the top right of the Blender File View window, and the arrow beside it.
    ("FILEBROWSER_PT_directory_path", "'FILTER_FILLED' if params.use_filter else 'FILTER'"),
    ("FILEBROWSER_PT_directory_path", 'popover("FILEBROWSER_PT_filter", text="")'),
    ("FILEBROWSER_PT_filter", 'prop(params, "use_filter_backup", text="Backup .blend Files"'),
    ("VIEW3D_MT_mesh_add", 'operator("mesh.primitive_cylinder_add", text="Cylinder"'),
    ("VIEW3D_MT_object", 'operator("object.duplicate_move")'),
    ("VIEW3D_MT_object", 'operator("object.delete", text="Delete")'),
)
# Words that Blender draws itself, so they are only in the program.
WORDS = (
    b"(Unsaved)",
    b"Blender File View",
    b"Open Recent",
    b'Saved "%s"',
    b"Save changes before closing?",
    b"Don't Save",
    b"File name, overwrite existing",
)


def default_keys():
    """The keys of a new Blender, as {(keymap, key): [(operator, settings)]}.

    Without a window Blender loads no keymap, so this reads the file it would load them
    from, with the mouse button a new Blender selects with.
    """
    path = Path(bpy.utils.system_resource("SCRIPTS")) / "presets" / "keyconfig" / "keymap_data" / "blender_default.py"
    spec = importlib.util.spec_from_file_location("blender_default", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    found = {}
    for name, _where, content in module.generate_keymaps(module.Params(select_mouse="LEFTMOUSE")):
        for operator, event, extra in content["items"]:
            held = [key.capitalize() for key in ("ctrl", "shift", "alt") if event.get(key)]
            value = [] if event["value"] in {"PRESS", "CLICK"} else [event["value"]]
            key = " ".join([*held, event["type"], *value])
            settings = dict((extra or {}).get("properties", []))
            found.setdefault((name, key), []).append((operator, settings))
    return found


def prove_keys():
    """The keys, menus and words the lesson names are the ones this Blender has. Returns summary lines."""
    import bl_ui  # noqa: F401, Blender's interface, which is only there inside Blender

    keys = default_keys()
    for keymap, key, operator, settings in KEYS:
        if (operator, settings) not in keys.get((keymap, key), []):
            common.fail(f"{key} in {keymap} starts {keys.get((keymap, key))}, expected {operator} {settings}")
    for name, label in LABELS:
        expect(f"the name of {name}", getattr(bpy.types, name).bl_label, label)
    for name, code in ENTRIES:
        if code not in inspect.getsource(getattr(bpy.types, name)):
            common.fail(f"{name} has no {code}")
    # The blue button of the Blender File View window has the name of what it does.
    buttons = {
        "Save Blender File": bpy.ops.wm.save_mainfile,
        "Save As": bpy.ops.wm.save_as_mainfile,
        "Open": bpy.ops.wm.open_mainfile,
    }
    for name, operator in buttons.items():
        expect("the name of an operator", operator.get_rna_type().name, name)
    program = Path(bpy.app.binary_path).read_bytes()
    for words in WORDS:
        if words not in program:
            common.fail(f"this Blender never says {words.decode()}")
    return [
        f"{len(KEYS)} keys start what the lesson says",
        f"{len(LABELS) + len(ENTRIES) + len(buttons)} names of menus, entries and buttons are Blender's",
        "Blender has the words " + ", ".join(f"'{words.decode()}'" for words in WORDS),
    ]


def setting(owner, name):
    """A setting of Blender, with the value a new Blender has."""
    return owner.bl_rna.properties[name].default


def prove_facts():
    """What the lesson says about Blender, tried in this Blender. Returns summary lines."""
    paths = bpy.context.preferences.filepaths
    backup_shown = bpy.ops.wm.open_mainfile.get_rna_type().properties["filter_backup"].default
    last_session = bpy.ops.wm.recover_last_session.get_rna_type().description
    facts = [
        expect("Save Versions, the number of backup files, in a new Blender", setting(paths, "save_version"), 1),
        expect("Auto Save in a new Blender", setting(paths, "use_auto_save_temporary_files"), True),
        expect("  every so many minutes", setting(paths, "auto_save_time"), 2),
        expect("Save Prompt, the question on closing", setting(bpy.context.preferences.view, "use_save_prompt"), True),
        expect("backup files show in File > Open without the tick", backup_shown, False),
        expect("Last Session", last_session, 'Open the last closed file ("quit.blend")'),
    ]

    # Each step of the lesson, with the files on the disk after it. `follow` ends the run when one differs.
    follow(LAST_STEP)
    facts += [
        "the first save makes crates.blend, and only the second one crates.blend1",
        "Save Incremental makes crates1.blend and leaves crates.blend with two crates",
        "after the mistake is saved, crates1.blend1 still has both crates and the barrel, and Blender opens it",
        expect("files in the folder at the end", files(), [
            "crates.blend", "crates.blend1", "crates1.blend", "crates1.blend1", "crates2.blend", "crates2.blend1",
        ]),
    ]

    # What Ctrl + S would do in step 18.
    follow(17)
    bpy.ops.wm.save_mainfile()
    facts.append(expect("Ctrl + S with a backup file open saves as", open_name(), "crates1.blend1"))
    odd = [name for name in files() if name.endswith("11")]
    facts.append(expect("  and its own backup is", odd, ["crates1.blend11"]))

    # Save Incremental never takes the place of a file.
    follow(13)
    open_file("crates.blend")
    save_incremental()
    facts.append(expect("Save Incremental from crates.blend while crates1.blend is there makes", open_name(), "crates2.blend"))

    # What saving changes in Blender without a window, and what only a window does.
    new_file()
    expect("a new file has unsaved changes", bpy.data.is_dirty, False)
    window = bpy.context.window_manager.windows[0]
    area = next(area for area in window.screen.areas if area.type == "VIEW_3D")
    region = next(region for region in area.regions if region.type == "WINDOW")
    before = area.spaces.active.show_region_ui
    with bpy.context.temp_override(window=window, area=area, region=region):
        answer = bpy.ops.wm.context_toggle(data_path="space_data.show_region_ui")
    expect("N opens the sidebar", area.spaces.active.show_region_ui, not before)
    # Blender marks a file as changed when an action goes into the steps for Ctrl + Z. This one does not.
    facts.append(expect("N, which opens the sidebar, counts as a change", answer == {"FINISHED"}, False))
    bpy.ops.ed.undo_push(message="Select")
    facts.append(expect("a click on an object counts as a change", bpy.data.is_dirty, True))
    return facts


# The step after which the scene is what an action of a part shows, by the action's shape.
AFTER = {"two": 8, "three": 11, "tall": 21}


def prove_selection(lesson):
    """Every step and action outlines the objects that are selected in Blender then. Returns summary lines."""
    expect("steps of the lesson", len(lesson["steps"]), LAST_STEP)
    for number, step in enumerate(lesson["steps"], 1):
        follow(number)
        common.assert_objects_selected(step, OBJECTS[step["model"]], f"step {number}")
        expect(f"mesh objects in the picture of step {number}", names(), sorted(OBJECTS[step["model"]].values()))
    actions = 0
    for hotspot in lesson["hotspots"]:
        # An action that gives no selection keeps the one before it. The first starts with none.
        shown = {}
        for number, action in enumerate(hotspot.get("make", []), 1):
            if "select" in action:
                shown = {key: action[key] for key in ("select", "active") if key in action}
            follow(AFTER[action["model"]])
            common.assert_objects_selected(shown, OBJECTS[action["model"]], f"action {number} of {hotspot['id']}")
            actions += 1
    return [f"{len(lesson['steps'])} steps and {actions} actions select what is selected in Blender"]


def prove_texts(lesson, build):
    """Types what the texts say, one step after the other, and compares each picture. Returns a summary line."""
    new_file()
    replay = Replay(lesson, build)
    # Where a crate stands on another, two faces lie in one place.
    replay.step(7, doubled=True)
    far = float(re.search(r"set Location X to (\d+) m", replay.steps["s10"]["text"])[1])
    replay.step(10, lambda: add_cylinder(location=(far, 0, 0)), doubled=True)
    replay.step(20, lambda: click("Cube.001"), doubled=True).step(21, doubled=True)
    # The names of the files, as `follow` saves them.
    for number, name in ((5, "crates.blend"), (19, "crates2.blend")):
        if f"Type {name} and press Enter" not in replay.steps[f"s{number}"]["text"]:
            common.fail(f"step {number} does not type the name {name}, which this script gives the file")
    return replay.line()


def failures(lesson, what, wanted):
    """The scene and its files must fail exactly the checks in `wanted`, by label, with exactly those messages."""
    results = common.run_checks(WINDOW, lesson)
    found = {result["label"]: result["detail"] for result in results if not result["ok"]}
    if found != wanted:
        common.fail(f"{what} fails {json.dumps(found, indent=1)}\nexpected {json.dumps(wanted, indent=1)}")
    passed, total = common.summarize(results)
    said = "; ".join(found.values())
    return f"{what}: {passed}/{total} checks pass" + (f", fails with: {said}" if said else "")


def hinted(lesson):
    """The labels of the failed checks that show a hint."""
    return [result["label"] for result in common.run_checks(WINDOW, lesson) if result["hint"]]


# What the hints of the lesson say, done to the letter.


def hint_save_first():
    """SAVED: Ctrl + S, a folder, the name stack1.blend."""
    save_as("stack1.blend")


def hint_save_as_second(name="stack1.blend"):
    """SECOND: Shift + Ctrl + S and the name stack1.blend, or stack2.blend when the field turns red."""
    save_as("stack2.blend" if name in files(Path(bpy.data.filepath).parent) else name, Path(bpy.data.filepath).parent)


def hint_make_first():
    """BESIDE: delete the barrel, Save As stack.blend, Ctrl + Z once, Save Incremental."""
    folder = Path(bpy.data.filepath).parent
    has_barrel = "Barrel" in bpy.context.scene.objects
    bpy.ops.ed.undo_push(message="Before")
    if has_barrel:
        delete("Barrel")
        bpy.ops.ed.undo_push(message="Delete")
    save_as("stack.blend", folder)
    if has_barrel:
        bpy.ops.ed.undo()
        changed()
        expect("Ctrl + Z after Save As brings back", "Barrel" in bpy.context.scene.objects, True)
        expect("  and the open file is still", open_name(), "stack.blend")
    save_incremental()


def hint_mend_first(second):
    """INSIDE: open stack.blend, delete the barrel, name the cube, Ctrl + S, open the second version again."""
    folder = Path(bpy.data.filepath).parent
    open_file("stack.blend", folder)
    for barrel in ("Barrel", "Cylinder"):
        if barrel in bpy.context.scene.objects:
            delete(barrel)
    if "Crate" not in bpy.context.scene.objects:
        click("Cube")
        rename("Crate")
    save()
    open_file(second, folder)


def prove_checks(lesson):
    """The exercise passes, and each wrong result fails. Returns one summary line for each proof."""
    proofs = []

    def passes(what):
        proofs.append(failures(lesson, what, {}))

    def fails(what, wanted):
        proofs.append(failures(lesson, what, wanted))

    tower()
    expect("the files of the exercise", files(), ["stack.blend", "stack1.blend"])
    expect("the first version has", inside("stack.blend"), ["Crate"])
    expect("the second version has", inside("stack1.blend"), ["Barrel", "Crate"])
    passes("made as the last hint says")

    # Other right ways to the same result.
    for folder in ("My Blender files", "Übung 1", "a/b/c"):
        tower(ROOT / folder)
        passes(f'in a folder named "{folder}"')
    for first in ("Stack.blend", "STACK.BLEND"):
        tower(first=first)
        passes(f"the first version saved as {first}")
    for second in ("stack2.blend", "stack 2.blend", "stack_new.blend", "Stack-B.BLEND"):
        empty_folder()
        new_file()
        click("Cube")
        rename("Crate")
        save_as("stack.blend")
        add_cylinder(location=(0, 0, 2))
        rename("Barrel")
        save_as(second)
        passes(f"the second version made with Save As, named {second}")
    tower()
    for _ in range(3):
        lift(0.1)
        save()
    passes("the second version changed and saved three more times")
    tower()
    open_file("stack.blend")
    open_file("stack1.blend")
    passes("the first version opened to look at it, then the second again")
    tower(barrel_at=1.5)
    click("Barrel")
    bpy.ops.transform.translate(value=(4, 0, 0))
    changed()
    save()
    passes("the barrel beside the crate")
    tower()
    save_incremental()
    expect("a third version is", open_name(), "stack2.blend")
    passes("a third version open")

    # What a beginner gets wrong, and the hint's way out of it.
    follow(LAST_STEP)
    fails(
        "the files of the finished steps",
        {
            SECOND: OTHER_NAME.format("crates2.blend"),
            BESIDE: NOT_BESIDE.format("Documents"),
            INSIDE: NOT_BESIDE.format("Documents"),
            CRATE: 'No object named "Crate" in this scene',
            BARREL: 'No object named "Barrel" in this scene',
            FREE: 'No object named "Barrel" in this scene',
        },
    )

    empty_folder()
    new_file()
    expect("checks a new file passes", sum(r["ok"] for r in common.run_checks(WINDOW, lesson)), 0)
    expect("  with a hint for", hinted(lesson), [SAVED, CRATE, BARREL])
    proofs.append("a new file: no check passes")

    # 1. Never saved.
    empty_folder()
    tower_scene()
    fails("never saved", dict.fromkeys(FILE_CHECKS, NEVER))
    expect("  with a hint for", hinted(lesson), [SAVED])
    hint_save_first()
    fails(
        "  then saved as the hint says",
        {BESIDE: NOT_BESIDE.format("Documents"), INSIDE: NOT_BESIDE.format("Documents")},
    )
    expect("  with a hint for", hinted(lesson), [BESIDE])
    hint_make_first()
    expect("  the hint ends in the file", open_name(), "stack2.blend")
    passes("  then the first version made as the hint says")

    # 2. Saved, and changed since.
    tower()
    click("Barrel")
    fails("an object clicked after the save", {UNCHANGED: CHANGED.format("stack1.blend")})
    save()
    passes("  then Ctrl + S")
    tower()
    lift(0.5)
    fails("the barrel moved after the save", {UNCHANGED: CHANGED.format("stack1.blend")})
    save()
    passes("  then Ctrl + S")

    # 3. Only one version: everything saved into stack.blend.
    empty_folder()
    tower_scene()
    save_as("stack.blend")
    fails("only stack.blend, with the barrel in it", {SECOND: IS_FIRST, INSIDE: IS_OPEN})
    expect("  with a hint for", hinted(lesson), [SECOND])
    hint_save_as_second()
    fails("  then Save As stack1.blend", {INSIDE: HAS_BARREL})
    hint_mend_first("stack1.blend")
    passes("  then the barrel deleted in stack.blend, as the hint says")

    # 4. Only the second version.
    empty_folder()
    tower_scene()
    save_as("stack1.blend")
    fails("only stack1.blend", {BESIDE: NOT_BESIDE.format("Documents"), INSIDE: NOT_BESIDE.format("Documents")})
    hint_make_first()
    passes("  then the first version made as the hint says")

    # The first version saved with the barrel in it, before the barrel had its name.
    empty_folder()
    new_file()
    click("Cube")
    rename("Crate")
    add_cylinder(location=(0, 0, 2))
    save_as("stack.blend")
    rename("Barrel")
    save_incremental()
    fails("the cylinder saved into stack.blend before it had its name", {INSIDE: HAS_BARREL.replace("Barrel", "Cylinder")})
    hint_mend_first("stack1.blend")
    passes("  then the cylinder deleted in stack.blend")

    # 5. The versions swapped.
    empty_folder()
    tower_scene()
    save_as("stack.blend")
    delete("Barrel")
    save_incremental()
    fails(
        "the barrel in stack.blend and not in stack1.blend",
        {INSIDE: HAS_BARREL, BARREL: 'No object named "Barrel" in this scene', FREE: 'No object named "Barrel" in this scene'},
    )
    expect("  with a hint for", hinted(lesson), [INSIDE, BARREL])
    add_cylinder(location=(0, 0, 2))
    rename("Barrel")
    save()
    fails("  then the barrel added and saved", {INSIDE: HAS_BARREL})
    hint_mend_first("stack1.blend")
    passes("  then the barrel deleted in stack.blend")

    # 6. The right files, with the first one open.
    tower()
    open_file("stack.blend")
    fails("the right files with stack.blend open", {
        SECOND: IS_FIRST, INSIDE: IS_OPEN,
        BARREL: 'No object named "Barrel" in this scene', FREE: 'No object named "Barrel" in this scene',
    })
    open_file("stack1.blend")
    passes("  then the second version opened with File > Open Recent, as the hint says")

    # 7. The first version overwritten by the second.
    empty_folder()
    new_file()
    click("Cube")
    rename("Crate")
    save_as("stack.blend")
    add_cylinder(location=(0, 0, 2))
    rename("Barrel")
    save()
    save_incremental()
    fails("Ctrl + S pressed before Save Incremental", {INSIDE: HAS_BARREL})
    hint_mend_first("stack1.blend")
    passes("  then the barrel deleted in stack.blend")

    # 8. Saved with the name Blender offers.
    empty_folder()
    tower_scene()
    save_as("Untitled.blend")
    fails(
        "saved as Untitled.blend",
        {SECOND: OTHER_NAME.format("Untitled.blend"), BESIDE: NOT_BESIDE.format("Documents"), INSIDE: NOT_BESIDE.format("Documents")},
    )
    hint_save_as_second()
    fails("  then Save As stack1.blend", {BESIDE: NOT_BESIDE.format("Documents"), INSIDE: NOT_BESIDE.format("Documents")})
    hint_make_first()
    passes("  then the first version made as the hint says")
    empty_folder()
    tower_scene()
    save_as("Untitled.blend")
    hint_make_first()
    passes("saved as Untitled.blend, then the hint for the first version alone")

    # 9. The scene is not as asked.
    tower(name_cube=False)
    fails("the cube not named", {INSIDE: NO_CRATE, CRATE: 'No object named "Crate" in this scene'})
    click("Cube")
    rename("Crate")
    save()
    fails("  then named and saved", {INSIDE: NO_CRATE})
    hint_mend_first("stack1.blend")
    passes("  then named in stack.blend too")
    tower(name_barrel=False)
    fails("the cylinder not named", {BARREL: 'No object named "Barrel" in this scene', FREE: 'No object named "Barrel" in this scene'})
    click("Cylinder")
    rename("Barrel")
    fails("  then named", {UNCHANGED: CHANGED.format("stack1.blend")})
    save()
    passes("  then Ctrl + S")
    tower(barrel_at=0)
    fails("the cylinder left inside the cube", {FREE: '"Barrel" and "Crate" are in the same place or overlap'})
    click("Barrel")
    lift(5)
    save()
    passes("  then lifted by 5 and saved, as the hint says")
    tower()
    delete("Barrel")
    bpy.ops.surface.primitive_nurbs_surface_cylinder_add(location=(0, 0, 2))
    rename("Barrel")
    save()
    fails("a cylinder from Add > Surface", {BARREL: '"Barrel" is a surface, not a mesh', FREE: '"Barrel" is a surface, not a mesh'})

    # 10. The two versions in different folders.
    empty_folder()
    new_file()
    click("Cube")
    rename("Crate")
    save_as("stack.blend")
    add_cylinder(location=(0, 0, 2))
    rename("Barrel")
    save_as("stack1.blend", empty_folder(FOLDER / "Later"))
    fails("the second version in another folder", {BESIDE: NOT_BESIDE.format("Later"), INSIDE: NOT_BESIDE.format("Later")})
    hint_make_first()
    passes("  then the first version made beside it, as the hint says")

    # 11. A backup file open.
    tower()
    lift(0.1)
    save()
    open_file("stack1.blend1")
    backup = 'The open file is "stack1.blend1". That is a backup file of Blender, not a version you saved yourself'
    fails("the backup file of the second version open", {SECOND: backup})
    hint_save_as_second()
    expect("  the hint ends in the file", open_name(), "stack2.blend")
    passes("  then Save As stack2.blend, because stack1.blend is there")

    # 12. Save Copy, which leaves the first file open.
    empty_folder()
    new_file()
    click("Cube")
    rename("Crate")
    save_as("stack.blend")
    add_cylinder(location=(0, 0, 2))
    rename("Barrel")
    bpy.ops.wm.save_as_mainfile(filepath=str(FOLDER / "stack1.blend"), copy=True)
    fails("the second version made with Save Copy", {SECOND: IS_FIRST, INSIDE: IS_OPEN, UNCHANGED: CHANGED.format("stack.blend")})
    hint_save_as_second()
    passes("  then Save As stack2.blend")

    # 13. Something else with the name of the first version.
    empty_folder()
    (FOLDER / "stack.blend").write_text("Not a model", encoding="utf-8")
    tower_scene()
    save_as("stack1.blend")
    fails("a text file named stack.blend", {INSIDE: '"stack.blend" could not be read as a Blender file'})
    return proofs


def prove_nothing_written(lesson):
    """The checks leave every file in the folder as it is. Returns a summary line."""

    def listed():
        return {entry.name: (entry.stat().st_size, entry.stat().st_mtime_ns) for entry in os.scandir(FOLDER)}

    tower()
    lift(0.1)
    save()
    before = listed(), names(), len(bpy.data.libraries), bpy.data.filepath
    for Window.changed in (False, True):
        common.run_checks(WINDOW, lesson)
    Window.changed = False
    expect("files, objects and libraries after the checks", (listed(), names(), len(bpy.data.libraries), bpy.data.filepath), before)
    return f"the checks leave the {len(before[0])} files in the folder, and the scene, exactly as they were"


def check_hotspots(lesson):
    """Returns how many hotspots each shape in the steps and the goal has."""
    shown = common.lesson_models(lesson)
    counts = {}
    for model in sorted(shown):
        MODELS[model]()
        obj = bpy.data.objects.new("Joined", joined())
        bpy.context.scene.collection.objects.link(obj)
        update()
        counts[model] = common.assert_hotspots_on_surface(lesson, model, obj, max_distance=0.01)
        if not counts[model]:
            common.fail(f"{model} has no hotspot")
    return counts


def main():
    lesson = common.load_lesson(LESSON_ID)
    if not str(ROOT.resolve()).startswith(str(Path(tempfile.gettempdir()).resolve())):
        common.fail(f"{ROOT} is not in the temporary folder")
    ASSETS.mkdir(parents=True, exist_ok=True)
    for old in ASSETS.glob("*"):
        old.unlink()
    build_file = ASSETS / "build.json"
    try:
        proofs = [
            *export_shapes(build_file),
            *prove_keys(),
            *prove_selection(lesson),
            prove_texts(lesson, json.loads(build_file.read_text(encoding="utf-8"))),
            *prove_facts(),
            *prove_checks(lesson),
            prove_nothing_written(lesson),
        ]
        on_surface = check_hotspots(lesson)
    finally:
        # Leave the saved file before its folder goes.
        bpy.ops.wm.read_factory_settings(use_empty=True)
        shutil.rmtree(ROOT, ignore_errors=True)

    print(f"\nLesson {LESSON_ID}")
    for proof in proofs:
        print(f"  {proof}")
    for model, count in on_surface.items():
        print(f"  hotspots on the surface of {model}: {count}")
    print(f"  wrote {build_file.name}: {build_file.stat().st_size} bytes")


main()
