"""Builds the sword and the trident of lesson 2-07, proves its checks work and exports its shapes.

The steps build the sword. The exercise asks for the trident, so the sword must fail it.
Both grow out of the same starter: the right half of a grip. A Mirror modifier makes the
left half, and every extrude and move is made with the operator the lesson's keys start.

Run it with `node scripts/run-blender.mjs solutions/2-07-mirror.py`.
"""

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
from replay import choose, from_starter  # noqa: E402

LESSON_ID = "2-07-mirror"
ASSETS = common.repo_root() / "lessons" / "assets" / LESSON_ID
MAX_BUILD_BYTES = 60_000

# The starter: the right half of a grip, open where x is 0, with a band around its top.
HALF_WIDTH, HALF_DEPTH = 0.05, 0.02
GRIP, BAND = 0.4, 0.06
BAND_TOP = GRIP + BAND
# The sword of the steps.
GUARD, BLADE, TIP = 0.2, 0.9, 0.2
# The trident of the exercise.
ARM, PRONG = 0.1, 0.5
X, Z = 0, 2
EPS = 1e-6

# Linear RGBA.
STEEL = (0.45, 0.47, 0.50, 1.0)

NAME = "Trident"
NO_MIRROR = f'"{NAME}" has no Mirror modifier'
BOTH_SIDES = f'Parts of "{NAME}" lie on both sides of the middle, but only one half should be modelled'
CLOSED = f'"{NAME}" is closed all round, but a half needs an open side in the middle'
GAP = f'The open side of "{NAME}" does not reach the middle, so there is a gap between the two halves'
OVERLAP = f'The open side of "{NAME}" lies past the middle, so the two halves overlap'
PARTLY = f'The open side of "{NAME}" has points that are not in the middle, or a face next to it is missing'
INNER = f'At least one face of "{NAME}" lies flat in the middle, hidden between the two halves'


def parts(found):
    reach = "1 part reaches" if found == 1 else f"{found} separate parts reach"
    return f"{reach} the full height, needs 3"


def in_viewport():
    """The modifier, extrude and move operators need a 3D viewport to run in, also without a window."""
    window = bpy.context.window_manager.windows[0]
    area = next(area for area in window.screen.areas if area.type == "VIEW_3D")
    region = next(region for region in area.regions if region.type == "WINDOW")
    return bpy.context.temp_override(window=window, area=area, region=region)


def build_half():
    """Start a new scene holding only the starter: half a grip, with its origin on the open side."""
    common.reset_scene()
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for vert in bm.verts:
        x, y, z = vert.co
        vert.co = ((x + 0.5) * HALF_WIDTH, y * 2 * HALF_DEPTH, (z + 0.5) * BAND_TOP)
    everything = [*bm.verts, *bm.edges, *bm.faces]
    bmesh.ops.bisect_plane(bm, geom=everything, plane_co=(0, 0, GRIP), plane_no=(0, 0, 1))
    middle = [face for face in bm.faces if all(abs(vert.co.x) < EPS for vert in face.verts)]
    bmesh.ops.delete(bm, geom=middle, context="FACES")
    mesh = bpy.data.meshes.new("Half")
    bm.to_mesh(mesh)
    bm.free()
    material = bpy.data.materials.new("Steel")
    shader = material.node_tree.nodes["Principled BSDF"]
    shader.inputs["Base Color"].default_value = STEEL
    shader.inputs["Roughness"].default_value = 0.4
    material.diffuse_color = STEEL  # the colour Solid shading shows
    mesh.materials.append(material)
    half = bpy.data.objects.new("Half", mesh)
    bpy.context.scene.collection.objects.link(half)
    bpy.context.view_layer.objects.active = half
    half.select_set(True)
    bpy.context.view_layer.update()
    return half


def add_mirror(obj, clipping=True):
    """Add Modifier > Generate > Mirror, then the Clipping box."""
    with in_viewport():
        bpy.ops.object.modifier_add(type="MIRROR")
    mirror = obj.modifiers[-1]
    mirror.use_clip = clipping
    bpy.context.view_layer.update()
    return mirror


def apply_mirror(obj, name="Mirror"):
    """Ctrl + A with the mouse over the modifier's panel, in Object Mode."""
    with in_viewport():
        bpy.ops.object.modifier_apply(modifier=name, report=True)
    bpy.context.view_layer.update()


def band_end(face):
    """The face on the right end of the band, or of what was extruded out of it."""
    return face.normal.x > 0.99 and GRIP < face.calc_center_median().z < BAND_TOP


def top_face(where):
    """A face that points up: over the grip, at the end of the cross bar, or between the two."""
    spans = {
        "grip": (0, HALF_WIDTH),
        "between": (HALF_WIDTH, HALF_WIDTH + ARM),
        "end": (HALF_WIDTH + ARM, 9),
        "bar": (HALF_WIDTH, 9),
    }
    low, high = spans[where]
    return lambda face: face.normal.z > 0.99 and low < face.calc_center_median().x < high


def any_of(*picks):
    return lambda face: any(pick(face) for pick in picks)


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


def extrude(obj, pick, length):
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
        bpy.ops.object.mode_set(mode="OBJECT")
    bpy.context.view_layer.update()


def select_points(obj, pick):
    """1, then a click on each point that `pick` chooses by its place. Leaves the object in Edit Mode."""
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_mode(type="VERT")
    bpy.ops.mesh.select_all(action="DESELECT")
    bm = bmesh.from_edit_mesh(obj.data)
    verts = [vert for vert in bm.verts if pick(vert.co)]
    if not verts:
        common.fail(f"{obj.name} has no point to select")
    for vert in verts:
        vert.select_set(True)
    bm.select_flush_mode()
    bmesh.update_edit_mesh(obj.data)


def move_points(obj, pick, offset):
    """Select the points, G, the axis, the distance and Enter."""
    with in_viewport():
        select_points(obj, pick)
        bpy.ops.transform.translate(value=tuple(offset))
        bpy.ops.object.mode_set(mode="OBJECT")
    bpy.context.view_layer.update()


def tip_edge(co):
    """The two ends of the edge at the top of the blade that is furthest from the middle.

    On the trident they are the same two points, at the top of the middle prong.
    """
    return abs(co.x - HALF_WIDTH) < EPS and co.z > BAND_TOP + EPS


def select_tip_edge(obj):
    """2, then a click on the top right edge of the blade. Leaves the object in Edit Mode."""
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_mode(type="EDGE")
    bpy.ops.mesh.select_all(action="DESELECT")
    bm = bmesh.from_edit_mesh(obj.data)
    edges = [edge for edge in bm.edges if all(tip_edge(vert.co) for vert in edge.verts)]
    if len(edges) != 1:
        common.fail(f"found {len(edges)} edges at the top right of the blade, expected 1")
    edges[0].select_set(True)
    bmesh.update_edit_mesh(obj.data)


def build_mirrored(clipping=True):
    half = build_half()
    add_mirror(half, clipping)
    return half


def build_guard():
    sword = build_mirrored()
    extrude(sword, band_end, GUARD)
    return sword


def build_blade():
    sword = build_guard()
    extrude(sword, top_face("grip"), BLADE)
    return sword


def build_sword():
    """The sword as it is after the tip is made, with the Mirror modifier still on it."""
    sword = build_blade()
    with in_viewport():
        select_tip_edge(sword)
        bpy.ops.transform.translate(value=(0, 0, -TIP))
        bpy.ops.object.mode_set(mode="OBJECT")
    bpy.context.view_layer.update()
    return sword


def build_applied():
    """The sword after Apply: both halves are mesh, and the modifier is gone."""
    sword = build_sword()
    apply_mirror(sword)
    return sword


def build_trident(clipping=True, mirror=True, arms=(ARM, ARM), raised=("grip", "end"), prong=PRONG):
    """The trident of the exercise: a cross bar of two pieces, and a prong on the grip and on the bar's end."""
    trident = build_half()
    if mirror:
        add_mirror(trident, clipping)
    for length in arms:
        extrude(trident, band_end, length)
    extrude(trident, any_of(*(top_face(where) for where in raised)), prong)
    trident.name = NAME
    return trident


def shown_mesh(obj):
    """A mesh of the object as its modifiers make it, which is what the viewport shows."""
    return bpy.data.meshes.new_from_object(obj.evaluated_get(bpy.context.evaluated_depsgraph_get()))


# The lesson's shapes, as Blender builds them. The export and the hotspots are checked against these.
MODELS = {
    "half": build_half,
    "mirrored": build_mirrored,
    "guard": build_guard,
    "blade": build_blade,
    "sword": build_sword,
    "applied": build_applied,
    "trident": build_trident,
}

# The faces of the half that is modelled, and of the half that the mirror makes.
OWN_GROUPS = ("grip", "band", "band_end", "guard_sides", "top", "blade_sides", "side_prong")
COPY_GROUPS = ("copy_grip", "copy_guard", "copy_top", "copy_blade", "copy_prong")
COPY_OF = {
    "grip": "copy_grip",
    "band": "copy_grip",
    "band_end": "copy_guard",
    "guard_sides": "copy_guard",
    "top": "copy_top",
    "blade_sides": "copy_blade",
    "side_prong": "copy_prong",
}


def group_of(normal, center):
    """The part a face of the trident's right half belongs to. The names are those of the sword."""
    if center.x > HALF_WIDTH + EPS:
        if center.z > BAND_TOP + EPS:
            return "side_prong"
        return "band_end" if normal.x > 0.99 else "guard_sides"
    if center.z > BAND_TOP + EPS:
        return "top" if normal.z > 0.99 else "blade_sides"
    return "band" if center.z > GRIP else "grip"


def place(shape, x, y, z):
    """Where a point of the trident's right half lies in a shape. Parts a shape lacks are folded flat.

    The cross bar's first piece becomes the whole guard and its second piece folds onto the
    guard's end, with the side prong. The middle prong becomes the blade.
    """
    if shape == "trident":
        return x, y, z
    on_bar = x > HALF_WIDTH + EPS
    on_prong = z > BAND_TOP + EPS
    if on_bar:
        x = HALF_WIDTH if shape in ("half", "mirrored") else HALF_WIDTH + GUARD
    if on_prong:
        if on_bar or shape in ("half", "mirrored", "guard"):
            z = BAND_TOP
        else:
            z = BAND_TOP + BLADE
            if shape in ("sword", "applied") and x > HALF_WIDTH - EPS:
                z -= TIP
    return x, y, z


def build_shapes():
    """One mesh with every part of the lesson, the shapes on its vertices, its groups, and what the mirror makes.

    It is the trident's right half as Blender builds it, and a second copy of it that is
    the left half. The copy has its own points in the middle, so that it can be folded away
    completely: before the modifier is added it lies on the line in the middle of the open side.

    The copy is the modifier's work in every shape whose object has the modifier. In `half`
    there is none yet, and in `applied` the copy has become mesh.
    """
    # Each model starts a new scene, so this comes before the mesh that is exported.
    by_modifier = {name: COPY_GROUPS for name, build_model in MODELS.items() if len(build_model().modifiers) > 0}
    trident = build_trident()
    bm = bmesh.new()
    bm.from_mesh(trident.data)
    # Adding a layer makes earlier references to vertices invalid, so add it first.
    is_copy = bm.verts.layers.int.new("is_copy")
    copied = bmesh.ops.duplicate(bm, geom=[*bm.verts, *bm.edges, *bm.faces])["geom"]
    for vert in (item for item in copied if isinstance(item, bmesh.types.BMVert)):
        vert[is_copy] = 1
        vert.co.x = -vert.co.x
    # A mirrored face goes around the other way.
    bmesh.ops.reverse_faces(bm, faces=[item for item in copied if isinstance(item, bmesh.types.BMFace)])
    bm.normal_update()

    # Sorted, so every run exports the same file. Blender wants one number to sort by.
    weights = Vector((1000, 30, 1))
    vert_key = lambda vert: 1e6 * vert[is_copy] + abs(vert.co.x) * 1000 + vert.co.y * 30 + vert.co.z  # noqa: E731
    face_key = lambda face: 1e6 * face.verts[0][is_copy] + mirrored(face.calc_center_median()).dot(weights)  # noqa: E731
    for what, items, key in (("vertices", bm.verts, vert_key), ("faces", bm.faces, face_key)):
        keys = [round(key(item), 5) for item in items]
        if len(set(keys)) != len(keys):
            common.fail(f"two {what} of the shapes would sort to the same place")
        items.sort(key=key)
    bm.verts.index_update()
    bm.faces.index_update()

    shapes = {name: [] for name in MODELS}
    for vert in bm.verts:
        x, y, z = vert.co
        for name, positions in shapes.items():
            px, py, pz = place(name, abs(x), y, z)
            if not vert[is_copy]:
                positions.append((px, py, pz))
            elif name == "half":
                positions.append((0.0, 0.0, pz))
            else:
                positions.append((-px, py, pz))

    groups = {name: [] for name in (*OWN_GROUPS, *COPY_GROUPS)}
    for face in bm.faces:
        copy = face.verts[0][is_copy]
        normal = Vector((-face.normal.x, face.normal.y, face.normal.z)) if copy else face.normal
        own = group_of(normal, mirrored(face.calc_center_median()))
        groups[COPY_OF[own] if copy else own].append(face.index)
    tip_ends = sorted(vert.index for vert in bm.verts if not vert[is_copy] and tip_edge(vert.co))

    mesh = bpy.data.meshes.new("Shapes")
    bm.verts.layers.int.remove(is_copy)
    bm.to_mesh(mesh)
    bm.free()
    tip = [edge.index for edge in mesh.edges if sorted(edge.vertices) == tip_ends]
    if len(tip) != 1:
        common.fail(f"found {len(tip)} edges between the vertices {tip_ends}, expected 1")
    return mesh, shapes, groups, {"tip_edge": tip}, None, by_modifier


def mirrored(point):
    """A point on the right half for a point on either half."""
    return Vector((abs(point.x), point.y, point.z))


def drawn_places(build, names, shape):
    """The corners of every face in the groups that has an area in the shape."""
    flat = build["shapes"][shape]
    points = [Vector(flat[start : start + 3]) for start in range(0, len(flat), 3)]
    found = set()
    for name in names:
        for number in build["groups"][name]:
            first, *rest = (points[index] for index in build["faces"][number])
            area = sum(((a - first).cross(b - first) for a, b in zip(rest, rest[1:])), Vector((0, 0, 0))).length
            if area > 1e-8:
                found.add(common._face_corners(points[index] for index in build["faces"][number]))
    return found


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


def prove_groups(build):
    """What the lesson shows as selected is what Blender selects. Returns summary lines."""
    proofs = []

    # A on the mirrored half selects the half that is modelled, and nothing of the copy.
    obj = build_mirrored()
    with in_viewport():
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_mode(type="FACE")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.object.mode_set(mode="OBJECT")
    proofs.append(assert_faces_selected(build, OWN_GROUPS, "mirrored", obj.data, "A with the modifier on selects"))

    for group, shape, build_model, pick in (
        ("band_end", "mirrored", build_mirrored, band_end),
        ("top", "guard", build_guard, top_face("grip")),
        ("top", "blade", build_blade, top_face("grip")),
    ):
        obj = build_model()
        with in_viewport():
            select_faces(obj, pick)
            bpy.ops.object.mode_set(mode="OBJECT")
        count = common.assert_group_selected(build, group, shape, obj.data)
        proofs.append(f"group {group} is the click on {shape}: {count} face")

    # 2 keeps the selected face: its four edges stay selected.
    obj = build_blade()
    with in_viewport():
        select_faces(obj, top_face("grip"))
        bpy.ops.mesh.select_mode(type="EDGE")
        bpy.ops.object.mode_set(mode="OBJECT")
    count = common.assert_group_selected(build, "top", "blade", obj.data)
    proofs.append(f"group top is still selected after 2 on blade: {count} face, {sum(e.select for e in obj.data.edges)} edges")

    for shape, build_model in (("blade", build_blade), ("sword", build_sword)):
        obj = build_model()
        with in_viewport():
            select_tip_edge(obj)
            bpy.ops.object.mode_set(mode="OBJECT")
        count = common.assert_group_selected(build, "tip_edge", shape, obj.data)
        proofs.append(f"group tip_edge is the click on {shape}: {count} edge")

    # After Apply, A selects both halves.
    obj = build_applied()
    with in_viewport():
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_mode(type="EDGE")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.object.mode_set(mode="OBJECT")
    both = (*OWN_GROUPS, *COPY_GROUPS)
    proofs.append(assert_faces_selected(build, both, "applied", obj.data, "A after Apply selects"))
    return proofs


def export_shapes(path):
    """Write build.json and prove that its shapes are what Blender builds. Returns summary lines."""
    common.export_build(path, *build_shapes())
    written = path.read_bytes()
    with tempfile.TemporaryDirectory() as folder:
        again = Path(folder) / path.name
        common.export_build(again, *build_shapes())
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
    made = [
        f"{name} {common.assert_modifier_faces(build, name, build_model())}"
        for name, build_model in MODELS.items()
    ]
    sizes = ", ".join(f"{name} {len(faces)}" for name, faces in build["groups"].items())
    return [
        *proofs,
        f"faces that the modifier makes in each shape, as in Blender: {', '.join(made)}",
        *prove_groups(build),
        f"faces in each group: {sizes}",
        f"two exports of {path.name} are the same {len(written)} bytes",
    ]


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


def in_middle(co):
    return abs(co.x) < 0.0005


def check_hotspots(lesson):
    """Returns how many hotspots each shape in the steps and the goal has."""
    shown = common.lesson_models(lesson)
    unknown = {*shown, lesson["exerciseModel"]} - MODELS.keys()
    if unknown:
        common.fail(f"the lesson names shapes that are not built: {', '.join(sorted(unknown))}")
    return {
        model: common.assert_hotspots_on_surface(lesson, model, MODELS[model]())
        for model in sorted(shown)
    }


def set_up(obj, **settings):
    """Change settings of the Mirror modifier, as a click in its panel does."""
    for key, value in settings.items():
        setattr(obj.modifiers[0], key, value)
    bpy.context.view_layer.update()
    return obj


def prove_checks(lesson):
    """The trident passes, and each wrong model fails. Returns one summary line for each proof."""
    build_trident()
    proofs = [passes(lesson, "trident")]

    # The correct trident wherever it stands, however it is turned, and in either mode.
    trident = build_trident()
    trident.location, trident.rotation_euler.z, trident.scale = (3, -2, 1), 0.7, (2, 1.5, 1.2)
    bpy.context.view_layer.update()
    proofs.append(passes(lesson, "trident moved, turned and resized in Object Mode"))
    with in_viewport():
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    proofs.append(passes(lesson, "the same with its scale applied"))
    trident = build_trident()
    trident.scale = (-1, 1, 1)
    bpy.context.view_layer.update()
    with in_viewport():
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if max(vert.co.x for vert in trident.data.vertices) > EPS:
        common.fail("the mirrored trident should be modelled on the left half")
    proofs.append(passes(lesson, "trident modelled on the left half (mirrored with the scale applied)"))
    build_trident()
    bpy.context.scene.collection.objects.link(bpy.data.objects.new("Cube", bpy.data.meshes.new("Cube")))
    proofs.append(passes(lesson, "trident with another object in the scene"))
    build_trident()
    with in_viewport():
        bpy.ops.object.mode_set(mode="EDIT")
        proofs.append(passes(lesson, "trident checked in Edit Mode"))
        bpy.ops.object.mode_set(mode="OBJECT")
    # Clipping only matters while modelling, so switching it off afterward changes nothing.
    set_up(build_trident(), use_clip=False)
    proofs.append(passes(lesson, "trident with Clipping switched off after modelling"))
    # A cancelled extrude leaves faces without area, which nobody can see.
    trident = build_trident()
    extrude(trident, top_face("grip"), 0.0)
    proofs.append(passes(lesson, "trident with a cancelled extrude left on the middle prong"))
    # With Clipping on, moving the whole half sideways in Edit Mode leaves the middle where it is.
    move_points(build_trident(), lambda co: True, (0.03, 0, 0))
    proofs.append(passes(lesson, "trident with everything moved 0.03 m sideways in Edit Mode, Clipping on"))

    # Prongs sharpened as in the steps, by lowering each outer top edge. They are still 0.5 m tall.
    for width, drop in ((0.1, 0.1), (0.1, 0.15), (0.1, 0.2), (0.15, 0.2), (0.2, 0.2), (0.1, 0.35)):
        trident = build_trident(arms=(ARM, width))
        for outer in (HALF_WIDTH, HALF_WIDTH + ARM + width):
            top = lambda co: abs(co.x - outer) < 1e-4 and co.z > BAND_TOP + 1e-4  # noqa: B023, E731
            move_points(trident, top, (0, 0, -drop))
        proofs.append(passes(lesson, f"trident with side prongs {width} m wide, sharpened by {drop} m"))

    # The modifier is missing, doubled or set up wrongly.
    build_trident(mirror=False)
    proofs.append(
        only_failures(
            lesson,
            "half a trident without a modifier",
            {"mirror_modifier": NO_MIRROR, "mirror_no_inner_faces": INNER, "top_parts": parts(2)},
        )
    )
    apply_mirror(build_trident())
    applied = {"mirror_modifier": NO_MIRROR, "mirror_one_side": BOTH_SIDES, "mirror_joined": CLOSED}
    proofs.append(only_failures(lesson, "trident with the modifier applied", applied))
    trident = build_trident()
    apply_mirror(trident)
    add_mirror(trident)
    proofs.append(
        only_failures(
            lesson,
            "trident applied, with a new mirror that doubles both halves",
            {"mirror_one_side": BOTH_SIDES, "mirror_joined": CLOSED},
        )
    )
    trident = build_trident()
    add_mirror(trident)
    two = {
        "mirror_modifier": f'"{NAME}" has 2 Mirror modifiers, needs 1. '
        "Click the X in the top row of a panel you don't need"
    }
    proofs.append(only_failures(lesson, "trident with two Mirror modifiers", two))
    with in_viewport():
        bpy.ops.object.modifier_remove(modifier=trident.modifiers[-1].name)
    proofs.append(passes(lesson, "  fixed by removing one of them"))

    wrong_axis = (
        "The Mirror modifier mirrors along {}, needs X only. "
        "In its row called Axis, click the letters until only X is highlighted"
    ).format
    for axes, found, also in (
        ((False, True, False), "Y", {"top_parts": parts(2)}),
        ((False, False, True), "Z", {"top_parts": parts(2)}),
        ((True, True, False), "X and Y", {}),
        ((False, False, False), "no axis", {"top_parts": parts(2)}),
    ):
        trident = set_up(build_trident(), use_axis=axes)
        details = {"mirror_modifier": wrong_axis(found), **also}
        proofs.append(only_failures(lesson, f"trident mirrored along {found}", details))
        set_up(trident, use_axis=(True, False, False))
        proofs.append(passes(lesson, "  fixed by highlighting only X"))

    for what, setting, fixed, details in (
        (
            "the modifier switched off in the viewport",
            {"show_viewport": False},
            {"show_viewport": True},
            {
                "mirror_modifier": "The Mirror modifier is switched off in the viewport. "
                "Click the icon called Realtime in the top row of its panel",
                "top_parts": parts(2),
            },
        ),
        (
            "the modifier switched off in Edit Mode",
            {"show_in_editmode": False},
            {"show_in_editmode": True},
            {
                "mirror_modifier": "The Mirror modifier is switched off in Edit Mode. "
                "Click the icon called Edit Mode in the top row of its panel"
            },
        ),
        (
            "Merge off",
            {"use_mirror_merge": False},
            {"use_mirror_merge": True},
            {
                "mirror_modifier": "Merge is off in the Mirror modifier, so the two halves touch but are not joined. "
                "Tick Merge in its panel"
            },
        ),
        (
            "0.5 m beside Merge",
            {"merge_threshold": 0.5},
            {"merge_threshold": 0.001},
            {
                "mirror_modifier": "The number beside Merge in the Mirror panel is 0.5 m. "
                "Set it to 0.001 m, so only the points in the middle are joined",
                "top_parts": parts(1),
            },
        ),
        (
            "Bisect on",
            {"use_bisect_axis": (True, False, False)},
            {"use_bisect_axis": (False, False, False)},
            {"mirror_modifier": "Bisect is on in the Mirror modifier. Switch it off, so nothing is cut away"},
        ),
    ):
        trident = set_up(build_trident(), **setting)
        proofs.append(only_failures(lesson, f"trident with {what}", details))
        set_up(trident, **fixed)
        proofs.append(passes(lesson, "  fixed in the panel"))

    trident = build_trident()
    empty = bpy.data.objects.new("Empty", None)
    bpy.context.scene.collection.objects.link(empty)
    set_up(trident, mirror_object=empty)
    detail = (
        'The Mirror modifier has a Mirror Object, "Empty". '
        f'Clear that field, so the middle is at the origin of "{NAME}"'
    )
    proofs.append(only_failures(lesson, "trident with a Mirror Object", {"mirror_modifier": detail}))

    # The middle: a gap, an overlap, and a wall. The fixes are in prove_fixes.
    top_middle = lambda co: in_middle(co) and co.z > BAND_TOP + EPS  # noqa: E731
    under_middle = lambda co: in_middle(co) and co.z < EPS  # noqa: E731
    everything = lambda co: True  # noqa: E731
    sides = {"mirror_one_side": BOTH_SIDES}
    for what, pick, offset, details in (
        ("the middle moved 0.03 m to the right", in_middle, 0.03, {"mirror_joined": GAP, "top_parts": parts(4)}),
        (
            "the middle moved 0.03 m to the left",
            in_middle,
            -0.03,
            {**sides, "mirror_joined": OVERLAP, "top_parts": parts(4)},
        ),
        (
            "two points of the middle moved 0.02 m to the right",
            top_middle,
            0.02,
            {"mirror_joined": PARTLY, "top_parts": parts(4)},
        ),
        (
            "two points of the middle moved 0.02 m to the left",
            top_middle,
            -0.02,
            {**sides, "mirror_joined": PARTLY, "top_parts": parts(4)},
        ),
        ("everything moved 0.03 m to the right", everything, 0.03, {"mirror_joined": GAP, "top_parts": parts(4)}),
        # Merge does not join these any more, so the bottom of the handle is open.
        ("the bottom of the middle moved 0.6 mm to the right", under_middle, 0.0006, {"mirror_joined": PARTLY}),
        ("the bottom of the middle moved 0.9 mm to the right", under_middle, 0.0009, {"mirror_joined": PARTLY}),
        ("the bottom of the middle moved 0.6 mm to the left", under_middle, -0.0006, {**sides, "mirror_joined": PARTLY}),
    ):
        trident = set_up(build_trident(), use_clip=False)
        move_points(trident, pick, (offset, 0, 0))
        found = open_edges(shown_mesh(trident))
        if not found:
            common.fail(f"trident with {what} is closed, so it should pass")
        proofs.append(only_failures(lesson, f"trident with {what}, Clipping off ({found} open edges)", details))
    trident = set_up(build_trident(), use_clip=False)
    move_points(trident, under_middle, (0.0004, 0, 0))
    expect("open edges after 0.4 mm", open_edges(shown_mesh(trident)), 0)
    proofs.append(passes(lesson, "trident with the bottom of the middle moved 0.4 mm, which Merge still joins"))

    trident = build_trident()
    with in_viewport():
        bpy.ops.object.origin_set(type="ORIGIN_GEOMETRY")
    bpy.context.view_layer.update()
    details = {"mirror_one_side": BOTH_SIDES, "mirror_joined": OVERLAP, "top_parts": parts(2)}
    proofs.append(only_failures(lesson, "trident with its origin moved to its own middle", details))

    build_trident(clipping=False)
    proofs.append(only_failures(lesson, "trident built with Clipping off", {"mirror_no_inner_faces": INNER}))
    # Adding the modifier after the middle prong does not take the wall away.
    trident = build_trident(mirror=False)
    add_mirror(trident)
    proofs.append(
        only_failures(lesson, "trident built first, mirror added afterward", {"mirror_no_inner_faces": INNER})
    )

    # F on the open side closes it with a face, which the mirror then hides inside.
    trident = build_trident()
    with in_viewport():
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_mode(type="EDGE")
        bpy.ops.mesh.select_all(action="DESELECT")
        bpy.ops.mesh.select_non_manifold()
        bpy.ops.mesh.edge_face_add()
        bpy.ops.object.mode_set(mode="OBJECT")
    proofs.append(
        only_failures(
            lesson,
            "trident with its open side filled with a face",
            {"mirror_joined": CLOSED, "mirror_no_inner_faces": INNER},
        )
    )

    # The prongs.
    for what, options, details in (
        ("all three top faces raised", {"raised": ("grip", "between", "end")}, {"top_parts": parts(1)}),
        ("a cross bar of one piece", {"arms": (2 * ARM,), "raised": ("grip", "bar")}, {"top_parts": parts(1)}),
        ("only the side prongs", {"raised": ("end",)}, {"top_parts": parts(2)}),
        ("only the middle prong", {"raised": ("grip",)}, {"top_parts": parts(1)}),
        ("no prongs", {"raised": ("grip",), "prong": 0.0}, {"top_parts": parts(1)}),
        (
            "prongs of 0.1 m",
            {"prong": 0.1},
            {"top_parts": "The parts at the top rise only 0.10 m, needs at least 0.2 m"},
        ),
    ):
        build_trident(**options)
        proofs.append(only_failures(lesson, f"trident with {what}", details))
    trident = build_half()
    add_mirror(trident)
    extrude(trident, lambda face: True, 0.3)
    trident.name = NAME
    proofs.append(only_failures(lesson, "half with everything selected and extruded", {"top_parts": parts(1)}))

    # Copying the steps must not be enough to pass the exercise, with or without the last ones.
    build_sword().name = NAME
    proofs.append(only_failures(lesson, "sword renamed Trident, modifier on", {"top_parts": parts(1)}))
    sword = build_sword()
    apply_mirror(sword)
    sword.name = NAME
    proofs.append(
        only_failures(lesson, "finished sword renamed Trident", {**applied, "top_parts": parts(1)})
    )

    build_trident().name = "Half"
    results = common.assert_checks(lesson, expect_failed=[check["rule"] for check in lesson["checks"]])
    proofs.append(f"trident still named Half: {results[0]['detail']}")
    return proofs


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


def live_points(obj):
    """The places of the object's points, also while it is in Edit Mode."""
    if obj.mode == "EDIT":
        return [vert.co.copy() for vert in bmesh.from_edit_mesh(obj.data).verts]
    return [vert.co.copy() for vert in obj.data.vertices]


def start_working(clipping=True, mirror=True):
    """What the learner does up to the first extrude. Every action can be undone."""
    half = build_half()
    did("Load starter file")
    if mirror:
        add_mirror(half, clipping=False)
        did("Add Modifier")
        if clipping:
            set_up(half, use_clip=True)
            did("Clipping")
    with in_viewport():
        bpy.ops.object.mode_set(mode="EDIT")
    did("Tab")
    return half


def pull(obj, pick, length):
    """Click the faces, E, the length, Enter. Unlike `extrude` this stays in Edit Mode."""
    with in_viewport():
        select_faces(obj, pick)
        did("Select")
        bpy.ops.mesh.extrude_region_move(
            TRANSFORM_OT_translate={
                "value": (0, 0, length),
                "orient_type": "NORMAL",
                "constraint_axis": (False, False, True),
            }
        )
        did("Extrude")


def finish(obj):
    """Tab, then F2 and the name."""
    with in_viewport():
        bpy.ops.object.mode_set(mode="OBJECT")
    did("Tab")
    obj.name = NAME
    did("Rename")


def pull_bar(obj):
    pull(obj, band_end, ARM)
    pull(obj, band_end, ARM)


def pull_prongs(obj):
    pull(obj, any_of(top_face("grip"), top_face("end")), PRONG)


def flat_top(obj):
    return max(point.z for point in live_points(obj)) < BAND_TOP + EPS


def no_bar(obj):
    return max(point.x for point in live_points(obj)) < HALF_WIDTH + EPS


def halves_touch(obj):
    """Every point is in the middle, or as far to the right as the side of the grip."""
    return all(abs(point.x) < EPS or point.x > HALF_WIDTH - EPS for point in live_points(obj))


def has_panel(obj):
    return len(obj.modifiers) == 1


def prove_fixes(lesson):
    """Each fix that starts with Ctrl + Z, done with Blender's own undo. Returns summary lines."""
    proofs = []

    def fixed(what, count):
        proofs.append(passes(lesson, f"{what}, fixed with {count} times Ctrl + Z and the rest of the fix"))

    start = start_working()
    pull_bar(start)
    pull_prongs(start)
    finish(start)
    proofs.append(passes(lesson, "trident built in one go in Edit Mode, as the last hint says"))

    # The prongs.
    grip, between, end, bar = (top_face(where) for where in ("grip", "between", "end", "bar"))
    for what, arms, pulls, detail in (
        ("middle prong 0.5 m, side prongs 0.4 m", (ARM, ARM), ((grip, 0.5), (end, 0.4)), parts(1)),
        ("middle prong 0.4 m, side prongs 0.5 m", (ARM, ARM), ((grip, 0.4), (end, 0.5)), parts(2)),
        ("only the middle prong raised", (ARM, ARM), ((grip, 0.5),), parts(1)),
        ("only the side prongs raised", (ARM, ARM), ((end, 0.5),), parts(2)),
        ("no prongs", (ARM, ARM), (), parts(1)),
        ("all three top faces raised", (ARM, ARM), ((any_of(grip, between, end), 0.5),), parts(1)),
        ("a cross bar of one piece", (2 * ARM,), ((any_of(grip, bar), 0.5),), parts(1)),
        (
            "prongs of 0.1 m",
            (ARM, ARM),
            ((any_of(grip, end), 0.1),),
            "The parts at the top rise only 0.10 m, needs at least 0.2 m",
        ),
    ):
        obj = start_working()
        for length in arms:
            pull(obj, band_end, length)
        for pick, length in pulls:
            pull(obj, pick, length)
        finish(obj)
        proofs.append(only_failures(lesson, f"trident with {what}", {"top_parts": detail}))
        obj, count = undo_until(what, flat_top)
        if len(arms) == 1:
            obj, more = undo_until(what, no_bar)
            count += more
            pull_bar(obj)
        pull_prongs(obj)
        finish(obj)
        fixed(f"  {what}", count)

    # A wall in the middle, because Clipping was off.
    obj = start_working(clipping=False)
    pull_bar(obj)
    pull_prongs(obj)
    finish(obj)
    proofs.append(only_failures(lesson, "trident built with Clipping off", {"mirror_no_inner_faces": INNER}))
    obj, count = undo_until("a wall in the middle", flat_top)
    set_up(obj, use_clip=True)
    did("Clipping")
    pull_prongs(obj)
    finish(obj)
    fixed("  a wall in the middle", count)

    # Points of the open side moved away, or a face next to it deleted.
    def move(pick, offset):
        def act(obj):
            with in_viewport():
                select_points(obj, pick)
                did("Select")
                bpy.ops.transform.translate(value=(offset, 0, 0))
            did("Move")

        return act

    def delete_bottom(obj):
        with in_viewport():
            select_faces(obj, lambda face: face.normal.z < -0.99 and face.calc_center_median().z < EPS)
            did("Select")
            bpy.ops.mesh.delete(type="FACE")
        did("Delete")

    def has_bottom(obj):
        faces = bmesh.from_edit_mesh(obj.data).faces if obj.mode == "EDIT" else []
        return any(all(vert.co.z < EPS for vert in face.verts) for face in faces)

    under = lambda co: in_middle(co) and co.z < EPS  # noqa: E731
    for what, act, failing, reached in (
        ("the middle moved to the right", move(in_middle, 0.03), {"mirror_joined": GAP, "top_parts": parts(4)}, halves_touch),
        (
            "the middle moved to the left",
            move(in_middle, -0.03),
            {"mirror_one_side": BOTH_SIDES, "mirror_joined": OVERLAP, "top_parts": parts(4)},
            halves_touch,
        ),
        ("two points at the bottom moved 0.9 mm", move(under, 0.0009), {"mirror_joined": PARTLY}, halves_touch),
        ("the bottom of the handle deleted", delete_bottom, {"mirror_joined": PARTLY}, has_bottom),
    ):
        obj = start_working()
        pull_bar(obj)
        pull_prongs(obj)
        set_up(obj, use_clip=False)
        did("Clipping")
        act(obj)
        finish(obj)
        proofs.append(only_failures(lesson, f"trident with {what}", failing))
        obj, count = undo_until(what, reached)
        set_up(obj, use_clip=True)
        did("Clipping")
        finish(obj)
        fixed(f"  {what}", count)

    # The modifier applied, once with a new mirror on top of it.
    for again in (False, True):
        what = "applied, then a new mirror" if again else "applied"
        obj = start_working()
        pull_bar(obj)
        pull_prongs(obj)
        finish(obj)
        apply_mirror(obj)
        did("Apply")
        failing = {"mirror_one_side": BOTH_SIDES, "mirror_joined": CLOSED}
        if again:
            add_mirror(obj)
            did("Add Modifier")
        else:
            failing["mirror_modifier"] = NO_MIRROR
        proofs.append(only_failures(lesson, f"trident with the modifier {what}", failing))
        both_real = lambda obj: min(point.x for point in live_points(obj)) < -EPS  # noqa: E731
        _obj, count = undo_until(what, lambda obj: has_panel(obj) and not both_real(obj))
        fixed(f"  the modifier {what}", count)

    # With Clipping on, a point moved onto the middle comes back only with Ctrl + Z.
    obj = start_working()
    pull_bar(obj)
    pull_prongs(obj)
    outer = lambda co: co.x > HALF_WIDTH + ARM and co.z > BAND_TOP + EPS  # noqa: E731
    before = sorted(tuple(point) for point in live_points(obj))
    move(outer, -0.5)(obj)
    if sorted(tuple(point) for point in live_points(obj)) == before:
        common.fail("the points did not move onto the middle")
    obj, count = undo_until("points on the middle", lambda obj: sorted(tuple(p) for p in live_points(obj)) == before)
    finish(obj)
    fixed("  points moved all the way to the middle", count)

    # Clicked left in the Clipping step of the sword: one Ctrl + Z puts the edge back.
    sword = build_sword()
    with in_viewport():
        select_tip_edge(sword)
        did("Select")
        before = sorted(tuple(point) for point in live_points(sword))
        bpy.ops.transform.translate(value=(-0.3, 0, 0), constraint_axis=(True, False, False))
        did("Move")
    stopped = sorted({round(vert.co.x, 4) for vert in bmesh.from_edit_mesh(sword.data).verts if vert.select})
    sword, count = undo_until("the edge", lambda obj: sorted(tuple(p) for p in live_points(obj)) == before)
    proofs.append(expect("the edge of the Clipping step stops at x", stopped, [0]))
    proofs.append(expect("  and is back after so many times Ctrl + Z", count, 1))

    # An older trident keeps the name.
    trident = build_trident()
    old = bpy.data.objects.new("Old", trident.data.copy())
    bpy.context.scene.collection.objects.link(old)
    old.modifiers.new("Mirror", "MIRROR")
    for vert in old.data.vertices:
        if vert.co.x < HALF_WIDTH + EPS:
            vert.co.z = min(vert.co.z, BAND_TOP) + (PRONG if vert.co.z > BAND_TOP + EPS else 0) * 1.2
    trident.name = "New"
    old.name = NAME
    trident.name = NAME
    proofs.append(expect("a second trident is called", trident.name, f"{NAME}.001"))
    proofs.append(only_failures(lesson, "an old, unfinished trident beside the new one", {"top_parts": parts(1)}))
    with in_viewport():
        bpy.ops.object.select_all(action="DESELECT")
        bpy.data.objects[NAME].select_set(True)
        bpy.context.view_layer.objects.active = bpy.data.objects[NAME]
        bpy.ops.object.delete()
    trident.name = NAME
    proofs.append(passes(lesson, "  fixed by deleting the old one and renaming the new one"))
    return proofs


def levels(mesh, axis):
    return sorted({round(vert.co[axis], 3) + 0.0 for vert in mesh.vertices})


def open_edges(mesh):
    """How many edges have a face on one side only."""
    bm = bmesh.new()
    bm.from_mesh(mesh)
    found = sum(len(edge.link_faces) == 1 for edge in bm.edges)
    bm.free()
    return found


def expect(what, found, wanted):
    if found != wanted:
        common.fail(f"{what}: found {found}, expected {wanted}")
    return f"{what}: {found}"


def prove_steps(lesson):
    """Every step after the starter file, done in Blender and compared with its picture and its panel. Returns a summary line."""
    lines = from_starter(lesson)

    def sword():
        return bpy.data.objects["Half"]

    def try_clipping():
        """G, X and the mouse far to the left, and then the right-click that takes the move back."""
        bpy.ops.transform.translate(value=(-1, 0, 0), constraint_axis=(True, False, False))
        ends = [vert.co.x for vert in bmesh.from_edit_mesh(sword().data).verts if vert.select]
        expect("the edge stops at the middle, at x", ends, [0, 0])
        bpy.ops.ed.undo_push(message="Move")
        bpy.ops.ed.undo()

    lines.step(3).step(4).step(5, lambda: add_mirror(sword(), clipping=False)).step(6)
    lines.step(7, lambda: setattr(sword().modifiers["Mirror"], "use_clip", True)).step(8).step(9).step(10)
    lines.step(11, lambda: bpy.ops.mesh.select_all(action="DESELECT")).step(12, lambda: choose(band_end)).step(13)
    lines.step(14, lambda: choose(top_face("grip"))).step(15).step(16).step(17)
    lines.step(18, lambda: choose(lambda edge: all(tip_edge(vert.co) for vert in edge.verts), "edge")).step(19).step(20)
    lines.step(21, try_clipping).step(22).step(23).step(24, lambda: apply_mirror(sword())).step(25).step(26).step(27)
    return lines.all_after(2).line()


def prove_facts():
    """What the lesson says about the Mirror modifier, tried in this Blender. Returns summary lines."""
    half = build_half()
    facts = [
        expect(
            "a new Blender file starts Edit Mode in vertex, edge, face select",
            tuple(bpy.context.tool_settings.mesh_select_mode),
            (True, False, False),
        ),
        expect("the half is open: edges with a face on one side", open_edges(half.data), 6),
    ]
    mirror = add_mirror(half, clipping=False)
    mirror.use_clip = False
    facts += [
        expect("Add Modifier > Generate > Mirror adds a modifier called", mirror.name, "Mirror"),
        expect("  its Axis X, Y, Z", tuple(mirror.use_axis), (True, False, False)),
        expect("  its Bisect X, Y, Z", tuple(mirror.use_bisect_axis), (False, False, False)),
        expect("  its Flip X, Y, Z", tuple(mirror.use_bisect_flip_axis), (False, False, False)),
        expect("  its Mirror Object", mirror.mirror_object, None),
        expect("  its Merge and Merge distance", (mirror.use_mirror_merge, round(mirror.merge_threshold, 6)), (True, 0.001)),
        expect(
            "  shown in the viewport, in Edit Mode, on the cage",
            (mirror.show_viewport, mirror.show_in_editmode, mirror.show_on_cage),
            (True, True, False),
        ),
        expect("the mesh itself keeps its points with the modifier on", len(half.data.vertices), 12),
        expect("the mirrored block reaches from and to, across x", levels(shown_mesh(half), X), [-0.05, 0, 0.05]),
        expect("  and is closed: edges with a face on one side", open_edges(shown_mesh(half)), 0),
    ]
    # Clipping is off when the modifier is new. Asked before add_mirror sets it.
    half = build_half()
    with in_viewport():
        bpy.ops.object.modifier_add(type="MIRROR")
    facts.append(expect("  its Clipping", half.modifiers[0].use_clip, False))

    # The mirror stands at the origin, so it moves with the object and not with the mesh.
    half = build_mirrored()
    half.location = (2, 1, 0)
    half.rotation_euler.z = 0.5
    bpy.context.view_layer.update()
    facts.append(expect("moved and turned in Object Mode, open edges", open_edges(shown_mesh(half)), 0))

    # Other axes, and a second modifier.
    half = set_up(build_mirrored(), use_axis=(False, True, False))
    facts.append(expect("mirrored along Y, the block reaches across x", levels(shown_mesh(half), X), [0, 0.05]))
    half = set_up(build_mirrored(), use_axis=(False, False, True))
    facts.append(expect("mirrored along Z, the block reaches across z", levels(shown_mesh(half), Z), [-0.46, -0.4, 0, 0.4, 0.46]))
    half = build_mirrored()
    one = len(shown_mesh(half).polygons)
    add_mirror(half)
    facts.append(expect("faces with one and with two Mirror modifiers", (one, len(shown_mesh(half).polygons)), (16, 32)))

    # Clipping, with G and X.
    def after_move(clipping, pick, offset):
        obj = build_mirrored(clipping)
        move_points(obj, pick, offset)
        return levels(obj.data, X)

    outer = lambda co: co.x > HALF_WIDTH - EPS and co.z > BAND_TOP - EPS  # noqa: E731
    top_middle = lambda co: in_middle(co) and co.z > BAND_TOP - EPS  # noqa: E731
    facts += [
        expect("Clipping off: points in the middle moved 0.03 m along X end at", after_move(False, top_middle, (0.03, 0, 0)), [0, 0.03, 0.05]),
        expect("Clipping on: the same points stay at", after_move(True, top_middle, (0.03, 0, 0)), [0, 0.05]),
        expect("Clipping on: the same points pulled the other way stay at", after_move(True, top_middle, (-0.03, 0, 0)), [0, 0.05]),
        expect("Clipping off: outer points moved 0.1 m across the middle end at", after_move(False, outer, (-0.1, 0, 0)), [-0.05, 0, 0.05]),
        expect("Clipping on: the same points stop at", after_move(True, outer, (-0.1, 0, 0)), [0, 0.05]),
    ]
    obj = build_mirrored()
    move_points(obj, top_middle, (0, 0, 0.03))
    facts.append(expect("Clipping on: points in the middle still move up, to", levels(obj.data, Z)[-1], 0.49))
    obj = build_mirrored()
    move_points(obj, outer, (-HALF_WIDTH, 0, 0))
    move_points(obj, lambda co: co.z > BAND_TOP - EPS, (HALF_WIDTH, 0, 0))
    stuck = sorted({round(vert.co.x, 3) + 0.0 for vert in obj.data.vertices if vert.co.z > BAND_TOP - EPS})
    facts.append(expect("Clipping on: points moved onto the middle can't be moved back, they stay at", stuck, [0]))

    # Extruding a face that touches the middle.
    for clipping, wanted in ((True, 0), (False, 1)):
        obj = build_mirrored(clipping)
        extrude(obj, top_face("grip"), BLADE)
        walls = sum(all(in_middle(obj.data.vertices[index].co) for index in face.vertices) for face in obj.data.polygons)
        facts.append(expect(f"Clipping {'on' if clipping else 'off'}: faces in the middle after extruding the top", walls, wanted))

    # The sword and the trident, measured.
    sword = shown_mesh(build_sword())
    facts += [
        expect("the sword reaches across x", levels(sword, X), [-0.25, -0.05, 0, 0.05, 0.25]),
        expect("  and up to, in z", levels(sword, Z), [0, 0.4, 0.46, 1.16, 1.36]),
        expect("  its point is in the middle, at x", sorted({round(v.co.x, 3) + 0.0 for v in sword.vertices if v.co.z > 1.3}), [0]),
    ]
    trident = shown_mesh(build_trident())
    facts += [
        expect("the trident reaches across x", levels(trident, X), [-0.25, -0.15, -0.05, 0, 0.05, 0.15, 0.25]),
        expect("  and up to, in z", levels(trident, Z), [0, 0.4, 0.46, 0.96]),
    ]

    # Apply.
    sword = build_sword()
    with in_viewport():
        bpy.ops.object.mode_set(mode="EDIT")
        facts.append(expect("Apply can run in Edit Mode", bpy.ops.object.modifier_apply.poll(), False))
        bpy.ops.object.mode_set(mode="OBJECT")
        facts.append(expect("Apply can run in Object Mode", bpy.ops.object.modifier_apply.poll(), True))
    before = len(sword.data.vertices)
    apply_mirror(sword)
    facts += [
        expect("after Apply: modifiers left", len(sword.modifiers), 0),
        expect("  points before and after", (before, len(sword.data.vertices)), (20, 32)),
        expect("  open edges", open_edges(sword.data), 0),
    ]
    return facts


def time_checks(lesson):
    """How long the checks take on a trident with many faces. Returns a summary line."""
    trident = build_trident()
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
    return f"trident cut into {len(trident.data.polygons)} faces: {passed}/{total} checks pass in {seconds:.2f} s"


def main():
    lesson = common.load_lesson(LESSON_ID)
    starter = ASSETS / lesson["starter"]
    old_starter = starter.read_bytes() if starter.exists() else None
    # Old exports would hide a file this script no longer writes.
    for old in ASSETS.glob("*"):
        old.unlink()

    common.save_starter(starter, [build_half()])
    kept_starter = common.keep_if_same(starter, old_starter)
    build_file = ASSETS / "build.json"
    proofs = [*export_shapes(build_file), prove_steps(lesson), *prove_checks(lesson), *prove_fixes(lesson), *prove_facts(), time_checks(lesson), facts.opens_with_starter(lesson)]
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
