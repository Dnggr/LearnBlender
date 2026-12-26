"""Builds the scenes of lesson 1-03, proves its checks work and exports its shapes.

The steps make two posts out of one cylinder and its copy. The exercise asks for a barrel
and two crates, so the posts must fail it. This lesson works in Object Mode with several
objects, in Blender's own new file, so it has no starter file. The site draws one mesh:
each object is a part of it that is joined to nothing, and folded to a point while the
object does not exist.

A change in the panel in the corner is Blender undoing the last operator and running it
again with the new number. `adjust` does the same.

Run it with `node scripts/run-blender.mjs solutions/1-03-add-objects.py`, then `node scripts/sync-lessons.mjs`.
"""

import importlib.util
import json
import re
import sys
import tempfile
import time
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))

import common  # noqa: E402

LESSON_ID = "1-03-add-objects"
ASSETS = common.repo_root() / "lessons" / "assets" / LESSON_ID
MAX_BUILD_BYTES = 60_000

ROUND = 32  # the sides a new cylinder has
ADD = {
    "cylinder": bpy.ops.mesh.primitive_cylinder_add,
    "cube": bpy.ops.mesh.primitive_cube_add,
    "sphere": bpy.ops.mesh.primitive_uv_sphere_add,
    "cone": bpy.ops.mesh.primitive_cone_add,
    "circle": bpy.ops.mesh.primitive_circle_add,
}
POST = {"location": (3, 0, 0), "vertices": 8, "radius": 0.5}
COPY_BY = -6  # how far the copy of the post goes along X
BARREL = {"vertices": 12, "radius": 0.4, "depth": 1}
CRATE = {"size": 1, "location": (1.5, 0, 0)}

BARREL_SHAPE = "The barrel has 12 sides, a radius of 0.4 m and a depth of 1 m"
CRATE_SHAPE = "The crate is a cube of 1 m"
TWO_CRATES = "There are two crates of the same size"
CRATE_FREE = "No crate is inside another object"
BARREL_FREE = "The barrel is not inside another object"
NOTHING_ELSE = "Nothing else is in the scene"
NO_COPY = '1 object has the shape and size of "Crate", needs 2'
EXTRA = "{} does not belong here"


def expect(what, found, wanted):
    if found != wanted:
        common.fail(f"{what}: found {found}, expected {wanted}")
    return f"{what}: {found}"


# What the learner's keys do, with the operators those keys start.


def new_file():
    """File > New > General."""
    bpy.ops.wm.read_factory_settings()


def update():
    bpy.context.view_layer.update()


def meshes():
    return [obj for obj in bpy.context.scene.objects if obj.type == "MESH"]


def names():
    return sorted(obj.name for obj in meshes())


def picked():
    """The names of the selected objects, and of the active one."""
    active = bpy.context.view_layer.objects.active
    return sorted(obj.name for obj in bpy.context.selected_objects), active and active.name


def in_viewport():
    """Some operators need a 3D viewport to run in, also without a window."""
    window = bpy.context.window_manager.windows[0]
    area = next(area for area in window.screen.areas if area.type == "VIEW_3D")
    region = next(region for region in area.regions if region.type == "WINDOW")
    return bpy.context.temp_override(window=window, area=area, region=region)


def click(name):
    """A click on an object, or on its name in the Outliner."""
    bpy.ops.object.select_all(action="DESELECT")
    obj = bpy.context.scene.objects[name]
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    return obj


def add(kind, **settings):
    """Shift + A, Mesh and a shape, then the panel in the corner."""
    ADD[kind](**settings)
    update()
    return bpy.context.object


def adjust(kind, **settings):
    """Change a number in the panel: the object is made again with the settings given so far."""
    obj = bpy.context.object
    data = obj.data
    bpy.data.objects.remove(obj)
    bpy.data.meshes.remove(data)
    return add(kind, **settings)


def rename(name):
    """F2, the name and Enter. The mesh inside keeps the name it had."""
    bpy.context.object.name = name
    return bpy.context.object


def copy(x=0.0, linked=False):
    """Shift + D, X, a number and Enter. Without a number, Esc: the move stops and the copy stays.

    `linked` is Alt + D, which makes an object that shares the mesh of the first one.
    """
    duplicate = bpy.ops.object.duplicate_move_linked if linked else bpy.ops.object.duplicate_move
    duplicate(TRANSFORM_OT_translate={"value": (x, 0, 0), "constraint_axis": (True, False, False)})
    update()
    return bpy.context.object


def move(x):
    """G, X, a number and Enter."""
    bpy.ops.transform.translate(value=(x, 0, 0), constraint_axis=(True, False, False))
    update()


def delete(*unwanted):
    """Click an object and press Delete. Without a name, what is selected is deleted."""
    for name in unwanted:
        click(name)
        bpy.ops.object.delete(confirm=False)
    if not unwanted:
        bpy.ops.object.delete(confirm=False)
    update()


def follow(last):
    """Do the lesson's steps 1 to `last`. What each step says about the objects is checked here."""

    def check(step, objects, selected):
        expect(f"mesh objects after step {step}", names(), objects)
        expect(f"selected after step {step}", picked(), ([selected] if selected else [], selected))

    def place(step, name, wanted):
        found = tuple(round(value, 4) + 0.0 for value in bpy.context.scene.objects[name].location)
        expect(f"place of {name} after step {step}", found, wanted)

    # Step 1 is the new file, in which the cube is selected. Step 2 only opens the Add menu.
    new_file()
    check(1, ["Cube"], "Cube")
    if last >= 3:
        cylinder = add("cylinder")
        check(3, ["Cube", "Cylinder"], "Cylinder")
        place(3, "Cylinder", (0, 0, 0))
        expect("size of the new cylinder", tuple(round(size, 3) for size in cylinder.dimensions), (2, 2, 2))
        expect("faces of the new cylinder", len(cylinder.data.polygons), ROUND + 2)
    # Step 4 only finds the panel.
    for step, setting in ((5, "location"), (6, "vertices"), (7, "radius")):
        if last >= step:
            given = {key: POST[key] for key in list(POST)[: list(POST).index(setting) + 1]}
            adjust("cylinder", **given)
            check(step, ["Cube", "Cylinder"], "Cylinder")
            place(step, "Cylinder", (3, 0, 0))
    if last >= 8:
        rename("Post")
        check(8, ["Cube", "Post"], "Post")
    if last >= 9:
        # While the copy follows the mouse it has not moved yet.
        copy()
        check(9, ["Cube", "Post", "Post.001"], "Post.001")
        place(9, "Post.001", (3, 0, 0))
    if last >= 10:
        move(COPY_BY)
        check(10, ["Cube", "Post", "Post.001"], "Post.001")
        place(10, "Post.001", (-3, 0, 0))
        place(10, "Post", (3, 0, 0))
    if last >= 11:
        rename("Post 2")
        check(11, ["Cube", "Post", "Post 2"], "Post 2")
    if last >= 12:
        click("Cube")
        check(12, ["Cube", "Post", "Post 2"], "Cube")
    if last >= 13:
        delete()
        check(13, ["Post", "Post 2"], None)
    cursor = bpy.context.scene.cursor
    if last >= 14:
        # Shift + Right Click: the 3D cursor goes where the click was, and turns to face the view.
        cursor.location = (2, -3, 0)
        cursor.rotation_euler = (0.5, 0.2, 0.1)
    if last >= 15:
        with in_viewport():
            bpy.ops.view3d.view_all(center=True)
        found = [round(value, 4) + 0.0 for value in (*cursor.location, *cursor.rotation_euler)]
        expect("the 3D cursor after Shift + C", found, [0] * 6)
        check(15, ["Post", "Post 2"], None)


def goods(barrel=None, crate=None, second=1.5, keep_cube=False):
    """The exercise the way the last hint gives it, with other settings where they are given."""
    new_file()
    if not keep_cube:
        delete("Cube")
    if barrel is not False:
        add("cylinder", **{**BARREL, **(barrel or {})})
        rename("Barrel")
    if crate is not False:
        add("cube", **{**CRATE, **(crate or {})})
        rename("Crate")
        if second is not None:
            copy(second)


# The lesson's shapes, as Blender builds them. The export and the hotspots are checked against these.
MODELS = {
    "cube": lambda: follow(1),
    "inside": lambda: follow(3),
    "beside": lambda: follow(5),
    "eight": lambda: follow(6),
    "post": lambda: follow(8),
    "doubled": lambda: follow(9),
    "pair": lambda: follow(12),
    "gate": lambda: follow(13),
    "goods": goods,
}

# Which object each part of the site's mesh is, in each shape. A part that is not named has
# no object there. It is folded to a point where it will grow, or where it was.
PARTS = {"cube": 0, "post": ROUND, "post_copy": ROUND, "second_crate": 0}
OBJECTS = {
    "cube": {"cube": "Cube"},
    "inside": {"cube": "Cube", "post": "Cylinder"},
    "beside": {"cube": "Cube", "post": "Cylinder"},
    "eight": {"cube": "Cube", "post": "Cylinder"},
    "post": {"cube": "Cube", "post": "Post"},
    "doubled": {"cube": "Cube", "post": "Post", "post_copy": "Post.001"},
    "pair": {"cube": "Cube", "post": "Post", "post_copy": "Post 2"},
    "gate": {"post": "Post", "post_copy": "Post 2"},
    "goods": {"post": "Barrel", "cube": "Crate", "second_crate": "Crate.001"},
}
FOLDED = {"post_copy": (3, 0, 0)}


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
    """Where the vertices of a part go. A cylinder with fewer sides has several in each corner."""
    verts = obj.data.vertices
    if not sides:
        # The cube of a new file has its corners in another order than one from the Add menu.
        verts = sorted(verts, key=lambda vert: tuple(vert.co))
    points = [tuple(obj.matrix_world @ vert.co) for vert in verts]
    if not sides:
        return points
    # Blender makes a cylinder as pairs of a bottom and a top vertex, going round.
    has = len(points) // 2
    return [points[2 * (number // 2 * has // sides) + number % 2] for number in range(2 * sides)]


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
        obj = add("cylinder", vertices=sides) if sides else add("cube")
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
        shape: [
            point
            for part in PARTS
            for point in parts.get(part, [FOLDED.get(part, (0, 0, 0))] * counts[part])
        ]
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
    with tempfile.TemporaryDirectory() as folder:
        again = Path(folder) / path.name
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
KEYS = (
    ("Object Mode", "Shift A", "wm.call_menu", {"name": "VIEW3D_MT_add"}),
    ("Object Mode", "Shift D", "object.duplicate_move", {}),
    ("Object Mode", "X", "object.delete", {"use_global": False}),
    ("Object Mode", "DEL", "object.delete", {"use_global": False, "confirm": False}),
    ("Object Mode", "G", "transform.translate", {}),
    ("Object Non-modal", "TAB", "object.mode_set", {"mode": "EDIT", "toggle": True}),
    ("Window", "F2", "wm.call_panel", {"name": "TOPBAR_PT_name", "keep_open": False}),
    ("Screen", "F9", "screen.redo_last", {}),
    ("Screen", "Ctrl Z", "ed.undo", {}),
    ("3D View", "Shift RIGHTMOUSE", "view3d.cursor3d", {}),
    ("3D View", "Shift C", "view3d.view_all", {"center": True}),
    ("3D View Generic", "N", "wm.context_toggle", {"data_path": "space_data.show_region_ui"}),
    ("Outliner", "LEFTMOUSE DOUBLE_CLICK", "outliner.item_rename", {}),
    ("Outliner", "DEL", "outliner.delete", {}),
)
# What the lesson calls the menus and panels, as Blender's own interface code names them.
LABELS = (
    ("VIEW3D_MT_add", "Add"),
    ("VIEW3D_MT_mesh_add", "Mesh"),
    ("VIEW3D_MT_object", "Object"),
    ("VIEW3D_MT_view", "View"),
    ("VIEW3D_MT_view_align", "Align View"),
    ("TOPBAR_MT_file", "File"),
    ("TOPBAR_MT_edit", "Edit"),
    ("TOPBAR_PT_name", "Rename Active Item"),
)
# A menu, and a piece of its code that makes the entry the lesson names.
ENTRIES = (
    ("VIEW3D_MT_mesh_add", 'operator("mesh.primitive_cylinder_add", text="Cylinder"'),
    ("VIEW3D_MT_mesh_add", 'operator("mesh.primitive_cube_add", text="Cube"'),
    ("VIEW3D_MT_object", 'operator("object.duplicate_move")'),
    ("VIEW3D_MT_object", 'operator("object.delete", text="Delete")'),
    ("VIEW3D_MT_view_align", 'operator("view3d.view_all", text="Center Cursor and Frame All").center = True'),
    ("TOPBAR_MT_file", 'menu("TOPBAR_MT_file_new", text="New"'),
    ("TOPBAR_MT_file_new", 'operator("wm.read_homefile", text="General"'),
    ("TOPBAR_MT_edit", 'operator("wm.call_panel", text="Rename Active Item...")'),
    ("TOPBAR_PT_name", "row.activate_init = True"),
    ("TOPBAR_PT_name", 'layout.label(text="Object Name")'),
)
# Words of boxes that Blender draws itself, so they are only in the program.
WORDS = (b"Delete selected objects?", b"Don't Save")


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
    """The keys, menus and panels the lesson names are the ones this Blender has. Returns summary lines."""
    import bl_ui  # noqa: F401, Blender's interface, which is only there inside Blender
    import inspect

    keys = default_keys()
    for keymap, key, operator, settings in KEYS:
        # Another editor may use the key too, so it is enough that this is among them.
        if (operator, settings) not in keys.get((keymap, key), []):
            common.fail(f"{key} in {keymap} starts {keys.get((keymap, key))}, expected {operator} {settings}")
    for name, label in LABELS:
        expect(f"the name of {name}", getattr(bpy.types, name).bl_label, label)
    for name, code in ENTRIES:
        if code not in inspect.getsource(getattr(bpy.types, name)):
            common.fail(f"{name} has no {code}")
    names_of = {
        "Add Cylinder": ADD["cylinder"],
        "Add Cube": ADD["cube"],
        "Duplicate Objects": bpy.ops.object.duplicate_move,
        "Delete": bpy.ops.object.delete,
    }
    for name, operator in names_of.items():
        expect("the name of an operator", operator.get_rna_type().name, name)
    asks = bpy.ops.object.delete.get_rna_type().properties["confirm"].default
    expect("X asks before it deletes", asks, True)
    hud = bpy.types.SpaceView3D.bl_rna.properties["show_region_hud"]
    expect("the name of the panel in the corner", hud.name, "Adjust Last Operation")
    program = Path(bpy.app.binary_path).read_bytes()
    for words in WORDS:
        if words not in program:
            common.fail(f"this Blender never says {words.decode()}")
    return [
        f"{len(KEYS)} keys start what the lesson says",
        f"{len(LABELS) + len(ENTRIES) + len(names_of) + 1} names of menus, entries and panels are Blender's",
        "Blender has the words " + " and ".join(f'"{words.decode()}"' for words in WORDS),
    ]


def prove_facts():
    """What the lesson says about Blender, tried in this Blender. Returns summary lines."""

    def panel(operator):
        """The settings the panel shows, by the names it shows them with."""
        return {
            prop.name: prop.default
            for prop in operator.get_rna_type().properties
            if not prop.is_hidden and prop.type in {"INT", "FLOAT"} and not prop.is_array
        }

    def titles(operator):
        return operator.get_rna_type().name

    new_file()
    facts = [
        expect("objects in a new file", sorted(obj.name for obj in bpy.data.objects), ["Camera", "Cube", "Light"]),
        expect("selected in a new file", picked(), (["Cube"], "Cube")),
        expect("the cube of a new file measures", tuple(bpy.data.objects["Cube"].dimensions), (2, 2, 2)),
        expect("the 3D cursor of a new file is at", tuple(bpy.context.scene.cursor.location), (0, 0, 0)),
        expect(f"panel {titles(ADD['cylinder'])}", panel(ADD["cylinder"]), {"Vertices": 32, "Radius": 1, "Depth": 2}),
        expect(f"panel {titles(ADD['cube'])}", panel(ADD["cube"]), {"Size": 2}),
        expect("menu entry for Shift + D", titles(bpy.ops.object.duplicate_move), "Duplicate Objects"),
    ]
    bpy.context.scene.cursor.location = (2, -3, 0)
    facts.append(expect("with the 3D cursor moved, a new cube is at", tuple(add("cube").location), (2, -3, 0)))

    add("cylinder")
    expect("a new object leaves selected", picked(), (["Cylinder"], "Cylinder"))
    bpy.context.scene.cursor.rotation_euler = (0.5, 0.2, 0.1)
    turned = tuple(add("cube").rotation_euler)
    facts.append(expect("with the 3D cursor turned, a new cube is turned by", turned, (0, 0, 0)))

    follow(8)
    obj = copy()
    facts.append(expect("Shift + D and Esc leaves", names(), ["Cube", "Post", "Post.001"]))
    facts.append(expect("  with the copy at", tuple(obj.location), (3, 0, 0)))
    facts.append(expect("  and selected", picked(), (["Post.001"], "Post.001")))
    delete()
    facts.append(expect("  and after Delete there are", names(), ["Cube", "Post"]))

    follow(8)
    bpy.ops.ed.undo_push(message="Before")
    copy(-6)
    bpy.ops.ed.undo_push(message="Duplicate Objects")
    bpy.ops.ed.undo()
    facts.append(expect("Shift + D, -6, Enter and one Ctrl + Z leaves", names(), ["Cube", "Post"]))

    follow(8)
    linked = copy(-6, linked=True)
    facts.append(expect("Alt + D names its copy", linked.name, "Post.001"))
    facts.append(expect("  and both then use the mesh", linked.data.name, bpy.context.scene.objects["Post"].data.name))
    linked.name = "Post"
    facts.append(expect("a name that is taken becomes", linked.name, "Post.001"))

    new_file()
    click("Cube")
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.primitive_cylinder_add()
    bpy.ops.object.mode_set(mode="OBJECT")
    facts.append(expect("a cylinder added in Edit Mode leaves the objects", names(), ["Cube"]))
    facts.append(expect("  and the cube has faces", len(bpy.data.objects["Cube"].data.polygons), 6 + ROUND + 2))
    return facts


# The step after which the scene is what an action of a part shows, by the action's shape.
AFTER = {"inside": 3, "beside": 5, "eight": 6, "post": 8, "doubled": 9, "pair": 10}


def prove_selection(lesson):
    """Every step and action outlines the objects that are selected in Blender then. Returns summary lines."""

    def named(model, step):
        """The Blender object of each part after this step. The post gets its name in step 8, the copy in 11."""
        early = {"Post": "Cylinder"} if step < 8 else {"Post 2": "Post.001"} if step < 11 else {}
        return {part: early.get(name, name) for part, name in OBJECTS[model].items()}

    lines = 0
    for number, step in enumerate(lesson["steps"], 1):
        follow(number)
        common.assert_objects_selected(step, named(step["model"], number), f"step {number}")
        lines += common.assert_outliner(step, f"step {number}")
    actions = 0
    for hotspot in lesson["hotspots"]:
        # An action that gives no selection keeps the one before it. The first starts with none.
        shown = {}
        for number, action in enumerate(hotspot.get("make", []), 1):
            if "select" in action:
                shown = {key: action[key] for key in ("select", "active") if key in action}
            follow(AFTER[action["model"]])
            names = named(action["model"], AFTER[action["model"]])
            common.assert_objects_selected(shown, names, f"action {number} of {hotspot['id']}")
            actions += 1
    return [f"{len(lesson['steps'])} steps and {actions} actions select what is selected in Blender. {lines} lines of the Outliner are Blender's"]


def prove_texts(lesson):
    """The numbers and names that the texts say to type are the ones that `follow` gives Blender. Returns a summary line."""
    wanted = {5: POST["location"][0], 6: POST["vertices"], 7: POST["radius"], 8: "Post", 10: COPY_BY, 11: "Post 2"}
    for number, step in enumerate(lesson["steps"], 1):
        typed = re.search(r"\b[Tt]ype (.+?)(?:,| and press Enter)", step["text"])
        found = typed and typed[1] if isinstance(wanted.get(number), str) else typed and float(typed[1])
        expect(f"what step {number} says to type", found, wanted.get(number))
    return f"what steps {list(wanted)} say to type is what was done in Blender"


def failures(lesson, what, wanted):
    """The scene must fail exactly the checks in `wanted`, by label, with exactly those messages."""
    results = common.run_checks(bpy.context, lesson)
    found = {result["label"]: result["detail"] for result in results if not result["ok"]}
    if found != wanted:
        common.fail(f"{what} fails {json.dumps(found, indent=1)}\nexpected {json.dumps(wanted, indent=1)}")
    passed, total = common.summarize(results)
    said = "; ".join(found.values())
    return f"{what}: {passed}/{total} checks pass" + (f", fails with: {said}" if said else "")


def prove_checks(lesson):
    """The exercise passes, and each wrong scene fails. Returns one summary line for each proof."""
    proofs = []

    def passes(what):
        proofs.append(failures(lesson, what, {}))

    def fails(what, wanted):
        proofs.append(failures(lesson, what, wanted))

    goods()
    passes("made as the last hint says")

    # Other sensible ways to the same scene.
    new_file()
    click("Cube").scale = (0.5, 0.5, 0.5)
    move(1.5)
    rename("Crate")
    copy(1.5)
    add("cylinder", **BARREL)
    rename("Barrel")
    passes("the gray cube scaled down and used as the crate, scale not applied")
    for obj in bpy.context.scene.objects:
        obj.select_set(obj.type == "MESH")
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    passes("  and with the scale applied")

    goods()
    for obj in meshes():
        obj.matrix_world = Matrix.Translation((4, -7, 2)) @ Matrix.Rotation(0.7, 4, (1, 2, 3)) @ obj.matrix_world
    update()
    passes("all of it moved and turned")
    for obj in meshes():
        obj.data = obj.data.copy()
        obj.data.transform(obj.matrix_world)
        obj.matrix_world = Matrix()
    update()
    passes("  and with location and rotation applied")

    goods()
    for obj in meshes():
        obj.scale.x = -1
    update()
    passes("mirrored with S, X, -1")
    for obj in meshes():
        click(obj.name)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    passes("  and with the scale applied")

    goods()
    click("Crate")
    bpy.ops.object.mode_set(mode="EDIT")
    passes("with a crate still in Edit Mode")
    for kind in ("TRIFAN", "NGON"):
        goods(barrel={"end_fill_type": kind, "calc_uvs": False})
        passes(f"barrel with Cap Fill Type {kind}")
    goods(second=None)
    add("cube", size=1, location=(3, 0, 0))
    passes("second crate added with Shift + A and not copied")
    goods(crate={"location": (0.9, 0, 0)}, second=1.0)
    passes("all three touching")
    goods(second=None)
    copy(0)
    bpy.ops.transform.translate(value=(0, 0, 1))
    passes("the second crate on top of the first")
    goods()
    bpy.context.scene.objects["Crate.001"].name = "Big box"
    passes("the copy with a name of its own")

    # Added, deleted and added again: the new object is Cylinder.001 as long as the old one is there.
    new_file()
    add("cylinder")
    add("cylinder", **BARREL)
    expect("the second cylinder is called", bpy.context.object.name, "Cylinder.001")
    delete("Cylinder", "Cube")
    click("Cylinder.001")
    rename("Barrel")
    add("cube", **CRATE)
    rename("Crate")
    copy(1.5)
    expect("the barrel's mesh is still called", bpy.context.scene.objects["Barrel"].data.name, "Cylinder.001")
    passes("a cylinder deleted and added again, its mesh still named Cylinder.001")

    # What a beginner gets wrong, and the hint's way out of it.
    follow(15)
    expect("checks the two posts of the steps pass", sum(r["ok"] for r in common.run_checks(bpy.context, lesson)), 0)
    proofs.append("the finished steps: no check passes")
    click("Post")
    rename("Barrel")
    click("Post 2")
    rename("Crate")
    fails(
        "the two posts renamed",
        {
            BARREL_SHAPE: '"Barrel" has 8 sides around it, needs 12',
            CRATE_SHAPE: '"Crate" is not a plain box',
        },
    )

    new_file()
    expect("checks a new file passes", sum(r["ok"] for r in common.run_checks(bpy.context, lesson)), 0)
    proofs.append("a new file: no check passes")

    for name, labels in (
        ("Barrel", [BARREL_SHAPE, BARREL_FREE, NOTHING_ELSE]),
        ("Crate", [CRATE_SHAPE, TWO_CRATES, CRATE_FREE, NOTHING_ELSE]),
    ):
        goods(second=1.5)
        click(name)
        rename("Something")
        if name == "Crate":
            click("Crate.001")
            rename("Something else")
        text = f'No object named "{name}" in this scene'
        fails(f"{name} not named", {label: text for label in [f"An object named {name} exists", *labels]})

    # A name that is nearly right, and a name that went to the wrong thing.
    exactly = "The name must be the same letter for letter, with the same capital letters and spaces"
    for wrong in ("barrel", "Barrel "):
        goods()
        click("Barrel")
        rename(wrong)
        text = 'No object named "Barrel" in this scene'
        fails(
            f'the barrel named "{wrong}"',
            {
                "An object named Barrel exists": f'{text}. There is one named "{wrong}". {exactly}',
                **{label: text for label in (BARREL_SHAPE, BARREL_FREE, NOTHING_ELSE)},
            },
        )
        rename("Barrel")
        passes("  then named again")
    goods()
    click("Barrel")
    rename("Cylinder")
    bpy.context.object.data.name = "Barrel"
    text = 'No object named "Barrel" in this scene'
    fails(
        "the name Barrel given to the mesh inside the object",
        {
            "An object named Barrel exists": f'{text}. The mesh inside "Cylinder" has that name, but the object itself does not',
            **{label: text for label in (BARREL_SHAPE, BARREL_FREE, NOTHING_ELSE)},
        },
    )

    # A shape from another part of the Add menu.
    goods(barrel=False)
    bpy.ops.surface.primitive_nurbs_surface_cylinder_add(location=(-3, 0, 0))
    rename("Barrel")
    text = '"Barrel" is a surface, not a mesh'
    fails(
        "a cylinder from Add > Surface named Barrel",
        {
            "An object named Barrel exists": text,
            **{label: text for label in (BARREL_SHAPE, BARREL_FREE, NOTHING_ELSE)},
        },
    )
    hints = {r["label"]: r["hint"] for r in common.run_checks(bpy.context, lesson) if not r["ok"]}
    expect("checks with a hint for it", [label for label, hint in hints.items() if hint], ["An object named Barrel exists"])
    delete("Barrel")
    add("cylinder", **BARREL)
    rename("Barrel")
    passes("  then deleted and added from Mesh, as the hint says")

    # A linked copy is not a copy.
    goods(second=None)
    copy(1.5, linked=True)
    linked = '"Crate.001" is a linked copy of "Crate". The two share one mesh, so a change to one changes the other too'
    fails("the crate copied with Alt + D", {TWO_CRATES: linked})
    delete()
    click("Crate")
    copy(1.5)
    passes("  then deleted and copied with Shift + D, as the hint says")

    # What is left over.
    goods()
    add("cylinder", location=(0, 4, 0))
    fails("a first try at the barrel left beside it", {NOTHING_ELSE: EXTRA.format('"Cylinder"')})
    delete()
    passes("  then deleted")
    goods()
    copy(1.5)
    fails("a third crate", {NOTHING_ELSE: EXTRA.format('"Crate.002"')})
    goods()
    add("sphere", location=(0, 5, 0))
    bpy.ops.mesh.primitive_plane_add(size=20)
    bpy.ops.object.empty_add(location=(0, -5, 0))
    update()
    fails(
        "a ball, a ground plane and an empty as well",
        {NOTHING_ELSE: '3 objects do not belong here: "Sphere", "Plane" and "Empty"'},
    )
    goods()
    click("Crate.001").hide_set(True)
    fails(
        "the second crate hidden with H",
        {
            TWO_CRATES: '"Crate.001" is hidden, so it does not count. '
            "Move the mouse over the 3D viewport and press Alt + H to show it"
        },
    )
    bpy.data.objects["Crate.001"].hide_set(False)
    update()
    passes("  then shown again with Alt + H")
    goods(keep_cube=True)
    click("Cube").hide_set(True)
    fails("the gray cube hidden with H", {NOTHING_ELSE: EXTRA.format('"Cube" (hidden)')})
    goods(keep_cube=True)
    click("Cube").scale = (1.2, 1.2, 1.2)
    move(-4)
    fails("the gray cube moved aside and made larger", {NOTHING_ELSE: EXTRA.format('"Cube"')})

    goods(keep_cube=True)
    fails(
        "the gray cube still there, around the barrel",
        {BARREL_FREE: '"Barrel" and "Cube" are in the same place or overlap', NOTHING_ELSE: EXTRA.format('"Cube"')},
    )
    delete("Cube")
    passes("  then clicked and deleted")
    goods(keep_cube=True)
    click("Cube")
    move(-4)
    fails("the gray cube moved aside", {NOTHING_ELSE: EXTRA.format('"Cube"')})

    for what, settings, detail in (
        ("barrel with 32 sides", {"vertices": 32}, '"Barrel" has 32 sides around it, needs 12'),
        ("barrel with 13 sides", {"vertices": 13}, '"Barrel" has 13 sides around it, needs 12'),
        ("barrel with 0.4 as its width", {"radius": 0.2}, '"Barrel" has a radius of 0.20 m, needs 0.40 m'),
        ("barrel with Depth left at 2", {"depth": 2}, '"Barrel" has a depth of 2.00 m, needs 1.00 m'),
        ("barrel without ends", {"end_fill_type": "NOTHING"}, '"Barrel" is not an even cylinder with two flat ends'),
    ):
        goods(barrel=settings)
        fails(what, {BARREL_SHAPE: detail})
    delete("Barrel")
    add("cylinder", **BARREL)
    rename("Barrel")
    passes("  then deleted, added again and named, as the hint says")

    for kind in ("sphere", "cone"):
        goods(barrel=False)
        add(kind, radius=0.4) if kind == "sphere" else add(kind, vertices=12, radius1=0.4, depth=1)
        rename("Barrel")
        fails(f"a {kind} named Barrel", {BARREL_SHAPE: '"Barrel" is not an even cylinder with two flat ends'})
    goods(barrel=False)
    add("cube", size=1)
    rename("Barrel")
    fails("a cube of 1 m named Barrel", {BARREL_SHAPE: '"Barrel" has 4 sides around it, needs 12'})
    goods()
    click("Barrel").scale = (1.5, 1, 1)
    update()
    fails("barrel squashed", {BARREL_SHAPE: '"Barrel" is not an even cylinder with two flat ends'})

    goods(crate={"size": 2, "location": (2.5, 0, 0)}, second=3)
    fails("crates with Size left at 2", {CRATE_SHAPE: '"Crate" measures 2.00 by 2.00 by 2.00 m, needs 1.00 by 1.00 by 1.00 m'})
    delete("Crate", "Crate.001")
    add("cube", **CRATE)
    rename("Crate")
    copy(1.5)
    passes("  then both deleted, one added again and copied, as the hint says")
    goods(crate={"scale": (1, 1, 2)})
    fails("crates twice as high", {CRATE_SHAPE: '"Crate" measures 1.00 by 1.00 by 2.00 m, needs 1.00 by 1.00 by 1.00 m'})

    goods(second=None)
    fails("only one crate", {TWO_CRATES: NO_COPY})
    click("Crate")
    copy(1.5)
    passes("  then copied")
    goods(second=None)
    copy(2).scale = (0.5, 0.5, 0.5)
    update()
    fails("the second crate made smaller", {TWO_CRATES: NO_COPY, NOTHING_ELSE: EXTRA.format('"Crate.001"')})
    delete("Crate.001")
    click("Crate")
    copy(1.5)
    passes("  then deleted and copied again")
    goods(second=None)
    add("cube", location=(5, 0, 0))
    fails("one crate and a cube with Size left at 2", {TWO_CRATES: NO_COPY, NOTHING_ELSE: EXTRA.format('"Cube"')})

    together = '"Crate" and "Crate.001" are in the same place or overlap'
    goods(second=0)
    fails("Shift + D and Esc", {CRATE_FREE: together})
    click("Crate.001")
    move(5)
    passes("  then the copy moved by 5, as the hint says")
    goods(second=0.5)
    fails("the copy moved too little", {CRATE_FREE: together})
    click("Crate")
    move(5)
    passes("  then the first crate moved by 5")

    goods(crate={"location": (0, 0, 0)})
    fails(
        "the crate left where it appeared, around the barrel",
        {
            CRATE_FREE: '"Crate" and "Barrel" are in the same place or overlap',
            BARREL_FREE: '"Barrel" and "Crate" are in the same place or overlap',
        },
    )
    click("Barrel")
    move(5)
    passes("  then the barrel moved by 5")

    # Edit Mode: the crate becomes a part of the barrel.
    goods(crate=False)
    click("Barrel")
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.primitive_cube_add(**CRATE)
    bpy.ops.object.mode_set(mode="OBJECT")
    text = 'No object named "Crate" in this scene'
    fails(
        "the crate added in Edit Mode",
        {
            "An object named Crate exists": text,
            BARREL_SHAPE: '"Barrel" is not an even cylinder with two flat ends',
            CRATE_SHAPE: text,
            TWO_CRATES: text,
            CRATE_FREE: text,
            NOTHING_ELSE: text,
        },
    )
    return proofs


# The checks may use this much processor time on a mesh that is far finer than a learner's.
MAX_SECONDS = 10


def time_checks(lesson):
    """How long the checks take with a fine mesh round everything, so it has to be read. Returns a summary line.

    It is the time this process worked, not the time on the clock: on a computer that is
    busy with other programs the clock said 3 to 20 seconds for the same work.
    """
    goods()
    ball = add("sphere", segments=512, ring_count=256, radius=3)
    start, clock = time.process_time(), time.perf_counter()
    results = common.run_checks(bpy.context, lesson)
    seconds, waited = time.process_time() - start, time.perf_counter() - clock
    failed = [result["label"] for result in results if not result["ok"]]
    expect("checks that fail inside a ball", failed, [CRATE_FREE, BARREL_FREE, NOTHING_ELSE])
    if seconds > MAX_SECONDS:
        common.fail(f"the checks took {seconds:.2f} s of processor time, the limit is {MAX_SECONDS}")
    faces = len(ball.data.polygons)
    print(f"timing: {seconds:.2f} s of processor time, {waited:.2f} s on the clock, inside a ball of {faces} faces")
    return f"the checks inside a ball of {faces} faces take less than {MAX_SECONDS} seconds of processor time"


def check_hotspots(lesson):
    """Returns how many hotspots each shape in the steps and the goal has."""
    shown = common.lesson_models(lesson)
    counts = {}
    for model in sorted(shown):
        MODELS[model]()
        obj = bpy.data.objects.new("Joined", joined())
        bpy.context.scene.collection.objects.link(obj)
        update()
        counts[model] = common.assert_hotspots_on_surface(lesson, model, obj, max_distance=0.001)
        if not counts[model]:
            common.fail(f"{model} has no hotspot")
    return counts


def main():
    lesson = common.load_lesson(LESSON_ID)
    ASSETS.mkdir(parents=True, exist_ok=True)
    for old in ASSETS.glob("*"):
        old.unlink()
    build_file = ASSETS / "build.json"
    proofs = [
        *export_shapes(build_file),
        *prove_keys(),
        *prove_selection(lesson),
        prove_texts(lesson),
        *prove_facts(),
        *prove_checks(lesson),
        time_checks(lesson),
    ]
    on_surface = check_hotspots(lesson)

    print(f"\nLesson {LESSON_ID}")
    for proof in proofs:
        print(f"  {proof}")
    for model, count in on_surface.items():
        print(f"  hotspots on the surface of {model}: {count}")
    print(f"  wrote {build_file.name}: {build_file.stat().st_size} bytes")


main()
