"""Works on the curves of the coin in lesson 7-03 as the steps do, proves the checks and exports the shapes and the clips.

Every key of the Graph Editor is pressed here for real: the operators run in that editor.
Run it with `node scripts/run-blender.mjs solutions/7-03-graph-editor.py`, then `npm run sync`.
"""

import math
import sys
from pathlib import Path

import bmesh
import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))

import animating  # noqa: E402
import common  # noqa: E402
import facts  # noqa: E402
import studio  # noqa: E402

LESSON_ID = "7-03-graph-editor"
LOW, TOP, MORE = 1.1, 1.5, 0.3
FIRST, MIDDLE, LAST, END = 1, 25, 49, 48
SIDE, BACK = 1.4, 97
COLORS = {
    "coin": {"color": "#F2B632", "roughness": 0.35},
    "pedestal": {"color": "#7E8694"},
    "saw": {"color": "#C9CED6", "roughness": 0.4},
    "rail": {"color": "#6B7078"},
}
PARTS = {"coin": "Coin", "pedestal": "Pedestal", "saw": "Saw", "rail": "Rail"}
SPIN, HOP, SLIDE = ("rotation_euler", "Z"), ("location", "Z"), ("location", "X")


def add_coin():
    """A coin that stands on its edge, with a raised rim and a diamond on both sides."""
    bm = bmesh.new()
    animating.rings(bm, ((0.26, -0.035), (0.29, -0.06), (0.34, -0.06), (0.36, -0.04), (0.36, 0.04), (0.34, 0.06), (0.29, 0.06), (0.26, 0.035)), 16)
    for side in (-1, 1):
        # The diamond is a small pyramid on the face of the coin.
        corners = [bm.verts.new(place) for place in ((0.11, 0, 0.035 * side), (0, 0.17, 0.035 * side), (-0.11, 0, 0.035 * side), (0, -0.17, 0.035 * side))]
        tip = bm.verts.new((0, 0, 0.075 * side))
        for one, other in zip(corners, [*corners[1:], corners[0]]):
            bm.faces.new((one, other, tip))
        bm.faces.new(corners)
    for vert in bm.verts:
        vert.co = (vert.co.x, -vert.co.z, vert.co.y)
    coin = animating.made("Coin", bm, COLORS["coin"])
    coin.location.z = LOW
    return coin


def starter():
    """The coin spins once and hops, with the soft curves that Blender makes."""
    common.reset_scene()
    coin, pedestal = add_coin(), animating.add_pedestal(COLORS["pedestal"])
    for frame, height, turn in ((FIRST, LOW, 0), (MIDDLE, TOP, 180), (LAST, LOW, 360)):
        # The turn has keyframes only at both ends.
        coin.location.z = height
        coin.keyframe_insert("location", frame=frame)
        if frame != MIDDLE:
            coin.rotation_euler.z = math.radians(turn)
            coin.keyframe_insert("rotation_euler", frame=frame)
    animating.set_range(1, 250)
    bpy.context.scene.frame_set(1)
    return [coin, pedestal]


def coin(even=False, bounce=False, higher=False, hang=False):
    """The coin after the steps. Each of them is a key in the Graph Editor."""
    obj = starter()[0]
    animating.set_range(1, END)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    with animating.graph_editor():
        if even:
            # Shift + H leaves only this curve, and A selects only what shows.
            animating.select_keys(obj, SPIN)
            bpy.ops.graph.hide(unselected=True)
            bpy.ops.graph.select_all(action="SELECT")
            bpy.ops.graph.interpolation_type(type="LINEAR")
            bpy.ops.graph.reveal()
        if bounce:
            animating.select_keys(obj, HOP, frames=(FIRST, LAST))
            bpy.ops.graph.handle_type(type="VECTOR")
        if higher:
            animating.select_keys(obj, HOP, frames=(MIDDLE,))
            bpy.ops.transform.translate(value=(0, MORE, 0))
        if hang:
            animating.select_keys(obj, HOP, frames=(MIDDLE,))
            bpy.ops.transform.resize(value=(1.5, 1, 1))
    bpy.context.scene.frame_set(1)
    return obj


def standing(frame: int, **done):
    coin(**done)
    bpy.context.scene.frame_set(frame)


def saw(spin="LINEAR", slide="BEZIER", turns=2, last=BACK - 1, back=-SIDE):
    """The answer to the exercise: a saw that spins evenly and travels softly."""
    common.reset_scene()
    bm = bmesh.new()
    teeth, sides = 10, 20
    outline = [((0.62 if i % 2 else 0.46) * math.cos(math.pi * i / teeth), (0.62 if i % 2 else 0.46) * math.sin(math.pi * i / teeth)) for i in range(sides)]
    front, behind = ([bm.verts.new((x, y, z)) for x, z in outline] for y in (-0.03, 0.03))
    for i in range(sides):
        j = (i + 1) % sides
        bm.faces.new((front[i], front[j], behind[j], behind[i]))
    bm.faces.new(front)
    bm.faces.new(behind)
    # A knob that is not in the middle shows that it turns.
    for y in (-0.05, 0.05):
        animating.box(bm, (0.12, min(y, 0), -0.06), (0.32, max(y, 0), 0.06))
    obj = animating.made("Saw", bm, COLORS["saw"])
    bm = bmesh.new()
    for low, high in (((-2.2, 0.06), (2.2, 0.3)), ((-2.2, -0.3), (2.2, -0.06)), ((-2.2, -0.06), (-2.05, 0.06)), ((2.05, -0.06), (2.2, 0.06))):
        animating.box(bm, (*low, 0), (*high, 0.12))
    animating.made("Rail", bm, COLORS["rail"])
    for frame, x, turn in ((1, -SIDE, 0), (LAST, SIDE, None), (BACK, back, 360 * turns)):
        obj.location = (x, 0, 0.3)
        obj.keyframe_insert("location", frame=frame)
        if turn is not None:
            obj.rotation_euler.y = math.radians(turn)
            obj.keyframe_insert("rotation_euler", frame=frame)
    for curve in animating.curves_of(obj):
        for point in curve.keyframe_points:
            point.interpolation = spin if curve.data_path == "rotation_euler" else slide
        curve.update()
    animating.set_range(1, last)
    bpy.context.scene.frame_set(1)
    return obj


def export(path):
    show = animating.Show(PARTS, COLORS)
    show.shape("low", coin)
    show.shape("top", lambda: standing(MIDDLE, even=True))
    show.shape("higher", lambda: standing(MIDDLE, even=True, bounce=True, higher=True))
    for frame in (7, 13, 19):
        show.shape(f"turn_{frame}", lambda frame=frame: standing(frame, even=True))
    show.ways["low"] = {"top": ["turn_7", "turn_13", "turn_19"]}
    clips = (("stutter", {}, SPIN), ("even", {"even": True}, SPIN), ("hill", {"even": True}, HOP), ("bounce", {"even": True, "bounce": True}, HOP),
             ("high", {"even": True, "bounce": True, "higher": True}, HOP), ("hang", {"even": True, "bounce": True, "higher": True, "hang": True}, HOP))  # fmt: skip
    # Before the first Shift + H, the Graph Editor draws them all.
    every = [(channel, axis) for channel in ("location", "rotation_euler") for axis in "XYZ"]
    for name, done, channel in clips:
        show.clip(name, "low", lambda done=done: coin(**done), FIRST, LAST, end=END, obj="Coin", graph=every if name == "stutter" else [channel])
    with show.second_scene():
        show.clip("saw", "saw", saw, 1, BACK, end=BACK - 1, obj="Saw", graph=[SLIDE], true_to=0.015)
    show.write(path)


def prove_checks(lesson):
    proofs = studio.Proofs(lesson)
    good, bad = proofs.good, proofs.bad
    saw()
    good("the saw of the picture")
    saw(turns=-3)
    good("three turns to the other side")
    saw(spin="BEZIER")
    bad("the turn starts and stops slowly", "It spins")
    saw(turns=1)
    bad("only one turn", "It spins")
    saw(slide="LINEAR")
    bad("it stops hard", "It starts and stops softly on the way there", "It starts and stops softly on the way back")
    saw(back=-1)
    bad("it ends beside its start", "It ends")
    saw(last=250)
    bad("End was not set", "The loop")
    return proofs


def prove_facts(_lesson):
    keys = facts.Keys()
    lines = []
    obj = coin()
    spin, hop = animating.curve_of(obj, *SPIN), animating.curve_of(obj, *HOP)

    def speed(curve, frame):
        return math.degrees(curve.evaluate(frame + 1) - curve.evaluate(frame))

    lines += [
        f"the turn, in degrees for a frame: {speed(spin, 1):.1f} at the start, {speed(spin, 24):.1f} in the middle",
        facts.expect("the name of the curves", (bpy.types.Object.bl_rna.properties["rotation_euler"].name, bpy.types.Object.bl_rna.properties["location"].name), ("Euler Rotation", "Location")),
        facts.expect("Ctrl + Tab in the Timeline and in the Graph Editor", [keys.on("Dopesheet Generic", "TAB", ctrl=True), keys.on("Graph Editor Generic", "TAB", ctrl=True)], [["wm.context_set_enum"], ["screen.space_type_set_or_cycle"]]),
        facts.expect("T, V, G, S and Home", [keys.on("Graph Editor", key)[0] for key in ("T", "V", "G", "S", "HOME")], ["graph.interpolation_type", "graph.handle_type", "transform.translate", "transform.resize", "graph.view_all"]),
        facts.expect("Shift + H and Alt + H", [keys.on("Graph Editor Generic", "H", shift=True), keys.on("Graph Editor Generic", "H", alt=True)], [["graph.hide"], ["graph.reveal"]]),
        facts.expect("rows of T and V", ("Linear" in names("graph.interpolation_type"), "Vector" in names("graph.handle_type")), (True, True)),
        facts.expect("the top of the hop is flat", round(hop.evaluate(24) - hop.evaluate(26), 5), 0.0),
    ]
    groups = obj.animation_data.action.layers[0].strips[0].channelbag(obj.animation_data.action_slot).groups
    lines.append(facts.expect("the list is folded", [(group.name, group.show_expanded_graph) for group in groups], [("Object Transforms", False)]))
    obj = coin(even=True)
    lines.append(facts.expect("only the turn changed", {point.interpolation for curve in animating.curves_of(obj) if curve.data_path == "location" for point in curve.keyframe_points}, {"BEZIER"}))
    lines.append(facts.expect("the same speed everywhere", {round(speed(animating.curve_of(obj, *SPIN), frame), 2) for frame in (1, 12, 24, 40)}, {7.5}))
    obj = coin(even=True, bounce=True, higher=True, hang=True)
    top = animating.curve_of(obj, *HOP).keyframe_points[1]
    lines.append(facts.expect("the top after G, Y and S, X", ([round(value, 2) for value in top.co], round(top.handle_right.x, 1), top.handle_right_type), ([25, round(TOP + MORE, 2)], 37.0, "ALIGNED")))
    obj.animation_data_clear()
    obj.rotation_euler.z = 0
    with facts.in_viewport():
        bpy.ops.transform.rotate(value=2 * math.pi, orient_axis="Z")
    lines.append(facts.expect("R and 360 turns nothing", round(math.degrees(obj.rotation_euler.z), 2) + 0, 0))
    return lines


def names(operator: str) -> list:
    group, name = operator.split(".")
    return [item.name for item in getattr(getattr(bpy.ops, group), name).get_rna_type().properties["type"].enum_items]


def two_turns():
    """The number 720 in the Item tab at the last frame, then I: the even spin has two turns."""
    coin(even=True)
    obj = bpy.data.objects["Coin"]
    facts.click(obj)
    bpy.context.scene.frame_set(LAST)
    before = round(math.degrees(obj.rotation_euler.z), 2)
    obj.rotation_euler.z = math.radians(720)
    animating.insert_key()
    spin = animating.curve_of(obj, *SPIN)
    turned = [round(math.degrees(spin.evaluate(frame)), 1) for frame in (13, MIDDLE, 37)]
    return facts.expect("the turn at the last frame, and with 720 there at three frames before", (before, turned), (360, [180, 360, 540]))


def prove_timeline(lesson):
    """Does the steps with Blender's own keys and compares the Timeline and the Graph Editor of each."""
    step = animating.Following(lesson)
    obj = bpy.data.objects["Coin"]
    facts.click(obj)
    bpy.context.scene.frame_end = END
    step.at("s1")
    step.at("s2")
    with animating.graph_editor():
        step.at("s3")
        group = animating.curve_of(obj, *SPIN).group

        def click(channel):
            for curve in animating.curves_of(obj):
                curve.select = curve == animating.curve_of(obj, *channel)

        group.show_expanded_graph = True
        click(SPIN)
        step.at("s4")
        bpy.ops.graph.hide(unselected=True)
        step.at("s5")
        step.at("s6")
        bpy.ops.graph.select_all(action="SELECT")
        bpy.ops.graph.interpolation_type(type="LINEAR")
        step.at("s7")
        step.at("s8")
        step.at("s9")
        bpy.ops.graph.reveal()
        click(HOP)
        bpy.ops.graph.hide(unselected=True)
        step.at("s10")
        step.at("s11")
        animating.select_keys(obj, HOP, frames=(FIRST, LAST))
        step.at("s12")
        bpy.ops.graph.handle_type(type="VECTOR")
        step.at("s13")
        animating.select_keys(obj, HOP, frames=(MIDDLE,))
        bpy.ops.transform.translate(value=(0, MORE, 0))
        step.at("s14")
        bpy.ops.transform.resize(value=(1.5, 1, 1))
        step.at("s15")
    return step.done()


if __name__ == "__main__":
    studio.write_lesson_files(LESSON_ID, starter, export, lambda lesson: [*prove_checks(lesson), *prove_facts(lesson), two_turns(), prove_timeline(lesson)], {}, limits=(900_000, 0), near=0.02)
