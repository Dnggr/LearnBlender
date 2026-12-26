"""Bakes the brazier and the crate of lesson 10-05 into pictures for Unity as the steps do, and proves the checks with them.

The bakes are real, with the same nodes, button and settings as in the lesson.

Run it with `node scripts/run-blender.mjs solutions/10-05-materials-in-unity.py`, then `npm run sync`.
"""

import contextlib
import io
import shutil
import sys
import tempfile
from pathlib import Path

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

import common  # noqa: E402
import facts  # noqa: E402
import looks  # noqa: E402
import panels  # noqa: E402
import shipping  # noqa: E402
import studio  # noqa: E402

LESSON_ID = "10-05-materials-in-unity"
SIZE, SMALL = 1024, 512  # the pictures of the lesson, and those of the proofs that need no more
EXPORT = {"use_selection": True, **shipping.PROP}
STATE = {}  # the pixels of the brazier's pictures, once they are baked


def starter():
    common.reset_scene()
    return looks.models()


# --- What the steps do --------------------------------------------------------------------------------------------------


def node_of(obj, kind: str):
    """The node of this kind in the material, or None."""
    return next((node for node in obj.active_material.node_tree.nodes if node.bl_idname == kind), None)


def add_node(obj, kind: str):
    tree = obj.active_material.node_tree
    node = tree.nodes.new(kind)
    tree.nodes.active = node
    return node


def new_image(obj, name: str, size=SIZE, deep=False, data=False):
    """New on the Image Texture node, with the tick at 32-bit Float and Non-Color where the step says so."""
    node = node_of(obj, "ShaderNodeTexImage") or add_node(obj, "ShaderNodeTexImage")
    before = set(bpy.data.images)
    bpy.ops.image.new(name=name, width=size, height=size, float=deep)
    node.image = next(image for image in bpy.data.images if image not in before)
    if data:
        node.image.colorspace_settings.name = "Non-Color"
    obj.active_material.node_tree.nodes.active = node
    return node.image


def wire(obj, sender: str, output: str, receiver: str, socket):
    """Drags a wire. A drag makes the node that it starts at the active one."""
    tree = obj.active_material.node_tree
    one, other = node_of(obj, sender), node_of(obj, receiver)
    tree.links.new(one.outputs[output], other.inputs[socket])
    tree.nodes.active = one


def show(obj, output: str):
    """An output of the group into Surface."""
    wire(obj, "ShaderNodeGroup", output, "ShaderNodeOutputMaterial", "Surface")


def show_metal(obj, metallic="Metallic", roughness="Roughness", swapped=False):
    """The four wires round Mix Shader."""
    for kind in ("ShaderNodeMixShader", "ShaderNodeBsdfTransparent"):
        if not node_of(obj, kind):
            add_node(obj, kind)
    wire(obj, "ShaderNodeGroup", metallic, "ShaderNodeMixShader", 2 if swapped else 1)
    wire(obj, "ShaderNodeBsdfTransparent", "BSDF", "ShaderNodeMixShader", 1 if swapped else 2)
    wire(obj, "ShaderNodeMixShader", "Shader", "ShaderNodeOutputMaterial", "Surface")
    wire(obj, "ShaderNodeGroup", roughness, "ShaderNodeMixShader", 0)


def show_model(obj):
    wire(obj, "ShaderNodeBsdfPrincipled", "BSDF", "ShaderNodeOutputMaterial", "Surface")


def set_bake():
    scene = bpy.context.scene
    scene.render.engine, scene.cycles.samples = "CYCLES", 16


def press_bake(obj, kind="COMBINED"):
    """A click on the title of the Image Texture node, and then on Bake."""
    obj.active_material.node_tree.nodes.active = node_of(obj, "ShaderNodeTexImage")
    facts.click(obj)
    bpy.context.scene.cycles.bake_type = kind
    if bpy.ops.object.bake(type=kind) != {"FINISHED"}:
        common.fail(f"{obj.name} was not baked with {kind}")
    return node_of(obj, "ShaderNodeTexImage").image


def numbers_of(image) -> np.ndarray:
    """All numbers of a picture as Blender would write them into a .png: rows from the bottom up, with red, green, blue and alpha."""
    values = np.empty(image.size[0] * image.size[1] * 4, dtype=np.float32)
    image.pixels.foreach_get(values)
    values = values.reshape(image.size[1], image.size[0], 4)
    if image.is_float:  # Blender keeps these colors multiplied by alpha, and takes that back in the file
        values[:, :, :3] /= np.maximum(values[:, :, 3:], 1e-6)
    return values


def save_as(image, file: Path):
    """Image > Save As with File Format at PNG. It writes a picture with 32-bit Float with 16 bits for each number, as the window does."""
    window = bpy.context.window_manager.windows[0]
    area = window.screen.areas[0]
    old, area.type = area.type, "IMAGE_EDITOR"
    area.spaces.active.image = image
    with bpy.context.temp_override(window=window, area=area, region=next(part for part in area.regions if part.type == "WINDOW")):
        bpy.ops.image.save_as(filepath=str(file), copy=True)
    area.type = old


# --- What the viewer draws ----------------------------------------------------------------------------------------------


def baked(obj, name: str) -> dict:
    """The pictures of a model, by the last word of their names."""
    set_bake()
    made = {}
    for word, turn, settings, kind in (
        ("color", lambda: show(obj, "Color"), {}, "COMBINED"),
        ("glow", lambda: show(obj, "Glow"), {}, "COMBINED"),
        ("metal", lambda: show_metal(obj), {"deep": True, "data": True}, "COMBINED"),
        ("normal", lambda: show_model(obj), {"data": True}, "NORMAL"),
    ):
        if word == "glow" and name == "crate":
            continue
        turn()
        new_image(obj, f"{name}_{word}", **settings)
        made[word] = numbers_of(press_bake(obj, kind))
    return made


def all_pictures() -> dict:
    if not STATE:
        brazier, crate = starter()
        STATE.update(brazier=baked(brazier, "brazier"), crate=baked(crate, "crate"))
    return STATE


def solid(numbers, back=0.0) -> np.ndarray:
    """The colors of a picture as bytes. What no face uses gets a plain gray and does not eat space in the file."""
    colors = np.where(numbers[:, :, 3:] > 0.02, np.clip(numbers[:, :, :3], 0, 1), back)
    return np.rint(colors * 255).astype(np.uint8)


def export(path):
    made = all_pictures()
    brazier, crate = starter()
    bpy.context.view_layer.update()
    small = {"crate": solid(made["crate"]["color"]), **{word: solid(made["brazier"][word]) for word in ("glow", "metal")}}
    corners = {"crate": (0, 0), "glow": (0, 0.5), "metal": (0.5, 0.5)}
    # Three pictures in one, each in its corner, because every picture of a build has the same size.
    sheet_of = np.zeros((SIZE, SIZE, 3))
    for name, (left, low) in corners.items():
        rows, columns = int(low * SIZE), int(left * SIZE)
        sheet_of[rows : rows + SIZE // 2, columns : columns + SIZE // 2] = small[name].reshape(SIZE // 2, 2, SIZE // 2, 2, 3).mean(axis=(1, 3))
    pictures = {
        # With the glow in the bowl, which the site can't draw as light.
        "look": solid(np.maximum(made["brazier"]["color"], made["brazier"]["glow"])),
        # In steps of 15, so that the list of its colors is short.
        "small": (np.rint(sheet_of.reshape(128, 8, 128, 8, 3).mean(axis=(1, 3)) / 15) * 15).astype(np.uint8),
    }

    def corner(obj, name):
        return [[(round(x / 2 + corners[name][0], 3), round(y / 2 + corners[name][1], 3)) for x, y in face] for face in common.uvs_of(obj.data)]

    first, second = ([obj.matrix_world @ vert.co for vert in obj.data.vertices] for obj in (brazier, crate))
    faces = [list(face.vertices) for face in brazier.data.polygons]
    groups = {"brazier": list(range(len(faces)))}
    faces += [[len(first) + vertex for vertex in face.vertices] for face in crate.data.polygons]
    groups["crate"] = list(range(len(groups["brazier"]), len(faces)))
    mesh = bpy.data.meshes.new("Models")
    mesh.from_pydata([tuple(at) for at in (*first, *second)], [], faces)
    nowhere = [(0.0, 0.0, 0.0)]
    both, plain = [*first, *second], {"metallic": 0, "roughness": 1}
    shapes = dict.fromkeys(("look", "color", "glow", "metal"), both)
    shapes["unity"] = [*first, *nowhere * len(second)]
    shapes["own"] = [*nowhere * len(first), *(vert.co for vert in crate.data.vertices)]
    wood = {"metallic": 0, "roughness": 0.7, "image": "small", "uv": "look"}
    paints = {name: {"brazier": {**plain, "image": "small", "uv": name}, "crate": wood} for name in ("glow", "metal")}
    # The plain color, without shine.
    paints["color"] = {"brazier": {**plain, "image": "look", "uv": "look"}, "crate": wood}
    for name in ("look", "unity", "own"):
        paints[name] = {"brazier": {"metallic": 0.2, "roughness": 0.5, "image": "look", "uv": "look"}, "crate": wood}
    common.export_build(
        path, mesh, shapes, groups, objects=list(groups), paints=paints, apart=["own"],
        images={name: common.picture_of(pixels, 128) for name, pixels in pictures.items()},
        uvs={
            "look": [*([(round(x, 3), round(y, 3)) for x, y in face] for face in common.uvs_of(brazier.data)), *corner(crate, "crate")],
            # The crate always lies on the first map.
            **{name: [*corner(brazier, name), *([(0, 0)] * len(face.vertices) for face in crate.data.polygons)] for name in ("glow", "metal")},
        },
    )


# --- The checks ---------------------------------------------------------------------------------------------------------

COLOR, METAL, NORMAL, BESIDE, ONLY, SAME, SCALE, STRAIGHT = (
    "crate_color.png has", "crate_metal.png has", "crate_normal.png is", "crate.fbx is", "Only the crate", "The file is up", "In the file its scale", "In the file it is not turned",
)


@contextlib.contextmanager
def folder():
    """Gives a function that puts the pictures and the .fbx beside the saved file. A picture is a function, a file or None."""
    place = Path(tempfile.mkdtemp(prefix="blearn-"))

    def put(pictures: dict, fbx="crate.fbx", only=("Crate",), settings=shipping.PROP):
        for old in [*place.glob("*.png"), *place.glob("*.fbx")]:
            old.unlink()
        for name, file in pictures.items():
            if file:
                shutil.copy(file, place / f"{name}.png")
        bpy.ops.wm.save_as_mainfile(filepath=str(place / "work.blend"))
        for obj in bpy.context.scene.objects:
            obj.select_set(obj.name in only)
        if fbx:
            with contextlib.redirect_stdout(io.StringIO()):
                bpy.ops.export_scene.fbx(filepath=str(place / fbx), use_selection=True, **settings)

    try:
        yield put
    finally:
        shutil.rmtree(place)


def prove_checks(lesson):
    proofs = studio.Proofs(lesson)
    store = Path(tempfile.mkdtemp(prefix="blearn-"))
    _brazier, crate = starter()
    set_bake()

    def picture(name, turn, kind="COMBINED", image=None, obj=crate) -> Path:
        """Bakes a picture and saves it with its name in the store."""
        turn()
        made = press_bake_into(obj, name, kind, **(image or {}))
        save_as(made, store / f"{name}.png")
        return store / f"{name}.png"

    def press_bake_into(obj, name, kind, **settings):
        new_image(obj, name, **{"size": SMALL, **settings})
        return press_bake(obj, kind)

    def metal(name, image=None, **wires):
        return picture(name, lambda: show_metal(crate, **wires), image={"deep": True, "data": True, **(image or {})})

    def edited(name, file, change) -> Path:
        """The picture of a file, changed as in another program."""
        image = bpy.data.images.load(str(file))
        image.colorspace_settings.name, image.alpha_mode = "Non-Color", "CHANNEL_PACKED"
        numbers = change(numbers_of(image).copy())
        made = bpy.data.images.new(name, numbers.shape[1], numbers.shape[0], alpha=True)
        made.colorspace_settings.name, made.alpha_mode = "Non-Color", "CHANNEL_PACKED"
        made.pixels.foreach_set(np.ascontiguousarray(numbers, dtype=np.float32).ravel())
        made.filepath_raw, made.file_format = str(store / f"{name}.png"), "PNG"
        made.save()
        return store / f"{name}.png"

    def without_alpha(name, file) -> Path:
        """The picture saved with Color at RGB."""
        image = bpy.data.images.load(str(file))
        image.colorspace_settings.name, image.alpha_mode = "Non-Color", "CHANNEL_PACKED"
        common.write_png(store / f"{name}.png", common.pixels_of(image))
        return store / f"{name}.png"

    size = {"size": SIZE}
    right = {
        "crate_color": picture("color", lambda: show(crate, "Color"), image=size),
        "crate_metal": metal("metal", image=size),
        "crate_normal": picture("normal", lambda: show_model(crate), "NORMAL", image={"data": True, **size}),
    }
    with folder() as put:

        def good(what, fbx=None, **pictures):
            put({**right, **pictures}, **(fbx or {}))
            proofs.good(what)

        def bad(what, *starts, fbx=None, **pictures):
            put({**right, **pictures}, **(fbx or {}))
            proofs.bad(what, *starts, silent="No file")

        # Right results.
        good("the exercise as the steps do it")
        good("512 x 512", crate_color=picture("color_small", lambda: show(crate, "Color")), crate_metal=metal("metal_small"), crate_normal=picture("normal_small", lambda: show_model(crate), "NORMAL", image={"data": True}))
        good("all three with 32-bit Float", crate_color=picture("color_deep", lambda: show(crate, "Color"), image={"deep": True}), crate_normal=picture("normal_deep", lambda: show_model(crate), "NORMAL", image={"data": True, "deep": True}))
        good("the metal picture with 8 bits", crate_metal=edited("metal_8", right["crate_metal"], lambda numbers: numbers))
        good("the metal picture without Non-Color, because 0 and 1 stay as they are", crate_metal=metal("metal_linear", image={"data": False}))
        # Blender 5.2 writes the same numbers into the file. Only the brazier in Blender would look wrong with it.
        good("the normal map without Non-Color, with 8 bits", crate_normal=picture("normal_srgb", lambda: show_model(crate), "NORMAL"))
        good("the color through an Emission node, with the bake type Emit", crate_color=emitted(crate, picture))
        # Most programs for textures pack the two pictures like this.
        good("packed in another program", crate_metal=edited("metal_packed", right["crate_metal"], lambda numbers: np.dstack([numbers[:, :, :1]] * 3 + [np.where(numbers[:, :, :1] > 0.5, 0.7, 0.2)])))
        good("the color picture saved with Color at RGB", crate_color=without_alpha("color_rgb", right["crate_color"]))
        good("FBX Units Scale does the same", fbx={"settings": {**shipping.PROP, "apply_scale_options": "FBX_SCALE_UNITS"}})
        crate.location = (0, 0, 0)
        good("the crate in the center of the world")
        crate.location = (1.3, 0, 0)

        # Wrong ones, first the color.
        bad("the color picture is missing", COLOR, crate_color=None)
        bad("baked with Diffuse", COLOR, crate_color=picture("diffuse", lambda: show_model(crate), "DIFFUSE"))
        bad("baked with the light", COLOR, crate_color=picture("lit", lambda: show_model(crate)))
        bad("256 x 256", COLOR, crate_color=picture("tiny", lambda: show(crate, "Color"), image={"size": 256}))
        bad("Roughness in Surface and not Color", COLOR, crate_color=picture("rough", lambda: show(crate, "Roughness")))
        # The metal.
        bad("without 32-bit Float", METAL, crate_metal=metal("metal_dark", image={"deep": False}))
        bad("Metallic alone, so alpha is 1", METAL, crate_metal=picture("metal_alone", lambda: show(crate, "Metallic"), image={"deep": True, "data": True}))
        bad("saved with Color at RGB", METAL, crate_metal=without_alpha("metal_rgb", right["crate_metal"]))
        bad("the two inputs Shader the wrong way round", METAL, crate_metal=metal("metal_swapped", swapped=True))
        bad("Color where Metallic belongs", METAL, crate_metal=metal("metal_color", metallic="Color"))
        bad("Metallic in Factor too", METAL, crate_metal=metal("metal_factor", roughness="Metallic"))
        bad("Roughness in alpha", METAL, crate_metal=edited("metal_rough", right["crate_metal"], lambda numbers: np.dstack([numbers[:, :, :3], np.where(numbers[:, :, 3:] > 0, 1 - numbers[:, :, 3:], 0)])))
        bad("the color picture under the name of the metal", METAL, crate_metal=right["crate_color"])
        # The normal map.
        bad("a normal map with 32-bit Float and without Non-Color", NORMAL, crate_normal=picture("normal_pale", lambda: show_model(crate), "NORMAL", image={"deep": True}))
        smooth = node_of(crate, "ShaderNodeBsdfPrincipled").inputs["Normal"]
        crate.active_material.node_tree.links.remove(smooth.links[0])
        bad("Normal of the group is not wired", NORMAL, crate_normal=picture("normal_flat", lambda: show_model(crate), "NORMAL", image={"data": True}))
        wire(crate, "ShaderNodeGroup", "Normal", "ShaderNodeBsdfPrincipled", "Normal")
        bad("the color once more as the normal map", NORMAL, crate_normal=right["crate_color"])
        bad("the pictures are there and the .fbx is not", BESIDE, ONLY, SAME, SCALE, STRAIGHT, fbx={"fbx": None})
        bad("nothing was made", COLOR, METAL, NORMAL, BESIDE, ONLY, SAME, SCALE, STRAIGHT, fbx={"fbx": None}, crate_color=None, crate_metal=None, crate_normal=None)
        # The pictures of the brazier fit nowhere on the crate.
        brazier = bpy.data.objects["Brazier"]
        bad("the brazier under the name of the crate", COLOR, crate_color=picture("wrong", lambda: show(brazier, "Color"), obj=brazier))
        # The .fbx.
        bad("both models in the file", ONLY, fbx={"only": ("Crate", "Brazier")})
        bad("the settings that Blender starts with", SCALE, STRAIGHT, fbx={"settings": {}})
        bad("Scale was changed", SCALE, SAME, fbx={"settings": {**shipping.PROP, "global_scale": 0.01}})
    shutil.rmtree(store)
    return proofs


def emitted(obj, picture) -> Path:
    if not node_of(obj, "ShaderNodeEmission"):
        add_node(obj, "ShaderNodeEmission")

    def turn():
        wire(obj, "ShaderNodeGroup", "Color", "ShaderNodeEmission", "Color")
        wire(obj, "ShaderNodeEmission", "Emission", "ShaderNodeOutputMaterial", "Surface")

    return picture("color_emit", turn, "EMIT")


# --- The steps ----------------------------------------------------------------------------------------------------------


def follow(lesson):
    """Does what the steps say, with the file as the learner loads it, and compares the page with Blender after each."""
    steps, tabs, shown = {step["id"]: step for step in lesson["steps"]}, panels.Follow(lesson), 0
    brazier = next(obj for obj in facts.load_starter(lesson) if obj.name == "Brazier")
    material = brazier.active_material
    facts.click(brazier)
    inspector = {step["id"] for step in lesson["steps"] if step["mode"] == "unity"}

    def done(name):
        nonlocal shown
        shown += common.assert_nodes(steps[name], material, f"step {name}") > 0
        if name not in inspector and steps[name].get("panel", {}).get("tab") == "Render":
            tabs.seen(name)

    done("s4")
    set_bake()
    done("s5")
    add_node(brazier, "ShaderNodeTexImage")
    done("s6")
    new_image(brazier, "brazier_color")
    done("s7")
    show(brazier, "Color")
    done("s8")
    color = press_bake(brazier)
    done("s9")
    done("s10")
    new_image(brazier, "brazier_glow")
    show(brazier, "Glow")
    glow = press_bake(brazier)
    done("s11")
    done("s12")
    add_node(brazier, "ShaderNodeMixShader")
    add_node(brazier, "ShaderNodeBsdfTransparent")
    done("s13")
    show_metal(brazier)
    done("s14")
    metal = new_image(brazier, "brazier_metal", deep=True)
    done("s15")
    metal.colorspace_settings.name = "Non-Color"
    press_bake(brazier)
    done("s16")
    done("s17")
    show_model(brazier)
    new_image(brazier, "brazier_normal", data=True)
    done("s18")
    press_bake(brazier, "NORMAL")
    done("s19")
    if shown != sum("nodes" in step for step in lesson["steps"]):
        common.fail(f"the nodes of only {shown} steps were compared")
    left = {name for name in tabs._left if name not in inspector and steps[name]["panel"]["tab"] != panels.EXPORT_WINDOW}
    if left:
        common.fail(f"nothing was compared with the panels of the steps {left}")

    # The pictures of the steps must be right too, judged as the exercise judges those of the crate.
    from blearn import texture_export_rules as rules

    place = Path(tempfile.mkdtemp(prefix="blearn-"))
    for image in (color, glow, metal, bpy.data.images["brazier_normal"]):
        save_as(image, place / f"{image.name}.png")
    bpy.ops.wm.save_as_mainfile(filepath=str(place / "brazier.blend"))
    iron, rust, embers = [[0, -0.314, 0.04], [0, -0.102, 0.4]], [[0, -0.443, 1.03], [0, -0.314, 0.83]], [[0, -0.157, 0.84]]
    judged = [
        rules.picture_colors(bpy.context, "brazier_color.png", "Brazier", {"iron": {"at": iron, "colors": [looks.IRON]}, "rust": {"at": rust, "colors": [looks.RUST]}, "embers": {"at": embers, "colors": [looks.EMBERS]}}),
        rules.picture_colors(bpy.context, "brazier_glow.png", "Brazier", {"embers": {"at": embers, "colors": ["#000000", looks.GLOW]}}),
        rules.picture_packed(bpy.context, "brazier_metal.png", "Brazier", {"iron": {"at": iron, "metallic": 1, "smoothness": 0.7}, "rust": {"at": rust, "metallic": 0, "smoothness": 0.15}}),
        rules.picture_normals(bpy.context, "brazier_normal.png", "Brazier"),
    ]
    shutil.rmtree(place)
    if any(not ok for ok, _why in judged):
        common.fail(f"the pictures of the steps: {judged}")
    return [f"{shown} steps show the nodes that Blender has", "the steps lead to four right pictures of the brazier"]


def prove_facts(lesson):
    keys = facts.Keys()
    common.reset_scene()
    scene = bpy.context.scene
    operator = bpy.ops.image.new.get_rna_type().properties
    crate_file = next(check for check in lesson["checks"] if check["rule"] == "picture_packed")
    return [
        facts.expect("Shift + Alt + S over the Image Editor", keys.on("Image Generic", "S", shift=True, alt=True), ["image.save_as"]),
        facts.expect("the bake type of a new file", scene.cycles.bake_type, "COMBINED"),
        facts.expect("the window New Image", [operator[name].name for name in ("float", "width")], ["32-bit Float", "Width"]),
        facts.expect("its size", operator["width"].default, SIZE),
        facts.expect("the crate in the check", [(part["metallic"], round(1 - part["smoothness"], 2)) for part in crate_file["parts"].values()], [looks.WOODEN, looks.BARE]),
        facts.expect("the colors in the check", [part["colors"] for part in lesson["checks"][0]["parts"].values()], [[looks.DARK, looks.LIGHT], [looks.FRAME]]),
    ]


# --- The pictures -------------------------------------------------------------------------------------------------------


def seen_start():
    starter()
    # A light room, because bare iron shows only what is around it.
    studio.set_world("#8A8F98")
    studio.add_light("Key", (3.2, -3.2, 4), studio.aim((3.2, -3.2, 4), (0.6, 0, 0.6)), 250, 1.5)
    place = (2.9, -3.8, 3.3)
    studio.add_camera(place, studio.aim(place, (0.62, 0, 0.45)), 50)
    return {"size": (960, 540), "samples": 64}


def sheet(path: Path, tiles: list, side: int, quality=62) -> int:
    """Pictures side by side in one."""
    whole = np.full((side, side * len(tiles) + 8 * (len(tiles) - 1), 4), 1, dtype=np.float32)
    whole[:, :, :3] = 0.18
    for number, tile in enumerate(tiles):
        # The mean of the pixels that become one.
        part = np.arange(side + 1) * len(tile) // side
        small = np.add.reduceat(np.add.reduceat(tile.astype(np.float64), part[:-1], axis=0), part[:-1], axis=1)
        left = number * (side + 8)
        whole[:, left : left + side, :3] = small / np.outer(np.diff(part), np.diff(part))[:, :, None] / 255
    image = bpy.data.images.new("Sheet", whole.shape[1], whole.shape[0])
    image.pixels.foreach_set(whole.ravel())
    image.filepath_raw, image.file_format = str(path), "WEBP"
    image.save(quality=quality)
    return path.stat().st_size


def render_sheets() -> dict:
    made, assets = all_pictures(), common.repo_root() / "lessons/assets" / LESSON_ID
    brazier, crate = made["brazier"], made["crate"]
    alpha = np.repeat(brazier["metal"][:, :, 3:], 4, axis=2)
    words = ("color", "glow", "metal", "normal")
    return {
        "packed.webp": sheet(assets / "packed.webp", [solid(brazier["metal"], 0.35), solid(alpha, 0.35)], 256),
        "four.webp": sheet(assets / "four.webp", [solid(brazier[word], 0.35) for word in words], 180),
        "own.webp": sheet(assets / "own.webp", [solid(crate[word], 0.35) for word in words if word in crate], 256),
    }


if __name__ == "__main__":
    studio.write_lesson_files(
        LESSON_ID, starter, export,
        lambda lesson: [*prove_checks(lesson), *follow(lesson), *prove_facts(lesson), shipping.prove_window(lesson, EXPORT)],
        {"start": seen_start}, limits=(80_000, 40_000), near=0.02,
    )
    if "--no-renders" not in sys.argv:
        print(f"  sheets: {render_sheets()} bytes")
