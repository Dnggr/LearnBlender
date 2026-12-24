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

import json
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
BARREL = {"vertices": 12, "radius": 0.4, "depth": 1}
CRATE = {"size": 1, "location": (1.5, 0, 0)}

BARREL_SHAPE = "The barrel has 12 sides, a radius of 0.4 m and a depth of 1 m"
CRATE_SHAPE = "The crate is a cube of 1 m"
TWO_CRATES = "There are two crates of the same size"
CRATE_FREE = "No crate is inside another object"
BARREL_FREE = "The barrel is not inside another object"
NO_CUBE = "The grey cube of the new file is gone"
NO_COPY = '1 object has the shape and size of "Crate", needs 2'
CUBE_LEFT = '"{}" is a box of 2.00 by 2.00 by 2.00 m that does not belong here'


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


def copy(x=0.0):
    """Shift + D, X, a number and Enter. Without a number, Esc: the move stops and the copy stays."""
    bpy.ops.object.duplicate_move(
        TRANSFORM_OT_translate={"value": (x, 0, 0), "constraint_axis": (True, False, False)}
    )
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

    new_file()
    click("Cube")
    check(1, ["Cube"], "Cube")
    if last >= 2:
        cylinder = add("cylinder")
        check(2, ["Cube", "Cylinder"], "Cylinder")
        expect("place of the new cylinder", tuple(cylinder.location), (0, 0, 0))
        expect("size of the new cylinder", tuple(round(size, 3) for size in cylinder.dimensions), (2, 2, 2))
        expect("faces of the new cylinder", len(cylinder.data.polygons), ROUND + 2)
    for step, setting in ((3, "location"), (4, "vertices"), (5, "radius")):
        if last >= step:
            given = {key: POST[key] for key in list(POST)[: list(POST).index(setting) + 1]}
            adjust("cylinder", **given)
            check(step, ["Cube", "Cylinder"], "Cylinder")
    if last >= 6:
        rename("Post")
        check(6, ["Cube", "Post"], "Post")
    if last >= 7:
        copy(-6)
        check(7, ["Cube", "Post", "Post.001"], "Post.001")
    if last >= 8:
        rename("Post 2")
        check(8, ["Cube", "Post", "Post 2"], "Post 2")
    if last >= 9:
        click("Cube")
        check(9, ["Cube", "Post", "Post 2"], "Cube")
    if last >= 10:
        delete()
        check(10, ["Post", "Post 2"], None)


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


def doubled():
    """The moment after Shift + D, before the copy moves."""
    follow(6)
    copy()


# The lesson's shapes, as Blender builds them. The export and the hotspots are checked against these.
MODELS = {
    "cube": lambda: follow(1),
    "inside": lambda: follow(2),
    "beside": lambda: follow(3),
    "eight": lambda: follow(4),
    "post": lambda: follow(6),
    "doubled": doubled,
    "pair": lambda: follow(9),
    "gate": lambda: follow(10),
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
        expect("the cube of a new file measures", tuple(bpy.data.objects["Cube"].dimensions), (2, 2, 2)),
        expect("the 3D cursor of a new file is at", tuple(bpy.context.scene.cursor.location), (0, 0, 0)),
        expect(f"panel {titles(ADD['cylinder'])}", panel(ADD["cylinder"]), {"Vertices": 32, "Radius": 1, "Depth": 2}),
        expect(f"panel {titles(ADD['cube'])}", panel(ADD["cube"]), {"Size": 2}),
        expect("menu entry for Shift + D", titles(bpy.ops.object.duplicate_move), "Duplicate Objects"),
    ]
    bpy.context.scene.cursor.location = (2, -3, 0)
    facts.append(expect("with the 3D cursor moved, a new cube is at", tuple(add("cube").location), (2, -3, 0)))

    follow(6)
    obj = copy()
    facts.append(expect("Shift + D and Esc leaves", names(), ["Cube", "Post", "Post.001"]))
    facts.append(expect("  with the copy at", tuple(obj.location), (3, 0, 0)))
    facts.append(expect("  and selected", picked(), (["Post.001"], "Post.001")))
    delete()
    facts.append(expect("  and after Delete there are", names(), ["Cube", "Post"]))

    follow(6)
    bpy.ops.ed.undo_push(message="Before")
    copy(-6)
    bpy.ops.ed.undo_push(message="Duplicate Objects")
    bpy.ops.ed.undo()
    facts.append(expect("Shift + D, -6, Enter and one Ctrl + Z leaves", names(), ["Cube", "Post"]))

    new_file()
    click("Cube")
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.primitive_cylinder_add()
    bpy.ops.object.mode_set(mode="OBJECT")
    facts.append(expect("a cylinder added in Edit Mode leaves the objects", names(), ["Cube"]))
    facts.append(expect("  and the cube has faces", len(bpy.data.objects["Cube"].data.polygons), 6 + ROUND + 2))
    return facts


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
    passes("the grey cube scaled down and used as the crate, scale not applied")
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
    add("sphere", location=(0, 5, 0))
    bpy.ops.mesh.primitive_plane_add(size=20)
    update()
    passes("beside a ball and through a ground plane")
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
    goods()
    copy(1.5)
    passes("a third crate")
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
    follow(12)
    results = common.run_checks(bpy.context, lesson)
    expect("checks the two posts of the steps pass", [r["label"] for r in results if r["ok"]], [NO_CUBE])
    proofs.append("the finished steps: only the check for the grey cube passes")
    click("Post")
    rename("Barrel")
    click("Post 2")
    rename("Crate")
    fails(
        "the two posts renamed",
        {
            BARREL_SHAPE: '"Barrel" has 8 sides round it, needs 12',
            CRATE_SHAPE: '"Crate" is not a plain box',
        },
    )

    new_file()
    expect("checks a new file passes", sum(r["ok"] for r in common.run_checks(bpy.context, lesson)), 0)
    proofs.append("a new file: no check passes")

    for name, labels in (
        ("Barrel", [BARREL_SHAPE, BARREL_FREE]),
        ("Crate", [CRATE_SHAPE, TWO_CRATES, CRATE_FREE]),
    ):
        goods(second=1.5)
        click(name)
        rename("Something")
        if name == "Crate":
            click("Crate.001")
            rename("Something else")
        text = f'No object named "{name}" in this scene'
        fails(f"{name} not named", {label: text for label in [f"An object named {name} exists", *labels]})

    goods(keep_cube=True)
    fails(
        "the grey cube still there, round the barrel",
        {BARREL_FREE: '"Barrel" and "Cube" are in the same place or overlap', NO_CUBE: CUBE_LEFT.format("Cube")},
    )
    delete("Cube")
    passes("  then clicked and deleted")
    goods(keep_cube=True)
    click("Cube")
    move(-4)
    fails("the grey cube moved aside", {NO_CUBE: CUBE_LEFT.format("Cube")})

    for what, settings, detail in (
        ("barrel with 32 sides", {"vertices": 32}, '"Barrel" has 32 sides round it, needs 12'),
        ("barrel with 13 sides", {"vertices": 13}, '"Barrel" has 13 sides round it, needs 12'),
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
    fails("a cube of 1 m named Barrel", {BARREL_SHAPE: '"Barrel" has 4 sides round it, needs 12'})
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
    fails("the second crate made smaller", {TWO_CRATES: NO_COPY})
    delete("Crate.001")
    click("Crate")
    copy(1.5)
    passes("  then deleted and copied again")
    goods(second=None)
    add("cube", location=(5, 0, 0))
    fails("one crate and a cube with Size left at 2", {TWO_CRATES: NO_COPY, NO_CUBE: CUBE_LEFT.format("Cube")})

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
        "the crate left where it appeared, round the barrel",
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
        },
    )
    return proofs


def time_checks(lesson):
    """How long the checks take with a fine mesh round everything, so it has to be read. Returns a summary line."""
    goods()
    ball = add("sphere", segments=512, ring_count=256, radius=3)
    start = time.perf_counter()
    results = common.run_checks(bpy.context, lesson)
    seconds = time.perf_counter() - start
    failed = [result["label"] for result in results if not result["ok"]]
    expect("checks that fail inside a ball", failed, [CRATE_FREE, BARREL_FREE])
    if seconds > 3:
        common.fail(f"the checks took {seconds:.2f} s")
    print(f"timing: {seconds:.2f} s inside a ball of {len(ball.data.polygons)} faces")
    return "the checks inside a ball of 131072 faces take less than 3 seconds"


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
    proofs = [*export_shapes(build_file), *prove_facts(), *prove_checks(lesson), time_checks(lesson)]
    on_surface = check_hotspots(lesson)

    print(f"\nLesson {LESSON_ID}")
    for proof in proofs:
        print(f"  {proof}")
    for model, count in on_surface.items():
        print(f"  hotspots on the surface of {model}: {count}")
    print(f"  wrote {build_file.name}: {build_file.stat().st_size} bytes")


main()
