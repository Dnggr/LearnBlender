"""Builds the crate and the barrel of lesson 3-03, unwraps both, proves the checks and exports the shapes.

The steps mark seams on the crate and unwrap it. The exercise asks for the barrel, so the crate must fail
it. Seams and UV maps are made with the operators that the lesson's keys start. The crate folds open once,
into the UV map that Blender made, drawn on the floor.

Run it with `node scripts/run-blender.mjs solutions/3-03-uv-unwrap.py`, then `npm run sync`.
"""

import json
import math
import sys
import tempfile
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))

import common  # noqa: E402
import panels  # noqa: E402
from facts import gray_in_solid_view  # noqa: E402

LESSON_ID = "3-03-uv-unwrap"
ASSETS = common.repo_root() / "lessons" / "assets" / LESSON_ID
MAX_BUILD_BYTES = 110_000  # most of it is the test picture

CRATE = 0.8
SIDES = 12
# Radius and height of each ring of corners of the barrel, from the floor up.
RINGS = ((0.3, 0.0), (0.36, 0.3), (0.36, 0.7), (0.3, 1.0))
BARREL_AT = (1.0, 0.9, 0.0)  # beside the crate, on the right in Blender's first view
CRATE_FACES = ("bottom", "top", "front", "right", "back", "left")

# How many pixels the test picture has each way on the site. With fewer you can't read its letters.
SMALL = 256

# How large the square of the UV map is on the floor of the picture, in metres, and how high above the grid it lies.
SQUARE = 1.4
LIFT = 0.01
# The shapes the crate passes through while it opens.
OPENING = tuple(f"open_{number}" for number in range(1, 9))

METHODS = {"ANGLE_BASED": "Unwrap Angle Based", "CONFORMAL": "Unwrap Conformal", "MINIMUM_STRETCH": "Unwrap Minimum Stretch"}
CHECKS = {"uv_seams": {"at_most": 6}, "uv_area": {}, "uv_stretch": {}, "uv_no_overlap": {}, "uv_inside": {}}

NO_MAP = '"Barrel" has no UV map yet'
NO_SEAMS = 'No edge of "Barrel" is marked as a seam'
NOT_FOLLOWED = (
    "The UV map does not follow the seams. The seams changed after Unwrap, or something else than Unwrap made the UV map"
)
OVERLAP = "Some faces lie on top of each other in the UV map"
OUTSIDE = "A part of the UV map lies outside the square"
SCALED = (
    "The object was scaled in one direction and its scale is not applied, so a picture would be stretched with it"
)


# The models.


def add_mesh(name, corners, faces, location=(0, 0, 0)):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(corners, [], faces)
    mesh.update()
    # As in the starter file, where nothing is selected in the meshes.
    for items in (mesh.vertices, mesh.edges, mesh.polygons):
        items.foreach_set("select", [False] * len(items))
    obj = bpy.data.objects.new(name, mesh)
    obj.location = location
    bpy.context.scene.collection.objects.link(obj)
    return obj


def add_crate():
    """A plain box without a UV map. A cube from the Add menu has one already."""
    h = CRATE / 2
    corners = [(x, y, z) for z in (0, CRATE) for x, y in ((-h, -h), (h, -h), (h, h), (-h, h))]
    faces = [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    return add_mesh("Crate", corners, faces)


def add_barrel():
    corners = [
        (radius * math.cos(math.tau * side / SIDES), radius * math.sin(math.tau * side / SIDES), height)
        for radius, height in RINGS
        for side in range(SIDES)
    ]
    faces = [
        (ring * SIDES + side, ring * SIDES + (side + 1) % SIDES, (ring + 1) * SIDES + (side + 1) % SIDES, (ring + 1) * SIDES + side)
        for ring in range(len(RINGS) - 1)
        for side in range(SIDES)
    ]
    last = (len(RINGS) - 1) * SIDES
    faces += [tuple(range(SIDES))[::-1], tuple(range(last, last + SIDES))]
    return add_mesh("Barrel", corners, faces, BARREL_AT)


def build_starter():
    common.reset_scene()
    models = [add_crate(), add_barrel()]
    bpy.context.view_layer.update()
    return models


def click(obj):
    for other in bpy.context.scene.objects:
        other.select_set(other is obj)
    bpy.context.view_layer.objects.active = obj


# What a learner does in the UV Editing workspace, each with the operator that the key or the menu starts.


def in_viewport():
    window = bpy.context.window_manager.windows[0]
    area = next(area for area in window.screen.areas if area.type == "VIEW_3D")
    region = next(region for region in area.regions if region.type == "WINDOW")
    return bpy.context.temp_override(window=window, area=area, region=region)


def edit(obj, select_mode=None):
    """Edit Mode, and 1, 2 or 3 with `select_mode`."""
    if not obj.data.is_editmode:
        click(obj)
        bpy.ops.object.mode_set(mode="EDIT")
    if select_mode:
        with in_viewport():
            bpy.ops.mesh.select_mode(type=select_mode)


def leave():
    if bpy.context.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")


def edge_number(obj, wanted):
    """The first edge whose two ends, sorted from low to high, are as wanted."""
    bm = bmesh.from_edit_mesh(obj.data)
    for edge in bm.edges:
        if wanted(*sorted((vert.co for vert in edge.verts), key=lambda at: at.z)):
            return edge.index
    common.fail(f"{obj.name} has no such edge")


def click_edges(obj, *wanted):
    """A click on an edge, and Shift + Click on the others."""
    numbers = [edge_number(obj, one) for one in wanted]
    bm = bmesh.from_edit_mesh(obj.data)
    bm.edges.ensure_lookup_table()
    bpy.ops.mesh.select_all(action="DESELECT")
    for number in numbers:
        bm.edges[number].select_set(True)
    bmesh.update_edit_mesh(obj.data)


def click_faces(obj, wanted):
    bm = bmesh.from_edit_mesh(obj.data)
    for face in bm.faces:
        face.select_set(wanted(face))
    bmesh.update_edit_mesh(obj.data)


def ctrl_alt_click(obj, wanted):
    with in_viewport():
        bpy.ops.mesh.edgering_select(object_index=0, edge_index=edge_number(obj, wanted))


def alt_click(obj, wanted, add=False):
    with in_viewport():
        bpy.ops.mesh.loop_select(object_index=0, edge_index=edge_number(obj, wanted), toggle=add)


def press_a():
    with in_viewport():
        bpy.ops.mesh.select_all(action="SELECT")


def mark_seam(clear=False):
    """Ctrl + E > Mark Seam, or Clear Seam."""
    with in_viewport():
        bpy.ops.mesh.mark_seam(clear=clear)


def unwrap(method="ANGLE_BASED"):
    """U > Unwrap Angle Based, or one of the two below it."""
    with in_viewport():
        return bpy.ops.uv.unwrap(method=method)


def low_edge(side):
    """An edge of the crate's underside. `side` is where it lies: x, y as -1, 0 or 1."""
    x, y = (value * CRATE / 2 for value in side)
    return lambda a, b: b.z < 0.01 and abs((a.x + b.x) / 2 - x) < 0.01 and abs((a.y + b.y) / 2 - y) < 0.01


def upright(a, b):
    return b.z - a.z > 0.01


FRONT, RIGHT, BACK, LEFT = low_edge((0, -1)), low_edge((1, 0)), low_edge((0, 1)), low_edge((-1, 0))


def select_three(crate):
    """From below: the edge on the right, the one on the left and the one at the bottom of the view."""
    click_edges(crate, RIGHT, LEFT, BACK)


def follow_steps(seen=lambda step, crate: None):
    """The steps on the crate, in their order. `seen` is called after each step that selects or changes something."""
    crate, _barrel = build_starter()
    edit(crate, "VERT")
    seen("s4", crate)
    press_a()
    seen("s5", crate)
    edit(crate, "EDGE")
    seen("s7", crate)
    ctrl_alt_click(crate, upright)
    seen("s8", crate)
    mark_seam()
    seen("s9", crate)
    select_three(crate)
    seen("s11", crate)
    mark_seam()
    seen("s12", crate)
    press_a()
    seen("s14", crate)
    unwrap()
    seen("s15", crate)
    edit(crate, "FACE")
    seen("s17", crate)
    click_faces(crate, lambda face: face.calc_center_median().z > CRATE - 0.01)
    seen("s18", crate)
    edit(crate, "EDGE")
    seen("s19", crate)
    click_edges(crate, FRONT)
    seen("s20", crate)
    mark_seam()
    seen("s21", crate)
    press_a()
    seen("s22", crate)
    unwrap()
    seen("s23", crate)
    seen("s24", crate)
    lay_test_picture(crate, lambda step: seen(step, crate))
    seen("s29", crate)
    leave()
    return crate


def lay_test_picture(obj, seen=lambda step: None):
    """New in the Material tab, Image Texture below Base Color, and New with Color Grid."""
    seen("s25")
    material = bpy.data.materials.new("Material")
    obj.data.materials.append(material)
    seen("s25b")
    tree = material.node_tree
    node = tree.nodes.new("ShaderNodeTexImage")
    tree.links.new(node.outputs["Color"], tree.nodes["Principled BSDF"].inputs["Base Color"])
    tree.nodes.active = node  # as the list of Base Color does
    tree.nodes["Principled BSDF"].inputs["Base Color"].show_expanded = True  # and it opens the rows of the new node
    seen("s26")
    seen("s27")
    bpy.ops.image.new(name="Untitled", generated_type="COLOR_GRID")
    node.image = bpy.data.images["Untitled"]
    seen("s28")


# The shape of the crate after each step that changes it.
# Layout, in s31, is in Solid view, so the crate looks as it did before the test picture.
SHAPE_AFTER = {"s4": "crate", "s9": "sides_marked", "s12": "marked", "s15": "unwrapped", "s21": "cut_off", "s23": "apart", "s29": "tested", "s31": "apart"}


def uvs_of(mesh):
    """The place of each corner of each face in the UV map."""
    layer = mesh.uv_layers.active.data
    return [[Vector(layer[loop].uv) for loop in face.loop_indices] for face in mesh.polygons]


def on_floor(uv):
    return Vector(((uv.x - 0.5) * SQUARE, (uv.y - 0.5) * SQUARE, LIFT))


# The shapes for the picture.


def opened(crate_faces, uvs, share):
    """The corners of each face of the crate while it opens, from closed (0) to flat (1).

    Starts from the map of one piece that Blender made, at its size on the floor. Every face is
    turned about the edge it hangs on, from the top outward, as cardboard is.
    """
    flat = [[on_floor(uv) for uv in face] for face in uvs]
    top = CRATE_FACES.index("top")
    grown = CRATE / (flat[top][1] - flat[top][0]).length  # how much larger the crate is than its map on the floor
    turn = {top: Matrix()}
    waiting = [top]
    while waiting:
        parent = waiting.pop(0)
        for child in range(len(flat)):
            if child in turn:
                continue
            shared = [
                (flat[parent][one], flat[parent][(one + 1) % 4])
                for one in range(4)
                for other in range(4)
                if (flat[parent][one] - flat[child][(other + 1) % 4]).length < 1e-3
                and (flat[parent][(one + 1) % 4] - flat[child][other]).length < 1e-3
            ]
            if not shared:
                continue
            start, end = shared[0]
            # Round the edge as the parent has it, so that the child folds down behind it.
            hinge = Matrix.Rotation(math.radians(90) * (1 - share), 4, (end - start).normalized())
            turn[child] = turn[parent] @ Matrix.Translation(start) @ hinge @ Matrix.Translation(-start)
            waiting.append(child)
    if len(turn) != len(flat):
        common.fail("the crate's map is not in one piece, so it can't be shown opening")
    size = grown + (1 - grown) * share
    middle = sum(flat[top], Vector()) / 4
    # The closed crate stands where it stood, and the flat one lies where its map is.
    at = Vector((0, 0, 0)).lerp(middle, share)
    placed = [[(turn[number] @ corner - middle) * size for corner in face] for number, face in enumerate(flat)]
    lowest = min(corner.z for face in placed for corner in face)
    return [[corner + Vector((at.x, at.y, LIFT * share - lowest)) for corner in face] for face in placed]


def build_shapes():
    """The crate, cut along all its seams, and the barrel in one mesh. A shape shows one and folds the other to a point."""
    maps = {}
    crate = follow_steps(lambda step, crate: maps.update({step: read_edit(crate)}) if step in ("s15", "s23") else None)
    paint = common.paint_of(crate.active_material, crate, image="grid", uv="islands")
    picture = common.picture_of(common.pixels_of(bpy.data.images["Untitled"]), SMALL)
    crate, barrel = build_starter()
    one_piece, two_pieces = maps["s15"], maps["s23"]

    # A corner of the crate is there once for each piece it is on: two corners in one place of the map are one.
    corner_of, numbers = {}, []
    for face, places in zip(crate.data.polygons, two_pieces):
        numbers.append([corner_of.setdefault((vertex, round(uv.x, 4), round(uv.y, 4)), len(corner_of)) for vertex, uv in zip(face.vertices, places)])
    count = len(corner_of)
    vertex_of = [key[0] for key in corner_of]

    def by_corner(faces):
        found = [None] * count
        for face, places in zip(numbers, faces):
            for corner, place in zip(face, places):
                if found[corner] is not None and (found[corner] - place).length > 1e-3:
                    common.fail(f"corner {corner} of the crate is torn: {found[corner]} and {place}")
                found[corner] = place
        return found

    closed = [crate.data.vertices[vertex].co.copy() for vertex in vertex_of]
    # Unwrap never moves a corner of the model, so in Blender the crate stays closed in every step.
    shapes = dict.fromkeys(("crate", "sides_marked", "marked", "unwrapped", "cut_off", "apart", "tested"), closed)
    for step, name in enumerate(OPENING, start=1):
        shapes[name] = by_corner(opened(crate.data.polygons, one_piece, step / (len(OPENING) + 1)))
    flat = by_corner([[on_floor(uv) for uv in face] for face in one_piece])
    for wanted, share in ((flat, 1), (closed, 0)):
        off = max((a - b).length for a, b in zip(wanted, by_corner(opened(crate.data.polygons, one_piece, share))))
        if off > 1e-3:
            common.fail(f"the crate opens to {share} {off:.4f} m away from where it should")
    shapes["flat"] = flat

    barrel_corners = [vert.co.copy() for vert in barrel.data.vertices]
    point = Vector((0, 0, 0))
    shapes = {name: [*corners, *[point] * len(barrel_corners)] for name, corners in shapes.items()}
    shapes["barrel"] = [*[point] * count, *barrel_corners]

    faces = [*numbers, *[[count + vertex for vertex in face.vertices] for face in barrel.data.polygons]]
    mesh = bpy.data.meshes.new("Parts")
    mesh.from_pydata([tuple(at) for at in (*closed, *barrel_corners)], [], faces)
    mesh.update()
    groups = {name: [number] for number, name in enumerate(CRATE_FACES)}
    groups["barrel_faces"] = list(range(len(CRATE_FACES), len(faces)))

    edge_groups = {name: [] for name in ("uprights", "bottom_three", "front_low")}
    for edge in mesh.edges:
        if max(edge.vertices) >= count:
            continue
        ends = sorted((closed[vertex] for vertex in edge.vertices), key=lambda at: at.z)
        if upright(*ends):
            edge_groups["uprights"].append(edge.index)
        elif FRONT(*ends):
            edge_groups["front_low"].append(edge.index)
        elif ends[1].z < 0.01:
            edge_groups["bottom_three"].append(edge.index)
    seven = ["uprights", "bottom_three"]
    eight = [*seven, "front_low"]
    seams = {
        "sides_marked": ["uprights"],
        **dict.fromkeys(("marked", *OPENING, "flat", "unwrapped"), seven),
        **dict.fromkeys(("cut_off", "apart", "tested"), eight),
    }
    # While Unwrap plays, the crate folds open, lies flat for a moment and closes again.
    between = {"marked": {"unwrapped": [*OPENING, *["flat"] * 4, *OPENING[::-1]]}}
    # The barrel has no map, so its corners all get the same place.
    no_map = [[(0.0, 0.0)] * len(face.vertices) for face in barrel.data.polygons]
    uvs = {name: [*([tuple(uv) for uv in face] for face in places), *no_map] for name, places in (("cross", one_piece), ("islands", two_pieces))}
    paints = {"tested": {"*": paint}}
    return (mesh, shapes, groups, edge_groups), {"seams": seams, "between": between, "paints": paints, "images": {"grid": picture}, "uvs": uvs, "apart": ["barrel"]}


def read_edit(obj):
    """The UV map of a model in Edit Mode. Only a copy of its mesh can be read then."""
    obj.update_from_editmode()
    mesh = obj.data.copy()
    places = uvs_of(mesh)
    bpy.data.meshes.remove(mesh)
    return places


def floor_mesh(uvs):
    """The UV map as a mesh on the floor, made without the shapes of the build."""
    corners = [on_floor(uv) for face in uvs for uv in face]
    mesh = bpy.data.meshes.new("Map")
    mesh.from_pydata([tuple(at) for at in corners], [], [tuple(range(start, start + 4)) for start in range(0, len(corners), 4)])
    return mesh


def export_shapes(path, lesson):
    parts, more = build_shapes()
    common.export_build(path, *parts, **more)
    written = path.read_bytes()
    with tempfile.TemporaryDirectory() as folder:
        again = Path(folder) / path.name
        parts, more = build_shapes()
        common.export_build(again, *parts, **more)
        if again.read_bytes() != written:
            common.fail(f"{path.name} differs between two exports of the same model")
    if len(written) > MAX_BUILD_BYTES:
        common.fail(f"{path.name} is {len(written)} bytes, the limit is {MAX_BUILD_BYTES}")
    build = json.loads(written)
    steps = {step["id"]: step for step in lesson["steps"]}
    order = [step["id"] for step in lesson["steps"]]
    proofs, checked, on_map = [], [], []
    panel = panels.Follow(lesson)

    def shape_at(step):
        return next(SHAPE_AFTER[one] for one in reversed(order[: order.index(step) + 1]) if one in SHAPE_AFTER)

    def seen(step, crate):
        """What the site shows for the step is what Blender has now."""
        panel.seen(step)
        shape = shape_at(step)
        if steps[step]["model"] != shape:
            common.fail(f"step {step} shows {steps[step]['model']}, and the crate is at {shape}")
        mode = tuple(bpy.context.scene.tool_settings.mesh_select_mode)
        said = {"vertex": (True, False, False), "edge": (False, True, False), "face": (False, False, True)}[steps[step]["selectMode"]]
        if mode != said:
            common.fail(f"step {step} is in {steps[step]['selectMode']} select, and Blender in {mode}")
        crate.update_from_editmode()
        mesh = crate.data.copy()
        selected = steps[step].get("select", [])
        parts = [name for name in selected if name in build["edgeGroups"]]
        if len(parts) == 1:
            common.assert_group_selected(build, parts[0], "crate", mesh)
        else:
            faces = sorted(CRATE_FACES[face.index] for face in mesh.polygons if face.select)
            if sorted(selected) != faces:
                common.fail(f"step {step} selects {selected}, and in Blender {faces} are selected")
        common.assert_seams(build, shape, mesh)
        common.assert_shape_matches(build, shape, mesh)
        if step == "s15":
            common.assert_shape_matches(build, "flat", floor_mesh(uvs_of(mesh)))
        if common.assert_uv(build, steps[step], crate, f"step {step}"):
            on_map.append(step)
        checked.append(step)

    crate = follow_steps(seen)
    common.assert_uv(build, steps["s30"], crate, "step s30")
    for step in lesson["steps"]:
        if step["model"] != shape_at_or_first(shape_at, step["id"], order):
            common.fail(f"step {step['id']} shows {step['model']}")
    _crate, barrel = build_starter()
    proofs.append(f"shape barrel equals Blender's: {common.assert_shape_matches(build, 'barrel', barrel.data)} faces")
    proofs.append(f"shape, seams, select mode and selection are Blender's after steps {', '.join(checked)}")
    proofs.append("flat is the UV map that Unwrap made")
    proofs.append(f"the UV Editor has the map, the selection and the picture of Blender's after steps {', '.join(on_map)}, s30")
    proofs.append(panel.done())
    proofs.append(f"two exports of {path.name} are the same {len(written)} bytes")
    return build, proofs


def shape_at_or_first(shape_at, step, order):
    return shape_at(step) if order.index(step) >= order.index("s4") else "crate"


# The exercise.


def rim(high):
    """An edge of the barrel's upper or lower rim, at the side seen from the front."""
    level = RINGS[-1][1] if high else 0.0
    return lambda a, b: abs(a.z - level) < 0.01 and abs(b.z - level) < 0.01


def side_line(turn=0):
    """An upright line of the barrel, by the number of its side. The piece in the middle."""
    x, y = math.cos(math.tau * turn / SIDES), math.sin(math.tau * turn / SIDES)

    def wanted(a, b):
        return b.z - a.z > 0.01 and a.z > 0.2 and b.z < 0.8 and abs(a.x - 0.36 * x) < 0.01 and abs(a.y - 0.36 * y) < 0.01

    return wanted


def cut(barrel, *lines):
    """Alt + Click each line and mark it as a seam."""
    edit(barrel, "EDGE")
    for line in lines:
        alt_click(barrel, line)
        mark_seam()


GOOD = (rim(True), rim(False), side_line(3))


def lay_flat(barrel, method="ANGLE_BASED"):
    edit(barrel)
    press_a()
    done = unwrap(method)
    leave()
    return done


def make_barrel(*lines, method="ANGLE_BASED"):
    """The starter with the barrel cut along these lines and unwrapped. Hint 3 without any lines given."""
    _crate, barrel = build_starter()
    cut(barrel, *(lines or GOOD))
    lay_flat(barrel, method)
    return barrel


def redo(barrel):
    """What the hints say: mark both rims and one upright line, press A and unwrap."""
    cut(barrel, *GOOD)
    lay_flat(barrel)


def move_map(barrel, change, faces=None):
    layer = barrel.data.uv_layers.active.data
    for face in barrel.data.polygons:
        if faces is None or face.index in faces:
            for loop in face.loop_indices:
                layer[loop].uv = change(Vector(layer[loop].uv))


def project(barrel, operator, **options):
    edit(barrel)
    press_a()
    with in_viewport():
        getattr(bpy.ops.uv, operator)(**options)
    leave()


def passes(lesson, what):
    passed, total = common.summarize(common.assert_checks(lesson, expect_failed=[]))
    return f"{what}: {passed}/{total} checks pass"


def fails(lesson, what, *also, **details):
    """The scene must fail exactly these checks: `also` by name only, `details` with the message."""
    results = common.run_checks(bpy.context, lesson)
    found = {result["rule"]: result["detail"] for result in results if not result["ok"]}
    if set(found) != {*also, *details} or any(found[rule] != detail for rule, detail in details.items()):
        common.fail(f"{what} says\n  {found}\nexpected\n  {also} {details}")
    if not all(result["hint"] for result in results if not result["ok"]):
        common.fail(f"{what} fails a check without a hint")
    return f"{what}: fails " + "; ".join(f"{rule}: {detail}" for rule, detail in found.items())


def prove_correct(lesson):
    proofs = []
    for method, name in METHODS.items():
        make_barrel(method=method)
        proofs.append(passes(lesson, f"barrel as in the last hint, {name}"))
    make_barrel(*GOOD, side_line(9))
    proofs.append(passes(lesson, "with a second upright seam"))
    _crate, barrel = build_starter()
    edit(barrel, "EDGE")
    alt_click(barrel, rim(True))
    alt_click(barrel, rim(False), add=True)
    alt_click(barrel, side_line(6), add=True)
    mark_seam()
    lay_flat(barrel)
    proofs.append(passes(lesson, "all three lines selected first and marked at once"))
    barrel = make_barrel()
    project(barrel, "pack_islands", margin=0.03)
    proofs.append(passes(lesson, "packed again with a wider margin"))
    turned = Matrix.Rotation(0.5, 2)
    move_map(barrel, lambda uv: turned @ (uv - Vector((0.5, 0.5))) * 0.7 + Vector((0.5, 0.5)))
    proofs.append(passes(lesson, "with the pieces turned and made smaller"))
    barrel = make_barrel()
    with bpy.context.temp_override(object=barrel, active_object=barrel):
        bpy.ops.mesh.uv_texture_add()
    proofs.append(passes(lesson, "with a second UV map, a copy of the first"))
    barrel = make_barrel()
    barrel.location, barrel.rotation_euler, barrel.scale = (2, 0, 1), (0.4, 0.2, 1), (2, 2, 2)
    bpy.context.view_layer.update()
    proofs.append(passes(lesson, "moved, turned and scaled evenly"))
    edit(barrel)
    proofs.append(passes(lesson, "still in Edit Mode"))
    leave()
    return proofs


def prove_wrong(lesson):
    """Each wrong result fails, and the hints that come with it, followed word for word, make it pass."""
    proofs = []

    def bad(what, *also, **details):
        proofs.append(fails(lesson, what, *also, **details))

    def mended(what, barrel, fix=redo):
        fix(barrel)
        proofs.append(passes(lesson, f"  then {what}"))

    seams_again = "both rims and an upright line marked, A and Unwrap"

    crate = follow_steps()
    bpy.data.objects["Barrel"].name = "Old"
    crate.name = "Barrel"
    bad("the crate of the steps, named Barrel", corners_in_place="Some corners of the model are missing or not in their place")

    _crate, barrel = build_starter()
    bad("barrel as it comes", uv_map=NO_MAP, **dict.fromkeys(CHECKS, NO_MAP))
    mended(seams_again, barrel)

    _crate, barrel = build_starter()
    cut(barrel, *GOOD)
    leave()
    bad("seams marked and never unwrapped", uv_map=NO_MAP, **dict.fromkeys(CHECKS, NO_MAP))
    mended("A and Unwrap", barrel, lay_flat)

    _crate, barrel = build_starter()
    lay_flat(barrel)
    bad("unwrapped without a seam", uv_seams=NO_SEAMS)
    mended(seams_again, barrel)

    _crate, barrel = build_starter()
    lay_flat(barrel)
    cut(barrel, *GOOD)
    leave()
    bad("seams marked after Unwrap", uv_seams=NOT_FOLLOWED)
    mended("A and Unwrap", barrel, lay_flat)

    barrel = make_barrel(rim(True), rim(False))
    bad("no upright seam", "uv_stretch")
    mended("an upright line marked, A and Unwrap", barrel, lambda obj: (cut(obj, side_line(3)), lay_flat(obj)))

    barrel = make_barrel(side_line(3))
    bad("only the upright seam", "uv_stretch", "uv_no_overlap")
    mended(seams_again, barrel)

    barrel = make_barrel(rim(True), side_line(3))
    bad("the bottom not cut off", "uv_stretch")
    mended(seams_again, barrel)

    for operator in ("smart_project", "cube_project", "lightmap_pack"):
        _crate, barrel = build_starter()
        project(barrel, operator)
        # What else is wrong with a map that was made without a look at the barrel's shape.
        extra = {"smart_project": ("uv_stretch",), "cube_project": ("uv_no_overlap",)}.get(operator, ())
        bad(f"{operator} instead of seams", *extra, uv_seams=NO_SEAMS)
        mended(seams_again, barrel)
        project(barrel, operator)
        bad(f"  and {operator} after that", *extra, uv_seams=NOT_FOLLOWED)
        mended("A and Unwrap", barrel, lay_flat)

    _crate, barrel = build_starter()
    edit(barrel, "EDGE")
    press_a()
    mark_seam()
    lay_flat(barrel)
    bad("every edge marked", uv_seams="The seams cut the model into 38 pieces, needs 6 or fewer")

    def clear_and_redo(obj):
        edit(obj)
        press_a()
        mark_seam(clear=True)
        redo(obj)

    mended("A, Clear Seam, then " + seams_again, barrel, clear_and_redo)

    _crate, barrel = build_starter()
    cut(barrel, *GOOD)
    edit(barrel, "FACE")
    click_faces(barrel, lambda face: face.index < 36 and face.calc_center_median().y < 0)
    unwrap()
    leave()
    bad("only the front half selected", "uv_seams", uv_area="20 of 38 faces have no room in the UV map")
    mended("A and Unwrap", barrel, lay_flat)

    _crate, barrel = build_starter()
    cut(barrel, *GOOD)
    edit(barrel, "FACE")
    for part in (lambda face: face.index < 36, lambda face: face.index == 36, lambda face: face.index == 37):
        click_faces(barrel, part)
        unwrap()
    leave()
    bad("each piece unwrapped on its own", uv_no_overlap=OVERLAP)
    mended("A and Unwrap", barrel, lay_flat)

    changes = (
        ("the map scaled to a dot", lambda uv: uv * 0.05, None, {"uv_area": "The pieces cover less than 1% of the square, so a picture on the model would be a blur"}),
        ("every corner in one place", lambda uv: Vector((0, 0)), None, {"uv_area": "All faces lie on one point or one line in the UV map", "uv_seams": NOT_FOLLOWED}),
        ("the map moved out of the square", lambda uv: uv + Vector((0.4, 0)), None, {"uv_inside": OUTSIDE}),
        ("the map squeezed flat", lambda uv: Vector((uv.x, uv.y * 0.4)), None, {"uv_stretch": "A picture would be stretched on 38 of 38 faces"}),
    )
    for what, change, faces, details in changes:
        barrel = make_barrel()
        move_map(barrel, change, faces)
        bad(what, **details)
        mended("A and Unwrap", barrel, lay_flat)

    barrel = make_barrel()
    places = uvs_of(barrel.data)
    side, end = (sum(places[face], Vector((0, 0))) / len(places[face]) for face in (14, 36))
    move_map(barrel, lambda uv: side + (uv - end) * 0.3, (36,))
    bad("a round end moved onto the side", uv_no_overlap=OVERLAP)
    mended("A and Unwrap", barrel, lay_flat)

    _crate, barrel = build_starter()
    barrel.scale = (1, 1, 2.5)
    bpy.context.view_layer.update()
    redo(barrel)
    bad("barrel scaled in Object Mode", uv_stretch=SCALED)

    def apply_scale(obj):
        click(obj)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        lay_flat(obj)

    mended("Ctrl + A > Scale, then A and Unwrap", barrel, apply_scale)

    common.reset_scene()
    bpy.ops.mesh.primitive_cylinder_add(vertices=SIDES)
    bpy.context.object.name = "Barrel"
    bad("a new cylinder, which has a UV map", uv_seams=NO_SEAMS, corners_in_place="Some corners of the model are missing or not in their place")
    return proofs


# What the lesson says about Blender.


def expect(what, found, wanted):
    if found != wanted:
        common.fail(f"{what}: found {found}, expected {wanted}")
    return f"{what}: {found}"


def prove_facts():
    facts = []
    scripts = Path(bpy.utils.resource_path("LOCAL")) / "scripts"

    # The keys, from the keymap that this Blender builds.
    keymap = bpy.utils.execfile(str(scripts / "presets/keyconfig/keymap_data/blender_default.py"))
    items = {name: data["items"] for name, _where, data in keymap.generate_keymaps(keymap.Params(select_mouse="LEFT"))}

    def on_key(where, key, value=None, **held):
        """What a key starts: the names of the menus and operators."""
        found = []
        for name, event, options in (item[:3] for item in items[where]):
            pressed = {part: on for part, on in event.items() if part not in ("type", "value", "repeat") and on}
            if event["type"] == key and pressed == held and (value is None or event["value"] == value):
                found.append(dict((options or {}).get("properties", ())).get("name", name))
        return found

    facts += [
        expect("U in Edit Mode", on_key("Mesh", "U"), ["VIEW3D_MT_uv_map"]),
        expect("U in the UV Editor", on_key("UV Editor", "U"), ["IMAGE_MT_uvs_unwrap"]),
        expect("U in Object Mode", on_key("Object Mode", "U"), []),
        expect("U in the Properties editor", on_key("Property Editor", "U"), []),
        expect("Ctrl + E in Edit Mode", on_key("Mesh", "E", ctrl=True), ["VIEW3D_MT_edit_mesh_edges"]),
        expect("Ctrl + Alt + Click in Edit Mode", on_key("Mesh", "LEFTMOUSE", ctrl=True, alt=True), ["mesh.edgering_select"]),
        expect("Home in the UV Editor", on_key("Image", "HOME"), ["image.view_all"]),
        expect("Ctrl + Numpad 7", on_key("3D View", "NUMPAD_7", ctrl=True), ["view3d.view_axis"]),
        expect("Z in the viewport", on_key("3D View", "Z"), ["VIEW3D_MT_shading_pie"]),
    ]

    # The menus, by drawing them.
    class Row:
        """What a menu gets for a row, to set the options of the operator on."""

        def __init__(self, **shown):
            self.__dict__.update(shown)

        def __getattr__(self, name):
            if name.startswith("__"):
                raise AttributeError(name)
            return self.__dict__.setdefault(name, Row())

    class Recorder:
        def __init__(self):
            self.rows = []

        def operator(self, name, text=None, **_rest):
            kind = eval(f"bpy.ops.{name}").get_rna_type()
            row = Row(operator=name, text=text or kind.name)
            self.rows.append(row)
            return row

        def menu_contents(self, name):
            menu = getattr(bpy.types, name)
            menu.draw(type("Menu", (), {"layout": self, "bl_label": menu.bl_label})(), bpy.context)

        def __getattr__(self, _name):
            return lambda *_args, **_options: None

    def rows(menu):
        layout = Recorder()
        layout.menu_contents(menu)
        return layout.rows

    uv_menu, edge_menu, left_menu = rows("VIEW3D_MT_uv_map"), rows("VIEW3D_MT_edit_mesh_edges"), rows("IMAGE_MT_uvs_unwrap")
    first = [(row.text, row.method) for row in uv_menu[:3]]
    facts.append(expect("the first rows of the U menu", first, [(text, method) for method, text in METHODS.items()]))
    expect("the first rows of U in the UV Editor", [row.text for row in left_menu[:3]], list(METHODS.values()))
    expect("Smart UV Project is in both", [any(row.text == "Smart UV Project..." for row in menu) for menu in (uv_menu, left_menu)], [True, True])
    seams = [(row.text, row.clear) for row in edge_menu if row.operator == "mesh.mark_seam"]
    facts.append(expect("Ctrl + E has", seams, [("Mark Seam", False), ("Clear Seam", True)]))
    expect("the U menu has them too", [row.text for row in uv_menu if row.operator == "mesh.mark_seam"], ["Mark Seam", "Clear Seam"])
    expect("the names of the menus", [getattr(bpy.types, name).bl_label for name in ("VIEW3D_MT_uv_map", "VIEW3D_MT_edit_mesh_edges", "IMAGE_MT_uvs_unwrap")], ["UV Mapping", "Edge", "Unwrap"])
    expect("the stretch overlay", bpy.types.IMAGE_PT_overlay_uv_stretch.bl_label, "UV Stretch")
    expect("it is in the panel", bpy.types.IMAGE_PT_overlay_uv_stretch.bl_parent_id, "IMAGE_PT_overlay")
    expect("that panel", bpy.types.IMAGE_PT_overlay.bl_label, "Overlays")

    new_image = bpy.ops.image.new.get_rna_type().properties["generated_type"]
    facts.append(expect(new_image.name, [item.name for item in new_image.enum_items], ["Blank", "UV Grid", "Color Grid"]))

    # The file that Blender starts with.
    bpy.ops.wm.read_factory_settings()
    workspace = bpy.data.workspaces["UV Editing"]
    areas = {area.ui_type: area for area in workspace.screens[0].areas}
    facts.append(expect("the areas of UV Editing", sorted(areas), ["OUTLINER", "PROPERTIES", "UV", "VIEW_3D"]))
    expect("UV Editing goes with", workspace.object_mode, "EDIT")
    expect("Layout goes with", bpy.data.workspaces["Layout"].object_mode, "OBJECT")
    left, right = areas["UV"], areas["VIEW_3D"]
    expect("the UV Editor is left of the viewport", left.x + left.width <= right.x, True)
    expect("the shading there", right.spaces.active.shading.type, "SOLID")
    expect("the stretch overlay at first", (left.spaces.active.uv_editor.show_stretch, left.spaces.active.uv_editor.display_stretch_type), (False, "ANGLE"))
    expect("both halves show the same selection", bpy.context.scene.tool_settings.use_uv_select_sync, True)
    expect("the first select mode", tuple(bpy.context.scene.tool_settings.mesh_select_mode), (True, False, False))
    cube = bpy.data.objects["Cube"]
    facts.append(expect("the gray cube of a new file has the UV map", [layer.name for layer in cube.data.uv_layers], ["UVMap"]))
    # Without that, the UV Editor would have only the faces that are selected. Select All in it shows which it has.
    edit(cube, "FACE")
    reached = {}
    region = next(region for region in left.regions if region.type == "WINDOW")
    with bpy.context.temp_override(screen=workspace.screens[0], area=left, region=region):
        for sync in (False, True):
            bpy.context.scene.tool_settings.use_uv_select_sync = sync
            press_a()
            bpy.ops.uv.select_all(action="DESELECT")
            click_faces(cube, lambda face: face.calc_center_median().z > 0.9)
            bpy.ops.uv.select_all(action="SELECT")
            faces = bmesh.from_edit_mesh(cube.data).faces
            reached[sync] = sum(face.select if sync else all(loop.uv_select_vert for loop in face.loops) for face in faces)
    leave()
    facts.append(expect("faces in the UV Editor with the top selected, without and with UV Sync Selection", reached, {False: 1, True: 6}))
    seam = [round(value * 255) for value in bpy.context.preferences.themes[0].view_3d.seam]
    facts.append(expect("the colour of a seam", "#" + "".join(f"{value:02x}" for value in seam), "#db2512"))

    # What the learner sees from below, and what brings the barrel of the last hint closer.
    crate, barrel = build_starter()
    edit(barrel)
    with in_viewport():
        view = bpy.context.region_data
        bpy.ops.view3d.view_axis(type="BOTTOM")
        right, up = (tuple(round(value) for value in view.view_rotation @ Vector(way)) for way in ((1, 0, 0), (0, 1, 0)))
        facts.append(expect("in the Bottom view, right and up are", (right, up), ((1, 0, 0), (0, -1, 0))))
        before = view.view_distance
        press_a()
        bpy.ops.view3d.view_selected()
        facts.append(expect("A and Frame Selected bring the barrel closer", view.view_distance < before / 4, True))
    leave()

    # What Unwrap does and does not do.
    crate, barrel = build_starter()
    expect("Unwrap in Object Mode", bpy.ops.uv.unwrap.poll(), False)
    edit(crate, "FACE")
    with in_viewport():
        bpy.ops.mesh.select_all(action="DESELECT")
    facts.append(expect("Unwrap with nothing selected", (unwrap(), len(crate.data.uv_layers)), ({"CANCELLED"}, 0)))
    leave()

    crate, _barrel = build_starter()
    edit(crate, "EDGE")
    ctrl_alt_click(crate, upright)
    mark_seam()
    select_three(crate)
    mark_seam()
    lay_flat(crate)
    facts.append(expect("faces in each piece of the crate with seven seams", pieces_of(crate), [6]))
    crate = follow_steps()
    pieces = pieces_of(crate)
    facts.append(expect("faces in each piece of the crate at the end", pieces, [1, 5]))

    # The test picture, as the New button of the Image Texture makes it.
    bpy.ops.image.new(name="Test", generated_type="COLOR_GRID")
    facts.append(expect("the test picture", (bpy.data.images["Test"].generated_type, tuple(bpy.data.images["Test"].size)), ("COLOR_GRID", (1024, 1024))))

    # A line that does not go all the way around leaves the piece whole.
    _crate, barrel = build_starter()
    cut(barrel, *GOOD)
    edit(barrel, "EDGE")
    click_edges(barrel, rim(True))
    mark_seam(clear=True)
    lay_flat(barrel)
    facts.append(expect("pieces when one edge of the upper rim is no seam", pieces_of(barrel), [1, 37]))
    facts.append(gray_in_solid_view("Layout", follow_steps().active_material))
    return facts


def pieces_of(obj):
    """How many faces each piece of the UV map has."""
    from blearn import rules

    bm = bmesh.new()
    bm.from_mesh(obj.data)
    layer = bm.loops.layers.uv.active
    uvs = {face: [loop[layer].uv.copy() for loop in face.loops] for face in bm.faces}
    found = sorted(len(piece) for piece in rules._uv_pieces(bm, rules._joined_edges(bm, uvs)))
    bm.free()
    return found


def check_hotspots(lesson, build):
    """The numbers must lie on every shape they are for, also on the ones that are laid flat."""
    counts = {}
    for name in sorted(common.lesson_models(lesson)):
        flat = build["shapes"][name]
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata([flat[start : start + 3] for start in range(0, len(flat), 3)], [], build["faces"][: len(CRATE_FACES)])
        mesh.update()
        obj = bpy.data.objects.new(name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        bpy.context.view_layer.update()
        counts[name] = common.assert_hotspots_on_surface(lesson, name, obj, 0.01)
    return counts


def main():
    lesson = common.load_lesson(LESSON_ID)
    starter = ASSETS / lesson["starter"]
    old_starter = starter.read_bytes() if starter.exists() else None
    ASSETS.mkdir(parents=True, exist_ok=True)
    # Old exports would hide a file this script no longer writes.
    for old in ASSETS.glob("*"):
        old.unlink()

    common.save_starter(starter, build_starter())
    kept_starter = common.keep_if_same(starter, old_starter)
    build_file = ASSETS / "build.json"
    build, proofs = export_shapes(build_file, lesson)
    proofs += [*prove_correct(lesson), *prove_wrong(lesson), *prove_facts()]
    common.reset_scene()
    on_surface = check_hotspots(lesson, build)

    print(f"\nLesson {LESSON_ID}")
    for proof in proofs:
        print(f"  {proof}")
    for model, count in on_surface.items():
        print(f"  hotspots on the surface of {model}: {count}")
    print(f"  {'kept' if kept_starter else 'wrote'} {starter.name}: {starter.stat().st_size} bytes")
    print(f"  wrote {build_file.name}: {build_file.stat().st_size} bytes")


main()
