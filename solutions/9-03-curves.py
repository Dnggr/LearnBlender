"""Bends the iron bracket of lesson 9-03 as the steps do, hangs the rope of the exercise, proves the checks and writes the shapes.

Run it with `node scripts/run-blender.mjs solutions/9-03-curves.py`, then `npm run sync`.

The site draws meshes. So a curve without thickness is a tube of 1.5 mm there, around the line that Blender draws. Its
points and handles are a cage: thin triangles that show only as lines and dots. See "Curves for 9-03" in ARCHITECTURE.md.
"""

import math
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))

import animating  # noqa: E402
import common  # noqa: E402
import facts  # noqa: E402
import panels  # noqa: E402
import studio  # noqa: E402

LESSON_ID = "9-03-curves"
PAINTS = {
    "Stone": {"color": "#8C8A84"},
    "Iron": {"color": "#3C3F45", "roughness": 0.5},
    "Wood": {"color": "#7A5230"},
    "Embers": {"color": "#D9481C"},
    "Rope": {"color": "#B49A6C"},
}
LINE = {"color": "#101010", "roughness": 1}
LINE_RADIUS = 0.0015


# The starter


def painted(name: str, parts: list):
    """An object from boxes and stacks of rings, each with the name of its paint."""
    bm = bmesh.new()
    slots = list(dict.fromkeys(paint for paint, _build in parts))
    for paint, build in parts:
        before = set(bm.faces)
        build(bm)
        for face in set(bm.faces) - before:
            face.material_index = slots.index(paint)
    mesh = bpy.data.meshes.new(name)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    for paint in slots:
        found = bpy.data.materials.get(paint)
        mesh.materials.append(found or studio._material(paint, PAINTS[paint]["color"], PAINTS[paint].get("roughness", 0.8)))
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def stack(rings, sides=6):
    return lambda bm: animating.rings(bm, rings, sides)


def block(low, high):
    return lambda bm: animating.box(bm, low, high)


def hook(name: str, x: float, way: int):
    """A bar out of the post at `x` that turns up at its end, where the rope is tied."""
    tip = sorted((x + 0.1 * way, x + 0.13 * way))
    bar = sorted((x - 0.02 * way, x + 0.1 * way))
    return painted(name, [("Iron", block((bar[0], -0.015, 1.52), (bar[1], 0.015, 1.55))), ("Iron", block((tip[0], -0.015, 1.52), (tip[1], 0.015, 1.65)))])


def add_starter() -> list:
    """A piece of wall with an iron plate, a torch that hangs in the air, and two posts for the exercise."""
    wall = painted("Wall", [("Stone", block((-0.3, -0.5, 0), (-0.01, 0.5, 2))), ("Iron", block((-0.05, -0.05, 1.1), (0, 0.05, 1.45)))])
    torch = painted(
        "Torch",
        [
            ("Wood", stack(((0.02, 1.35), (0.024, 1.64)))),
            ("Iron", stack(((0.02, 1.3), (0.034, 1.33), (0.034, 1.4)))),
            ("Embers", stack(((0.035, 1.62), (0.055, 1.7), (0, 1.84)))),
        ],
    )
    for vert in torch.data.vertices:
        vert.co.x += 0.3
    posts = painted("Posts", [("Wood", block((1.2, -0.1, 0), (1.4, 0.1, 1.9))), ("Wood", block((4.6, -0.1, 0), (4.8, 0.1, 1.9)))])
    found = [wall, torch, posts, hook("Left Hook", 1.4, 1), hook("Right Hook", 4.6, -1)]
    bpy.context.view_layer.update()
    return found


def make_starter():
    common.reset_scene()
    return add_starter()


# The steps, with the operators of the keys and the numbers that the text names


def bracket():
    return bpy.context.view_layer.objects.active


def points(obj=None) -> list:
    return (obj or bracket()).data.splines[0].bezier_points


def click(number: int | None, handle: str | None = None):
    """A click on a point of the curve or on the end of a handle, or beside everything. Only what was hit is selected."""
    for index, point in enumerate(points()):
        for part in ("control_point", "left_handle", "right_handle"):
            setattr(point, f"select_{part}", index == number and part == (handle or "control_point"))


def move(axis: str, by: float):
    way = [by if letter == axis else 0 for letter in "XYZ"]
    bpy.ops.transform.translate(value=way, constraint_axis=[letter == axis for letter in "XYZ"])


def added():
    bpy.ops.curve.primitive_bezier_curve_add()


def placed(radius=0.1, place=(0.1, 0, 1.3)):
    """The values in the panel Add Bezier. Blender undoes the step and does it again with them."""
    bpy.data.objects.remove(bracket())
    bpy.ops.curve.primitive_bezier_curve_add(radius=radius, location=place, rotation=(math.radians(90), 0, 0))


def opened():
    bpy.ops.object.mode_set(mode="EDIT")


def down():
    click(1)
    move("Z", -0.1)


def level():
    click(0)
    click(0, "right_handle")
    move("Z", -0.05)


def grown():
    click(1)
    bpy.ops.curve.extrude_move(TRANSFORM_OT_translate={"value": (0.1, 0, 0), "constraint_axis": (True, False, False)})


def turned_and_short():
    with facts.in_viewport():
        bpy.ops.transform.rotate(value=math.radians(90), orient_axis="Y")
        bpy.ops.transform.resize(value=(0.5, 0.5, 0.5))


def handle_type(kind: str):
    click(1)
    bpy.ops.curve.handle_type_set(type=kind)


def fewer_pieces():
    bpy.ops.object.mode_set(mode="OBJECT")
    bracket().data.resolution_u = 6


def thick():
    data = bracket().data
    data.bevel_depth, data.bevel_resolution, data.use_fill_caps = 0.01, 1, True


def iron():
    bracket().data.materials.append(bpy.data.materials["Iron"])


def converted():
    bpy.ops.object.convert(target="MESH")


# Each step: what is done, the shape it leaves, and whose handles Blender then draws: those of the points with something selected.
WALK = (
    ("s3", added, "added"),
    ("s4", placed, "placed"),
    ("s5", opened, "opened"),
    ("s6", lambda: click(None), "placed"),
    ("s7", down, "down"),
    ("s8", level, "level"),
    ("s9", lambda: move("X", 0.05), "long"),
    ("s10", grown, "grown"),
    ("s11", lambda: move("Z", 0.1), "up"),
    ("s12", turned_and_short, "short"),
    ("s13", lambda: handle_type("VECTOR"), "corner"),
    ("s14", lambda: handle_type("AUTOMATIC"), "auto"),
    ("s15", fewer_pieces, "line"),
    ("s16", thick, "thick"),
    ("s18", iron, "iron"),
    ("s19", converted, "mesh"),
    ("s20", opened, "mesh"),
    ("s21", lambda: (bpy.ops.object.mode_set(mode="OBJECT"), setattr(bracket(), "name", "Bracket")), "mesh"),
)


def walk(until: str | None = None, after=lambda _step, _shape: None):
    """The starter file and the steps on it, one after another."""
    make_starter()
    for step, do, shape in WALK:
        do()
        bpy.context.view_layer.update()
        after(step, shape)
        if step == until:
            break


def rope(sag=0.75, depth=0.02, pieces=8, round_=1, caps=True, radius=1.5, x=3.0, kind=None, name="Rope"):
    """The rope of the exercise, on the starter: a curve between the hooks whose two inner handles hang down."""
    make_starter()
    added()
    placed(radius, (x, 0, 1.6))
    obj = bracket()
    obj.name = name
    opened()
    left, right = points()[0].co, points()[1].co
    click(0, "right_handle")
    move("Z", -(sag + 0.5 * radius))
    click(1, "left_handle")
    move("Z", -sag)
    move("X", 0.5 * radius)
    assert left.x < right.x
    if kind:
        bpy.ops.curve.select_all(action="SELECT")
        bpy.ops.curve.handle_type_set(type=kind)
    bpy.ops.object.mode_set(mode="OBJECT")
    data = obj.data
    data.resolution_u, data.bevel_depth, data.bevel_resolution, data.use_fill_caps = pieces, depth, round_, caps
    bpy.context.view_layer.update()
    return obj


# The shapes for the site

RINGS, SIDES = 25, 6
POINTS = 3
STATIC = {
    "Wall": ("stone", "plate"),
    "Torch": ("torch_wood", "torch_iron", "torch_fire"),
    "Posts": ("posts",),
    "Left Hook": ("left_hook",),
    "Right Hook": ("right_hook",),
}
OBJECTS = {"wall": ["stone", "plate"], "torch": ["torch_wood", "torch_iron", "torch_fire"], "posts": ["posts"], "left_hook": ["left_hook"], "right_hook": ["right_hook"], "bracket": ["tube", "handles"]}
NAMES = {"wall": "Wall", "torch": "Torch", "posts": "Posts", "left_hook": "Left Hook", "right_hook": "Right Hook"}
LOOKS = {"stone": "Stone", "plate": "Iron", "torch_wood": "Wood", "torch_iron": "Iron", "torch_fire": "Embers", "posts": "Wood", "left_hook": "Iron", "right_hook": "Iron"}
# The posts are far away from the wall. The picture leaves them out while the learner bends the bracket.
WIDE = ("start", "added", "rope")


def solid_of(obj) -> tuple[list, list]:
    """The points in the world and the faces of what Blender shows of an object."""
    shown = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = shown.to_mesh()
    found = [obj.matrix_world @ vert.co for vert in mesh.vertices], [tuple(face.vertices) for face in mesh.polygons]
    shown.to_mesh_clear()
    return found


def rings_of(obj) -> list[list]:
    """The rings of the tube around a curve, from its start to its end. One without thickness gets a very thin one, for this moment."""
    data = obj.data
    before = data.bevel_depth, data.bevel_resolution, data.use_fill_caps
    line = [tuple(point) for point in solid_of(obj)[0]] if not data.bevel_depth else None
    data.bevel_depth, data.bevel_resolution, data.use_fill_caps = data.bevel_depth or LINE_RADIUS, 1, False
    bpy.context.view_layer.update()
    corners, _faces = solid_of(obj)
    data.bevel_depth, data.bevel_resolution, data.use_fill_caps = before
    bpy.context.view_layer.update()
    rings = [corners[start : start + SIDES] for start in range(0, len(corners), SIDES)]
    if line:
        # The middle of each ring must be the line that Blender draws.
        off = max((sum(ring, Vector()) / SIDES - Vector(point)).length for ring, point in zip(rings, line, strict=True))
        if off > 2e-4:
            common.fail(f"the thin tube is {off} m beside the curve")
    return rings


def tube_places(rings: list, grows: bool) -> list:
    """The rings in the RINGS of the build. A ring that Blender does not have lies on one that it has."""
    last = len(rings) - 1
    chosen = [rings[min(i, last) if grows else round(i * last / (RINGS - 1))] for i in range(RINGS)]
    return [tuple(point) for ring in (*chosen, rings[0], rings[-1]) for point in ring]


def cage_places(obj) -> list:
    """The points and handles that Blender draws in Edit Mode, each as three points in nearly one place.

    A face without area is not drawn, so each has a width of 0.3 mm. A handle shows only while its point or one of its ends is selected.
    """
    found = []
    curve = list(points(obj))
    for number in range(POINTS):
        point = curve[min(number, len(curve) - 1)]
        middle, *ends = (obj.matrix_world @ place for place in (point.co, point.handle_left, point.handle_right))
        shows = obj.mode == "EDIT" and (point.select_control_point or point.select_left_handle or point.select_right_handle)
        here = number < len(curve)
        found += [middle, middle + Vector((0.0003, 0, 0)) * here, middle + Vector((0, 0.0003, 0)) * here]
        for end in ends:
            found += [middle, end, end + Vector((0, 0.0003, 0))] if here and shows else [middle] * 3
    return [tuple(place) for place in found]


def static_places(shape: str) -> list:
    found = []
    for name in STATIC:
        obj = bpy.data.objects[name]
        shown = shape in WIDE or name in ("Wall", "Torch")
        found += [tuple(obj.matrix_world @ vert.co) if shown else (0.0, 0.0, 0.0) for vert in obj.data.vertices]
    return found


def prove_tube(shape: str, obj, placed: list) -> int:
    """The faces of the tube that have an area must be those that Blender shows of the object now. Blender cuts the flat ends into triangles, and the page has each as one face."""
    corners, faces = solid_of(obj)

    def key(place):
        return tuple(round(value, 4) + 0.0 for value in place)

    wanted, ends = set(), set()
    for face in faces:
        around = frozenset(key(corners[vertex]) for vertex in face)
        if len(face) == 4:
            wanted.add(around)
        else:
            ends |= around
    found = set()
    for face in tube_faces()[:-2]:
        around = frozenset(key(placed[vertex]) for vertex in face)
        if len(around) == 4:
            found.add(around)
        elif len(around) == 3:
            common.fail(f"a face of the tube in {shape} is folded to a triangle")
    if found != wanted:
        common.fail(f"the tube in {shape} has {len(found)} faces, and in Blender it has {len(wanted)}, {len(found & wanted)} of them the same")
    if ends != {key(placed[vertex]) for face in tube_faces()[-2:] for vertex in face}:
        common.fail(f"the ends of the tube in {shape} are not Blender's")
    return len(wanted)


def tube_faces() -> list:
    """The sides between the rings, and a face on each end."""
    sides = [(ring * SIDES + i, (ring + 1) * SIDES + i, (ring + 1) * SIDES + (i - 1) % SIDES, ring * SIDES + (i - 1) % SIDES) for ring in range(RINGS - 1) for i in range(SIDES)]
    first = RINGS * SIDES
    return [*sides, tuple(reversed(range(first, first + SIDES))), tuple(range(first + SIDES, first + 2 * SIDES))]


def export(path):
    shapes, proven = {}, []

    def tube_of(shape):
        obj = bracket()
        if obj.type == "MESH":
            return shapes["iron_tube"]
        data = obj.data
        rings = rings_of(obj)
        places = tube_places(rings, grows=len(data.splines[0].bezier_points) == 2 and data.resolution_u == 12)
        if data.bevel_depth:
            proven.append(f"{shape} {prove_tube(shape, obj, places)}")
        return places

    def take(_step, shape):
        if shape in shapes and shape != "mesh":
            return
        tube = tube_of(shape)
        if shape == "iron":
            shapes["iron_tube"] = tube
        if shape == "mesh":
            prove_tube(shape, bracket(), tube)
        cage = cage_places(bracket()) if bracket().type == "CURVE" else [(0.3, 0.0, 1.3)] * (9 * POINTS)
        shapes[shape] = static_places(shape) + tube + cage

    make_starter()
    size = len(static_places("start"))
    shapes["start"] = static_places("start") + [(0.0, 0.0, 0.0)] * ((RINGS + 2) * SIDES + 9 * POINTS)
    walk(after=take)
    del shapes["iron_tube"]
    obj = rope()
    tube = tube_places(rings_of(obj), grows=False)
    proven.append(f"rope {prove_tube('rope', obj, tube)}")
    shapes["rope"] = static_places("rope") + tube + [tuple(obj.matrix_world @ points(obj)[0].co)] * (9 * POINTS)

    make_starter()
    faces, groups, first = [], {}, 0
    for name, parts in STATIC.items():
        mesh = bpy.data.objects[name].data
        for face in mesh.polygons:
            groups.setdefault(parts[face.material_index], []).append(len(faces))
            faces.append(tuple(first + vertex for vertex in face.vertices))
        first += len(mesh.vertices)
    groups["tube"] = [len(faces) + number for number in range(len(tube_faces()))]
    faces += [tuple(first + vertex for vertex in face) for face in tube_faces()]
    first += (RINGS + 2) * SIDES
    groups["handles"] = [len(faces) + number for number in range(3 * POINTS)]
    faces += [(first + 3 * number, first + 3 * number + 1, first + 3 * number + 2) for number in range(3 * POINTS)]
    assert first - (RINGS + 2) * SIDES == size
    dots = {f"point_{number + 1}": [first + 9 * number + i for i in (0, 1, 2, 3, 6)] for number in range(POINTS)}
    dots["handle_1"] = [first + 7, first + 8]
    dots["all_points"] = [first + 9 * number + i for number in range(2) for i in range(9)]
    mesh = bpy.data.meshes.new("Curves")
    mesh.from_pydata(shapes["start"], [], faces)
    curves = [shape for shape in shapes if shape not in ("start", "mesh", "rope")]
    looks = {group: {"color": PAINTS[paint]["color"], "metallic": 0, "roughness": PAINTS[paint].get("roughness", 0.8)} for group, paint in LOOKS.items()}
    tubes = {"iron": "Iron", "mesh": "Iron", "rope": "Rope"}
    paints = {}
    for shape in shapes:
        coat = PAINTS[tubes[shape]] if shape in tubes else {} if shape in ("start", "thick") else LINE
        paints[shape] = {**looks, **({"tube": {"color": coat["color"], "metallic": 0, "roughness": coat.get("roughness", 0.8)}} if coat else {})}
    common.export_build(
        path, mesh, shapes, groups, vertex_groups=dots, objects=OBJECTS, paints=paints, apart=list(WIDE),
        by_modifier={shape: ["tube"] for shape in curves}, cage={shape: ["handles"] for shape in curves}, cage_in_front=True,
    )  # fmt: skip
    print("  the tube has Blender's faces in", ", ".join(proven))


# The proofs


def selected_points() -> list:
    """What the learner has selected in Edit Mode, by the names of the groups in the build."""
    obj = bpy.context.view_layer.objects.active
    if obj.type == "MESH":
        import bmesh as bm_

        return ["some"] if any(vert.select for vert in bm_.from_edit_mesh(obj.data).verts) else []
    picked = [(number, part) for number, point in enumerate(points(obj)) for part in ("select_control_point", "select_left_handle", "select_right_handle") if getattr(point, part)]
    if len(picked) == 3 * len(points(obj)):
        return ["all_points"]
    names = {"select_control_point": "point", "select_right_handle": "handle"}
    return [f"{names.get(part, part)}_{number + 1}" for number, part in picked]


def prove_steps(lesson) -> list:
    steps = {step["id"]: step for step in lesson["steps"]}
    shown = panels.Follow(lesson)
    lines = []

    def look(name, shape):
        step = steps[name]
        obj = bracket()
        # s12 and the like go on with what the step before selected.
        if step["model"] != shape:
            common.fail(f"step {name} shows {step['model']}, and the walk is at {shape}")
        if (obj.mode == "EDIT") != (step["mode"] == "edit"):
            common.fail(f"step {name} is in {step['mode']} mode, and Blender in {obj.mode}")
        if obj.mode == "EDIT":
            facts.expect(f"selected in step {name}", selected_points(), step["select"])
        else:
            common.assert_objects_selected(step, {**NAMES, "bracket": obj.name}, f"step {name}")
        if name in ("s15", "s16", "s18"):
            shown.seen(name)
        if obj.type == "CURVE":
            places = [[tuple(round(value, 3) + 0.0 for value in obj.matrix_world @ point.co) for point in points(obj)]]
            lines.append((name, places[0]))

    walk(after=look)
    found = dict(lines)
    text = {name: step["text"] for name, step in steps.items()}
    studio.listed(lesson, "s4", "Radius: 0.1", "Location: X 0.1 and Z 1.3", "Rotation: X 90")
    studio.listed(lesson, "s16", "Depth: 0.01", "Resolution: 1", "Fill Caps: click its box")
    for name, *words in (
        ("s7", "right point", "Press G, then Z, type -0.1"), ("s8", "left point", "Press G, then Z, type -0.05"), ("s9", "Press G, then X, type 0.05"),
        ("s10", "Press E", "Press X, type 0.1"), ("s11", "Press G, then Z, type 0.1"), ("s12", "Press R, type 90", "press S, type 0.5"),
        ("s13", "Press V", "Choose Vector"), ("s14", "Press V", "choose Automatic"), ("s15", "Resolution Preview U", "Type 6"),
    ):  # fmt: skip
        studio.said(text[name], *words)
    torch = [bpy.data.objects["Torch"].matrix_world @ vert.co for vert in bpy.data.objects["Torch"].data.vertices]
    low = min(torch, key=lambda place: place.z)
    return [
        facts.expect("the points after step 14", found["s14"], [(0.0, 0.0, 1.3), (0.2, 0.0, 1.2), (0.3, 0.0, 1.3)]),
        facts.expect("the lower end of the torch is at Z", round(low.z, 3), 1.3),
        shown.done(),
    ]


def triangles(obj) -> int:
    return sum(len(face) - 2 for face in solid_of(obj)[1])


def prove_checks(lesson):
    proofs = studio.Proofs(lesson)
    good, bad = proofs.good, proofs.bad
    obj = rope()
    count = triangles(obj)
    good(f"the rope of the hints, a curve with {count} triangles")
    facts.click(obj)
    converted()
    good("the same rope as a mesh")
    opened()
    good("the mesh in Edit Mode")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.remove_doubles()
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    good("with its points merged and all applied")
    rope(sag=0.3, depth=0.0151)
    good("a tight and thin rope")
    rope(sag=1.7, depth=0.0299, pieces=10, round_=0)
    good("a deep and thick rope with 4 sides")
    # Three points, the middle one pulled down, all handles Automatic.
    obj = rope()
    opened()
    bpy.ops.curve.select_all(action="SELECT")
    bpy.ops.curve.subdivide()
    bpy.ops.curve.handle_type_set(type="AUTOMATIC")
    click(1)
    move("Z", -0.2)
    good("three points with Automatic, still in Edit Mode")
    # A path, which is a curve of another kind, and a tube that was modeled as a mesh.
    rope()
    bpy.data.objects.remove(bpy.data.objects["Rope"])
    bpy.ops.curve.primitive_nurbs_path_add(location=(3, 0, 1.6))
    path = bracket()
    path.name = "Rope"
    for number, point in enumerate(path.data.splines[0].points):
        point.co = (-1.5 + 0.75 * number, 0, -0.9 if 0 < number < 4 else 0, 1)
    path.data.resolution_u, path.data.bevel_depth, path.data.bevel_resolution, path.data.use_fill_caps = 4, 0.025, 1, True
    good(f"a Path, {triangles(path)} triangles")

    walk()
    bad("the bracket of the steps", "There is an object named Rope", "Its scale is 1", "It touches both hooks", "It hangs down", "It is from 3 to 6 cm thick", "Both ends are closed", "It has 200", silent=("No object",))
    bracket().name = "Rope"
    bad("the bracket with the name Rope", "It touches both hooks", "It hangs down", "It is from 3 to 6 cm thick")
    rope(name="rope")
    bad("a rope with a small letter", "There is an object named Rope", "Its scale is 1", "It touches both hooks", "It hangs down", "It is from 3 to 6 cm thick", "Both ends are closed", "It has 200", silent=("No object",))
    rope(depth=0.01)
    bad("too thin", "It is from 3 to 6 cm thick")
    rope(depth=0.05)
    bad("too thick", "It is from 3 to 6 cm thick")
    rope(depth=0)
    bad("only a line", "It is from 3 to 6 cm thick", "Both ends are closed")
    rope(caps=False)
    bad("without Fill Caps", "Both ends are closed")
    obj = rope(pieces=12, round_=4)
    bad(f"Blender's own numbers, {triangles(obj)} triangles", "It has 200")
    rope(sag=0.1)
    bad("nearly straight", "It hangs down")
    obj = rope(sag=0.75, kind="VECTOR")
    bad("a straight rope", "It hangs down")
    obj = rope()
    opened()
    bpy.ops.curve.select_all(action="SELECT")
    bpy.ops.curve.subdivide()
    bpy.ops.curve.handle_type_set(type="VECTOR")
    bpy.ops.object.mode_set(mode="OBJECT")
    bad("two straight lines with a corner", "It hangs down")
    rope(radius=1.4)
    bad("too short", "It touches both hooks")
    obj = rope()
    obj.location.y = -0.2
    bad("in front of the hooks", "It touches both hooks")
    obj = rope(radius=1.5 / 1.2, sag=0.75 / 1.2, depth=0.02 / 1.2)
    obj.scale = (1.2, 1.2, 1.2)
    bad("resized in Object Mode", "Its scale is 1")
    rope(sag=2.4)
    bad("through the ground", "It hangs down")
    return proofs


def prove_facts(lesson):
    keys = facts.Keys()
    text = {step["id"]: step["text"] for step in lesson["steps"]}
    walk("s16")
    light = triangles(bracket())
    data = bracket().data
    data.resolution_u, data.bevel_resolution = 12, 4
    bpy.context.view_layer.update()
    heavy = triangles(bracket())
    studio.said(text["s17"], "6 sides", f"{light} triangles", f"it would have {heavy}")
    walk("s5")
    # The menu has the row for the handles from the operator itself.
    menus = "Extrude Curve and Move" in facts.menu_rows("VIEW3D_MT_edit_curve_ctrlpoints"), bpy.ops.curve.handle_type_set.get_rna_type().name, "Move" in facts.menu_rows("VIEW3D_MT_transform")
    make_starter()
    added()
    new = bracket().data
    numbers = new.resolution_u, new.bevel_resolution, new.bevel_depth
    hint = lesson["hints"][2]
    studio.said(hint, "Radius 1.5, Location X 3 and Z 1.6, Rotation X 90", "G, Z, -1.5", "G, X, 0.75, then G, Z, -0.75", "Resolution Preview U 8, Depth 0.02, Resolution 1, Fill Caps")
    walk("s20")
    return [
        facts.expect("triangles of the bracket, light and with Blender's numbers", (light, heavy), (152, 596)),
        facts.expect("a new curve has Resolution Preview U, bevel Resolution, Depth", numbers, (12, 4, 0.0)),
        facts.expect("Shift + A > Curve", [row for row in facts.menu_rows("VIEW3D_MT_curve_add") if "zier" in row], ["Bézier"]),
        facts.expect("E, V and Alt + T in the Edit Mode of a curve", [keys.on("Curve", "E"), keys.on("Curve", "V"), keys.on("Curve", "T", alt=True)], [["curve.extrude_move"], ["curve.handle_type_set"], ["curve.tilt_clear"]]),
        facts.expect("the menus of the Edit Mode of a curve", menus, (True, "Set Handle Type", True)),
        facts.expect("the kinds of handles", [item.name for item in bpy.ops.curve.handle_type_set.get_rna_type().properties["type"].enum_items], ["Automatic", "Vector", "Aligned", "Free", "Toggle Free/Align"]),
        facts.expect("Object > Convert has Mesh", "Mesh" in [item.name for item in bpy.ops.object.convert.get_rna_type().properties["target"].enum_items], True),
    ]


if __name__ == "__main__":
    studio.write_lesson_files(LESSON_ID, make_starter, export, lambda lesson: [*prove_steps(lesson), *prove_checks(lesson), *prove_facts(lesson)], {}, limits=(100_000, 0), near=0.012)
