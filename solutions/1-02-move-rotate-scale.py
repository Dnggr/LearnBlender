"""Builds the two crate piles of lesson 1-02, proves its checks work and exports its shapes.

The steps build one pile. The exercise asks for another one, so the first must fail it.
Every move, turn and resize is made with the operator the lesson's keys start. Numbers in the
Item tab are set as properties, which is what typing them there does. A click needs a window,
so `click` selects the object directly.

Run it with `node scripts/run-blender.mjs solutions/1-02-move-rotate-scale.py`, then `node scripts/sync-lessons.mjs`.
"""

import json
import sys
import tempfile
import time
from math import degrees, radians
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))

import common  # noqa: E402

LESSON_ID = "1-02-move-rotate-scale"
ASSETS = common.repo_root() / "lessons" / "assets" / LESSON_ID
MAX_BUILD_BYTES = 60_000

BLUE, RED, YELLOW = "Blue Crate", "Red Crate", "Yellow Crate"
CRATES = (BLUE, RED, YELLOW)
START = {BLUE: (0, 0, 0), RED: (0, -2, 0), YELLOW: (0, 2, 0)}
# Linear RGBA.
COLORS = {BLUE: (0.05, 0.20, 0.70, 1.0), RED: (0.70, 0.05, 0.03, 1.0), YELLOW: (0.85, 0.50, 0.02, 1.0)}

SIZE = 1.0
FRAME, SUNK = 0.1, 0.04  # the frame round each side of a crate, and how deep the boards lie in it
ROUND = ((-1, -1), (1, -1), (1, 1), (-1, 1))  # the corners of a crate, counterclockwise from above

# How Blender's first view looks at the scene, for a turn without an axis key.
FIRST_VIEW = Matrix.Rotation(1.1549, 3, "Z") @ Matrix.Rotation(1.1088, 3, "X")
# Where the mouse may take a crate that follows it, and where a pull on the green arrow may end.
LOOSE, PULLED = (0.4, 0.9, 0.35), 0.4


def expect(what, found, wanted):
    if found != wanted:
        common.fail(f"{what}: found {found}, expected {wanted}")
    return f"{what}: {found}"


def rounded(values, digits=3):
    return tuple(round(value, digits) + 0.0 for value in values)


def crate_mesh(name):
    """A crate of 1 m with boards that lie a little deeper than their frame, on all four sides.

    Its origin is in the middle of its underside, so it stays on the ground when it is resized.
    """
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


def build_starter():
    """Start a new scene holding only the three crates, all selected, as after Load starter file."""
    common.reset_scene()
    crates = []
    for name in CRATES:
        mesh = crate_mesh(name)
        material = bpy.data.materials.new(name)
        shader = material.node_tree.nodes["Principled BSDF"]
        shader.inputs["Base Color"].default_value = COLORS[name]
        shader.inputs["Roughness"].default_value = 0.6
        material.diffuse_color = COLORS[name]  # the colour Solid shading shows
        mesh.materials.append(material)
        crate = bpy.data.objects.new(name, mesh)
        crate.location = START[name]
        bpy.context.scene.collection.objects.link(crate)
        crate.select_set(True)
        bpy.context.view_layer.objects.active = crate
        crates.append(crate)
    bpy.context.view_layer.update()
    return crates


# What the learner does, with the operators that the keys start.


def get(name):
    return bpy.data.objects[name]


def click(name):
    """A click on a crate: only that one is selected."""
    bpy.ops.object.select_all(action="DESELECT")
    get(name).select_set(True)
    bpy.context.view_layer.objects.active = get(name)


def axis_lock(axis):
    return tuple(axis == each for each in "XYZ")


def press_g(amount, axis="X"):
    """G, an axis key, the number and Enter. Without an axis key the number goes to X."""
    value = [amount * on for on in axis_lock(axis)]
    done = bpy.ops.transform.translate(value=value, orient_type="GLOBAL", constraint_axis=axis_lock(axis))
    bpy.context.view_layer.update()
    return done


def press_r(angle, axis=None):
    """R, an axis key, the number and Enter. Without an axis key it turns round the line of sight."""
    matrix = Matrix.Identity(3) if axis else FIRST_VIEW
    done = bpy.ops.transform.rotate(
        value=radians(angle),
        orient_axis=axis or "Z",
        orient_type="GLOBAL",
        orient_matrix=matrix,
        orient_matrix_type="GLOBAL",
        constraint_axis=axis_lock(axis or "Z"),
    )
    bpy.context.view_layer.update()
    return done


def press_s(factor, axis=None):
    """S, the number and Enter, with an axis key for one direction."""
    lock = axis_lock(axis)
    value = [factor if axis is None or on else 1.0 for on in lock]
    done = bpy.ops.transform.resize(value=value, orient_type="GLOBAL", constraint_axis=lock)
    bpy.context.view_layer.update()
    return done


def apply(location=False, rotation=False, scale=False):
    """Ctrl + A and an item of the menu."""
    done = bpy.ops.object.transform_apply(location=location, rotation=rotation, scale=scale)
    bpy.context.view_layer.update()
    return done


def item_tab(name, location=None, rotation=None, dimensions=None):
    """Type numbers in the Item tab, one for X, Y and Z. None leaves a number alone. Rotation is in degrees."""
    click(name)
    crate = get(name)
    for key, typed in (("location", location), ("rotation_euler", rotation), ("dimensions", dimensions)):
        for number, value in enumerate(typed or ()):
            if value is None:
                continue
            bpy.context.view_layer.update()  # Blender does this between two numbers
            values = list(getattr(crate, key))
            values[number] = radians(value) if key == "rotation_euler" else value
            setattr(crate, key, values)
    bpy.context.view_layer.update()


def take_back(slip):
    """Do `slip`, then press Ctrl + Z once. The crates must be as they were, with the same ones selected.

    Blender keeps no history by itself without a window, so the moments before and after
    the slip are stored here, as a window would.
    """

    def state():
        return [
            (name, get(name).select_get(), [rounded(row) for row in get(name).matrix_world], rounded(get(name).scale))
            for name in CRATES
        ]

    bpy.ops.ed.undo_push(message="Before")
    before = state()
    slip()
    bpy.ops.ed.undo_push(message="Slip")
    if state() == before:
        common.fail("the slip changed nothing, so there is nothing to take back")
    expect("Ctrl + Z ends", bpy.ops.ed.undo(), {"FINISHED"})
    bpy.context.view_layer.update()
    expect("the crates after Ctrl + Z", state(), before)


def follow(last):
    """The lesson's steps 1 to `last`, from the crates of the starter file."""
    crates = build_starter()
    if last >= 4:
        click(YELLOW)
    if last >= 6:
        press_g(1, "Z")
    if last >= 7:
        press_g(-2, "Y")
    if last >= 8:
        press_r(30, "Z")
    if last >= 9:
        press_s(0.5)
    if last >= 11:
        apply(scale=True)
    if last >= 12:
        click(RED)
    if last >= 14:
        press_g(PULLED, "Y")
    if last >= 15:
        item_tab(RED, location=(None, -1.5, None))
    return crates


def loose():
    """The yellow crate while it follows the mouse, in step 5."""
    crates = follow(4)
    bpy.ops.transform.translate(value=LOOSE, orient_type="GLOBAL")
    return crates


def red_alone(*, placed):
    """The part Crate pulled closer: only the red crate is moved."""
    crates = build_starter()
    click(RED)
    press_g(PULLED, "Y")
    if placed:
        item_tab(RED, location=(None, -1.5, None))
    return crates


def do_red(turn=0):
    click(RED)
    press_s(1.5)
    apply(scale=True)
    if turn:
        press_r(turn, "Z")


def do_blue(turn=45):
    click(BLUE)
    press_g(1.5, "Z")
    press_g(-2, "Y")
    if turn:
        press_r(turn, "Z")


def do_yellow(*moves):
    """Resize the yellow crate and bring it to the side of the red one, as the last hint does or with `moves`."""
    click(YELLOW)
    press_s(0.5)
    apply(scale=True)
    for amount, axis in moves or ((-4, "Y"), (1, "X")):
        press_g(amount, axis)


def build_pile(red=do_red, blue=do_blue, yellow=do_yellow):
    """The exercise, made as the last hint says. Another function, or None, replaces the work on a crate."""
    crates = build_starter()
    for work in (red, blue, yellow):
        if work:
            work()
    bpy.context.view_layer.update()
    return crates


# The lesson's shapes, as Blender builds them.
MODELS = {
    "start": lambda: follow(2),
    "loose": loose,
    "lifted": lambda: follow(6),
    "over": lambda: follow(7),
    "turned": lambda: follow(8),
    "small": lambda: follow(11),
    "dragged": lambda: follow(14),
    "stack": lambda: follow(16),
    "red_dragged": lambda: red_alone(placed=False),
    "red_placed": lambda: red_alone(placed=True),
    "pile": build_pile,
}
GROUPS = {"blue": BLUE, "red": RED, "yellow": YELLOW}


def merged(name="Crates"):
    """The three crates of this scene as one mesh in world coordinates. Returns it and the faces of each crate."""
    points, faces, groups = [], [], {}
    for group, crate in GROUPS.items():
        obj = get(crate)
        first, before = len(points), len(faces)
        points += [obj.matrix_world @ vert.co for vert in obj.data.vertices]
        faces += [[first + vertex for vertex in face.vertices] for face in obj.data.polygons]
        groups[group] = list(range(before, len(faces)))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(points, [], faces)
    return mesh, groups


def build_shapes():
    # Building a model empties the scene, so the positions are copied before the next is built.
    shapes = {}
    for name, build_model in MODELS.items():
        build_model()
        shapes[name] = [tuple(vert.co) for vert in merged()[0].vertices]
    MODELS["start"]()
    mesh, groups = merged()
    return mesh, shapes, groups


def export_shapes(path):
    """Write build.json and prove that its shapes are what Blender builds. Returns summary lines."""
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
    proofs = []
    for name, build_model in MODELS.items():
        build_model()
        proofs.append(f"shape {name} equals Blender's: {common.assert_shape_matches(build, name, merged()[0])} faces")

    # Each group is exactly one crate: all its corners are where that object is.
    flat = build["shapes"]["stack"]
    MODELS["stack"]()
    for group, crate in GROUPS.items():
        drawn = {tuple(flat[vertex * 3 : vertex * 3 + 3]) for face in build["groups"][group] for vertex in build["faces"][face]}
        wanted = {rounded(get(crate).matrix_world @ vert.co, 4) for vert in get(crate).data.vertices}
        if drawn != wanted:
            common.fail(f"group {group} is not the {crate}")
    return [
        *proofs,
        "each group is one crate: " + ", ".join(f"{name} {len(faces)}" for name, faces in build["groups"].items()),
        f"two exports of {path.name} are the same {len(written)} bytes",
    ]


def reach(name):
    """How far a crate reaches along X, Y and Z."""
    points = [get(name).matrix_world @ vert.co for vert in get(name).data.vertices]
    return [rounded((min(p[axis] for p in points), max(p[axis] for p in points)), 2) for axis in range(3)]


def shown(name):
    """The numbers of the Item tab: location, rotation in degrees, scale and dimensions."""
    crate = get(name)
    turn = rounded((degrees(angle) for angle in crate.rotation_euler), 2)
    return rounded(crate.location), turn, rounded(crate.scale), rounded(crate.dimensions)


def is_flat(name):
    return abs(get(name).matrix_world.to_3x3().col[2].normalized().z) > 0.9999


def prove_facts():
    """What the lesson says about Blender, tried in this version. Returns summary lines."""
    bpy.ops.wm.read_factory_settings()
    scene = bpy.context.scene
    facts = [
        expect("moves follow the world's axes in a new file", scene.transform_orientation_slots[0].type, "GLOBAL"),
        expect("several objects are resized round the middle between them", scene.tool_settings.transform_pivot_point, "MEDIAN_POINT"),
        expect("the grey cube is selected in a new file", [obj.name for obj in bpy.context.selected_objects], ["Cube"]),
    ]
    one, half = (1.0,) * 3, (0.5,) * 3
    level = (0.0, 0.0, 30.0)

    follow(4)
    facts.append(expect("selected after step 4", [obj.name for obj in bpy.context.selected_objects], [YELLOW]))
    follow(6)
    facts.append(expect("the yellow crate after step 6 reaches", reach(YELLOW), [(-0.5, 0.5), (1.5, 2.5), (1, 2)]))
    follow(7)
    facts.append(expect("the yellow crate after step 7 reaches", reach(YELLOW), [(-0.5, 0.5), (-0.5, 0.5), (1, 2)]))
    follow(8)
    facts.append(expect("the yellow crate is flat after step 8", is_flat(YELLOW), True))
    follow(9)
    facts.append(expect("Item tab after step 9", shown(YELLOW), ((0, 0, 1), level, half, half)))
    facts.append(expect("  and the crate stands at", reach(YELLOW)[2], (1, 1.5)))
    before = [rounded(get(YELLOW).matrix_world @ vert.co) for vert in get(YELLOW).data.vertices]
    apply(scale=True)
    facts.append(expect("Item tab after step 11", shown(YELLOW), ((0, 0, 1), level, one, half)))
    after = [rounded(get(YELLOW).matrix_world @ vert.co) for vert in get(YELLOW).data.vertices]
    facts.append(expect("  and the crate looks the same", after == before, True))
    follow(14)
    facts.append(expect("the red crate after step 14 stands at", rounded(get(RED).location), (0, -1.6, 0)))
    follow(16)
    facts.append(expect("the red crate after step 15 ends at Y", reach(RED)[1][1], -1))
    facts.append(expect("  and the blue crate starts at Y", reach(BLUE)[1][0], -0.5))

    # Step 11: how much is cut off an edge by a bevel of 0.02 m, with and without the scale applied.
    for applied, wanted in ((False, 0.01), (True, 0.02)):
        build_starter()
        click(YELLOW)
        press_s(0.5)
        if applied:
            apply(scale=True)
        crate = get(YELLOW)
        right = max(vert.co.x for vert in crate.data.vertices)
        top = max(vert.co.z for vert in crate.data.vertices)
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="DESELECT")
        bpy.ops.mesh.select_mode(type="EDGE")
        bm = bmesh.from_edit_mesh(crate.data)
        next(e for e in bm.edges if all(v.co.x == right and v.co.z == top for v in e.verts)).select_set(True)
        bpy.ops.mesh.bevel(offset=0.02, affect="EDGES")
        bpy.ops.object.mode_set(mode="OBJECT")
        left_over = max(vert.co.x for vert in crate.data.vertices if vert.co.z == top)
        cut = round((right - left_over) * crate.scale.x, 3)
        facts.append(expect(f"a bevel of 0.02 m, scale {'applied' if applied else 'not applied'}, cuts off", cut, wanted))

    build_starter()
    click(YELLOW)
    press_g(1)
    facts.append(expect("G, 1 without an axis key moves the crate to", rounded(get(YELLOW).location), (1, 2, 0)))
    build_starter()
    click(YELLOW)
    press_r(30)
    facts.append(expect("the crate is flat after R, 30 without Z", is_flat(YELLOW), False))
    build_starter()
    click(YELLOW)
    press_s(0.5)
    press_s(0.5)
    facts.append(expect("S, 0.5 twice makes it", rounded(get(YELLOW).dimensions), (0.25,) * 3))
    for what, options in (("Location", {"location": True}), ("All Transforms", dict.fromkeys(("location", "rotation", "scale"), True))):
        follow(9)
        apply(**options)
        facts.append(expect(f"the origin after Ctrl + A > {what}", rounded(get(YELLOW).location), (0, 0, 0)))
    for what, options in (("Scale", {"scale": True}), ("Rotation", {"rotation": True}), ("Rotation & Scale", {"rotation": True, "scale": True})):
        follow(9)
        apply(**options)
        facts.append(expect(f"the origin after Ctrl + A > {what}", rounded(get(YELLOW).location), (0, 0, 1)))
    build_starter()
    bpy.ops.object.select_all(action="DESELECT")
    facts.append(expect("G with nothing selected can start", bpy.ops.transform.translate.poll() and press_g(1), {"CANCELLED"}))
    return facts


def load_starter(path):
    """What Load starter file does: the objects of the file, added to this scene and selected."""
    with bpy.data.libraries.load(str(path), link=False) as (source, target):
        target.objects = source.objects
    bpy.ops.object.select_all(action="DESELECT")
    for obj in target.objects:
        bpy.context.collection.objects.link(obj)
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
    bpy.context.view_layer.update()


def new_file_with(starter):
    bpy.ops.wm.read_factory_settings()
    bpy.data.objects.remove(bpy.data.objects["Cube"])
    load_starter(starter)


def prove_starter(starter):
    """What steps 1 to 4 say about the starter file, in Blender's own new file. Returns summary lines."""
    new_file_with(starter)
    one = (1.0,) * 3
    return [
        expect("selected after Load starter file", sorted(obj.name for obj in bpy.context.selected_objects), sorted(CRATES)),
        *(
            expect(f"Item tab of the {name}", shown(name), (rounded(START[name]), (0, 0, 0), one, one))
            for name in CRATES
        ),
    ]


def passes(lesson, what):
    passed, total = common.summarize(common.assert_checks(lesson, expect_failed=[]))
    return f"{what}: {passed}/{total} checks pass"


def only_failures(lesson, what, details):
    """The scene must fail exactly the checks in `details`: (rule, crate) to the message."""
    results = common.run_checks(bpy.context, lesson)
    found = {
        (check["rule"], check["name"]): result["detail"]
        for check, result in zip(lesson["checks"], results, strict=True)
        if not result["ok"]
    }
    if found != details:
        common.fail(f"{what} fails\n  {found}\nexpected\n  {details}")
    if not all(result["hint"] for result in results if not result["ok"]):
        common.fail(f"{what} fails a check without a hint")
    passed, total = common.summarize(results)
    failed = "; ".join(f"{name} {rule}: {detail}" for (rule, name), detail in details.items())
    return f"{what}: {passed}/{total} checks pass, fails {failed}"


# The messages of the checks.
NEEDS = {RED: 1.5, BLUE: 1.0, YELLOW: 0.5}


def size_of(name, size, needs=None):
    needs = needs or NEEDS[name]
    return {
        ("box_size", name): f'"{name}" is {size:.2f} by {size:.2f} m and {size:.2f} m high, '
        f"needs {needs:.2f} by {needs:.2f} m and {needs:.2f} m high"
    }


def scale_of(name, *scale):
    x, y, z = scale if len(scale) == 3 else scale * 3
    return {("scale_applied", name): f"Scale is ({x:.3f}, {y:.3f}, {z:.3f}). Apply it with Ctrl+A > Scale"}


def off(*problems):
    return {("stands_on", BLUE): f'"{BLUE}" does not stand on the middle of "{RED}": {" and ".join(problems)}'}


def too_low(gap):
    return f'its underside is {gap:.2f} m below the top of "{RED}"'


def too_high(gap):
    return f'its underside is {gap:.2f} m above the top of "{RED}"'


def aside(gap):
    return f'its middle is {gap:.2f} m to the side of the middle of "{RED}"'


def turn_of(angle):
    return {("turned_from", BLUE): f'The sides of "{BLUE}" are turned {angle} degrees from those of "{RED}", needs 45'}


STRAIGHT = {("turned_from", BLUE): f'The sides of "{BLUE}" run the same way as those of "{RED}", needs a turn of 45 degrees'}
CORNER = {("stands_beside", YELLOW): f'"{YELLOW}" stands past a corner of "{RED}" and not in front of one of its sides'}


def gap_of(gap):
    return {("stands_beside", YELLOW): f'There is a gap of {gap:.2f} m between "{YELLOW}" and "{RED}"'}


def into(depth):
    return {("stands_beside", YELLOW): f'"{YELLOW}" goes {depth:.2f} m into "{RED}"'}


def level_of(gap):
    level = "higher" if gap > 0 else "lower"
    return {("stands_beside", YELLOW): f'The underside of "{YELLOW}" is {abs(gap):.2f} m {level} than that of "{RED}"'}


def tilted(rule, name, who):
    return {(rule, name): f'"{who}" is tilted, so it does not stand flat'}


def in_order(*steps):
    """One function that does several things."""

    def work():
        for step in steps:
            step()

    return work


# What the hints of the checks say, done literally in the Item tab.


def hint_size(name):
    item_tab(name, rotation=(0, 0, None))
    item_tab(name, dimensions=(NEEDS[name],) * 3)
    apply(scale=True)


def hint_stands_on():
    hint_size(RED)
    hint_size(BLUE)
    x, y, z = get(RED).location
    item_tab(BLUE, location=(x, y, z + 1.5))


def hint_turned():
    item_tab(RED, rotation=(0, 0, 0))
    item_tab(BLUE, rotation=(0, 0, 45))


def hint_beside():
    for name in (RED, YELLOW):
        hint_size(name)
        item_tab(name, rotation=(0, 0, 0))
    x, y, z = get(RED).location
    item_tab(YELLOW, location=(x + 1, y, z))


def follow_hints(lesson, what):
    """Do what the hint of each failed check says, from the first to the last, until every check passes."""
    todo = {
        "box_size": hint_size,
        "stands_on": lambda _name: hint_stands_on(),
        "turned_from": lambda _name: hint_turned(),
        "stands_beside": lambda _name: hint_beside(),
        "scale_applied": lambda name: (click(name), apply(scale=True)),
    }
    for rounds in range(1, 13):
        results = common.run_checks(bpy.context, lesson)
        failed = next((check for check, result in zip(lesson["checks"], results) if not result["ok"]), None)
        if failed is None:
            return rounds - 1
        todo[failed["rule"]](failed["name"])
    common.fail(f"{what}: the hints don't lead to a pile that passes, {failed['rule']} of {failed['name']} still fails")


def wrong_piles():
    """What a beginner gets wrong: a description, how to build it, and the messages."""

    def work(name, *steps):
        return lambda: (click(name), [step() for step in steps])

    def g(amount, axis="X"):
        return lambda: press_g(amount, axis)

    def r(angle, axis=None):
        return lambda: press_r(angle, axis)

    def s(factor):
        return lambda: press_s(factor)

    def scale_only():
        apply(scale=True)

    all_in_one = in_order(build_starter, s(1.5))  # nothing was clicked, so all three are selected
    untouched = {
        **size_of(RED, 1), **size_of(YELLOW, 1), **off(too_low(1), aside(2)), **STRAIGHT, **gap_of(3),
    }
    blue_place = in_order(g(1.5, "Z"), g(-2, "Y"))
    blue_done = in_order(blue_place, r(45, "Z"))
    return [
        ("starter crates that were not touched", {"red": None, "blue": None, "yellow": None}, untouched),
        # Resizing
        ("red crate not resized", {"red": None}, {**size_of(RED, 1), **off(too_high(0.5)), **gap_of(0.25)}),
        ("scale of the red crate not applied", {"red": work(RED, s(1.5))}, scale_of(RED, 1.5)),
        ("S, 1.5 twice", {"red": work(RED, s(1.5), s(1.5), scale_only)}, {**size_of(RED, 2.25), **off(too_low(0.75)), **into(0.375 + 1e-9)}),
        ("15 typed instead of 1.5", {"red": work(RED, s(15), scale_only)}, {**size_of(RED, 15), **off(too_low(13.5)), **into(6.75)}),
        (
            "red crate resized upwards only",
            {"red": lambda: (click(RED), press_s(1.5, "Z"), scale_only())},
            {
                ("box_size", RED): f'"{RED}" is 1.00 by 1.00 m and 1.50 m high, needs 1.50 by 1.50 m and 1.50 m high',
                **gap_of(0.25),
            },
        ),
        (
            "yellow crate not resized",
            {"yellow": work(YELLOW, g(-4, "Y"), g(1))},
            {**size_of(YELLOW, 1), **into(0.25)},
        ),
        (
            "scale of the yellow crate not applied",
            {"yellow": work(YELLOW, s(0.5), g(-4, "Y"), g(1))},
            scale_of(YELLOW, 0.5),
        ),
        ("blue crate resized too", {"blue": work(BLUE, s(1.5), scale_only, blue_done)}, size_of(BLUE, 1.5)),
        (
            "all three resized at once",
            {"red": all_in_one, "blue": None, "yellow": None},
            {
                **size_of(BLUE, 1.5), **size_of(YELLOW, 1.5), **off(too_low(1.5), aside(3)), **STRAIGHT, **gap_of(4.5),
                **scale_of(RED, 1.5), **scale_of(BLUE, 1.5), **scale_of(YELLOW, 1.5),
            },
        ),
        # Moving
        ("blue crate lifted by 1 m, as in the steps", {"blue": work(BLUE, g(1, "Z"), g(-2, "Y"), r(45, "Z"))}, off(too_low(0.5))),
        ("blue crate not lifted", {"blue": work(BLUE, g(-2, "Y"), r(45, "Z"))}, off(too_low(1.5))),
        ("blue crate only lifted", {"blue": work(BLUE, g(1.5, "Z"), r(45, "Z"))}, off(aside(2))),
        ("Z left out", {"blue": work(BLUE, g(1.5), g(-2, "Y"), r(45, "Z"))}, off(too_low(1.5), aside(1.5))),
        ("minus sign left out", {"blue": work(BLUE, g(1.5, "Z"), g(2, "Y"), r(45, "Z"))}, off(aside(4))),
        ("blue crate too far to one side", {"blue": work(BLUE, g(1.5, "Z"), g(-2.3, "Y"), r(45, "Z"))}, off(aside(0.3))),
        ("yellow crate not moved", {"yellow": work(YELLOW, s(0.5), scale_only)}, gap_of(3)),
        ("yellow crate beside the line of the red one", {"yellow": lambda: do_yellow((-2, "Y"), (1, "X"))}, CORNER),
        ("yellow crate still apart", {"yellow": lambda: do_yellow((-4, "Y"), (1.2, "X"))}, gap_of(0.2)),
        ("yellow crate too close", {"yellow": lambda: do_yellow((-4, "Y"), (0.8, "X"))}, into(0.2)),
        ("yellow crate inside the red one", {"yellow": lambda: do_yellow((-4, "Y"))}, into(1)),
        ("yellow crate at a corner", {"yellow": lambda: do_yellow((-3, "Y"), (1, "X"))}, CORNER),
        ("yellow crate lifted", {"yellow": lambda: do_yellow((-4, "Y"), (1, "X"), (1, "Z"))}, level_of(1)),
        ("yellow crate below the grid", {"yellow": lambda: do_yellow((-4, "Y"), (1, "X"), (-0.5, "Z"))}, level_of(-0.5)),
        # Turning
        ("blue crate not turned", {"blue": lambda: do_blue(0)}, STRAIGHT),
        ("blue crate turned 90 degrees", {"blue": lambda: do_blue(90)}, STRAIGHT),
        ("blue crate turned 30 degrees, as in the steps", {"blue": lambda: do_blue(30)}, turn_of(30)),
        ("R, 45 twice", {"blue": work(BLUE, blue_done, r(45, "Z"))}, STRAIGHT),
        (
            "Z left out when turning",
            {"blue": work(BLUE, blue_place, r(45))},
            {**tilted("stands_on", BLUE, BLUE), **tilted("turned_from", BLUE, BLUE)},
        ),
        (
            "red crate tilted",
            {"red": work(RED, s(1.5), scale_only, r(20))},
            {**tilted("stands_on", BLUE, RED), **tilted("turned_from", BLUE, RED), **tilted("stands_beside", YELLOW, RED)},
        ),
        ("yellow crate tilted", {"yellow": lambda: (do_yellow(), press_r(30))}, tilted("stands_beside", YELLOW, YELLOW)),
        (
            "wrong crate turned",
            {"blue": lambda: do_blue(0), "yellow": lambda: (do_yellow(), press_r(45, "Z"))},
            {**STRAIGHT, **into(0.1036)},
        ),
    ]


def prove_checks(lesson, starter):
    """The pile passes, and each wrong one fails. Returns one summary line for each proof."""
    build_pile()
    proofs = [passes(lesson, "pile, made as the last hint says")]

    new_file_with(starter)
    bpy.ops.mesh.primitive_monkey_add(location=(0, -2, 1.5))  # an object that has nothing to do with it
    for work in (do_red, do_blue, do_yellow):
        work()
    proofs.append(passes(lesson, "pile from the starter file, beside a camera, a light and another mesh"))

    for what, moves in (
        ("right", [(-3, "Y")]),
        ("left", [(-5, "Y")]),
        ("back", [(-4, "Y"), (-1, "X")]),
        ("front, at the end of the side", [(-4.5, "Y"), (1, "X")]),
    ):
        build_pile(yellow=lambda moves=moves: do_yellow(*moves))
        proofs.append(passes(lesson, f"yellow crate against the {what}"))

    for angle in (-45, 135, 315):
        build_pile(blue=lambda angle=angle: do_blue(angle))
        proofs.append(passes(lesson, f"blue crate turned {angle} degrees"))

    def by_hand():
        """Pulled with the tools: a little off everywhere."""
        do_red()
        click(BLUE)
        bpy.ops.transform.translate(value=(0.02, -1.98, 1.505))
        press_r(44, "Z")
        do_yellow((-3.9, "Y"), (1.01, "X"))

    build_pile(red=by_hand, blue=None, yellow=None)
    proofs.append(passes(lesson, "pile that is a little off, as with the tools"))

    build_starter()
    item_tab(RED, dimensions=(1.5,) * 3)
    apply(scale=True)
    item_tab(BLUE, location=(0, -2, 1.5), rotation=(0, 0, 45))
    item_tab(YELLOW, location=(1, -2, 0), dimensions=(0.5,) * 3)
    apply(scale=True)
    proofs.append(passes(lesson, "pile typed in the Item tab"))

    for what, options in (("All Transforms", (True, True, True)), ("Rotation & Scale", (False, True, True))):
        build_pile()
        for name in CRATES:
            click(name)
            apply(*options)
        proofs.append(passes(lesson, f"pile with {what} applied to every crate"))

    def in_edit_mode(name, factor):
        click(name)
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.transform.resize(value=(factor,) * 3, center_override=get(name).location)

    build_pile(red=None, yellow=None)
    in_edit_mode(RED, 1.5)
    bpy.ops.object.mode_set(mode="OBJECT")
    in_edit_mode(YELLOW, 0.5)
    get(YELLOW).location = (1, -2, 0)
    bpy.context.view_layer.update()
    proofs.append(passes(lesson, "crates resized in Edit Mode, and still in Edit Mode"))
    bpy.ops.object.mode_set(mode="OBJECT")

    whole = Matrix.Translation((4, -3, 1)) @ Matrix.Rotation(0.7, 4, "Z") @ Matrix.Diagonal((-1, 1, 1, 1))
    build_pile()
    for name in CRATES:
        get(name).matrix_world = whole @ get(name).matrix_world
    bpy.context.view_layer.update()
    bpy.ops.object.select_all(action="SELECT")
    apply(scale=True)
    proofs.append(passes(lesson, "whole pile moved, turned and mirrored, with the scale applied"))

    for what, changes, details in wrong_piles():
        build_pile(**changes)
        proofs.append(only_failures(lesson, what, details))
        rounds = follow_hints(lesson, what)
        proofs.append(passes(lesson, f"  the same after following {rounds} hint{'' if rounds == 1 else 's'}"))

    # The origin is no longer under the crate, so its Location can't be copied. Then the hints say to start again.
    def origin_lost():
        click(RED)
        apply(True, True, True)
        press_s(1.5)
        apply(scale=True)

    build_pile(red=origin_lost)
    what = "All Transforms applied to the red crate before resizing it"
    proofs.append(only_failures(lesson, what, {**off(aside(1)), **CORNER}))
    if "start again in a new file" not in next(c["hint"] for c in lesson["checks"] if c["rule"] == "stands_on"):
        common.fail("the hint of stands_on does not say what to do when the origin is lost")

    build_pile()
    bpy.data.objects.remove(get(RED))
    missing = f'No object named "{RED}" in this scene'
    results = common.run_checks(bpy.context, lesson)
    found = [(result["rule"], result["detail"], bool(result["hint"])) for result in results if not result["ok"]]
    wanted = [("object_exists", missing, True)]
    wanted += [(rule, missing, False) for rule in ("box_size", "stands_on", "turned_from", "stands_beside", "scale_applied")]
    proofs.append(expect("red crate deleted fails (rule, message, has a hint)", found, wanted))

    # Copying the steps must not be enough to pass the exercise.
    follow(16)
    proofs.append(
        only_failures(
            lesson,
            "the pile of the steps",
            {
                **size_of(RED, 1), **off(too_low(1), aside(1.5)), **STRAIGHT,
                **level_of(1),
            },
        )
    )
    return proofs


def prove_fixes(lesson):
    """The fixes in the mistakes, done literally, must lead back to a pile that passes. Returns summary lines."""
    proofs = []

    def mended(what, before, slip, after):
        """`slip` goes wrong, Ctrl + Z takes it back, and `after` does it right."""
        build_starter()
        before()
        take_back(slip)
        after()
        proofs.append(passes(lesson, what))

    mended(
        "all three resized at once, Ctrl + Z, then one by one",
        lambda: None,
        lambda: press_s(1.5),
        in_order(do_red, do_blue, do_yellow),
    )
    mended(
        "Z left out of a move, Ctrl + Z, then with Z",
        in_order(do_red, do_yellow, lambda: click(BLUE)),
        lambda: press_g(1.5),
        lambda: (press_g(1.5, "Z"), press_g(-2, "Y"), press_r(45, "Z")),
    )
    mended(
        "minus sign left out, Ctrl + Z, then with it",
        in_order(do_red, do_yellow, lambda: click(BLUE), lambda: press_g(1.5, "Z")),
        lambda: press_g(2, "Y"),
        lambda: (press_g(-2, "Y"), press_r(45, "Z")),
    )
    mended(
        "Z left out of a turn, Ctrl + Z, then with Z",
        in_order(do_red, do_yellow, lambda: do_blue(0)),
        lambda: press_r(45),
        lambda: press_r(45, "Z"),
    )
    mended(
        "crate slid freely with the Move tool, Ctrl + Z, then along Y",
        in_order(do_red, do_yellow, lambda: click(BLUE), lambda: press_g(1.5, "Z")),
        lambda: bpy.ops.transform.translate(value=(0.4, -1.1, 0.3)),
        lambda: (press_g(-2, "Y"), press_r(45, "Z")),
    )
    mended(
        "S, 1.5 twice, Ctrl + Z, then the scale applied",
        in_order(do_blue, do_yellow, lambda: click(RED), lambda: press_s(1.5)),
        lambda: press_s(1.5),
        lambda: apply(scale=True),
    )
    mended(
        "All Transforms applied, Ctrl + Z, then Scale",
        in_order(do_blue, do_yellow, lambda: click(RED), lambda: press_s(1.5)),
        lambda: apply(True, True, True),
        lambda: apply(scale=True),
    )

    build_starter()
    do_red()
    do_yellow()
    do_blue(0)
    press_r(45)
    item_tab(BLUE, rotation=(0, 0, None))
    proofs.append(expect("a tilted crate is flat after 0 for X and Y under Rotation", is_flat(BLUE), True))
    return proofs


def time_checks(lesson):
    """How long the checks take when every crate has many faces. Returns a summary line."""
    build_pile()
    for name in CRATES:
        bm = bmesh.new()
        bm.from_mesh(get(name).data)
        bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=30, use_grid_fill=True)
        bm.to_mesh(get(name).data)
        bm.free()
    bpy.context.view_layer.update()
    faces = sum(len(get(name).data.polygons) for name in CRATES)
    start = time.perf_counter()
    line = passes(lesson, f"pile with {faces} faces")
    seconds = time.perf_counter() - start
    if seconds > 5:
        common.fail(f"the checks took {seconds:.2f} s on {faces} faces")
    print(f"  the checks took {seconds:.2f} s on {faces} faces")
    return line


def check_hotspots(lesson):
    """Returns how many hotspots each shape in the steps and the goal has."""
    named = common.lesson_models(lesson) | {lesson["exerciseModel"]}
    named |= {action["model"] for part in lesson["hotspots"] for action in part.get("make", []) if "model" in action}
    if named != set(MODELS):
        common.fail(f"the lesson names the shapes {sorted(named)}, and {sorted(MODELS)} are built")
    counts = {}
    for model in sorted(common.lesson_models(lesson)):
        MODELS[model]()
        obj = bpy.data.objects.new("Crates", merged()[0])
        bpy.context.scene.collection.objects.link(obj)
        bpy.context.view_layer.update()
        counts[model] = common.assert_hotspots_on_surface(lesson, model, obj, max_distance=0.001)
    return counts


def main():
    lesson = common.load_lesson(LESSON_ID)
    starter = ASSETS / lesson["starter"]
    old_starter = starter.read_bytes() if starter.exists() else None
    # Old exports would hide a file this script no longer writes.
    for old in ASSETS.glob("*"):
        old.unlink()

    common.save_starter(starter, build_starter())
    kept_starter = common.keep_if_same(starter, old_starter)
    build_file = ASSETS / "build.json"
    proofs = [
        *export_shapes(build_file),
        *prove_facts(),
        *prove_starter(starter),
        *prove_checks(lesson, starter),
        *prove_fixes(lesson),
        time_checks(lesson),
    ]
    on_surface = check_hotspots(lesson)

    print(f"\nLesson {LESSON_ID}")
    for proof in proofs:
        print(f"  {proof}")
    for model, count in on_surface.items():
        print(f"  hotspots on the surface of {model}: {count}")
    print(f"  {'kept' if kept_starter else 'wrote'} {starter.name}: {starter.stat().st_size} bytes")
    print(f"  wrote {build_file.name}: {build_file.stat().st_size} bytes")


main()
