"""Builds the fire brazier of the level 2 project, proves its checks and exports the stages of the plan.

The steps are a plan in stages, and the exercise asks for the brazier itself. So here the finished
follow-along model must pass, which is different from the lessons. What must not pass is every stage
before it. Everything is made with the operators that the learner's keys start.

Run it with `node scripts/run-blender.mjs solutions/2-11-fire-brazier.py`, then `node scripts/sync-lessons.mjs`.
"""

import importlib.util
import inspect
import json
import re
import math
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

LESSON_ID = "2-11-fire-brazier"
ASSETS = common.repo_root() / "lessons" / "assets" / LESSON_ID
MAX_BUILD_BYTES = 60_000

SIDES = 8
FOOT_RADIUS, FOOT_DEPTH = 0.35, 0.08
STEM_INSET, STEM_UP = 0.2, 0.6
BOWL_UP, BOWL_SCALE, WALL_UP = 0.25, 3.6, 0.15
RIM_INSET, HOLLOW, FLOOR_SCALE = 0.08, 0.25, 0.6
CUTS, KNOT_SCALE, BEVEL = 2, 1.4, 0.02

# From the middle of a side to the middle of the model, compared with a corner to the middle.
FLAT = math.cos(math.pi / SIDES)
STEM_RADIUS = FOOT_RADIUS - STEM_INSET / FLAT
BOWL_RADIUS = STEM_RADIUS * BOWL_SCALE
INNER_RADIUS = BOWL_RADIUS - RIM_INSET / FLAT
FLOOR_RADIUS = INNER_RADIUS * FLOOR_SCALE
KNOT_RADIUS = STEM_RADIUS * KNOT_SCALE
STEM_TOP = FOOT_DEPTH + STEM_UP
CUT_HEIGHTS = tuple(FOOT_DEPTH + STEM_UP * n / (CUTS + 1) for n in range(1, CUTS + 1))
CONE_TOP = STEM_TOP + BOWL_UP
TOP = CONE_TOP + WALL_UP
FLOOR = TOP - HOLLOW


# The learner's keys.


def in_viewport():
    """The mesh operators need a 3D viewport to run in, also without a window."""
    window = bpy.context.window_manager.windows[0]
    area = next(area for area in window.screen.areas if area.type == "VIEW_3D")
    region = next(region for region in area.regions if region.type == "WINDOW")
    return bpy.context.temp_override(window=window, area=area, region=region)


def run(operator, **options):
    """One operator, which must do something."""
    with in_viewport():
        result = operator(**options)
    if result != {"FINISHED"}:
        common.fail(f"{operator.idname()} with {options} ended as {result}")
    bpy.context.view_layer.update()


def add_cylinder(sides=SIDES, radius=FOOT_RADIUS, depth=FOOT_DEPTH, z=FOOT_DEPTH / 2):
    """Shift + A, Mesh, Cylinder, and the numbers of the plan in its panel, in an empty scene."""
    common.reset_scene()
    run(bpy.ops.mesh.primitive_cylinder_add, vertices=sides, radius=radius, depth=depth, location=(0, 0, z))
    return bpy.context.object


def edit(mode="FACE"):
    """Tab, then 1, 2 or 3."""
    if not bpy.context.object.data.is_editmode:
        run(bpy.ops.object.mode_set, mode="EDIT")
    # Pressing the number of the mode that is on does nothing.
    if tuple(bpy.context.tool_settings.mesh_select_mode) != tuple(mode == kind for kind in ("VERT", "EDGE", "FACE")):
        run(bpy.ops.mesh.select_mode, type=mode)


def leave():
    if bpy.context.object.data.is_editmode:
        run(bpy.ops.object.mode_set, mode="OBJECT")
    return bpy.context.object


def mesh_of():
    """The mesh being edited, and its object. Every place below is in the world."""
    obj = bpy.context.object
    bm = bmesh.from_edit_mesh(obj.data)
    for items in (bm.verts, bm.edges, bm.faces):
        items.ensure_lookup_table()
        items.index_update()
    return bm, obj.matrix_world


def click(wanted, kind="faces", shift=False):
    """A click on the one part that `wanted` is true for, which gets the place of its middle in the world."""
    if not shift:
        run(bpy.ops.mesh.select_all, action="DESELECT")
    bm, matrix = mesh_of()

    def middle(item):
        return matrix @ (item.co if kind == "verts" else sum((v.co for v in item.verts), Vector()) / len(item.verts))

    found = [item for item in getattr(bm, kind) if wanted(middle(item))]
    if len(found) != 1:
        common.fail(f"a click should reach one of the {kind}, and {len(found)} fit")
    found[0].select_set(True)
    bm.select_history.add(found[0])
    bm.select_flush_mode()
    bmesh.update_edit_mesh(bpy.context.object.data)


def click_flat(z):
    """A click on the flat face in the middle at a height."""
    bm, matrix = mesh_of()
    flat = [f for f in bm.faces if all(abs((matrix @ v.co).z - z) < 1e-4 for v in f.verts)]
    if len(flat) > 1:  # the middle one, inside the border around it
        flat = [f for f in flat if (matrix @ f.calc_center_median()).to_2d().length < 1e-3]
    if len(flat) != 1:
        common.fail(f"{len(flat)} flat faces lie in the middle at {z}")
    number = flat[0].index
    run(bpy.ops.mesh.select_all, action="DESELECT")
    bm, _matrix = mesh_of()
    bm.faces[number].select_set(True)
    bmesh.update_edit_mesh(bpy.context.object.data)


def click_flats(z):
    """A click on every flat face at a height, with Shift from the second one on."""
    run(bpy.ops.mesh.select_all, action="DESELECT")
    bm, matrix = mesh_of()
    for face in bm.faces:
        if all(abs((matrix @ vert.co).z - z) < 1e-4 for vert in face.verts):
            face.select_set(True)
    bmesh.update_edit_mesh(bpy.context.object.data)


def alt_click(wanted, shift=False):
    """Alt + Click on an edge: the first one whose two ends in the world `wanted` accepts."""
    bm, matrix = mesh_of()
    edge = next((e for e in bm.edges if wanted(*(matrix @ v.co for v in e.verts))), None)
    if edge is None:
        common.fail("there is no such edge to click")
    run(bpy.ops.mesh.loop_select, object_index=0, edge_index=edge.index, extend=shift)


def level(z, radius=None):
    """An edge that lies flat at a height, and with `radius` one with its ends that far from the middle."""

    def fits(a, b):
        flat = abs(a.z - z) < 1e-4 and abs(b.z - z) < 1e-4
        return flat and (radius is None or all(abs(v.to_2d().length - radius) < 1e-3 for v in (a, b)))

    return fits


def upright(low, high):
    """An edge between two heights."""
    return lambda a, b: abs(min(a.z, b.z) - low) < 1e-4 and abs(max(a.z, b.z) - high) < 1e-4


def inset(width):
    run(bpy.ops.mesh.inset, thickness=width)


def extrude(length):
    run(
        bpy.ops.mesh.extrude_region_move,
        TRANSFORM_OT_translate={
            "value": (0, 0, length), "orient_type": "NORMAL", "constraint_axis": (False, False, True)
        },
    )  # fmt: skip


def scale(times, flat=False):
    """S, the number. `flat` is Shift + Z."""
    run(bpy.ops.transform.resize, value=(times, times, 1 if flat else times), constraint_axis=(flat, flat, False))


def move(z):
    """G, Z, the number."""
    run(bpy.ops.transform.translate, value=(0, 0, z), constraint_axis=(False, False, True))


def loop_cut(wanted, cuts):
    bm, matrix = mesh_of()
    edge = next(e.index for e in bm.edges if wanted(*(matrix @ v.co for v in e.verts)))
    run(
        bpy.ops.mesh.loopcut_slide,
        MESH_OT_loopcut={"number_cuts": cuts, "object_index": 0, "edge_index": edge},
        TRANSFORM_OT_edge_slide={"value": 0.0},
    )


def corner(radius, number, z, sides=SIDES):
    """The place of a corner. With eight sides number 0 is on the right, and they go round against the clock.

    Blender starts a cylinder at the back, which is the same places when `sides` can be divided by four.
    """
    angle = 2 * math.pi * number / sides + (0 if sides % 4 == 0 else math.pi / 2)
    return Vector((radius * math.cos(angle), radius * math.sin(angle), z))


# The cuts across a face with eight corners: click the first, Shift-click the second, J.
CROSS = ((0, 3), (4, 7))


def join(radius, z, pairs=CROSS, sides=SIDES):
    for one, other in pairs:
        for number, shift in ((one, False), (other, True)):
            at = corner(radius, number, z, sides)
            click(lambda place, at=at: (place - at).length < 1e-4, "verts", shift)
        run(bpy.ops.mesh.vert_connect_path)


def clean():
    """A, M, By Distance, then Shift + N."""
    run(bpy.ops.mesh.select_all, action="SELECT")
    run(bpy.ops.mesh.remove_doubles)
    run(bpy.ops.mesh.normals_make_consistent, inside=False)


def finish(name="Brazier"):
    obj = leave()
    obj.name = name
    bpy.context.view_layer.update()
    return obj


# The plan. Each stage does what its step says and goes on from the one before.


def stage_ring():
    edit()
    click_flat(FOOT_DEPTH)
    inset(STEM_INSET)


def stage_bevel():
    edit("EDGE")
    alt_click(level(FOOT_DEPTH, FOOT_RADIUS))
    alt_click(level(TOP, BOWL_RADIUS), shift=True)
    run(bpy.ops.mesh.bevel, offset=BEVEL)


def stage_floor():
    edit("VERT")
    join(FLOOR_RADIUS, FLOOR)


def stage_knot():
    edit()
    alt_click(upright(*CUT_HEIGHTS))
    scale(KNOT_SCALE, flat=True)


# Shape, the step that ends with it, and what is done to get there. `tube` and `pit` show only in a part.
PLAN = (
    ("disc", "s1", lambda: None),
    ("ring", "s3", stage_ring),
    ("stem", "s4", lambda: extrude(STEM_UP)),
    ("tube", None, lambda: extrude(BOWL_UP)),
    ("cone", "s5", lambda: scale(BOWL_SCALE)),
    ("cup", "s6", lambda: extrude(WALL_UP)),
    ("rim", "s7", lambda: inset(RIM_INSET)),
    ("pit", None, lambda: extrude(-HOLLOW)),
    ("hollow", "s8", lambda: scale(FLOOR_SCALE)),
    ("cuts", "s9", lambda: loop_cut(upright(FOOT_DEPTH, STEM_TOP), CUTS)),
    ("knot", "s10", stage_knot),
    ("bevelled", "s11", stage_bevel),
    ("floor", "s12", stage_floor),
    ("brazier", "s13", lambda: join(FOOT_RADIUS, 0)),
)
MODELS = tuple(name for name, _step, _do in PLAN)


def follow(last="brazier", done=False):
    """The brazier at the end of a stage, in the mode the stage ends in. `done` adds the clean-up and the name."""
    obj = add_cylinder()
    for name, _step, do in PLAN:
        do()
        if name == last:
            break
    if done:
        clean()
        finish()
    return obj


def in_world(obj):
    """A copy of an object's mesh with its places in the world, which is where the shapes are."""
    leave()
    mesh = obj.data.copy()
    mesh.transform(obj.matrix_world)
    return mesh


# The mesh the site draws.


def build_shapes():
    """Every part of the finished brazier, with the parts that a stage does not have folded away.

    It is rings of eight corners, from the foot up and down into the bowl. A ring that a stage
    does not have yet lies where it will grow from. A face with eight corners is three faces: the
    middle one is all of it until the cuts slide in from the two sides.
    """
    s, b, i, f, k = STEM_RADIUS, BOWL_RADIUS, INNER_RADIUS, FLOOR_RADIUS, KNOT_RADIUS
    foot, low, high = (FOOT_RADIUS, FOOT_DEPTH), *((s, z) for z in CUT_HEIGHTS)
    stem_low, stem_top, side, top = (s, FOOT_DEPTH), (s, STEM_TOP), (b, CONE_TOP), (b, TOP)
    inner, floor = (i, TOP), (f, FLOOR)
    # The rings above the lowest one, in each shape: the foot's edge (2), the start of the stem, its
    # two cuts, its top, the start of the wall, the rim's outer edge (2), its inner one and the floor.
    uncut = [foot, foot, stem_low, stem_low, stem_top, stem_top]
    whole = [side, top, top, inner, floor]
    knot = [stem_low, (k, CUT_HEIGHTS[0]), (k, CUT_HEIGHTS[1]), stem_top]
    soft = BEVEL / FLAT
    bevelled = [
        (FOOT_RADIUS, FOOT_DEPTH - BEVEL), (FOOT_RADIUS - soft, FOOT_DEPTH), *knot,
        side, (b, TOP - BEVEL), (b - soft, TOP), inner, floor,
    ]  # fmt: skip
    levels = {
        "disc": [foot] * 11,
        "ring": [foot, foot] + [stem_low] * 9,
        "stem": uncut + [stem_top] * 5,
        "tube": uncut + [(s, CONE_TOP)] * 5,
        "cone": uncut + [side] * 5,
        "cup": uncut + [side] + [top] * 4,
        "rim": uncut + [side, top, top, inner, inner],
        "pit": uncut + [side, top, top, inner, (i, FLOOR)],
        "hollow": uncut + whole,
        "cuts": [foot, foot, stem_low, low, high, stem_top, *whole],
        "knot": [foot, foot, *knot, *whole],
        "bevelled": bevelled,
        "floor": bevelled,
        "brazier": bevelled,
    }
    if tuple(levels) != MODELS:
        common.fail("the shapes are not the stages of the plan")
    bands = (
        "foot_side", "foot_bevel", "foot_top", "stem_low", "stem_mid", "stem_high",
        "cone", "wall", "rim_bevel", "rim", "inside",
    )  # fmt: skip
    places, faces, groups = [], [], {}

    def add_vertex(ring, number_in):
        """A corner of a ring. `number_in` says which corner of it, in each shape."""
        at = {}
        for name in MODELS:
            radius, z = [(FOOT_RADIUS, 0.0), *levels[name]][ring]
            at[name] = tuple(corner(radius, number_in(name), z))
        places.append(at)
        return len(places) - 1

    def add_face(group, vertices):
        groups.setdefault(group, []).append(len(faces))
        faces.append(vertices)

    rings = [[add_vertex(ring, lambda _name, n=n: n) for n in range(SIDES)] for ring in range(12)]
    for number, (group, one, other) in enumerate(zip(bands, rings, rings[1:])):
        for n in range(SIDES):
            after = (n + 1) % SIDES
            add_face(group, [one[n], one[after], other[after], other[n]])

    def add_flat(group, ring, cut_in, turn):
        """A face with eight corners, and the two that the cuts take off it in the shapes `cut_in`."""
        own = rings[ring]
        slid = {
            n: add_vertex(ring, lambda name, n=n, to=to: to if name in cut_in else n)
            for n, to in ((1, 0), (2, 3), (5, 4), (6, 7))
        }
        for corners in (
            [own[0], slid[1], slid[2], own[3], own[4], slid[5], slid[6], own[7]],
            [slid[1], own[1], own[2], slid[2]],
            [slid[5], own[5], own[6], slid[6]],
        ):
            add_face(group, corners[::turn])

    add_flat("under", 0, ("brazier",), -1)
    add_flat("floor", 11, ("floor", "brazier"), 1)

    mesh = bpy.data.meshes.new("Build")
    mesh.from_pydata([at["brazier"] for at in places], [], faces)
    if [tuple(face.vertices) for face in mesh.polygons] != [tuple(face) for face in faces]:
        common.fail("Blender keeps the faces of the build in another order")
    number_of = {tuple(sorted(edge.vertices)): edge.index for edge in mesh.edges}

    def edges_of(face_groups):
        keys = {key for name in face_groups for face in groups[name] for key in mesh.polygons[face].edge_keys}
        return sorted(number_of[tuple(sorted(key))] for key in keys)

    def round_ring(ring):
        return [number_of[tuple(sorted((rings[ring][n], rings[ring][(n + 1) % SIDES])))] for n in range(SIDES)]

    edge_groups = {"cut_lines": round_ring(4) + round_ring(5), "hard_edges": edges_of(["foot_bevel", "rim_bevel"])}
    vertex_groups = {
        f"{part}_{letter}": [rings[ring][n]]
        for part, ring in (("floor", 11), ("under", 0))
        for letter, n in zip("abcd", (n for pair in CROSS for n in pair))
        if part == "floor" or letter in "cd"
    }
    return mesh, {name: [at[name] for at in places] for name in MODELS}, groups, edge_groups, vertex_groups


def export_shapes(lesson, path):
    """Write build.json and prove that its shapes are what Blender builds. Returns summary lines."""
    common.reset_scene()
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
    steps = {step["id"]: step for step in lesson["steps"]}
    proofs = []
    for name, step_id, _do in PLAN:
        obj = follow(name)
        if step_id:
            step = steps[step_id]
            if step["model"] != name:
                common.fail(f"step {step_id} shows {step['model']}, and the plan is at {name} there")
            proofs.append(prove_selection(build, step, obj))
        count = common.assert_shape_matches(build, name, in_world(obj))
        proofs.append(f"shape {name} equals Blender's: {count} faces")
    obj = follow()
    clean()
    proofs.append(prove_selection(build, steps["s14"], obj))
    # What the actions of a part select before they change it.
    for name, shape, how in (
        ("floor", "disc", lambda: (edit(), click_flat(FOOT_DEPTH))),
        ("stem_mid", "cuts", lambda: (edit(), alt_click(upright(*CUT_HEIGHTS)))),
        ("hard_edges", "knot", lambda: (
            edit("EDGE"), alt_click(level(FOOT_DEPTH, FOOT_RADIUS)), alt_click(level(TOP, BOWL_RADIUS), shift=True),
        )),
        ("floor_a", "bevelled", lambda: (
            edit("VERT"), click(lambda at: (at - corner(FLOOR_RADIUS, 0, FLOOR)).length < 1e-4, "verts"),
        )),
        ("floor_b", "bevelled", lambda: (
            edit("VERT"), click(lambda at: (at - corner(FLOOR_RADIUS, 3, FLOOR)).length < 1e-4, "verts"),
        )),
    ):  # fmt: skip
        obj = follow(shape)
        how()
        mode = "face" if name in build["groups"] else "edge"
        places = prove_shown(build, shape, [name], mode, obj, f"group {name} on {shape}")
        proofs.append(f"group {name} is what a click selects on {shape}: {places} places")
    return [*proofs, f"two exports of {path.name} are the same {len(written)} bytes"]


def prove_selection(build, step, obj):
    """What a step shows as selected, and its modes, are what Blender has after it."""
    if step["mode"] != ("edit" if obj.data.is_editmode else "object"):
        common.fail(f"step {step['id']} is in {step['mode']} mode, and Blender is not")
    if step["mode"] == "object":
        return f"step {step['id']} ends in Object Mode"
    modes = tuple(bpy.context.tool_settings.mesh_select_mode)
    if modes != tuple(step["selectMode"] == mode for mode in ("vertex", "edge", "face")):
        common.fail(f"step {step['id']} has select mode {step['selectMode']}, and Blender has {modes}")
    found = prove_shown(build, step["model"], step["select"], step["selectMode"], obj, f"step {step['id']}")
    return f"step {step['id']} shows what is selected in Blender: {found} places, {step['selectMode']} select"


def prove_shown(build, shape, names, select_mode, obj, what):
    """The groups `names` on a shape must be what is selected in Blender. Returns how many places.

    Unlike common.assert_group_selected this leaves out faces that are folded to a line, such as
    the two that the cuts across the floor will make.
    """
    mesh = in_world(obj)
    points = build["shapes"][shape]

    def place(numbers):
        return frozenset(tuple(round(v, 4) + 0.0 for v in points[3 * n : 3 * n + 3]) for n in numbers)

    parts = {**build["edgeGroups"], **{name: [[n] for n in found] for name, found in build["vertexGroups"].items()}}
    parts |= {name: [build["faces"][face] for face in faces] for name, faces in build["groups"].items()}
    shown = {at for name in names for part in parts[name] for at in place(part)}
    found = {tuple(round(v, 4) + 0.0 for v in vert.co) for vert in mesh.vertices if vert.select}
    if shown != found:
        common.fail(f"{what} shows {len(shown)} places selected, and Blender has {len(found)}")
    if select_mode == "face":
        faces = {face for name in names for face in map(place, parts[name]) if len(face) > 2}
        real = {
            frozenset(tuple(round(v, 4) + 0.0 for v in mesh.vertices[n].co) for n in face.vertices)
            for face in mesh.polygons if face.select
        }  # fmt: skip
        if faces != real:
            common.fail(f"{what} shows other faces selected than Blender has")
    return len(found)


# What the lesson says about Blender.


def expect(what, found, wanted):
    if found != wanted:
        common.fail(f"{what}: found {found}, expected {wanted}")
    return f"{what}: {found}"


def menu_has(menu, code):
    source = inspect.getsource(getattr(bpy.types, menu))
    if code not in source:
        common.fail(f"{menu} has no {code}")
    return f"{menu} has {code}"


def count(kind="verts"):
    return len(getattr(mesh_of()[0], kind))


def prove_facts():
    facts = [
        menu_has("VIEW3D_MT_mesh_add", 'operator("mesh.primitive_cylinder_add", text="Cylinder"'),
        menu_has("VIEW3D_MT_edit_mesh_faces", '"view3d.edit_mesh_extrude_move_normal", text="Extrude Faces"'),
        menu_has("VIEW3D_MT_edit_mesh_faces", '"mesh.inset"'),
        menu_has("VIEW3D_MT_edit_mesh_edges", '"mesh.bevel", text="Bevel Edges"'),
        menu_has("VIEW3D_MT_edit_mesh_edges", '"mesh.loopcut_slide"'),
        menu_has("VIEW3D_MT_edit_mesh_vertices", '"mesh.vert_connect_path"'),
        menu_has("VIEW3D_MT_edit_mesh_delete", '"mesh.delete_edgeloop", text="Edge Loops"'),
        menu_has("VIEW3D_MT_edit_mesh_select_by_trait", '"mesh.select_non_manifold", text="Non Manifold"'),
        menu_has("VIEW3D_MT_edit_mesh_clean", '"mesh.delete_loose"'),
    ]
    common.reset_scene()
    run(bpy.ops.mesh.primitive_cylinder_add)
    cylinder = bpy.context.object
    facts.append(expect("a new cylinder has sides", len(cylinder.data.polygons) - 2, 32))
    facts.append(expect("  and stands half under the grid", round(min(v.co.z for v in cylinder.data.vertices), 3), -1.0))
    facts.append(expect("  and the panel has Vertices, Radius, Depth and Location", [
        bpy.ops.mesh.primitive_cylinder_add.get_rna_type().properties[name].name
        for name in ("vertices", "radius", "depth", "location")
    ], ["Vertices", "Radius", "Depth", "Location"]))  # fmt: skip
    obj = add_cylinder()
    facts.append(expect("the foot stands from", [round((obj.matrix_world @ v.co).z, 4) + 0.0 for v in (
        min(obj.data.vertices, key=lambda v: v.co.z), max(obj.data.vertices, key=lambda v: v.co.z))], [0.0, 0.08]))  # fmt: skip

    follow("cup")
    bm, matrix = mesh_of()
    facts.append(expect("the full height of the bowl", round(max((matrix @ v.co).z for v in bm.verts), 4), 1.08))
    follow("bevelled")
    facts.append(expect("faces with more than four corners before the clean-up", sorted(len(f.verts) for f in mesh_of()[0].faces)[-3:], [4, 8, 8]))
    follow()
    before = count()
    clean()
    facts.append(expect("the merge of step 14 removes", before - count(), 0))
    facts.append(expect("the largest face has corners", max(len(f.verts) for f in mesh_of()[0].faces), 4))
    obj = finish()
    facts.append(expect("the finished brazier has faces", len(obj.data.polygons), 94))
    facts.append(expect("  and is", [round(v, 2) for v in obj.dimensions], [0.96, 0.96, 1.08]))

    # The mistakes.
    follow("tube")
    edit("EDGE")
    before = count("faces")
    loop_cut(level(STEM_TOP), 1)
    facts.append(expect("a loop cut from an edge that lies flat cuts lengthways, so the stem gets no new height", len({round(v.co.z, 3) for v in mesh_of()[0].verts}), 4))
    facts.append(expect("  and it does cut", count("faces") > before, True))
    follow("ring")
    clean()
    vertices, faces = count(), count("faces")
    click_flat(FOOT_DEPTH)
    with in_viewport():
        bpy.ops.mesh.extrude_region_move(TRANSFORM_OT_translate={"value": (0, 0, 0)})
    facts.append(expect("a cancelled extrude leaves new points", count() - vertices, 8))
    run(bpy.ops.mesh.select_all, action="SELECT")
    run(bpy.ops.mesh.remove_doubles)
    facts.append(expect("  and By Distance takes them and the flat faces away", (count(), count("faces")), (vertices, faces)))
    return facts


# The checks.


def report(lesson):
    return common.run_checks(bpy.context, lesson)


def passes(lesson, what):
    common.assert_checks(lesson, expect_failed=[])
    return f"passes: {what}"


def lathe(rings, sides=8, name="Brazier", first=0.0):
    """A brazier of other rings, with the clean-up done, for shapes the plan does not build."""
    common.reset_scene()
    bm = bmesh.new()
    loops = [[bm.verts.new(Vector((r * math.cos(a), r * math.sin(a), z)))
              for a in (2 * math.pi * n / sides + first for n in range(sides))] for r, z in rings]  # fmt: skip
    for low, high in zip(loops, loops[1:]):
        for n in range(sides):
            after = (n + 1) % sides
            bm.faces.new((low[n], low[after], high[after], high[n]))
    for n in range(sides // 2 - 1):
        for loop, step in ((loops[0], -1), (loops[-1], 1)):
            bm.faces.new([loop[i] for i in (n, n + 1, sides - 2 - n, sides - 1 - n)][::step])
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.context.view_layer.update()
    return obj


def third_hint(sides=SIDES, name="Brazier"):
    """The keys of the last hint. With other sides, the ends are cut into strips."""
    add_cylinder(sides)
    edit()
    click_flat(FOOT_DEPTH)
    flat = math.cos(math.pi / sides)
    inset(0.2)
    for change in (lambda: extrude(0.6), lambda: extrude(0.25), lambda: scale(3.6), lambda: extrude(0.15)):
        change()
    inset(0.08)
    extrude(-0.25)
    scale(0.6)
    radius = ((FOOT_RADIUS - 0.2 / flat) * 3.6 - 0.08 / flat) * 0.6
    edit("VERT")
    pairs = [(n, sides - 1 - n) for n in range(1, sides // 2 - 1)] if sides != 8 else CROSS
    join(radius, FLOOR, pairs, sides)
    join(FOOT_RADIUS, 0, pairs, sides)
    clean()
    return finish(name)


def add_mirror(obj, merge=True):
    """Cut the brazier down the middle, delete the left half and add a Mirror modifier, as in lesson 2-07."""
    leave()
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.bisect_plane(
        bm, geom=[*bm.verts, *bm.edges, *bm.faces], plane_co=(0, 0, 0), plane_no=(-1, 0, 0), clear_outer=True, dist=1e-5
    )
    bm.to_mesh(obj.data)
    bm.free()
    run(bpy.ops.object.modifier_add, type="MIRROR")
    obj.modifiers[0].use_mirror_merge = merge
    bpy.context.view_layer.update()
    return obj


def spikes(obj):
    """Four points on the rim: every second face of it extruded up and scaled in."""
    edit()
    run(bpy.ops.mesh.select_all, action="DESELECT")
    bm, matrix = mesh_of()
    rim = [f for f in bm.faces if abs((matrix @ f.calc_center_median()).z - TOP) < 1e-4]
    rim.sort(key=lambda f: math.atan2(f.calc_center_median().y, f.calc_center_median().x))
    for face in rim[::2]:
        face.select_set(True)
    bmesh.update_edit_mesh(obj.data)
    extrude(0.15)
    leave()
    return obj


def three_legs():
    """A stem on three legs: faces of a six-sided drum pulled out and down to the grid."""
    obj = lathe([(0.13, 0.3), (0.13, 0.42), (0.13, 0.7), (0.46, 0.95), (0.46, 1.1), (0.38, 1.1), (0.24, 0.85)], 6)
    edit()
    bm = mesh_of()[0]
    for face in [f for f in bm.faces if abs(f.calc_center_median().z - 0.36) < 1e-3][::2]:
        middle = face.calc_center_median()
        out = middle.to_2d().normalized().to_3d()
        made = bmesh.ops.extrude_discrete_faces(bm, faces=[face])["faces"][0]
        for vert in made.verts:
            vert.co += out * 0.25
            vert.co.z -= 0.3
    bmesh.update_edit_mesh(obj.data)
    clean()
    leave()
    return obj


def prove_correct(lesson):
    good = []
    for sides in (8, 6, 12):
        third_hint(sides)
        good.append(passes(lesson, f"the keys of the last hint with {sides} sides"))
    obj = follow(done=True)
    good.append(passes(lesson, "the brazier of the plan"))
    edit()
    good.append(passes(lesson, "  the same in Edit Mode"))
    leave()
    obj.location.x, obj.rotation_euler.z = 2, 0.6
    bpy.context.view_layer.update()
    good.append(passes(lesson, "  moved along the grid and turned"))
    obj = follow(done=True)
    run(bpy.ops.object.modifier_add, type="SUBSURF")
    good.append(passes(lesson, "  with one level of Subdivision Surface, which is 376 faces"))

    obj = add_mirror(follow(done=True))
    good.append(passes(lesson, "half of it with a Mirror modifier"))
    edit()
    good.append(passes(lesson, "  the same in Edit Mode"))
    leave()
    run(bpy.ops.object.modifier_apply, modifier=obj.modifiers[0].name)
    good.append(passes(lesson, "  with the Mirror modifier applied"))

    spikes(follow(done=True))
    good.append(passes(lesson, "with four points on the rim"))
    three_legs()
    good.append(passes(lesson, "on three legs"))
    shapes = {
        "square, tall and slim": ([(0.42, 0), (0.42, 0.1), (0.12, 0.1), (0.12, 1.0), (0.45, 1.25), (0.45, 1.45), (0.36, 1.45), (0.3, 1.2)], 4, math.pi / 4),
        "wide and low, with 12 sides": ([(0.4, 0), (0.3, 0.12), (0.2, 0.2), (0.2, 0.45), (0.59, 0.7), (0.59, 0.8), (0.5, 0.8), (0.35, 0.65)], 12, 0),
        "with 32 sides, as a new cylinder has": ([(0.35, 0), (0.35, 0.08), (0.13, 0.08), (0.13, 0.68), (0.48, 0.93), (0.48, 1.08), (0.39, 1.08), (0.23, 0.83)], 32, 0),
        "with a thin sheet of a bowl": ([(0.3, 0), (0.05, 0.1), (0.05, 0.8), (0.5, 1.1), (0.49, 1.1), (0.05, 0.82)], 8, 0),
        "with a cone for a foot": ([(0.4, 0), (0.08, 0.4), (0.08, 0.6), (0.45, 0.9), (0.4, 0.9), (0.1, 0.65)], 8, 0),
        "with a round knot on the stem": ([(0.35, 0), (0.35, 0.06), (0.1, 0.1), (0.1, 0.3), (0.2, 0.36), (0.2, 0.42), (0.1, 0.48), (0.1, 0.7), (0.42, 0.9), (0.5, 1.15), (0.44, 1.15), (0.2, 0.85)], 8, 0),
    }  # fmt: skip
    for what, (rings, sides, first) in shapes.items():
        lathe(rings, sides, first=first)
        good.append(passes(lesson, what))
    return good


def prove_wrong(lesson):
    """Each wrong brazier, the rules it must fail, and what the hint of the first one leads to."""
    bad = []

    def wrong(what, *rules, then=None):
        results = report(lesson)
        failed = [result["rule"] for result in results if not result["ok"]]
        if sorted(failed) != sorted(rules):
            lines = [f"  {r['rule']}: {r['detail']}" for r in results if not r["ok"]]
            common.fail(f"{what} fails\n" + "\n".join(lines) + f"\nexpected {list(rules)}")
        said = next((result["detail"] for result in results if not result["ok"]), "")
        bad.append(f"fails: {what}: {', '.join(failed)} ({said})")
        if then:
            then()
            bpy.context.view_layer.update()
            common.assert_checks(lesson, expect_failed=[])
            bad.append("  and passes after its hints")

    def lift(obj=None):
        """G, Z and the number the message gives."""
        obj = obj or bpy.context.object
        low = min((obj.matrix_world @ v.co).z for v in obj.data.vertices)
        move(-round(low, 3))

    def apply_scale():
        run(bpy.ops.object.transform_apply, location=False, rotation=False, scale=True)

    common.reset_scene()
    run(bpy.ops.mesh.primitive_cube_add, size=1, location=(0, 0, 0.5))
    finish()
    wrong("a cube of 1 m named Brazier", "slim_stem", "hollow_bowl")

    obj = follow("cup")
    edit("VERT")
    top_radius = BOWL_RADIUS
    join(top_radius, TOP)
    join(FOOT_RADIUS, 0)
    clean()
    finish()
    wrong("a solid bowl", "hollow_bowl")

    # A tub: the bowl goes down to the foot. The hint cuts it and pulls the ring in.
    def hint_stem():
        edit()
        loop_cut(upright(0.08, 0.93), 2)
        edit()
        bm, matrix = mesh_of()
        heights = sorted({round((matrix @ v.co).z, 4) for v in bm.verts if 0.081 < (matrix @ v.co).z < 0.92 and (matrix @ v.co).to_2d().length > 0.4})
        alt_click(upright(heights[0], heights[-1]))
        scale(0.3, flat=True)
        leave()

    lathe([(0.48, 0), (0.48, 0.08), (0.48, 0.93), (0.48, 1.08), (0.39, 1.08), (0.23, 0.83)])
    wrong("a tub without a stem", "slim_stem", then=hint_stem)

    def hint_foot():
        edit()
        click_flats(0)
        extrude(0.08)
        scale(3)
        leave()
        lift()

    lathe([(0.13, 0), (0.13, 0.75), (0.48, 0.93), (0.48, 1.08), (0.39, 1.08), (0.23, 0.83)])
    wrong("a bowl on a pole without a foot", "slim_stem", then=hint_foot)

    obj = follow(done=True)
    obj.location.z += 0.25
    bpy.context.view_layer.update()
    wrong("floating 0.25 m above the grid", "stands_on_ground", then=lift)
    obj = follow(done=True)
    obj.location.z = 0
    bpy.context.view_layer.update()
    wrong("sunk 0.04 m into the grid", "stands_on_ground", then=lift)

    def upright_again():
        run(bpy.ops.object.rotation_clear)
        lift()

    for angle, what, rules in (
        # Turned by exactly 90 degrees, two flat faces beside each other count as passing through.
        (math.pi / 2, "lying on its side", ("stands_on_ground", "slim_stem", "hollow_bowl", "no_intersecting_faces")),
        (math.pi, "upside down", ("stands_on_ground", "hollow_bowl")),
    ):
        obj = follow(done=True)
        obj.rotation_euler.x = angle
        bpy.context.view_layer.update()
        wrong(what, *rules, then=upright_again)
    obj = follow(done=True)
    obj.scale = (1.1, 1.1, 1.1)
    obj.location.z = FOOT_DEPTH / 2 * 1.1
    bpy.context.view_layer.update()
    wrong("scale not applied", "scale_applied", then=apply_scale)

    def hint_size():
        run(bpy.ops.transform.resize, value=(0.5, 0.5, 0.5))
        apply_scale()
        lift()

    obj = follow(done=True)
    run(bpy.ops.transform.resize, value=(2, 2, 2))
    apply_scale()
    lift()
    wrong("twice as large", "height_and_width", then=hint_size)

    obj = follow("bevelled")
    clean()
    finish()

    def hint_cut():
        edit("VERT")
        join(FLOOR_RADIUS, FLOOR)
        join(FOOT_RADIUS, 0)
        leave()

    wrong("the floor and the underside not cut", "no_ngons", then=hint_cut)

    obj = follow(done=True)
    run(bpy.ops.object.modifier_add, type="SUBSURF")
    obj.modifiers[0].levels = 2
    wrong(
        "a Subdivision Surface modifier with 2 levels", "face_budget",
        then=lambda: run(bpy.ops.object.modifier_remove, modifier=obj.modifiers[0].name),
    )  # fmt: skip

    obj = add_mirror(follow(done=True), merge=False)
    wrong(
        "a Mirror modifier without Merge", "no_doubled_vertices",
        then=lambda: setattr(obj.modifiers[0], "use_mirror_merge", True),
    )  # fmt: skip
    obj = add_mirror(follow(done=True), merge=False)
    run(bpy.ops.object.modifier_apply, modifier=obj.modifiers[0].name)

    def hint_merge():
        edit("VERT")
        clean()
        leave()

    wrong("  the same, applied", "no_doubled_vertices", then=hint_merge)
    obj = add_mirror(follow(done=True))
    obj.modifiers.clear()
    # Half a bowl has nothing on its open side, and half a foot does not reach around the middle.
    results = report(lesson)
    if next(r for r in results if r["rule"] == "no_holes")["ok"]:
        common.fail("half a brazier without its mirror should have a hole")
    run(bpy.ops.object.modifier_add, type="MIRROR")
    bad.append(passes(lesson, "half a brazier, after the hint of no_holes gave it a Mirror modifier"))

    def flip():
        edit()
        run(bpy.ops.mesh.select_all, action="SELECT")
        run(bpy.ops.mesh.flip_normals)
        leave()

    follow(done=True)
    flip()
    wrong("inside out", "faces_outward", then=hint_merge)

    # A floor that was pushed down without making it smaller, and further than the plan says.
    def wide_floor():
        follow("rim")
        extrude(-0.35)
        edit("VERT")
        join(INNER_RADIUS, TOP - 0.35)
        join(FOOT_RADIUS, 0)
        clean()
        finish()

    def hint_floor():
        edit()
        click_flats(TOP - 0.35)
        scale(0.6)
        for _again in range(4):
            move(0.05)
            if not {r["rule"] for r in report(lesson) if not r["ok"]}:
                break
        leave()

    wide_floor()
    wrong("the floor of the bowl comes out through the outside", "no_intersecting_faces", then=hint_floor)

    # The top face deleted instead of pushed in: a bowl of one sheet.
    obj = follow("rim")
    run(bpy.ops.mesh.delete, type="FACE")
    edit("VERT")
    join(FOOT_RADIUS, 0)
    clean()
    finish()

    def hint_hole():
        edit("EDGE")
        run(bpy.ops.mesh.select_all, action="DESELECT")
        alt_click(level(TOP, INNER_RADIUS))
        run(bpy.ops.mesh.edge_face_add)
        # Then the hint of hollow_bowl, and the two cuts.
        edit()
        click_flat(TOP)
        extrude(-0.25)
        scale(0.6)
        edit("VERT")
        join(FLOOR_RADIUS, FLOOR)
        clean()
        leave()

    wrong("the top face deleted", "no_holes", then=hint_hole)

    def piece(where, size=0.1):
        edit("VERT")
        run(bpy.ops.mesh.primitive_cube_add, size=size, location=where)

    follow(done=True)
    piece((0, 0, 0.9))
    leave()

    def hint_piece():
        edit("VERT")
        run(bpy.ops.mesh.select_all, action="DESELECT")
        bm, matrix = mesh_of()
        for vert in bm.verts:
            at = matrix @ vert.co
            if at.to_2d().length < 0.08 and 0.8 < at.z < 0.96:
                vert.select_set(True)
        bmesh.update_edit_mesh(bpy.context.object.data)
        run(bpy.ops.mesh.select_linked)
        run(bpy.ops.mesh.delete, type="VERT")
        leave()

    wrong("a loose block left in the bowl", "one_piece", then=hint_piece)

    # The bowl made as a second object and joined with Ctrl + J.
    obj = lathe([(0.35, 0), (0.35, 0.08), (0.13, 0.08), (0.13, 0.72)])
    bowl = bpy.data.objects.new("Bowl", bpy.data.meshes.new("Bowl"))
    other = bmesh.new()
    ring = [(0.12, 0.72), (0.48, 0.93), (0.48, 1.08), (0.39, 1.08), (0.23, 0.83)]
    loops = [[other.verts.new(corner(r, n, z)) for n in range(8)] for r, z in ring]
    for low, high in zip(loops, loops[1:]):
        for n in range(8):
            other.faces.new((low[n], low[(n + 1) % 8], high[(n + 1) % 8], high[n]))
    for loop, step in ((loops[0], -1), (loops[-1], 1)):
        for part in ((0, 1, 2, 3), (0, 3, 4, 7), (4, 5, 6, 7)):
            other.faces.new([loop[n] for n in part][::step])
    other.to_mesh(bowl.data)
    other.free()
    bpy.context.scene.collection.objects.link(bowl)
    bowl.select_set(True)
    run(bpy.ops.object.join)

    def hint_grow():
        edit("VERT")
        click(lambda at: (at - corner(0.23, 0, 0.83)).length < 1e-4, "verts")
        run(bpy.ops.mesh.select_linked)
        run(bpy.ops.mesh.delete, type="VERT")
        edit()
        click_flats(0.72)
        extrude(0.2)
        scale(3.6)
        extrude(0.15)
        inset(0.08)
        extrude(-0.25)
        scale(0.6)
        clean()
        leave()

    wrong("a bowl that only rests on the stem", "one_piece", "no_intersecting_faces", then=hint_grow)

    follow(done=True)
    edit("VERT")
    bm = mesh_of()[0]
    bm.verts.new((0, 0, 0.5))
    bmesh.update_edit_mesh(bpy.context.object.data)
    leave()

    def hint_loose():
        edit("VERT")
        run(bpy.ops.mesh.select_all, action="SELECT")
        run(bpy.ops.mesh.delete_loose)
        leave()

    wrong("a loose point", "no_loose_parts", then=hint_loose)

    # E, then a right click: new faces without a size.
    follow(done=True)
    edit()
    bm = mesh_of()[0]
    run(bpy.ops.mesh.select_all, action="DESELECT")
    rim = next(f for f in mesh_of()[0].faces if abs(f.calc_center_median().z - (TOP - FOOT_DEPTH / 2)) < 1e-4)
    rim.select_set(True)
    bmesh.update_edit_mesh(bpy.context.object.data)
    with in_viewport():
        bpy.ops.mesh.extrude_region_move(TRANSFORM_OT_translate={"value": (0, 0, 0)})
    leave()
    wrong("a cancelled extrude on the rim", "no_doubled_vertices", then=hint_merge)

    follow(done=True).name = "brazier"
    wrong("named brazier with a small letter", *[check["rule"] for check in lesson["checks"]], then=finish)

    # The brazier that lesson 3-01 hands out is a good brazier, but not the learner's.
    spec = importlib.util.spec_from_file_location("materials", common.repo_root() / "solutions" / "3-01-material-nodes.py")
    materials = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(materials)
    given, _crate = materials.build_starter()
    wrong("the brazier of the starter file of lesson 3-01", "not_from_lesson")
    given.scale = (1.05, 1.05, 1.05)
    given.location.x = 3
    bpy.context.view_layer.objects.active = given
    given.select_set(True)
    bpy.context.view_layer.update()
    apply_scale()
    wrong("  the same, resized and moved", "not_from_lesson")
    return bad


def prove_numbers(lesson):
    """The numbers in the text of each stage are the ones that build the shapes here. Returns a summary line."""
    wanted = {
        1: (SIDES, FOOT_RADIUS, FOOT_DEPTH, FOOT_DEPTH / 2), 3: (STEM_INSET,), 4: (STEM_UP,), 5: (BOWL_UP, BOWL_SCALE),
        6: (WALL_UP, TOP), 7: (RIM_INSET,), 8: (-HOLLOW, FLOOR_SCALE), 9: (CUTS,), 10: (KNOT_SCALE,), 11: (BEVEL,),
    }
    for number, numbers in wanted.items():
        text = lesson["steps"][number - 1]["text"].split("Stuck?")[0]
        # "Shift + Z" and the like have no number in them, and a stage names no other number than its own.
        found = [float(word) for word in re.findall(r"-?\d+(?:\.\d+)?", text)]
        expect(f"the numbers in the text of step {number}", found, [round(each, 4) for each in numbers])
    return f"the texts of steps {', '.join(map(str, wanted))} have the numbers that build the shapes"


def prove_stages(lesson):
    """No stage before the clean-up may pass, whatever its name is."""
    lines = []
    for name in MODELS[:-1]:
        follow(name)
        finish()
        failed = [result["rule"] for result in report(lesson) if not result["ok"]]
        if not failed:
            common.fail(f"the stage {name} passes every check")
        lines.append(f"the stage {name} fails: {', '.join(failed)}")
    return lines


def prove_close(lesson):
    """Step 2 leaves room for the whole brazier, and one side of the stem is large enough for the mouse in steps 9 and 10."""
    bpy.ops.wm.read_factory_settings()
    bpy.ops.object.delete(use_global=False, confirm=False)
    add_cylinder()
    stem = FOOT_RADIUS - STEM_INSET
    side = [corner(stem, number, z) for number in (0, 7) for z in CUT_HEIGHTS]
    brazier = [corner(radius, number, z) for radius, z in ((FOOT_RADIUS, 0), (BOWL_RADIUS, TOP)) for number in range(SIDES)]
    return facts.goes_close(lesson, lesson["steps"][1], side, brazier, 15, notches=-6)


def time_checks(lesson):
    obj = follow(done=True)
    run(bpy.ops.object.modifier_add, type="SUBSURF")
    obj.modifiers[0].levels = 3
    bpy.context.view_layer.update()
    start = time.perf_counter()
    common.assert_checks(lesson, expect_failed=["face_budget"])
    seconds = time.perf_counter() - start
    if seconds > 10:
        common.fail(f"the checks took {seconds:.2f} s")
    print(f"\nThe checks took {seconds:.2f} s on {94 * 64} faces")
    return f"the checks on {94 * 64} faces take less than 10 seconds"


def check_hotspots(lesson):
    shown = common.lesson_models(lesson)
    unknown = {*shown, lesson["exerciseModel"]} - set(MODELS)
    if unknown:
        common.fail(f"the lesson names shapes that are not built: {', '.join(sorted(unknown))}")
    found = {}
    for model in sorted(shown):
        obj = follow(model)
        leave()
        found[model] = common.assert_hotspots_on_surface(lesson, model, obj, max_distance=0.011)
    return found


def main():
    lesson = common.load_lesson(LESSON_ID)
    ASSETS.mkdir(parents=True, exist_ok=True)
    # Old exports would hide a file this script no longer writes.
    for old in ASSETS.glob("*"):
        old.unlink()
    build_file = ASSETS / "build.json"
    proofs = [
        *export_shapes(lesson, build_file),
        *prove_facts(),
        *prove_correct(lesson),
        *prove_wrong(lesson),
        prove_numbers(lesson),
        *prove_stages(lesson),
        time_checks(lesson),
        prove_close(lesson),
    ]
    on_surface = check_hotspots(lesson)
    print(f"\nLesson {LESSON_ID}")
    for proof in proofs:
        print(f"  {proof}")
    for model, number in on_surface.items():
        print(f"  hotspots on the surface of {model}: {number}")
    print(f"  wrote {build_file.name}: {build_file.stat().st_size} bytes")


if __name__ == "__main__":
    main()
