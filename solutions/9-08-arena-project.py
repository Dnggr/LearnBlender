"""Builds the arena of lesson 9-08 as its plan does, builds other arenas too, proves the checks, exports to .fbx and renders.

Run it with `node scripts/run-blender.mjs solutions/9-08-arena-project.py`, then `npm run sync`. The scene itself is in
`arena.py`. `--no-renders` keeps the pictures that are there.

The page draws every piece lighter than it is in Blender (`LIGHT`): a wall is a box, an arch has fewer corners and a stone
has four. Only so the whole arena fits in one small file. The places are those of Blender, read from its objects.
"""

import json
import math
import re
import shutil
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))

import arena  # noqa: E402
import common  # noqa: E402
import facts  # noqa: E402
import ground  # noqa: E402
import pictures  # noqa: E402
import ruins  # noqa: E402
import shipping  # noqa: E402
import studio  # noqa: E402

LESSON_ID = "9-08-arena-project"
SHAPES = [stage for stage in arena.STAGES if stage not in ("sorted", "thick", "camera", "light")]
COLORS = {name: code for row in pictures.PALETTE for name, code in row}
GRAY = "gray"
# How far the mesh of the page may be from the one in Blender where a number points at it.
NEAR = 0.12


# The pieces as the page draws them


def _faces(bm, color_of) -> tuple[list, list]:
    """The corners of a mesh, and each face with the name of its color."""
    bm.verts.index_update()
    corners = [tuple(round(value, 2) for value in vert.co) for vert in bm.verts]
    faces = [(tuple(vert.index for vert in face.verts), color_of(face)) for face in bm.faces]
    bm.free()
    return corners, faces


def _by_side(face) -> str:
    face.normal_update()
    return "light stone" if face.normal.z > 0.3 else "stone"


def _light_tower():
    """Its front is where the sunken panel of the real one is, or the banner would be inside it."""
    corners, faces = _faces(ruins.prism([(0, 0), (4, 0), (4, 6), (0, 6)], 0.1, 1), _by_side)
    turns = [math.tau * (number + 0.5) / 6 for number in range(6)]
    round_ = [(2 + 0.6 * math.cos(turn), 4.4 + 0.6 * math.sin(turn)) for turn in turns]
    slits = [[(x - 0.1, 1.2), (x + 0.1, 1.2), (x + 0.1, 2.8), (x - 0.1, 2.8)] for x in (1, 3)]
    for outline in (round_, *slits):
        first = len(corners)
        corners += [(round(x, 2), 0.09, round(z, 2)) for x, z in outline]
        faces.append((tuple(range(first, len(corners))), "iron"))
    return corners, faces


def _light_gate():
    arch = [(1, 0), (1, 2.1), (1.3, 2.75), (2, 3), (2.7, 2.75), (3, 2.1), (3, 0)]
    return _faces(ruins.prism([(0, 0), *arch, (4, 0), (4, 4), (0, 4)], 0, 0.5), _by_side)


def _light_banner():
    cloth = [(-0.5, -0.06, -2.2), (0, -0.06, -2.6), (0.5, -0.06, -2.2), (0.5, -0.06, 0), (-0.5, -0.06, 0)]
    stripe = [(-0.5, -0.08, -1.75), (0.5, -0.08, -1.75), (0.5, -0.08, -1.6), (-0.5, -0.08, -1.6)]
    return [*cloth, *stripe], [((0, 1, 2, 3, 4), "red cloth"), ((5, 6, 7, 8), "gold")]


def _light_figure():
    """The figure of the starter with few triangles."""
    obj = bpy.data.objects["Figure"]
    copy = bpy.data.objects.new("Few", obj.data.copy())
    bpy.context.scene.collection.objects.link(copy)
    modifier = copy.modifiers.new("Decimate", "DECIMATE")
    modifier.ratio = 0.13
    bm = bmesh.new()
    bm.from_mesh(copy.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh())
    bpy.data.objects.remove(copy)
    return _faces(bm, lambda face: GRAY)


def light_models() -> dict:
    """The corners and the faces of each piece, in its own axes, as `_faces` gives them."""
    broken = [(2, 0.7), (1.2, 1.15), (0.6, 1.25), (0, 1.8)]
    return {
        "Wall": _faces(ruins.prism([(0, 0), (2, 0), (2, 2), (0, 2)], 0, 0.5), _by_side),
        "BrokenWall": _faces(ruins.prism([(0, 0), (2, 0), *broken], 0, 0.5), lambda face: "moss" if _by_side(face) == "light stone" else "stone"),
        "Floor": _faces(ruins.stacked((2, 2, 0), ((0, 0, 0), (0, 0, 0.2))), lambda face: "stone"),
        "GateWall": _light_gate(),
        "TowerWall": _light_tower(),
        "Pillar": _faces(ruins.stacked(ruins.PILLAR, ((0, 0, 0), (0.12, 0.12, 0.5), (0.12, 0.12, 2.5), (0, 0, 3))), lambda face: "stone"),
        "Banner": _light_banner(),
        # The last corner is the only one over the ground.
        "Stone": ([(-0.27, -0.1, -0.12), (0.27, -0.1, -0.12), (0, 0.2, -0.12), (0.02, 0, 0.17)], [((0, 2, 1), "stone"), ((0, 1, 3), "stone"), ((1, 2, 3), "light stone"), ((2, 0, 3), "light stone")]),
        "Figure": _light_figure(),
    }


def _light_ground():
    """Every second line of the ground, so its hills have squares of 2 m."""
    obj = bpy.data.objects["Ground"]
    count = ground.SQUARES + 1
    keep = range(0, count, 2)
    corners = [tuple(round(value, 1) for value in obj.data.vertices[row * count + column].co) for row in keep for column in keep]
    across = len(keep)
    faces = []
    for row in range(across - 1):
        for column in range(across - 1):
            first = row * across + column
            high = sum(corners[number][2] for number in (first, first + 1, first + across, first + across + 1)) / 4
            faces.append(((first, first + 1, first + across + 1, first + across), "moss" if high > 1.1 else "dry moss" if high > 0.22 else "sand"))
    return corners, faces


def _rope_tube(points: list, radius: float) -> list:
    """Three corners around each point of a line that runs along X."""
    return [(round(x, 2), round(y + radius * math.sin(turn), 2), round(z + radius * math.cos(turn), 2)) for x, y, z in points for turn in (0, 2.1, 4.2)]


ROPE_CUTS = 8
# The page draws one stone out of this many.
STONES = 3
TUBE = [(3 * cut + side, 3 * cut + (side + 1) % 3, 3 * cut + 3 + (side + 1) % 3, 3 * cut + 3 + side) for cut in range(ROPE_CUTS) for side in range(3)]


def _on_rope(pulls=arena.PULLS) -> list:
    """Places on the rope, from its left end to its right one, by the numbers of the plan."""
    half, (x, y, z) = arena.ROPE, arena.ROPE_AT
    # The two ends and between them the ends of the two handles, as (along, up).
    corners = ((-half, 0), (-half / 2, half / 2 - pulls[0]), (0, -pulls[1]), (half, 0))
    found = []
    for cut in range(ROPE_CUTS + 1):
        part = cut / ROPE_CUTS
        weights = ((1 - part) ** 3, 3 * (1 - part) ** 2 * part, 3 * (1 - part) * part**2, part**3)
        along, up = (sum(weight * corner[axis] for weight, corner in zip(weights, corners)) for axis in (0, 1))
        found.append((x + along, y, z + up))
    return found


def _stones() -> list:
    """Where each stone of the rubble is and how it is turned."""
    return [one.matrix_world.copy() for one in bpy.context.evaluated_depsgraph_get().object_instances if one.is_instance and one.parent.original.name == "Ground"]


def pieces_of(stage: str) -> dict:
    """Every object of a stage by its name, with its place in Blender."""
    arena.plan(stage)
    return {obj.name: obj.matrix_world.copy() for obj in bpy.context.scene.objects if obj.type == "MESH"}


def kind_of(name: str) -> str:
    return name.split(".")[0]


def slug(name: str) -> str:
    return re.sub(r"(?<!^)(?=[A-Z])", "_", name).replace(".", "_").lower()


def last_of(stage: str) -> str:
    """The object that is selected at the end of a stage: the one that was placed last."""
    arena.plan(stage)
    return arena.placed_last()


# What is selected on the page. All else is drawn, and never gets a line around it.
def selected_at_the_ends() -> list:
    return list(dict.fromkeys(last_of(stage) for stage in arena.LAYOUT))


def export(path):
    scenes = {stage: pieces_of(stage) for stage in SHAPES}
    arena.plan("rope")
    arena.scatter(realize=False)
    bpy.context.view_layer.update()
    models = light_models()
    # The origin of a floor is at its back.
    models["Floor"] = [(x, y - 2, z) for x, y, z in models["Floor"][0]], models["Floor"][1]
    models["Ground"] = _light_ground()
    order = [name for name in scenes["rubble"] if name != "Rope"]
    stones = _stones()[::STONES]
    own = {*arena.KIT, *selected_at_the_ends(), "Figure", "Ground"}

    faces, groups, first = [], {}, 0
    homes = {}

    def draw(sides, start, owner):
        for side, color in sides:
            key = f"{owner}_{slug_color(color)}" if owner else slug_color(color)
            groups.setdefault(key, []).append(len(faces))
            homes.setdefault(owner, set()).add(key)
            faces.append(tuple(start + number for number in side))

    for name in order:
        corners, sides = models[kind_of(name)]
        draw(sides, first, slug(name) if name in own else None)
        first += len(corners)
    draw([(side, "bone") for side in TUBE], first, "rope")
    first += 3 * (ROPE_CUTS + 1)
    for _stone in stones:
        draw(models["Stone"][1], first, "rubble")
        first += 4

    shapes = {}
    for stage in SHAPES:
        there, points = scenes[stage], []
        for name in order:
            corners, _sides = models[kind_of(name)]
            # A piece that is not there yet grows out of the place where it will stand.
            place = there.get(name)
            if place is None:
                spot = scenes["rubble"][name].translation
                points += [tuple(round(value) for value in spot)] * len(corners)
            else:
                points += [tuple(round(value, 2) for value in place @ Vector(corner)) for corner in corners]
        spots = _on_rope((0, 0) if stage == "bow" else arena.PULLS)
        if stage in ("bow", "line", "rope", "rubble"):
            points += _rope_tube(spots, 0.02 if stage in ("bow", "line") else arena.ROPE_DEPTH + 0.01)
        else:
            points += [tuple(round(value) for value in spots[4])] * (3 * len(spots))
        for matrix in stones:
            spot = tuple(round(value) for value in matrix.translation)
            points += [tuple(round(value, 1) for value in matrix @ Vector(corner)) for corner in models["Stone"][0]] if stage == "rubble" else [spot] * 4
        shapes[stage] = points

    paints = {}
    for stage in SHAPES:
        looks = {"*": _paint("#BFBFBF" if stage == "start" else _code("stone"))}
        for owner, keys in homes.items():
            for key in keys:
                color = key.removeprefix(f"{owner}_") if owner else key
                bare = stage == "start" and owner not in ("ground", "rope", "rubble")
                code = "#101010" if stage in ("bow", "line") and owner == "rope" else "#A9ACB0" if color == GRAY else "#BFBFBF" if bare else _code(color)
                if code != looks["*"]["color"]:
                    looks[key] = _paint(code)
        paints[stage] = looks
    common.reset_scene()
    mesh = bpy.data.meshes.new("Arena")
    mesh.from_pydata(shapes["start"], [], faces)
    objects = {owner: sorted(keys) for owner, keys in homes.items() if owner}
    common.export_build(path, mesh, shapes, groups, objects=objects, paints=paints)
    # Whole numbers without .0 take less room.
    path.write_text(re.sub(r"(?<=[\[,])(-?\d+)\.0(?=[,\]])", r"\1", path.read_text()), newline="\n")


def _paint(code: str) -> dict:
    return {"color": code, "metallic": 0, "roughness": 0.9}


def slug_color(color: str) -> str:
    return color.replace(" ", "_")


def _code(color: str) -> str:
    return COLORS[color.replace("_", " ")]


# Other arenas from the same pieces, as learners may build them. Each is built in the way it would be: a ground, then copies.


def _bare(land=None):
    """The starter file, sorted and colored, with another ground when `land` makes one."""
    arena.plan("colored")
    if land:
        old = bpy.data.objects["Ground"]
        old.name = "Old"
        bpy.data.objects.remove(old)
        obj = land()
        obj.name = "Ground"
        obj.data.materials.clear()
        arena.colored(obj, lambda face: "sand" if face.normal.z > 0.97 else "moss").data.materials.append(arena.palette())
        far = [vert.index for vert in obj.data.vertices if vert.co.xy.length > arena.RUBBLE]
        obj.vertex_groups.new(name="Rubble").add(far, 1, "REPLACE")


def _done(line=True):
    """What every arena needs at the end: no piece left in the row, a rope and stones."""
    for name in arena.KIT:
        if "placed" not in bpy.data.objects[name]:
            bpy.data.objects.remove(bpy.data.objects[name])
    if line:
        arena.line()
        arena.thick()
        arena.rope()
    bpy.context.view_layer.update()


def _formed(height):
    """A ground of 20 x 20 m whose points have the height `height(x, y)`."""

    def land():
        obj = ground.sheet(name="Land")
        for vert in obj.data.vertices:
            vert.co.z = height(vert.co.x, vert.co.y)
        return obj

    return land


def _soft(value: float) -> float:
    value = max(0.0, min(1.0, value))
    return value * value * (3 - 2 * value)


def ring():
    """Pillars and low walls in a ring on flat ground, with a gate at the back and an open front."""
    _bare(_formed(lambda x, y: 2.2 * _soft((max(abs(x), abs(y)) - 8.4) / 1.6) * (y > -8)))
    for x, y in ((-5.5, 5), (4.5, 5), (-7, 1.5), (6, 1.5), (-7, -2.5), (6, -2.5), (-5.5, -6), (4.5, -6)):
        arena.place("Pillar", (x, y, 0))
    for y in (-0.5, 3.5):
        arena.place("BrokenWall", (-6.5, y, 0), -90 if y > 0 else 90)
        arena.place("BrokenWall", (6.5, y, 0), -90 if y > 0 else 90)
    for at in ((-2, 6, 0), ):
        arena.place("GateWall", at)
    for x in (-4, 2):
        arena.place("Wall", (x, 6, 0))
        arena.place("BrokenWall", (x, 6, 2))
    for x in (-4, -2, 0, 2):
        for y in (4, 2, 0, -2):
            if (x, y) not in ((-4, 4), (2, -2)):
                arena.place("Floor", (x, y, 0))
    arena.place("Banner", (-3, 6, 3.6))
    arena.place("Banner", (3, 6, 3.6))
    bpy.data.objects["Figure"].location = (0, 0, 0.2)
    _done()
    arena.scatter(distance=2, seed=8)


def yard():
    """A narrow yard between two long walls on flat ground, open at both ends. No floor pieces and no hills."""
    _bare(_formed(lambda x, y: 0))
    for y in range(-8, 8, 2):
        for x in (-5, 5.5):
            arena.place("Wall", (x, y, 0), 90)
        arena.place("BrokenWall", (-5, y, 2), 90)
    for x in (-6, 4):
        arena.place("Pillar", (x, 8, 0))
    arena.place("GateWall", (-2, 8, 0))
    _done(line=False)
    arena.line()
    arena.thick()
    obj = arena.rope()
    obj.location = (0, 7.96, 3.9)
    arena.scatter(distance=1.2, seed=1)


def fort():
    """The fight is on a hill of 2 m. A slope at the front leads up, and walls stand around the edge of the top."""

    def height(x, y):
        top = _soft((9.4 - max(abs(x), abs(y))) / 2)
        slope = _soft((y + 10) / 5)
        return 2 * (slope if abs(x) < 3 and y < 0 else top)

    _bare(_formed(height))
    for x in range(-6, 6, 2):
        arena.place("Wall" if x != 0 else "BrokenWall", (x, 6, 2))
        arena.place("BrokenWall" if x == -4 else "Wall", (x, 6, 4)) if x < 0 else None
    for y in range(-4, 6, 2):
        arena.place("Wall", (-6, y, 2), 90)
        arena.place("Wall", (6.5, y, 2), 90)
        if y > 0:
            arena.place("BrokenWall", (-6, y, 4), 90)
    for x in (-4.5, 3.5):
        arena.place("Pillar", (x, -6, 2))
    arena.place("Pillar", (4, 4.8, 2.52), (0, 0, 0)).location.z = 2
    _done()
    bpy.data.objects["Rope"].location = (-2, 5.95, 5.5)
    bpy.data.objects["Figure"].location = (0, 0, 2)
    arena.scatter(distance=2.2, seed=2)


def pit():
    """A round pit, 2.5 m deep, in high ground. A ramp leads down. The rope is a root that is still a curve."""

    def height(x, y):
        rim = _soft((math.hypot(x, y) - 6.5) / 2) * 2.5
        ramp = 2.5 * _soft((-y - 5) / 5)
        return ramp if abs(x) <= 2 and y < 0 else rim

    _bare(_formed(height))
    for x in range(-4, 4, 2):
        for y in (4, 2, 0, -2):
            arena.place("Floor", (x, y, 0))
    for turn in range(8):
        angle = math.tau * (turn + 0.5) / 8
        arena.place("Pillar", (round(5.4 * math.cos(angle) * 2) / 2 - 0.5, round(5.4 * math.sin(angle) * 2) / 2 - 0.5, 0))
    arena.place("BrokenWall", (-1, 6, 0))
    bpy.data.objects["Figure"].location = (0, 0, 0.2)
    _done(line=False)
    curve = arena.line()
    curve.name = "Rope"
    curve.data.bevel_depth, curve.data.bevel_resolution, curve.data.use_fill_caps = 0.08, 1, True
    curve.data.materials.append(arena.palette())
    arena.move_to_ruins(curve)
    curve.location = (-1, 6.1, 1.3)
    curve.data.splines[0].bezier_points[0].handle_right.y *= -1
    arena.scatter(distance=1.6, seed=5)


def own_kit():
    """Pieces of the learner's own: blocks of 1 m, an arch of three of them, and steps. Another picture, and the plan's ground."""
    _bare()
    picture = bpy.data.images.new("mine", 8, 8)
    picture.pixels = [value for number in range(64) for value in (0.3 + 0.4 * (number % 2), 0.3, 0.2, 1)]
    picture.pack()
    material = arena.palette().copy()
    material.name = "Mine"
    next(node for node in material.node_tree.nodes if node.type == "TEX_IMAGE").image = picture
    made = {}
    for name, size in (("Block", (1, 1, 1)), ("Beam", (4, 1, 0.5)), ("Step", (2, 0.5, 0.25)), ("Column", (0.5, 0.5, 3))):
        made[name] = arena.colored(ruins.new(name, ruins._plain(ruins.prism([(0, 0), (size[0], 0), (size[0], size[2]), (0, size[2])], 0, size[1])), turned=False), lambda face: "brick")
        made[name].data.materials.append(material)
        arena.move_to_ruins(made[name])
    for number in range(12):
        arena.place("Block", (-6 if number % 2 else -7, number // 2 * 2 - 6, 0))
        arena.place("Block", (-6 if number % 2 else -7, number // 2 * 2 - 6, 1))
    for x in (-2, 1.5):
        arena.place("Column", (x, 6, 0))
        arena.place("Column", (x, 5.5, 0))
    arena.place("Beam", (-2, 5.5, 3))
    arena.place("Step", (-1, 5, 0))
    for x in range(3, 8):
        arena.place("Block", (x, 6, 0))
        arena.place("Block", (x, 6, 1))
    _done()
    bpy.data.objects["Rope"].location = (0, 5.46, 3.2)
    bpy.data.objects["Rope"].data.materials[0] = material
    arena.scatter(distance=1.9, seed=4)


def from_older_lessons():
    """Step s14b and the end of the exercise: the wall and the floor of 9-01, the gate of 9-02 and the ground of 9-04 take the places of the plan's."""
    arena.plan("rubble")
    made = [(name, make(f"Own {name}"), "stone") for name, make in (("Wall", ruins.wall), ("Floor", ruins.floor), ("GateWall", ruins.gate_wall))]
    for name, own, color in [*made, ("Ground", ground.arena(), "moss")]:
        arena.colored(own, lambda _face, color=color: color).data.materials.append(arena.palette())
        old = _obj(name).data
        for obj in [obj for obj in bpy.data.objects if obj.data == old]:
            obj.data = own.data
        bpy.data.objects.remove(own)
    bpy.context.view_layer.update()
    if arena.count_stones():
        common.fail("a ground without the vertex group Rubble has stones")
    land = _obj("Ground")
    land.vertex_groups.new(name="Rubble").add([vert.index for vert in land.data.vertices if vert.co.xy.length >= 6], 1, "REPLACE")


def fighter_in_it():
    """The plan, with the fighter of level 5 and his bones in the middle instead of the figure."""
    import rigging

    arena.plan("rubble")
    bpy.data.objects.remove(bpy.data.objects["Figure"])
    rigging.complete(**rigging.STANCE)


OTHERS = {"ring": ring, "yard": yard, "fort": fort, "pit": pit, "own kit": own_kit, "older lessons": from_older_lessons, "fighter": fighter_in_it}


# What the learner does wrong. Each must fail its own check and no other.


def _obj(name):
    return bpy.data.objects[name]


def _single(name):
    _obj(name).data = _obj(name).data.copy()


def _moved(name, **by):
    for axis, value in by.items():
        setattr(_obj(name).location, axis, getattr(_obj(name).location, axis) + value)


def _larger():
    """The edge of the ground pulled out by 2 m on each side."""
    for vert in _obj("Ground").data.vertices:
        for axis in (0, 1):
            if abs(vert.co[axis]) > 9.9:
                vert.co[axis] *= 1.2


def _buried():
    _moved("Pillar", z=-2.5)


def _fewer():
    """Only one slab, so 24 of the 39 ruins are left."""
    for obj in [obj for obj in bpy.data.objects if obj.name.startswith("Floor.")][:15]:
        bpy.data.objects.remove(obj)


def _askew():
    for number, obj in enumerate(obj for obj in bpy.data.objects if obj.name.startswith("Floor")):
        obj.location.x += 0.13


def _open():
    """No hills, and no walls but those of the back."""
    for vert in _obj("Ground").data.vertices:
        vert.co.z = min(vert.co.z, 0)


def _walled():
    """The front is closed too, and the gate is shut with a wall."""
    for vert in _obj("Ground").data.vertices:
        if max(abs(vert.co.x), abs(vert.co.y)) > 8.5:
            vert.co.z = 3


def _set_stones(**values):
    tree = _obj("Ground").modifiers[0].node_group
    node = next(node for node in tree.nodes if node.bl_idname == "GeometryNodeDistributePointsOnFaces")
    node.inputs["Distance Min"].default_value = values["distance"]


def _everywhere():
    """The wire of the vertex group is taken away."""
    tree = _obj("Ground").modifiers[0].node_group
    node = next(node for node in tree.nodes if node.bl_idname == "GeometryNodeDistributePointsOnFaces")
    tree.links.remove(node.inputs["Selection"].links[0])


def _one_gray():
    mesh = _obj("Pillar").data
    mesh.materials[0] = studio._material("Gray", "#808080", 0.8)


def _thick_rope():
    rope = _obj("Rope")
    bpy.data.objects.remove(rope)
    obj = arena.line()
    obj.name = "Rope"
    obj.data.bevel_depth, obj.data.bevel_resolution, obj.data.use_fill_caps, obj.data.resolution_u = 0.004, 1, True, 10
    arena.move_to_ruins(obj)
    obj.data.materials.append(arena.palette())


def _heavy():
    modifier = _obj("Wall").modifiers.new("Subdivision", "SUBSURF")
    modifier.subdivision_type, modifier.levels, modifier.render_levels = "SIMPLE", 5, 5


WRONG = {
    "the ground is 24 m wide": (_larger, "Ground is about"),
    "a wall copied with Shift + D": (lambda: _single("Wall.003"), "Ruins holds"),
    "only 24 pieces": (_fewer, "Ruins holds"),
    "every slab 13 cm beside the grid": (_askew, "Most pieces"),
    "a pillar that hangs 1 m high": (lambda: _moved("Pillar", z=1), "No piece"),
    "a pillar sunk by 2.5 m": (_buried, "No piece"),
    "a piece left in the row": (lambda: setattr(_obj("Pillar"), "location", (12, -13, 0)), "No piece"),
    "a pillar in the middle": (lambda: setattr(_obj("Pillar"), "location", (2, 0, 0.2)), "The middle is flat"),
    "stones in the middle too": (_everywhere, "The middle is flat"),
    "no way in": (_walled, "A fighter can walk in"),
    "one piece with a gray material": (_one_gray, "All ruins share"),
    "stones 6 m apart": (lambda: _set_stones(distance=6), "20 to 300 stones"),
    "stones 0.6 m apart": (lambda: _set_stones(distance=0.7), "20 to 300 stones"),
    "a rope like a thread": (_thick_rope, "Rope is"),
    "a wall scaled in Object Mode": (lambda: setattr(_obj("Pillar.001"), "scale", (1, 1, 1.02)), "Every piece has a scale"),
    "a Subdivision Surface on the first wall": (_heavy, "The scene has 20,000"),
}


def _files() -> list:
    """What is exported: the ground and all that is in the collection, as step s20 selects it."""
    return ["Ground", *(obj.name for obj in bpy.data.collections[arena.RUINS].all_objects)]


def _tip(name: str) -> dict:
    """The size and the middle of an object in the world, which survive an export and an import."""
    obj = bpy.context.scene.objects[name]
    shown = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = shown.to_mesh()
    points = [obj.matrix_world @ vert.co for vert in mesh.vertices]
    shown.to_mesh_clear()
    return tuple(round(pick(point[axis] for point in points), 3) for pick in (min, max) for axis in range(3))


def prove_checks(lesson) -> list:
    proofs = studio.Proofs(lesson)
    with shipping.folder() as ship:

        def shipped(only=None):
            ship("arena.fbx", only or _files(), **shipping.PROP)

        arena.plan("rubble")
        shipped()
        proofs.good("the plan, exported as step s20 does")
        for what, make in OTHERS.items():
            make()
            bpy.context.view_layer.update()
            shipped()
            proofs.good(f"{what} ({(make.__doc__ or '').split('.')[0].lower()})")
        for what, (spoil, *starts) in WRONG.items():
            arena.plan("rubble")
            spoil()
            bpy.context.view_layer.update()
            shipped()
            proofs.bad(what, *starts)
        proofs.append(_open_side(lesson, shipped))
        _export_mistakes(lesson, ship, proofs)
    return list(proofs)


def _open_side(lesson, shipped) -> str:
    """Flat ground with the back alone: not closed enough."""
    arena.plan("rubble")
    _open()
    for name in [obj.name for obj in bpy.data.collections[arena.RUINS].objects if obj.location.x < -5.9 and obj.location.y < 5]:
        obj = _obj(name)
        # Onto the back wall of the gate, so the count of pieces stays.
        obj.rotation_euler = (0, 0, 0)
    bpy.context.view_layer.update()
    shipped()
    return facts.fails(lesson, "flat ground, and the left walls turned along X", arena_closed=None)


def _export_mistakes(lesson, ship, proofs):
    def bad(what, detail):
        proofs.append(facts.fails(lesson, what, arena_fbx=detail))

    arena.plan("rubble")
    ship(None)
    bad("no export yet", None)
    ship("arena.fbx", ["Ground"], **shipping.PROP)
    bad("only the ground exported", None)
    ship("arena.fbx", [name for name in _files() if name != "Rope"], **shipping.PROP)
    bad("the rope not selected", '"Rope" is not in "arena.fbx"')
    # Without Realize Instances the file has the ground alone.
    arena.plan("rope")
    arena.scatter(realize=False)
    ship("arena.fbx", _files(), **shipping.PROP)
    bad("no Realize Instances", None)


def prove_export() -> str:
    """Nothing gets lost: each object is in the file and comes back in its place with its triangles, and each mesh is there once."""
    from io_scene_fbx import parse_fbx

    arena.plan("rubble")
    names = _files()
    before = {name: _tip(name) for name in names}
    meshes = {_obj(name).data.name for name in names}
    with shipping.folder() as ship:
        ship("arena.fbx", names, **shipping.PROP)
        path = str(Path(bpy.data.filepath).with_name("arena.fbx"))
        root, _version = parse_fbx.parse(path)
        held = next(element for element in root.elems if element.id == b"Objects")
        stored = sum(element.id == b"Geometry" for element in held.elems)
        size = Path(path).stat().st_size
        common.reset_scene()
        bpy.ops.import_scene.fbx(filepath=path)
        after = {name: _tip(name) for name in names}
        extra = {obj.name for obj in bpy.context.scene.objects} - set(names)
        turned = [obj.name for obj in bpy.context.scene.objects if any(abs(axis - 1) > 1e-3 for axis in obj.scale)]
    far = max(abs(one - other) for name in names for one, other in zip(before[name], after[name]))
    if far > 0.01 or extra or turned or stored != len(meshes):
        common.fail(f"the export changes something: {far} m, more {extra}, scaled {turned}, {stored} meshes of {len(meshes)}")
    return f"arena.fbx: {len(names)} objects come back within {far * 1000:.1f} mm with scale 1, from {stored} stored meshes, {size} bytes"


# The text


def _three(at) -> str:
    return ", ".join(f"{value:g}" for value in at)


def prove_text(lesson) -> str:
    """Every number that the plan needs is in the text of its step, and the places are neither more nor less than those of the plan."""
    texts = {step["id"]: step["text"] for step in lesson["steps"]}
    where = {"gate": "s5", "back": "s6", "high": "s7", "ends": "s8", "low": "s9", "banners": "s10"}
    count = 0
    for stage, step in where.items():
        wanted = sorted(_three(at) for _name, at, _turn in arena.LAYOUT[stage])
        if stage == "gate":
            wanted = sorted([*wanted, "0, 0, 0.2"])
        found = sorted(re.findall(r"-?[\d.]*\d, -?[\d.]*\d, -?[\d.]*\d", texts[step]))
        if found != wanted:
            common.fail(f"{step} says {found}, and the plan has {wanted}")
        for name, *_rest in arena.LAYOUT[stage]:
            words = {"Pillar": "illar", "Wall": "wall"}.get(name, name)
            if words not in texts[step] and name not in texts[step]:
                common.fail(f"{step} does not name {name}")
        count += len(wanted)
    said = studio.said
    said(texts["s4"], "X -4, Y 4, Z 0", "type 2", "type -2", "back right", "front left")
    said(texts["s7"], "Rotation Z to 90")
    said(texts["s8"], "Rotation Z to -90")
    said(texts["s9"], "Rotation Z -90", "Rotation X 90, Y 0, Z 60")
    x, y, z = arena.ROPE_AT
    said(texts["s11"], f"Radius: {arena.ROPE:g}", f"X {x:g}, Y {y:g}, Z {z:g}", "X 90")
    said(texts["s12"], *(f"type -{pull:g}" for pull in arena.PULLS))
    said(texts["s13"], "Resolution Preview U to 10", f"Depth to {arena.ROPE_DEPTH:g}", "Resolution to 1", "tick Fill Caps")
    turn = "Rotation: X {:g}, Y {:g}, Z {:g}".format(*arena.CAMERA_TURN)
    said(texts["s16"], "X {:g}, Y {:g}, Z {:g}".format(*arena.CAMERA), turn, f"Focal Length: {arena.LENS} mm")
    said(texts["s17"], "X {:g}, Y {:g}, Z {:g}".format(*arena.SUN_TURN), f"then {arena.SUN_WARM}", f"Strength: {arena.SUN:g}", f"Angle: {arena.SUN_ANGLE:g}")
    said(texts["s18"], arena.SKY.removeprefix("#"), f"Strength to {arena.SKY_STRENGTH:g}")
    said(texts["s19"], arena.LOOK.removeprefix("AgX - "))
    # The field of slabs in the text, without the two that are deleted, is the one of the plan.
    field = {(-4 + 2 * across, 4 - 2 * down, 0) for across in range(4) for down in range(4)} - {(2, 4, 0), (-4, -2, 0)}
    if field != set(arena.FLOORS):
        common.fail("the field of slabs is not the one of the plan")
    arena.plan("rubble")
    common.assert_nodes(next(step for step in lesson["steps"] if step["id"] == "s15"), _obj("Ground"), "s15")
    stones = arena.count_stones()
    return f"{count} places, the rope, the nodes, the camera and the light are those of the text, with {stones} stones"


def prove_facts() -> list:
    """What the texts say in numbers."""
    arena.plan("rubble")
    from blearn import arena_rules

    counts = {name: number for name, number in arena_rules._triangles_now(bpy.context).items() if name not in ("Figure", "Stone")}
    corners = [_obj("Figure").matrix_world @ vert.co for vert in _obj("Figure").data.vertices]
    tall = max(point.z for point in corners) - min(point.z for point in corners)
    kinds = {obj.data.name for obj in bpy.data.collections[arena.RUINS].objects}
    return [f"{sum(counts.values())} triangles with the ground and {len(bpy.data.collections[arena.RUINS].objects)} ruins of {len(kinds)} meshes. The figure is {tall:.2f} m tall with his sword"]


# The pictures


def _picture(make, samples=24, size=(1200, 675)):
    def built():
        make()
        bpy.context.scene.cycles.use_denoising = True
        return {"engine": "CYCLES", "samples": samples, "size": size}

    return built


def _preview():
    """What Material Preview shows: even light from everywhere."""
    arena.plan("camera")
    studio.set_world("#8A8A8A", 2)
    bpy.context.scene.view_settings.look = "None"


def _sunny():
    arena.plan("light")
    studio.set_world("#404040", 1)
    bpy.context.scene.world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.0509, 0.0509, 0.0509, 1)
    bpy.context.scene.view_settings.look = "None"


def _no_look():
    arena.plan()
    bpy.context.scene.view_settings.look = "None"


def _own():
    """The ring in a cold morning."""
    ring()
    studio.add_camera((-5.5, -14.5, 4.2), (80, 0, -20), 32)
    lamp = studio.add_light("Sun", (0, 0, 9), (62, 0, -50), 3.5, kind="SUN")
    lamp.data.use_temperature, lamp.data.temperature = True, 5200
    lamp.data.angle = math.radians(4)
    studio.set_world("#A9BCCB", 0.7)
    bpy.context.scene.view_settings.look = arena.LOOK


RENDERS = {"camera": _picture(_preview, 12), "sun": _picture(_sunny, 12), "sky": _picture(_no_look, 16), "final": _picture(arena.plan), "own": _picture(_own)}


def starter():
    """The starter file, and the picture that step s20 lets the learner download."""
    shutil.copyfile(arena.PICTURE, common.repo_root() / "lessons" / "assets" / LESSON_ID / "palette.png")
    return arena.starter()


if __name__ == "__main__":
    if "--picture" in sys.argv:
        name, path = sys.argv[sys.argv.index("--picture") + 1 :][:2]
        print(studio.render(Path(path), **RENDERS[name]()))
        sys.exit()
    studio.write_lesson_files(LESSON_ID, starter, export, lambda lesson: [prove_text(lesson), *prove_facts(), prove_export(), *prove_checks(lesson)], RENDERS, limits=(120_000, 110_000), near=NEAR)
