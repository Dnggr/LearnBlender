"""Builds the table of lesson 2-03, proves its checks work and exports its models.

Run it with `npm run solutions`.
"""

import sys
from pathlib import Path

import bmesh
import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))

import common  # noqa: E402

LESSON_ID = "2-03-extrude"
ASSETS = common.repo_root() / "lessons" / "assets" / LESSON_ID
MAX_GLB_BYTES = 200_000

LEG_LENGTH = 0.7
TABLE_SIZE = (2.0, 1.2, 0.8)
# Point and normal of each cut that turns the slab into a 3x3 grid.
CUTS = (
    ((-0.85, 0, 0), (1, 0, 0)),
    ((0.85, 0, 0), (1, 0, 0)),
    ((0, -0.45, 0), (0, 1, 0)),
    ((0, 0.45, 0), (0, 1, 0)),
)

# Linear RGBA.
WOOD = (0.60, 0.38, 0.19, 1.0)
ORANGE = (1.0, 0.16, 0.0, 1.0)

THREE_LEGS_DETAIL = "Rests on 3 places, needs 4"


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


def build_selected_slab():
    """The slab with its four corner faces picked out in orange."""
    slab = build_slab()
    slab.data.materials.append(add_material("Selected", ORANGE))
    bm = bmesh.new()
    bm.from_mesh(slab.data)
    for face in corner_faces(bm.faces):
        face.material_index = 1
    bm.to_mesh(slab.data)
    bm.free()
    return slab


def build_table(legs):
    """Extrude the corner faces along their normals, as E then 0.7 does in the lesson."""
    table = build_slab()
    table.name = table.data.name = "Table"
    bm = bmesh.new()
    bm.from_mesh(table.data)
    corners = corner_faces(bm.faces)[:legs]
    for foot in bmesh.ops.extrude_discrete_faces(bm, faces=corners)["faces"]:
        offset = foot.normal * LEG_LENGTH
        for vert in foot.verts:
            vert.co += offset
    bm.normal_update()
    bm.to_mesh(table.data)
    bm.free()
    bpy.context.view_layer.update()
    return table


def check_three_legs(lesson):
    """A table with a missing leg must fail one check, with a useful message."""
    build_table(legs=3)
    results = common.assert_checks(lesson, expect_failed=["ground_contacts"])
    detail = next(r["detail"] for r in results if r["rule"] == "ground_contacts")
    if detail != THREE_LEGS_DETAIL:
        common.fail(f'three-legged table says "{detail}", expected "{THREE_LEGS_DETAIL}"')
    return results


def check_files_exist(lesson):
    """Every file the lesson names must exist. Returns those names."""
    names = sorted({*common.lesson_models(lesson), lesson["starter"]})
    missing = [name for name in names if not (ASSETS / name).is_file()]
    if missing:
        common.fail(f"missing from {ASSETS}: {', '.join(missing)}")
    return names


def check_goal_import():
    """Import goal.glb again: one mesh, with the size of the finished table."""
    common.reset_scene()
    bpy.ops.import_scene.gltf(filepath=str(ASSETS / "goal.glb"))
    bpy.context.view_layer.update()
    names = [obj.name for obj in bpy.data.objects]
    if len(names) != 1 or bpy.data.objects[0].type != "MESH":
        common.fail(f"goal.glb should hold one mesh, found {names}")
    size = tuple(bpy.data.objects[0].dimensions)
    if any(abs(got - want) > 0.001 for got, want in zip(size, TABLE_SIZE)):
        common.fail(f"goal.glb measures {size}, expected {TABLE_SIZE}")
    return size


# What each exported model shows. Hotspots are checked against these.
MODELS = {
    "slab.glb": build_slab,
    "select.glb": build_selected_slab,
    "goal.glb": lambda: build_table(legs=4),
}


def check_hotspots(lesson):
    """Returns how many hotspots each model has."""
    unknown = common.lesson_models(lesson) - MODELS.keys()
    if unknown:
        common.fail(f"no geometry to check hotspots on for: {', '.join(sorted(unknown))}")
    return {
        model: common.assert_hotspots_on_surface(lesson, model, build())
        for model, build in MODELS.items()
    }


def main():
    lesson = common.load_lesson(LESSON_ID)
    starter = ASSETS / "starter.blend"
    old_starter = starter.read_bytes() if starter.exists() else None
    # Old exports would hide a file this script no longer writes.
    for old in ASSETS.glob("*"):
        old.unlink()

    slab = build_slab()
    common.export_glb(ASSETS / "slab.glb", [slab])
    common.save_starter(starter, [slab])
    kept_starter = common.keep_if_same(starter, old_starter)
    common.export_glb(ASSETS / "select.glb", [build_selected_slab()])

    common.export_glb(ASSETS / "goal.glb", [build_table(legs=4)])
    passed, total = common.summarize(common.assert_checks(lesson, expect_failed=[]))
    three_passed, _ = common.summarize(check_three_legs(lesson))
    on_surface = check_hotspots(lesson)

    names = check_files_exist(lesson)
    width, depth, height = check_goal_import()
    sizes = {name: (ASSETS / name).stat().st_size for name in names}
    for name, size in sizes.items():
        if name.endswith(".glb") and size > MAX_GLB_BYTES:
            common.fail(f"{name} is {size} bytes, the limit is {MAX_GLB_BYTES}")

    print(f"\nLesson {LESSON_ID}")
    print(f"  finished table: {passed}/{total} checks pass")
    print(f"  three-legged table: {three_passed}/{total} checks pass ({THREE_LEGS_DETAIL})")
    for model, count in on_surface.items():
        print(f"  hotspots on the surface of {model}: {count}")
    print(f"  goal.glb imports as one mesh: {width:.3f} x {depth:.3f} x {height:.3f} m")
    for name, size in sizes.items():
        action = "kept" if name == starter.name and kept_starter else "wrote"
        print(f"  {action} {name}: {size} bytes")


main()
