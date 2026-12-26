"""Animates the slime of lesson 7-04 as the steps do, proves the checks and exports the shapes and the clips.

Run it with `node scripts/run-blender.mjs solutions/7-04-squash-and-stretch.py`, then `npm run sync`.
"""

import math
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix

sys.path.insert(0, str(Path(__file__).resolve().parent))

import animating  # noqa: E402
import common  # noqa: E402
import facts  # noqa: E402
import studio  # noqa: E402

LESSON_ID = "7-04-squash-and-stretch"
TOP, END = 1.5, 36
COLORS = {
    "slime": {"color": "#57B947", "roughness": 0.3},
    "eyes": {"color": "#17201A", "roughness": 0.3},
    "pumpkin": {"color": "#E07A1F"},
    "stem": {"color": "#5E7A36"},
    "face": {"color": "#2A1608"},
}
PARTS = {"slime": "Slime", "eyes": "Eyes", "pumpkin": "Pumpkin", "stem": "Stem", "face": "Face"}
# Scale X and Y, Scale Z, and the height over the floor.
REST, LOW, CROUCH, STRETCH, HIGH, SPLAT, OVER = (1, 1, 0), (1, 0.7, 0), (1.2, 0.7, 0), (0.9, 1.25, 0), (1, 1, TOP), (1.3, 0.6, 0), (0.95, 1.1, 0)
HOP = ((1, REST), (7, CROUCH), (10, STRETCH), (17, HIGH), (24, STRETCH), (26, SPLAT), (31, OVER), (37, REST))


def round_body(name, sides, stack, ribs=0.0):
    bm = bmesh.new()
    animating.rings(bm, stack, sides)
    for vert in bm.verts:
        # Every second corner lies deeper, which makes the ribs of a pumpkin.
        turn = round(math.atan2(vert.co.x, vert.co.y) / (2 * math.pi) * sides - 0.5)
        if turn % 2:
            vert.co.x *= 1 - ribs
            vert.co.y *= 1 - ribs
    return animating.made(name, bm, COLORS[name.lower()])


def on_front(name, parent, plates):
    """Thin parts that lie on the front of a body, as one object that is its child. A plate is a list of (x, z)."""
    bpy.context.view_layer.update()
    bm = bmesh.new()
    for outline in plates:
        fronts = [parent.ray_cast((x, -2, z), (0, 1, 0))[1].y for x, z in outline]
        near, far = ([bm.verts.new((x, front + y, z)) for (x, z), front in zip(outline, fronts)] for y in (-0.03, 0.06))
        bm.faces.new(near)
        bm.faces.new(far)
        for i in range(len(outline)):
            j = (i + 1) % len(outline)
            bm.faces.new((near[i], near[j], far[j], far[i]))
    obj = animating.made(name, bm, COLORS[name.lower()])
    obj.parent = parent
    return obj


def starter():
    """A slime with its origin on the floor."""
    common.reset_scene()
    slime = round_body("Slime", 12, ((0.52, 0), (0.62, 0.1), (0.63, 0.28), (0.54, 0.52), (0.34, 0.7), (0, 0.78)))
    eye = [(0.055 * math.cos(math.pi * i / 4 + math.pi / 8), 0.1 * math.sin(math.pi * i / 4 + math.pi / 8)) for i in range(8)]
    eyes = on_front("Eyes", slime, [[(side + x, 0.36 + z) for x, z in eye] for side in (-0.15, 0.15)])
    animating.set_range(1, 250)
    return [slime, eyes]


def pose(obj, state):
    wide, high, height = state
    obj.scale = (wide, wide, high)
    obj.location.z = height


def slime(keys=(), sharp=False):
    obj = starter()[0]
    animate(obj, keys, sharp)
    return obj


def animate(obj, keys, sharp, last=END, floor=(10, 24)):
    for frame, state in keys:
        pose(obj, state)
        for channel in ("location", "rotation_euler", "scale"):
            obj.keyframe_insert(channel, frame=frame)
    if sharp:
        bpy.context.view_layer.objects.active = obj
        obj.select_set(True)
        with animating.graph_editor():
            animating.select_keys(obj, ("location", "Z"), frames=floor)
            bpy.ops.graph.handle_type(type="VECTOR")
    animating.set_range(1, last)
    bpy.context.scene.frame_set(1)


def standing(state):
    pose(starter()[0], state)


def pumpkin(keys=HOP, sharp=True, last=END, floor=(10, 24)):
    """The answer to the exercise."""
    common.reset_scene()
    obj = round_body("Pumpkin", 16, ((0.3, 0), (0.55, 0.1), (0.66, 0.34), (0.56, 0.6), (0.26, 0.7)), ribs=0.12)
    bm = bmesh.new()
    animating.rings(bm, ((0.09, 0.66), (0.06, 0.8), (0.08, 0.9)), 6)
    animating.made("Stem", bm, COLORS["stem"]).parent = obj
    on_front("Face", obj, [((-0.28, 0.4), (-0.1, 0.4), (-0.2, 0.55)), ((0.1, 0.4), (0.28, 0.4), (0.2, 0.55)), ((-0.28, 0.32), (-0.14, 0.18), (0, 0.16), (0, 0.24), (-0.12, 0.25)), ((0.28, 0.32), (0.14, 0.18), (0, 0.16), (0, 0.24), (0.12, 0.25))])
    animate(obj, keys, sharp, last, floor)
    return obj


def export(path):
    show = animating.Show(PARTS, COLORS)
    for name, state in (("rest", REST), ("low", LOW), ("crouch", CROUCH), ("stretch", STRETCH), ("high", HIGH), ("splat", SPLAT), ("over", OVER)):
        show.shape(name, lambda state=state: standing(state))
    # Before Shift + H, the Graph Editor draws them all.
    every = [(channel, axis) for channel in ("location", "rotation_euler", "scale") for axis in "XYZ"]
    for name, sharp in (("hop", False), ("sharp", True)):
        show.clip(name, "rest", lambda sharp=sharp: slime(HOP, sharp), 1, 37, end=END, obj="Slime", graph=every if name == "hop" else [("location", "Z")])
    with show.second_scene():
        show.clip("pumpkin", "pumpkin", pumpkin, 1, 37, end=END, obj="Pumpkin")
    show.write(path)


def changed(**frames):
    """The hop with another pose at some frames. None takes a keyframe out."""
    new = {f"at{frame}": (frame, state) for frame, state in HOP}
    return [value for name, (frame, state) in new.items() if (value := (frame, frames.get(name, state)))[1]]


def prove_checks(lesson):
    proofs = studio.Proofs(lesson)
    good, bad = proofs.good, proofs.bad
    pumpkin()
    good("the pumpkin of the picture")
    pumpkin(changed(at17=(1, 1, 0.8), at31=None))
    good("a lower hop that does not swing at the end")
    pumpkin().data.transform(Matrix.Translation((0, 0, -0.4)))
    bad("the origin in the middle", "Its origin")
    pumpkin(sharp=False)
    bad("the soft curves of Blender", "It leaves the floor fast")
    pumpkin(changed(at7=REST))
    bad("no crouch", "It crouches")
    pumpkin(changed(at26=(1, 0.6, 0)))
    bad("flat, but not wider", "It lands flat")
    pumpkin(changed(at10=REST, at24=REST))
    bad("no stretch", "It is long when it leaves", "It is long when it lands")
    pumpkin(changed(at17=(1, 1, 0.3)))
    bad("a low hop", "It leaves the floor fast")
    pumpkin(changed(at37=(1, 1, 0.2)))
    bad("it ends in the air", "It ends")
    pumpkin(changed(at24=None))
    bad("no keyframe at frame 24", "There is a keyframe", "It is long when it lands")
    pumpkin(last=250)
    bad("End was not set", "The loop")
    return proofs


def prove_facts(_lesson):
    keys = facts.Keys()
    lines = [
        facts.expect("Alt + S", keys.on("Object Mode", "S", alt=True), ["object.scale_clear"]),
        facts.expect("the volume of the poses", [round(wide * wide * high, 1) for wide, high, _height in (CROUCH, STRETCH, SPLAT, OVER)], [1.0] * 4),
    ]
    obj = starter()[0]
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    with facts.in_viewport():
        bpy.ops.transform.resize(value=(1, 1, 0.7), constraint_axis=(False, False, True))
        bpy.ops.transform.resize(value=(1.2, 1.2, 1), constraint_axis=(True, True, False))
        lines.append(facts.expect("S, Z, 0.7 and S, Shift + Z, 1.2", [round(value, 2) for value in obj.scale], [1.2, 1.2, 0.7]))
        bpy.ops.object.scale_clear()
        lines.append(facts.expect("Alt + S gives the real size back", list(obj.scale), [1, 1, 1]))
    lines.append(facts.expect("the feet stay on the floor", min((obj.matrix_world @ vert.co).z for vert in obj.data.vertices), 0))
    curve = animating.curve_of(slime(HOP), "location", "Z")
    lines.append(f"soft: {curve.evaluate(11):.2f} m after one frame in the air")
    curve = animating.curve_of(slime(HOP, True), "location", "Z")
    lines.append(f"sharp: {curve.evaluate(11):.2f} m after one frame in the air")
    lines.append(facts.expect("it stays on the floor before and after", [round(curve.evaluate(frame), 4) + 0 for frame in (3, 8, 26, 33)], [0] * 4))
    return lines


def prove_timeline(lesson):
    """Does the steps with Blender's own keys and compares the Timeline and the Graph Editor of each."""
    step = animating.Following(lesson, {"slime": "Slime", "eyes": "Eyes"})
    scene, obj = bpy.context.scene, bpy.data.objects["Slime"]
    facts.click(obj)
    scene.frame_end = END

    def key(frame, state):
        scene.frame_set(frame)
        pose(obj, state)
        animating.insert_key()

    for name, frame, state in (("s1", 1, REST), ("s3", 7, CROUCH), ("s4", 10, STRETCH), ("s5", 17, HIGH)):
        if name == "s3":
            scene.frame_set(frame)
            pose(obj, LOW)
            step.at("s2")
        key(frame, state)
        step.at(name)
    animating.copy_diamond(10, 14)
    scene.frame_set(24)
    step.at("s6")
    key(26, SPLAT)
    step.at("s7")
    key(31, OVER)
    step.at("s8")
    animating.copy_diamond(1, 36)
    scene.frame_set(37)
    step.at("s9")
    step.at("s10")
    with animating.graph_editor():
        height = animating.curve_of(obj, "location", "Z")
        height.group.show_expanded_graph = True
        for curve in animating.curves_of(obj):
            curve.select = curve == height
        step.at("s11")
        bpy.ops.graph.hide(unselected=True)
        step.at("s12")
        animating.select_keys(obj, ("location", "Z"), frames=(10, 24))
        bpy.ops.graph.handle_type(type="VECTOR")
        step.at("s13")
    return step.done()


if __name__ == "__main__":
    studio.write_lesson_files(LESSON_ID, starter, export, lambda lesson: [*prove_checks(lesson), *prove_facts(lesson), prove_timeline(lesson)], {}, limits=(700_000, 0), near=0.02)
