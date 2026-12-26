"""Builds the fence and the column of lesson 2-08, proves its checks work and exports its shapes.

The steps build the fence out of one section. The exercise asks for a column out of one
drum, so the fence must fail it. The copies are made by Blender's own Array modifier, and
every step is done with the operator that the lesson's key or menu starts.

Blender 5.2 has two Array modifiers. Add Modifier > Generate > Array adds a node group
that Blender brings along, and Array (Legacy) is the older one. The lesson teaches the
first. Without a window Blender does not load its asset library, so the script hands the
menu's operator the same node group from the same file.

Run it with `node scripts/run-blender.mjs solutions/2-08-array.py`.
"""

import importlib.util
import inspect
import json
import sys
import tempfile
import time
from math import cos, pi, sin
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))

import common  # noqa: E402
import facts  # noqa: E402
from replay import choose, from_starter  # noqa: E402

LESSON_ID = "2-08-array"
ASSETS = common.repo_root() / "lessons" / "assets" / LESSON_ID
MAX_BUILD_BYTES = 60_000

# The section of the fence: open where x is 0 and where x is LENGTH, cut twice across.
LENGTH, HALF_DEPTH, BASE = 0.5, 0.1, 0.2
CUTS = (0.15, 0.35)
POST = 0.5
SECTIONS = 5
# The drum of the column: rings of six corners, each as its radius and height. Open at both ends.
DRUM_AT = Vector((1.25, 0.8, 0.0))
SIDES = 6
RINGS = ((0.2, 0.0), (0.25, 0.06), (0.25, 0.14), (0.2, 0.2), (0.2, 0.5))
DRUM_HEIGHT = RINGS[-1][1]
DRUMS = 4
X, Z = 0, 2
EPS = 1e-6

# Linear RGBA.
WOOD = (0.35, 0.2, 0.1, 1.0)
STONE = (0.5, 0.48, 0.45, 1.0)

NAME = "Column"
ARRAY_FILE = "nodes/geometry_nodes_essentials.blend"
NO_ARRAY = f'"{NAME}" has no Array modifier'
NOTHING_TO_MEASURE = f'"{NAME}" has no Array modifier, so there are no copies to measure'
NOT_THE_DRUM = "Some corners of the model are missing or not in their place"
INNER = f'Faces of "{NAME}" are hidden inside it, where one copy meets the next'


def count_is(found):
    return f"Count is {found} in the Array modifier, needs {DRUMS}"


def pieces(found):
    return f'"{NAME}" is {found} separate pieces, needs 1'


def along(found):
    return f'The copies of "{NAME}" follow each other along {found}, needs Z only'


def gaps(length):
    return f'There are gaps of {length} between the copies of "{NAME}"'


def overlaps(length):
    return f'Each copy of "{NAME}" overlaps the one before it by {length}'


def expect(what, found, wanted):
    if found != wanted:
        common.fail(f"{what}: found {found}, expected {wanted}")
    return f"{what}: {found}"


def in_viewport():
    """The modifier, extrude and delete operators need a 3D viewport to run in, also without a window."""
    window = bpy.context.window_manager.windows[0]
    area = next(area for area in window.screen.areas if area.type == "VIEW_3D")
    region = next(region for region in area.regions if region.type == "WINDOW")
    return bpy.context.temp_override(window=window, area=area, region=region)


def new_object(name, bm, color, location=(0, 0, 0)):
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    material = bpy.data.materials.new(name)
    shader = material.node_tree.nodes["Principled BSDF"]
    shader.inputs["Base Color"].default_value = color
    shader.inputs["Roughness"].default_value = 0.7
    material.diffuse_color = color  # the colour Solid shading shows
    mesh.materials.append(material)
    obj = bpy.data.objects.new(name, mesh)
    obj.location = location
    bpy.context.scene.collection.objects.link(obj)
    return obj


def section_mesh():
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for vert in bm.verts:
        x, y, z = vert.co
        vert.co = ((x + 0.5) * LENGTH, y * 2 * HALF_DEPTH, (z + 0.5) * BASE)
    for cut in CUTS:
        everything = [*bm.verts, *bm.edges, *bm.faces]
        bmesh.ops.bisect_plane(bm, geom=everything, plane_co=(cut, 0, 0), plane_no=(1, 0, 0))
    bm.normal_update()
    ends = [face for face in bm.faces if abs(face.normal.x) > 0.99]
    bmesh.ops.delete(bm, geom=ends, context="FACES")
    return bm


def drum_mesh(closed=False):
    bm = bmesh.new()
    rings = [
        [bm.verts.new((radius * cos(pi * side / 3), radius * sin(pi * side / 3), z)) for side in range(SIDES)]
        for radius, z in RINGS
    ]
    for low, high in zip(rings, rings[1:]):
        for side in range(SIDES):
            after = (side + 1) % SIDES
            bm.faces.new((low[side], low[after], high[after], high[side]))
    if closed:
        bm.faces.new(reversed(rings[0]))
        bm.faces.new(rings[-1])
    return bm


def select_only(obj):
    """A click on the object in Object Mode."""
    for other in bpy.context.view_layer.objects:
        other.select_set(other == obj)
    bpy.context.view_layer.objects.active = obj
    bpy.context.view_layer.update()


def build_start():
    """A new scene as Load starter file leaves it: the section and the drum, both selected."""
    common.reset_scene()
    section = new_object("Section", section_mesh(), WOOD)
    drum = new_object("Drum", drum_mesh(), STONE, DRUM_AT)
    for obj in (section, drum):
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
    bpy.context.view_layer.update()
    return section, drum


def delete_object(obj):
    """A click on the object, then Delete."""
    select_only(obj)
    with in_viewport():
        bpy.ops.object.delete(use_global=False, confirm=False)
    bpy.context.view_layer.update()


def build_section():
    """Steps 1 to 4: the drum is deleted and the section is clicked."""
    section, drum = build_start()
    delete_object(drum)
    select_only(section)
    return section


def build_drum(closed=False):
    """What Your turn starts with: the section is deleted and the drum is clicked."""
    section, drum = build_start()
    delete_object(section)
    if closed:
        bm = drum_mesh(closed=True)
        bm.to_mesh(drum.data)
        bm.free()
    select_only(drum)
    return drum


def array_group():
    """Blender's own Array, linked from the file of node groups that it brings along."""
    path = Path(bpy.utils.system_resource("DATAFILES")) / "assets" / ARRAY_FILE
    with bpy.data.libraries.load(str(path), link=True) as (_source, target):
        target.node_groups = ["Array"]
    return target.node_groups[0]


def add_array(obj, **fields):
    """Add Modifier > Generate > Array, with the operator of that menu entry, then the fields."""
    before = len(obj.modifiers)
    with in_viewport():
        result = bpy.ops.object.modifier_add_node_group(session_uid=array_group().session_uid)
    if result != {"FINISHED"} or len(obj.modifiers) != before + 1:
        common.fail(f"Add Modifier > Generate > Array gave {result} and {len(obj.modifiers) - before} modifiers")
    return set_fields(obj, **fields)


def field(modifier, label):
    """The field of the Array panel with this name."""
    socket = next(
        item
        for item in modifier.node_group.interface.items_tree
        if item.item_type == "SOCKET" and item.in_out == "INPUT" and item.name == label
    )
    return getattr(modifier.properties.inputs, socket.identifier)


def value_of(modifier, label):
    value = field(modifier, label).value
    return value if isinstance(value, (bool, int, float, str)) else tuple(round(part, 4) for part in value)


def set_fields(obj, modifier=-1, **fields):
    """Type numbers into the Array panel, or click its buttons. A _ in a name stands for a space."""
    array = obj.modifiers[modifier]
    for label, value in fields.items():
        field(array, label.replace("_", " ")).value = value
    obj.update_tag()
    bpy.context.view_layer.update()
    return array


def apply_array(obj, name="Array"):
    """Ctrl + A with the mouse over the modifier's panel, in Object Mode."""
    with in_viewport():
        bpy.ops.object.modifier_apply(modifier=name, report=True)
    bpy.context.view_layer.update()


def post_top(face):
    """The square face in the middle of the top of the section, or the top of the post."""
    center = face.calc_center_median()
    return face.normal.z > 0.99 and CUTS[0] < center.x < CUTS[1]


def select_faces(obj, pick):
    """3, then a click on each face that `pick` chooses. Leaves the object in Edit Mode."""
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_mode(type="FACE")
    bpy.ops.mesh.select_all(action="DESELECT")
    bm = bmesh.from_edit_mesh(obj.data)
    bm.normal_update()
    faces = [face for face in bm.faces if pick(face)]
    if not faces:
        common.fail(f"{obj.name} has no face to select")
    for face in faces:
        face.select_set(True)
    bmesh.update_edit_mesh(obj.data)
    return len(faces)


def extrude(obj, pick, length, leave=True):
    """3, click the faces, E, the length and Enter. E moves the new faces along their normal."""
    with in_viewport():
        select_faces(obj, pick)
        bpy.ops.mesh.extrude_region_move(
            TRANSFORM_OT_translate={
                "value": (0, 0, length),
                "orient_type": "NORMAL",
                "constraint_axis": (False, False, True),
            }
        )
        if leave:
            bpy.ops.object.mode_set(mode="OBJECT")
    bpy.context.view_layer.update()


def build_three():
    """Step 7: the modifier as it is when new."""
    section = build_section()
    add_array(section)
    return section


def build_apart():
    section = build_three()
    set_fields(section, Offset=(1.5, 0, 0))
    return section


def build_metres():
    section = build_apart()
    set_fields(section, Offset_Method="Offset")
    return section


def build_touching():
    section = build_metres()
    set_fields(section, Translation=(LENGTH, 0, 0))
    return section


def build_five():
    section = build_touching()
    set_fields(section, Count=SECTIONS)
    return section


def build_posts():
    section = build_five()
    extrude(section, post_top, POST)
    return section


def build_merged():
    section = build_posts()
    set_fields(section, Merge=True)
    return section


def build_applied():
    section = build_merged()
    apply_array(section)
    return section


def build_fence():
    """The fence as the steps leave it: applied, with its two ends closed."""
    fence = build_applied()
    with in_viewport():
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.mesh.fill_holes()
        bpy.ops.object.mode_set(mode="OBJECT")
    fence.name = "Fence"
    bpy.context.view_layer.update()
    return fence


def build_column(closed=False, **fields):
    """The column of the exercise, made the way the last hint says, unless `fields` say otherwise."""
    drum = build_drum(closed)
    add_array(drum, **{"Count": DRUMS, "Offset": (0, 0, 1), "Merge": True, **fields})
    drum.name = NAME
    return drum


def shown_mesh(obj):
    """A mesh of the object as its modifiers make it, in the world, which is what the viewport shows."""
    mesh = bpy.data.meshes.new_from_object(obj.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    mesh.transform(obj.matrix_world)
    return mesh


# The lesson's shapes, as Blender builds them. The export and the hotspots are checked against these.
MODELS = {
    "section": build_section,
    "three": build_three,
    "apart": build_apart,
    "metres": build_metres,
    "five": build_five,
    "posts": build_merged,
    "applied": build_applied,
    "fence": build_fence,
    "column": build_column,
}
# How many sections a shape shows, how far each is from the one before, and what else it has.
LOOKS = {
    "start": (1, LENGTH, ("drum",)),
    "section": (1, LENGTH, ()),
    "three": (3, LENGTH, ()),
    "apart": (3, 1.5 * LENGTH, ()),
    "metres": (3, 1.0, ()),
    "five": (SECTIONS, LENGTH, ()),
    "posts": (SECTIONS, LENGTH, ("post",)),
    "applied": (SECTIONS, LENGTH, ("post",)),
    "fence": (SECTIONS, LENGTH, ("post", "ends")),
    "column": (0, LENGTH, ()),
}
FENCE_GROUPS = ("body", "post_top", "post_sides")
OBJECTS = {"section": [*FENCE_GROUPS, "copies", "ends"], "drum": ["drum_body", "drum_copies"]}


def place(shape, point):
    """Where a point of the mesh lies in a shape. `point` says what it belongs to and where it is when all is built.

    A part that a shape lacks is folded onto a line or a point, so its faces have no area:
    a copy onto the middle of the end it grows out of, a post into the top of its section,
    an end face onto the bottom edge, and the whole fence or the whole column onto one point.
    """
    kind, number, (x, y, z) = point
    count, step, has = LOOKS[shape]
    if kind == "drum":
        if shape == "column":
            return DRUM_AT.x + x, DRUM_AT.y + y, z + number * DRUM_HEIGHT
        if "drum" in has and number == 0:
            return DRUM_AT.x + x, DRUM_AT.y + y, z
        # The copies of the drum are folded onto the middle of its top.
        return (DRUM_AT.x, DRUM_AT.y, DRUM_HEIGHT) if "drum" in has else tuple(DRUM_AT)
    if count == 0:
        return 0.0, 0.0, 0.0
    end = LENGTH + (count - 1) * step
    if kind == "end":
        if "ends" in has:
            return end * number, y, z
        return (0.0, y, 0.0) if number == 0 else (end, 0.0, 0.0)
    if "post" not in has:
        z = min(z, BASE)
    if number >= count:
        return end, 0.0, z
    return x + number * step, y, z


def build_shapes():
    """One mesh with every part of the lesson, the shapes on its vertices, its groups, and what the modifier makes.

    It holds the section with its post as Blender builds it, four more of it that are the
    copies, the two faces that close the fence, and four drums. Every copy has its own
    points, also where it touches its neighbour, so that it can be folded away.

    The copies are the modifier's work in every shape whose object has the modifier.
    """
    by_modifier = {}
    for name, build_model in MODELS.items():
        if len(build_model().modifiers) > 0:
            by_modifier[name] = ["drum_copies" if name == "column" else "copies"]

    def sorted_mesh(mesh):
        """The points and faces of a mesh in an order that does not depend on how Blender keeps them."""
        weights = Vector((1000, 30, 1))
        order = sorted(range(len(mesh.vertices)), key=lambda index: round(mesh.vertices[index].co.dot(weights), 4))
        number = {old: new for new, old in enumerate(order)}
        faces = sorted(mesh.polygons, key=lambda face: round(face.center.dot(weights), 4))
        keys = [round(mesh.vertices[index].co.dot(weights), 4) for index in order]
        centers = [round(face.center.dot(weights), 4) for face in faces]
        if len(set(keys)) != len(keys) or len(set(centers)) != len(centers):
            common.fail(f"two points or faces of {mesh.name} would sort to the same place")
        return (
            [tuple(mesh.vertices[index].co) for index in order],
            [([number[index] for index in face.vertices], face.normal.copy(), face.center.copy()) for face in faces],
        )

    points, faces, groups = [], [], {name: [] for name in (*FENCE_GROUPS, "copies", "ends", *OBJECTS["drum"])}

    def add(kind, copies, mesh, group_of):
        places, mesh_faces = sorted_mesh(mesh)
        for number in range(copies):
            first = len(points)
            points.extend((kind, number, at) for at in places)
            for corners, normal, center in mesh_faces:
                groups[group_of(number, normal, center)].append(len(faces))
                faces.append([first + corner for corner in corners])

    def fence_group(number, normal, center):
        if number > 0:
            return "copies"
        if center.z > BASE + EPS:
            return "post_top" if normal.z > 0.99 else "post_sides"
        return "body"

    add("section", SECTIONS, build_posts().data, fence_group)
    # The two faces of Fill Holes, each with its own points. The left one looks along -X.
    for number, order in ((0, (0, 3, 2, 1)), (1, (0, 1, 2, 3))):
        first = len(points)
        corners = ((-HALF_DEPTH, 0.0), (HALF_DEPTH, 0.0), (HALF_DEPTH, BASE), (-HALF_DEPTH, BASE))
        points.extend(("end", number, (0.0, y, z)) for y, z in corners)
        groups["ends"].append(len(faces))
        faces.append([first + corner for corner in order])
    add("drum", DRUMS, build_drum().data, lambda number, _normal, _center: "drum_body" if number == 0 else "drum_copies")

    mesh = bpy.data.meshes.new("Shapes")
    # Any place will do here: the shapes say where each point is.
    mesh.from_pydata([(index, 0, 0) for index in range(len(points))], [], faces)
    mesh.update()
    shapes = {name: [place(name, point) for point in points] for name in LOOKS}
    return mesh, shapes, groups, None, None, by_modifier


def drawn_places(build, names, shape):
    """The corners of every face in the groups that has an area in the shape."""
    return common._drawn_faces(build, shape, [face for name in names for face in build["groups"][name]])


def assert_faces_selected(build, names, shape, mesh, what):
    """The faces of the groups that the shape draws must be exactly the selected faces of `mesh`."""
    selected = {
        common._face_corners(mesh.vertices[index].co for index in face.vertices)
        for face in mesh.polygons
        if face.select
    }
    drawn = drawn_places(build, names, shape)
    if drawn != selected:
        common.fail(
            f"{what}: the groups are not what is selected on {shape}\n"
            f"  only in the groups: {sorted(drawn - selected)}\n"
            f"  only selected in Blender: {sorted(selected - drawn)}"
        )
    return f"{what}: {len(drawn)} faces, the same as in the picture"


def step_of(lesson, number):
    return next(step for step in lesson["steps"] if step["id"] == number)


def prove_groups(build, lesson):
    """What the lesson shows as selected is what Blender selects. Returns summary lines."""
    proofs = []
    names = {"section": "Section", "drum": "Drum"}
    section, drum = build_start()
    proofs.append(common.assert_objects_selected(step_of(lesson, "s2"), names, "step 2"))
    delete_object(drum)
    proofs.append(common.assert_objects_selected(step_of(lesson, "s3"), names, "step 3"))
    select_only(section)
    for step in lesson["steps"][3:]:
        if step["mode"] == "object":
            proofs.append(common.assert_objects_selected(step, names, f"step {step['id']}"))
    section = build_five()
    with in_viewport():
        select_faces(section, post_top)
        bpy.ops.object.mode_set(mode="OBJECT")
    count = common.assert_group_selected(build, "post_top", "five", section.data)
    proofs.append(f"group post_top is the click on five: {count} face")
    expect("step 16 selects", step_of(lesson, "s16")["select"], ["post_top"])

    section = build_five()
    extrude(section, post_top, POST)
    count = common.assert_group_selected(build, "post_top", "posts", section.data)
    proofs.append(f"group post_top is still selected after E on posts: {count} face")
    expect("step 17 selects", step_of(lesson, "s17")["select"], ["post_top"])

    fence = build_applied()
    with in_viewport():
        bpy.ops.object.mode_set(mode="EDIT")
        expect("the select mode after Apply and Tab", tuple(bpy.context.tool_settings.mesh_select_mode), (False, False, True))
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.object.mode_set(mode="OBJECT")
    selected = step_of(lesson, "s21")["select"]
    proofs.append(assert_faces_selected(build, selected, "applied", fence.data, "A after Apply selects"))
    with in_viewport():
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.fill_holes()
        bpy.ops.object.mode_set(mode="OBJECT")
    selected = step_of(lesson, "s22")["select"]
    proofs.append(assert_faces_selected(build, selected, "fence", fence.data, "after Fill Holes is selected"))
    return proofs


def export_shapes(path, lesson):
    """Write build.json and prove that its shapes are what Blender builds. Returns summary lines."""
    common.export_build(path, *build_shapes(), objects=OBJECTS)
    written = path.read_bytes()
    with tempfile.TemporaryDirectory() as folder:
        again = Path(folder) / path.name
        common.export_build(again, *build_shapes(), objects=OBJECTS)
        if again.read_bytes() != written:
            common.fail(f"{path.name} differs between two exports of the same model")
    if len(written) > MAX_BUILD_BYTES:
        common.fail(f"{path.name} is {len(written)} bytes, the limit is {MAX_BUILD_BYTES}")

    build = json.loads(written)
    proofs = [
        f"shape {name} equals what Blender shows: "
        f"{common.assert_shape_matches(build, name, shown_mesh(build_model()))} faces"
        for name, build_model in MODELS.items()
    ]
    both = build_start()
    shown = [shown_mesh(obj) for obj in both]
    proofs.append(f"shape start equals both models of the starter: {assert_both_shown(build, shown)} faces")
    made = []
    for name, build_model in MODELS.items():
        obj = build_model()
        # The build is in the world's coordinates and the check in the object's own.
        moved = {**build, "shapes": {name: shifted(build["shapes"][name], -obj.location)}}
        made.append(f"{name} {common.assert_modifier_faces(moved, name, obj)}")
    sizes = ", ".join(f"{name} {len(faces)}" for name, faces in build["groups"].items())
    return [
        *proofs,
        f"faces that the modifier makes in each shape, as in Blender: {', '.join(made)}",
        *prove_groups(build, lesson),
        f"faces in each group: {sizes}",
        f"two exports of {path.name} are the same {len(written)} bytes",
    ]


def assert_both_shown(build, meshes):
    """The first shape must be the section and the drum, as they are in the scene."""
    joined = bpy.data.meshes.new("Both")
    points, faces = [], []
    for mesh in meshes:
        first = len(points)
        points.extend(tuple(vert.co) for vert in mesh.vertices)
        faces.extend([first + index for index in face.vertices] for face in mesh.polygons)
    joined.from_pydata(points, [], faces)
    joined.update()
    return common.assert_shape_matches(build, "start", joined)


def shifted(flat, offset):
    return [value + offset[index % 3] for index, value in enumerate(flat)]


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


def follow_hints(obj):
    """Do what the hints of the three array checks say, to the letter, in their order."""
    set_fields(obj, Count=DRUMS)
    set_fields(obj, Offset_Method="Relative")
    array = obj.modifiers[-1]
    for axis, number in ((0, 0), (1, 0), (2, 1)):
        offset = list(field(array, "Offset").value)
        offset[axis] = number
        set_fields(obj, Offset=offset)
    set_fields(obj, Merge=True)


def did(message):
    """Remember this state, as Blender does after everything the learner does."""
    bpy.context.view_layer.update()
    bpy.ops.ed.undo_push(message=message)


def undo_until(what, reached, limit=30):
    """Ctrl + Z until `reached` is true for the object. Returns the object and how many times it took."""
    for count in range(limit):
        obj = bpy.context.view_layer.objects.active
        if obj is not None and reached(obj):
            return obj, count
        bpy.ops.ed.undo()
        bpy.context.view_layer.update()
    common.fail(f"{what}: {limit} times Ctrl + Z does not get there")


def prove_checks(lesson):
    """The column passes, and each wrong model fails. Returns one summary line for each proof."""
    build_column()
    proofs = [passes(lesson, "column made as the last hint says")]
    places = [tuple(round(value, 4) + 0.0 for value in vert.co) for vert in build_drum().data.vertices]
    wanted = next(check["places"] for check in lesson["checks"] if check["rule"] == "corners_in_place")
    expect("the corners in the lesson are those of the drum", sorted(map(tuple, wanted)), sorted(places))

    # Other right ways to make it.
    for what, fields in (
        ("column with the distance in metres: Offset, Translation Z 0.5 m", {"Offset_Method": "Offset", "Translation": (0, 0, DRUM_HEIGHT)}),
        ("column with Endpoint, Translation Z 1.5 m", {"Offset_Method": "Endpoint", "Translation": (0, 0, 3 * DRUM_HEIGHT)}),
        ("column that grows down, Offset Z -1", {"Offset": (0, 0, -1)}),
    ):
        build_column(**fields)
        proofs.append(passes(lesson, what))
    drum = build_drum()
    drum.name = NAME
    with in_viewport():
        bpy.ops.object.modifier_add(type="ARRAY")
    legacy = drum.modifiers[0]
    legacy.count, legacy.relative_offset_displace, legacy.use_merge_vertices = DRUMS, (0, 0, 1), True
    bpy.context.view_layer.update()
    proofs.append(passes(lesson, "column made with Array (Legacy)"))

    column = build_column()
    column.location, column.rotation_euler.z, column.scale = (3, -2, 1), 0.7, (2, 2, 1.5)
    bpy.context.view_layer.update()
    proofs.append(passes(lesson, "column moved, turned and resized in Object Mode"))
    with in_viewport():
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    proofs.append(passes(lesson, "the same with its scale applied"))
    build_column()
    with in_viewport():
        bpy.ops.object.mode_set(mode="EDIT")
        proofs.append(passes(lesson, "column checked in Edit Mode"))
        bpy.ops.object.mode_set(mode="OBJECT")
    # The section was not deleted.
    section, drum = build_start()
    select_only(drum)
    add_array(drum, Count=DRUMS, Offset=(0, 0, 1), Merge=True)
    drum.name = NAME
    proofs.append(passes(lesson, "column with the section still beside it"))
    column = build_column()
    column.modifiers[0].name = "Drums"
    proofs.append(passes(lesson, "column whose modifier has another name"))

    # No modifier, or no longer one.
    build_drum().name = NAME
    nothing = {"array_modifier": NO_ARRAY, "array_in_a_row": NOTHING_TO_MEASURE}
    proofs.append(only_failures(lesson, "the drum alone, renamed", nothing))
    apply_array(build_column())
    applied = {"corners_in_place": NOT_THE_DRUM, **nothing}
    proofs.append(only_failures(lesson, "column with the modifier applied", applied))
    column = build_column()
    apply_array(column)
    add_array(column, Count=DRUMS, Offset=(0, 0, 1), Merge=True)
    proofs.append(only_failures(lesson, "column applied, with a new array of 4 on top: 16 drums", {"corners_in_place": NOT_THE_DRUM}))

    # Copies made by hand with Shift + D, each moved up, then also joined with Ctrl + J.
    drum = build_drum()
    drum.name = NAME
    with in_viewport():
        for _ in range(DRUMS - 1):
            bpy.ops.object.duplicate_move(TRANSFORM_OT_translate={"value": (0, 0, DRUM_HEIGHT)})
    expect("objects after three times Shift + D", len(bpy.context.scene.objects), DRUMS)
    proofs.append(only_failures(lesson, "drums copied by hand with Shift + D", nothing))
    with in_viewport():
        for obj in bpy.context.scene.objects:
            obj.select_set(True)
        bpy.context.view_layer.objects.active = bpy.data.objects[NAME]
        bpy.ops.object.join()
    proofs.append(only_failures(lesson, "  the same joined into one object with Ctrl + J", {**applied, "array_one_piece": pieces(DRUMS)}))

    # Wrong numbers in the panel. Each is put right by doing what the hints say.
    for what, fields, details in (
        ("a new array, nothing changed: 3 drums side by side", {"Count": 3, "Offset": (1, 0, 0), "Merge": False}, {"array_modifier": count_is(3), "array_in_a_row": along("X"), "array_one_piece": pieces(3)}),
        ("Count 3", {"Count": 3}, {"array_modifier": count_is(3)}),
        ("Count 5, as in the steps", {"Count": 5}, {"array_modifier": count_is(5)}),
        ("the drums side by side along X", {"Offset": (1, 0, 0)}, {"array_in_a_row": along("X")}),
        ("Z set to 1 but X left at 1", {"Offset": (1, 0, 1)}, {"array_in_a_row": along("X and Z"), "array_one_piece": pieces(4)}),
        ("Offset Z 1.5: gaps", {"Offset": (0, 0, 1.5)}, {"array_in_a_row": gaps("0.25 m"), "array_one_piece": pieces(4)}),
        ("Offset Z 0.8: overlap", {"Offset": (0, 0, 0.8)}, {"array_in_a_row": overlaps("0.10 m"), "array_one_piece": pieces(4)}),
        ("Offset Z 0: all in one place", {"Offset": (0, 0, 0)}, {"array_in_a_row": f'All copies of "{NAME}" lie in the same place'}),
        ("Translation Z 1 m: gaps", {"Offset_Method": "Offset", "Translation": (0, 0, 1)}, {"array_in_a_row": gaps("0.50 m"), "array_one_piece": pieces(4)}),
        ("Translation left at X 1 m", {"Offset_Method": "Offset"}, {"array_in_a_row": along("X"), "array_one_piece": pieces(4)}),
        ("Merge off", {"Merge": False}, {"array_one_piece": pieces(4)}),
    ):
        column = build_column(**fields)
        proofs.append(only_failures(lesson, f"column with {what}", details))
        follow_hints(column)
        proofs.append(passes(lesson, "  fixed by doing what the hints say"))

    # Resized in Object Mode, then the height that is seen typed as the distance.
    column = build_column(Offset_Method="Offset", Translation=(0, 0, 1))
    column.scale = (1, 1, 2)
    bpy.context.view_layer.update()
    scaled = {"array_in_a_row": gaps("1.00 m"), "array_one_piece": pieces(4)}
    proofs.append(only_failures(lesson, "drum made 1 m high with S in Object Mode, Translation Z 1 m", scaled))
    follow_hints(column)
    proofs.append(passes(lesson, "  fixed by doing what the hints say"))
    column = build_column(Offset_Method="Offset", Translation=(0, 0, 1))
    column.scale = (1, 1, 2)
    with in_viewport():
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    proofs.append(passes(lesson, "  or fixed with Ctrl + A > Scale, as the common mistakes say"))

    # Settings whose message says what to click.
    for what, fields, detail, fixed in (
        (
            "the copies in a circle",
            {"Shape": "Circle"},
            "The first field of the Array panel says Circle, needs Line. "
            "Click that field and choose Line, so the copies stand in a straight line",
            {"Shape": "Line"},
        ),
        (
            "Rotation Z 20 degrees",
            {"Rotation": (0, 0, 0.349)},
            "Rotation is changed in the Array modifier, so every copy is turned. "
            "In its panel, set the three numbers of Rotation to 0 and those of Scale to 1",
            {"Rotation": (0, 0, 0), "Scale": (1, 1, 1)},
        ),
        (
            "Scale 0.9",
            {"Scale": (0.9, 0.9, 0.9)},
            "Scale is changed in the Array modifier, so every copy is resized. "
            "In its panel, set the three numbers of Rotation to 0 and those of Scale to 1",
            {"Rotation": (0, 0, 0), "Scale": (1, 1, 1)},
        ),
        (
            "Realize Instances off",
            {"Realize_Instances": False},
            "Realize Instances is off in the Array modifier, so the copies are not mesh. "
            "Tick Realize Instances in its panel",
            {"Realize_Instances": True},
        ),
    ):
        column = build_column(**fields)
        results = common.run_checks(bpy.context, lesson)
        found = next(result for result in results if result["rule"] == "array_modifier")
        if found["ok"] or found["detail"] != detail:
            common.fail(f"column with {what} says {found['detail']!r}, expected {detail!r}")
        set_fields(column, **fixed)
        proofs.append(f"column with {what}: fails array_modifier; " + passes(lesson, "fixed in the panel"))

    column = build_column()
    add_array(column)
    two = f'"{NAME}" has 2 Array modifiers, needs 1. Click the X in the top row of a panel you don\'t need'
    results = common.run_checks(bpy.context, lesson)
    expect("two Array modifiers", next(r["detail"] for r in results if r["rule"] == "array_modifier"), two)
    with in_viewport():
        bpy.ops.object.modifier_remove(modifier=column.modifiers[-1].name)
    proofs.append(passes(lesson, "column with two Array modifiers fails, and is fixed by removing one"))
    column = build_column()
    column.modifiers[0].show_viewport = False
    off = "The Array modifier is switched off in the viewport. Click the icon called Realtime in the top row of its panel"
    proofs.append(only_failures(lesson, "column with the modifier switched off in the viewport", {"array_modifier": off, "array_in_a_row": f'All copies of "{NAME}" lie in the same place'}))

    # A drum that is closed, and the fix of the hint: X > Faces on the top and on the underside.
    column = build_column(closed=True)
    proofs.append(only_failures(lesson, "column of drums that are closed at both ends", {"array_no_inner_faces": INNER}))
    with in_viewport():
        select_faces(column, lambda face: abs(face.normal.z) > 0.99)
        bpy.ops.mesh.delete(type="FACE")
        bpy.ops.object.mode_set(mode="OBJECT")
    proofs.append(passes(lesson, "  fixed by deleting the two faces with X > Faces"))

    # Other objects under the name.
    common.reset_scene()
    with in_viewport():
        bpy.ops.mesh.primitive_cylinder_add(vertices=6, radius=0.2, depth=DRUM_HEIGHT)
    cylinder = bpy.context.view_layer.objects.active
    cylinder.name = NAME
    add_array(cylinder, Count=DRUMS, Offset=(0, 0, 1), Merge=True)
    proofs.append(only_failures(lesson, "a cylinder from the Add menu with the right array", {"corners_in_place": NOT_THE_DRUM, "array_no_inner_faces": INNER}))

    # Copying the steps must not be enough to pass the exercise, with or without the last ones.
    build_fence().name = NAME
    proofs.append(only_failures(lesson, "finished fence renamed Column", applied))
    build_merged().name = NAME
    steps = {"corners_in_place": NOT_THE_DRUM, "array_modifier": count_is(SECTIONS), "array_in_a_row": along("X")}
    proofs.append(only_failures(lesson, "fence renamed Column, modifier on", steps))
    # The steps done again on the drum: Count 5, Offset, Translation X 0.5 m, Merge.
    drum = build_column(Count=SECTIONS, Offset_Method="Offset", Translation=(LENGTH, 0, 0))
    again = {"array_modifier": count_is(SECTIONS), "array_in_a_row": along("X")}
    proofs.append(only_failures(lesson, "the steps done again on the drum", again))

    build_column().name = "Drum"
    results = common.assert_checks(lesson, expect_failed=[check["rule"] for check in lesson["checks"]])
    proofs.append(f"column still named Drum: {results[0]['detail']}")
    return proofs


def prove_fixes(lesson):
    """The fixes that start with Ctrl + Z, done with Blender's own undo. Returns summary lines."""
    proofs = []
    drum = build_drum()
    did("Load starter file")
    add_array(drum)
    did("Add Modifier")
    for fields in ({"Count": DRUMS}, {"Offset": (0, 0, 0)}, {"Offset": (0, 0, 1)}, {"Merge": True}):
        set_fields(drum, **fields)
        did("Panel")
    drum.name = NAME
    did("Rename")
    proofs.append(passes(lesson, "column built with an undo step after each action"))
    apply_array(drum)
    did("Apply")
    common.assert_checks(lesson, expect_failed=["corners_in_place", "array_modifier", "array_in_a_row"])
    _obj, count = undo_until("the Array panel", lambda obj: len(obj.modifiers) == 1)
    proofs.append(passes(lesson, f"  applied, then {count} time Ctrl + Z brings the panel back"))

    # An older column keeps the name.
    column = build_column()
    old = bpy.data.objects.new("Old", column.data.copy())
    bpy.context.scene.collection.objects.link(old)
    column.name = "New"
    old.name = NAME
    column.name = NAME
    proofs.append(expect("a second column is called", column.name, f"{NAME}.001"))
    common.assert_checks(lesson, expect_failed=["array_modifier", "array_in_a_row"])
    delete_object(bpy.data.objects[NAME])
    column.name = NAME
    proofs.append(passes(lesson, "  an old column without a modifier fails, fixed by deleting it and renaming the new one"))
    return proofs


def levels(mesh, axis):
    return sorted({round(vert.co[axis], 3) + 0.0 for vert in mesh.vertices})


def counts(mesh):
    """Points, faces, edges with a face on one side only, and edges with more than two faces."""
    bm = bmesh.new()
    bm.from_mesh(mesh)
    found = (
        len(bm.verts),
        len(bm.faces),
        sum(len(edge.link_faces) == 1 for edge in bm.edges),
        sum(len(edge.link_faces) > 2 for edge in bm.edges),
    )
    bm.free()
    return found


# The keys the lesson names: the keymap, the key with what is held, and what it must start.
KEYS = (
    ("3D View Generic", "N", "wm.context_toggle", {"data_path": "space_data.show_region_ui"}),
    ("Object Mode", "DEL", "object.delete", {"use_global": False, "confirm": False}),
    ("3D View", "NUMPAD_PERIOD", "view3d.view_selected", {}),
    ("Object Non-modal", "TAB", "object.mode_set", {"mode": "EDIT", "toggle": True}),
    ("Mesh", "THREE", "mesh.select_mode", {"type": "FACE"}),
    ("Mesh", "E", "view3d.edit_mesh_extrude_move_normal", {}),
    ("Mesh", "A", "mesh.select_all", {"action": "SELECT"}),
    ("Mesh", "X", "wm.call_menu", {"name": "VIEW3D_MT_edit_mesh_delete"}),
    ("Property Editor", "Ctrl A", "object.modifier_apply", {"report": True}),
    ("Property Editor", "X", "object.modifier_remove", {"report": True}),
    ("Object Mode", "Ctrl A", "wm.call_menu", {"name": "VIEW3D_MT_object_apply"}),
    ("Window", "F2", "wm.call_panel", {"name": "TOPBAR_PT_name", "keep_open": False}),
    ("Screen", "Ctrl Z", "ed.undo", {}),
)
# What the lesson calls the menus and panels, as Blender's own interface code names them.
LABELS = (
    ("OBJECT_MT_modifier_add", "Add Modifier"),
    ("OBJECT_MT_modifier_add_generate", "Generate"),
    ("DATA_PT_modifiers", "Modifiers"),
    ("VIEW3D_MT_view", "View"),
    ("VIEW3D_MT_object", "Object"),
    ("VIEW3D_MT_edit_mesh", "Mesh"),
    ("VIEW3D_MT_edit_mesh_clean", "Clean Up"),
    ("VIEW3D_MT_edit_mesh_faces", "Face"),
    ("VIEW3D_MT_edit_mesh_delete", "Delete"),
    ("VIEW3D_MT_object_apply", "Apply"),
    ("VIEW3D_MT_select_edit_mesh", "Select"),
    ("TOPBAR_PT_name", "Rename Active Item"),
)
# A menu, and a piece of its code that makes the entry the lesson names.
ENTRIES = (
    ("DATA_PT_modifiers", 'operator("wm.call_menu", text="Add Modifier", icon=\'ADD\').name = "OBJECT_MT_modifier_add"'),
    ("OBJECT_MT_modifier_add", 'layout.menu("OBJECT_MT_modifier_add_generate")'),
    ("OBJECT_MT_modifier_add_generate", "self.operator_modifier_add_asset(layout, 'Array', icon='MOD_ARRAY')"),
    ("OBJECT_MT_modifier_add_generate", "self.operator_modifier_add(layout, 'ARRAY', text=n_(\"Array (Legacy)\"), no_icon=True)"),
    ("VIEW3D_MT_view", 'layout.operator("view3d.view_selected", text="Frame Selected")'),
    ("VIEW3D_MT_object", 'layout.operator("object.delete", text="Delete").use_global = False'),
    ("VIEW3D_MT_edit_mesh", 'layout.menu("VIEW3D_MT_edit_mesh_clean")'),
    ("VIEW3D_MT_edit_mesh_clean", 'layout.operator("mesh.fill_holes")'),
    ("VIEW3D_MT_edit_mesh_faces", 'layout.operator("view3d.edit_mesh_extrude_move_normal", text="Extrude Faces")'),
    ("VIEW3D_MT_edit_mesh_delete", 'layout.operator_enum("mesh.delete", "type")'),
    ("VIEW3D_MT_object_apply", 'layout.operator("object.transform_apply", text="Scale", text_ctxt=i18n_contexts.default)'),
    ("VIEW3D_MT_select_edit_mesh", 'layout.operator("mesh.select_all", text="All").action = \'SELECT\''),
    ("TOPBAR_MT_edit", 'operator("wm.call_panel", text="Rename Active Item...")'),
)


def prove_steps(lesson):
    """Every step after the starter file, done in Blender and compared with its picture and its panel. Returns a summary line."""
    lines = from_starter(lesson, objects={"section": "Section", "drum": "Drum"})
    section, drum = bpy.data.objects["Section"], bpy.data.objects["Drum"]

    def typed(step, field, vector=False):
        """What the learner types into a field of the panel in this step."""
        number = lines.says(step, r"type ([\d.]+) and press Enter")
        return lambda: set_fields(section, **{field: (number, 0, 0) if vector else int(number)})

    def fill():
        with in_viewport():
            bpy.ops.mesh.fill_holes()

    lines.step(3, lambda: delete_object(drum)).step(4, lambda: select_only(section)).step(5).step(6)
    lines.step(7, lambda: add_array(section)).step(8).step(9, typed(9, "Offset", vector=True))
    lines.step(10, lambda: set_fields(section, Offset_Method="Offset")).step(11, typed(11, "Translation", vector=True))
    lines.step(12, typed(12, "Count")).step(13).step(14).step(15).step(16, after=lambda: choose(post_top)).step(17).step(18)
    lines.step(19, lambda: set_fields(section, Merge=True)).step(20, lambda: apply_array(section)).step(21)
    return lines.step(22, fill).step(23).step(24).all_after(2).line()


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
    for name, label in LABELS:
        expect(f"the name of {name}", getattr(bpy.types, name).bl_label, label)
    for name, code in ENTRIES:
        if code not in inspect.getsource(getattr(bpy.types, name)):
            common.fail(f"{name} has no {code}")
    generate = inspect.getsource(bpy.types.OBJECT_MT_modifier_add_generate.draw)
    first = next(line.strip() for line in generate.splitlines() if "self.operator_modifier_add" in line)
    expect("the first entry of Generate", first, ENTRIES[2][1])
    adder = inspect.getsource(bpy.types.OBJECT_MT_modifier_add_generate.operator_modifier_add_asset)
    for code in ('"object.modifier_add_node_group"', "'ESSENTIALS'", f'"{ARRAY_FILE}/NodeTree/" + name'):
        if code not in adder:
            common.fail(f"the entry Array is not made with {code}")
    names_of = {
        "Fill Holes": bpy.ops.mesh.fill_holes,
        "Apply Modifier": bpy.ops.object.modifier_apply,
    }
    for name, operator in names_of.items():
        expect("the name of an operator", operator.get_rna_type().name, name)
    kinds = {item.identifier: item.name for item in bpy.ops.mesh.delete.get_rna_type().properties["type"].enum_items}
    expect("X in Edit Mode offers", kinds["FACE"], "Faces")
    modifier_types = bpy.types.Modifier.bl_rna.properties["type"].enum_items
    expect("the tab of the wrench is called", bpy.types.DATA_PT_modifiers.bl_context, "modifier")
    expect("a Geometry Nodes modifier in the list of kinds", modifier_types["NODES"].name, "Geometry Nodes")
    return [
        f"{len(KEYS)} keys start what the lesson says",
        f"{len(LABELS) + len(ENTRIES) + len(names_of) + 4} names of menus, entries and operators are Blender's",
        "Add Modifier > Generate > Array is the first entry there, Array (Legacy) the second, "
        f"and it adds the node group Array from {ARRAY_FILE}",
    ]


def prove_facts():
    """What the lesson says about the Array modifier, tried in this Blender. Returns summary lines."""
    section, drum = build_start()
    facts = [
        expect("Blender", bpy.app.version_string[:3], "5.2"),
        expect("after Load starter file, selected", sorted(obj.name for obj in bpy.context.selected_objects), ["Drum", "Section"]),
        expect("the section is open: edges with a face on one side", counts(section.data)[2], 8),
        expect("the drum is open: edges with a face on one side", counts(drum.data)[2], 2 * SIDES),
        expect("the section is so long, deep and high", tuple(round(value, 3) for value in section.dimensions), (LENGTH, 2 * HALF_DEPTH, BASE)),
        expect("the drum is so high", round(drum.dimensions.z, 3), DRUM_HEIGHT),
    ]
    delete_object(drum)
    facts.append(expect("after Delete on the drum, objects left", [obj.name for obj in bpy.context.scene.objects], ["Section"]))

    section = build_section()
    array = add_array(section)
    group = array.node_group
    inputs = [item for item in group.interface.items_tree if item.item_type == "SOCKET" and item.in_out == "INPUT"]
    seen = [item.name for item in inputs if array.is_input_visible(item.identifier) and item.name != "Geometry"]
    panels = {item.name: item.default_closed for item in group.interface.items_tree if item.item_type == "PANEL"}
    in_merge = [item.name for item in inputs if item.parent and item.parent.name == "Merge"]
    facts += [
        expect("Add Modifier > Generate > Array adds a modifier called", (array.name, array.type), ("Array", "NODES")),
        expect("  from the file", Path(group.library.filepath).name, Path(ARRAY_FILE).name),
        expect("  its first fields, in the order of the panel", seen[:6], ["Shape", "Count", "Offset Method", "Offset", "Rotation", "Scale"]),
        expect("  its first field", value_of(array, "Shape"), "Line"),
        expect("  its Count", value_of(array, "Count"), 3),
        expect("  its row of buttons", value_of(array, "Offset Method"), "Relative"),
        expect("  its Offset X, Y, Z", value_of(array, "Offset"), (1.0, 0.0, 0.0)),
        expect("  its Translation X, Y, Z, in metres", (value_of(array, "Translation"), field_of(group, "Translation").subtype), ((1.0, 0.0, 0.0), "TRANSLATION")),
        expect("  its Merge and the Distance under it", (value_of(array, "Merge"), round(value_of(array, "Merge Distance"), 6)), (False, 0.001)),
        expect("  Merge is a part of the panel that starts closed, with the box in its title", (panels["Merge"], in_merge[0]), (True, "Merge")),
        expect("  the names beside the first field and the row of buttons may be left out", (field_of(group, "Shape").optional_label, field_of(group, "Offset Method").optional_label), (True, True)),
        expect("  the row shows as buttons", field_of(group, "Offset Method").menu_expanded, True),
        expect("  shown in the viewport, in Edit Mode, on the cage", (array.show_viewport, array.show_in_editmode, array.show_on_cage), (True, True, False)),
        expect("the mesh itself keeps its points with the modifier on", len(section.data.vertices), 16),
        expect("three sections reach across x", levels(shown_mesh(section), X), [0, 0.15, 0.35, 0.5, 0.65, 0.85, 1, 1.15, 1.35, 1.5]),
    ]
    menus = {
        node.inputs[0].links[0].from_socket.name: [item.name for item in node.enum_items]
        for node in group.nodes
        if node.bl_idname == "GeometryNodeMenuSwitch" and node.inputs[0].links
    }
    facts += [
        expect("the row of buttons has", menus["Offset Method"], ["Relative", "Offset", "Endpoint"]),
        expect("the first field offers", menus["Shape"], ["Line", "Circle", "Curve", "Transform"]),
    ]
    set_fields(section, Offset=(1.5, 0, 0))
    facts.append(expect("Offset X 1.5: the copies start at", [0, 0.75, 1.5], levels(shown_mesh(section), X)[0::4]))
    set_fields(section, Offset_Method="Offset")
    seen = [item.name for item in inputs if array.is_input_visible(item.identifier)]
    facts += [
        expect("after a click on Offset the numbers are called", [name for name in seen if name in ("Offset", "Translation")], ["Translation"]),
        expect("  and the copies start at", levels(shown_mesh(section), X)[0::4], [0, 1, 2]),
    ]
    set_fields(section, Translation=(LENGTH, 0, 0))
    facts.append(expect("Translation X 0.5 m: the copies start at", levels(shown_mesh(section), X)[0::3], [0, 0.5, 1, 1.5]))
    set_fields(section, Count=SECTIONS)
    facts.append(expect("Count 5: the fence is so long", levels(shown_mesh(section), X)[-1], 2.5))

    with in_viewport():
        bpy.ops.object.mode_set(mode="EDIT")
        facts.append(expect("Apply can run in Edit Mode", bpy.ops.object.modifier_apply.poll(), False))
        bpy.ops.object.mode_set(mode="OBJECT")
        facts.append(expect("Apply can run in Object Mode", bpy.ops.object.modifier_apply.poll(), True))
    extrude(section, post_top, POST)
    facts += [
        expect("after E 0.5 the mesh has points and faces", (len(section.data.vertices), len(section.data.polygons)), (20, 16)),
        expect("  and every copy has the post: faces shown, top at", (len(shown_mesh(section).polygons), levels(shown_mesh(section), Z)[-1]), (16 * SECTIONS, BASE + POST)),
        expect("  not joined: points, faces, open edges, edges with 3 faces", counts(shown_mesh(section)), (100, 80, 40, 0)),
    ]
    set_fields(section, Merge=True)
    facts.append(expect("with Merge ticked", counts(shown_mesh(section)), (84, 80, 8, 0)))
    apply_array(section)
    facts += [
        expect("after Apply: modifiers left", len(section.modifiers), 0),
        expect("  points, faces, open edges, edges with 3 faces", counts(section.data), (84, 80, 8, 0)),
    ]
    with in_viewport():
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="DESELECT")
        bpy.ops.mesh.fill_holes()
        bpy.ops.object.mode_set(mode="OBJECT")
        facts.append(expect("Fill Holes with nothing selected adds faces", len(section.data.polygons) - 80, 0))
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.mesh.fill_holes()
        bpy.ops.object.mode_set(mode="OBJECT")
    facts.append(expect("Fill Holes after A: points, faces, open edges, edges with 3 faces", counts(section.data), (84, 82, 0, 0)))

    # A face on the end of the section is copied into every joint.
    section = build_five()
    with in_viewport():
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.mesh.fill_holes()
        bpy.ops.object.mode_set(mode="OBJECT")
    set_fields(section, Merge=True)
    facts.append(expect("ends closed before Apply: edges with 3 faces, inside the fence", counts(shown_mesh(section))[3] > 0, True))

    # Relative follows the size of the piece, and metres don't.
    for method, wanted in (("Relative", (3.5, 8)), ("Offset", (2.7, 40))):
        section = build_three()
        if method == "Offset":
            set_fields(section, Offset_Method="Offset", Translation=(LENGTH, 0, 0))
        set_fields(section, Count=SECTIONS, Merge=True)
        for vert in section.data.vertices:
            if vert.co.x > LENGTH - EPS:
                vert.co.x += 0.2
        section.data.update()
        bpy.context.view_layer.update()
        found = (levels(shown_mesh(section), X)[-1], counts(shown_mesh(section))[2])
        what = "the copies still touch" if method == "Relative" else "the copies overlap"
        facts.append(expect(f"section made 0.2 m longer with {method}, {what}: length of the fence and open edges", found, wanted))

    # The numbers count in the mesh, before the size that Object Mode gives it.
    column = build_column(Offset_Method="Offset", Translation=(0, 0, 1))
    column.scale = (1, 1, 2)
    bpy.context.view_layer.update()
    tops = [round(value, 3) for value in levels(shown_mesh(column), Z)[4::5]]
    facts.append(expect("drum made twice as high in Object Mode, Translation Z 1 m: the drums end at", tops, [1, 3, 5, 7]))
    column = build_column()
    facts += [
        expect("the column reaches up to, in z", levels(shown_mesh(column), Z)[-1], DRUMS * DRUM_HEIGHT),
        expect("  joined: points, faces, open edges, edges with 3 faces", counts(shown_mesh(column)), (5 * SIDES * DRUMS - SIDES * (DRUMS - 1), 4 * SIDES * DRUMS, 2 * SIDES, 0)),
    ]
    section, drum = build_start()
    with in_viewport():
        bpy.ops.object.modifier_add_node_group(session_uid=array_group().session_uid)
    facts.append(expect("with both selected, the modifier goes only to the one clicked last: modifiers on Section, Drum", (len(section.modifiers), len(drum.modifiers)), (0, 1)))
    legacy = build_section()
    with in_viewport():
        bpy.ops.object.modifier_add(type="ARRAY")
    old = legacy.modifiers[0]
    facts.append(expect("Array (Legacy) has Fit Type and Relative Offset", (old.bl_rna.properties["fit_type"].name, old.bl_rna.properties["use_relative_offset"].name), ("Fit Type", "Relative Offset")))
    return facts


def field_of(group, label):
    return next(item for item in group.interface.items_tree if item.item_type == "SOCKET" and item.in_out == "INPUT" and item.name == label)


def check_hotspots(lesson):
    """Returns how many hotspots each shape in the steps and the goal has."""
    shown = common.lesson_models(lesson)
    # The drum of the first step has no number.
    models = {**MODELS, "start": lambda: build_start()[0]}
    unknown = {*shown, lesson["exerciseModel"]} - models.keys()
    if unknown:
        common.fail(f"the lesson names shapes that are not built: {', '.join(sorted(unknown))}")
    return {
        model: common.assert_hotspots_on_surface(lesson, model, models[model]())
        for model in sorted(shown)
    }


def prove_close(lesson):
    """Frame Selected in step 13 shows the whole fence with room for its posts, and the face to click large enough."""
    facts.load_starter(lesson)
    section = bpy.data.objects["Section"]
    facts.click(section)
    facts.turn_view("view_selected")  # step 5
    add_array(section)
    set_fields(section, Count=5)
    top = [(x, y, 0.2) for x in (0.15, 0.35) for y in (-0.1, 0.1)]
    fence = [(x, y, z) for x in (0, 2.5) for y in (-0.1, 0.1) for z in (0, 0.2 + POST)]
    return facts.goes_close(lesson, lesson["steps"][12], top, fence, 20, closer=False)


def time_checks(lesson):
    """How long the checks take on a column with many faces. Returns a summary line."""
    column = build_column()
    with in_viewport():
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        for _ in range(4):
            bpy.ops.mesh.subdivide()
        bpy.ops.object.mode_set(mode="OBJECT")
    bpy.context.view_layer.update()
    start = time.perf_counter()
    passed, total = common.summarize(common.assert_checks(lesson, expect_failed=[]))
    seconds = time.perf_counter() - start
    return f"drum cut into {len(column.data.polygons)} faces: {passed}/{total} checks pass in {seconds:.2f} s"


def main():
    lesson = common.load_lesson(LESSON_ID)
    starter = ASSETS / lesson["starter"]
    old_starter = starter.read_bytes() if starter.exists() else None
    # Old exports would hide a file this script no longer writes.
    for old in ASSETS.glob("*"):
        old.unlink()

    common.save_starter(starter, list(build_start()))
    kept_starter = common.keep_if_same(starter, old_starter)
    build_file = ASSETS / "build.json"
    proofs = [
        *export_shapes(build_file, lesson),
        prove_steps(lesson),
        *prove_checks(lesson),
        *prove_fixes(lesson),
        *prove_keys(),
        *prove_facts(),
        time_checks(lesson),
        facts.opens_with_starter(lesson),
        prove_close(lesson),
    ]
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
