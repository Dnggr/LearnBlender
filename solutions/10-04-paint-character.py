"""Paints the fighter of lesson 10-04, proves the checks and writes the shapes.

The steps paint the body and leave the head in its flat colors. The exercise does the face and the hair. The strokes are in
solutions/painted_fighter.py, and solutions/brushing.py puts them on the picture as Blender's brushes do.

Run it with `node scripts/run-blender.mjs solutions/10-04-paint-character.py`, then `npm run sync`.
"""

import json
import os
import shutil
import sys
import tempfile
from math import radians
from pathlib import Path

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

import common  # noqa: E402
import facts  # noqa: E402
import painted_fighter as paint  # noqa: E402
import panels  # noqa: E402
import rigging  # noqa: E402
import studio  # noqa: E402
import unwrapping  # noqa: E402
from brushing import runs_of  # noqa: E402

LESSON_ID = "10-04-paint-character"
ASSETS = common.repo_root() / "lessons" / "assets" / LESSON_ID
STARTER = {"id": LESSON_ID, "starter": "starter.blend"}
SIZE = 2048
# The pixels of the pictures on the site.
SMALL = 512
FINISH = {"metallic": 0, "roughness": 0.8}
# Which strokes lead to which shape, in the order of the steps.
STAGES = {
    "shirt_dark": [paint.shirt_dark],
    "shirt_light": [paint.shirt_light],
    "shirt_folds": [paint.shirt_folds],
    "trousers_dark": [paint.trousers_dark],
    "trousers_done": [paint.trousers_light, paint.trousers_folds],
    "belt": [paint.belt, paint.gold],
    "arms": [paint.arms],
    "leather": [paint.soles, paint.worn],
    "body": [paint.flame, paint.buckle],
    "done": [lambda brush, _parts: paint.head(brush)],
}
# The step after which the fighter looks like this. The exercise does the last one.
SHAPE_AFTER = {
    "s5": "red", "s11": "trousers", "s12": "base", "s15": "shirt_dark", "s16": "shirt_light", "s17": "shirt_folds",
    "s18": "trousers_dark", "s19": "trousers_done", "s20": "belt", "s21": "arms", "s22": "leather", "s23": "body",
}  # fmt: skip


def make_starter():
    common.reset_scene()
    obj = rigging.add_body()
    unwrapping.body_steps(obj)
    unwrapping.finish(obj)
    return [obj]


def load():
    facts.load_starter(STARTER)
    return bpy.data.objects["Fighter"]


_BRUSHES = {}


def brushes() -> dict:
    """The picture after each stage, painted once: a brush by the name of the shape."""
    if not _BRUSHES:
        obj = load()
        parts = paint.parts_of(obj)
        brush = paint.start(obj, SIZE)
        paint.base(brush, parts)
        _BRUSHES["base"] = brush.copy()
        for shape, strokes in STAGES.items():
            for stroke in strokes:
                stroke(brush, parts)
            _BRUSHES[shape] = brush.copy()
    return _BRUSHES


def export(path):
    obj = load()
    groups, bare = rigging.color_groups(obj)
    colors = {"trousers": paint.TROUSERS, "leather": paint.LEATHER, "skin": paint.SKIN, "fire": paint.FIRE, "eyes": paint.EYES, "shirt": paint.SHIRT}
    red = {name: {"color": paint.SHIRT, **FINISH} for name in groups}
    paints = {"bare": bare, "red": red, "trousers": red | {"trousers": {"color": paint.TROUSERS, **FINISH}}, "base": {name: {"color": colors[name], **FINISH} for name in groups}}
    images, before = {}, None
    for number, shape in enumerate(STAGES, 1):
        # build.json sorts them by name, and each must come after the one it lies over.
        called = f"paint{number:02}"
        images[called], small = runs_of(brushes()[shape].finish(), SMALL, before)
        before = called, small
        paints[shape] = {name: {"image": called, "uv": "map", **FINISH} for name in groups}
    obj = load()
    common.export_build(path, obj.data, dict.fromkeys(paints, [tuple(vertex.co) for vertex in obj.data.vertices]), groups, paints=paints, images=images, uvs={"map": common.uvs_of(obj.data)})


# The steps, with the operators behind the buttons.


def select_part(obj, name):
    """Tab, Alt + A, a click on the material, Select and Tab. Returns the faces that take paint then."""
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_mode(type="FACE")
    bpy.ops.mesh.select_all(action="DESELECT")
    obj.active_material_index = next(number for number, slot in enumerate(obj.material_slots) if slot.material.name == name)
    bpy.ops.object.material_slot_select()
    bpy.ops.object.mode_set(mode="TEXTURE_PAINT")
    return {face.index for face in obj.data.polygons if face.select}


def new_picture(size=SIZE, color=paint.SHIRT):
    """New, with Single Image as the mode of Texture Slots."""
    settings = bpy.context.scene.tool_settings.image_paint
    settings.mode = "IMAGE"
    before = set(bpy.data.images)
    bpy.ops.image.new(name="Fighter paint", width=size, height=size, color=(*(int(color[at : at + 2], 16) / 255 for at in (1, 3, 5)), 1))
    settings.canvas = next(image for image in bpy.data.images if image not in before)
    return settings.canvas


def one_material(obj, image, keep=1):
    """The minus beside the list until one material is left, and an Image Texture with the picture for its Base Color."""
    while len(obj.material_slots) > keep:
        with bpy.context.temp_override(object=obj):
            bpy.ops.object.material_slot_remove()
    for slot in obj.material_slots:
        tree = slot.material.node_tree
        node = tree.nodes.new("ShaderNodeTexImage")
        node.image = image
        tree.links.new(node.outputs["Color"], tree.nodes["Principled BSDF"].inputs["Base Color"])
    obj.active_material.name = "Fighter"


def put(image, pixels):
    values = np.ones((len(pixels), len(pixels), 4), dtype=np.float32)
    values[:, :, :3] = pixels / 255
    image.pixels.foreach_set(values.ravel())
    image.update()


class Work:
    """The folder of the learner: the Blender file and the picture in it."""

    def __init__(self):
        self.folder = Path(tempfile.mkdtemp(prefix="blearn-"))

    def fighter(self, pixels=None, shape="done", materials=1, file="Fighter paint.png", save=True, blend=True, size=SIZE):
        """The fighter as it is after the exercise, or what the arguments make of it."""
        for old in self.folder.rglob("*.*"):
            old.unlink()
        obj = load()
        if blend:
            bpy.ops.wm.save_as_mainfile(filepath=str(self.folder / "fighter.blend"))
        image = new_picture(size)
        if file:
            place = self.folder / file
            place.parent.mkdir(exist_ok=True, parents=True)
            image.filepath_raw, image.file_format = str(place), "PNG"
            image.save()
        if pixels is None:
            pixels = brushes()[shape].finish()
        put(image, pixels[:: SIZE // size, :: SIZE // size])
        if save and file:
            image.save()
        elif save:
            image.pack()
        one_material(obj, image, materials)
        return obj, image


def prove_steps(lesson):
    build = json.loads((ASSETS / "build.json").read_text())
    now = "bare"
    for step in lesson["steps"]:
        now = SHAPE_AFTER.get(step["id"], now)
        if step["model"] != now:
            common.fail(f"step {step['id']} shows {step['model']}, and the fighter is at {now}")
    panel = panels.Follow(lesson)
    obj = load()
    parts = paint.parts_of(obj)
    facts.click(obj)
    bpy.ops.object.mode_set(mode="TEXTURE_PAINT")
    image = new_picture()
    if (common.pixels_of(image) != paint.start(obj, SIZE).finish()).any():
        common.fail("the new picture has another color than the one typed")
    for name in ("Trousers", "Leather", "Skin", "Fire", "Eyes", "Shirt"):
        found = select_part(obj, name)
        if found != parts[name]:
            common.fail(f"{name} selects {len(found)} faces, and the strokes know {len(parts[name])}")
        if name == "Trousers":
            bpy.ops.object.mode_set(mode="EDIT")
            panel.seen("s9")
            bpy.ops.object.mode_set(mode="TEXTURE_PAINT")
    bpy.ops.object.mode_set(mode="OBJECT")
    put(image, brushes()["done"].finish())
    one_material(obj, image)
    if len(obj.material_slots) != 1 or {face.material_index for face in obj.data.polygons} != {0}:
        common.fail("the minus leaves faces without the one material")
    real = common.paint_of(obj.active_material, obj, image=f"paint{len(STAGES):02}", uv="map")
    if real != build["paints"]["done"]["shirt"]:
        common.fail(f"the material of the fighter is {real}, and the site shows {build['paints']['done']['shirt']}")
    count = common.assert_shape_matches(build, "done", obj.data)
    return [f"steps {', '.join(SHAPE_AFTER)} show the fighter as it looks then", f"shape done equals Blender's: {count} faces", panel.done()]


def prove_checks(lesson):
    proofs = studio.Proofs(lesson)
    good, bad = proofs.good, proofs.bad
    one, bare, body, head, saved = "One material", "Paint covers", "The body has", "Face and hair", "The picture is saved"
    work = Work()
    fighter = work.fighter
    at = brushes()

    def with_head(*strokes, start="body"):
        brush = at[start].copy()
        for stroke in strokes:
            stroke(brush)
        return brush.finish()

    known = next(check["places"] for check in lesson["checks"] if check["rule"] == "corners_in_place")
    far = max(abs(vertex.co.x) for vertex in load().data.vertices)
    if abs(max(place[0] for place in known) - far) > 0.001:
        common.fail("the check knows another fighter")
    try:
        obj, _image = fighter()
        good("the head as in the last hint")
        for mode in ("TEXTURE_PAINT", "EDIT"):
            facts.click(obj)
            bpy.ops.object.mode_set(mode=mode)
            good(f"still in {mode}")
        fighter(size=1024)
        good("a picture of 1024 by 1024")
        fighter(file="textures/skin.png")
        good("the picture in a folder beside the Blender file")
        fighter(with_head(paint.eyes, simple_hair))
        good("only eyes, brows and mouth, and four wide strokes for the hair")
        fighter(with_head(paint.eyes, simple_hair, helmet))
        good("with a band round the head")
        fighter(blue_one(at["done"].finish()))
        good("a second color scheme: blue and gray")
        fighter(at["done"].finish() // 3 * 2)
        good("a dark one, a third darker")
        fighter(at["done"].finish() // 2)
        good("a gloomy one, half as bright")
        obj, _image = fighter()
        obj.location, obj.rotation_euler, obj.scale = (3, 1, 0), (0, 0, 1), (2, 2, 2)
        good("the fighter moved, turned and made larger as a whole")

        load()
        # Without a picture only the check of the material gives advice. AdviceTests proves that it does.
        bad("the starter as it is", one, bare, body, head, saved, silent="There is no texture node")
        fighter(shape="body")
        bad("the steps, and the head not painted", head)
        fighter(shape="base")
        bad("only the flat colors", body, head)
        fighter(at["base"].finish() // 2)
        bad("only flat colors, half as bright", body, head)
        fighter(with_head(paint.head, start="base"))
        bad("only the head painted", body)
        fighter(with_head(paint.eyes))
        bad("a face, and flat hair", head)
        fighter(with_head(paint.hair_tones))
        bad("hair, and no face", head)
        fighter(with_head(lambda brush: brush.stroke("front", [(0.048, 1.632)], 0.003, paint.LEATHER_DARK, soft=False), paint.hair_tones))
        bad("pupils as small as a pinhead", head)
        fighter(materials=2)
        bad("two materials left", one)
        fighter(materials=6)
        bad("all six materials left, each with the picture", one)
        obj, _image = fighter()
        tree = obj.active_material.node_tree
        tree.links.remove(tree.nodes["Principled BSDF"].inputs["Base Color"].links[0])
        bad("the picture not wired to Base Color", one, bare, body, head, saved, silent='"Image Texture" is in the material, but no wire')
        fighter(file=None)
        bad("the picture packed into the Blender file", saved)
        fighter(save=False)
        bad("new paint that is not saved", saved)
        fighter(blend=False)
        bad("the Blender file never saved", saved)
        _obj, image = fighter()
        os.unlink(bpy.path.abspath(image.filepath))
        bad("the file of the picture deleted", saved)
        elsewhere = Path(tempfile.mkdtemp(prefix="blearn-"))
        try:
            fighter(file=str(elsewhere / "paint.png"))
            bad("the picture in another folder", saved)
        finally:
            shutil.rmtree(elsewhere)
        pixels = at["done"].finish().copy()
        started_black(pixels)
        _obj, image = fighter(pixels)
        image.generated_color = (0, 0, 0, 1)
        bad("the picture began in black, and the back of the shirt was forgotten", bare)
        obj, _image = fighter()
        change = obj.data.uv_layers.active.data
        for loop in change:
            loop.uv.x += 0.5
        bad("the map moved after painting", "It still has", *moved_fails(lesson))
        obj, _image = fighter()
        unwrapping.edit(obj)
        select_and_delete(obj)
        bad("the gloves deleted", "It is still", body)
    finally:
        shutil.rmtree(work.folder)
    return proofs


def simple_hair(brush):
    brush.stroke("front", [(0.05, 1.7), (0.04, 1.85)], 0.03, paint.FIRE_DARK)
    brush.stroke("front", [(0, 1.7), (0, 1.9)], 0.02, paint.FIRE_LIGHT)


def helmet(brush):
    for view in paint.ROUND:
        brush.stroke(view, [(-0.15, 1.7), (0.15, 1.7)], 0.02, "#30A0A0", soft=False)


def blue_one(pixels):
    """Every color turned: red clothes get blue."""
    return pixels[:, :, ::-1]


def started_black(pixels):
    """The back of the shirt has no paint."""
    brush = brushes()["done"]
    back = [face.index for face in load().data.polygons if face.center.y > 0.05 and 0.93 < face.center.z < 1.46 and abs(face.center.x) < 0.2]
    pixels[np.isin(brush.face, back)] = 0


def moved_fails(lesson) -> list:
    """What else changes when the map has moved. The picture goes on outside the square, so some parts may still show several tones."""
    labels = {"one flat color": "The body has", "tones": "Face and hair"}
    results = [result["label"] for result in common.run_checks(bpy.context, lesson) if not result["ok"]]
    return [start for start in labels.values() if any(label.startswith(start) for label in results)]


def select_and_delete(obj):
    mesh = unwrapping.open_bmesh(obj)
    for face in mesh.faces:
        face.select_set(abs(face.calc_center_median().x) > 0.58)
    bpy.ops.mesh.delete(type="FACE")
    bpy.ops.object.mode_set(mode="OBJECT")


def prove_facts(lesson):
    keys, expect = facts.Keys(), facts.expect
    said = {step["id"]: step["text"] for step in lesson["steps"]}
    for step, *words in (
        ("s5", "A33324", "2048"), ("s11", paint.TROUSERS[1:]), ("s12", *(color[1:] for color in (paint.LEATHER, paint.SKIN, paint.FIRE, paint.EYES))), ("s15", paint.SHIRT_DARK[1:]),
        ("s16", paint.SHIRT_LIGHT[1:]), ("s18", paint.TROUSERS_DARK[1:]), ("s19", paint.TROUSERS_LIGHT[1:], paint.TROUSERS_DARK[1:]), ("s20", paint.LEATHER_DARK[1:], paint.GOLD[1:]),
        ("s21", paint.SKIN_DARK[1:], paint.CLOTH[1:]), ("s22", paint.LEATHER_DARK[1:], paint.LEATHER_LIGHT[1:]), ("s23", paint.GOLD[1:], paint.LEATHER_DARK[1:]),
    ):  # fmt: skip
        studio.said(said[step], *words)
    studio.said(lesson["hints"][2], *(color[1:] for color in (paint.LEATHER_DARK, paint.FIRE_DARK, paint.FIRE_LIGHT, paint.SKIN_DARK)))
    return [
        facts.opens_with_starter(lesson),
        common.assert_select_modes(lesson),
        expect("the workspace Texture Paint", facts.workspace("Texture Paint"), ("TEXTURE_PAINT", "SOLID", "TEXTURE")),
        expect("the views", [keys.on("3D View", "NUMPAD_1", ctrl=True), keys.on("3D View", "NUMPAD_3"), keys.on("3D View", "NUMPAD_1")], [["view3d.view_axis"]] * 3),
    ]


def portrait():
    """Two fighters in one picture: from the front and from the back."""
    obj = load()
    image = bpy.data.images.new("Fighter paint", SIZE, SIZE)
    put(image, brushes()["done"].finish())
    image.pack()
    one_material(obj, image)
    obj.location, obj.rotation_euler = (-0.82, 0, 0), (0, 0, radians(-22))
    twin = obj.copy()
    twin.location, twin.rotation_euler = (0.82, 0.2, 0), (0, 0, radians(158))
    bpy.context.scene.collection.objects.link(twin)
    studio.add_backdrop("#A9B4C2")
    studio.set_world("#C9D6EA", 0.75)
    studio.add_camera((0, -7, 1.25), (87.5, 0, 0), 76)
    studio.add_light("Sun", (0, 0, 4), (48, 0, -32), 2.4, 0.2, "#FFF1DC", "SUN")
    bpy.context.scene.view_settings.view_transform = "Standard"
    return {"engine": "CYCLES", "samples": 48}


def main():
    studio.write_lesson_files(LESSON_ID, make_starter, export, lambda lesson: [*prove_steps(lesson), *prove_checks(lesson), *prove_facts(lesson)], {"final": portrait}, limits=(400_000, 60_000), near=0.03)


if __name__ == "__main__":
    main()
