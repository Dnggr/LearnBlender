"""Builds the light arm of lesson 5-04 over a sculpt, and the leg of its exercise, proves the checks and exports both.

Run it with `node scripts/run-blender.mjs solutions/5-04-retopology.py`, then `npm run sync`.
"""

import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))

import common  # noqa: E402
import facts  # noqa: E402
import sculpting  # noqa: E402
import studio  # noqa: E402
from replay import TYPED, Replay, press  # noqa: E402

LESSON_ID = "5-04-retopology"
CLAY, LIGHT = "#B4694F", "#7FA8C9"
OFFSET = 0.012
SIDES = 8
# How high the band is that stands for a circle without faces.
THIN = 0.004
# The balls that a sculpt is melted from: the middle and half the size.
ARM = [((0, 0, 0.72), (0.1, 0.1, 0.09)), ((0, -0.012, 0.55), (0.074, 0.086, 0.17)), ((0, 0.012, 0.37), (0.056, 0.06, 0.08)), ((0, 0, 0.25), (0.062, 0.066, 0.15)), ((0, 0, 0.08), (0.042, 0.05, 0.1))]
LEG = [((0, 0, 0.86), (0.115, 0.125, 0.1)), ((0, -0.012, 0.66), (0.095, 0.108, 0.22)), ((0, -0.02, 0.45), (0.062, 0.07, 0.09)), ((0, 0.022, 0.3), (0.064, 0.08, 0.17)), ((0, 0, 0.1), (0.044, 0.052, 0.12))]
LEG_AT = 0.5
# The heights of the rings of the arm, as the steps give them.
ARM_RINGS = [0.7, 0.58, 0.45, 0.4, 0.37, 0.34, 0.24, 0.1]
# The rings of the leg: the height and the radius before the modifier pulls them in.
LEG_RINGS = [(0.84, 0.13), (0.68, 0.11), (0.54, 0.09), (0.49, 0.08), (0.455, 0.08), (0.42, 0.08), (0.3, 0.08), (0.12, 0.05)]


def sculpt(balls, name, at=0.0, voxel=0.022):
    parts = []
    for number, (middle, half) in enumerate(balls):
        obj = sculpting.add_ball(f"{name}{number}", 8, 1, (0, 0, 0))
        for vert in obj.data.vertices:
            vert.co = [middle[axis] + vert.co[axis] * half[axis] for axis in range(3)]
        parts.append(obj)
    facts.click(parts[0])
    for obj in parts:
        obj.select_set(True)
    bpy.ops.object.join()
    obj = sculpting.even_skin(bpy.context.object, voxel)
    clay = sculpting.Clay(obj)
    clay.smooth(None, 1, 0.6, 5)
    clay.put()
    obj.name = name
    obj.location.x = at
    material = bpy.data.materials.new("Clay")
    material.diffuse_color = common.linear_of(CLAY)
    material.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = common.linear_of(CLAY)
    obj.data.materials.append(material)
    bpy.context.view_layer.update()
    return obj


def tube(rings, name, target, at=0.0, sides=SIDES, wrap=True):
    """A circle of 8 points, extruded from ring to ring, with a Shrinkwrap modifier on the sculpt."""
    points = [(radius * math.cos(math.tau * side / sides), radius * math.sin(math.tau * side / sides), level) for level, radius in rings for side in range(sides)]
    faces = [(ring * sides + side, (ring + 1) * sides + side, (ring + 1) * sides + (side + 1) % sides, ring * sides + (side + 1) % sides) for ring in range(len(rings) - 1) for side in range(sides)]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(points, [], faces)
    obj = bpy.data.objects.new(name, mesh)
    obj.location.x = at
    bpy.context.scene.collection.objects.link(obj)
    if wrap:
        modifier = obj.modifiers.new("Shrinkwrap", "SHRINKWRAP")
        modifier.target = target
        modifier.wrap_mode = "ABOVE_SURFACE"
        modifier.offset = OFFSET
    bpy.context.view_layer.update()
    return obj


def wrapped(obj):
    mesh = obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
    return np.array([tuple(obj.matrix_world @ vert.co) for vert in mesh.vertices])


def scene():
    common.reset_scene()
    return sculpt(ARM, "ArmSculpt"), sculpt(LEG, "LegSculpt", LEG_AT)


def add_circle(at=0.0, level=0.7, radius=0.11):
    """Add > Mesh > Circle, with these numbers in its panel."""
    bpy.ops.object.select_all(action="DESELECT")
    bpy.ops.mesh.primitive_circle_add(vertices=SIDES, radius=radius, location=(at, 0, level))
    # The point of the circle is at its middle, so the learner has it there too.
    return bpy.context.object


def follow(lesson, build=None, then=None):
    """The steps from the circle to the finished arm, with the keys and numbers of their texts."""
    arm_clay, leg_clay = scene()
    replay = Replay(lesson, build, leave=("arm_clay", "leg_clay", "ArmSculpt", "LegSculpt"), then=then)

    def name():
        bpy.context.object.name = "Arm"

    def shrinkwrap():
        bpy.ops.object.modifier_add(type="SHRINKWRAP")

    def target():
        bpy.context.object.modifiers[0].target = arm_clay

    def above():
        bpy.context.object.modifiers[0].wrap_mode = "ABOVE_SURFACE"
        bpy.context.object.modifiers[0].offset = OFFSET

    def edit():
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_mode(type="VERT")
        bpy.ops.mesh.select_all(action="SELECT")

    def on_cage():
        bpy.context.object.modifiers[0].show_on_cage = True

    def nothing():
        bpy.ops.mesh.select_all(action="DESELECT")

    def outward():
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.mesh.normals_make_consistent(inside=False)

    def apply():
        bpy.ops.object.mode_set(mode="OBJECT")
        bpy.ops.object.modifier_apply(modifier="Shrinkwrap")

    def hide():
        # H needs a window. This is what it does with the object that was clicked.
        facts.click(arm_clay)
        arm_clay.hide_set(True)

    replay.step(2, add_circle).step(3, name).step(4, shrinkwrap).step(5, target).step(6, above).step(7, edit).step(8, on_cage)
    for number in range(9, 15):
        replay.step(number)
    replay.step(15, nothing).step(16).step(17, outward).step(18, apply)
    arm = bpy.context.object
    replay.step(19, hide)
    return replay, arm


def export(path):
    lesson, stages = common.load_lesson(LESSON_ID), {}

    def keep(step):
        """The points of the arm as its modifier shows them, ring by ring from the top, each from the right side on."""
        obj = bpy.data.objects["Arm"] if "Arm" in bpy.data.objects else bpy.context.object
        obj.update_from_editmode()
        points = wrapped(obj)
        height = np.array([tuple(obj.matrix_world @ vert.co) for vert in obj.data.vertices])[:, 2]
        side = np.round(np.arctan2(points[:, 1], points[:, 0]) / math.tau * SIDES).astype(int) % SIDES
        # The points themselves are not where the modifier shows them, but each ring of them lies at one height.
        ring = np.array([int(np.argmin([abs(level - each) for each in ARM_RINGS])) for level in height])
        order = np.lexsort((side, ring))
        if sorted(zip(ring.tolist(), side.tolist())) != [(one, other) for one in range(len(points) // SIDES) for other in range(SIDES)]:
            common.fail(f"{step['id']}: the points of the arm are not rings of {SIDES} at the heights {ARM_RINGS}")
        stages.setdefault(step["model"], points[order])

    follow(lesson, then=keep)
    arm_clay, leg_clay = scene()
    arm, leg = tube([(level, 0.07) for level in ARM_RINGS], "Arm", arm_clay), tube(LEG_RINGS, "Leg", leg_clay, LEG_AT)
    layers = sculpting.Layers()
    layers.add("arm_clay", arm_clay, core=(0, 0, 0.4))
    layers.add("leg_clay", leg_clay, core=(LEG_AT, 0, 0.45))
    names = ["top", "upper", "above", "elbow_a", "elbow_b", "lower", "wrist"]
    first = sum(layers.sizes.values())
    rings = {f"ring_{number + 1}": range(first + number * SIDES, first + (number + 1) * SIDES) for number in range(len(ARM_RINGS))}
    layers.add("arm", arm, {name: range(number * SIDES, (number + 1) * SIDES) for number, name in enumerate(names)}, core=(0, 0, 0.7))
    layers.add("leg", leg, core=(LEG_AT, 0, 0.45))

    def shape(points):
        """The arm with so many rings. The other rings are still in the last one."""
        count = len(points) // SIDES
        made = np.concatenate([points] + [points[-SIDES:]] * (len(ARM_RINGS) - count))
        if count == 1:
            # One ring has no face, so nothing of it would show. A second one is just below it.
            made[SIDES:, 2] -= THIN
        return made

    both = {"arm_clay": True, "leg_clay": True}
    shapes = {"clay": layers.shape(**both), **{name: layers.shape(**both, arm=shape(points)) for name, points in stages.items() if name != "alone"}}
    shapes["alone"] = layers.shape(leg_clay=True, arm=shape(stages["arm"]))
    shapes["leg"] = layers.shape(leg_clay=True, leg=wrapped(leg))
    coat = {"color": CLAY, "metallic": 0, "roughness": 0.7}
    light = {"color": LIGHT, "metallic": 0, "roughness": 0.6}
    paints = {name: {"*": light, "arm_clay": coat, "leg_clay": coat} for name in shapes}
    common.export_build(
        path, layers.mesh(), shapes, layers.groups, paints=paints, vertex_groups=rings,
        smooth=list(shapes), clay_groups=["arm_clay", "leg_clay"],
        objects={"arm_sculpt": ["arm_clay"], "leg_sculpt": ["leg_clay"], "arm_mesh": names, "leg_mesh": ["leg"]},
    )


def exercise(rings=LEG_RINGS, sides=SIDES, wrap=True):
    _arm, leg_clay = scene()
    return tube(rings, "Leg", leg_clay, LEG_AT, sides, wrap)


def by_hint(lesson, select="VERT"):
    """The leg with the numbers of the last hint."""
    _arm, leg_clay = scene()
    text = lesson["hints"][2]
    said = "Vertices 8, Radius 0.13, Location X 0.5, Location Z 0.84"
    downs = [float(number) for number in text.split("each with E and Z: ")[1].split(". ")[0].split(", ")]
    if said not in text or "Tab, 1, A" not in text or "After the first two, press S and type 0.8. After the last one, press S and type 0.6" not in text:
        common.fail("the last hint says something else than what is proven here")
    obj = add_circle(LEG_AT, 0.84, 0.13)
    obj.name = "Leg"
    modifier = obj.modifiers.new("Shrinkwrap", "SHRINKWRAP")
    modifier.target, modifier.wrap_mode, modifier.offset = leg_clay, "ABOVE_SURFACE", OFFSET
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.select_mode(type=select)
    for number, down in enumerate(downs):
        press("E", "Z", down)
        if number in (0, 1, len(downs) - 1):
            press("S", None, 0.8 if number < 2 else 0.6)
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.object.mode_set(mode="OBJECT")
    return obj


def edit(obj, change):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    change(bm)
    bm.to_mesh(obj.data)
    bm.free()


def prove_checks(lesson):
    proofs = studio.Proofs(lesson)
    good, bad = proofs.good, proofs.bad
    obj = exercise()
    good("a light leg")
    facts.click(obj)
    bpy.ops.object.mode_set(mode="EDIT")
    good("still in Edit Mode")
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.modifier_apply(modifier="Shrinkwrap")
    good("with the modifier applied")
    exercise(sides=10)
    good("with ten sides")
    by_hint(lesson)
    good("with the numbers of the last hint")
    by_hint(lesson, "FACE")
    bad("the same in face select", "It has 40 to 120 faces", "Every face", "The faces point outward", "It has no holes", "No double points", "It lies on the sculpt", "Three rings")

    exercise(wrap=False)
    bad("without Shrinkwrap", "It lies on the sculpt")
    exercise([ring for number, ring in enumerate(LEG_RINGS) if number not in (3, 5)])
    bad("one ring at the knee", "Three rings")
    exercise(LEG_RINGS[:6])
    bad("only down to the knee", "It lies on the sculpt", "Three rings")
    exercise([(0.84 - 0.72 * step / 24, 0.12) for step in range(25)], 16)
    bad("too many faces", "It has 40 to 120 faces")
    obj = exercise()
    facts.click(obj)
    bpy.ops.object.modifier_apply(modifier="Shrinkwrap")
    obj.modifiers.new("Triangulate", "TRIANGULATE")
    bpy.ops.object.modifier_apply(modifier="Triangulate")
    bad("triangles", "Every face has four corners")
    obj = exercise()
    edit(obj, lambda bm: bmesh.ops.delete(bm, geom=[min(bm.faces, key=lambda face: abs(face.calc_center_median().z - 0.65))], context="FACES"))
    bad("a face is missing", "It has no holes")
    obj = exercise()
    edit(obj, lambda bm: bmesh.ops.duplicate(bm, geom=[*bm.verts, *bm.edges, *bm.faces]))
    bad("everything is there twice", "It has no holes", "No double points")
    obj = exercise()
    obj.data.flip_normals()
    bad("inside out", "The faces point outward")
    _arm, leg_clay = scene()
    leg_clay.name = "Leg"
    copy = leg_clay.copy()
    copy.name = "LegSculpt"
    bpy.context.scene.collection.objects.link(copy)
    bad("the sculpt itself", "It has 40 to 120 faces")
    return proofs


def prove_facts(lesson):
    keys = facts.Keys()
    names = {prop.identifier: prop for prop in bpy.types.ShrinkwrapModifier.bl_rna.properties}
    arm_clay, leg_clay = scene()
    counts = {obj.name: len(obj.data.polygons) for obj in (arm_clay, leg_clay)}
    build = json.loads((common.repo_root() / "lessons" / "assets" / LESSON_ID / "build.json").read_text())
    replay, light = follow(lesson, build)
    arm_clay = bpy.data.objects["ArmSculpt"]
    off = max((arm_clay.closest_point_on_mesh(point)[1] - Vector(point)).length for point in wrapped(light).tolist())
    fit = f"faces of the sculpts: {counts}, of the light arm: {len(light.data.polygons)}, which is at most {off:.4f} m off"
    facts.load_starter(lesson)
    loaded = common.assert_objects_selected(lesson["steps"][0], {"arm_sculpt": "ArmSculpt", "leg_sculpt": "LegSculpt"}, "step 1, after the button")
    return [
        loaded,
        facts.expect("the fields", [names[field].name for field in ("target", "wrap_mode", "offset")], ["Target", "Snap Mode", "Offset"]),
        facts.expect("the Snap Mode", [item.name for item in names["wrap_mode"].enum_items][-1], "Above Surface"),
        facts.expect("E in Edit Mode", keys.on("Mesh", "E"), ["view3d.edit_mesh_extrude_move_normal"]),
        facts.expect("H in Object Mode", keys.on("Object Mode", "H"), ["object.hide_view_set"]),
        replay.line(),
        fit,
    ]


def starter():
    return list(scene())


if __name__ == "__main__":
    studio.write_lesson_files(LESSON_ID, starter, export, lambda lesson: [*prove_checks(lesson), *prove_facts(lesson)], {}, limits=(850_000, 0), near=0.02)
