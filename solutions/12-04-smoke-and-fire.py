"""Lights the brazier of lesson 12-04 as the steps do, proves the checks and exports the shapes and pictures.

Run it with `node scripts/run-blender.mjs solutions/12-04-smoke-and-fire.py`, then `npm run sync`. With the bpy module it
skips the real bakes and says so. Set `BLENDER` to the whole program to prove those too and to make the pictures.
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

LESSON_ID = "12-04-smoke-and-fire"
# What the learner types: the brazier in the steps, and the campfire as the last hint has it.
COALS, BOX = {"radius": 0.25, "at": (0, 0, 1)}, {"size": (1.6, 1.6, 3.6), "at": (0, 0, 2.5)}
OWN_COALS, OWN_BOX = {"radius": 0.25, "at": (3, 0, 0.3)}, {"size": (2, 2, 3.6), "at": (3, 0, 1.75)}
BESIDE = 3  # where the logs and their stones lie
DIVISIONS, DISSOLVE, END, DENSITY = 64, 20, 60, 5


def starter():
    common.reset_scene()
    made = [fluids.ground(), fluids.brazier(), fluids.logs(), fluids.stones()]
    for obj in made[2:]:
        obj.location.x = BESIDE
    bpy.context.view_layer.update()
    return made


def without(*names):
    starter()
    for name in names:
        bpy.data.objects.remove(bpy.data.objects[name])


# --- The steps ----------------------------------------------------------------------------------------------------------


def burning(ball):
    flow = fluids.fluid(ball, "FLOW")
    flow.flow_type, flow.flow_behavior = "BOTH", "INFLOW"
    return flow


def steps(until: int, bake=False, seen=lambda key: None, save=lambda: None):
    """Does the steps up to this number. `bake` also does the bake, for which the file must be saved."""
    without("Logs", "Stones")
    save()
    objects = bpy.data.objects

    def domain():
        fluids.fluid(objects["Domain"], "DOMAIN").resolution_max = DIVISIONS

    def dissolve():
        settings = fluids.settings(objects["Domain"])
        settings.use_dissolve_smoke, settings.dissolve_speed = True, DISSOLVE

    def cache():
        settings = fluids.settings(objects["Domain"])
        settings.cache_frame_end, settings.cache_type = END, "ALL"

    def bake_now():
        if bake:
            fluids.bake(objects["Domain"])

    def new_material():
        fluids.volume_material(objects["Domain"], 1, 0)
        tree = objects["Domain"].active_material.node_tree
        tree.nodes.remove(tree.nodes["Principled Volume"])

    def shader():
        return objects["Domain"].active_material.node_tree.nodes["Principled Volume"]

    def volume():
        fluids.volume_material(objects["Domain"], DENSITY, 0)

    def hide():
        objects["Coals"].hide_set(True)
        objects["Coals"].hide_render = True

    doings = {
        3: lambda: fluids.ball("Coals", **COALS),
        4: lambda: burning(objects["Coals"]),
        5: lambda: fluids.cube("Domain", **BOX),
        6: domain,
        7: dissolve,
        8: cache,
        9: bake_now,
        10: lambda: setattr(bpy.context.scene, "frame_end", END),
        12: lambda: studio.set_world("#404040", 0),  # a new file has this gray
        13: hide,
        14: new_material,
        15: volume,
        16: lambda: setattr(shader().inputs["Blackbody Intensity"], "default_value", 1),
    }
    for number in range(1, until + 1):
        if number in doings:
            doings[number]()
        seen(f"s{number}")
    return objects.get("Domain")


def own(coals=OWN_COALS, box=OWN_BOX, kind="BOTH", behavior="INFLOW", divisions=DIVISIONS, end=END, dissolve=DISSOLVE, density=DENSITY, blackbody=1, surface=False, save=lambda: None):
    """The answer to the exercise, up to the bake."""
    without("Brazier")
    save()
    flow = burning(fluids.ball("Embers", **coals))
    flow.flow_type, flow.flow_behavior = kind, behavior
    domain = fluids.cube(**box)
    fluids.gas_domain(domain, divisions, end, dissolve)
    fluids.volume_material(domain, density, blackbody, surface)
    return domain


# --- The pictures -------------------------------------------------------------------------------------------------------

EYE, LOOK = (3.6, -6.2, 2.5), (0, 0, 1.95)


def night(eye=EYE, look=LOOK):
    """The camera and the lamp of a new file, with a black World."""
    studio.set_world("#000000", 1)
    lamp = studio.add_light("Light", (4.076, 1.005, 5.904), (0, 0, 0), 1000, 0.1)
    lamp.data.type = "POINT"
    studio.add_camera(eye, studio.aim(eye, look), 50)


def picture(make, frame=END, eye=EYE, look=LOOK, solid=False):
    if not fluids.CAN_BAKE:
        common.fail("a picture of fire needs the whole Blender. Run it with --no-renders, or set BLENDER to the program")
    make()
    bpy.ops.object.select_all(action="DESELECT")
    coals = bpy.data.objects.get("Coals") or bpy.data.objects["Embers"]
    coals.hide_render = not solid
    night(eye, look)
    if solid:
        shading = bpy.context.scene.display.shading
        shading.light, shading.color_type = "STUDIO", "MATERIAL"
        studio.set_world("#404040", 1)
    bpy.context.scene.frame_set(frame)
    return {"size": (800, 600), **({"engine": "BLENDER_WORKBENCH"} if solid else {})}


def own_baked(**more):
    domain = own(**more)
    fluids.bake(domain)
    return domain


RENDERS = {
    "solid": lambda: picture(lambda: steps(10, bake=True), solid=True),
    "smoke": lambda: picture(lambda: steps(15, bake=True)),
    "fire": lambda: picture(lambda: steps(16, bake=True)),
    "own": lambda: picture(own_baked, eye=(BESIDE + 3.2, -5.6, 2.1), look=(BESIDE, 0, 1.4)),
}


# --- The shapes ---------------------------------------------------------------------------------------------------------

NAMES = {"brazier": "Brazier", "ball": "Ball", "domain": "Domain", "logs": "Logs", "stones": "Stones"}
PAINTS = {"brazier": {"color": "#55504A", "roughness": 0.6}, "ball": {"color": "#C8C8C8"}, "domain": {"color": "#C8C8C8"}, "logs": {"color": fluids.BARK}, "stones": {"color": "#8C8A84"}}


def scene_of(own=False, ball=False, box=False):
    """What the site can draw: the iron, the ball and the box. It can't draw smoke, so the pictures show that."""
    common.reset_scene()
    for make in (fluids.logs, fluids.stones) if own else (fluids.brazier,):
        make()
    if ball:
        fluids.light_ball(radius=COALS["radius"], at=COALS["at"])
    if box:
        fluids.cube("Domain", **BOX)


STAGES = {
    "cold": scene_of,
    "coals": lambda: scene_of(ball=True),
    "box": lambda: scene_of(ball=True, box=True),
    "lines": lambda: scene_of(ball=True, box=True),
    "frame": lambda: scene_of(box=True),
    "own": lambda: scene_of(own=True),
}


def export(path):
    shipping.export(path, STAGES, NAMES, PAINTS, wire={"lines": ["domain"], "frame": ["domain"]}, apart=["own"])


# --- The checks ---------------------------------------------------------------------------------------------------------

DOMAIN, FLOW, SIZE, FADES, BAKED, BURNS, LOOKS, PICTURE = ("One gas domain", "Something in the box", "It has 48 to 128", "The smoke fades", "The fire is baked", "At the last frame", "The material of the box", "A picture with the fire")
FLAMES = ((2.75, -0.25, 0.1), (3.25, 0.25, 1.6))  # two corners of the fire, where a real bake has it


@contextmanager
def folder():
    place = Path(tempfile.mkdtemp(prefix="blearn-"))

    def save(name="work.blend"):
        bpy.ops.wm.save_as_mainfile(filepath=str(place / name))

    try:
        yield save, place
    finally:
        shutil.rmtree(place)


def photo(path, color=(1, 0.5, 0.15), part=0.1):
    """A .png with a patch of a color on black, as if it were rendered."""
    image = bpy.data.images.new("photo", 200, 120)
    pixels = np.zeros((120, 200, 4), "f4")
    pixels[..., 3] = 1
    pixels[: int(120 * part), :, :3] = color
    image.pixels.foreach_set(pixels.ravel())
    image.file_format, image.filepath_raw = "PNG", str(path)
    image.save()
    bpy.data.images.remove(image)


def prove_checks(lesson):
    from blearn import fluid_rules

    proofs = studio.Proofs(lesson)
    good, bad = proofs.good, proofs.bad
    with folder() as (save, place), fluids.by_hand(fluid_rules):
        photo(place / "fire.png")

        def answer(fire=FLAMES, burns=1.0, frames=None, **more):
            domain = own(save=save, **more)
            fluids.write_gas(domain, *fire, burns, frames)
            return domain

        def shader(domain):
            return domain.active_material.node_tree.nodes["Principled Volume"]

        answer()
        good("the exercise as the last hint does it")
        answer(divisions=96, end=120)
        good("96 divisions and 120 frames, with the timeline at the start")
        answer(box={"size": (3, 3, 5), "at": (3, 0, 2.45)}, divisions=100, dissolve=40)
        good("a larger box, and smoke that lasts longer")
        answer(coals={"radius": 0.15, "at": (3.1, 0.05, 0.25)}, density=12, blackbody=2.5)
        good("a smaller ball, thicker smoke and brighter fire")
        domain = answer(blackbody=0)
        shader(domain).inputs["Emission Strength"].default_value = 3
        good("glow from Emission Strength")
        domain = answer()
        for hidden in (bpy.data.objects["Embers"],):
            hidden.hide_set(True)
            hidden.hide_render = True
        good("with the ball hidden, as in step 13")
        domain = answer()
        tree = domain.active_material.node_tree
        tree.links.new(tree.nodes.new("ShaderNodeBsdfTransparent").outputs[0], tree.nodes["Material Output"].inputs["Surface"])
        good("a transparent surface")

        answer(kind="SMOKE")
        bad("Flow Type is Smoke", FLOW)
        answer(kind="FIRE")
        bad("Flow Type is Fire, without smoke", FLOW)
        answer(behavior="GEOMETRY")
        bad("one puff", FLOW)
        answer(burns=0)
        bad("only smoke in the bake", BURNS)
        answer(((2.75, -0.25, 0.1), (3.25, 0.25, 3.7)))
        bad("flames up to the top", BURNS)
        answer(((2.75, -0.25, 0.1), (4.1, 0.25, 1.6)))
        bad("flames at a side", BURNS)
        answer(((2.75, -0.25, 1.3), (3.25, 0.25, 2.6)), coals={"radius": 0.25, "at": (3, 0, 1.5)})
        bad("fire high above the logs", BURNS)
        answer(((3.7, -0.2, 0.1), (3.9, 0.2, 1.5)), coals={"radius": 0.1, "at": (3.8, 0, 0.3)})
        bad("fire beside the logs", BURNS)
        answer(dissolve=0)
        bad("without Dissolve", FADES)
        answer(dissolve=200)
        bad("Time 200", FADES)
        answer(divisions=32)
        bad("32 divisions", SIZE)
        answer(end=250)
        bad("250 frames", SIZE)
        answer(frames=range(1, 31))
        bad("a bake that was stopped", BAKED, BURNS)
        answer(box={"size": (0.8, 0.8, 3.6), "at": (3, 0, 1.75)}, fire=((2.9, -0.1, 0.1), (3.1, 0.1, 1.5)))
        bad("a box that cuts through the logs", DOMAIN)
        answer(surface=True)
        bad("the surface is still there", LOOKS)
        answer(blackbody=0)
        bad("no Blackbody Intensity", LOOKS)
        answer(density=0)
        bad("Density 0", LOOKS)
        answer().data.materials.clear()
        bad("no material", LOOKS)
        (place / "fire.png").rename(place / "fire.txt")
        answer()
        bad("no picture", PICTURE)
        if fluids.importlib.util.find_spec("OpenImageIO"):
            photo(place / "black.png", (0, 0, 0))
            bad("a black picture", PICTURE)
            photo(place / "black.png", (0.4, 0.4, 0.4), 0.8)
            bad("a gray picture", PICTURE)
        else:
            proofs.append("SKIPPED: pictures without a fire. This Blender can't read pixels of a file. Set BLENDER to the full program to prove them")
        for file in place.glob("*.png"):
            file.unlink()

        photo(place / "fire.png")
        steps(16, save=save)
        fluids.write_gas(bpy.data.objects["Domain"], (-0.25, -0.25, 0.9), (0.25, 0.25, 2.4))
        bad("the brazier of the steps", DOMAIN, BURNS)
    if not fluids.CAN_BAKE:
        proofs.append("SKIPPED: the real bakes. This Blender has no whole fluid solver. Set BLENDER to the full program to prove them")
        return proofs
    with folder() as (save, place):
        for more, failing in (
            ({}, ()),
            ({"divisions": 48, "end": 40}, ()),
            ({"divisions": 48, "end": 40, "kind": "SMOKE"}, (FLOW, BURNS)),
            ({"divisions": 48, "end": 40, "coals": {"radius": 0.25, "at": (3.6, 0, 0.3)}, "box": {"size": (3, 3, 3.6), "at": (3, 0, 1.75)}}, (BURNS,)),
        ):
            domain = own(save=save, **more)
            fluids.bake(domain)
            photo(place / "fire.png")
            what = f"really baked, with {more or 'the numbers of the last hint'}"
            bad(what, *failing) if failing else good(what)
        bpy.ops.fluid.free_all()
        bad("after Free All", BAKED, BURNS)
    return proofs


def prove(lesson):
    text = {step["id"]: step["text"] for step in lesson["steps"]}
    x, y, z = COALS["at"]
    studio.listed(lesson, "s3", f"Radius: {COALS['radius']:g}", f"Location: X {x:g}, Y {y:g}, Z {z:g}")
    (x, y, z), (a, b, c) = BOX["at"], BOX["size"]
    studio.listed(lesson, "s5", f"Location: X {x:g}, Y {y:g}, Z {z:g}", f"Dimensions: X {a:g}, Y {b:g}, Z {c:g}")
    studio.said(text["s6"], f"Divisions to {DIVISIONS}", "less than 6 cm")
    if not 0.05 < c / DIVISIONS < 0.06:
        common.fail("a cell is not a little less than 6 cm")
    studio.said(text["s7"], f"Time to {DISSOLVE}")
    studio.said(text["s15"], f"Density to {DENSITY}")
    (x, y, z), (a, b, c), (i, j, k) = OWN_COALS["at"], OWN_BOX["at"], OWN_BOX["size"]
    studio.said(lesson["hints"][2], f"Radius {OWN_COALS['radius']:g}, Location X {x:g}, Y {y:g}, Z {z:g}", f"Location X {a:g}, Y {b:g}, Z {c:g}", f"Dimensions X {i:g}, Y {j:g}, Z {k:g}", f"Density {DENSITY}")
    follow = panels.Follow(lesson)
    steps(20, seen=follow.seen)
    return [follow.done(), *prove_checks(lesson)]


if __name__ == "__main__":
    studio.write_lesson_files(LESSON_ID, starter, export, prove, RENDERS)
