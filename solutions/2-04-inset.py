"""Builds the door and the cupboard door of lesson 2-04, proves its checks work and exports its shapes.

The steps build the door. The exercise asks for the cupboard door, so the door must fail it.

Run it with `node scripts/run-blender.mjs solutions/2-04-inset.py`, then `npm run sync`.
"""

import json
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

LESSON_ID = "2-04-inset"
ASSETS = common.repo_root() / "lessons" / "assets" / LESSON_ID
MAX_BUILD_BYTES = 60_000

WIDTH, THICKNESS, HEIGHT = 0.9, 0.1, 2.0
FRONT = -THICKNESS / 2
# The heights of the two cuts, which split the front into three faces.
CUTS = (0.5, 1.2)
# Bottom and top of each face on the front, from the top down.
CELLS = ((1.2, 2.0), (0.5, 1.2), (0.0, 0.5))
BORDER = 0.1
DOOR_DEPTH = 0.04
CUPBOARD_DEPTH = 0.06

# Linear RGBA.
WOOD = (0.60, 0.38, 0.19, 1.0)


def add_material(name, color):
    material = bpy.data.materials.new(name)
    shader = material.node_tree.nodes["Principled BSDF"]
    shader.inputs["Base Color"].default_value = color
    shader.inputs["Roughness"].default_value = 0.7
    material.diffuse_color = color  # the colour Solid shading shows
    return material


def build_board():
    """Start a new scene holding only the starter board."""
    common.reset_scene()
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for vert in bm.verts:
        x, y, z = vert.co
        vert.co = (x * WIDTH, y * THICKNESS, (z + 0.5) * HEIGHT)
    for height in CUTS:
        geometry = [*bm.verts, *bm.edges, *bm.faces]
        bmesh.ops.bisect_plane(bm, geom=geometry, plane_co=(0, 0, height), plane_no=(0, 0, 1))

    mesh = bpy.data.meshes.new("Board")
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(add_material("Wood", WOOD))
    board = bpy.data.objects.new("Board", mesh)
    bpy.context.scene.collection.objects.link(board)
    bpy.context.view_layer.update()
    return board


# The models, made with the operators that the keys in the lesson start.


def select_front(board, cells):
    """Tab, 3, then click the faces in `cells`, which are numbers in CELLS."""
    bpy.context.view_layer.objects.active = board
    board.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_mode(type="FACE")
    bpy.ops.mesh.select_all(action="DESELECT")
    bm = bmesh.from_edit_mesh(board.data)
    wanted = [sum(CELLS[number]) / 2 for number in cells]
    for face in bm.faces:
        middle = face.calc_center_median().z
        if face.normal.y < -0.99 and any(abs(middle - z) < 1e-4 for z in wanted):
            face.select_set(True)
    bmesh.update_edit_mesh(board.data)
    expect_selected(board, len(cells))


def expect_selected(board, count):
    selected = sum(face.select for face in bmesh.from_edit_mesh(board.data).faces)
    if selected != count:
        common.fail(f"{selected} faces are selected, expected {count}")


def inset(width=BORDER, individual=True):
    """I, the width, Enter. `individual` is what pressing I during the inset switches."""
    bpy.ops.mesh.inset(thickness=width, use_individual=individual)


def push_in(depth):
    """E, minus the depth, Enter."""
    bpy.ops.mesh.extrude_region_move(
        TRANSFORM_OT_translate={
            "value": (0, 0, -depth),
            "orient_type": "NORMAL",
            "constraint_axis": (False, False, True),
        }
    )


def finish(board, name):
    """Tab, then F2 and a name."""
    bpy.ops.object.mode_set(mode="OBJECT")
    board.name = board.data.name = name
    bpy.context.view_layer.update()
    return board


def build_inset():
    board = build_board()
    select_front(board, (0, 1))
    inset()
    expect_selected(board, 2)
    return finish(board, "Board")


def build_door(name="Door"):
    board = build_board()
    select_front(board, (0, 1))
    inset()
    push_in(DOOR_DEPTH)
    expect_selected(board, 2)
    return finish(board, name)


def build_cupboard(
    cells=(0, 1, 2), width=BORDER, individual=True, depth=CUPBOARD_DEPTH, name="Cupboard"
):
    board = build_board()
    select_front(board, cells)
    inset(width, individual)
    push_in(depth)
    return finish(board, name)


# The lesson's shapes, as Blender builds them. The export and the hotspots are checked against these.
MODELS = {
    "board": build_board,
    "inset": build_inset,
    "door": build_door,
    "cupboard": build_cupboard,
}


def group_of(face):
    """The part of the finished cupboard door that a face is."""
    normal, (x, y, z) = face.normal, face.center
    if normal.y > 0.99:
        return "back"
    if normal.y > -0.01:  # not on the front, so a side of the board or of a panel
        if y > FRONT + 1e-4 and abs(x) < WIDTH / 2 - 1e-4 and 1e-4 < z < HEIGHT - 1e-4:
            return "walls" if z > CUTS[0] else "low_walls"
        return "sides"
    low = z < CUTS[0]
    if y > FRONT + 1e-4:
        return "low_panel" if low else "panels"
    if low:
        return "low_frame"
    # The strips on both sides of the upper cut.
    return "rail" if abs(z - CUTS[1]) < BORDER and abs(x) < 1e-4 else "frame"


GROUPS = (
    "panels",
    "frame",
    "rail",
    "walls",
    "low_panel",
    "low_frame",
    "low_walls",
    "back",
    "sides",
)


def sort_parts(bm):
    """Sort the vertices and faces by x, then y, then from the top down, so every run exports the same file.

    The site lights the faces of a selection in this order, and the lesson says to click the top one first.
    """
    # Blender wants one number to sort by.
    weights = Vector((10000, 100, -1))
    bm.verts.sort(key=lambda vert: vert.co.dot(weights))
    bm.faces.sort(key=lambda face: face.calc_center_median().dot(weights))


def unfolded(co):
    """Where a vertex of the finished cupboard door is in each shape.

    The corners of a border start on the corners of the face they come from, and
    the corners of a panel start on the corners of its border. So a border or a
    side that a shape does not have yet has no area.
    """
    x, y, z = co
    corner, inset_there, pushed = Vector(co), False, abs(y - (FRONT + CUPBOARD_DEPTH)) < 1e-4
    if abs(abs(x) - (WIDTH / 2 - BORDER)) < 1e-4:
        inset_there = True
        bottom, top = next(cell for cell in CELLS if cell[0] < z < cell[1])
        nearest = bottom if z - bottom < top - z else top
        corner = Vector((WIDTH / 2 if x > 0 else -WIDTH / 2, FRONT, nearest))
    upper = z > CUTS[0]

    flat = Vector((x, FRONT, z)) if inset_there else Vector(co)
    door = Vector((x, FRONT + DOOR_DEPTH, z)) if pushed else flat
    return {
        "board": corner,
        "inset": flat if upper else corner,
        "door": door if upper else corner,
        "cupboard": Vector(co),
    }


def build_shapes():
    """The cupboard door's mesh, the lesson's shapes on its vertices, and its groups of faces."""
    mesh = build_cupboard().data
    bm = bmesh.new()
    bm.from_mesh(mesh)
    sort_parts(bm)
    bm.to_mesh(mesh)
    bm.free()

    places = [unfolded(vert.co) for vert in mesh.vertices]
    shapes = {name: [tuple(place[name]) for place in places] for name in MODELS}
    groups = {name: [] for name in GROUPS}
    for face in mesh.polygons:
        groups[group_of(face)].append(face.index)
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
    proofs = [
        f"shape {name} equals Blender's: "
        f"{common.assert_shape_matches(build, name, build_model().data)} faces"
        for name, build_model in MODELS.items()
    ]
    sizes = ", ".join(f"{name} {len(faces)}" for name, faces in build["groups"].items())
    return [
        *proofs,
        f"faces in each group: {sizes}",
        f"two exports of {path.name} are the same {len(written)} bytes",
    ]


def prove_inset():
    """What the lesson says about Inset Faces, tried with the operator. Returns summary lines."""

    def selected_after(*widths, individual=True, cells=(0, 1)):
        """The corners of each selected face after insetting `cells`, and how many faces there are."""
        board = build_board()
        select_front(board, cells)
        for width in widths:
            inset(width, individual)
        bm = bmesh.from_edit_mesh(board.data)
        faces = [
            sorted({(round(vert.co.x, 3), round(vert.co.z, 3)) for vert in face.verts})
            for face in bm.faces
            if face.select
        ]
        count = len(bm.faces)
        bpy.ops.object.mode_set(mode="OBJECT")
        return sorted(faces, key=lambda corners: corners[0][1]), count

    def expect(what, found, wanted):
        if found != wanted:
            common.fail(f"{what}: {found}, expected {wanted}")

    def box(x, bottom, top):
        return [(-x, bottom), (-x, top), (x, bottom), (x, top)]

    # What the lesson says to do about a cancelled extrude: A, then M and By Distance.
    for depth in (0, CUPBOARD_DEPTH):
        board = build_board()
        select_front(board, (0, 1, 2))
        inset()
        push_in(0)
        if depth:
            push_in(depth)
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.mesh.remove_doubles()
        merged = len(bmesh.from_edit_mesh(board.data).faces)
        bpy.ops.object.mode_set(mode="OBJECT")
        expect("faces after merging by distance", merged, 38 if depth else 26)

    properties = bpy.ops.mesh.inset.get_rna_type().properties
    expect("Individual starts on", properties["use_individual"].default, False)
    expect("each face on its own", selected_after(0.1), ([box(0.35, 0.6, 1.1), box(0.35, 1.3, 1.9)], 22))
    expect(
        "touching faces as one region",
        selected_after(0.1, individual=False),
        ([box(0.35, 0.6, 1.2), box(0.35, 1.2, 1.9)], 20),
    )
    expect("two insets", selected_after(0.1, 0.1), ([box(0.25, 0.7, 1.0), box(0.25, 1.4, 1.8)], 30))
    # The face is 0.7 high, so its edges meet at 0.35 and have changed places at 0.4.
    expect("just small enough", selected_after(0.3, cells=(1,)), ([box(0.15, 0.8, 0.9)], 18))
    expect("exactly half", selected_after(0.35, cells=(1,)), ([[(-0.1, 0.85), (0.1, 0.85)]], 18))
    board = build_board()
    select_front(board, (1,))
    inset(0.4)
    crossed = next(face for face in bmesh.from_edit_mesh(board.data).faces if face.select)
    if crossed.normal.y < 0.99:
        common.fail("an inset larger than half the face did not cross itself")
    bpy.ops.object.mode_set(mode="OBJECT")
    return [
        "inset: touching faces share one border unless Individual is on, which it is not at first",
        "extrude: merging by distance removes what a cancelled one leaves behind",
        "inset: a second one adds a second border",
        "inset: the edges meet at half of the shorter side and cross beyond it",
    ]


def prove_steps(lesson):
    """Every step after the starter file, done in Blender and compared with its picture. Returns a summary line."""
    lines = from_starter(lesson)

    def inset():
        # The border is as wide in the picture of step 7 as after the number of step 8.
        bpy.ops.mesh.inset(thickness=lines.says(8, r"type ([\d.]+) and press Enter"), use_individual=True)

    panels = [(0, FRONT, (low + high) / 2) for low, high in CELLS[:2]]
    lines.step(3).step(4).step(5).step(6, click_at("face", *panels)).step(7, inset).step(8)
    return lines.step(9).step(10).step(11).step(12).all_after(2).line()


def prove_checks(lesson):
    """The cupboard door passes, and the wrong models fail. Returns one summary line for each proof."""

    def only(what, rule, detail):
        return common.assert_only_failure(lesson, what, rule, detail)

    def fails(what, rules):
        results = common.assert_checks(lesson, expect_failed=rules)
        said = "; ".join(f"{r['rule']}: {r['detail']}" for r in results if not r["ok"])
        return f"{what}: fails {said}"

    build_cupboard()
    passed, total = common.summarize(common.assert_checks(lesson, expect_failed=[]))
    proofs = [f"cupboard door: {passed}/{total} checks pass"]

    build_cupboard(name="Board")
    # Without the object there is no mesh to look at, so every other check fails with it.
    proofs.append(fails("still named Board", [check["rule"] for check in lesson["checks"]]))

    build_cupboard().scale.z = 1.2
    bpy.context.view_layer.update()
    proofs.append(
        only("stretched", "scale_applied", "Scale is (1.000, 1.000, 1.200). Apply it with Ctrl + A > Scale")
    )

    cupboard = build_cupboard()
    bm = bmesh.new()
    bm.from_mesh(cupboard.data)
    back = [f for f in bm.faces if f.normal.y > 0.99 and f.calc_center_median().z < CUTS[1]]
    bmesh.ops.dissolve_faces(bm, faces=back)
    bm.to_mesh(cupboard.data)
    bm.free()
    proofs.append(only("two back faces joined", "no_ngons", "1 face has more than 4 sides"))

    build_cupboard(individual=False)
    proofs.append(only("one shared border", "sunken_panels", "Has 1 sunken panel, needs 3"))
    build_cupboard(cells=(0, 1))
    proofs.append(only("only two panels", "sunken_panels", "Has 2 sunken panels, needs 3"))
    # E, Esc, then E again: the first one leaves faces that nobody can see.
    board = build_board()
    select_front(board, (0, 1, 2))
    inset()
    push_in(0)
    push_in(CUPBOARD_DEPTH)
    finish(board, "Cupboard")
    common.assert_checks(lesson, expect_failed=[])
    proofs.append(f"a cancelled extrude before the real one: {passed}/{total} checks pass")

    panel_rules = ["sunken_panels", "panel_depth"]
    board = build_board()
    select_front(board, (0, 1, 2))
    push_in(CUPBOARD_DEPTH)
    finish(board, "Cupboard")
    proofs.append(fails("pushed in together without an inset", panel_rules))
    board = build_board()
    for cell in (0, 1, 2):
        select_front(board, (cell,))
        push_in(CUPBOARD_DEPTH)
        finish(board, "Cupboard")
    proofs.append(fails("pushed in one by one without an inset", panel_rules))

    for what, depths in (
        ("pulled out, then pushed in", (-CUPBOARD_DEPTH, 2 * CUPBOARD_DEPTH)),
        ("pushed too far, then pulled back", (2 * CUPBOARD_DEPTH, -CUPBOARD_DEPTH)),
        ("0.6 typed instead of 0.06", (0.6,)),
    ):
        board = build_board()
        select_front(board, (0, 1, 2))
        inset()
        for depth in depths:
            push_in(depth)
        finish(board, "Cupboard")
        proofs.append(fails(what, panel_rules))

    # Crossed faces have no clear direction, so the panels can't be judged either.
    for what, width in (("lowest border too wide", 0.3), ("1 typed instead of 0.1", 1)):
        build_cupboard(width=width)
        proofs.append(fails(what, ["no_crossed_faces", "sunken_panels", "panel_depth"]))

    build_cupboard(depth=DOOR_DEPTH)
    proofs.append(
        only("as deep as the door", "panel_depth", "At least one panel is 0.040 m deep, needs 0.060 m")
    )
    build_cupboard(depth=-CUPBOARD_DEPTH)
    proofs.append(fails("pulled out", ["sunken_panels", "panel_depth"]))

    # Copying the steps must not be enough to pass the exercise.
    build_door(name="Cupboard")
    proofs.append(fails("door renamed Cupboard", ["sunken_panels", "panel_depth"]))
    return proofs


def prove_close(lesson):
    """Frame Selected in step 3 makes the borders of step 8 wide enough to see around which faces they run."""
    facts.load_starter(lesson)
    border = [(x, -0.05, z) for x in (-0.45, -0.45 + BORDER) for z in (0.5, 1.2)]
    board = [(x, y, z) for x in (-0.45, 0.45) for y in (-0.05, 0.05) for z in (0, 2)]
    return facts.goes_close(lesson, lesson["steps"][2], border, board, 15)


def check_hotspots(lesson):
    """Returns how many hotspots each shape in the steps and the goal has."""
    shown = common.lesson_models(lesson)
    unknown = {*shown, lesson["exerciseModel"]} - MODELS.keys()
    if unknown:
        common.fail(f"the lesson names shapes that are not built: {', '.join(sorted(unknown))}")
    return {
        model: common.assert_hotspots_on_surface(lesson, model, MODELS[model](), max_distance=0.001)
        for model in sorted(shown)
    }


def main():
    lesson = common.load_lesson(LESSON_ID)
    starter = ASSETS / lesson["starter"]
    old_starter = starter.read_bytes() if starter.exists() else None
    # Old exports would hide a file this script no longer writes.
    for old in ASSETS.glob("*"):
        old.unlink()

    common.save_starter(starter, [build_board()])
    kept_starter = common.keep_if_same(starter, old_starter)
    build_file = ASSETS / "build.json"
    proofs = [*export_shapes(build_file), prove_steps(lesson), common.assert_select_modes(lesson), *prove_inset(), *prove_checks(lesson), facts.opens_with_starter(lesson), prove_close(lesson)]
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
