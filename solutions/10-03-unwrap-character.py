"""Unwraps the fighter of lesson 10-03, proves the checks and writes the shapes.

The steps do the body and leave out gloves and boots. The exercise does those two and packs everything together.

Run it with `node scripts/run-blender.mjs solutions/10-03-unwrap-character.py`, then `npm run sync`.
"""

import json
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))

import common  # noqa: E402
import facts  # noqa: E402
import panels  # noqa: E402
import rigging  # noqa: E402
import studio  # noqa: E402
import unwrapping  # noqa: E402

LESSON_ID = "10-03-unwrap-character"
ASSETS = common.repo_root() / "lessons" / "assets" / LESSON_ID
STARTER = {"id": LESSON_ID, "starter": "starter.blend"}
# Where the parts are folded away in a shape that doesn't show them.
INSIDE = (0.0, 0.0, 1.1)
BODY = ("skin", "shirt", "trousers", "fire", "eyes")
# What has just been done after which step.
DONE_AT = {
    "editing": "s3", "leather": "s4", "hidden": "s5", "head_line": "s8", "chin_ring": "s9", "leg_line": "s10", "other_leg_line": "s11", "hem": "s12", "sleeves": "s13",
    "marked": "s14", "ends": "s15", "ends_marked": "s16", "unwrapped": "s17", "averaged": "s19", "packed": "s20", "shown": "s21",
}  # fmt: skip


def make_starter():
    common.reset_scene()
    return [rigging.add_body()]


def load():
    facts.load_starter(STARTER)
    return bpy.data.objects["Fighter"]


def places(obj):
    """The UV map while the fighter is in Edit Mode. The faces in it keep their order."""
    mesh = unwrapping.open_bmesh(obj)
    layer = mesh.loops.layers.uv.active
    return [[tuple(loop[layer].uv) for loop in face.loops] for face in mesh.faces] if layer else None


def chosen(obj):
    return {tuple(sorted(vert.index for vert in edge.verts)) for edge in unwrapping.open_bmesh(obj).edges if edge.select}


def export(path):
    """The body and the leather share the points at wrists and ankles. Here each has its own, so one of the two can be folded away."""
    obj = load()
    groups, paints = rigging.color_groups(obj)
    leather = set(groups["leather"])
    points = [tuple(vert.co) for vert in obj.data.vertices]
    in_body = {vertex for face in obj.data.polygons if face.index not in leather for vertex in face.vertices}
    own = {}
    faces = []
    for face in obj.data.polygons:
        numbers = list(face.vertices)
        if face.index in leather:
            for vertex in numbers:
                if vertex in in_body and vertex not in own:
                    own[vertex] = len(points)
                    points.append(points[vertex])
            numbers = [own.get(vertex, vertex) for vertex in numbers]
        faces.append(numbers)
    of_leather = {vertex for number in leather for vertex in faces[number]}

    lines, maps, before = {}, {}, set()

    def seen(step):
        nonlocal before
        if step in unwrapping.BODY_LINES or step == "ends":
            now = chosen(obj)
            lines["ends" if step == "ends" else step] = now if step == "ends" else now - before
            before = now
        if step in ("unwrapped", "packed"):
            maps[{"unwrapped": "first", "packed": "tidy"}[step]] = places(obj)

    unwrapping.body_steps(obj, seen)
    mesh = bpy.data.meshes.new("Fighter")
    mesh.from_pydata(points, [], faces)
    numbers = {tuple(sorted(edge.vertices)): edge.index for edge in mesh.edges}
    edges = {name: [numbers[edge] for edge in found] for name, found in lines.items()}

    body = [INSIDE if number in of_leather else at for number, at in enumerate(points)]
    marked = list(unwrapping.BODY_LINES)
    shapes = {"whole": points, "leather": [at if number in of_leather else INSIDE for number, at in enumerate(points)]}
    shapes |= dict.fromkeys(("body", "body_marked", "body_cut", "body_flat", "body_packed"), body) | {"packed": points}
    seams = {"body_marked": marked, **dict.fromkeys(("body_cut", "body_flat", "body_packed", "packed", "leather"), [*marked, "ends"])}
    seams["leather"] = ["ends"]
    common.export_build(path, mesh, shapes, groups, edges, seams=seams, uvs=maps, paints=dict.fromkeys(shapes, paints))


def shown_only(obj):
    """A copy without the hidden faces, in Edit Mode, because the site leaves them out."""
    bpy.ops.object.mode_set(mode="OBJECT")
    copy = obj.copy()
    copy.data = obj.data.copy()
    bpy.context.collection.objects.link(copy)
    facts.click(copy)
    bpy.ops.object.mode_set(mode="EDIT")
    mesh = unwrapping.open_bmesh(copy)
    bmesh.ops.delete(mesh, geom=[face for face in mesh.faces if face.hide], context="FACES")
    bmesh.update_edit_mesh(copy.data)
    return copy


def prove_steps(lesson):
    build = json.loads((ASSETS / "build.json").read_text())
    steps = {step["id"]: step for step in lesson["steps"]}
    order = list(steps)
    panel = panels.Follow(lesson)
    compared = []
    obj = load()

    def compare(key):
        copy = shown_only(obj)
        common.assert_uv(build, steps[key], copy, f"step {key}")
        bpy.ops.object.mode_set(mode="OBJECT")
        common.assert_seams(build, steps[key]["model"], copy.data)
        bpy.data.meshes.remove(copy.data)  # and the object with it
        facts.click(obj)
        bpy.ops.object.mode_set(mode="EDIT")
        compared.append(key)

    def seen(step):
        key = DONE_AT[step]
        if step == "leather":
            panel.seen(key)
        compare(key)
        # The steps up to the next one that does something only turn the view or change the select mode.
        for after in order[order.index(key) + 1 :]:
            if after in DONE_AT.values():
                break
            compare(after)

    unwrapping.body_steps(obj, seen)
    bpy.ops.object.mode_set(mode="OBJECT")
    return [f"steps {', '.join(compared)} have the UV map, the seams and the selection of Blender", panel.done()]


def after_steps():
    obj = load()
    unwrapping.body_steps(obj)
    return obj


def finished():
    obj = after_steps()
    unwrapping.finish(obj)
    return obj


def known_places(obj) -> list:
    """Corners by which the check knows the fighter: the ends of the fingers, the soles and the top of the flame."""
    points = [vert.co for vert in obj.data.vertices]
    far, high = max(at.x for at in points), max(at.z for at in points)
    found = [at for at in points if abs(at.x) > far - 0.03 or at.z < 0.001 or at.z > high - 0.001]
    return [[round(value, 3) + 0.0 for value in at] for at in sorted(found, key=tuple)]


def change_uvs(obj, faces, to):
    """Moves these faces in the UV Editor by hand."""
    layer = obj.data.uv_layers.active.data
    for number in faces:
        for loop in obj.data.polygons[number].loop_indices:
            layer[loop].uv = to(*layer[loop].uv)


def glove_faces(obj, side):
    """The faces of one glove."""
    return [face.index for face in obj.data.polygons if face.center.x * side > 0.5 and obj.material_slots[face.material_index].name == "Leather"]


def twins(obj, faces):
    """For each of these faces the one on the other side of the body, with the places of its corners by the corner that mirrors them."""
    layer = obj.data.uv_layers.active.data
    at = {tuple(round(value, 3) + 0.0 for value in face.center): face for face in obj.data.polygons}
    for number in faces:
        face = obj.data.polygons[number]
        x, y, z = (round(value, 3) + 0.0 for value in face.center)
        other = at[(-x + 0.0, y, z)]
        corners = {tuple(round(value, 3) + 0.0 for value in obj.data.vertices[obj.data.loops[loop].vertex_index].co): Vector(layer[loop].uv) for loop in other.loop_indices}
        for loop in face.loop_indices:
            x, y, z = (round(value, 3) + 0.0 for value in obj.data.vertices[obj.data.loops[loop].vertex_index].co)
            yield loop, corners[(-x + 0.0, y, z)]


def share_gloves(obj):
    layer = obj.data.uv_layers.active.data
    for loop, place in list(twins(obj, glove_faces(obj, -1))):
        layer[loop].uv = place


def prove_checks(lesson):
    proofs = studio.Proofs(lesson)
    good, bad = proofs.good, proofs.bad
    seams, room, stretch, shared, density, margin, inside = "Cut open", "Every face", "Nothing is stretched", "No faces", "All pieces", "There is a gap", "The map lies"
    everything = seams, room, stretch, shared, density, margin, inside

    known = next(check["places"] for check in lesson["checks"] if check["rule"] == "corners_in_place")
    if known != known_places(load()):
        common.fail(f"the check knows the fighter by other corners: {json.dumps(known_places(load()))}")

    obj = finished()
    good("gloves and boots as in the last hint")
    unwrapping.edit(obj)
    good("still in Edit Mode")
    unwrapping.pack(obj, rotate=True, margin=0.005)
    bpy.ops.object.mode_set(mode="OBJECT")
    good("packed with Rotate and a margin of 0.005")
    for method in ("CONFORMAL", "MINIMUM_STRETCH"):
        unwrapping.edit(obj)
        unwrapping.unwrap(method)
        unwrapping.pack(obj)
        bpy.ops.object.mode_set(mode="OBJECT")
        good(f"unwrapped with {method}")
    share_gloves(finished())
    good("the left glove lies on the right one")
    obj = after_steps()
    unwrapping.leather_seams(obj)
    unwrapping.unwrap()
    bpy.ops.mesh.reveal(select=False)
    unwrapping.pack(obj)
    bpy.ops.object.mode_set(mode="OBJECT")
    good("only gloves and boots unwrapped, then everything averaged and packed")
    obj = load()
    unwrapping.edit(obj, "EDGE")
    for place in (unwrapping.HEAD, unwrapping.COLLAR, unwrapping.LEG, unwrapping.OTHER_LEG, unwrapping.HEM, unwrapping.OTHER_HEM, unwrapping.SLEEVE, unwrapping.OTHER_SLEEVE):
        unwrapping.click_line(obj, place)
    bpy.ops.mesh.mark_seam(clear=False)
    bpy.ops.mesh.select_all(action="DESELECT")
    select_ends(obj)
    bpy.ops.mesh.mark_seam(clear=False)
    unwrapping.leather_seams(obj)
    bpy.ops.mesh.reveal(select=False)
    unwrapping.unwrap()
    unwrapping.pack(obj)
    bpy.ops.object.mode_set(mode="OBJECT")
    good("from the starter alone, with the cut at the collar in place of the chin")
    obj = finished()
    obj.location, obj.rotation_euler, obj.scale = (3, 1, 0), (0, 0, 1), (2, 2, 2)
    good("the fighter moved, turned and made larger as a whole")

    load()
    bad("the starter as it is", *everything, silent=())
    after_steps()
    bad("the steps, and nothing done to gloves and boots", room)
    obj = after_steps()
    unwrapping.leather_seams(obj)
    bpy.ops.object.mode_set(mode="OBJECT")
    bad("seams on gloves and boots, and not unwrapped", seams, room)
    obj = after_steps()
    unwrapping.leather_seams(obj)
    unwrapping.unwrap()
    bpy.ops.object.mode_set(mode="OBJECT")
    bad("gloves and boots unwrapped alone, on top of the body", shared, density, margin)
    unwrapping.edit(obj)
    bpy.ops.mesh.reveal(select=False)
    unwrapping.pack(obj, average=False)
    bpy.ops.object.mode_set(mode="OBJECT")
    bad("packed without Average Islands Scale", density)
    obj = after_steps()
    unwrapping.leather_seams(obj)
    bpy.ops.mesh.reveal(select=False)
    unwrapping.unwrap()
    bpy.ops.object.mode_set(mode="OBJECT")
    bad("all unwrapped, and not packed with a margin", margin)
    for what, lines, wrong in (("no seam on the gloves", unwrapping.LEATHER_LINES[2:], (room, stretch)), ("no seam on the boots", unwrapping.LEATHER_LINES[:2], (room, stretch, shared)), ("one boot forgotten", unwrapping.LEATHER_LINES[:3], (stretch, shared))):
        obj = after_steps()
        unwrapping.leather_seams(obj, lines)
        bpy.ops.mesh.reveal(select=False)
        unwrapping.unwrap()
        unwrapping.pack(obj)
        bpy.ops.object.mode_set(mode="OBJECT")
        bad(what, *wrong)
    obj = finished()
    unwrapping.edit(obj)
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project()
    unwrapping.pack(obj)
    bpy.ops.object.mode_set(mode="OBJECT")
    bad("Smart UV Project", seams)
    obj = finished()
    change_uvs(obj, glove_faces(obj, 1), lambda u, v: (u + 0.8, v))
    bad("a glove moved out of the square", inside)
    obj = finished()
    change_uvs(obj, glove_faces(obj, -1), lambda u, v: (0.3 + (u - 0.3) * 0.02, 0.7 + (v - 0.7) * 0.02))
    bad("a glove made tiny and left on the body", room)
    obj = finished()
    change_uvs(obj, range(len(obj.data.polygons)), lambda u, v: (u / 2, v / 2))
    bad("the whole map in a corner", room)
    obj = finished()
    obj.scale = (1, 1, 3)
    bad("scaled in one direction after it", stretch)
    obj = finished()
    unwrapping.edit(obj)
    unwrapping.select_leather(obj)
    bpy.ops.mesh.delete(type="FACE")
    bpy.ops.object.mode_set(mode="OBJECT")
    bad("gloves and boots deleted", "It is still")
    obj = finished()
    unwrapping.edit(obj, "EDGE")
    unwrapping.click_line(obj, unwrapping.COLLAR)
    bpy.ops.mesh.mark_seam(clear=False)
    bpy.ops.object.mode_set(mode="OBJECT")
    bad("one more seam after Unwrap", seams)
    return proofs


def select_ends(obj):
    """The edges between the leather and the rest, one by one."""
    leather = next(number for number, slot in enumerate(obj.material_slots) if slot.name == "Leather")
    mesh = unwrapping.open_bmesh(obj)
    for edge in mesh.edges:
        if len({face.material_index == leather for face in edge.link_faces}) == 2:
            edge.select_set(True)
    bmesh.update_edit_mesh(obj.data)


def prove_facts(lesson):
    keys, expect = facts.Keys(), facts.expect
    said = {step["id"]: step["text"] for step in lesson["steps"]}
    lines = [
        facts.opens_with_starter(lesson),
        common.assert_select_modes(lesson),
        expect("the views", [keys.on("3D View", "NUMPAD_3"), keys.on("3D View", "NUMPAD_3", ctrl=True), keys.on("3D View", "NUMPAD_1")], [["view3d.view_axis"]] * 3),
        expect("H, Shift + H and Alt + H in Edit Mode", [keys.on("Mesh", "H"), keys.on("Mesh", "H", shift=True), keys.on("Mesh", "H", alt=True)], [["mesh.hide"], ["mesh.hide"], ["mesh.reveal"]]),
        expect("Shift + Alt + click", keys.on("Mesh", "LEFTMOUSE", shift=True, alt=True), ["mesh.loop_select"]),
        expect("Ctrl + E and U", [keys.on("Mesh", "E", ctrl=True), keys.on("Mesh", "U")], [["VIEW3D_MT_edit_mesh_edges"], ["VIEW3D_MT_uv_map"]]),
    ]
    lines.append(expect("the rows of the menu UV", [call.get_rna_type().name for call in (bpy.ops.uv.average_islands_scale, bpy.ops.uv.pack_islands)], ["Average Islands Scale", "Pack Islands"]))
    lines.append(expect("the row for the open ends", "Boundary of Selected" in facts.menu_rows("VIEW3D_MT_edit_mesh_select_loops"), True))
    obj = after_steps()
    mesh = unwrapping.open_bmesh(obj)
    uvs = {number: found for number, found in enumerate(places(obj)) if not all(corner == (0, 0) for corner in found)}
    whole = {face: [Vector(at) for at in uvs[face.index]] for face in mesh.faces if face.index in uvs}
    from blearn import rules

    joined = {edge for edge in rules._joined_edges(mesh, {face: whole.get(face, [Vector((face.index + 5, corner)) for corner in range(len(face.verts))]) for face in mesh.faces})}
    count = sum(1 for piece in rules._uv_pieces(mesh, joined) if piece[0] in whole)
    lines.append(expect("pieces of the body", count, 9))
    bpy.ops.object.mode_set(mode="OBJECT")
    studio.said(said["s17"], "nine")
    studio.said(said["s20"], f"{unwrapping.MARGIN:g}", "Rotate")
    return lines


def main():
    studio.write_lesson_files(LESSON_ID, make_starter, export, lambda lesson: [*prove_steps(lesson), *prove_checks(lesson), *prove_facts(lesson)], {}, limits=(110_000, 0), near=0.02)


if __name__ == "__main__":
    main()
