"""Builds the hand of lesson 5-05 and the glove of its exercise, proves the checks and exports both.

Run it with `node scripts/run-blender.mjs solutions/5-05-hands.py`, then `npm run sync`.
"""

import json
import sys
from pathlib import Path

import bmesh
import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))

import common  # noqa: E402
import facts  # noqa: E402
import growing  # noqa: E402
import hands  # noqa: E402
import sculpting  # noqa: E402
import studio  # noqa: E402
from replay import Replay, choose, cut  # noqa: E402

LESSON_ID = "5-05-hands"


def smooth_of(obj, name):
    """What Subdivision Surface makes of it, as a mesh of its own."""
    facts.click(obj)
    bpy.ops.object.subdivision_set(level=2, relative=False)
    graph = bpy.context.evaluated_depsgraph_get()
    made = bpy.data.objects.new(name, bpy.data.meshes.new_from_object(obj.evaluated_get(graph)))
    bpy.context.scene.collection.objects.link(made)
    obj.modifiers.clear()
    return made


def export(path):
    common.reset_scene()
    plan = hands.Hand(hands.HAND).build()
    hand, glove = plan.object(), hands.Hand(hands.GLOVE, "Glove").build().object()
    skin = smooth_of(hand, "Skin")
    layers = sculpting.Layers()
    layers.add("hand", hand, plan.groups, core=(0, 0, 0.5))
    layers.add("glove", glove, core=(0, 0, 0.5))
    layers.add("skin", skin, core=(0, 0, 0.5))
    shapes = {stage: layers.shape(hand=plan.positions(stage)) for stage in plan.stages if stage not in ("bone0", "bone1", "done")}
    # The same block as the cube of a new file.
    wide, deep, high = (hands.HAND[size] for size in ("wide", "deep", "high"))
    shapes["start"] = layers.shape(hand=[(2 * x / wide, 2 * y / deep, 2 * z / high - 1) for x, y, z in plan.positions("block")])
    shapes["hand"] = layers.shape(hand=True)
    shapes["rounded"] = layers.shape(skin=True)
    shapes["smooth"] = layers.shape(skin=True)
    shapes["glove"] = layers.shape(glove=True)
    mesh = layers.mesh()

    def lines(axis, count, first, size):
        """The lines that Ctrl + R puts across the block in even places."""
        return growing.edge_numbers(mesh, growing.loops(plan, *(lambda at, place=first + size * number / count: abs(at[axis] - place) < 0.001 for number in range(1, count))))

    loops = {"upright_lines": lines(0, hands.HAND["columns"], -wide / 2, wide), "level_lines": lines(2, hands.HAND["rows"], 0, high)}
    common.export_build(path, mesh, shapes, layers.groups, smooth=["smooth"], clay=["smooth"], edge_groups=loops, apart=["start"])


def exercise(change=None, **other):
    common.reset_scene()
    plan = hands.Hand({**hands.GLOVE, **other}, "Glove").build()
    if change:
        change(plan)
    return plan.object()


def prove_checks(lesson):
    proofs = studio.Proofs(lesson)
    good, bad = proofs.good, proofs.bad
    obj = exercise()
    good("a glove for a dwarf")
    facts.click(obj)
    bpy.ops.object.mode_set(mode="EDIT")
    good("still in Edit Mode")
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.subdivision_set(level=2, relative=False)
    good("with Subdivision Surface")
    exercise(bones=[0.2, 0.2, 0.15, 0.15])
    good("with one more joint")

    common.reset_scene()
    hands.Hand(hands.HAND, "Glove").build().object()
    bad("the hand of the steps", "It has three fingers")
    exercise(bones=[0.67])
    bad("fingers without joints", "Each finger has two joints")
    exercise(knuckles=[0, 0, 0], tips=[0, 0, 0])
    bad("all fingers alike", "One finger is the longest")

    def drop_thumb(plan):
        thumb = set(plan.groups["thumb"]) - {plan.sides[0]}
        keep = [number for number in range(len(plan.faces)) if number not in thumb]
        first = list(plan.faces[plan.sides[0]])
        while max(first) >= plan.palm_points:
            first = [plan.parents[number] for number in first]
        plan.faces[plan.sides[0]] = tuple(first)
        plan.faces = [plan.faces[number] for number in keep]

    obj = exercise(drop_thumb)
    facts.click(obj)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.delete_loose()
    bpy.ops.object.mode_set(mode="OBJECT")
    bad("without a thumb", "A thumb stands off")

    obj = exercise()
    bpy.ops.mesh.primitive_cube_add(size=0.2, location=(0, 0, 0.5))
    cube = bpy.context.object
    facts.click(obj)
    cube.select_set(True)
    bpy.ops.object.join()
    bad("a part that is not joined", "It is one piece", "The surface is closed")
    obj = exercise()
    obj.data.flip_normals()
    bad("inside out", "The faces point outward")
    obj = exercise()
    facts.click(obj)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.quads_convert_to_tris()
    bpy.ops.object.mode_set(mode="OBJECT")
    bad("triangles", "Every face has four corners")
    obj = exercise()
    facts.click(obj)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_mode(type="FACE")
    choose(lambda face: face.normal.z > 0.99 and face.calc_center_median().z > 1.7)
    bpy.ops.mesh.extrude_region()
    bpy.ops.object.mode_set(mode="OBJECT")
    bad("E and then Esc on a tip", "No double points")
    obj = exercise()
    obj.scale = (0.5, 0.5, 0.5)
    bpy.context.view_layer.update()
    bad("too small", "It is 1.4 to 2.2 m high")
    return proofs


def prove_steps(lesson):
    """The steps from the cube of a new file to the smooth hand, with the keys and numbers of their texts."""
    build = json.loads((common.repo_root() / "lessons" / "assets" / LESSON_ID / "build.json").read_text())
    common.reset_scene()
    bpy.ops.mesh.primitive_cube_add()
    replay = Replay(lesson, build)

    def name():
        bpy.context.object.name = "Hand"

    def along(axis):
        return lambda edge: abs((edge.verts[0].co - edge.verts[1].co)[axis]) > 0.1

    def lines(count, axis):
        """Ctrl + R. A window goes back to vertex select when the slide ends. See `cut`."""
        def made():
            cut(count, along(axis))
            bpy.ops.mesh.select_mode(type="VERT")
        return made

    def click(test):
        def clicked():
            bpy.context.object.update_from_editmode()
            bpy.ops.mesh.select_mode(type="FACE")
            choose(lambda face: test(face.calc_center_median(), face.normal))
        return clicked

    def finger(*columns):
        """The upper end of these fingers, counted from the left."""
        def highest(at, normal):
            ends = {}
            for face in bmesh.from_edit_mesh(bpy.context.object.data).faces:
                middle = face.calc_center_median()
                if face.normal.z > 0.99:
                    column = next((number for number in range(4) if abs(middle.x + 0.375 - 0.25 * number) < 0.05 and abs(middle.y) < 0.05), None)
                    ends[column] = max(ends.get(column, 0), middle.z)
            return normal.z > 0.99 and any(abs(at.x + 0.375 - 0.25 * column) < 0.05 and abs(at.y) < 0.05 and at.z > ends[column] - 0.001 for column in columns)
        return click(highest)

    def pivot(kind):
        def chosen():
            bpy.context.scene.tool_settings.transform_pivot_point = kind
        return chosen

    def rounded():
        bpy.ops.object.mode_set(mode="OBJECT")
        bpy.ops.object.subdivision_set(level=2, relative=False)

    replay.step(1, name).step(2, lambda: bpy.ops.object.mode_set(mode="EDIT"))
    replay.step(3, lines(3, 0)).step(4, lines(2, 2))
    replay.step(5, finger(0, 1, 2, 3)).step(6, inset={"use_individual": True}).step(7, finger(0)).step(8, finger(2))
    replay.step(9, finger(0, 1, 2, 3)).step(10).step(11, finger(0)).step(12, finger(3))
    replay.step(13, finger(0, 1, 2, 3), pivot("INDIVIDUAL_ORIGINS"))
    with facts.in_viewport():
        replay.step(14)
    replay.step(15, after=pivot("MEDIAN_POINT"))
    replay.step(16, click(lambda at, normal: normal.x > 0.99 and at.z < 0.3))
    for number in range(17, 21):
        replay.step(number)
    replay.step(21, click(lambda at, normal: normal.z < -0.99 and at.z < 0.01)).step(22)
    replay.step(23, rounded).step(24, lambda: bpy.ops.object.shade_smooth())
    return replay.line()


def prove_facts(lesson):
    keys = facts.Keys()
    text = " ".join(step["text"] for step in lesson["steps"])
    plan = hands.HAND
    for number in (*plan["bones"], *plan["thumb_bones"], plan["inset"], plan["thumb_inset"], plan["wrist"], plan["tip"], -0.12, 0.06, -0.04):
        if f"{number:g}" not in text:
            common.fail(f"no step types {number:g}")
    faces = len(hands.Hand(plan).build().faces)
    return [
        prove_steps(lesson),
        facts.expect("faces of the hand", faces, 118),
        facts.expect("I in Edit Mode", keys.on("Mesh", "I"), ["mesh.inset"]),
        facts.expect("Ctrl + 2", keys.on("Object Mode", "TWO", ctrl=True), ["object.subdivision_set"]),
        facts.expect("the key for the pivot", keys.on("3D View", "PERIOD"), ["VIEW3D_MT_pivot_pie"]),
        facts.expect("a pivot", [item.name for item in bpy.types.ToolSettings.bl_rna.properties["transform_pivot_point"].enum_items if item.identifier == "INDIVIDUAL_ORIGINS"], ["Individual Origins"]),
    ]


if __name__ == "__main__":
    studio.write_lesson_files(LESSON_ID, None, export, lambda lesson: [*prove_checks(lesson), *prove_facts(lesson)], {}, limits=(700_000, 0), near=0.03)
