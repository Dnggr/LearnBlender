"""Builds the stone seat and the stone block of lesson 2-06, proves its checks work and exports its shapes.

The steps bevel the top of the starter stone into a seat. The exercise asks for a block with
every edge bevelled, so the seat must fail it. Every bevel is made with the operator that
Ctrl + B starts.

Run it with `node scripts/run-blender.mjs solutions/2-06-bevel.py`.
"""

import json
import math
import sys
import tempfile
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))

import common  # noqa: E402
import facts  # noqa: E402
from replay import click_at, from_starter  # noqa: E402

LESSON_ID = "2-06-bevel"
ASSETS = common.repo_root() / "lessons" / "assets" / LESSON_ID
MAX_BUILD_BYTES = 60_000

X, Y, Z = 0, 1, 2
LOW = Vector((-0.6, -0.4, 0.0))
HIGH = Vector((0.6, 0.4, 0.4))
TRY_WIDTH = 0.1  # the first bevel, on one edge
SEAT_WIDTH = 0.05  # typed for the four top edges
SEAT_WIDTH_AFTER = 0.1  # set in the Bevel panel afterwards
SEAT_SEGMENTS = 3
BLOCK_WIDTH = 0.1

# Linear RGBA.
STONE = (0.42, 0.42, 0.40, 1.0)

SHARP = "Some edges are still sharp"
NARROW = (
    "Some edges still look sharp, because the bevel is too narrow to see "
    "or leaves only a thin strip of a side"
)
THROUGH = "Some faces pass through each other"
CANT_JUDGE = "Some faces pass through each other, so the edges can't be judged"
MODIFIER = "Some edges are still sharp in the mesh itself. A modifier that is not applied only changes what you see"


def in_viewport():
    """The mesh operators need a 3D viewport to run in, also without a window."""
    window = bpy.context.window_manager.windows[0]
    area = next(area for area in window.screen.areas if area.type == "VIEW_3D")
    region = next(region for region in area.regions if region.type == "WINDOW")
    return bpy.context.temp_override(window=window, area=area, region=region)


def build_stone():
    """Start a new scene holding only the starter stone. Its 12 edges are sharp."""
    common.reset_scene()
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for vert in bm.verts:
        vert.co = [LOW[axis] + (vert.co[axis] + 0.5) * (HIGH[axis] - LOW[axis]) for axis in (X, Y, Z)]
    mesh = bpy.data.meshes.new("Stone")
    bm.to_mesh(mesh)
    bm.free()
    material = bpy.data.materials.new("Stone")
    shader = material.node_tree.nodes["Principled BSDF"]
    shader.inputs["Base Color"].default_value = STONE
    shader.inputs["Roughness"].default_value = 0.9
    material.diffuse_color = STONE  # the colour Solid shading shows
    mesh.materials.append(material)
    stone = bpy.data.objects.new("Stone", mesh)
    bpy.context.scene.collection.objects.link(stone)
    bpy.context.view_layer.objects.active = stone
    stone.select_set(True)
    bpy.context.view_layer.update()
    return stone


# Which edges to click, by the two ends of an edge.
def every_edge(a, b):
    return True


def top_edges(a, b):
    return a.z > 0.39 and b.z > 0.39


def front_top_edge(a, b):
    return top_edges(a, b) and a.y < -0.39 and b.y < -0.39


def upright_edges(a, b):
    return abs(a.z - b.z) > 0.1


def upright_edges_left(a, b):
    """The upright edges that are still sharp after the top and the bottom have been bevelled."""
    return abs(a.x - b.x) < 0.001 and abs(a.y - b.y) < 0.001


def select_edges(obj, wanted):
    """2, then a click on each edge that `wanted` names, with Shift from the second one on."""
    with in_viewport():
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_mode(type="EDGE")
        bpy.ops.mesh.select_all(action="DESELECT")
        bm = bmesh.from_edit_mesh(obj.data)
        for edge in bm.edges:
            if wanted(*(vert.co for vert in edge.verts)):
                edge.select_set(True)
        bm.select_flush_mode()
        bmesh.update_edit_mesh(obj.data)


def leave_edit_mode():
    with in_viewport():
        bpy.ops.object.mode_set(mode="OBJECT")
    bpy.context.view_layer.update()


def run_bevel(width, segments=1, **settings):
    """Ctrl + B on what is selected, the width typed, the wheel turned and Enter. Returns Blender's answer."""
    with in_viewport():
        return bpy.ops.mesh.bevel(offset=width, segments=segments, **settings)


def bevel(obj, wanted, width, segments=1, **settings):
    """Select edges and bevel them, as the lesson does, and go back to Object Mode."""
    select_edges(obj, wanted)
    result = run_bevel(width, segments, **settings)
    leave_edit_mode()
    if result != {"FINISHED"}:
        common.fail(f"the bevel of {obj.name} ended as {result}")
    return obj


def bevel_all(obj, width=BLOCK_WIDTH, segments=1, **settings):
    """Tab, A, Ctrl + B, the width and Enter, whatever the select mode is."""
    with in_viewport():
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
    result = run_bevel(width, segments, **settings)
    leave_edit_mode()
    if result != {"FINISHED"}:
        common.fail(f"the bevel of {obj.name} ended as {result}")
    return obj


def named(obj, name):
    obj.name = name
    return obj


def build_one():
    return bevel(build_stone(), front_top_edge, TRY_WIDTH)


def build_chamfer():
    return bevel(build_stone(), top_edges, SEAT_WIDTH)


def build_rounded():
    return bevel(build_stone(), top_edges, SEAT_WIDTH, SEAT_SEGMENTS)


def build_seat():
    # The Bevel panel runs the same bevel again with the new width.
    return named(bevel(build_stone(), top_edges, SEAT_WIDTH_AFTER, SEAT_SEGMENTS), "Seat")


def build_block(width=BLOCK_WIDTH, segments=1, **settings):
    return named(bevel_all(build_stone(), width, segments, **settings), "Block")


# The lesson's shapes, as Blender builds them. The export and the hotspots are checked against these.
MODELS = {
    "stone": build_stone,
    "one": build_one,
    "chamfer": build_chamfer,
    "rounded": build_rounded,
    "seat": build_seat,
    "block": build_block,
}

# The mesh that is drawn. A corner of the stone is (0 or 1, 0 or 1, 0 or 1): low or high on
# each axis. An edge is the axis it runs along and its low corner. A face is the axis it
# points along and its side.
CORNERS = [(x, y, z) for x in (0, 1) for y in (0, 1) for z in (0, 1)]
EDGES = [(axis, corner) for axis in (X, Y, Z) for corner in CORNERS if corner[axis] == 0]
FACES = {"top": (Z, 1), "front": (Y, 0), "back": (Y, 1), "left": (X, 0), "right": (X, 1), "under": (Z, 0)}
FRONT_EDGE = (X, (0, 0, 1))
RING = [FRONT_EDGE, (X, (0, 1, 1)), (Y, (0, 0, 1)), (Y, (1, 0, 1))]
# How wide each shape bevels which edges, and in how many segments.
BEVELS = {
    "stone": {},
    "one": {FRONT_EDGE: (TRY_WIDTH, 1)},
    "chamfer": {edge: (SEAT_WIDTH, 1) for edge in RING},
    "rounded": {edge: (SEAT_WIDTH, SEAT_SEGMENTS) for edge in RING},
    "seat": {edge: (SEAT_WIDTH_AFTER, SEAT_SEGMENTS) for edge in RING},
    "block": {edge: (BLOCK_WIDTH, 1) for edge in EDGES},
}
# Every part unfolded at once. It is not a shape of the lesson: it only tells which way the faces point.
APART = {edge: (0.1, SEAT_SEGMENTS if edge in RING else 1) for edge in EDGES}


def edge_at(corner, axis):
    """The edge that leaves a corner along an axis."""
    return axis, tuple(0 if number == axis else bit for number, bit in enumerate(corner))


def corner_point(corner):
    return Vector([HIGH[axis] if corner[axis] else LOW[axis] for axis in (X, Y, Z)])


def inward(corner, axis):
    """One metre from a corner into the stone, along an axis."""
    step = Vector((0, 0, 0))
    step[axis] = -1 if corner[axis] else 1
    return step


def twin_at(bevels, face, corner, along):
    """Where a face's corner is in a shape. A face has two at each corner of the stone.

    The one named `along` an axis ends the face's side that runs along it. The two lie
    apart only where a bevel that stops at this corner cuts it off, and the face gets
    a corner more.
    """
    axis = face[0]
    across = 3 - axis - along

    def width(of):
        return bevels.get(edge_at(corner, of), (0, 1))[0]

    if width(along) == 0 and width(across) == 0:
        return corner_point(corner) + inward(corner, along) * width(axis)
    # A bevelled side moves into the face by the width of the bevel.
    return corner_point(corner) + inward(corner, along) * width(across) + inward(corner, across) * width(along)


def strip_faces(edge):
    """The two faces beside an edge. The first one is the top for the edges round the top."""
    first, second = sorted({X, Y, Z} - {edge[0]}, reverse=True)
    return (first, edge[1][first]), (second, edge[1][second])


def end_of(edge, end):
    """The corner at the low (0) or high (1) end of an edge."""
    return tuple(end if number == edge[0] else bit for number, bit in enumerate(edge[1]))


def row_at(bevels, edge, end, row):
    """Where the line between two segments of an edge's bevel ends in a shape. `row` is 1 or 2.

    With one segment, or no bevel, the lines lie on the two sides of the strip.
    """
    width, segments = bevels.get(edge, (0, 1))
    corner = end_of(edge, end)
    start, finish = (twin_at(bevels, face, corner, edge[0]) for face in strip_faces(edge))
    if width == 0 or segments == 1:
        return start if row == 1 else finish
    # A quarter circle from one side of the strip to the other. It bends round this point.
    at = corner_point(corner)
    sharp = Vector([min(start[axis], finish[axis], key=lambda value: abs(value - at[axis])) for axis in (X, Y, Z)])
    angle = math.radians(90 * row / segments)
    return start + finish - sharp + (sharp - finish) * math.cos(angle) + (sharp - start) * math.sin(angle)


def position(bevels, part):
    kind, *where = part
    return twin_at(bevels, *where) if kind == "twin" else row_at(bevels, *where)


def face_ring(face):
    """The eight corners round a main face: two at each corner of the stone."""
    axis, side = face
    first, second = (axis + 1) % 3, (axis + 2) % 3

    def corner(a, b):
        bits = [0, 0, 0]
        bits[axis], bits[first], bits[second] = side, a, b
        return tuple(bits)

    order = [
        (corner(0, 0), second),
        (corner(0, 0), first),
        (corner(1, 0), first),
        (corner(1, 0), second),
        (corner(1, 1), second),
        (corner(1, 1), first),
        (corner(0, 1), first),
        (corner(0, 1), second),
    ]
    return [("twin", face, at, along) for at, along in order]


def strip_profile(edge, end):
    """The points across an edge's strip at one end, from one face beside it to the other."""
    first, second = strip_faces(edge)
    corner = end_of(edge, end)
    rows = [("row", edge, end, row) for row in (1, 2)] if edge in RING else []
    return [("twin", first, corner, edge[0]), *rows, ("twin", second, corner, edge[0])]


def build_shapes():
    """One mesh with every part of the lesson, the shapes on its vertices, and its groups.

    It has the six faces of the stone, a strip for each edge, three segments wide round
    the top, and a face at each corner. Each shape folds away the parts it does not have.
    """
    parts = []  # each face as the list of its corners
    groups = {}

    def add(group, corners):
        groups.setdefault(group, []).append(len(parts))
        parts.append(corners)

    for name, face in FACES.items():
        add(name if name in ("top", "front", "back", "under") else "ends", face_ring(face))
    for edge in EDGES:
        low, high = strip_profile(edge, 0), strip_profile(edge, 1)
        if edge == FRONT_EDGE:
            group = "front_strip"
        elif edge in RING:
            group = "ring_strips"
        else:
            group = "upright_strips" if edge[0] == Z else "lower_strips"
        for row in range(len(low) - 1):
            add(group, [low[row], high[row], high[row + 1], low[row + 1]])
    for corner in CORNERS:
        along_x, along_y = edge_at(corner, X), edge_at(corner, Y)
        if corner[Z]:
            # Between the round ends of two strips.
            x_rows = strip_profile(along_x, corner[X])[1:3]
            y_rows = strip_profile(along_y, corner[Y])[1:3]
            add("corners", [x_rows[0], x_rows[1], y_rows[1], y_rows[0]])
        else:
            add(
                "corners",
                [
                    ("twin", FACES["under"], corner, X),
                    ("twin", (Y, corner[Y]), corner, Z),
                    ("twin", (X, corner[X]), corner, Y),
                ],
            )

    numbers = {}
    faces = [[numbers.setdefault(part, len(numbers)) for part in corners] for corners in parts]
    apart = [position(APART, part) for part in numbers]
    middle = (LOW + HIGH) / 2
    for face in faces:
        first, *rest = (apart[number] for number in face)
        normal = sum(((a - first).cross(b - first) for a, b in zip(rest, rest[1:])), Vector((0, 0, 0)))
        if normal.length < 1e-6:
            common.fail(f"face {face} has no area with every part unfolded")
        center = sum((apart[number] for number in face), Vector((0, 0, 0))) / len(face)
        if normal.dot(center - middle) < 0:
            face.reverse()

    mesh = bpy.data.meshes.new("Parts")
    mesh.from_pydata([tuple(at) for at in apart], [], faces)
    mesh.update()
    shapes = {name: [tuple(position(BEVELS[name], part)) for part in numbers] for name in MODELS}

    edge_number = {tuple(sorted(edge.vertices)): edge.index for edge in mesh.edges}

    def edges_of(names):
        keys = {key for name in names for face in groups[name] for key in mesh.polygons[face].edge_keys}
        return sorted(edge_number[tuple(sorted(key))] for key in keys)

    # Every edge of a strip's faces: before the bevel they lie on the edge that is clicked.
    edge_groups = {"front_edge": edges_of(["front_strip"]), "ring": edges_of(["front_strip", "ring_strips"])}
    return mesh, shapes, groups, edge_groups


def selected_stone(wanted):
    """The starter stone with edges clicked in edge select, back in Object Mode to be read."""
    stone = build_stone()
    select_edges(stone, wanted)
    leave_edit_mode()
    return stone


def export_shapes(path):
    """Write build.json and prove that its shapes and groups are what Blender builds. Returns summary lines."""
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
    # What is clicked before a bevel, and what Blender leaves selected after it.
    selections = (
        ("front_edge", "stone", lambda: selected_stone(front_top_edge)),
        ("front_edge", "one", build_one),
        ("ring", "stone", lambda: selected_stone(top_edges)),
        ("ring", "chamfer", build_chamfer),
        ("ring", "rounded", build_rounded),
        ("ring", "seat", build_seat),
    )
    for group, shape, build_model in selections:
        count = common.assert_group_selected(build, group, shape, build_model().data)
        proofs.append(f"group {group} is what Blender has selected on {shape}: {count} edges")
    sizes = ", ".join(f"{name} {len(faces)}" for name, faces in build["groups"].items())
    return [
        *proofs,
        f"faces in each group: {sizes}",
        f"two exports of {path.name} are the same {len(written)} bytes",
    ]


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


def apply_scale():
    """Ctrl + A, then Scale, in Object Mode."""
    with in_viewport():
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    bpy.context.view_layer.update()


def add_modifier(obj, kind="BEVEL"):
    """Add Modifier > Generate > Bevel, or another one, with the settings it starts with."""
    with in_viewport():
        bpy.ops.object.modifier_add(type=kind)
    return obj.modifiers[-1]


def prove_checks(lesson):
    """The block passes, and each wrong model fails. Returns one summary line for each proof."""
    build_block()
    proofs = [passes(lesson, "block, every edge bevelled 0.1 m wide")]

    # Any width near 0.1 will do, flat or round. The exercise starts in a new file, where a bevel starts flat again.
    for width, segments in ((0.1, SEAT_SEGMENTS), (0.1, 2), (0.05, 1), (0.15, 1), (0.03, 1), (0.1, 8)):
        build_block(width, segments)
        proofs.append(passes(lesson, f"block bevelled {width} m wide in {segments} segments"))

    # After Ctrl + Z during a bevel, Profile Type is Custom and three segments lie flat.
    build_block(0.1, SEAT_SEGMENTS, profile_type="CUSTOM")
    proofs.append(passes(lesson, "block bevelled in 3 segments with Profile Type on Custom"))

    # A second, narrow bevel of every edge fits, and leaves no sharp edge either.
    bevel_all(build_block(), 0.03)
    proofs.append(passes(lesson, "block bevelled 0.1 m wide and then again 0.03 m wide"))

    block = build_block()
    block.scale = (2, 1.5, 1.2)
    block.rotation_euler = (0.3, 0.2, 0.7)
    block.location = (3, -2, 1)
    apply_scale()
    proofs.append(passes(lesson, "block resized with its scale applied, turned and moved"))

    block = build_block()
    block.scale = (-1, 1, 1)
    block.rotation_euler.z = 2.1
    apply_scale()
    proofs.append(passes(lesson, "block mirrored with its scale applied, and turned"))

    build_block()
    with in_viewport():
        bpy.ops.mesh.primitive_cube_add(location=(3, 0, 1))
    proofs.append(passes(lesson, "block beside a cube that has nothing to do with it"))

    # Wrong models. None may pass.
    named(build_stone(), "Block")
    proofs.append(only_failures(lesson, "plain stone, as after a cancelled bevel", {"no_sharp_edges": SHARP}))

    named(build_chamfer(), "Block")
    proofs.append(only_failures(lesson, "only the four top edges bevelled", {"no_sharp_edges": SHARP}))

    # Copying the steps must not be enough to pass the exercise.
    named(build_seat(), "Block")
    proofs.append(only_failures(lesson, "seat renamed Block", {"no_sharp_edges": SHARP}))

    named(bevel(build_stone(), upright_edges, 0.1), "Block")
    proofs.append(
        only_failures(
            lesson,
            "only the four upright edges bevelled",
            {"no_ngons": "2 faces have more than 4 sides", "no_sharp_edges": SHARP},
        )
    )

    named(build_one(), "Block")
    proofs.append(
        only_failures(
            lesson,
            "only one edge bevelled",
            {"no_ngons": "2 faces have more than 4 sides", "no_sharp_edges": SHARP},
        )
    )

    build_block(affect="VERTICES")
    proofs.append(
        only_failures(
            lesson,
            "corners bevelled instead of edges (Ctrl + Shift + B)",
            {"no_ngons": "6 faces have more than 4 sides", "no_sharp_edges": SHARP},
        )
    )

    for width in (0.001, 0.01, 0.02):
        build_block(width)
        proofs.append(only_failures(lesson, f"bevel only {width} m wide", {"no_sharp_edges": NARROW}))

    build_block(0.19)
    proofs.append(
        only_failures(lesson, "bevel 0.19 m wide, which leaves a sliver of the sides", {"no_sharp_edges": NARROW})
    )

    build_block(0.2)
    proofs.append(
        only_failures(lesson, "bevel 0.2 m wide, which leaves nothing of the sides", {"no_sharp_edges": SHARP})
    )

    for width in (0.25, 0.5, 1.0):
        build_block(width)
        proofs.append(
            only_failures(
                lesson,
                f"bevel {width} m wide",
                {"no_intersecting_faces": THROUGH, "no_sharp_edges": CANT_JUDGE},
            )
        )

    # After a bevel of every edge, everything is still selected, so a second Ctrl + B bevels it all again.
    bevel_all(build_block(), 0.1)
    proofs.append(
        only_failures(
            lesson,
            "bevelled twice, 0.1 m each time",
            {"no_intersecting_faces": THROUGH, "no_sharp_edges": CANT_JUDGE},
        )
    )

    # The hint, followed on a seat instead of on a plain stone.
    for segments in (1, SEAT_SEGMENTS):
        named(bevel_all(build_seat(), 0.1, segments), "Block")
        proofs.append(
            only_failures(
                lesson,
                f"every edge of a finished seat bevelled again, in {segments} segments",
                {"no_intersecting_faces": THROUGH, "no_sharp_edges": CANT_JUDGE},
            )
        )

    block = build_block()
    bm = bmesh.new()
    bm.from_mesh(block.data)
    bmesh.ops.delete(bm, geom=[max(bm.faces, key=lambda face: face.normal.z)], context="FACES")
    bm.to_mesh(block.data)
    bm.free()
    missing = "A face is missing, so the surface has a hole"
    proofs.append(only_failures(lesson, "a block without its top face", {"no_sharp_edges": missing}))

    for kind in ("BEVEL", "SUBSURF"):
        add_modifier(named(build_stone(), "Block"), kind)
        proofs.append(only_failures(lesson, f"plain stone with a {kind} modifier", {"no_sharp_edges": MODIFIER}))

    # Bevelled in goes: each edge has its bevel, but the later ones stop at corners.
    block = named(bevel(build_stone(), top_edges, 0.1), "Block")
    bevel(block, lambda a, b: abs(a.z - b.z) < 0.001 and a.z < 0.01, 0.1)
    bevel(block, upright_edges_left, 0.1)
    proofs.append(
        only_failures(
            lesson,
            "top, then bottom, then the upright edges",
            {"no_ngons": "8 faces have more than 4 sides"},
        )
    )

    block = named(build_stone(), "Block")
    block.scale = (1.5, 1, 1)
    bpy.context.view_layer.update()
    bevel_all(block)
    proofs.append(
        only_failures(
            lesson,
            "stone stretched in Object Mode, then bevelled",
            {"scale_applied": "Scale is (1.500, 1.000, 1.000). Apply it with Ctrl + A > Scale"},
        )
    )

    named(build_block(), "Stone")
    results = common.assert_checks(lesson, expect_failed=[check["rule"] for check in lesson["checks"]])
    proofs.append(f"block still named Stone: {results[0]['detail']}")
    return proofs


def prove_fixes(lesson):
    """What the hints and the fixes in `mistakes` say to do, done on the model that went wrong.

    Ctrl + Z until the stone is plain again is the starter stone, so those start from it.
    """
    proofs = []

    # The last hint, and the hints of the three mesh checks: Tab, A, Ctrl + B, 0.1, Enter, Tab, F2.
    for mode in ("VERT", "EDGE", "FACE"):
        stone = build_stone()
        with in_viewport():
            bpy.ops.object.mode_set(mode="EDIT")
            bpy.ops.mesh.select_mode(type=mode)
            bpy.ops.object.mode_set(mode="OBJECT")
        named(bevel_all(stone, 0.1), "Block")
        proofs.append(passes(lesson, f"the last hint, from {mode} select"))

    # Nothing selected: Ctrl + B does nothing. Then A and Ctrl + B again.
    stone = named(build_stone(), "Block")
    with in_viewport():
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="DESELECT")
    result = run_bevel(0.1)
    leave_edit_mode()
    expect("Ctrl + B with nothing selected", (result, len(stone.data.vertices)), ({"CANCELLED"}, 8))
    proofs.append(only_failures(lesson, "bevel with nothing selected", {"no_sharp_edges": SHARP}))
    bevel_all(stone)
    proofs.append(passes(lesson, "  then A and the bevel again"))

    # One corner selected in vertex select: the bevel runs, changes nothing and leaves nothing selected.
    stone = named(build_stone(), "Block")
    with in_viewport():
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="DESELECT")
    bm = bmesh.from_edit_mesh(stone.data)
    bm.verts.ensure_lookup_table()
    bm.verts[0].select = True
    result = run_bevel(0.1)
    bm = bmesh.from_edit_mesh(stone.data)
    found = result, len(bm.verts), sum(vert.select for vert in bm.verts)
    expect("Ctrl + B with one corner selected", found, ({"FINISHED"}, 8, 0))
    leave_edit_mode()
    proofs.append(only_failures(lesson, "bevel with one corner selected", {"no_sharp_edges": SHARP}))
    bevel(stone, every_edge, 0.1)
    proofs.append(passes(lesson, "  then 2, every edge selected and the bevel again"))

    # Enter straight away: a width of 0, or almost 0 when the mouse had moved a little.
    stone = named(bevel_all(build_stone(), 0.0), "Block")
    expect("a bevel of 0 m leaves the vertices", len(stone.data.vertices), 8)
    for width, message in ((0.0, SHARP), (0.00001, NARROW), (0.001, NARROW), (0.02, NARROW)):
        proofs += taken_back(
            lesson,
            f"bevel confirmed straight away, {width:g} m wide",
            {"no_sharp_edges": message},
            [{"offset": width}],
        )
        proofs.append(one_edge_taken_back(width))
        if width:
            # Why the fix starts with Ctrl + Z.
            named(bevel_all(bevel_all(build_stone(), width), 0.1), "Block")
            proofs.append(
                only_failures(
                    lesson,
                    "  without Ctrl + Z, bevelled again with 0.1",
                    {"no_intersecting_faces": THROUGH, "no_sharp_edges": CANT_JUDGE},
                )
            )

    # The hints of the three mesh checks, each on a finished block that fails that check.
    for rule, what, wanted, settings in (
        ("no_ngons", "corners bevelled", every_edge, {"offset": 0.1, "affect": "VERTICES"}),
        ("no_intersecting_faces", "bevelled 1 m wide", every_edge, {"offset": 1.0}),
        ("no_sharp_edges", "only the top edges bevelled", top_edges, {"offset": 0.1}),
        ("no_sharp_edges", "a bevel too narrow to see", every_edge, {"offset": 0.00001}),
    ):
        proofs += hint_followed(lesson, rule, what, wanted, settings)

    # A wrong bevel, taken back with Ctrl + Z, and the right one after it.
    proofs += taken_back(
        lesson,
        "1 typed for the width instead of 0.1",
        {"no_intersecting_faces": THROUGH, "no_sharp_edges": CANT_JUDGE},
        [{"offset": 1.0}],
    )
    proofs += taken_back(
        lesson,
        "corners bevelled with Ctrl + Shift + B",
        {"no_ngons": "6 faces have more than 4 sides", "no_sharp_edges": SHARP},
        [{"offset": 0.1, "affect": "VERTICES"}],
    )
    proofs += taken_back(
        lesson,
        "bevelled twice",
        {"no_intersecting_faces": THROUGH, "no_sharp_edges": CANT_JUDGE},
        [{"offset": 0.1}, {"offset": 0.1}],
    )

    # A Bevel modifier: remove it and bevel the mesh, or apply it.
    stone = named(build_stone(), "Block")
    modifier = add_modifier(stone)
    with in_viewport():
        bpy.ops.object.modifier_remove(modifier=modifier.name)
    bevel_all(stone)
    proofs.append(passes(lesson, "Bevel modifier removed, then the mesh bevelled"))
    stone = named(build_stone(), "Block")
    modifier = add_modifier(stone)
    with in_viewport():
        bpy.ops.object.modifier_apply(modifier=modifier.name)
    proofs.append(passes(lesson, "Bevel modifier applied as it comes"))

    # Scale: apply it first, then bevel. Applied afterwards, the check passes and the bevel stays uneven.
    stone = named(build_stone(), "Block")
    stone.scale = (1.5, 1, 1)
    bpy.context.view_layer.update()
    apply_scale()
    bevel_all(stone)
    proofs.append(passes(lesson, "stone stretched, scale applied, then bevelled"))
    stone = named(build_stone(), "Block")
    stone.scale = (1.5, 1, 1)
    bpy.context.view_layer.update()
    bevel_all(stone)
    apply_scale()
    proofs.append(passes(lesson, "stone stretched, bevelled, then scale applied"))

    # An earlier block kept: the new one is Block.001 until the old one is deleted.
    old = named(build_stone(), "Block")
    new_mesh = build_block_beside(old)
    proofs.append(only_failures(lesson, "plain Block kept, bevelled one is Block.001", {"no_sharp_edges": SHARP}))
    bpy.data.objects.remove(old)
    new_mesh.name = "Block"
    proofs.append(passes(lesson, "  then the old one deleted and the new one named Block"))
    return proofs


def taken_back(lesson, what, details, bevels):
    """Wrong bevels of every edge, then Ctrl + Z until the stone is plain, then the bevel the hints give.

    Blender only remembers for Ctrl + Z what a person does, so each action is noted here.
    """
    named(build_stone(), "Block")
    with in_viewport():
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.ed.undo_push(message="Select All")
        for settings in bevels:
            bpy.ops.mesh.bevel(**settings)
            bpy.ops.ed.undo_push(message="Bevel")
    proofs = [only_failures(lesson, what, details)]
    for _bevel in bevels:
        with in_viewport():
            bpy.ops.ed.undo()
    stone = bpy.data.objects["Block"]
    bm = bmesh.from_edit_mesh(stone.data)
    found = len(bm.verts), sum(edge.select for edge in bm.edges), stone.mode
    expect(f"{what}, after Ctrl + Z: vertices, selected edges and mode", found, (8, 12, "EDIT"))
    run_bevel(BLOCK_WIDTH)
    leave_edit_mode()
    proofs.append(passes(lesson, "  then Ctrl + Z until the stone is plain, Ctrl + B, 0.1 and Enter"))
    return proofs


def one_edge_taken_back(width):
    """The same accident on the one edge of step 7: Ctrl + Z, and the bevel that the step asks for."""
    stone = build_stone()
    select_edges(stone, front_top_edge)
    with in_viewport():
        bpy.ops.ed.undo_push(message="Select")
        bpy.ops.mesh.bevel(offset=width)
        bpy.ops.ed.undo_push(message="Bevel")
        bpy.ops.ed.undo()
    run_bevel(TRY_WIDTH)
    leave_edit_mode()
    return expect("  the same in step 7: faces by number of corners", sides(bpy.data.objects["Stone"]), {4: 5, 5: 2})


def corners_now(obj):
    """How many vertices the mesh has, also in Edit Mode."""
    return len(bmesh.from_edit_mesh(obj.data).verts) if obj.mode == "EDIT" else len(obj.data.vertices)


def hint_followed(lesson, rule, what, wanted, settings):
    """A check's hint, done word for word on a block that fails it.

    All of them lead to a plain stone by loading a fresh one, and two also by Ctrl + Z. The hint
    of no_sharp_edges doesn't: a stone with a bevel that is too narrow to see already looks plain.
    """
    hint = next(check["hint"] for check in lesson["checks"] if check["rule"] == rule)
    for part in (
        "delete the block in Object Mode and load a fresh starter stone. In Edit Mode, press A",
        "ype 0.1",
        "Name the stone Block when you are done.",
    ):
        if part not in hint:
            common.fail(f"the hint of {rule} no longer says {part!r}")

    proofs = []
    ways = ("Ctrl + Z", "a fresh stone") if "Press Ctrl + Z until" in hint else ("a fresh stone",)
    for way in ways:
        build_stone()
        with in_viewport():
            bpy.ops.ed.undo_push(message="Load starter file")
        stone = bpy.data.objects["Stone"]
        select_edges(stone, wanted)
        with in_viewport():
            bpy.ops.ed.undo_push(message="Select")
            bpy.ops.mesh.bevel(**settings)
            bpy.ops.ed.undo_push(message="Bevel")
        leave_edit_mode()
        named(stone, "Block")
        with in_viewport():
            bpy.ops.ed.undo_push(message="Rename")
        failed = {result["rule"] for result in common.run_checks(bpy.context, lesson) if not result["ok"]}
        if rule not in failed:
            common.fail(f"{what} does not fail {rule}")

        if way == "Ctrl + Z":
            presses = 0
            while presses == 0 or corners_now(bpy.context.object) != 8:
                with in_viewport():
                    bpy.ops.ed.undo()
                presses += 1
                if presses > 3:
                    common.fail("Ctrl + Z does not lead back to the plain stone")
        else:
            with in_viewport():
                bpy.ops.object.delete()
            with bpy.data.libraries.load(str(ASSETS / lesson["starter"])) as (source, target):
                target.objects = source.objects
            stone = target.objects[0]
            bpy.context.scene.collection.objects.link(stone)
            bpy.context.view_layer.objects.active = stone
            stone.select_set(True)
        # Both ways lead to a stone that is not called Block, so the hint has to say it.
        stone = bpy.context.object
        expect(f"the plain stone after {way} is called", stone.name, "Stone")
        named(bevel_all(stone, 0.1), "Block")
        proofs.append(passes(lesson, f"hint of {rule} after {what}, with {way}"))
    return proofs


def build_block_beside(old):
    """A second, bevelled stone in the same scene. Blender gives it a name that is free."""
    mesh = old.data.copy()
    new = bpy.data.objects.new("Block", mesh)
    bpy.context.scene.collection.objects.link(new)
    new.location.x = 2
    for obj in bpy.context.scene.objects:
        obj.select_set(obj is new)
    bpy.context.view_layer.objects.active = new
    bpy.context.view_layer.update()
    expect("the second object named Block is called", new.name, "Block.001")
    return bevel_all(new)


def expect(what, found, wanted):
    if found != wanted:
        common.fail(f"{what}: found {found}, expected {wanted}")
    return f"{what}: {found}"


def spans(obj, axis):
    return sorted({round(vert.co[axis], 4) + 0.0 for vert in obj.data.vertices})


def sides(obj):
    """How many faces have how many corners."""
    counts = {}
    for face in obj.data.polygons:
        counts[len(face.vertices)] = counts.get(len(face.vertices), 0) + 1
    return dict(sorted(counts.items()))


def directions(obj):
    """How many faces there are, and in how many different directions they point."""
    ways = {tuple(round(value, 3) + 0.0 for value in face.normal) for face in obj.data.polygons}
    return len(obj.data.polygons), len(ways)


def selected(obj):
    return [sum(item.select for item in items) for items in (obj.data.vertices, obj.data.edges, obj.data.polygons)]


def prove_steps(lesson):
    """Every step after the starter file, done in Blender and compared with its picture. Returns a summary line."""
    lines = from_starter(lesson)

    def again(width, segments):
        """The wheel or a field of the panel: Blender takes the bevel back and does it with the new number."""
        bpy.ops.ed.undo()
        run_bevel(width, segments)

    edges = [(0, LOW.y, HIGH.z), (0, HIGH.y, HIGH.z), (LOW.x, 0, HIGH.z), (HIGH.x, 0, HIGH.z)]
    lines.step(3).step(4).step(5).step(6, click_at("edge", edges[0])).step(7).step(8).step(9)
    lines.step(10, click_at("edge", *edges)).step(11)
    segments = int(lines.says(12, r"Segments: (\d)"))
    lines.step(12, lambda: again(lines.says(11, r"type ([\d.]+)"), segments)).step(13)
    lines.step(14, lambda: again(lines.says(14, r"beside Width, type ([\d.]+) and"), segments)).step(15).step(16)
    return lines.all_after(2).line()


def prove_facts():
    """What the lesson says about bevel, tried in this Blender. Returns summary lines."""
    facts = []

    def note(what, found, wanted):
        facts.append(expect(what, found, wanted))

    starts_with = bpy.ops.mesh.bevel.get_rna_type().properties
    wanted = {
        "offset_type": "OFFSET",
        "segments": 1,
        "affect": "EDGES",
        "clamp_overlap": False,
        "profile_type": "SUPERELLIPSE",
    }
    note("the bevel tool starts with", {name: starts_with[name].default for name in wanted}, wanted)

    one = build_one()
    note("one edge bevelled 0.1: the new lines are at depths", spans(one, Y)[:2], [-0.4, -0.3])
    note("  and at heights", spans(one, Z)[-2:], [0.3, 0.4])
    note("  faces by number of corners", sides(one), {4: 5, 5: 2})
    note("  vertices, edges and faces selected afterwards", selected(one), [4, 4, 1])

    # Ctrl + Z takes the bevel back and keeps what was clicked. Blender only remembers for
    # Ctrl + Z what a person does, so the click and the bevel are noted here.
    stone = build_stone()
    select_edges(stone, front_top_edge)
    with in_viewport():
        bpy.ops.ed.undo_push(message="Select")
        bpy.ops.mesh.bevel(offset=TRY_WIDTH)
        bpy.ops.ed.undo_push(message="Bevel")
        bpy.ops.ed.undo()
    stone = bpy.data.objects["Stone"]
    bm = bmesh.from_edit_mesh(stone.data)
    found = len(bm.verts), sum(edge.select for edge in bm.edges), tuple(bpy.context.tool_settings.mesh_select_mode)
    note("  after Ctrl + Z: vertices, selected edges and select mode", found, (8, 1, (False, True, False)))
    leave_edit_mode()

    note("four top edges clicked in edge select: selected", selected(selected_stone(top_edges)), [4, 4, 1])
    note("four top edges bevelled flat: faces by number of corners", sides(build_chamfer()), {4: 10})
    rounded = build_rounded()
    note("  in 3 segments", sides(rounded), {4: 18})
    note("  selected afterwards", selected(rounded), [16, 28, 13])
    note("  faces, and the ways they point", directions(rounded), (18, 18))
    seat = build_seat()
    top = [vert.co for vert in seat.data.vertices if vert.co.z > 0.399]
    size = [round(max(at[axis] for at in top) - min(at[axis] for at in top), 4) for axis in (X, Y)]
    note("seat: the flat top measures", size, [1.0, 0.6])
    note("  the round edge ends at height", spans(seat, Z)[1], 0.3)

    # Ctrl + Z while a bevel runs switches Profile Type to Custom, which starts as a straight line.
    custom = bevel(build_stone(), top_edges, SEAT_WIDTH, SEAT_SEGMENTS, profile_type="CUSTOM")
    note("four top edges in 3 segments with Profile Type on Custom lie flat", directions(custom), (18, 10))

    block = build_block()
    note("every edge bevelled: faces by number of corners", sides(block), {3: 8, 4: 18})
    note("  selected afterwards", selected(block), [24, 48, 26])
    note("  in 3 segments", sides(build_block(segments=3)), {3: 8, 4: 90})
    corners = build_block(affect="VERTICES")
    note("corners bevelled instead: faces by number of corners", sides(corners), {3: 8, 8: 6})

    # Wider than there is room for. The stone is 0.4 m high.
    heights = spans(build_block(1.0), Z)
    note("bevel 1 m wide: the mesh reaches heights", [heights[0], heights[-1]], [-0.6, 1.0])
    heights = spans(build_block(1.0, clamp_overlap=True), Z)
    note("  with Clamp Overlap ticked", [heights[0], heights[-1]], [0.0, 0.4])

    # Ctrl + B in Object Mode is not the bevel.
    build_stone()
    with in_viewport():
        note("the bevel can run in Object Mode", bpy.ops.mesh.bevel.poll(), False)

    # Scale that is not applied: the width is measured before the object is resized.
    stone = build_stone()
    stone.scale = (2, 1, 1)
    bpy.context.view_layer.update()
    bevel(stone, lambda a, b: upright_edges(a, b) and a.x < 0 and a.y < 0, 0.1)
    world = [stone.matrix_world @ vert.co for vert in stone.data.vertices]
    cut = []
    for axis in (X, Y):
        first, second = sorted({round(point[axis], 4) for point in world})[:2]
        cut.append(round(second - first, 4))
    note("an upright edge bevelled 0.1 on a stone twice as long: cut back along x and y by", cut, [0.2, 0.1])

    # A Bevel modifier leaves the mesh as it is.
    stone = build_stone()
    modifier = add_modifier(stone)
    note("a new Bevel modifier has width, segments", [round(modifier.width, 4), modifier.segments], [0.1, 1])
    note("  and the mesh keeps its vertices", len(stone.data.vertices), 8)
    return facts


def check_hotspots(lesson):
    """Returns how many hotspots each shape in the steps and the goal has."""
    shown = common.lesson_models(lesson)
    unknown = {*shown, lesson["exerciseModel"]} - MODELS.keys()
    if unknown:
        common.fail(f"the lesson names shapes that are not built: {', '.join(sorted(unknown))}")
    return {
        model: common.assert_hotspots_on_surface(lesson, model, MODELS[model]())
        for model in sorted(shown)
    }


def main():
    lesson = common.load_lesson(LESSON_ID)
    starter = ASSETS / lesson["starter"]
    old_starter = starter.read_bytes() if starter.exists() else None
    # Old exports would hide a file this script no longer writes.
    for old in ASSETS.glob("*"):
        old.unlink()

    common.save_starter(starter, [build_stone()])
    kept_starter = common.keep_if_same(starter, old_starter)
    build_file = ASSETS / "build.json"
    proofs = [*export_shapes(build_file), prove_steps(lesson), *prove_checks(lesson), *prove_fixes(lesson), *prove_facts(), facts.opens_with_starter(lesson)]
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
