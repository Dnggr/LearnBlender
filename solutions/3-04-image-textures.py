"""Builds the wall and the crate of lesson 3-04, puts pictures on them, proves the checks and exports the shapes.

The steps put bricks on the wall and find the UV map that keeps them even. The exercise asks for a
picture of a whole side on the crate. Both pictures come from solutions/pictures.py.

Run it with `node scripts/run-blender.mjs solutions/3-04-image-textures.py`, then `npm run sync`.
"""

import json
import sys
import tempfile
from pathlib import Path

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

import common  # noqa: E402
import facts  # noqa: E402
import panels  # noqa: E402
import pictures  # noqa: E402

LESSON_ID = "3-04-image-textures"
ASSETS = common.repo_root() / "lessons" / "assets" / LESSON_ID
MAX_BUILD_BYTES = 70_000

WALL = (2.0, 0.2, 1.0)
CRATE = (0.8, 0.8, 0.8)
CRATE_AT = (0.4, 1.6, 0.0)  # beside the wall, so that it hides no part of it
# How long and how high one brick is, in metres. A real brick is close to this.
BRICK = (0.25, 0.125)
# The pixels of the small pictures on the site.
SMALL = 128

BRICKS, SIDE = "bricks.png", "crate.png"
PICTURES = {BRICKS: pictures.bricks(), SIDE: pictures.crate_side()}

NO_MAP = '"Crate" has no UV map yet'
NOT_PACKED = 'The picture "crate.png" is not packed into the Blender file'
NOT_IT = '"bricks.png" is not the picture for this exercise'


# The models.


def add_box(name, size, location=(0, 0, 0)):
    """A box that stands on the floor, without a UV map. A cube from the Add menu has one already."""
    x, y, z = size[0] / 2, size[1] / 2, size[2]
    corners = [(a, b, c) for c in (0, z) for a, b in ((-x, -y), (x, -y), (x, y), (-x, y))]
    # Every side starts at its lower left corner, so that Reset puts a picture upright on it.
    faces = [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    return add_mesh(name, corners, faces, location)


def add_mesh(name, corners, faces, location=(0, 0, 0)):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(corners, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    obj.location = location
    bpy.context.scene.collection.objects.link(obj)
    return obj


def build_starter():
    common.reset_scene()
    models = [add_box("Wall", WALL), add_box("Crate", CRATE, CRATE_AT)]
    bpy.context.view_layer.update()
    return models


# What a learner does, each with the operator that the button or the menu starts.


def new_material(obj):
    """New in the Material tab, and Image Texture behind the dot beside Base Color."""
    facts.click(obj)
    material = bpy.data.materials.new("Material")
    obj.data.materials.clear()
    obj.data.materials.append(material)
    tree = material.node_tree
    node = tree.nodes.new("ShaderNodeTexImage")
    tree.links.new(node.outputs["Color"], shader_of(obj).inputs["Base Color"])
    tree.nodes.active = node  # as the list of Base Color does
    return node


def shader_of(obj):
    return obj.active_material.node_tree.nodes["Principled BSDF"]


def image_node(obj):
    return next(node for node in obj.active_material.node_tree.nodes if node.bl_idname == "ShaderNodeTexImage")


def open_picture(obj, name, folder=ASSETS):
    """Open below Base Color."""
    image_node(obj).image = bpy.data.images.load(str(folder / name), check_existing=True)


def lay(obj, operator, **options):
    """Tab, A, then a row of the U menu. Ends in Object Mode."""
    facts.click(obj)
    bpy.ops.object.mode_set(mode="EDIT")
    with facts.in_viewport():
        bpy.ops.mesh.select_all(action="SELECT")
        getattr(bpy.ops.uv, operator)(**options)
    bpy.ops.object.mode_set(mode="OBJECT")


# The shape of the wall after each step that changes how it looks.
# UV Editing, in s18, is in Solid view, which leaves pictures out. Layout is in Material Preview since s10.
SHAPE_AFTER = {"s5": "bare", "s10": "plain", "s13": "fitted", "s14": "large", "s15": "bricks", "s17": "done", "s18": "bare", "s19": "done"}


def follow_steps(seen=lambda step, wall: None):
    """The steps on the wall, in their order. `seen` is called after each step in SHAPE_AFTER."""
    wall, _crate = build_starter()
    seen("s5", wall)
    new_material(wall)
    open_picture(wall, BRICKS)
    seen("s10", wall)
    lay(wall, "reset")
    seen("s13", wall)
    lay(wall, "cube_project")
    seen("s14", wall)
    lay(wall, "cube_project", cube_size=1)
    seen("s15", wall)
    shader_of(wall).inputs["Roughness"].default_value = 0.9
    seen("s17", wall)
    return wall


def prove_panels(lesson) -> str:
    """The Material tab in the steps is what Blender has, step by step."""
    wall, _crate = build_starter()
    facts.click(wall)
    panel = panels.Follow(lesson)
    panel.seen("s5")
    wall.data.materials.append(bpy.data.materials.new("Material"))
    panel.seen("s6")
    new_material(wall)
    shader_of(wall).inputs["Base Color"].show_expanded = True  # the menu of the dot opens the rows of the new node (node_templates.cc)
    panel.seen("s7")
    panel.seen("s8")
    open_picture(wall, BRICKS)
    shader_of(wall).inputs["Roughness"].default_value = 0.9
    panel.seen("s17")
    return panel.done()


def color_without_map(name):
    """What a model without a UV map shows: the color where the corners of the picture meet."""
    pixels = PICTURES[name].astype(float)
    corners = [pixels[row, column] for row in (0, -1) for column in (0, -1)]
    return common.hex_of(common.linear_of("#" + "".join(f"{round(value):02X}" for value in np.mean(corners, axis=0))))


# The shapes for the picture.


def build_shapes():
    """The wall, the crate and a board that shows a picture, in one mesh. A shape shows one and folds the others to a point."""
    paints, maps = {}, {}

    def seen(step, wall):
        shape = SHAPE_AFTER[step]
        if not wall.data.materials:
            return
        finish = {"metallic": 0, "roughness": round(shader_of(wall).inputs["Roughness"].default_value, 4)}
        if not wall.data.uv_layers:
            paints[shape] = {"color": color_without_map(BRICKS), **finish}
            return
        places = common.uvs_of(wall.data)
        name = next((name for name, known in maps.items() if known == places), f"map_{len(maps) + 1}")
        maps[name] = places
        paints[shape] = common.paint_of(wall.active_material, wall, image="bricks", uv=name)

    follow_steps(seen)
    crate = finished_crate()
    crate_paint = common.paint_of(crate.active_material, crate, image="side", uv="whole")
    crate_map = common.uvs_of(crate.data)
    build_starter()

    parts = {
        "wall": add_box("Wall part", WALL),
        "crate": add_box("Crate part", CRATE),
        "board": add_mesh("Board", [(-0.5, 0, 0), (0.5, 0, 0), (0.5, 0, 1), (-0.5, 0, 1)], [(0, 1, 2, 3)]),
    }
    corners, faces, groups, spans = [], [], {}, {}
    for name, obj in parts.items():
        spans[name] = range(len(corners), len(corners) + len(obj.data.vertices))
        groups[name] = list(range(len(faces), len(faces) + len(obj.data.polygons)))
        faces += [[len(corners) + vertex for vertex in face.vertices] for face in obj.data.polygons]
        corners += [vertex.co.copy() for vertex in obj.data.vertices]
    mesh = bpy.data.meshes.new("Parts")
    mesh.from_pydata([tuple(at) for at in corners], [], faces)
    mesh.update()

    def only(part):
        return [at if number in spans[part] else corners[0] * 0 for number, at in enumerate(corners)]

    square = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
    uvs = {name: [*places, *[square] * (len(faces) - len(places))] for name, places in maps.items()}
    uvs["whole"] = [*[square] * len(groups["wall"]), *crate_map, square]
    shapes = {shape: only("wall") for shape in dict.fromkeys(SHAPE_AFTER.values())}
    shapes |= {"picture": only("board"), "planks": only("board"), "crate": only("crate")}
    paints = {shape: {"wall": paint} for shape, paint in paints.items()}
    dull = {"uv": "whole", "metallic": 0, "roughness": 1}
    paints |= {
        "picture": {"board": {"image": "bricks", **dull}},
        "planks": {"board": {"image": "side", **dull}},
        "crate": {"crate": crate_paint},
    }
    images = {"bricks": common.picture_of(PICTURES[BRICKS], SMALL), "side": common.picture_of(PICTURES[SIDE], SMALL)}
    return (mesh, shapes, groups), {"paints": paints, "images": images, "uvs": uvs}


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

    # Every step shows the shape that the wall has in Blender then.
    now = None
    for step in lesson["steps"][2:]:
        now = SHAPE_AFTER.get(step["id"], now or "bare")
        if step["model"] != now:
            common.fail(f"step {step['id']} shows {step['model']}, and the wall is at {now}")
    wall = follow_steps()
    bpy.ops.object.mode_set(mode="EDIT")
    for step in lesson["steps"]:
        if "uv" in step:
            on_map = common.assert_uv(build, step, wall, f"step {step['id']}")
    wall, crate = build_starter()
    count = common.assert_shape_matches(build, "bricks", wall.data) + common.assert_shape_matches(build, "crate", crate.data)
    return build, [
        f"shapes bricks and crate equal Blender's: {count} faces",
        f"steps {', '.join(SHAPE_AFTER)} show the material and the UV map that the wall has in Blender then",
        f"steps s18 and s18b show the UV map of the {on_map} faces, the selection and the picture that Blender has",
        f"two exports of {path.name} are the same {len(written)} bytes",
    ]


# The exercise.


def finished_crate():
    """The starter with the crate as the last hint makes it."""
    _wall, crate = build_starter()
    make(crate)
    return crate


def make(crate, picture=SIDE, operator="reset", roughness=0.8, pack=True, **options):
    new_material(crate)
    open_picture(crate, picture)
    if operator:
        lay(crate, operator, **options)
    shader_of(crate).inputs["Roughness"].default_value = roughness
    if pack:
        bpy.ops.file.pack_all()


def prove_correct(lesson):
    proofs = []

    def good(what):
        proofs.append(facts.passes(lesson, what))

    finished_crate()
    good("crate as in the last hint")
    _wall, crate = build_starter()
    make(crate, operator="cube_project")
    good("Cube Projection with the size that Blender sets")
    follow_steps()
    make(bpy.data.objects["Crate"])
    good("made after the steps, in the same file")
    crate = finished_crate()
    crate.location, crate.rotation_euler = (0, 2, 0), (0, 0, 0.7)
    bpy.context.view_layer.update()
    good("moved and turned")
    facts.click(crate)
    bpy.ops.object.mode_set(mode="EDIT")
    good("still in Edit Mode")
    bpy.ops.object.mode_set(mode="OBJECT")
    with tempfile.TemporaryDirectory() as folder:
        common.write_png(Path(folder) / "crate (1).png", PICTURES[SIDE])
        _wall, crate = build_starter()
        make(crate, operator=None)
        open_picture(crate, "crate (1).png", Path(folder))
        lay(crate, "reset")
        bpy.ops.file.pack_all()
        good("with the picture saved twice, as crate (1).png")
    return proofs


def prove_wrong(lesson):
    """Each wrong result fails, and what its hint says makes it pass."""
    proofs = []

    def bad(what, **details):
        proofs.append(facts.fails(lesson, what, **details))

    def mended(what):
        proofs.append(facts.passes(lesson, f"  then {what}"))

    def crate_with(**options):
        _wall, crate = build_starter()
        make(crate, **options)
        return crate

    wall = follow_steps()
    bpy.data.objects["Crate"].name = "Old"
    wall.name = "Crate"
    bad(
        "the wall of the steps, named Crate",
        box_shape='"Crate" measures 0.20 by 1.00 by 2.00 m, needs 0.80 by 0.80 by 0.80 m',
        image_on_color=NOT_IT,
        uv_whole_picture="6 of 6 sides do not show the whole picture once",
        image_kept='The picture "bricks.png" is not packed into the Blender file',
    )

    _wall, crate = build_starter()
    bare = '"Crate" has no material on its faces, so there is nothing to look at yet'
    bad("the crate as it comes", image_on_color=bare, material_setting=bare, image_kept=bare, uv_whole_picture=NO_MAP)
    make(crate)
    mended("the last hint")

    crate = crate_with(operator=None)
    plain = '"Crate" has no UV map yet, so the picture is only one color on it'
    bad("no UV map", image_on_color=plain, uv_whole_picture=NO_MAP, image_kept=plain)
    lay(crate, "reset")
    mended("A and Reset")

    crate = crate_with(picture=BRICKS)
    bad("bricks on the crate", image_on_color=NOT_IT)
    open_picture(crate, SIDE)
    bad("  then Open and crate.png", image_kept=NOT_PACKED)
    bpy.ops.file.pack_all()
    mended("Pack Resources")
    crate_with(pack=False)
    bad("the picture not packed", image_kept=NOT_PACKED)

    crate = crate_with()
    image_node(crate).image = None
    bad("Image Texture without a picture", image_on_color=(empty := "The Image Texture has no picture in it yet"), image_kept=empty)

    crate = crate_with(operator="cube_project", cube_size=1)
    bad("Cube Projection with the size of the bricks", uv_whole_picture="6 of 6 sides show only a part of the picture")
    lay(crate, "reset")
    mended("A and Reset")

    for operator, options, detail in (
        ("cube_project", {"cube_size": 0.4}, "6 of 6 sides show more than one copy of the picture"),
        ("smart_project", {}, "6 of 6 sides show only a part of the picture"),
        ("unwrap", {"method": "ANGLE_BASED"}, None),
    ):
        crate = crate_with(operator=operator, **options)
        bad(f"{operator} {options or ''}".strip(), uv_whole_picture=detail)
        lay(crate, "reset")
        mended("A and Reset")

    crate = crate_with()
    layer = crate.data.uv_layers.active.data
    for loop in crate.data.polygons[2].loop_indices:
        layer[loop].uv *= 0.5
    bad("one side with a part of the picture", uv_whole_picture="1 of 6 sides show only a part of the picture")

    crate_with(roughness=0.5)
    bad("wood that shines as a new material does", material_setting="Roughness is 0.5, needs 0.7 or more")

    crate = crate_with()
    shader_of(crate).inputs["Metallic"].default_value = 1
    bad("metallic wood", material_setting="Metallic is 1, needs 0.1 or less")

    crate = crate_with()
    image_node(crate).image.colorspace_settings.name = "Non-Color"
    bad(
        "the picture set to Non-Color",
        image_on_color='Color Space of "crate.png" is Non-Color, so its colors come out wrong. On the Image Texture, set Color Space to sRGB',
    )
    image_node(crate).image.colorspace_settings.name = "sRGB"
    mended("sRGB")

    # The plus under UV Maps makes a second map. Reset changes the new one, and a render still uses the first.
    crate = crate_with(operator="cube_project", cube_size=1)
    facts.click(crate)
    bpy.ops.mesh.uv_texture_add()
    lay(crate, "reset")
    bad(
        "Reset on a second UV map",
        uv_whole_picture='6 of 6 sides show only a part of the picture. A render uses the UV map "UVMap", and you work on "UVMap.001". '
        'In the Data tab, under UV Maps, click the camera beside "UVMap.001"',
    )
    crate.data.uv_layers["UVMap.001"].active_render = True
    mended("the camera beside the second map")

    crate = crate_with()
    tree = crate.active_material.node_tree
    tree.links.remove(shader_of(crate).inputs["Base Color"].links[0])
    no_wire = '"Image Texture" is in the material, but no wire leads from it to Base Color'
    bad("the wire taken away", image_on_color=no_wire, image_kept=no_wire)

    crate = crate_with()
    facts.click(crate)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.subdivide()
    bpy.ops.object.mode_set(mode="OBJECT")
    bad("the crate cut into smaller faces", face_count="Has more than 6 faces, and some of them may lie hidden on top of others", uv_whole_picture="24 of 24 sides show only a part of the picture")
    return proofs


# What the lesson says about Blender.


def prove_facts():
    expect, keys = facts.expect, facts.Keys()
    proofs = [
        expect("U in Edit Mode", keys.on("Mesh", "U"), ["VIEW3D_MT_uv_map"]),
        expect("Z in the viewport", keys.on("3D View", "Z"), ["VIEW3D_MT_shading_pie"]),
        expect("Alt + S in Object Mode", keys.on("Object Mode", "S", alt=True), ["object.scale_clear"]),
        # Home shows only the picture there, and the map is wider.
        expect("the wheel toward you in the UV Editor", keys.on("Image", "WHEELOUTMOUSE"), ["image.view_zoom_out"]),
        expect("the U menu has", [row for row in facts.menu_rows("VIEW3D_MT_uv_map") if row in ("Reset", "Cube Projection")], ["Cube Projection", "Reset"]),
        expect("File > External Data has", facts.menu_rows("TOPBAR_MT_file_external_data")[1], "Pack Resources"),
        expect("Cube Projection's panel has", bpy.ops.uv.cube_project.get_rna_type().properties["cube_size"].name, "Cube Size"),
        expect("the button in the file window", bpy.ops.image.open.get_rna_type().name, "Open Image"),
    ]
    expect("External Data is in File", "External Data" in facts.menu_rows("TOPBAR_MT_file"), True)

    # How large the bricks are with each UV map: how many metres of the front are one brick.
    sizes = []

    def measure(step, wall):
        if step in ("s13", "s14", "s15"):
            for face, side in ((2, (2.0, 1.0)), (3, (0.2, 1.0))):
                places = common.uvs_of(wall.data)[face]
                across = [max(at[axis] for at in places) - min(at[axis] for at in places) for axis in (0, 1)]
                sizes.append(tuple(round(metres / part * brick, 3) for metres, part, brick in zip(side, across, BRICK)))

    follow_steps(measure)
    proofs.append(expect("a brick on the front and on the end after Reset", sizes[:2], [(0.5, 0.125), (0.05, 0.125)]))
    proofs.append(expect("after Cube Projection", sizes[2:4], [(0.5, 0.25), (0.5, 0.25)]))
    proofs.append(expect("with Cube Size 1", sizes[4:], [BRICK, BRICK]))

    bricks = PICTURES[BRICKS]
    across = np.abs(bricks[:, 0].astype(int) - bricks[:, -1]).mean()
    inside = np.abs(bricks[:, 1:].astype(int) - bricks[:, :-1]).mean()
    expect("bricks.png goes on at its edge as inside it", across < 2 * inside, True)

    # Packed, the picture is in the Blender file. Then the file of the picture is not needed.
    wall = follow_steps()
    image = image_node(wall).image
    expect("the picture is in the file at first", bool(image.packed_file), False)
    bpy.ops.file.pack_all()
    proofs.append(expect("the picture is in the file after Pack Resources", bool(image.packed_file), True))
    # The exercise asks for it once more, for its own picture.
    other = bpy.data.images.load(str(ASSETS / "crate.png"))
    bpy.ops.file.pack_all()
    proofs.append(expect("a second picture is in the file after Pack Resources again", bool(other.packed_file), True))
    proofs.append(facts.gray_in_solid_view("UV Editing", wall.active_material))
    return proofs


def main():
    lesson = common.load_lesson(LESSON_ID)
    ASSETS.mkdir(parents=True, exist_ok=True)
    starter = ASSETS / lesson["starter"]
    old_starter = starter.read_bytes() if starter.exists() else None
    wrote = [name for name, pixels in PICTURES.items() if common.write_png(ASSETS / name, pixels)]
    # Old exports would hide a file this script no longer writes.
    for old in ASSETS.glob("*"):
        if old.name not in PICTURES:
            old.unlink()

    common.save_starter(starter, build_starter())
    kept_starter = common.keep_if_same(starter, old_starter)
    build_file = ASSETS / "build.json"
    build, proofs = export_shapes(build_file, lesson)
    check = next(check for check in lesson["checks"] if check["rule"] == "image_on_color")
    if check["picture"] != common.colors_of(PICTURES[SIDE]):
        common.fail(f"the check knows another picture than {SIDE}. Its colors are {json.dumps(common.colors_of(PICTURES[SIDE]))}")
    proofs += [prove_panels(lesson), *prove_correct(lesson), *prove_wrong(lesson), *prove_facts()]
    common.reset_scene()
    on_surface = facts.check_hotspots(lesson, build)

    print(f"\nLesson {LESSON_ID}")
    for proof in proofs:
        print(f"  {proof}")
    for model, count in on_surface.items():
        print(f"  hotspots on the surface of {model}: {count}")
    print(f"  {'kept' if kept_starter else 'wrote'} {starter.name}: {starter.stat().st_size} bytes")
    print(f"  {'wrote ' + ', '.join(wrote) if wrote else 'kept both pictures'}")
    print(f"  wrote {build_file.name}: {build_file.stat().st_size} bytes")


main()
