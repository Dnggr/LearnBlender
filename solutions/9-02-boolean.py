"""Cuts the gate of lesson 9-02 as its steps do, proves the checks of the exercise and writes the shapes for the site.

The wall with its gate comes from `ruins.py`. The keys in the text of the steps are pressed in Blender, with a real
Boolean modifier, and what they make must be that wall.

Run it with `node scripts/run-blender.mjs solutions/9-02-boolean.py`, then `npm run sync`.
"""

import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix

sys.path.insert(0, str(Path(__file__).resolve().parent))

import common  # noqa: E402
import facts  # noqa: E402
import ruins  # noqa: E402
import shipping  # noqa: E402
import studio  # noqa: E402
from replay import Replay, choose  # noqa: E402

LESSON_ID = "9-02-boolean"
BUILD = common.repo_root() / "lessons" / "assets" / LESSON_ID / "build.json"
NAMES = {"wall": "GateWall", "cutter": "Cutter"}
CUBE = ((-1, -1, -1), (1, 1, 1))
SIZED = ((-2, -0.25, -2), (2, 0.25, 2))
WALL = ((0, 0, 0), ruins.GATE_WALL)
NO_PANEL = (0, 0)


def shape(wall=WALL, opening=None, panel=NO_PANEL, cutter=None, middle=0.0, tower=False):
    """The wall with its gate, folded into a corner where it is not cut yet, and the cutter."""
    ruins.new("wall", ruins.gate(*wall, opening, panel), turned=False)
    # Before its bevel the arch lies on the two edges of the top.
    made = ruins.gate_cutter("cutter", middle if cutter else 2.0, ruins.ARCH if cutter in ("arched", "wire") else 0.0)
    if cutter == "block":
        for vert in made.data.vertices:
            vert.co.z = -1 if vert.co.z < 0 else 1
    if not cutter:
        made.data.transform(Matrix.Translation((2, 0.25, 1)) @ Matrix.Scale(0, 4))
    other = ruins.tower_wall("tower")
    other.data.transform(Matrix.Translation((-2, -0.5, 0)))
    for obj, there in ((bpy.data.objects["wall"], not tower), (other, tower)):
        if not there:
            obj.data.transform(Matrix.Scale(0, 4))


STAGES = {
    "cube": {"wall": CUBE},
    "sized": {"wall": SIZED},
    "wall": {},
    "block": {"cutter": "block"},
    "tall": {"cutter": "tall"},
    "arched": {"cutter": "arched"},
    "placed": {"cutter": "arched", "middle": 2.0},
    "slot": {"opening": "slot", "cutter": "arched", "middle": 2.0},
    "covered": {"opening": ruins.GATE, "cutter": "arched", "middle": 2.0},
    "seen": {"opening": ruins.GATE, "cutter": "wire", "middle": 2.0},
    "cut": {"opening": ruins.GATE},
    "gate": {"opening": ruins.GATE, "panel": ruins.PANEL},
    "tower": {"tower": True},
}
PARTS = {
    "front": ("wall", lambda _at, _normal, slot: slot == 1),
    "rim": ("wall", lambda _at, _normal, slot: slot == 2),
    "tunnel": ("wall", lambda _at, _normal, slot: slot == 3),
    "wall_body": "wall",
    "cutter_arch": ("cutter", lambda _at, _normal, slot: slot == 4),
    "cutter_body": "cutter",
    "tower": "tower",
}


def export(path):
    stone, plain = {"color": ruins.STONE, "roughness": 0.9}, {"color": "#7A5230", "roughness": 0.9}
    # On the way from the whole wall to the gate it first opens to a line on the ground. That can't be seen.
    shipping.export(
        path, {name: lambda options=options: shape(**options) for name, options in STAGES.items()}, PARTS, {"*": stone, "cutter_arch": plain, "cutter_body": plain},
        apart=["tower"], strips={"arch_edges": "cutter_arch"}, wire={"seen": ["cutter_arch", "cutter_body"]}, between={"placed": {"covered": ["slot"]}},
    )  # fmt: skip


def click(name):
    def clicked():
        for obj in bpy.context.scene.objects:
            obj.select_set(obj.name == name)
        bpy.context.view_layer.objects.active = bpy.data.objects[name]

    return clicked


def both(*acts):
    def act():
        for one in acts:
            one()

    return act


def corners(obj):
    return sorted(tuple(round(value, 4) + 0.0 for value in vert.co) for vert in obj.data.vertices)


def prove_steps(lesson):
    """Every step in Blender's own new file. The keys come from the text."""
    bpy.ops.wm.read_factory_settings()
    replay = Replay(lesson, json.loads(BUILD.read_text()), plain=True, objects=NAMES)
    wall = lambda: bpy.data.objects["GateWall"]  # noqa: E731
    cutter = lambda: bpy.data.objects["Cutter"]  # noqa: E731
    for number in range(1, 6):
        replay.step(number)
    replay.step(6, after=lambda: choose(lambda edge: all(vert.co.z > 2.9 for vert in edge.verts) and abs(edge.verts[0].co.y - edge.verts[1].co.y) > 1, "edge"))
    segments = replay.says(7, r"Segments: (\d+)")
    replay.step(7, bevel={"segments": int(segments)})
    replay.step(8)

    def add():
        with facts.in_viewport():
            bpy.ops.object.modifier_add(type="BOOLEAN")

    replay.step(9, both(click("GateWall"), add))
    new = wall().modifiers["Boolean"]
    lines = [facts.expect("a new Boolean modifier", (new.operation, new.solver, new.operand_type, new.object, new.show_in_editmode), ("DIFFERENCE", "EXACT", "OBJECT", None, False))]

    def pick():
        new.object = cutter()

    replay.step(10, pick)
    replay.step(11, both(click("Cutter"), lambda: setattr(cutter(), "display_type", "WIRE")))
    replay.step(12, lambda: setattr(cutter(), "hide_render", True)).step(13)
    replay.step(14, click("GateWall"))
    replay.step(15, after=lambda: bpy.ops.object.modifier_apply(modifier="Boolean"))
    replay.step(16, click("Cutter"), lambda: bpy.ops.object.delete())
    front = lambda: choose(lambda face: face.normal.y < -0.9)  # noqa: E731
    replay.step(17, click("GateWall"), front)
    lines.append(facts.expect("faces with more than 4 corners", sorted(len(face.vertices) for face in wall().data.polygons if len(face.vertices) > 4), [20, 20]))
    replay.step(18)
    whole = len(wall().data.polygons)

    def triangles():
        bpy.ops.mesh.quads_convert_to_tris(quad_method="BEAUTY", ngon_method="BEAUTY")
        wall().update_from_editmode()
        lines.append(facts.expect("Ctrl + T makes 18 triangles of the front", len(wall().data.polygons), whole + 17))
        bpy.ops.ed.undo_push(message="Triangulate")

    replay.step(19, triangles)
    replay.step(20)
    replay.all_after(0)
    lines.append(replay.line())
    made = corners(wall())
    common.reset_scene()
    lines.append(facts.expect("the corners of ruins.gate_wall are those of the steps", corners(ruins.gate_wall()) == made, True))
    return lines


def by_hand():
    """The exercise as the last hint gives it, with the keys. The gray cube becomes the wall."""
    bpy.ops.wm.read_factory_settings()
    resize, move = (lambda value: bpy.ops.transform.resize(value=value)), (lambda value: bpy.ops.transform.translate(value=value))
    wall = bpy.context.object
    wall.name = "TowerWall"
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    resize((2, 0.5, 3))
    move((2, 0.5, 3))
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.mesh.primitive_cube_add()
    resize((0.1, 1, 0.8))
    move((1, 0.5, 2))
    bpy.ops.object.duplicate_move(TRANSFORM_OT_translate={"value": (2, 0, 0)})
    bpy.ops.mesh.primitive_cylinder_add()
    bpy.ops.transform.rotate(value=math.radians(90), orient_axis="X")
    resize((0.6, 0.6, 0.6))
    resize((1, 2, 1))
    move((2, 0.5, 4.4))
    cutters = [obj for obj in bpy.context.scene.objects if obj.type == "MESH" and obj != wall]
    for cutter in cutters:
        modifier = wall.modifiers.new("Boolean", "BOOLEAN")
        modifier.object = cutter
    return wall, cutters


def prove_checks(lesson):
    proofs = studio.Proofs(lesson)
    good, bad = proofs.good, proofs.bad

    def scene(apply=False, change=None):
        common.reset_scene()
        wall = ruins.tower_wall(apply=apply)
        if change:
            change(wall)
        bpy.context.view_layer.update()

    scene(True)
    good("the wall of the picture, applied and without cutters")
    scene()
    good("three live modifiers with hidden cutters")
    wall, cutters = by_hand()
    bad("the last hint before the click on the cameras", "No cutter shows")
    for cutter in cutters:
        cutter.hide_render = True
    good("the last hint, key by key")

    def turned(wall):
        for obj in bpy.context.scene.objects:
            obj.matrix_world = Matrix.Translation((3, 1, 0)) @ Matrix.Rotation(math.radians(90), 4, "Z") @ obj.matrix_world

    scene(change=turned)
    good("the wall turned and at another place")

    def solver(name):
        def change(wall):
            for modifier in wall.modifiers:
                modifier.solver = name

        return change

    for name in ("FLOAT", "MANIFOLD"):
        scene(change=solver(name))
        good(f"the solver {name.title()}")

    def collected(wall):
        together = bpy.data.collections.new("Cutters")
        bpy.context.scene.collection.children.link(together)
        for name in ("Slit1", "Slit2", "Window"):
            together.objects.link(bpy.data.objects[name])
        wall.modifiers.clear()
        modifier = wall.modifiers.new("Boolean", "BOOLEAN")
        modifier.operand_type, modifier.collection = "COLLECTION", together

    scene(change=collected)
    good("one modifier with a collection of cutters")
    common.reset_scene()
    ruins.tower_wall(panel=True)
    good("the wall with a sunken panel")

    # Each mistake alone.
    everything = [check["label"] for check in lesson["checks"]]
    common.reset_scene()
    ruins.gate_wall()
    bad("the gate of the steps", *everything, silent="No object")

    def scaled(wall):
        wall.data.transform(Matrix.Diagonal((0.5, 1, 1, 1)))
        wall.scale.x = 2

    scene(True, scaled)
    bad("the length made in Object Mode", "Its scale is 1")

    def shorter(wall):
        for vert in wall.data.vertices:
            vert.co.z -= 0.5 if vert.co.z > 5.5 else 0

    scene(True, shorter)
    bad("a wall of 5.5 m", "It is 4 x 1 x 6 m")

    def middle(wall):
        wall.data.transform(Matrix.Translation((-2, -0.5, -3)))
        wall.location = (2, 0.5, 3)

    scene(True, middle)
    bad("the origin in the middle", "Its origin is in a bottom corner")

    def another(wall):
        extra = ruins.new("Hole", ruins.prism([(1.8, 1), (2.2, 1), (2.2, 1.5), (1.8, 1.5)], -0.5, 1.5), turned=False)
        ruins.cut(wall, [extra], apply=False)

    scene(change=another)
    bad("a fourth opening", "Three openings")

    def stops(wall):
        bpy.data.objects["Slit1"].location.y = 0.7

    scene(change=stops)
    bad("a slit that stops inside the wall", "Three openings", "Two are arrow slits")
    facts.fails(
        lesson, "that slit",
        openings='"TowerWall" has 2 openings all the way through, needs 3. A hole stops inside the wall',
        opening_shape='1 opening of "TowerWall" is a slit, much higher than wide, needs 2',
    )  # fmt: skip

    def empty(wall):
        wall.modifiers[2].object = None

    scene(change=empty)
    bad("a modifier without a cutter", "Three openings", "Above them is a round window")

    def wide(wall):
        bpy.data.objects["Slit1"].data.transform(Matrix.Translation((1, 0, 0)) @ Matrix.Diagonal((3, 1, 1, 1)) @ Matrix.Translation((-1, 0, 0)))

    scene(change=wide)
    bad("a slit of 0.6 m", "Two are arrow slits")

    def short(wall):
        bpy.data.objects["Slit1"].data.transform(Matrix.Translation((0, 0, 2)) @ Matrix.Diagonal((1, 1, 0.5, 1)) @ Matrix.Translation((0, 0, -2)))

    scene(change=short)
    bad("a slit of 0.8 m high", "Two are arrow slits")

    def window(by, up):
        x, z, _width = ruins.WINDOW
        return lambda wall: bpy.data.objects["Window"].data.transform(Matrix.Translation((x, 0, z)) @ Matrix.Diagonal((by, 1, up, 1)) @ Matrix.Translation((-x, 0, -z)))

    scene(change=window(0.6, 0.6))
    bad("a window of 0.7 m", "Above them is a round window")
    scene(change=window(1.8, 1))
    bad("an oval window", "Above them is a round window")

    def square(wall):
        x, z, width = ruins.WINDOW
        half = width / 2
        bpy.data.objects.remove(bpy.data.objects["Window"])
        ruins.cut(wall, [ruins.new("Window", ruins.prism([(x - half, z - half), (x + half, z - half), (x + half, z + half), (x - half, z + half)], -0.5, 1.5), turned=False)], apply=False)

    scene(change=square)
    bad("a square window", "Above them is a round window")
    scene(change=lambda wall: setattr(bpy.data.objects["Window"], "hide_render", False))
    bad("a cutter that a render shows", "No cutter shows")

    def left(wall):
        cutter = ruins.tower_cutters()[0]
        for obj in list(bpy.context.scene.objects):
            if obj not in (wall, cutter):
                bpy.data.objects.remove(obj)

    scene(True, left)
    bad("a cutter that is left after Apply", "No cutter shows")

    def torn(wall):
        inside = next(face.index for face in wall.data.polygons if abs(face.normal.x) > 0.9 and 0.5 < face.center.x < 3.5 and face.center.z < 3)
        bm = bmesh.new()
        bm.from_mesh(wall.data)
        bm.faces.ensure_lookup_table()
        bmesh.ops.delete(bm, geom=[bm.faces[inside]], context="FACES")
        bm.to_mesh(wall.data)
        bm.free()

    scene(True, torn)
    bad("a slit without one of its sides", "The wall is closed")
    scene(True, lambda wall: wall.data.flip_normals())
    bad("a wall that is inside out", "All its faces look outwards")

    def fine(wall):
        bpy.data.objects.remove(bpy.data.objects["Window"])
        x, z, width = ruins.WINDOW
        turns = [math.tau * number / 200 for number in range(200)]
        ruins.cut(wall, [ruins.new("Window", ruins.prism([(x + math.cos(turn) * width / 2, z + math.sin(turn) * width / 2) for turn in turns], -0.5, 1.5), turned=False)], apply=False)

    scene(change=fine)
    bad("a window with 200 corners", "It is light")
    return proofs


def prove_facts(lesson):
    keys = facts.Keys()
    common.reset_scene()
    wall = ruins.new("Wall", ruins.gate(opening=None, panel=NO_PANEL), turned=False)
    modifier = wall.modifiers.new("Boolean", "BOOLEAN")
    names = {name: [item.name for item in modifier.bl_rna.properties[name].enum_items] for name in ("operation", "solver")}
    shows = [item.name for item in bpy.types.Object.bl_rna.properties["display_type"].enum_items]
    lines = [
        facts.expect("the names in the Boolean panel", names, {"operation": ["Intersect", "Union", "Difference"], "solver": ["Float", "Exact", "Manifold"]}),
        facts.expect("Display As has", [name in shows for name in ("Bounds", "Wire")], [True, True]),
        facts.expect("Ctrl + T in Edit Mode", keys.on("Mesh", "T", ctrl=True), ["mesh.quads_convert_to_tris"]),
        facts.expect("Triangulate Faces is in the Face menu", "Triangulate Faces" in facts.menu_rows("VIEW3D_MT_edit_mesh_faces"), True),
    ]
    common.reset_scene()
    pieces = {make.__name__: sum(len(face.vertices) - 2 for face in make().data.polygons) for make in (ruins.gate_wall, ruins.tower_wall)}
    return [*lines, f"triangles of each piece: {pieces}"]


def prove(lesson):
    return [*prove_steps(lesson), common.assert_select_modes(lesson), *prove_checks(lesson), *prove_facts(lesson)]


if __name__ == "__main__":
    studio.write_lesson_files(LESSON_ID, None, export, prove, {}, limits=(80_000, 0), near=0.03)
