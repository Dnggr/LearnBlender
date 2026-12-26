"""The rig of level 6: the fighter of lesson 5-07 as one mesh, its bones, and the shapes that the site draws of them.

A bone of the site is a few faces, as Blender draws it: a long pyramid with a ball at its tip. `export_rig` reads them
from the armature in each stage, together with the body as its modifiers leave it.
"""

import json
import math

import bmesh
import bpy
from mathutils import Matrix, Vector

import animating
import common
import facts
import fighter

HIPS, SPINE, CHEST, NECK, HEAD = "Hips", "Spine", "Chest", "Neck", "Head"
MIDDLE = (HIPS, SPINE, CHEST, NECK, HEAD)
ARM = ("Shoulder", "Upper Arm", "Lower Arm", "Hand")
LEG = ("Upper Leg", "Lower Leg", "Foot")
# What each bone hangs on. A bone starts at the tip of its parent, except for the upper legs.
PARENTS = {
    HIPS: None, SPINE: HIPS, CHEST: SPINE, NECK: CHEST, HEAD: NECK,
    **{f"{name}.{side}": parent for side in "LR" for name, parent in (
        ("Shoulder", CHEST), ("Upper Arm", f"Shoulder.{side}"), ("Lower Arm", f"Upper Arm.{side}"), ("Hand", f"Lower Arm.{side}"),
        ("Upper Leg", HIPS), ("Lower Leg", f"Upper Leg.{side}"), ("Foot", f"Lower Leg.{side}"),
    )},
}
MATERIALS = {fighter.SHIRT: "Shirt", fighter.TROUSERS: "Trousers", fighter.LEATHER: "Leather", fighter.SKIN: "Skin", fighter.FIRE: "Fire", fighter.LIGHT: "Eyes"}
LOOSE = ("Upper Leg.L", "Upper Leg.R")
# The bone that the exercise of 6-01 adds.
FLAME = "Flame"
PARENTS[FLAME] = HEAD


def skeleton(plan=fighter.FIGHTER) -> dict:
    """The two ends of every bone, by name, for a body of this plan."""
    wide, _deep, high = plan["size"]
    low, top = plan["up"] - high, plan["up"] + high
    above = top + plan["neck"]
    crown = above + plan["under"] + plan["cheek"] + plan["eyes"] + plan["crown"]
    turn = math.radians(plan["arm_turn"])
    way = Vector((math.cos(turn), 0, -math.sin(turn)))
    start = Vector((wide + plan["chest"] + plan["arm_out"], 0, plan["up"] + high * 0.75))
    first, bend, more, fore = plan["arm"]
    whole = sum(plan["arm"])
    shoulder, elbow, wrist, fist = (start + way * by for by in (-0.05, first + bend, whole + 0.015, whole + plan["cuff"] + plan["fist"] + plan["fingers"]))
    elbow.y = 0.02
    side = (wide + plan["hips"]) / 2
    hip, knee = Vector((side, 0, low - 0.02)), Vector((side, -0.02, low - plan["leg"][0] - plan["leg"][1]))
    ankle, toes = Vector((side, 0, plan["boot"] - 0.04)), Vector((side + 0.02, -0.17, 0.03))
    points = [Vector((0, 0, z)) for z in (low + 0.03, low + 0.16, low + 0.32, top - 0.02, above + 0.03, crown)]
    back = sum(plan["flame_back"])
    ends = {FLAME: (points[5], points[5] + Vector((0, 0.75 * back, 0.86 * sum(plan["flame"])))), **{name: (points[number], points[number + 1]) for number, name in enumerate(MIDDLE)}}
    for names, line in ((ARM, (points[3], shoulder, elbow, wrist, fist)), (LEG, (hip, knee, ankle, toes))):
        for number, name in enumerate(names):
            ends[f"{name}.L"] = line[number], line[number + 1]
            ends[f"{name}.R"] = tuple(Vector((-end.x, end.y, end.z)) for end in line[number : number + 2])
    return {name: tuple(Vector([round(value, 3) + 0.0 for value in end]) for end in ends[name]) for name in PARENTS}


_BODIES = {}


def add_body(plan=fighter.FIGHTER, name="Fighter"):
    """The finished fighter: both halves as one mesh, with a material for each color.

    Each plan is built once and copied after that, because building it takes long.
    """
    key = id(plan)
    if key not in _BODIES:
        if plan is not fighter.FIGHTER and id(fighter.FIGHTER) not in _BODIES:
            _BODIES[id(fighter.FIGHTER)] = _grown_body(fighter.FIGHTER)
            common.reset_scene()
        _BODIES[key] = _grown_body(plan)
        if plan is not fighter.FIGHTER:
            _BODIES[key] = _numbered_like(_BODIES[id(fighter.FIGHTER)], _BODIES[key])
        common.reset_scene()
    points, faces, colors = _BODIES[key]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(points, [], faces)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    for number, color in enumerate(dict.fromkeys(colors)):
        material = bpy.data.materials.new(MATERIALS[color])
        shader = material.node_tree.nodes["Principled BSDF"]
        shader.inputs["Base Color"].default_value = common.linear_of(color)
        shader.inputs["Roughness"].default_value = 0.8
        mesh.materials.append(material)
        for face, own in zip(mesh.polygons, colors):
            if own == color:
                face.material_index = number
    return obj


def _numbered_like(first: tuple, body: tuple) -> tuple:
    """The same body, with its points and faces in the order of another one that grew in the same steps.

    One pair of corners decides all the others, because each edge leads to the next face. So every pair is tried.
    """
    _points, faces, colors = first
    points, own_faces, own_colors = body

    def by_edge(sides):
        return {(side[at], side[(at + 1) % len(side)]): (number, at) for number, side in enumerate(sides) for at in range(len(side))}

    edges, own_edges = by_edge(faces), by_edge(own_faces)

    def walk(own, shift):
        order, found, todo = {0: (own, shift)}, {}, [0]
        while todo:
            number = todo.pop()
            own, shift = order[number]
            side, own_side = faces[number], own_faces[own]
            if len(side) != len(own_side) or colors[number] != own_colors[own]:
                return None
            for at, corner in enumerate(side):
                here = own_side[(at + shift) % len(side)]
                if found.setdefault(corner, here) != here:
                    return None
                there = own_side[(at + 1 + shift) % len(side)]
                follow, own_follow = edges.get((side[(at + 1) % len(side)], corner)), own_edges.get((there, here))
                if (follow is None) != (own_follow is None):
                    return None
                if follow and follow[0] not in order:
                    order[follow[0]] = own_follow[0], (own_follow[1] - follow[1]) % len(side)
                    todo.append(follow[0])
        return found if len(order) == len(faces) else None

    if len(faces) == len(own_faces) and len(first[0]) == len(points):
        for own, side in enumerate(own_faces):
            for shift in range(len(side)):
                found = walk(own, shift)
                if found:
                    return [points[found[number]] for number in range(len(points))], faces, colors
    common.fail("this body did not grow in the same steps as the first one")


def _grown_body(plan) -> tuple:
    """The points and faces of the whole body, and the color of each face."""
    grown = fighter.fighter(plan)
    obj = grown.obj
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_apply(modifier="Mirror")
    half = sum(len(faces) for faces in grown.groups.values())
    if len(obj.data.polygons) != 2 * half:
        common.fail(f"the whole body has {len(obj.data.polygons)} faces, expected {2 * half}")
    colors = [None] * (2 * half)
    for part, faces in grown.groups.items():
        for face in faces:
            colors[face] = colors[face + half] = fighter.COLORS[part]
    # In a fixed order, so that the files of the lessons change only when the body does.
    order = sorted(range(len(obj.data.vertices)), key=lambda vertex: tuple(round(value, 4) for value in obj.data.vertices[vertex].co))
    place = {vertex: number for number, vertex in enumerate(order)}
    sides = []
    for face, color in zip(obj.data.polygons, colors):
        side = [place[vertex] for vertex in face.vertices]
        start = side.index(min(side))
        sides.append((tuple(side[start:] + side[:start]), color))
    sides.sort()
    return [tuple(obj.data.vertices[vertex].co) for vertex in order], [side for side, _color in sides], [color for _side, color in sides]


def color_groups(obj) -> tuple[dict, dict]:
    """The faces of each material, and what they look like on the site."""
    groups, paints = {}, {}
    for number, slot in enumerate(obj.material_slots):
        name = slot.material.name.lower()
        faces = [face.index for face in obj.data.polygons if face.material_index == number]
        if faces:
            groups[name] = faces
            color = slot.material.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value
            paints[name] = {"color": common.hex_of(color), "metallic": 0, "roughness": 0.8}
    return groups, paints


def add_rig(ends: dict | None = None, names=None, parents: dict | None = None, name="Rig"):
    """An armature with these bones. `names` leaves out the others."""
    ends, parents = ends or skeleton(), parents or PARENTS
    armature = bpy.data.armatures.new(name)
    rig = bpy.data.objects.new(name, armature)
    bpy.context.scene.collection.objects.link(rig)
    rig.show_in_front = True
    with editing(rig) as bones:
        for bone in names or ends:
            made = bones.new(bone)
            made.head, made.tail = ends[bone]
        for bone in bones:
            parent = parents.get(bone.name)
            if parent and parent in bones:
                bone.parent = bones[parent]
                bone.use_connect = (bone.head - bone.parent.tail).length < 1e-4
        bpy.ops.armature.select_all(action="SELECT")
        bpy.ops.armature.calculate_roll(type="GLOBAL_POS_Y")
    return rig


class editing:
    """Edit Mode of an armature, and back to Object Mode after it."""

    def __init__(self, rig):
        self.rig = rig

    def __enter__(self):
        facts.click(self.rig)
        bpy.ops.object.mode_set(mode="EDIT")
        return self.rig.data.edit_bones

    def __exit__(self, *_error):
        bpy.ops.object.mode_set(mode="OBJECT")


def add_prop(name: str, points: list, faces: list, color: str, metallic: float = 0.0):
    """A thing that the fighter carries, in one color."""
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(points, [], faces)
    mesh.update()
    material = bpy.data.materials.new(name)
    shader = material.node_tree.nodes["Principled BSDF"]
    shader.inputs["Base Color"].default_value = common.linear_of(color)
    shader.inputs["Metallic"].default_value = metallic
    shader.inputs["Roughness"].default_value = 0.5
    mesh.materials.append(material)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def _box(low, high, taper=1.0):
    """The points and faces of a box. `taper` makes its upper end smaller."""
    middle = [(a + b) / 2 for a, b in zip(low, high)]
    points = [
        (*(middle[axis] + ((low, high)[pick[axis]][axis] - middle[axis]) * (taper if pick[2] else 1) for axis in (0, 1)), (low, high)[pick[2]][2])
        for pick in ((x, y, z) for z in (0, 1) for x, y in ((0, 0), (1, 0), (1, 1), (0, 1)))
    ]
    return points, [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]


def add_sword():
    """A sword with its origin in the grip. It points along its own Z."""
    points, faces = [], []
    for low, high, taper in (((-0.018, -0.018, -0.1), (0.018, 0.018, 0.09), 1), ((-0.1, -0.022, 0.09), (0.1, 0.022, 0.125), 1), ((-0.036, -0.011, 0.125), (0.036, 0.011, 0.72), 0.75), ((-0.027, -0.00825, 0.72), (0.027, 0.00825, 0.8), 0.08)):
        own, sides = _box(low, high, taper)
        faces += [tuple(len(points) + vertex for vertex in face) for face in sides]
        points += own
    return add_prop("Sword", points, faces, "#C2C7CF", 0.0)


def add_shield():
    """A round shield with its origin at the back, where the arm is. Its front looks along its own Z."""
    rings = [(0.24, 0.02), (0.25, 0.045), (0.12, 0.07)]
    points = [(radius * math.cos(math.tau * side / 10), radius * math.sin(math.tau * side / 10), z) for radius, z in rings for side in range(10)] + [(0, 0, 0.02), (0, 0, 0.09)]
    faces = [(start + side, start + (side + 1) % 10, start + 10 + (side + 1) % 10, start + 10 + side) for start in (0, 10) for side in range(10)]
    faces += [(30, (side + 1) % 10, side) for side in range(10)] + [(20 + side, 20 + (side + 1) % 10, 31) for side in range(10)]
    return add_prop("Shield", points, faces, "#A97B32", 0.0)


def hang(thing, rig, bone: str):
    """Ctrl + P > Bone in Pose Mode: the thing keeps its place and follows one bone."""
    facts.click(thing)
    rig.select_set(True)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="POSE")
    click_bone(rig, bone)
    bpy.ops.object.parent_set(type="BONE")
    bpy.ops.object.mode_set(mode="OBJECT")


def bind(body, rig):
    """Ctrl + P > With Automatic Weights: the body first, then the rig."""
    facts.click(body)
    rig.select_set(True)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.parent_set(type="ARMATURE_AUTO")


# The boots below the ankle, and the face from the mouth to the forehead. Meters, in the rest pose.
BOOTS = {"Foot.L": ((0.0, -0.3, -0.02), (0.3, 0.3, 0.155)), "Foot.R": ((-0.3, -0.3, -0.02), (0.0, 0.3, 0.155))}
FACE = ((-0.2, -0.3, 1.56), (0.2, 0.3, 1.7))


def finished():
    """The fighter bound to its bones with clean weights, as lesson 6-03 leaves it."""
    body, rig = add_body(), add_rig()
    bind(body, rig)
    for bone, box in BOOTS.items():
        paint(body, bone, *box)
    paint(body, HEAD, *FACE)
    clean_weights(body, rig)
    return body, rig


def constrain(rig, kind: str, owner: str, target: str | None = None, **settings):
    """Shift + Ctrl + C in Pose Mode: the target is selected first, the bone that gets the constraint last."""
    facts.click(rig)
    bpy.ops.object.mode_set(mode="POSE")
    pick(rig, *([target] if target else []), owner)
    bpy.ops.pose.constraint_add_with_targets(type=kind)
    made = rig.pose.bones[owner].constraints[-1]
    if made.type != kind or (target and made.subtarget != target):
        common.fail(f"{owner} got {made.type} with the target {getattr(made, 'subtarget', None)}, not {kind} with {target}")
    for name, value in settings.items():
        setattr(made, name, value)
    bpy.ops.object.mode_set(mode="OBJECT")
    return made


def with_names(rig):
    """The rig as a starter that is about its bones: each shows its name, and none is selected yet."""
    rig.data.show_names = True
    facts.click(rig)
    for mode, select in (("POSE", bpy.ops.pose.select_all), ("EDIT", bpy.ops.armature.select_all)):
        bpy.ops.object.mode_set(mode=mode)
        select(action="DESELECT")
    bpy.ops.object.mode_set(mode="OBJECT")


def on_bone(rig, name: str, mode: str = "POSE"):
    """A click on a bone, in Pose Mode or in Edit Mode. The Bone tabs show the active one."""
    facts.click(rig)
    bpy.ops.object.mode_set(mode=mode)
    click_bone(rig, name)


# Clicks on bones. Blender has no operator for one that works without a window, so these do what its source says:
# ED_armature_edit_select_pick_bone in armature_select.cc and ED_armature_pose_select_pick_bone in pose_select.cc of
# Blender 5.2. Which bone or ball lies under the mouse they can't say.

# Every click since a `Walk` last looked: the name, the part, whether Shift was held, the bone that was active before,
# and for a ball whether it is the lower or the upper one of its bone.
CLICKS: list[dict] = []


def ends_selected(bones) -> dict:
    """Which ends of each bone are selected in Edit Mode: the root, the tip. Two bones that are connected share an end."""
    return {bone.name: [bone.parent.select_tail if bone.use_connect else bone.select_head, bone.select_tail] for bone in bones}


def _select_ends(bones, ends: dict):
    """Selects these ends, and each bone with both of them, as ED_armature_edit_sync_selection does."""
    for bone in bones:
        root, tip = ends[bone.parent.name][1] if bone.use_connect else ends[bone.name][0], ends[bone.name][1]
        bone.select, bone.select_head, bone.select_tail = root and tip, root, tip


def click_bone(rig, name: str, shift: bool = False, part: str = "bone"):
    """A click on a bone in Edit Mode, Pose Mode or Weight Paint. In Edit Mode `part` can be one of its balls: "root" or "tip".

    A plain click selects only that. With Shift it is added, or taken away if it was selected; in Pose Mode a bone that
    is selected and not active only gets active. What a click selects is the active bone after it.
    """
    editing = rig.mode == "EDIT"
    bones = rig.data.edit_bones if editing else rig.data.bones
    bone, was = bones[name], bones.active
    CLICKS.append({"name": name, "part": part, "shift": shift, "was": was and was.name})
    if not editing:
        if part != "bone":
            common.fail(f"a ball of {name} can be selected only in Edit Mode")
        posed = rig.pose.bones[name]
        away = shift and posed.select and was == bone
        if not shift:
            for other in rig.pose.bones:
                other.select = False
        bones.active = bone
        posed.select = not away
        body = bpy.context.view_layer.objects.active
        if body and body.mode == "WEIGHT_PAINT" and name in body.vertex_groups:
            body.vertex_groups.active_index = body.vertex_groups[name].index
        return
    if part == "root" and bone.use_connect:
        common.fail(f"{name} has no ball at its root: it is the tip of {bone.parent.name}")
    if part != "bone":
        CLICKS[-1]["side"] = "lower" if (bone.head.z < bone.tail.z) == (part == "root") else "upper"
    ends = ends_selected(bones)
    if not shift:
        ends = {other: [False, False] for other in ends}
    root, tip = (ends[bone.parent.name], 1) if bone.use_connect else (ends[name], 0), (ends[name], 1)
    away = shift and all(end[at] for end, at in {"bone": (root, tip), "root": (root,), "tip": (tip,)}[part])
    if away and part == "bone" and bone.use_connect and bone.parent.select:
        tip[0][1] = False  # the ball between two bones stays with the other one
    else:
        for end, at in {"bone": (root, tip), "root": (root,), "tip": (tip,)}[part]:
            end[at] = not away
    # Blender's API selects a bone when it makes it active, so the ends come after that.
    if root[0][root[1]] or tip[0][1]:
        bones.active = bone
    _select_ends(bones, ends)


def click_nothing(rig):
    """A click on an empty place. The active bone stays the active one."""
    (bpy.ops.armature if rig.mode == "EDIT" else bpy.ops.pose).select_all(action="DESELECT")


def pick(rig, first: str, *more: str):
    """A click on a bone, and with Shift on more of them. The last one is active."""
    click_bone(rig, first)
    for name in more:
        click_bone(rig, name, shift=True)
    return rig.data.edit_bones


# The handles that lessons 6-04 and 6-05 add. They bend nothing themselves.
LOOK = "Look"
LEG_CONTROLS = ("Foot IK.L", "Knee Pole.L", "Foot IK.R", "Knee Pole.R")
LEFT_LEG = ("Upper Leg.L", "Lower Leg.L", "Foot.L", "Foot IK.L", "Knee Pole.L")
HANDLE = 0.35


def add_look(rig, done=True):
    """The steps with Blender's own tools: a bone out of the tip of Head, without a parent, in front of the face. `done` can be "free", before it is moved."""
    with editing(rig) as bones:
        click_bone(rig, HEAD, part="tip")
        grow(rig, LOOK)
        if done:
            click_bone(rig, LOOK)
            bpy.ops.armature.parent_clear(type="CLEAR")
        if done is True:
            bpy.ops.transform.translate(value=(0, -0.6, 0))
            bpy.ops.transform.translate(value=(0, 0, -0.1))
            bones[LOOK].use_deform = False


def grow(rig, name: str):
    """E, then Y, -0.1 and Enter, and F2. The new bone is the active one, and only its tip is selected."""
    bpy.ops.armature.extrude_move(TRANSFORM_OT_translate={"value": (0, -0.1, 0)})
    rig.data.edit_bones.active.name = name


def add_leg_controls(rig, pole: bool | str = True, foot=True):
    """The steps with Blender's own tools: a copy of the foot, and a bone out of the knee.

    Without `foot` the copy is as Shift + D leaves it, but for its name. `pole` can be "grown", before it is moved.
    """
    with editing(rig) as bones:
        click_bone(rig, "Foot.L")
        bpy.ops.armature.duplicate()
        bones.active.name = "Foot IK.L"
        if not foot:
            return
        bpy.ops.armature.parent_clear(type="CLEAR")
        bones["Foot IK.L"].use_deform = False
        bones["Foot IK.L"].length = HANDLE
        if not pole:
            return
        click_bone(rig, "Upper Leg.L", part="tip")
        grow(rig, "Knee Pole.L")
        if pole == "grown":
            return
        click_bone(rig, "Knee Pole.L")
        bpy.ops.armature.parent_clear(type="CLEAR")
        bones["Knee Pole.L"].use_deform = False
        bpy.ops.transform.translate(value=(0, -0.4, 0))


def symmetrize(rig):
    """Armature > Symmetrize, after a click on each bone of the left leg."""
    facts.click(rig)
    bpy.ops.object.mode_set(mode="EDIT")
    pick(rig, *LEFT_LEG)
    bpy.ops.armature.symmetrize()
    bpy.ops.object.mode_set(mode="OBJECT")


def add_leg_rules(rig):
    """Inverse Kinematics and Copy Rotation for the left leg, as lesson 6-05 sets them."""
    constrain(rig, "IK", "Lower Leg.L", "Foot IK.L", chain_count=2, pole_target=rig, pole_subtarget="Knee Pole.L", pole_angle=math.radians(-90))
    constrain(rig, "COPY_ROTATION", "Foot.L", "Foot IK.L")


def move(rig, bone: str, by):
    """G in Pose Mode, in the directions of the world."""
    bpy.context.view_layer.update()
    posed = rig.pose.bones[bone]
    matrix = posed.matrix.copy()
    matrix.translation += Vector(by)
    posed.matrix = matrix
    bpy.context.view_layer.update()


def paint(body, bone: str, low, high, side: int = 0):
    """Makes every point in a box follow only this bone, as painting it red with Auto Normalize does. `side` 1 is only +X."""
    group = body.vertex_groups[bone]
    for vert in body.data.vertices:
        if all(a <= value <= b for a, value, b in zip(low, vert.co, high)) and vert.co.x * side >= 0:
            for other in body.vertex_groups:
                other.remove([vert.index])
            group.add([vert.index], 1.0, "REPLACE")


def clean_weights(body, rig, most: int = 4):
    """Weights > Limit Total and Weights > Normalize All, in Weight Paint."""
    facts.click(body)
    rig.select_set(True)
    bpy.ops.object.mode_set(mode="WEIGHT_PAINT")
    bpy.ops.object.vertex_group_limit_total(limit=most)
    bpy.ops.object.vertex_group_normalize_all(lock_active=False)
    bpy.ops.object.mode_set(mode="OBJECT")


def turn(rig, bone: str, axis: str, degrees: float):
    """R, X or Y or Z, a number: turns a bone in Pose Mode around an axis of the world."""
    posed = rig.pose.bones[bone]
    bpy.context.view_layer.update()
    matrix = rig.matrix_world @ posed.matrix
    about = Matrix.Translation(matrix.translation)
    posed.matrix = rig.matrix_world.inverted() @ about @ Matrix.Rotation(math.radians(degrees), 4, axis) @ about.inverted() @ matrix
    bpy.context.view_layer.update()


HANDLES = (*LEG_CONTROLS, LOOK)
LEFT_AND_MIDDLE = [name for name in PARENTS if not name.endswith(".R")]
LYING = {
    "Sword": Matrix.Translation((-0.7, 0, 0.022)) @ Matrix.Rotation(math.radians(90), 4, "X"),
    "Shield": Matrix.Translation((0.75, 0.1, -0.02)),
}


def in_hand(plan) -> dict:
    """The sword with its grip in the right glove, and the shield at the outside of the left lower arm."""
    ends = skeleton(plan)
    grip = ends["Hand.R"][0].lerp(ends["Hand.R"][1], 0.65)
    middle = ends["Lower Arm.L"][0].lerp(ends["Lower Arm.L"][1], 0.5)
    turn = math.radians(90 - plan["arm_turn"])
    away = Vector((math.sin(turn), 0, math.cos(turn))) * 0.035 * plan["arm_thick"]
    return {"Sword": Matrix.Translation(grip), "Shield": Matrix.Translation(middle + away) @ Matrix.Rotation(turn, 4, "Y")}


def symmetrize_all(rig):
    """A and Armature > Symmetrize."""
    facts.click(rig)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.armature.select_all(action="SELECT")
    bpy.ops.armature.symmetrize()
    bpy.ops.object.mode_set(mode="OBJECT")


def complete(bones=LEFT_AND_MIDDLE, handles=True, both=True, bound=True, stiff=True, clean=True, look=True, armed=True, moves=(), turns=(), plan=fighter.FIGHTER, ends=None, held=None):
    """The fighter of lesson 6-07 after a number of steps, or its finished rig. Everything is built in the order of that lesson.

    `ends` and `held` are the places of the bones and of the weapons, if they are not those of the plan.
    """
    body = add_body(plan)
    held = held or in_hand(plan)
    things = [add_sword(), add_shield()]
    for thing in things:
        thing.matrix_world = (held if armed else LYING)[thing.name]
    if not bones:
        return None
    ends = ends or skeleton(plan)
    rig = add_rig({name: ends[name] for name in bones})
    if handles:
        add_leg_controls(rig)
        add_look(rig)
        add_leg_rules(rig)
    if both:
        symmetrize_all(rig)
    if bound:
        bind(body, rig)
        if stiff:
            for side, letter in ((1, "L"), (-1, "R")):
                top = ends[f"Foot.{letter}"][0].z + 0.035
                paint(body, f"Foot.{letter}", (-1, -1, -1), (1, 1, top), side)
            paint(body, "Head", (-1, -1, ends["Head"][0].z + 0.02), (1, 1, ends["Head"][1].z - 0.05))
        if clean:
            clean_weights(body, rig)
    if look:
        constrain(rig, "DAMPED_TRACK", "Head", LOOK, track_axis="TRACK_NEGATIVE_Z")
    if armed:
        bpy.context.view_layer.update()
        hang(things[0], rig, "Hand.R")
        hang(things[1], rig, "Lower Arm.L")
    for bone, by in moves:
        move(rig, bone, by)
    for by in turns:
        turn(rig, *by)
    bpy.context.view_layer.update()
    return rig


STANCE = {
    "moves": [("Hips", (0, 0.02, -0.15)), ("Foot IK.L", (0.07, -0.26, 0)), ("Knee Pole.L", (0.15, -0.2, 0)), ("Foot IK.R", (-0.08, 0.22, 0)), ("Knee Pole.R", (-0.2, 0, 0)), ("Look", (0.05, 0, -0.1))],
    "turns": [
        ("Spine", "Z", -10), ("Chest", "Z", -10), ("Chest", "X", 6), ("Flame", "X", 14),
        ("Upper Arm.R", "Y", 45), ("Upper Arm.R", "Z", 25), ("Lower Arm.R", "Y", 55), ("Hand.R", "Z", 60), ("Hand.R", "X", 45),
        ("Upper Arm.L", "Y", 5), ("Upper Arm.L", "Z", -45), ("Lower Arm.L", "Z", -65),
    ],
}
LUNGE = {
    "moves": [("Hips", (0, -0.06, -0.14)), ("Foot IK.L", (0.08, -0.3, 0)), ("Knee Pole.L", (0.2, -0.2, 0)), ("Foot IK.R", (-0.1, 0.22, 0)), ("Knee Pole.R", (-0.25, 0, 0)), ("Look", (0, 0, -0.15))],
    "turns": [
        ("Spine", "X", 10), ("Spine", "Z", 14), ("Chest", "Z", 14), ("Flame", "X", 18),
        ("Upper Arm.R", "Z", 70), ("Upper Arm.R", "X", -10), ("Lower Arm.R", "Z", 15), ("Hand.R", "X", 65),
        ("Upper Arm.L", "Z", -30), ("Lower Arm.L", "Z", -75),
    ],
}


# The bones as the site draws them.


def slug(bone: str) -> str:
    return bone.lower().replace(".", "_").replace(" ", "_").replace("-", "_")


_PYRAMID = [(0, 0, 0), (0.1, 0.1, 0.1), (-0.1, 0.1, 0.1), (-0.1, 0.1, -0.1), (0.1, 0.1, -0.1), (0, 1, 0)]
_PYRAMID_FACES = [(0, 1, 2), (0, 2, 3), (0, 3, 4), (0, 4, 1), (5, 2, 1), (5, 3, 2), (5, 4, 3), (5, 1, 4)]


def _ball():
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1)
    points = [tuple(vert.co) for vert in bm.verts]
    faces = [tuple(vert.index for vert in face.verts) for face in bm.faces]
    bm.free()
    return points, faces


BALL, BALL_FACES = None, None


def _pieces(bones: list, loose: list) -> list:
    """What there is to draw: a name, whether it is a ball, the bone, and for a ball the end of the bone."""
    return [piece for bone in bones for piece in (
        (slug(bone), "bone", bone),
        *([(f"{slug(bone)}_root", "head", bone)] if bone in loose else []),
        (f"{slug(bone)}_tip", "tail", bone),
    )]


def _wire(rig, bone: str) -> list:
    """The lines of the shape that a control shows instead of a bone, with at most twelve lines for a ring. In the space of the bone."""
    mesh = rig.pose.bones[bone].custom_shape.data
    near = {vert.index: [] for vert in mesh.vertices}
    for edge in mesh.edges:
        for one, other in (edge.vertices, reversed(edge.vertices)):
            near[one].append(other)
    lines, done = [], set()
    # Corners where a line ends or splits first, and then rings, which have none.
    for start in sorted(near, key=lambda vertex: len(near[vertex]) == 2):
        for follow in near[start]:
            chain, last = [start], start
            step = follow
            while frozenset((last, step)) not in done:
                done.add(frozenset((last, step)))
                chain.append(step)
                if len(near[step]) != 2 or step == start:
                    break
                last, step = step, next(other for other in near[step] if other != last)
            if len(chain) > 1:
                every = max(1, math.ceil((len(chain) - 1) / 12))
                kept = [*chain[:-1:every], chain[-1]]
                lines += zip(kept, kept[1:])
    return [(mesh.vertices[one].co.copy(), mesh.vertices[other].co.copy()) for one, other in lines]


def _wire_place(rig, bone: str) -> Matrix:
    posed = rig.pose.bones[bone]
    size = Matrix.Diagonal((*(value * (posed.length if posed.use_custom_shape_bone_size else 1) for value in posed.custom_shape_scale_xyz), 1))
    turn = Matrix.LocRotScale(posed.custom_shape_translation, posed.custom_shape_rotation_euler, None)
    return rig.matrix_world @ (posed.custom_shape_transform or posed).matrix @ turn @ size


def _tube(start, end, width=0.004) -> list:
    """A thin bar with three sides, for a line that has to be seen."""
    along = (end - start).normalized()
    side = along.cross(Vector((0, 0, 1)) if abs(along.z) < 0.9 else Vector((1, 0, 0))).normalized()
    up = along.cross(side)
    around = [side * math.cos(angle) * width + up * math.sin(angle) * width for angle in (0, math.tau / 3, 2 * math.tau / 3)]
    return [tuple(end_ + offset) for end_ in (start, end) for offset in around]


_TUBE_FACES = [(0, 3, 4, 1), (1, 4, 5, 2), (2, 5, 3, 0)]


def root_balls(rig, bones: list, loose) -> dict:
    """The ball at the root of each bone, by the names of the page: its own, or that at the tip of its parent.

    Blender draws a ball at the root only for a bone that is not connected (draw_points in overlay_armature.cc). In Pose
    Mode it has the color of the bone. In Edit Mode each ball has its own, and a connected bone and its parent share one.
    """
    balls = {}
    for bone in rig.data.bones if rig else ():
        if bone.name not in bones:
            continue
        if not bone.use_connect and bone.name not in loose:
            common.fail(f"{bone.name} is not connected, so it needs a ball at its root")
        balls[slug(bone.name)] = f"{slug(bone.parent.name)}_tip" if bone.use_connect else f"{slug(bone.name)}_root"
    return balls


def shown_bones(select: list, balls: dict, mode: str) -> list[str]:
    """What the page colors in a step that selects these: a bone brings its balls along. `splitLook` in web/src/lib/rig.ts does the same.

    `balls` are those of `root_balls`, and "rig" stands for all bones.
    """
    found = set()
    for name in dict.fromkeys(other for name in select for other in (balls if name == "rig" else [name])):
        found.add(name)
        if name in balls:
            found.add(f"{name}_tip")
            if mode == "edit" or balls[name] == f"{name}_root":
                found.add(balls[name])
    return sorted(found)


def selected_bones(rig, bones=None) -> list[str]:
    """What Blender colors in Edit, Pose or Weight Paint Mode, by the names of the page: bones, and the balls at their ends. `bones` leaves out the others."""
    if rig.mode == "EDIT":
        parts = [(bone.name, bone.select, bone.select_tail, bone.select_head and not bone.use_connect) for bone in rig.data.edit_bones]
    else:
        parts = [(bone.name, bone.select, bone.select, bone.select and not bone.bone.use_connect) for bone in rig.pose.bones]
    return sorted(
        name
        for bone, whole, tip, root in parts
        if bones is None or bone in bones
        for name, on in ((slug(bone), whole), (f"{slug(bone)}_tip", tip), (f"{slug(bone)}_root", root))
        if on
    )


def _placed(rig, bone: str) -> Matrix | None:
    posed = rig.pose.bones.get(bone) if rig else None
    if posed is None:
        return None
    return rig.matrix_world @ posed.matrix @ Matrix.Scale(posed.length, 4)


def export_rig(path, stages: dict, bones: list, loose=(HIPS, *LOOSE), parents: dict | None = None, body="Fighter", rig="Rig", weights: dict | None = None, props: dict | None = None, between: dict | None = None, controls: tuple | None = None, clips: dict | None = None, apart: list | None = None, true_to: float = 0.012):
    """Writes build.json: the body and the bones in every stage.

    `stages` maps the name of a shape to a function that builds the scene. `bones` are all bones of the lesson. One that
    a stage does not have yet is folded to a point at the tip of its parent, or where it will start. `weights` maps a
    shape to the bone whose weights it shows. `props` maps a group to the name of one more mesh that every stage has.
    `controls` is the name of a second armature with wire shapes, as Rigify makes it, and those of its bones to draw.
    `clips` maps a clip to the shape it starts with, a function that builds the scene, the first and the last frame, and
    where the loop ends or None. `apart` are the shapes that have nothing to do with the others, as those of the exercise.
    `true_to` is how far a clip may be from Blender between two shapes: a fast one needs less care than a slow one.
    """
    global BALL, BALL_FACES
    BALL, BALL_FACES = BALL or _ball()[0], BALL_FACES or _ball()[1]
    parents = {**PARENTS, **(parents or {})}
    pieces = _pieces(bones, [bone for bone in bones if bone in loose])
    faces, groups, colors, seen, starts = [], {}, {}, {}, {}
    read, lines, balls = {}, {}, {}

    def look(shape):
        """Takes the picture of the scene as it is now."""
        nonlocal faces, groups, colors, seen
        bpy.context.view_layer.update()
        graph = bpy.context.evaluated_depsgraph_get()
        points, meshes = [], []
        for name in (body, *(props or {}).values()):
            obj = bpy.data.objects[name].evaluated_get(graph)
            points += [tuple(obj.matrix_world @ vert.co) for vert in obj.data.vertices]
            meshes.append(bpy.data.objects[name])
        armature = bpy.data.objects.get(rig)
        placed = {bone: _placed(armature, bone) for bone in bones}
        balls[shape] = root_balls(armature, bones, loose)
        for bone, matrix in placed.items():
            if matrix is not None:
                starts.setdefault(bone, matrix.translation.copy())
        shown = {}
        if weights and shape in weights:
            shown = _weights(meshes[0], weights[shape])
        wires = {}
        maker = bpy.data.objects.get(controls[0]) if controls else None
        for bone in controls[1] if maker else ():
            place = _wire_place(maker, bone)
            lines.setdefault(bone, _wire(maker, bone))
            wires[bone] = [corner for one, other in lines[bone] for corner in _tube(place @ one, place @ other)]
        read[shape] = points, placed, shown, wires
        if not faces:
            first = 0
            for number, obj in enumerate(meshes):
                own = len(faces)
                faces += [tuple(first + vertex for vertex in face.vertices) for face in obj.data.polygons]
                if number == 0:
                    groups, colors = color_groups(obj)
                else:
                    group = list(props)[number - 1]
                    groups[group] = list(range(own, len(faces)))
                    shader = obj.material_slots[0].material.node_tree.nodes["Principled BSDF"]
                    colors[group] = {"color": common.hex_of(shader.inputs["Base Color"].default_value), "metallic": 0, "roughness": 0.8}
                first += len(obj.data.vertices)
            seen = {"points": first, "faces": len(faces)}
        elif len(points) != seen["points"]:
            common.fail(f"{shape} has {len(points)} points, and the first shape {seen['points']}")

    for shape, make in stages.items():
        common.reset_scene()
        make()
        look(shape)
    played, far = {}, list(apart or [])
    for name, (start, make, first, last, end) in (clips or {}).items():
        common.reset_scene()
        make()
        frames = {}
        for frame in range(first, last + 1):
            bpy.context.scene.frame_set(frame)
            look((name, frame))
            frames[frame] = [value for point in read[name, frame][0] for value in point]
        keys = [frame for frame in animating.key_frames(bpy.data.objects[rig]) if first <= frame <= last]
        shown = []
        for frame in animating.thin(frames, true_to, keep=keys):
            same = next((shape for shape, other in read.items() if isinstance(shape, str) and _same(read[name, frame], other)), None)
            if frame == first and same != start:
                common.fail(f"the clip {name} does not start with the shape {start}")
            if same is None:
                same = f"{name}_{frame:03}"
                read[same], balls[same] = read[name, frame], balls[name, frame]
                if start in far:
                    far.append(same)
            shown.append([frame, same])
        played[name] = {"frames": shown, "keys": keys, **({"end": end} if end else {})}
        for frame in frames:
            del read[name, frame], balls[name, frame]
    for name, kind, _bone in pieces:
        start = seen["points"] + sum(len(_PYRAMID) if other == "bone" else len(BALL) for _name, other, _ in pieces[: [piece[0] for piece in pieces].index(name)])
        own = len(faces)
        faces += [tuple(start + vertex for vertex in face) for face in (_PYRAMID_FACES if kind == "bone" else BALL_FACES)]
        groups[name] = list(range(own, len(faces)))
    first = seen["points"] + sum(len(_PYRAMID) if kind == "bone" else len(BALL) for _name, kind, _ in pieces)
    drawn = [bone for bone in controls[1] if bone in lines] if controls else []
    for bone in drawn:
        own = len(faces)
        for _line in lines[bone]:
            faces += [tuple(first + vertex for vertex in face) for face in _TUBE_FACES]
            first += 6
        groups[f"ctrl_{slug(bone)}"] = list(range(own, len(faces)))
    shapes, heat = {}, {}
    for shape, (points, placed, shown, wires) in read.items():
        all_points = list(points)
        for _name, kind, bone in pieces:
            matrix = placed[bone]
            if matrix is None:
                parent = parents.get(bone)
                there = placed.get(parent)
                fold = there @ Vector((0, 1, 0)) if there is not None and bone not in loose else starts[bone]
                all_points += [tuple(fold)] * (len(_PYRAMID) if kind == "bone" else len(BALL))
            elif kind == "bone":
                all_points += [tuple(matrix @ Vector(corner)) for corner in _PYRAMID]
            else:
                middle = matrix @ Vector((0, 1 if kind == "tail" else 0, 0))
                # A connected bone has no ball of its own at the root, so that one is folded to a point.
                size = 0.008 + 0.04 * matrix.to_scale().y if kind == "tail" or balls[shape][slug(bone)] == f"{slug(bone)}_root" else 0
                all_points += [tuple(middle + Vector(corner) * size) for corner in BALL]
        for bone in drawn:
            at = next(other[3][bone] for other in read.values() if bone in other[3])
            middle = tuple(sum(axis) / len(at) for axis in zip(*at))
            all_points += wires.get(bone) or [middle] * len(at)
        shapes[shape] = all_points
        if shown:
            heat[shape] = [shown.get(vertex, 0.0) for vertex in range(len(all_points))]
    mesh = bpy.data.meshes.new("Rigged")
    mesh.from_pydata(shapes[next(iter(shapes))], [], faces)
    names = [name for name, _kind, _bone in pieces] + [f"ctrl_{slug(bone)}" for bone in drawn]
    common.export_build(
        path, mesh, shapes, groups,
        objects=list(props or {}) or None,
        paints={shape: colors for shape in shapes},
        clay_groups=[name for name, kind, _bone in pieces if kind != "bone"] + names[len(pieces):],
        rig={"object": "rig", "body": "fighter", "bones": names, **_roots(balls)},
        weights=heat or None,
        between=_ways(stages, played, between) or None,
        clips=played or None,
        apart=sorted(far) or None,
    )
    return names


def _roots(balls: dict) -> dict:
    """`roots` has the ball at the root of every bone, and `rootsIn` what is different in a shape."""
    roots = {}
    for own in reversed(balls.values()):
        roots.update(own)
    changed = {shape: {bone: ball for bone, ball in own.items() if ball != roots[bone]} for shape, own in balls.items()}
    return {"roots": roots, "rootsIn": {shape: own for shape, own in changed.items() if own}}


def _ways(stages, played: dict, given: dict | None) -> dict:
    """The shapes that a blend from one stage to another passes through: those of a clip that has both.

    A blend moves each point straight, so a sword that turns by 170 degrees would shrink to nothing on the way. Where a
    clip has the way from the one to the other, the blend takes it. Of two ways it is the shorter one.
    """
    ways = {start: dict(others) for start, others in (given or {}).items()}
    for clip in played.values():
        shapes = [shape for _frame, shape in clip["frames"]]
        for first, start in enumerate(shapes):
            for last in range(first + 2, len(shapes)):
                end, stops = shapes[last], [shape for one, shape in zip(shapes[first:last], shapes[first + 1:last]) if one != shape]
                if start == end or start not in stages or end not in stages or not stops or end in (given or {}).get(start, {}):
                    continue
                known = ways.get(start, {}).get(end)
                if known is None or len(stops) < len(known):
                    ways.setdefault(start, {})[end] = stops
    # The viewer takes a way backward too, so of the two only the shorter one is kept.
    longer = [(start, end) for start, ends in ways.items() for end, stops in ends.items() if len(stops) > len(ways.get(end, {}).get(start, stops))]
    for start, end in longer:
        del ways[start][end]
    return {start: ends for start, ends in ways.items() if ends}


def _same(one: tuple, other: tuple) -> bool:
    """Whether two pictures show the same: the body and the bones."""
    if any((one[1][bone] is None) != (other[1][bone] is None) for bone in one[1]):
        return False
    bones = all((a.translation - b.translation).length < 5e-4 for bone, a in one[1].items() if a is not None for b in [other[1][bone]])
    return bones and all(abs(a - b) < 5e-4 for point, there in zip(one[0], other[0]) for a, b in zip(point, there))


def _weights(obj, bone: str) -> dict:
    """How much each vertex follows a bone, as Weight Paint shows it."""
    group = obj.vertex_groups[bone].index
    return {vert.index: entry.weight for vert in obj.data.vertices for entry in vert.groups if entry.group == group}


def shapes_of(path) -> dict:
    return json.loads(path.read_text())["shapes"]
