"""Builds the crystal and the ramp of lesson 2-01, proves its checks work and exports its shapes.

The steps build the crystal. The exercise asks for the ramp, so the crystal must fail it.
Every mode, select mode and move is made with the operator the lesson's keys start.
A click needs a window, so `click` selects the part in Blender's own mesh and refuses
when the select mode would not let the learner click that kind of part.

Run it with `node scripts/run-blender.mjs solutions/2-01-edit-mode.py`, then `node scripts/sync-lessons.mjs`.
"""

import json
import sys
import tempfile
import time
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))

import common  # noqa: E402
import facts  # noqa: E402
from replay import click_at, from_starter  # noqa: E402

LESSON_ID = "2-01-edit-mode"
ASSETS = common.repo_root() / "lessons" / "assets" / LESSON_ID
MAX_BUILD_BYTES = 60_000

SIZE = 1.0
# How far the lesson moves the tip, the front edge and the top, and the exercise its edge.
TIP_UP, EDGE_DOWN, TOP_UP, RAMP_DOWN = 0.5, -0.5, 1.5, -0.8
X, Y, Z = 0, 1, 2

# Where the parts of the starter block are that the lesson clicks, as their middles.
TIP = (0.5, 0.5, 1.0)  # the top corner at the far right in Blender's first view
FRONT_LEFT = (-0.5, -0.5, 1.0)
NEAR = (0.5, -0.5, 1.0)  # the top corner nearest to the viewer, front right
FRONT_EDGE = (0.0, -0.5, 1.0)  # the top edge of the side on the left
BACK_EDGE = (0.0, 0.5, 1.0)
RIGHT_EDGE = (0.5, 0.0, 1.0)  # the top edge of the side on the right
LEFT_EDGE = (-0.5, 0.0, 1.0)
LOW_FRONT_EDGE = (0.0, -0.5, 0.0)
LOW_BACK_EDGE = (0.0, 0.5, 0.0)
UPRIGHT_EDGE = (0.5, -0.5, 0.5)
TOP = (0.0, 0.0, 1.0)
FRONT = (0.0, -0.5, 0.5)

MODES = {"VERT": (True, False, False), "EDGE": (False, True, False), "FACE": (False, False, True)}

# Linear RGBA.
BLUE = (0.25, 0.50, 0.80, 1.0)

LEVEL = "The top is level, so it does not slope yet"
BENT = "The top is bent, so its corners do not lie on one flat slope"
MORE_FACES = "Has more than 6 faces, and some of them may lie hidden on top of others"
FEWER_FACES = "Has fewer than 6 faces"


def goes_down(found):
    return f"The top goes down {found:.2f} m from its high side to its low side, needs 0.80 m"


def low_side(found):
    return f"The low side of the top is {found:.2f} m above the lowest point of the object, needs 0.20 m"


def expect(what, found, wanted):
    if found != wanted:
        common.fail(f"{what}: found {found}, expected {wanted}")
    return f"{what}: {found}"


def build_block(name="Block"):
    """Start a new scene holding only the starter block: a cube of 1 m that stands on the grid."""
    common.reset_scene()
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=SIZE)
    for vert in bm.verts:
        vert.co.z += SIZE / 2
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    material = bpy.data.materials.new("Block")
    shader = material.node_tree.nodes["Principled BSDF"]
    shader.inputs["Base Color"].default_value = BLUE
    shader.inputs["Roughness"].default_value = 0.5
    material.diffuse_color = BLUE  # the colour Solid shading shows
    mesh.materials.append(material)
    block = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(block)
    bpy.context.view_layer.objects.active = block
    block.select_set(True)
    bpy.context.view_layer.update()
    return block


# What the learner's keys do, with the operators those keys start.


def tab(obj):
    """Tab: into Edit Mode, or back out of it."""
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode="EDIT", toggle=True)
    bpy.context.view_layer.update()


def press(kind):
    """1, 2 or 3 on the number row."""
    bpy.ops.mesh.select_mode(type=kind)


def select_mode():
    return tuple(bpy.context.tool_settings.mesh_select_mode)


def selected(obj):
    """How many vertices, edges and faces are selected, in Edit Mode."""
    bm = bmesh.from_edit_mesh(obj.data)
    return tuple(sum(item.select for item in items) for items in (bm.verts, bm.edges, bm.faces))


def middle(item):
    if isinstance(item, bmesh.types.BMVert):
        return item.co.copy()
    if isinstance(item, bmesh.types.BMEdge):
        return (item.verts[0].co + item.verts[1].co) / 2
    return item.calc_center_median()


def click(obj, kind, where, shift=False):
    """A click, or a Shift-click, on the vertex, edge or face whose middle is nearest to `where`.

    A plain click drops what was selected, as `deselect_all` does in the keymap.
    """
    if select_mode() != MODES[kind]:
        common.fail(f"can't click a {kind} while the select mode is {select_mode()}")
    if not shift:
        bpy.ops.mesh.select_all(action="DESELECT")
    bm = bmesh.from_edit_mesh(obj.data)
    items = {"VERT": bm.verts, "EDGE": bm.edges, "FACE": bm.faces}[kind]
    near = sorted(items, key=lambda item: (middle(item) - Vector(where)).length)
    if (middle(near[0]) - Vector(where)).length > 0.3 or (middle(near[1]) - Vector(where)).length < 0.4:
        common.fail(f"no single {kind} is near {where}")
    near[0].select_set(True)
    bm.select_history.add(near[0])
    bm.select_flush_mode()
    bmesh.update_edit_mesh(obj.data)


def move(amount, axis=Z):
    """G, an axis key, the number and Enter. Without an axis key (`axis` None) the number goes to X."""
    value = [0.0, 0.0, 0.0]
    value[X if axis is None else axis] = amount
    constraint = tuple(axis == number for number in (X, Y, Z))
    result = bpy.ops.transform.translate(value=value, orient_type="GLOBAL", constraint_axis=constraint)
    bpy.context.view_layer.update()
    return result


def take_back(slip):
    """Do `slip`, then Ctrl + Z once. Returns the object, because undo makes a new one.

    Blender keeps no history by itself without a window, so the moments before and after
    the slip are stored here, as a window would. The undo must bring back the mesh, the
    place, the mode and the selection.
    """

    def state():
        obj = bpy.context.object
        mesh = bmesh.from_edit_mesh(obj.data).verts if obj.mode == "EDIT" else obj.data.vertices
        corners = [tuple(round(value, 5) for value in vert.co) for vert in mesh]
        picked = selected(obj) if obj.mode == "EDIT" else None
        return obj.mode, tuple(obj.location), corners, picked, select_mode()

    bpy.ops.ed.undo_push(message="Before")
    before = state()
    slip()
    bpy.ops.ed.undo_push(message="Slip")
    if state() == before:
        common.fail("the slip changed nothing, so there is nothing to take back")
    expect("Ctrl + Z ends", bpy.ops.ed.undo(), {"FINISHED"})
    expect("the model after Ctrl + Z", state(), before)
    return bpy.context.object


def rename(obj, name):
    """F2, the name and Enter."""
    obj.name = obj.data.name = name
    bpy.context.view_layer.update()
    return obj


def follow(last):
    """Do the lesson's steps 1 to `last`. What each step says is selected afterward is checked here."""

    def check(step, mode, counts):
        expect(f"select mode after step {step}", select_mode(), MODES[mode])
        expect(f"vertices, edges and faces selected after step {step}", selected(block), counts)

    block = build_block()
    if last >= 4:
        tab(block)
        check(4, "VERT", (0, 0, 0))
    if last >= 6:
        click(block, "VERT", TIP)
        check(6, "VERT", (1, 0, 0))
    if last >= 7:
        move(TIP_UP)
    if last >= 8:
        click(block, "VERT", NEAR, shift=True)
        check(8, "VERT", (2, 1, 0))
    if last >= 9:
        press("EDGE")
        check(9, "EDGE", (2, 1, 0))
    if last >= 10:
        click(block, "EDGE", FRONT_EDGE)
        check(10, "EDGE", (2, 1, 0))
    if last >= 11:
        move(EDGE_DOWN)
    if last >= 12:
        press("FACE")
        check(12, "FACE", (0, 0, 0))
    if last >= 13:
        click(block, "FACE", TOP)
        check(13, "FACE", (4, 4, 1))
    if last >= 14:
        move(TOP_UP)
    if last >= 15:
        tab(block)
    if last >= 16:
        rename(block, "Crystal")
    return block


def leave(obj):
    """Out of Edit Mode, so the mesh holds what was done there."""
    if obj.data.is_editmode:
        tab(obj)
    return obj


def build_ramp(*moves, name="Ramp", block=None):
    """The exercise: Tab, then each move, Tab, F2 and the name.

    A move is the select mode, the parts that are clicked and Shift-clicked, the number and
    the axis key. Without moves it is the one the last hint gives. A move of the same parts
    as the one before it needs no clicks, because they are still selected.
    """
    block = block or build_block()
    tab(block)
    before = None
    for kind, parts, amount, *axis in moves or [("EDGE", [FRONT_EDGE], RAMP_DOWN)]:
        if (kind, parts) != before:
            press(kind)
            for number, part in enumerate(parts):
                click(block, kind, part, shift=number > 0)
        before = (kind, parts)
        move(amount, *axis)
    tab(block)
    return rename(block, name)


# The lesson's shapes, as Blender builds them. The export and the hotspots are checked against these.
MODELS = {
    "block": lambda: follow(2),
    "pointed": lambda: leave(follow(7)),
    "slanted": lambda: leave(follow(11)),
    "crystal": lambda: follow(16),
    "ramp": build_ramp,
}

# The six faces of the block, by the way each one points.
GROUPS = {
    "top": (0, 0, 1),
    "under": (0, 0, -1),
    "front": (0, -1, 0),
    "back": (0, 1, 0),
    "left": (-1, 0, 0),
    "right": (1, 0, 0),
}
EDGE_GROUPS = {"front_edge": FRONT_EDGE, "right_edge": RIGHT_EDGE}
VERTEX_GROUPS = {"tip": TIP, "near": NEAR}

# Bottom first, then from left to right. Blender wants one number to sort by. The site
# splits a face into triangles from its lowest vertex, and for the top that has to be
# the front left corner: Blender folds the bent top from there to the tip.
SORT = Vector((10, 1, 100))


def at(items, where, middle_of):
    """The number of the item of the starter block whose middle is at `where`."""
    found = [item.index for item in items if (middle_of(item) - Vector(where)).length < 1e-4]
    if len(found) != 1:
        common.fail(f"{len(found)} parts are at {where}, expected one")
    return found[0]


def build_shapes():
    """The block's mesh, the lesson's shapes on its vertices, and its groups.

    No step adds or removes a part, so every shape is the block with some vertices moved. Returns the paints of the shapes too.
    """
    # Every model starts as the same block, so its vertices have the numbers of the block's.
    # Building one empties the scene, so the positions are copied before the next is built.
    moved = {}
    for name, build_model in MODELS.items():
        model = build_model().data
        moved[name] = ([tuple(vert.co) for vert in model.vertices], len(model.polygons))

    block = build_block()
    mesh = block.data
    start = [vert.co.copy() for vert in mesh.vertices]
    order = sorted(range(len(start)), key=lambda number: start[number].dot(SORT))
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.verts.sort(key=lambda vert: vert.co.dot(SORT))
    bm.faces.sort(key=lambda face: face.calc_center_median().dot(SORT))
    bm.to_mesh(mesh)
    bm.free()
    if [tuple(vert.co) for vert in mesh.vertices] != [tuple(start[number]) for number in order]:
        common.fail("the sorted block does not have its vertices in the expected order")
    groups = {
        name: [face.index for face in mesh.polygons if face.normal.dot(Vector(normal)) > 0.99]
        for name, normal in GROUPS.items()
    }
    edge_groups = {
        name: [at(mesh.edges, where, lambda edge: sum((mesh.vertices[v].co for v in edge.vertices), Vector()) / 2)]
        for name, where in EDGE_GROUPS.items()
    }
    vertex_groups = {
        name: [at(mesh.vertices, where, lambda vert: vert.co)] for name, where in VERTEX_GROUPS.items()
    }

    shapes = {}
    for name, (positions, faces) in moved.items():
        if len(positions) != len(start) or faces != len(mesh.polygons):
            common.fail(f"{name} does not have the vertices and faces of the block")
        shapes[name] = [positions[number] for number in order]
    # The block is blue in Blender, and no step changes its material.
    paint = common.paint_of(block.active_material)
    return (mesh, shapes, groups, edge_groups, vertex_groups), {name: {"*": paint} for name in shapes}


def triangles_of(points, faces):
    """The triangles that faces with four corners that are not flat are split into, by their corners."""
    found = set()
    for face in faces:
        if len(face) != 4:
            continue
        a, b, c, d = (Vector(points[vertex]) for vertex in face)
        if abs((b - a).cross(c - a).dot(d - a)) < 1e-9:
            continue
        for triangle in ((a, b, c), (a, c, d)):
            found.add(frozenset(tuple(round(value, 4) + 0.0 for value in corner) for corner in triangle))
    return found


def assert_folds_match(build, shape, obj) -> int:
    """A bent face must fold along the same line on the site as in Blender. Returns how many do.

    The site splits a face from its first vertex. Blender splits from where the face
    starts too, both in Object Mode and in Edit Mode.
    """
    flat = build["shapes"][shape]
    points = [flat[start : start + 3] for start in range(0, len(flat), 3)]
    site = triangles_of(points, build["faces"])

    mesh = obj.data
    mesh.calc_loop_triangles()
    coords = [tuple(vert.co) for vert in mesh.vertices]
    in_object_mode = {
        frozenset(tuple(round(value, 4) + 0.0 for value in coords[vertex]) for vertex in triangle.vertices)
        for triangle in mesh.loop_triangles
    }
    tab(obj)
    bm = bmesh.from_edit_mesh(mesh)
    in_edit_mode = {
        frozenset(tuple(round(value, 4) + 0.0 for value in loop.vert.co) for loop in triangle)
        for triangle in bm.calc_loop_triangles()
    }
    tab(obj)
    for where, blender in (("Object Mode", in_object_mode), ("Edit Mode", in_edit_mode)):
        if not site <= blender:
            common.fail(
                f"shape {shape} folds a bent face along another line than Blender does in {where}\n"
                f"  only on the site: {sorted(map(sorted, site - blender))}"
            )
    return len(site) // 2


def export_shapes(path):
    """Write build.json and prove that its shapes are what Blender builds. Returns summary lines."""

    def export(to):
        parts, paints = build_shapes()
        common.export_build(to, *parts, paints=paints)

    export(path)
    written = path.read_bytes()
    with tempfile.TemporaryDirectory() as folder:
        again = Path(folder) / path.name
        export(again)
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
    folds = {name: assert_folds_match(build, name, build_model()) for name, build_model in MODELS.items()}
    proofs.append(
        expect(
            "faces that are bent, and fold on the site along the line Blender uses",
            folds,
            {"block": 0, "pointed": 1, "slanted": 1, "crystal": 1, "ramp": 0},
        )
    )

    # The top of the practice model folds from the tip to the opposite corner, as step 7 says.
    pointed = MODELS["pointed"]().data
    pointed.calc_loop_triangles()
    fold = [
        {tuple(round(value, 3) for value in pointed.vertices[vertex].co) for vertex in triangle.vertices}
        for triangle in pointed.loop_triangles
    ]
    tip, opposite = (0.5, 0.5, 1.5), (-0.5, -0.5, 1.0)
    if sum(tip in triangle and opposite in triangle for triangle in fold) != 2:
        common.fail("the top does not fold from the tip to the opposite corner")
    proofs.append("the bent top folds from the tip to the opposite corner")

    proofs += prove_groups(build)
    sizes = ", ".join(f"{name} {len(faces)}" for name, faces in build["groups"].items())
    return [
        *proofs,
        f"faces in each group: {sizes}",
        f"two exports of {path.name} are the same {len(written)} bytes",
    ]


def prove_groups(build):
    """Each group is exactly what the step that shows it has selected. Returns summary lines.

    Every proof builds its own scene, so each is finished before the next one starts.
    """

    def proof(name, shape, obj):
        count = common.assert_group_selected(build, name, shape, leave(obj).data)
        return f"group {name} is what is selected on {shape}: {count}"

    def clicked_alone():
        """The corner that is Shift-clicked in step 8, clicked on its own."""
        block = build_block()
        tab(block)
        click(block, "VERT", NEAR)
        return block

    def both_corners():
        flat = build["shapes"]["pointed"]
        wanted = sorted(
            tuple(flat[vertex * 3 : vertex * 3 + 3])
            for name in ("tip", "near")
            for vertex in build["vertexGroups"][name]
        )
        mesh = leave(follow(8)).data
        found = sorted(tuple(round(value, 4) + 0.0 for value in vert.co) for vert in mesh.vertices if vert.select)
        if wanted != found:
            common.fail(f"tip and near are {wanted}, but step 8 selects {found}")
        return "groups tip and near together are what is selected after step 8"

    return [
        proof("tip", "block", follow(6)),
        proof("tip", "pointed", follow(7)),
        proof("near", "block", clicked_alone()),
        both_corners(),
        proof("right_edge", "pointed", follow(9)),
        proof("front_edge", "pointed", follow(10)),
        proof("front_edge", "slanted", follow(11)),
        proof("top", "slanted", follow(13)),
        proof("top", "crystal", follow(14)),
    ]


def prove_steps(lesson):
    """Every step after the starter file, done in Blender and compared with its picture. Returns a summary line."""
    lines = from_starter(lesson)
    lines.step(3).step(4).step(5).step(6, click_at("vertex", TIP)).step(7)
    raised = (*TIP[:2], TIP[2] + TIP_UP)
    lines.step(8, click_at("vertex", raised, NEAR)).step(9).step(10, click_at("edge", FRONT_EDGE)).step(11)
    middle = TOP[2] + (TIP_UP + 2 * EDGE_DOWN) / 4
    lines.step(12).step(13, click_at("face", (*TOP[:2], middle))).step(14).step(15).step(16)
    return lines.all_after(2).line()


def prove_facts():
    """What the lesson says about Edit Mode, tried in this Blender. Returns summary lines."""
    common.reset_scene()
    facts = [expect("a new file starts in vertex select", select_mode(), MODES["VERT"])]
    settings = bpy.context.scene.tool_settings
    facts.append(expect("Proportional Editing is off in a new file", settings.use_proportional_edit, False))
    facts.append(
        expect(
            "moves follow the world's axes in a new file",
            bpy.context.scene.transform_orientation_slots[0].type,
            "GLOBAL",
        )
    )

    def switched(start, parts, *keys):
        """What is selected after clicking `parts` in select mode `start` and pressing `keys`."""
        block = build_block()
        tab(block)
        press(start)
        for number, part in enumerate(parts):
            click(block, start, part, shift=number > 0)
        found = [selected(block)]
        for key in keys:
            press(key)
            found.append(selected(block))
        return found

    facts += [
        expect("one vertex, then 2", switched("VERT", [TIP], "EDGE"), [(1, 0, 0), (0, 0, 0)]),
        expect(
            "both ends of an edge, then 2, then 3",
            switched("VERT", [TIP, NEAR], "EDGE", "FACE"),
            [(2, 1, 0), (2, 1, 0), (0, 0, 0)],
        ),
        expect("one edge, then 3", switched("EDGE", [FRONT_EDGE], "FACE"), [(2, 1, 0), (0, 0, 0)]),
        expect("one face, then 2, then 1, then 3", switched("FACE", [TOP], "EDGE", "VERT", "FACE"), [(4, 4, 1)] * 4),
    ]

    def heights(obj, axis=Z):
        return sorted({round(vert.co[axis], 3) + 0.0 for vert in leave(obj).data.vertices})

    block = follow(6)
    facts.append(expect("G, Z, 0.5 on one vertex ends", move(TIP_UP), {"FINISHED"}))
    facts.append(expect("  and the heights are", heights(block), [0, 1, 1.5]))

    block = follow(6)
    move(0.5, None)
    facts.append(expect("G, 0.5 without an axis key moves along X, to", heights(block, X), [-0.5, 0.5, 1]))

    block = follow(4)
    before = [tuple(vert.co) for vert in bmesh.from_edit_mesh(block.data).verts]
    facts.append(expect("G, Z, 0.5 with nothing selected ends", move(TIP_UP), {"CANCELLED"}))
    after = [tuple(vert.co) for vert in bmesh.from_edit_mesh(block.data).verts]
    facts.append(expect("  and the mesh is the same", after == before, True))

    block = build_block()
    move(RAMP_DOWN)
    facts.append(expect("G, Z, -0.8 in Object Mode moves the object to", round(block.location.z, 3), -0.8))
    facts.append(expect("  and leaves the mesh at the heights", heights(block), [0, 1]))

    block = follow(14)
    facts.append(expect("the scale after moving parts in Edit Mode", tuple(block.scale), (1, 1, 1)))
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


def change_mesh(obj, change):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    change(bm)
    bm.to_mesh(obj.data)
    bm.free()
    bpy.context.view_layer.update()


def load_starter(path):
    """What Load starter file does: the objects of the file, added to this scene."""
    with bpy.data.libraries.load(str(path), link=False) as (source, target):
        target.objects = source.objects
    for obj in target.objects:
        bpy.context.collection.objects.link(obj)
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
    bpy.context.view_layer.update()
    return target.objects[0]


def prove_starter(starter):
    """What steps 1 and 2 say about the starter file, in Blender's own new file. Returns summary lines."""
    bpy.ops.wm.read_factory_settings()
    cube = bpy.data.objects["Cube"]
    block = load_starter(starter)

    def reach(obj):
        points = [obj.matrix_world @ vert.co for vert in obj.data.vertices]
        return [(round(min(p[axis] for p in points), 4), round(max(p[axis] for p in points), 4)) for axis in (X, Y, Z)]

    facts = [
        expect("the starter object is named", block.name, "Block"),
        expect("the block reaches, along X, Y and Z", reach(block), [(-0.5, 0.5), (-0.5, 0.5), (0, 1)]),
        expect("the gray cube of a new file reaches", reach(cube), [(-1, 1), (-1, 1), (-1, 1)]),
    ]
    bpy.data.objects.remove(cube)
    tab(block)
    facts.append(expect("select mode after Load starter file and Tab", select_mode(), MODES["VERT"]))
    facts.append(expect("  and the vertices, edges and faces selected", selected(block), (0, 0, 0)))
    tab(block)
    return facts


def prove_checks(lesson, starter):
    """The ramp passes, and each wrong model fails. Returns one summary line for each proof."""
    edge = ("EDGE", [FRONT_EDGE])
    build_ramp()
    proofs = [passes(lesson, "ramp, made as the last hint says")]

    # The same from the starter file, in a new file that still has a camera and a light.
    bpy.ops.wm.read_factory_settings()
    bpy.data.objects.remove(bpy.data.objects["Cube"])
    bpy.ops.mesh.primitive_monkey_add(location=(3, 3, 1))
    bpy.context.object.select_set(False)
    build_ramp(block=load_starter(starter))
    proofs.append(passes(lesson, "ramp made from the starter file, beside a camera, a light and another mesh"))

    for what, where in (("back", BACK_EDGE), ("right", RIGHT_EDGE), ("left", LEFT_EDGE)):
        build_ramp(("EDGE", [where], RAMP_DOWN))
        proofs.append(passes(lesson, f"ramp that slopes down to the {what} edge"))

    ramp = build_ramp()
    ramp.scale = (-2, 1.5, 1)
    ramp.rotation_euler.z = 0.7
    ramp.location = (3, -2, 1)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    bpy.context.view_layer.update()
    proofs.append(passes(lesson, "ramp mirrored and resized with its scale applied, turned and moved"))

    tab(build_ramp())
    proofs.append(passes(lesson, "ramp that is still in Edit Mode"))

    build_ramp(name="Block")
    results = common.assert_checks(lesson, expect_failed=[check["rule"] for check in lesson["checks"]])
    proofs.append(f"ramp still named Block: {results[0]['detail']}")

    build_ramp().scale = (1.5, 1, 1)
    bpy.context.view_layer.update()
    proofs.append(
        only_failures(
            lesson,
            "ramp stretched in Object Mode",
            {"scale_applied": "Scale is (1.500, 1.000, 1.000). Apply it with Ctrl + A > Scale"},
        )
    )

    def split_low_edge(bm):
        low = next(e for e in bm.edges if (middle(e) - Vector((0, 0.5, 0))).length < 1e-4)
        bmesh.utils.edge_split(low, low.verts[0], 0.5)

    change_mesh(build_ramp(), split_low_edge)
    proofs.append(
        only_failures(lesson, "ramp with an extra point on an edge", {"no_ngons": "2 faces have more than 4 sides"})
    )

    def cut_round(bm):
        geometry = [*bm.verts, *bm.edges, *bm.faces]
        bmesh.ops.bisect_plane(bm, geom=geometry, plane_co=(0, 0, 0.1), plane_no=(0, 0, 1))

    change_mesh(build_ramp(), cut_round)
    proofs.append(only_failures(lesson, "ramp with a cut around it", {"face_count": MORE_FACES}))

    def delete_under(bm):
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.normal.z < -0.99], context="FACES_ONLY")

    change_mesh(build_ramp(), delete_under)
    proofs.append(only_failures(lesson, "ramp with its bottom face deleted", {"face_count": FEWER_FACES}))

    # E on the edge and Esc leaves a second edge and a face without size. G then moves that edge.
    block = build_block()
    tab(block)
    press("EDGE")
    click(block, "EDGE", FRONT_EDGE)
    bpy.ops.mesh.extrude_region_move(TRANSFORM_OT_translate={"value": (0, 0, 0)})
    expect("faces after a cancelled extrude", len(bmesh.from_edit_mesh(block.data).faces), 7)
    move(RAMP_DOWN)
    tab(block)
    rename(block, "Ramp")
    proofs.append(
        only_failures(
            lesson,
            "edge extruded, cancelled and moved",
            {"face_count": MORE_FACES, "top_slope": LEVEL},
        )
    )

    # A on the finished ramp, then E and Esc: every face is there twice, one of them turned around.
    ramp = build_ramp()
    tab(ramp)
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.extrude_region_move(TRANSFORM_OT_translate={"value": (0, 0, 0)})
    tab(ramp)
    proofs.append(
        only_failures(
            lesson,
            "ramp with everything extruded and cancelled",
            {"face_count": MORE_FACES, "top_slope": "Some faces lie on top of each other, so the top can't be measured"},
        )
    )

    # The wrong models a beginner makes with G. Each fails only the slope.
    wrong = [
        ("block that was only renamed", [], LEVEL),
        ("one corner moved in vertex select", [("VERT", [NEAR], RAMP_DOWN)], BENT),
        ("top face moved in face select", [("FACE", [TOP], RAMP_DOWN)], LEVEL),
        ("edge moved without the minus sign", [(*edge, -RAMP_DOWN)], low_side(1.0)),
        ("edge moved twice", [(*edge, RAMP_DOWN), (*edge, RAMP_DOWN)], goes_down(1.6)),
        ("edge moved as far as in the steps", [(*edge, EDGE_DOWN)], goes_down(0.5)),
        ("edge moved down to the ground", [(*edge, -1.0)], goes_down(1.0)),
        ("8 typed instead of 0.8", [(*edge, -8.0)], goes_down(8.0)),
        ("edge moved without an axis key", [(*edge, RAMP_DOWN, None)], LEVEL),
        ("edge moved along Y", [(*edge, RAMP_DOWN, Y)], LEVEL),
        ("edge moved along Y, into the block", [(*edge, -RAMP_DOWN, Y)], LEVEL),
        ("right edge moved without an axis key", [("EDGE", [RIGHT_EDGE], RAMP_DOWN, None)], LEVEL),
        ("edge moved down, and into the block", [(*edge, RAMP_DOWN), (*edge, 0.9, Y)], BENT),
        ("whole side moved in face select", [("FACE", [FRONT], RAMP_DOWN)], low_side(1.0)),
        ("whole side moved up", [("FACE", [FRONT], -RAMP_DOWN)], low_side(1.0)),
        ("an edge of the bottom moved", [("EDGE", [LOW_FRONT_EDGE], RAMP_DOWN)], LEVEL),
        ("an upright edge moved", [("EDGE", [UPRIGHT_EDGE], RAMP_DOWN)], BENT),
        ("two opposite top edges moved", [("EDGE", [FRONT_EDGE, BACK_EDGE], RAMP_DOWN)], LEVEL),
        ("two top edges that meet moved", [("EDGE", [FRONT_EDGE, RIGHT_EDGE], RAMP_DOWN)], BENT),
    ]
    for what, moves, detail in wrong:
        if moves:
            build_ramp(*moves)
        else:
            rename(build_block(), "Ramp")
        proofs.append(only_failures(lesson, what, {"top_slope": detail}))

    block = build_block()
    tab(block)
    bpy.ops.mesh.select_all(action="SELECT")
    move(RAMP_DOWN)
    tab(block)
    rename(block, "Ramp")
    proofs.append(only_failures(lesson, "everything selected and moved", {"top_slope": LEVEL}))

    block = build_block()
    tab(block)
    press("EDGE")
    expect("a move with nothing selected ends", move(RAMP_DOWN), {"CANCELLED"})
    tab(block)
    rename(block, "Ramp")
    proofs.append(only_failures(lesson, "nothing selected", {"top_slope": LEVEL}))

    block = build_block()
    move(RAMP_DOWN)
    rename(block, "Ramp")
    proofs.append(only_failures(lesson, "whole block moved in Object Mode", {"top_slope": LEVEL}))

    # What the hints and the fixes say to do next must end in a ramp that passes.
    build_ramp(("VERT", [NEAR], RAMP_DOWN), ("VERT", [FRONT_LEFT], RAMP_DOWN))
    proofs.append(passes(lesson, "one corner moved, then the other end of the same edge"))
    build_ramp(("VERT", [FRONT_LEFT, NEAR], RAMP_DOWN))
    proofs.append(passes(lesson, "both ends of an edge Shift-clicked in vertex select and moved"))

    # The same slips, put right with Ctrl + Z.
    down = ("EDGE", [FRONT_EDGE], RAMP_DOWN)

    def edge_clicked(where=FRONT_EDGE):
        block = build_block()
        tab(block)
        press("EDGE")
        click(block, "EDGE", where)
        return block

    def finish(block, what):
        """Tab and the name. The ramp must pass."""
        rename(leave(block), "Ramp")
        proofs.append(passes(lesson, what))

    for what, where, amount, axis in (
        ("without the minus sign", FRONT_EDGE, -RAMP_DOWN, Z),
        ("without an axis key", RIGHT_EDGE, RAMP_DOWN, None),
    ):
        edge_clicked(where)
        block = take_back(lambda amount=amount, axis=axis: move(amount, axis))
        move(RAMP_DOWN)  # the edge is still selected
        finish(block, f"edge moved {what}, Ctrl + Z, moved right")

    edge_clicked()
    block = take_back(lambda: bpy.ops.mesh.extrude_region_move(TRANSFORM_OT_translate={"value": (0, 0, 0)}))
    move(RAMP_DOWN)
    finish(block, "extrude cancelled, Ctrl + Z, then the edge moved")

    block = build_block()
    tab(block)
    press("FACE")
    click(block, "FACE", FRONT)
    block = take_back(lambda: move(RAMP_DOWN))
    tab(block)
    build_ramp(down, block=block)
    proofs.append(passes(lesson, "whole side moved, Ctrl + Z, then the edge alone"))

    block = build_block()
    tab(block)
    bpy.ops.mesh.select_all(action="SELECT")
    block = take_back(lambda: move(RAMP_DOWN))
    bpy.ops.mesh.select_all(action="DESELECT")
    expect("selected after Alt + A", selected(block), (0, 0, 0))
    tab(block)
    build_ramp(down, block=block)
    proofs.append(passes(lesson, "everything moved, Ctrl + Z, Alt + A, then the edge alone"))

    build_block()
    block = take_back(lambda: move(RAMP_DOWN))
    build_ramp(down, block=block)
    proofs.append(passes(lesson, "whole block moved in Object Mode, Ctrl + Z, then its edge in Edit Mode"))

    for what, clicked in (("all of it", None), ("one edge", LOW_BACK_EDGE)):
        ramp = build_ramp()
        tab(ramp)
        press("EDGE")
        if clicked:
            click(ramp, "EDGE", clicked)
        else:
            bpy.ops.mesh.select_all(action="SELECT")
        ramp = take_back(lambda: bpy.ops.mesh.subdivide())
        finish(ramp, f"ramp with {what} subdivided, Ctrl + Z")

    # A block that was moved in Object Mode by mistake is still a ramp once its edge goes down.
    block = build_block()
    move(RAMP_DOWN)
    build_ramp(block=block)
    proofs.append(passes(lesson, "whole block moved in Object Mode, then its edge in Edit Mode"))

    # Object > Apply > Scale, as the hint of the scale check says.
    ramp = build_ramp()
    ramp.scale = (1.5, 1, 1)
    bpy.context.view_layer.update()
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    bpy.context.view_layer.update()
    proofs.append(passes(lesson, "ramp stretched in Object Mode, then Object > Apply > Scale"))

    # Copying the steps must not be enough to pass the exercise.
    rename(follow(16), "Ramp")
    proofs.append(only_failures(lesson, "crystal renamed Ramp", {"top_slope": BENT}))
    return proofs


def prove_close(lesson):
    """The wheel in step 3 makes the block larger, and the finished crystal still fits in the view."""
    facts.load_starter(lesson)
    block = [(x, y, z) for x in (-0.5, 0.5) for y in (-0.5, 0.5) for z in (0, 1)]
    crystal = [vert.co.copy() for vert in follow(16).data.vertices]
    facts.load_starter(lesson)
    return facts.goes_close(lesson, lesson["steps"][2], block, crystal, 160, notches=4)


def time_checks(lesson):
    """How long the checks take on a ramp with many faces. Returns a summary line."""

    def cut_up(bm):
        bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=40, use_grid_fill=True)

    ramp = build_ramp()
    change_mesh(ramp, cut_up)
    faces = len(ramp.data.polygons)
    start = time.perf_counter()
    results = common.run_checks(bpy.context, lesson)
    seconds = time.perf_counter() - start
    failed = [result["rule"] for result in results if not result["ok"]]
    if failed != ["face_count"]:
        common.fail(f"the ramp with {faces} faces fails {failed}, expected only face_count")
    if seconds > 1:
        common.fail(f"the checks took {seconds:.2f} s on {faces} faces")
    return f"the checks on a ramp cut into {faces} faces take less than a second"


def check_hotspots(lesson):
    """Returns how many hotspots each shape in the steps and the goal has."""
    shown = common.lesson_models(lesson)
    unknown = {*shown, lesson["exerciseModel"]} - MODELS.keys()
    if unknown:
        common.fail(f"the lesson names shapes that are not built: {', '.join(sorted(unknown))}")
    return {
        model: common.assert_hotspots_on_surface(lesson, model, leave(MODELS[model]()), max_distance=0.001)
        for model in sorted(shown)
    }


def main():
    lesson = common.load_lesson(LESSON_ID)
    starter = ASSETS / lesson["starter"]
    old_starter = starter.read_bytes() if starter.exists() else None
    # Old exports would hide a file this script no longer writes.
    for old in ASSETS.glob("*"):
        old.unlink()

    common.save_starter(starter, [build_block()])
    kept_starter = common.keep_if_same(starter, old_starter)
    build_file = ASSETS / "build.json"
    proofs = [
        *export_shapes(build_file),
        prove_steps(lesson),
        *prove_facts(),
        *prove_starter(starter),
        *prove_checks(lesson, starter),
        time_checks(lesson),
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
