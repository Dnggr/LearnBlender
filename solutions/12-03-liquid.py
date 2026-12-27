"""Fills the fountain of lesson 12-03 as the steps do, proves the checks and exports the shapes and pictures.

Run it with `node scripts/run-blender.mjs solutions/12-03-liquid.py`, then `npm run sync`. With the bpy module it skips the
real bakes and says so, because its fluid solver is not whole. Set `BLENDER` to the whole program to prove those too,
and add `--bake` to make the water that the site shows new.
"""

import shutil
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

import common  # noqa: E402
import facts  # noqa: E402
import fluids  # noqa: E402
import panels  # noqa: E402
import shipping  # noqa: E402
import studio  # noqa: E402

LESSON_ID = "12-03-liquid"
# What the learner types: the fountain in the steps, and the trough as the last hint has it.
OWN_BALL, OWN_BOX = {"radius": 0.12, "at": (-0.85, -3, 1.3)}, {"size": (3.4, 1.6, 1.8), "at": (-0.2, -3, 0.9)}
PUSH, OWN_PUSH = (0, -0.5, 0), (0.5, 0, 0)
BESIDE = -3  # where the trough and its pipe stand
WATER, ROUGHNESS = "#1F5F73", 0.05
FACES = 150


def starter():
    common.reset_scene()
    made = [fluids.fountain(), fluids.trough(), fluids.pipe()]
    for obj in made[1:]:
        obj.location.y = BESIDE
    bpy.context.view_layer.update()
    return made


def without(*names):
    starter()
    for name in names:
        bpy.data.objects.remove(bpy.data.objects[name])


# --- The steps ----------------------------------------------------------------------------------------------------------


def steps(until: int, bake=False, seen=lambda key: None, save=lambda: None):
    """Does the steps up to this number. `bake` also does the bakes, for which the file must be saved."""
    without("Trough", "Pipe")
    save()
    objects, scene = bpy.data.objects, bpy.context.scene
    facts.click(objects["Fountain"])

    def inflow():
        facts.click(objects["Water"])
        flow = fluids.settings(objects["Water"])
        flow.flow_behavior, flow.use_initial_velocity, flow.velocity_coord = "INFLOW", True, PUSH

    def free():
        facts.click(objects["Domain"])
        if bake:
            bpy.ops.fluid.free_all()

    def flow():
        fluids.fluid(objects["Water"], "FLOW").flow_type = "LIQUID"

    def liquid():
        domain = fluids.settings(objects["Domain"])
        domain.domain_type, domain.resolution_max = "LIQUID", 48

    def cache():
        domain = fluids.settings(objects["Domain"])
        domain.cache_frame_end, domain.cache_type = 60, "ALL"

    def bake_now():
        if bake:
            fluids.bake(objects["Domain"])
        else:
            facts.click(objects["Domain"])

    def hide():
        objects["Water"].hide_set(True)
        objects["Water"].hide_render = True

    def smooth():
        facts.click(objects["Domain"])
        objects["Domain"].data.shade_smooth()

    doings = {
        4: lambda: fluids.fluid(objects["Fountain"], "EFFECTOR"),
        5: fluids.ball,
        6: flow,
        7: fluids.cube,
        8: lambda: fluids.fluid(objects["Domain"], "DOMAIN"),
        9: liquid,
        10: cache,
        12: bake_now,
        13: lambda: setattr(scene, "frame_end", 60),
        14: free,
        15: inflow,
        16: bake_now,
        18: hide,
        19: smooth,
        20: lambda: water_material(objects["Domain"]),
    }
    for number in range(1, until + 1):
        if number in doings:
            doings[number]()
        seen(f"s{number}")
    return objects.get("Domain")


def water_material(obj, color=WATER, roughness=ROUGHNESS):
    obj.data.materials.clear()
    obj.data.materials.append(studio._material("Water", color, roughness))


def own(ball=OWN_BALL, box=OWN_BOX, behavior="INFLOW", push=OWN_PUSH, divisions=48, end=60, effector=True, color=WATER, roughness=ROUGHNESS, save=lambda: None):
    """The answer to the exercise, up to the bake."""
    without("Fountain")
    save()
    if effector:
        fluids.fluid(bpy.data.objects["Trough"], "EFFECTOR")
    flow = fluids.fluid(fluids.ball(**ball), "FLOW")
    flow.flow_type, flow.flow_behavior, flow.use_initial_velocity, flow.velocity_coord = "LIQUID", behavior, True, push
    domain = fluids.cube(**box)
    fluids.liquid_domain(domain, divisions, end)
    water_material(domain, color, roughness)
    return domain


# --- What the site shows ------------------------------------------------------------------------------------------------

NAMES = {"fountain": "Fountain", "trough": "Trough", "pipe": "Pipe", "ball": "Ball", "domain": "Domain", "splash": "splash", "stream": "stream", "filled": "filled", "poured": "poured"}
BLUE = "#4E9DB5"
PAINTS = {"fountain": {"color": "#8C8A84"}, "trough": {"color": fluids.WOOD}, "pipe": {"color": fluids.IRON}, "ball": {"color": "#C8C8C8"}, "domain": {"color": "#C8C8C8"}, **{name: {"color": BLUE, "roughness": 0.15} for name in ("splash", "stream", "filled", "poured")}}


def scene_of(*waters, own=False, ball=False, box=False):
    without(*(("Fountain",) if own else ("Trough", "Pipe")))
    if ball:
        fluids.light_ball()
    if box:
        fluids.cube()
    for name in waters:
        fluids.kept_water(name)


STAGES = {
    "dry": scene_of,
    "ball": lambda: scene_of(ball=True),
    "box": lambda: scene_of(ball=True, box=True),
    "lines": lambda: scene_of(ball=True, box=True),
    "drop": lambda: scene_of("splash", ball=True),
    "run": lambda: scene_of("stream", ball=True),
    "full": lambda: scene_of("filled", ball=True),
    "done": lambda: scene_of("filled"),
    "own": lambda: scene_of("poured", own=True),
}


def export(path):
    shipping.export(path, STAGES, NAMES, PAINTS, wire={"lines": ["domain"]}, apart=["own"])


# --- The pictures -------------------------------------------------------------------------------------------------------


def scenery(eye, look, lens=45):
    paper = studio.add_backdrop("#6F6A62")
    paper.location, paper.scale = (0, 1, 0), (3, 3, 3)
    studio.set_world("#9DB4C8", 0.6)
    lamp = (-3, look[1] - 2, 4)
    studio.add_light("Key", lamp, studio.aim(lamp, look), 500, 2)
    studio.add_camera(eye, studio.aim(eye, look), lens)


def picture(make, frame, eye, look):
    """Bakes and leaves the scene at a frame, ready to render."""
    if not fluids.CAN_BAKE:
        common.fail("a picture of the water needs the whole Blender. Run it with --no-renders, or set BLENDER to the program")
    domain = make()
    bpy.ops.object.select_all(action="DESELECT")
    bpy.data.objects["Water"].hide_render = True
    facts.click(domain)
    bpy.ops.object.shade_smooth()
    if not domain.data.materials:
        water_material(domain)
    scenery(eye, look)
    bpy.context.scene.frame_set(frame)
    return {"size": (800, 600)}


EYE, LOOK = (2.6, -3.4, 2.7), (0, 0.25, 0.62)


def own_baked():
    domain = own()
    fluids.bake(domain)
    return domain


RENDERS = {
    "drop": lambda: picture(lambda: steps(12, bake=True), 20, EYE, LOOK),
    "run": lambda: picture(lambda: steps(16, bake=True), 20, EYE, LOOK),
    "full": lambda: picture(lambda: steps(20, bake=True), 60, EYE, LOOK),
    "own": lambda: picture(own_baked, 60, (1.9, BESIDE - 3.0, 2.3), (-0.2, BESIDE, 0.6)),
}


def new_water():
    """Bakes what the site shows, and keeps a light copy of it."""
    for name, make, frame in (("splash", lambda: steps(12, bake=True), 20), ("stream", lambda: steps(16, bake=True), 20), ("filled", lambda: steps(16, bake=True), 60), ("poured", own_baked, 60)):
        fluids.keep(name, fluids.light(*fluids.water_of(make(), frame), FACES))


# --- The checks ---------------------------------------------------------------------------------------------------------

DOMAIN, FLOW, EFFECTOR, SIZE, BAKED, STAYS, LOOKS = ("One liquid domain", "Something in the box", "The trough stops", "It has 32 to 96", "The water is baked", "At the last frame", "The water is smooth")


@contextmanager
def folder():
    place = Path(tempfile.mkdtemp(prefix="blearn-"))

    def save(name="work.blend"):
        bpy.ops.wm.save_as_mainfile(filepath=str(place / name))

    try:
        yield save
    finally:
        shutil.rmtree(place)


def pool(level, wide=(1.0, 0.25), extra=()):
    """The top of the water at a height, as a grid of points over the trough."""
    x, y = np.meshgrid(np.linspace(-wide[0], wide[0], 60), np.linspace(-wide[1], wide[1], 20))
    flat = np.stack([x.ravel(), y.ravel() + BESIDE, np.full(x.size, level)], 1)
    return np.vstack([flat, *extra]) if len(extra) else flat


def prove_checks(lesson):
    from blearn import fluid_rules

    proofs = studio.Proofs(lesson)
    good, bad = proofs.good, proofs.bad
    beside = np.stack([np.linspace(-1, 1, 300), np.full(300, BESIDE - 0.7), np.full(300, 0.03)], 1)
    with folder() as save, fluids.by_hand(fluid_rules):

        def answer(points=None, frames=None, **more):
            domain = own(save=save, **more)
            fluids.write_cache(domain, pool(0.65) if points is None else points, frames)
            return domain

        answer()
        good("the exercise as the last hint does it")
        answer().rotation_euler.z = 0
        bpy.context.scene.frame_set(17)
        good("with the timeline in the middle")
        answer(end=120, divisions=64)
        good("120 frames and 64 divisions")
        bpy.ops.object.select_all(action="DESELECT")
        answer(box={"size": (4, 4, 2.5), "at": (0, -3, 1.2)}, divisions=80)
        good("a larger box with more cells")
        answer(ball={"radius": 0.2, "at": (-0.6, -3, 1.4)}, push=(0, 0, 0))
        good("a larger ball without a push")
        domain = answer()
        bpy.ops.object.select_all(action="DESELECT")
        bpy.data.objects["Water"].hide_set(True)
        bpy.data.objects["Water"].hide_render = True
        good("with the ball hidden, as in step 18")
        fluids.settings(domain).cache_type = "MODULAR"
        good("baked with Modular")
        domain = answer(color="#FFFFFF")
        domain.data.materials[0].node_tree.nodes["Principled BSDF"].inputs["Transmission Weight"].default_value = 1
        good("clear water with Transmission")
        answer(pool(0.72, extra=[np.random.default_rng(1).normal((-0.7, -3, 1.0), 0.05, (300, 3))]))
        good("with the stream still falling")

        answer(behavior="GEOMETRY")
        bad("only a ball of water", FLOW)
        answer(effector=False)
        bad("the trough is no effector", EFFECTOR)
        answer(np.vstack([pool(0.65), beside]))
        bad("water beside the trough", STAYS)
        answer(pool(0.04, (1.6, 0.7)))
        bad("all of it on the floor", STAYS)
        answer(pool(0.45))
        bad("a trough that is a quarter full", STAYS)
        answer(divisions=16)
        bad("16 divisions", SIZE)
        answer(divisions=200)
        bad("200 divisions", SIZE)
        answer(end=20)
        bad("20 frames", SIZE)
        answer(frames=range(1, 31))
        bad("a bake that was stopped", BAKED, STAYS)
        answer(box={"size": (2.0, 1.6, 1.8), "at": (0, -3, 0.9)})
        bad("a box that is too short", DOMAIN)
        answer(ball={"radius": 0.12, "at": (3, -3, 1.3)})
        bad("the ball is outside of the box", FLOW)
        answer()
        fluids.settings(bpy.data.objects["Water"]).flow_type = "SMOKE"
        bad("Flow Type is Smoke", FLOW)
        answer(color="#E7E7E7", roughness=0.05)
        bad("gray water", LOOKS)
        answer(roughness=0.5)
        bad("dull water", LOOKS)
        answer().data.materials.clear()
        bad("no material", LOOKS)
        domain = answer()
        fluids.settings(domain).use_mesh = False
        bad("without the tick at Mesh", BAKED)
        domain = answer()
        twin = domain.copy()
        bpy.context.scene.collection.objects.link(twin)
        bad("two domains", DOMAIN, FLOW, SIZE, BAKED, STAYS, LOOKS)

        steps(20, save=save)
        fluids.write_cache(bpy.data.objects["Domain"], pool(0.4, (0.76, 0.76)) - (0, BESIDE, 0))
        bad("the fountain of the steps", DOMAIN, EFFECTOR, STAYS)
    if not fluids.CAN_BAKE:
        proofs.append("SKIPPED: the real bakes. This Blender has no whole fluid solver. Set BLENDER to the full program to prove them")
        return proofs
    with folder() as save:
        for more, failing in (({}, ()), ({"divisions": 32}, ()), ({"behavior": "GEOMETRY"}, (FLOW, STAYS)), ({"effector": False}, (EFFECTOR, STAYS)), ({"ball": {"radius": 0.3, "at": (-0.6, -3, 1.3)}}, (STAYS,)), ({"end": 20}, (SIZE, STAYS))):
            fluids.bake(own(save=save, **more))
            what = f"really baked, with {more or 'the numbers of the last hint'}"
            bad(what, *failing) if failing else good(what)
        bpy.ops.fluid.free_all()
        bad("after Free All", SIZE, BAKED, STAYS)
    return proofs


def prove(lesson):
    found = []
    text = {step["id"]: step["text"] for step in lesson["steps"]}
    studio.listed(lesson, "s5", "Radius: 0.15", "Location: X 0, Y 0.5, Z 1.2")
    studio.listed(lesson, "s7", "Location: X 0, Y 0.25, Z 1.1", "Dimensions: X 3, Y 3, Z 2.2")
    studio.said(text["s9"], "48 cells, 6 cm each", "Ours has 22 cm")
    if not 0.05 < 3 / 48 < 0.065:
        common.fail("a cell is not 6 cm")
    studio.said(text["s15"], f"to {PUSH[1]:g}")
    studio.said(text["s20"], WATER[1:], f"{ROUGHNESS:g}")
    (x, y, z), (a, b, c) = OWN_BALL["at"], OWN_BOX["at"]
    studio.said(lesson["hints"][2], f"Radius {OWN_BALL['radius']:g}, Location X {x:g}, Y {y:g}, Z {z:g}", f"Location X {a:g}, Y {b:g}, Z {c:g}", "Dimensions X {:g}, Y {:g}, Z {:g}".format(*OWN_BOX["size"]), f"Initial Velocity X {OWN_PUSH[0]:g}")
    follow = panels.Follow(lesson)
    steps(22, seen=follow.seen)
    found.append(follow.done())
    return [*found, *prove_checks(lesson)]


if __name__ == "__main__":
    if "--bake" in sys.argv:
        new_water()
    studio.write_lesson_files(LESSON_ID, starter, export, prove, RENDERS)
