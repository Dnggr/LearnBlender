"""Builds the shield and the banner of lesson 3-05, paints both, proves the checks and exports the shapes.

A script has no mouse, so solutions/painting.py colors the points of the picture that a brush would reach.
Everything else is done with the operators that the lesson's keys and buttons start.

Run it with `node scripts/run-blender.mjs solutions/3-05-texture-paint.py`, then `npm run sync`.
"""

import json
import math
import sys
import tempfile
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))

import common  # noqa: E402
import facts  # noqa: E402
from painting import Canvas, line, new_slot, save_all_images  # noqa: E402

LESSON_ID = "3-05-texture-paint"
ASSETS = common.repo_root() / "lessons" / "assets" / LESSON_ID
# Large areas of one color: compressed, as a server sends it, the file is under 20 kB.
MAX_BUILD_BYTES = 350_000

SIDES = 24
MIDDLE = 0.55  # how high the middle of the shield is
BANNER_AT = (1.15, 0.0, 0.0)
SIZE = 1024
# The pixels of the pictures on the site.
SMALL = 256

WOOD, IRON, RED, WHITE = "#8A5A32", "#5B6068", "#9E2B25", "#E8DFC8"
STROKE = 0.045

# Radius and Y of each ring of corners, from the front to the back. A radius of 0 is one corner.
BOARD_FRONT = ((0, -0.05), (0.14, -0.05), (0.28, -0.044), (0.42, -0.03))
BOARD_BACK = ((0.42, -0.01), (0.28, -0.024), (0.14, -0.03), (0, -0.03))
RIM = ((0.4, -0.02), (0.4, -0.05), (0.5, -0.04), (0.5, 0.0), (0.4, -0.02))
BOSS = ((0, -0.125), (0.07, -0.115), (0.12, -0.085), (0.14, -0.04))


# The models.


class Builder:
    """Collects corners, faces and their places in the UV map."""

    def __init__(self):
        self.corners, self.faces, self.places, self.groups = [], [], [], {}

    def lathe(self, group, rings, place):
        """Turns a line around the Y axis. `place`(ring, angle, side) says where a corner lies in the UV map."""
        rows = []
        for ring, (radius, y) in enumerate(rings):
            known = next((rows[other] for other in range(ring) if rings[other] == (radius, y)), None)
            if known:
                rows.append(known)
                continue
            around = range(SIDES) if radius else (0,)
            rows.append([len(self.corners) + number for number in range(len(around))])
            self.corners += [
                (radius * math.sin(math.tau * side / SIDES), y, MIDDLE + radius * math.cos(math.tau * side / SIDES)) for side in around
            ]
        for ring in range(len(rings) - 1):
            for side in range(SIDES):
                face = []
                for row, step in ((ring, 0), (ring, 1), (ring + 1, 1), (ring + 1, 0)):
                    one = rings[row][0] == 0
                    corner = rows[row][0 if one else (side + step) % SIDES]
                    if corner not in [known for known, _place in face]:
                        face.append((corner, place(row, side + (0.5 if one else step))))
                self.groups.setdefault(group, []).append(len(self.faces))
                self.faces.append([corner for corner, _place in face])
                self.places.append([at for _corner, at in face])

    def build(self, name, location=(0, 0, 0)):
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(self.corners, [], self.faces)
        layer = mesh.uv_layers.new(name="UVMap").data
        for face, places in zip(mesh.polygons, self.places):
            for loop, place in zip(face.loop_indices, places):
                layer[loop].uv = place
        mesh.update()
        obj = bpy.data.objects.new(name, mesh)
        obj.location = location
        bpy.context.scene.collection.objects.link(obj)
        return obj


def round_piece(rings, middle, radius, mirrored=False):
    """A round piece of the UV map, with the angle as on the model."""
    largest = max(ring[0] for ring in rings)

    def place(row, side):
        out = rings[row][0] / largest * radius
        across = math.sin(math.tau * side / SIDES) * (-1 if mirrored else 1)
        return middle[0] + out * across, middle[1] + out * math.cos(math.tau * side / SIDES)

    return place


def strip(low, high, rows):
    """Bands under each other, each as long as the map is wide."""
    return lambda row, side: (0.03 + 0.94 * side / SIDES, low + (high - low) * row / (rows - 1))


def add_shield():
    made = Builder()
    made.lathe("board", BOARD_FRONT, round_piece(BOARD_FRONT, (0.37, 0.63), 0.34))
    edge = (BOARD_FRONT[-1], BOARD_BACK[0])
    made.lathe("board", edge, strip(0.25, 0.265, 2))
    made.lathe("board", BOARD_BACK, round_piece(BOARD_BACK, (0.86, 0.84), 0.13, mirrored=True))
    made.lathe("rim", RIM, strip(0.03, 0.22, len(RIM)))
    made.lathe("boss", BOSS, round_piece(BOSS, (0.86, 0.52), 0.12))
    # The three parts of the board share their corners. The two others are loose from it.
    shield = made.build("Shield")
    bm = bmesh.new()
    bm.from_mesh(shield.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(shield.data)
    bm.free()
    return shield, made.groups


# Half the width of the banner, and the heights of its rows. The lowest row has a point cut out.
HALF, TOP, LOW, CUT = 0.3, 1.25, 0.05, 0.22
COLUMNS, ROWS = 4, 6


def add_banner():
    """A flat cloth with two tails, without a stick. One layer, so both sides show the same picture."""
    corners, faces = [], []
    for row in range(ROWS + 1):
        for column in range(COLUMNS + 1):
            x = -HALF + 2 * HALF * column / COLUMNS
            low = LOW + CUT * (1 - abs(x) / HALF)
            corners.append((x, 0.0, low + (TOP - low) * row / ROWS))
    for row in range(ROWS):
        for column in range(COLUMNS):
            first = row * (COLUMNS + 1) + column
            faces.append((first, first + 1, first + COLUMNS + 2, first + COLUMNS + 1))
    mesh = bpy.data.meshes.new("Banner")
    mesh.from_pydata(corners, [], faces)
    layer = mesh.uv_layers.new(name="UVMap").data
    scale = 0.96 / (TOP - LOW)
    for face in mesh.polygons:
        for loop, vertex in zip(face.loop_indices, face.vertices):
            at = mesh.vertices[vertex].co
            layer[loop].uv = (0.5 + at.x * scale, 0.02 + (at.z - LOW) * scale)
    mesh.update()
    obj = bpy.data.objects.new("Banner", mesh)
    obj.location = BANNER_AT
    bpy.context.scene.collection.objects.link(obj)
    return obj


def build_starter():
    common.reset_scene()
    shield, groups = add_shield()
    banner = add_banner()
    bpy.context.view_layer.update()
    return shield, banner, groups


# The steps. The shape of the shield after each one that changes how it looks.

# Layout is in Solid view, which leaves the picture out: s23 shows the shield as it was, and s24 goes to Material Preview.
SHAPE_AFTER = {"s7c": "wood", "s13": "iron", "s15": "red", "s19": "stroke", "s20": "cross", "s23": "bare", "s24": "cross"}


def in_paint():
    if bpy.context.mode != "PAINT_TEXTURE":
        common.fail(f"the shield is in {bpy.context.mode}")


def follow_steps(seen=lambda step, shield, canvas: None):
    shield, _banner, groups = build_starter()
    image = new_slot(shield, "Shield paint", WOOD, SIZE)
    canvas = Canvas(shield, SIZE, WOOD)
    if (common.pixels_of(image) != canvas.pixels).any():
        common.fail("the new picture of the paint slot has another color than the one typed")
    seen("s7c", shield, canvas)
    # 1, L over the rim, L over the boss and a click with the Fill tool.
    in_paint()
    shield.data.use_paint_mask = True
    canvas.paint(IRON, [*groups["rim"], *groups["boss"]])
    seen("s13", shield, canvas)
    canvas.paint(RED, groups["board"])
    seen("s15", shield, canvas)
    front = [face for face in groups["board"] if shield.data.polygons[face].normal.y < -0.5]
    canvas.paint(WHITE, front, line((0, MIDDLE - 0.4), (0, MIDDLE + 0.4), STROKE))
    seen("s19", shield, canvas)
    canvas.paint(WHITE, front, line((-0.4, MIDDLE), (0.4, MIDDLE), STROKE))
    seen("s20", shield, canvas)
    canvas.fill_image(image)
    shield.data.use_paint_mask = False
    save_all_images()
    bpy.ops.object.mode_set(mode="OBJECT")
    return shield


# The shapes for the picture.


def build_shapes():
    paints, images = {}, {}
    finish = {"metallic": 0, "roughness": 0.5}

    def seen(step, shield, canvas):
        shape = SHAPE_AFTER[step]
        # The parts with one color are painted in it. Only the board gets a real picture.
        parts = {name: {"color": canvas.color_of(groups[name]), **finish} for name in ("rim", "boss")}
        if step in ("s19", "s20"):
            images[shape] = common.picture_of(canvas.pixels, SMALL)
            parts["board"] = {"image": shape, "uv": "map", **finish}
        else:
            parts["board"] = {"color": canvas.color_of(groups["board"]), **finish}
        paints[shape] = parts

    _shield, _banner, groups = build_starter()
    shield = follow_steps(seen)
    material = shield.active_material
    real = common.paint_of(material, shield, image="cross", uv="map")
    if real != paints["cross"]["board"]:
        common.fail(f"the material of the shield is {real}, and the site shows {paints['cross']['board']}")

    banner, pixels = finished_banner()
    images["banner"] = common.picture_of(pixels, SMALL)
    paints["banner"] = {"banner": {"image": "banner", "uv": "map", **finish}}

    shield, banner, _groups = build_starter()
    count = len(shield.data.vertices)
    corners = [vertex.co.copy() for vertex in shield.data.vertices]
    cloth = [vertex.co.copy() for vertex in banner.data.vertices]
    faces = [list(face.vertices) for face in shield.data.polygons]
    groups = {name: list(numbers) for name, numbers in groups.items()}
    groups["banner"] = list(range(len(faces), len(faces) + len(banner.data.polygons)))
    faces += [[count + vertex for vertex in face.vertices] for face in banner.data.polygons]
    mesh = bpy.data.meshes.new("Parts")
    mesh.from_pydata([tuple(at) for at in (*corners, *cloth)], [], faces)
    mesh.update()
    uvs = {"map": [*common.uvs_of(shield.data), *common.uvs_of(banner.data)]}
    shield_shape = [*corners, *[Vector((0, 0, 0))] * len(cloth)]
    shapes = {name: shield_shape for name in ("bare", *dict.fromkeys(SHAPE_AFTER.values()))}
    shapes["banner"] = [*[Vector((0, 0, 0))] * count, *cloth]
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
    now = "bare"
    for step in lesson["steps"]:
        now = SHAPE_AFTER.get(step["id"], now)
        if step["model"] != now:
            common.fail(f"step {step['id']} shows {step['model']}, and the shield is at {now}")
    shield, banner, _groups = build_starter()
    count = common.assert_shape_matches(build, "cross", shield.data) + common.assert_shape_matches(build, "banner", banner.data)
    return build, [
        f"shapes cross and banner equal Blender's: {count} faces",
        f"steps {', '.join(SHAPE_AFTER)} show the shield as it looks then",
        f"two exports of {path.name} are the same {len(written)} bytes",
    ]


# The exercise.

BLUE, GOLD = "#1F4E8C", "#E0B040"


def sign(canvas, color=GOLD, radius=0.05, long=0.2):
    """The sign on the banner: a cross as from two strokes with the Line method."""
    faces = [face.index for face in canvas.obj.data.polygons]
    canvas.paint(color, faces, line((0, 0.8 - long), (0, 0.8 + long), radius))
    canvas.paint(color, faces, line((-long, 0.85), (long, 0.85), radius))


def make(banner, base=BLUE, paint=sign, save=True):
    image = new_slot(banner, "Banner paint", base, SIZE)
    canvas = Canvas(banner, SIZE, base)
    if paint:
        paint(canvas)
        canvas.fill_image(image)
    if save and image.is_dirty:
        save_all_images()
    bpy.ops.object.mode_set(mode="OBJECT")
    return image, canvas


def finished_banner(**options):
    _shield, banner, _groups = build_starter()
    _image, canvas = make(banner, **options)
    return banner, canvas.pixels


def prove_correct(lesson):
    proofs = []

    def good(what):
        proofs.append(facts.passes(lesson, what))

    finished_banner()
    good("banner as in the last hint")
    follow_steps()
    make(bpy.data.objects["Banner"])
    good("made after the steps, in the same file")
    finished_banner(paint=lambda canvas: canvas.paint(GOLD, range(12)))
    good("one half filled with the help of the mask")
    finished_banner(paint=lambda canvas: (sign(canvas, "#FFFFFF"), sign(canvas, "#30A040", 0.02)))
    good("with three colors")
    banner, _pixels = finished_banner()
    bpy.ops.object.mode_set(mode="TEXTURE_PAINT")
    good("still in Texture Paint")
    bpy.ops.object.mode_set(mode="EDIT")
    good("in Edit Mode")
    bpy.ops.object.mode_set(mode="OBJECT")
    with tempfile.TemporaryDirectory() as folder:
        _shield, banner, _groups = build_starter()
        image, _canvas = make(banner, save=False)
        image.filepath_raw, image.file_format = str(Path(folder) / "banner.png"), "PNG"
        image.save()
        good("with the picture saved as a file of its own")
    return proofs


def prove_wrong(lesson):
    proofs = []

    def bad(what, **details):
        proofs.append(facts.fails(lesson, what, **details))

    def mended(what):
        proofs.append(facts.passes(lesson, f"  then {what}"))

    shield = follow_steps()
    bpy.data.objects["Banner"].name = "Old"
    shield.name = "Banner"
    bad("the shield of the steps, named Banner", corners_in_place="Some corners of the model are missing or not in their place")

    _shield, banner, _groups = build_starter()
    none = '"Banner" has no material on its faces, so there is nothing to look at yet'
    bad("the banner as it comes", image_on_color=none, image_own=none, painted_colors=none, image_kept=none)
    make(banner)
    mended("the last hint")

    follow_steps()
    banner, shield = bpy.data.objects["Banner"], bpy.data.objects["Shield"]
    banner.data.materials.append(shield.active_material)
    bad("the banner with the material of the shield", image_own='"Shield" uses the picture "Shield paint" too')
    banner.data.materials.clear()
    make(banner)
    mended("a slot of its own")

    _shield, banner, _groups = build_starter()
    image, canvas = make(banner, paint=None)
    unpainted = '"Banner paint" is a new picture, and nothing is in it yet'
    bad("a slot, and nothing painted", image_on_color=unpainted, image_own=unpainted, painted_colors=unpainted, image_kept=unpainted)
    sign(canvas)
    canvas.fill_image(image)
    bad("  then painted and not saved", image_kept='The picture "Banner paint" has changes that are not saved')
    save_all_images()
    mended("Save All Images")

    finished_banner(paint=lambda canvas: canvas.paint(GOLD, range(24)))
    bad("filled with one color", painted_colors='"Banner" has only one color')
    finished_banner(paint=lambda canvas: sign(canvas, radius=0.01, long=0.1))
    bad("a sign that is too small", painted_colors='One color covers 98% of "Banner". A second one must cover 5% or more')
    finished_banner(paint=lambda canvas: sign(canvas, "#235391"))
    bad("a sign in nearly the same color", painted_colors='"Banner" has only one color')
    return proofs


# What the lesson says about Blender.


def prove_facts():
    expect, keys = facts.expect, facts.Keys()
    mask = "Paint Face Mask (Weight, Vertex, Texture)"
    proofs = [
        expect("1 in Texture Paint", keys.on("Image Paint", "ONE"), ["wm.context_toggle"]),
        expect("what 1 switches", bpy.types.Mesh.bl_rna.properties["use_paint_mask"].name, "Paint Mask"),
        expect("L with the mask on", keys.on(mask, "L"), ["paint.face_select_linked_pick"]),
        expect("Alt + A with the mask on", keys.on(mask, "A", alt=True), ["paint.face_select_all"]),
        expect("F and Alt + E", [*keys.on("Image Paint", "F"), *keys.on("Image Paint", "E", alt=True)], ["wm.radial_control", "wm.context_menu_enum"]),
        expect("a stroke", keys.on("Image Paint", "LEFTMOUSE"), ["paint.image_paint"]),
        expect("Numpad 1", keys.on("3D View", "NUMPAD_1"), ["view3d.view_axis"]),
    ]
    stroke = bpy.types.Brush.bl_rna.properties["stroke_method"]
    proofs.append(expect(stroke.name, [item.name for item in stroke.enum_items if item.identifier in ("SPACE", "LINE")], ["Space", "Line"]))
    slot = bpy.ops.paint.add_texture_paint_slot.get_rna_type().properties
    proofs.append(expect("the first row of the + menu", slot["type"].enum_items[0].name, "Base Color"))
    proofs.append(expect("the window has", [slot[key].name for key in ("name", "color", "width", "height")], ["Name", "Color", "Width", "Height"]))
    expect("the size it starts with", (slot["width"].default, slot["height"].default), (SIZE, SIZE))
    expect("the panel", bpy.types.VIEW3D_PT_slots_projectpaint.bl_label, "Texture Slots")
    from bl_ui.space_toolsystem_toolbar import VIEW3D_PT_tools_active

    tools = VIEW3D_PT_tools_active.tools_from_context(bpy.context, mode="PAINT_TEXTURE")
    names = [tool.label for tool in tools if hasattr(tool, "label")]
    proofs.append(expect("the tools", names[:6], ["Brush", "Blur", "Smear", "Clone", "Fill", "Mask"]))

    bpy.ops.wm.read_factory_settings()
    workspace = bpy.data.workspaces["Texture Paint"]
    proofs.append(expect("the Texture Paint workspace goes with", workspace.object_mode, "TEXTURE_PAINT"))
    areas = {area.type: area for area in workspace.screens[0].areas}
    shading = areas["VIEW_3D"].spaces.active.shading
    proofs.append(expect("its viewport shows", (shading.type, shading.color_type), ("SOLID", "TEXTURE")))
    expect("the picture is left of the model", areas["IMAGE_EDITOR"].x < areas["VIEW_3D"].x, True)

    # L takes the whole part, because the three parts of the shield are loose from each other.
    shield, _banner, groups = build_starter()
    facts.click(shield)
    bpy.ops.object.mode_set(mode="TEXTURE_PAINT")
    shield.data.use_paint_mask = True
    for name, numbers in groups.items():
        shield.data.polygons.foreach_set("select", [face.index == numbers[0] for face in shield.data.polygons])
        with facts.in_viewport():
            bpy.ops.paint.face_select_linked()
        expect(f"faces of the {name} that L selects", [face.index for face in shield.data.polygons if face.select], numbers)
    proofs.append("L selects the whole rim, the whole boss or the whole board")
    bpy.ops.object.mode_set(mode="OBJECT")

    proofs.append(expect("Shift + middle mouse button, for the banner at the right of the shield", keys.on("3D View", "MIDDLEMOUSE", shift=True), ["view3d.move"]))

    shield = follow_steps()
    image = bpy.data.images["Shield paint"]
    proofs.append(expect("the picture after Save All Images", (bool(image.packed_file), image.is_dirty, image.filepath), (True, False, "")))
    proofs.append(expect("the shield, which had no material, has", [node.bl_label for node in shield.active_material.node_tree.nodes if node.bl_idname == "ShaderNodeTexImage"], ["Image Texture"]))
    proofs.append(facts.gray_in_solid_view("Layout", shield.active_material))
    return proofs


def main():
    lesson = common.load_lesson(LESSON_ID)
    ASSETS.mkdir(parents=True, exist_ok=True)
    starter = ASSETS / lesson["starter"]
    old_starter = starter.read_bytes() if starter.exists() else None
    # Old exports would hide a file this script no longer writes.
    for old in ASSETS.glob("*"):
        old.unlink()
    shield, banner, _groups = build_starter()
    common.save_starter(starter, [shield, banner])
    kept_starter = common.keep_if_same(starter, old_starter)
    build_file = ASSETS / "build.json"
    build, proofs = export_shapes(build_file, lesson)
    proofs += [*prove_correct(lesson), *prove_wrong(lesson), *prove_facts()]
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
