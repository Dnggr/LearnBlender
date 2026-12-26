"""Builds the brazier and the crate of lesson 3-07, follows the plan, proves the checks and exports the shapes.

Both models are those of lesson 3-01, read from its starter file. The unwrap and the bake are Blender's own.
solutions/painting.py paints, because a script has no mouse.

Run it with `node scripts/run-blender.mjs solutions/3-07-textured-props.py`, then `npm run sync`.
"""

import json
import math
import sys
import tempfile
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))

import common  # noqa: E402
import facts  # noqa: E402
from blearn import rules  # noqa: E402
from painting import Canvas, new_slot, save_all_images  # noqa: E402

LESSON_ID = "3-07-textured-props"
ASSETS = common.repo_root() / "lessons" / "assets" / LESSON_ID
MODELS_OF = common.repo_root() / "lessons" / "assets" / "3-01-material-nodes" / "starter.blend"
MAX_BUILD_BYTES = 180_000

SIZE, SMALL = 1024, 256
IRON, BRONZE, EMBERS = "#70757D", "#A8703A", "#D9481C"
DARK, LIGHT = "#5A3417", "#A86F3C"

# Radius and height of the rings of the brazier where a seam runs: the lower edge of the foot, the end of
# the foot, the end of the stem, the outer and the inner edge of the rim, and the floor of the bowl.
RINGS = ((0.34, 0.0), (0.13, 0.18), (0.09, 0.62), (0.5, 1.1), (0.42, 1.1), (0.24, 0.84))
# The two rings that Alt + Click does not go round, because three faces close them.
ENDS = (0, 5)
ALT_RINGS = (1, 2, 3, 4)
CRATE = 0.8

# The parts of the picture that are objects in Blender.
OBJECTS = {"brazier": ["foot", "stem", "bowl", "rim", "inside", "under", "floor"], "crate": ["crate_faces"]}

# The shape that the page shows after each step.
STAGES = {
    "s1": "start", "s2": "cut", "s3": "marked", "s4": "marked", "s5": "iron", "s6": "painted",
    "s7": "embers", "s8": "crate_marked", "s9": "wood", "s10": "baked", "s11": "baked",
}  # fmt: skip


# The models.


def build_starter():
    common.reset_scene()
    with bpy.data.libraries.load(str(MODELS_OF)) as (_there, here):
        here.objects = ["Brazier", "Crate"]
    for obj in here.objects:
        bpy.context.scene.collection.objects.link(obj)
    bpy.context.view_layer.update()
    return here.objects


def ring_of(at):
    """Which of the rings a corner of the brazier lies on, or None."""
    return next((ring for ring, (radius, z) in enumerate(RINGS) if math.hypot(math.hypot(at.x, at.y) - radius, at.z - z) < 1e-3), None)


def part_of(face):
    """The part of the brazier that a face belongs to."""
    heights = {round(vert.z, 3) for vert in face}
    if len(heights) == 1 and heights != {1.1}:
        return "under" if heights == {0} else "floor"
    middle = sum(face, Vector((0, 0, 0))) / len(face)
    out, z = math.hypot(middle.x, middle.y), middle.z
    if z < 0.18:
        return "foot"
    if z < 0.62:
        return "stem"
    if abs(z - 1.1) < 1e-3:
        return "rim"
    # The wall inside the bowl is steeper and lies nearer to the middle.
    return "inside" if z > 0.84 and out < 0.24 + (z - 0.84) * 0.18 / 0.26 + 1e-3 else "bowl"


def parts_of(brazier):
    corners = [vertex.co for vertex in brazier.data.vertices]
    parts = {}
    for face in brazier.data.polygons:
        parts.setdefault(part_of([corners[vertex] for vertex in face.vertices]), []).append(face.index)
    sizes = {name: len(faces) for name, faces in parts.items()}
    if sizes != {"foot": 16, "stem": 8, "bowl": 24, "rim": 8, "inside": 8, "under": 3, "floor": 3}:
        common.fail(f"the parts of the brazier are {sizes}")
    return parts


def brazier_seam(a, b, rings=range(len(RINGS)), upright=True):
    """Whether the plan marks the edge from a to b: six rings and one line from the foot up into the bowl."""
    if ring_of(a) is not None and ring_of(a) == ring_of(b):
        # A line across the floor or the underside has its ends further apart than a side of the ring.
        side = 2 * RINGS[ring_of(a)][0] * math.sin(math.pi / 8)
        return ring_of(a) in rings and (a - b).length < side + 1e-3
    turned = [math.degrees(math.atan2(at.y, at.x)) for at in (a, b)]
    return upright and all(abs(angle + 67.5) < 0.1 for angle in turned)


def crate_seam(a, b):
    """The cuts of lesson 3-03: the four upright edges, and the lower ones except the one in front."""
    outer = all(sum(abs(abs(value) - CRATE / 2) < 1e-4 for value in (at.x, at.y, at.z - CRATE / 2)) == 3 for at in (a, b))
    if not outer:
        return False
    return abs(a.z - b.z) > 0.1 or (max(a.z, b.z) < 0.01 and max(a.y, b.y) > 0)


# The plan.


def mark(obj, is_seam):
    """Selects these edges and marks them with Ctrl + E > Mark Seam."""
    facts.click(obj)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_mode(type="EDGE")
    bpy.ops.mesh.select_all(action="DESELECT")
    bm = bmesh.from_edit_mesh(obj.data)
    for edge in bm.edges:
        if is_seam(*(vert.co for vert in edge.verts)):
            edge.select_set(True)
    bmesh.update_edit_mesh(obj.data)
    with facts.in_viewport():
        bpy.ops.mesh.mark_seam(clear=False)
    bpy.ops.object.mode_set(mode="OBJECT")


def unwrap(obj, method="ANGLE_BASED"):
    """A, then U > Unwrap Angle Based."""
    facts.click(obj)
    bpy.ops.object.mode_set(mode="EDIT")
    with facts.in_viewport():
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.unwrap(method=method)
    bpy.ops.object.mode_set(mode="OBJECT")


def paint_brazier(brazier, seen=lambda step, canvas: None, bronze=("foot", "rim")):
    image = new_slot(brazier, "Brazier paint", IRON, SIZE)
    canvas = Canvas(brazier, SIZE, IRON)
    material = brazier.active_material
    material.name = "Iron"
    material.node_tree.nodes["Principled BSDF"].inputs["Metallic"].default_value = 1
    seen("s5", canvas)
    parts = parts_of(brazier)
    for part in bronze:
        canvas.paint(BRONZE, parts[part])
    canvas.fill_image(image)
    seen("s6", canvas)
    bpy.ops.object.mode_set(mode="OBJECT")
    return image


def add_embers(brazier):
    facts.click(brazier)
    bpy.ops.object.material_slot_add()
    material = bpy.data.materials.new("Embers")
    brazier.material_slots[1].material = material
    material.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*common.linear_of(EMBERS)[:3], 1)
    parts = parts_of(brazier)
    for face in (*parts["floor"], *parts["inside"]):
        brazier.data.polygons[face].material_index = 1


def add_wood(crate):
    material = bpy.data.materials.new("Wood")
    crate.data.materials.append(material)
    tree = material.node_tree
    shader = tree.nodes["Principled BSDF"]
    shader.inputs["Roughness"].default_value = 0.8
    wave, ramp = tree.nodes.new("ShaderNodeTexWave"), tree.nodes.new("ShaderNodeValToRGB")
    wave.bands_direction = "Z"
    wave.inputs["Distortion"].default_value = 5
    for stop, color in zip(ramp.color_ramp.elements, (DARK, LIGHT)):
        stop.color = (*common.linear_of(color)[:3], 1)
    tree.links.new(wave.outputs["Color"], ramp.inputs["Factor"])
    tree.links.new(ramp.outputs["Color"], shader.inputs["Base Color"])
    return material


def bake_crate(crate):
    tree = crate.active_material.node_tree
    node = tree.nodes.new("ShaderNodeTexImage")
    node.image = bpy.data.images.new("Crate baked", SIZE, SIZE)
    tree.nodes.active = node
    scene = bpy.context.scene
    scene.render.engine, scene.cycles.samples = "CYCLES", 16
    bake = scene.render.bake
    bake.use_pass_direct = bake.use_pass_indirect = False
    facts.click(crate)
    if bpy.ops.object.bake(type="DIFFUSE") != {"FINISHED"}:
        common.fail("Blender did not bake the crate")
    tree.links.new(node.outputs["Color"], tree.nodes["Principled BSDF"].inputs["Base Color"])
    return node.image


def follow_steps(seen=lambda step, brazier, crate, canvas=None: None, until="s11"):
    """The plan up to one of its steps. `seen` is called after each."""
    brazier, crate = build_starter()
    steps = list(STAGES)
    last = steps.index(until)

    def done(step, canvas=None):
        seen(step, brazier, crate, canvas)
        return steps.index(step) >= last

    if done("s1"):
        return brazier, crate
    mark(brazier, lambda a, b: brazier_seam(a, b, rings=ALT_RINGS))
    if done("s2"):
        return brazier, crate
    mark(brazier, lambda a, b: brazier_seam(a, b, rings=ENDS, upright=False))
    if done("s3"):
        return brazier, crate
    unwrap(brazier)
    if done("s4"):
        return brazier, crate
    paint_brazier(brazier, done)
    if last <= steps.index("s6"):
        return brazier, crate
    add_embers(brazier)
    if done("s7"):
        return brazier, crate
    mark(crate, crate_seam)
    unwrap(crate)
    if done("s8"):
        return brazier, crate
    add_wood(crate)
    if done("s9"):
        return brazier, crate
    bake_crate(crate)
    if done("s10"):
        return brazier, crate
    save_all_images()
    done("s11")
    return brazier, crate


# The shapes for the picture.


def build_shapes():
    paints, images, uvs = {}, {}, {}
    colors = {}

    def seen(step, brazier, crate, canvas=None):
        shape = STAGES[step]
        if step in ("s5", "s6"):
            look = {"metallic": 1, "roughness": 0.5}
            colors.update({name: {"color": canvas.color_of(faces), **look} for name, faces in parts_of(brazier).items()})
            paints[shape] = dict(colors)
        elif step == "s7":
            real = common.paint_of(brazier.material_slots[0].material, brazier, image="brazier", uv="map")
            wanted = {key: value for key, value in colors["stem"].items() if key != "color"}
            if {key: value for key, value in real.items() if key in wanted} != wanted:
                common.fail(f"the iron of the brazier is {real}, and the site shows {wanted}")
            colors["floor"] = colors["inside"] = common.paint_of(brazier.material_slots[1].material)
            paints[shape] = paints[STAGES["s8"]] = dict(colors)
        elif step == "s9":
            paints[shape] = {**colors, "crate_faces": common.paint_of(crate.active_material, crate)}
        elif step == "s10":
            images["crate"] = common.picture_of(common.pixels_of(crate.active_material.node_tree.nodes["Image Texture"].image), SMALL)
            paints[shape] = {**colors, "crate_faces": common.paint_of(crate.active_material, crate, image="crate", uv="map")}

    brazier, crate = follow_steps(seen)
    uvs["map"] = [*common.uvs_of(brazier.data), *common.uvs_of(crate.data)]
    groups = parts_of(brazier)
    first = [vertex.co.copy() for vertex in brazier.data.vertices]
    alone = [vertex.co.copy() for vertex in crate.data.vertices]
    beside = [at + crate.location for at in alone]
    faces = [list(face.vertices) for face in brazier.data.polygons]
    groups["crate_faces"] = list(range(len(faces), len(faces) + len(crate.data.polygons)))
    faces += [[len(first) + vertex for vertex in face.vertices] for face in crate.data.polygons]
    mesh = bpy.data.meshes.new("Parts")
    mesh.from_pydata([tuple(at) for at in (*first, *beside)], [], faces)
    mesh.update()
    seams = {"upright": [], "rings": [], "ends": [], "crate_seams": []}
    for edge in mesh.edges:
        ends = list(edge.vertices)
        if max(ends) < len(first):
            a, b = (first[vertex] for vertex in ends)
            for name, which in (("upright", {"rings": ()}), ("rings", {"rings": ALT_RINGS, "upright": False}), ("ends", {"rings": ENDS, "upright": False})):
                if brazier_seam(a, b, **which):
                    seams[name].append(edge.index)
        elif crate_seam(*(alone[vertex - len(first)] for vertex in ends)):
            seams["crate_seams"].append(edge.index)
    # Both models stand there all the time. The stages differ in their seams and in what the faces look like.
    shapes = {shape: [*first, *beside] for shape in dict.fromkeys(STAGES.values())}
    more = {"paints": paints, "images": images, "uvs": uvs, "edge_groups": seams, "objects": OBJECTS}
    more["seams"] = {"cut": ["upright", "rings"], "marked": ["upright", "rings", "ends"], "crate_marked": list(seams)}
    return (mesh, shapes, groups), more


def in_scene(*objects):
    """The meshes of some objects as one, with their corners where they are in the scene."""
    bm = bmesh.new()
    for obj in objects:
        part = obj.data.copy()
        part.transform(obj.matrix_world)
        bm.from_mesh(part)
    mesh = bpy.data.meshes.new("Scene")
    bm.to_mesh(mesh)
    bm.free()
    return mesh


def export_shapes(path, lesson):
    parts, more = build_shapes()
    common.export_build(path, *parts, **more)
    written = path.read_bytes()
    with tempfile.TemporaryDirectory() as folder:
        again = Path(folder) / path.name
        parts, more = build_shapes()
        common.export_build(again, *parts, **more)
        if again.read_bytes() != written:
            common.fail(f"{path.name} differs between two exports of the same model")
    if len(written) > MAX_BUILD_BYTES:
        common.fail(f"{path.name} is {len(written)} bytes, the limit is {MAX_BUILD_BYTES}")
    build = json.loads(written)
    shown = {step["id"]: step["model"] for step in lesson["steps"]}
    if shown != STAGES:
        common.fail(f"the steps show {shown}, expected {STAGES}")
    count = seams = 0
    for step in ("s2", "s4", "s8"):
        both = in_scene(*follow_steps(until=step))
        count += common.assert_shape_matches(build, STAGES[step], both)
        seams += common.assert_seams(build, STAGES[step], both)
    proofs = [
        f"shapes {STAGES['s2']}, {STAGES['s4']} and {STAGES['s8']} equal Blender's: {count} faces, {seams} seams",
        f"two exports of {path.name} are the same {len(written)} bytes",
    ]
    steps = {step["id"]: step for step in lesson["steps"]}
    names = {"brazier": "Brazier", "crate": "Crate"}

    def selected(step, *_models):
        # In Edit Mode and in Texture Paint, the picture says something else.
        if steps[step]["mode"] == "object" and step != "s1":
            proofs.append(common.assert_objects_selected(steps[step], names, f"step {step}"))

    follow_steps(selected)
    load_starter()
    proofs.append(common.assert_objects_selected(steps["s1"], names, "step s1, after the button"))
    return build, proofs


def load_starter():
    """What Load starter file does in Blender's own new file, without its cube."""
    bpy.ops.wm.read_factory_settings()
    bpy.data.objects.remove(bpy.data.objects["Cube"])
    with bpy.data.libraries.load(str(ASSETS / "starter.blend")) as (there, here):
        here.objects = there.objects
    for obj in here.objects:
        bpy.context.collection.objects.link(obj)
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj


# The exercise.


def failing(lesson) -> dict:
    """What fails now: the object and the rule, with the message."""
    results = common.run_checks(bpy.context, lesson)
    # When a name is missing, only the first check says what to do.
    if any(not result["ok"] and not result["hint"] and not result["detail"].startswith("No object named") for result in results):
        common.fail(f"a check fails without a hint: {results}")
    return {
        f"{check.get('name', 'both')} {check['rule']}": result["detail"]
        for check, result in zip(lesson["checks"], results, strict=True)
        if not result["ok"]
    }


def fails(lesson, what, **details) -> str:
    """Exactly these checks fail. The keys are written as Brazier__uv_seams."""
    found = failing(lesson)
    wanted = {key.replace("__", " "): detail for key, detail in details.items()}
    if set(found) != set(wanted) or any(detail is not None and found[key] != detail for key, detail in wanted.items()):
        common.fail(f"{what} says\n  {json.dumps(found, indent=1)}\nexpected\n  {json.dumps(wanted, indent=1)}")
    return f"{what}: fails " + "; ".join(f"{key}: {detail}" for key, detail in found.items())


def add_other_brazier(sides=12):
    """A brazier of the learner's own: another number of sides, other sizes, a ring on the stem."""
    rings = ((0.4, 0), (0.4, 0.1), (0.1, 0.2), (0.1, 0.45), (0.15, 0.5), (0.1, 0.55), (0.1, 0.7), (0.55, 1.0), (0.55, 1.2), (0.45, 1.2), (0.3, 0.9))
    bm = bmesh.new()
    rows = [[bm.verts.new((r * math.cos(math.tau * i / sides), r * math.sin(math.tau * i / sides), z)) for i in range(sides)] for r, z in rings]
    for low, high in zip(rows, rows[1:]):
        for i in range(sides):
            bm.faces.new((low[i], low[(i + 1) % sides], high[(i + 1) % sides], high[i]))
    bm.faces.new(rows[0][::-1])
    bm.faces.new(rows[-1])
    for i in range(sides):
        for row in (0, 2, 6, 8, 9, 10):
            bm.edges.get((rows[row][i], rows[row][(i + 1) % sides])).seam = True
    for low, high in zip(rows, rows[1:]):
        bm.edges.get((low[0], high[0])).seam = True
    mesh = bpy.data.meshes.new("Brazier")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new("Brazier", mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj, 2 * sides


def prove_correct(lesson):
    proofs = [facts.passes(lesson, "the finished plan")] if follow_steps() else []
    bpy.ops.object.mode_set(mode="EDIT")
    proofs.append(facts.passes(lesson, "in Edit Mode"))
    bpy.ops.object.mode_set(mode="OBJECT")

    brazier, _crate = follow_steps()
    bpy.data.objects.remove(brazier)
    own, foot = add_other_brazier()
    facts.click(own)
    unwrap(own)
    image = new_slot(own, "Own paint", "#30343C", SIZE)
    canvas = Canvas(own, SIZE, "#30343C")
    canvas.paint("#C09040", range(foot))
    canvas.fill_image(image)
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.material_slot_add()
    own.material_slots[1].material = bpy.data.materials.new("Coal")
    own.data.polygons[-1].material_index = 1
    save_all_images()
    proofs.append(facts.passes(lesson, "with a brazier of 12 sides that the learner built"))

    brazier, crate = follow_steps(until="s8")
    image = new_slot(crate, "Crate paint", "#8A5A32", SIZE)
    canvas = Canvas(crate, SIZE, "#8A5A32")
    canvas.paint("#50555C", [face.index for face in crate.data.polygons if len(crate.data.polygons) and face.area < 0.06])
    canvas.fill_image(image)
    bpy.ops.object.mode_set(mode="OBJECT")
    save_all_images()
    proofs.append(facts.passes(lesson, "with a crate that is painted and not baked"))
    return proofs


NO_MATERIAL = '"{}" has no material on its faces, so there is nothing to look at yet'
NO_MAP = '"{}" has no UV map yet'


def nothing_on(name) -> dict:
    message = NO_MATERIAL.format(name)
    return {f"{name}__{rule}": message for rule in ("image_on_color", "painted_colors", "image_own", "image_kept")}


def prove_wrong(lesson):
    proofs = []
    # Every stage of the plan before the last one fails.
    left = []
    for step in list(STAGES)[:-1]:
        follow_steps(until=step)
        if bpy.context.object and bpy.context.object.mode != "OBJECT":
            bpy.ops.object.mode_set(mode="OBJECT")
        left.append(len(failing(lesson)))
    if sorted(left, reverse=True) != left or left[-1] == 0:
        common.fail(f"the stages of the plan fail {left} checks")
    proofs.append(f"the stages before the last one fail {', '.join(map(str, left))} checks")

    follow_steps(until="s10")
    unsaved = 'The picture "{}" has changes that are not saved'
    proofs.append(
        fails(lesson, "nothing saved", Brazier__image_kept=unsaved.format("Brazier paint"), Crate__image_kept=unsaved.format("Crate baked"))
    )

    follow_steps()
    bpy.data.objects["Brazier"].name = "Old"
    proofs.append(fails(lesson, "no brazier", both__objects_named=None, **{f"Brazier__{rule}": None for rule in BRAZIER_RULES}))

    brazier, crate = follow_steps()
    crate.data.materials.clear()
    crate.data.materials.append(brazier.material_slots[0].material)
    proofs.append(
        fails(
            lesson,
            "the iron of the brazier on the crate",
            Brazier__image_own='"Crate" uses the picture "Brazier paint" too',
            Crate__image_own='"Brazier" uses the picture "Brazier paint" too',
        )
    )

    brazier, _crate = follow_steps()
    brazier.data.materials.pop(index=1)
    proofs.append(fails(lesson, "without embers", Brazier__material_slots='"Brazier" has 1 material slot, needs 2'))

    brazier, _crate = follow_steps()
    for face in brazier.data.polygons:
        face.material_index = 0
    proofs.append(fails(lesson, "embers that are not assigned", Brazier__material_slots_used='No face uses "Embers", in slot 2 from the top'))

    _brazier, crate = follow_steps()
    facts.click(crate)
    bpy.ops.object.mode_set(mode="EDIT")
    with facts.in_viewport():
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.reset()
    bpy.ops.object.mode_set(mode="OBJECT")
    proofs.append(fails(lesson, "Reset on the crate", Crate__uv_seams=None, Crate__uv_no_overlap=None))

    brazier, _crate = build_starter()
    mark(brazier, lambda a, b: brazier_seam(a, b, rings=()))
    unwrap(brazier)
    found = failing(lesson)
    proofs.append(facts.expect("a brazier with only the upright cut fails uv_stretch", "Brazier uv_stretch" in found, True))
    return proofs


BRAZIER_RULES = (
    "uv_seams", "uv_stretch", "uv_no_overlap", "uv_inside", "image_on_color",
    "painted_colors", "image_own", "material_slots", "material_slots_used", "image_kept",
)  # fmt: skip


def prove_facts(lesson):
    """What the plan says about Blender that no lesson before it says."""
    expect = facts.expect
    listed = tuple(check["rule"] for check in lesson["checks"] if check.get("name") == "Brazier")
    expect("the checks of the brazier", listed, BRAZIER_RULES)
    # Alt + Click on an upright edge follows it from the foot over the rim into the bowl.
    brazier, _crate = build_starter()
    parts = parts_of(brazier)
    facts.click(brazier)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_mode(type="EDGE")
    proofs = []

    def loop(start):
        bm = bmesh.from_edit_mesh(brazier.data)
        bm.edges.ensure_lookup_table()
        number = next(edge.index for edge in bm.edges if start(*(vert.co for vert in edge.verts)))
        with facts.in_viewport():
            bpy.ops.mesh.loop_select(object_index=0, edge_index=number)
        bm = bmesh.from_edit_mesh(brazier.data)
        return {edge.index for edge in bm.edges if edge.select}

    def planned(**which):
        bm = bmesh.from_edit_mesh(brazier.data)
        return {edge.index for edge in bm.edges if brazier_seam(*(vert.co for vert in edge.verts), **which)}

    upright = loop(lambda a, b: brazier_seam(a, b, rings=()) and min(a.z, b.z) > 0.1 and max(a.z, b.z) < 0.7)
    proofs.append(expect("Alt + Click on an upright edge gives the line of the plan", upright == planned(rings=()), True))
    for ring in ALT_RINGS:
        found = loop(lambda a, b, ring=ring: brazier_seam(a, b, rings=(ring,), upright=False))
        expect(f"Alt + Click on ring {ring}", found == planned(rings=(ring,), upright=False), True)
    proofs.append("Alt + Click on an edge of each of the four rings gives that ring")
    for ring, part in zip(ENDS, ("under", "floor")):
        found = loop(lambda a, b, ring=ring: brazier_seam(a, b, rings=(ring,), upright=False))
        expect(f"Alt + Click goes round the {part}", found == planned(rings=(ring,), upright=False), False)
        bpy.ops.mesh.select_mode(type="FACE")
        bm = bmesh.from_edit_mesh(brazier.data)
        for face in bm.faces:
            face.select_set(face.index in parts[part])
        bmesh.update_edit_mesh(brazier.data)
        with facts.in_viewport():
            bpy.ops.mesh.region_to_loop()
        bm = bmesh.from_edit_mesh(brazier.data)
        found = {edge.index for edge in bm.edges if edge.select}
        proofs.append(expect(f"Boundary of Selected goes round the {part}", found == planned(rings=(ring,), upright=False), True))
        bpy.ops.mesh.select_mode(type="EDGE")
    expect("the menu has it", "Boundary of Selected" in facts.menu_rows("VIEW3D_MT_edit_mesh_select_loops"), True)
    bpy.ops.object.mode_set(mode="OBJECT")

    follow_steps()
    for name, pieces in (("Brazier", 7), ("Crate", 1)):
        _passed, detail = rules.uv_seams(bpy.context, name, at_most=0)
        proofs.append(expect(f"pieces of the {name}", detail, f"The seams cut the model into {pieces} pieces, needs 0 or fewer"))

    # More, from the floor of the bowl.
    facts.click(brazier := bpy.data.objects["Brazier"])
    parts = parts_of(brazier)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_mode(type="FACE")
    bm = bmesh.from_edit_mesh(brazier.data)
    for face in bm.faces:
        face.select_set(face.index in parts["floor"])
    bmesh.update_edit_mesh(brazier.data)
    bpy.ops.mesh.select_more()
    bpy.ops.object.mode_set(mode="OBJECT")
    found = sorted(face.index for face in brazier.data.polygons if face.select)
    proofs.append(expect("Ctrl + Numpad + adds the wall to the floor", found == sorted([*parts["floor"], *parts["inside"]]), True))

    # With the paint mask on, L stops at a seam.
    brazier, _crate = follow_steps(until="s5")
    parts = parts_of(brazier)
    if brazier.mode != "TEXTURE_PAINT":
        bpy.ops.object.mode_set(mode="TEXTURE_PAINT")
    brazier.data.use_paint_mask = True
    for part in ("foot", "rim"):
        brazier.data.polygons.foreach_set("select", [face.index == parts[part][0] for face in brazier.data.polygons])
        with facts.in_viewport():
            bpy.ops.paint.face_select_linked()
        expect(f"L on the {part}", sorted(face.index for face in brazier.data.polygons if face.select), sorted(parts[part]))
    proofs.append("L with the paint mask on takes the whole foot or the whole rim, and stops at the seams")
    bpy.ops.object.mode_set(mode="OBJECT")
    return proofs


def main():
    lesson = common.load_lesson(LESSON_ID)
    ASSETS.mkdir(parents=True, exist_ok=True)
    starter = ASSETS / lesson["starter"]
    old_starter = starter.read_bytes() if starter.exists() else None
    # Old exports would hide a file this script no longer writes.
    for old in ASSETS.glob("*"):
        old.unlink()
    common.save_starter(starter, build_starter())
    kept_starter = common.keep_if_same(starter, old_starter)
    build_file = ASSETS / "build.json"
    build, proofs = export_shapes(build_file, lesson)
    proofs += [*prove_correct(lesson), *prove_wrong(lesson), *prove_facts(lesson)]
    common.reset_scene()
    on_surface = facts.check_hotspots(lesson, build)

    print(f"\nLesson {LESSON_ID}")
    for proof in proofs:
        print(f"  {proof}")
    for model, count in on_surface.items():
        print(f"  hotspots on the surface of {model}: {count}")
    print(f"  {'kept' if kept_starter else 'wrote'} {starter.name}: {starter.stat().st_size} bytes")
    print(f"  wrote {build_file.name}: {build_file.stat().st_size} bytes")


# Lesson 4-04 uses the finished props, so it imports this file.
if __name__ == "__main__":
    main()
