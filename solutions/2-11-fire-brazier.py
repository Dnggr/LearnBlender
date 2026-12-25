"""Builds the two braziers of the level 2 project, proves its checks work and exports its shapes.

The steps build one on a pillar. The exercise asks for one on four legs, so the first must fail it.

Run it with `npm run solutions -- 2-11`.
"""

import json
import sys
import tempfile
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))

import common  # noqa: E402

LESSON_ID = "2-11-fire-brazier"
ASSETS = common.repo_root() / "lessons" / "assets" / LESSON_ID
MAX_BUILD_BYTES = 60_000

HALF, BOTTOM, TOP = 0.4, 0.5, 0.8
RIM, BOWL_DEPTH = 0.1, 0.2
NECK, PILLAR, FOOT, SPREAD = 0.25, 0.4, 0.1, 2
CUTS, LEG = 3, 0.5
IRON = (0.16, 0.15, 0.15, 1.0)  # linear RGBA

UP, DOWN = Vector((0, 0, 1)), Vector((0, 0, -1))
SAME = 1e-4

CONTACT_DETAIL = "Rests on 1 place, needs 4"


def build_block():
    """Start a new scene holding only the starter block, floating above the ground."""
    common.reset_scene()
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for vert in bm.verts:
        x, y, z = vert.co
        vert.co = (x * 2 * HALF, y * 2 * HALF, BOTTOM + (z + 0.5) * (TOP - BOTTOM))
    mesh = bpy.data.meshes.new("Block")
    bm.to_mesh(mesh)
    bm.free()

    material = bpy.data.materials.new("Iron")
    shader = material.node_tree.nodes["Principled BSDF"]
    shader.inputs["Base Color"].default_value = IRON
    shader.inputs["Roughness"].default_value = 0.7
    material.diffuse_color = IRON  # the colour Solid shading shows
    mesh.materials.append(material)

    block = bpy.data.objects.new("Block", mesh)
    bpy.context.scene.collection.objects.link(block)
    bpy.context.view_layer.objects.active = block
    block.select_set(True)
    bpy.context.view_layer.update()
    return block


# What the keys in the lesson do, with the operators that they start.


def select_faces(obj, wanted, count):
    """Tab, 3, then click the faces for which `wanted(normal, centre)` is true."""
    if not obj.data.is_editmode:
        bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_mode(type="FACE")
    bpy.ops.mesh.select_all(action="DESELECT")
    bm = bmesh.from_edit_mesh(obj.data)
    for face in bm.faces:
        if wanted(face.normal, face.calc_center_median()):
            face.select_set(True)
    bmesh.update_edit_mesh(obj.data)
    selected = sum(face.select for face in bm.faces)
    if selected != count:
        common.fail(f"{selected} faces are selected, expected {count}")


def at_top(normal, center):
    return normal.dot(UP) > 0.99 and abs(center.z - TOP) < SAME


def at_bottom(normal, center):
    return normal.dot(DOWN) > 0.99 and abs(center.z - BOTTOM) < SAME


def in_corner(normal, center):
    return at_bottom(normal, center) and min(abs(center.x), abs(center.y)) > HALF / 2


def inset(width, individual=False):
    bpy.ops.mesh.inset(thickness=width, use_individual=individual)


def extrude(length):
    bpy.ops.mesh.extrude_region_move(
        TRANSFORM_OT_translate={
            "value": (0, 0, length),
            "orient_type": "NORMAL",
            "constraint_axis": (False, False, True),
        }
    )


def finish(obj, name):
    """Tab, then F2 and a name."""
    if obj.data.is_editmode:
        bpy.ops.object.mode_set(mode="OBJECT")
    obj.name = obj.data.name = name
    bpy.context.view_layer.update()
    return obj


def make_bowl(obj, faces=1, depth=BOWL_DEPTH, individual=False):
    select_faces(obj, at_top, faces)
    inset(RIM, individual)
    extrude(-depth)


# The steps, in order. Each shape is what all the actions up to it make.
STEPS = (
    ("block", lambda obj: None),
    ("rim", lambda obj: (select_faces(obj, at_top, 1), inset(RIM))),
    ("bowl", lambda obj: extrude(-BOWL_DEPTH)),
    ("neck", lambda obj: (select_faces(obj, at_bottom, 1), inset(NECK))),
    ("pillar", lambda obj: extrude(PILLAR)),
    ("longer", lambda obj: extrude(FOOT)),
    ("stand", lambda obj: bpy.ops.transform.resize(value=(SPREAD,) * 3)),
)
STAND = "stand"
LEGGED = "brazier"


def build_step(shape, name="Block"):
    obj = build_block()
    for step, act in STEPS:
        act(obj)
        if step == shape:
            return finish(obj, name)
    return common.fail(f"no step makes {shape}")


def cut_grid(obj):
    """Ctrl + R, 3, a click and a right-click, once in each direction."""
    finish(obj, obj.name)
    for axis in (0, 1):
        common.loop_cut(obj, axis, CUTS)


def build_brazier(depth=BOWL_DEPTH, legs=4, name="Brazier", cuts_first=False, individual=False):
    """The exercise. Hint 3 makes the bowl first, but cutting first has to work as well."""
    obj = build_block()
    if cuts_first:
        cut_grid(obj)
        make_bowl(obj, (CUTS + 1) ** 2, depth, individual)
    else:
        make_bowl(obj, 1, depth)
        cut_grid(obj)
    select_faces(obj, in_corner, 4)
    if legs < 4:
        select_faces(obj, lambda n, c: in_corner(n, c) and not (c.x > 0 and c.y > 0), legs)
    extrude(LEG)
    return finish(obj, name)


MODELS = {
    **{shape: (lambda shape=shape: build_step(shape)) for shape, _act in STEPS},
    LEGGED: build_brazier,
}


def square(half, height):
    """The four corners of a level square, anticlockwise seen from above."""
    return [Vector((x * half, y * half, height)) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))]


def stand_rings():
    """Each square of the brazier on a pillar, from the floor of the bowl round to the foot.

    For each shape: a square that a shape does not have yet lies on the one it grows from.
    """
    top, bottom = square(HALF, TOP), square(HALF, BOTTOM)
    inner, floor = square(HALF - RIM, TOP), square(HALF - RIM, TOP - BOWL_DEPTH)
    thick = HALF - NECK
    neck, low = square(thick, BOTTOM), square(thick, BOTTOM - PILLAR)
    ground = BOTTOM - PILLAR - FOOT
    end, foot = square(thick, ground), square(thick * SPREAD, ground)
    return {
        "block": (top, top, top, bottom, bottom, bottom, bottom),
        "rim": (inner, inner, top, bottom, bottom, bottom, bottom),
        "bowl": (floor, inner, top, bottom, bottom, bottom, bottom),
        "neck": (floor, inner, top, bottom, neck, neck, neck),
        "pillar": (floor, inner, top, bottom, neck, low, low),
        "longer": (floor, inner, top, bottom, neck, low, end),
        "stand": (floor, inner, top, bottom, neck, low, foot),
    }


# The faces between each two squares next to each other in stand_rings.
BANDS = ("bowl_walls", "rim", "sides", "under", "pillar", "foot_sides")


def build_shapes():
    """One mesh with both braziers, each shape on its vertices, and its groups of faces.

    The two have nothing in common but the bowl, so they are separate parts of the mesh.
    In a shape that shows one of them, the other is folded to a point.
    """
    rings = stand_rings()
    count = 4 * len(rings[STAND])
    faces, groups = [[0, 1, 2, 3]], {"floor": [0]}
    for ring, name in enumerate(BANDS):
        groups[name] = list(range(len(faces), len(faces) + 4))
        for corner in range(4):
            after = (corner + 1) % 4
            inside, outside = ring * 4, (ring + 1) * 4
            faces.append([inside + corner, outside + corner, outside + after, inside + after])
    groups["foot"] = [len(faces)]
    faces.append([count - 1, count - 2, count - 3, count - 4])

    legged = build_brazier().data
    bm = bmesh.new()
    bm.from_mesh(legged)
    weights = Vector((10000, 100, -1))
    bm.verts.sort(key=lambda vert: vert.co.dot(weights))
    bm.faces.sort(key=lambda face: face.calc_center_median().dot(weights))
    bm.to_mesh(legged)
    bm.free()
    groups["legged"] = list(range(len(faces), len(faces) + len(legged.polygons)))
    faces += [[count + index for index in face.vertices] for face in legged.polygons]

    middle = Vector((0, 0, (TOP + BOTTOM) / 2))
    corners = [vert.co.copy() for vert in legged.vertices]
    shapes = {
        name: [tuple(corner) for ring in squares for corner in ring]
        + [tuple(middle)] * len(corners)
        for name, squares in rings.items()
    }
    shapes[LEGGED] = [tuple(middle)] * count + [tuple(corner) for corner in corners]

    mesh = bpy.data.meshes.new("Shapes")
    mesh.from_pydata([(0, 0, 0)] * (count + len(corners)), [], faces)
    return mesh, shapes, groups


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
    return [
        *(
            f"shape {name} equals Blender's: "
            f"{common.assert_shape_matches(build, name, model().data)} faces"
            for name, model in MODELS.items()
        ),
        f"two exports of {path.name} are the same {len(written)} bytes",
    ]


def prove_checks(lesson):
    """Braziers on four legs pass, and the wrong models fail. Returns one line for each proof."""

    def passes(what):
        passed, total = common.summarize(common.assert_checks(lesson, expect_failed=[]))
        return f"{what}: {passed}/{total} checks pass"

    def only(what, rule, detail):
        return common.assert_only_failure(lesson, what, rule, detail)

    def fails(what, rules):
        results = common.assert_checks(lesson, expect_failed=rules)
        said = "; ".join(f"{r['rule']}: {r['detail']}" for r in results if not r["ok"])
        return f"{what}: fails {said}"

    build_brazier()
    proofs = [passes("brazier, bowl first")]
    build_brazier(cuts_first=True)
    proofs.append(passes("brazier, cuts first"))

    # Copying the steps must not be enough to pass the exercise.
    build_step(STAND, "Brazier")
    proofs.append(only("the one on a pillar", "ground_contacts", CONTACT_DETAIL))
    build_brazier(legs=3)
    proofs.append(only("three legs", "ground_contacts", "Rests on 3 places, needs 4"))
    build_brazier(depth=0.05)
    proofs.append(only("shallow bowl", "panel_depth", "The panel is 0.050 m deep, needs 0.200 m"))
    build_brazier(cuts_first=True, individual=True)
    # The squares are 0.2 m wide, so a border of 0.1 m leaves nothing of them.
    proofs.append(
        fails("a border in every square", ["no_doubled_vertices", "sunken_panels", "panel_depth"])
    )
    build_brazier(depth=-0.2)
    proofs.append(fails("a tower and no bowl", ["sunken_panels", "panel_depth"]))

    obj = build_brazier()
    obj.data.flip_normals()
    # The other rules may fail too, because they judge what points up or down.
    wrong = [r["rule"] for r in common.run_checks(bpy.context, lesson) if not r["ok"]]
    if "faces_outward" not in wrong:
        common.fail(f"inside out only fails {wrong}")
    proofs.append(f"inside out: fails {', '.join(wrong)}")
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.normals_make_consistent(inside=False)
    finish(obj, "Brazier")
    proofs.append(passes("the same after A and Shift + N"))

    obj = build_brazier()
    lowest = min(vert.co.z for vert in obj.data.vertices)
    select_faces(obj, lambda n, c: n.dot(DOWN) > 0.99 and abs(c.z - lowest) < SAME, 4)
    extrude(0)
    finish(obj, "Brazier")
    proofs.append(fails("a cancelled extrude at the end", ["no_doubled_vertices"]))
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.remove_doubles()
    finish(obj, "Brazier")
    proofs.append(passes("the same after A, M and By Distance"))
    return proofs


def check_hotspots(lesson):
    """Returns how many hotspots each shape in the steps and the goal has."""
    shown = common.lesson_models(lesson)
    unknown = {*shown, lesson["exerciseModel"]} - MODELS.keys()
    if unknown:
        common.fail(f"the lesson names shapes that are not built: {', '.join(sorted(unknown))}")
    return {
        model: common.assert_hotspots_on_surface(lesson, model, MODELS[model](), max_distance=0.001)
        for model in sorted(shown)
    }


def main():
    lesson = common.load_lesson(LESSON_ID)
    starter = ASSETS / lesson["starter"]
    old_starter = starter.read_bytes() if starter.exists() else None

    common.save_starter(starter, [build_block()])
    kept_starter = common.keep_if_same(starter, old_starter)
    build_file = ASSETS / "build.json"
    proofs = [*export_shapes(build_file), *prove_checks(lesson)]
    on_surface = check_hotspots(lesson)

    common.remove_others(ASSETS, {starter, build_file})
    print(f"\nLesson {LESSON_ID}")
    print("  the starter is saved with nothing selected")
    for proof in proofs:
        print(f"  {proof}")
    for model, count in on_surface.items():
        print(f"  hotspots on the surface of {model}: {count}")
    print(f"  {'kept' if kept_starter else 'wrote'} {starter.name}: {starter.stat().st_size} bytes")
    print(f"  wrote {build_file.name}: {build_file.stat().st_size} bytes")


main()
