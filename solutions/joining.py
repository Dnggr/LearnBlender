"""The parts of lesson 10-02: the fighter of 5-07 without its head and its right hand, the head of 5-06 and the glove of 5-05.

The head and the glove are ten times as large as life, as those lessons build them. The head wears the flame of the
fighter. The steps join these parts with Blender's own tools, and so do the functions here.
"""

import math

import bmesh
import bpy
from mathutils import Matrix, Vector

import common
import facts
import fighter
import hands
import heads
from fighter import FIRE, LEATHER, LIGHT, SHIRT, SKIN, TROUSERS

LARGE = 10
COLORS = {"Skin": SKIN, "Shirt": SHIRT, "Trousers": TROUSERS, "Leather": LEATHER, "Fire": FIRE, "Light": LIGHT}
OF_PART = {
    "shirt": "Shirt", "sleeve": "Shirt", "thigh": "Trousers", "shin": "Trousers", "boots": "Leather", "forearm": "Skin", "neck": "Skin",
}
# In the first view of a new file each part stands beside the fighter, and none hides him.
HEAD_AT, HAND_AT = (-2.4, 0, 0), (2.2, 2.2, 0)
# How far the arm hangs down.
ARM_DOWN = fighter.FIGHTER["arm_turn"]


def material(name: str):
    found = bpy.data.materials.get(name)
    if found:
        return found
    made = bpy.data.materials.new(name)
    color = common.linear_of(COLORS[name])
    shader = made.node_tree.nodes["Principled BSDF"]
    shader.inputs["Base Color"].default_value, shader.inputs["Roughness"].default_value = color, 0.8
    if name in ("Fire", "Light"):
        shader.inputs["Emission Color"].default_value, shader.inputs["Emission Strength"].default_value = color, 2
    made.diffuse_color, made.roughness = color, 0.8
    return made


def wear(obj, by_face: dict):
    """Gives faces their materials. `by_face` maps a name to numbers of faces."""
    obj.data.materials.clear()
    for slot, (name, faces) in enumerate(by_face.items()):
        obj.data.materials.append(material(name))
        for number in faces:
            obj.data.polygons[number].material_index = slot


def only(obj, *others):
    """Selects these objects. The first one is the active one."""
    for other in bpy.context.scene.objects:
        other.select_set(other in (obj, *others))
    bpy.context.view_layer.objects.active = obj


def cut_out(obj, test):
    """Deletes faces, and what hangs only on them."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    gone = [face for face in bm.faces if test(face)]
    bmesh.ops.delete(bm, geom=gone, context="FACES")
    bm.to_mesh(obj.data)
    bm.free()
    return len(gone)


def headless():
    """The fighter with an open neck and two open wrists."""
    grown = fighter.fighter()
    obj, groups = grown.mesh("flame"), grown.groups
    bpy.data.objects.remove(grown.obj)
    obj.name = obj.data.name = "Fighter"
    by_name = {}
    for part, name in OF_PART.items():
        by_name.setdefault(name, []).extend(groups[part])
    kept = {number for faces in by_name.values() for number in faces}
    wear(obj, by_name)
    slots = {face.index for face in obj.data.polygons} - kept
    for number in slots:
        obj.data.polygons[number].material_index = len(by_name)
    cut_out(obj, lambda face: face.material_index == len(by_name))
    only(obj)
    modifier = obj.modifiers.new("Mirror", "MIRROR")
    modifier.use_clip = True
    bpy.ops.object.modifier_apply(modifier="Mirror")
    return obj


def big_head(plan=heads.HEAD):
    """The head of 5-06 on its own underside, with the flame of 5-07 on it."""
    grown = heads.head(plan, "Head")
    obj, flame = grown.obj, fighter.FIGHTER
    obj.data.transform(Matrix.Translation(obj.location))
    obj.location = (0, 0, 0)
    bpy.ops.object.select_all(action="DESELECT")
    only(obj)
    inner = [face.index for face in obj.data.polygons if face.index in grown.groups["eyes"] and face.normal.y < -0.7 and abs(face.center.x) > 0.2]
    deepest = {}
    for number in inner:
        side = obj.data.polygons[number].center.x > 0
        deepest.setdefault(side, []).append(number)
    # The socket is the smallest face of an eye that looks to the front.
    sockets = [max(numbers, key=lambda number: obj.data.polygons[number].center.y) for numbers in deepest.values()]
    top = max(vert.co.z for vert in obj.data.vertices)
    crown = [face.index for face in obj.data.polygons if face.normal.z > 0.75 and face.center.z > top - 0.35]
    before, first_new = len(obj.data.polygons), len(obj.data.vertices)
    wear(obj, {"Skin": range(before), "Light": sockets, "Fire": crown})
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_mode(type="FACE")
    bpy.ops.mesh.select_all(action="DESELECT")
    bpy.ops.object.mode_set(mode="OBJECT")
    for number in crown:
        obj.data.polygons[number].select = True
    bpy.ops.object.mode_set(mode="EDIT")
    for bone, wide, back in zip(flame["flame"], flame["flame_wide"], flame["flame_back"]):
        bpy.ops.mesh.extrude_region_move(TRANSFORM_OT_translate={"value": (0, 0, bone * LARGE)})
        bpy.ops.transform.resize(value=[wide] * 3)
        bpy.ops.transform.translate(value=(0, back * LARGE, 0))
    bpy.ops.object.mode_set(mode="OBJECT")
    # The sides of an extrusion have the material of the skin around it.
    for face in obj.data.polygons:
        if any(vert >= first_new for vert in face.vertices):
            face.material_index = 2
    return tidy(obj)


def tidy(obj):
    """The same mesh with its points and faces in an order of their own. Blender gives new ones another order on each run."""
    old = obj.data
    order = sorted(range(len(old.vertices)), key=lambda number: tuple(round(value, 4) for value in old.vertices[number].co))
    place = {number: index for index, number in enumerate(order)}
    faces = []
    for face in old.polygons:
        ring = [place[vert] for vert in face.vertices]
        start = ring.index(min(ring))
        faces.append((ring[start:] + ring[:start], face.material_index))
    faces.sort()
    mesh = bpy.data.meshes.new(obj.name)
    mesh.from_pydata([old.vertices[number].co[:] for number in order], [], [ring for ring, _slot in faces])
    for slot in old.materials:
        mesh.materials.append(slot)
    for face, (_ring, slot) in zip(mesh.polygons, faces):
        face.material_index = slot
    obj.data = mesh
    bpy.data.meshes.remove(old)
    mesh.name = obj.name
    return obj


def big_hand(name="Hand"):
    obj = hands.Hand(hands.GLOVE, name).build().object()
    wear(obj, {"Leather": range(len(obj.data.polygons))})
    return obj


# The steps with the numbers that the texts say, and the places on the parts that they click.
HEAD_SCALE, HEAD_UP, HOLE_WIDER, NECK_SLIM = 0.1, 1.53, 1.3, 0.8
HAND_SCALE, HAND_TURNS = 0.12, (("Z", -90), ("Y", -90 - ARM_DOWN))


def is_under(face) -> bool:
    """The four faces in the middle of the underside of the large head, after its cut."""
    middle = face.center if isinstance(face, bpy.types.MeshPolygon) else face.calc_center_median()
    return abs(middle.x) < 0.3 and middle.z < 0.05 and face.normal.z < -0.9 and abs(middle.y + 0.15) < 0.1


def is_middle_edge(edge) -> bool:
    """The short edge under the chin that the mouse is over for the cut."""
    one, two = (vert.co for vert in edge.verts)
    return abs(one.x + two.x) < 1e-4 and abs(one.x - two.x) > 0.1 and abs(one.z) < 0.01


def open_edge(edge) -> bool:
    return edge.is_boundary


def short_side(side):
    return lambda edge: edge.is_boundary and all(vert.co.x * side > 0.3 for vert in edge.verts)


def of_neck(edge) -> bool:
    return edge.is_boundary and all(abs(vert.co.x) < 0.2 and vert.co.z < 1.52 for vert in edge.verts)


def round_neck(edge) -> bool:
    """Both rings of the neck, when head and body are one object."""
    return edge.is_boundary and all(abs(vert.co.x) < 0.2 for vert in edge.verts)


def cut_middle(head):
    from replay import cut

    only(head)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_mode(type="VERT")
    cut(1, is_middle_edge)
    bpy.ops.object.mode_set(mode="OBJECT")


def open_wrist(hand):
    """Takes the wrist faces away and makes 6 points of its 8, three on the palm and three on the back."""
    only(hand)
    bpy.ops.object.mode_set(mode="EDIT")
    pick(hand, lambda face: all(abs(vert.co.z) < 1e-4 for vert in face.verts), "FACE")
    bpy.ops.mesh.delete(type="FACE")
    for side in (-1, 1):
        pick(hand, lambda edge: edge.is_boundary and all(vert.co.y * side > 0 for vert in edge.verts) and abs(edge.verts[0].co.x + edge.verts[1].co.x) < 1e-4, "EDGE")
        bpy.ops.mesh.merge(type="CENTER")
    bpy.ops.object.mode_set(mode="OBJECT")


def wrist_at(gap=0.02, side=-1) -> Vector:
    """The middle of the open wrist of the fighter, and a little further along the arm."""
    down = math.radians(ARM_DOWN)
    return Vector((side * 0.5975, 0, 1.11)) + Vector((side * math.cos(down), 0, -math.sin(down))) * gap


def join(body, part, side=-1):
    """Ctrl + J with the body as the last one clicked, and the bridge from its wrist to the hand."""
    only(body, part)
    bpy.ops.object.join()
    bpy.ops.object.mode_set(mode="EDIT")
    pick(body, lambda edge: edge.is_boundary and all(vert.co.x * side > 0.4 for vert in edge.verts), "EDGE")
    bpy.ops.mesh.bridge_edge_loops()
    bpy.ops.object.mode_set(mode="OBJECT")


def add_hand(body, scale=HAND_SCALE, turns=HAND_TURNS, gap=0.02):
    """The exercise: the large hand onto the right wrist."""
    hand = bpy.data.objects.get("Hand") or big_hand()
    open_wrist(hand)
    press_all(hand, scale, turns, wrist_at(gap))
    join(body, hand)


def one_handed():
    """The body of the starter: no head, an open right wrist, and the left hand where it belongs."""
    body = headless()
    hand = big_hand("Left")
    open_wrist(hand)
    press_all(hand, HAND_SCALE, HAND_TURNS)
    hand.data.transform(Matrix.Scale(-1, 4, (1, 0, 0)))
    hand.data.flip_normals()
    hand.location = wrist_at(side=1)
    join(body, hand, 1)
    return tidy(body)


def parts():
    """The three objects of the starter, side by side."""
    body, head, hand = one_handed(), big_head(), big_hand()
    head.location, hand.location = HEAD_AT, HAND_AT
    bpy.context.view_layer.update()
    return body, head, hand


def scale_edges(by):
    """S as in a window: around the median of the points. Without a window Blender takes the middle of their box."""
    with facts.in_viewport():
        bpy.ops.transform.resize(value=[by] * 3)


def add_head(body, head):
    """Steps 2 to 13 with the numbers of the texts."""
    cut_middle(head)
    bpy.ops.object.mode_set(mode="EDIT")
    pick(head, is_under, "FACE")
    bpy.ops.mesh.delete(type="FACE")
    for side in (-1, 1):
        pick(head, short_side(side), "EDGE")
        bpy.ops.mesh.merge(type="CENTER")
    pick(head, open_edge, "EDGE")
    scale_edges(HOLE_WIDER)
    bpy.ops.object.mode_set(mode="OBJECT")
    press_all(head, HEAD_SCALE, at=(0, 0, HEAD_UP))
    only(body, head)
    bpy.ops.object.join()
    bpy.ops.object.mode_set(mode="EDIT")
    pick(body, of_neck, "EDGE")
    scale_edges(NECK_SLIM)
    pick(body, round_neck, "EDGE")
    bpy.ops.mesh.bridge_edge_loops()
    bpy.ops.object.mode_set(mode="OBJECT")
    return body


def press_all(obj, scale=HEAD_SCALE, turns=(), at=(0, 0, 0)):
    """S, the turns, Ctrl + A > All Transforms, and the move, in Object Mode."""
    only(obj)
    obj.location = (0, 0, 0)
    matrix = Matrix.Scale(scale, 4)
    for axis, degrees in turns:
        matrix = Matrix.Rotation(math.radians(degrees), 4, axis) @ matrix
    obj.data.transform(matrix)
    obj.location = at


def pick(obj, test, kind="VERT"):
    """Selects in Edit Mode what `test` is true for."""
    bpy.ops.mesh.select_mode(type=kind)
    bpy.ops.mesh.select_all(action="DESELECT")
    bm = bmesh.from_edit_mesh(obj.data)
    for part in {"VERT": bm.verts, "EDGE": bm.edges, "FACE": bm.faces}[kind]:
        if test(part):
            part.select_set(True)
    bm.select_flush_mode()
    bmesh.update_edit_mesh(obj.data)
    return sum(part.select for part in {"VERT": bm.verts, "EDGE": bm.edges, "FACE": bm.faces}[kind])
