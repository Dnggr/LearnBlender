"""Joins the head to the fighter as the steps of lesson 10-02 do, proves the checks of the exercise and writes the files for the site.

The parts and the clicks come from `joining.py`. The keys and numbers of the steps come from their text.

Run it with `node scripts/run-blender.mjs solutions/10-02-join-parts.py`, then `npm run sync`.
"""

import math
import re
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))

import common  # noqa: E402
import facts  # noqa: E402
import joining  # noqa: E402
import studio  # noqa: E402
from joining import COLORS, HEAD_AT, HEAD_SCALE, HEAD_UP, HOLE_WIDER, NECK_SLIM  # noqa: E402
from replay import cut, from_starter, press  # noqa: E402
from sculpting import Layers  # noqa: E402

LESSON_ID = "10-02-join-parts"
BUILD = common.repo_root() / "lessons" / "assets" / LESSON_ID / "build.json"
PARTS = {"fighter": "Fighter", "head": "Head"}
# The groups of the site and the material of each.
OF_BODY = {"shirt": "Shirt", "trousers": "Trousers", "leather": "Leather", "arms": "Skin"}
OF_HEAD = {"face": "Skin", "eyes": "Light", "flame": "Fire"}


def starter():
    common.reset_scene()
    return list(joining.parts())


def groups_of(obj, names: dict) -> dict:
    slots = [slot.name for slot in obj.data.materials]
    return {group: [face.index for face in obj.data.polygons if slots[face.material_index] == name] for group, name in names.items()}


def coords(obj):
    return np.array([tuple(vert.co) for vert in obj.data.vertices])


def loops(obj, test) -> list:
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    found = [tuple(sorted(vert.index for vert in edge.verts)) for edge in bm.edges if test(edge)]
    bm.free()
    return found


def head_stages(head):
    """The points of the head at each step, for one mesh: a cut that is not there yet lies on the column to its left."""
    old = len(head.data.vertices)
    joining.cut_middle(head)
    cut = coords(head)
    whole = cut.copy()
    for edge in head.data.edges:
        one, two = sorted(edge.vertices)
        if one < old <= two and cut[one][0] < -1e-4:
            whole[two] = cut[one]
    under = [face.index for face in head.data.polygons if joining.is_under(face)]
    ends = [[vert for vert in {vert for face in under for vert in head.data.polygons[face].vertices} if cut[vert][0] * side > 0.3] for side in (-1, 1)]
    ring = sorted({vert for face in under for vert in head.data.polygons[face].vertices})
    merged = cut.copy()
    for pair in ends:
        merged[pair] = cut[pair].mean(axis=0)
    wide = merged.copy()
    points = [vert for vert in ring if vert not in {pair[1] for pair in ends}]
    middle = merged[points].mean(axis=0)
    wide[ring] = middle + (merged[ring] - middle) * HOLE_WIDER
    at = np.array(HEAD_AT)
    stages = {"whole": whole + at, "cut": cut + at, "merged": merged + at, "wide": wide + at, "small": wide * HEAD_SCALE + at, "placed": wide * HEAD_SCALE + (0, 0, HEAD_UP)}
    return stages, under, ends, ring, list(range(old, len(cut)))


def part_of(name, points, faces):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([tuple(point) for point in points], [], faces)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj


def corners(obj, face):
    return frozenset(tuple(round(value, 4) + 0.0 for value in obj.data.vertices[vert].co) for vert in face.vertices)


def export(path):
    body, head, _hand = starter()
    for obj in (body, head):
        obj.location = (0, 0, 0)
    bpy.context.view_layer.update()
    stages, under, ends, ring, middle = head_stages(head)
    layers = Layers(core=(0, 0, 1.5))
    layers.add("body", body, groups_of(body, OF_BODY))
    neck = loops(body, joining.of_neck)
    slim = coords(body)
    verts = sorted({vert for edge in neck for vert in edge})
    slim[verts] = slim[verts].mean(axis=0) + (slim[verts] - slim[verts].mean(axis=0)) * NECK_SLIM
    wrist = loops(body, lambda edge: edge.is_boundary and all(vert.co.x < -0.4 for vert in edge.verts))

    # The four faces that are taken away get points of their own.
    kept = {name: [face for face in faces if face not in under] for name, faces in groups_of(head, OF_HEAD).items()}
    # The faces around the hole are a group too, because the page comes close to them.
    touching = {face.index for face in head.data.polygons if set(face.vertices) & set(ring)}
    kept |= {"chin": [face for face in kept["face"] if face in touching], "face": [face for face in kept["face"] if face not in touching]}
    skin = part_of("Skin of the head", coords(head), [list(face.vertices) for face in head.data.polygons if face.index not in under])
    numbers = {face.index: number for number, face in enumerate(face for face in head.data.polygons if face.index not in under)}
    first_head = len(body.data.vertices)
    layers.add("head", skin, {name: [numbers[face] for face in faces] for name, faces in kept.items()})
    lid = [vert for face in under for vert in head.data.polygons[face].vertices]
    cover = part_of("Underside", coords(head)[lid], [list(range(4 * number, 4 * number + 4)) for number in range(4)])
    layers.add("underside", cover, core=(0, 0, 1.6))

    # The two bridges and the hand are those that Blender makes.
    starter()
    body, head = bpy.data.objects["Fighter"], bpy.data.objects["Head"]
    joining.add_head(body, head)
    joined = {corners(body, face) for face in body.data.polygons}
    round_the_neck = [face for face in body.data.polygons if all(HEAD_UP + 0.06 > body.data.vertices[vert].co.z > 1.5 and abs(body.data.vertices[vert].co.x) < 0.09 for vert in face.vertices)]
    low = {tuple(round(value, 4) + 0.0 for value in slim[vert]) for vert in verts}
    bridge = [face for face in round_the_neck if len(corners(body, face) & low) == 2 and max(body.data.vertices[vert].co.z for vert in face.vertices) > 1.52]
    if len(bridge) != 8:
        common.fail(f"the bridge has {len(bridge)} faces")
    copy = lambda faces: part_of("Copy", [body.data.vertices[vert].co for face in faces for vert in face.vertices], [list(range(4 * number, 4 * number + 4)) for number in range(len(faces))])  # noqa: E731
    layers.add("bridge", copy(bridge), core=(0, 0, 1.52))
    joining.add_hand(body)
    slots = [slot.name for slot in body.data.materials]
    extra = [face for face in body.data.polygons if corners(body, face) not in joined]
    used = sorted({vert for face in extra for vert in face.vertices})
    place = {vert: number for number, vert in enumerate(used)}
    hand = part_of("Right hand", [body.data.vertices[vert].co for vert in used], [[place[vert] for vert in face.vertices] for face in extra])
    layers.add("hand", hand, {name: [number for number, face in enumerate(extra) if slots[face.material_index] == color] for name, color in (("glove", "Leather"), ("wrist", "Skin"))}, core=(-0.6, 0, 1.11))

    whole = lambda name: stages[name][lid]  # noqa: E731
    shapes = {
        "parts": layers.shape(body=True, head=stages["whole"], underside=whole("whole")),
        "cut": layers.shape(body=True, head=stages["cut"], underside=whole("cut")),
        "open": layers.shape(body=True, head=stages["cut"]),
        **{name: layers.shape(body=True, head=stages[name]) for name in ("merged", "wide", "small", "placed")},
        "slim": layers.shape(body=slim, head=stages["placed"]),
        "bridged": layers.shape(body=slim, head=stages["placed"], bridge=True),
        "finished": layers.shape(body=slim, head=stages["placed"], bridge=True, hand=True),
    }
    mesh = layers.mesh()
    number = {tuple(sorted(edge.vertices)): edge.index for edge in mesh.edges}
    at_head = lambda pairs: [number[one + first_head, two + first_head] for one, two in pairs]  # noqa: E731
    rim = [pair for pair in number if all(vert - first_head in ring for vert in pair)]
    faces_at = {}
    for face in mesh.polygons:
        for pair in face.edge_keys:
            faces_at[tuple(sorted(pair))] = faces_at.get(tuple(sorted(pair)), 0) + 1
    rim = [pair for pair in rim if faces_at[pair] == 1]
    colors = {**{name: COLORS[color] for name, color in (*OF_BODY.items(), *OF_HEAD.items())}, "chin": COLORS["Skin"], "underside": COLORS["Skin"], "bridge": COLORS["Skin"], "wrist": COLORS["Skin"], "glove": COLORS["Leather"]}
    paints = {name: {"color": color, "metallic": 0, "roughness": 0.8} for name, color in colors.items()}
    common.export_build(
        path, mesh, shapes, layers.groups,
        edge_groups={
            "hole_ring": [number[pair] for pair in rim], "neck_ring": [number[pair] for pair in neck], "wrist_ring": [number[pair] for pair in wrist],
            **{f"short_{side}": at_head([tuple(sorted(pair))]) for side, pair in zip(("left", "right"), ends)},
        },
        vertex_groups={"middle_line": [vert + first_head for vert in middle]},
        objects={"fighter": [*OF_BODY, "bridge", "glove", "wrist"], "head": [*OF_HEAD, "chin", "underside"]},
        paints={name: paints for name in shapes},
        apart=["parts", "cut", "open", "merged", "wide", "small"],
    )  # fmt: skip


def on_edges(obj, *tests):
    """Alt + Click on an edge at a hole, and Shift + Alt + Click on the next ones."""
    joining.pick(obj, lambda edge: any(test(edge) for test in tests), "EDGE")


def edges_of(obj) -> int:
    return sum(edge.select for edge in bmesh.from_edit_mesh(obj.data).edges)


def prove_steps(lesson):
    lines = [facts.opens_with_starter(lesson)]
    replay = from_starter(lesson, leave=("Hand",), objects=dict(PARTS))
    head, body = bpy.data.objects["Head"], bpy.data.objects["Fighter"]
    counts = {}

    def only(*names):
        joining.only(*(bpy.data.objects[name] for name in names))

    replay.seen.append(1)
    replay.step(2)
    replay.step(3, lambda: only("Head"))
    replay.step(4, lambda: cut(1, joining.is_middle_edge))
    replay.step(5, None, lambda: joining.pick(head, joining.is_under, "FACE"))
    replay.step(6, lambda: bpy.ops.mesh.delete(type="FACE"))

    def count(name):
        counts[name] = edges_of(bpy.context.object)

    replay.step(7, None, lambda: (on_edges(head, joining.open_edge), count("the hole")))

    def merge():
        for side in (1, -1):
            joining.pick(head, joining.short_side(side), "EDGE")
            bpy.ops.mesh.merge(type="CENTER")

    replay.step(8, merge)
    with facts.in_viewport():
        replay.step(9, lambda: (on_edges(head, joining.open_edge), count("the hole after the merge")))
    replay.step(10)
    replay.step(11, lambda: bpy.ops.object.transform_apply(location=False, rotation=False, scale=True))
    replay.step(12, lambda: bpy.ops.object.location_clear())

    def join():
        only("Fighter", "Head")
        bpy.ops.object.join()
        replay.objects = {part: "Fighter" for part in PARTS}

    replay.step(13, join)
    lines.append(facts.expect("the name after Ctrl + J", bpy.context.object.name, "Fighter"))
    text, replay.steps["s14"] = replay.steps["s14"]["text"], {**replay.steps["s14"], "text": ""}
    slim = float(re.search(r"S, type ([\d.]+\d)", text)[1])

    def neck():
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_mode(type="EDGE")
        on_edges(body, joining.of_neck)
        count("the neck")
        joining.scale_edges(slim)

    replay.step(14, neck)
    replay.step(15, lambda: (on_edges(body, joining.round_neck), count("both")))
    replay.step(16, lambda: bpy.ops.mesh.bridge_edge_loops())
    before = len(body.data.vertices)
    replay.step(17, None, lambda: bpy.ops.mesh.remove_doubles())
    body.update_from_editmode()
    lines.append(facts.expect("Merge by Distance removes", before - len(body.data.vertices), 0))
    replay.step(18, None, lambda: bpy.ops.mesh.select_non_manifold())
    count("the open wrist")
    replay.step(19)
    replay.all_after(0)
    lines.append(facts.expect("selected edges that the texts name", counts, {"the hole": 10, "the hole after the merge": 8, "the neck": 8, "both": 16, "the open wrist": 6}))
    lines.append(facts.expect("height of the fighter in the texts", round(body.dimensions.z, 2), 1.97))
    return [*lines, replay.line()]


def joined():
    """The fighter as the steps leave him, with the hand of the starter beside him."""
    starter()
    return joining.add_head(bpy.data.objects["Fighter"], bpy.data.objects["Head"])


def by_hand():
    """The exercise as its last hint gives it, with the keys."""
    body, hand = joined(), bpy.data.objects["Hand"]
    joining.open_wrist(hand)
    joining.only(hand)
    press("S", None, 0.12)
    press("R", "Z", -90)
    press("R", "Y", -130)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    bpy.ops.object.location_clear()
    press("G", "X", -0.61)
    press("G", "Z", 1.1)
    joining.join(body, hand)


def change(act):
    body = bpy.data.objects["Fighter"]
    bm = bmesh.new()
    bm.from_mesh(body.data)
    act(bm)
    bm.to_mesh(body.data)
    bm.free()


def in_edit(act):
    joining.only(bpy.data.objects["Fighter"])
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    act()
    bpy.ops.object.mode_set(mode="OBJECT")


def on_glove(vert) -> bool:
    return vert.co.x < -0.66


def prove_checks(lesson):
    proofs = studio.Proofs(lesson)
    good, bad = proofs.good, proofs.bad

    def scene(**options):
        body = joined()
        joining.add_hand(body, **options)
        return body

    by_hand()
    good("the last hint, key by key")
    scene()
    good("the hand of the picture")
    scene(scale=0.1)
    good("a hand at a tenth of its size")
    scene(scale=0.15)
    good("a large hand")
    scene(gap=0.0)
    good("a hand that touches the arm")
    scene(gap=0.04, turns=(("Z", -80), ("Y", -115)))
    good("a hand that was turned and placed by eye")

    body, hand = joined(), bpy.data.objects["Hand"]
    joining.only(hand)
    bpy.ops.object.mode_set(mode="EDIT")
    joining.pick(hand, lambda face: all(abs(vert.co.z) < 1e-4 for vert in face.verts), "FACE")
    bpy.ops.mesh.delete(type="FACE")
    bpy.ops.object.mode_set(mode="OBJECT")
    joining.press_all(hand, joining.HAND_SCALE, joining.HAND_TURNS, joining.wrist_at())
    joining.join(body, hand)
    good("a bridge from 6 points to 8")

    scene()
    joining.only(bpy.data.objects["Fighter"])
    bpy.ops.object.mode_set(mode="EDIT")
    good("a fighter who is still in Edit Mode")
    bpy.ops.object.mode_set(mode="OBJECT")

    body, hand = joined(), bpy.data.objects["Hand"]
    joining.open_wrist(hand)
    joining.press_all(hand, joining.HAND_SCALE, joining.HAND_TURNS, joining.wrist_at())
    joining.only(hand, body)
    bpy.ops.object.join()
    hand.name = "Fighter"
    bpy.ops.object.mode_set(mode="EDIT")
    joining.pick(hand, joining.open_edge, "EDGE")
    bpy.ops.mesh.bridge_edge_loops()
    bpy.ops.object.mode_set(mode="OBJECT")
    good("the hand clicked last, and the name put right with F2")

    scene()
    in_edit(lambda: bpy.ops.mesh.quads_convert_to_tris())
    good("a fighter of triangles")

    closed, like, high, one = "The fighter is closed", "The right hand", "It is between", "Head, body and hands"
    outward, through, doubled, budget = "All faces look outward", "No faces pass", "No two points", "It has 1,500"

    starter()
    bad("the starter as it is", like, high, closed)
    joined()
    bad("the fighter of the steps", like, closed)
    body, hand = joined(), bpy.data.objects["Hand"]
    joining.open_wrist(hand)
    joining.press_all(hand, joining.HAND_SCALE, joining.HAND_TURNS, joining.wrist_at())
    bad("a hand that is at its place and not joined", like, closed)
    joining.only(body, hand)
    bpy.ops.object.join()
    bad("a hand that is joined without a bridge", one, closed)
    body, hand = joined(), bpy.data.objects["Hand"]
    joining.open_wrist(hand)
    joining.press_all(hand, joining.HAND_SCALE, joining.HAND_TURNS, joining.wrist_at())
    joining.only(hand, body)
    bpy.ops.object.join()
    bad("the hand clicked last, so that all is called Hand", *[check["label"] for check in lesson["checks"]])
    scene(scale=0.3)
    bad("a hand of three times the size", like)
    scene(turns=(("Z", 90), ("Y", -130)))
    bad("a thumb at the back", like)
    scene(turns=(("Y", -130),))
    bad("a hand that is not turned around its own axis", like)
    scene(turns=(("Z", -90), ("Y", 180)))
    bad("a hand that points straight down", like, through)
    scene(gap=-0.05)
    bad("a hand that sits inside the arm", through)

    body = scene()
    body.scale = (0.5, 0.5, 0.5)
    body.data.transform(Matrix.Scale(2, 4))
    bad("a scale that is not applied", "Its scale is 1")

    body, hand = joined(), bpy.data.objects["Hand"]
    joining.press_all(hand, joining.HAND_SCALE, joining.HAND_TURNS, joining.wrist_at(gap=0.0))
    joining.only(body, hand)
    bpy.ops.object.join()
    bad("a closed hand that only touches the open arm", one, closed)

    scene()
    change(lambda bm: bmesh.ops.reverse_faces(bm, faces=[face for face in bm.faces if all(on_glove(vert) for vert in face.verts)]))
    bad("a hand that is inside out", outward)
    scene()
    change(lambda bm: bmesh.ops.split(bm, geom=[face for face in bm.faces if all(on_glove(vert) for vert in face.verts)]))
    bad("a hand that was cut loose, with two points in each place", doubled)
    scene()
    change(lambda bm: bmesh.ops.delete(bm, geom=[max(bm.faces, key=lambda face: -face.calc_center_median().x)], context="FACES_ONLY"))
    bad("a finger with an open tip", closed)

    def inner(bm):
        """A face across the wrist, as when the wrist of the hand was not opened."""
        ring = [vert for vert in bm.verts if abs((vert.co - joining.wrist_at(0)).dot((joining.wrist_at(1) - joining.wrist_at(0)).normalized())) < 0.003 and vert.co.x < -0.5]
        middle = sum((vert.co for vert in ring), Vector()) / len(ring)
        along = (joining.wrist_at(1) - joining.wrist_at(0)).cross(Vector((0, 1, 0))).normalized()
        ring.sort(key=lambda vert: math.atan2((vert.co - middle).dot(along), vert.co.y))
        bm.faces.new(ring)

    scene()
    change(inner)
    bad("a face across the wrist, inside the arm", closed)
    scene()
    in_edit(lambda: bpy.ops.mesh.subdivide())
    bad("a fighter who is subdivided", budget)
    return proofs


def prove_facts():
    keys = facts.Keys()
    common.reset_scene()
    bpy.ops.mesh.primitive_cube_add()
    lines = [facts.expect("Alt + G in Object Mode", keys.on("Object Mode", "G", alt=True), ["object.location_clear"]), facts.expect("Ctrl + J in Object Mode", keys.on("Object Mode", "J", ctrl=True), ["object.join"])]
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_mode(type="EDGE")
    lines += [
        facts.expect("Bridge Edge Loops is in the menu Edge", "Bridge Edge Loops" in facts.menu_rows("VIEW3D_MT_edit_mesh_edges"), True),
        facts.expect("M opens", keys.on("Mesh", "M"), ["VIEW3D_MT_edit_mesh_merge"]),
        facts.expect("Non Manifold is in Select All by Trait", "Non Manifold" in facts.menu_rows("VIEW3D_MT_edit_mesh_select_by_trait"), True),
    ]
    bpy.ops.object.mode_set(mode="OBJECT")
    return lines


def prove(lesson):
    return [*prove_steps(lesson), common.assert_select_modes(lesson), *prove_checks(lesson), *prove_facts()]


if __name__ == "__main__":
    studio.write_lesson_files(LESSON_ID, starter, export, prove, {}, limits=(200_000, 0), near=0.03)
