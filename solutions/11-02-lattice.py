"""Makes the crooked tower of lesson 11-02 as its steps do, proves the checks of the exercise and writes the shapes for the site.

The tower and its lattice are Blender's own at every stage. In build.json the lattice is a box of wires with a level for
each row of its points. Levels that a stage does not have yet are folded onto its top.

Run it with `node scripts/run-blender.mjs solutions/11-02-lattice.py`, then `npm run sync`.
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

import common
import facts
import panels
import shipping
import studio
from replay import cut, same

LESSON_ID = "11-02-lattice"
BUILD = common.repo_root() / "lessons" / "assets" / LESSON_ID / "build.json"
COLORS = {"Stone": "#8C8A84", "Roof": "#6E4A7E", "Wood": "#7A5230", "Glow": "#E9B44C"}
SLOTS = {name: slot for slot, name in enumerate(COLORS)}
SIDES = 8
# Radius to a corner and height of each ring of the wall, from the floor up. The roof ends in one point.
WALL = [(1.0, 0.0), (1.0, 4.4), (1.25, 4.8), (1.25, 5.2)]
ROOF, TIP = [(1.5, 5.2)], 7.6
# The door and the windows: slot, width, height, height above the floor, and how many sides to the right of the front.
DOOR = ("Wood", 0.6, 1.1, 0.0, 0)
WINDOWS = [("Glow", 0.32, 0.6, 1.9, 1), ("Glow", 0.32, 0.6, 3.1, 0), ("Glow", 0.32, 0.6, 3.1, -1)]


def tower(cuts=0):
    """One mesh: a wall of 8 sides that goes from the floor to the crown in one piece, a pointed roof, a door and windows."""
    bm = bmesh.new()

    def ring(radius, height):
        return [bm.verts.new((radius * math.cos((k + 0.5) * math.tau / SIDES), radius * math.sin((k + 0.5) * math.tau / SIDES), height)) for k in range(SIDES)]

    def face(verts, name):
        bm.faces.new(verts).material_index = SLOTS[name]

    def around(below, above, name):
        for k in range(SIDES):
            after = (k + 1) % SIDES
            face((below[k], below[after], above[after], above[k]), name)

    rings = [ring(*WALL[0])]
    high = WALL[1][1]
    rings += [ring(1.0, high * (cut + 1) / (cuts + 1)) for cut in range(cuts)]
    rings += [ring(*level) for level in WALL[1:]]
    for below, above in zip(rings, rings[1:]):
        around(below, above, "Stone")
    face(rings[0][::-1], "Stone")
    eaves = ring(*ROOF[0])
    around(rings[-1], eaves, "Roof")
    tip = bm.verts.new((0, 0, TIP))
    for k in range(SIDES):
        face((eaves[k], eaves[(k + 1) % SIDES], tip), "Roof")
    flat = math.cos(math.pi / SIDES)
    for name, wide, tall, low, side in (DOOR, *WINDOWS):
        turn = Matrix.Rotation(-math.pi / 2 + side * math.tau / SIDES, 4, "Z")
        box = [[bm.verts.new(turn @ Vector((x, y, z))) for x, y, z in ((d, -wide / 2, low), (d, wide / 2, low), (d, wide / 2, low + tall), (d, -wide / 2, low + tall))] for d in (flat + 0.05, flat - 0.1)]
        front, back = box
        face(front, name)
        face(back[::-1], name)
        for k in range(4):
            after = (k + 1) % 4
            face((front[k], back[k], back[after], front[after]), name)
    mesh = bpy.data.meshes.new("Tower")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new("Tower", mesh)
    bpy.context.scene.collection.objects.link(obj)
    for name, color in COLORS.items():
        mesh.materials.append(studio._material(name, color, 0.8))
    return obj


def starter():
    common.reset_scene()
    return [tower()]



CUTS, ROWS = 7, 5
SIZE, MIDDLE = (3.0, 3.0, 8.0), 4.0
# What the steps do with the points of the lattice, one after the other: the rows, the key, and the number that is typed.
MOVES = [((2,), "G", -1.0), ((3, 4), "G", 1.0), ((3, 4), "R", 20.0), ((1,), "S", 0.7)]
NAMES = {"tower": "Tower", "lattice": "Lattice"}


def lattice(size=(1.0, 1.0, 1.0), place=(0, 0, 0), rows=2, name="Lattice"):
    """Add > Lattice > Lattice, with the numbers of the tabs Object and Data."""
    data = bpy.data.lattices.new(name)
    obj = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(obj)
    data.points_w = rows
    obj.location, obj.scale = place, size
    return obj


def bind(obj, cage):
    modifier = obj.modifiers.new("Lattice", "LATTICE")
    modifier.object = cage
    return modifier


def move(cage, rows, key, by):
    """One key in the front view on whole rows of points: G with X, R, or S. It is worked out in the world."""
    points = [cage.data.points[4 * row + k] for row in rows for k in range(4)]
    places = [cage.matrix_world @ point.co_deform for point in points]
    middle = sum(places, Vector()) / len(places)
    if key == "G":
        change = Matrix.Translation((by, 0, 0))
    else:
        turn = Matrix.Rotation(math.radians(by), 4, "Y") if key == "R" else Matrix.Scale(by, 4)
        change = Matrix.Translation(middle) @ turn @ Matrix.Translation(-middle)
    back = cage.matrix_world.inverted()
    for point, place in zip(points, places):
        point.co_deform = back @ (change @ place)


def shown(obj):
    bpy.context.view_layer.update()
    return bpy.data.meshes.new_from_object(obj.evaluated_get(bpy.context.evaluated_depsgraph_get()))


def cage_mesh(cage, name, rows):
    """The wires of a lattice of 2 x 2 points in each row. Rows that it does not have are folded onto its top."""
    data, there = cage.data, cage.data.points_w
    places = [cage.matrix_world @ data.points[4 * min(row, there - 1) + k].co_deform for row in range(rows) for k in (0, 1, 3, 2)]
    faces = [(4 * row + k, 4 * row + (k + 1) % 4, 4 * row + 4 + (k + 1) % 4, 4 * row + 4 + k) for row in range(rows - 1) for k in range(4)]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(places, [], [(3, 2, 1, 0), *faces, tuple(range(4 * rows - 4, 4 * rows))])
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)


def with_folded_loops(mesh):
    """The bent tower without its loops, with the faces of the one that has them: they lie folded onto the edge above."""
    full = tower(CUTS)
    made, first = full.data, SIDES * (CUTS + 1)
    for vert in made.vertices:
        ring = vert.index // SIDES
        own = vert.index if ring == 0 else SIDES + vert.index % SIDES if vert.index < first else vert.index - SIDES * CUTS
        vert.co = mesh.vertices[own].co
    return full


def stage(loops=False, moves=0, box=(SIZE, (0, 0, MIDDLE)), rows=ROWS, bent=True, aside=0.0, wires=True):
    """The scene of one shape: the tower with or without its loops, and its lattice after some of the moves."""
    obj = tower(CUTS if loops else 0)
    cage = lattice(*box, rows=rows) if box else None
    bpy.context.view_layer.update()
    if cage and rows == ROWS:
        if bent:
            bind(obj, cage)
        for one in MOVES[:moves]:
            move(cage, *one)
        cage.location.x += aside
        bpy.context.view_layer.update()
    mesh = shown(obj)
    if loops:
        obj.modifiers.clear()
        obj.data = mesh
    else:
        bpy.data.objects.remove(obj)
        with_folded_loops(mesh).name = "Tower"
    if cage and wires:
        cage_mesh(cage, "Cage", ROWS)


# The chimney of the exercise.
BRICK, WIDE, TALL, CHIMNEY_CUTS = "#8E4B3A", 0.8, 3.0, 7


def chimney(cuts=CHIMNEY_CUTS, wide=WIDE, tall=TALL, name="Chimney"):
    bm = bmesh.new()
    rings = [[bm.verts.new((x * wide / 2, y * wide / 2, tall * k / (cuts + 1))) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for k in range(cuts + 2)]
    bm.faces.new(rings[0][::-1])
    bm.faces.new(rings[-1])
    for below, above in zip(rings, rings[1:]):
        for k in range(4):
            bm.faces.new((below[k], below[(k + 1) % 4], above[(k + 1) % 4], above[k]))
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


CHIMNEY_MOVES = [((1,), "G", 0.35), ((2,), "G", -0.45), ((3,), "G", 0.2), ((3,), "R", 15.0)]


def bent_chimney(moves=CHIMNEY_MOVES, rows=4, size=None, place=None, **own):
    """The exercise as the last hint builds it."""
    obj = chimney(**own)
    tall, wide = max(vert.co.z for vert in obj.data.vertices), max(vert.co.x for vert in obj.data.vertices) * 2
    cage = lattice(size or (wide + 0.2, wide + 0.2, tall), place or (0, 0, tall / 2), rows)
    bpy.context.view_layer.update()
    bind(obj, cage)
    for one in moves:
        move(cage, *one)
    bpy.context.view_layer.update()
    return obj, cage


def exercise_stage():
    obj, cage = bent_chimney()
    mesh = shown(obj)
    obj.modifiers.clear()
    obj.data = mesh
    cage_mesh(cage, "ChimneyCage", 4)


STAGES = {
    "straight": {"box": None},
    "added": {"box": ((1.0, 1.0, 1.0), (0, 0, 0)), "rows": 2},
    "scaled": {"box": (SIZE, (0, 0, 0)), "rows": 2},
    "fitted": {"rows": 2},
    "rows": {},
    "stiff": {"moves": 1},
    "opened": {"moves": 1, "bent": False},
    "cut": {"moves": 1, "bent": False, "loops": True},
    "soft": {"moves": 1, "loops": True},
    "pushed": {"moves": 2, "loops": True},
    "turned": {"moves": 3, "loops": True},
    "crooked": {"moves": 4, "loops": True},
    "finished": {"moves": 4, "loops": True, "wires": False},
    "aside": {"moves": 4, "loops": True, "aside": 2.0},
}


def slot(name):
    return lambda _at, _normal, own: own == SLOTS[name]


PARTS = {
    "stone": ("Tower", slot("Stone")),
    "roof": ("Tower", slot("Roof")),
    "door": ("Tower", slot("Wood")),
    "windows": ("Tower", slot("Glow")),
    "lattice": "Cage",
    "chimney": "Chimney",
    "chimney_lattice": "ChimneyCage",
}


def export(path):
    paints = {"stone": {"color": COLORS["Stone"]}, "roof": {"color": COLORS["Roof"]}, "door": {"color": COLORS["Wood"]}, "windows": {"color": COLORS["Glow"]}, "chimney": {"color": BRICK}}
    first = len(tower(CUTS).data.vertices)
    dots = {f"row_{row + 1}": list(range(first + 4 * row, first + 4 * row + 4)) for row in range(ROWS)}
    dots["loops"] = list(range(SIDES, SIDES * (CUTS + 1)))
    wires = {name: ["lattice"] for name in STAGES if name not in ("straight", "finished")} | {"chimney": ["chimney_lattice"]}
    shipping.export(path, {**{name: lambda options=options: stage(**options) for name, options in STAGES.items()}, "chimney": exercise_stage}, PARTS, paints, vertex_groups=dots, wire=wires)


def points_of(cage) -> list:
    """The points of the lattice in the world. In Edit Mode Blender writes them to the data only when it is left."""
    return [cage.matrix_world @ point.co_deform for point in cage.data.points]


def prove_steps(lesson):
    """The keys of every step in the text, on the starter file, against the picture, the selection and the panel of the step."""
    facts.load_starter(lesson)
    build = json.loads(BUILD.read_text())
    steps = {step["id"]: step for step in lesson["steps"]}
    rows, done = [0], []
    find = bpy.data.objects.get

    def numbers(name, *patterns):
        found = [re.search(pattern, steps[name]["text"]) for pattern in patterns]
        if not all(found):
            common.fail(f"{name} does not say {patterns}")
        return [float(match[1]) for match in found]

    def compare(name, picked=None):
        """`picked` are the places that are selected in Edit Mode."""
        step = steps[name]
        flat = build["shapes"][step["model"]]
        bpy.context.view_layer.update()
        mode = {"OBJECT": "object", "EDIT_MESH": "edit", "EDIT_LATTICE": "edit"}[bpy.context.mode]
        if mode != step["mode"] or (picked is None) != (mode == "object"):
            common.fail(f"{name} shows {step['mode']} mode, and Blender is in {bpy.context.mode}")
        graph = bpy.context.evaluated_depsgraph_get()
        tower_ = find("Tower")
        mesh = tower_.evaluated_get(graph).to_mesh()
        made = {common._face_corners(mesh.vertices[vert].co for vert in face.vertices) for face in mesh.polygons}
        drawn = common._drawn_faces(build, step["model"], [face for group in ("stone", "roof", "door", "windows") for face in build["groups"][group]])
        if not same(made, drawn):
            common.fail(f"{name}: the tower of {step['model']} is another one\n  only on the page: {sorted(drawn - made)[:3]}\n  only in Blender: {sorted(made - drawn)[:3]}")
        cage = find("Lattice")
        spots = {vert for face in build["groups"]["lattice"] for vert in build["faces"][face]}
        there = {tuple(flat[3 * vert : 3 * vert + 3]) for vert in spots}
        real = [tuple(place) for place in points_of(cage)] if cage else [(0.0, 0.0, 0.0)]
        if not close(there, real):
            common.fail(f"{name}: the lattice of {step['model']} is another one: {sorted(there)} and {sorted(real)}")
        active = NAMES[step["active"]] if "active" in step else None
        if active and bpy.context.object.name != active:
            common.fail(f"{name}: {bpy.context.object.name} is active, and the page shows {active}")
        if picked is None:
            common.assert_objects_selected(step, NAMES, name)
        else:
            shown_ = [tuple(flat[3 * vert : 3 * vert + 3]) for group in step["select"] for vert in build["vertexGroups"][group]]
            if len(shown_) != len(picked) or not close(shown_, picked):
                common.fail(f"{name}: {len(picked)} points are selected, and the page shows {len(shown_)}")
        rows[0] += panels.assert_panel(step, name)
        done.append(name)

    done.append("s1")  # The cube is gone, and the tower comes in the next step.
    compare("s2")
    compare("s3")
    bpy.ops.object.select_all(action="DESELECT")
    bpy.ops.object.add(type="LATTICE")
    cage = bpy.context.object
    compare("s4")
    cage.scale = numbers("s5", r"type (3) for X", r"(3) for Y", r"(8) for Z")
    compare("s5")
    (cage.location.z,) = numbers("s6", r"type (4) and")
    compare("s6")
    (rows_,) = numbers("s7", r"Type (5) beside W")
    cage.data.points_w = int(rows_)
    compare("s7")
    facts.click(find("Tower"))
    with facts.in_viewport():
        bpy.ops.object.modifier_add(type="LATTICE")
    modifier = find("Tower").modifiers["Lattice"]
    compare("s8")
    modifier.object = cage
    compare("s9")

    def edit(name, which, key, by):
        """Tab, a box over whole rows, one key and Tab. The points are written when Edit Mode is left."""
        move(cage, which, key, by)
        bpy.context.view_layer.update()
        bpy.ops.object.mode_set(mode="EDIT")
        compare(name, [tuple(points_of(cage)[4 * row + k]) for row in which for k in range(4)])
        bpy.ops.object.mode_set(mode="OBJECT")

    facts.click(cage)
    bpy.ops.object.mode_set(mode="EDIT")
    compare("s10", [])
    bpy.ops.object.mode_set(mode="OBJECT")
    edit("s11", (2,), "G", *numbers("s11", r"type (-1) and"))
    facts.click(find("Tower"))
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_mode(type="VERT")
    compare("s12", [])
    cut(int(*numbers("s13", r"Type (7) and")), lambda edge: abs(edge.verts[0].co.z - edge.verts[1].co.z) > 4)
    bm = bmesh.from_edit_mesh(bpy.context.object.data)
    compare("s13", [tuple(vert.co) for vert in bm.verts if vert.select])
    bpy.ops.object.mode_set(mode="OBJECT")
    compare("s14")
    facts.click(cage)
    edit("s15", (3, 4), "G", *numbers("s15", r"type (1) and"))
    edit("s16", (3, 4), "R", *numbers("s16", r"type (20) and"))
    edit("s17", (1,), "S", *numbers("s17", r"type (0\.7) and"))
    before = cage.location.x
    cage.location.x += numbers("s18", r"type (2) and")[0]
    compare("s18")
    cage.location.x = before
    facts.click(find("Tower"))
    compare("s19")
    compare("s20")
    if done != list(steps):
        common.fail(f"the replay did {done}")
    lines = [f"the keys of {len(done)} steps, done in Blender, give the tower, the lattice and the selection of each picture, and the {rows[0]} rows of its panels"]
    # The quick way of the last step.
    facts.load_starter(lesson)
    obj = bpy.data.objects["Tower"]
    facts.click(obj)
    with facts.in_viewport():
        bpy.ops.object.lattice_add_to_selected()
    bpy.context.view_layer.update()
    quick = obj.modifiers[-1].object
    lines.append(facts.expect("Lattice Deform Selected binds a cage as large as the tower", [round(value, 3) for value in quick.scale], [round(value, 3) for value in obj.dimensions]))
    return lines


def close(ones, others) -> bool:
    """Whether each place of one side is on the other side too."""
    return all(any(math.dist(one, other) < 0.0004 for other in there) for here, there in ((ones, others), (others, ones)) for one in here)


def prove_checks(lesson):
    proofs = studio.Proofs(lesson)
    good, bad = proofs.good, proofs.bad
    BOUND, FITS, LOOPS, BENT, SOFT, FOOT, LIGHT = "It is bound", "The lattice is around", "It has enough loops", "It is clearly bent", "It has no sharp", "Its foot stands", "It is light"

    def build(*args, **own):
        common.reset_scene()
        return bent_chimney(*args, **own)

    def corner(obj, **settings):
        for name, value in settings.items():
            setattr(obj, name, value)
        bpy.context.view_layer.update()

    build()
    good("the chimney of the last hint")
    build([((3,), "G", 1.0)])
    good("only the top moved, so it is bent like a hook")
    build([((1,), "G", 0.5), ((3,), "G", -0.5)], rows=5)
    good("5 rows")
    build([((1,), "G", 0.4), ((2,), "G", 0.6), ((3, 4), "S", 0.7)], rows=5)
    good("thinner at the top")
    build(cuts=15, wide=0.6, tall=5)
    good("a taller one with 15 loops")
    build(cuts=4)
    good("only 4 loops")
    build(size=(1.4, 1.4, 4.0), place=(0, 0, 2.0), rows=5)
    good("a lattice with much room above")
    obj, cage = build()
    corner(obj, location=(3, 1, 0))
    corner(cage, location=(3, 1, 1.5))
    good("away from the middle of the scene")
    common.reset_scene()
    obj = chimney()
    bpy.context.view_layer.update()
    facts.click(obj)
    with facts.in_viewport():
        bpy.ops.object.lattice_add_to_selected()
    cage = obj.modifiers[-1].object
    cage.data.points_w = 4
    bpy.context.view_layer.update()
    for one in CHIMNEY_MOVES:
        move(cage, *one)
    good("Lattice Deform Selected")
    obj, cage = build(cuts=3)
    smooth = obj.modifiers.new("Subdivision", "SUBSURF")
    smooth.subdivision_type, smooth.levels = "SIMPLE", 1
    obj.modifiers.move(1, 0)
    good("3 loops and a Subdivision Surface in front of the lattice")

    obj, cage = build()
    facts.click(cage)
    bpy.ops.object.mode_set(mode="EDIT")
    good("checked in Edit Mode of the lattice")
    obj, cage = build()
    facts.click(obj)
    bpy.ops.object.mode_set(mode="EDIT")
    bad("checked in Edit Mode of the chimney, where the lattice rests", BENT)

    everything = [check["label"] for check in lesson["checks"]]
    common.reset_scene()
    tower(CUTS)
    bad("the tower of the steps", *everything, silent="No object")
    common.reset_scene()
    chimney()
    bad("no lattice", BOUND, FITS, BENT)
    obj, cage = build()
    obj.modifiers[0].object = None
    bad("the field Object is empty", BOUND, FITS, BENT)
    obj, cage = build()
    mesh = shown(obj)
    obj.modifiers.clear()
    obj.data = mesh
    bad("the modifier applied", BOUND, FITS)
    obj, cage = build()
    obj.modifiers[0].show_viewport = False
    bad("the modifier turned off", BOUND, BENT)
    obj, cage = build()
    obj.modifiers[0].strength = 0.1
    bad("hardly any Strength", BOUND, BENT)
    obj, cage = build()
    bpy.ops.object.select_all(action="DESELECT")
    facts.click(cage)
    bpy.ops.object.transform_apply(scale=True, location=False, rotation=False)
    bad("the scale of the lattice applied: Blender still counts its old place from a cage of 1 m", FITS, FOOT)
    build([])
    bad("bound and not bent", BENT)
    build([((3,), "G", 0.8)], rows=2 + 2, size=(1, 1, 30), place=(0, 0, 15))
    bad("a lattice of 30 m", FITS, BENT)
    build([((1,), "G", 0.8)], rows=2)
    bad("2 rows, so it only leans", BENT)
    build(size=(1, 1, 2), place=(0, 0, 1.0))
    bad("a lattice of only 2 m", FITS)
    build(cuts=0)
    bad("no loops", LOOPS, BENT)
    build(cuts=2)
    bad("2 loops", LOOPS)
    obj, cage = build()
    corner(cage, location=(1.5, 0, 1.5))
    bad("the lattice moved after it was bound", FITS)
    build([((1,), "G", 2.0), ((2,), "G", -2.0)])
    bad("moved far too much", SOFT)
    build([((1,), "G", 0.5), ((0,), "R", 30.0)])
    bad("the foot turned", FOOT)
    obj, cage = build()
    corner(obj, location=(0, 0, 0.5))
    corner(cage, location=(0, 0, 2.0))
    bad("it floats", FOOT)
    build([((1,), "G", 0.5), ((3, 4, 5), "S", 0.0)], rows=8)
    bad("squashed to a string", SOFT)
    build(cuts=300)
    bad("300 loops", LIGHT)
    obj, cage = build(tall=6, wide=1.6)
    corner(obj, scale=(0.5, 0.5, 0.5))
    corner(cage, scale=(1, 1, 3), location=(0, 0, 1.5))
    bad("a scale of its own", "Its scale is 1")
    return proofs


def prove_facts(_lesson):
    return [facts.expect("the FBX export builds modifiers in", bpy.ops.export_scene.fbx.get_rna_type().properties["use_mesh_modifiers"].default, True)]


if __name__ == "__main__":
    studio.write_lesson_files(LESSON_ID, starter, export, lambda lesson: [*prove_steps(lesson), *prove_checks(lesson), *prove_facts(lesson)], {}, limits=(80_000, 0), near=0.03)
