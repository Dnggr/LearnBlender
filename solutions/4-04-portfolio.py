"""Lights and renders the brazier of lesson 4-04 as the plan does, proves the checks and exports the shapes.

Run it with `node scripts/run-blender.mjs solutions/4-04-portfolio.py`, then `npm run sync`. The props are those that
`3-08-textured-props.py` finishes, with coals on top.
"""

import importlib.util
import math
import random
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import common  # noqa: E402
import facts  # noqa: E402
import panels  # noqa: E402
import studio  # noqa: E402

LESSON_ID = "4-04-portfolio"
SIZE, SHOWN = (1080, 1350), (720, 900)
NEW_SIZE, NEW_LENS = (1920, 1080), 50
SAMPLES = 128
PICTURE = 512
CRATE_PLACE, CRATE_TURN = (-1.1, 1.2), 25

PLACE, TURN, LENS, F_STOP = (2.2, -3.8, 2.2), (72, 0, 30), 85, 2
LAMPS = {
    "Key": ((-2, -2, 2.5), (55, 0, -45), 50, 1, 9000),
    "Fill": ((2.5, -2, 1.5), (75, 0, 50), 8, 2, 4000),
    "Rim": ((1.5, 2, 2.5), (55, 0, 145), 200, 0.5, 9000),
}
COALS, COALS_WIDE = 34, 0.3
LOOK = "AgX - Medium High Contrast"


def finished_props():
    """The brazier and the crate as lesson 3-08 leaves them, with small pictures."""
    spec = importlib.util.spec_from_file_location("textured_props", HERE / "3-08-textured-props.py")
    props = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(props)
    props.SIZE = PICTURE
    models = props.follow_steps(until="s10e")
    bpy.context.scene.render.engine = "BLENDER_EEVEE"  # the crate was baked with Cycles
    return models


def add_coals(brazier):
    """Lumps on the floor of the bowl, joined to the brazier. They glow in the cracks."""
    ember = bpy.data.materials["Embers"]
    tree = ember.node_tree
    shader = tree.nodes["Principled BSDF"]
    shader.inputs["Base Color"].default_value = common.linear_of("#1A1412")
    noise, ramp = tree.nodes.new("ShaderNodeTexNoise"), tree.nodes.new("ShaderNodeValToRGB")
    noise.inputs["Scale"].default_value = 9
    first, last = ramp.color_ramp.elements
    first.position, first.color = 0.48, (0, 0, 0, 1)
    last.position, last.color = 0.7, (1.0, 0.13, 0.01, 1)
    tree.links.new(noise.outputs["Fac"], ramp.inputs["Factor"])
    tree.links.new(ramp.outputs["Color"], shader.inputs["Emission Color"])
    shader.inputs["Emission Strength"].default_value = 9

    iron = brazier.material_slots[0].material
    floor = max(face.center.z for face in brazier.data.polygons if face.material_index == 1 and face.normal.z > 0.9)
    for face in brazier.data.polygons:
        if face.material_index == 1 and face.normal.z < 0.9:
            face.material_index = 0
    assert iron
    pick = random.Random(4)
    bm = bmesh.new()
    bm.from_mesh(brazier.data)
    for number in range(COALS):
        turn, away = number * 2.4, COALS_WIDE * math.sqrt((number + 0.5) / COALS)
        high = floor + 0.13 + 0.1 * (1 - (away / COALS_WIDE) ** 2)
        size = pick.uniform(0.06, 0.1)
        lump = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=size, matrix=Matrix.Translation((away * math.cos(turn), away * math.sin(turn), high)))
        for vert in lump["verts"]:
            vert.co += Vector([pick.uniform(-0.3, 0.3) * size for _ in range(3)])
        for face in {face for vert in lump["verts"] for face in vert.link_faces}:
            face.material_index = 1
    bm.to_mesh(brazier.data)
    bm.free()


def starter():
    common.reset_scene()
    brazier, crate = finished_props()
    add_coals(brazier)
    crate.location.x, crate.location.y = CRATE_PLACE
    crate.rotation_euler.z = math.radians(CRATE_TURN)
    for image in bpy.data.images:
        if image.has_data and not image.packed_file:
            image.pack()
    backdrop = studio.add_backdrop("#4A4C52")
    bpy.context.view_layer.update()
    return [brazier, crate, backdrop]


# Another picture of the same props, as an example for the exercise: an evening sun from the right, seen from lower down.
OWN = {
    "camera": ((-2.6, -3.7, 1.1), 85, 2.8),
    "Key": ((1.8, -2.4, 1.6), 160, 0.4, 2800),
    "Fill": ((-2.4, -2, 2), 20, 2, 10000),
    "Rim": ((0.6, 2.4, 2.6), 160, 0.5, 6500),
}


def add_lamp(name, location, rotation, power, size, temperature):
    lamp = studio.add_light(name, location, rotation, power, size)
    lamp.data.use_temperature, lamp.data.temperature = True, temperature
    return lamp


def scene(lamps=(), blur=False, look=False, camera=True, engine="CYCLES"):
    """The plan up to one of its stages."""
    starter()
    studio.set_world("#000000", 0)
    now = bpy.context.scene
    now.render.resolution_x, now.render.resolution_y = SIZE
    now.render.engine, now.cycles.samples, now.cycles.use_denoising = engine, SAMPLES, True
    if camera:
        focus_at_brazier(studio.add_camera(PLACE, TURN, LENS), F_STOP if blur else None)
    for name in lamps:
        add_lamp(name, *LAMPS[name])
    if look:
        now.view_settings.look = LOOK
    bpy.context.view_layer.update()


def lamp_placed(lamps, name):
    """A new lamp at its place, still with the power and the size that Blender gives it."""
    scene(lamps)
    location, rotation, *_later = LAMPS[name]
    studio.add_light(name, location, rotation, 10, 1)
    bpy.context.view_layer.update()


def camera_added(lens=NEW_LENS):
    """The camera at its place, still with the size of picture that a new file has, and at first with its lens."""
    scene(camera=False)
    now = bpy.context.scene
    now.render.resolution_x, now.render.resolution_y = NEW_SIZE
    studio.add_camera(PLACE, TURN, lens)
    bpy.context.view_layer.update()


def focus_at_brazier(camera, f_stop):
    if f_stop:
        camera.data.dof.use_dof = True
        camera.data.dof.focus_object = bpy.data.objects["Brazier"]
        camera.data.dof.aperture_fstop = f_stop


def finished():
    scene(LAMPS, blur=True, look=True)


def own():
    scene(camera=False)
    location, lens, f_stop = OWN["camera"]
    focus_at_brazier(studio.add_camera(location, studio.aim(location), lens), f_stop)
    for name in LAMPS:
        location, power, size, temperature = OWN[name]
        add_lamp(name, location, studio.aim(location), power, size, temperature)
    bpy.context.view_layer.update()


STAGES = {
    "start": lambda: scene(camera=False),
    "aimed": camera_added,
    "lens": lambda: camera_added(LENS),
    "camera": scene,
    "key": lambda: scene(["Key"]),
    "fill_aimed": lambda: lamp_placed(["Key"], "Fill"),
    "fill": lambda: scene(["Key", "Fill"]),
    "rim_aimed": lambda: lamp_placed(["Key", "Fill"], "Rim"),
    "lit": lambda: scene(LAMPS),
    "own": own,
}


def picture(make):
    def run():
        make()
        return {"engine": "CYCLES", "samples": SAMPLES, "size": SHOWN, "quality": 86}

    return run


RENDERS = {name: picture(make) for name, make in {
    "fire": scene,
    "key": STAGES["key"],
    "fill": STAGES["fill"],
    "rim": STAGES["lit"],
    "blur": lambda: scene(LAMPS, blur=True),
    "final": finished,
    "own": own,
}.items()}


def assert_text(lesson) -> str:
    text = " ".join(step["text"] for step in lesson["steps"])
    said, in_list = studio.said, studio.in_list
    said(text, f"Focal Length to {LENS} mm", LOOK.removeprefix("AgX - "), *(f"Add an area light and name it {name}." for name in LAMPS))
    studio.listed(lesson, "s3", in_list("Location", PLACE), in_list("Rotation", TURN))
    studio.listed(lesson, "s4b", in_list("Resolution", SIZE))
    studio.listed(lesson, "s5", "Render Engine: Cycles", f"Sampling > Render > Max Samples: {SAMPLES}")
    studio.listed(lesson, "s9", "Focus on Object: Brazier", f"Aperture > F-Stop: {F_STOP}")
    for key, (location, rotation, power, size, temperature) in zip(("s6", "s7", "s8"), LAMPS.values(), strict=True):
        studio.listed(lesson, key, in_list("Location", location), in_list("Rotation", rotation))
        studio.listed(lesson, f"{key}b", f"Power: {power} W", f"Size: {size:g} m", f"Temperature: tick it, then {temperature}")
    last, three = lesson["hints"][2], "{:g}, {:g} and {:g}".format
    said(last, f"Camera: Location {three(*OWN['camera'][0])}, then Rotation {three(*studio.aim(OWN['camera'][0]))}")
    for name in LAMPS:
        location, power, _size, temperature = OWN[name]
        said(last, f"{name}: Location {three(*location)}, Power {power} W", f"Temperature {temperature}")
    return "the plan and the last hint say every number of the camera and the lamps"


def prove_checks(lesson):
    proofs = studio.Proofs(lesson)
    good, bad = proofs.good, proofs.bad
    with studio.saved_with_picture(SIZE) as save:
        finished()
        save()
        good("the plan")
        own()
        save()
        good("another picture: an evening sun from the right")
        finished()
        save()
        bpy.data.objects["Fill"].data.color, bpy.data.objects["Key"].data.type = (1, 0.6, 0.3), "SPOT"
        bpy.data.objects["Key"].data.energy = 300
        good("with a spot light as key and a color for the fill")
        bpy.data.objects["Key"].data.type, bpy.data.objects["Key"].data.energy = "SUN", 3
        good("with a sun as key")

        scene(LAMPS)
        save()
        bad("no blur", "The brazier is sharp")
        scene(["Key", "Fill"], blur=True)
        save()
        bad("no rim light", "There is a light named Rim", "The rim light stands", "The rim light points")
        scene(LAMPS, blur=True, engine="BLENDER_EEVEE")
        save()
        bad("made with EEVEE", "The render engine", "Denoise")
        finished()
        bpy.data.objects["Fill"].data.energy = 60
        save()
        bad("a fill as strong as the key", "The fill light is weaker")
        finished()
        bpy.data.objects["Crate"].location = (1.1, -1.9, 0.9)
        save()
        bad("the crate in front of the brazier", "Nothing stands")
        finished()
        bpy.data.objects["Camera"].data.lens = 35
        save()
        bad("a wide lens from far away", "The lens is", "The whole brazier")
        finished()
        bpy.context.scene.render.resolution_percentage = 50
        save()
        bad("the size of a test", "The picture is 1080")
        finished()
        save(size=(540, 675))
        bad("only a test was saved", "The picture is saved")

        bpy.ops.wm.read_factory_settings(use_empty=True)
        starter()
        results = common.run_checks(bpy.context, lesson)
        proofs.append(f"the starter alone: {common.summarize(results)[0]} of {len(results)} checks pass")
        if common.summarize(results)[0] > 3:
            common.fail(f"{proofs[-1]} {[r['label'] for r in results if r['ok']]}")
    return proofs


def prove_panels(lesson) -> str:
    """The Properties editor in the steps is what Blender has after them, with the camera or the lamp of the step clicked."""

    def clicked(name, make):
        def build():
            make()
            facts.click(bpy.data.objects[name])

        return build

    def quick_test():
        finished()
        bpy.context.scene.render.resolution_percentage = 50

    return panels.assert_panels(
        lesson,
        {
            "s1b": STAGES["start"],
            "s4": clicked("Camera", STAGES["lens"]),
            "s4b": clicked("Camera", STAGES["camera"]),
            "s5": scene,
            "s6b": clicked("Key", STAGES["key"]),
            "s7b": clicked("Fill", STAGES["fill"]),
            "s8b": clicked("Rim", STAGES["lit"]),
            "s9": clicked("Camera", lambda: scene(LAMPS, blur=True)),
            "s10": finished,
            "s11": quick_test,
            "s12": finished,
        },
    )


def prove_facts():
    code = (facts.SCRIPTS / "startup/bl_ui/properties_render.py").read_text()
    output = (facts.SCRIPTS / "startup/bl_ui/properties_output.py").read_text()
    proofs = [
        facts.expect("Render tab: Color Management", 'bl_label = "Color Management"' in code, True),
        facts.expect("in it: Look", 'col.prop(view, "look")' in code, True),
        facts.expect("Output tab: %", 'col.prop(rd, "resolution_percentage", text="%")' in output, True),
    ]
    bpy.ops.wm.read_factory_settings()
    render = bpy.context.scene.render
    proofs.append(facts.expect("a new file: the size of the picture, and the lens", ((render.resolution_x, render.resolution_y), bpy.context.scene.camera.data.lens), (NEW_SIZE, NEW_LENS)))
    view = bpy.context.scene.view_settings
    proofs.append(facts.expect("a new file: View Transform and Look", (view.view_transform, view.look), ("AgX", "None")))
    # The glow is a material, so it needs no lamp, and the pictures of the props came along in the file.
    starter()
    proofs.append(facts.expect("the pictures are in the file", sorted((image.name, bool(image.packed_file)) for image in bpy.data.images if image.type == "IMAGE" and image.users), [("Brazier paint", True), ("Crate baked", True)]))
    return proofs


if __name__ == "__main__":
    studio.write_lesson_files(
        LESSON_ID,
        starter,
        lambda path: studio.export_studio(
            path,
            STAGES,
            {"key": "Key", "fill": "Fill", "rim": "Rim"},
            {"brazier": "#6E737B", "embers": "#FF5A1E", "crate": "#8A5A32", "camera": "#4A4D55", "key": "#7FA8E8", "fill": "#F2C078", "rim": "#7FA8E8"},
            extra={"crate": "Crate"},
            slots={"embers": 1},
        ),
        lambda lesson: [assert_text(lesson), prove_panels(lesson), *prove_checks(lesson), *prove_facts()],
        RENDERS,
        limits=(200_000, 110_000),
    )
