"""Builds the bookshelf and the castle wall of lesson 2-05, proves its checks work and exports its shapes.

The steps build the bookshelf. The exercise asks for the wall, so the bookshelf must fail it.
Every cut and extrude is made with the operator the lesson's keys start.

Run it with `node scripts/run-blender.mjs solutions/2-05-loop-cut.py`.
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
from replay import click_at, cut, from_starter  # noqa: E402

LESSON_ID = "2-05-loop-cut"
ASSETS = common.repo_root() / "lessons" / "assets" / LESSON_ID
MAX_BUILD_BYTES = 60_000

WIDTH, DEPTH, HEIGHT = 1.4, 0.2, 0.9
SHELF_CUTS = 8
SHELF_STRIPS = (0, 4, 8)  # counted from the floor
SHELF_DEPTH = 0.3
WALL_CUTS = 6
WALL_STRIPS = (0, 2, 4, 6)  # counted from the left
BATTLEMENT_HEIGHT = 0.2
FORWARD = Vector((0, -SHELF_DEPTH, 0))
UP = Vector((0, 0, BATTLEMENT_HEIGHT))
X, Z = 0, 2

# Linear RGBA.
WOOD = (0.60, 0.38, 0.19, 1.0)

THREE_DETAIL = "3 separate parts reach the full height, needs 4"
ONE_DETAIL = "1 part reaches the full height, needs 4"
NO_ROW_DETAIL = "Only 1 part reaches the full height, so there is no spacing to measure"
SLID_DETAIL = "The parts at the top are 0.12 m to 0.28 m wide, but should all be equally wide"
GAPS_DETAIL = "The gaps at the top are 0.20 m to 0.60 m wide, but should all be equally wide"


def in_viewport():
    """The loop cut operators need a 3D viewport to run in, also without a window."""
    window = bpy.context.window_manager.windows[0]
    area = next(area for area in window.screen.areas if area.type == "VIEW_3D")
    region = next(region for region in area.regions if region.type == "WINDOW")
    return bpy.context.temp_override(window=window, area=area, region=region)


def build_board():
    """Start a new scene holding only the starter board. Its six faces have no cut lines."""
    common.reset_scene()
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for vert in bm.verts:
        x, y, z = vert.co
        vert.co = (x * WIDTH, y * DEPTH, (z + 0.5) * HEIGHT)
    mesh = bpy.data.meshes.new("Board")
    bm.to_mesh(mesh)
    bm.free()
    material = bpy.data.materials.new("Wood")
    shader = material.node_tree.nodes["Principled BSDF"]
    shader.inputs["Base Color"].default_value = WOOD
    shader.inputs["Roughness"].default_value = 0.7
    material.diffuse_color = WOOD  # the colour Solid shading shows
    mesh.materials.append(material)
    board = bpy.data.objects.new("Board", mesh)
    bpy.context.scene.collection.objects.link(board)
    bpy.context.view_layer.objects.active = board
    board.select_set(True)
    bpy.context.view_layer.update()
    return board


def edge_along(mesh, axis):
    """The number of an edge that runs along `axis`, the one the mouse would be over."""
    for edge in mesh.edges:
        a, b = (mesh.vertices[index].co for index in edge.vertices)
        if abs((a - b).normalized()[axis]) > 0.99:
            return edge.index
    return common.fail(f"no edge runs along axis {axis}")


def loop_cut(obj, axis, cuts, slide=0.0):
    """Ctrl + R with the mouse over an edge that runs along `axis`, `cuts` typed, then a click.

    `slide` 0 is the right-click that leaves the cuts where they are.
    """
    edge = edge_along(obj.data, axis)
    with in_viewport():
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.loopcut_slide(
            MESH_OT_loopcut={"number_cuts": cuts, "object_index": 0, "edge_index": edge},
            TRANSFORM_OT_edge_slide={"value": slide},
        )
        bpy.ops.object.mode_set(mode="OBJECT")


def strips_of(faces, normal, axis, wanted):
    """The faces that point along `normal`, counted along `axis`, at the numbers in `wanted`."""
    found = [face for face in faces if face.normal.dot(normal) > 0.99]
    found.sort(key=lambda face: face.calc_center_median()[axis])
    return [found[number] for number in wanted]


def extrude_strips(obj, normal, axis, wanted, offset):
    """3, click the strips, E, the length and Enter."""
    with in_viewport():
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_mode(type="FACE")
        bpy.ops.mesh.select_all(action="DESELECT")
        bm = bmesh.from_edit_mesh(obj.data)
        for face in strips_of(bm.faces, normal, axis, wanted):
            face.select_set(True)
        bmesh.update_edit_mesh(obj.data)
        bpy.ops.mesh.extrude_region_move(TRANSFORM_OT_translate={"value": tuple(offset)})
        bpy.ops.object.mode_set(mode="OBJECT")
    bpy.context.view_layer.update()


def build_strips():
    board = build_board()
    loop_cut(board, Z, SHELF_CUTS)
    return board


def build_bookshelf():
    shelf = build_strips()
    extrude_strips(shelf, Vector((0, -1, 0)), Z, SHELF_STRIPS, FORWARD)
    shelf.name = "Bookshelf"
    return shelf


def build_wall(raised=WALL_STRIPS, slide=0.0, cuts=WALL_CUTS, up=UP):
    wall = build_board()
    loop_cut(wall, X, cuts, slide)
    extrude_strips(wall, Vector((0, 0, 1)), X, raised, up)
    wall.name = "Wall"
    return wall


# The lesson's shapes, as Blender builds them. The export and the hotspots are checked against these.
MODELS = {
    "board": build_board,
    "strips": build_strips,
    "bookshelf": build_bookshelf,
    "wall": build_wall,
}

# The lowest and the highest strip have cut lines on one side only, so they are not selected after the cut.
GROUPS = ("outer_fronts", "middle_front", "gap_fronts", "shelf_sides", "top", "battlement_sides", "ends", "end_rims", "back", "back_rims", "under")


def group_of(normal, center):
    """The part a face of the mesh with every part belongs to."""
    row = round((center.z - 0.05) / 0.1)
    outer = row in (0, SHELF_CUTS)
    shelf = "outer_fronts" if outer else "middle_front"
    if center.y < -DEPTH / 2 - 0.01:
        return shelf if normal.y < -0.99 else "shelf_sides"
    if center.z > HEIGHT + 0.01 and abs(normal.z) < 0.01:
        return "battlement_sides"
    if normal.y < -0.99:
        return shelf if row in SHELF_STRIPS else "gap_fronts"
    if normal.y > 0.99:
        return "back_rims" if outer else "back"
    if normal.z > 0.99:
        return "top"
    if normal.z < -0.99:
        return "under"
    return "end_rims" if outer else "ends"


def extrude_region(bm, faces, offset, layer):
    """Extrude as E does. Each new vertex remembers in `layer` how far it moved."""
    edges = {edge for face in faces for edge in face.edges}
    for item in bmesh.ops.extrude_face_region(bm, geom=[*faces, *edges])["geom"]:
        if isinstance(item, bmesh.types.BMVert):
            item.co += offset
            item[layer] = offset
    bm.normal_update()


def fold(value, cuts, low, high):
    """Where a cut line lies before the cut: on the nearest end of the edge it cuts.

    The strip in the middle is then the whole face, so no line shows and the
    face does not move when the cuts spread out.
    """
    return low if value < low + (high - low) * (cuts / 2 + 0.5) / (cuts + 1) else high


def build_shapes():
    """One mesh with every part of the lesson, the shapes on its vertices, and its groups of faces.

    It is the board with both sets of cuts, the shelves and the battlements. Each
    shape folds away the parts it does not have.
    """
    board = build_board()
    loop_cut(board, Z, SHELF_CUTS)
    loop_cut(board, X, WALL_CUTS)
    mesh = board.data
    bm = bmesh.new()
    bm.from_mesh(mesh)
    # Adding a layer makes earlier references to vertices invalid, so add both first.
    shelf_layer = bm.verts.layers.float_vector.new("shelf_offset")
    wall_layer = bm.verts.layers.float_vector.new("wall_offset")
    bm.normal_update()
    fronts = [
        face
        for face in bm.faces
        if face.normal.y < -0.99
        and round((face.calc_center_median().z - 0.05) / 0.1) in SHELF_STRIPS
    ]
    extrude_region(bm, fronts, FORWARD, shelf_layer)
    tops = [face for face in bm.faces if face.normal.z > 0.99 and face.calc_center_median().y > -0.1]
    tops.sort(key=lambda face: face.calc_center_median().x)
    if (len(fronts), len(tops)) != (21, 7):
        common.fail(f"found {len(fronts)} shelf faces and {len(tops)} top faces, expected 21 and 7")
    extrude_region(bm, [tops[number] for number in WALL_STRIPS], UP, wall_layer)

    # Sorted, so every run exports the same file. Blender wants one number to sort by.
    weights = Vector((1000, 30, 1))
    bm.verts.sort(key=lambda vert: vert.co.dot(weights))
    bm.faces.sort(key=lambda face: face.calc_center_median().dot(weights))

    # The eight lines around the board. The edges of a shelf that lie on them are copies.
    bm.verts.index_update()
    lines = [
        tuple(vert.index for vert in edge.verts)
        for edge in bm.edges
        if all(not vert[shelf_layer].length and 0.01 < vert.co.z < HEIGHT - 0.01 for vert in edge.verts)
        and abs(edge.verts[0].co.z - edge.verts[1].co.z) < 1e-5
    ]

    shapes = {name: [] for name in MODELS}
    for vert in bm.verts:
        shelf, battlement = vert[shelf_layer], vert[wall_layer]
        x, y, z = vert.co - shelf - battlement
        flat_x = fold(x, WALL_CUTS, -WIDTH / 2, WIDTH / 2)
        flat_z = fold(z, SHELF_CUTS, 0, HEIGHT)
        shapes["board"].append((flat_x, y, flat_z))
        shapes["strips"].append((flat_x, y, z))
        shapes["bookshelf"].append(tuple(Vector((flat_x, y, z)) + shelf))
        shapes["wall"].append(tuple(Vector((x, y, flat_z)) + battlement))
    bm.to_mesh(mesh)
    bm.free()
    groups = {name: [] for name in GROUPS}
    for face in mesh.polygons:
        groups[group_of(face.normal, face.center)].append(face.index)
    numbers = {frozenset(edge.vertices): edge.index for edge in mesh.edges}
    return mesh, shapes, groups, {"cut_lines": sorted(numbers[frozenset(line)] for line in lines)}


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


def join_two_strips(obj):
    """Dissolve the line between two strips on the back, which leaves one face with 6 corners."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.normal_update()
    bmesh.ops.dissolve_faces(bm, faces=strips_of(bm.faces, Vector((0, 1, 0)), X, (2, 3)))
    bm.to_mesh(obj.data)
    bm.free()


def raise_first_battlement(obj):
    for vert in obj.data.vertices:
        if vert.co.z > HEIGHT + 0.1 and vert.co.x < -0.4:
            vert.co.z += 0.1


def prove_checks(lesson):
    """The wall passes, and each wrong model fails. Returns one summary line for each proof."""
    build_wall()
    passed, total = common.summarize(common.assert_checks(lesson, expect_failed=[]))
    proofs = [f"wall: {passed}/{total} checks pass"]

    build_wall(raised=(0, 3, 6))
    proofs.append(only_failures(lesson, "wall with 3 even battlements", {"top_parts": THREE_DETAIL}))

    flat_at = (
        "The top is flat at {}, but should start and end with a raised part. "
        "You need one cut fewer than strips, so count the strips"
    ).format
    build_wall(raised=WALL_STRIPS[:3])
    proofs.append(
        only_failures(
            lesson,
            "wall without its last battlement",
            {"top_parts": THREE_DETAIL, "top_parts_even": flat_at("one end")},
        )
    )

    build_wall(raised=(0, 1, 2, 4, 6))
    proofs.append(
        only_failures(
            lesson,
            "wall with a gap filled in",
            {
                "top_parts": THREE_DETAIL,
                "top_parts_even": "The parts at the top are 0.20 m to 0.60 m wide, "
                "but should all be equally wide",
            },
        )
    )

    build_wall(raised=(0, 2, 6))
    proofs.append(
        only_failures(
            lesson,
            "wall with a battlement left out",
            {"top_parts": THREE_DETAIL, "top_parts_even": GAPS_DETAIL},
        )
    )

    for cuts, raised, where in ((7, WALL_STRIPS, "one end"), (8, (1, 3, 5, 7), "both ends")):
        build_wall(raised, cuts=cuts)
        proofs.append(
            only_failures(
                lesson,
                f"wall with {cuts} cuts, flat at {where}",
                {"top_parts_even": flat_at(where)},
            )
        )

    build_wall(up=Vector((0, 0, 0.02)))
    proofs.append(
        only_failures(
            lesson,
            "wall with battlements of 0.02 m",
            {"top_parts": "The parts at the top rise only 0.02 m, needs at least 0.1 m"},
        )
    )

    wall = build_wall()
    wall.scale = (2, 1.5, 1.2)
    wall.rotation_euler.z = 0.7
    wall.location = (3, -2, 1)
    with in_viewport():
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    bpy.context.view_layer.update()
    passed, total = common.summarize(common.assert_checks(lesson, expect_failed=[]))
    proofs.append(f"wall resized with its scale applied, turned and moved: {passed}/{total} checks pass")

    build_wall(slide=0.4)
    proofs.append(only_failures(lesson, "wall with slid cuts", {"top_parts_even": SLID_DETAIL}))

    raise_first_battlement(build_wall())
    proofs.append(
        only_failures(
            lesson,
            "wall with one higher battlement",
            {"top_parts": ONE_DETAIL, "top_parts_even": NO_ROW_DETAIL},
        )
    )

    build_wall().scale = (1, 1, 1.5)
    bpy.context.view_layer.update()
    proofs.append(
        only_failures(
            lesson,
            "wall stretched in Object Mode",
            {"scale_applied": "Scale is (1.000, 1.000, 1.500). Apply it with Ctrl + A > Scale"},
        )
    )

    join_two_strips(build_wall())
    proofs.append(
        only_failures(lesson, "wall with two strips joined", {"no_ngons": "1 face has more than 4 sides"})
    )

    # The whole top pulled up, and the gaps deleted from it: nothing closes the wall below them.
    wall = build_wall(raised=range(7))
    mesh = bmesh.new()
    mesh.from_mesh(wall.data)
    top = max(vert.co.z for vert in mesh.verts)
    left, right = (end(vert.co.x for vert in mesh.verts) for end in (min, max))
    # A gap has a top, a front and a back above the old top of the wall.
    above = [(face, (face.calc_center_median().x - left) / (right - left) * 7) for face in mesh.faces if face.calc_center_median().z > top - BATTLEMENT_HEIGHT + 1e-4]
    bmesh.ops.delete(mesh, geom=[face for face, strip in above if 0 < strip < 7 and int(strip) % 2], context="FACES")
    mesh.to_mesh(wall.data)
    mesh.free()
    proofs.append(only_failures(lesson, "wall with the gaps deleted from a raised top", {"no_holes": "The surface has a hole or a gap in it"}))

    # Copying the steps must not be enough to pass the exercise.
    build_bookshelf().name = "Wall"
    proofs.append(
        only_failures(
            lesson,
            "bookshelf renamed Wall",
            {"top_parts": ONE_DETAIL, "top_parts_even": NO_ROW_DETAIL},
        )
    )

    build_wall().name = "Board"
    results = common.assert_checks(lesson, expect_failed=[check["rule"] for check in lesson["checks"]])
    proofs.append(f"wall still named Board: {results[0]['detail']}")
    return proofs


def levels(obj, axis):
    return sorted({round(vert.co[axis], 3) + 0.0 for vert in obj.data.vertices})


def expect(what, found, wanted):
    if found != wanted:
        common.fail(f"{what}: found {found}, expected {wanted}")
    return f"{what}: {found}"


def prove_select_mode(start, after_cut, after_3):
    """Cut the board from a select mode. Checks how many edges and faces are selected afterward.

    When the slide ends in a window, Blender goes back to vertex select if the cut
    started there, but not to face select (transformops_loopsel_hack in its source).
    Background mode leaves that out, so it is done here.
    """
    board = build_board()
    edge = edge_along(board.data, Z)

    def selected():
        bm = bmesh.from_edit_mesh(board.data)
        return sum(item.select for item in bm.edges), sum(item.select for item in bm.faces)

    with in_viewport():
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_mode(type=start)
        bpy.ops.mesh.loopcut_slide(
            MESH_OT_loopcut={"number_cuts": SHELF_CUTS, "object_index": 0, "edge_index": edge},
            TRANSFORM_OT_edge_slide={"value": 0.0},
        )
        expect("select mode after the cut", list(bpy.context.tool_settings.mesh_select_mode), [False, True, False])
        if start != "FACE":
            bpy.context.tool_settings.mesh_select_mode = (start == "VERT", start == "EDGE", False)
        what = f"started in {start}: edges and faces selected after the cut"
        first = expect(what, selected(), after_cut)
        bpy.ops.mesh.select_mode(type="FACE")
        then = expect("faces after pressing 3", selected()[1], after_3)
        bpy.ops.object.mode_set(mode="OBJECT")
    return f"{first}, {then}"


def prove_steps(lesson):
    """Every step after the starter file, done in Blender and compared with its picture. Returns a summary line."""

    def upright(edge):
        return edge.calc_length() > 0.8 and abs(edge.verts[0].co.z - edge.verts[1].co.z) > 0.8

    def slide_ends():
        # See prove_select_mode.
        bpy.ops.mesh.select_mode(type="VERT")

    middles = [0.1 * strip + 0.05 for strip in SHELF_STRIPS]
    lines = from_starter(lesson)
    lines.step(3).step(4).step(5).step(6).step(7, lambda: cut(SHELF_CUTS, upright)).step(8, slide_ends).step(9)
    lines.step(10, click_at("face", *[(0, -DEPTH / 2, z) for z in middles]))
    return lines.step(11).step(12).step(13).all_after(2).line()


def prove_facts():
    """What the lesson says about loop cut, tried in this Blender. Returns summary lines."""
    board = build_board()
    loop_cut(board, Z, 1)
    facts = [expect("1 cut over an upright edge lies flat, at the heights", levels(board, Z), [0, 0.45, 0.9])]

    board = build_board()
    loop_cut(board, X, 1)
    facts.append(expect("1 cut over a long edge stands up, at the widths", levels(board, X), [-0.7, 0, 0.7]))

    # A number typed after the click is a slide distance. It is limited to the next line.
    board = build_board()
    loop_cut(board, Z, 1, slide=8)
    heights = levels(board, Z)
    facts.append(expect("1 cut slid by 8 ends on the edge of the board, at the heights", heights, [0, 0.9]))
    facts.append(expect("  and its vertices stay", len(board.data.vertices), 12))

    # What is highlighted after the slide, and after pressing 3.
    facts += [prove_select_mode("FACE", (32, 0), 0), prove_select_mode("VERT", (60, 28), 28)]

    # The round ends of a cylinder are single faces with 32 sides.
    common.reset_scene()
    with in_viewport():
        bpy.ops.mesh.primitive_cylinder_add()
    cylinder = bpy.context.object
    side = next(
        edge.index
        for edge in cylinder.data.edges
        if all(cylinder.data.vertices[index].co.z > 0.9 for index in edge.vertices)
    )
    with in_viewport():
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.loopcut(number_cuts=1, object_index=0, edge_index=side)
        bpy.ops.object.mode_set(mode="OBJECT")
    sides = sorted(len(face.vertices) for face in cylinder.data.polygons)
    facts.append(
        expect(
            "a cut over the rim of a cylinder splits 1 side face and stops at both ends, faces and largest",
            (len(sides), sides[-2:]),
            (35, [33, 33]),
        )
    )
    return facts


def prove_close(lesson):
    """Frame Selected in step 3 and in the last hint makes the strips on top of the wall large enough to click."""
    facts.load_starter(lesson)
    strip = [(x, y, 0.9) for x in (0.5, 0.7) for y in (-0.1, 0.1)]
    board = [(x, y, z) for x in (-0.7, 0.7) for y in (-0.1, 0.1) for z in (0, 0.9)]
    return facts.goes_close(lesson, lesson["steps"][2], strip, board, 50)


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

    common.save_starter(starter, [build_board()])
    kept_starter = common.keep_if_same(starter, old_starter)
    build_file = ASSETS / "build.json"
    # The steps are compared in prove_steps. The actions of the hotspots start in Object Mode and end their slides.
    proofs = [*export_shapes(build_file), prove_steps(lesson), common.assert_select_modes({**lesson, "steps": []}), *prove_checks(lesson), *prove_facts(), facts.opens_with_starter(lesson), prove_close(lesson)]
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
