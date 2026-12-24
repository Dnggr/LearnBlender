"""Builds the stairs and the path of lesson 2-08, proves its checks work and exports its shapes.

The steps build stairs. The exercise asks for a level path with gaps, so the stairs must fail it.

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

LESSON_ID = "2-08-array"
ASSETS = common.repo_root() / "lessons" / "assets" / LESSON_ID
MAX_BUILD_BYTES = 60_000

BLOCK_SIZE = Vector((0.3, 1.2, 0.3))
STONE = (0.42, 0.42, 0.40, 1.0)  # linear RGBA

# Each shape of the lesson, as the Count and the Offset that the learner types.
# None is the starter, without a modifier. The first row is what a new Array modifier shows.
ARRAYS = {
    "block": None,
    "three": (3, (1, 0, 0)),
    "six": (6, (1, 0, 0)),
    "stairs": (6, (1, 0, 0.5)),
    "flight": (8, (1, 0, 0.5)),
    "path": (5, (1.5, 0, 0)),
}
LONGEST = "flight"
ARRAY_INPUTS = ("Count", "Offset")


def build_block():
    """Start a new scene holding only the starter block, standing on the ground."""
    common.reset_scene()
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for vert in bm.verts:
        vert.co = (vert.co + Vector((0, 0, 0.5))) * BLOCK_SIZE
    mesh = bpy.data.meshes.new("Block")
    bm.to_mesh(mesh)
    bm.free()

    material = bpy.data.materials.new("Stone")
    shader = material.node_tree.nodes["Principled BSDF"]
    shader.inputs["Base Color"].default_value = STONE
    shader.inputs["Roughness"].default_value = 0.9
    material.diffuse_color = STONE  # the colour Solid shading shows
    mesh.materials.append(material)

    block = bpy.data.objects.new("Block", mesh)
    bpy.context.scene.collection.objects.link(block)
    bpy.context.view_layer.update()
    return block


def add_array(obj, count=None, offset=None):
    """Add Modifier > Generate > Array, which is a node group that comes with Blender.

    Without a count and an offset, it keeps the values that Blender gives a new one.
    """
    # Blender only finds folders this way, not files.
    folder = bpy.utils.system_resource("DATAFILES", path="assets/nodes")
    library = str(Path(folder) / "geometry_nodes_essentials.blend")
    with bpy.data.libraries.load(library, link=False) as (_source, target):
        target.node_groups = ["Array"]
    array = obj.modifiers.new("Array", "NODES")
    array.node_group = target.node_groups[0]
    fields = {
        item.name: getattr(array.properties.inputs, item.identifier)
        for item in array.node_group.interface.items_tree
        if item.item_type == "SOCKET" and item.in_out == "INPUT" and item.name in ARRAY_INPUTS
    }
    if count is not None:
        fields["Count"].value = count
    if offset is not None:
        fields["Offset"].value = offset
    obj.update_tag()
    bpy.context.view_layer.update()


def build(array, name="Block"):
    """The block with an Array modifier, if `array` gives its Count and Offset."""
    obj = build_block()
    obj.name = name
    if array:
        add_array(obj, *array)
    return obj


def shown_mesh(obj):
    """The mesh as the modifier shows it."""
    return bpy.data.meshes.new_from_object(
        obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    )


def build_model(shape):
    """An object whose own mesh is what Blender shows for a shape."""
    obj = build(ARRAYS[shape])
    if obj.modifiers:
        mesh = shown_mesh(obj)
        obj.modifiers.clear()
        obj.data = mesh
        bpy.context.view_layer.update()
    return obj


def build_shapes():
    """The mesh of the longest row, every shape on its vertices, and a group for each block.

    A copy that a shape does not have yet is folded to a point inside the last block it
    does have, so it grows out of that block when Count goes up.
    """
    corners = [vert.co.copy() for vert in build_block().data.vertices]
    middle = sum(corners, Vector()) / len(corners)
    mesh = build_model(LONGEST).data
    blocks = ARRAYS[LONGEST][0]
    if len(mesh.vertices) != blocks * len(corners):
        common.fail(f"{LONGEST} has {len(mesh.vertices)} vertices, expected {blocks} blocks")

    shapes = {}
    for name, array in ARRAYS.items():
        count, offset = array or (1, (0, 0, 0))
        move = Vector(offset) * BLOCK_SIZE
        shapes[name] = [
            tuple((corner if number < count else middle) + move * min(number, count - 1))
            for number in range(blocks)
            for corner in corners
        ]
    # The modifier writes the copies one after another.
    faces = len(mesh.polygons) // blocks
    groups = {
        f"block_{number + 1}": list(range(number * faces, (number + 1) * faces))
        for number in range(blocks)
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
    build_file = json.loads(written)
    return [
        *(
            f"shape {name} equals Blender's: "
            f"{common.assert_shape_matches(build_file, name, build_model(name).data)} faces"
            for name in ARRAYS
        ),
        f"two exports of {path.name} are the same {len(written)} bytes",
    ]


def prove_new_array():
    """A new Array modifier must show what the step that adds it says and draws."""
    obj = build_block()
    add_array(obj)
    fresh = sorted(tuple(round(value, 4) for value in v.co) for v in shown_mesh(obj).vertices)
    model = build_model("three").data
    if fresh != sorted(tuple(round(value, 4) for value in v.co) for v in model.vertices):
        common.fail("a new Array modifier does not show three blocks that touch")
    return "a new Array modifier shows three blocks that touch"


def prove_checks(lesson):
    """The path passes, and the wrong models fail. Returns one summary line for each proof."""
    build(ARRAYS["path"], "Path")
    passed, total = common.summarize(common.assert_checks(lesson, expect_failed=[]))
    proofs = [f"path: {passed}/{total} checks pass"]

    # Copying the steps must not be enough to pass the exercise.
    build(ARRAYS[LONGEST], "Path")
    failed = ["copy_count", "copies_level", "copies_apart"]
    common.assert_checks(lesson, expect_failed=failed)
    proofs.append(f"stairs renamed Path: {', '.join(failed)} fail")

    for what, array, rule, detail in (
        ("path of four", (4, (1.5, 0, 0)), "copy_count", "Shows 4 blocks, needs 5"),
        (
            "path without gaps",
            (5, (1, 0, 0)),
            "copies_apart",
            "The blocks touch, so there is no gap between them",
        ),
        (
            "path that climbs",
            (5, (1.5, 0, 0.5)),
            "copies_level",
            "The blocks are not level: the highest one is 0.60 m above the lowest",
        ),
    ):
        build(array, "Path")
        proofs.append(common.assert_only_failure(lesson, what, rule, detail))
    return proofs


def check_hotspots(lesson):
    """Returns how many hotspots each shape in the steps and the goal has."""
    shown = common.lesson_models(lesson)
    unknown = {*shown, lesson["exerciseModel"]} - ARRAYS.keys()
    if unknown:
        common.fail(f"the lesson names shapes that are not built: {', '.join(sorted(unknown))}")
    return {
        model: common.assert_hotspots_on_surface(lesson, model, build_model(model))
        for model in sorted(shown)
    }


def main():
    lesson = common.load_lesson(LESSON_ID)
    starter = ASSETS / lesson["starter"]
    old_starter = starter.read_bytes() if starter.exists() else None

    common.save_starter(starter, [build_block()])
    kept_starter = common.keep_if_same(starter, old_starter)
    build_file = ASSETS / "build.json"
    proofs = [*export_shapes(build_file), prove_new_array(), *prove_checks(lesson)]
    on_surface = check_hotspots(lesson)

    common.remove_others(ASSETS, {starter, build_file})
    print(f"\nLesson {LESSON_ID}")
    print("  the starter is saved with nothing selected")
    for proof in proofs:
        print(f"  {proof}")
    for model, count in on_surface.items():
        print(f"  hotspots on the surface of {model}: {count}")
    print(f"  {'kept' if kept_starter else 'wrote'} {starter.name}: {starter.stat().st_size} bytes")
    print(f"  wrote {build_file.name}: {build_file.stat().st_size} bytes")


main()
