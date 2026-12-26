"""Builds the log and the stone of lesson 2-09, proves its checks work and exports its shapes.

The steps turn a block into a log: a Subdivision Surface modifier rounds it, and two loop
cuts close to its ends keep those flat. The exercise asks for a stone that is flat on top and
underneath instead, so the log must fail it. Every level, cut and slide is made with the
operator that the lesson's keys start.

Run it with `node scripts/run-blender.mjs solutions/2-09-subdivision.py`.
"""

import importlib.util
import inspect
import json
import sys
import tempfile
import time
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))

import common  # noqa: E402
import facts  # noqa: E402
from replay import from_starter  # noqa: E402

LESSON_ID = "2-09-subdivision"
ASSETS = common.repo_root() / "lessons" / "assets" / LESSON_ID
MAX_BUILD_BYTES = 60_000

# The starter: a block that lies along x and stands on the grid.
LENGTH, WIDTH, HEIGHT = 1.2, 0.4, 0.4
HALF = LENGTH / 2
# The log of the steps: a line around the block at this distance from each end. The first is cut at the
# right end, which faces the learner in the first view of a new Blender file and of the lesson's model.
END_GAP = 0.06
# The stone of the exercise: a level line at this distance from the top and from the underside.
RIM_GAP = 0.05
LEVELS = 2
X, Y, Z = 0, 1, 2
EPS = 1e-6
# Where the surface is folded to in a shape without the modifier: the middle of the block.
MIDDLE = (0.0, 0.0, HEIGHT / 2)

# Linear RGBA.
WOOD = (0.35, 0.2, 0.1, 1.0)

NAME = "Stone"
NO_MODIFIER = f'"{NAME}" has no Subdivision Surface modifier'
BOTH_ROUND = f'The underside and the top of "{NAME}" are still round, without a tight edge'
CORNERS = f'Seen from above, "{NAME}" has corners, but it should be round all the way around'
MANY_FACES = f'The mesh of "{NAME}" has more than 54 faces. Under a Subdivision Surface modifier a mesh needs only a few'
FLAT = f'"{NAME}" is shaded flat, so each small face of its surface shows'


def in_viewport():
    """The modifier, loop cut and shading operators need a 3D viewport to run in, also without a window."""
    window = bpy.context.window_manager.windows[0]
    area = next(area for area in window.screen.areas if area.type == "VIEW_3D")
    region = next(region for region in area.regions if region.type == "WINDOW")
    return bpy.context.temp_override(window=window, area=area, region=region)


def expect(what, found, wanted):
    if found != wanted:
        common.fail(f"{what}: found {found}, expected {wanted}")
    return f"{what}: {found}"


def build_block():
    """Start a new scene holding only the starter: a block of six faces, selected, in Object Mode."""
    common.reset_scene()
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for vert in bm.verts:
        x, y, z = vert.co
        vert.co = (x * LENGTH, y * WIDTH, (z + 0.5) * HEIGHT)
    mesh = bpy.data.meshes.new("Block")
    bm.to_mesh(mesh)
    bm.free()
    material = bpy.data.materials.new("Wood")
    shader = material.node_tree.nodes["Principled BSDF"]
    shader.inputs["Base Color"].default_value = WOOD
    shader.inputs["Roughness"].default_value = 0.7
    material.diffuse_color = WOOD  # the colour Solid shading shows
    mesh.materials.append(material)
    block = bpy.data.objects.new("Block", mesh)
    bpy.context.scene.collection.objects.link(block)
    bpy.context.view_layer.objects.active = block
    block.select_set(True)
    bpy.context.view_layer.update()
    return block


def press_ctrl(obj, level):
    """Ctrl and a number of the number row, with the mouse over the viewport in Object Mode."""
    with in_viewport():
        bpy.ops.object.subdivision_set(level=level, relative=False, ensure_modifier=True)
    bpy.context.view_layer.update()
    return obj


def shade_smooth(obj):
    """Right-click > Shade Smooth, in Object Mode."""
    with in_viewport():
        bpy.ops.object.shade_smooth()
    bpy.context.view_layer.update()
    return obj


def loop_cut(obj, axis, at, stay=False):
    """Ctrl + R over an edge that runs along `axis`, a click, a slide until the line is at `at`, and a click.

    The cut is made in the middle of the edge under the mouse, and the slide moves it from
    there: -1 is one end of that edge and 1 the other. Which end is which depends on the
    edge, as it does for the learner, who looks where the line goes. So this tries one way
    and, if the line went to the other side, starts again the other way. It ends in Object
    Mode, unless `stay`.
    """

    def rounded(vert):
        return tuple(round(value, 5) for value in vert.co)

    for direction in (1, -1):
        untouched = obj.data.copy()
        with in_viewport():
            bpy.ops.object.mode_set(mode="EDIT")
            bm = bmesh.from_edit_mesh(obj.data)
            spans = [
                edge
                for edge in bm.edges
                if abs(edge.verts[0].co[axis] - edge.verts[1].co[axis]) > EPS
                and min(vert.co[axis] for vert in edge.verts) - EPS <= at <= max(vert.co[axis] for vert in edge.verts) + EPS
                and all(abs(edge.verts[0].co[other] - edge.verts[1].co[other]) < EPS for other in range(3) if other != axis)
            ]
            if not spans:
                common.fail(f"{obj.name} has no edge along {'XYZ'[axis]} that passes {at}")
            edge = spans[0]
            low, high = sorted(vert.co[axis] for vert in edge.verts)
            slide = direction * (at - (low + high) / 2) / ((high - low) / 2)
            before = {rounded(vert) for vert in bm.verts}
            bpy.ops.mesh.loopcut_slide(
                MESH_OT_loopcut={"number_cuts": 1, "object_index": 0, "edge_index": edge.index},
                TRANSFORM_OT_edge_slide={"value": slide},
            )
            bm = bmesh.from_edit_mesh(obj.data)
            new = [vert.co[axis] for vert in bm.verts if rounded(vert) not in before]
            right = len(new) >= 4 and all(abs(value - at) < 1e-5 for value in new)
            if right:
                bpy.data.meshes.remove(untouched)
                if not stay:
                    bpy.ops.object.mode_set(mode="OBJECT")
                bpy.context.view_layer.update()
                return obj
            bpy.ops.object.mode_set(mode="OBJECT")
        # The line went to the other side: take the mesh as it was before the cut.
        cut = obj.data
        untouched.name, obj.data = cut.name, untouched
        bpy.data.meshes.remove(cut)
    common.fail(f"the loop cut of {obj.name} lies at {sorted(set(new))} along {'XYZ'[axis]}, expected its points at {at}")


def to_object_mode():
    with in_viewport():
        bpy.ops.object.mode_set(mode="OBJECT")
    bpy.context.view_layer.update()


def build_sub1():
    return press_ctrl(build_block(), 1)


def build_sub2():
    return press_ctrl(build_sub1(), 2)


def build_smooth():
    return shade_smooth(build_sub2())


def build_mid():
    """The first cut, before it slides: in the middle of the block."""
    return loop_cut(build_smooth(), X, 0.0)


def build_one():
    return loop_cut(build_smooth(), X, HALF - END_GAP)


def build_second():
    """The second cut, before it slides: in the middle of the long part."""
    return loop_cut(build_one(), X, -END_GAP / 2)


def build_log():
    return loop_cut(build_one(), X, -HALF + END_GAP)


def build_stone(gaps=(RIM_GAP, RIM_GAP), levels=LEVELS, smooth=True, name=NAME):
    """The stone of the exercise: a level line close to the top and one close to the underside."""
    stone = press_ctrl(build_block(), levels) if levels is not None else build_block()
    if smooth:
        shade_smooth(stone)
    top, under = gaps
    if top is not None:
        loop_cut(stone, Z, HEIGHT - top)
    if under is not None:
        loop_cut(stone, Z, under)
    stone.name = name
    return stone


# The lesson's shapes, as Blender builds them. The export and the hotspots are checked against these.
MODELS = {
    "block": build_block,
    "sub1": build_sub1,
    "sub2": build_sub2,
    "smooth": build_smooth,
    "mid": build_mid,
    "one": build_one,
    "second": build_second,
    "log": build_log,
    "stone": build_stone,
}
# Where the two lines of the cage are in each shape, with the ends of the block before and after them.
# A line that is not cut yet is folded onto the end it will lie close to.
LINES = {
    "block": (-HALF, -HALF, HALF, HALF),
    "sub1": (-HALF, -HALF, HALF, HALF),
    "sub2": (-HALF, -HALF, HALF, HALF),
    "smooth": (-HALF, -HALF, HALF, HALF),
    "mid": (-HALF, -HALF, 0.0, HALF),
    "one": (-HALF, -HALF, HALF - END_GAP, HALF),
    "second": (-HALF, -END_GAP / 2, HALF - END_GAP, HALF),
    "log": (-HALF, -HALF + END_GAP, HALF - END_GAP, HALF),
    # The lines of the stone lie level, so these are heights.
    "stone": (0.0, RIM_GAP, HEIGHT - RIM_GAP, HEIGHT),
}
CAGE_GROUPS = ("cage_ends", "cage_sides")


def cage_place(shape, line, side, level):
    """Where a corner of the cage is in a shape: on which of the four lines, and on which corner of that line.

    The cage is a block with two lines around it. In the log they run around x. The stone is
    the same mesh with the lines around z: each point keeps its number, and x, y and z change
    places in a circle, so no face is turned inside out.
    """
    along = LINES[shape][line]
    if shape == "stone":
        return ((side - 0.5) * LENGTH, (level - 0.5) * WIDTH, along)
    return (along, (side - 0.5) * WIDTH, level * HEIGHT)


def make_cage():
    """The faces of the cage of the log, and for each of its points the line and the corner it is on."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for vert in bm.verts:
        x, y, z = vert.co
        vert.co = (x * LENGTH, y * WIDTH, (z + 0.5) * HEIGHT)
    for at in LINES["log"][1:3]:
        bmesh.ops.bisect_plane(bm, geom=[*bm.verts, *bm.edges, *bm.faces], plane_co=(at, 0, 0), plane_no=(1, 0, 0))
    bm.verts.sort(key=lambda vert: vert.co.x * 1000 + vert.co.y * 30 + vert.co.z)
    bm.faces.sort(key=lambda face: face.calc_center_median().dot(Vector((1000, 30, 1))))
    bm.verts.index_update()
    bm.faces.index_update()
    lines = sorted({round(vert.co.x, 5) for vert in bm.verts})
    labels = [(lines.index(round(vert.co.x, 5)), int(vert.co.y > 0), int(vert.co.z > HEIGHT / 2)) for vert in bm.verts]
    faces = [[vert.index for vert in face.verts] for face in bm.faces]
    bm.free()
    if len(labels) != 16 or len(faces) != 14 or len(set(labels)) != 16:
        common.fail(f"the cage has {len(labels)} points and {len(faces)} faces, expected 16 and 14")
    return faces, labels


def subdivided(obj, kind, level):
    """The points and faces that the object's Subdivision Surface modifier makes with these settings.

    Simple and Catmull-Clark cut the faces the same way and give the points the same numbers.
    Simple leaves each point where it is cut, on the flat face. Catmull-Clark rounds.
    """
    modifier = next(modifier for modifier in obj.modifiers if modifier.type == "SUBSURF")
    before = modifier.subdivision_type, modifier.levels
    modifier.subdivision_type, modifier.levels = kind, level
    bpy.context.view_layer.update()
    mesh = bpy.data.meshes.new_from_object(obj.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    points = [vert.co.copy() for vert in mesh.vertices]
    faces = [list(face.vertices) for face in mesh.polygons]
    bpy.data.meshes.remove(mesh)
    modifier.subdivision_type, modifier.levels = before
    bpy.context.view_layer.update()
    return points, faces


def carry(point, flat, rounded, faces):
    """Where a point on the flat faces of a mesh ends up on its rounded surface.

    `flat` and `rounded` are the same faces, cut Simple and rounded. The point is found in
    its flat face, which is a rectangle, and put at the same place of the rounded one.
    """
    # A point that is a point of the flat mesh goes exactly where Blender puts that one.
    for index, own in enumerate(flat):
        if (own - point).length < 1e-6:
            return rounded[index].copy()
    for face in faces:
        a, b, c, d = (flat[index] for index in face)
        along, up = b - a, d - a
        u, v = (point - a).dot(along) / along.length_squared, (point - a).dot(up) / up.length_squared
        if -1e-6 <= u <= 1 + 1e-6 and -1e-6 <= v <= 1 + 1e-6 and (a + u * along + v * up - point).length < 1e-6:
            ra, rb, rc, rd = (rounded[index] for index in face)
            return (1 - u) * (1 - v) * ra + u * (1 - v) * rb + u * v * rc + (1 - u) * v * rd
    common.fail(f"the point {tuple(point)} is on no face of the flat mesh")


def cage_object(cage, labels, shape):
    """An object that is the cage as it is in a shape, with the modifier on it."""
    mesh = bpy.data.meshes.new("Cage")
    mesh.from_pydata([cage_place(shape, *label) for label in labels], [], cage)
    mesh.update()
    obj = bpy.data.objects.new("Cage", mesh)
    bpy.context.scene.collection.objects.link(obj)
    obj.modifiers.new("Subdivision", "SUBSURF")
    return obj


def surface_places(shape, cage, labels):
    """Where each point of the surface is in a shape. Returns None for the points when the shape has no modifier.

    The surface in the file is that of the whole cage at level 2. In a shape whose cage has
    a line folded onto an end, the strip between them has no width, and its part of the
    surface no area. The rest is carried onto the surface that Blender makes of the object
    of that shape, so its faces lie where Blender's do.
    """
    real = MODELS[shape]()
    modifiers = [modifier for modifier in real.modifiers if modifier.type == "SUBSURF"]
    if not modifiers:
        return None
    level = modifiers[0].levels
    flat, faces = subdivided(real, "SIMPLE", level)
    rounded, same = subdivided(real, "CATMULL_CLARK", level)
    if faces != same or any(len(face) != 4 for face in faces):
        common.fail(f"Simple and Catmull-Clark do not cut {shape} into the same four-sided faces")
    on_flat, _faces = subdivided(cage_object(cage, labels, shape), "SIMPLE", LEVELS)
    return [carry(point, flat, rounded, faces) for point in on_flat]


def build_shapes():
    """One mesh with the cage and the surface, the shapes on its vertices, its groups, and what the modifier makes.

    The cage is the learner's mesh: the block with both lines of the log. The surface is
    what the modifier makes of that cage at level 2. Both are in every shape. In `block`
    there is no modifier, so the surface is folded into one point in the middle.
    """
    cage, labels = make_cage()
    places = {shape: surface_places(shape, cage, labels) for shape in MODELS}
    made = [shape for shape in MODELS if places[shape] is not None]
    smooth = [shape for shape in MODELS if all(face.use_smooth for face in MODELS[shape]().data.polygons)]

    # The faces of the surface, as Blender numbers them for this cage.
    common.reset_scene()
    surface, surface_faces = subdivided(cage_object(cage, labels, "log"), "CATMULL_CLARK", LEVELS)
    for shape, points in places.items():
        if points is not None and len(points) != len(surface):
            common.fail(f"the surface of {shape} has {len(points)} points, expected {len(surface)}")
    if max((a - b).length for a, b in zip(places["log"], surface)) > 1e-6:
        common.fail("the surface of the log is not the one Blender makes of its cage")

    # Sorted by where a part is in the log, so every run and every Blender exports the same file.
    def order(points, what):
        keys = [round(point.x * 1000 + point.y * 30 + point.z, 4) for point in points]
        if len(set(keys)) != len(keys):
            common.fail(f"two {what} would sort to the same place")
        return sorted(range(len(points)), key=keys.__getitem__)

    def center(points, face):
        return sum((points[index] for index in face), Vector()) / len(face)

    cage_points = [Vector(cage_place("log", *label)) for label in labels]
    cage_faces = cage
    cage_order, surface_order = order(cage_points, "points of the cage"), order(surface, "points of the surface")
    new_cage = {old: new for new, old in enumerate(cage_order)}
    new_surface = {old: len(cage_order) + new for new, old in enumerate(surface_order)}
    faces = [
        *([new_cage[index] for index in cage_faces[number]] for number in order([center(cage_points, face) for face in cage_faces], "faces of the cage")),
        *(
            [new_surface[index] for index in surface_faces[number]]
            for number in order([center(surface, face) for face in surface_faces], "faces of the surface")
        ),
    ]

    shapes = {}
    for shape in MODELS:
        own = [cage_place(shape, *labels[old]) for old in cage_order]
        points = places[shape]
        shapes[shape] = own + [tuple(points[old]) if points is not None else MIDDLE for old in surface_order]

    mesh = bpy.data.meshes.new("Shapes")
    mesh.from_pydata(shapes["log"], [], faces)
    mesh.update()
    if [list(face.vertices) for face in mesh.polygons] != faces:
        common.fail("Blender keeps the faces of the shapes in another order")

    line_of = {new_cage[old]: labels[old][0] for old in cage_order}
    groups = {"cage_ends": [], "cage_sides": [], "surface": []}
    for face in mesh.polygons:
        lines = {line_of.get(index) for index in face.vertices}
        groups["surface" if None in lines else "cage_ends" if len(lines) == 1 else "cage_sides"].append(face.index)
    edge_groups = {
        name: [edge.index for edge in mesh.edges if all(line_of.get(index) == line for index in edge.vertices)]
        for name, line in (("loop_a", 2), ("loop_b", 1))
    }
    return (
        mesh,
        shapes,
        groups,
        edge_groups,
        None,
        {shape: ["surface"] for shape in made},
        None,
        None,
        {shape: CAGE_GROUPS for shape in made},
        smooth,
    )


def shown_mesh(obj):
    """A mesh of the object as its modifiers make it, which is what the viewport shows."""
    return bpy.data.meshes.new_from_object(obj.evaluated_get(bpy.context.evaluated_depsgraph_get()))


def quarters(build, shape, obj):
    """The surface of a shape at level 1 must be Blender's faces, each drawn as its four quarters. Returns how many faces.

    The file has the faces of level 2. At level 1 Blender's faces are four times as large,
    so four faces of the file lie in each: from a corner to the middles of its two edges
    and the middle of the face.
    """
    shown = shown_mesh(obj)
    wanted = set()
    for face in shown.polygons:
        a, b, c, d = (shown.vertices[index].co for index in face.vertices)
        for u, v in ((0.25, 0.25), (0.75, 0.25), (0.75, 0.75), (0.25, 0.75)):
            middle = (1 - u) * (1 - v) * a + u * (1 - v) * b + u * v * c + (1 - u) * v * d
            wanted.add(tuple(round(value, 3) + 0.0 for value in middle))
    flat = build["shapes"][shape]
    points = [Vector(flat[start : start + 3]) for start in range(0, len(flat), 3)]
    drawn = set()
    for number in build["groups"]["surface"]:
        corners = [points[index] for index in build["faces"][number]]
        first, *rest = corners
        area = sum(((a - first).cross(b - first) for a, b in zip(rest, rest[1:])), Vector()).length / 2
        if area > 1e-8:
            drawn.add(tuple(round(value, 3) + 0.0 for value in sum(corners, Vector()) / 4))
    if drawn != wanted or len(wanted) != 4 * len(shown.polygons):
        common.fail(
            f"the surface of {shape} is not the quarters of Blender's {len(shown.polygons)} faces\n"
            f"  only in the build: {sorted(drawn - wanted)}\n  only in Blender: {sorted(wanted - drawn)}"
        )
    return len(shown.polygons)


def prove_groups(build):
    """What the lesson shows as selected is what Blender selects. Returns summary lines."""
    proofs = []
    for group, shape, axis, at in (
        ("loop_a", "mid", X, 0.0),
        ("loop_a", "one", X, HALF - END_GAP),
        ("loop_b", "second", X, -END_GAP / 2),
        ("loop_b", "log", X, -HALF + END_GAP),
    ):
        # The object as it is one cut before this shape, and then the cut that makes the shape.
        obj = build_smooth() if group == "loop_a" else build_one()
        loop_cut(obj, axis, at, stay=True)
        mode = tuple(bpy.context.tool_settings.mesh_select_mode)
        to_object_mode()
        count = common.assert_group_selected(build, group, shape, obj.data)
        proofs.append(f"group {group} is the new line, selected after the cut on {shape}: {count} edges")
        expect("select mode after a loop cut that starts in vertex select", mode, (True, False, False))
    return proofs


def prove_steps(lesson):
    """Every step after the starter file, done in Blender and compared with its picture and its panel. Returns a summary line."""

    def shape(build, name, obj):
        # These proofs read the mesh, which is only up to date in Object Mode.
        mode = obj.mode
        bpy.ops.object.mode_set(mode="OBJECT")
        common.assert_cage_faces(build, name, obj)
        if not obj.modifiers:
            common.assert_shape_matches(build, name, obj.data)
        elif obj.modifiers[0].levels == 1:
            quarters(build, name, obj)
        else:
            common.assert_modifier_faces(build, name, obj)
        bpy.ops.object.mode_set(mode=mode)

    lines = from_starter(lesson, shape=shape)

    def cut(at, slides=False):
        """The cut with its line at `at`. When it `slides`, Blender does the cut of the step before again."""

        def run():
            if slides:
                bpy.ops.ed.undo()
            loop_cut(bpy.data.objects["Block"], X, at, stay=True)

        return run

    lines.step(3).step(4).step(5).step(6).step(7, lambda: shade_smooth(bpy.data.objects["Block"])).step(8).step(9)
    lines.step(10, cut(0.0)).step(11, cut(HALF - END_GAP, slides=True)).step(12)
    lines.step(13, cut(-END_GAP / 2)).step(14, cut(-HALF + END_GAP, slides=True)).step(15).step(16).step(17).step(18)
    return lines.all_after(2).line()


def export_shapes(path):
    """Write build.json and prove that its shapes are what Blender builds. Returns summary lines."""

    def export(to):
        mesh, shapes, groups, edge_groups, vertex_groups, by_modifier, objects, paints, cage, smooth = build_shapes()
        common.export_build(to, mesh, shapes, groups, edge_groups, vertex_groups, by_modifier, objects, paints, cage=cage, smooth=smooth)

    export(path)
    written = path.read_bytes()
    with tempfile.TemporaryDirectory() as folder:
        again = Path(folder) / path.name
        export(again)
        if again.read_bytes() != written:
            common.fail(f"{path.name} differs between two exports of the same model")
    if len(written) > MAX_BUILD_BYTES:
        common.fail(f"{path.name} is {len(written)} bytes, the limit is {MAX_BUILD_BYTES}")

    build = json.loads(written)
    proofs = [prove_steps(common.load_lesson(LESSON_ID))]
    for shape, build_model in MODELS.items():
        obj = build_model()
        cage = common.assert_cage_faces(build, shape, obj)
        if not obj.modifiers:
            faces = common.assert_shape_matches(build, shape, obj.data)
            proofs.append(f"shape {shape} equals the mesh in Blender, which has no modifier: {faces} faces")
        elif obj.modifiers[0].levels == 1:
            faces = quarters(build, shape, obj)
            proofs.append(f"shape {shape}: a cage of {cage} faces, and the {faces} faces Blender makes of it, each as 4 quarters")
        else:
            faces = common.assert_modifier_faces(build, shape, obj)
            proofs.append(f"shape {shape}: a cage of {cage} faces, and exactly the {faces} faces Blender makes of it")
    expect("the shapes that are shaded smooth", build["smooth"], ["log", "mid", "one", "second", "smooth", "stone"])
    sizes = ", ".join(f"{name} {len(faces)}" for name, faces in build["groups"].items())
    return [
        *proofs,
        *prove_groups(build),
        f"faces in each group: {sizes}",
        f"two exports of {path.name} are the same {len(written)} bytes",
    ]


def fails(lesson, what, rules, **details):
    """The scene must fail exactly these rules, each with a hint. `details` gives the message of some of them."""
    results = common.assert_checks(lesson, expect_failed=list(rules))
    found = {result["rule"]: result["detail"] for result in results if not result["ok"]}
    for rule, detail in details.items():
        if found.get(rule) != detail:
            common.fail(f'{what}: {rule} says "{found.get(rule)}", expected "{detail}"')
    if not all(result["hint"] for result in results if not result["ok"]):
        common.fail(f"{what} fails a check without a hint")
    passed, total = common.summarize(results)
    return f"{what}: {passed}/{total} checks pass, fails " + "; ".join(f"{rule}: {detail}" for rule, detail in found.items())


def passes(lesson, what):
    passed, total = common.summarize(common.assert_checks(lesson, expect_failed=[]))
    return f"{what}: {passed}/{total} checks pass"


def subdivision(obj):
    return next(modifier for modifier in obj.modifiers if modifier.type == "SUBSURF")


def set_up(obj, **settings):
    """Change settings of the modifier, as typing in its panel does."""
    for key, value in settings.items():
        setattr(subdivision(obj), key, value)
    bpy.context.view_layer.update()
    return obj


def apply_modifier(obj):
    """Ctrl + A with the mouse over the modifier's panel, in Object Mode."""
    with in_viewport():
        bpy.ops.object.modifier_apply(modifier=subdivision(obj).name, report=True)
    bpy.context.view_layer.update()


def edit(obj, select, act, mode="EDGE"):
    """Tab, a select mode, a click on each part that `select` picks, what `act` does, and Tab."""
    with in_viewport():
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_mode(type=mode)
        bpy.ops.mesh.select_all(action="DESELECT")
        bm = bmesh.from_edit_mesh(obj.data)
        found = [item for item in (bm.edges if mode == "EDGE" else bm.faces) if select(item)]
        if not found:
            common.fail(f"{obj.name} has nothing to select")
        for item in found:
            item.select_set(True)
        bm.select_flush_mode()
        bmesh.update_edit_mesh(obj.data)
        act()
        bpy.ops.object.mode_set(mode="OBJECT")
    bpy.context.view_layer.update()
    return len(found)


def level_edge(edge):
    """An edge around the top or around the underside of the block."""
    return abs(edge.verts[0].co.z - edge.verts[1].co.z) < EPS and all(
        min(vert.co.z, HEIGHT - vert.co.z) < EPS for vert in edge.verts
    )


def line_round(axis, at):
    """The edges of a line around the block, at `at` along `axis`."""
    return lambda edge: all(abs(vert.co[axis] - at) < 1e-5 for vert in edge.verts)


def remove_line(obj, axis, at):
    """2, Alt + click on the line, X > Edge Loops."""
    return edit(obj, line_round(axis, at), bpy.ops.mesh.delete_edgeloop)


def did(message):
    """Remember this state, as Blender does after everything the learner does."""
    bpy.context.view_layer.update()
    bpy.ops.ed.undo_push(message=message)


def undo_until(what, reached, limit=30):
    """Ctrl + Z until `reached` is true for the object. Returns the object and how many times it took.

    An undo makes new objects in place of the old ones, so ask for the object again.
    """
    for count in range(limit):
        obj = bpy.context.view_layer.objects.active
        if obj is not None and reached(obj):
            return obj, count
        bpy.ops.ed.undo()
        bpy.context.view_layer.update()
    common.fail(f"{what}: {limit} times Ctrl + Z does not get there")


def prove_checks(lesson):
    """The stone passes, and each wrong model fails. Returns one summary line for each proof."""
    build_stone()
    proofs = [passes(lesson, "stone")]

    # Right in other ways.
    for top, under in ((0.02, 0.02), (0.03, 0.07), (0.08, 0.08)):
        build_stone(gaps=(top, under))
        proofs.append(passes(lesson, f"stone with its lines {top} m from the top and {under} m from the underside"))
    stone = build_stone()
    stone.location, stone.rotation_euler.z, stone.scale = (3, -2, 1), 0.7, (2, 1.5, 1.2)
    bpy.context.view_layer.update()
    proofs.append(passes(lesson, "stone moved, turned and resized in Object Mode"))
    with in_viewport():
        bpy.ops.object.transform_apply(location=True, rotation=False, scale=True)
    proofs.append(passes(lesson, "the same with its location and scale applied"))
    build_stone()
    bpy.context.scene.collection.objects.link(bpy.data.objects.new("Cube", bpy.data.meshes.new("Cube")))
    proofs.append(passes(lesson, "stone with another object in the scene"))
    build_stone()
    with in_viewport():
        bpy.ops.object.mode_set(mode="EDIT")
        proofs.append(passes(lesson, "stone checked in Edit Mode"))
        bpy.ops.object.mode_set(mode="OBJECT")
    stone = set_up(press_ctrl(build_stone(), 3), render_levels=3)
    proofs.append(passes(lesson, "stone with Levels Viewport 3 and Render 3"))
    set_up(build_stone(), render_levels=3)
    proofs.append(passes(lesson, "stone with Levels Viewport 2 and Render 3"))
    stone = build_stone()
    loop_cut(stone, Z, 0.08)
    loop_cut(stone, Z, HEIGHT - 0.08)
    proofs.append(passes(lesson, "stone with two lines close to the top and two close to the underside"))
    loop_cut(build_stone(), Z, HEIGHT / 2)
    proofs.append(passes(lesson, "stone with one more level line, around its middle"))
    # The cuts first and the modifier afterward.
    stone = build_stone(levels=None, smooth=False)
    shade_smooth(press_ctrl(stone, 2))
    proofs.append(passes(lesson, "stone cut first, with the modifier and the shading added afterward"))
    # Shade Auto Smooth adds a modifier of its own after the Subdivision Surface.
    stone = build_stone(smooth=False)
    with in_viewport():
        bpy.ops.object.shade_auto_smooth()
    bpy.context.view_layer.update()
    kinds = [modifier.type for modifier in stone.modifiers]
    proofs.append(passes(lesson, f"stone with Shade Auto Smooth in place of Shade Smooth (modifiers: {', '.join(kinds)})"))
    # Other ways to hold an edge: a bevel around the top and the underside, or a crease.
    stone = build_stone(gaps=(None, None))
    edit(stone, level_edge, lambda: bpy.ops.mesh.bevel(offset=0.03, segments=1, affect="EDGES"))
    proofs.append(passes(lesson, f"stone with a bevel of 0.03 m in place of the lines ({len(stone.data.polygons)} faces)"))
    stone = build_stone(gaps=(None, None))
    edit(stone, level_edge, lambda: bpy.ops.transform.edge_crease(value=1.0))
    proofs.append(passes(lesson, "stone with a crease of 1 in place of the lines"))

    # The modifier is missing, doubled or set up wrongly. Each is put right as its message says.
    stone = build_stone(levels=None)
    proofs.append(fails(lesson, "stone with lines and smooth shading, but no modifier", ["subdivision_modifier", "round_sides"], subdivision_modifier=NO_MODIFIER, round_sides=CORNERS))
    press_ctrl(stone, 2)
    proofs.append(passes(lesson, "  fixed with Ctrl + 2"))
    shade_smooth(build_block()).name = NAME
    proofs.append(fails(lesson, "block with smooth shading only", ["subdivision_modifier", "round_sides"], subdivision_modifier=NO_MODIFIER))
    stone = build_stone(levels=None)
    with in_viewport():
        bpy.ops.object.modifier_add(type="BEVEL")
    bpy.context.view_layer.update()
    proofs.append(fails(lesson, "stone with a Bevel modifier in place of Subdivision Surface", ["subdivision_modifier", "round_sides"], subdivision_modifier=NO_MODIFIER))

    for level, render, also in ((0, 2, ["round_sides"]), (1, 2, []), (4, 4, []), (6, 6, []), (3, 2, []), (2, 0, []), (2, 6, [])):
        stone = set_up(build_stone(), levels=level, render_levels=render)
        proofs.append(fails(lesson, f"stone with Levels Viewport {level} and Render {render}", ["subdivision_modifier", *also]))
        set_up(stone, levels=2, render_levels=2)
        proofs.append(passes(lesson, "  fixed by typing 2 for both"))
    stone = press_ctrl(build_stone(), 3)
    detail = (
        "Render is 2 and Levels Viewport is 3, so a rendered picture would be rougher than what you see. "
        "Set Render to 3 in the panel of the Subdivision Surface modifier"
    )
    proofs.append(fails(lesson, "stone after Ctrl + 3", ["subdivision_modifier"], subdivision_modifier=detail))
    set_up(stone, render_levels=3)
    proofs.append(passes(lesson, "  fixed by setting Render to 3"))
    press_ctrl(stone, 2)
    proofs.append(passes(lesson, "  and also after Ctrl + 2"))

    stone = build_stone()
    with in_viewport():
        bpy.ops.object.modifier_add(type="SUBSURF")
    bpy.context.view_layer.update()
    two = f'"{NAME}" has 2 Subdivision Surface modifiers, needs 1. Click the X in the top row of a panel you don\'t need'
    proofs.append(fails(lesson, "stone with two Subdivision Surface modifiers", ["subdivision_modifier"], subdivision_modifier=two))
    with in_viewport():
        bpy.ops.object.modifier_remove(modifier=stone.modifiers[-1].name)
    proofs.append(passes(lesson, "  fixed by removing one of them"))

    for what, setting, back, also in (
        ("the modifier switched off in the viewport", {"show_viewport": False}, {"show_viewport": True}, ["round_sides"]),
        ("the modifier switched off in Edit Mode", {"show_in_editmode": False}, {"show_in_editmode": True}, []),
        ("the modifier set to Simple", {"subdivision_type": "SIMPLE"}, {"subdivision_type": "CATMULL_CLARK"}, ["round_sides"]),
    ):
        stone = set_up(build_stone(), **setting)
        proofs.append(fails(lesson, f"stone with {what}", ["subdivision_modifier", *also]))
        set_up(stone, **back)
        proofs.append(passes(lesson, "  fixed in the panel"))

    # Shading.
    stone = build_stone(smooth=False)
    proofs.append(fails(lesson, "stone that was never shaded smooth", ["shaded_smooth"], shaded_smooth=FLAT))
    shade_smooth(stone)
    proofs.append(passes(lesson, "  fixed with Shade Smooth"))
    stone = build_stone()
    with in_viewport():
        bpy.ops.object.shade_flat()
    proofs.append(fails(lesson, "stone with Shade Flat chosen afterward", ["shaded_smooth"], shaded_smooth=FLAT))

    # The shape: no lines, too few, too far from the edge, or around the wrong way.
    stone = build_stone(gaps=(None, None))
    proofs.append(fails(lesson, "stone without any line: a pebble", ["tight_ends"], tight_ends=BOTH_ROUND))
    loop_cut(stone, Z, HEIGHT - 0.04)
    loop_cut(stone, Z, 0.04)
    proofs.append(passes(lesson, "  fixed with a line close to the top and one close to the underside"))
    for gaps, end in (((RIM_GAP, None), "underside"), ((None, RIM_GAP), "top")):
        stone = build_stone(gaps=gaps)
        detail = f'The {end} of "{NAME}" is still round, without a tight edge'
        proofs.append(fails(lesson, f"stone with one line only, so its {end} is round", ["tight_ends"], tight_ends=detail))
        loop_cut(stone, Z, RIM_GAP if end == "underside" else HEIGHT - RIM_GAP)
        proofs.append(passes(lesson, "  fixed with the missing line"))
    for gap in (0.1, 0.13):
        stone = build_stone(gaps=(gap, gap))
        proofs.append(fails(lesson, f"stone with its lines {gap} m from the edges, which is too far", ["tight_ends"], tight_ends=BOTH_ROUND))
        loop_cut(stone, Z, HEIGHT - 0.04)
        loop_cut(stone, Z, 0.04)
        proofs.append(passes(lesson, "  fixed with one more line closer to each edge, while the old ones stay"))
    stone = build_stone(gaps=(None, None))
    with in_viewport():
        bpy.ops.object.mode_set(mode="EDIT")
        edge = next(
            edge.index for edge in bmesh.from_edit_mesh(stone.data).edges if abs(edge.verts[0].co.z - edge.verts[1].co.z) > 0.1
        )
        # Ctrl + R, 2 and a right click: two lines, evenly spaced.
        bpy.ops.mesh.loopcut_slide(
            MESH_OT_loopcut={"number_cuts": 2, "object_index": 0, "edge_index": edge}, TRANSFORM_OT_edge_slide={"value": 0.0}
        )
        bpy.ops.object.mode_set(mode="OBJECT")
    proofs.append(fails(lesson, "stone with two lines that were not slid, a third of the height from each edge", ["tight_ends"], tight_ends=BOTH_ROUND))

    stone = build_stone()
    loop_cut(stone, X, -HALF + END_GAP)
    loop_cut(stone, X, HALF - END_GAP)
    proofs.append(fails(lesson, "stone with the lines of the log as well, which cross its top", ["round_sides"], round_sides=CORNERS))
    remove_line(stone, X, -HALF + END_GAP)
    remove_line(stone, X, HALF - END_GAP)
    proofs.append(passes(lesson, "  fixed with X > Edge Loops on both lines"))
    stone = build_stone()
    for axis, low, high in ((X, -HALF + 0.05, HALF - 0.05), (Y, -WIDTH / 2 + 0.05, WIDTH / 2 - 0.05)):
        loop_cut(stone, axis, low)
        loop_cut(stone, axis, high)
    proofs.append(fails(lesson, "stone with lines close to all twelve edges: a box with soft edges", ["round_sides"], round_sides=CORNERS))
    for axis, low, high in ((X, -HALF + 0.05, HALF - 0.05), (Y, -WIDTH / 2 + 0.05, WIDTH / 2 - 0.05)):
        remove_line(stone, axis, low)
        remove_line(stone, axis, high)
    proofs.append(passes(lesson, "  fixed with X > Edge Loops on the four lines that cross the top"))

    # A bevel of one edge leaves a face with five corners at each of its ends.
    stone = build_stone()
    edit(stone, lambda edge: all(vert.co.z > HEIGHT - EPS and vert.co.y < 0 for vert in edge.verts), lambda: bpy.ops.mesh.bevel(offset=0.03, segments=1, affect="EDGES"))
    ngons = sum(len(face.vertices) > 4 for face in stone.data.polygons)
    proofs.append(fails(lesson, f"stone with one top edge bevelled ({ngons} faces with five corners)", ["no_ngons"], no_ngons=f"{ngons} faces have more than 4 sides"))

    # Copying the steps must not be enough to pass the exercise.
    build_log().name = NAME
    proofs.append(fails(lesson, "the log of the steps renamed Stone", ["tight_ends", "round_sides"], tight_ends=BOTH_ROUND, round_sides=CORNERS))
    log = build_log()
    log.name = NAME
    loop_cut(log, Z, HEIGHT - RIM_GAP)
    loop_cut(log, Z, RIM_GAP)
    proofs.append(fails(lesson, "  with the two level lines added as the hint says", ["round_sides"], round_sides=CORNERS))
    remove_line(log, X, -HALF + END_GAP)
    remove_line(log, X, HALF - END_GAP)
    proofs.append(passes(lesson, "  and fixed with X > Edge Loops on the two lines of the log"))

    build_stone(name="Block")
    results = common.assert_checks(lesson, expect_failed=[check["rule"] for check in lesson["checks"]])
    proofs.append(f"stone still named Block: {results[0]['detail']}")
    return proofs


def prove_apply(lesson):
    """The modifier applied, and how Ctrl + Z gets it back. Returns summary lines."""
    proofs = []
    for again, level in ((False, 2), (True, 2), (True, 1)):
        stone = build_block()
        did("Load starter file")
        press_ctrl(stone, level)
        did("Subdivision Set")
        shade_smooth(stone)
        did("Shade Smooth")
        for at in (HEIGHT - RIM_GAP, RIM_GAP):
            loop_cut(stone, Z, at)
            did("Loop Cut and Slide")
        stone.name = NAME
        did("Rename")
        apply_modifier(stone)
        did("Apply Modifier")
        faces = len(stone.data.polygons)
        if again:
            press_ctrl(stone, 2)
            did("Subdivision Set")
            proofs.append(fails(lesson, f"stone with the modifier applied at level {level} ({faces} faces) and a new one added with Ctrl + 2", ["faces_at_most", "tight_ends"][: 3 - level], faces_at_most=MANY_FACES))
        else:
            proofs.append(fails(lesson, f"stone with the modifier applied ({faces} faces)", ["subdivision_modifier", "faces_at_most"], subdivision_modifier=NO_MODIFIER, faces_at_most=MANY_FACES))
        simple = lambda obj: len(obj.data.polygons) <= 14 and len(obj.modifiers) == 1  # noqa: E731
        obj, count = undo_until("the applied modifier", simple)
        if level < 2:
            # The undo brings back the level it had, and the check for the modifier says what to do about that.
            proofs.append(fails(lesson, f"  after {count} times Ctrl + Z, until the mesh is simple and has one panel", ["subdivision_modifier"]))
            press_ctrl(obj, 2)
            proofs.append(passes(lesson, "  and fixed with Ctrl + 2"))
        else:
            proofs.append(passes(lesson, f"  fixed with {count} times Ctrl + Z, until the mesh is simple and has one panel"))
    return proofs


# The keys the lesson names: the keymap, the key with what is held, and what it must start.
KEYS = (
    ("Object Mode", "Ctrl ONE", "object.subdivision_set", {"level": 1, "relative": False, "ensure_modifier": True}),
    ("Object Mode", "Ctrl TWO", "object.subdivision_set", {"level": 2, "relative": False, "ensure_modifier": True}),
    ("Object Mode", "Ctrl THREE", "object.subdivision_set", {"level": 3, "relative": False, "ensure_modifier": True}),
    ("Object Mode", "RIGHTMOUSE", "wm.call_menu", {"name": "VIEW3D_MT_object_context_menu"}),
    ("Object Non-modal", "TAB", "object.mode_set", {"mode": "EDIT", "toggle": True}),
    ("Mesh", "Ctrl TWO", "mesh.select_mode", {"use_expand": True, "type": "EDGE"}),
    ("Mesh", "ONE", "mesh.select_mode", {"type": "VERT"}),
    ("Mesh", "TWO", "mesh.select_mode", {"type": "EDGE"}),
    ("Mesh", "Ctrl R", "mesh.loopcut_slide", {"TRANSFORM_OT_edge_slide": [("release_confirm", False)]}),
    ("Mesh", "X", "wm.call_menu", {"name": "VIEW3D_MT_edit_mesh_delete"}),
    ("Mesh", "Alt LEFTMOUSE", "mesh.loop_select", {}),
    ("3D View", "MIDDLEMOUSE", "view3d.rotate", {}),
    ("3D View", "Ctrl NUMPAD_1", "view3d.view_axis", {"type": "BACK"}),
    ("3D View", "NUMPAD_PERIOD", "view3d.view_selected", {}),
    ("3D View Generic", "N", "wm.context_toggle", {"data_path": "space_data.show_region_ui"}),
    ("Property Editor", "X", "object.modifier_remove", {"report": True}),
    ("Property Editor", "Ctrl A", "object.modifier_apply", {"report": True}),
    ("Window", "F2", "wm.call_panel", {"name": "TOPBAR_PT_name", "keep_open": False}),
    ("Screen", "Ctrl Z", "ed.undo", {}),
)
# A menu or panel of Blender's own interface code, and a piece of that code which makes the entry the lesson names.
ENTRIES = (
    ("VIEW3D_MT_object_context_menu", 'layout.operator("object.shade_smooth")'),
    ("VIEW3D_MT_object_context_menu", 'layout.operator("object.shade_flat")'),
    ("VIEW3D_MT_object", 'layout.operator("object.shade_smooth")'),
    ("VIEW3D_MT_edit_mesh_edges", 'layout.operator("mesh.loopcut_slide")'),
    ("VIEW3D_MT_edit_mesh_delete", 'layout.operator("mesh.delete_edgeloop", text="Edge Loops")'),
    ("DATA_PT_modifiers", 'layout.operator("wm.call_menu", text="Add Modifier"'),
    ("OBJECT_MT_modifier_add", 'layout.menu("OBJECT_MT_modifier_add_generate")'),
    ("OBJECT_MT_modifier_add_generate", "self.operator_modifier_add(layout, 'SUBSURF')"),
    ("TOPBAR_MT_edit", 'operator("wm.call_panel", text="Rename Active Item...")'),
)
LABELS = (
    ("VIEW3D_MT_object", "Object"),
    ("VIEW3D_MT_edit_mesh_edges", "Edge"),
    ("VIEW3D_MT_edit_mesh_delete", "Delete"),
    ("OBJECT_MT_modifier_add_generate", "Generate"),
    ("DATA_PT_modifiers", "Modifiers"),
    ("VIEW3D_MT_view", "View"),
)
# The names of operators, as a menu shows them.
OPERATORS = (
    ("object.shade_smooth", "Shade Smooth"),
    ("object.shade_flat", "Shade Flat"),
    ("mesh.loopcut_slide", "Loop Cut and Slide"),
    ("view3d.view_selected", "Frame Selected"),
)
# Words of the modifier's panel. Blender draws it itself, so they are only in the program and in its list of
# texts to translate.
WORDS = ("Levels Viewport", "Optimal Display", "Catmull-Clark")


def default_keys():
    """The keys of a new Blender, as {(keymap, key): [(operator, settings)]}.

    Without a window Blender loads no keymap, so this reads the file it would load them
    from, with the mouse button a new Blender selects with.
    """
    path = Path(bpy.utils.system_resource("SCRIPTS")) / "presets" / "keyconfig" / "keymap_data" / "blender_default.py"
    spec = importlib.util.spec_from_file_location("blender_default", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    found = {}
    for name, _where, content in module.generate_keymaps(module.Params(select_mouse="LEFTMOUSE")):
        for operator, event, extra in content["items"]:
            held = [key.capitalize() for key in ("ctrl", "shift", "alt") if event.get(key)]
            value = [] if event["value"] in {"PRESS", "CLICK"} else [event["value"]]
            key = " ".join([*held, event["type"], *value])
            settings = dict((extra or {}).get("properties", []))
            found.setdefault((name, key), []).append((operator, settings))
    return found


def prove_keys():
    """The keys, menus and panels the lesson names are the ones this Blender has. Returns summary lines."""
    import bl_ui  # noqa: F401, Blender's interface, which is only there inside Blender

    keys = default_keys()
    for keymap, key, operator, settings in KEYS:
        # Another editor may use the key too, so it is enough that this is among them.
        if (operator, settings) not in keys.get((keymap, key), []):
            common.fail(f"{key} in {keymap} starts {keys.get((keymap, key))}, expected {operator} {settings}")
    # In Edit Mode no key sets the level: the keys of Object Mode are not read there.
    in_edit = [key for (keymap, key), found in keys.items() if keymap == "Mesh" and any(name == "object.subdivision_set" for name, _ in found)]
    expect("keys that set the subdivision level in Edit Mode", in_edit, [])
    for name, label in LABELS:
        expect(f"the name of {name}", getattr(bpy.types, name).bl_label, label)
    for name, code in ENTRIES:
        if code not in inspect.getsource(getattr(bpy.types, name)):
            common.fail(f"{name} has no {code}")
    for operator, name in OPERATORS:
        module, function = operator.split(".")
        expect(f"the name of {operator}", getattr(getattr(bpy.ops, module), function).get_rna_type().name, name)
    kinds = {item.identifier: item.name for item in bpy.types.Modifier.bl_rna.properties["type"].enum_items}
    expect("the name of the modifier in the Add Modifier menu", kinds["SUBSURF"], "Subdivision Surface")
    # The icons in the top row of a modifier's panel, which the checker's messages name, and the tab of the wrench.
    switches = bpy.types.Modifier.bl_rna.properties
    expect("the names of the switches of a modifier", [switches[key].name for key in ("show_viewport", "show_in_editmode")], ["Realtime", "Edit Mode"])
    kinds = {item.identifier: item.name for item in bpy.types.SubsurfModifier.bl_rna.properties["subdivision_type"].enum_items}
    expect("the two kinds of subdivision", kinds, {"CATMULL_CLARK": "Catmull-Clark", "SIMPLE": "Simple"})
    tabs = {item.identifier: item.name for item in bpy.types.SpaceProperties.bl_rna.properties["context"].enum_items}
    expect("the name of the tab with the modifiers", tabs["MODIFIER"], "Modifiers")
    # The list of texts that Blender gives its translators has every word of its interface.
    texts = Path(bpy.utils.system_resource("DATAFILES")) / "locale" / "es" / "LC_MESSAGES" / "blender.mo"
    listed = texts.read_bytes()
    for word in WORDS:
        if word.encode() not in listed:
            common.fail(f"Blender's list of interface texts has no {word!r}")
    return [
        f"keymap of this Blender: {len(KEYS)} keys of the lesson are in it, and no key sets the level in Edit Mode",
        f"menus and panels: {len(ENTRIES)} entries, {len(LABELS)} names and {len(OPERATORS)} operator names are as the lesson says",
        f"words of the Subdivision panel in Blender's list of interface texts: {', '.join(WORDS)}",
    ]


def prove_facts():
    """What the lesson says about the modifier, tried in this Blender. Returns summary lines."""
    block = build_block()
    facts = [
        expect("a new Blender file starts Edit Mode in vertex, edge, face select", tuple(bpy.context.tool_settings.mesh_select_mode), (True, False, False)),
        expect("the block has faces and corners", (len(block.data.polygons), len(block.data.vertices)), (6, 8)),
    ]
    press_ctrl(block, 1)
    modifier = block.modifiers[0]
    facts += [
        expect("Ctrl + 1 adds a modifier called", (len(block.modifiers), modifier.name, modifier.type), (1, "Subdivision", "SUBSURF")),
        expect("  its Levels Viewport and Render", (modifier.levels, modifier.render_levels), (1, 2)),
        expect("  its kind", modifier.subdivision_type, "CATMULL_CLARK"),
        expect("  shown in the viewport, in Edit Mode, on the cage", (modifier.show_viewport, modifier.show_in_editmode, modifier.show_on_cage), (True, True, False)),
        expect("  the mesh itself keeps its faces and corners", (len(block.data.polygons), len(block.data.vertices)), (6, 8)),
        expect("  faces shown at level 1", len(shown_mesh(block).polygons), 24),
    ]
    press_ctrl(block, 2)
    facts += [
        expect("Ctrl + 2 changes the same modifier: modifiers, Levels Viewport, Render", (len(block.modifiers), modifier.levels, modifier.render_levels), (1, 2, 2)),
        expect("  faces shown at level 2", len(shown_mesh(block).polygons), 96),
        expect("  every face shown has four corners", {len(face.vertices) for face in shown_mesh(block).polygons}, {4}),
    ]
    press_ctrl(block, 3)
    facts.append(expect("Ctrl + 3 leaves Render behind: Levels Viewport, Render", (modifier.levels, modifier.render_levels), (3, 2)))
    press_ctrl(block, 2)
    facts.append(expect("  and Ctrl + 2 brings it back: Levels Viewport, Render", (modifier.levels, modifier.render_levels), (2, 2)))
    limits = bpy.types.SubsurfModifier.bl_rna.properties["levels"]
    facts.append(expect("the highest Levels Viewport that the field slides to", limits.soft_max, 6))
    facts.append(expect("faces that level 6 makes of one face", 4**6, 4096))

    # The menu makes the same modifier as Ctrl + 1.
    block = build_block()
    with in_viewport():
        bpy.ops.object.modifier_add(type="SUBSURF")
    modifier = block.modifiers[0]
    facts.append(expect("Add Modifier > Generate > Subdivision Surface: name, Levels Viewport, Render", (modifier.name, modifier.levels, modifier.render_levels), ("Subdivision", 1, 2)))
    with in_viewport():
        bpy.ops.object.modifier_add(type="SUBSURF")
    facts.append(expect("  chosen twice: modifiers", len(block.modifiers), 2))

    # Shade Smooth moves nothing.
    block = build_sub2()
    before = [tuple(vert.co) for vert in shown_mesh(block).vertices]
    facts.append(expect("faces of the block that are smooth before Shade Smooth", sum(face.use_smooth for face in block.data.polygons), 0))
    shade_smooth(block)
    facts += [
        expect("  and after it", sum(face.use_smooth for face in block.data.polygons), 6),
        expect("  points of the surface that Shade Smooth moved", sum(a != b for a, b in zip(before, [tuple(vert.co) for vert in shown_mesh(block).vertices])), 0),
    ]

    # The cuts.
    mid, log = build_mid(), None
    facts.append(expect("after the first click of Ctrl + R the line lies at x", sorted({round(vert.co.x, 3) + 0.0 for vert in mid.data.vertices}), [-0.6, 0, 0.6]))
    second = build_second()
    facts.append(expect("the second cut starts in the middle of the long part, at x", sorted({round(vert.co.x, 3) + 0.0 for vert in second.data.vertices})[1], -0.03))
    log = build_log()
    facts += [
        expect("the log's mesh has faces and corners", (len(log.data.polygons), len(log.data.vertices)), (14, 16)),
        expect("  and shows faces", len(shown_mesh(log).polygons), 224),
        expect("  with every face still smooth after the cuts", all(face.use_smooth for face in log.data.polygons), True),
    ]

    def reach(obj, axis):
        along = [vert.co[axis] for vert in shown_mesh(obj).vertices]
        return round(max(along) - min(along), 2)

    facts += [
        expect("the pebble is this long, wide and high", [reach(build_smooth(), axis) for axis in (X, Y, Z)], [1.01, 0.34, 0.34]),
        expect("the log is this long, wide and high", [reach(build_log(), axis) for axis in (X, Y, Z)], [1.19, 0.37, 0.37]),
        expect("the stone is this long, wide and high", [reach(build_stone(), axis) for axis in (X, Y, Z)], [1.1, 0.37, 0.39]),
    ]

    # Apply.
    log = build_log()
    with in_viewport():
        bpy.ops.object.mode_set(mode="EDIT")
        facts.append(expect("Apply can run in Edit Mode", bpy.ops.object.modifier_apply.poll(), False))
        bpy.ops.object.mode_set(mode="OBJECT")
    apply_modifier(log)
    facts.append(expect("after Apply: modifiers, faces of the mesh", (len(log.modifiers), len(log.data.polygons)), (0, 224)))
    return facts


def check_hotspots(lesson):
    """Returns how many hotspots each shape in the steps and the goal has."""
    shown = common.lesson_models(lesson)
    unknown = {*shown, lesson["exerciseModel"]} - MODELS.keys()
    if unknown:
        common.fail(f"the lesson names shapes that are not built: {', '.join(sorted(unknown))}")
    return {model: common.assert_hotspots_on_surface(lesson, model, MODELS[model]()) for model in sorted(shown)}


def prove_close(lesson):
    """Frame Selected in step 3 and in the last hint makes the short edges large enough for the mouse."""
    facts.load_starter(lesson)
    end = [(0.6, y, z) for y in (-0.2, 0.2) for z in (0, 0.4)]
    block = [(x, y, z) for x in (-0.6, 0.6) for y in (-0.2, 0.2) for z in (0, 0.4)]
    return facts.goes_close(lesson, lesson["steps"][2], end, block, 100)


def time_checks(lesson):
    """How long the checks take on a stone with many faces. Returns a summary line."""
    stone = set_up(build_stone(), levels=3, render_levels=3)
    edit(stone, lambda face: True, lambda: [bpy.ops.mesh.subdivide(smoothness=0) for _ in range(1)], mode="FACE")
    start = time.perf_counter()
    results = common.run_checks(bpy.context, lesson)
    seconds = time.perf_counter() - start
    shown = len(shown_mesh(stone).polygons)
    failed = [result["rule"] for result in results if not result["ok"]]
    return f"stone cut into {len(stone.data.polygons)} faces, which show as {shown}: the checks take {seconds:.2f} s and fail {failed}"


def main():
    lesson = common.load_lesson(LESSON_ID)
    starter = ASSETS / lesson["starter"]
    old_starter = starter.read_bytes() if starter.exists() else None
    # Old exports would hide a file this script no longer writes.
    for old in ASSETS.glob("*"):
        old.unlink()

    common.save_starter(starter, [build_block()])
    kept_starter = common.keep_if_same(starter, old_starter)
    build_file = ASSETS / "build.json"
    proofs = [*export_shapes(build_file), *prove_checks(lesson), *prove_apply(lesson), *prove_keys(), *prove_facts(), time_checks(lesson), facts.opens_with_starter(lesson), prove_close(lesson)]
    on_surface = check_hotspots(lesson)

    print(f"\nLesson {LESSON_ID}")
    print("  the starter is saved with nothing selected and no modifier")
    for proof in proofs:
        print(f"  {proof}")
    for model, count in on_surface.items():
        print(f"  hotspots on the surface of {model}: {count}")
    print(f"  {'kept' if kept_starter else 'wrote'} {starter.name}: {starter.stat().st_size} bytes")
    print(f"  wrote {build_file.name}: {build_file.stat().st_size} bytes")


if __name__ == "__main__":
    main()
