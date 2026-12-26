"""Builds the fire fighter of lesson 5-07 and another one for its exercise, proves the checks and exports both.

Run it with `node scripts/run-blender.mjs solutions/5-07-fire-fighter.py`, then `npm run sync`.
"""

import math
import re
import sys
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))

import common  # noqa: E402
import facts  # noqa: E402
import fighter  # noqa: E402
import sculpting  # noqa: E402
import studio  # noqa: E402

LESSON_ID = "5-07-fire-fighter"
MIRRORED = ("torso", "thigh", "leg", "boots", "shoulder", "arm", "hand", "neck", "head", "eyes", "flame")


def paint_of(part):
    """The site draws no light that comes out of a face, so fire and eyes only have their color there."""
    return {"color": fighter.COLORS[part], "metallic": 0, "roughness": 0.8}


def dressed(obj, groups):
    """A material for each color, and the faces that wear it."""
    names = {}
    for part, faces in groups.items():
        color = fighter.COLORS[part]
        if color not in names:
            material = bpy.data.materials.new(part.capitalize())
            shader = material.node_tree.nodes["Principled BSDF"]
            shader.inputs["Base Color"].default_value = common.linear_of(color)
            shader.inputs["Roughness"].default_value = 0.8
            if part in ("hair", "flame", "eyes"):
                shader.inputs["Emission Color"].default_value = common.linear_of(color)
                shader.inputs["Emission Strength"].default_value = 1.2
            obj.data.materials.append(material)
            names[color] = len(obj.data.materials) - 1
        for number in faces:
            obj.data.polygons[number].material_index = names[color]
    return obj


def layered(layers, grown, prefix=""):
    """The half and what the mirror makes of it, as two layers with the same groups."""
    half = grown.mesh("flame")
    layers.add(prefix + "half", half, {prefix + name: faces for name, faces in grown.groups.items()}, core=(0, 0, 1))
    other = half.copy()
    other.data = half.data.copy()
    other.data.flip_normals()
    for vert in other.data.vertices:
        vert.co.x *= -1
    bpy.context.scene.collection.objects.link(other)
    # Flipping turns each ring of corners round, and the faces keep their order.
    layers.add(prefix + "copy", other, {f"{prefix}copy_{name}": faces for name, faces in grown.groups.items()}, core=(0, 0, 1))


def flipped(points):
    return [(-x, y, z) for x, y, z in points]


def export(path):
    common.reset_scene()
    grown = fighter.fighter()
    layers = sculpting.Layers()
    layered(layers, grown)
    own = fighter.fighter(fighter.BRUTE, "Own")
    layered(layers, own, "own_")

    def both(stage):
        points = grown.positions(stage)
        return layers.shape(half=points, copy=flipped(points))

    shapes = {"block": both("block"), "cuts": both("cuts"), "half": layers.shape(half=grown.positions("cuts")), "mirrored": both("cuts")}
    shapes.update({stage: both(stage) for stage in MIRRORED})
    shapes["finished"] = both("flame")
    points = own.positions("flame")
    shapes["own"] = layers.shape(own_half=points, own_copy=flipped(points))
    copies = [f"copy_{name}" for name in grown.groups]
    paints = {name: paint_of(name) for name in grown.groups}
    paints.update({f"copy_{name}": paint for name, paint in list(paints.items())})
    paints.update({f"own_{name}": paint for name, paint in list(paints.items())})
    common.export_build(
        path, layers.mesh(), shapes, layers.groups,
        by_modifier={name: copies for name in ("mirrored", *MIRRORED, "finished")}, paints={"finished": paints, "own": paints},
        between={"cuts": {"mirrored": ["half"]}},
    )


def exercise(change=None, dress=True, **other):
    common.reset_scene()
    grown = fighter.fighter({**fighter.BRUTE, **other})
    if dress:
        dressed(grown.obj, grown.groups)
    if change:
        change(grown.obj)
    facts.click(grown.obj)
    bpy.context.view_layer.update()
    return grown.obj


def prove_checks(lesson):
    proofs = studio.Proofs(lesson)
    good, bad = proofs.good, proofs.bad
    exercise()
    good("another fighter")
    bpy.ops.object.mode_set(mode="EDIT")
    good("still in Edit Mode")
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.modifier_apply(modifier="Mirror")
    good("with the modifier applied")
    common.reset_scene()
    grown = fighter.fighter()
    dressed(grown.obj, grown.groups)
    good("the fighter of the steps")

    exercise(up=1.4, leg=(0.6, 0.04, 0.04, 0.27))
    bad("too high", "It is 1.6 to 2.05 m high")
    exercise(leg_gap=0.001, sole=1.6, ankle=1.1)
    bad("legs that touch", "It has two legs", "The surface is closed")
    exercise(arm_turn=80)
    bad("arms at the body", "The arms stand away")
    exercise(lambda obj: obj.modifiers.clear())
    bad("without the mirror", "It stands on the ground", "Both sides are alike", "The surface is closed", "It has two legs", "The arms stand away")

    def subdivide(obj):
        obj.modifiers.new("Subdivision", "SUBSURF").levels = 2

    exercise(subdivide)
    bad("Subdivision Surface left on", "It has 1500 triangles or fewer")
    exercise(dress=False)
    bad("without materials", "It has at least four materials", "Every material")

    def button(obj):
        bpy.ops.mesh.primitive_cube_add(size=0.04, location=(0.1, -0.2, 0.9))
        cube = bpy.context.object
        cube.data.materials.append(obj.data.materials[0])
        facts.click(obj)
        cube.select_set(True)
        bpy.ops.object.join()

    exercise(button)
    bad("a part that is not joined", "It is one piece")
    exercise(lambda obj: obj.data.flip_normals())
    bad("inside out", "The faces point outward")

    def scaled(obj):
        obj.scale = (1.05, 1.05, 1.05)

    exercise(scaled)
    bad("a scale that is not applied", "The scale is applied")
    exercise(leg=(0.05, 0.2, 0.2, 0.15))
    bad("legs without knees", "Three rings")
    return proofs


def prove_facts(lesson):
    text = " ".join(step["text"] for step in lesson["steps"])
    typed = {float(number) for number in re.findall(r"-?\d+(?:\.\d+)?", text)}
    plan = fighter.FIGHTER
    numbers = set()
    for value in plan.values():
        numbers |= set(value if isinstance(value, tuple) else (value,))
    missing = sorted(numbers - typed)
    if missing:
        common.fail(f"no step types {missing}")
    common.reset_scene()
    grown = fighter.fighter()
    obj = grown.obj
    graph = bpy.context.evaluated_depsgraph_get()
    mesh = obj.evaluated_get(graph).to_mesh()
    triangles = sum(len(face.vertices) - 2 for face in mesh.polygons)
    head = max(place[2] for place in grown.stages["head"]) - min(place[2] for place in grown.stages["block"])
    high = max(place[2] for place in grown.stages["flame"]) - min(place[2] for place in grown.stages["flame"])
    inset = bpy.ops.mesh.inset.get_rna_type().properties
    # What the site shows as the mirror's half is what the modifier makes.
    ours = {tuple(round(value, 4) + 0.0 for value in point) for points in (grown.stages["flame"], flipped(grown.stages["flame"])) for point in points}
    theirs = {tuple(round(value, 4) + 0.0 for value in vert.co) for vert in mesh.vertices}
    if ours != theirs:
        common.fail("the mirrored half of the viewer is not what the modifier makes")
    inner = [face for face in obj.data.polygons if all(abs(obj.data.vertices[vert].co.x) < 1e-6 for vert in face.vertices)]
    return [
        "every number of the plan is in a step, and Blender's own tools made the fighter",
        facts.expect("triangles", triangles, 696),
        facts.expect("faces in the middle, where the mirror is", len(inner), 0),
        facts.expect("the setting of Inset", inset["use_boundary"].name, "Boundary"),
        facts.expect("the overlay", bpy.types.View3DOverlay.bl_rna.properties["show_stats"].name, "Show Statistics"),
        f"high: {high:.2f} m, and {head + 0:.2f} m from the hips to the skull, turned by {math.degrees(math.radians(plan['arm_turn'])):.0f} degrees at the arm",
    ]


if __name__ == "__main__":
    studio.write_lesson_files(LESSON_ID, None, export, lambda lesson: [*prove_checks(lesson), *prove_facts(lesson)], {}, limits=(900_000, 0), near=0.02)
