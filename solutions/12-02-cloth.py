"""Hangs the cape of lesson 12-02 on the fighter as the steps do, proves the checks and exports the shapes and the clips.

Run it with `node scripts/run-blender.mjs solutions/12-02-cloth.py`, then `npm run sync`.
Blender's own cloth moves everything here, and it gives the same result in the window.
"""

import math
import sys
from pathlib import Path

import bpy
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))

import animating  # noqa: E402
import common  # noqa: E402
import facts  # noqa: E402
import panels  # noqa: E402
import studio  # noqa: E402
import weaving  # noqa: E402
from blearn import physics_rules  # noqa: E402

LESSON_ID = "12-02-cloth"
GREEN, WOOD = {"color": "#2F7A55", "roughness": 0.85}, {"color": "#7A5230", "roughness": 0.7}
FALL_END, SWING_END, FLAG_AT, FLAG_END = 16, 50, 40, 80
STILL_AT = 60


def flat():
    """The cape before its first simulation."""
    weaving.cape_scene(body=False)


def laid(size, at):
    """The grid before it is as wide as a cape."""
    weaving.fighter()
    weaving.grid("Cape", weaving.ACROSS, weaving.DOWN, at, size)


def fine():
    weaving.cape_scene(fine=True)


def played(last, **options):
    weaving.cape_scene(**options)
    weaving.play(last)


def export(path):
    common.reset_scene()
    weaving.fighter()
    show = weaving.Show({"cape": GREEN, "cape_fine": GREEN, "pole": WOOD, "flag": {"color": "#C99A2E", "roughness": 0.8}})
    show.shape("rest", weaving.fighter)
    show.shape("flat", flat)
    show.rims["neck"] = "cape", weaving.held_edges(bpy.data.objects["Cape"])
    show.shape("added", lambda: laid((2, 2), (0, 0, 0)))
    show.shape("laid", lambda: laid((1, weaving.CAPE_LONG), (0, -weaving.BACK - weaving.CAPE_LONG / 2, weaving.CAPE_AT)))
    show.clip("swings", "flat", lambda: weaving.cape_scene(body=False), 1, SWING_END, at=(1, 11, 18, 26, 38, 50))
    show.clip("rests", "flat", weaving.cape_scene, 1, SWING_END, at=(1, 11, 18, 22, 50))
    show.shape("wide", lambda: played(weaving.END, larger=weaving.LARGER))
    show.shape("fine", fine)
    show.shape("folds", lambda: played(weaving.END, fine=True, larger=weaving.LARGER))
    show.shape("still", lambda: played(STILL_AT, fine=True, larger=weaving.LARGER, strength=weaving.CAPE_WIND))
    show.clip("blows", "fine", lambda: weaving.cape_scene(fine=True, larger=weaving.LARGER, strength=weaving.CAPE_WIND), 1, weaving.END, at=(1, 15, 25, 36, STILL_AT, weaving.END))
    with show.second_scene():
        show.clip("falls", "flat", lambda: weaving.cape_scene(pinned=False, body=False), 1, FALL_END, true_to=0.06)
        show.clip("waves", "flag", lambda: weaving.flag(frame=FLAG_AT, make_still=False, sides=12), FLAG_AT, FLAG_END, at=range(FLAG_AT, FLAG_END + 1, 8))
    show.write(path, bends=True)


# --- Proofs -----------------------------------------------------------------------------------------------------------


def prove_checks(lesson):
    proofs = studio.Proofs(lesson)
    pinned, faces, collides, wind, still, carried, apart = (check["label"] for check in lesson["checks"])
    no_still = ("This can be seen only", "No object named")

    def scene(**options):
        common.reset_scene()
        return weaving.flag(**options)

    for what, options in {
        "the flag of the last hint": {},
        "it was stopped at frame 30": {"frame": 30},
        "it was stopped at frame 95": {"frame": 95},
        "only the two corners are pinned": {"pinned": "corners"},
        "a plane with a Subdivision above Cloth": {"across": 1, "down": 1, "fine": 4},
        "the flag points along Y": {"way": 90},
        "the flag points back to -X, and the wind blows a bit from the side": {"way": 180, "blow": 35},
        "a long banner on a thick pole": {"size": (0.6, 1.5), "radius": 0.1},
        "a large flag with more faces and a stronger wind": {"size": (2, 1.2), "across": 24, "down": 16, "strength": 4000},
        "a weaker wind": {"strength": 600},
        "a storm": {"strength": 8000},
        "larger than its grid, Quality Steps 10": {"larger": -0.2, "quality": 10},
    }.items():
        scene(**options)
        proofs.good(what)
    for what, options, wrong in (
        ("no Pin Group", {"pinned": None}, (pinned,)),
        ("an empty Pin Group", {"pinned": "none"}, (pinned,)),
        ("all of it is pinned", {"pinned": "all"}, (pinned, still, carried, apart)),
        ("the free end is pinned", {"pinned": "far"}, (pinned,)),
        ("one corner is pinned", {"pinned": "corner"}, (pinned, carried)),
        ("no Collision on the pole", {"collision": False}, (collides,)),
        ("a grid with 4 x 3 faces", {"across": 4, "down": 3}, (faces, still, carried, apart)),
        ("no wind", {"strength": 0}, (wind, carried)),
        ("the wind has the Strength of a new one", {"strength": 1}, (carried,)),
        ("the wind blows toward the pole", {"blow": 180}, (wind, carried)),
        ("the wind blows across the flag", {"blow": 85}, (wind,)),
        ("the flag starts inside the pole", {"gap": -0.06}, (apart,)),
        ("converted at frame 1", {"frame": 1}, (still, carried, apart)),
        ("not converted", {"make_still": False}, (still, carried, apart)),
        ("too many faces", {"across": 40, "down": 30, "strength": 8000}, (still,)),
    ):
        scene(**options)
        proofs.bad(what, *wrong, silent=no_still)
    stick, _made, kept = scene()
    kept.modifiers.new("Solidify", "SOLIDIFY")
    proofs.bad("a modifier is left on the still mesh", still, silent=no_still)
    _stick, made, kept = scene()
    bpy.data.objects.remove(kept)
    made.name = "Flag Still"
    proofs.bad("the cloth itself was renamed", pinned, faces, wind, still, carried, apart, silent=no_still)
    _stick, made, _kept = scene()
    bpy.data.objects.remove(made)
    proofs.bad("Convert without Keep Original", pinned, faces, wind, carried, silent=no_still)
    return proofs


def prove_facts(_lesson):
    """What the steps say about the cape, looked at in Blender."""
    lines = []
    man, cape = weaving.cape_scene(pinned=False, body=False)
    weaving.play(FALL_END)
    if max(point.z for point in points_of(cape)) > weaving.CAPE_AT - 0.5:
        common.fail("in step 12 the cape must fall")
    for what, options, through in (("step 14: without Collision", {"body": False}, True), ("step 16: with Collision", {}, False), ("step 21: in the wind", {"fine": True, "larger": weaving.LARGER, "strength": weaving.CAPE_WIND}, False)):
        common.reset_scene()
        man, cape = weaving.cape_scene(**options)
        tree, most = BVHTree.FromObject(man, bpy.context.evaluated_depsgraph_get()), 0
        for frame in range(1, weaving.END + 1):
            bpy.context.scene.frame_set(frame)
            most = max(most, sum(inside(tree, point) for point in points_of(cape)))
        if (most > 0) != through:
            common.fail(f"{what} {most} points are in the body")
        lines.append(f"{what} at most {most} points of the cape are a centimeter or more inside the body")
    common.reset_scene()
    _man, cape = weaving.cape_scene(fine=True)
    lines.append(facts.expect("faces of the cape after Subdivide, and its points with the full weight in the group", (len(cape.data.polygons), sum(bool(vert.groups) and vert.groups[0].weight > 0.99 for vert in cape.data.vertices)), (320, 17)))
    return lines


def points_of(obj) -> list:
    shown = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    return [obj.matrix_world @ vert.co for vert in shown.data.vertices]


def inside(tree, point) -> bool:
    """More than a centimeter deep. Less than that nobody sees in a movement."""
    return physics_rules._inside(tree, point) and tree.find_nearest(point)[3] > 0.01


def prove_steps(lesson):
    """Does the steps with Blender's own operators, and compares the Timeline, the shape and the panels of each."""
    step, shown = animating.Following(lesson), panels.Follow(lesson)
    step.show = weaving.Show({})
    scene, objects = bpy.context.scene, bpy.data.objects

    def at(name):
        if "timeline" in step.steps[name]:
            step.at(name)
        shown.seen(name)

    def play(name, last=weaving.END):
        """Space at frame 1. The steps say to go back there."""
        weaving.play(last)
        at(name)
        scene.frame_set(1)

    at("s1")
    scene.frame_end = weaving.END
    at("s2")
    at("s3")
    with facts.in_viewport():
        bpy.ops.mesh.primitive_grid_add()
        settings = bpy.context.object
        facts.expect("faces and size of a new Grid", (len(settings.data.polygons), tuple(settings.dimensions)), (100, (2, 2, 0)))
        objects.remove(settings)
    cape = weaving.grid("Cape", weaving.ACROSS, weaving.DOWN, (0, 0, 0), (2, 2))
    at("s4")
    objects.remove(cape)
    cape = weaving.grid("Cape", weaving.ACROSS, weaving.DOWN, (0, -0.65, 1.5), (1, 1))
    at("s5")
    cape.scale.x = 0.6
    at("s6")
    with facts.in_viewport():
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    at("s7")
    at("s8")
    weaving.pin(cape, 1, 1)
    facts.expect("points in the group Pin", sum(bool(vert.groups) for vert in cape.data.vertices), 9)
    at("s9")
    at("s10")
    made = weaving.cloth(cape, "")
    at("s11")
    at("s12")
    made.settings.vertex_group_mass = "Pin"
    at("s13")
    at("s14")
    facts.click(objects["Fighter"])
    weaving.solid(objects["Fighter"])
    at("s15")
    at("s16")
    facts.click(cape)
    made.settings.shrink_min = -0.3
    play("s17")
    weaving.subdivide(cape)
    at("s18")
    play("s19")
    facts.click(None)
    with facts.in_viewport():
        air = weaving.wind(1, (0, 2, 1), (math.radians(90), 0, 0))
    facts.click(air)
    at("s20")
    air.field.strength = 800
    at("s21")
    facts.click(cape)
    at("s22")
    weaving.play(weaving.END)
    scene.frame_set(STILL_AT)
    at("s23")
    with facts.in_viewport():
        bpy.ops.object.convert(target="MESH", keep_original=True)
    kept = bpy.context.object
    kept.name = "Cape Still"
    at("s24")
    at("s25")
    facts.expect("the modifiers and the triangles of Cape Still, and the modifiers of Cape", (len(kept.modifiers), sum(len(face.vertices) - 2 for face in kept.data.polygons), len(cape.modifiers)), (0, 640, 1))
    return [step.done(), shown.done()]


if __name__ == "__main__":
    studio.write_lesson_files(LESSON_ID, lambda: [weaving.fighter()], export, lambda lesson: [*prove_steps(lesson), *prove_checks(lesson), *prove_facts(lesson)], {}, limits=(80_000, 0), near=0.03)
