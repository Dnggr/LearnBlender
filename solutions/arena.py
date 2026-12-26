"""The arena of the project 9-08: its starter file, the plan of the lesson stage by stage, its light and its camera.

The pieces are those of `ruins.py`, with two new ones: a wall that is broken at the top, and a banner. All of them have a
UV map in which every face is a point on one color of the palette of 9-06, and no material yet: that is a step.

    arena.starter()                     what the button Load starter file gives
    arena.plan(until="towers")          the plan up to one of its stages, see STAGES
"""

import importlib.util
import math
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector, noise

import animating
import common
import facts
import ground
import pictures
import rigging
import ruins
import studio

PICTURE = common.repo_root() / "lessons" / "assets" / "9-06-color-palette" / "palette.png"
KIT = ("Wall", "BrokenWall", "Floor", "GateWall", "TowerWall", "Pillar", "Banner")
RUINS = "Ruins"
# The free middle for the fight, and the ring in which the rubble may lie.
FREE, RUBBLE = 4.0, 5.8
# The top of the broken wall, from its right end to its left one, along X and Z.
BREAK = [(2, 0.7), (1.7, 0.85), (1.45, 0.75), (1.2, 1.15), (0.85, 1.3), (0.6, 1.25), (0.35, 1.7), (0, 1.8)]


def colored(obj, color_of):
    """Gives a mesh a UV map in which each face is a point on a color of the palette, and takes its material away."""
    layer = (obj.data.uv_layers.active or obj.data.uv_layers.new(name="UVMap")).data
    for face in obj.data.polygons:
        for loop in face.loop_indices:
            layer[loop].uv = pictures.palette_place(color_of(face))
    obj.data.materials.clear()
    return obj


def broken_wall(name="BrokenWall"):
    """As long and as thick as a wall. Its top is a slope with teeth, 1.8 m high at its left end and 0.7 m at its right one."""
    return ruins.new(name, ruins._plain(ruins.prism([(0, 0), (2, 0), *BREAK], 0, 0.5)), turned=False)


def banner(name="Banner"):
    """A cloth of 1 x 2.6 m on a bar. Its back is at Y 0, so it hangs flat on a wall. The origin is in the middle of its top."""
    outline = [(-0.5, -2.2), (0, -2.6), (0.5, -2.2), (0.5, -0.1), (-0.5, -0.1)]
    bm = ruins.prism(outline, -0.06, -0.02)
    bar = ruins.prism([(-0.62, -0.1), (0.62, -0.1), (0.62, 0), (-0.62, 0)], -0.1, 0)
    for face in bm.faces:
        face.material_index = 1
    # A gold stripe across the cloth, a little in front of it.
    bm.faces.new([bm.verts.new((x, -0.065, z)) for x, z in ((-0.5, -1.75), (0.5, -1.75), (0.5, -1.6), (-0.5, -1.6))]).material_index = 2
    corners = {vert: bm.verts.new(vert.co) for vert in bar.verts}
    for face in bar.faces:
        bm.faces.new([corners[vert] for vert in face.verts]).material_index = 0
    bar.free()
    return ruins.new(name, bm, turned=False)


def kit() -> dict:
    """The pieces at the origin, with their colors and without a material."""
    made = {
        "Wall": ruins.wall(),
        "BrokenWall": broken_wall(),
        "Floor": ruins.floor(),
        "GateWall": ruins.gate_wall(),
        "TowerWall": ruins.tower_wall(panel=True),
        "Pillar": ruins.pillar(),
        "Banner": banner(),
    }
    looks = {
        "Wall": lambda face: "light stone" if face.normal.z > 0.9 and face.center.z > 1.9 else "stone" if abs(face.normal.y) > 0.9 else "dark stone",
        "BrokenWall": lambda face: ("moss" if face.center.x < 0.7 else "light stone") if face.normal.z > 0.3 else "stone",
        "Floor": lambda face: "dark stone" if 0.3 < face.normal.z < 0.9 else "stone",
        "GateWall": lambda face: "light stone" if face.normal.z > 0.9 and face.center.z > 3.9 else "stone" if abs(face.normal.y) > 0.9 else "dark stone",
        "TowerWall": lambda face: "light stone" if face.normal.z > 0.9 and face.center.z > 5.9 else "stone" if abs(face.normal.y) > 0.9 else "dark stone",
        "Pillar": lambda face: "light stone" if face.normal.z > 0.3 else "stone",
        "Banner": lambda face: ("dark wood", "red cloth", "gold")[face.material_index],
    }
    for name, obj in made.items():
        colored(obj, looks[name])
        for face in obj.data.polygons:
            face.material_index = 0
    return made


def land(name="Ground"):
    """20 x 20 m, flat in the middle. High hills on the left, low ones on the right, open at the front and behind the gate."""
    obj = ground.sheet(name=name)
    for up, reach, test in (
        (3.2, 4.5, lambda x, y: (x < -9.9 and y > -6.5) or (y > 9.9 and x < -4.5)),
        (1.4, 4, lambda x, y: (x > 9.9 and y > -7.5) or (y > 9.9 and x > 4.5)),
    ):
        ground.pick(test)
        ground.pull(up, reach)
    bpy.ops.object.mode_set(mode="OBJECT")
    for vert in obj.data.vertices:
        far = max(0, min(1, (vert.co.xy.length - 6.5) / 2))
        vert.co.z += 0.25 * far * noise.noise(Vector((vert.co.x * 0.45, vert.co.y * 0.45, 3))) * min(1, vert.co.z + 0.3)
        vert.co = [round(value, 3) for value in vert.co]
    bpy.ops.object.shade_smooth()

    def look(face):
        rough = 0.35 * noise.noise(Vector((face.center.x * 0.5, face.center.y * 0.5, 1)))
        return "moss" if face.center.z + rough > 1.1 else "dry moss" if face.center.z + rough > 0.22 else "sand"

    colored(obj, look)
    obj.vertex_groups.new(name="Rubble").add([vert.index for vert in obj.data.vertices if vert.co.xy.length > RUBBLE and not abs(vert.co.x) < 1.5], 1, "REPLACE")
    return obj


def stone(name="Stone"):
    """A block of rubble with straight sides, about 0.5 m long."""
    corners = [(-0.27, -0.13, -0.1), (0.2, -0.19, -0.12), (0.27, 0.12, -0.1), (-0.2, 0.17, -0.12), (-0.22, -0.12, 0.13), (0.16, -0.15, 0.17), (0.2, 0.1, 0.12), (-0.12, 0.14, 0.15)]
    bm = bmesh.new()
    for corner in corners:
        bm.verts.new(corner)
    bmesh.ops.convex_hull(bm, input=bm.verts)
    bmesh.ops.join_triangles(bm, faces=bm.faces, angle_face_threshold=0.35, angle_shape_threshold=3)
    return colored(animating.made(name, bm, {"color": ruins.STONE}), lambda face: "light stone" if face.normal.z > 0.6 else "stone")


def figure(name="Figure", tall=1.8):
    """The fighter of level 5 in his stance, with his sword and his shield, as one gray mesh with his feet on the origin."""
    there = set(bpy.context.scene.objects)
    rigging.complete(**rigging.STANCE)
    bpy.context.view_layer.update()
    depsgraph = bpy.context.evaluated_depsgraph_get()
    bm = bmesh.new()
    for part in ("Fighter", "Sword", "Shield"):
        body = bpy.data.objects[part]
        shown = bpy.data.meshes.new_from_object(body.evaluated_get(depsgraph))
        shown.transform(body.matrix_world)
        bm.from_mesh(shown)
        if part == "Fighter":
            low, high = (pick(vert.co.z for vert in shown.vertices) for pick in (min, max))
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    for obj in set(bpy.context.scene.objects) - there:
        bpy.data.objects.remove(obj)
    middle = sum((Vector(vert.co) for vert in mesh.vertices), Vector()) / len(mesh.vertices)
    for vert in mesh.vertices:
        vert.co = [round(value * tall / (high - low), 3) for value in (vert.co.x - middle.x, vert.co.y - middle.y, vert.co.z - low)]
    mesh.name = name
    mesh.materials.clear()
    mesh.materials.append(studio._material("Gray", "#A9ACB0", 0.8))
    for face in mesh.polygons:
        face.material_index = 0
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def palette():
    """The material of 9-06, with the picture packed."""
    found = bpy.data.materials.get("Palette")
    if found:
        return found
    material = bpy.data.materials.new("Palette")
    tree = material.node_tree
    node = tree.nodes.new("ShaderNodeTexImage")
    node.location = (-320, 300)
    node.image = bpy.data.images.load(str(PICTURE))
    node.image.pack()
    node.image.filepath = "//palette.png"
    shader = tree.nodes["Principled BSDF"]
    shader.inputs["Roughness"].default_value = 0.9
    tree.links.new(node.outputs["Color"], shader.inputs["Base Color"])
    tree.nodes.active = node
    return material


# Where the pieces wait in the starter file: in a row in front of the ground, and the stone beside it.
SHELF = {"Wall": (-9, -13, 0), "BrokenWall": (-6, -13, 0), "Floor": (-3, -12, 0), "GateWall": (0, -13, 0), "TowerWall": (5, -13, 0), "Pillar": (10, -13, 0), "Banner": (12.5, -13, 2.6)}
STONE_AT = (8, -8.5, 0.12)
# The plan. Each stage says where its pieces go: the piece, its Location, and its Rotation Z in degrees, or all three angles.
FLOORS = [(x, y, 0) for y in (4, 2, 0, -2) for x in (-4, -2, 0, 2) if (x, y) not in ((2, 4), (-4, -2))]
LAYOUT = {
    "floor": [("Floor", at, 0) for at in FLOORS],
    "gate": [("GateWall", (-2, 6, 0), 0), ("Floor", (-2, 6, 0), 0), ("Floor", (0, 6, 0), 0)],
    "back": [("TowerWall", (-6, 6, 0), 0), ("Wall", (-2, 6, 4), 0), ("BrokenWall", (0, 6, 4), 0), ("Wall", (2, 6, 0), 0), ("Wall", (4, 6, 0), 0), ("Wall", (2, 6, 2), 0), ("BrokenWall", (4, 6, 2), 0)],
    "high": [*(("Wall", (-6, y, 0), 90) for y in (4, 2, 0, -2)), *(("Wall", (-6, y, 2), 90) for y in (4, 2))],
    "ends": [("BrokenWall", (-6.5, 2, 2), -90), ("BrokenWall", (-6.5, -2, 0), -90)],
    "low": [("BrokenWall", (6, 6, 0), -90), ("Pillar", (6, 1, 0), 0), ("Pillar", (6, -3, 0), 0), ("Pillar", (-5.5, -4, 0), (90, 0, 60))],
    "banners": [("Banner", (-4, 6.1, 3.6), 0), ("Banner", (3, 6, 3.6), 0)],
}
# The rope over the gate: half its length, the middle between its ends, and how far the two inner handles go down.
ROPE, ROPE_AT, PULLS, ROPE_DEPTH = 2.1, (0, 5.96, 3.9), (2, 1), 0.05
# The rubble: how far two stones are apart, the seed, and the smallest and largest size.
DISTANCE, SEED, SIZES, TURN = 1.7, 3, (0.5, 1.7), 6.28
SUN, SUN_TURN, SUN_WARM, SUN_ANGLE = 6.0, (68, 0, 56), 4000, 1.5
SKY, SKY_STRENGTH = "#94B4D8", 0.5
CAMERA, CAMERA_TURN, LENS = (4, -15, 3.4), (85, 0, 14), 35
SIZE = (1920, 1080)
LOOK = "AgX - Medium High Contrast"


def starter() -> list:
    common.reset_scene()
    body = figure()
    pieces = kit()
    made = [land(), stone()]
    for obj in made:
        obj.data.materials.append(palette())
    made[1].location = STONE_AT
    for name, at in SHELF.items():
        pieces[name].location = at
    bpy.context.view_layer.update()
    return [*pieces.values(), body, made[1], made[0]]


def sort():
    """Every piece selected, then M > New Collection."""
    held = bpy.data.collections.new(RUINS)
    bpy.context.scene.collection.children.link(held)
    for name in KIT:
        move_to_ruins(bpy.data.objects[name])


def move_to_ruins(obj):
    for old in list(obj.users_collection):
        old.objects.unlink(obj)
    bpy.data.collections[RUINS].objects.link(obj)


def color():
    for name in KIT:
        bpy.data.objects[name].data.materials.append(palette())


def place(name, at, turn=0):
    """The piece itself goes to its first place. After that, each place gets a linked copy, as with Alt + D."""
    obj = bpy.data.objects[name]
    if "placed" in obj:
        obj = ruins.copy(obj)
        move_to_ruins(obj)
    obj["placed"] = 1 + max((other.get("placed", 0) for other in bpy.context.scene.objects), default=0)
    obj.location = at
    obj.rotation_euler = [math.radians(angle) for angle in (turn if isinstance(turn, tuple) else (0, 0, turn))]
    return obj


def placed_last() -> str:
    """The name of the piece that was placed last, which is still selected in Blender."""
    return max((obj for obj in bpy.context.scene.objects if "placed" in obj), key=lambda obj: obj["placed"]).name


def bow():
    """Add > Curve > Bezier with the numbers of the plan in its panel (lesson 9-03)."""
    curves = lesson("9-03-curves")
    curves.added()
    curves.placed(ROPE, ROPE_AT)


def line(begin=True):
    """The rope as a line: the two inner handles go down. Without `begin` the bow is there already."""
    if begin:
        bow()
    curves = lesson("9-03-curves")
    obj = curves.bracket()
    curves.opened()
    curves.click(0, "right_handle")
    curves.move("Z", -PULLS[0])
    curves.click(1, "left_handle")
    curves.move("Z", -PULLS[1])
    bpy.ops.object.mode_set(mode="OBJECT")
    return obj


def thick():
    """The line gets its thickness and its name, goes into the collection and becomes a mesh."""
    obj = bpy.context.view_layer.objects.active
    obj.name = "Rope"
    obj.data.resolution_u, obj.data.bevel_depth, obj.data.bevel_resolution, obj.data.use_fill_caps = 10, ROPE_DEPTH, 1, True
    move_to_ruins(obj)
    facts.click(obj)
    bpy.ops.object.convert(target="MESH")
    return obj


def rope():
    """The rope gets the material of the pieces, and its whole map goes to the color of bone."""
    obj = bpy.data.objects["Rope"]
    colored(obj, lambda face: "bone").data.materials.append(palette())
    return obj


def scatter(realize=True, distance=DISTANCE, seed=SEED, sizes=SIZES, model="Stone", group="Rubble", name="Ground"):
    """The nodes of lesson 9-05 on the ground."""
    it = lesson("9-05-scatter-nodes").Scatter(bpy.data.objects[name])
    it.name("Scatter stones")
    it.points()
    it.copies()
    it.model(model)
    it.join()
    it.even(distance, seed)
    if group:
        it.only(group)
    it.sizes(*sizes)
    it.turns([TURN] * 3)
    if realize:
        it.realize()
    return it


def count_stones() -> int:
    """How many stones lie on the ground, from the triangles that they add to it."""
    shown = bpy.data.objects["Ground"].evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    of = lambda mesh: sum(face.loop_total - 2 for face in mesh.polygons)  # noqa: E731
    return round((of(shown) - of(bpy.data.objects["Ground"].data)) / of(bpy.data.objects["Stone"].data))


def lesson(name):
    """The solution script of another lesson, for what its steps do."""
    spec = importlib.util.spec_from_file_location(name.replace("-", "_"), Path(__file__).with_name(f"{name}.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def camera():
    obj = studio.add_camera(CAMERA, CAMERA_TURN, LENS)
    bpy.context.scene.render.resolution_x, bpy.context.scene.render.resolution_y = SIZE
    return obj


def light():
    lamp = studio.add_light("Sun", (8, -4, 9), SUN_TURN, SUN, kind="SUN")
    lamp.data.use_temperature, lamp.data.temperature = True, SUN_WARM
    lamp.data.angle = math.radians(SUN_ANGLE)
    studio.set_world(SKY, SKY_STRENGTH)
    bpy.context.scene.view_settings.look = LOOK


# The stages of the plan in their order, and what each one does.
STAGES = {
    "start": lambda: None,
    "sorted": sort,
    "colored": color,
    **{stage: lambda stage=stage: [place(*one) for one in LAYOUT[stage]] for stage in LAYOUT},
    "bow": bow,
    "line": lambda: line(begin=False),
    "thick": thick,
    "rope": rope,
    "rubble": scatter,
    "camera": camera,
    "light": light,
}


def plan(until="light"):
    """The starter file with the plan done up to a stage."""
    starter()
    for stage, do in STAGES.items():
        do()
        # The figure stands on the floor from the stage after it.
        if stage == "gate":
            bpy.data.objects["Figure"].location = (0, 0, 0.2)
        if stage == until:
            break
    bpy.context.view_layer.update()
