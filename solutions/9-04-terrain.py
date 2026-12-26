"""Lesson 9-04: a ground of 20 x 20 m with a hill, and the arena of the exercise. Proportional editing does both.

The shapes are what Blender's own operators make, with the numbers of the text. Run it with
`npm run solutions -- 9-04-terrain`.
"""

import json
import math
import sys
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402
import facts  # noqa: E402
import ground  # noqa: E402
import studio  # noqa: E402

LESSON_ID = "9-04-terrain"
CORNER = (-10, 10)
SQUARES = ground.SQUARES


def fresh():
    """A new file without its cube, as after step 1."""
    bpy.ops.wm.read_factory_settings()
    bpy.data.objects.remove(bpy.data.objects["Cube"])


def ground_now():
    return bpy.context.view_layer.objects.active


def places() -> list:
    obj = ground_now()
    if obj.mode == "EDIT":
        obj.update_from_editmode()
    return [tuple(vert.co) for vert in obj.data.vertices]


# The steps


def small():
    bpy.ops.mesh.primitive_grid_add()


def large():
    bpy.data.objects.remove(ground_now())
    ground.sheet()


def named():
    ground_now().name = "Ground"


def corner():
    if ground.pick(lambda x, y: (x, y) == CORNER) != 1:
        common.fail("there is no point in the corner")


def pulled(reach=None, falloff="SMOOTH"):
    """G, Z, 4 from the flat ground. The panel Move does the same again with other settings."""

    def do():
        for vert in ground_now().data.vertices if ground_now().mode == "OBJECT" else ():
            vert.co.z = 0
        bpy.ops.object.mode_set(mode="OBJECT")
        for vert in ground_now().data.vertices:
            vert.co.z = 0
        corner()
        ground.pull(4, reach, falloff)

    return do


def undone():
    bpy.ops.object.mode_set(mode="OBJECT")
    for vert in ground_now().data.vertices:
        vert.co.z = 0
    corner()


def path():
    if ground.pick(lambda x, y: y == 10 and x >= 0) != 11:
        common.fail("the far edge has another number of points")


def ridge():
    ground.pull(2, 5)


def soft():
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.shade_smooth()


WALK = (
    ("s2", small, "small"),
    ("s3", large, "flat"),
    ("s4", named, "flat"),
    ("s5", corner, "flat"),
    ("s6", pulled(), "spike"),
    ("s7", undone, "flat"),
    ("s8", pulled(3), "bump"),
    ("s9", pulled(10), "hill"),
    ("s10", pulled(10, "SPHERE"), "ball"),
    ("s11", pulled(10, "RANDOM"), "rough"),
    ("s12", pulled(10), "hill"),
    ("s14", path, "hill"),
    ("s15", ridge, "ridge"),
    ("s17", soft, "soft"),
)
SMOOTH = ("soft", "arena")


def walk(until=None, after=lambda _step, _shape: None):
    fresh()
    for step, do, shape in WALK:
        do()
        bpy.context.view_layer.update()
        after(step, shape)
        if step == until:
            break


# The shapes for the site


def number(i: int, j: int) -> int:
    return j * (SQUARES + 1) + i


def thrown(found: list) -> bool:
    """Whether Blender can have made this with Random: each point gets a part of what Linear would give it, and the corner all."""
    return found[number(0, SQUARES)][2] == 4 and all(-1e-4 <= z <= 4 * max(0, 1 - math.dist((x, y), CORNER) / 10) + 1e-4 for x, y, z in found)


def last_rough() -> list | None:
    """The heights of Random in the build.json of the last run. Blender throws others each time, and the file should not change for that."""
    old = common.repo_root() / "lessons" / "assets" / LESSON_ID / "build.json"
    row = json.loads(old.read_text())["shapes"].get("rough") if old.exists() else None
    found = [tuple(row[at : at + 3]) for at in range(0, len(row), 3)] if row else None
    return found if found and len(found) == (SQUARES + 1) ** 2 and thrown(found) else None


def export(path):
    shapes = {}

    def take(_step, shape):
        found = places()
        if shape == "small":
            # Blender's new grid has 10 squares on a side. Every second line of the large one lies on the one before it.
            side = 11
            found = [found[(j // 2) * side + i // 2] for j in range(SQUARES + 1) for i in range(SQUARES + 1)]
        if shape in shapes and max(math.dist(one, other) for one, other in zip(shapes[shape], found)) > 1e-4:
            common.fail(f"the shape {shape} is not the same in two steps")
        if shape == "rough":
            if not thrown(found):
                common.fail("Random does something else than the proof in thrown() says")
            found = LAST_ROUGH or found
        shapes[shape] = found

    walk(after=take)
    faces = [tuple(face.vertices) for face in ground_now().data.polygons]
    fresh()
    ground.arena()
    shapes["arena"] = places()
    if [tuple(face.vertices) for face in ground_now().data.polygons] != faces:
        common.fail("the two grounds have other faces")
    # The site draws no lines on clay, as Blender draws none in Object Mode. With them nobody would see Shade Smooth.
    mesh = bpy.data.meshes.new("Ground")
    mesh.from_pydata(shapes["flat"], [], faces)
    points = {
        "corner": [number(0, SQUARES)],
        "far_edge": [number(i, SQUARES) for i in range(SQUARES // 2, SQUARES + 1)],
        "all": list(range((SQUARES + 1) ** 2)),
    }
    common.export_build(path, mesh, shapes, {"ground": list(range(len(mesh.polygons)))}, vertex_groups=points, smooth=list(SMOOTH), clay=["soft"])


# The proofs


def slopes(obj) -> float:
    return max(math.degrees(math.acos(min(1, abs(face.normal.z)))) for face in obj.data.polygons)


def heights_within(radius: float) -> float:
    return max(abs(z) for x, y, z in places() if math.hypot(x, y) <= radius)


def prove_steps(lesson) -> list:
    steps = {step["id"]: step for step in lesson["steps"]}
    text = {name: step["text"] for name, step in steps.items()}
    found = {}

    def look(name, shape):
        step, obj = steps[name], ground_now()
        if step["model"] != shape or (step["mode"] == "edit") != (obj.mode == "EDIT"):
            common.fail(f"step {name} shows {step['model']} in {step['mode']} mode, and the walk is at {shape} in {obj.mode}")
        if obj.mode == "EDIT":
            obj.update_from_editmode()
            chosen = {(round(vert.co.x), round(vert.co.y)) for vert in obj.data.vertices if vert.select}
            wanted = {"corner": {CORNER}, "far_edge": {(x, 10) for x in range(11)}}[step["select"][0]]
            facts.expect(f"selected in step {name}", chosen, wanted)
            obj.data.update()
            found[name] = slopes(obj), heights_within(4)

    walk(after=look)
    for name, *words in (
        ("s6", "Press G, then Z, type 4"), ("s8", "Press G, then Z", "about 3 m", "Type 4"), ("s9", "Proportional Size", "type 10"),
        ("s10", "Sphere"), ("s11", "Random"), ("s12", "Smooth"), ("s15", "Press G, then Z, type 2", "Proportional Size", "type 5"),
        ("s17", "Object > Shade Smooth"),
    ):  # fmt: skip
        studio.said(text[name], *words)
    studio.listed(lesson, "s3", "X Subdivisions: 20", "Y Subdivisions: 20", "Size: 20")
    steepest = round(found["s12"][0])
    studio.said(text["s13"], f"about {steepest} degrees", "45 degrees")
    if found["s10"][0] < 55 or found["s11"][0] < 45:
        common.fail(f"Sphere is {found['s10'][0]:.0f} degrees steep and Random {found['s11'][0]:.0f}, not too steep to walk")
    return [
        facts.expect("the middle stays flat in all steps, to 4 m", max(high for _slope, high in found.values()), 0.0),
        f"the steepest place: Smooth {steepest}, Sphere {found['s10'][0]:.0f}, Random {found['s11'][0]:.0f} degrees",
    ]


def prove_checks(lesson):
    proofs = studio.Proofs(lesson)
    good, bad = proofs.good, proofs.bad

    def arena(**options):
        fresh()
        return ground.arena(**options)

    obj = arena()
    good(f"the ground of the hints, steepest {slopes(obj):.0f} degrees")
    bpy.ops.object.mode_set(mode="EDIT")
    good("the same in Edit Mode")
    for words, options in (("higher hills", {"up": 4}), ("smaller squares", {"squares": 30}), ("larger squares", {"squares": 10}), ("a wide opening", {"opening": 9.5}), ("Sharp", {"falloff": "SHARP"}), ("Linear", {"falloff": "LINEAR"})):
        arena(**options)
        good(words)
    arena()
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.quads_convert_to_tris()
    good("cut into triangles")
    obj = arena()
    obj.location = (3, 40, 1)
    obj.rotation_euler.z = math.pi / 2
    good("moved and turned")
    # Single hills, one pull after another, as in the steps.
    fresh()
    obj = ground.sheet(name="Arena")
    for x, y in ((-10, -9), (-10, -5), (-10, 0), (-10, 5), (-10, 10), (-5, 10), (0, 10), (5, 10), (10, 10), (10, 5), (10, 0), (10, -5), (10, -9)):
        ground.pick(lambda px, py, at=(x, y): (px, py) == at)
        ground.pull(2.2, 5)
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.shade_smooth()
    good("many single hills")

    walk()
    bad("the ground of the steps", "There is a mesh named Arena", "Its scale is 1", "It is 20 x 20 m", "It is one sheet", "The middle is flat", "Hills stand on three sides", "The fourth side is open", "The slopes are soft", "It is shaded smooth", "It has 2000", silent=("No object",))
    ground_now().name = "Arena"
    bad("the ground of the steps with the name Arena", "Hills stand on three sides")
    obj = arena(size=10, reach=2.5, up=1.5, opening=3.5)
    obj.scale = (2, 2, 2)
    bad("resized in Object Mode", "Its scale is 1")
    arena(size=16, opening=6, reach=4)
    bad("too small", "It is 20 x 20 m")
    arena(squares=40)
    bad("too many squares", "It has 2000")
    arena(smooth=False)
    bad("shaded flat", "It is shaded smooth")
    arena(reach=8)
    bad("a circle that reaches the middle", "The middle is flat")
    arena(up=1.5)
    bad("low hills", "Hills stand on three sides")
    arena(opening=0)
    bad("closed all round", "The fourth side is open")
    arena(falloff="CONSTANT")
    bad("Constant, a step all round", "The slopes are soft")
    arena(falloff="RANDOM")
    bad("Random, full of spikes", "The slopes are soft")
    arena(falloff="SPHERE", up=4)
    bad("Sphere, a wall at the bottom", "The slopes are soft")
    obj = arena()
    ground.pick(lambda x, y: (x, y) == (-7, 3))
    ground.pull(3)
    bpy.ops.object.mode_set(mode="OBJECT")
    bad("a forgotten O", "The slopes are soft")
    arena()
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.flip_normals()
    bad("upside down", "It is one sheet")
    arena()
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="DESELECT")
    bpy.ops.object.mode_set(mode="OBJECT")
    ground_now().data.polygons[370].select = True
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_mode(type="FACE")
    bpy.ops.mesh.delete(type="FACE")
    bad("a hole", "It is one sheet")
    return proofs


def prove_facts(lesson):
    keys = facts.Keys()
    text = {step["id"]: step["text"] for step in lesson["steps"]}
    fresh()
    small()
    made = len(ground_now().data.polygons), round(ground_now().dimensions.x, 3)
    counts = []
    for squares in (20, 40):
        fresh()
        obj = ground.sheet(squares=squares)
        counts.append(sum(len(face.vertices) - 2 for face in obj.data.polygons))
    studio.said(text["s18"], f"{counts[0]} triangles", f"{counts[1]}")
    names = [item.name for item in bpy.ops.transform.translate.get_rna_type().properties["proportional_edit_falloff"].enum_items]
    return [
        facts.expect("a new grid has squares and is wide", made, (100, 2.0)),
        facts.expect("triangles with 20 and with 40 squares on a side", counts, [800, 3200]),
        facts.expect("the falloff kinds in the text are Blender's", [name in names for name in ("Smooth", "Sphere", "Random")], [True] * 3),
        facts.expect("Shift + A > Mesh has Grid", "Grid" in facts.menu_rows("VIEW3D_MT_mesh_add"), True),
        facts.expect("Object has Shade Smooth", "Shade Smooth" in facts.menu_rows("VIEW3D_MT_object"), True),
        facts.expect("the key O in Edit Mode", keys.on("Mesh", "O"), ["wm.context_toggle"]),
    ]


if __name__ == "__main__":
    LAST_ROUGH = last_rough()  # now, because the file is made new
    studio.write_lesson_files(LESSON_ID, None, export, lambda lesson: [*prove_steps(lesson), *prove_checks(lesson), *prove_facts(lesson)], {}, limits=(100_000, 0), near=0.02)
