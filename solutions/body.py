"""A body from boxes, for the lessons of level 5 that build a character.

`HUMAN` and `DWARF` are lists of boxes. Each has the keys that a learner presses for it: the half size after S, how far
it moves with G, and how far it leans, seen from the front. The arms and legs are only on the right side of X, where the
Mirror modifier takes them from.
"""

import math

import bmesh
import bpy

import common
import facts

# name: (half size, middle, lean in degrees, how much narrower the bottom is, on X and Y)
HUMAN = {
    "head": ((0.096, 0.12, 0.12), (0, 0, 1.68), 0, 0.8),
    "torso": ((0.2, 0.12, 0.21), (0, 0, 1.25), 0, 0.75),
    "pelvis": ((0.16, 0.112, 0.088), (0, 0, 0.94), 0, 1),
    "neck": ((0.05, 0.05, 0.05), (0, 0, 1.51), 0, 1),
    "thigh": ((0.08, 0.08, 0.2), (0.1, 0, 0.65), 0, 0.8),
    "shin": ((0.072, 0.072, 0.18), (0.1, 0, 0.265), 0, 0.8),
    "foot": ((0.055, 0.1375, 0.055), (0.1, -0.05, 0.055), 0, 1),
    "upper_arm": ((0.05, 0.05, 0.15), (0.32, 0, 1.31), 40, 1),
    "forearm": ((0.045, 0.045, 0.135), (0.51, 0, 1.085), 40, 1),
    "hand": ((0.0224, 0.0448, 0.08), (0.655, 0, 0.915), 40, 1),
}
DWARF = {
    "head": ((0.16, 0.16, 0.17), (0, -0.02, 1.13), 0, 0.9),
    "torso": ((0.25, 0.17, 0.2), (0, 0, 0.77), 0, 0.85),
    "pelvis": ((0.21, 0.15, 0.09), (0, 0, 0.49), 0, 0.9),
    "thigh": ((0.09, 0.1, 0.1), (0.12, 0, 0.315), 0, 0.9),
    "shin": ((0.08, 0.085, 0.08), (0.13, 0, 0.15), 0, 0.9),
    "foot": ((0.085, 0.15, 0.045), (0.135, -0.05, 0.045), 0, 1),
    "upper_arm": ((0.075, 0.08, 0.13), (0.36, 0, 0.82), 35, 0.9),
    "forearm": ((0.08, 0.085, 0.12), (0.5, -0.01, 0.615), 35, 0.9),
    "hand": ((0.05, 0.08, 0.075), (0.605, -0.02, 0.46), 35, 0.9),
}


def box(plan):
    """The eight corners of a box, the lower four first."""
    (wide, deep, high), middle, lean, below = plan
    turn = math.radians(lean)
    corners = []
    for up in (-1, 1):
        share = below if up < 0 else 1
        for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            across, along = x * wide * share, up * high
            # Leaning, the lower end goes outward, away from the body.
            corners.append((
                middle[0] + across * math.cos(turn) - along * math.sin(turn),
                middle[1] + y * deep * share,
                middle[2] + across * math.sin(turn) + along * math.cos(turn),
            ))
    return corners


BOX_FACES = [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]


def body(plan, name="Body", mirror=True):
    """All boxes in one object with its origin at the ground, and the Mirror modifier with Bisect.

    Clipping stays off: it would hold a new part at the middle, see `prove_clipping` in 5-03."""
    bm = bmesh.new()
    for part in plan.values():
        verts = [bm.verts.new(corner) for corner in box(part)]
        for face in BOX_FACES:
            bm.faces.new([verts[number] for number in face])
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    facts.click(obj)
    if mirror:
        modifier = obj.modifiers.new("Mirror", "MIRROR")
        modifier.use_bisect_axis[0] = True
    bpy.context.view_layer.update()
    return obj


def painted(obj, code):
    """The object with one material of this color."""
    material = bpy.data.materials.new(obj.name)
    material.diffuse_color = common.linear_of(code)
    material.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = common.linear_of(code)
    obj.data.materials.append(material)
    return obj
