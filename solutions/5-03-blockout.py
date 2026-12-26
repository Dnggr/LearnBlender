"""Builds the blockout of lesson 5-03 and the dwarf of its exercise, proves the checks and exports the shapes.

Run it with `node scripts/run-blender.mjs solutions/5-03-blockout.py`, then `npm run sync`.
"""

import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))

import body  # noqa: E402
import common  # noqa: E402
import facts  # noqa: E402
import sculpting  # noqa: E402
import studio  # noqa: E402

LESSON_ID = "5-03-blockout"
HEAD = 0.24
# What the steps type for a part, on a new cube of 2 m: S, S on an axis, and G on an axis. And how much narrower the
# lower face gets. The rest of the parts are placed by eye.
TYPED = {
    "head": (2, [("S", None, 0.12), ("S", "X", 0.8), ("G", "Z", 1.68)], None),
    "torso": (4, [("S", None, 0.2), ("S", "Y", 0.6), ("S", "Z", 1.05), ("G", "Z", 1.25)], None),
    "pelvis": (6, [("S", None, 0.16), ("S", "Y", 0.7), ("S", "Z", 0.55), ("G", "Z", 0.94)], None),
    "neck": (6, [("S", None, 0.05), ("G", "Z", 1.51)], None),
    "thigh": (7, [("S", None, 0.08), ("S", "Z", 2.5), ("G", "X", 0.1), ("G", "Z", 0.65)], None),
    "foot": (9, [("S", None, 0.055), ("S", "Y", 2.5), ("G", "X", 0.1), ("G", "Y", -0.05), ("G", "Z", 0.055)], None),
    "upper_arm": (11, [("S", None, 0.05), ("S", "Z", 3), ("G", "X", 0.32), ("G", "Z", 1.31)], None),
}


def guide():
    """A ladder of 1.8 m behind the body. From one rung to the next is one head."""
    bm = bmesh.new()

    def bar(middle, half):
        made = bmesh.ops.create_cube(bm, size=2)["verts"]
        for vert in made:
            vert.co = [middle[axis] + vert.co[axis] * half[axis] for axis in range(3)]

    for x in (-0.75, 0.75):
        bar((x, 0.4, 0.9), (0.012, 0.012, 0.9))
    level = 1.8
    while level > 0.01:
        bar((0, 0.4, level - 0.006), (0.738, 0.006, 0.006))
        level -= HEAD
    mesh = bpy.data.meshes.new("Guide")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new("Guide", mesh)
    bpy.context.scene.collection.objects.link(obj)
    bpy.context.view_layer.update()
    return obj


def export(path):
    common.reset_scene()
    layers = sculpting.Layers()
    ladder = guide()
    layers.add("guide", ladder)
    plain = {}
    for name, (half, middle, lean, _below) in body.HUMAN.items():
        both = middle[0] != 0
        obj = body.body({name: body.HUMAN[name]}, name, mirror=False)
        layers.add(name, obj, core=middle)
        plain[name] = [tuple(corner) for corner in body.box((half, middle, lean, 1))]
        if both:
            obj.data.transform(np.diag([-1, 1, 1, 1]).tolist())
            obj.data.flip_normals()
            layers.add(f"copy_{name}", obj, core=(-middle[0], *middle[1:]))
    common.reset_scene()
    layers.add("dwarf", facts_mesh(body.body(body.DWARF, "Dwarf")), core=(0, 0, 0.65))

    def shape(*parts, **more):
        return layers.shape(guide=True, **{part: True for part in parts}, **more)

    middle_parts = ["head", "torso", "pelvis", "neck"]
    leg, arm = ["thigh", "shin", "foot"], ["upper_arm", "forearm", "hand"]

    def with_copies(parts):
        return [*parts, *(f"copy_{part}" for part in parts)]

    shapes = {
        "guide": shape(),
        "cube": shape(head=plain["head"]),
        "head": shape("head"),
        "torso_plain": shape("head", torso=plain["torso"]),
        "torso": shape("head", "torso"),
        "middle": shape(*middle_parts),
        "thigh": shape(*middle_parts, "thigh"),
        "shin": shape(*middle_parts, "thigh", "shin"),
        "leg": shape(*middle_parts, *leg),
        "legs": shape(*middle_parts, *with_copies(leg)),
        "upper": shape(*middle_parts, *with_copies([*leg, "upper_arm"])),
        "body": shape(*middle_parts, *with_copies([*leg, *arm])),
        "dwarf": layers.shape(dwarf=True),
    }
    copies = {
        "legs": [f"copy_{part}" for part in leg],
        "upper": [f"copy_{part}" for part in [*leg, "upper_arm"]],
        "body": [f"copy_{part}" for part in [*leg, *arm]],
    }
    objects = {"ladder": ["guide"], "person": [name for name in layers.groups if name not in ("guide", "dwarf")], "dwarf": ["dwarf"]}
    common.export_build(path, layers.mesh(), shapes, layers.groups, by_modifier=copies, objects=objects)


def facts_mesh(obj):
    """The object with what its modifiers make, as mesh."""
    mesh = bpy.data.meshes.new_from_object(obj.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    obj.modifiers.clear()
    obj.data = mesh
    return obj


def changed(**parts):
    """The dwarf with some parts otherwise: a function of the plan of the part, or None to leave it out."""
    plan = dict(body.DWARF)
    for name, change in parts.items():
        if change is None:
            del plan[name]
        else:
            plan[name] = change(*plan[name])
    common.reset_scene()
    return body.body(plan, "Dwarf")


def prove_checks(lesson):
    proofs = studio.Proofs(lesson)
    good, bad = proofs.good, proofs.bad
    changed()
    good("a dwarf")
    facts.click(changed())
    bpy.ops.object.mode_set(mode="EDIT")
    good("still in Edit Mode")
    facts_mesh(changed())
    good("with the modifier applied")

    common.reset_scene()
    body.body(body.HUMAN, "Dwarf")
    bad("a human", "It is 1.2 to 1.4 m high", "Its head is large", "Its shoulders and arms")
    changed().modifiers.clear()
    bad("only one arm and one leg", "Both sides", "It has two legs", "An arm hangs", "Its shoulders and arms")
    common.reset_scene()
    close = {name: (half, (middle[0] * 0.5, *middle[1:]), 0, below) if "arm" in name or name == "hand" else (half, middle, lean, below) for name, (half, middle, lean, below) in body.DWARF.items()}
    body.body(close, "Dwarf")
    bad("arms that touch the body", "An arm hangs", "Its shoulders and arms")
    changed(head=lambda half, middle, lean, below: ((0.08, 0.09, 0.17), middle, lean, below))
    bad("a small head", "Its head is large")
    changed(foot=lambda half, middle, lean, below: (half, (middle[0], middle[1], middle[2] + 0.1), lean, below), shin=None)
    bad("nothing under the legs", "It stands")
    obj = changed()
    obj.scale = (1.1, 1.1, 1.0)
    bpy.context.view_layer.update()
    bad("a scale that is not applied", "The scale is applied")
    return proofs


def prove_facts(lesson):
    proofs = []
    # The numbers of the steps, with Blender's own Scale and Move on a new cube in Edit Mode.
    for name, (number, typed, _rest) in TYPED.items():
        common.reset_scene()
        bpy.ops.object.add(type="MESH")
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.primitive_cube_add()
        text = " ".join(step["text"] for step in lesson["steps"][number - 1 : number + 1])
        for key, axis, value in typed:
            words = f"{key}{f', then {axis}' if axis else ''}, type {value:g}"
            if words not in text:
                common.fail(f"step {number} does not say: {words}")
            if key == "S":
                bpy.ops.transform.resize(value=[value if axis in (None, letter) else 1 for letter in "XYZ"])
            else:
                bpy.ops.transform.translate(value=[value if letter == axis else 0 for letter in "XYZ"])
        bpy.ops.object.mode_set(mode="OBJECT")
        points = [vert.co for vert in bpy.context.object.data.vertices]
        half, middle, _lean, _below = body.HUMAN[name]
        for axis in range(3):
            low, high = (pick(point[axis] for point in points) for pick in (min, max))
            if abs((high - low) / 2 - half[axis]) > 1e-4 or abs((high + low) / 2 - middle[axis]) > 1e-4:
                common.fail(f"{name}: the typed numbers give {(high - low) / 2:.4f} at {(high + low) / 2:.4f} on {'XYZ'[axis]}, not {half[axis]} at {middle[axis]}")
        proofs.append(f"the numbers for the {name} give its box")
    common.reset_scene()
    human = body.body(body.HUMAN)
    high = max((human.matrix_world @ Vector(corner)).z for corner in human.evaluated_get(bpy.context.evaluated_depsgraph_get()).bound_box)
    proofs.append(facts.expect("the height of the body", round(high, 3), 1.8))
    proofs.append(facts.expect("heads in it", round(high / HEAD, 2), 7.5))
    names = {prop.identifier: prop.name for prop in bpy.types.MirrorModifier.bl_rna.properties}
    proofs.append(facts.expect("the setting", names["use_bisect_axis"], "Bisect Axis"))
    keys = facts.Keys()
    proofs.append(facts.expect("Shift + A in Edit Mode", keys.on("Mesh", "A", shift=True), ["VIEW3D_MT_mesh_add"]))
    proofs.append(facts.expect("Shift + D in Edit Mode", keys.on("Mesh", "D", shift=True), ["mesh.duplicate_move"]))
    proofs.append(facts.expect("L in Edit Mode", keys.on("Mesh", "L"), ["mesh.select_linked_pick"]))
    return proofs


def starter():
    common.reset_scene()
    return [guide()]


if __name__ == "__main__":
    studio.write_lesson_files(LESSON_ID, starter, export, lambda lesson: [*prove_checks(lesson), *prove_facts(lesson)], {})
