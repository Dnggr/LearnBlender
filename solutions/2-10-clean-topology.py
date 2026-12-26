"""Builds the broken stand and the broken bowl of lesson 2-10, repairs them and proves the checks.

Both have the same three faults: a part that only lies against the rest, faces that look
inwards and a face with more than four corners. The steps repair the stand. The exercise asks
for the bowl, so the stand must fail it. Everything the lesson tells the learner to press is
done here with the operator that the key or the menu starts.

Run it with `node scripts/run-blender.mjs solutions/2-10-clean-topology.py`, then `node scripts/sync-lessons.mjs`.
"""

import json
import math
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

LESSON_ID = "2-10-clean-topology"
ASSETS = common.repo_root() / "lessons" / "assets" / LESSON_ID
MAX_BUILD_BYTES = 60_000

# Linear RGBA.
STONE = (0.42, 0.40, 0.37, 1.0)
IRON = (0.16, 0.17, 0.20, 1.0)

# Each model is rings of corners, from its underside to its last face: radius and height.
# `first` is the angle of corner 0 in degrees. `apart` is the ring where the pieces only touch.
# `inward` holds the wall faces that look the wrong way, as (ring below, corner).
# `under` cuts the underside into faces with four corners.
STAND = {
    "name": "Broken stand",
    "color": STONE,
    "place": (0.0, 0.0, 0.0),
    "corners": 6,
    "first": 0.0,
    "rings": [(0.5, 0.0), (0.32, 0.15), (0.32, 0.5), (0.5, 0.62), (0.5, 0.75)],
    "apart": 4,
    "inward": [(1, 5), (0, 4), (2, 2)],
    "under": [(0, 1, 2, 3), (3, 4, 5, 0)],
}
BOWL = {
    "name": "Broken bowl",
    "color": IRON,
    "place": (1.1, 1.2, 0.0),
    "corners": 8,
    "first": 22.5,
    "rings": [(0.25, 0.0), (0.52, 0.26), (0.6, 0.4), (0.5, 0.4), (0.36, 0.27)],
    "apart": 3,
    "inward": [(0, 6), (1, 7), (3, 2)],
    "under": [(0, 1, 2, 3), (3, 4, 7, 0), (4, 5, 6, 7)],
}
LIFT = 0.2  # how far step 8 lifts the top
# Corners of the last ring, for the cuts. In Blender's first view 4 is far left and 1 far right.
LEFT, RIGHT = 4, 1
BOWL_CUTS = ((0, 3), (4, 7))

DOUBLES = "Some points lie on top of each other, so there are more than you see"
SOME_INWARD = "Some faces look inwards, with their back to the outside"
ALL_INWARD = "All faces look inwards, so the model is inside out"
HOLE = "The surface has a hole or a gap in it"
CROWDED = "More than two faces meet at some edges, so a face probably lies inside the model or on top of another one"
LOOSE = "Some points or edges are loose: they belong to no face"
MOVED = "Some corners of the model are missing or not in their place"
NO_FACES = '"Bowl" has no faces'


def ngons(count):
    return "1 face has more than 4 sides" if count == 1 else f"{count} faces have more than 4 sides"


# The bowl as it arrives fails these.
BROKEN = {"no_doubled_vertices": DOUBLES, "faces_outward": SOME_INWARD, "no_ngons": ngons(1)}


def expect(what, found, wanted):
    if found != wanted:
        common.fail(f"{what}: found {found}, expected {wanted}")
    return f"{what}: {found}"


def ring_of(model, number):
    """The places of the corners of one ring, in order."""
    radius, z = model["rings"][number]
    angles = [math.radians(model["first"] + 360 / model["corners"] * n) for n in range(model["corners"])]
    return [Vector((radius * math.cos(angle), radius * math.sin(angle), z)) for angle in angles]


def add_model(model):
    """Add a broken model to the scene, as the starter file holds it."""
    count = model["corners"]
    bm = bmesh.new()

    def add_ring(number):
        return [bm.verts.new(place) for place in ring_of(model, number)]

    below = add_ring(0)
    for face in model["under"]:
        bm.faces.new([below[n] for n in reversed(face)])
    for number in range(1, len(model["rings"])):
        ring = add_ring(number)
        for n in range(count):
            after = (n + 1) % count
            wall = bm.faces.new((below[n], below[after], ring[after], ring[n]))
            if (number - 1, n) in model["inward"]:
                wall.normal_flip()
        below = add_ring(number) if number == model["apart"] else ring
    bm.faces.new(below)
    mesh = bpy.data.meshes.new(model["name"])
    bm.to_mesh(mesh)
    bm.free()

    material = bpy.data.materials.new(model["name"].split()[-1].capitalize())
    shader = material.node_tree.nodes["Principled BSDF"]
    shader.inputs["Base Color"].default_value = model["color"]
    shader.inputs["Roughness"].default_value = 0.8
    material.diffuse_color = model["color"]  # the colour Solid shading shows
    mesh.materials.append(material)
    obj = bpy.data.objects.new(model["name"], mesh)
    obj.location = model["place"]
    bpy.context.scene.collection.objects.link(obj)
    return obj


def new_scene():
    """The starter's two models in an empty scene, both selected, as Load starter file leaves them."""
    common.reset_scene()
    bowl, stand = add_model(BOWL), add_model(STAND)
    for obj in (bowl, stand):
        obj.select_set(True)
    bpy.context.view_layer.objects.active = bowl  # the last one that Blender lists in the file
    bpy.context.view_layer.update()
    return stand, bowl


# What the learner's keys do, with the operators those keys start.


def click_object(obj):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.context.view_layer.update()


def tab():
    bpy.ops.object.mode_set(mode="EDIT", toggle=True)
    bpy.context.view_layer.update()


def press(kind):
    """1, 2 or 3 on the number row."""
    bpy.ops.mesh.select_mode(type=kind)


def select_all():
    """A."""
    bpy.ops.mesh.select_all(action="SELECT")


def select_none():
    """Alt + A."""
    bpy.ops.mesh.select_all(action="DESELECT")


def by_distance(**options):
    """M, By Distance."""
    return bpy.ops.mesh.remove_doubles(**options)


def outside():
    """Shift + N."""
    return bpy.ops.mesh.normals_make_consistent(inside=False)


def join():
    """J."""
    return bpy.ops.mesh.vert_connect_path()


def many_sided():
    """Select > Select All by Trait > Faces by Sides, then Greater Than in its panel.

    The panel takes the first try back and runs the tool again, so only the last run counts.
    """
    return bpy.ops.mesh.select_face_by_sides(number=4, type="GREATER")


def edit_mesh():
    return bmesh.from_edit_mesh(bpy.context.edit_object.data)


def click(kind, where, shift=False):
    """A click, or a Shift-click, on the vertex or face at `where` in the mesh."""
    if tuple(bpy.context.tool_settings.mesh_select_mode) != (kind == "VERT", kind == "EDGE", kind == "FACE"):
        common.fail(f"can't click a {kind} in this select mode")
    if not shift:
        select_none()
    bm = edit_mesh()
    items = bm.verts if kind == "VERT" else bm.faces

    def distance(item):
        return ((item.co if kind == "VERT" else item.calc_center_median()) - Vector(where)).length

    nearest = min(items, key=distance)
    if distance(nearest) > 1e-4:
        common.fail(f"no {kind} is at {where}")
    nearest.select_set(True)
    bm.select_history.add(nearest)
    bm.select_flush_mode()
    bmesh.update_edit_mesh(bpy.context.edit_object.data)


def lift(amount=LIFT):
    """G, Z, the number, Enter."""
    bpy.ops.transform.translate(value=(0, 0, amount), orient_type="GLOBAL", constraint_axis=(False, False, True))


def cut(model, *pairs):
    """Vertex select, then for each pair of corners of the last ring: click, Shift-click, J."""
    press("VERT")
    places = ring_of(model, -1)
    for one, other in pairs:
        click("VERT", places[one])
        click("VERT", places[other], shift=True)
        join()


def rename(name):
    """F2, the name and Enter."""
    bpy.context.object.name = name
    bpy.context.view_layer.update()


def selected():
    """How many vertices, edges and faces are selected, in Edit Mode."""
    bm = edit_mesh()
    return tuple(sum(item.select for item in items) for items in (bm.verts, bm.edges, bm.faces))


def size():
    """How many vertices and faces the mesh has, in Edit Mode."""
    bm = edit_mesh()
    return len(bm.verts), len(bm.faces)


def inward(model):
    """How many wall faces of a model look inwards, by where they are."""
    bm = edit_mesh()
    bm.normal_update()
    middles = []
    for number in range(len(model["rings"]) - 1):
        low, high = ring_of(model, number), ring_of(model, number + 1)
        for n in range(model["corners"]):
            after = (n + 1) % model["corners"]
            a, b, c, d = low[n], low[after], high[after], high[n]
            middles.append(((a + b + c + d) / 4, (c - a).cross(d - b)))
    count = 0
    for middle, out in middles:
        face = min(bm.faces, key=lambda f: (f.calc_center_median() - middle).length)
        count += face.normal.dot(out) < 0
    return count


def undo(change):
    """Do `change`, then Ctrl + Z once. The mesh and the selection must be as before.

    Blender keeps no history by itself without a window, so the moments before and after
    the change are stored here, as a window would.
    """

    def state():
        bm = edit_mesh()
        return [(tuple(round(v, 5) for v in vert.co), vert.select) for vert in bm.verts], size(), selected()

    bpy.ops.ed.undo_push(message="Before")
    before = state()
    change()
    bpy.ops.ed.undo_push(message="Change")
    if state() == before:
        common.fail("the change did nothing, so there is nothing to take back")
    bpy.ops.ed.undo()
    if state() != before:
        common.fail("Ctrl + Z did not bring back the mesh and the selection")


def follow(last, facts=None):
    """Do the lesson's steps 1 to `last`. Returns the stand. What the steps claim goes to `facts`."""
    facts = facts if facts is not None else []

    def note(step, what, found, wanted):
        facts.append(expect(f"step {step}, {what}", found, wanted))

    stand, _bowl = new_scene()
    if last >= 3:
        click_object(stand)
    if last >= 5:
        tab()
        note(5, "objects in Edit Mode", len(bpy.context.objects_in_mode), 1)
        note(5, "vertices, edges and faces selected", selected(), (0, 0, 0))
    if last >= 6:
        press("FACE")
    if last >= 7:
        click("FACE", (0, 0, 0.75))
        note(7, "vertices, edges and faces selected", selected(), (6, 6, 1))
    if last == 8:
        lift()
        heights = sorted({round(vert.co.z, 3) for vert in edit_mesh().verts})
        note(8, "heights, with the rim still at 0.75", heights, [0, 0.15, 0.5, 0.62, 0.75, 0.95])
    if last >= 9:
        undo(lift)
        stand = bpy.context.object  # undo makes a new one
    if last >= 10:
        select_all()
        note(10, "vertices and faces", size(), (36, 27))
        note(10, "faces selected", selected()[2], 27)
    if last >= 11:
        by_distance()
        note(11, "vertices and faces, so 6 vertices were removed", size(), (30, 27))
        note(11, "vertices and faces still selected", selected()[::2], (30, 27))
    if last >= 12:
        select_none()
    if last >= 14:
        note(14, "faces that look inwards", inward(STAND), 3)
    if last >= 16:
        select_all()
    if last >= 17:
        outside()
        note(17, "faces that look inwards", inward(STAND), 0)
    if last >= 19:
        select_none()
    if last in (20, 21):
        bpy.ops.mesh.select_face_by_sides()
        note(20, "faces selected, all but the top", selected()[2], 26)
    if last >= 22:
        many_sided()
        note(22, "vertices, edges and faces selected", selected(), (6, 6, 1))
    if last >= 23:
        press("VERT")
        note(23, "vertices, edges and faces selected", selected(), (6, 6, 1))
    corners = ring_of(STAND, -1)
    if last >= 24:
        click("VERT", corners[LEFT])
        note(24, "vertices, edges and faces selected", selected(), (1, 0, 0))
    if last >= 25:
        click("VERT", corners[RIGHT], shift=True)
        note(25, "vertices, edges and faces selected", selected(), (2, 0, 0))
    if last >= 26:
        join()
        note(26, "vertices, edges and faces selected", selected(), (2, 1, 0))
        note(26, "vertices and faces", size(), (30, 28))
        note(26, "corners of the biggest face", max(len(f.verts) for f in edit_mesh().faces), 4)
    if last >= 27:
        tab()
    if last >= 28:
        rename("Stand")
    return stand


def leave(obj):
    """Out of Edit Mode, so the mesh holds what was done there."""
    if obj.data.is_editmode:
        tab()
    return obj


def start_bowl():
    """The broken bowl in Edit Mode, in face select as after the steps, with nothing selected."""
    _stand, bowl = new_scene()
    click_object(bowl)
    tab()
    press("FACE")
    return bowl


def merge_and_turn():
    select_all()
    by_distance()
    outside()


def finish(bowl, name="Bowl"):
    """Tab, F2 and the name."""
    leave(bowl)
    rename(name)
    return bowl


def mend_bowl():
    """The exercise, as the last hint says."""
    bowl = start_bowl()
    merge_and_turn()
    cut(BOWL, *BOWL_CUTS)
    return finish(bowl)


# The lesson's shapes, as Blender builds them. The export and the hotspots are checked against these.
MODELS = {
    "broken": lambda: follow(2),
    "lid": lambda: leave(follow(8)),
    "stand": lambda: follow(28),
    "repaired": lambda: follow(28),
    "bowl": mend_bowl,
}
# The shapes that show one model alone, without the other one of the starter: the goal and the exercise.
ALONE = ("repaired", "bowl")
OBJECTS = {"stand": ["inside_out", "sides", "top", "under"], "bowl": ["bowl_floor", "bowl_inside_out", "bowl_under", "bowl_walls"]}


def build_shapes():
    """The stand and the bowl as one mesh, the shapes on its vertices, and its groups.

    A shape that shows one of them has the other folded to a point. The top of the stand is
    two faces. Before the cut the near one is the whole top, and the far one lies folded on
    the edge at the back. The cut then moves in from that edge. The floor of the bowl is one
    face in the steps and three in the exercise, and what a shape lacks is folded to a point.
    """
    places = []  # one dict for each vertex: its place in each shape
    faces, groups = [], {}

    def add_vertex(broken, lid=None, stand=None):
        lid, stand = lid or broken, stand or broken
        places.append({"broken": broken, "lid": lid, "stand": stand, "repaired": stand, "bowl": (0, 0, 0)})
        return len(places) - 1

    def add_bowl_vertex(steps, exercise):
        steps = tuple(Vector(BOWL["place"]) + steps)
        places.append({"broken": steps, "lid": steps, "stand": steps, "repaired": BOWL["place"], "bowl": tuple(exercise)})
        return len(places) - 1

    def add_face(group, vertices):
        groups.setdefault(group, []).append(len(faces))
        faces.append(vertices)

    def add_walls(rings, group_of):
        for number, (low, high) in enumerate(zip(rings, rings[1:])):
            for n in range(len(low)):
                after = (n + 1) % len(low)
                add_face(group_of(number, n), (low[n], low[after], high[after], high[n]))

    rings = [[add_vertex(tuple(place)) for place in ring_of(STAND, n)] for n in range(5)]
    for face in STAND["under"]:
        add_face("under", [rings[0][n] for n in reversed(face)])
    add_walls(rings, lambda ring, n: "inside_out" if (ring, n) in STAND["inward"] else "sides")

    top = ring_of(STAND, -1)

    def add_top(before, after):
        """A corner of the top: where it lies on the uncut top and on the cut one."""
        up = tuple(top[before] + Vector((0, 0, LIFT)))
        return add_vertex(tuple(top[before]), up, tuple(top[after]))

    near = [add_top(n, n) for n in (4, 5, 0, 1)]
    add_face("top", [*near, add_top(2, RIGHT), add_top(3, LEFT)])
    add_face("top", [add_top(2, RIGHT), add_top(2, 2), add_top(3, 3), add_top(3, LEFT)])
    vertex_groups = {"left_corner": [near[0]], "right_corner": [near[3]]}

    bowl_rings = [[add_bowl_vertex(place, place) for place in ring_of(BOWL, n)] for n in range(5)]
    add_walls(bowl_rings, lambda ring, n: "bowl_inside_out" if (ring, n) in BOWL["inward"] else "bowl_walls")
    for face in BOWL["under"]:
        add_face("bowl_under", [bowl_rings[0][n] for n in reversed(face)])
    floor = ring_of(BOWL, -1)
    middle = Vector((0, 0, floor[0].z))
    whole = [add_bowl_vertex(place, middle) for place in floor]
    cut_floor = [add_bowl_vertex(middle, place) for place in floor]
    add_face("bowl_floor", whole)
    for face in BOWL["under"]:
        add_face("bowl_floor", [cut_floor[n] for n in face])

    mesh = bpy.data.meshes.new("Build")
    mesh.from_pydata([place["stand"] for place in places], [], faces)
    if [tuple(face.vertices) for face in mesh.polygons] != [tuple(face) for face in faces]:
        common.fail("Blender keeps the faces of the build in another order")
    shapes = {name: [place[name] for place in places] for name in MODELS}
    return mesh, shapes, groups, {}, vertex_groups


def export_shapes(path):
    """Write build.json and prove that its shapes are what Blender builds. Returns summary lines."""
    common.reset_scene()
    common.export_build(path, *build_shapes(), objects=OBJECTS, apart=ALONE)
    written = path.read_bytes()
    with tempfile.TemporaryDirectory() as folder:
        again = Path(folder) / path.name
        common.export_build(again, *build_shapes(), objects=OBJECTS, apart=ALONE)
        if again.read_bytes() != written:
            common.fail(f"{path.name} differs between two exports of the same model")
    if len(written) > MAX_BUILD_BYTES:
        common.fail(f"{path.name} is {len(written)} bytes, the limit is {MAX_BUILD_BYTES}")

    build = json.loads(written)
    proofs = [
        f"shape {name} equals Blender's: "
        f"{common.assert_shape_matches(build, name, shown_in(name, build_model()))} faces"
        for name, build_model in MODELS.items()
    ]
    steps = common.load_lesson(LESSON_ID)["steps"]
    # Step 1 shows what is not in Blender yet. facts.opens_with_starter looks at it.
    for number, step in enumerate(steps[1:], 2):
        if step["mode"] == "edit":
            proofs.append(prove_selection(build, number, step))
        else:
            stand = follow(number)
            proofs.append(common.assert_objects_selected(step, {"stand": stand.name, "bowl": BOWL["name"]}, f"step {number}"))
    return [*proofs, f"two exports of {path.name} are the same {len(written)} bytes"]


def shown_in(name, obj):
    """What a shape shows: the model alone, or everything that is in the scene."""
    if name in ALONE:
        return obj.data
    both = [each for each in bpy.context.scene.objects if each.type == "MESH"]
    places, faces = [], []
    for each in both:
        first = len(places)
        places.extend(tuple(each.location + vert.co) for vert in each.data.vertices)
        faces.extend([first + index for index in face.vertices] for face in each.data.polygons)
    mesh = bpy.data.meshes.new("Both")
    mesh.from_pydata(places, [], faces)
    return mesh


def prove_selection(build, number, step):
    """What a step shows as selected is what Blender has selected after it."""
    mesh = leave(follow(number)).data
    modes = tuple(bpy.context.tool_settings.mesh_select_mode)
    expect(f"select mode after step {number}", modes, tuple(step["selectMode"] == m for m in ("vertex", "edge", "face")))
    flat = build["shapes"][step["model"]]

    def corners(vertices):
        return frozenset(tuple(round(value, 4) + 0.0 for value in flat[v * 3 : v * 3 + 3]) for v in vertices)

    groups, points = build["groups"], build["vertexGroups"]
    names = step.get("select", [])
    # A folded face is a line, so it has fewer than three corners.
    faces = {corners(build["faces"][face]) for name in names if name in groups for face in groups[name]}
    faces = {face for face in faces if len(face) > 2}
    verts = {corner for face in faces for corner in face} | {
        corner for name in names if name in points for corner in corners(points[name])
    }

    def place(vertex):
        return tuple(round(value, 4) + 0.0 for value in mesh.vertices[vertex].co)

    found_faces = {frozenset(map(place, face.vertices)) for face in mesh.polygons if face.select}
    found_verts = {place(vert.index) for vert in mesh.vertices if vert.select}
    if (faces, verts) != (found_faces, found_verts):
        common.fail(f"step {number} shows {names} selected, which is not what Blender has selected")
    return f"step {number} shows what is selected in Blender: {len(found_verts)} places, {len(found_faces)} faces"


def prove_steps(lesson):
    """Every step after the starter file, done in Blender and compared with its picture. Returns a summary line."""
    lines = from_starter(lesson, objects={"stand": STAND["name"], "bowl": BOWL["name"]})
    corners = ring_of(STAND, -1)

    def greater():
        """A setting in the panel: Blender takes the selection back and does it again."""
        bpy.ops.ed.undo()
        many_sided()

    lines.step(3, lambda: click_object(bpy.data.objects[STAND["name"]])).step(4).step(5).step(6)
    lines.step(7, lambda: click("FACE", (0, 0, 0.75))).step(8).step(9).step(10).step(11, by_distance).step(12).step(13)
    lines.step(14).step(15).step(16).step(17).step(18).step(19).step(20, lambda: bpy.ops.mesh.select_face_by_sides())
    lines.step(21).step(22, greater).step(23).step(24, lambda: click("VERT", corners[LEFT]))
    lines.step(25, lambda: click("VERT", corners[RIGHT], shift=True)).step(26).step(27).step(28)
    return lines.all_after(2).line()


def prove_facts():
    """What the lesson says about Blender, tried in this Blender. Returns summary lines."""
    facts = []
    follow(8, facts)
    follow(20, facts)
    facts = list(dict.fromkeys(facts))
    follow(28, facts)
    facts = list(dict.fromkeys(facts))

    theme = bpy.context.preferences.themes[0].view_3d
    facts.append(expect("the default theme shows the front of a face without a colour", theme.face_front[3], 0.0))
    red, green, blue, strength = theme.face_back
    facts.append(expect("  and its back in red", (red, green, blue, strength > 0.5), (1, 0, 0, True)))
    tool = bpy.ops.mesh.remove_doubles.get_rna_type().properties
    facts.append(expect("Merge Distance to start with", round(tool["threshold"].default, 6), 0.0001))

    follow(11)
    before = size()
    by_distance()
    facts.append(expect("By Distance a second time removes nothing", size(), before))

    follow(11)
    click("FACE", (0, 0, 0.75))
    lift()
    at_rim = sum(abs(vert.co.z - 0.75) < 1e-4 for vert in edit_mesh().verts)
    facts.append(expect("points left behind when the merged top is lifted", at_rim, 0))

    follow(10)
    select_none()
    by_distance()
    facts.append(expect("By Distance with nothing selected leaves", size(), (36, 27)))

    # The panel at the bottom left puts a merge that reached too far right again.
    follow(10)
    undo(lambda: by_distance(threshold=0.3))
    by_distance()
    facts.append(expect("Merge Distance 0.3, taken back and set to 0.0001, leaves", size(), (30, 27)))
    follow(10)
    undo(lambda: bpy.ops.mesh.merge(type="CENTER"))
    facts.append("At Center, taken back with one Ctrl + Z")

    follow(16)
    bpy.ops.mesh.normals_make_consistent(inside=True)
    facts.append(expect("Shift + Ctrl + N turns this many walls inwards", inward(STAND), 24))
    outside()
    facts.append(expect("  and Shift + N leaves", inward(STAND), 0))

    follow(14)
    outside()
    facts.append(expect("Shift + N with nothing selected leaves this many faces inwards", inward(STAND), 3))

    follow(14)

    def delete_red():
        for ring, corner in STAND["inward"]:
            low, high = ring_of(STAND, ring), ring_of(STAND, ring + 1)
            after = (corner + 1) % 6
            click("FACE", (low[corner] + low[after] + high[corner] + high[after]) / 4, shift=True)
        bpy.ops.mesh.delete(type="FACE")

    undo(delete_red)
    facts.append("the red faces deleted, taken back with one Ctrl + Z")

    follow(23)
    corners = ring_of(STAND, -1)
    for what, one, other, wanted in (
        ("neighbours", 0, 1, [6]),
        ("with one corner between them", 0, 2, [3, 5]),
        ("opposite each other", 0, 3, [4, 4]),
    ):
        follow(23)
        click("VERT", corners[one])
        click("VERT", corners[other], shift=True)
        if wanted != [6]:
            undo(join)
        join()
        tops = sorted(len(f.verts) for f in edit_mesh().faces if f.calc_center_median().z > 0.74)
        facts.append(expect(f"J on two corners {what} leaves tops with this many corners", tops, wanted))

    # Both objects at once, when step 3 was left out.
    new_scene()
    tab()
    facts.append(expect("Tab with both selected opens this many objects", len(bpy.context.objects_in_mode), 2))
    return facts


def load_starter(path):
    """What Load starter file does. Returns the objects by name."""
    with bpy.data.libraries.load(str(path), link=False) as (source, target):
        target.objects = source.objects
    for obj in bpy.context.selected_objects:
        obj.select_set(False)
    for obj in target.objects:
        bpy.context.collection.objects.link(obj)
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
    bpy.context.view_layer.update()
    return {obj.name: obj for obj in target.objects}


def only_failures(lesson, what, details):
    """The scene must fail exactly the rules in `details`, with exactly those messages."""
    results = common.assert_checks(lesson, expect_failed=list(details))
    found = {result["rule"]: result["detail"] for result in results if not result["ok"]}
    if found != details:
        common.fail(f"{what} says {found}, expected {details}")
    if not all(result["hint"] for result in results if not result["ok"]):
        common.fail(f"{what} fails a check without a hint")
    passed, total = common.summarize(results)
    failed = "; ".join(f"{rule}: {detail}" for rule, detail in details.items())
    return f"{what}: {passed}/{total} checks pass, fails {failed}"


def passes(lesson, what):
    passed, total = common.summarize(common.assert_checks(lesson, expect_failed=[]))
    return f"{what}: {passed}/{total} checks pass"


def prove_checks(lesson, starter):
    """The repaired bowl passes and each wrong one fails. Returns one summary line for each proof."""
    proofs = []

    def good(what):
        proofs.append(passes(lesson, what))

    def bad(what, details):
        proofs.append(only_failures(lesson, what, details))

    _stand, bowl = new_scene()
    places = next(check["places"] for check in lesson["checks"] if check["rule"] == "corners_in_place")
    in_mesh = {tuple(round(value, 4) + 0.0 for value in vert.co) for vert in bowl.data.vertices}
    if {tuple(place) for place in places} != in_mesh or len(places) != len(in_mesh):
        common.fail("the places of the corners_in_place check are not the corners of the broken bowl")
    proofs.append(f"the check knows the {len(places)} places of the bowl's corners")

    mend_bowl()
    good("bowl, repaired as the last hint says")

    # From the starter file, in a new file that still has a camera and a light.
    bpy.ops.wm.read_factory_settings()
    bpy.data.objects.remove(bpy.data.objects["Cube"])
    loaded = load_starter(starter)
    expect("the starter holds", sorted(loaded), ["Broken bowl", "Broken stand"])
    expect("  both selected", len(bpy.context.selected_objects), 2)
    proofs.append(common.assert_objects_selected(lesson["steps"][1], {"stand": "Broken stand", "bowl": "Broken bowl"}, "step 2, after the button"))
    click_object(loaded["Broken bowl"])
    tab()
    merge_and_turn()
    cut(BOWL, *BOWL_CUTS)
    finish(loaded["Broken bowl"])
    good("bowl from the starter file, beside the broken stand, a camera and a light")

    for what, scale in (("mirrored", (-1, 1, 1)), ("resized", (3, 3, 3)), ("stretched", (0.2, 1.5, 4))):
        bowl = mend_bowl()
        bowl.scale = scale
        bowl.rotation_euler = (0.4, 1.9, 0.7)
        bowl.location = (30, -20, 5)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        bpy.context.view_layer.update()
        good(f"bowl {what} with its scale applied, turned and moved")
        bpy.ops.object.transform_apply(location=True, rotation=False, scale=False)
        good("  and with its location applied")
    # Apply > All Transforms on a bowl that was turned turns the mesh itself. It is still the same bowl.
    bowl = mend_bowl()
    bpy.ops.object.transform_apply()
    good("bowl with all transforms applied")
    bowl.rotation_euler = (0.4, 1.9, 0.7)
    bpy.ops.object.transform_apply()
    bpy.context.view_layer.update()
    good("bowl turned in Object Mode, with all transforms applied")

    mend_bowl()
    tab()
    good("bowl that is still in Edit Mode")

    # Other ways to the same result.
    def repaired_floor(what, floor):
        bowl = start_bowl()
        merge_and_turn()
        select_none()
        many_sided()
        floor()
        finish(bowl)
        good(what)

    repaired_floor("floor cut into triangles with Ctrl + T", lambda: bpy.ops.mesh.quads_convert_to_tris())
    repaired_floor("floor poked", lambda: bpy.ops.mesh.poke())
    repaired_floor("floor cut through the middle first", lambda: cut(BOWL, (0, 4), (0, 3), (4, 7)))
    repaired_floor("floor cut next to a corner first", lambda: cut(BOWL, (0, 2), (2, 5), (6, 0)))
    bowl = start_bowl()
    cut(BOWL, *BOWL_CUTS)
    select_all()
    outside()
    by_distance()
    outside()
    finish(bowl)
    good("the three repairs in the opposite order")

    # Left undone, one fault at a time and all together.
    _stand, bowl = new_scene()
    results = common.assert_checks(lesson, expect_failed=[check["rule"] for check in lesson["checks"]])
    proofs.append(f"no object named Bowl: {results[0]['detail']}")
    click_object(bowl)
    rename("Bowl")
    bad("broken bowl that was only renamed", BROKEN)

    bowl = start_bowl()
    select_all()
    outside()
    cut(BOWL, *BOWL_CUTS)
    finish(bowl)
    # Blender works out the outside for each joined piece. The inside of the bowl alone comes out wrong.
    bad("turned but not merged", {"no_doubled_vertices": DOUBLES, "faces_outward": SOME_INWARD})
    click_object(bowl)
    tab()
    merge_and_turn()
    leave(bowl)
    good("  then the hint: A, By Distance, A, Shift + N")

    bowl = start_bowl()
    select_none()
    by_distance()
    finish(bowl)
    bad("By Distance with nothing selected", BROKEN)

    bowl = start_bowl()
    select_all()
    by_distance()
    cut(BOWL, *BOWL_CUTS)
    finish(bowl)
    bad("bowl whose faces were not turned", {"faces_outward": SOME_INWARD})
    tab()
    select_all()
    outside()
    leave(bowl)
    good("  then the hint: A, Shift + N")

    bowl = mend_bowl()
    tab()
    select_all()
    bpy.ops.mesh.normals_make_consistent(inside=True)
    leave(bowl)
    bad("everything turned inwards with Shift + Ctrl + N", {"faces_outward": ALL_INWARD})
    tab()
    select_all()
    outside()
    leave(bowl)
    good("  then the hint: A, Shift + N")

    bowl = mend_bowl()
    tab()
    select_all()
    bpy.ops.mesh.flip_normals()
    leave(bowl)
    bad("everything turned with Flip", {"faces_outward": ALL_INWARD})

    for what, pairs, count in (
        ("floor not cut", (), 1),
        ("floor cut once", ((0, 3),), 1),
        ("floor cut once through the middle", ((0, 4),), 2),
        ("J on two neighbours", ((0, 1),), 1),
    ):
        bowl = start_bowl()
        merge_and_turn()
        cut(BOWL, *pairs)
        finish(bowl)
        bad(what, {"no_ngons": ngons(count)})

    # F makes an edge that lies on the floor and cuts nothing.
    bowl = start_bowl()
    merge_and_turn()
    press("VERT")
    floor = ring_of(BOWL, -1)
    click("VERT", floor[0])
    click("VERT", floor[3], shift=True)

    def fill():
        bpy.ops.mesh.edge_face_add()

    undo(fill)
    fill()
    finish(bowl)
    bad("F pressed instead of J", {"no_ngons": ngons(1), "no_loose_parts": LOOSE})
    click_object(bowl)
    tab()
    select_all()
    bpy.ops.mesh.delete_loose()
    cut(BOWL, *BOWL_CUTS)
    leave(bowl)
    good("  then the hints: Delete Loose, and the two cuts with J")

    # Merged too far.
    for distance, details in (
        (0.13, {"corners_in_place": MOVED, "faces_outward": None, "no_ngons": ngons(1)}),
        (0.2, {"corners_in_place": MOVED, "faces_outward": None, "no_ngons": ngons(1), "no_holes": None}),
    ):
        bowl = start_bowl()
        select_all()
        by_distance(threshold=distance)
        finish(bowl)
        results = common.run_checks(bpy.context, lesson)
        failed = {result["rule"]: result["detail"] for result in results if not result["ok"]}
        if failed.get("corners_in_place") != MOVED:
            common.fail(f"merged by {distance}: {failed}")
        proofs.append(f"merged by {distance}: fails {failed}")
    mesh_rules = ("corners_in_place", "no_doubled_vertices", "faces_outward", "no_ngons", "no_holes", "no_loose_parts")
    for what, merge in (
        ("merged by 1", lambda: by_distance(threshold=1.0)),
        ("merged At Center", lambda: bpy.ops.mesh.merge(type="CENTER")),
    ):
        bowl = start_bowl()
        select_all()
        merge()
        finish(bowl)
        bad(what, {"scale_applied": NO_FACES, **dict.fromkeys(mesh_rules, NO_FACES)})

    # Deleted instead of turned.
    def inward_faces():
        for ring, corner in BOWL["inward"]:
            low, high = ring_of(BOWL, ring), ring_of(BOWL, ring + 1)
            after = (corner + 1) % 8
            yield (low[corner] + low[after] + high[corner] + high[after]) / 4

    bowl = start_bowl()
    select_all()
    by_distance()
    select_none()
    for middle in inward_faces():
        click("FACE", middle, shift=True)
    bpy.ops.mesh.delete(type="FACE")
    cut(BOWL, *BOWL_CUTS)
    finish(bowl)
    bad("the red faces deleted", {"no_holes": HOLE})

    # The test of step 8 on the bowl, kept instead of taken back. The merge then finds nothing to join.
    bowl = start_bowl()
    for item in edit_mesh().faces:
        item.select_set(item.calc_center_median().z > 0.26 and len(item.verts) == 8)
    bpy.ops.mesh.select_linked()
    lift()
    merge_and_turn()
    places = [place + Vector((0, 0, LIFT)) for place in ring_of(BOWL, -1)]
    press("VERT")
    for pair in BOWL_CUTS:
        click("VERT", places[pair[0]])
        click("VERT", places[pair[1]], shift=True)
        join()
    finish(bowl)
    bad("the loose inside of the bowl lifted and left there", {"corners_in_place": MOVED, "no_holes": HOLE})

    # Tools cancelled after they had already changed the mesh, on a bowl that was right.
    nowhere = {"value": (0, 0, 0)}

    def again(what, slip, details, *repaired):
        """Slip on a repaired bowl. Each of `repaired` is a repair and what still fails after it."""
        bowl = mend_bowl()
        tab()
        slip()
        leave(bowl)
        bad(what, details)
        for name, repair, left in repaired:
            tab()
            select_all()
            repair()
            leave(bowl)
            if left:
                bad(f"  then {name}", left)
            else:
                good(f"  then {name}")

    def all_extruded():
        select_all()
        bpy.ops.mesh.extrude_region_move(TRANSFORM_OT_translate=nowhere)

    def corner_extruded(up=0.0):
        press("VERT")
        click("VERT", floor[0])
        bpy.ops.mesh.extrude_region_move(TRANSFORM_OT_translate={"value": (0, 0, up)})

    def floor_extruded():
        press("FACE")
        click("FACE", sum((floor[n] for n in (0, 1, 2, 3)), Vector()) / 4)
        bpy.ops.mesh.extrude_region_move(TRANSFORM_OT_translate=nowhere)

    def all_duplicated():
        select_all()
        bpy.ops.mesh.duplicate_move()

    by_menu = ("By Distance", by_distance)
    twice = {"no_doubled_vertices": DOUBLES, "no_holes": CROWDED}
    again("everything extruded and cancelled", all_extruded, twice,
          (*by_menu, {"faces_outward": ALL_INWARD}), ("Shift + N", outside, None))
    again("everything duplicated and cancelled", all_duplicated, twice, (*by_menu, None))
    again("a floor face extruded and cancelled", floor_extruded, {"no_doubled_vertices": DOUBLES}, (*by_menu, None))
    again("a corner extruded and cancelled", corner_extruded,
          {"no_doubled_vertices": DOUBLES, "no_loose_parts": LOOSE}, (*by_menu, None))
    again("a corner extruded upwards", lambda: corner_extruded(0.3), {"no_loose_parts": LOOSE},
          ("Delete Loose", bpy.ops.mesh.delete_loose, None))

    def inner_floor():
        bm = edit_mesh()
        places = ring_of(BOWL, 1)
        rim = [min(bm.verts, key=lambda v: (v.co - place).length) for place in places]
        for part in BOWL["under"]:
            bm.faces.new([rim[n] for n in part])
        bmesh.update_edit_mesh(bpy.context.edit_object.data)

    bowl = mend_bowl()
    tab()
    inner_floor()
    leave(bowl)
    bad("a face made inside the bowl", {"no_holes": CROWDED})

    bowl = mend_bowl()
    bowl.scale = (1.5, 1, 1)
    bpy.context.view_layer.update()
    bad("bowl stretched in Object Mode",
        {"scale_applied": "Scale is (1.500, 1.000, 1.000). Apply it with Ctrl + A > Scale"})
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    bpy.context.view_layer.update()
    good("  then Object > Apply > Scale")

    # Something else in the bowl's place, or a bowl that lost its shape.
    def primitive(what, add):
        new_scene()
        for obj in list(bpy.data.objects):
            bpy.data.objects.remove(obj)
        add()
        rename("Bowl")
        bad(what, {"corners_in_place": MOVED})

    primitive("a UV sphere named Bowl", bpy.ops.mesh.primitive_uv_sphere_add)
    primitive("an ico sphere named Bowl", bpy.ops.mesh.primitive_ico_sphere_add)
    primitive("a torus named Bowl", bpy.ops.mesh.primitive_torus_add)
    primitive(
        "a cylinder with caps of triangles named Bowl",
        lambda: bpy.ops.mesh.primitive_cylinder_add(vertices=20, end_fill_type="TRIFAN"),
    )

    bowl = start_bowl()
    select_all()
    bpy.ops.mesh.delete(type="VERT")
    bpy.ops.mesh.primitive_uv_sphere_add()
    finish(bowl)
    bad("the bowl's mesh deleted in Edit Mode and a UV sphere added", {"corners_in_place": MOVED})

    for distance in (0.01, 0.2):
        bowl = mend_bowl()
        tab()
        press("VERT")
        click("VERT", ring_of(BOWL, 2)[0])
        bpy.ops.transform.translate(value=(distance, 0, 0))
        leave(bowl)
        bad(f"a corner of the rim moved by {distance}", {"corners_in_place": MOVED})

    # The loose inside deleted, the hole closed with F and cut with J: closed and clean, but not the bowl.
    bowl = start_bowl()
    for face in edit_mesh().faces:
        face.select_set(len(face.verts) == 8)
    bpy.ops.mesh.select_linked()
    bpy.ops.mesh.delete(type="VERT")
    press("EDGE")
    bpy.ops.mesh.select_non_manifold()
    bpy.ops.mesh.edge_face_add()
    press("VERT")
    inner_rim = ring_of(BOWL, 3)
    for one, other in BOWL_CUTS:
        click("VERT", inner_rim[one])
        click("VERT", inner_rim[other], shift=True)
        join()
    select_all()
    outside()
    finish(bowl)
    bad("the loose inside deleted and the hole closed with F", {"corners_in_place": MOVED})

    stand = follow(28)
    bowl = next(obj for obj in bpy.data.objects if obj.name == BOWL["name"])
    click_object(bowl)
    tab()
    merge_and_turn()
    cut(BOWL, *BOWL_CUTS)
    tab()
    stand.select_set(True)
    bpy.ops.object.join()
    rename("Bowl")
    bad("the repaired stand joined to the repaired bowl with Ctrl + J", {"corners_in_place": MOVED})

    # Ways that add corners and keep every old one.
    bowl = start_bowl()
    merge_and_turn()
    select_none()
    many_sided()
    bpy.ops.mesh.delete(type="ONLY_FACE")
    press("EDGE")
    bpy.ops.mesh.select_non_manifold()
    bpy.ops.mesh.fill_grid()
    select_all()
    outside()
    finish(bowl)
    good("floor deleted and filled with Grid Fill")
    bowl = mend_bowl()
    tab()
    select_all()
    bpy.ops.mesh.quads_convert_to_tris()
    leave(bowl)
    good("everything cut into triangles")

    # Copying the steps must not be enough to pass the exercise.
    follow(28)
    rename("Bowl")
    bad("the repaired stand renamed Bowl", {"corners_in_place": MOVED})
    return proofs


def time_checks(lesson):
    """How long the checks take on a bowl with many faces. Returns a summary line."""
    bowl = mend_bowl()
    bm = bmesh.new()
    bm.from_mesh(bowl.data)
    # About 10,000 faces. The limit leaves room for a slow or busy computer.
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=15, use_grid_fill=True)
    bm.to_mesh(bowl.data)
    bm.free()
    bpy.context.view_layer.update()
    faces = len(bowl.data.polygons)
    start = time.perf_counter()
    common.assert_checks(lesson, expect_failed=[])
    seconds = time.perf_counter() - start
    print(f"\nThe checks took {seconds:.2f} s on {faces} faces")
    if seconds > 3:
        common.fail(f"the checks took {seconds:.2f} s on {faces} faces")
    return f"the checks on a bowl cut into {faces} faces take less than 3 seconds"


def check_hotspots(lesson):
    """Returns how many hotspots each shape in the steps and the goal has."""
    shown = common.lesson_models(lesson)
    unknown = {*shown, lesson["exerciseModel"]} - MODELS.keys()
    if unknown:
        common.fail(f"the lesson names shapes that are not built: {', '.join(sorted(unknown))}")
    return {
        model: common.assert_hotspots_on_surface(lesson, model, leave(MODELS[model]()), max_distance=0.001)
        for model in sorted(shown)
    }


def main():
    lesson = common.load_lesson(LESSON_ID)
    starter = ASSETS / lesson["starter"]
    old_starter = starter.read_bytes() if starter.exists() else None
    # Old exports would hide a file this script no longer writes.
    for old in ASSETS.glob("*"):
        old.unlink()

    common.save_starter(starter, list(new_scene()))
    kept_starter = common.keep_if_same(starter, old_starter)
    build_file = ASSETS / "build.json"
    proofs = [
        *export_shapes(build_file),
        prove_steps(lesson),
        *prove_facts(),
        *prove_checks(lesson, starter),
        time_checks(lesson),
        facts.opens_with_starter(lesson),
    ]
    on_surface = check_hotspots(lesson)

    print(f"\nLesson {LESSON_ID}")
    for proof in proofs:
        print(f"  {proof}")
    for model, count in on_surface.items():
        print(f"  hotspots on the surface of {model}: {count}")
    print(f"  {'kept' if kept_starter else 'wrote'} {starter.name}: {starter.stat().st_size} bytes")
    print(f"  wrote {build_file.name}: {build_file.stat().st_size} bytes")


if __name__ == "__main__":
    main()
