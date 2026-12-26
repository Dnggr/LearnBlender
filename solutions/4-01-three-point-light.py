"""Lights the brazier of lesson 4-01 as the steps do, renders each step, proves the checks and exports the shapes.

The numbers of every lamp are read by the lesson text too: `assert_text` proves that the steps say them.

Run it with `node scripts/run-blender.mjs solutions/4-01-three-point-light.py`, then `npm run sync`.
"""

import sys
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))

import common  # noqa: E402
import facts  # noqa: E402
import panels  # noqa: E402
import studio  # noqa: E402

LESSON_ID = "4-01-three-point-light"
CAMERA = {"location": (0, -4.2, 2), "rotation": (72, 0, 0), "lens": 60.0}

# What the learner types for each lamp: Location, Rotation, Power, Size and Temperature.
LAMPS = studio.THREE_LAMPS
# The exercise: the same lamps on the other side, with a cold key and a warm fill.
NIGHT = {
    "Key": ((2, -2, 2.5), (55, 0, 45), 150, 1, 9000),
    "Fill": ((-2.5, -2, 1.5), (75, 0, -50), 40, 2, 3000),
    "Rim": ((-1.5, 2, 2.5), (55, 0, -145), 100, 0.5, None),
}
PAINTS = {"brazier": "#8A8F98", "camera": "#4A4D55", "key": "#F2C078", "fill": "#7FA8E8", "rim": "#F2F2F2"}
GROUPS = {"key": "Key", "fill": "Fill", "rim": "Rim"}


def starter():
    common.reset_scene()
    brazier, backdrop = studio.add_brazier(), studio.add_backdrop()
    camera = studio.add_camera(**CAMERA)
    bpy.context.view_layer.update()
    return [brazier, backdrop, camera]


def studio_with(*wanted, world: bool = True, **changed):
    """The scene of a step. `wanted` are the lamps in it, and `changed` what is not finished yet on one of them."""
    starter()
    if world:
        studio.set_world("#000000", 0)
    else:
        # The world of a new file.
        studio.set_world("#3F3F3F", 1)
    for name in wanted:
        add_lamp(name, *LAMPS[name], **changed.get(name, {}))
    bpy.context.view_layer.update()


def add_lamp(name, location, rotation, power, size, temperature, stage=None):
    """`stage` is how far the lamp is: "new", "placed", "bright" (placed, with its power), "aimed" or "strong". Without it everything is set."""
    lamp = studio.add_light(
        name,
        location if stage != "new" else (0, 0, 0),
        rotation if stage in ("aimed", "strong", None) else (0, 0, 0),
        power if stage in ("bright", "strong", None) else 10,
        size if stage in ("strong", None) else 1,
    )
    if temperature and stage is None:
        lamp.data.use_temperature = True
        lamp.data.temperature = temperature
    return lamp


WHITE = {"Key": {"stage": "strong"}, "Fill": {"stage": "strong"}}


def small_key(size):
    studio_with("Key", Key={"stage": "strong"})
    bpy.data.lights["Key"].size = size
    bpy.context.view_layer.update()


def night(world=True):
    starter()
    studio.set_world("#000000", 0) if world else studio.set_world("#3F3F3F", 1)
    for name, numbers in NIGHT.items():
        add_lamp(name, *numbers)
    bpy.context.view_layer.update()


# The shapes of the page.
STAGES = {
    "start": lambda: studio_with(),
    "key_new": lambda: studio_with("Key", Key={"stage": "new"}),
    "key_placed": lambda: studio_with("Key", Key={"stage": "placed"}),
    "key": lambda: studio_with("Key", **WHITE),
    "key_small": lambda: small_key(0.1),
    "fill_new": lambda: studio_with("Key", "Fill", Key={"stage": "strong"}, Fill={"stage": "new"}),
    "fill_aimed": lambda: studio_with("Key", "Fill", Key={"stage": "strong"}, Fill={"stage": "aimed"}),
    "fill": lambda: studio_with("Key", "Fill", **WHITE),
    "rim_new": lambda: studio_with("Key", "Fill", "Rim", **WHITE, Rim={"stage": "new"}),
    "rim_aimed": lambda: studio_with("Key", "Fill", "Rim", **WHITE, Rim={"stage": "aimed"}),
    "lit": lambda: studio_with("Key", "Fill", "Rim", **WHITE),
    "night": night,
}
# The pictures of the page.
RENDERS = {
    "world": lambda: studio_with(world=False),
    "dark": STAGES["start"],
    "key_down": lambda: studio_with("Key", Key={"stage": "bright"}),
    "key": STAGES["key"],
    "key_small": STAGES["key_small"],
    "fill": STAGES["fill"],
    "rim": STAGES["lit"],
    "key_warm": lambda: studio_with("Key", "Fill", "Rim", Fill={"stage": "strong"}),
    "final": lambda: studio_with("Key", "Fill", "Rim"),
    "night": night,
}


def assert_text(lesson) -> str:
    """Every number of a lamp must stand in the steps, and those of the exercise in the last hint."""
    text = {step["id"]: step["text"] for step in lesson["steps"]}
    # The steps that place each lamp, turn it, make it bright, give it its size and its color.
    steps = {"Key": ("s7", "s9", "s8", "s11", "s18"), "Fill": ("s13", "s13", "s14", "s14", "s19"), "Rim": ("s16", "s16", "s17", "s17", None)}

    for name, (location, rotation, power, size, temperature) in LAMPS.items():
        placed, turned, bright, large, colored = steps[name]
        studio.listed(lesson, placed, studio.in_list("Location", location))
        studio.listed(lesson, turned, studio.in_list("Rotation", rotation))
        if name == "Key":
            studio.said(text[bright], f"Set Power to {power}.")
            studio.said(text[large], f"Set Size back to {size:g} m.")
        else:
            studio.listed(lesson, bright, f"Power: {power} W", f"Size: {size:g} m")
        if temperature:
            studio.said(text[colored], f"Click {name} in the Outliner.", f"set it to {temperature}.")
        location, rotation, power, _size, temperature = NIGHT[name]
        studio.said(lesson["hints"][2], f"{name}: Location X {location[0]:g}, Rotation Z {rotation[2]}.")
        studio.said(lesson["hints"][2], f"{power} W")
        if temperature:
            studio.said(lesson["hints"][2], f"Temperature of {name} to {temperature}")
    return "the steps and the last hint say the numbers of every lamp"


def prove_checks(lesson):
    proofs = studio.Proofs(lesson)
    good, bad = proofs.good, proofs.bad

    night()
    good("the exercise as the last hint does it")
    facts.click(bpy.data.objects["Key"])
    # Look at Surface leaves a lamp turned around its own axis, which makes no difference.
    bpy.data.objects["Key"].rotation_euler.y = 0.4
    bpy.data.objects["Key"].rotation_euler.y = 0
    for kind in ("SPOT", "POINT"):
        night()
        for name in ("Key", "Rim"):
            bpy.data.lights[name].type = kind
            bpy.data.lights[name].energy = 600
        good(f"with a {kind.lower()} light as key and rim")
    night()
    bpy.data.lights["Key"].use_temperature = bpy.data.lights["Fill"].use_temperature = False
    bpy.data.lights["Key"].color, bpy.data.lights["Fill"].color = (0.4, 0.6, 1), (1, 0.5, 0.2)
    good("with Color in place of Temperature")

    # The steps' own lamps are on the wrong sides and have the wrong colors.
    studio_with("Key", "Fill", "Rim")
    bad("the lamps of the steps", "The key light stands on the right", "The key light is cold", "The fill light stands on the left", "The fill light is warm")
    starter()
    studio.set_world("#3F3F3F", 1)
    results = common.run_checks(bpy.context, lesson)
    proofs.append(f"the starter alone: {common.summarize(results)[0]} of {len(results)} checks pass")
    if common.summarize(results)[0] > 2:
        common.fail(proofs[-1])
    night(world=False)
    bad("the world still gives light", "No other light")
    night()
    bpy.data.lights["Fill"].energy = 150
    bad("a fill as strong as the key", "The fill light is much weaker")
    night()
    bpy.data.objects["Rim"].location.y = -2
    bad("a rim in front", "The rim light stands behind", "The rim light points", "The rim light is strong")
    night()
    bpy.data.objects["Key"].rotation_euler = (0, 0, 0)
    bad("a key that still points down", "The key light points")
    night()
    for name in NIGHT:
        bpy.data.lights[name].energy = 10
    bad("no Power was set", "The key light is strong", "The fill light is much weaker", "The rim light is strong")
    night()
    bpy.data.objects["Fill"].name = "Area"
    bad("a fill without its name", "There is a light named Fill", "The fill light stands", "The fill light points", "The fill light is much", "The fill light is warm", "No other light")
    night()
    bpy.data.objects["Rim"].hide_render = True
    bad("a rim that does not render", "There is a light named Rim", "The rim light stands", "The rim light points", "The rim light is strong", silent='"Rim" is off in the render')
    return proofs


def prove_panels(lesson) -> str:
    """The Properties editor in the steps is what Blender has after them, with the lamp of the step clicked."""

    def clicked(name, scene):
        def build():
            scene()
            facts.click(bpy.data.objects[name])

        return build

    return panels.assert_panels(
        lesson,
        {
            "s5": STAGES["start"],
            "s8": clicked("Key", RENDERS["key_down"]),
            "s10": clicked("Key", STAGES["key_small"]),
            "s11": clicked("Key", STAGES["key"]),
            "s14": clicked("Fill", STAGES["fill"]),
            "s17": clicked("Rim", STAGES["lit"]),
            "s18": clicked("Key", RENDERS["key_warm"]),
            "s19": clicked("Fill", RENDERS["final"]),
        },
    )


def prove_facts():
    """The keys, menus and defaults that the text names."""
    keys = facts.Keys()
    proofs = [
        facts.expect("Shift + A", keys.on("Object Mode", "A", shift=True), ["VIEW3D_MT_add"]),
        facts.expect("Shift + T", keys.on("Object Mode", "T", shift=True), ["object.transform_axis_target"]),
        facts.expect("its name", bpy.ops.object.transform_axis_target.get_rna_type().name, "Look at Surface"),
        facts.expect("Numpad 0", keys.on("3D View", "NUMPAD_0"), ["view3d.view_camera"]),
        facts.expect("F12", keys.on("Screen", "F12"), ["render.render"]),
        facts.expect("Z", "VIEW3D_MT_shading_pie" in keys.on("3D View", "Z"), True),
        facts.expect("View > Cameras", "Active Camera" in facts.menu_rows("VIEW3D_MT_view_cameras"), True),
        facts.expect("Render menu", facts.menu_rows("TOPBAR_MT_render")[0], "Render Image"),
    ]
    kinds = [item.name for item in bpy.types.Light.bl_rna.properties["type"].enum_items]
    proofs.append(facts.expect("Add > Light", kinds, ["Point", "Sun", "Spot", "Area"]))
    bpy.ops.wm.read_factory_settings()
    background = bpy.context.scene.world.node_tree.nodes["Background"]
    proofs.append(facts.expect("a new file", sorted(obj.name for obj in bpy.context.scene.objects), ["Camera", "Cube", "Light"]))
    proofs.append(facts.expect("Strength of its world", background.inputs["Strength"].default_value, 1))
    with facts.in_viewport():  # a new camera is turned like the view, a new lamp is not
        bpy.ops.object.light_add(type="AREA")
    lamp = bpy.context.object
    found = tuple(lamp.location), tuple(lamp.rotation_euler), lamp.data.energy, lamp.data.size, lamp.data.temperature
    proofs.append(facts.expect("a new area light", found, ((0, 0, 0), (0, 0, 0), 10, 1, 6500)))
    return proofs


studio.write_lesson_files(
    LESSON_ID,
    starter,
    lambda path: studio.export_studio(path, STAGES, GROUPS, PAINTS),
    lambda lesson: [assert_text(lesson), prove_panels(lesson), *prove_checks(lesson), *prove_facts()],
    RENDERS,
)
