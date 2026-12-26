"""Builds the helmet of lesson 10-01 from its two drawings as the steps do, proves the checks of the exercise and writes the files for the site.

The drawings come from `drawings.py`, and the learner downloads them. The helmet and the shield come from `helmet.py`.
The keys in the text of the steps are pressed in Blender. What the learner does by eye, such as a row that goes onto a
drawn line, takes its numbers from the drawing.

Run it with `node scripts/run-blender.mjs solutions/10-01-reference.py`, then `npm run sync`.
"""

import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))

import common  # noqa: E402
import drawings  # noqa: E402
import facts  # noqa: E402
import helmet as making  # noqa: E402
import studio  # noqa: E402
from drawings import HELMET, SHIELD  # noqa: E402
from replay import TYPED, Replay, choose, cut, press  # noqa: E402
from sculpting import Layers  # noqa: E402

LESSON_ID = "10-01-reference"
ASSETS = common.repo_root() / "lessons" / "assets" / LESSON_ID
BUILD = ASSETS / "build.json"
NAMES = {"front": "Front picture", "side": "Side picture", "helmet": "Helmet"}
FILES = {"front": "helmet-front.png", "side": "helmet-side.png"}
PARTS = ("dome", "strip_front", "strip_rest", "crest_sides", "crest_top", "eye_rims", "eye_walls", "eye_floors")
UP = (0.5 - HELMET["ground"]) * HELMET["sheet"]
NEW = 5.0  # the size that Blender gives a new picture
# On the page the shield stands in the middle of the room that the pictures and the helmet need.
SHIELD_AT = (0, 0, 0)


def quad(view, size, at):
    """Where the corners of a picture are, beginning at its lower left one. Seen from the right, Y runs to the right."""
    x, y, z = at
    half = size / 2
    along = (lambda by: (x + by, y)) if view == "front" else (lambda by: (x, y + by))
    return [(*along(by), z + up) for by, up in ((-half, -half), (half, -half), (half, half), (-half, half))]


SIZE = HELMET["sheet"]
FRONT, SIDE = quad("front", SIZE, (0, 0.3, UP)), quad("side", SIZE, (-0.3, 0, UP))
PICTURES = {"front": FRONT, "side": SIDE}
# The steps in which X-ray is on.
SEEN_THROUGH = ("columns", "cuts", "round", "first_row", "front_fit", "side_rows", "side_fit", "crest_up", "crest")


def export(path):
    for name in drawings.SHEETS:
        common.write_png(ASSETS / f"{name}.png", drawings.pixels(name), few=True)
    common.reset_scene()
    obj, stages, origin = making.helmet()
    layers = Layers(core=(0, 0, 0.1))
    layers.add("helmet", obj, making.groups_of(obj, stages))
    for view, corners in PICTURES.items():
        layers.add(view, making.new(view, corners, [[0, 1, 2, 3]]))
    layers.add("shield", making.shield("shield"))
    shapes = {
        "empty": layers.shape(),
        "added": layers.shape(front=quad("front", NEW, (0, 0, 0))),
        "sized": layers.shape(front=quad("front", SIZE, (0, 0, 0))),
        "lined": layers.shape(front=quad("front", SIZE, (0, 0, UP))),
        "front_placed": layers.shape(front=True),
        "side_lined": layers.shape(front=True, side=quad("side", SIZE, (0, 0, UP))),
        "pictures": layers.shape(front=True, side=True),
        **{name: layers.shape(front=True, side=True, helmet=points) for name, points in stages.items()},
        "shield": layers.shape(shield=layers.places["shield"] + np.array(SHIELD_AT)),
    }
    strip = {number for name in ("strip_front", "strip_rest", "crest_top") for number in layers.groups[name]}
    pairs = [number for number, home in enumerate(origin) if home is None and making.crest_pair(stages["strip"][number]) == 6 and abs(stages["crest"][number][0]) < 0.02 and stages["crest"][number][1] > 0.2]
    points = {f"row_{row + 1}": [number for number, home in enumerate(origin) if home and home[0] == row] for row in range(6)}
    points["inner_rows"] = [number for number, home in enumerate(origin) if home and 0 < home[0] < 5]
    points["side_column"] = [number for number, home in enumerate(origin) if home and home[2] == 0]
    points["crest_7"] = pairs
    mesh = layers.mesh()
    strip_edges = [edge.index for edge in mesh.edges if any(set(edge.vertices) <= set(mesh.polygons[face].vertices) for face in strip)]
    turned = [[(0, 0), (1, 0), (1, 1), (0, 1)] if face.index in (*layers.groups["front"], *layers.groups["side"]) else [(0, 0)] * len(face.vertices) for face in mesh.polygons]
    images = {view: common.picture_of(drawings.pixels(file[:-4], bold=1.3), 512, runs=True) for view, file in FILES.items()}
    paper = {view: {"image": view, "uv": "Sheet", "metallic": 0, "roughness": 0.9} for view in FILES}
    common.export_build(
        path, mesh, shapes, layers.groups, edge_groups={"strip_edges": strip_edges}, vertex_groups=points,
        objects={"front": ["front"], "side": ["side"], "helmet": list(PARTS), "shield": ["shield"]},
        images=images, uvs={"Sheet": turned}, paints={name: paper for name in shapes if name not in ("empty", "shield")},
        wire={name: list(PARTS) for name in SEEN_THROUGH}, apart=["added"],
    )  # fmt: skip


def add_picture(file, view):
    """Shift + A > Image > Reference in the view of Numpad 1 or 3, as the window does it."""

    def act():
        for obj in bpy.context.selected_objects:
            obj.select_set(False)
        turn = (math.radians(90), 0, math.radians(90) if view == "side" else 0)
        with facts.in_viewport():
            bpy.ops.object.empty_image_add(filepath=str(ASSETS / file), relative_path=False, location=(0, 0, 0), rotation=turn, background=False)

    return act


def on(name):
    def act():
        for obj in bpy.context.scene.objects:
            obj.select_set(obj.name == name)
        bpy.context.view_layer.objects.active = bpy.data.objects[name]

    return act


def all_of(*acts):
    def act():
        for one in acts:
            one()

    return act


def box(test):
    """A box over points with X-ray on."""
    return lambda: choose(test, "vertex")


def at_height(row, fitted):
    height = HELMET["rows"][row] if fitted else making.BLOCK[2] * row / 5
    return box(lambda vert: abs(vert.co.z - height) < 1e-4)


def prove_steps(lesson):
    """Every step in Blender's own new file. The keys come from the text."""
    bpy.ops.wm.read_factory_settings()
    replay = Replay(lesson, json.loads(BUILD.read_text()), leave=("front", "side"), plain=True, objects={})
    lines = [facts.expect("Blender's new file has", sorted(obj.name for obj in bpy.context.scene.objects), ["Camera", "Cube", "Light"])]
    scale = lambda x=1, y=1: bpy.ops.transform.resize(value=(x, y, 1))  # noqa: E731
    slide = lambda y=0, z=0: bpy.ops.transform.translate(value=(0, y, z))  # noqa: E731

    replay.step(1, on("Cube"), lambda: bpy.ops.object.delete())
    replay.step(2)
    new = lambda: bpy.context.object  # noqa: E731

    def named(view):
        """The build knows an object by its part. Its name in Blender changes with F2."""
        replay.objects[view] = new().name

    replay.step(3, all_of(add_picture(FILES["front"], "front"), lambda: named("front")))
    lines.append(facts.expect("a new picture", (new().name, new().empty_display_type, new().empty_display_size, new().empty_image_depth, new().show_empty_image_only_axis_aligned), ("Empty", "IMAGE", NEW, "DEFAULT", False)))
    size = replay.says(4, r"type ([\d.]+)")
    replay.step(4, lambda: setattr(new(), "empty_display_size", size))
    replay.step(5)
    front = new()
    replay.step(6)
    size = replay.says(7, r"Size to ([\d.]+\d)")
    replay.step(7, all_of(add_picture(FILES["side"], "side"), lambda: named("side")), lambda: setattr(new(), "empty_display_size", size))
    side = new()
    replay.step(8)
    for view, obj in (("front", front), ("side", side)):
        obj.empty_display_size, size = obj.empty_display_size, obj.empty_display_size
        bpy.context.view_layer.update()
        drawn = [tuple(obj.matrix_world @ (Vector((x - 0.5, y - 0.5, 0)) * size)) for x, y in ((0, 0), (1, 0), (1, 1), (0, 1))]
        far = max((Vector(one) - Vector(two)).length for one, two in zip(drawn, PICTURES[view]))
        lines.append(facts.expect(f"the {view} picture is where the page draws it", far < 1e-5, True))

    def lock():
        # A window lists what is not selectable, and a click in the Outliner still makes it active.
        side.hide_select = front.hide_select = True
        bpy.context.view_layer.objects.active = front

    replay.compare, compare = (lambda *_: None), replay.compare
    replay.step(9, all_of(on("Front picture"), lock))
    replay.compare = compare
    replay.step(10, all_of(lambda: bpy.ops.object.select_all(action="DESELECT"), lambda: bpy.ops.mesh.primitive_cube_add()), all_of(lambda: replay.objects.update(helmet="Helmet"), lambda: bpy.ops.mesh.select_mode(type="VERT")))

    upright = lambda edge: abs(edge.verts[0].co.z - edge.verts[1].co.z) > 0.01  # noqa: E731
    along = lambda axis: lambda edge: abs(edge.verts[0].co[axis] - edge.verts[1].co[axis]) > 0.01 and all(vert.co.z > 0.29 for vert in edge.verts)  # noqa: E731
    points = lambda: bpy.ops.mesh.select_mode(type="VERT")  # noqa: E731
    replay.step(11, lambda: cut(1, along(0)), all_of(lambda: cut(4, upright), points))
    replay.step(12, all_of(lambda: cut(1, along(1)), points))

    # Two boxes in one step, and each has its own number.
    typed = [found for found in TYPED.finditer(replay.steps["s13"]["text"])]
    lines.append(facts.expect("step 13 has two scales", [(found["key"], found["axis"]) for found in typed], [("S", "Y"), ("S", "X")]))
    text, replay.steps["s13"] = replay.steps["s13"]["text"], {**replay.steps["s13"], "text": ""}

    def rounded():
        box(lambda vert: abs(vert.co.x) < 1e-4)()
        press("S", "Y", float(typed[0]["by"]))
        box(lambda vert: abs(vert.co.y) < 1e-4)()
        press("S", "X", float(typed[1]["by"]))

    replay.step(13, rounded)
    replay.steps["s13"]["text"] = text

    wide = [value / (making.BLOCK[0] * HELMET["round"]) for value in HELMET["wide"]]
    deep = [(back - front) / 2 / (making.BLOCK[1] * HELMET["round"]) for front, back in zip(HELMET["front"], HELMET["back"])]

    def fit(row):
        at_height(row, False)()
        slide(z=HELMET["rows"][row] - making.BLOCK[2] * row / 5)
        scale(wide[row])

    replay.step(14, lambda: fit(0))
    replay.step(15, lambda: [fit(row) for row in (1, 2, 3, 4, 5)])

    def fit_side(row):
        at_height(row, True)()
        scale(y=deep[row])
        slide((HELMET["front"][row] + HELMET["back"][row]) / 2)

    replay.step(16, lambda: [fit_side(row) for row in (5, 4, 3, 2, 1)])
    replay.step(17, lambda: fit_side(0))

    def ring():
        bpy.ops.mesh.select_mode(type="EDGE")
        choose(lambda edge: all(abs(vert.co.x) < 1e-4 for vert in edge.verts), "edge")

    replay.step(18, ring)

    def fewer():
        """Ctrl + Drag takes faces out of what step 18 left."""
        bm = bmesh.from_edit_mesh(new().data)
        lines.append(facts.expect("faces of the strip after 3", sum(face.select for face in bm.faces), 14))
        choose(making.in_crest)

    replay.step(19, None, fewer)
    high = replay.says(20, r"Type ([\d.]+\d)")
    replay.step(20, lambda: bpy.ops.mesh.extrude_region_shrink_fatten(TRANSFORM_OT_shrink_fatten={"value": high}))

    def crest():
        before = {}
        for vert in bmesh.from_edit_mesh(new().data).verts:
            if vert.select:
                before.setdefault(tuple(round(value, 3) for value in vert.co[1:]), []).append(vert.index)
        lines.append(facts.expect("pairs of points on the crest", [len(pair) for pair in before.values()], [2] * 7))
        order = sorted(before.items(), key=lambda item: math.atan2(item[0][1] - 0.15, item[0][0]), reverse=True)
        for (_place, pair), corner in zip(order, HELMET["crest"]):
            box(lambda vert, pair=pair: vert.index in pair)()
            spot = next(vert.co.copy() for vert in bmesh.from_edit_mesh(new().data).verts if vert.select)
            slide(corner[0] - spot.y, corner[1] - spot.z)

    replay.step(21, None, crest)

    def eyes():
        bpy.ops.mesh.select_mode(type="FACE")
        lines.append(facts.expect("a click for each eye", choose(making.is_eye), 2))

    replay.step(22, eyes)
    replay.step(23)
    replay.all_after(0)
    lines.append(replay.line())
    made = bpy.data.objects["Helmet"]
    lines.append(facts.expect("points of the helmet", len(made.data.vertices), 94))
    return lines


def load_pictures(size=SHIELD["sheet"], lift=(0.5 - SHIELD["ground"]) * SHIELD["sheet"]):
    for view, at in (("front", (0, 0.6, lift)), ("side", (-0.6, 0, lift))):
        add_picture(f"shield-{view}.png", view)()
        picture = bpy.context.object
        picture.name, picture.location, picture.empty_display_size, picture.hide_select = f"{view.title()} picture", at, size, True


def by_hand():
    """The exercise as its hints give it, with the keys."""
    common.reset_scene()
    load_pictures()
    bpy.ops.object.select_all(action="DESELECT")
    bpy.ops.mesh.primitive_cube_add()
    bpy.context.object.name = "Shield"
    bpy.ops.object.mode_set(mode="EDIT")
    for axis, by in (("X", 0.25), ("Y", 0.015), ("Z", 0.45)):
        press("S", axis, by)
    press("G", "Z", 0.45)
    with_top = lambda edge: abs(edge.verts[0].co.x - edge.verts[1].co.x) > 0.01 and all(vert.co.z > 0.89 for vert in edge.verts)  # noqa: E731
    bpy.ops.mesh.select_mode(type="VERT")
    cut(1, with_top)
    cut(3, lambda edge: abs(edge.verts[0].co.z - edge.verts[1].co.z) > 0.5)
    bpy.ops.mesh.select_mode(type="VERT")
    for row, (height, wide) in enumerate(zip(SHIELD["rows"], SHIELD["wide"])):
        choose(lambda vert, row=row: abs(vert.co.z - 0.225 * row) < 1e-4, "vertex")
        press("G", "Z", height - 0.225 * row)
        press("S", "X", wide / 0.25)
    for height, front, back in zip(SHIELD["rows"], SHIELD["front"], SHIELD["back"]):
        choose(lambda vert, height=height: abs(vert.co.z - height) < 1e-4 and abs(vert.co.x) < 1e-4, "vertex")
        press("G", "Y", front + 0.015)
        choose(lambda vert, height=height: abs(vert.co.z - height) < 1e-4 and abs(vert.co.x) > 1e-4, "vertex")
        press("G", "Y", back - 0.015)
    bpy.ops.object.mode_set(mode="OBJECT")
    return bpy.context.object


def prove_checks(lesson):
    proofs = studio.Proofs(lesson)
    good, bad = proofs.good, proofs.bad

    def scene(change=None, pictures=True):
        common.reset_scene()
        if pictures:
            load_pictures()
        obj = making.shield()
        if change:
            change(obj)
        bpy.context.view_layer.update()
        return obj

    by_hand()
    good("the hints, key by key")
    scene()
    good("the shield of the picture")

    def shaken(obj):
        # What a hand does: every row up to 1 cm off, and the same on both sides.
        for vert in obj.data.vertices:
            row = round(vert.co.z * 20)
            vert.co.x *= 1 + 0.03 * math.sin(row)
            vert.co.y += 0.007 * math.cos(row)

    scene(shaken)
    good("rows that are placed by eye")

    def edit(act, **bisect):
        def change(obj):
            bm = bmesh.new()
            bm.from_mesh(obj.data)
            act(bm)
            bm.to_mesh(obj.data)
            bm.free()

        return change

    def halved(obj):
        edit(lambda bm: bmesh.ops.bisect_plane(bm, geom=[*bm.verts, *bm.edges, *bm.faces], plane_co=(0, 0, 0), plane_no=(-1, 0, 0), clear_outer=True))(obj)
        obj.modifiers.new("Mirror", "MIRROR").use_clip = True

    scene(halved)
    good("half a shield with a Mirror modifier")

    def rounder(obj):
        edit(lambda bm: bmesh.ops.bevel(bm, geom=[edge for edge in bm.edges if all(abs(vert.co.x) < 1e-4 and vert.co.y < 0 for vert in edge.verts)], offset=0.05, segments=2, affect="EDGES", profile=0.5))(obj)

    scene(rounder)
    good("a middle with a bevel")

    def boss(obj):
        extra = lambda bm: bmesh.ops.create_cube(bm, size=1, matrix=Matrix.Translation((0, -0.07, 0.55)) @ Matrix.Diagonal((0.1, 0.06, 0.1, 1)))  # noqa: E731
        edit(extra)(obj)

    scene(boss)
    good("a boss on the front that stays inside the outline")

    def in_a_collection(obj):
        together = bpy.data.collections.new("Pictures")
        bpy.context.scene.collection.children.link(together)
        for name in ("Front picture", "Side picture"):
            picture = bpy.data.objects[name]
            together.objects.link(picture)
            picture.hide_select = False
        together.hide_select = True

    scene(in_a_collection)
    good("pictures in a locked collection")

    # Each mistake alone.
    picture = lambda view: bpy.data.objects[f"{view.title()} picture"]  # noqa: E731
    fits = ("From the front, the shield fits", "From the side, the shield fits")
    pictures = ("The two drawings stand", "Both have the same size", "A click does not select")

    common.reset_scene()
    for view, file in FILES.items():
        add_picture(file, view)()
        bpy.context.object.empty_display_size, bpy.context.object.location.z, bpy.context.object.hide_select = SIZE, UP, True
    making.helmet()
    bad("the scene of the steps", *[check["label"] for check in lesson["checks"]], silent=("No object", "No reference"))
    scene(pictures=False)
    bad("a shield without pictures", *pictures, *fits, silent="No reference")
    scene(lambda obj: setattr(obj, "scale", (0.5, 1, 1)) or obj.data.transform(Matrix.Diagonal((2, 1, 1, 1))))
    bad("the width made in Object Mode", "Its scale is 1")
    scene(lambda obj: setattr(picture("front").location, "y", 0))
    bad("a front picture that was not pushed back", *pictures[:1])
    scene(lambda obj: setattr(picture("side"), "hide_select", False))
    bad("a picture that a click takes", "A click does not select")
    scene(lambda obj: setattr(picture("side"), "rotation_euler", (1.2, 0, 1)))
    bad("a side picture that stands askew", *pictures[:2], fits[1])
    scene(lambda obj: setattr(picture("side"), "empty_display_size", 5))
    bad("a side picture of 5 m", "Both have the same size", fits[1])

    def both_sizes(obj):
        for view in ("front", "side"):
            picture(view).empty_display_size, picture(view).location.z = 5, 0.375 * 5

    scene(lambda obj: (both_sizes(obj), obj.data.transform(Matrix.Scale(5 / 1.2, 4))))
    bad("everything built round pictures of 5 m", "Both have the same size")
    scene(lambda obj: setattr(picture("front").location, "x", 0.05))
    bad("a front picture beside the middle", "Both have the same size", fits[0])
    scene(lambda obj: setattr(picture("side").location, "z", 0.5))
    bad("a side picture that is too high", "Both have the same size", fits[1])

    def stretched(axis, by):
        return lambda obj: obj.data.transform(Matrix.Scale(by, 4, axis))

    scene(stretched((1, 0, 0), 1.2))
    bad("a shield that is too wide", fits[0])
    scene(stretched((0, 1, 0), 0.4))
    bad("a flat board", fits[1])

    def thick(obj):
        for vert in obj.data.vertices:
            row, corner = divmod(vert.index, 6)
            vert.co.y = SHIELD["front" if corner < 3 else "back"][row]

    scene(thick)
    bad("whole rows that were moved forward, not only the middle", fits[1])
    scene(lambda obj: obj.data.transform(Matrix.Scale(-1, 4, (0, 1, 0))) or obj.data.flip_normals())
    bad("a shield that bulges to the back", fits[1])

    def straight(obj):
        for vert in obj.data.vertices:
            vert.co.x = math.copysign(0.25, vert.co.x) if abs(vert.co.x) > 0.001 else 0

    scene(straight)
    bad("a board without a tip", fits[0])

    def crooked(obj):
        for vert in obj.data.vertices:
            vert.co.y -= 0.05 if vert.co.x > 0.1 else 0

    scene(crooked)
    bad("a right side that is bent 5 cm to the front", "The left and the right side")
    scene(edit(lambda bm: bmesh.ops.delete(bm, geom=[max(bm.faces, key=lambda face: face.calc_center_median().z)], context="FACES_ONLY")))
    bad("a shield without a face at the top", "It is closed")
    scene(lambda obj: obj.data.flip_normals())
    bad("a shield that is inside out", "All its faces look outward")

    def dense(obj):
        obj.modifiers.new("Subdivision", "SUBSURF").subdivision_type = "SIMPLE"
        obj.modifiers[0].levels = obj.modifiers[0].render_levels = 1

    scene(dense)
    bad("a shield with simple subdivision", "It has 200 triangles")
    return proofs


def prove_facts(lesson):
    keys = facts.Keys()
    common.reset_scene()
    lines = []
    for check in lesson["checks"]:
        if check["rule"] == "outline_fits":
            lines.append(facts.expect(f"the outline in the lesson for {check['picture']}", check["outline"], drawings.outline(check["picture"][:-4])))
    ground, high = SHIELD["ground"], SHIELD["rows"][-1]
    check = next(check for check in lesson["checks"] if check["rule"] == "reference_lined_up")
    bpy.ops.mesh.primitive_cube_add()
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_mode(type="FACE")
    lines += [
        facts.expect("the ground and the top of the shield on its sheet", (check["ground"], check["top"], check["high"]), (ground, round(ground + high / SHIELD["sheet"], 4), high)),
        facts.expect("Alt + E in Edit Mode", keys.on("Mesh", "E", alt=True), ["VIEW3D_MT_edit_mesh_extrude"]),
        facts.expect("Extrude Faces Along Normals is in that menu", "Extrude Faces Along Normals" in facts.menu_rows("VIEW3D_MT_edit_mesh_extrude"), True),
        facts.expect("Alt + Z in Edit Mode", "view3d.toggle_xray" in keys.on("3D View", "Z", alt=True), True),
        facts.expect("the menu Image has", [row in facts.menu_rows("VIEW3D_MT_image_add") for row in ("Reference...", "Mesh Plane...")], [True, True]),
    ]
    files = {name: (ASSETS / f"{name}.png").stat().st_size for name in drawings.SHEETS}
    lines.append(facts.expect("the four drawings are under 60 kB together", sum(files.values()) < 60_000, True))
    return [*lines, f"drawings in bytes: {files}"]


def prove(lesson):
    return [*prove_steps(lesson), common.assert_select_modes(lesson), *prove_checks(lesson), *prove_facts(lesson)]


if __name__ == "__main__":
    studio.write_lesson_files(LESSON_ID, None, export, prove, {}, limits=(150_000, 0), near=0.03)
