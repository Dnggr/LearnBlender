"""Does the steps of lesson 11-04 in Blender: two lines become the thread of a bolt, and a few lines a dead tree. Proves the checks of the exercise.

Run it with `node scripts/run-blender.mjs solutions/11-04-screw-and-skin.py`, then `npm run sync`.
"""

import math
import sys
from pathlib import Path

import bmesh
import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))

import common
import facts
import recording
import studio
from mathutils import Matrix, Vector
from replay import press

LESSON_ID = "11-04-screw-and-skin"
IRON, WOOD = "#5B6068", "#7A5230"
NAMES = {"bolt": "Bolt", "thread": "Thread", "tree": "Tree"}
HIGH = 0.25  # one tooth, and the way up in one turn
TREE = [(0, 0, 0), (0.1, 0, 1.5), (-0.05, 0, 2.4), (-0.6, 0, 2.2)]
LINES = [(0, 1), (1, 2), (1, 3)]
TWIG = (0.35, 0, 2.9)  # where step 7 puts the new point


def put(name, mesh, place=(0, 0, 0), look=None):
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    obj.location = place
    if look:
        mesh.materials.append(bpy.data.materials.get(look[0]) or studio._material(*look, 0.6))
    return obj


def lines(name, points, edges, place=(0, 0, 0), look=None):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([tuple(point) for point in points], edges, [])
    return put(name, mesh, place, look)


def body():
    """A bolt without its thread: a round pin with a hexagon on top, in two closed pieces. The corners of the pin lie under those of the thread."""
    bm = bmesh.new()
    for sides, wide, low, high in ((10, 0.27, 0, 1.6), (6, 0.6, 1.6, 2)):
        bmesh.ops.create_cone(bm, cap_ends=True, segments=sides, radius1=wide, radius2=wide, depth=high - low, matrix=Matrix.Translation((0, 0, (low + high) / 2)) @ Matrix.Rotation(math.pi / 2, 4, "Z"))
    mesh = bpy.data.meshes.new("Bolt")
    bm.to_mesh(mesh)
    bm.free()
    return put("Bolt", mesh, look=("Iron", IRON))


def starter():
    common.reset_scene()
    return [
        body(),
        # Drawn from the top down, so the thread shows its front to the outside.
        lines("Thread", [(0.28, 0, HIGH), (0.38, 0, HIGH / 2), (0.28, 0, 0)], [(0, 1), (1, 2)], (0, 0, 0.1), ("Iron", IRON)),
        lines("Tree", TREE, LINES, (2, 0, 0), ("Wood", WOOD)),
    ]


def pick(*places):
    """Clicks on the points of the tree that are nearest to these places, the second and later ones with Shift."""
    bm = bmesh.from_edit_mesh(bpy.context.object.data)
    for vert in bm.verts:
        vert.select_set(False)
    for place in places:
        min(bm.verts, key=lambda vert: (vert.co - Vector(place)).length).select_set(True)
    bm.select_flush_mode()
    bmesh.update_edit_mesh(bpy.context.object.data)


def thickness(by):
    """Ctrl + A in Edit Mode on an object with a Skin modifier."""
    bpy.ops.transform.skin_resize(value=(by, by, by))


def do_steps(lesson):
    rec = recording.Recorder(lesson, NAMES, digits=2, rest_digits=0)
    facts.load_starter(lesson)
    thread, tree = bpy.data.objects["Thread"], bpy.data.objects["Tree"]
    rec.skip("s1").step("s2")
    facts.click(thread)
    rec.step("s3")
    screw = recording.add_modifier("SCREW")
    screw.steps = screw.render_steps = int(rec.number("s4", r"type (10)"))
    rec.step("s4")
    screw.screw_offset = rec.number("s5", r"type (0\.25)")
    if screw.screw_offset - HIGH > 1e-6:
        common.fail("one turn does not climb by one tooth")
    screw.iterations = int(rec.number("s5", r"type (5)"))
    facts.expect("the thread shows its front to the outside", outward(thread), True)
    rec.step("s5")
    facts.click(tree)
    rec.step("s6")
    recording.edit()
    pick(TREE[2])
    press("E", "X", rec.number("s7", r"type (0\.4)"))
    press("G", "Z", rec.number("s7", r"Z, type (0\.5)"))
    rec.step("s7")
    recording.leave()
    recording.add_modifier("SKIN")
    recording.edit()
    bpy.ops.mesh.select_all(action="SELECT")
    thickness(rec.number("s8", r"type (0\.5)"))
    rec.step("s8")
    pick(TREE[3], TWIG)
    thickness(rec.number("s9", r"type (0\.4)"))
    rec.step("s9")
    pick(TREE[0])
    bpy.ops.object.skin_root_mark()
    rec.step("s10")
    recording.leave()
    facts.expect("the roots of the tree", [data.use_root for data in tree.data.skin_vertices[0].data], [True] + [False] * 4)
    smooth = recording.add_modifier("SUBSURF")
    facts.expect("the level of a new Subdivision Surface", smooth.levels, 1)
    rec.step("s11", "s12", "s13")
    counts = [triangles(obj) for obj in (thread, tree)]
    said = rec.says("s12", r"tree has (\d+) triangles", r"thread (\d+)")
    facts.expect("the triangles that the text says", said, [counts[1], counts[0]])
    return rec


def outward(obj) -> bool:
    mesh = obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    return all(face.normal.dot(Vector((face.center.x, face.center.y, 0))) > 0 for face in mesh.polygons)


def triangles(obj) -> int:
    bpy.context.view_layer.update()
    mesh = obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    return sum(len(face.vertices) - 2 for face in mesh.polygons)


def spring(turns=5, climb=0.15, wire=0.05, wide=0.4, sides=8, steps=16, closed=True, lying=False):
    """What the last hint builds: a circle that stands beside the Z axis, turned by a Screw."""
    points = [(wide + wire * math.cos(k * math.tau / sides), 0, -wire * math.sin(k * math.tau / sides)) for k in range(sides)]
    obj = lines("Spring", points, [(k, (k + 1) % sides) for k in range(sides if closed else sides // 2)], (0, 0, wire))
    screw = obj.modifiers.new("Screw", "SCREW")
    screw.screw_offset, screw.iterations, screw.steps, screw.render_steps = climb, turns, steps, steps
    if lying:
        obj.rotation_euler.x = math.pi / 2
        obj.location.z = wide + wire
    return obj


ANTLER = [(0, 0, 0), (0, 0, 0.4), (0.15, 0, 0.8), (0.1, 0, 1.3), (-0.3, 0, 0.7), (0.45, 0, 1.1)]
PRONGS = [(0, 1), (1, 2), (2, 3), (1, 4), (2, 5)]


def antler(points=ANTLER, edges=PRONGS, thick=0.08, thin=0.03, level=1, place=(1.5, 0, 0)):
    obj = lines("Antler", points, edges, place)
    facts.click(obj)
    bpy.ops.object.modifier_add(type="SKIN")
    ends = [number for number in range(1, len(points)) if sum(number in edge for edge in edges) == 1]
    for number, data in enumerate(obj.data.skin_vertices[0].data):
        data.radius = [thin if number in ends else thick] * 2
    if level:
        obj.modifiers.new("Subdivision", "SUBSURF").levels = level
    # The lowest point of the skin comes to the floor.
    bpy.context.view_layer.update()
    mesh = obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    obj.location.z -= min((obj.matrix_world @ vert.co).z for vert in mesh.vertices)
    return obj


def built(**own):
    common.reset_scene()
    return spring(**own), antler()


def export(path):
    global recorded
    lesson = common.load_lesson(LESSON_ID)
    recorded = do_steps(lesson)
    first, second = built(turns=3, steps=7, sides=4)
    first.data.materials.append(studio._material("Steel", "#8A9099", 0.4))
    second.data.materials.append(studio._material("Horn", "#CDBF9F", 0.6))
    second.modifiers.remove(second.modifiers["Subdivision"])
    recorded.names = {"spring": "Spring", "antler": "Antler"}
    recorded.keep("pair")
    recorded.names = NAMES | recorded.names
    recorded.export(path, {"Iron": {"color": IRON, "metallic": 0.2, "roughness": 0.5}, "Wood": WOOD, "Steel": "#8A9099", "Horn": "#CDBF9F"}, apart=["pair"], cage_in_front=True)


def apply_all(*objects):
    for obj in objects:
        facts.click(obj)
        for modifier in list(obj.modifiers):
            bpy.ops.object.modifier_apply(modifier=modifier.name)


def prove_checks(lesson):
    proofs = studio.Proofs(lesson)
    good, bad = proofs.good, proofs.bad
    TURNS, CLOSED, CROSS, LIGHT = "The spring has at least 3", "The wire of the spring", "The turns of the spring", "The spring is light"
    FRONT = "The spring shows its outside"
    ENDS, THIN, SKIN, LIGHT_2 = "The antler has at least 3", "The ends of the antler", "The antler is closed", "The antler is light"
    built()
    good("the last hint")
    built(turns=3, steps=12, sides=6)
    good("3 turns, with fewer faces")
    built(lying=True)
    good("a spring that lies on its side")
    apply_all(*built())
    good("all modifiers applied")
    first, _second = built(climb=-0.15, wire=0.04)
    first.location = (3, 1, 0.8)
    good("a spring that climbs down, away from the middle")
    first, _second = built()
    facts.click(first)
    first.data.vertices.foreach_set("co", [value for vert in first.data.vertices for value in (vert.co.x - 0.4, vert.co.y, vert.co.z)])
    helper = bpy.data.objects.new("Middle", None)
    bpy.context.scene.collection.objects.link(helper)
    helper.location = (-0.4, 0, 0.05)
    first.modifiers[0].object = helper
    good("an Axis Object in the middle")
    common.reset_scene()
    spring(sides=4)
    antler([*ANTLER, (0.2, 0.5, 1.2)], [*PRONGS, (2, 6)], thick=0.07, thin=0.02)
    good("a square wire, and an antler with 4 ends")
    common.reset_scene()
    spring()
    antler(level=0)
    good("an antler without a Subdivision Surface")

    common.reset_scene()
    starter()
    bad("the objects of the steps", *[check["label"] for check in lesson["checks"]])
    built(turns=2)
    bad("only 2 turns", TURNS)
    built(turns=1, climb=0)
    bad("a ring", TURNS)
    first, _second = built()
    first.modifiers.clear()
    bad("the circle without a Screw", "The scale of the spring", TURNS, CLOSED, "The spring is one piece", CROSS, FRONT, LIGHT)
    built(closed=False)
    bad("a half circle, which gives a ribbon", CLOSED)
    built(climb=0.07)
    bad("turns that run into each other", CROSS)
    first, _second = built()
    first.modifiers[0].use_normal_flip = not first.modifiers[0].use_normal_flip
    bad("inside out", FRONT)
    built(steps=64, sides=16)
    bad("far too many faces", LIGHT)
    common.reset_scene()
    spring()
    antler(ANTLER[:4], PRONGS[:3])
    bad("an antler without a branch", ENDS)
    common.reset_scene()
    spring()
    antler(ANTLER[:5], PRONGS[:4])
    bad("an antler with 2 ends", ENDS)
    common.reset_scene()
    spring()
    antler(thin=0.08)
    bad("an antler with ends as thick as the foot", THIN)
    common.reset_scene()
    spring()
    antler(level=4)
    bad("an antler with 4 levels", LIGHT_2)
    _first, second = built()
    second.modifiers.clear()
    bad("an antler of bare lines", "The scale of the antler", ENDS, THIN, SKIN, LIGHT_2)
    _first, second = built()
    apply_all(second)
    bm = bmesh.new()
    bm.from_mesh(second.data)
    bm.faces.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[max(bm.faces, key=lambda face: face.calc_center_median().z)], context="FACES")
    bm.to_mesh(second.data)
    bm.free()
    bad("an applied antler with a hole", SKIN)
    first, _second = built()
    first.scale = (2, 2, 2)
    bad("a scale of its own", "The scale of the spring")
    first, _second = built(turns=1, climb=0)
    array = first.modifiers.new("Array", "ARRAY")
    array.count, array.use_relative_offset, array.use_constant_offset = 5, False, True
    array.constant_offset_displace = (0, 0, 0.15)
    bad("5 separate rings", "The spring is one piece")
    return proofs


if __name__ == "__main__":
    studio.write_lesson_files(LESSON_ID, starter, export, lambda lesson: [recorded.line(), *prove_checks(lesson)], {}, near=0.04)
