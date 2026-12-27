"""Films the siege of lesson 12-05 as the steps do, proves the checks and exports the shapes, the clips and the pictures.

Run it with `node scripts/run-blender.mjs solutions/12-05-siege.py`, then `npm run sync`. With the bpy module it skips
the real bake of the fire and says so. Set `BLENDER` to the whole program to prove that too and to make the pictures.
"""

import atexit
import math
import shutil
import sys
import tempfile
import time
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))

import animating  # noqa: E402
import common  # noqa: E402
import facts  # noqa: E402
import fluids  # noqa: E402
import knocking  # noqa: E402
import panels  # noqa: E402
import studio  # noqa: E402
import weaving  # noqa: E402

LESSON_ID = "12-05-siege"
LESSON = {"id": LESSON_ID, "starter": "starter.blend"}
STONES = 14
STONE_NAMES = ["Stone", *(f"Stone.{number:03}" for number in range(1, STONES))]
STILL = ("Floor", "Ramp", "Pole", "Brazier")
# What the learner types.
POLE_AT, BRAZIER_AT = (-1.3, 0.2, 0), (1.9, 0.2, 0)
FLAG_AT, WIND_AT, WIND_TURN, WIND = (-1.97, 0.2, 2), (-0.3, 0.2, 2), (0, -90, -20), 1500
COALS, BOX = {"radius": 0.25, "at": (1.9, 0.2, 1)}, {"size": (1.6, 1.6, 3.6), "at": (1.9, 0.2, 2.5)}
DIVISIONS, DISSOLVE, END, MOMENT = 48, 20, 80, 40
MOON, GLOW = ((3, 7, 6), 800), ((1.9, 0.6, 1.6), 150, 2000)
CAMERA, OWN_CAMERA, OWN_MOMENT = ((2.6, 6.2, 1.2), (92, 0, 156)), ((-3, 6.4, 1.2), (92, 0, 205)), 50
RED, TRUE_TO = "#C0392B", 0.06


def starter():
    common.reset_scene()
    made = knocking.starter()
    bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=weaving.POLE, depth=2.4, location=(*POLE_AT[:2], 1.2))
    pole = bpy.context.object
    pole.name = "Pole"
    pole.data.materials.append(studio._material("Pole", "#8A8378", 0.7))
    brazier = fluids.brazier()
    brazier.location = BRAZIER_AT
    # The ball comes last, so it is the active one after loading.
    ball = made.pop()
    bpy.context.view_layer.update()
    return [*made, pole, brazier, ball]


# --- The steps ----------------------------------------------------------------------------------------------------------


def load(save=lambda: None):
    facts.load_starter(LESSON)
    save()
    bpy.context.scene.frame_end = END


def bodies(things=None, mass=10, ramp="MESH", passive=STILL):
    objects = bpy.data.objects
    everything = things or [obj for obj in bpy.context.scene.objects if obj.type == "MESH"]
    knocking.add_bodies(everything)
    knocking.add_bodies([objects[name] for name in passive], "PASSIVE")
    objects["Ramp"].rigid_body.collision_shape = ramp
    objects["Ball"].rigid_body.collision_shape = "SPHERE"
    objects["Ball"].rigid_body.mass = mass
    facts.click(objects["Ball"])


def bake_wall(end=END):
    knocking.bake([obj for obj in bpy.context.scene.objects if obj.type == "MESH"], end)


def grid(across=12, down=8):
    """Add Grid with the numbers of step 6, before it has the form of a flag."""
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=across, y_subdivisions=down, size=1, location=FLAG_AT, rotation=(math.radians(90), 0, 0))
    bpy.context.object.name = "Flag"
    return bpy.context.object


def form(flag):
    flag.scale = (weaving.FLAG_WIDE, weaving.FLAG_HIGH, 1)
    facts.click(flag)
    with facts.in_viewport():
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)


def soft(flag, pinned=True):
    """The edge beside the pole in a vertex group, and Cloth with it."""
    if pinned:
        weaving.pin(flag, 0, 1)
    return weaving.cloth(flag, weaving.PIN if pinned else "")


def blow(strength=WIND, turn=WIND_TURN):
    return weaving.wind(strength, WIND_AT, [math.radians(angle) for angle in turn])


def bake_flag(flag, end=END):
    """Physics tab > Cloth > Cache: End and Bake."""
    cache = next(modifier for modifier in flag.modifiers if modifier.type == "CLOTH").point_cache
    cache.frame_end = end
    facts.click(flag)
    with facts.in_viewport(), bpy.context.temp_override(point_cache=cache):
        bpy.ops.ptcache.bake(bake=True)
    if not cache.is_baked:
        common.fail("the flag was not baked")
    bpy.context.scene.frame_set(1)


def burn():
    coals = fluids.ball("Coals", **COALS)
    flow = fluids.fluid(coals, "FLOW")
    flow.flow_type, flow.flow_behavior = "BOTH", "INFLOW"
    return flow


def box(end=END, wind=0.0, **more):
    domain = fluids.cube("Domain", **{**BOX, **more})
    fluids.gas_domain(domain, DIVISIONS, end, DISSOLVE).effector_weights.wind = wind
    return domain


def hide_coals():
    bpy.data.objects["Coals"].hide_set(True)
    bpy.data.objects["Coals"].hide_render = True


def place(obj, at, turn=None):
    obj.location = at
    if turn:
        obj.rotation_euler = [math.radians(angle) for angle in turn]


def moon():
    """The light of the new file, moved and weaker, in a black World."""
    bpy.context.scene.world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0
    lamp = bpy.data.objects["Light"]
    place(lamp, MOON[0])
    lamp.data.energy = MOON[1]


def glow():
    bpy.ops.object.light_add(type="POINT", location=GLOW[0])
    lamp = bpy.context.object.data
    lamp.energy, lamp.use_temperature, lamp.temperature = GLOW[1], True, GLOW[2]


def film(where=CAMERA):
    camera = bpy.data.objects["Camera"]
    place(camera, *where)
    camera.data.lens = 35
    bpy.context.view_layer.update()


def siege(save=lambda: None, end=END, mass=10, ramp="MESH", passive=STILL, wall_baked=True, change=lambda: None, flag=True, pinned=True, fine=(12, 8), collision=True, wind=WIND, turn=WIND_TURN, flag_end=None, flag_baked=True, fire_end=None, kept_wind=0.0, coals=True, material=True, camera=CAMERA, moment=MOMENT, bake=False, room=None, fire=((1.65, -0.05, 0.9), (2.15, 0.45, 2.4)), burns=1.0, by_hand=True):
    """All of the steps, or something else in one of them. `by_hand` writes the frames of the fire, and `bake` bakes them."""
    load(save)
    bpy.context.scene.frame_end = end
    change()
    bodies(mass=mass, ramp=ramp, passive=passive)
    if wall_baked:
        bake_wall(end)
    if flag:
        cloth = grid(*fine)
        form(cloth)
        soft(cloth, pinned)
        if collision:
            weaving.solid(bpy.data.objects["Pole"])
        if wind:
            blow(wind, turn)
        if flag_baked:
            bake_flag(cloth, flag_end or end)
    burn()
    if not coals:
        fluids.settings(bpy.data.objects["Coals"]).flow_type = "SMOKE"
    domain = box(fire_end or end, kept_wind, **(room or {}))
    if material:
        fluids.volume_material(domain, 5, 1)
    hide_coals()
    if bake:
        fluids.bake(domain)
    elif by_hand:
        fluids.write_gas(domain, *fire, burns)
    moon()
    glow()
    film(camera)
    bpy.context.scene.frame_set(moment)
    return domain


# --- The shapes ---------------------------------------------------------------------------------------------------------

PARTS = {"floor": "Floor", "ramp": "Ramp", **{f"stone_{number + 1}": name for number, name in enumerate(STONE_NAMES)}, "ball": "Ball", "pole": "Pole", "brazier": "Brazier", "flag": "Flag", "coals": "Coals", "domain": "Domain"}


def rest():
    load()
    bodies()
    bake_wall()


def with_flag(baked=False, coals=False, domain=False, frame=1):
    """The flag before the first simulation, or in the wind at a frame, and what stands beside it by then."""
    rest()
    flag = grid()
    form(flag)
    if baked:
        soft(flag)
        weaving.solid(bpy.data.objects["Pole"])
        blow()
        bake_flag(flag)
    if coals:
        fluids.light_ball("Coals", COALS["radius"], COALS["at"], 8, 4)
    if domain:
        fluids.cube("Domain", **BOX)
    bpy.context.scene.frame_set(frame)
    return flag


def square():
    rest()
    grid()


def export(path):
    colors = {part: knocking.COLORS["dark" if part.startswith("stone") and int(part[6:]) % 3 == 2 else "stone"] for part in PARTS}
    colors |= {"floor": knocking.COLORS["floor"], "ramp": knocking.COLORS["ramp"], "ball": knocking.COLORS["ball"], "pole": {"color": "#8A8378"}, "brazier": {"color": "#55504A", "roughness": 0.6}, "flag": {"color": RED, "roughness": 0.85}, "coals": {"color": "#C8C8C8"}, "domain": {"color": "#C8C8C8"}}
    show = animating.Show(PARTS, colors)
    show.shape("rest", load)
    show.shape("square", square)
    show.shape("flag", lambda: weaving.pin(with_flag(), 0, 1))
    show.rims["hoist"] = "flag", weaving.held_edges(bpy.data.objects["Flag"])
    show.shape("coals", lambda: with_flag(coals=True))
    show.shape("box", lambda: with_flag(coals=True, domain=True))
    show.shape("moment", lambda: with_flag(True, True, True, MOMENT))
    show.shape("fallen", lambda: with_flag(True, True, True, END))
    show.clip("breaks", "rest", rest, 1, END, at=(1, 12, 18, 23, 27, 31, 36, 41, 47, 54, 64, END))
    show.clip("waves", "flag", lambda: with_flag(True), 1, END, at=(1, 8, 16, 26, 36, 46, 58, 70, END))
    show.write(path, bends=True, wire={"box": ["domain"], "moment": ["domain"], "fallen": ["domain"]})


# --- The pictures -------------------------------------------------------------------------------------------------------


def paint():
    flag = bpy.data.objects["Flag"]
    flag.data.materials.append(studio._material("Red", RED, 0.8))
    flag.data.shade_smooth()


def shot(change=lambda: None, **more):
    if not fluids.CAN_BAKE:
        common.fail("a picture of fire needs the whole Blender. Run it with --no-renders, or set BLENDER to the program")
    folder = tempfile.mkdtemp(prefix="blearn-")
    atexit.register(shutil.rmtree, folder)  # the frames of the fire are read while it renders
    siege(save=lambda: bpy.ops.wm.save_as_mainfile(filepath=f"{folder}/siege.blend"), bake=True, **more)
    paint()
    change()
    return {"size": (960, 540)}


def no_glow():
    bpy.data.objects.remove(next(obj for obj in bpy.data.objects if obj.type == "LIGHT" and obj.name != "Light"))


RENDERS = {
    "wind": lambda: shot(kept_wind=1.0),
    "moon": lambda: shot(no_glow),
    "shot": shot,
    "own": lambda: shot(camera=OWN_CAMERA, moment=OWN_MOMENT),
}


# --- The checks ---------------------------------------------------------------------------------------------------------

STILL_ONES, SAVED, BREAKS, FLAG, BURNS, LENGTH, LOOKS, NOW, SEES, PICTURE = ("Floor and ramp", "The fall is saved", "The wall stands", "The flag hangs", "The brazier burns", "The shot has", "The material of the box", "In your frame", "The camera sees", "A picture with")


def thicker():
    """A second wall right behind the first, moved by whole numbers as the second hint says."""
    for name in STONE_NAMES:
        stone = bpy.data.objects[name]
        copy = bpy.data.objects.new(name, stone.data)
        copy.location = stone.location + Vector((0, 0.3, 0))
        bpy.context.scene.collection.objects.link(copy)
    bpy.context.view_layer.update()


def sink():
    bpy.data.objects[STONE_NAMES[-1]].location.z -= 0.1


def prove_checks(lesson):
    from blearn import fluid_rules

    proofs = studio.Proofs(lesson)
    good, bad = proofs.good, proofs.bad
    not_yet = ("This can be seen only", "There is no object", "No object")
    with fluids.folder() as (save, folder), fluids.by_hand(fluid_rules):
        fluids.photo(folder / "siege.png")

        def answer(**more):
            return siege(save=save, **more)

        for what, options in {
            "the siege of the steps": {},
            "the last hint: another camera at frame 50": {"camera": OWN_CAMERA, "moment": OWN_MOMENT},
            "60 frames": {"end": 60},
            "120 frames, late in the shot": {"end": 120, "moment": 90},
            "a wall of two rows, and a ball of 20 kg": {"change": thicker, "mass": 20, "moment": 55},
            "a finer flag in a stronger wind": {"fine": (20, 14), "wind": 3000},
            "a wind that blows half to the front": {"turn": (0, -90, -45)},
            "the caches are longer than the shot": {"flag_end": 100, "fire_end": 100},
        }.items():
            answer(**options)
            good(what)
        answer(wall_baked=False)
        bad("the wall is not saved as keyframes", SAVED, BREAKS, LENGTH, NOW, SEES, silent=not_yet)
        answer(mass=1)
        bad("a light ball", BREAKS, NOW)
        answer(ramp="CONVEX_HULL")
        bad("the ramp without its hollow", STILL_ONES, BREAKS, NOW)
        answer(passive=("Ramp", "Pole", "Brazier"))
        bad("the floor falls too", STILL_ONES, BREAKS, SEES)
        answer(change=sink)
        bad("one stone is inside another", STILL_ONES, BREAKS)
        answer(change=blow)
        bad("the wall was baked in the wind", BREAKS, SEES)
        answer(flag=False)
        bad("no flag", FLAG, LENGTH, NOW, SEES, silent=not_yet)
        answer(pinned=False)
        bad("the flag is not pinned", FLAG, NOW, SEES)
        answer(wind=0)
        bad("no wind", FLAG, NOW)
        answer(turn=(0, 90, 0))
        bad("the wind blows at the pole", FLAG, NOW)
        answer(collision=False)
        bad("no Collision", FLAG)
        answer(fine=(3, 2))
        bad("a flag of six faces", FLAG)
        answer(flag_baked=False)
        bad("the flag is not baked", LENGTH, NOW)
        answer(flag_end=50)
        bad("the flag stops at frame 50", LENGTH)
        answer(fire_end=60)
        bad("the fire stops at frame 60", LENGTH)
        answer(end=150)
        bad("150 frames", BURNS, LENGTH)
        answer(kept_wind=1.0, fire=((1.1, -0.2, 0.8), (1.9, 0.6, 1.3)))
        bad("the fire blown to one side of the box", BURNS)
        answer(by_hand=False)
        bad("the fire is not baked", BURNS)
        answer(coals=False)
        bad("only smoke", BURNS)
        answer(material=False)
        bad("no material on the box", LOOKS)
        answer(moment=1)
        bad("the playhead stands at frame 1", NOW)
        answer(moment=25)
        bad("the ball has only just come", NOW)
        answer(camera=((2.6, 6.2, 1.2), (92, 0, 120)))
        bad("the camera looks past them", SEES)
        answer(camera=((9, 22, 4), (85, 0, 157)))
        bad("the camera is far away", SEES)
        answer(camera=((0, -5, 1), (90, 0, 0)))
        bad("the ramp hides the wall", SEES)
        answer()
        bpy.data.objects["Flag"].hide_render = True
        bad("the flag is not in the render", SEES)
        (folder / "siege.png").unlink()
        answer()
        bad("no picture", PICTURE)
        load(save)
        bad("only the starter", *[check["label"] for check in lesson["checks"]], silent=(*not_yet, "There is no", "Nothing gives"))
    if not fluids.CAN_BAKE:
        proofs.append("SKIPPED: the real bakes of the fire. This Blender has no whole fluid solver. Set BLENDER to the full program to prove them")
        return proofs
    with fluids.folder() as (save, folder):
        fluids.photo(folder / "siege.png")
        start = time.time()
        siege(save=save, bake=True)
        good(f"all three really baked, in {time.time() - start:.0f} seconds")
        siege(save=save, bake=True, kept_wind=1.0)
        bad("really baked, with the wind in the fire", BURNS)
    return proofs


def prove_steps(lesson):
    """Does the steps with Blender's own operators, and compares the Timeline and the panels of each."""
    # The ball for the site is lighter than that of Blender.
    step, shown = animating.Following(lesson, {part: name for part, name in PARTS.items() if part not in ("coals", "domain")}), panels.Follow(lesson)
    objects, scene = bpy.data.objects, bpy.context.scene

    def at(*names):
        for name in names:
            if "timeline" in step.steps[name]:
                step.at(name)
            if "before" not in step.steps[name].get("panel", {}):
                shown.seen(name)

    def before(name):
        """The picture of a button that is not pressed yet."""
        shown._rows += panels.assert_panel(step.steps[name], f"step {name}")
        shown._left.remove(name)

    # `seen` looks at the panel of the next step too when that one is a picture from before a click.
    shown._steps = [one for one in shown._steps if "before" not in one.get("panel", {})]
    at("s1")
    scene.frame_end = END
    at("s2")
    facts.expect("what is active after loading", bpy.context.object.name, "Ball")
    knocking.add_bodies(list(bpy.context.selected_objects))
    knocking.add_bodies([objects[name] for name in STILL], "PASSIVE")
    facts.expect("the types after Add Passive", {objects[name].rigid_body.type for name in STILL}, {"PASSIVE"})
    at("s3")
    objects["Ramp"].rigid_body.collision_shape = "MESH"
    facts.click(objects["Ball"])
    objects["Ball"].rigid_body.collision_shape, objects["Ball"].rigid_body.mass = "SPHERE", 10
    at("s4")
    with facts.in_viewport():
        bpy.ops.object.select_all(action="SELECT")
        bpy.ops.rigidbody.bake_to_keyframes(frame_start=1, frame_end=END, step=1)
    scene.frame_set(1)
    lines = [facts.expect("the bodies that are left after the bake", sorted(obj.name for obj in objects if obj.rigid_body), sorted(STILL))]
    at("s5")
    flag = grid()
    at("s6")
    form(flag)
    lines.append(facts.expect("the scale of the flag", tuple(flag.scale), (1, 1, 1)))
    at("s7", "s8")
    cloth = soft(flag)
    lines.append(facts.expect("points in the group Pin", sum(bool(vert.groups) for vert in flag.data.vertices), 9))
    facts.click(flag)
    at("s9")
    weaving.solid(objects["Pole"])
    facts.click(blow())
    at("s10")
    facts.click(flag)
    cloth.point_cache.frame_end = END
    before("s11")
    bake_flag(flag)
    at("s11", "s12")
    burn()
    at("s13")
    domain = box(wind=1.0)
    at("s14")
    settings = fluids.settings(domain)
    settings.effector_weights.wind = 0
    at("s15")
    before("s16")
    at("s16")
    scene.frame_set(MOMENT)
    facts.click(domain)
    at("s17")
    hide_coals()
    fluids.volume_material(domain, 5, 1)
    facts.click(domain)
    at("s18")
    moon()
    glow()
    film()
    at("s19", "s20", "s21", "s22")
    scene.frame_set(END)
    facts.click(objects["Camera"])
    at("s23")
    return [*lines, step.done(), shown.done()]


def prove_words(lesson):
    """The numbers in the text are those that this script works with."""

    def axes(at):
        return "X {:g}, Y {:g}, Z {:g}".format(*at)

    text = {step["id"]: step["text"] for step in lesson["steps"]}
    studio.listed(lesson, "s6", "X Subdivisions: 12, Y Subdivisions: 8", f"Location: {axes(FLAG_AT)}", "Rotation: X 90")
    studio.said(text["s7"], f"S, X, {weaving.FLAG_WIDE:g}", f"S, Z, {weaving.FLAG_HIGH:g}")
    studio.listed(lesson, "s10", f"Location: {axes(WIND_AT)}", f"Rotation: {axes(WIND_TURN)}")
    studio.said(text["s10"], f"Strength to {WIND}")
    studio.listed(lesson, "s13", f"Radius: {COALS['radius']:g}", f"Location: {axes(COALS['at'])}")
    studio.listed(lesson, "s14", f"Location: {axes(BOX['at'])}", f"Dimensions: {axes(BOX['size'])}")
    studio.said(text["s14"], f"Resolution Divisions to {DIVISIONS}", f"Time to {DISSOLVE}")
    studio.said(text["s12"], RED[1:])
    studio.said(text["s19"], axes(MOON[0]), f"{MOON[1]} W")
    studio.said(text["s20"], axes(GLOW[0]), f"{GLOW[1]} W", f"type {GLOW[2]}")
    studio.listed(lesson, "s21", f"Location: {axes(CAMERA[0])}", f"Rotation: {axes(CAMERA[1])}")
    studio.said(lesson["hints"][2], f"frame {OWN_MOMENT}", axes(OWN_CAMERA[0]), axes(OWN_CAMERA[1]))


def prove(lesson):
    prove_words(lesson)
    return [*prove_steps(lesson), *prove_checks(lesson)]


if __name__ == "__main__":
    studio.write_lesson_files(LESSON_ID, starter, export, prove, RENDERS, near=0.03)
