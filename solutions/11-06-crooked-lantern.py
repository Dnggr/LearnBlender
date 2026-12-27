"""Builds the lantern of lesson 11-06 as its plan does, proves the checks with it and with other lanterns, and exports to .fbx.

Run it with `node scripts/run-blender.mjs solutions/11-06-crooked-lantern.py`, then `npm run sync`.
"""

import math
import re
import sys
from pathlib import Path

import bmesh
import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))

import common
import facts
import recording
import shipping
import studio
from mathutils import Vector
from replay import press

LESSON_ID = "11-06-crooked-lantern"
IRON, WOOD, GLOW = "#5B6068", "#7A5230", "#FFB347"
NAMES = {"post": "Post", "hook": "Hook", "cage": "Cage", "roof": "Roof", "glow": "Glow"}
FILE = "lantern.fbx"


def named(name, look, home=None):
    """F2 and the material, which the page shows from the start."""
    obj = bpy.context.object
    obj.name = name
    material = bpy.data.materials.get(look) or studio._material(look, {"Wood": WOOD, "Iron": IRON, "Glow": GLOW}[look], 0.6)
    if look == "Glow":
        shader = material.node_tree.nodes["Principled BSDF"]
        shader.inputs["Emission Color"].default_value = common.linear_of(GLOW)
        shader.inputs["Emission Strength"].default_value = 5
    obj.data.materials.append(material)
    return obj


def cylinder(numbers):
    """Vertices, Radius, Depth and the Location of the panel Add Cylinder."""
    sides, wide, high, *place = numbers
    bpy.ops.mesh.primitive_cylinder_add(vertices=int(sides), radius=wide, depth=high, location=place)


def deform(kind, axis, degrees, obj=None):
    modifier = recording.add_modifier("SIMPLE_DEFORM")
    modifier.deform_method, modifier.deform_axis, modifier.angle = kind, axis, math.radians(degrees)
    return modifier


def loops(obj, cuts):
    """Ctrl + R on a long edge of the post."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    top = max(vert.co.z for vert in bm.verts)
    long = [edge for edge in bm.edges if abs(edge.verts[0].co.z - edge.verts[1].co.z) > top / 2]
    bmesh.ops.subdivide_edges(bm, edges=long, cuts=cuts, use_grid_fill=True)
    bm.normal_update()
    bm.to_mesh(obj.data)
    bm.free()


def numbers(steps, step, pattern) -> list[float]:
    """All numbers that a pattern finds in the text of a step."""
    found = re.search(pattern, steps[step]["text"])
    if not found:
        common.fail(f"{step} does not say {pattern}")
    return [float(one) for one in found.groups()]


class Plan:
    """The numbers that the texts of the steps say."""

    def __init__(self, steps):
        number = r"(-?[\d.]*\d)"
        self.post = [*numbers(steps, "s1", f"Vertices to {number}, Radius to {number}, Depth to {number} and"), 0, 0, *numbers(steps, "s1", f"Location Z to {number}")]
        self.cuts = int(numbers(steps, "s3", f"Type {number}")[0])
        self.twist = numbers(steps, "s4", f"at Angle type {number}")[0]
        self.bend = numbers(steps, "s5", f"at Angle type {number}")[0]
        x, z = numbers(steps, "s8", f"Location X {number} and Z {number}")
        self.point = (x, 0, z)
        self.out, self.down = numbers(steps, "s8", f"E, X, type {number}")[0], numbers(steps, "s8", f"E, Z, type {number}")[0]
        self.thick = numbers(steps, "s9", f"type {number}")[0]
        self.cage = self._part(steps, "s10")
        self.bars = numbers(steps, "s11", f"type {number}")[0]
        sides, wide, high = numbers(steps, "s12", f"Vertices to {number}, Radius 1 to {number}, Depth to {number}")
        x, z = numbers(steps, "s12", f"Location X to {number} and Z to {number}")
        self.roof = [sides, wide, high, x, 0, z]
        self.sheet = numbers(steps, "s13", f"type {number}")[0]
        self.glow = self._part(steps, "s14")

    @staticmethod
    def _part(steps, step):
        number = r"(-?[\d.]*\d)"
        sides, wide, high, x, z = numbers(steps, step, f"Vertices {number}, Radius {number}, Depth {number}, Location X {number} and Z {number}")
        return [sides, wide, high, x, 0, z]


class Quiet:
    """Takes the place of the recorder where a proof only needs the finished model."""

    def step(self, *_names):
        return self

    keep = step


def post(plan, rec, cuts=None, bend=None, twist=True):
    cylinder(plan.post)
    bpy.ops.object.origin_set(type="ORIGIN_CURSOR")
    obj = named("Post", "Wood")
    rec.step("s1", "s2")
    if cuts != 0:
        loops(obj, cuts or plan.cuts)
    rec.step("s3")
    if twist:
        deform("TWIST", "Z", plan.twist)
    rec.step("s4")
    if bend != 0:
        deform("BEND", "Y", bend or plan.bend)
    rec.step("s5")
    return obj


def hook(plan, rec, level=1):
    bpy.ops.mesh.primitive_plane_add(location=plan.point)
    obj = named("Hook", "Iron")
    recording.edit()
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.merge(type="CENTER")
    press("E", "X", plan.out)
    press("E", "Z", plan.down)
    rec.step("s8")
    recording.leave()
    recording.add_modifier("SKIN")
    recording.edit()
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.transform.skin_resize(value=(plan.thick,) * 3)
    recording.leave()
    if level:
        recording.add_modifier("SUBSURF").levels = level
    rec.step("s9")
    return obj


def lamp(plan, rec):
    cylinder(plan.cage)
    cage = named("Cage", "Iron")
    rec.step("s10")
    recording.add_modifier("WIREFRAME").thickness = plan.bars
    rec.step("s11")
    sides, wide, high, *place = plan.roof
    bpy.ops.mesh.primitive_cone_add(vertices=int(sides), radius1=wide, radius2=0, depth=high, end_fill_type="NOTHING", location=place)
    roof = named("Roof", "Iron")
    rec.step("s12")
    recording.add_modifier("SOLIDIFY").thickness = plan.sheet
    rec.step("s13")
    cylinder(plan.glow)
    return cage, roof, named("Glow", "Glow")


def gather():
    """M > New Collection with the name Lantern, for all parts."""
    home = bpy.data.collections.new("Lantern")
    bpy.context.scene.collection.children.link(home)
    for obj in list(bpy.context.scene.objects):
        if obj.type in {"MESH", "LATTICE"}:
            for old in list(obj.users_collection):
                old.objects.unlink(obj)
            home.objects.link(obj)


def pick(*names):
    for obj in bpy.context.scene.objects:
        obj.select_set(obj.name in names)
    bpy.context.view_layer.objects.active = bpy.data.objects[names[-1]]


def triangles(obj) -> int:
    mesh = obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    return sum(len(face.vertices) - 2 for face in mesh.polygons)


def do_steps(lesson):
    common.reset_scene()
    rec = recording.Recorder(lesson, NAMES, digits=2, rest_digits=1)
    plan = Plan(rec.steps)
    wood = post(plan, rec)
    bpy.ops.object.modifier_move_to_index(modifier=wood.modifiers[-1].name, index=0)
    rec.step("s6")
    bpy.ops.object.modifier_move_to_index(modifier=wood.modifiers[0].name, index=1)
    rec.step("s7")
    facts.expect("the order of the stack", [modifier.deform_method for modifier in wood.modifiers], ["TWIST", "BEND"])
    hook(plan, rec)
    lamp(plan, rec)
    rec.step("s14")
    gather()
    pick("Post", "Hook", "Cage", "Roof", "Glow")
    rec.step("s15")
    pick("Cage", "Roof", "Hook")
    rec.step("s16")
    pick("Glow")
    rec.step("s17")
    pick("Hook")
    rec.step("s18")
    counts = {name: triangles(bpy.data.objects[name]) for name in NAMES.values()}
    facts.expect("the triangles that the text says", list(numbers(rec.steps, "s18", r"parts have (\d+) triangles, and (\d+)")), [sum(counts.values()), counts["Hook"]])
    pick("Post", "Hook", "Cage", "Roof", "Glow")
    rec.step("s19")
    pick("Glow")
    rec.step("s20")
    return rec


def export(path):
    global recorded
    recorded = do_steps(common.load_lesson(LESSON_ID))
    iron = {"color": IRON, "metallic": 0.2, "roughness": 0.5}
    recorded.export(path, {"Wood": WOOD, "Iron": iron, "Glow": GLOW}, cage_in_front=False)


def built(plan, bend=None, cuts=None, twist=True, level=1):
    """The lantern of the plan, with some other numbers."""
    common.reset_scene()
    quiet = Quiet()
    parts = post(plan, quiet, cuts, bend, twist), hook(plan, quiet, level), *lamp(plan, quiet)
    gather()
    return parts


def lift(objects, x, z):
    for obj in objects:
        obj.location += Vector((x, 0, z))


def top_of(obj):
    """The highest point of what is shown."""
    bpy.context.view_layer.update()
    mesh = obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    return max((obj.matrix_world @ vert.co for vert in mesh.vertices), key=lambda place: place.z)


def ball(name, wide, place, look="Iron"):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=wide, location=place)
    return named(name, look)


def prove_checks(lesson):
    proofs = studio.Proofs(lesson)
    plan = Plan({step["id"]: step for step in lesson["steps"]})
    KINDS, ORDER, BENT, LOOPS, SIZE, HELD, CLOSED, SCALE, COLOR, LIGHT, THERE, FRESH, ONE, STRAIGHT = [check["label"] for check in lesson["checks"]]
    with shipping.folder() as ship:

        def everything():
            return [obj.name for obj in bpy.data.collections["Lantern"].all_objects if obj.type == "MESH"]

        def good(what):
            ship(FILE, everything(), **shipping.PROP)
            proofs.good(what)

        def bad(what, *labels):
            ship(FILE, everything(), **shipping.PROP)
            proofs.bad(what, *labels)

        built(plan)
        good("the lantern of the plan")
        _post, *rest = built(plan, bend=45)
        words = lesson["hints"][-1]
        x, z = float(words.split("G, X, type ")[1].split(" ")[0]), float(words.split("G, Z, ")[1].split(",")[0])
        lift(rest, x, z)
        good("the last hint, with 45 degrees")
        parts = built(plan, twist=False)
        parts[1].modifiers.remove(parts[1].modifiers[-1])
        lift((parts[2], parts[4]), 0, 0.16)
        bpy.data.objects.remove(parts[3])
        stone = ball("Stone", 0.2, (0, 0.2, 0.15), "Iron")
        bpy.data.collections["Lantern"].objects.link(stone)
        bpy.context.scene.collection.objects.unlink(stone)
        texture = bpy.data.textures.new("Rough", "CLOUDS")
        displace = stone.modifiers.new("Displace", "DISPLACE")
        displace.texture, displace.strength = texture, 0.05
        good("Displace on a stone in place of the roof, no twist")
        # A dead tree with a lamp that hangs on a spring.
        common.reset_scene()
        mesh = bpy.data.meshes.new("Post")
        points = [(0, 0, 0), (0.05, 0, 0.5), (0.12, 0, 1), (0.3, 0, 1.5), (0.6, 0, 2), (1, 0, 2.3)]
        mesh.from_pydata(points, [(k, k + 1) for k in range(5)], [])
        tree = bpy.data.objects.new("Post", mesh)
        bpy.context.scene.collection.objects.link(tree)
        facts.click(tree)
        bpy.ops.object.modifier_add(type="SKIN")
        for number, data in enumerate(mesh.skin_vertices[0].data):
            data.radius = [0.14 - number * 0.018] * 2
        tree.modifiers.new("Subdivision", "SUBSURF")
        named("Post", "Wood")
        low = min((tree.matrix_world @ vert.co).z for vert in tree.evaluated_get(bpy.context.evaluated_depsgraph_get()).data.vertices)
        tree.location.z -= low
        bpy.ops.mesh.primitive_circle_add(vertices=6, radius=0.015)
        spring = named("Spring", "Iron")
        for vert in spring.data.vertices:
            vert.co = (vert.co.x + 0.05, 0, vert.co.y)
        spring.location = (0.95, 0, 1.8)
        screw = spring.modifiers.new("Screw", "SCREW")
        screw.screw_offset, screw.iterations, screw.steps, screw.render_steps, screw.use_normal_calculate = 0.05, 9, 8, 8, True
        *_rest, cage, roof, glow = (None, *lamp(plan, Quiet()))
        lift((cage, roof, glow), 0.95 - 1.7, -0.33)
        gather()
        good("a dead tree with a spring")
        # A post that a lattice bends.
        parts = built(plan, bend=0, twist=False)
        frame = bpy.data.lattices.new("Frame")
        frame.points_w = 4
        lattice = bpy.data.objects.new("Frame", frame)
        bpy.context.scene.collection.objects.link(lattice)
        lattice.location, lattice.scale = (0, 0, 1.5), (0.4, 0.4, 3.01)
        for number, point in enumerate(frame.points):
            point.co_deform.x += (0, 0, 0.2, 7)[number // 4]
        parts[0].modifiers.new("Lattice", "LATTICE").object = lattice
        end = top_of(parts[0])
        lift(parts[1:], end.x - 1.43, end.z - 2.52)
        good("a post in a lattice")
        parts = built(plan)
        for obj in parts:
            obj.location.x -= 0.8
        good("the whole lantern moved to the side")

        parts = built(plan)
        for obj in parts:
            facts.click(obj)
            for modifier in list(obj.modifiers):
                bpy.ops.object.modifier_apply(modifier=modifier.name)
        bad("all modifiers applied", KINDS)
        parts = built(plan)
        parts[3].modifiers[0].thickness = 0
        bad("a roof with Thickness 0", KINDS, CLOSED)
        parts = built(plan)
        parts[3].modifiers.clear()
        bad("a roof without Solidify", KINDS, CLOSED)
        parts = built(plan)
        facts.click(parts[0])
        bpy.ops.object.modifier_move_to_index(modifier=parts[0].modifiers[-1].name, index=0)
        lift(parts[1:], -1.43, 0)
        bad("Bend over Twist", ORDER)
        parts = built(plan, bend=0)
        lift(parts[1:], -1.43, 0.45)
        bad("a straight post", BENT)
        built(plan, cuts=2)
        bad("a post with 2 loops", LOOPS)
        parts = built(plan)
        lift(parts, 0, 0.3)
        bad("it floats over the floor", SIZE)
        parts = built(plan, bend=45)
        bad("the lamp stays where it was after another bend", HELD)
        parts = built(plan)
        lift(parts[2:], 0, -0.4)
        bad("the lamp hangs under the hook", HELD)
        parts = built(plan)
        parts[2].scale = (1.1, 1.1, 1)
        bad("a cage with a scale of its own", SCALE, ONE)
        parts = built(plan)
        parts[4].active_material.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 0
        bad("nothing glows", COLOR)
        parts = built(plan)
        parts[1].data.materials.clear()
        bad("a hook without a material", COLOR)
        built(plan, level=3)
        bad("a hook with 3 levels", LIGHT)
        parts = built(plan)
        ship(FILE, ["Post", "Cage", "Roof", "Glow"], **shipping.PROP)
        proofs.bad("the hook is not in the file", FRESH)
        ship(FILE, everything(), **shipping.PROP)
        lift(parts[2:], 0, -0.02)
        proofs.bad("the lamp moved after the export", FRESH)
        parts = built(plan)
        ship(FILE, everything(), **shipping.PROP)
        parts[0].modifiers[0].angle = math.radians(45)
        proofs.bad("the post has another twist after the export", FRESH)
        ship(FILE, everything())
        proofs.bad("without the preset", ONE, STRAIGHT)
        parts = built(plan)
        ship(None)
        proofs.bad("no .fbx", THERE, FRESH, ONE, STRAIGHT, silent="No file")
    return proofs


if __name__ == "__main__":
    studio.write_lesson_files(LESSON_ID, None, export, lambda lesson: [recorded.line(), *prove_checks(lesson)], {}, near=0.04)
