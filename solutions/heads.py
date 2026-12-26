"""Heads of few faces that grow out of one cube, for lesson 5-06 and the character after it."""

import bmesh
import bpy

import growing

# Ten times as large as life. The numbers are those that the steps type.
HEAD = {
    "size": (0.75, 0.95, 1.15), "round": 0.7,
    "chin": 0.8, "chin_forward": -0.15, "jaw": 0.9,
    "eye_rings": (0.03, 0.04), "eye_in": 0.08,
    "nose_out": 0.24, "nose_wide": 0.7, "nose_top": 0.2,
    "lip_rings": (0.03, 0.04), "lips_high": 0.4, "lips_wide": 0.8, "mouth_in": 0.06,
    "ear_out": 0.12, "ear_back": 0.08, "ear_wide": 0.6,
    "eyeball": 0.15, "eye_at": (0.345, -0.93, 1.15),
}
OGRE = {
    **HEAD,
    "size": (0.95, 0.95, 1.0), "round": 0.5,
    "chin": 0.95, "chin_forward": -0.3, "jaw": 1.08,
    "eye_rings": (0.06, 0.05), "eye_in": 0.1,
    "nose_out": 0.32, "nose_wide": 1.2, "nose_top": 0.24,
    "lip_rings": (0.04, 0.04), "lips_wide": 1, "mouth_in": 0.1, "ear_out": 0.25, "ear_back": 0.05, "eyeball": 0.12, "eye_at": (0.415, -0.88, 1.0),
}


def eyeballs(plan, name="Eyes"):
    """Two balls in the sockets, as one object of their own."""
    across, depth, up = plan["eye_at"]
    for number, side in enumerate((-1, 1)):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=8, radius=plan["eyeball"], location=(side * across, depth, up))
        if number:
            bpy.context.view_layer.objects.active.select_set(True)
            first.select_set(True)
            bpy.context.view_layer.objects.active = first
            bpy.ops.object.join()
        first = bpy.context.object
        bpy.ops.object.transform_apply(rotation=False, scale=False)
    first.name = name
    bm = bmesh.new()
    bm.from_mesh(first.data)
    growing.sort_faces(bm)
    bm.to_mesh(first.data)
    bm.free()
    return first


def head(plan, name="Head", until=None):
    wide, deep, high = plan["size"]
    grown = growing.Grown(name, (-wide, -deep, 0), (wide, deep, 2 * high), (4, 2, 6))
    middle = grown.block_faces
    # On the front, X is the second place in the grid and Z the first.
    eyes = middle(1, -1, (3,), (1, 3))
    nose = middle(1, -1, (2, 3), (2,))
    mouth = middle(1, -1, (1,), (1, 2, 3))
    ears = middle(0, -1, (1,), (2, 3)) + middle(0, 1, (1,), (2, 3))
    chin = middle(2, -1, range(5), range(3))
    levels = 2 * high / 7

    grown.choose(range(len(grown.sides)))
    grown.to_sphere(plan["round"])
    grown.keep("round")
    lowest = min(place.z for place in grown.placed.values())
    grown.choose(chin, part="chin")
    grown.scale(plan["chin"], 1, 1)
    grown.move(0, plan["chin_forward"], 0)
    grown.keep("chin_low")
    ring = sorted(range(len(grown.parents)), key=lambda number: abs(grown.stages["cuts"][number][2] - levels))
    ring = [grown.placed[number].copy() for number in ring if abs(grown.stages["cuts"][number][2] - levels) < 1e-6]
    grown.choose(points=lambda at: any((at - place).length < 1e-5 for place in ring))
    grown.scale(plan["jaw"], 1, 1)
    grown.mark("jaw_points")
    grown.keep("chin")

    grown.choose(eyes, part="eyes")
    for by in plan["eye_rings"]:
        grown.inset(by, each=True)
    grown.keep("eye_rings")
    grown.move(0, plan["eye_in"], 0)
    grown.mark("eye_inner")
    grown.keep("eyes")

    grown.choose(nose, part="nose")
    grown.extrude(plan["nose_out"], "nose")
    grown.scale(plan["nose_wide"], 1, 1)
    grown.mark("nose_tip")
    grown.keep("nose_block")
    bm = grown.edit()
    front = [face for face in bm.faces if face.select]
    top = max(vert.co.z for face in front for vert in face.verts)
    tips = [vert.co.copy() for face in front for vert in face.verts if vert.co.z > top - 0.05]
    grown.choose(points=lambda at: any((at - place).length < 1e-5 for place in tips))
    grown.mark("nose_edge")
    grown.move(0, plan["nose_top"], 0)
    grown.keep("nose")

    grown.choose(mouth, part="mouth")
    for by in plan["lip_rings"]:
        grown.inset(by, each=plan.get("lips_each", False))
    grown.keep("lip_rings")
    grown.scale(plan["lips_wide"], 1, plan["lips_high"])
    grown.keep("lips_flat")
    grown.move(0, plan["mouth_in"], 0)
    grown.mark("mouth_inner")
    grown.keep("mouth")

    grown.choose(ears, part="ears")
    grown.extrude_each(plan["ear_out"])
    grown.keep("ears_out")
    grown.move(0, plan["ear_back"], 0)
    grown.scale(1, plan["ear_wide"], 1)
    grown.mark("ear_right", lambda at: at.x > 0)
    grown.mark("ear_left", lambda at: at.x < 0)
    grown.keep("ears")
    grown.finish()
    grown.obj.location.z = -lowest
    bpy.context.view_layer.update()
    return grown
