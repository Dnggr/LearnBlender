"""Renders the brazier of lesson 4-03 with both engines, proves the checks and exports the shapes.

Run it with `node scripts/run-blender.mjs solutions/4-03-eevee-cycles.py`, then `npm run sync`.
"""

import sys
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))

import common  # noqa: E402
import facts  # noqa: E402
import panels  # noqa: E402
import studio  # noqa: E402

LESSON_ID = "4-03-eevee-cycles"
SIDE, SHOP_SIDE = 1080, 1200
PLACE, TURN, LENS = (2, -3.6, 3), (60, 0, 29), 85.0
SAMPLES = 128
SHOP_POWER = 150
# The lamps of the starter are weak, so the glow of the embers shows.
WEAK = 0.25
GLOW = 14.0

PAINTS = {"brazier": "#8A8F98", "embers": "#FF5A1E", "camera": "#4A4D55", "key": "#F2C078", "fill": "#7FA8E8", "rim": "#F2F2F2"}


def starter():
    common.reset_scene()
    brazier = studio.add_brazier()
    shader = bpy.data.materials["Embers"].node_tree.nodes["Principled BSDF"]
    shader.inputs["Emission Color"].default_value = (1.0, 0.15, 0.02, 1.0)
    shader.inputs["Emission Strength"].default_value = GLOW
    lamps = studio.add_three_lamps()
    for lamp in lamps:
        lamp.data.energy *= WEAK
    made = [brazier, studio.add_backdrop(), studio.add_camera(PLACE, TURN, LENS), *lamps]
    bpy.context.view_layer.update()
    return made


def scene(engine="BLENDER_EEVEE", samples=64, denoise=True, raytracing=False, side=SIDE):
    starter()
    studio.set_world("#000000", 0)
    now = bpy.context.scene
    now.render.engine = engine
    now.render.resolution_x = now.render.resolution_y = side
    now.cycles.samples = samples if engine == "CYCLES" else now.cycles.samples
    now.cycles.use_denoising = denoise
    now.eevee.use_raytracing = raytracing


def shop():
    """The exercise as the last hint does it, without the saved files."""
    scene("CYCLES", SAMPLES, side=SHOP_SIDE)
    now = bpy.context.scene
    now.render.film_transparent = True
    bpy.data.objects["Backdrop"].hide_render = True
    bpy.data.objects["Key"].data.energy = SHOP_POWER


def picture(engine, samples, **more):
    def run():
        scene(engine, samples, **more)
        return {"engine": engine, "samples": samples, "size": (720, 720), "quality": 88}

    return run


def shop_picture():
    shop()
    return {"engine": "CYCLES", "samples": SAMPLES, "size": (720, 720), "quality": 88}


def no_background():
    scene("CYCLES", SAMPLES)
    bpy.context.scene.render.film_transparent = True
    bpy.data.objects["Backdrop"].hide_render = True
    return {"engine": "CYCLES", "samples": SAMPLES, "size": (720, 720), "quality": 88}


def glow():
    """Two bowls from near by: the embers of the left one have the Strength of a new material, those of the right one that of the starter."""
    scene()
    camera, one = bpy.data.objects["Camera"], bpy.data.objects["Brazier"]
    aside = camera.matrix_world.to_3x3().col[0] * 0.6
    dark = one.copy()
    dark.data = one.data.copy()
    dark.data.materials[2] = one.data.materials[2].copy()
    dark.data.materials[2].node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 0
    bpy.context.scene.collection.objects.link(dark)
    dark.location, one.location = one.location - aside, one.location + aside
    camera.data.lens, camera.data.shift_y = 72, 0.05
    return {"samples": 32, "size": (800, 400), "quality": 85}


RENDERS = {
    "glow": glow,
    "eevee": picture("BLENDER_EEVEE", 32),
    "noise": picture("CYCLES", 6, denoise=False),
    "samples": picture("CYCLES", SAMPLES, denoise=False),
    "cycles": picture("CYCLES", SAMPLES),
    "raytracing": picture("BLENDER_EEVEE", 32, raytracing=True),
    "transparent": no_background,
    "shop": shop_picture,
}


def assert_text(lesson) -> str:
    text = " ".join(step["text"] for step in lesson["steps"])
    studio.said(text, "set Strength to 0", f"Resolution X and Y to {SIDE}", f"Max Samples to {SAMPLES}", f"Here it is {GLOW:g}.")
    glowing = next(step for step in lesson["steps"] if step["id"] == "s2b")
    studio.said(glowing["render"]["label"], "Strength 0", f"Strength {GLOW:g}")
    frames = next(check for check in lesson["checks"] if check["rule"] == "camera_frames")
    studio.said(frames["hint"], f"Location to {PLACE[0]}, {PLACE[1]} and {PLACE[2]}", f"Rotation to {TURN[0]}, {TURN[1]} and {TURN[2]}", f"{LENS:g} mm")
    studio.said(lesson["hints"][2], f"Resolution X and Y to {SHOP_SIDE}", f"Max Samples to {SAMPLES}", f"Power of Key to {SHOP_POWER} W")
    return "the steps and the last hint say the size, the samples and the power"


def prove_checks(lesson):
    proofs = studio.Proofs(lesson)
    good, bad = proofs.good, proofs.bad
    with studio.saved_with_picture((SHOP_SIDE, SHOP_SIDE)) as save:

        def again():
            """The finished exercise with its files."""
            shop()
            save()

        again()
        good("the exercise as the last hint does it")
        bpy.context.scene.cycles.samples = 300
        good("with 300 samples")
        # The whole collection of the backdrop left out of the render, not the object.
        again()
        backdrop = bpy.data.objects["Backdrop"]
        backdrop.hide_render = False
        studio_part = bpy.data.collections.new("Studio")
        bpy.context.scene.collection.children.link(studio_part)
        bpy.context.scene.collection.objects.unlink(backdrop)
        studio_part.objects.link(backdrop)
        studio_part.hide_render = True
        good("with the backdrop in a collection that does not render")
        again()
        backdrop = bpy.data.objects["Backdrop"]
        backdrop.hide_render, backdrop.visible_camera = False, False
        good("with the backdrop out of sight of the camera only")
        bpy.data.objects.remove(backdrop)
        good("with the backdrop deleted")

        again()
        bpy.context.scene.render.engine = "BLENDER_EEVEE"
        bad("still EEVEE", "The render engine", "Denoise")
        again()
        bpy.context.scene.cycles.samples = 4096
        bad("the samples of a new file", "Max Samples")
        again()
        bpy.data.objects["Backdrop"].hide_render = False
        bad("the backdrop still renders", "The backdrop")
        again()
        bpy.context.scene.render.film_transparent = False
        bad("a black background", "The background")
        again()
        bpy.data.objects["Key"].data.energy *= WEAK
        bad("the weak lamps of the starter", "The key light")
        again()
        save((SIDE, SIDE))
        bad("a picture of the size of the steps", "The picture is saved")
        again()
        save(color="RGB")
        bad("a picture saved without transparency", "The picture is saved")
        again()
        save(picture=False)
        bad("no picture saved", "The picture is saved")
        bpy.ops.wm.read_factory_settings(use_empty=True)
        starter()
        results = common.run_checks(bpy.context, lesson)
        proofs.append(f"the starter alone: {common.summarize(results)[0]} of {len(results)} checks pass")
        if common.summarize(results)[0] > 3:
            common.fail(f"{proofs[-1]} {[r['label'] for r in results if r['ok']]}")
    return proofs


def prove_panels(lesson) -> str:
    """The Properties editor in the steps is what Blender has after them."""

    def on_card():
        scene("CYCLES", SAMPLES)
        bpy.context.scene.cycles.device = "GPU"

    def embers_open():
        scene()
        brazier = bpy.data.objects["Brazier"]
        facts.click(brazier)
        brazier.active_material_index = brazier.material_slots.find("Embers")

    def backdrop_hidden():
        scene("CYCLES", SAMPLES)
        backdrop = bpy.data.objects["Backdrop"]
        facts.click(backdrop)
        backdrop.hide_render = True

    return panels.assert_panels(
        lesson,
        {
            "s1b": scene,
            "s2": scene,
            "s2b": embers_open,
            "s4": scene,
            "s5": lambda: scene("CYCLES"),
            "s6": lambda: scene("CYCLES", SAMPLES),
            "s7": lambda: scene("CYCLES", SAMPLES),
            "s9c": on_card,
            "s10": lambda: scene(raytracing=True),
            "s11": lambda: scene("CYCLES", SAMPLES),
            "s12": backdrop_hidden,
            "s13": no_background,
        },
    )


def prove_facts():
    keys = facts.Keys()
    ui = facts.SCRIPTS / "startup/bl_ui"
    render, cycles, object_tab, image, prefs, devices = (
        path.read_text()
        for path in (
            ui / "properties_render.py",
            facts.SCRIPTS / "addons_core/cycles/ui.py",
            ui / "properties_object.py",
            ui / "space_image.py",
            ui / "space_userpref.py",
            facts.SCRIPTS / "addons_core/cycles/properties.py",
        )
    )
    proofs = [
        facts.expect(what, piece in code, True)
        for what, piece, code in (
            ("Render tab: Render Engine", 'layout.prop(rd, "engine", text="Render Engine")', render),
            ("Render tab: Raytracing", 'self.layout.prop(props, "use_raytracing", text="")', render),
            ("Cycles: Max Samples", 'col.prop(cscene, "samples", text="Max Samples")', cycles),
            ("Cycles: Denoise", 'self.layout.prop(context.scene.cycles, "use_denoising", text="")', cycles),
            ("Cycles: Device", 'col.prop(cscene, "device")', cycles),
            ("Cycles: Film > Transparent", 'bl_label = "Transparent"\n    bl_parent_id = "CYCLES_RENDER_PT_film"', cycles),
            ("Object tab: Visibility > Renders", 'col.prop(ob, "hide_render", text="Renders"', object_tab),
            ("the render window: Image > Save As", 'layout.operator("image.save_as", text="Save As...")', image),
            ("Preferences: Cycles Render Devices", 'bl_label = "Cycles Render Devices"', prefs),
            *((f"Cycles Render Devices: {kind}", f'"{kind}", n_("', devices) for kind in ("None", "OptiX", "HIP", "oneAPI", "Metal")),
        )
    ]
    proofs.append(facts.expect("Esc closes the window with the render", "render.view_cancel" in keys.on("Screen", "ESC"), True))
    proofs.append(facts.expect("Shift + Alt + S over the render", keys.on("Image Generic", "S", shift=True, alt=True), ["image.save_as"]))
    proofs.append(facts.expect("F12", keys.on("Screen", "F12"), ["render.render"]))
    bpy.ops.wm.read_factory_settings()
    now = bpy.context.scene
    proofs.append(facts.expect("a new file: Denoise", now.cycles.use_denoising, True))
    proofs.append(facts.expect("a new file: Max Samples and Noise Threshold", (now.cycles.samples, now.cycles.use_adaptive_sampling), (4096, True)))
    now.cycles.samples = SAMPLES
    proofs.append(facts.expect("Max Samples of the viewport stays", now.cycles.preview_samples, 1024))
    proofs.append(facts.expect("a new file: Raytracing of EEVEE", now.eevee.use_raytracing, False))
    proofs.append(facts.expect("a new file: engine and format", (now.render.engine, now.render.image_settings.file_format, now.render.image_settings.color_mode), ("BLENDER_EEVEE", "PNG", "RGBA")))
    return proofs


studio.write_lesson_files(
    LESSON_ID,
    starter,
    lambda path: studio.export_studio(path, {"start": scene}, {"key": "Key", "fill": "Fill", "rim": "Rim"}, PAINTS, slots={"embers": 2}),
    lambda lesson: [assert_text(lesson), prove_panels(lesson), *prove_checks(lesson), *prove_facts()],
    RENDERS,
    limits=(80_000, 110_000),
)
