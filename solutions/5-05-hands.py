"""Builds the hand of lesson 5-05 and the glove of its exercise, proves the checks and exports both.

Run it with `node scripts/run-blender.mjs solutions/5-05-hands.py`, then `npm run sync`.
"""

import math
import sys
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))

import common  # noqa: E402
import facts  # noqa: E402
import hands  # noqa: E402
import sculpting  # noqa: E402
import studio  # noqa: E402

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
    shapes = {stage: layers.shape(hand=plan.positions(stage)) for stage in plan.stages if stage != "done"}
    shapes["hand"] = layers.shape(hand=True)
    shapes["smooth"] = layers.shape(skin=True)
    shapes["glove"] = layers.shape(glove=True)
    common.export_build(path, layers.mesh(), shapes, layers.groups, smooth=["smooth"], clay=["smooth"])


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
    obj.scale = (0.5, 0.5, 0.5)
    bpy.context.view_layer.update()
    bad("too small", "It is 1.4 to 2.2 m high")
    return proofs


def replay():
    """The steps with their typed numbers, run with Blender's own tools. They must give the hand of the viewer."""
    common.reset_scene()
    bpy.ops.mesh.primitive_cube_add()
    obj = bpy.context.object
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.transform.resize(value=(0.5, 0.5, 0.5))
    bpy.ops.transform.resize(value=(1, 0.3, 1))
    bpy.ops.transform.translate(value=(0, 0, 0.5))

    def bisect(axis, places):
        for place in places:
            bpy.ops.mesh.select_all(action="SELECT")
            bpy.ops.mesh.bisect(plane_co=[place if number == axis else 0 for number in range(3)], plane_no=[1 if number == axis else 0 for number in range(3)])

    # A loop cut needs a window. Cuts at even places are the same.
    bisect(0, (-0.25, 0, 0.25))
    bisect(2, (1 / 3, 2 / 3))

    def choose(test):
        bpy.ops.mesh.select_all(action="DESELECT")
        bpy.ops.mesh.select_mode(type="FACE")
        bpy.ops.object.mode_set(mode="OBJECT")
        for face in obj.data.polygons:
            face.select = bool(test(face.center, face.normal))
        bpy.ops.object.mode_set(mode="EDIT")

    top = {"high": 0.9}
    choose(lambda at, _normal: at.z > top["high"])
    bpy.ops.mesh.inset(thickness=0.02, use_individual=True)

    def finger(column):
        return lambda at, normal: normal.z > 0.99 and at.z > top["high"] and max(abs(at.x - (-0.375 + 0.25 * column)), abs(at.y)) < 0.05

    for column, by in ((0, -0.12), (2, 0.06)):
        choose(finger(column))
        bpy.ops.transform.translate(value=(0, 0, by))
    top["high"] = 0.8
    # The border faces round the insets can be flat too, so take the inner ones only.
    choose(lambda at, normal: any(finger(column)(at, normal) for column in range(4)))
    for bone in (0.35, 0.3, 0.25):
        bpy.ops.mesh.extrude_region_move(TRANSFORM_OT_translate={"value": (0, 0, bone)})
    top["high"] = 1.6
    for column, by in ((0, -0.12), (3, -0.04)):
        choose(finger(column))
        bpy.ops.transform.translate(value=(0, 0, by))
    top["high"] = 1.5
    for column in range(4):
        choose(finger(column))
        bpy.ops.transform.resize(value=(0.8, 0.8, 0.8))
    choose(lambda at, normal: normal.x > 0.99 and at.z < 0.3 and at.x > 0.49)
    bpy.ops.mesh.inset(thickness=0.03)
    along = (math.cos(math.radians(45)), 0, math.sin(math.radians(45)))
    bpy.ops.mesh.extrude_region_move(TRANSFORM_OT_translate={"value": (0.2, 0, 0)})
    bpy.ops.transform.rotate(value=math.radians(-45), orient_axis="Y")
    for bone in (0.35, 0.3):
        bpy.ops.mesh.extrude_region_move(TRANSFORM_OT_translate={"value": [bone * part for part in along]})
    bpy.ops.transform.resize(value=(0.8, 0.8, 0.8))
    choose(lambda at, normal: normal.z < -0.99 and at.z < 0.01)
    bpy.ops.transform.resize(value=(0.7, 1, 1))
    bpy.ops.object.mode_set(mode="OBJECT")
    return sorted(tuple(round(part, 4) + 0.0 for part in vert.co) for vert in obj.data.vertices)


def prove_facts(lesson):
    keys = facts.Keys()
    made = replay()
    planned = sorted(tuple(round(part, 4) + 0.0 for part in point) for point in hands.Hand(hands.HAND).build().points)
    if len(made) != len(planned):
        common.fail(f"the steps give {len(made)} points, not {len(planned)}")
    left = list(planned)
    for point in made:
        near = min(left, key=lambda other: sum((a - b) ** 2 for a, b in zip(point, other)))
        if max(abs(a - b) for a, b in zip(point, near)) > 0.001:
            common.fail(f"the steps give a point at {point}, and the nearest one in the plan is {near}")
        left.remove(near)
    text = " ".join(step["text"] for step in lesson["steps"])
    plan = hands.HAND
    for number in (*plan["bones"], *plan["thumb_bones"], plan["inset"], plan["thumb_inset"], plan["wrist"], plan["tip"], -0.12, 0.06, -0.04):
        if f"{number:g}" not in text:
            common.fail(f"no step types {number:g}")
    faces = len(hands.Hand(plan).build().faces)
    return [
        "the typed numbers give the hand of the viewer, with Blender's own Inset, Extrude, Move, Rotate and Scale",
        facts.expect("faces of the hand", faces, 118),
        facts.expect("I in Edit Mode", keys.on("Mesh", "I"), ["mesh.inset"]),
        facts.expect("Ctrl + 2", keys.on("Object Mode", "TWO", ctrl=True), ["object.subdivision_set"]),
        facts.expect("the key for the pivot", keys.on("3D View", "PERIOD"), ["VIEW3D_MT_pivot_pie"]),
        facts.expect("a pivot", [item.name for item in bpy.types.ToolSettings.bl_rna.properties["transform_pivot_point"].enum_items if item.identifier == "INDIVIDUAL_ORIGINS"], ["Individual Origins"]),
    ]


if __name__ == "__main__":
    studio.write_lesson_files(LESSON_ID, None, export, lambda lesson: [*prove_checks(lesson), *prove_facts(lesson)], {}, limits=(700_000, 0), near=0.03)
