"""Builds the pillar, the block, the well and the bucket of lesson 9-06, colors them from one picture, proves the checks and writes the shapes.

Every part of a prop is a loose piece of its mesh, so L finds it. The palette comes from solutions/pictures.py.

Run it with `node scripts/run-blender.mjs solutions/9-06-color-palette.py`, then `npm run sync`.
"""

import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))

import common  # noqa: E402
import facts  # noqa: E402
import panels  # noqa: E402
import pictures  # noqa: E402
import studio  # noqa: E402

LESSON_ID = "9-06-color-palette"
ASSETS = common.repo_root() / "lessons" / "assets" / LESSON_ID
PICTURE = "palette.png"
SIDES = 8
BLOCK_AT, WELL_AT, BUCKET_AT = (-0.75, -0.75, 0), (2.5, 0.7, 0), (2, -0.45, 0)


class Parts:
    """Collects the loose pieces of a prop. `names` says for each face which piece it is in."""

    def __init__(self):
        self.corners, self.faces, self.names = [], [], []

    def add(self, name, corners, faces):
        first = len(self.corners)
        self.corners += [tuple(corner) for corner in corners]
        self.faces += [tuple(first + corner for corner in face) for face in faces]
        self.names += [name] * len(faces)

    def box(self, name, low, high, turn=0.0):
        """A box from corner to corner, turned about the Y axis around its middle."""
        middle = (Vector(low) + Vector(high)) / 2
        corners = []
        for z in (low[2], high[2]):
            for x, y in ((low[0], low[1]), (high[0], low[1]), (high[0], high[1]), (low[0], high[1])):
                away = Vector((x, y, z)) - middle
                corners.append(middle + Vector((away.x * math.cos(turn) + away.z * math.sin(turn), away.y, away.z * math.cos(turn) - away.x * math.sin(turn))))
        self.add(name, corners, [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)])

    def lathe(self, name, rings, sides=SIDES, low=None, high=None, lift=None):
        """Rings of corners around the Z axis with faces between them, from the first to the last. `low` and `high` close the ends."""
        corners = [(round(r * math.cos(math.tau * (i + 0.5) / sides), 3), round(r * math.sin(math.tau * (i + 0.5) / sides), 3), z) for r, z in rings for i in range(sides)]
        if lift:
            last = len(corners) - sides
            corners[last:] = [(x, y, z + by) for (x, y, z), by in zip(corners[last:], lift)]
        faces = [(row * sides + i, row * sides + (i + 1) % sides, (row + 1) * sides + (i + 1) % sides, (row + 1) * sides + i) for row in range(len(rings) - 1) for i in range(sides)]
        if low == "face":
            faces.append(tuple(range(sides))[::-1])
        last = (len(rings) - 1) * sides
        if high == "face":
            faces.append(tuple(range(last, last + sides)))
        elif high is not None:  # a middle point at this height
            corners.append((0, 0, high))
            faces += [(last + i, last + (i + 1) % sides, len(corners) - 1) for i in range(sides)]
        self.add(name, corners, faces)

    def build(self, name, location=(0, 0, 0), turn=0.0, spread=1.0):
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(self.corners, [], self.faces)
        mesh.update()
        # A map as many models come with: every face as large as it is, somewhere on the picture.
        layer = mesh.uv_layers.new(name="UVMap").data
        for face in mesh.polygons:
            axis = max(range(3), key=lambda one: abs(face.normal[one]))
            across = [one for one in range(3) if one != axis]
            for loop, vertex in zip(face.loop_indices, face.vertices):
                co = mesh.vertices[vertex].co
                layer[loop].uv = [round(0.36 + 0.42 * spread * co[one] if one != 2 else 0.05 + 0.55 * spread * co[one], 2) for one in across]
        obj = bpy.data.objects.new(name, mesh)
        obj.location = location
        obj.rotation_euler.z = math.radians(turn)
        bpy.context.scene.collection.objects.link(obj)
        return obj


# The broken end of the pillar: how far each corner of its last ring lies above the first.
BREAK = (0.0, 0.1, 0.24, 0.3, 0.2, 0.26, 0.1, -0.04)


def add_pillar():
    made = Parts()
    made.box("plinth", (-0.45, -0.45, 0), (0.45, 0.45, 0.2))
    made.lathe("shaft", [(0.42, 0.2), (0.42, 0.3), (0.33, 0.38), (0.3, 1.3)], low="face", high=1.36, lift=BREAK)
    made.lathe("band", [(0.31, 0.72), (0.38, 0.72), (0.38, 0.86), (0.305, 0.86)])
    return made.build("Pillar"), made.names


def add_block():
    made = Parts()
    made.lathe("stone", [(0.32, 0), (0.32, 0.26), (0.27, 0.34)], sides=4, low="face", high="face")
    return made.build("Block", BLOCK_AT, 25), made.names


def add_well():
    made = Parts()
    made.lathe("wall", [(0.6, 0), (0.6, 0.55), (0.45, 0.55), (0.45, 0.2)], sides=8)
    made.lathe("water", [(0.45, 0.3)], sides=8, low=None, high="face")
    for x in (-0.52, 0.52):
        made.box("wood", (x - 0.06, -0.06, 0.55), (x + 0.06, 0.06, 1.4))
    made.box("wood", (-0.46, -0.05, 1.2), (0.46, 0.05, 1.3))
    for side in (-1, 1):
        made.box("roof", (side * 0.35 - 0.46, -0.45, 1.56), (side * 0.35 + 0.46, 0.45, 1.63), turn=side * math.radians(38))
    return made.build("Well", WELL_AT), made.names


def add_bucket():
    made = Parts()
    made.lathe("wood", [(0.13, 0), (0.17, 0.3), (0.145, 0.3), (0.12, 0.05)], sides=6, low="face", high="face")
    made.lathe("hoop", [(0.158, 0.18), (0.172, 0.18), (0.178, 0.23), (0.162, 0.23)], sides=6)
    return made.build("Bucket", BUCKET_AT, spread=2.4), made.names


def new_material():
    """One material with the picture in it. The picture is packed, so nothing is lost when the file moves."""
    material = bpy.data.materials.new("Palette")
    tree = material.node_tree
    node = tree.nodes.new("ShaderNodeTexImage")
    node.location = (-320, 300)
    node.image = bpy.data.images.load(str(ASSETS / PICTURE))
    node.image.pack()
    node.image.filepath = f"//{PICTURE}"
    shader = tree.nodes["Principled BSDF"]
    shader.inputs["Roughness"].default_value = 0.9
    tree.links.new(node.outputs["Color"], shader.inputs["Base Color"])
    tree.nodes.active = node
    return material


def build_starter():
    common.reset_scene()
    common.write_png(ASSETS / PICTURE, pictures.palette())
    pillar, _names = add_pillar()
    block, _names = add_block()
    well, _names = add_well()
    bucket, _names = add_bucket()
    block.data.materials.append(new_material())
    put(block, lambda face: "moss" if face.normal.z > 0.9 else "light stone" if face.normal.z > 0.3 else "stone")
    bpy.context.view_layer.update()
    return [pillar, block, well, bucket]


def put(obj, color_of):
    """Every face as a point on the color that `color_of` gives for the face. It can say None, and the face stays."""
    layer = obj.data.uv_layers.active.data
    for face in obj.data.polygons:
        if color := color_of(face):
            for loop in face.loop_indices:
                layer[loop].uv = pictures.palette_place(color)


# What a learner does, with the operators of the keys.

# The three triangles of the broken end that get moss, by their numbers after the plinth and the rest of the shaft.
MOSS = (32, 33, 34)


def pillar_group(number, name):
    return "moss" if number in MOSS else name


def link_material(objects, source):
    """Clicks on the objects, Shift + click on the one with the material, Ctrl + L and Link Materials."""
    facts.click(source)
    for obj in objects:
        obj.select_set(True)
    bpy.ops.object.make_links_data(type="MATERIAL")


def open_uv_editing(*objects):
    """The workspace UV Editing with these objects in Edit Mode, and Sticky Selection Mode on Disabled."""
    facts.click(objects[0])
    for obj in objects:
        obj.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.context.scene.tool_settings.uv_sticky_select_mode = "DISABLED"
    bpy.ops.mesh.select_mode(type="FACE")


def over_uv_editor(operator, value):
    """A key with the mouse over the UV Editor. The window goes back to Layout after it, and that leaves Edit Mode."""
    screen = bpy.data.workspaces["UV Editing"].screens[0]
    area = next(area for area in screen.areas if area.type == "IMAGE_EDITOR")
    region = next(region for region in area.regions if region.type == "WINDOW")
    with bpy.context.temp_override(window=bpy.context.window_manager.windows[0], screen=screen, area=area, region=region):
        operator(value=value)
    bpy.ops.object.mode_set(mode="EDIT")


def pick(obj, numbers=None):
    """Selects these faces, or all."""
    mesh = bmesh.from_edit_mesh(obj.data)
    for vert in mesh.verts:
        vert.select = False
    mesh.select_flush(False)
    for face in mesh.faces:
        face.select_set(numbers is None or face.index in numbers)
    bmesh.update_edit_mesh(obj.data)


def linked(obj, number):
    """L with the mouse over a face."""
    pick(obj, [number])
    bpy.ops.mesh.select_linked(delimit=set())


def places(obj) -> list:
    mesh = bmesh.from_edit_mesh(obj.data)
    layer = mesh.loops.layers.uv.active
    return [[tuple(loop[layer].uv) for loop in face.loops] for face in mesh.faces]


def to_a_point():
    """S, 0 and Enter over the UV Editor."""
    over_uv_editor(bpy.ops.transform.resize, (0, 0, 0))


def move_to(obj, color, start):
    """G over the UV Editor, until the dot that was at `start` lies on a color."""
    here = Vector(pictures.palette_place(color))
    over_uv_editor(bpy.ops.transform.translate, (*(here - Vector(start)), 0))
    return tuple(here)


# What the pillar looks like after each step that changes it. UV Editing starts in Solid view, which leaves pictures out.
SHAPE_AFTER = {"s2": "solid", "s3": "bare", "s6": "linked", "s8": "solid", "s11": "linked", "s12": "one", "s13": "stone", "s15": "dark", "s17": "banded", "s19": "done"}


def follow_steps(seen=lambda step, pillar: None):
    """The steps in their order. `seen` is called after each step that has something to compare."""
    facts.load_starter({"id": LESSON_ID, "starter": "starter.blend"})
    pillar, block = bpy.data.objects["Pillar"], bpy.data.objects["Block"]
    bpy.context.view_layer.update()
    for step in ("s2", "s3"):
        seen(step, pillar)
    facts.click(block)
    seen("s4", pillar)
    facts.click(block)
    pillar.select_set(True)
    seen("s5", pillar)
    link_material([pillar], block)
    seen("s6", pillar)
    facts.click(pillar)
    seen("s7", pillar)
    open_uv_editing(pillar)
    bpy.ops.mesh.select_mode(type="VERT")
    seen("s8", pillar)
    seen("s9", pillar)
    bpy.ops.mesh.select_mode(type="FACE")
    pick(pillar)
    seen("s10", pillar)
    seen("s11", pillar)
    to_a_point()
    seen("s12", pillar)
    at = move_to(pillar, "stone", places(pillar)[0][0])
    seen("s13", pillar)
    linked(pillar, 0)
    seen("s14", pillar)
    move_to(pillar, "dark stone", at)
    seen("s15", pillar)
    linked(pillar, len(pillar.data.polygons) - 1)
    seen("s16", pillar)
    move_to(pillar, "iron", at)
    seen("s17", pillar)
    pick(pillar, MOSS)
    seen("s18", pillar)
    move_to(pillar, "moss", at)
    seen("s19", pillar)
    bpy.ops.object.mode_set(mode="OBJECT")
    seen("s20", pillar)
    return pillar


# The exercise as the last hint makes it: a color for each loose part.
WELL = {"wall": "stone", "water": "water", "wood": "wood", "roof": "brick"}
BUCKET = {"wood": "light wood", "hoop": "iron"}


def names_of(add):
    """The name of the part that each face is in."""
    common.reset_scene()
    return add()[1]


def color_parts(obj, names, colors):
    """In Edit Mode: everything to a point, then each part onto its color."""
    pick(obj)
    to_a_point()
    at = places(obj)[0][0]
    for color in dict.fromkeys(colors.values()):
        pick(obj, [number for number, name in enumerate(names) if colors[name] == color])
        move_to(obj, color, at)


def finished(well=WELL, bucket=BUCKET):
    """The starter with the well and the bucket done."""
    parts = names_of(add_well), names_of(add_bucket)
    facts.load_starter({"id": LESSON_ID, "starter": "starter.blend"})
    objects = [bpy.data.objects[name] for name in ("Well", "Bucket")]
    link_material(objects, bpy.data.objects["Block"])
    for obj, names, colors in zip(objects, parts, (well, bucket)):
        open_uv_editing(obj)
        color_parts(obj, names, colors)
        bpy.ops.object.mode_set(mode="OBJECT")
    return objects


# The shapes for the site.

OBJECTS = {"pillar": add_pillar, "block": add_block, "well": add_well, "bucket": add_bucket}


def build_shapes():
    common.reset_scene()
    joined = {name: add() for name, add in OBJECTS.items()}
    bpy.context.view_layer.update()
    corners, faces, groups, owners, spans = [], [], {}, {}, {}
    for name, (obj, parts) in joined.items():
        first = len(corners)
        corners += [tuple(obj.matrix_world @ vert.co) for vert in obj.data.vertices]
        spans[name] = range(first, len(corners))
        for face, part in zip(obj.data.polygons, parts):
            part = pillar_group(face.index, part) if name == "pillar" else "block" if name == "block" else f"{name}_{part}"
            groups.setdefault(part, []).append(len(faces))
            if part not in owners.setdefault(name, []):
                owners[name].append(part)
            faces.append([first + vertex for vertex in face.vertices])
    counts = {name: len(obj.data.polygons) for name, (obj, _parts) in joined.items()}

    paints, maps = {}, {}
    empty = [[(0, 0)] * len(face) for face in faces]

    def seen(step, pillar):
        shape = SHAPE_AFTER.get(step)
        if shape is None or shape == "solid":
            return
        block = bpy.data.objects["Block"]
        here = places(pillar) if pillar.mode == "EDIT" else common.uvs_of(pillar.data)
        name = next((name for name, known in maps.items() if known[: counts["pillar"]] == here), f"map_{len(maps) + 1}")
        maps[name] = [*here, *common.uvs_of(block.data), *empty[counts["pillar"] + counts["block"] :]]
        paint = common.paint_of(block.active_material, block, image="palette", uv=name)
        paints[shape] = {part: paint for part in [*(owners["pillar"] if pillar.data.materials else []), "block"]}

    follow_steps(seen)
    colors = {name: code for row in pictures.PALETTE for name, code in row}
    paints["well"] = {
        f"{name}_{part}": {"color": colors[color], "metallic": 0, "roughness": 0.9} for name, own in (("well", WELL), ("bucket", BUCKET)) for part, color in own.items()
    }
    mesh = bpy.data.meshes.new("Props")
    mesh.from_pydata(corners, [], faces)

    def only(*names):
        return [at if any(number in spans[name] for name in names) else (0.0, 0.0, 0.0) for number, at in enumerate(corners)]

    # The exercise has a picture of its own, so it stands in the middle of that.
    well = [at if at == (0.0, 0.0, 0.0) else (at[0] - WELL_AT[0] + 0.1, at[1] - WELL_AT[1] + 0.2, at[2]) for at in only("well", "bucket")]
    shapes = {shape: only("pillar", "block") for shape in dict.fromkeys(SHAPE_AFTER.values())} | {"well": well}
    images = {"palette": common.picture_of(pictures.palette(), 64)}
    return (mesh, shapes, groups), {"objects": owners, "paints": paints, "images": images, "uvs": maps, "apart": ["well"]}


def export(path):
    parts, more = build_shapes()
    common.export_build(path, *parts, **more)


def prove(lesson):
    build = json.loads((ASSETS / "build.json").read_text())
    return [*prove_steps(lesson, build), *prove_checks(lesson), *prove_facts(lesson)]


def prove_steps(lesson, build):
    """The selection, the UV Editor and the Material tab of each step are what Blender has then."""
    steps = {step["id"]: step for step in lesson["steps"]}
    panel = panels.Follow(lesson)
    on_map, now = [], "solid"

    def seen(key, pillar):
        nonlocal now
        step = steps[key]
        now = SHAPE_AFTER.get(key, now)
        if step["model"] != now:
            common.fail(f"step {key} shows {step['model']}, and the pillar is at {now}")
        if pillar.mode == "OBJECT":
            common.assert_objects_selected(step, {"pillar": "Pillar", "block": "Block"}, f"step {key}")
        else:
            common.assert_uv(build, step, pillar, f"step {key}")
            on_map.append(key)
        if key in ("s4", "s6"):
            panel.seen(key)

    pillar = follow_steps(seen)
    shader().inputs["Base Color"].show_expanded = True
    image_node().interpolation = "Closest"
    panel.seen("s21")
    return [f"steps {', '.join(on_map)} have the UV map and the selection of Blender", panel.done()]


def shader():
    return bpy.data.materials["Palette"].node_tree.nodes["Principled BSDF"]


def image_node():
    return bpy.data.materials["Palette"].node_tree.nodes["Image Texture"]


def well_places(well) -> list:
    """The corners by which the check knows the well: the foot of the wall and the outer and the highest corners of the roof."""
    low = [vert.co for vert in well.data.vertices if vert.co.z < 0.001]
    out = max(abs(vert.co.x) for vert in well.data.vertices)
    top = max(vert.co.z for vert in well.data.vertices)
    roof = [vert.co for vert in well.data.vertices if abs(vert.co.x) > out - 0.05 or vert.co.z > top - 0.001]
    return [[round(value, 3) for value in at] for at in (*low, *roof)]


def prove_checks(lesson):
    proofs = studio.Proofs(lesson)
    good, bad = proofs.good, proofs.bad
    material, squares_well, squares_bucket, four, two, apart = "The well and the bucket", "Each face of the well", "Each face of the bucket", "The well has", "The bucket has", "Stone, wood"

    well, _bucket = finished()
    known = next(check["places"] for check in lesson["checks"] if check["rule"] == "corners_in_place")
    if known != well_places(well):
        common.fail(f"the check knows the well by other corners: {well_places(well)}")
    good("the well and the bucket as in the last hint")
    image_node().interpolation = "Closest"
    good("with Closest")
    well, _bucket = finished({**WELL, "wall": "sand", "roof": "red cloth"}, {"wood": "gold", "hoop": "dark wood"})
    good("other colors")
    facts.click(well)
    bpy.ops.object.mode_set(mode="EDIT")
    good("still in Edit Mode")
    bpy.ops.object.mode_set(mode="OBJECT")
    layer = well.data.uv_layers.active.data
    for loop, by in zip(well.data.polygons[0].loop_indices, ((-0.1, -0.1), (0.1, -0.1), (0.1, 0.1), (-0.1, 0.1))):
        layer[loop].uv = Vector(layer[loop].uv) + Vector(by)
    good("a face that is small in its square, and not a point")

    follow_steps()
    bad("the steps, and nothing done to the well", material, squares_well, squares_bucket, four, two, apart)
    link_material([bpy.data.objects[name] for name in ("Well", "Bucket")], bpy.data.objects["Block"])
    bad("only the material on both", squares_well, squares_bucket, four, two, apart)
    pillar = bpy.data.objects["Pillar"]
    for name in ("Well", "Bucket"):
        bpy.data.objects[name].name = f"Old {name}"
    pillar.name = "Well"
    bad("the pillar with the name Well", "Objects named Well", "It is still the well", material, squares_bucket, two, apart, silent="No object")
    bpy.data.objects["Block"].name = "Bucket"
    bad("the pillar and the block with the names of the well and the bucket", "It is still the well", apart)

    well, bucket = finished()
    bucket.data.materials[0] = bucket.data.materials[0].copy()
    bad("a copy of the material on the bucket", material)
    well, bucket = finished()
    link_material([bucket], bpy.data.objects["Block"])
    well.data.materials[0].node_tree.nodes["Image Texture"].image = bpy.data.images.new("Other", 64, 64)
    bad("another picture", material)
    finished({name: "stone" if color == "brick" else color for name, color in WELL.items()})
    bad("three colors on the well", four, apart)
    parts = names_of(add_well)
    well, _bucket = finished()
    # Without L on the second post and on the beam, they stay as everything was before.
    open_uv_editing(well)
    pick(well, [number for number, name in enumerate(parts) if name == "wood"][6:])
    move_to(well, "stone", pictures.palette_place("wood"))
    bpy.ops.object.mode_set(mode="OBJECT")
    bad("one post and the beam are still stone", apart)
    finished(bucket={"wood": "wood", "hoop": "wood"})
    bad("one color on the bucket", two)

    # With Sticky Selection Mode as it is in a new file, the faces beside those that move come along.
    well, _bucket = finished()
    open_uv_editing(well)
    bpy.context.scene.tool_settings.uv_sticky_select_mode = "SHARED_LOCATION"
    parts = names_of_faces(well)
    pick(well, [number for number, name in enumerate(parts) if name == "wall" and number % 3 == 0])
    move_to(well, "moss", pictures.palette_place("stone"))
    bpy.ops.object.mode_set(mode="OBJECT")
    bad("some faces of the wall moved without Disabled", squares_well)
    return proofs


def names_of_faces(well):
    """The parts of the well again, by the loose piece that a face is in."""
    made = Parts()
    made.lathe("wall", [(0.6, 0), (0.6, 0.55), (0.45, 0.55), (0.45, 0.2)], sides=8)
    return ["wall"] * len(made.names) + ["other"] * (len(well.data.polygons) - len(made.names))


def prove_facts(lesson):
    keys, expect = facts.Keys(), facts.expect
    said = {step["id"]: step["text"] for step in lesson["steps"]}
    lines = [
        expect("Ctrl + L in Object Mode", keys.on("Object Mode", "L", ctrl=True), ["VIEW3D_MT_make_links"]),
        expect("the row of that menu", bpy.ops.object.make_links_data.get_rna_type().properties["type"].enum_items["MATERIAL"].name, "Link Materials"),
        expect("L in Edit Mode", keys.on("Mesh", "L"), ["mesh.select_linked_pick"]),
        expect("S and G in the UV Editor", [keys.on("UV Editor", key) for key in ("S", "G")], [["transform.resize"], ["transform.translate"]]),
        expect("the first of Sticky Selection Mode", bpy.types.ToolSettings.bl_rna.properties["uv_sticky_select_mode"].enum_items["DISABLED"].name, "Disabled"),
    ]
    # Where the text says that a color is.
    order = ["first", "second", "third", "fourth"]
    for key, name, words in (("s13", "stone", "second square of the top row"), ("s15", "dark stone", "third square of the top row"), ("s17", "iron", "first square of the bottom row"), ("s19", "moss", "second square of the second row")):
        row, column = next((row, column) for row, line in enumerate(pictures.PALETTE) for column, (color, _code) in enumerate(line) if color == name)
        found = f"{order[column]} square of the {'top' if row == 0 else 'bottom' if row == 3 else order[row]} row"
        expect(f"where {name} is", found, words)
        if words not in said[key]:
            common.fail(f"step {key} does not say {words}")
    # A new file drags the faces beside the moss along, and Disabled does not.
    moved = {}
    for mode in ("SHARED_LOCATION", "DISABLED"):
        pillar = follow_steps()
        open_uv_editing(pillar)
        bpy.context.scene.tool_settings.uv_sticky_select_mode = mode
        pick(pillar, MOSS)
        before = places(pillar)
        move_to(pillar, "sand", pictures.palette_place("moss"))
        moved[mode] = sum(one != other for one, other in zip(before, places(pillar)))
        bpy.ops.object.mode_set(mode="OBJECT")
    expect("faces that move with the three of the moss, when all are apart on the map", moved, {"SHARED_LOCATION": 3, "DISABLED": 3})
    for mode, faces in (("SHARED_LOCATION", True), ("DISABLED", False)):
        pillar = follow_steps()
        open_uv_editing(pillar)
        pick(pillar)
        to_a_point()
        bpy.context.scene.tool_settings.uv_sticky_select_mode = mode
        pick(pillar, MOSS)
        before = places(pillar)
        move_to(pillar, "sand", before[0][0])
        moved[mode] = sum(one != other for one, other in zip(before, places(pillar)))
        bpy.ops.object.mode_set(mode="OBJECT")
        expect(f"with {mode} more than 3 faces move", moved[mode] > 3, faces)
    lines.append(f"faces that move with 3 of the pillar: {moved}")
    lines.append(expect("the picture of the starter is packed", bool(image_node().image.packed_file), True))
    lines.append(facts.gray_in_solid_view("UV Editing", bpy.data.materials["Palette"]))
    return lines


def main():
    ASSETS.mkdir(parents=True, exist_ok=True)
    studio.write_lesson_files(LESSON_ID, build_starter, export, prove, {}, limits=(80_000, 0))
    common.write_png(ASSETS / PICTURE, pictures.palette())


if __name__ == "__main__":
    main()
