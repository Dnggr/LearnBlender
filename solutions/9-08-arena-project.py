"""Builds the arena of lesson 9-08 as its plan does, builds other arenas too, proves the checks, exports to .fbx and renders.

Run it with `node scripts/run-blender.mjs solutions/9-08-arena-project.py`, then `npm run sync`. The scene itself is in
`arena.py`. `--no-renders` keeps the pictures that are there.

The page draws every piece lighter than it is in Blender (`LIGHT`): a wall is a box, an arch has fewer corners and a stone
has four. Only so the whole arena fits in one small file. The places are those of Blender, read from its objects.
"""

import json
import math
import re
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
SHAPES = [stage for stage in arena.STAGES if stage not in ("sorted", "camera", "light")]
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
    corners, faces = _faces(ruins.prism([(0, 0), (4, 0), (4, 6), (0, 6)], 0, 1), _by_side)
    turns = [math.tau * (number + 0.5) / 6 for number in range(6)]
    round_ = [(2 + 0.6 * math.cos(turn), 4.4 + 0.6 * math.sin(turn)) for turn in turns]
    slits = [[(x - 0.1, 1.2), (x + 0.1, 1.2), (x + 0.1, 2.8), (x - 0.1, 2.8)] for x in (1, 3)]
    for outline in (round_, *slits):
        first = len(corners)
        corners += [(round(x, 2), -0.01, round(z, 2)) for x, z in outline]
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
    """Three corners round each point of a line that runs along X."""
    return [(round(x, 2), round(y + radius * math.sin(turn), 2), round(z + radius * math.cos(turn), 2)) for x, y, z in points for turn in (0, 2.1, 4.2)]


ROPE_CUTS = 8
# The page draws one stone out of this many.
STONES = 3
TUBE = [(3 * cut + side, 3 * cut + (side + 1) % 3, 3 * cut + 3 + (side + 1) % 3, 3 * cut + 3 + side) for cut in range(ROPE_CUTS) for side in range(3)]


def _on_rope() -> list:
    """Places on the rope, from its left end to its right one, by the numbers of the plan."""
    found = []
    for cut in range(ROPE_CUTS + 1):
        part = cut / ROPE_CUTS
        down = 3 * part * (1 - part) * arena.PULL
        x = -arena.ROPE * (1 - part) ** 3 + 3 * (1 - part) ** 2 * part * (-arena.ROPE / 2) + 3 * (1 - part) * part**2 * (arena.ROPE / 2) + arena.ROPE * part**3
        found.append((x + arena.ROPE_AT[0], arena.ROPE_AT[1], arena.ROPE_AT[2] - down))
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


# What is selected on the page. All else is drawn, and never gets a line round it.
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
    own = {*selected_at_the_ends(), "Figure", "Ground"}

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
        spots = _on_rope()
        if stage in ("line", "thick", "rope", "rubble"):
            points += _rope_tube(spots, 0.02 if stage == "line" else arena.ROPE_DEPTH + 0.01)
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
                code = "#101010" if stage == "line" and owner == "rope" else "#A9ACB0" if color == GRAY or (stage == "thick" and owner == "rope") else "#BFBFBF" if bare else _code(color)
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


if __name__ == "__main__":
    if "--build" in sys.argv:
        path = Path(sys.argv[sys.argv.index("--build") + 1])
        export(path)
        build = json.loads(path.read_text())
        print(path.stat().st_size, {key: len(json.dumps(value)) for key, value in build.items()}, list(build["objects"]), len(build["shapes"]["start"]) // 3)
        print(list(build["groups"]))
        sys.exit()
