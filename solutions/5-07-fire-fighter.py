"""Builds the fire fighter of lesson 5-07 and another one for its exercise, proves the checks and exports both.

Run it with `node scripts/run-blender.mjs solutions/5-07-fire-fighter.py`, then `npm run sync`.
"""

import json
import math
import re
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix

sys.path.insert(0, str(Path(__file__).resolve().parent))

import common  # noqa: E402
import facts  # noqa: E402
import fighter  # noqa: E402
import growing  # noqa: E402
import sculpting  # noqa: E402
import studio  # noqa: E402
from replay import Replay, choose, cut  # noqa: E402

LESSON_ID = "5-07-fire-fighter"
MIRRORED = (
    "waist", "hips", "shoulders", "torso", "leg_inset", "thigh", "leg", "boot_plain", "boots", "shoulder_out", "shoulder", "arm", "hand",
    "neck_in", "neck", "jaw", "cheeks", "head", "eyes", "flame_1", "flame_2", "flame",
)
# The color of the faces at the ends, which are groups of their own because the steps show them selected.
ENDS = {"sole": "boots", "toes": "boots", "fist": "gloves", "top": "flame", "eye": "eyes"}
GLOW = 1.2


def paint_of(part):
    """The site draws no light that comes out of a face, so fire and eyes only have their color there."""
    return {"color": fighter.COLORS[ENDS.get(part, part)], "metallic": 0, "roughness": 0.8}


def dressed(obj, groups):
    """A material for each color, and the faces that wear it."""
    names = {}
    for part, faces in groups.items():
        color = fighter.COLORS[part]
        if color not in names:
            material = bpy.data.materials.new(part.capitalize())
            shader = material.node_tree.nodes["Principled BSDF"]
            shader.inputs["Base Color"].default_value = common.linear_of(color)
            shader.inputs["Roughness"].default_value = 0.8
            if part in ("hair", "flame", "eyes"):
                shader.inputs["Emission Color"].default_value = common.linear_of(color)
                shader.inputs["Emission Strength"].default_value = GLOW
            obj.data.materials.append(material)
            names[color] = len(obj.data.materials) - 1
        for number in faces:
            obj.data.polygons[number].material_index = names[color]
    return obj


def layered(layers, grown, prefix=""):
    """The half and what the mirror makes of it, as two layers with the same groups."""
    half, groups = grown.mesh("flame"), grown.split_groups()
    layers.add(prefix + "half", half, {prefix + name: faces for name, faces in groups.items()}, core=(0, 0, 1))
    other = half.copy()
    other.data = half.data.copy()
    other.data.flip_normals()
    for vert in other.data.vertices:
        vert.co.x *= -1
    bpy.context.scene.collection.objects.link(other)
    # Flipping turns each ring of corners round, and the faces keep their order.
    layers.add(prefix + "copy", other, {f"{prefix}copy_{name}": faces for name, faces in groups.items()}, core=(0, 0, 1))
    return groups


def flipped(points):
    return [(-x, y, z) for x, y, z in points]


def whole(points, wide, to=lambda x, y, z: (x, y, z)):
    """The block before the first cut. It has no line in the middle, so one half is as wide as the whole block.

    The other half is only its left side then.
    """
    return {"half": [to(wide if x > 0.001 else -wide, y, z) for x, y, z in points], "copy": [to(-wide, y, z) for _x, y, z in points]}


def export(path):
    common.reset_scene()
    grown = fighter.fighter()
    layers = sculpting.Layers()
    groups = layered(layers, grown)
    own = fighter.fighter(fighter.BRUTE, "Own")
    layered(layers, own, "own_")

    def both(stage):
        points = grown.positions(stage)
        return layers.shape(half=points, copy=flipped(points))

    wide, deep, high = fighter.FIGHTER["size"]
    block, low = grown.positions("block"), fighter.FIGHTER["up"] - high

    def cube(x, y, z):
        """The same block as the cube of a new file, which is 2 m high."""
        return (x / wide, y / deep, (z - fighter.FIGHTER["up"]) / high)

    shapes = {
        "start": layers.shape(**whole(block, wide, cube)), "block": layers.shape(**whole(block, wide)), "rows": both("rows"), "cuts": both("cuts"), "half": layers.shape(half=grown.positions("cuts")), "mirrored": both("cuts"),
    }
    shapes.update({stage: both(stage) for stage in MIRRORED})
    shapes.update({name: both("flame") for name in ("red", "dressed", "finished")})
    points = own.positions("flame")
    shapes["own"] = layers.shape(own_half=points, own_copy=flipped(points))
    copies = [f"copy_{name}" for name in groups]
    paints = {name: paint_of(name) for name in groups}
    paints.update({f"copy_{name}": paint for name, paint in list(paints.items())})
    paints.update({f"own_{name}": paint for name, paint in list(paints.items())})
    red = {name: paint_of("shirt") for name in paints if not name.startswith("own_")}
    # The lines of Ctrl + R are there before the mirror, so they are in both halves.
    mesh, loops = layers.mesh(), {}
    level = high / 2
    rows = growing.loops(grown, *(lambda at, line=line: abs(at.z - (low + line * level)) < 0.001 for line in range(1, 4)))
    for name, pairs in (("rows", rows), ("ring", growing.loops(grown, lambda at: abs(at.y) < 0.001))):
        loops[name] = growing.edge_numbers(mesh, {tuple(vert + half for vert in pair) for pair in pairs for half in (0, len(block))})
    common.export_build(
        path, mesh, shapes, layers.groups,
        by_modifier={name: copies for name in ("mirrored", *MIRRORED, "red", "dressed", "finished")},
        paints={"red": red, "dressed": paints, "finished": paints, "own": paints}, edge_groups=loops, vertex_groups=grown.points, apart=["start"],
        between={"cuts": {"mirrored": ["half"]}},
    )


def exercise(change=None, dress=True, **other):
    common.reset_scene()
    grown = fighter.fighter({**fighter.BRUTE, **other})
    if dress:
        dressed(grown.obj, grown.groups)
    if change:
        change(grown.obj)
    facts.click(grown.obj)
    bpy.context.view_layer.update()
    return grown.obj


def unmerged(obj):
    obj.modifiers["Mirror"].use_mirror_merge = False


def prove_steps(lesson):
    """The steps from the cube of a new file to the finished body, with the keys and numbers of their texts."""
    build = json.loads((common.repo_root() / "lessons" / "assets" / LESSON_ID / "build.json").read_text())
    common.reset_scene()
    bpy.ops.mesh.primitive_cube_add()
    replay = Replay(lesson, build)
    wide = fighter.FIGHTER["size"][0]

    def name():
        bpy.context.object.name = "Fighter"

    def edit():
        bpy.ops.object.mode_set(mode="EDIT")

    def across(axis, at=None):
        """An edge along an axis, at the front or at the top."""
        def test(edge):
            one, two = (vert.co for vert in edge.verts)
            return abs((one - two)[axis]) > 0.05 and (at is None or at((one + two) / 2))
        return test

    def mode(kind):
        bpy.ops.mesh.select_mode(type=kind)

    def front_lines():
        # A window goes back to vertex select when a slide ends. See `cut`. The second cut is over an upright edge.
        for axis in (0, 2):
            cut(3, across(axis))
            mode("VERT")

    def left_half():
        mode("FACE")
        choose(lambda face: face.calc_center_median().x < 0)

    def mirror():
        bpy.ops.object.modifier_add(type="MIRROR")
        bpy.context.object.modifiers[0].use_clip = True

    def border(*rows):
        """A box over some of the five lines at the right border, counted from below."""
        def box():
            mode("VERT")
            points = [vert.co.z for vert in bmesh.from_edit_mesh(bpy.context.object.data).verts]
            levels = sorted({round(z, 3) for z in points})
            choose(lambda vert: vert.co.x > wide * 0.6 and round(vert.co.z, 3) in [levels[row] for row in rows], "vertex")
        return box

    def faces(test):
        def click():
            mode("FACE")
            bpy.context.object.update_from_editmode()
            choose(lambda face: test(face.calc_center_median(), face.normal))
        return click

    def corners():
        choose(lambda vert: vert.co.x > wide * 0.6 and abs(vert.co.y) > 0.05, "vertex")

    def highest(at, normal):
        points = [vert.co.z for vert in bmesh.from_edit_mesh(bpy.context.object.data).verts]
        return at.z > max(points) - 0.01

    def eye(at, normal):
        """The row of the eyes is the one with a height of 0.07 below the skull, at the front."""
        levels = sorted({round(vert.co.z, 4) for vert in bmesh.from_edit_mesh(bpy.context.object.data).verts})
        return normal.y < -0.7 and levels[-3] < at.z < levels[-2]

    def outward():
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.mesh.normals_make_consistent(inside=False)

    replay.step(1, name).step(2, edit).step(3, front_lines).step(4, lambda: cut(1, across(1)))
    replay.step(5, left_half).step("5b", lambda: bpy.ops.mesh.delete(type="FACE")).step(6, mirror)
    replay.step(7, border(1, 2)).step(8, border(0)).step(9, border(3, 4)).step(10, corners)
    replay.step(11, faces(lambda at, normal: normal.z < -0.7)).step(12).step(13).step(14).step(15)
    replay.step(16, faces(lambda at, normal: at.z < 0.16 and normal.y < -0.5))
    replay.step(17, faces(lambda at, normal: normal.x > 0.9 and at.z > 1.3))
    for number in range(18, 22):
        replay.step(number)
    replay.step(22, faces(lambda at, normal: highest(at, normal) and at.x < wide / 2))
    replay.step(23, inset={"use_boundary": False})
    for number in range(24, 28):
        replay.step(number)
    replay.step(28, faces(eye)).step(29, faces(highest))
    for number in range(30, 33):
        replay.step(number)
    # The materials do not change the shape. They are here for the panels under the steps, with the names and codes of the texts.
    slots = bpy.context.object.data.materials
    codes = dict(re.findall(r"(\w+): ([0-9A-F]{6})", replay.steps["s36"]["text"]))

    def material(name, code):
        made = bpy.data.materials.new(name)
        set_look(made, code)
        slots.append(made)
        bpy.context.object.active_material_index = len(slots) - 1

    def set_look(made, code):
        inputs = made.node_tree.nodes["Principled BSDF"].inputs
        inputs["Base Color"].default_value, inputs["Roughness"].default_value = common.linear_of(f"#{code}"), 0.8

    def shirt():
        slots.append(bpy.data.materials.new("Material"))  # as the cube of a new file has it
        slots[0].name = re.search(r"type (\w+) and press Enter", replay.steps["s35"]["text"])[1]

    def red():
        set_look(slots[0], re.search(r"At Hex, type (\w{6})", replay.steps["s35b"]["text"])[1])

    def glow(name, number):
        def lit():
            bpy.context.object.active_material_index = slots.find(name)
            text = replay.steps[number]["text"]
            inputs = slots[name].node_tree.nodes["Principled BSDF"].inputs
            inputs["Emission Color"].default_value = common.linear_of("#" + re.search(r"type (\w{6}) at Hex", text)[1])
            inputs["Emission Strength"].default_value = float(re.search(r"Set Strength to ([\d.]*\d)", text)[1])

        return lit

    replay.step(33, outward).step(34).step(35, shirt).step("35b", red).step(36, lambda: [material(*one) for one in codes.items()])
    replay.step(37, faces(lambda at, normal: normal.y < -0.999 and 1.6 < at.z < 1.67 and at.y > -0.17))
    replay.step(38, glow("Fire", "s38")).step("38b", glow("Eyes", "s38b")).step(39, lambda: bpy.ops.object.mode_set(mode="OBJECT"))
    return replay.line()


def prove_colors(lesson):
    """The Hex codes of the steps are the colors of the pictures, and a new material glows white."""
    text = " ".join(step["text"] for step in lesson["steps"])
    codes = {f"#{code}" for code in re.findall(r"\b[0-9A-F]{6}\b", text)}
    if codes != set(fighter.COLORS.values()) or f"Set Strength to {GLOW:g}" not in text or "Roughness to 0.8" not in text:
        common.fail(f"the steps type {sorted(codes)}, and the fighter has {sorted(set(fighter.COLORS.values()))}")
    bpy.ops.wm.read_factory_settings()
    cube = bpy.data.objects["Cube"]
    slots = [slot.material.name for slot in cube.material_slots]
    inputs = bpy.data.materials.new("New").node_tree.nodes["Principled BSDF"].inputs
    color, strength = [round(value, 3) for value in inputs["Emission Color"].default_value], inputs["Emission Strength"].default_value
    return [
        facts.expect("the materials of the cube in a new file", slots, ["Material"]),
        facts.expect("the Emission Color and the Strength of a new material", (color, strength), ([1, 1, 1, 1], 0)),
        f"the {len(codes)} Hex codes of the steps are the colors of the pictures",
    ]


def prove_checks(lesson):
    proofs = studio.Proofs(lesson)
    good, bad = proofs.good, proofs.bad
    exercise()
    good("another fighter")
    bpy.ops.object.mode_set(mode="EDIT")
    good("still in Edit Mode")
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.modifier_apply(modifier="Mirror")
    good("with the modifier applied")
    common.reset_scene()
    grown = fighter.fighter()
    dressed(grown.obj, grown.groups)
    good("the fighter of the steps")

    exercise(up=1.4, leg=(0.6, 0.04, 0.04, 0.27))
    bad("too high", "It is 1.6 to 2.05 m high")
    exercise(leg_gap=0.001, sole=1.6, ankle=1.1)
    bad("legs that touch", "It has two legs", "The surface is closed")
    exercise(arm_turn=80)
    bad("arms at the body", "The arms stand away")
    exercise(lambda obj: obj.modifiers.clear())
    bad("without the mirror", "It stands on the ground", "Both sides are alike", "The surface is closed", "It has two legs", "The arms stand away")

    def look_back(obj):
        facts.click(obj)
        bpy.ops.object.modifier_apply(modifier="Mirror")
        obj.data.transform(Matrix.Rotation(math.pi, 4, "Z"))

    exercise(look_back)
    bad("it looks to the back", "It looks to the front")

    def subdivide(obj):
        obj.modifiers.new("Subdivision", "SUBSURF").levels = 2

    exercise(subdivide)
    bad("Subdivision Surface left on", "It has 1500 triangles or fewer")
    exercise(dress=False)
    bad("without materials", "It has at least four materials", "Every material")

    def button(obj):
        bpy.ops.mesh.primitive_cube_add(size=0.04, location=(0.1, -0.2, 0.9))
        cube = bpy.context.object
        cube.data.materials.append(obj.data.materials[0])
        facts.click(obj)
        cube.select_set(True)
        bpy.ops.object.join()

    exercise(button)
    bad("a part that is not joined", "It is one piece")
    exercise(lambda obj: obj.data.flip_normals())
    bad("inside out", "The faces point outward")

    def scaled(obj):
        obj.scale = (1.05, 1.05, 1.05)

    exercise(scaled)
    bad("a scale that is not applied", "The scale is applied")
    exercise(unmerged)
    bad("a mirror without Merge", "The two halves are joined")
    exercise(leg=(0.05, 0.2, 0.2, 0.15))
    bad("legs without knees", "Three rings")
    return proofs


def prove_facts(lesson):
    text = " ".join(step["text"] for step in lesson["steps"])
    typed = {float(number) for number in re.findall(r"-?\d+(?:\.\d+)?", text)}
    plan = fighter.FIGHTER
    numbers = set()
    for value in plan.values():
        numbers |= set(value if isinstance(value, tuple) else (value,))
    missing = sorted(numbers - typed)
    if missing:
        common.fail(f"no step types {missing}")
    common.reset_scene()
    grown = fighter.fighter()
    obj = grown.obj
    graph = bpy.context.evaluated_depsgraph_get()
    mesh = obj.evaluated_get(graph).to_mesh()
    triangles = sum(len(face.vertices) - 2 for face in mesh.polygons)
    head = max(place[2] for place in grown.stages["head"]) - min(place[2] for place in grown.stages["block"])
    high = max(place[2] for place in grown.stages["flame"]) - min(place[2] for place in grown.stages["flame"])
    inset = bpy.ops.mesh.inset.get_rna_type().properties
    # What the site shows as the mirror's half is what the modifier makes.
    ours = {tuple(round(value, 4) + 0.0 for value in point) for points in (grown.stages["flame"], flipped(grown.stages["flame"])) for point in points}
    theirs = {tuple(round(value, 4) + 0.0 for value in vert.co) for vert in mesh.vertices}
    if ours != theirs:
        common.fail("the mirrored half of the viewer is not what the modifier makes")
    inner = [face for face in obj.data.polygons if all(abs(obj.data.vertices[vert].co.x) < 1e-6 for vert in face.vertices)]
    return [
        "every number of the plan is in a step, and Blender's own tools made the fighter",
        facts.expect("triangles", triangles, 696),
        facts.expect("faces in the middle, where the mirror is", len(inner), 0),
        facts.expect("the setting of Inset", inset["use_boundary"].name, "Boundary"),
        facts.expect("the overlay", bpy.types.View3DOverlay.bl_rna.properties["show_stats"].name, "Show Statistics"),
        f"high: {high:.2f} m, and {head + 0:.2f} m from the hips to the skull, turned by {math.degrees(math.radians(plan['arm_turn'])):.0f} degrees at the arm",
    ]


if __name__ == "__main__":
    studio.write_lesson_files(LESSON_ID, None, export, lambda lesson: [*prove_checks(lesson), prove_steps(lesson), *prove_facts(lesson), *prove_colors(lesson)], {}, limits=(900_000, 0), near=0.02)
