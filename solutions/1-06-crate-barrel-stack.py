"""Builds the stack of the project of level 1, proves its checks work and exports its shapes.

A project is not like the other lessons: its steps are the plan of the exercise itself, so the
finished steps pass the checks. What must fail is every step before the last: the step before
it has the whole stack, and only the file is not saved yet.

Each stage is made from the one before with the operators that the learner's keys start. Numbers
in the Item tab are set as properties, which is what typing them there does. A click needs a
window, so `click` selects the object directly.

For every wrong stack, `mend` does what the hint of the first failed check says, letter for
letter, and checks again, until all checks pass. So no hint leads nowhere.

Run it with `node scripts/run-blender.mjs solutions/1-06-crate-barrel-stack.py`, then `node scripts/sync-lessons.mjs`.
"""

import importlib.util
import inspect
import json
import re
import sys
import tempfile
from math import degrees, radians
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))

import common  # noqa: E402

LESSON_ID = "1-06-crate-barrel-stack"
ASSETS = common.repo_root() / "lessons" / "assets" / LESSON_ID
MAX_BUILD_BYTES = 60_000

BIG, CRATE, SMALL = CRATES = ("Big Crate", "Crate", "Small Crate")
ONE, TWO, TOP = BARRELS = ("Barrel 1", "Barrel 2", "Top Barrel")
ALL = (*CRATES, *BARRELS)
SIZES = {BIG: 1.5, CRATE: 1, SMALL: 0.5}
BARREL = {"vertices": 12, "radius": 0.4, "depth": 1}
# The last hint of the lesson gives these numbers.
PLACES = {
    BIG: (0, 0, 0.75),
    CRATE: (1.25, 0, 0.5),
    SMALL: (1.25, 0, 1.25),
    ONE: (-0.4, -1.15, 0.5),
    TWO: (0.4, -1.15, 0.5),
    TOP: (0, 0, 2),
}


def expect(what, found, wanted):
    if found != wanted:
        common.fail(f"{what}: found {found}, expected {wanted}")
    return f"{what}: {found}"


def rounded(values, digits=3):
    return tuple(round(value, digits) + 0.0 for value in values)


# What the learner does, with the operators that the keys start.


def update():
    bpy.context.view_layer.update()


def meshes():
    return [obj for obj in bpy.context.scene.objects if obj.type == "MESH"]


def get(name):
    return bpy.context.scene.objects[name]


def click(*names):
    """A click on an object, and Shift + click on the others."""
    bpy.ops.object.select_all(action="DESELECT")
    for name in names:
        get(name).select_set(True)
        bpy.context.view_layer.objects.active = get(name)


def lock(axis):
    return tuple(axis == each for each in "XYZ")


def press_g(amount, axis):
    bpy.ops.transform.translate(value=[amount * on for on in lock(axis)], orient_type="GLOBAL", constraint_axis=lock(axis))
    update()


def press_r(angle, axis="Z"):
    bpy.ops.transform.rotate(
        value=radians(angle), orient_axis=axis, orient_type="GLOBAL", orient_matrix=Matrix.Identity(3), constraint_axis=lock(axis)
    )
    update()


def press_s(factor, axis=None):
    bpy.ops.transform.resize(value=[factor if axis is None or on else 1.0 for on in lock(axis)], orient_type="GLOBAL")
    update()


def apply(location=False, rotation=False, scale=True):
    """Ctrl + A and an entry of the menu."""
    bpy.ops.object.transform_apply(location=location, rotation=rotation, scale=scale)
    update()


def rename(name):
    """F2, the name and Enter."""
    bpy.context.object.name = name


def add_cube(size=2, location=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=size, location=location)
    update()


def add_barrel(location=(0, 0, 0), **settings):
    bpy.ops.mesh.primitive_cylinder_add(location=location, **{**BARREL, **settings})
    update()


def copy(amount=0.0, axis="X", linked=False):
    """Shift + D, an axis key, a number and Enter. Without a number, only Enter. `linked` is Alt + D."""
    duplicate = bpy.ops.object.duplicate_move_linked if linked else bpy.ops.object.duplicate_move
    duplicate(TRANSFORM_OT_translate={"value": [amount * on for on in lock(axis)], "constraint_axis": lock(axis)})
    update()


def delete(*names):
    for name in names:
        click(name)
        bpy.ops.object.delete(confirm=False)
    update()


def item_tab(name, location=None, rotation=None, dimensions=None):
    """Type numbers in the Item tab, one for X, Y and Z. None leaves a number alone. Rotation is in degrees."""
    click(name)
    for key, typed in (("location", location), ("rotation_euler", rotation), ("dimensions", dimensions)):
        for number, value in enumerate(typed or ()):
            if value is not None:
                update()  # Blender does this between two numbers
                values = list(getattr(get(name), key))
                values[number] = radians(value) if key == "rotation_euler" else value
                setattr(get(name), key, values)
    update()


def press_m(title):
    """M and a collection in the menu, or New Collection, the name and Create."""
    top = bpy.context.scene.collection
    known = {found.name: found for found in (top, *top.children_recursive)}
    if title in known:
        bpy.ops.object.move_to_collection(collection_uid=known[title].session_uid)
    else:
        bpy.ops.object.move_to_collection(collection_uid=top.session_uid, is_new=True, new_collection_name=title)
    update()


# The stages. Each starts from the one before it, and so do the numbers on the picture.


def gray_cube():
    bpy.ops.wm.read_factory_settings()


def scale_the_cube():
    press_s(0.75)


def finish_big_crate():
    press_g(0.75, "Z")
    apply()
    rename(BIG)


def make_crate():
    add_cube(1, (1.25, 0, 0.5))
    rename(CRATE)


def copy_crate_up():
    copy(0.75, "Z")


def halve_copy():
    press_s(0.5)


def finish_small_crate():
    press_r(30)
    apply()
    rename(SMALL)


def new_barrel():
    add_barrel()


def place_barrel():
    item_tab(bpy.context.object.name, location=PLACES[ONE])
    rename(ONE)


def copy_barrel():
    copy(0.8, "X")
    rename(TWO)


def copy_again():
    copy()


def finish_top_barrel():
    item_tab(bpy.context.object.name, location=(0, 0, 2))
    rename(TOP)


STAGES = {
    "cube": gray_cube,
    "shrunk": scale_the_cube,
    "big": finish_big_crate,
    "crate": make_crate,
    "small_up": copy_crate_up,
    "small_half": halve_copy,
    "small": finish_small_crate,
    "barrel_new": new_barrel,
    "one_barrel": place_barrel,
    "barrels": copy_barrel,
    "top_copy": copy_again,
    "pile": finish_top_barrel,
}
# The parts of the site's mesh in the order they are made, how many sides each has around it
# (0 is a box), and the stage it is there from.
PARTS = {
    "big": (0, "cube"),
    "crate": (0, "crate"),
    "small": (0, "small_up"),
    "barrel_1": (12, "barrel_new"),
    "barrel_2": (12, "barrels"),
    "top_barrel": (12, "top_copy"),
}
# A part that is not there yet is folded to a point where it will come from.
FOLDED = {
    "crate": PLACES[CRATE],
    "small": PLACES[CRATE],
    "barrel_1": (0, 0, 0),
    "barrel_2": PLACES[ONE],
    "top_barrel": PLACES[TWO],
}


def build(last):
    """Every stage up to this one. Returns the object of each part, in the order they were made."""
    for name, work in STAGES.items():
        work()
        if name == last:
            break
    stages = list(STAGES)
    there = [part for part, (_sides, first) in PARTS.items() if stages.index(first) <= stages.index(last)]
    # The last one has no name of its own yet in some stages. Then it is the active object.
    objects = {part: bpy.context.scene.objects.get(name) or bpy.context.object for part, name in zip(there, ALL)}
    if {obj.name for obj in objects.values()} != {obj.name for obj in meshes()} or len(meshes()) != len(there):
        common.fail(f"stage {last} has {[obj.name for obj in meshes()]}, expected one object for each of {there}")
    return objects


def sort_the_pile():
    for title, names in (("Crates", CRATES), ("Barrels", BARRELS)):
        click(*names)
        press_m(title)


# Where the learner's file goes. The script removes the folder when it ends.
SAVED = tempfile.TemporaryDirectory()


def save_the_stack():
    bpy.ops.wm.save_as_mainfile(filepath=str(Path(SAVED.name) / "stack.blend"))


def pile():
    """The whole stack, sorted: the end of the plan."""
    build("pile")
    sort_the_pile()


def follow(number):
    """The scene at the end of a step of the plan. Returns the object of each part."""
    objects = build(["cube", "big", "crate", "small", "one_barrel", "barrels", "pile", "pile", "pile", "pile"][number - 1])
    if number == 8:
        click(SMALL)
    if number >= 9:
        sort_the_pile()
    if number == 10:
        save_the_stack()
    return objects


# The export.


def joined(objects):
    """These objects as one mesh in world coordinates."""
    bm = bmesh.new()
    for obj in objects:
        part = obj.data.copy()
        part.transform(obj.matrix_world)
        bm.from_mesh(part)
        bpy.data.meshes.remove(part)
    mesh = bpy.data.meshes.new("Joined")
    bm.to_mesh(mesh)
    bm.free()
    return mesh


def corners_of(obj, sides):
    """Where the vertices of a part go. A cube of a new file has them in another order than an added one."""
    verts = obj.data.vertices
    if not sides:
        verts = sorted(verts, key=lambda vert: rounded(vert.co))
    return [tuple(obj.matrix_world @ vert.co) for vert in verts]


def build_shapes():
    placed = {}
    for shape in STAGES:
        objects = build(shape)
        placed[shape] = {part: corners_of(obj, PARTS[part][0]) for part, obj in objects.items()}
    common.reset_scene()
    bm = bmesh.new()
    groups, counts = {}, {}
    for part, (sides, _first) in PARTS.items():
        add_barrel() if sides else add_cube()
        obj = bpy.context.object
        if not sides:
            cube = bmesh.new()
            cube.from_mesh(obj.data)
            cube.verts.sort(key=lambda vert: 4 * vert.co.x + 2 * vert.co.y + vert.co.z)
            cube.to_mesh(obj.data)
            cube.free()
        before = len(bm.faces)
        bm.from_mesh(obj.data)
        groups[part] = list(range(before, len(bm.faces)))
        counts[part] = len(obj.data.vertices)
    mesh = bpy.data.meshes.new("Parts")
    bm.to_mesh(mesh)
    bm.free()
    shapes = {
        shape: [point for part in PARTS for point in parts.get(part, [FOLDED.get(part)] * counts[part])]
        for shape, parts in placed.items()
    }
    return mesh, shapes, groups


def assert_faces_outward(build_data, shape):
    """Every face the site draws must point away from the middle of its object, or it is not drawn from there."""
    flat = build_data["shapes"][shape]
    points = [Vector(flat[start : start + 3]) for start in range(0, len(flat), 3)]
    for part, faces in build_data["groups"].items():
        corners = {vertex for face in faces for vertex in build_data["faces"][face]}
        middle = sum((points[vertex] for vertex in corners), Vector()) / len(corners)
        for face in faces:
            first, *rest = (points[vertex] for vertex in build_data["faces"][face])
            normal = sum(((a - first).cross(b - first) for a, b in zip(rest, rest[1:])), Vector())
            if normal.length > 1e-6 and normal.dot(first - middle) <= 0:
                common.fail(f"face {face} of {part} is inside out in {shape}")


def export_shapes(path):
    """Write build.json and prove that its shapes are what Blender builds. Returns summary lines."""
    common.export_build(path, *build_shapes(), objects=list(PARTS))
    written = path.read_bytes()
    with tempfile.TemporaryDirectory() as folder:
        again = Path(folder) / path.name
        common.export_build(again, *build_shapes(), objects=list(PARTS))
        if again.read_bytes() != written:
            common.fail(f"{path.name} differs between two exports of the same model")
    if len(written) > MAX_BUILD_BYTES:
        common.fail(f"{path.name} is {len(written)} bytes, the limit is {MAX_BUILD_BYTES}")
    data = json.loads(written)
    proofs = []
    for shape in STAGES:
        objects = build(shape)
        faces = common.assert_shape_matches(data, shape, joined(objects.values()))
        assert_faces_outward(data, shape)
        # Each object must be exactly its own group, because a step outlines that group.
        for part, obj in objects.items():
            alone = {**data, "faces": [data["faces"][face] for face in data["groups"][part]]}
            common.assert_shape_matches(alone, shape, joined([obj]))
        proofs.append(f"shape {shape} equals Blender's: {faces} faces, {len(objects)} objects")
    return [*proofs, f"two exports of {path.name} are the same {len(written)} bytes"]


# What the lesson says about Blender.

# The keymap, the key with what is held, and what it must start.
KEYS = (
    ("Object Mode", "Shift A", "wm.call_menu", {"name": "VIEW3D_MT_add"}),
    ("Object Mode", "Shift D", "object.duplicate_move", {}),
    ("Object Mode", "Alt D", "object.duplicate_move_linked", {}),
    ("Object Mode", "Ctrl A", "wm.call_menu", {"name": "VIEW3D_MT_object_apply"}),
    ("Object Mode", "DEL", "object.delete", {"use_global": False, "confirm": False}),
    ("Object Mode", "M", "wm.call_menu", {"name": "OBJECT_MT_move_to_collection"}),
    ("Object Mode", "G", "transform.translate", {}),
    ("Object Mode", "R", "transform.rotate", {}),
    ("Object Mode", "S", "transform.resize", {}),
    ("Window", "F2", "wm.call_panel", {"name": "TOPBAR_PT_name", "keep_open": False}),
    ("Window", "Ctrl S", "wm.save_mainfile", {"show_save_modified_images_dialog": True}),
    ("3D View Generic", "N", "wm.context_toggle", {"data_path": "space_data.show_region_ui"}),
    ("Outliner", "DEL", "outliner.delete", {}),
)
# A menu, and a piece of its code that makes the entry the lesson names.
ENTRIES = (
    ("VIEW3D_MT_mesh_add", 'operator("mesh.primitive_cylinder_add", text="Cylinder"'),
    ("VIEW3D_MT_mesh_add", 'operator("mesh.primitive_cube_add", text="Cube"'),
    ("VIEW3D_MT_object", 'menu("VIEW3D_MT_object_apply")'),
    ("VIEW3D_MT_object_apply", 'text="Scale"'),
    ("VIEW3D_MT_object_apply", 'text="All Transforms"'),
    ("VIEW3D_MT_object", 'operator_menu_enum("object.origin_set", text="Set Origin"'),
    ("TOPBAR_MT_file_new", 'operator("wm.read_homefile", text="General"'),
)


def default_keys():
    """The keys of a new Blender, as {(keymap, key): [(operator, settings)]}, read as in lesson 1-03."""
    path = Path(bpy.utils.system_resource("SCRIPTS")) / "presets" / "keyconfig" / "keymap_data" / "blender_default.py"
    spec = importlib.util.spec_from_file_location("blender_default", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    found = {}
    for name, _where, content in module.generate_keymaps(module.Params(select_mouse="LEFTMOUSE")):
        for operator, event, extra in content["items"]:
            held = [key.capitalize() for key in ("ctrl", "shift", "alt") if event.get(key)]
            settings = dict((extra or {}).get("properties", []))
            found.setdefault((name, " ".join([*held, event["type"]])), []).append((operator, settings))
    return found


def prove_facts():
    """The keys, menus and numbers of the lesson, tried in this Blender. Returns summary lines."""
    import bl_ui  # noqa: F401, Blender's interface, which is only there inside Blender

    keys = default_keys()
    for keymap, key, operator, settings in KEYS:
        if (operator, settings) not in keys.get((keymap, key), []):
            common.fail(f"{key} in {keymap} starts {keys.get((keymap, key))}, expected {operator} {settings}")
    for name, code in ENTRIES:
        if code not in inspect.getsource(getattr(bpy.types, name)):
            common.fail(f"{name} has no {code}")
    facts = [f"{len(KEYS)} keys and {len(ENTRIES)} menu entries are Blender's"]
    for operator, settings in (
        (bpy.ops.mesh.primitive_cube_add, ["Size"]),
        (bpy.ops.mesh.primitive_cylinder_add, ["Vertices", "Radius", "Depth"]),
    ):
        kind = operator.get_rna_type()
        shown = [prop.name for prop in kind.properties if prop.type in {"INT", "FLOAT"} and not prop.is_array and not prop.is_hidden]
        facts.append(expect(f"the panel {kind.name} has", shown, settings))

    origins = [item.name for item in bpy.ops.object.origin_set.get_rna_type().properties["type"].enum_items]
    facts.append(expect("Set Origin has Origin to Geometry", "Origin to Geometry" in origins, True))
    gray_cube()
    facts.append(expect("the gray cube measures", rounded(get("Cube").dimensions), (2, 2, 2)))
    facts.append(expect("  and is selected", [obj.name for obj in bpy.context.selected_objects], ["Cube"]))
    build("shrunk")
    facts.append(expect("  after S, 0.75 it measures", rounded(get("Cube").dimensions), (1.5, 1.5, 1.5)))
    facts.append(expect("  and its Scale says", rounded(get("Cube").scale), (0.75, 0.75, 0.75)))
    objects = build("small_half")
    low = min((objects["small"].matrix_world @ vert.co).z for vert in objects["small"].data.vertices)
    facts.append(expect("the halved copy stands at the height", round(low, 4), 1))
    build("top_copy")
    facts.append(expect("Shift + D and Enter on Barrel 2 makes", bpy.context.object.name, "Barrel 2.001"))
    pile()
    for name in ALL:
        expect(f"Location of {name}", rounded(get(name).location), rounded(PLACES[name]))
        expect(f"Scale of {name}", rounded(get(name).scale), (1, 1, 1))
    facts.append(expect("the Small Crate is turned", round(degrees(get(SMALL).rotation_euler.z), 3), 30))
    facts.append(expect("Collection then holds", sorted(bpy.data.collections["Collection"].objects.keys()), ["Camera", "Light"]))
    click(CRATE)
    apply(location=True, rotation=True)
    facts.append(expect("after Ctrl + A, All Transforms, Location says", rounded(get(CRATE).location), (0, 0, 0)))
    build("crate")
    copy(3, "Y", linked=True)
    facts.append(expect("Alt + D shares the mesh", bpy.context.object.data == get(CRATE).data, True))
    return facts


def prove_selection(lesson):
    """Every step and action outlines the objects that are selected in Blender then. Returns a summary line."""
    lines = 0
    for number, step in enumerate(lesson["steps"], 1):
        names = {part: obj.name for part, obj in follow(number).items()}
        common.assert_objects_selected(step, names, f"step {number}")
        lines += common.assert_outliner(step, f"step {number}")
    actions = 0
    for hotspot in lesson["hotspots"]:
        shown, model = {}, lesson["steps"][0]["model"]
        for number, action in enumerate(hotspot.get("make", []), 1):
            model = action.get("model", model)
            if "select" in action:
                shown = {key: action[key] for key in ("select", "active") if key in action}
            names = {part: obj.name for part, obj in build(model).items()}
            common.assert_objects_selected(shown, names, f"action {number} of {hotspot['id']}")
            actions += 1
    return f"{len(lesson['steps'])} steps and {actions} actions select what is selected in Blender. {lines} lines of the Outliner are Blender's"


# The checks.


def make_again(name):
    """Delete the object if it is there, and make it with the size it needs."""
    if name in bpy.context.scene.objects:
        delete(name)
    add_cube(SIZES[name]) if name in SIZES else add_barrel()
    rename(name)


def follow_hint(rule, detail, check, called, tries):
    """Do what the hint of a failed check says. `called` maps a missing name to the object that needs it.

    `tries` is how often this check already failed after its hint was followed. The hints about a
    place then say to set the origins, and at last to make the objects again.
    """
    quoted = re.findall(r'"([^"]+)"', detail)
    at = {name: obj.location for name in ALL if (obj := bpy.context.scene.objects.get(name))}
    if tries and "Set Origin" in check["hint"]:
        for name in at:
            click(name)
            bpy.ops.object.origin_set(type="ORIGIN_GEOMETRY")
    if tries > 1 and "make" in check["hint"].rsplit(". ", 1)[-1]:
        for name in {quoted[0], check.get("other", quoted[0])}:
            make_again(name)
    update()
    at = {name: get(name).location for name in at}

    def beside(name, x, y, turn=(0, 0, 0)):
        item_tab(BIG, rotation=(0, 0, 0))
        item_tab(name, location=(at[BIG].x + x, at[BIG].y + y, 0.5), rotation=turn)

    if rule == "objects_named":
        name = quoted[0]
        if name in called and called[name] in bpy.context.scene.objects:
            click(called[name])
            rename(name)
        else:
            make_again(name)
    elif rule == "own_meshes":
        delete(quoted[0])
        click(quoted[1])
        copy()
        rename(quoted[0])
    elif rule == "box_shape":
        name = check["name"]
        if "not a plain box" in detail:
            make_again(name)
        else:
            item_tab(name, dimensions=(SIZES[name],) * 3)
            apply()
    elif check.get("check") == "round_shape":
        make_again(quoted[0])
    elif check.get("check") == "scale_applied":
        click(quoted[0])
        apply()
    elif rule == "stands_on_grid":
        for name in at:
            tilted = (0, 0, None) if name == BIG and "tilted" in detail else None
            item_tab(name, location=(None, None, PLACES[name][2]), rotation=tilted)
    elif rule == "stands_beside":
        beside(CRATE, 1.25, 0)
    elif rule == "stands_on":
        name, other = check["name"], check["other"]
        item_tab(name, location=(at[other].x, at[other].y, PLACES[name][2]), rotation=(0, 0, None))
    elif rule == "turned_from":
        item_tab(SMALL, rotation=(0, 0, degrees(get(CRATE).rotation_euler.z) + 30))
    elif check.get("check") == "stands_beside":
        beside(ONE, -0.4, -1.15)
        beside(TWO, 0.4, -1.15)
    elif rule == "stands_free":
        strangers = [name for name in quoted if name not in ALL]
        if strangers:
            delete(*strangers)
        else:
            beside(ONE, -0.4, -1.15)
            beside(TWO, 0.4, -1.15)
            beside(CRATE, 1.25, 0)
            item_tab(SMALL, location=(at[CRATE].x, at[CRATE].y, None))
    elif rule == "collection_holds":
        for name in check["names"]:
            click(name)
            press_m(check["collection"])
        for name in re.findall(r'"([^"]+)" is in "[^"]+" and does not belong', detail):
            click(name)
            press_m("Scene Collection")
    elif rule == "no_parents":
        for name in re.findall(r'"([^"]+)" is a child of', detail):
            click(name)
            bpy.ops.object.parent_clear(type="CLEAR_KEEP_TRANSFORM")
        update()
    elif rule == "all_shown":
        # One thing at a time: an object, or the collection that hides it.
        line = bpy.context.view_layer.layer_collection.children.get(quoted[-1])
        if line:
            line.exclude = line.hide_viewport = False
        else:
            get(quoted[0]).hide_set(False)
        update()
    elif rule == "nothing_else":
        for name in quoted:
            get(name).hide_set(False)  # the Outliner deletes a hidden object too, and the viewport does not
        delete(*quoted)
    elif rule == "file_saved":
        save_the_stack()
    else:
        common.fail(f"no hint is known for {rule}")


def mend(lesson, called):
    """Follow the hint of the first failed check until every check passes.

    Returns how many hints that took, and what went wrong if they did not help.
    """
    tries = {}
    for count in range(20):
        results = common.run_checks(bpy.context, lesson)
        failed = next((number for number, result in enumerate(results) if not result["ok"]), None)
        if failed is None:
            return count, None
        check, result = lesson["checks"][failed], results[failed]
        if not result["hint"]:
            return count, f"the first failed check, {result['label']}, shows no hint"
        follow_hint(check["rule"], result["detail"], check, called, tries.get(failed, 0))
        tries[failed] = tries.get(failed, 0) + 1
    return count, f"20 hints did not help. The last was for {result['label']}: {result['detail']}"


def move_all(matrix, names=ALL):
    for name in names:
        get(name).matrix_world = matrix @ get(name).matrix_world
    update()


def by_scaling():
    """A learner who makes everything from new shapes of 2 m with S, and applies at the end."""
    gray_cube()
    delete("Cube")
    for name in reversed(ALL):
        if name in SIZES:
            add_cube()
            press_s(SIZES[name] / 2)
        else:
            add_barrel(radius=1, depth=2)
            press_s(0.4)
            press_s(0.5 / 0.4, "Z")
        rename(name)
        item_tab(name, location=PLACES[name], rotation=(0, 0, 30 if name == SMALL else 0))
    click(*ALL)
    apply()
    sort_the_pile()


def prove_checks(lesson):
    """Good stacks pass. Each wrong one fails, and its hints lead to a good one. Returns summary lines."""
    proofs, wrong = [], []

    def passes(what, make=pile, change=None):
        make()
        if change:
            change()
        save_the_stack()
        update()
        failed = [f"{r['label']}: {r['detail']}" for r in common.run_checks(bpy.context, lesson) if not r["ok"]]
        if failed:
            wrong.append(f"{what} should pass, and fails: {failed}")
        proofs.append(f"passes: {what}")

    def fails(what, wanted, change, make=pile, called=None, saved=True):
        """`wanted` is a piece of what each failed check says, in order."""
        make()
        change()
        if saved:
            save_the_stack()
        update()
        results = common.run_checks(bpy.context, lesson)
        failed = [r["detail"] for r in results if not r["ok"]]
        if len(failed) != len(wanted) or not all(piece in detail for piece, detail in zip(wanted, failed)):
            wrong.append(f"{what} fails with {json.dumps(failed, indent=1)}\nexpected {json.dumps(wanted, indent=1)}")
        count, problem = mend(lesson, called or {})
        if problem:
            wrong.append(f"{what}: {problem}")
        proofs.append(f"fails: {what} ({'; '.join(failed)}). Right after {count} {'hint' if count == 1 else 'hints'}")

    # The plan itself, stage by stage: only the end of it passes.
    for number in range(1, len(lesson["steps"])):
        follow(number)
        if all(result["ok"] for result in common.run_checks(bpy.context, lesson)):
            common.fail(f"all checks pass after step {number}")
    left = [check["label"] for check, result in zip(lesson["checks"], common.run_checks(bpy.context, lesson)) if not result["ok"]]
    wanted = [check["label"] for check in lesson["checks"] if check["rule"] == "file_saved"]
    proofs.append(expect(f"checks that fail after step {number}, where the stack is sorted and not saved", left, wanted))
    follow(len(lesson["steps"]))
    left = [result["label"] for result in common.run_checks(bpy.context, lesson) if not result["ok"]]
    proofs.append(expect("checks that fail at the end of the plan, and only there none do", left, []))

    turn = Matrix.Rotation(radians(37), 4, "Z")
    passes("the stack somewhere else", change=lambda: move_all(Matrix.Translation((6, -4, 0))))
    passes("the stack turned as a whole", change=lambda: move_all(Matrix.Translation((2, 3, 0)) @ turn))
    passes("made with S from shapes of 2 m, top first", make=by_scaling)

    def all_transforms():
        click(*ALL)
        apply(location=True, rotation=True)

    passes("All Transforms applied", change=all_transforms)
    passes("one collection inside the other", change=lambda: nest("Crates", "Barrels"))

    def other_sides():
        item_tab(CRATE, location=(0.2, 1.25, 0.5))
        item_tab(SMALL, location=(0.2, 1.25, 1.25), rotation=(0, 0, -30))
        item_tab(ONE, location=(-1.15, 0, 0.5), rotation=(0, 0, 90))
        item_tab(TWO, location=(1.15, 0.3, 0.5))

    passes("the Crate and the barrels at other sides, the Small Crate turned the other way", change=other_sides)

    def quarter_turns():
        item_tab(CRATE, rotation=(0, 90, 180))
        item_tab(SMALL, rotation=(0, 0, 120))
        item_tab(TOP, rotation=(180, 0, 11))

    passes("crates turned a quarter and a barrel upside down", change=quarter_turns)
    passes("the Crate still in Edit Mode", change=lambda: (click(CRATE), bpy.ops.object.mode_set(mode="EDIT")))
    passes("no camera and no light", change=lambda: delete("Camera", "Light"))

    # Floating, sunk, lying and tilted.
    lifted, below = "m above the top", "m below the top"
    fails("the Small Crate floats", [f"0.20 {lifted}"], lambda: item_tab(SMALL, location=(None, None, 1.45)))
    fails("the Small Crate at the height of a crate of 1 m", [f"0.25 {lifted}"], lambda: item_tab(SMALL, location=(None, None, 1.5)))
    fails("the Top Barrel sunk a little", [f"0.10 {below}", "overlap"], lambda: item_tab(TOP, location=(None, None, 1.9)))
    fails("the whole stack half a crate too low", ["0.75 m below the grid"], lambda: move_all(Matrix.Translation((0, 0, -0.75))))
    fails(
        "the Big Crate left at the height 0",
        ["0.75 m below the grid", "0.75 m higher than", "0.75 m above the top", "0.75 m higher than"],
        lambda: item_tab(BIG, location=(None, None, 0)),
    )
    fails("the Crate left at the height 0", ["0.50 m lower", "0.50 m above the top"], lambda: item_tab(CRATE, location=(None, None, 0)))
    fails("Barrel 2 floats", ['"Barrel 2" is 0.30 m higher'], lambda: item_tab(TWO, location=(None, None, 0.8)))
    fails("the Top Barrel lies on its side", ['"Top Barrel" is tilted'], lambda: item_tab(TOP, rotation=(90, 0, 0)))
    fails("Barrel 1 lies on the grid", ['"Barrel 1" is tilted'], lambda: item_tab(ONE, location=(-0.6, -1.15, 0.4), rotation=(0, 90, 0)))
    fails("the Big Crate tilted", [*["tilted"] * 4, "overlap"], lambda: item_tab(BIG, rotation=(20, 0, 0)))
    fails("the Small Crate not turned", ["run the same way"], lambda: item_tab(SMALL, rotation=(0, 0, 0)))
    fails("the Small Crate turned 45 degrees", ["turned 45 degrees"], lambda: item_tab(SMALL, rotation=(0, 0, 45)))


    def without_locations():
        click(*ALL)
        apply(location=True, rotation=True)
        click(SMALL)
        press_g(0.3, "Z")

    # The numbers of the hint lead nowhere here, so its last sentences have to.
    fails("All Transforms applied and then the Small Crate lifted", [f"0.30 {lifted}"], without_locations)
    fails("the Small Crate turned 45 degrees, and the rotation applied", ["turned 45 degrees"], lambda: (
        item_tab(SMALL, rotation=(0, 0, 45)), apply(rotation=True)))
    fails("the Big Crate tilted, and the rotation applied", [*["tilted"] * 4, "overlap"], lambda: (
        item_tab(BIG, rotation=(20, 0, 0)), apply(rotation=True)))
    fails("the Crate turned 20 degrees, and the rotation applied", ["turned 20 degrees", "turned 10 degrees"], lambda: (
        item_tab(CRATE, rotation=(0, 0, 20)), apply(rotation=True)))

    # Beside each other.
    fails("a gap between the two crates", ["gap of 0.15 m", "0.15 m to the side"], lambda: item_tab(CRATE, location=(1.4, 0, 0.5)))
    fails("the Crate goes into the Big Crate", ["0.15 m into", "0.15 m to the side"], lambda: item_tab(CRATE, location=(1.1, 0, 0.5)))
    fails("a barrel away from the crate", ['gap of 0.45 m between "Barrel 1"'], lambda: item_tab(ONE, location=(-0.4, -1.6, 0.5)))
    fails("a barrel goes into the crate", ['"Barrel 1" goes 0.15 m into', "overlap"], lambda: item_tab(ONE, location=(-0.4, -1, 0.5)))
    fails("the two barrels in the same place", ["overlap"], lambda: item_tab(TWO, location=PLACES[ONE]))
    fails("the Crate in front, inside a barrel", ["overlap"], lambda: (
        item_tab(CRATE, location=(0.2, -1.25, 0.5)), item_tab(SMALL, location=(0.2, -1.25, 1.25))))
    fails("the Small Crate on the Big Crate", [f"0.50 {lifted}", "overlap"], lambda: item_tab(SMALL, location=(0, 0, 1.75)))

    # Missing, extra and names.
    missing = 'No object named "{}" in this scene'
    fails("no Barrel 2", [missing.format(TWO)] * 9, lambda: delete(TWO))
    fails("no Small Crate", [missing.format(SMALL)] * 10, lambda: delete(SMALL))
    fails("an extra barrel", ['"Barrel 2.001" is in "Barrels" and does not', '"Barrel 2.001" does not belong here'], lambda: (click(TWO), copy(1, "X")))
    fails("the gray cube left inside", ['"Cube"'] * 2, lambda: add_cube())
    fails(
        "names in small letters",
        ['There is one named "small crate"', *[missing.format(SMALL)] * 9],
        lambda: (click(SMALL), rename("small crate")),
        called={SMALL: "small crate"},
    )

    def default_names():
        for name, old in (*zip(CRATES, ("Cube", "Cube.001", "Cube.002")), *zip(BARRELS, ("Cylinder", "Cylinder.001", "Cylinder.002"))):
            get(name).name = old

    names = dict(zip((*CRATES, *BARRELS), ("Cube", "Cube.001", "Cube.002", "Cylinder", "Cylinder.001", "Cylinder.002")))
    fails("Blender's own names kept", ["Also missing", *["No object named"] * 18], default_names, called=names)

    def swap():
        get(TOP).name = "Free"
        get(ONE).name = TOP
        get("Free").name = ONE

    fails("the names of two barrels swapped", [f"1.50 {below}", "1.50 m higher"], swap)

    # Sizes and scale.
    fails("the Small Crate without its scale applied", ['"Small Crate": Scale is (0.500'], lambda: (
        delete(SMALL), click(CRATE), copy(0.75, "Z"), press_s(0.5), press_r(30), rename(SMALL)))
    fails("the Small Crate still 1 m", ["measures 1.00", "Scale is (2.000", f"0.25 {below}"], lambda: item_tab(SMALL, dimensions=(1, 1, 1)))
    fails("the Big Crate of 2 m, standing on the grid", ["measures 2.00", "0.25 m into", "0.50 m below the top", "0.25 m into", "overlap"], lambda: (
        click(BIG), press_g(0.25, "Z"), press_s(2 / 1.5), apply()))
    fails("barrels with 32 sides", ['"Barrel 1" has 32 sides'], lambda: [
        (delete(name), add_barrel(PLACES[name], vertices=32), rename(name), press_m("Barrels")) for name in BARRELS])
    fails("a barrel of 2 m", ["depth of 2.00 m", "0.50 m lower"], lambda: (
        delete(ONE), add_barrel(PLACES[ONE], depth=2), rename(ONE), press_m("Barrels")))
    fails("a cylinder named Crate", ['"Crate" is not a plain box', "turned 6 degrees", "turned 24 degrees"], lambda: (
        delete(CRATE), add_barrel(PLACES[CRATE], vertices=32, radius=0.5), rename(CRATE), press_m("Crates")))

    # Linked copies.
    fails("Barrel 2 copied with Alt + D", ['"Barrel 2" is a linked copy of "Barrel 1"'], lambda: (
        delete(TWO), click(ONE), copy(0.8, "X", linked=True), rename(TWO)))
    fails("all barrels copied with Alt + D", ['"Top Barrel" is a linked copy of "Barrel 1"'], lambda: (
        delete(TWO, TOP), click(ONE), copy(0.8, "X", linked=True), rename(TWO),
        copy(linked=True), item_tab(bpy.context.object.name, location=PLACES[TOP]), rename(TOP)))
    fails("the Small Crate copied with Alt + D", ['"Small Crate" is a linked copy of "Crate"', '"Small Crate": Scale is'], lambda: (
        delete(SMALL), click(CRATE), copy(0.75, "Z", linked=True), press_s(0.5), press_r(30), rename(SMALL)))

    # Sorted, hidden and left over.
    fails("nothing sorted", ['No collection named "Crates"', 'No collection named "Barrels"'], lambda: None, make=lambda: build("pile"))
    fails("a barrel among the crates", ['"Top Barrel" is in "Crates" and does not', '"Top Barrel" is not in "Barrels". It is in "Crates"'], lambda: (
        click(TOP), press_m("Crates")))
    fails("the camera among the crates", ['"Camera" is in "Crates"'], lambda: (click("Camera"), press_m("Crates")))
    fails("a crate hidden with H", ['"Small Crate" is hidden'], lambda: get(SMALL).hide_set(True))

    def no_tick():
        bpy.context.view_layer.layer_collection.children["Barrels"].exclude = True

    fails("the collection of the barrels without its tick", ['"Barrel 1" is hidden. "Barrels" has no tick'], no_tick)

    def dropped_on():
        """A name dropped on another object in the Outliner. Blender keeps the object in its place."""
        click(CRATE, BIG)
        bpy.ops.object.parent_set(type="OBJECT", keep_transform=True)

    fails("the Crate a child of the Big Crate", ['"Crate" is a child of "Big Crate"'], dropped_on)
    fails("a gray cube left beside the stack", ['"Cube" does not belong here'], lambda: (add_cube(2, (6, 0, 1)), press_m("Collection")))
    fails("a hidden cube", ['"Cube" (hidden)'], lambda: (
        add_cube(2, (6, 0, 1)), press_m("Collection"), get("Cube").hide_set(True)))
    fails("a stack that was never saved", ["never saved"], lambda: None, saved=False)
    if wrong:
        common.fail("\n".join(wrong))
    return proofs


def nest(inner, outer):
    top = bpy.context.scene.collection
    top.children.unlink(bpy.data.collections[inner])
    bpy.data.collections[outer].children.link(bpy.data.collections[inner])


def check_hotspots(lesson):
    """Returns how many hotspots each shape in the steps and the goal has."""
    counts = {}
    for model in sorted(common.lesson_models(lesson)):
        # On a line of its own: `build` opens a new file, and what was read from bpy.data before is gone.
        mesh = joined(build(model).values())
        obj = bpy.data.objects.new("Joined", mesh)
        bpy.context.scene.collection.objects.link(obj)
        update()
        counts[model] = common.assert_hotspots_on_surface(lesson, model, obj, max_distance=0.001)
        if not counts[model]:
            common.fail(f"{model} has no hotspot")
    return counts


def main():
    lesson = common.load_lesson(LESSON_ID)
    ASSETS.mkdir(parents=True, exist_ok=True)
    build_file = ASSETS / "build.json"
    proofs = [*export_shapes(build_file), *prove_facts(), prove_selection(lesson), *prove_checks(lesson)]
    on_surface = check_hotspots(lesson)
    print(f"\nLesson {LESSON_ID}")
    for proof in proofs:
        print(f"  {proof}")
    for model, count in on_surface.items():
        print(f"  hotspots on the surface of {model}: {count}")
    print(f"  wrote {build_file.name}: {build_file.stat().st_size} bytes")


main()
