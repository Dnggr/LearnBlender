"""Builds the table and the bench of lesson 2-03, proves its checks work and exports its shapes.

The steps build the table. The exercise asks for the bench, so the table must fail it.

Run it with `npm run solutions`.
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
from replay import choose, from_starter  # noqa: E402

LESSON_ID = "2-03-extrude"
ASSETS = common.repo_root() / "lessons" / "assets" / LESSON_ID
MAX_BUILD_BYTES = 60_000

LEG_LENGTH = 0.7
BACKREST_HEIGHT = 0.6
# Point and normal of each cut that turns the slab into a 3x3 grid.
CUTS = (
    ((-0.85, 0, 0), (1, 0, 0)),
    ((0.85, 0, 0), (1, 0, 0)),
    ((0, -0.45, 0), (0, 1, 0)),
    ((0, 0.45, 0), (0, 1, 0)),
)

# Linear RGBA.
WOOD = (0.60, 0.38, 0.19, 1.0)

THREE_LEGS_DETAIL = "Rests on 3 places, needs 4"
DOUBLED_DETAIL = "Some points lie on top of each other, so there are more than you see"
FLAT_TOP_DETAIL = (
    "The highest part covers 100% of the object seen from above, needs 20% or less"
)


def add_material(name, color):
    material = bpy.data.materials.new(name)
    shader = material.node_tree.nodes["Principled BSDF"]
    shader.inputs["Base Color"].default_value = color
    shader.inputs["Roughness"].default_value = 0.7
    material.diffuse_color = color  # the colour Solid shading shows
    return material


def build_slab():
    """Start a new scene holding only the starter slab."""
    common.reset_scene()
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for vert in bm.verts:
        x, y, z = vert.co
        vert.co = (x * 2, y * 1.2, z * 0.1 + 0.75)
    for cut, normal in CUTS:
        geometry = [*bm.verts, *bm.edges, *bm.faces]
        bmesh.ops.bisect_plane(bm, geom=geometry, plane_co=cut, plane_no=normal)

    mesh = bpy.data.meshes.new("Slab")
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(add_material("Wood", WOOD))
    slab = bpy.data.objects.new("Slab", mesh)
    bpy.context.scene.collection.objects.link(slab)
    bpy.context.view_layer.update()
    return slab


def corner_faces(faces):
    """The small squares under the slab that the lesson tells you to select."""
    corners = []
    for face in faces:
        center = face.calc_center_median()
        if face.normal.z < -0.99 and abs(center.x) > 0.85 and abs(center.y) > 0.45:
            corners.append(face)
    if len(corners) != 4:
        common.fail(f"found {len(corners)} corner faces under the slab, expected 4")
    return corners


def extrude_legs(bm, legs):
    """Extrude the corner faces along their normals. Returns each new vertex and how far it moved."""
    moved = []
    corners = corner_faces(bm.faces)[:legs]
    for foot in bmesh.ops.extrude_discrete_faces(bm, faces=corners)["faces"]:
        offset = foot.normal * LEG_LENGTH
        for vert in foot.verts:
            vert.co += offset
            moved.append((vert, offset))
    bm.normal_update()
    return moved


def extrude_backrest(bm):
    """Extrude the top faces along the back edge up together. Returns the same as extrude_legs."""
    strip = [f for f in bm.faces if f.normal.z > 0.99 and f.calc_center_median().y > 0.45]
    if len(strip) != 3:
        common.fail(f"found {len(strip)} faces along the back edge, expected 3")
    # Without the edges, the old faces would stay behind inside the bench. E removes them.
    edges = {edge for face in strip for edge in face.edges}
    offset = Vector((0, 0, BACKREST_HEIGHT))
    moved = []
    for item in bmesh.ops.extrude_face_region(bm, geom=[*strip, *edges])["geom"]:
        if isinstance(item, bmesh.types.BMVert):
            item.co.z += BACKREST_HEIGHT
            moved.append((item, offset))
    if not all(edge.is_manifold for edge in bm.edges):
        common.fail("the bench is not a closed mesh")
    bm.normal_update()
    return moved


def sort_parts(bm):
    """Sort the vertices and faces by x, then y, then z, so every run exports the same file.

    The extrude adds its parts in a varying order. References to vertices and faces
    from before the sort can't be used after it.
    """
    # Blender wants one number to sort by.
    weights = Vector((1000, 30, 1))
    bm.verts.sort(key=lambda vert: vert.co.dot(weights))
    bm.faces.sort(key=lambda face: face.calc_center_median().dot(weights))


def build_table(legs):
    """Extrude the corner faces along their normals, as E then 0.7 does in the lesson."""
    table = build_slab()
    table.name = table.data.name = "Table"
    bm = bmesh.new()
    bm.from_mesh(table.data)
    extrude_legs(bm, legs)
    bm.to_mesh(table.data)
    bm.free()
    bpy.context.view_layer.update()
    return table


def build_bench(legs):
    """The table, then the three top faces along the back edge extruded up together."""
    bench = build_table(legs)
    bench.name = bench.data.name = "Bench"
    bm = bmesh.new()
    bm.from_mesh(bench.data)
    extrude_backrest(bm)
    sort_parts(bm)
    bm.to_mesh(bench.data)
    bm.free()
    bpy.context.view_layer.update()
    return bench


# The lesson's shapes, as Blender builds them. The export and the hotspots are checked against these.
MODELS = {
    "slab": build_slab,
    "table": lambda: build_table(legs=4),
    "bench": lambda: build_bench(legs=4),
}

# The parts of the finished bench, by the normal and the centre of a face.
GROUPS = {
    "top": lambda normal, center: normal.z > 0.99 and center.y < 0.45,
    "back_top": lambda normal, center: normal.z > 0.99 and center.y > 0.45,
    "under": lambda normal, center: normal.z < -0.99 and center.z > 0.35,
    "feet": lambda normal, center: normal.z < -0.99 and center.z < 0.35,
    "leg_sides": lambda normal, center: abs(normal.z) < 0.01 and center.z < 0.7,
    "slab_sides": lambda normal, center: abs(normal.z) < 0.01 and 0.7 < center.z < 0.8,
    "backrest_sides": lambda normal, center: abs(normal.z) < 0.01 and center.z > 0.8,
}


def build_shapes():
    """The bench's mesh, the lesson's three shapes on its vertices, and its groups of faces.

    Each vertex remembers how far each extrude moved it, so undoing an extrude folds
    the part back onto the faces it grew from.
    """
    mesh = build_slab().data
    bm = bmesh.new()
    bm.from_mesh(mesh)
    # Adding a layer makes earlier references to vertices invalid, so add both first.
    leg_layer = bm.verts.layers.float_vector.new("leg_offset")
    backrest_layer = bm.verts.layers.float_vector.new("backrest_offset")
    for vert, offset in extrude_legs(bm, legs=4):
        vert[leg_layer] = offset
    for vert, offset in extrude_backrest(bm):
        vert[backrest_layer] = offset
    sort_parts(bm)

    shapes = {"slab": [], "table": [], "bench": []}
    for vert in bm.verts:
        table = vert.co - vert[backrest_layer]
        shapes["bench"].append(tuple(vert.co))
        shapes["table"].append(tuple(table))
        shapes["slab"].append(tuple(table - vert[leg_layer]))
    bm.to_mesh(mesh)
    bm.free()
    groups = {
        name: [face.index for face in mesh.polygons if belongs(face.normal, face.center)]
        for name, belongs in GROUPS.items()
    }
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
    if build["shapes"].keys() != MODELS.keys():
        common.fail(f"no proof for the shapes {sorted(build['shapes'].keys() ^ MODELS.keys())}")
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


def prove_steps(lesson):
    """Every step after the starter file, done in Blender and compared with its picture. Returns a summary line."""

    def feet():
        corner = lambda face: all(abs(face.calc_center_median()[axis]) > CUTS[2 * axis + 1][0][axis] for axis in (0, 1))  # noqa: E731
        if choose(lambda face: face.normal.z < -0.99 and corner(face)) != 4:
            common.fail("the slab does not have four small squares under its corners")

    lines = from_starter(lesson).step(3).step(4).step(5).step(6).step(7, feet)
    return lines.step(8).step(9).step(10).step(11).all_after(2).line()


def prove_checks(lesson):
    """The bench passes, and the wrong models fail. Returns one summary line for each proof."""
    build_bench(legs=4)
    passed, total = common.summarize(common.assert_checks(lesson, expect_failed=[]))
    proofs = [f"bench: {passed}/{total} checks pass"]

    build_bench(legs=3)
    proofs.append(
        common.assert_only_failure(
            lesson, "three-legged bench", "ground_contacts", THREE_LEGS_DETAIL
        )
    )

    # E and then Esc: the new faces of the backrest stay behind, where nobody can see them.
    bench = build_table(legs=4)
    bench.name = "Bench"
    bm = bmesh.new()
    bm.from_mesh(bench.data)
    for vert, offset in extrude_backrest(bm):
        vert.co -= offset
    extrude_backrest(bm)
    bm.to_mesh(bench.data)
    bm.free()
    proofs.append(
        common.assert_only_failure(
            lesson, "bench with a cancelled extrude", "no_doubled_vertices", DOUBLED_DETAIL
        )
    )

    # Copying the steps must not be enough to pass the exercise.
    build_table(legs=4).name = "Bench"
    proofs.append(
        common.assert_only_failure(
            lesson, "table renamed Bench", "top_coverage", FLAT_TOP_DETAIL
        )
    )
    return proofs


def prove_close(lesson):
    """Frame Selected in step 3 makes the corner squares under the slab large enough to click."""
    facts.load_starter(lesson)
    square = [(x, y, 0.7) for x in (0.85, 1) for y in (0.45, 0.6)]
    slab = [(x, y, z) for x in (-1, 1) for y in (-0.6, 0.6) for z in (0.7, 0.8)]
    return facts.goes_close(lesson, lesson["steps"][2], square, slab, 40, side="BOTTOM")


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

    common.save_starter(starter, [build_slab()])
    kept_starter = common.keep_if_same(starter, old_starter)
    build_file = ASSETS / "build.json"
    proofs = [*export_shapes(build_file), prove_steps(lesson), common.assert_select_modes(lesson), *prove_checks(lesson), facts.opens_with_starter(lesson), prove_close(lesson)]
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
