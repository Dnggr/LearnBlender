"""Builds the urn and the pillar of lesson 2-02, proves its checks work and exports its shapes.

The steps shape the starter post into an urn with a lid. The exercise asks for a pillar
with a narrow ring, so the urn must fail it. Every selection and every scale is made with
the operator that the lesson's keys start. A click is given to the operator as the number
of the edge, vertex or face that would be under the mouse.

Run it with `node scripts/run-blender.mjs solutions/2-02-select-loops.py`, then `npm run sync`.
"""

import json
import math
import sys
import tempfile
from pathlib import Path

import bmesh
import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))

import common  # noqa: E402
import facts  # noqa: E402
from replay import from_starter  # noqa: E402

LESSON_ID = "2-02-select-loops"
ASSETS = common.repo_root() / "lessons" / "assets" / LESSON_ID
MAX_BUILD_BYTES = 60_000

SIDES = 12
RADIUS = 0.5
# The heights of the lines around the post. The four in the middle were cut for the learner.
LOOPS = (0.0, 0.4, 0.8, 1.2, 1.6, 2.0)
CAP_RADIUS = 0.56
CAP_LOOPS = (2.0, 2.12)
# The lines and rings that the lesson names, counted from the floor.
LOW_LOOP, HIGH_LOOP = 2, 3
MIDDLE_RING, TOP_RING = 2, 4
# The side of the post that faces the viewer, where the mouse is.
FRONT = 10

BELLY = 1.3
NECK = 0.5
LID = 0.6
WAIST = 0.5

# Linear RGBA.
STONE = (0.56, 0.50, 0.42, 1.0)

NO_RING = "No whole ring of faces is narrower than the parts above and below it"
WIDER_RING = "A ring is wider than the parts above and below it, but it should be narrower"
HARDLY_NARROWER = (
    "A ring is only a little narrower than the parts above and below it. "
    "Select all of it and scale it in further"
)
LOPSIDED = "A ring goes in further on some sides than on others. It must be narrower all the way around"
AT_AN_END = (
    "The narrow part reaches the very top or the very bottom. It needs a wider part above it and "
    "below it, in one piece with it"
)
ONE_LINE = (
    "Only one line around the model is narrower than the parts above and below it. "
    "A ring of faces has two. Press Ctrl + Z until that line is as wide as before, "
    "then scale one whole ring of faces"
)
LINES_APART = (
    "Some narrow lines have a wider line between them, so they don't make one ring. "
    "Press Ctrl + Z until those lines are as wide as before, then scale one whole ring of faces"
)
TURNED = (
    "A ring is turned inside out. Its points went through the middle to the other side, so the "
    "model is pinched above and below the ring. A minus sign before the number does that, as in "
    "-0.5. Press Ctrl + Z until the pinch is gone, then scale the ring with a number between 0 and 1"
)
FLAT = (
    "A ring is squeezed flat from two sides, so it is much thinner one way than the other. "
    "Press Ctrl + Z until it is round again"
)
TWISTED = (
    "A ring was turned, so the faces above and below it are twisted. "
    "Press Ctrl + Z until they are straight again, and scale the ring without turning it"
)
BULGING = (
    "A line around the model is wider than the top and the bottom. "
    "Press Ctrl + Z until it is as wide as before, then make a ring narrower instead"
)
SHUT = "A ring is squeezed shut or almost shut, so hardly anything is left of its width"
UNEVEN = (
    "Some points are not level with the points next to them, so the rings can't be measured. "
    "Press Ctrl + Z until the lines around the model are level again"
)


def in_viewport():
    """Selecting a loop and scaling need a 3D viewport to run in, also without a window."""
    window = bpy.context.window_manager.windows[0]
    area = next(area for area in window.screen.areas if area.type == "VIEW_3D")
    region = next(region for region in area.regions if region.type == "WINDOW")
    return bpy.context.temp_override(window=window, area=area, region=region)


# The starter. Its vertices are numbered line by line, so a click can name what it hits.


def post_vert(loop, side):
    """The number of the vertex on line `loop` of the post, on side `side`."""
    return loop * SIDES + side % SIDES


def cap_vert(loop, side):
    return len(LOOPS) * SIDES + loop * SIDES + side % SIDES


def add_tube(bm, radius, heights):
    """A closed tube with a line of SIDES edges around it at each height."""
    loops = [
        [
            bm.verts.new(
                (
                    radius * math.cos(2 * math.pi * side / SIDES),
                    radius * math.sin(2 * math.pi * side / SIDES),
                    height,
                )
            )
            for side in range(SIDES)
        ]
        for height in heights
    ]
    for low, high in zip(loops, loops[1:]):
        for side in range(SIDES):
            after = (side + 1) % SIDES
            bm.faces.new((low[side], low[after], high[after], high[side]))
    bm.faces.new(loops[0][::-1])
    bm.faces.new(loops[-1])


def build_post():
    """Start a new scene holding only the starter: a round post with a loose cap lying on top."""
    common.reset_scene()
    bm = bmesh.new()
    add_tube(bm, RADIUS, LOOPS)
    add_tube(bm, CAP_RADIUS, CAP_LOOPS)
    mesh = bpy.data.meshes.new("Post")
    bm.to_mesh(mesh)
    bm.free()
    material = bpy.data.materials.new("Stone")
    shader = material.node_tree.nodes["Principled BSDF"]
    shader.inputs["Base Color"].default_value = STONE
    shader.inputs["Roughness"].default_value = 0.8
    material.diffuse_color = STONE  # the colour Solid shading shows
    mesh.materials.append(material)
    post = bpy.data.objects.new("Post", mesh)
    bpy.context.scene.collection.objects.link(post)
    bpy.context.view_layer.objects.active = post
    post.select_set(True)
    bpy.context.view_layer.update()
    return post


# What the keys in the lesson do, each with the operator it starts.


def edit(obj, select_mode=None):
    """Tab into Edit Mode. With `select_mode`, then 1, 2 or 3."""
    with in_viewport():
        if not obj.data.is_editmode:
            bpy.ops.object.mode_set(mode="EDIT")
        if select_mode:
            bpy.ops.mesh.select_mode(type=select_mode)


def leave(obj, name=None):
    """Tab back to Object Mode. With `name`, then F2 and the name."""
    with in_viewport():
        if obj.data.is_editmode:
            bpy.ops.object.mode_set(mode="OBJECT")
        remember("Tab")
    if name:
        obj.name = obj.data.name = name
        remember("Rename")
    bpy.context.view_layer.update()
    return obj


def edit_mesh(obj):
    bm = bmesh.from_edit_mesh(obj.data)
    for items in (bm.verts, bm.edges, bm.faces):
        items.ensure_lookup_table()
    return bm


def edge_between(obj, a, b):
    """The number of the edge between two vertices."""
    bm = edit_mesh(obj)
    edge = bm.edges.get((bm.verts[a], bm.verts[b]))
    if edge is None:
        common.fail(f"there is no edge between vertices {a} and {b}")
    return edge.index


def flat_edge(obj, loop, side=FRONT):
    """An edge of the line around the post, the one between two upright lines at the front."""
    return edge_between(obj, post_vert(loop, side), post_vert(loop, side + 1))


def upright_edge(obj, ring, side=FRONT):
    """An upright edge of a ring of faces: it joins the line under the ring to the one above it."""
    return edge_between(obj, post_vert(ring, side), post_vert(ring + 1, side))


def alt_click(edge, add=False):
    """Alt + Click with the mouse nearest this edge. With `add`, Shift + Alt + Click."""
    with in_viewport():
        bpy.ops.mesh.loop_select(object_index=0, edge_index=edge, toggle=add)


def click_vertex(obj, vertex):
    """A plain click on a point, in vertex select."""
    bm = edit_mesh(obj)
    bpy.ops.mesh.select_all(action="DESELECT")
    bm.verts[vertex].select_set(True)
    bm.select_history.add(bm.verts[vertex])
    bmesh.update_edit_mesh(obj.data)


def click_edge(obj, edge):
    """A plain click on an edge, in edge select."""
    bm = edit_mesh(obj)
    bpy.ops.mesh.select_all(action="DESELECT")
    bm.edges[edge].select_set(True)
    bm.select_history.add(bm.edges[edge])
    bmesh.update_edit_mesh(obj.data)


def click_faces(obj, faces):
    """A click on a face and Shift + Click on the others, in face select."""
    bm = edit_mesh(obj)
    bpy.ops.mesh.select_all(action="DESELECT")
    for face in faces:
        bm.faces[face].select_set(True)
    bmesh.update_edit_mesh(obj.data)


def press_l(obj, vertex, remove=False):
    """L with the mouse over a face that has this vertex. With `remove`, Shift + L."""
    bm = edit_mesh(obj)
    # Blender numbers what is under the mouse: first the vertices, then the edges, then the faces.
    under_mouse = len(bm.verts) + len(bm.edges) + bm.verts[vertex].link_faces[0].index
    with in_viewport():
        bpy.ops.mesh.select_linked_pick(object_index=0, index=under_mouse, deselect=remove)


def press_a():
    with in_viewport():
        bpy.ops.mesh.select_all(action="SELECT")


def press_alt_a():
    with in_viewport():
        bpy.ops.mesh.select_all(action="DESELECT")


def remember(what):
    """A step for Ctrl + Z to go back to. With a window, Blender keeps one after each key itself."""
    bpy.ops.ed.undo_push(message=what)


def ctrl_z():
    """Ctrl + Z, once. Returns the object, because undo makes a new one in its place."""
    if bpy.ops.ed.undo() != {"FINISHED"}:
        common.fail("there is nothing left to undo")
    return bpy.context.view_layer.objects.active


def scale(times, lock=None, **options):
    """S, the number and Enter. `lock` is the key pressed after S: "Shift + Z", "X" or "Z".

    Shift + Z leaves the height alone, and Z changes nothing but the height. Blender
    keeps the result of the keys as one number for each direction, which is what
    the operator gets here.
    """
    value, axes = {
        None: ((times, times, times), (False, False, False)),
        "Shift + Z": ((times, times, 1.0), (True, True, False)),
        "X": ((times, 1.0, 1.0), (True, False, False)),
        "Z": ((1.0, 1.0, times), (False, False, True)),
    }[lock]
    remember("Select")
    with in_viewport():
        result = bpy.ops.transform.resize(value=value, constraint_axis=axes, **options)
    remember("Scale")
    return result


def selected(obj):
    """How many vertices, edges and faces are selected, in Edit Mode."""
    bm = edit_mesh(obj)
    return tuple(sum(item.select for item in items) for items in (bm.verts, bm.edges, bm.faces))


def rings_of(obj, world=False):
    """The height and the radius of every line around the post, from the floor up."""
    obj.update_from_editmode()
    matrix = obj.matrix_world
    lines = []
    for loop in range(len(LOOPS)):
        points = [obj.data.vertices[post_vert(loop, side)].co for side in range(SIDES)]
        if world:
            points = [matrix @ point for point in points]
        heights = {round(point.z, 4) + 0.0 for point in points}
        radii = {round(math.hypot(point.x, point.y), 4) for point in points}
        lines.append((sorted(heights), sorted(radii)))
    return lines


def profile(obj):
    """The height and radius of each line when every point of it has the same ones."""
    lines = rings_of(obj)
    if any(len(heights) != 1 or len(radii) != 1 for heights, radii in lines):
        common.fail(f"a line around the post is not a level circle any more: {lines}")
    return [(heights[0], radii[0]) for heights, radii in lines]


# The models of the lesson, made with the keys the lesson gives.


def select_belly(obj):
    """2, Alt + Click the lower of the two middle lines, then Shift + Alt + Click the upper one."""
    edit(obj, "EDGE")
    alt_click(flat_edge(obj, LOW_LOOP))
    alt_click(flat_edge(obj, HIGH_LOOP), add=True)


def make_belly(obj):
    select_belly(obj)
    scale(BELLY)


def make_neck(obj):
    """3, Alt + Click an upright line of the top ring, then S, Shift + Z and the number."""
    edit(obj, "FACE")
    alt_click(upright_edge(obj, TOP_RING))
    scale(NECK, "Shift + Z")


def make_lid(obj):
    """Alt + A, L over the cap, then S, Shift + Z and the number."""
    edit(obj, "FACE")
    press_alt_a()
    press_l(obj, cap_vert(1, FRONT))
    scale(LID, "Shift + Z")


def build_belly():
    post = build_post()
    make_belly(post)
    return leave(post)


def build_necked():
    post = build_post()
    make_belly(post)
    make_neck(post)
    return leave(post)


def build_urn(name="Urn"):
    post = build_post()
    make_belly(post)
    make_neck(post)
    make_lid(post)
    return leave(post, name)


def build_only_neck():
    post = build_post()
    make_neck(post)
    return leave(post)


def build_only_lid():
    post = build_post()
    make_lid(post)
    return leave(post)


def make_waist(obj, times=WAIST, lock="Shift + Z", ring=MIDDLE_RING):
    """Hint 3: Tab, 3, Alt + Click an upright line of the middle ring, S, Shift + Z, the number, Enter."""
    edit(obj, "FACE")
    alt_click(upright_edge(obj, ring))
    scale(times, lock)


def build_pillar(times=WAIST, lock="Shift + Z", ring=MIDDLE_RING, name="Pillar"):
    post = build_post()
    make_waist(post, times, lock, ring)
    return leave(post, name)


# The lesson's shapes, as Blender builds them. The export and the hotspots are checked against these.
MODELS = {
    "post": build_post,
    "belly": build_belly,
    "necked": build_necked,
    "urn": build_urn,
    "pillar": build_pillar,
    # What one part's animation ends with: that part made on the plain post.
    "only_neck": build_only_neck,
    "only_lid": build_only_lid,
}

RING_GROUPS = ("foot", "low_ring", "mid_ring", "high_ring", "neck")
GROUPS = (*RING_GROUPS, "post_ends", "cap")


def group_of(face):
    """The part of the starter that a face is."""
    if min(face.vertices) >= len(LOOPS) * SIDES:
        return "cap"
    if len(face.vertices) > 4:
        return "post_ends"
    return RING_GROUPS[min(face.vertices) // SIDES]


def faces_of(mesh):
    return [tuple(face.vertices) for face in mesh.polygons]


def build_shapes():
    """The starter's mesh, the lesson's shapes on its vertices, and its groups.

    Selecting and scaling never add or remove a vertex, so every model has the
    starter's vertices and faces in the starter's order. Only the places differ.
    """
    mesh = build_post().data
    faces = faces_of(mesh)
    groups = {name: [] for name in GROUPS}
    for face in mesh.polygons:
        groups[group_of(face)].append(face.index)

    def edges_round(loop):
        """The numbers of the edges of a line around the post."""
        wanted = {
            frozenset((post_vert(loop, side), post_vert(loop, side + 1))) for side in range(SIDES)
        }
        return [edge.index for edge in mesh.edges if frozenset(edge.vertices) in wanted]

    edge_groups = {"loop_low": edges_round(LOW_LOOP), "loop_high": edges_round(HIGH_LOOP)}
    vertex_groups = {"point": [post_vert(LOW_LOOP, FRONT)]}

    shapes = {}
    for name, build_model in MODELS.items():
        model = build_model().data
        if faces_of(model) != faces:
            common.fail(f"the model {name} does not have the starter's faces any more")
        shapes[name] = [tuple(vert.co) for vert in model.vertices]
    # Each build starts a new scene, which frees the meshes before it. So build the starter last.
    mesh = build_post().data
    return mesh, shapes, groups, edge_groups, vertex_groups


def export_shapes(path):
    """Write build.json and prove that its shapes and groups are what Blender builds and selects."""
    common.export_build(path, *build_shapes())
    written = path.read_bytes()
    with tempfile.TemporaryDirectory() as folder:
        again = Path(folder) / path.name
        common.export_build(again, *build_shapes())
        if again.read_bytes() != written:
            common.fail(f"{path.name} differs between two exports of the same model")
    if len(written) > MAX_BUILD_BYTES:
        common.fail(f"{path.name} is {len(written)} bytes, the limit is {MAX_BUILD_BYTES}")

    build = json.loads(written)
    proofs = [
        f"shape {name} equals Blender's: "
        f"{common.assert_shape_matches(build, name, build_model().data)} faces"
        for name, build_model in MODELS.items()
    ]

    def proved(name, shape, select):
        """Select on the starter the way the lesson says. The group must be exactly that."""
        obj = MODELS[shape]()
        select(obj)
        leave(obj)
        return f"{name} ({common.assert_group_selected(build, name, shape, obj.data)})"

    def ring(number):
        def select(obj):
            edit(obj, "FACE")
            alt_click(upright_edge(obj, number))

        return select

    def line(loop):
        def select(obj):
            edit(obj, "EDGE")
            alt_click(flat_edge(obj, loop))

        return select

    def point(obj):
        edit(obj, "VERT")
        click_vertex(obj, post_vert(LOW_LOOP, FRONT))

    def cap(obj):
        # As in the steps: Alt + A first, because L adds to the neck that is still selected.
        edit(obj, "FACE")
        press_alt_a()
        press_l(obj, cap_vert(1, FRONT))

    groups = [
        proved("point", "post", point),
        proved("loop_low", "post", line(LOW_LOOP)),
        proved("loop_high", "post", line(HIGH_LOOP)),
        *(proved(name, "post", ring(number)) for number, name in enumerate(RING_GROUPS)),
        proved("cap", "post", cap),
        # The shapes on which the lesson selects these again.
        proved("neck", "belly", ring(TOP_RING)),
        proved("cap", "necked", cap),
        proved("mid_ring", "pillar", ring(MIDDLE_RING)),
    ]
    sizes = ", ".join(f"{name} {len(faces)}" for name, faces in build["groups"].items())
    return [
        *proofs,
        f"faces in each group: {sizes}",
        "groups are what Blender selects, with the number of parts: " + ", ".join(groups),
        f"two exports of {path.name} are the same {len(written)} bytes",
    ]


def expect(what, found, wanted):
    if found != wanted:
        common.fail(f"{what}: found {found}, expected {wanted}")
    return f"{what}: {found}"


def prove_keys():
    """The keys the lesson names, read from the keymap that this Blender builds. Returns summary lines."""
    path = (
        Path(bpy.utils.resource_path("LOCAL"))
        / "scripts/presets/keyconfig/keymap_data/blender_default.py"
    )
    keymap = bpy.utils.execfile(str(path))

    def items(emulate_3_button=False):
        # Blender's own defaults, which select with the left button.
        params = keymap.Params(select_mouse="LEFT", use_mouse_emulate_3_button=emulate_3_button)
        return {name: data["items"] for name, _where, data in keymap.generate_keymaps(params)}

    def bound(found, operator, key, value="PRESS", properties=(), **held):
        event = {"type": key, "value": value, **dict.fromkeys(held, True)}
        for item in found:
            name, pressed, options = item[:3]
            given = dict((options or {}).get("properties", ()))
            given.pop("TRANSFORM_OT_edge_slide", None)
            pressed = {k: v for k, v in pressed.items() if k not in ("repeat", "any")}
            if (name, pressed, given) == (operator, event, dict(properties)):
                return True
        return False

    default, emulated = items(), items(emulate_3_button=True)
    mesh, modal, view = default["Mesh"], default["Transform Modal Map"], default["3D View"]
    wanted = [
        (
            "Alt + Click selects a loop",
            mesh,
            "mesh.loop_select",
            "LEFTMOUSE",
            "CLICK",
            (),
            ("alt",),
        ),
        (
            "Shift + Alt + Click adds a loop, or takes a selected one away",
            mesh,
            "mesh.loop_select",
            "LEFTMOUSE",
            "CLICK",
            (("toggle", True),),
            ("shift", "alt"),
        ),
        (
            "L selects what is linked under the mouse",
            mesh,
            "mesh.select_linked_pick",
            "L",
            "PRESS",
            (("deselect", False),),
            (),
        ),
        (
            "Shift + L takes it away",
            mesh,
            "mesh.select_linked_pick",
            "L",
            "PRESS",
            (("deselect", True),),
            ("shift",),
        ),
        (
            "Ctrl + L selects what is linked to the selection",
            mesh,
            "mesh.select_linked",
            "L",
            "PRESS",
            (),
            ("ctrl",),
        ),
        ("A selects all", mesh, "mesh.select_all", "A", "PRESS", (("action", "SELECT"),), ()),
        (
            "Alt + A selects nothing",
            mesh,
            "mesh.select_all",
            "A",
            "PRESS",
            (("action", "DESELECT"),),
            ("alt",),
        ),
        ("1 is vertex select", mesh, "mesh.select_mode", "ONE", "PRESS", (("type", "VERT"),), ()),
        ("2 is edge select", mesh, "mesh.select_mode", "TWO", "PRESS", (("type", "EDGE"),), ()),
        ("3 is face select", mesh, "mesh.select_mode", "THREE", "PRESS", (("type", "FACE"),), ()),
        (
            "Ctrl + 3 goes to face select and widens the selection to whole faces",
            mesh,
            "mesh.select_mode",
            "THREE",
            "PRESS",
            (("use_expand", True), ("type", "FACE")),
            ("ctrl",),
        ),
        ("S scales", mesh, "transform.resize", "S", "PRESS", (), ()),
        ("Z during a scale keeps to the height", modal, "AXIS_Z", "Z", "PRESS", (), ()),
        (
            "Shift + Z during a scale leaves the height out",
            modal,
            "PLANE_Z",
            "Z",
            "PRESS",
            (),
            ("shift",),
        ),
        ("Enter confirms a scale", modal, "CONFIRM", "RET", "PRESS", (), ()),
        ("a left click confirms a scale", modal, "CONFIRM", "LEFTMOUSE", "PRESS", (), ()),
        (
            "O switches Proportional Editing",
            mesh,
            "wm.context_toggle",
            "O",
            "PRESS",
            (("data_path", "tool_settings.use_proportional_edit"),),
            (),
        ),
        ("Esc cancels a scale", modal, "CANCEL", "ESC", "PRESS", (), ()),
        ("a right click cancels a scale", modal, "CANCEL", "RIGHTMOUSE", "PRESS", (), ()),
        (
            "Numpad . frames the selection",
            view,
            "view3d.view_selected",
            "NUMPAD_PERIOD",
            "PRESS",
            (),
            (),
        ),
        (
            "the period key opens the pivot menu",
            view,
            "wm.call_menu_pie",
            "PERIOD",
            "PRESS",
            (("name", "VIEW3D_MT_pivot_pie"),),
            (),
        ),
    ]
    for what, found, operator, key, value, properties, held in wanted:
        if not bound(found, operator, key, value, properties, **dict.fromkeys(held, True)):
            common.fail(f"the keymap does not have: {what}")
    double = ("mesh.loop_select", "LEFTMOUSE", "DOUBLE_CLICK")
    if bound(default["Mesh"], *double) or not bound(emulated["Mesh"], *double):
        common.fail("a double click should select a loop only with Emulate 3 Button Mouse")
    if not bound(emulated["Mesh"], *double, (("extend", True),), shift=True):
        common.fail("with Emulate 3 Button Mouse, Shift + double click should add a loop")
    inputs = bpy.context.preferences.inputs
    expect("Emulate 3 Button Mouse is off at first", inputs.use_mouse_emulate_3_button, False)
    described = inputs.bl_rna.properties["use_mouse_emulate_3_button"].description
    expect(
        "what Emulate 3 Button Mouse says it does",
        described,
        "Emulate Middle Mouse with Alt+Left Mouse",
    )
    return [
        f"keymap of this Blender: {len(wanted)} keys of the lesson are in it",
        "keymap: a double click selects a loop with Emulate 3 Button Mouse, and only then",
    ]


def new_file_settings():
    """The pivot and the select mode of the file Blender starts with. Ask before anything changes them."""
    settings = bpy.context.scene.tool_settings
    return settings.transform_pivot_point, tuple(settings.mesh_select_mode)


def prove_steps(lesson):
    """Every step after the starter file, done in Blender and compared with its picture. Returns a summary line."""
    lines = from_starter(lesson)
    post = bpy.data.objects["Post"]
    lines.step(3).step(4).step(5, lambda: click_vertex(post, post_vert(LOW_LOOP, FRONT))).step(6)
    lines.step(7, lambda: alt_click(flat_edge(post, LOW_LOOP)))
    lines.step(8, lambda: alt_click(flat_edge(post, HIGH_LOOP), add=True)).step(9).step(10)
    lines.step(11, lambda: alt_click(upright_edge(post, TOP_RING))).step(12).step(13).step(14)
    lines.step(15, lambda: press_l(post, cap_vert(0, FRONT))).step(16).step(17).step(18)
    return lines.all_after(2).line()


def prove_facts(new_file):
    """What the lesson says about selecting and scaling, tried in this Blender. Returns summary lines."""
    settings = bpy.context.scene.tool_settings
    post = build_post()
    pivot, select_mode = new_file
    facts = [
        expect("the pivot of a new file", pivot, "MEDIAN_POINT"),
        expect("a new file selects points, edges, faces", select_mode, (True, False, False)),
    ]
    pivots = settings.bl_rna.properties["transform_pivot_point"].enum_items
    expect("the name of that pivot in the menu", pivots["MEDIAN_POINT"].name, "Median Point")
    nothing, one_loop, one_ring, cap, everything = (
        (0, 0, 0),
        (12, 12, 0),
        (24, 36, 12),
        (24, 36, 14),
        (96, 168, 76),
    )

    def lines_selected(obj):
        """The lines around the post that have every edge selected, and how many upright edges are."""
        bm = edit_mesh(obj)
        whole = [
            loop
            for loop in range(len(LOOPS))
            if all(bm.edges[flat_edge(obj, loop, side)].select for side in range(SIDES))
        ]
        upright = sum(
            bm.edges[upright_edge(obj, ring, side)].select
            for ring in range(len(LOOPS) - 1)
            for side in range(SIDES)
        )
        return whole, upright

    # Alt + Click in vertex and edge select: the loop that runs along the edge under the mouse.
    for mode in ("VERT", "EDGE"):
        edit(post, mode)
        press_alt_a()
        alt_click(flat_edge(post, LOW_LOOP))
        expect(
            f"{mode}: Alt + Click on a line around the post",
            (selected(post), lines_selected(post)),
            (one_loop, ([LOW_LOOP], 0)),
        )
        alt_click(upright_edge(post, MIDDLE_RING))
        # From the floor to the top: 6 points and 5 edges, and the first loop is no longer selected.
        expect(
            f"{mode}: Alt + Click on an upright line",
            (selected(post), lines_selected(post)),
            ((6, 5, 0), ([], 5)),
        )
    facts.append(
        "vertex and edge select: Alt + Click takes the loop along the edge, and replaces the selection"
    )

    edit(post, "EDGE")
    press_alt_a()
    alt_click(flat_edge(post, LOW_LOOP))
    alt_click(flat_edge(post, HIGH_LOOP), add=True)
    expect(
        "Shift + Alt + Click adds a loop",
        (selected(post), lines_selected(post)),
        ((24, 24, 0), ([LOW_LOOP, HIGH_LOOP], 0)),
    )
    alt_click(flat_edge(post, HIGH_LOOP), add=True)
    expect(
        "Shift + Alt + Click on a selected loop",
        (selected(post), lines_selected(post)),
        (one_loop, ([LOW_LOOP], 0)),
    )
    alt_click(flat_edge(post, HIGH_LOOP), add=True)
    edit(post, "FACE")
    expect("two loops after pressing 3", selected(post), nothing)
    facts.append(
        "Shift + Alt + Click adds a loop and takes a selected one away, and 3 drops two loops"
    )

    edit(post, "VERT")
    click_vertex(post, post_vert(LOW_LOOP, FRONT))
    expect("one point clicked", selected(post), (1, 0, 0))
    edit(post, "EDGE")
    expect("one point after pressing 2", selected(post), nothing)

    # Alt + Click in face select: the ring of faces that runs across the edge under the mouse.
    edit(post, "FACE")
    alt_click(upright_edge(post, TOP_RING))
    expect("face select: Alt + Click on an upright line", selected(post), one_ring)
    alt_click(flat_edge(post, 4))
    # A strip from the floor to the top. It stops at the two round ends, which have 12 sides.
    expect("face select: Alt + Click on a line that lies flat", selected(post), (12, 16, 5))
    facts.append(
        "face select: Alt + Click takes the ring across the edge, 12 faces round or 5 from top to bottom"
    )

    # L, Shift + L and Ctrl + L.
    for mode in ("VERT", "EDGE", "FACE"):
        edit(post, mode)
        press_alt_a()
        press_l(post, cap_vert(1, FRONT))
        expect(f"{mode}: L over the cap", selected(post), cap)
    edit(post, "FACE")
    alt_click(upright_edge(post, TOP_RING))
    press_l(post, cap_vert(1, FRONT))
    expect("L after a ring keeps the ring", selected(post), (48, 72, 26))
    press_l(post, cap_vert(1, FRONT), remove=True)
    expect("Shift + L over the cap", selected(post), one_ring)
    with in_viewport():
        bpy.ops.mesh.select_linked()
    expect(
        "Ctrl + L with a ring selected takes the whole post, not the cap",
        selected(post),
        (72, 132, 62),
    )
    press_a()
    expect("A", selected(post), everything)
    press_alt_a()
    expect("Alt + A", selected(post), nothing)
    facts.append(
        "L takes the 14 faces of the cap and adds them, Ctrl + L goes by the selection, A takes all 76 faces"
    )

    # The menus that do the same without Alt.
    edit(post, "EDGE")
    click_edge(post, flat_edge(post, LOW_LOOP))
    with in_viewport():
        bpy.ops.mesh.select_edge_loop_multi()
    expect(
        "Select > Select Loops > Edge Loops from one edge",
        (selected(post), lines_selected(post)),
        (one_loop, ([LOW_LOOP], 0)),
    )
    click_edge(post, upright_edge(post, MIDDLE_RING))
    with in_viewport():
        bpy.ops.mesh.select_edge_ring_multi()
        expect(
            "Select > Select Loops > Edge Rings from one upright edge",
            (selected(post), lines_selected(post)),
            ((24, 12, 0), ([], 12)),
        )
        bpy.ops.mesh.select_mode(type="FACE", use_expand=True)
    expect("then Ctrl + 3", selected(post), one_ring)
    leave(post)
    facts.append(
        "menus: Edge Loops takes the loop of a selected edge, and Edge Rings with Ctrl + 3 a ring of faces"
    )

    # S scales around the middle of what is selected.
    straight = [(height, RADIUS) for height in LOOPS]
    post = build_post()
    edit(post, "EDGE")
    alt_click(flat_edge(post, LOW_LOOP))
    scale(BELLY)
    low, high, wide = LOOPS[LOW_LOOP], LOOPS[HIGH_LOOP], round(RADIUS * BELLY, 4)
    middle, apart = (low + high) / 2, (high - low) / 2
    wider = list(straight)
    wider[LOW_LOOP] = (low, wide)
    expect("S on one loop changes its width and not its height", profile(post), wider)
    leave(post)

    post = build_post()
    make_belly(post)
    wider = list(straight)
    wider[LOW_LOOP] = (round(middle - apart * BELLY, 4), wide)
    wider[HIGH_LOOP] = (round(middle + apart * BELLY, 4), wide)
    expect("S on two loops also moves them apart", profile(post), wider)
    leave(post)

    post = build_post()
    select_belly(post)
    scale(BELLY, "Shift + Z")
    wider[LOW_LOOP], wider[HIGH_LOOP] = (low, wide), (high, wide)
    expect("S, Shift + Z leaves the heights alone", profile(post), wider)
    leave(post)

    post = build_post()
    make_waist(post, lock="Z")
    lower = list(straight)
    lower[LOW_LOOP] = (round(middle - apart * WAIST, 4), RADIUS)
    lower[HIGH_LOOP] = (round(middle + apart * WAIST, 4), RADIUS)
    expect("S, Z changes only the heights", profile(post), lower)
    leave(post)

    post = build_post()
    edit(post, "FACE")
    press_alt_a()
    result = scale(WAIST)
    expect("S with nothing selected", (result, profile(post)), ({"CANCELLED"}, straight))
    leave(post)
    facts.append(
        "S scales around the middle of the selection: a flat loop keeps its height, and Shift + Z keeps every height"
    )
    return facts


def only_failures(lesson, what, details):
    """The scene must fail exactly the rules in `details`, with exactly those messages."""
    results = common.assert_checks(lesson, expect_failed=list(details))
    found = {result["rule"]: result["detail"] for result in results if not result["ok"]}
    if found != details:
        common.fail(f"{what} says {found}, expected {details}")
    if not all(result["hint"] for result in results if not result["ok"]):
        common.fail(f"{what} fails a check without a hint")
    passed, total = common.summarize(results)
    failed = "; ".join(f"{rule}: {detail}" for rule, detail in details.items())
    return f"{what}: {passed}/{total} checks pass, fails {failed}"


def passes(lesson, what):
    passed, total = common.summarize(common.assert_checks(lesson, expect_failed=[]))
    return f"{what}: {passed}/{total} checks pass"


def undo_all():
    """Ctrl + Z until the post is straight again. Returns the post and how many times that was."""
    straight = [(height, RADIUS) for height in LOOPS]
    caps = [CAP_RADIUS] * SIDES * len(CAP_LOOPS)

    def is_straight(obj):
        lines = rings_of(obj)
        cap = [vert.co.to_2d().length for vert in obj.data.vertices[cap_vert(0, 0) :]]
        # The radius alone can't tell: S with -1 leaves every point as far out, on the other side.
        on_its_side = all(
            abs(obj.data.vertices[post_vert(loop, side)].co.x - RADIUS * math.cos(2 * math.pi * side / SIDES)) < 1e-4
            for loop in range(len(LOOPS))
            for side in range(SIDES)
        )
        return (
            on_its_side
            and lines == [([height], [radius]) for height, radius in straight]
            and all(abs(found - wanted) < 1e-4 for found, wanted in zip(cap, caps, strict=True))
        )

    obj, times = bpy.context.view_layer.objects.active, 0
    while not is_straight(obj):
        obj, times = ctrl_z(), times + 1
    return obj, times


# Wrong models a beginner makes with these keys. Each starts from a fresh post in
# Edit Mode and leaves it there, so that a fix can go on from it.


def wrong_one_line(obj, mode):
    """Alt + Click in edge or vertex select: one line around the post instead of a ring of faces."""
    edit(obj, mode)
    alt_click(flat_edge(obj, LOW_LOOP))
    scale(WAIST)


def wrong_lines_apart(obj):
    """Two lines that are not next to each other, in edge select."""
    edit(obj, "EDGE")
    alt_click(flat_edge(obj, LOW_LOOP))
    alt_click(flat_edge(obj, 4), add=True)
    scale(WAIST, "Shift + Z")


def wrong_top_line(obj):
    """The line under the cap. It has nothing above it that is joined to it."""
    edit(obj, "EDGE")
    alt_click(edge_between(obj, post_vert(5, FRONT), post_vert(5, FRONT + 1)))
    scale(WAIST)


def wrong_through_the_line(obj):
    """S with the 3D cursor on the floor as pivot, and a number so small that the ring sinks into the foot."""
    settings = bpy.context.scene.tool_settings
    settings.transform_pivot_point = "CURSOR"
    make_waist(obj, 0.4, lock=None)
    settings.transform_pivot_point = "MEDIAN_POINT"


def wrong_strip(obj):
    """Alt + Click in face select with the mouse nearest a line that lies flat."""
    edit(obj, "FACE")
    alt_click(flat_edge(obj, LOW_LOOP))
    scale(WAIST)


def wrong_front_only(obj, lock=None):
    """The faces of the ring clicked one by one: the seven that can be seen, without the back."""
    edit(obj, "FACE")
    bm = edit_mesh(obj)
    ring = [
        face.index for face in bm.faces if min(v.index for v in face.verts) // SIDES == MIDDLE_RING
    ]
    click_faces(obj, [face for face in ring[:SIDES] if (face - ring[0] - FRONT + 3) % SIDES < 7])
    if selected(obj)[2] != 7:
        common.fail(f"{selected(obj)[2]} faces of the ring are selected, expected 7")
    scale(WAIST, lock)


def wrong_everything(obj):
    edit(obj, "FACE")
    press_a()
    scale(WAIST)


def wrong_linked(obj):
    """L over the post takes all of it."""
    edit(obj, "FACE")
    press_l(obj, post_vert(MIDDLE_RING, FRONT))
    scale(WAIST)


def wrong_cap(obj):
    edit(obj, "FACE")
    press_l(obj, cap_vert(1, FRONT))
    scale(WAIST)


def wrong_nothing_selected(obj):
    edit(obj, "FACE")
    press_alt_a()
    scale(WAIST)


def wrong_flat(obj):
    """The ring scaled as asked, then S, X and 0, which squeezes it to a sheet."""
    make_waist(obj)
    scale(0, "X")


def wrong_oval(obj):
    """The ring scaled as asked, then S, X and 0.3."""
    make_waist(obj)
    scale(0.3, "X")


def wrong_turned(obj, degrees):
    """The ring scaled as asked, then R, Z and a number."""
    make_waist(obj)
    remember("Select")
    with in_viewport():
        bpy.ops.transform.rotate(value=math.radians(degrees), orient_axis="Z")
    remember("Rotate")


def wrong_lines_wider(obj):
    """The lines above and below the ring made wider, in edge select."""
    edit(obj, "EDGE")
    alt_click(flat_edge(obj, 1))
    alt_click(flat_edge(obj, 4), add=True)
    scale(1.5, "Shift + Z")


def waist(times=WAIST, lock="Shift + Z", ring=MIDDLE_RING):
    return lambda obj: make_waist(obj, times, lock, ring)


WRONG = {
    # what the learner did: (how, what narrow_rings says)
    "nothing but the name": (lambda obj: edit(obj), NO_RING),
    "one line scaled in edge select": (lambda obj: wrong_one_line(obj, "EDGE"), ONE_LINE),
    "one line scaled in vertex select": (lambda obj: wrong_one_line(obj, "VERT"), ONE_LINE),
    "two lines with one between them scaled": (wrong_lines_apart, LINES_APART),
    "the line under the cap scaled": (wrong_top_line, AT_AN_END),
    "ring sunk into the foot, pivot on the 3D cursor": (wrong_through_the_line, ONE_LINE),
    "a strip from top to bottom scaled": (wrong_strip, UNEVEN),
    "only the front of the ring scaled": (wrong_front_only, UNEVEN),
    "only the front of the ring scaled, with Shift + Z": (
        lambda obj: wrong_front_only(obj, "Shift + Z"),
        LOPSIDED,
    ),
    "ring scaled with 1.5": (waist(1.5), WIDER_RING),
    "ring scaled with 5 instead of 0.5": (waist(5), WIDER_RING),
    "ring scaled with 1.05": (waist(1.05), WIDER_RING),
    "ring scaled with 0.95": (waist(0.95), HARDLY_NARROWER),
    "ring scaled with 0.8": (waist(0.8), HARDLY_NARROWER),
    "ring scaled with 0.04": (waist(0.04), SHUT),
    "ring scaled with 0": (waist(0, None), SHUT),
    "ring scaled with 0 and Shift + Z": (waist(0), SHUT),
    "ring scaled with -0.5": (waist(-0.5), TURNED),
    "ring scaled with -0.5, without Shift + Z": (waist(-0.5, None), TURNED),
    "ring scaled with -1": (waist(-1), TURNED),
    "ring scaled with -0.04": (waist(-0.04), TURNED),
    "ring scaled with 0.5, then with X and 0": (wrong_flat, FLAT),
    "ring scaled with 0.5, then with X and 0.3": (wrong_oval, FLAT),
    "ring turned 60 degrees": (lambda obj: wrong_turned(obj, 60), TWISTED),
    "ring turned 90 degrees": (lambda obj: wrong_turned(obj, 90), TWISTED),
    "the lines above and below the ring made wider": (wrong_lines_wider, BULGING),
    "ring scaled with Z instead of Shift + Z": (waist(WAIST, "Z"), NO_RING),
    "ring scaled with X instead of Shift + Z": (waist(WAIST, "X"), LOPSIDED),
    "top ring scaled": (waist(ring=TOP_RING), AT_AN_END),
    "lowest ring scaled": (waist(ring=0), AT_AN_END),
    "everything scaled after A": (wrong_everything, NO_RING),
    "the whole post scaled after L": (wrong_linked, NO_RING),
    "the cap scaled": (wrong_cap, NO_RING),
    "S with nothing selected": (wrong_nothing_selected, NO_RING),
}


def prove_checks(lesson):
    """The pillar passes, and each wrong model fails. Returns one summary line for each proof."""
    hints = {check["rule"]: check["hint"] for check in lesson["checks"]}
    build_pillar()
    proofs = [passes(lesson, "pillar (hint 3: S, Shift + Z, 0.5)")]
    build_pillar(lock=None)
    proofs.append(passes(lesson, "pillar scaled with S alone, so the ring is lower too"))
    # Checked while the learner is still in Edit Mode.
    post = build_post()
    make_waist(post)
    post.name = post.data.name = "Pillar"
    proofs.append(passes(lesson, "pillar still in Edit Mode"))
    make_waist(post)
    leave(post)
    proofs.append(passes(lesson, "pillar with the ring scaled twice"))

    post = build_post()
    select_belly(post)
    scale(WAIST, "Shift + Z")
    leave(post, "Pillar")
    proofs.append(passes(lesson, "pillar made in edge select from the two lines of the ring"))

    build_pillar(times=0.75)
    proofs.append(passes(lesson, "ring scaled with 0.75, the least that passes"))

    for ring in (1, 3):
        build_pillar(ring=ring)
        proofs.append(passes(lesson, f"ring {ring + 1} of 5 scaled instead of the middle one"))

    for degrees in (1, 3, 10, 45, 90, 180):
        for axis in (0, 1):
            pillar = build_pillar()
            pillar.rotation_euler[axis] = math.radians(degrees)
            bpy.context.view_layer.update()
            common.assert_checks(lesson, expect_failed=[])
    proofs.append("pillar leaning by 1, 3, 10, 45, 90 and 180 degrees about X and Y: all checks pass")

    pillar = build_pillar()
    pillar.scale = (0.02, 0.02, 0.02)
    with in_viewport():
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    proofs.append(passes(lesson, "pillar 4 cm high, with its scale applied"))

    # The first sentence of the hint: a ring that is hardly narrower is selected and scaled again.
    post = build_post()
    make_waist(post, 0.95)
    make_waist(post)
    leave(post, "Pillar")
    proofs.append(passes(lesson, "ring scaled with 0.95, then selected again and scaled with 0.5"))
    post = build_post()
    wrong_front_only(post, "Shift + Z")
    make_waist(post)
    leave(post, "Pillar")
    proofs.append(passes(lesson, "front of the ring scaled, then all of it selected and scaled"))

    post = build_post()
    edit(post, "FACE")
    alt_click(upright_edge(post, 1))
    alt_click(upright_edge(post, 3), add=True)
    scale(WAIST, "Shift + Z")
    leave(post, "Pillar")
    proofs.append(
        passes(
            lesson, "pillar with the rings beside the middle one scaled, which narrows all three"
        )
    )

    pillar = build_pillar()
    pillar.scale = (-2, 1.5, 1.2)
    pillar.rotation_euler.z = 0.7
    pillar.location = (3, -2, 1)
    with in_viewport():
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        bpy.ops.mesh.primitive_cube_add(location=(0, 0, 0))
    bpy.context.view_layer.update()
    proofs.append(
        passes(
            lesson,
            "pillar mirrored and resized with its scale applied, turned, moved, beside a cube",
        )
    )

    for what, (make, detail) in WRONG.items():
        post = build_post()
        make(post)
        leave(post, "Pillar")
        proofs.append(only_failures(lesson, what, {"narrow_rings": detail}))
        # The hint of the check must mend every one of them: Ctrl + Z, then the ring again.
        # That takes back the name too, when anything had to be undone.
        post, times = undo_all()
        if times and (post.name, post.mode) != ("Post", "EDIT"):
            common.fail(f"{what}: Ctrl + Z ends with {post.name} in {post.mode}")
        make_waist(post)
        leave(post, "Pillar")
        common.assert_checks(lesson, expect_failed=[])
    proofs.append(f"the hint of narrow_rings, with real undo, mends all {len(WRONG)} of them")
    if "Ctrl + Z" not in hints["narrow_rings"] or "Alt" not in hints["narrow_rings"]:
        common.fail("the hint of narrow_rings no longer says what the proof above does")

    pillar = build_pillar()
    pillar.scale = (1, 1, 1.5)
    bpy.context.view_layer.update()
    proofs.append(
        only_failures(
            lesson,
            "pillar stretched in Object Mode",
            {"scale_applied": "Scale is (1.000, 1.000, 1.500). Apply it with Ctrl + A > Scale"},
        )
    )
    with in_viewport():
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    proofs.append(passes(lesson, "  after Object > Apply > Scale"))

    # S in Object Mode on a plain post: the whole object is smaller and nothing is narrower.
    post = build_post()
    post.name = post.data.name = "Pillar"
    post.scale = (WAIST, WAIST, WAIST)
    bpy.context.view_layer.update()
    proofs.append(
        only_failures(
            lesson,
            "post scaled in Object Mode",
            {
                "scale_applied": "Scale is (0.500, 0.500, 0.500). Apply it with Ctrl + A > Scale",
                "narrow_rings": NO_RING,
            },
        )
    )

    # Copying the steps must not be enough to pass the exercise.
    build_urn(name="Pillar")
    proofs.append(only_failures(lesson, "urn renamed Pillar", {"narrow_rings": WIDER_RING}))

    build_pillar(name="Post")
    results = common.assert_checks(
        lesson, expect_failed=[check["rule"] for check in lesson["checks"]]
    )
    proofs.append(f"pillar still named Post: {results[0]['detail']}")
    post = bpy.context.scene.objects["Post"]
    post.name = post.data.name = "Pillar"
    proofs.append(passes(lesson, "  after F2 and the name"))
    return proofs


def prove_fixes(lesson):
    """The fixes in Common mistakes that are steps, done on the mistake. Returns summary lines."""
    proofs = []

    # A plain Alt + Click replaces a wrong loop.
    post = build_post()
    edit(post, "EDGE")
    alt_click(upright_edge(post, MIDDLE_RING))
    alt_click(flat_edge(post, LOW_LOOP))
    expect("Alt + Click again after the wrong line", selected(post), (12, 12, 0))
    edit(post, "FACE")
    alt_click(flat_edge(post, LOW_LOOP))
    alt_click(upright_edge(post, MIDDLE_RING))
    expect("Alt + Click again after the strip", selected(post), (24, 36, 12))
    scale(WAIST, "Shift + Z")
    leave(post, "Pillar")
    proofs.append(passes(lesson, "fix: Alt + Click again on the right line, then scale"))

    # Shift + Alt + Click on a loop that was taken away brings it back.
    post = build_post()
    select_belly(post)
    alt_click(flat_edge(post, HIGH_LOOP), add=True)
    alt_click(flat_edge(post, HIGH_LOOP), add=True)
    expect("Shift + Alt + Click twice more", selected(post), (24, 24, 0))
    leave(post)

    # Without Alt + Click: the menus.
    post = build_post()
    edit(post, "EDGE")
    click_edge(post, upright_edge(post, MIDDLE_RING))
    with in_viewport():
        bpy.ops.mesh.select_edge_ring_multi()
        bpy.ops.mesh.select_mode(type="FACE", use_expand=True)
    scale(WAIST, "Shift + Z")
    leave(post, "Pillar")
    proofs.append(passes(lesson, "fix: Select > Select Loops > Edge Rings, Ctrl + 3, then scale"))

    # L added to a selection: Alt + A first.
    post = build_post()
    make_neck(post)
    press_l(post, cap_vert(1, FRONT))
    expect("L while the neck is selected", selected(post), (48, 72, 26))
    press_alt_a()
    press_l(post, cap_vert(1, FRONT))
    expect("Alt + A, then L", selected(post), (24, 36, 14))
    leave(post)
    proofs.append("fix: Alt + A before L leaves only the cap selected")

    # The whole post turned orange: Alt + A, then Alt + Click.
    post = build_post()
    edit(post, "FACE")
    press_l(post, post_vert(MIDDLE_RING, FRONT))
    press_alt_a()
    alt_click(upright_edge(post, MIDDLE_RING))
    scale(WAIST, "Shift + Z")
    leave(post, "Pillar")
    proofs.append(
        passes(lesson, "fix: Alt + A after L took the whole post, then Alt + Click and scale")
    )

    # The pivot was changed to the 3D cursor, which a new file has at the middle of the floor.
    straight = [(height, RADIUS) for height in LOOPS]
    post = build_post()
    bpy.context.scene.tool_settings.transform_pivot_point = "CURSOR"
    make_waist(post, lock=None)
    sunk = list(straight)
    sunk[LOW_LOOP] = (LOOPS[LOW_LOOP] * WAIST, RADIUS * WAIST)
    sunk[HIGH_LOOP] = (LOOPS[HIGH_LOOP] * WAIST, RADIUS * WAIST)
    expect("S with the 3D cursor as pivot sinks the ring to the floor", profile(post), sunk)
    leave(post, "Pillar")
    # The ring stands on a flat step now. It is still a ring that is narrower than the rest.
    proofs.append(passes(lesson, "pivot on the 3D cursor, S and 0.5, so the ring sank to a step"))
    post, _times = undo_all()
    bpy.context.scene.tool_settings.transform_pivot_point = "MEDIAN_POINT"
    make_waist(post, lock=None)
    expect(
        "the ring after Ctrl + Z and Median Point", profile(post), profile(build_pillar(lock=None))
    )
    proofs.append("fix: Ctrl + Z, Median Point, then S again puts the ring where it belongs")

    # The pivot was changed to the active element, which is the edge that was clicked last.
    post = build_post()
    bpy.context.scene.tool_settings.transform_pivot_point = "ACTIVE_ELEMENT"
    select_belly(post)
    scale(BELLY)
    if all(len(radii) == 1 for _heights, radii in rings_of(post)):
        common.fail("with the active element as pivot the loops should slide to one side")
    post = ctrl_z()
    expect("the two loops after one Ctrl + Z", selected(post), (24, 24, 0))
    bpy.context.scene.tool_settings.transform_pivot_point = "MEDIAN_POINT"
    scale(BELLY)
    expect("belly after Median Point", profile(post), profile(build_belly()))
    proofs.append(
        "fix: with the active element as pivot the loops slide to one side, and one Ctrl + Z, "
        "Median Point and S mend it"
    )

    # A wrong number, or Z without Shift: one Ctrl + Z, the ring is still selected, S again.
    for times, lock in ((5, "Shift + Z"), (5, None), (WAIST, "Z")):
        post = build_post()
        make_waist(post, times, lock)
        post = ctrl_z()
        expect("the ring after one Ctrl + Z", selected(post), (24, 36, 12))
        scale(WAIST, "Shift + Z")
        leave(post, "Pillar")
        common.assert_checks(lesson, expect_failed=[])
    proofs.append("fix: after 5 for 0.5, or Z for Shift + Z, one Ctrl + Z and S again pass 3/3")

    # The faces clicked one by one: Ctrl + Z, then Alt + Click.
    post = build_post()
    wrong_front_only(post)
    post, _times = undo_all()
    make_waist(post)
    leave(post, "Pillar")
    proofs.append(passes(lesson, "fix: Ctrl + Z after scaling only the front, then Alt + Click"))

    # Proportional Editing drags the other rings along.
    post = build_post()
    edit(post, "FACE")
    alt_click(upright_edge(post, MIDDLE_RING))
    scale(
        WAIST,
        use_proportional_edit=True,
        proportional_size=1.0,
        proportional_edit_falloff="SMOOTH",
    )
    foot, first = profile(post)[:2]
    if not (foot[1] < RADIUS and first[1] < RADIUS):
        common.fail(f"Proportional Editing should make the rings below narrower: {foot}, {first}")
    post = ctrl_z()
    expect("the ring after Ctrl + Z", selected(post), (24, 36, 12))
    scale(WAIST)
    expect("the ring without Proportional Editing", profile(post), profile(build_pillar(lock=None)))
    proofs.append("fix: Proportional Editing narrows the foot too, and Ctrl + Z and S again mend it")

    # S in Object Mode on the whole post: Ctrl + Z, Tab, the ring.
    post = build_post()
    remember("Load")
    with in_viewport():
        bpy.ops.transform.resize(value=(WAIST, WAIST, WAIST))
    remember("Scale")
    post = ctrl_z()
    make_waist(post)
    leave(post, "Pillar")
    proofs.append(passes(lesson, "fix: Ctrl + Z after S in Object Mode, then the ring in Edit Mode"))
    return proofs


def prove_close(lesson):
    """Frame Selected in step 3 makes the faces of the post large enough to click."""
    (post,) = facts.load_starter(lesson)
    whole = [vert.co.copy() for vert in post.data.vertices]
    ring = [(x, y, z) for x in (0.5,) for y in (-0.13, 0.13) for z in (0.8, 1.2)]
    return facts.goes_close(lesson, lesson["steps"][2], ring, whole, 80)


def check_hotspots(lesson):
    """Returns how many hotspots each shape in the steps and the goal has."""
    shown = common.lesson_models(lesson)
    unknown = {*shown, lesson["exerciseModel"]} - MODELS.keys()
    if unknown:
        common.fail(f"the lesson names shapes that are not built: {', '.join(sorted(unknown))}")
    return {
        model: common.assert_hotspots_on_surface(lesson, model, MODELS[model](), max_distance=0.002)
        for model in sorted(shown)
    }


def main():
    lesson = common.load_lesson(LESSON_ID)
    new_file = new_file_settings()
    starter = ASSETS / lesson["starter"]
    old_starter = starter.read_bytes() if starter.exists() else None
    # Old exports would hide a file this script no longer writes.
    for old in ASSETS.glob("*"):
        old.unlink()

    common.save_starter(starter, [build_post()])
    kept_starter = common.keep_if_same(starter, old_starter)
    build_file = ASSETS / "build.json"
    proofs = [
        *export_shapes(build_file),
        prove_steps(lesson),
        *prove_keys(),
        *prove_facts(new_file),
        *prove_checks(lesson),
        *prove_fixes(lesson),
        facts.opens_with_starter(lesson),
        prove_close(lesson),
    ]
    on_surface = check_hotspots(lesson)

    print(f"\nLesson {LESSON_ID}")
    print("  the starter is saved with nothing selected")
    for proof in proofs:
        print(f"  {proof}")
    for model, count in on_surface.items():
        print(f"  hotspots on the surface of {model}: {count}")
    print(f"  {'kept' if kept_starter else 'wrote'} {starter.name}: {starter.stat().st_size} bytes")
    print(f"  wrote {build_file.name}: {build_file.stat().st_size} bytes")


main()
