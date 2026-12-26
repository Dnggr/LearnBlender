"""Builds the scene of lesson 1-04, proves its checks work and exports its shapes.

The steps sort three crates and three barrels by kind, into the collections Crates and
Barrels. The exercise sorts the same objects by colour, so the sorted scene of the steps
must fail it. A collection changes the list in the Outliner and not the place of an object,
so the site shows the same six objects all the way. Only a hidden collection changes the
picture: its objects are folded to a point.

Blender has no window here. What the lesson does in the 3D viewport runs with the operators
that its keys start. The Outliner's operators need its tree of lines, which only a window
draws: New Collection runs here, and a drag, a click on an eye or a tick box and Select
Objects are done on the data. `UNPROVEN` lists what follows from that.

Run it with `node scripts/run-blender.mjs solutions/1-04-collections.py`, then `node scripts/sync-lessons.mjs`.
"""

import importlib.util
import inspect
import json
import os
import sys
import tempfile
import time
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))

import common  # noqa: E402

LESSON_ID = "1-04-collections"
ASSETS = common.repo_root() / "lessons" / "assets" / LESSON_ID
MAX_BUILD_BYTES = 60_000

COLOURS = ("Red", "Blue", "Yellow")
KINDS = ("Crate", "Barrel")
# Linear RGBA, the colours of the crates of lesson 1-02.
COLORS = {"Red": (0.70, 0.05, 0.03, 1.0), "Blue": (0.05, 0.20, 0.70, 1.0), "Yellow": (0.85, 0.50, 0.02, 1.0)}
# Mixed up on purpose: neither the kinds nor the colours stand together.
START = {
    "Red Crate": (-1.7, -0.9, 0),
    "Blue Barrel": (0, -0.9, 0),
    "Yellow Crate": (1.7, -0.9, 0),
    "Yellow Barrel": (-1.7, 0.9, 0),
    "Blue Crate": (0, 0.9, 0),
    "Red Barrel": (1.7, 0.9, 0),
}
GOODS = [f"{colour} {kind}" for colour in COLOURS for kind in KINDS]
CRATES = [f"{colour} Crate" for colour in COLOURS]
BARRELS = [f"{colour} Barrel" for colour in COLOURS]
# The objects of the site's mesh, by the name of their group of faces.
GROUPS = {name.lower().replace(" ", "_"): name for name in GOODS}

SIZE = 1.0
FRAME, SUNK = 0.1, 0.04  # the frame round each side of a crate, and how deep the boards lie in it
ROUND = ((-1, -1), (1, -1), (1, 1), (-1, 1))  # the corners of a crate, counterclockwise from above
SIDES, RADIUS, HEIGHT = 12, 0.4, 1.0  # the barrel of lesson 1-03

LAST_STEP = 25

# What this script could not run, because the Outliner draws its lines only in a window.
UNPROVEN = (
    "a click on the arrow in front of a collection folds its lines",
    "M shows a menu with New Collection and the names of the collections, and its New Collection asks for a name in a box with a Create button",
    "a right click on the line Scene Collection shows New Collection",
    "a drag of a name onto a collection moves the object, and onto an object with Shift makes it a child",
    "a click on the eye or the tick box of a line (done here on the line's own settings)",
    "a right click on a collection and Select Objects (done here by selecting its objects)",
)


def expect(what, found, wanted):
    if found != wanted:
        common.fail(f"{what}: found {found}, expected {wanted}")
    return f"{what}: {found}"


def crate_mesh(name):
    """The crate of lesson 1-02: 1 m, with boards that lie a little deeper than their frame, standing on its origin."""
    half = SIZE / 2
    points = [(x * half, y * half, z) for z in (0, SIZE) for x, y in ROUND]
    faces = [(3, 2, 1, 0), (4, 5, 6, 7)]
    for number in range(4):
        after = (number + 1) % 4
        corners = (number, after, after + 4, number + 4)
        x = Vector(points[after]) - Vector(points[number])
        inwards = Vector((0, 0, 1)).cross(x)
        first = len(points)
        for corner, along, up in zip(corners, (1, -1, -1, 1), (1, 1, -1, -1)):
            points.append(
                tuple(Vector(points[corner]) + x * along * FRAME + Vector((0, 0, up * FRAME)) + inwards * SUNK)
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


def barrel_mesh(name):
    """The barrel of lesson 1-03: a cylinder with 12 sides, 0.8 m wide and 1 m high, standing on its origin."""
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        segments=SIDES,
        radius1=RADIUS,
        radius2=RADIUS,
        depth=HEIGHT,
        matrix=Matrix.Translation((0, 0, HEIGHT / 2)),
    )
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    return mesh


def build_starter():
    """Start a new scene that holds only the six objects. Returns them."""
    common.reset_scene()
    paints = {}
    for colour in COLOURS:
        material = bpy.data.materials.new(f"{colour} Paint")
        shader = material.node_tree.nodes["Principled BSDF"]
        shader.inputs["Base Color"].default_value = COLORS[colour]
        shader.inputs["Roughness"].default_value = 0.6
        material.diffuse_color = COLORS[colour]  # the colour Solid shading shows
        paints[colour] = material
    objects = []
    for name in GOODS:
        colour, kind = name.split()
        mesh = crate_mesh(name) if kind == "Crate" else barrel_mesh(name)
        mesh.materials.append(paints[colour])
        obj = bpy.data.objects.new(name, mesh)
        obj.location = START[name]
        bpy.context.scene.collection.objects.link(obj)
        objects.append(obj)
    bpy.context.view_layer.update()
    return objects


# What the learner does. Each function says which keys it stands for.


def update():
    bpy.context.view_layer.update()


def get(name):
    return bpy.data.objects[name]


def collection(name):
    return bpy.data.collections[name]


def load_starter(path):
    """What Load starter file does: the objects of the file, in the active collection and selected."""
    with bpy.data.libraries.load(str(path), link=False) as (source, target):
        target.objects = source.objects
    bpy.ops.object.select_all(action="DESELECT")
    for obj in target.objects:
        bpy.context.collection.objects.link(obj)
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
    update()


def new_file_with(starter):
    """File > New > General, the cube deleted, and Load starter file."""
    bpy.ops.wm.read_factory_settings()
    bpy.data.objects.remove(bpy.data.objects["Cube"])
    load_starter(starter)


def click(name):
    """A click on an object in the 3D viewport, or on its name in the Outliner."""
    bpy.ops.object.select_all(action="DESELECT")
    return shift_click(name)


def shift_click(name):
    """Shift and a click on an object that is not selected."""
    obj = get(name)
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    return obj


def click_nothing():
    """A click on an empty place in the 3D viewport."""
    bpy.ops.object.select_all(action="DESELECT")


def move_to_new(name, inside=None):
    """M, New Collection, the name and Create. The first New Collection of the menu is the Scene Collection's."""
    parent = collection(inside) if inside else bpy.context.scene.collection
    bpy.ops.object.move_to_collection(collection_uid=parent.session_uid, is_new=True, new_collection_name=name)
    update()


def move_to(name):
    """M and a click on a collection in the menu."""
    target = bpy.context.scene.collection if name == "Scene Collection" else collection(name)
    bpy.ops.object.move_to_collection(collection_uid=target.session_uid)
    update()


def in_area(kind):
    """Some operators need an editor to run in, also without a window."""
    window = bpy.context.window_manager.windows[0]
    area = next(area for area in window.screen.areas if area.type == kind)
    region = next(region for region in area.regions if region.type == "WINDOW")
    return bpy.context.temp_override(window=window, area=area, region=region)


def outliner_new():
    """A right click on Scene Collection in the Outliner, and New Collection. Returns the name it gets.

    The right click also selects that line, and so it lets go of every object (seen in the window of 5.2.6).
    """
    click_nothing()
    before = set(bpy.data.collections.keys())
    with in_area("OUTLINER"):
        bpy.ops.outliner.collection_new(nested=True)
    update()
    (name,) = set(bpy.data.collections.keys()) - before
    return name


def drag(name, onto):
    """A drag of a name in the Outliner onto a collection. Done on the data: see UNPROVEN."""
    obj = get(name)
    for other in obj.users_collection:
        other.objects.unlink(obj)
    collection(onto).objects.link(obj)
    update()


def drag_onto_object(name, onto):
    """A drag of a name in the Outliner onto another object with Shift, which makes it a child. Ctrl + P does the same."""
    click(name)
    shift_click(onto)
    bpy.ops.object.parent_set(type="OBJECT", keep_transform=True)
    click(name)
    update()


def drag_collection(name, onto=None):
    """A drag of a collection in the Outliner onto another, or onto Scene Collection. Done on the data."""
    moved = collection(name)
    scene = bpy.context.scene.collection
    for parent in (scene, *scene.children_recursive):
        if moved.name in parent.children:
            parent.children.unlink(moved)
    (collection(onto) if onto else scene).children.link(moved)
    update()


def line(name):
    """The line of a collection in the Outliner, which has its tick box and its eye."""

    def find(found):
        if found.collection.name == name:
            return found
        return next((below for child in found.children if (below := find(child))), None)

    return find(bpy.context.view_layer.layer_collection)


def eye(name, is_open):
    """A click on the eye of a collection."""
    line(name).hide_viewport = not is_open
    update()


def tick(name, has_tick):
    """A click on the tick box of a collection."""
    line(name).exclude = not has_tick
    update()


def select_objects(name):
    """A right click on a collection in the Outliner, and Select Objects."""
    for obj in collection(name).objects:
        obj.select_set(True)


def tree():
    """The Outliner's list: each collection of the scene and the objects in it, sorted as it sorts them."""
    scene = bpy.context.scene.collection
    return {found.name: sorted(obj.name for obj in found.objects) for found in (scene, *scene.children_recursive)}


def shown():
    """The names of the six objects that show in the 3D viewport."""
    return sorted(name for name in GOODS if name in bpy.context.view_layer.objects and get(name).visible_get())


def picked():
    """The names of the selected objects, and of the active one."""
    active = bpy.context.view_layer.objects.active
    return sorted(obj.name for obj in bpy.context.selected_objects), active and active.name


STARTER = None  # the starter file, set by main


def follow(last):
    """Do the lesson's steps 1 to `last`. What each step says about the scene is checked here."""
    rest = ["Camera", "Light"]
    # Steps 1 and 2 are the new file without its cube. Step 3 opens the sidebar.
    bpy.ops.wm.read_factory_settings()
    expect("a new file has", tree(), {"Scene Collection": [], "Collection": ["Camera", "Cube", "Light"]})
    bpy.data.objects.remove(bpy.data.objects["Cube"])
    if last < 4:
        return
    load_starter(STARTER)
    expect("the Outliner after step 4", tree(), {"Scene Collection": [], "Collection": sorted([*GOODS, *rest])})
    # Step 5 reads the Outliner. Steps 6 and 7 fold a collection and unfold it, which is kept in the window.
    if last >= 8:
        click("Red Crate")
    if last >= 9:
        shift_click("Blue Crate")
        shift_click("Yellow Crate")
    # Step 10 opens the menu, step 11 the box for the name, and step 12 types it.
    if last >= 13:
        move_to_new("Crates")
        sorted_crates = {"Scene Collection": [], "Collection": sorted([*BARRELS, *rest]), "Crates": sorted(CRATES)}
        expect("the Outliner after step 13", tree(), sorted_crates)
        expect("selected after step 13", picked(), (sorted(CRATES), "Yellow Crate"))
        places = {name: tuple(round(value, 4) + 0.0 for value in get(name).location) for name in GOODS}
        expect("the places after step 13", places, {name: tuple(float(value) for value in START[name]) for name in GOODS})
    if last >= 14:
        expect("the name of the collection of step 14", outliner_new(), "Collection 3")
        expect("the Scene Collection after step 14 holds", list(bpy.context.scene.collection.children.keys()), ["Collection", "Crates", "Collection 3"])
    if last >= 15:
        collection("Collection 3").name = "Barrels"
    if last >= 16:
        click("Red Barrel")
    if last >= 17:
        drag("Red Barrel", "Barrels")
    if last >= 18:
        click("Blue Barrel")
        shift_click("Yellow Barrel")
    if last >= 19:
        move_to("Barrels")
        expect(
            "the Outliner after step 19",
            tree(),
            {"Scene Collection": [], "Collection": rest, "Crates": sorted(CRATES), "Barrels": sorted(BARRELS)},
        )
    if last >= 20:
        eye("Crates", False)
        expect("in the 3D viewport after step 20", shown(), sorted(BARRELS))
    if last >= 21:
        eye("Crates", True)
        expect("in the 3D viewport after step 21", shown(), sorted(GOODS))
    if last >= 22:
        tick("Crates", False)
        expect("in the 3D viewport after step 22", shown(), sorted(BARRELS))
    if last >= 23:
        tick("Crates", True)
        expect("in the 3D viewport after step 23", shown(), sorted(GOODS))
    if last >= 24:
        click_nothing()
        expect("selected after step 24", picked()[0], [])
    if last >= 25:
        select_objects("Crates")
        expect("selected after step 25", picked()[0], sorted(CRATES))
    update()


def by_colour(inside=None, leave=()):
    """The exercise the way the last hint gives it. Objects in `leave` are not moved."""
    new_file_with(STARTER)
    for colour in COLOURS:
        click_nothing()
        for kind in KINDS:
            if f"{colour} {kind}" not in leave:
                shift_click(f"{colour} {kind}")
        move_to_new(colour, inside)


# The lesson's shapes. Each holds the objects that show in the 3D viewport then.
MODELS = {
    "yard": lambda: follow(4),
    "barrels_only": lambda: follow(20),
}


def merged(only_shown=True):
    """The six objects as one mesh in world coordinates, and the faces of each. One that is hidden is left out."""
    points, faces, groups = [], [], {}
    for group, name in GROUPS.items():
        obj = get(name)
        if only_shown and name not in shown():
            continue
        first, before = len(points), len(faces)
        points += [obj.matrix_world @ vert.co for vert in obj.data.vertices]
        faces += [[first + vertex for vertex in face.vertices] for face in obj.data.polygons]
        groups[group] = list(range(before, len(faces)))
    mesh = bpy.data.meshes.new("Goods")
    mesh.from_pydata(points, [], faces)
    return mesh, groups


def build_shapes():
    """The site's mesh, the place of every vertex in each shape, and the groups of faces."""
    shapes = {}
    for shape, build_model in MODELS.items():
        build_model()
        seen = shown()
        # A hidden object is folded to the point it stands on.
        shapes[shape] = [
            tuple(get(name).matrix_world @ vert.co) if name in seen else tuple(get(name).matrix_world.translation)
            for name in GROUPS.values()
            for vert in get(name).data.vertices
        ]
    MODELS["yard"]()
    mesh, groups = merged(only_shown=False)
    return mesh, shapes, groups


def paints():
    """What each object looks like in every shape, read from the materials of the starter file."""
    MODELS["yard"]()
    coats = {group: common.paint_of(get(name).data.materials[0]) for group, name in GROUPS.items()}
    return {shape: dict(coats) for shape in MODELS}


def export_shapes(path):
    """Write build.json and prove that its shapes are what Blender shows. Returns summary lines."""
    # Reading the paints starts a new scene, so they come before the mesh.
    coats = paints()
    common.export_build(path, *build_shapes(), objects=list(GROUPS), paints=coats)
    written = path.read_bytes()
    with tempfile.TemporaryDirectory() as folder:
        again = Path(folder) / path.name
        coats = paints()
        common.export_build(again, *build_shapes(), objects=list(GROUPS), paints=coats)
        if again.read_bytes() != written:
            common.fail(f"{path.name} differs between two exports of the same model")
    if len(written) > MAX_BUILD_BYTES:
        common.fail(f"{path.name} is {len(written)} bytes, the limit is {MAX_BUILD_BYTES}")
    build = json.loads(written)

    proofs = []
    for shape, build_model in MODELS.items():
        build_model()
        faces = common.assert_shape_matches(build, shape, merged()[0])
        proofs.append(f"shape {shape} equals what Blender shows: {faces} faces of {len(shown())} objects")
    # Each group is exactly one object: all its corners are where that object is.
    MODELS["yard"]()
    flat = build["shapes"]["yard"]
    for group, name in GROUPS.items():
        drawn = {tuple(flat[vertex * 3 : vertex * 3 + 3]) for face in build["groups"][group] for vertex in build["faces"][face]}
        wanted = {tuple(round(value, 4) + 0.0 for value in get(name).matrix_world @ vert.co) for vert in get(name).data.vertices}
        if drawn != wanted:
            common.fail(f"group {group} is not the {name}")
    colours = {group: paint["color"] for group, paint in build["paints"]["yard"].items()}
    return [
        *proofs,
        "each group is one object: " + ", ".join(f"{name} {len(faces)}" for name, faces in build["groups"].items()),
        f"the colours of the objects: {colours}",
        f"two exports of {path.name} are the same {len(written)} bytes",
    ]


# The keys the lesson names: the keymap, the key with what is held, and what it must start.
KEYS = (
    ("Object Mode", "M", "wm.call_menu", {"name": "OBJECT_MT_move_to_collection"}),
    ("Outliner", "M", "wm.call_menu", {"name": "OBJECT_MT_move_to_collection"}),
    ("Object Mode", "Ctrl G", "collection.create", {}),
    ("Object Mode", "Alt P", "object.parent_clear", {}),
    ("Object Mode", "H", "object.hide_view_set", {"unselected": False}),
    ("Object Mode", "Alt H", "object.hide_view_clear", {}),
    ("Object Mode", "DEL", "object.delete", {"use_global": False, "confirm": False}),
    ("Object Mode", "G", "transform.translate", {}),
    ("Object Non-modal", "TAB", "object.mode_set", {"mode": "EDIT", "toggle": True}),
    ("3D View", "LEFTMOUSE", "view3d.select", {"deselect_all": True}),
    ("3D View", "Shift LEFTMOUSE", "view3d.select", {"toggle": True}),
    ("3D View Generic", "N", "wm.context_toggle", {"data_path": "space_data.show_region_ui"}),
    ("Screen", "Ctrl Z", "ed.undo", {}),
    ("Outliner", "LEFTMOUSE", "outliner.item_activate", {"deselect_all": True}),
    ("Outliner", "LEFTMOUSE DOUBLE_CLICK", "outliner.item_rename", {}),
    ("Outliner", "LEFTMOUSE CLICK_DRAG", "outliner.item_drag_drop", {}),
    ("Outliner", "RIGHTMOUSE", "wm.call_menu", {"name": "OUTLINER_MT_context_menu"}),
    ("Outliner", "RIGHTMOUSE", "outliner.operation", {}),
)
# What the lesson calls the menus, as Blender's own interface code names them.
LABELS = (
    ("VIEW3D_MT_object", "Object"),
    ("VIEW3D_MT_object_collection", "Collection"),
    ("OUTLINER_MT_collection_visibility", "Visibility"),
    ("TOPBAR_MT_file", "File"),
)
# A menu, and a piece of its code that makes the entry the lesson names.
ENTRIES = (
    ("VIEW3D_MT_object", 'menu("VIEW3D_MT_object_collection")'),
    ("VIEW3D_MT_object_collection", 'menu("OBJECT_MT_move_to_collection")'),
    ("OUTLINER_MT_collection_new", 'operator("outliner.collection_new", text="New Collection").nested = True'),
    ("OUTLINER_MT_context_menu", "OUTLINER_MT_collection_new.draw_without_context_menu(context, layout)"),
    ("OUTLINER_MT_collection", 'operator("outliner.collection_objects_select", text="Select Objects"'),
    ("OUTLINER_MT_collection", 'menu("OUTLINER_MT_collection_visibility")'),
    ("OUTLINER_MT_collection_visibility", 'operator("outliner.collection_enable", text="Enable in Viewports"'),
    ("VIEW3D_MT_object_parent", 'operator_enum("object.parent_clear", "type")'),
    ("TOPBAR_MT_file", 'menu("TOPBAR_MT_file_new", text="New"'),
    ("TOPBAR_MT_file_new", 'operator("wm.read_homefile", text="General"'),
)
# The names of operators, as their menus and boxes show them.
OPERATORS = (
    ("object.move_to_collection", "Move to Collection"),
    ("outliner.collection_new", "New Collection"),
    ("outliner.collection_objects_select", "Select Objects"),
    ("collection.create", "Create New Collection"),
    ("object.parent_clear", "Clear Parent"),
    ("outliner.collection_drop", "Move to Collection"),
)
# Words that only the program has: menus and boxes that are not made by a script.
WORDS = (
    b"OBJECT_MT_move_to_collection",
    b"Move to Collection",
    b"Move to New Collection",
    b"OUTLINER_MT_collection_new",
    b"Scene Collection",
    b"Collection %d",
    b"Move inside collection (Ctrl to link, Shift to parent)",
    b"Drag to parent in Outliner",
    b"Don't Save",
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
    """The keys, menus and names the lesson uses are the ones this Blender has. Returns summary lines."""
    import bl_ui  # noqa: F401, Blender's interface, which is only there inside Blender

    keys = default_keys()
    for keymap, key, operator, settings in KEYS:
        # Another tool may use the key too, so it is enough that this is among them.
        if (operator, settings) not in keys.get((keymap, key), []):
            common.fail(f"{key} in {keymap} starts {keys.get((keymap, key))}, expected {operator} {settings}")
    for name, label in LABELS:
        expect(f"the name of {name}", getattr(bpy.types, name).bl_label, label)
    for name, code in ENTRIES:
        if code not in inspect.getsource(getattr(bpy.types, name)):
            common.fail(f"{name} has no {code}")
    for operator, name in OPERATORS:
        module, function = operator.split(".")
        expect(f"the name of {operator}", getattr(getattr(bpy.ops, module), function).get_rna_type().name, name)
    kinds = {item.identifier: item.name for item in bpy.ops.object.parent_clear.get_rna_type().properties["type"].enum_items}
    expect("the entry of Alt + P that keeps the place", kinds["CLEAR_KEEP_TRANSFORM"], "Clear and Keep Transformation")
    box = {prop.identifier: prop.name for prop in bpy.ops.object.move_to_collection.get_rna_type().properties}
    expect("the field of the box of New Collection", box["new_collection_name"], "Name")
    line_of = bpy.types.LayerCollection.bl_rna.properties
    expect("the name of the tick box", line_of["exclude"].name, "Exclude from View Layer")
    expect("the name of the eye", line_of["hide_viewport"].name, "Hide in Viewport")
    program = Path(bpy.app.binary_path).read_bytes()
    for words in WORDS:
        if words not in program:
            common.fail(f"this Blender never says {words.decode()}")
    return [
        f"{len(KEYS)} keys start what the lesson says",
        f"{len(LABELS) + len(ENTRIES) + len(OPERATORS) + 4} names of menus, entries, operators and settings are Blender's",
        f"the program has {len(WORDS)} names and sentences that no script makes, such as "
        + " and ".join(f'"{words.decode()}"' for words in WORDS[2:4]),
    ]


def brightness(tag):
    """Render the scene very small with Cycles, which needs no window. Returns the mean of its pixels."""
    scene = bpy.context.scene
    path = os.path.join(tempfile.gettempdir(), f"blearn_1_04_{tag}_{os.getpid()}.png")
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    image = bpy.data.images.load(path)
    pixels = list(image.pixels)
    bpy.data.images.remove(image)
    os.remove(path)
    return round(sum(pixels) / len(pixels), 6)


def prove_facts():
    """What the lesson says about Blender, tried in this Blender. Returns summary lines."""
    bpy.ops.wm.read_factory_settings()
    screen = bpy.context.window_manager.windows[0].screen
    outliner = next(area for area in screen.areas if area.type == "OUTLINER")
    space = outliner.spaces.active
    right_of = all(outliner.x >= area.x + area.width - 1 for area in screen.areas if area.type == "VIEW_3D")
    above = all(outliner.y >= area.y + area.height - 1 for area in screen.areas if area.type == "PROPERTIES")
    columns = [
        name
        for name in ("enable", "select", "hide", "viewport", "render", "holdout", "indirect_only")
        if getattr(space, f"show_restrict_column_{name}")
    ]
    facts = [
        expect("the Outliner is right of the 3D viewport, at the top", (right_of, above), (True, True)),
        expect("it lists", space.bl_rna.properties["display_mode"].enum_items[space.display_mode].name, "View Layer"),
        expect("  sorted by name", space.use_sort_alpha, True),
        expect("  with a click on a name selecting the object", space.use_sync_select, True),
        expect("  and at the end of a line: the tick box, the eye and the camera", columns, ["enable", "hide", "render"]),
        expect("a new file has", tree(), {"Scene Collection": [], "Collection": ["Camera", "Cube", "Light"]}),
        expect("  and new objects go into", bpy.context.collection.name, "Collection"),
    ]

    # The names of new collections.
    with in_area("OUTLINER"):
        bpy.ops.outliner.collection_new(nested=True)
    facts.append(expect("New Collection in the Outliner of a new file makes", list(bpy.context.scene.collection.children.keys()), ["Collection", "Collection 2"]))
    collection("Collection 2").name = "Collection"
    facts.append(expect("a name that is taken becomes", bpy.context.scene.collection.children[1].name, "Collection.001"))

    # M moves, and takes the object out of every other collection.
    follow(13)
    collection("Collection").objects.link(get("Red Crate"))
    expect("linked into a second collection", sorted(found.name for found in get("Red Crate").users_collection), ["Collection", "Crates"])
    click("Red Crate")
    move_to("Crates")
    facts.append(expect("M on an object that is in two collections leaves it in", [found.name for found in get("Red Crate").users_collection], ["Crates"]))
    click_nothing()
    move_to_new("Empty")
    facts.append(expect("M and New Collection with nothing selected makes a collection with", list(collection("Empty").objects), []))

    # Ctrl + G.
    follow(9)
    bpy.ops.collection.create(name="Crates")
    in_scene = [found.name for found in bpy.context.scene.collection.children_recursive]
    facts.append(expect("after Ctrl + G the scene has the collections", in_scene, ["Collection"]))
    facts.append(expect("  and the red crate is in", sorted(found.name for found in get("Red Crate").users_collection), ["Collection", "Crates"]))

    # The eye, the tick box and a render.
    follow(19)
    click("Red Crate")
    eye("Crates", False)
    facts.append(expect("with the eye closed, the crates that show", [name for name in CRATES if get(name).visible_get()], []))
    facts.append(expect("  and the objects of the scene still include them", all(name in bpy.context.view_layer.objects for name in CRATES), True))
    eye("Crates", True)
    facts.append(expect("  and with the eye open again, selected is", picked(), (["Red Crate"], "Red Crate")))
    tick("Crates", False)
    facts.append(expect("without the tick, the crates Blender counts in", [name for name in CRATES if name in bpy.context.view_layer.objects], []))
    tick("Crates", True)
    facts.append(expect("  and with the tick again, selected is", picked()[0], ["Red Crate"]))
    tick("Collection", False)
    facts.append(expect("the tick taken off the active collection: new objects go into", bpy.context.collection.name, "Scene Collection"))

    follow(19)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples, scene.cycles.device = 1, "CPU"
    scene.render.resolution_x = scene.render.resolution_y = 16
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    all_shown = brightness("shown")
    eye("Crates", False)
    with_eye = brightness("eye")
    eye("Crates", True)
    tick("Crates", False)
    without_tick = brightness("tick")
    expect("a render with the eye of Crates closed is the render with everything", with_eye, all_shown)
    if without_tick == all_shown:
        common.fail("a render without the tick of Crates still shows the crates")
    facts.append("a render shows a collection whose eye is closed, and not one without its tick")

    # Alt + H shows hidden objects, and does not open the eye of a collection.
    follow(19)
    get("Red Barrel").hide_set(True)
    eye("Crates", False)
    with in_area("VIEW_3D"):
        bpy.ops.object.hide_view_clear()
    facts.append(expect("after Alt + H, an object hidden with H is hidden", get("Red Barrel").hide_get(), False))
    facts.append(expect("  and the eye of a collection is closed", line("Crates").hide_viewport, True))

    # A child, and Alt + P.
    follow(19)
    drag_onto_object("Red Barrel", "Red Crate")
    facts.append(expect("a child of the red crate", get("Red Barrel").parent.name, "Red Crate"))
    click("Red Crate")
    bpy.ops.transform.translate(value=(0, 0, 2))
    update()
    facts.append(expect("  goes up with it, to", round(get("Red Barrel").matrix_world.translation.z, 4), 2.0))
    click("Red Barrel")
    bpy.ops.object.parent_clear(type="CLEAR_KEEP_TRANSFORM")
    update()
    facts.append(expect("  and after Alt + P, Clear and Keep Transformation, has the parent", get("Red Barrel").parent, None))
    facts.append(expect("  and stays at", round(get("Red Barrel").matrix_world.translation.z, 4), 2.0))

    # A new object goes into the active collection.
    follow(19)
    bpy.context.view_layer.active_layer_collection = line("Barrels")
    bpy.ops.mesh.primitive_cube_add()
    facts.append(expect("with the line Barrels lit, a new cube is in", [found.name for found in bpy.context.object.users_collection], ["Barrels"]))
    return facts


def prove_starter(starter):
    """What steps 1 to 5 say about the starter file, in Blender's own new file. Returns summary lines."""
    new_file_with(starter)
    view = next(area for area in bpy.data.screens["Layout"].areas if area.type == "VIEW_3D").spaces.active
    seen = {name: view.region_3d.view_matrix @ Vector((*START[name][:2], 0.5)) for name in GOODS}
    colours = {name: common.hex_of(get(name).data.materials[0].diffuse_color) for name in GOODS}
    sizes = {name: tuple(round(size, 3) for size in get(name).dimensions) for name in GOODS}
    expect("the sizes of the objects", sizes, {name: (1, 1, 1) if "Crate" in name else (0.8, 0.8, 1) for name in GOODS})
    return [
        expect("selected after Load starter file", picked()[0], sorted(GOODS)),
        f"  and the active one, with the lighter line: {picked()[1]}",
        expect("  all in the collection", sorted({found.name for name in GOODS for found in get(name).users_collection}), ["Collection"]),
        f"the objects in Blender's first view, from left to right: {sorted(GOODS, key=lambda name: seen[name].x)}",
        f"the colours in Solid shading: {colours}",
    ]


# How each part of the lesson is made in Blender: where it starts, and one function for each action.
MAKING = {
    "crates": (
        4,
        [
            lambda: click("Red Crate"),
            lambda: (shift_click("Blue Crate"), shift_click("Yellow Crate")),
            lambda: None,
            lambda: move_to_new("Crates"),
        ],
    ),
    "barrels": (
        13,
        [
            lambda: outliner_new(),
            lambda: setattr(collection("Collection 3"), "name", "Barrels"),
            lambda: (click("Red Barrel"), shift_click("Blue Barrel"), shift_click("Yellow Barrel")),
            lambda: move_to("Barrels"),
        ],
    ),
    "hidden": (19, [lambda: eye("Crates", False)]),
    "whole": (23, [lambda: select_objects("Crates")]),
}


def prove_selection(lesson):
    """Every step and action outlines the objects that are selected in Blender then, and its Outliner is Blender's. Returns summary lines."""
    lines = 0
    for number, step in enumerate(lesson["steps"], 1):
        follow(number)
        lines += common.assert_outliner(step, f"step {number}")
        if number < 4:
            common.reset_scene()  # the objects are loaded in step 4
        common.assert_objects_selected(step, GROUPS, f"step {number}")
        seen = sorted(BARRELS) if step["model"] == "barrels_only" else sorted(GOODS)
        if number >= 4:
            expect(f"in the 3D viewport in step {number}", shown(), seen)
    if len(lesson["steps"]) != LAST_STEP:
        common.fail(f"the lesson has {len(lesson['steps'])} steps, and this script follows {LAST_STEP}")
    for number, name in ((12, "Crates"), (15, "Barrels")):
        if f"Type {name} and press Enter" not in lesson["steps"][number - 1]["text"]:
            common.fail(f"step {number} does not type the name {name}, which this script gives the collection")
    actions = 0
    for hotspot in lesson["hotspots"]:
        made = hotspot.get("make", [])
        start, work = MAKING[hotspot["id"]]
        if len(work) != len(made):
            common.fail(f"{hotspot['id']} has {len(made)} actions, and this script does {len(work)}")
        follow(start)
        click_nothing()  # every part starts with nothing selected
        said, model = {}, "yard"
        for number, (action, do) in enumerate(zip(made, work), 1):
            do()
            update()
            if "select" in action:
                said = {key: action[key] for key in ("select", "active") if key in action}
            model = action.get("model", model)
            common.assert_objects_selected(said, GROUPS, f"action {number} of {hotspot['id']}")
            expect(f"in the 3D viewport in action {number} of {hotspot['id']}", shown(), sorted(BARRELS) if model == "barrels_only" else sorted(GOODS))
            actions += 1
    return [
        f"{len(lesson['steps'])} steps and {actions} actions select and show what Blender does",
        f"{sum('outliner' in step for step in lesson['steps'])} steps show the Outliner, and its {lines} lines are those of Blender",
    ]


def failures(lesson, what, wanted):
    """The scene must fail exactly the checks in `wanted`, by label, with exactly those messages."""
    update()
    results = common.run_checks(bpy.context, lesson)
    found = {result["label"]: result["detail"] for result in results if not result["ok"]}
    if found != wanted:
        common.fail(f"{what} fails {json.dumps(found, indent=1)}\nexpected {json.dumps(wanted, indent=1)}")
    passed, total = common.summarize(results)
    said = "; ".join(dict.fromkeys(found.values()))
    return f"{what}: {passed}/{total} checks pass" + (f", fails with: {said}" if said else "")


THERE = "The six objects of the starter file are there"
EXISTS = "A collection named {} exists"
HOLDS = "{0} holds the {1} crate and the {1} barrel, and nothing else"
APART = "None of the three collections is inside another"
SHOWN = "Nothing in the three collections is hidden"
NO_CHILD = "No object is a child of another object"
EXACTLY = "The name must be the same letter for letter, with the same capital letters and spaces"


def holds(colour):
    return HOLDS.format(colour, colour.lower())


def no_such(colour, text=None):
    """The checks that fail while a collection is missing, each with the same message."""
    text = text or f'No collection named "{colour}" in this scene'
    # The checks on all three name the first that is missing.
    return {EXISTS.format(colour): text, holds(colour): text}


def prove_checks(lesson):
    """The exercise passes, and each wrong scene fails. Returns one summary line for each proof."""
    proofs = []

    def passes(what):
        proofs.append(failures(lesson, what, {}))

    def fails(what, wanted):
        proofs.append(failures(lesson, what, wanted))

    def hint_of(label):
        """The hint that the learner reads for a failed check. It must be there."""
        update()
        result = next(result for result in common.run_checks(bpy.context, lesson) if result["label"] == label)
        if result["ok"] or not result["hint"]:
            common.fail(f'"{label}" has no hint here')
        return result["hint"]

    # Ways to the right scene.
    by_colour()
    passes("made as the last hint says")
    expect("the collections are in", list(bpy.context.scene.collection.children.keys()), ["Collection", *COLOURS])
    by_colour(inside="Collection")
    passes("the three collections made inside Collection")
    new_file_with(STARTER)
    for colour in reversed(COLOURS):
        name = outliner_new()
        collection(name).name = colour
        for kind in reversed(KINDS):
            drag(f"{colour} {kind}", colour)
    passes("made in the Outliner and filled by dragging, in another order")
    by_colour()
    for name in ("Camera", "Light"):
        click(name)
        move_to("Scene Collection")
    bpy.data.collections.remove(collection("Collection"))
    passes("the first collection emptied and deleted")
    by_colour()
    outliner_new()
    click_nothing()
    move_to_new("Spare", inside="Collection")
    passes("two empty collections left over")
    by_colour()
    for name in GOODS:
        click(name)
        bpy.ops.transform.translate(value=(3, -2, 1))
        bpy.ops.transform.rotate(value=0.5, orient_axis="Z")
    passes("every object moved and turned")
    by_colour()
    tick("Collection", False)
    passes("the collection with the camera and the light without its tick")
    by_colour()
    click("Red Crate")
    bpy.ops.object.mode_set(mode="EDIT")
    passes("with a crate still in Edit Mode")
    bpy.ops.object.mode_set(mode="OBJECT")

    # Going on in the file of the steps, with Crates and Barrels still there.
    follow(LAST_STEP)
    expect("checks the sorted scene of the steps passes", [r["label"] for r in common.run_checks(bpy.context, lesson) if r["ok"]], [THERE, NO_CHILD])
    proofs.append("the finished steps: only the checks on the objects themselves pass")
    for colour in COLOURS:
        click(f"{colour} Crate")
        shift_click(f"{colour} Barrel")
        move_to_new(colour)
    passes("  then sorted by colour in the same file, with Crates and Barrels left empty")

    # What a beginner gets wrong, and the hint's way out of it.
    missing = {colour: f'No collection named "{colour}" in this scene' for colour in COLOURS}
    every = {APART: missing["Red"], SHOWN: missing["Red"]}
    new_file_with(STARTER)
    fails("the starter file, not sorted", {**no_such("Red"), **no_such("Blue"), **no_such("Yellow"), **every})
    bpy.ops.wm.read_factory_settings()
    expect("checks a new file passes", sum(r["ok"] for r in common.run_checks(bpy.context, lesson)), 0)
    proofs.append("a new file: no check passes")

    # The steps again, with new names: sorted by kind.
    follow(19)
    collection("Crates").name = "Red"
    collection("Barrels").name = "Blue"
    click_nothing()
    move_to_new("Yellow")
    fails(
        "sorted by kind into Red and Blue, and Yellow empty",
        {
            holds("Red"): '"Red Barrel" is not in "Red". It is in "Blue". "Blue Crate" is in "Red" and does not belong there, and 1 more',
            holds("Blue"): '"Blue Crate" is not in "Blue". It is in "Red". "Red Barrel" is in "Blue" and does not belong there, and 1 more',
            holds("Yellow"): '"Yellow Crate" is not in "Yellow". It is in "Red". "Yellow Barrel" is not in "Yellow". It is in "Blue"',
        },
    )
    hint_of(holds("Red"))
    for name in GOODS:  # the hint: click the object, press M and click the collection of its colour
        click(name)
        move_to(name.split()[0])
    passes("  then each object moved with M, as the hint says")

    # Names.
    by_colour()
    collection("Red").name = "Collection 2"
    fails("a collection left with the name Blender gave it", {**no_such("Red"), **every})
    hint_of(EXISTS.format("Red"))
    collection("Collection 2").name = "Red"
    passes("  then named in the Outliner, as the hint says")
    for wrong in ("red", "Reds", "Red "):
        by_colour()
        collection("Red").name = wrong
        near = f'{missing["Red"]}. There is one named "{wrong}". {EXACTLY}' if wrong != "Reds" else missing["Red"]
        fails(f'a collection named "{wrong}"', {EXISTS.format("Red"): near, holds("Red"): near, APART: near, SHOWN: near})
        collection(wrong).name = "Red"
        passes("  then named again")
    by_colour(leave=("Red Crate", "Red Barrel"))
    bpy.data.collections.remove(collection("Red"))
    click("Red Crate")
    shift_click("Red Barrel")
    bpy.ops.collection.create(name="Red")
    outside = 'A collection named "Red" is in this file, but not in this scene, so the Outliner does not list it'
    fails("the red collection made with Ctrl + G", {EXISTS.format("Red"): outside, holds("Red"): outside, APART: outside, SHOWN: outside})
    expect("a second collection named Red gets the name", bpy.data.collections.new("Red").name, "Red.001")
    by_colour()
    passes("  then a new file and a fresh starter, as the hint says")

    # Objects in the wrong place.
    by_colour(leave=("Yellow Barrel",))
    fails("an object left outside", {holds("Yellow"): '"Yellow Barrel" is not in "Yellow". It is in "Collection"'})
    click("Yellow Barrel")
    move_to("Yellow")
    passes("  then moved with M")
    by_colour()
    click("Blue Crate")
    move_to("Red")
    fails(
        "an object in the collection of another colour",
        {
            holds("Red"): '"Blue Crate" is in "Red" and does not belong there',
            holds("Blue"): '"Blue Crate" is not in "Blue". It is in "Red"',
        },
    )
    move_to("Blue")
    passes("  then moved with M")
    by_colour()
    collection("Collection").objects.link(get("Red Crate"))
    fails(
        "an object linked into two collections, with Ctrl and a drag or Shift + M",
        {holds("Red"): '"Red Crate" is in "Red" and also in "Collection". An object belongs in one collection only'},
    )
    click("Red Crate")
    move_to("Red")
    passes("  then moved with M")
    by_colour()
    click("Camera")
    move_to("Red")
    fails("the camera in a collection", {holds("Red"): '"Camera" is in "Red" and does not belong there'})
    move_to("Scene Collection")
    passes("  then moved to Scene Collection with M")
    by_colour()
    bpy.ops.mesh.primitive_cube_add(location=(0, 4, 0))
    click("Cube")
    move_to("Blue")
    fails("a new cube in a collection", {holds("Blue"): '"Cube" is in "Blue" and does not belong there'})
    by_colour()
    click("Red Crate")
    move_to_new("Red 1", inside="Red")
    fails("an object in a collection inside the right one", {holds("Red"): '"Red Crate" is not in "Red". It is in "Red 1"'})
    move_to("Red")
    passes("  then moved with M")

    # Objects that are gone.
    by_colour()
    click("Red Crate")
    bpy.ops.object.delete(confirm=False)
    gone = 'No object named "Red Crate" in this scene'
    fails("an object deleted", {THERE: gone, holds("Red"): gone, NO_CHILD: gone})
    hints = {r["label"]: bool(r["hint"]) for r in common.run_checks(bpy.context, lesson) if not r["ok"]}
    expect("  the checks with a hint for it", hints, {THERE: True, holds("Red"): False, NO_CHILD: False})
    by_colour()
    get("Blue Barrel").name = "blue barrel"
    renamed = 'No object named "Blue Barrel" in this scene'
    fails("an object renamed", {THERE: f'{renamed}. There is one named "blue barrel". {EXACTLY}', holds("Blue"): renamed, NO_CHILD: renamed})

    # Children.
    by_colour(leave=("Red Barrel",))
    drag_onto_object("Red Barrel", "Red Crate")
    child = '"Red Barrel" is a child of "Red Crate": its line in the Outliner is under that object'
    fails(
        "an object dropped on another object and so made its child",
        {holds("Red"): '"Red Barrel" is not in "Red". It is in "Collection"', NO_CHILD: child},
    )
    hint_of(NO_CHILD)
    click("Red Barrel")
    bpy.ops.object.parent_clear(type="CLEAR_KEEP_TRANSFORM")
    fails("  then Alt + P and Clear and Keep Transformation", {holds("Red"): '"Red Barrel" is not in "Red". It is in "Collection"'})
    move_to("Red")
    passes("  then moved with M")
    by_colour()
    drag_onto_object("Blue Barrel", "Blue Crate")
    fails(
        "a child inside the right collection",
        {NO_CHILD: '"Blue Barrel" is a child of "Blue Crate": its line in the Outliner is under that object'},
    )
    click("Blue Barrel")
    bpy.ops.object.parent_clear(type="CLEAR_KEEP_TRANSFORM")
    passes("  then Alt + P and Clear and Keep Transformation")

    # A collection inside another.
    by_colour()
    drag_collection("Blue", "Red")
    fails("a collection inside another", {APART: '"Blue" is inside "Red"'})
    hint_of(APART)
    drag_collection("Blue")
    passes("  then dragged onto Scene Collection, as the hint says")
    new_file_with(STARTER)
    inside = None
    for colour in COLOURS:  # each made inside the one before, as when the line of the last one is still marked
        click(f"{colour} Crate")
        shift_click(f"{colour} Barrel")
        move_to_new(colour, inside)
        inside = colour
    fails("each collection made inside the one before", {APART: '"Blue" is inside "Red". "Yellow" is inside "Blue"'})

    # Hidden.
    hidden = {
        "the eye of a collection closed": (lambda: eye("Blue", False), lambda: eye("Blue", True), '"Blue" is hidden: the eye on its line is closed'),
        "a collection without its tick": (
            lambda: tick("Red", False),
            lambda: tick("Red", True),
            '"Red" has no tick in its box, so Blender leaves out everything in it',
        ),
        "a collection switched off in all viewports": (
            lambda: setattr(collection("Yellow"), "hide_viewport", True),
            lambda: setattr(collection("Yellow"), "hide_viewport", False),
            '"Yellow" is switched off in all viewports',
        ),
        "an object hidden with H": (
            lambda: get("Red Barrel").hide_set(True),
            lambda: get("Red Barrel").hide_set(False),
            '"Red Barrel" is hidden: the eye on its line is closed',
        ),
    }
    for what, (hide, show, text) in hidden.items():
        by_colour()
        hide()
        fails(what, {SHOWN: text})
        hint_of(SHOWN)
        show()
        passes("  then shown again, as the hint says")
    by_colour(inside="Collection")
    eye("Collection", False)
    fails(
        "the three inside Collection, and its eye closed",
        {SHOWN: '"Red" is inside "Collection", and "Collection" is hidden: the eye on its line is closed'},
    )
    eye("Collection", True)
    tick("Collection", False)
    fails("  and its tick taken off, which takes them all off", {SHOWN: '"Red" has no tick in its box, so Blender leaves out everything in it'})
    tick("Collection", True)
    expect("  and its tick put back, which leaves the three without", [line(colour).exclude for colour in COLOURS], [False] * 3)
    passes("  then the box of Collection clicked again")
    return proofs


# The checks may take this long with far more objects and collections than a learner has.
MAX_SECONDS = 5


def time_checks(lesson):
    """How long the checks take in a full scene. Returns a summary line."""
    by_colour()
    mesh = get("Red Crate").data
    for number in range(40):
        crowd = bpy.data.collections.new(f"Crowd {number}")
        bpy.context.scene.collection.children.link(crowd)
        for copy in range(50):
            crowd.objects.link(bpy.data.objects.new(f"Extra {number} {copy}", mesh))
    update()
    start = time.process_time()
    line_of = failures(lesson, "with 2000 more objects in 40 more collections", {})
    seconds = time.process_time() - start
    if seconds > MAX_SECONDS:
        common.fail(f"the checks took {seconds:.2f} s of processor time, the limit is {MAX_SECONDS}")
    print(f"timing: {seconds:.2f} s of processor time")
    return line_of


def check_hotspots(lesson):
    """Returns how many hotspots each shape in the steps and the goal has."""
    named = common.lesson_models(lesson) | {lesson["exerciseModel"]}
    named |= {action["model"] for part in lesson["hotspots"] for action in part.get("make", []) if "model" in action}
    if named != set(MODELS):
        common.fail(f"the lesson names the shapes {sorted(named)}, and {sorted(MODELS)} are built")
    counts = {}
    for model in sorted(common.lesson_models(lesson)):
        MODELS[model]()
        obj = bpy.data.objects.new("Goods", merged()[0])
        bpy.context.scene.collection.objects.link(obj)
        update()
        counts[model] = common.assert_hotspots_on_surface(lesson, model, obj, max_distance=0.001)
        if not counts[model]:
            common.fail(f"{model} has no hotspot")
    return counts


def main():
    global STARTER
    lesson = common.load_lesson(LESSON_ID)
    STARTER = ASSETS / lesson["starter"]
    old_starter = STARTER.read_bytes() if STARTER.exists() else None
    ASSETS.mkdir(parents=True, exist_ok=True)
    # Old exports would hide a file this script no longer writes.
    for old in ASSETS.glob("*"):
        old.unlink()

    common.save_starter(STARTER, build_starter())
    kept_starter = common.keep_if_same(STARTER, old_starter)
    build_file = ASSETS / "build.json"
    proofs = [
        *export_shapes(build_file),
        *prove_keys(),
        *prove_facts(),
        *prove_starter(STARTER),
        *prove_selection(lesson),
        *prove_checks(lesson),
        time_checks(lesson),
    ]
    on_surface = check_hotspots(lesson)

    print(f"\nLesson {LESSON_ID}")
    for proof in proofs:
        print(f"  {proof}")
    for model, count in on_surface.items():
        print(f"  hotspots on the surface of {model}: {count}")
    print("  not run here, because the Outliner draws its lines only in a window:")
    for claim in UNPROVEN:
        print(f"    {claim}")
    print(f"  {'kept' if kept_starter else 'wrote'} {STARTER.name}: {STARTER.stat().st_size} bytes")
    print(f"  wrote {build_file.name}: {build_file.stat().st_size} bytes")


main()
