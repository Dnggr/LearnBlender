"""Builds the door and the stone of lesson 3-07, bakes both, proves the checks and exports the shapes.

The bakes are real: Cycles does them here with the same button and settings as in the lesson.
solutions/relief.py has the models.

Run it with `node scripts/run-blender.mjs solutions/3-07-normal-maps.py`, then `npm run sync`.
"""

import inspect
import json
import sys
import tempfile
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))

import common  # noqa: E402
import facts  # noqa: E402
import panels  # noqa: E402
import relief  # noqa: E402
from blearn import rules  # noqa: E402

LESSON_ID = "3-07-normal-maps"
ASSETS = common.repo_root() / "lessons" / "assets" / LESSON_ID
MAX_BUILD_BYTES = 1_100_000

# The site draws the picture with half the pixels. With fewer, the rivets are only dots.
SIZE, SMALL = 1024, 512
SAMPLES, EXTRUSION = 16, 0.05
STONE_AT = (1.2, 0.0, 0.0)
# Color, Metallic and Roughness.
IRON, STONE = ("#7C8C86", 0.0, 0.5), ("#8C8B84", 0.0, 0.9)
OBJECTS = {"door_high": "Door high", "door_low": "Door low", "stone_high": "Stone high", "stone_low": "Stone low"}
DOORS = {key: OBJECTS[key] for key in ("door_high", "door_low")}

# The shape that the page shows from each of these steps on.
STAGES = {"s1": "gray", "s4": "faces", "s5": "gray", "s6": "plain_gray", "s7": "gray", "s9": "iron", "s24": "plain", "s28": "done", "s30": "plain_gray", "s33": "done"}


# The models.


def add_material(obj, look):
    color, metallic, roughness = look
    material = bpy.data.materials.new(obj.name)
    obj.data.materials.append(material)
    shader = material.node_tree.nodes["Principled BSDF"]
    shader.inputs["Base Color"].default_value = common.linear_of(color)
    shader.inputs["Metallic"].default_value, shader.inputs["Roughness"].default_value = metallic, roughness


def build_starter():
    common.reset_scene()
    doors, stones = relief.door(), relief.stone()
    for obj in stones:
        obj.location = STONE_AT
    for pair, look in ((doors, IRON), (stones, STONE)):
        for obj in pair:
            add_material(obj, look)
    bpy.context.view_layer.update()
    return [*doors, *stones]


def named(name):
    return bpy.data.objects[name]


# The steps.


def outliner(obj, ctrl=False):
    """A click on a name in the Outliner. Holding Ctrl keeps what is selected."""
    if ctrl:
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
    else:
        facts.click(obj)


def add_picture(obj, name, size=SIZE, space="Non-Color", seen=lambda step: None):
    """Shift + A > Texture > Image Texture, New on the node, Color Space, and a click on the title."""
    tree = obj.active_material.node_tree
    node = tree.nodes.new("ShaderNodeTexImage")
    tree.nodes.active = node
    seen("s10")
    before = set(bpy.data.images)
    bpy.ops.image.new(name=name, width=size, height=size)
    node.image = next(image for image in bpy.data.images if image not in before)
    seen("s11")
    node.image.colorspace_settings.name = space
    return node


def set_bake(kind="NORMAL", from_selected=True, extrusion=EXTRUSION, space="TANGENT", seen=lambda step: None):
    """The Render tab, from the top down."""
    scene = bpy.context.scene
    bake = scene.render.bake
    bake.normal_space = space
    scene.render.engine = "CYCLES"
    seen("s14")
    scene.cycles.samples = SAMPLES
    seen("s15")
    scene.cycles.bake_type = kind
    seen("s16")
    bake.use_selected_to_active = from_selected
    seen("s17")
    bake.cage_extrusion = extrusion
    seen("s18")


def press_bake():
    return bpy.ops.object.bake(type=bpy.context.scene.cycles.bake_type)


def add_normal_map(picture, seen=lambda step: None):
    """Shift + A > Displacement > Normal Map, and its two wires."""
    tree = picture.id_data
    node = tree.nodes.new("ShaderNodeNormalMap")
    tree.nodes.active = node
    seen("s26")
    tree.links.new(picture.outputs["Color"], node.inputs["Color"])
    seen("s27")
    tree.links.new(node.outputs["Normal"], tree.nodes["Principled BSDF"].inputs["Normal"])
    return node


def save_as(image, folder):
    image.filepath_raw, image.file_format = str(Path(folder) / f"{image.name}.png"), "PNG"
    image.save()


def bake(what, folder=None, size=SIZE, color_space="Non-Color", high=None, **settings):
    """All the steps on the door or the stone. Without a folder the picture is packed, as Save All Images does it."""
    high, low = named(high or f"{what} high"), named(f"{what} low")
    picture = add_picture(low, f"{what} normal", size, color_space)
    set_bake(**settings)
    outliner(high)
    # Without the tick, Blender refuses to bake two models of which one has no UV map.
    outliner(low, ctrl=settings.get("from_selected", True))
    press_bake()
    add_normal_map(picture)
    if folder:
        save_as(picture.image, folder)
    else:
        picture.image.pack()
    return picture


def baked_stone(**settings):
    build_starter()
    return bake("Stone", **settings)


def follow_steps(lesson, build):
    """Every step of the lesson in Blender's own new file, with a look at what is selected after each. Returns a proof."""
    loaded = facts.load_starter(lesson)
    high, low = named("Door high"), named("Door low")
    steps = {step["id"]: step for step in lesson["steps"]}
    seen, lines = {}, []

    def shows(*ids):
        for key in ids:
            seen[key] = common.assert_objects_selected(steps[key], DOORS, f"step {key}")
            lines.append(common.assert_outliner(steps[key], f"step {key}"))
            shown = "done" if low.active_material.node_tree.nodes["Principled BSDF"].inputs["Normal"].is_linked else None
            want = steps[key]["model"]
            if high.hide_get() != (want in ("plain_gray", "plain", "done")) or (want == "done") > (shown == "done"):
                common.fail(f"step {key} shows {want}, and that is not how Blender looks now")

    compared = []

    def nodes(*ids):
        """The Shader Editor shows the material of the active object."""
        for key in ids:
            if common.assert_nodes(steps[key], bpy.context.view_layer.objects.active.active_material, f"step {key}"):
                compared.append(key)

    def hide(show=False):
        with facts.in_viewport():
            bpy.ops.object.hide_view_clear() if show else bpy.ops.object.hide_view_set()

    shows("s2")
    outliner(high)
    shows("s3", "s5")
    hide()
    shows("s6")
    hide(show=True)
    shows("s7")
    outliner(low)
    nodes("s9b")
    picture = add_picture(low, "Door normal", seen=nodes)
    nodes(*(f"s{number}" for number in range(12, 19)))
    panel = panels.Follow(lesson)
    set_bake(seen=panel.seen)
    shows("s9b", *(f"s{number}" for number in range(8, 19)))
    outliner(high)
    shows("s19")
    nodes("s19")
    outliner(low, ctrl=True)
    panel.seen("s21")
    press_bake()
    shows("s20", "s21", "s22")
    nodes("s20", "s21", "s22")
    outliner(high)
    shows("s23")
    hide()
    shows("s24")
    nodes("s23", "s24")
    outliner(low)
    shows("s25", "s26", "s27")
    nodes("s25")
    add_normal_map(picture, seen=nodes)
    shows("s28", "s29")
    nodes("s28", "s29")
    if compared != [key for key, step in steps.items() if "nodes" in step]:
        common.fail(f"the nodes were compared in the steps {compared}, and the lesson shows them in others")
    picture.image.pack()
    shows("s32", "s33", "s34")
    # In Edit Mode the page shows what is selected in the mesh: nothing, on the active object.
    for key, obj in (("s4", high), ("s30", low), ("s31", low)):
        if steps[key]["select"] or named(DOORS[steps[key]["active"]]) != obj or any(face.select for face in obj.data.polygons):
            common.fail(f"step {key} selects {steps[key]['select']} on {steps[key]['active']}")
    # `shows` has made the door with 6 faces the active object. UV Editing goes into Edit Mode with it.
    bpy.ops.object.mode_set(mode="EDIT")
    on_map = [common.assert_uv(build, steps[key], low, f"step {key}") for key in ("s30", "s31")]
    bpy.ops.object.mode_set(mode="OBJECT")
    names = [obj.name for obj in loaded]
    return f"{len(seen)} steps select what Blender has selected, and {sum(lines)} lines of the Outliner are Blender's. {len(compared)} steps show the nodes that Blender has, and {len(on_map)} the UV Editor. The starter gives {names}. {panel.done()}"


# The shapes for the picture.


def small_picture(node):
    return common.picture_of(common.pixels_of(node.image), SMALL)


def build_shapes():
    build_starter()
    door, stone = bake("Door"), bake("Stone")
    images = {"door": small_picture(door), "stone": small_picture(stone)}
    high = common.paint_of(named("Door high").active_material)
    done = common.paint_of(named("Door low").active_material, named("Door low"), uv="map", normals="door")
    carved = common.paint_of(named("Stone low").active_material, named("Stone low"), uv="map", normals="stone")
    paints = {"iron": {"*": high}, "plain": {"*": high}, "done": {"*": done}, "stone": {"*": carved}}

    objects = build_starter()
    corners, faces, groups, places = [], [], {}, []
    spans = {}
    for (group, name), obj in zip(OBJECTS.items(), objects):
        if obj.name != name:
            common.fail(f"{name} is {obj.name}")
        first = len(corners)
        groups[group] = list(range(len(faces), len(faces) + len(obj.data.polygons)))
        corners += [vertex.co.copy() for vertex in obj.data.vertices]
        spans[group] = range(first, len(corners))
        faces += [[first + vertex for vertex in face.vertices] for face in obj.data.polygons]
        # The detailed models have no UV map, and nothing lies on them.
        places += common.uvs_of(obj.data) if obj.data.uv_layers else [[(0, 0)] * len(face.vertices) for face in obj.data.polygons]
    mesh = bpy.data.meshes.new("Parts")
    mesh.from_pydata([tuple(at) for at in corners], [], faces)
    mesh.update()

    def shape(*shown):
        inside = {vertex for group in shown for vertex in spans[group]}
        return [at if number in inside else Vector((0, 0, 0)) for number, at in enumerate(corners)]

    both, plain = shape("door_high", "door_low"), shape("door_low")
    # With lines round 1,200 faces the door is black, so they only show in the step about them.
    shapes = {"gray": both, "faces": both, "iron": both, "plain_gray": plain, "plain": plain, "done": plain, "stone": shape("stone_low")}
    return (mesh, shapes, groups), {"objects": list(OBJECTS), "clay": ["gray", "iron"], "paints": paints, "images": images, "uvs": {"map": places}}


def export_shapes(path, lesson):
    parts, more = build_shapes()
    common.export_build(path, *parts, **more)
    written = path.read_bytes()
    with tempfile.TemporaryDirectory() as folder:
        again = Path(folder) / path.name
        parts, more = build_shapes()
        common.export_build(again, *parts, **more)
        if again.read_bytes() != written:
            common.fail(f"{path.name} differs between two exports of the same model")
    if len(written) > MAX_BUILD_BYTES:
        common.fail(f"{path.name} is {len(written)} bytes, the limit is {MAX_BUILD_BYTES}")
    build = json.loads(written)
    wanted = None
    for step in lesson["steps"]:
        wanted = STAGES.get(step["id"], wanted)
        if step["model"] != wanted:
            common.fail(f"step {step['id']} shows {step['model']}, and the door is at {wanted}")
    build_starter()
    count = common.assert_shape_matches(build, "done", named("Door low").data) + common.assert_shape_matches(build, "stone", named("Stone low").data)
    return build, [f"shapes done and stone equal Blender's: {count} faces", f"two exports of {path.name} are the same {len(written)} bytes"]


# The exercise.

# Where the check looks: the four slopes of the frame outside and inside, the eight sides of the star, two sides of
# each knob, and four flat places. In the coordinates of the stone, on the front of the plain box.
FRONT = -relief.STONE[1] / 2 + relief.INSIDE
LOOK_AT = [
    [x, FRONT, z]
    for x, z in (
        (-0.391, 0.4), (0.391, 0.4), (0, 0.009), (0, 0.791), (-0.318, 0.4), (0.318, 0.4), (0, 0.082), (0, 0.718),
        (-0.02, 0.55), (0.02, 0.55), (-0.02, 0.25), (0.02, 0.25), (-0.15, 0.42), (-0.15, 0.38), (0.15, 0.42), (0.15, 0.38),
        *((a * 0.2 + side * 0.035, 0.4 + b * 0.2) for a in (-1, 1) for b in (-1, 1) for side in (-1, 1)),
        (-0.36, 0.3), (0.36, 0.5), (0.28, 0.3), (0, 0.1),
    )
]  # fmt: skip
BLUE = '"Stone normal" is blue everywhere, so nothing of "Stone high" is in it'


def prove_correct(lesson):
    proofs = []

    def good(what):
        proofs.append(facts.passes(lesson, what))

    baked_stone()
    wanted = [[*(round(value, 4) for value in place[:3]), place[3]] for place in rules.normal_places(bpy.context, "Stone low", LOOK_AT)]
    check = next(check for check in lesson["checks"] if check["rule"] == "baked_normals")
    if check["places"] != wanted:
        common.fail(f"baked_normals in the lesson needs places = {json.dumps(wanted)}")
    good("stone as in the last hint")
    build_starter()
    bake("Door")
    bake("Stone")
    good("made after the steps, in the same file")
    baked_stone(size=2048)
    good("with a picture of 2048 pixels")
    baked_stone(extrusion=0.1)
    good("with an Extrusion of 0.1")
    with tempfile.TemporaryDirectory() as folder:
        picture = baked_stone(folder=folder)
        good("saved as a file of its own")
        named("Stone high").hide_set(True)
        named("Stone low").location.x += 1
        good("with the detailed stone hidden and the box moved")
        outliner(named("Stone low"))
        bpy.ops.object.mode_set(mode="EDIT")
        good("in Edit Mode")
        bpy.ops.object.mode_set(mode="OBJECT")
        # Saved as colors, and set to Non-Color after that: nothing is lost.
        picture = baked_stone(folder=folder, color_space="sRGB")
        proofs.append(facts.fails(lesson, "Color Space left at sRGB", **all_four('Color Space of "Stone normal" is sRGB. A normal map needs Non-Color')))
        picture.image.colorspace_settings.name = "Non-Color"
        good("  then set to Non-Color, with the picture saved")
    return proofs


def all_four(message):
    return {rule: message for rule in ("normal_map", "baked_normals", "image_own", "image_kept")}


def prove_wrong(lesson):
    proofs = []

    def bad(what, **details):
        proofs.append(facts.fails(lesson, what, **details))

    def mended(what):
        proofs.append(facts.passes(lesson, f"  then {what}"))

    build_starter()
    bad("the stone as it comes", **all_four("There is no Normal Map node in the material yet"))
    bake("Door")
    bad("only the door", **all_four("There is no Normal Map node in the material yet"))

    baked_stone(from_selected=False)
    bad("without Selected to Active", baked_normals=BLUE)
    baked_stone(high="Door high")
    bad("baked from the door", baked_normals=None)
    baked_stone(extrusion=0)
    bad("with Extrusion at 0", baked_normals='"Stone normal" does not reach "Stone high". Extrusion is too small')
    baked_stone(extrusion=0.015)
    bad("with too little Extrusion", baked_normals=None)
    baked_stone(space="OBJECT")
    bad("with Space at Object", baked_normals=None)
    baked_stone(size=512)
    bad("with a picture of 512 pixels", image_own='"Stone normal" is 512 by 512 pixels, needs 1024 by 1024 or more')
    baked_stone(kind="DIFFUSE")
    bad("with the bake type Diffuse", baked_normals=None)

    build_starter()
    low = named("Stone low")
    picture = add_picture(low, "Stone normal")
    add_normal_map(picture)
    bad("wired and not baked", **all_four('"Stone normal" is a new picture, and nothing is in it yet'))
    set_bake()
    outliner(named("Stone high"))
    outliner(low, ctrl=True)
    press_bake()
    bad("  then baked", image_kept='The picture "Stone normal" has changes that are not saved')
    picture.image.pack()
    mended("saved")

    picture = baked_stone()
    tree = picture.id_data
    normal = tree.nodes["Principled BSDF"].inputs["Normal"]
    tree.links.new(picture.outputs["Color"], normal)
    bad("the picture straight on Normal", **all_four('The picture is wired straight to Normal on "Principled BSDF". It needs a Normal Map node in between'))
    tree.links.remove(normal.links[0])
    bad("  then no wire", **all_four('The Normal Map node is in the material, but no wire leads from it to Normal on "Principled BSDF"'))
    tree.links.new(tree.nodes["Normal Map"].outputs["Normal"], normal)
    mended("the wire from the Normal Map node")

    build_starter()
    door = bake("Door")
    picture = add_picture(named("Stone low"), "Copy")
    picture.image = door.image
    add_normal_map(picture)
    bad("the normal map of the door on the stone", baked_normals=None, image_own='"Door low" uses the picture "Door normal" too')

    build_starter()
    named("Stone low").name, named("Stone high").name = "Old", "Stone low"
    outliner(named("Stone low"))
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project()
    bpy.ops.object.mode_set(mode="OBJECT")
    bad("the detailed stone, named Stone low", corners_in_place=None, face_count=None, **all_four("There is no Normal Map node in the material yet"))
    return proofs


# What the lesson says about Blender.


def prove_facts(lesson):
    import cycles.ui as cycles_ui

    expect = facts.expect
    keys = facts.Keys()
    build_starter()
    bake_type = bpy.context.scene.cycles.bl_rna.properties["bake_type"]
    baking = bpy.types.BakeSettings.bl_rna.properties
    selected = cycles_ui.CYCLES_RENDER_PT_bake_selected_to_active
    influence = inspect.getsource(cycles_ui.CYCLES_RENDER_PT_bake_influence)
    faces = {name: len(named(name).data.polygons) for name in OBJECTS.values()}
    proofs = [
        expect("faces of the four models", faces, {"Door high": 1189, "Door low": 6, "Stone high": 426, "Stone low": 6}),
        expect("the bake type", bake_type.enum_items["NORMAL"].name, "Normal"),
        expect("the part in Bake", (selected.bl_label, selected.bl_parent_id, "DEFAULT_CLOSED" in selected.bl_options), ("Selected to Active", "CYCLES_RENDER_PT_bake", True)),
        expect("its number", 'text="Extrusion"' in inspect.getsource(selected), True),
        expect("the number of a new file", baking["cage_extrusion"].default, 0.0),
        expect("Space under Influence", ('"normal_space", text="Space"' in influence, baking["normal_space"].default, baking["normal_space"].enum_items["TANGENT"].name), (True, "TANGENT", "Tangent")),
        expect("H and Alt + H", (keys.on("Object Mode", "H"), keys.on("Object Mode", "H", alt=True)), (["object.hide_view_set"], ["object.hide_view_clear"])),
        expect("Show/Hide", facts.menu_rows("VIEW3D_MT_object_showhide")[:2], ["Show Hidden Objects", "Hide Selected"]),
        expect("Normal Map is in the Displacement menu", normal_map_row(), True),
        # Solid view leaves pictures out, so the page shows the plain door in these two.
        expect("UV Editing, its mode and its view", facts.workspace("UV Editing"), ("EDIT", "SOLID", "MATERIAL")),
        expect("Layout, its mode and its view", facts.workspace("Layout"), ("OBJECT", "SOLID", "MATERIAL")),
        expect("Shading, its mode and its view", facts.workspace("Shading")[:2], ("OBJECT", "MATERIAL")),
    ]
    build_starter()
    # How far the details stand out, which Extrusion must be more than.
    out = max(-vertex.co.y for vertex in named("Door high").data.vertices) - relief.DOOR[1] / 2
    proofs.append(expect("the details stand out by 4 centimeters", round(out * 100), 4))
    # Another Color Space throws away a picture that is not saved.
    picture = add_picture(named("Stone low"), "Lost", 64, "sRGB")
    set_bake()
    outliner(named("Stone high"))
    outliner(named("Stone low"), ctrl=True)
    press_bake()
    before = max(picture.image.pixels[:3])
    picture.image.colorspace_settings.name = "Non-Color"
    proofs.append(expect("Non-Color after the bake makes the picture black", (before > 0.4, max(picture.image.pixels[:3])), (True, 0.0)))
    # Without the active model the bake has nowhere to go.
    outliner(named("Stone low"))
    outliner(named("Stone high"), ctrl=True)
    refused = 'No active UV layer found in the object "Stone high"'
    proofs.append(expect("a bake with the detailed stone clicked last", refused in what_bake_says(), True))
    outliner(named("Stone high"))
    outliner(named("Stone low"), ctrl=True)
    set_bake(from_selected=False)
    proofs.append(expect("a bake of both without the tick", refused in what_bake_says(), True))
    outliner(named("Stone low"))
    press_bake()
    red, green, blue = common.pixels_of(picture.image)[..., :3].reshape(-1, 3).mean(axis=0) / 255
    proofs.append(expect("a bake of the box alone without the tick is light blue", [round(float(value), 1) for value in (red, green, blue)], [0.5, 0.5, 1.0]))
    set_bake()
    proofs.append(expect("a bake of the box alone with the tick", "No valid selected objects" in what_bake_says(), True))
    return proofs


def what_bake_says():
    try:
        return str(press_bake())
    except RuntimeError as error:
        return str(error)


def normal_map_row():
    from bl_ui import node_add_menu_shader

    menu = node_add_menu_shader.NODE_MT_shader_node_displacement_base
    return menu.bl_label == "Displacement" and '"ShaderNodeNormalMap"' in inspect.getsource(menu.draw)


def main():
    lesson = common.load_lesson(LESSON_ID)
    ASSETS.mkdir(parents=True, exist_ok=True)
    starter = ASSETS / lesson["starter"]
    old_starter = starter.read_bytes() if starter.exists() else None
    # Old exports would hide a file this script no longer writes.
    for old in ASSETS.glob("*"):
        old.unlink()
    objects = build_starter()
    for obj in objects:
        if obj.data.uv_layers:
            for rule in ("uv_no_overlap", "uv_inside"):
                passed, detail = rules.RULES[rule](bpy.context, obj.name)
                if not passed:
                    common.fail(f"{obj.name}: {detail}")
    common.save_starter(starter, objects)
    kept_starter = common.keep_if_same(starter, old_starter)
    build_file = ASSETS / "build.json"
    build, proofs = export_shapes(build_file, lesson)
    proofs += [follow_steps(lesson, build), *prove_correct(lesson), *prove_wrong(lesson), *prove_facts(lesson)]
    common.reset_scene()
    on_surface = facts.check_hotspots(lesson, build)

    print(f"\nLesson {LESSON_ID}")
    for proof in proofs:
        print(f"  {proof}")
    for model, count in on_surface.items():
        print(f"  hotspots on the surface of {model}: {count}")
    print(f"  {'kept' if kept_starter else 'wrote'} {starter.name}: {starter.stat().st_size} bytes")
    print(f"  wrote {build_file.name}: {build_file.stat().st_size} bytes")


main()
