"""Builds the kit of lesson 9-01 as its steps do, proves the checks of the exercise and writes the shapes for the site.

The pieces come from `ruins.py`. The keys in the text of the steps are pressed in Blender, and what they make must be
those pieces.

Run it with `node scripts/run-blender.mjs solutions/9-01-modular-kit.py`, then `npm run sync`.
"""

import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))

import common  # noqa: E402
import facts  # noqa: E402
import ruins  # noqa: E402
import shipping  # noqa: E402
import studio  # noqa: E402
from replay import Replay, choose  # noqa: E402

LESSON_ID = "9-01-modular-kit"
BUILD = common.repo_root() / "lessons" / "assets" / LESSON_ID / "build.json"
FLAT = ((0, 0), (0, 0))
SUNKEN = (ruins.PANEL, (0, 0))
RAISED = (ruins.PANEL, ruins.PLATE)
# The objects of the page and their names in Blender.
NAMES = {
    "wall": "Wall", "wall_b": "Wall.001", "wall_c": "Wall.002", "wall_d": "Wall.003",
    "floor": "Floor", "floor_b": "Floor.001", "floor_c": "Floor.002", "floor_d": "Floor.003", "post": "Post",
}  # fmt: skip
PLACES = {"wall": (0, 0, 0), "wall_b": (2, 0, 0), "wall_c": (0, -2, 0), "wall_d": (0, -4, 0), "floor": (0, 0, 0), "floor_b": (2, 0, 0), "floor_c": (0, -2, 0), "floor_d": (2, -2, 0)}
POST_MADE, POST_FITS = (5, 0, 0), (-0.5, 0, 0)
CUBE = ((-1, -1, -1), (1, 1, 1))


def shape(wall=(*CUBE, FLAT), floor=None, post=None, copies=(), turned=False, origin=False, run=False):
    """All objects of the lesson with the faces that they have in the end. What is not there yet lies on one point of the piece that it comes from."""

    def put(name, bm, at=(0, 0, 0), turn=0, there=True, fold=(0, 0, 0)):
        obj = ruins.new(name, bm)
        obj.data.transform(Matrix.Translation(at) @ Matrix.Rotation(math.radians(turn), 4, "Z") if there else Matrix.Translation(fold) @ Matrix.Scale(0, 4))
        obj.data.update()

    for part in ("wall", "wall_b", "wall_c", "wall_d"):
        at = (0, 0, 0) if turned and part == "wall_c" else PLACES[part]
        put(part, ruins.paneled(*wall), at, 90 if part in ("wall_c", "wall_d") else 0, part == "wall" or part in copies, (-0.25, -1, 1) if part == "wall_d" else (1, 0.25, 1))
    for part in ("floor", "floor_b", "floor_c", "floor_d"):
        put(part, ruins.slab(*(floor or (*CUBE, 0))), PLACES[part], 0, bool(floor) and (part == "floor" or part in copies), (1, -1, 0.1) if part != "floor_d" else (3, -1, 0.1))
    size, at = post or (CUBE, POST_MADE)
    put("post", ruins.paneled(*size), at, there=bool(post), fold=(5, 0, 0))
    mark = shipping.add_origin(bpy.data.objects["wall"], 0.07)
    if not origin:
        mark.data.transform(Matrix.Scale(0, 4))
    for name, make, kind in (("pillar", ruins.PILLAR_STACK, ruins.PILLAR), ("low_wall", ruins.LOW_WALL_STACK, ruins.LOW_WALL)):
        for number in range(3 if name == "pillar" else 2):
            x = number * (ruins.PILLAR[0] + ruins.LOW_WALL[0]) + (ruins.PILLAR[0] if name == "low_wall" else 0)
            put(f"{name}_{number}", ruins.stacked(kind, make), (x - 4.5, -0.5, 0), there=run)
    if run:
        for part in ("wall", "origin"):
            bpy.data.objects["Origin" if part == "origin" else part].data.transform(Matrix.Scale(0, 4))


THIN = ((0, 0, 0), ruins.WALL)
DONE = (*THIN, SUNKEN)
SLAB = ((0, -2, 0), (2, 0, 0.2))
FLOOR = (*SLAB, ruins.BEVEL)
POST = ((0, 0, 0), ruins.POST)
FLOORS = ("floor_b", "floor_c", "floor_d")
MADE = {"wall": DONE, "floor": FLOOR, "post": (POST, POST_MADE)}
STAGES = {
    "cube": {},
    "up": {"wall": ((-1, -1, 0), (1, 1, 2), FLAT), "origin": True},
    "side": {"wall": ((0, -1, 0), (2, 1, 2), FLAT), "origin": True},
    "thin": {"wall": (*THIN, FLAT), "origin": True},
    "panel": {"wall": DONE, "origin": True},
    "floor_cube": {"wall": DONE, "floor": (*CUBE, 0)},
    "floor_flat": {"wall": DONE, "floor": (*SLAB, 0)},
    "floor_done": {"wall": DONE, "floor": FLOOR},
    "post_cube": {**MADE, "post": (CUBE, POST_MADE)},
    "post": MADE,
    "floors_two": {**MADE, "copies": FLOORS[:1]},
    "floors_four": {**MADE, "copies": FLOORS},
    "walls_two": {**MADE, "copies": (*FLOORS, "wall_b")},
    "turned": {**MADE, "copies": (*FLOORS, "wall_b", "wall_c"), "turned": True},
    "moved": {**MADE, "copies": (*FLOORS, "wall_b", "wall_c")},
    "walls_four": {**MADE, "copies": (*FLOORS, "wall_b", "wall_c", "wall_d")},
    "corner": {**MADE, "copies": tuple(PLACES), "post": (POST, POST_FITS)},
    "room": {**MADE, "wall": (*THIN, RAISED), "copies": tuple(PLACES), "post": (POST, POST_FITS)},
    "run": {"run": True},
}
SLOTS = ("floor_sides", "floor_edge", "floor_top")
PARTS = {
    "panel": ("wall", lambda _at, _normal, slot: slot == 1),
    "wall_sides": "wall",
    "wall_b": "wall_b", "wall_c": "wall_c", "wall_d": "wall_d",
    **{name: ("floor", lambda _at, _normal, slot, wanted=number: slot == wanted) for number, name in enumerate(SLOTS)},
    "floor_b": "floor_b", "floor_c": "floor_c", "floor_d": "floor_d",
    "post": "post",
    "origin": "Origin",
    **{f"pillar_{number}": f"pillar_{number}" for number in range(3)},
    **{f"low_wall_{number}": f"low_wall_{number}" for number in range(2)},
}  # fmt: skip


def export(path):
    stone = {"color": ruins.STONE, "roughness": 0.9}
    shipping.export(path, {name: lambda options=options: shape(**options) for name, options in STAGES.items()}, PARTS, {"*": stone, "origin": shipping.ORIGIN}, apart=["run"])


def snapped(axis: str, by: float):
    """Alt + D and a move along an axis, with the mouse."""
    return lambda: bpy.ops.object.duplicate_move_linked(TRANSFORM_OT_translate={"value": [by if letter == axis else 0 for letter in "XYZ"]})


def click(*names):
    def clicked():
        for obj in bpy.context.scene.objects:
            obj.select_set(obj.name in names)
        bpy.context.view_layer.objects.active = bpy.data.objects[names[-1]]

    return clicked


def both(*acts):
    def act():
        for one in acts:
            one()

    return act


def prove_steps(lesson):
    """Every step in Blender's own new file. The keys come from the text."""
    bpy.ops.wm.read_factory_settings()
    replay = Replay(lesson, json.loads(BUILD.read_text()), leave={"origin"}, plain=True, objects=NAMES)
    front = lambda: choose(lambda face: face.normal.y < -0.9 and face.calc_area() > 1.5)  # noqa: E731
    top = lambda: choose(lambda face: face.normal.z > 0.9)  # noqa: E731
    for number in range(1, 5):
        replay.step(number)
    replay.step(5, after=front)
    replay.step(6).step(7).step(8).step(9)
    replay.step(10, before=top)
    replay.step(11).step(12).step(13)
    # Sides that touch are two faces in one place.
    replay.step(14, click("Floor"), snapped("X", 2), doubled=True)
    replay.step(15, click("Floor.001", "Floor"), snapped("Y", -2), doubled=True)
    replay.step(16, click("Wall"), snapped("X", 2), doubled=True)
    replay.step(17, both(click("Wall"), snapped("X", 0)), doubled=True)
    replay.step(18, after=lambda: bpy.ops.transform.translate(value=(0, -2, 0)), doubled=True)
    replay.step(19, after=snapped("Y", -2), doubled=True)
    replay.step(20, doubled=True)
    # The corner of the post that is nearest to the eye, and the corner where the two walls touch.
    held, target = Vector((*POST_MADE[:2], 0)) + Vector((0.5, 0, 2)), Vector((0, 0, 2))
    replay.step(21, click("Post"), lambda: bpy.ops.transform.translate(value=target - held), doubled=True)
    replay.step(22, click("Wall"), doubled=True)
    replay.step(23, doubled=True)
    replay.all_after(0)
    walls = {obj.data.name for obj in bpy.context.scene.objects if obj.name.startswith("Wall")}
    lines = [replay.line(), facts.expect("the meshes of the four walls", len(walls), 1)]
    # What the steps make are the pieces that ruins.py gives to the other lessons.
    made = {name: sorted(tuple(round(value, 4) + 0.0 for value in vert.co) for vert in bpy.data.objects[name].data.vertices) for name in ("Wall", "Floor", "Post")}
    placed = sorted((obj.name.split(".")[0], *(round(value, 3) + 0.0 for value in obj.matrix_world.translation)) for obj in bpy.context.scene.objects if obj.type == "MESH")
    common.reset_scene()
    ruins.room()
    for name, points in made.items():
        if sorted(tuple(round(value, 4) + 0.0 for value in vert.co) for vert in bpy.data.objects[name].data.vertices) != points:
            common.fail(f"{name} of ruins.py is not the piece of the steps")
    lines.append(facts.expect("the pieces of ruins.room", sorted((obj.name.split(".")[0], *(round(value, 3) + 0.0 for value in obj.matrix_world.translation)) for obj in bpy.context.scene.objects), placed))
    return lines


def by_hand():
    """The exercise as the last hint gives it, with the keys. The gray cube becomes the pillar."""
    bpy.ops.wm.read_factory_settings()

    def shaped(name, sizes, moves):
        obj = bpy.context.object
        obj.name = name
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.transform.resize(value=sizes)
        bpy.ops.transform.translate(value=moves)
        bpy.ops.mesh.select_mode(type="FACE")
        choose(lambda face: face.normal.y < -0.9)
        bpy.ops.mesh.inset(thickness=0.2)
        bpy.ops.mesh.extrude_region_move(TRANSFORM_OT_translate={"value": (0, 0.1, 0)})
        bpy.ops.object.mode_set(mode="OBJECT")

    shaped("Pillar", (0.5, 0.5, 1.5), (0.5, 0.5, 1.5))
    bpy.ops.mesh.primitive_cube_add()
    shaped("LowWall", (1.5, 0.5, 0.5), (1.5, 0.5, 0.5))
    bpy.ops.transform.translate(value=(1, 0, 0))
    click("Pillar")()
    snapped("X", 4)()
    snapped("X", 4)()
    click("LowWall")()
    snapped("X", 4)()


def prove_checks(lesson):
    proofs = studio.Proofs(lesson)
    good, bad = proofs.good, proofs.bad

    def scene(change=None, walls=2):
        common.reset_scene()
        ruins.run(walls)
        if change:
            change()

    scene()
    good("the run of the picture")
    scene(walls=4)
    good("a longer run")
    by_hand()
    good("the last hint, key by key")

    def corner():
        bpy.data.objects["LowWall.001"].location, bpy.data.objects["LowWall.001"].rotation_euler.z = (5, 1, 0), math.radians(90)
        bpy.data.objects["Pillar.002"].location = (4, 4, 0)

    scene(corner)
    good("a run that turns a corner")

    def elsewhere():
        for obj in bpy.context.scene.objects:
            obj.location += Vector((3, -7, 0))

    scene(elsewhere)
    good("the run at another place")

    def turned():
        for name in ("LowWall", "Pillar"):
            bpy.data.objects[name].data.transform(Matrix.Rotation(math.radians(90), 4, "Z"))
        for obj in bpy.context.scene.objects:
            obj.location = (0, obj.location.x, 0)

    scene(turned)
    good("pieces made along Y")

    def with_bevel():
        for obj in bpy.context.scene.objects:
            bevel = obj.modifiers.new("Bevel", "BEVEL")
            bevel.width, bevel.segments = 0.03, 1

    scene(with_bevel)
    good("with a Bevel modifier on every piece")

    # Each mistake alone.
    everything = [check["label"] for check in lesson["checks"]]
    common.reset_scene()
    ruins.room()
    bad("the room of the steps", *everything, silent="No object")

    def scaled():
        bpy.data.objects["LowWall"].data.transform(Matrix.Diagonal((0.5, 1, 1, 1)))
        for name in ("LowWall", "LowWall.001"):
            bpy.data.objects[name].scale.x = 2

    scene(scaled)
    bad("the length made in Object Mode", "Every piece has a scale")

    def cap():
        for vert in bpy.data.objects["Pillar"].data.vertices:
            if vert.co.z > 2.55 and vert.co.y > 0.5:
                vert.co.y += 0.1

    def longer():
        bpy.data.objects["LowWall"].data.transform(Matrix.Diagonal((1.1, 1, 1, 1)))

    scene(cap)
    bad("a cap that sticks out at the back", "Pillar is 1 x 1 x 3 m")
    scene(longer)
    bad("a low wall that is too long", "LowWall is 3 x 1 x 1 m", "The pieces touch")

    def middle():
        for name in ("LowWall", "Pillar"):
            size = Vector(ruins.LOW_WALL if name == "LowWall" else ruins.PILLAR)
            bpy.data.objects[name].data.transform(Matrix.Translation(-size / 2))
            for obj in bpy.context.scene.objects:
                if obj.name.startswith(name):
                    obj.location += size / 2

    scene(middle)
    bad("the origins in the middle", "The origin of both")

    def plain():
        for name, size in (("LowWall", ruins.LOW_WALL), ("Pillar", ruins.PILLAR)):
            old = bpy.data.objects[name].data
            new = ruins.new("Box", ruins.stacked(size, ((0, 0, 0), (0, 0, size[2]))))
            for obj in list(bpy.context.scene.objects):
                if obj.data == old:
                    obj.data = new.data
            bpy.data.objects.remove(new)

    scene(plain)
    bad("two plain boxes", "Both have some detail")

    def fine():
        for obj in bpy.context.scene.objects:
            obj.modifiers.new("Bevel", "BEVEL").segments = 8
            obj.modifiers["Bevel"].width = 0.02

    scene(fine)
    bad("a round bevel with 8 segments", "Both are light")
    scene(lambda: bpy.data.objects["Pillar"].data.flip_normals())
    bad("a pillar that is inside out", "All faces look outwards")

    def own(name):
        bpy.data.objects[name].data = bpy.data.objects[name].data.copy()

    scene(lambda: own("Pillar.001"))
    bad("a pillar made with Shift + D", "At least 3 pillars")
    scene(lambda: own("LowWall.001"))
    bad("a low wall made with Shift + D", "At least 2 low walls")

    def off_grid():
        for obj in bpy.context.scene.objects:
            obj.location.x += 0.3

    scene(off_grid)
    bad("the whole run beside the grid", "Every piece stands on the 1 m grid")

    def move(name, by):
        bpy.data.objects[name].location.x += by

    scene(lambda: move("Pillar.002", 0.2))
    bad("a gap", "Every piece stands on the 1 m grid", "The pieces touch")
    scene(lambda: move("Pillar.002", -1))
    bad("an overlap of a whole meter", "The pieces touch")

    def beside():
        bpy.data.objects["Pillar.002"].location = (0, 1, 0)

    scene(beside)
    bad("two pillars side by side", "A pillar stands at both ends")
    scene(lambda: bpy.data.objects["Pillar.002"].select_set(True) or bpy.data.objects.remove(bpy.data.objects["Pillar.002"]))
    bad("only 2 pillars", "At least 3 pillars", "A pillar stands at both ends")
    return proofs


def prove_facts(lesson):
    keys = facts.Keys()
    bpy.ops.wm.read_factory_settings()
    settings = bpy.context.scene.tool_settings
    snaps = {item.identifier: item.name for item in settings.bl_rna.properties["snap_elements"].enum_items_static}
    lines = [
        facts.expect("the cube of a new file", [round(value, 3) for value in bpy.data.objects["Cube"].dimensions], [2, 2, 2]),
        facts.expect("snapping in a new file", (settings.use_snap, settings.snap_elements_base, settings.snap_target), (False, {"INCREMENT"}, "CLOSEST")),
        facts.expect("the snap targets of the text", [snaps[name] for name in ("INCREMENT", "VERTEX")], ["Increment", "Vertex"]),
        facts.expect("Shift + Tab, Alt + D and F2", [keys.on("3D View", "TAB", shift=True), keys.on("Object Mode", "D", alt=True), keys.on("Window", "F2")], [["wm.context_toggle"], ["object.duplicate_move_linked"], ["TOPBAR_PT_name"]]),
        facts.expect("the Object menu has", [row in facts.menu_rows("VIEW3D_MT_object") for row in ("Duplicate Linked",)], [True]),
    ]
    common.reset_scene()
    pieces = {make.__name__: sum(len(face.vertices) - 2 for face in make().data.polygons) for make in (ruins.wall, ruins.floor, ruins.post, ruins.low_wall, ruins.pillar)}
    return [*lines, f"triangles of each piece: {pieces}"]


def prove(lesson):
    return [*prove_steps(lesson), common.assert_select_modes(lesson), *prove_checks(lesson), *prove_facts(lesson)]


if __name__ == "__main__":
    studio.write_lesson_files(LESSON_ID, None, export, prove, {}, limits=(80_000, 0), near=0.03)
