"""Builds the blockout of lesson 5-03 and the dwarf of its exercise, proves the checks and exports the shapes.

Run it with `node scripts/run-blender.mjs solutions/5-03-blockout.py`, then `npm run sync`.
"""

import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))

import body  # noqa: E402
import common  # noqa: E402
import facts  # noqa: E402
import sculpting  # noqa: E402
import studio  # noqa: E402
from replay import TYPED, Replay, choose, press  # noqa: E402

LESSON_ID = "5-03-blockout"
HEAD = 0.24
# A part before all its numbers are typed: half the size, the middle and how much narrower the lower face is.
HALFWAY = {
    "big_cube": ("head", (1, 1, 1), (0, 0, 0), 1),
    "small_cube": ("head", (0.096, 0.12, 0.12), (0, 0, 0), 1),
    "cube": ("head", (0.096, 0.12, 0.12), (0, 0, 1.68), 1),
    "torso_new": ("torso", (0.2, 0.12, 0.2), (0, 0, 0), 1),
    "torso_plain": ("torso", (0.2, 0.12, 0.21), (0, 0, 1.25), 1),
    "pelvis_new": ("pelvis", (0.16, 0.112, 0.16), (0, 0, 0), 1),
    "thigh_new": ("thigh", (0.08, 0.08, 0.2), (0, 0, 0), 1),
    "thigh_plain": ("thigh", (0.08, 0.08, 0.2), (0.1, 0, 0.65), 1),
    "shin_copy": ("shin", (0.08, 0.08, 0.2), (0.1, 0, 0.265), 0.8),
    "foot_new": ("foot", (0.055, 0.1375, 0.055), (0, 0, 0), 1),
    "upper_new": ("upper_arm", (0.05, 0.05, 0.15), (0, 0, 0), 1),
    "upper_plain": ("upper_arm", (0.05, 0.05, 0.15), (0.32, 0, 1.31), 1),
    "hand_new": ("hand", (0.0224, 0.0448, 0.08), (0, 0, 0), 1),
}
# What the last hint says. "Below it" and "turned like the arm" leave a little room, so those are read as in the picture.
HINT = {
    "head": ((0.16, 0.16, 0.16), (0, 0, 1.13), 0, 1), "torso": ((0.25, 0.175, 0.2), (0, 0, 0.77), 0, 1), "pelvis": ((0.21, 0.21, 0.0945), (0, 0, 0.49), 0, 1),
    "thigh": ((0.09, 0.09, 0.09), (0.12, 0, 0.31), 0, 1), "shin": ((0.09, 0.09, 0.09), (0.12, 0, 0.15), 0, 1), "foot": ((0.08, 0.144, 0.08), (0.12, 0, 0.08), 0, 1),
    "upper_arm": ((0.08, 0.08, 0.128), (0.36, 0, 0.82), 35, 1), "forearm": ((0.08, 0.08, 0.128), (0.5, 0, 0.62), 35, 1), "hand": ((0.048, 0.08, 0.08), (0.6, 0, 0.46), 35, 1),
}
# The parts whose lower face the learner clicks.
CLICKED = ("head", "torso", "thigh")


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
    for name, (_half, middle, _lean, _below) in body.HUMAN.items():
        obj = body.body({name: body.HUMAN[name]}, name, mirror=False)
        # The lower face is the first one of a box.
        layers.add(name, obj, {name: range(1, 6), f"{name}_low": [0]} if name in CLICKED else None, core=middle)
        if middle[0]:
            obj.data.transform(np.diag([-1, 1, 1, 1]).tolist())
            obj.data.flip_normals()
            layers.add(f"copy_{name}", obj, core=(-middle[0], *middle[1:]))
    common.reset_scene()
    layers.add("dwarf", facts_mesh(body.body(body.DWARF, "Dwarf")), core=(0, 0, 0.65))

    trunk = ["head", "torso", "pelvis", "neck"]
    leg, arm = ["thigh", "shin", "foot"], ["upper_arm", "forearm", "hand"]
    copies = {}

    def shape(name, *parts, mirrored=False):
        """The parts that are done, and the one that the learner is at. With the modifier, arms and legs have a copy."""
        made = {part: True for part in parts}
        if name in HALFWAY:
            part, *box = HALFWAY[name]
            half, middle, below = box
            made[part] = body.box((half, middle, 0, below))
        if mirrored:
            copies[name] = [f"copy_{part}" for part in made if part in (*leg, *arm)]
            for part in [part for part in made if part in (*leg, *arm)]:
                # A part at the middle lies in its own copy. The copy is a hair smaller, so the learner's box is the one you see.
                hair = 0.0002 if made[part] is not True and middle[0] == 0 else 0
                made[f"copy_{part}"] = True if made[part] is True else [(math.copysign(abs(x) - hair, -x), math.copysign(abs(y) - hair, y), math.copysign(abs(z) - hair, z)) for x, y, z in made[part]]
        return layers.shape(guide=True, **made)

    plan = [
        ("guide", []), ("big_cube", []), ("small_cube", []), ("cube", []), ("head", trunk[:1]),
        ("torso_new", trunk[:1]), ("torso_plain", trunk[:1]), ("torso", trunk[:2]),
        ("pelvis_new", trunk[:2]), ("hips", trunk[:3]), ("middle", trunk),
        ("thigh_new", trunk), ("thigh_plain", trunk), ("thigh", [*trunk, *leg[:1]]),
        ("shin_copy", [*trunk, *leg[:1]]), ("shin", [*trunk, *leg[:2]]), ("foot_new", [*trunk, *leg[:2]]), ("leg", [*trunk, *leg]),
    ]
    shapes = {name: shape(name, *parts) for name, parts in plan}
    done = [*trunk, *leg]
    for name, parts in (
        ("legs", []), ("upper_new", []), ("upper_plain", []), ("upper", arm[:1]), ("forearm", arm[:2]), ("hand_new", arm[:2]), ("body", arm),
    ):
        shapes[name] = shape(name, *done, *parts, mirrored=True)
    shapes["dwarf"] = layers.shape(dwarf=True)
    objects = {"ladder": ["guide"], "person": [name for name in layers.groups if name not in ("guide", "dwarf")], "dwarf": ["dwarf"]}
    common.export_build(path, layers.mesh(), shapes, layers.groups, by_modifier=copies, objects=objects, apart=["big_cube"])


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
    body.body(HINT, "Dwarf")
    good("with the numbers of the last hint")

    common.reset_scene()
    body.body(body.HUMAN, "Dwarf")
    bad("a human", "It is 1.2 to 1.4 m high", "Its head is large", "Its shoulders and arms")
    changed().modifiers.clear()
    bad("only one arm and one leg", "Both sides", "It has two legs", "Its feet stand apart", "An arm hangs", "Its shoulders and arms")
    common.reset_scene()
    close = {name: (half, (middle[0] * 0.5, *middle[1:]), 0, below) if "arm" in name or name == "hand" else (half, middle, lean, below) for name, (half, middle, lean, below) in body.DWARF.items()}
    body.body(close, "Dwarf")
    bad("arms that touch the body", "An arm hangs", "Its shoulders and arms")
    changed(head=lambda half, middle, lean, below: ((0.08, 0.09, 0.17), middle, lean, below))
    bad("a small head", "Its head is large")
    changed(foot=lambda half, middle, lean, below: (half, (0.07, *middle[1:]), lean, below))
    bad("feet that overlap", "Its feet stand apart")
    changed(foot=lambda half, middle, lean, below: (half, (middle[0], middle[1], middle[2] + 0.1), lean, below), shin=None)
    bad("nothing under the legs", "It stands")
    turned = facts_mesh(changed())
    turned.data.transform(Matrix.Rotation(math.pi, 4, "Z"))
    bad("it looks to the back", "It looks to the front")
    obj = changed()
    obj.scale = (1.1, 1.1, 1.0)
    bpy.context.view_layer.update()
    bad("a scale that is not applied", "The scale is applied")
    return proofs


def lower_face(face):
    """The lower face of the part that was added last: the ones before it are not under it."""
    top = max(vert.index for vert in face.verts)
    return face.normal.z < -0.99 and top >= len(bpy.context.object.data.vertices) - 8


def add_mirror(bisect=True, clip=False):
    """Add Modifier > Generate > Mirror, on the object that is in Edit Mode."""
    bpy.ops.object.modifier_add(type="MIRROR")
    modifier = bpy.context.object.modifiers[-1]
    modifier.use_bisect_axis[0], modifier.use_clip = bisect, clip


def follow(lesson):
    """The steps from the first cube to the finished body, with the keys and numbers of their texts."""
    build = json.loads((common.repo_root() / "lessons" / "assets" / LESSON_ID / "build.json").read_text())
    facts.load_starter(lesson)
    obj = bpy.context.object
    names = {"ladder": obj.name, "person": "Body"}
    lines = [common.assert_objects_selected(lesson["steps"][0], names, "step 1, after the button")]
    replay = Replay(lesson, build, leave=("guide", obj.name))

    def faces():
        bpy.ops.mesh.select_mode(type="FACE")
        choose(lower_face)

    def low():
        bpy.context.object.update_from_editmode()
        choose(lower_face)

    def whole_leg():
        """L with the mouse over the upper leg."""
        bpy.ops.mesh.select_linked()

    def name():
        bpy.context.object.name = "Body"

    def bisect():
        bpy.context.object.modifiers[0].use_bisect_axis[0] = True

    replay.step(2).step(3, name).step(4, lambda: bpy.ops.object.mode_set(mode="EDIT")).step(5)
    replay.step(6, faces).step(7).step(8).step(9).step(10, low)
    for number in range(11, 16):
        replay.step(number)
    replay.step(16, low).step(17, whole_leg)
    for number in range(18, 21):
        replay.step(number)
    replay.step(21, lambda: add_mirror(bisect=False), doubled=True)
    mirror = bpy.context.object.modifiers[0]
    lines.append(facts.expect("Clipping on a new Mirror modifier", mirror.use_clip, False))
    twice = volume(bpy.context.object)
    bisect()
    lines.append(f"Bisect takes away what was there twice: {twice:.4f} to {volume(bpy.context.object):.4f} cubic meters")
    mirror.use_bisect_axis[0] = False
    # Bisect cuts the head and the chest in two along the middle. That changes no outline, so the page draws them whole,
    # and here the modifier is compared without it.
    replay.step(22, doubled=True, shown=bisect)
    mirror.use_bisect_axis[0] = False
    for number in range(23, 30):
        replay.step(number, doubled=True)
    replay.step(30, lambda: bpy.ops.mesh.select_all(action="DESELECT"), doubled=True)
    bisect()
    replay.object_mode()
    lines.append(common.assert_objects_selected(lesson["steps"][30], names, "step 31"))
    lines.append(replay.line())
    return lines


def volume(obj):
    """What all parts of the object fill together, each counted by itself."""
    obj.update_from_editmode()
    bm = bmesh.new()
    bm.from_object(obj, bpy.context.evaluated_depsgraph_get())
    size = bm.calc_volume()
    bm.free()
    return size


def prove_clipping(lesson):
    """Why the text says to leave Clipping off: with it, the left side of the new arm stays at the middle."""
    text = lesson["steps"][22]["text"] + lesson["steps"][23]["text"]
    found = {}
    for clip in (False, True):
        common.reset_scene()
        bpy.ops.object.add(type="MESH")
        bpy.ops.object.mode_set(mode="EDIT")
        add_mirror(clip=clip)
        for typed in TYPED.finditer(text):
            if typed["cube"]:
                bpy.ops.mesh.primitive_cube_add()
            else:
                press(typed["key"], typed["axis"], float(typed["by"]))
        bpy.ops.object.mode_set(mode="OBJECT")
        across = [vert.co.x for vert in bpy.context.object.data.vertices]
        found[clip] = (round(min(across), 3), round(max(across), 3))
    return [facts.expect("the arm on X without Clipping and with it", (found[False], found[True]), ((0.27, 0.37), (0.0, 0.37)))]


def prove_facts(lesson):
    proofs = [*follow(lesson), *prove_clipping(lesson)]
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
    studio.write_lesson_files(LESSON_ID, starter, export, lambda lesson: [*prove_checks(lesson), *prove_facts(lesson)], {}, limits=(160_000, 0))
