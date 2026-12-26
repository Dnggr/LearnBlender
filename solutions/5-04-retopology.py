"""Builds the light arm of lesson 5-04 over a sculpt, and the leg of its exercise, proves the checks and exports both.

Run it with `node scripts/run-blender.mjs solutions/5-04-retopology.py`, then `npm run sync`.
"""

import math
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))

import common  # noqa: E402
import facts  # noqa: E402
import panels  # noqa: E402
import sculpting  # noqa: E402
import studio  # noqa: E402

LESSON_ID = "5-04-retopology"
CLAY, LIGHT = "#B4694F", "#7FA8C9"
OFFSET = 0.012
SIDES = 8
# The balls that a sculpt is melted from: the middle and half the size.
ARM = [((0, 0, 0.72), (0.1, 0.1, 0.09)), ((0, -0.012, 0.55), (0.074, 0.086, 0.17)), ((0, 0.012, 0.37), (0.056, 0.06, 0.08)), ((0, 0, 0.25), (0.062, 0.066, 0.15)), ((0, 0, 0.08), (0.042, 0.05, 0.1))]
LEG = [((0, 0, 0.86), (0.115, 0.125, 0.1)), ((0, -0.012, 0.66), (0.095, 0.108, 0.22)), ((0, -0.02, 0.45), (0.062, 0.07, 0.09)), ((0, 0.022, 0.3), (0.064, 0.08, 0.17)), ((0, 0, 0.1), (0.044, 0.052, 0.12))]
LEG_AT = 0.5
# The rings: the height and the radius that the steps give them before the modifier pulls them in.
ARM_RINGS = [(0.7, 0.11), (0.58, 0.09), (0.45, 0.08), (0.4, 0.07), (0.37, 0.07), (0.34, 0.07), (0.24, 0.07), (0.1, 0.05)]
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
    points = [(radius * math.cos(math.tau * (side + 0.5) / sides), radius * math.sin(math.tau * (side + 0.5) / sides), level) for level, radius in rings for side in range(sides)]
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


def export(path):
    arm_clay, leg_clay = scene()
    arm, leg = tube(ARM_RINGS, "Arm", arm_clay), tube(LEG_RINGS, "Leg", leg_clay, LEG_AT)
    layers = sculpting.Layers()
    layers.add("arm_clay", arm_clay, core=(0, 0, 0.4))
    layers.add("leg_clay", leg_clay, core=(LEG_AT, 0, 0.45))
    names = ["top", "upper", "above", "elbow_a", "elbow_b", "lower", "wrist"]
    layers.add("arm", arm, {name: range(number * SIDES, (number + 1) * SIDES) for number, name in enumerate(names)}, core=(0, 0, 0.7))
    layers.add("leg", leg, core=(LEG_AT, 0, 0.45))
    loose = np.array([tuple(vert.co) for vert in arm.data.vertices])
    snug = wrapped(arm)

    def upto(count, points=snug):
        """The arm with so many rings. The other rings are still in the last one."""
        made = points.copy()
        for ring in range(count, len(ARM_RINGS)):
            made[ring * SIDES : (ring + 1) * SIDES] = made[(count - 1) * SIDES : count * SIDES]
        return made

    def circle(points):
        """One ring has no face, so nothing of it would show. A second one is just below it."""
        made = upto(1, points)
        made[SIDES:, 2] -= 0.004
        return made

    both = {"arm_clay": True, "leg_clay": True}
    shapes = {
        "clay": layers.shape(**both),
        "circle": layers.shape(**both, arm=circle(loose)),
        "snug": layers.shape(**both, arm=circle(snug)),
        "two": layers.shape(**both, arm=upto(2)),
        "three": layers.shape(**both, arm=upto(3)),
        "elbow": layers.shape(**both, arm=upto(6)),
        "arm": layers.shape(**both, arm=snug),
        "alone": layers.shape(leg_clay=True, arm=snug),
        "leg": layers.shape(leg_clay=True, leg=wrapped(leg)),
    }
    coat = {"color": CLAY, "metallic": 0, "roughness": 0.7}
    light = {"color": LIGHT, "metallic": 0, "roughness": 0.6}
    paints = {name: {"*": light, "arm_clay": coat, "leg_clay": coat} for name in shapes}
    common.export_build(
        path, layers.mesh(), shapes, layers.groups, paints=paints,
        smooth=list(shapes), clay_groups=["arm_clay", "leg_clay"],
        objects={"arm_sculpt": ["arm_clay"], "leg_sculpt": ["leg_clay"], "arm_mesh": names, "leg_mesh": ["leg"]},
    )


def exercise(rings=LEG_RINGS, sides=SIDES, wrap=True):
    _arm, leg_clay = scene()
    return tube(rings, "Leg", leg_clay, LEG_AT, sides, wrap)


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
    light = tube(ARM_RINGS, "Arm", arm_clay)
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
        fit,
    ]


def prove_panels(lesson):
    """The Properties editor in the steps is what Blender has after them, and before Apply. Returns a summary line."""
    arm_clay, _leg_clay = scene()

    def arm(rings, on_cage=False):
        def build():
            if "Arm" in bpy.data.objects:
                bpy.data.objects.remove(bpy.data.objects["Arm"])
            obj = tube(ARM_RINGS[:rings], "Arm", arm_clay)
            obj.modifiers[0].show_on_cage = on_cage
            facts.click(obj)

        return build

    return panels.assert_panels(lesson, {"s3": arm(1), "s4": arm(2, on_cage=True), "s9": arm(len(ARM_RINGS), on_cage=True)})


def starter():
    return list(scene())


if __name__ == "__main__":
    studio.write_lesson_files(LESSON_ID, starter, export, lambda lesson: [*prove_checks(lesson), *prove_facts(lesson), prove_panels(lesson)], {}, limits=(700_000, 0), near=0.02)
