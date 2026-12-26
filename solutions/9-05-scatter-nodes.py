"""Scatters the stones of lesson 9-05 with Geometry Nodes as the steps do, proves the checks and writes the shapes.

Run it with `node scripts/run-blender.mjs solutions/9-05-scatter-nodes.py`, then `npm run sync`.
"""

import json
import math
import re
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector, noise

sys.path.insert(0, str(Path(__file__).resolve().parent))

import animating  # noqa: E402
import common  # noqa: E402
import facts  # noqa: E402
import shipping  # noqa: E402
import studio  # noqa: E402

LESSON_ID = "9-05-scatter-nodes"
SAND, LAWN, PATH, STONE, GRASS = ({"color": color, "roughness": 0.9} for color in ("#B49A6C", "#5E7345", "#A58A5C", "#8C8A84", "#86A552"))
STONE_AT, YARD_AT, TUFT_AT = Vector((2.6, -1.4, 0.1)), Vector((7, 0, 0)), Vector((4.4, -1.4, 0))
# How far from the middle of the ground its rubble begins, and half the width of the path.
FREE, PATH_HALF = 1.05, 0.45


def height(x, y):
    """Low bumps that fade out toward the middle, where the fighter stands."""
    far = min(1, max(0, (math.hypot(x, y) - 0.7) / 1.3))
    return 0.22 * far * (noise.noise((x * 0.9 + 3.1, y * 0.9, 0.4)) + 0.35)


def sheet(name, rows, paint):
    """A piece of ground from rows of places: one sheet of squares, without sides or an underside."""
    bm = bmesh.new()
    grid = [[bm.verts.new(place) for place in row] for row in rows]
    for low, high in zip(grid, grid[1:]):
        for i in range(len(low) - 1):
            bm.faces.new((low[i], low[i + 1], high[i + 1], high[i]))
    obj = animating.made(name, bm, paint)
    # Blender can't know the outside of an open sheet, and Unity shows a face only from its front.
    if obj.data.polygons[0].normal.z < 0:
        obj.data.flip_normals()
    return obj


def group(obj, name, inside):
    obj.vertex_groups.new(name=name).add([vert.index for vert in obj.data.vertices if inside(vert.co)], 1, "REPLACE")


def ground():
    steps = [i / 2 - 2 for i in range(9)]
    obj = sheet("Ground", [[(x, y, height(x, y)) for x in steps] for y in steps], SAND)
    group(obj, "Rubble", lambda at: at.xy.length > FREE)
    return obj


def bend(y):
    """Where the middle of the path is."""
    return 0.4 * math.sin(1.4 * y)


def yard():
    """Grass with a path through it. The path is two squares wide, and the group Grass has no corner of it."""
    across = (-2, -1.2, -PATH_HALF, 0, PATH_HALF, 1.2, 2)
    rows = []
    for y in (i / 2 - 2 for i in range(9)):
        rows.append([])
        for x in across:
            at = x + bend(y) * (1 if abs(x) < 0.5 else (2 - abs(x)) / 1.5)
            rows[-1].append((at, y, 0 if abs(x) < 0.5 else 0.7 * height(x * 1.2, y + 5)))
    obj = sheet("Yard", rows, LAWN)
    obj.data.materials[0].name = "Lawn"
    obj.data.materials.append(studio._material("Path", PATH["color"], 0.9))
    for face in obj.data.polygons:
        face.material_index = int(all(on_path(obj.data.vertices[v].co) for v in face.vertices))
    group(obj, "Grass", lambda at: not on_path(at))
    obj.location = YARD_AT
    return obj


def on_path(at):
    return abs(at.x - bend(at.y)) < PATH_HALF + 0.01


def stone():
    corners = [(-0.17, -0.06, -0.06), (-0.05, -0.16, -0.08), (0.13, -0.11, -0.07), (0.18, 0.05, -0.05), (0.02, 0.15, -0.08), (-0.14, 0.1, -0.04), (-0.08, -0.07, 0.07), (0.07, -0.05, 0.09), (0.08, 0.06, 0.06), (-0.05, 0.06, 0.09)]
    bm = bmesh.new()
    for corner in corners:
        bm.verts.new(corner)
    bmesh.ops.convex_hull(bm, input=bm.verts)
    obj = animating.made("Stone", bm, STONE)
    obj.location = STONE_AT
    return obj


def tuft():
    """Three blades of grass that share their root, so it is one piece."""
    bm = bmesh.new()
    root = bm.verts.new((0, 0, -0.02))
    for turn, lean, tall in ((20, 0.11, 0.3), (140, 0.15, 0.22), (265, 0.08, 0.26)):
        way = Matrix.Rotation(math.radians(turn), 3, "Z")
        left, right, tip = (bm.verts.new(way @ Vector(at)) for at in ((0.045, -0.035, 0), (0.045, 0.035, 0), (0.03 + lean, 0, tall)))
        for face in ((root, left, tip), (left, right, tip), (right, root, tip)):
            bm.faces.new(face)
    obj = animating.made("Tuft", bm, GRASS)
    obj.location = TUFT_AT
    return obj


def starter():
    common.reset_scene()
    return [ground(), stone(), yard(), tuft()]


class Scatter:
    """The node tree of the steps on one object. Each method is what one step does."""

    def __init__(self, obj):
        self.obj = obj
        for other in bpy.context.scene.objects:
            other.select_set(other is obj)
        bpy.context.view_layer.objects.active = obj
        # The button New.
        bpy.ops.object.modifier_add(type="NODES")
        bpy.ops.node.new_geometry_node_group_assign()
        self.tree = obj.modifiers[-1].node_group
        self.first, self.last = self.tree.nodes["Group Input"], self.tree.nodes["Group Output"]

    def name(self, text="Scatter stones"):
        self.tree.name = text

    def add(self, kind):
        node = self.tree.nodes.new(kind)
        self.tree.nodes.active = node
        return node

    def wire(self, one, output, two, into):
        """A wire between two sockets that the learner sees."""
        start, end = (next(socket for socket in sockets if socket.enabled and socket.name == name) for sockets, name in ((one.outputs, output), (two.inputs, into)))
        self.tree.links.new(start, end)

    def drop(self, node, into, out):
        """Drops a node on the wire that ends in Group Output."""
        link = self.last.inputs[0].links[0]
        before = link.from_node, link.from_socket.name
        self.tree.links.remove(link)
        self.wire(*before, node, into)
        self.wire(node, out, self.last, "Geometry")

    def points(self, density=1):
        self.spread = self.add("GeometryNodeDistributePointsOnFaces")
        self.spread.inputs["Density"].default_value = density
        self.drop(self.spread, "Mesh", "Points")

    def copies(self):
        self.put = self.add("GeometryNodeInstanceOnPoints")
        self.drop(self.put, "Points", "Instances")

    def model(self, name):
        self.info = self.add("GeometryNodeObjectInfo")
        self.info.inputs["Object"].default_value = bpy.data.objects[name]
        self.wire(self.info, "Geometry", self.put, "Instance")

    def join(self):
        self.both = self.add("GeometryNodeJoinGeometry")
        self.drop(self.both, "Geometry", "Geometry")
        self.wire(self.first, "Geometry", self.both, "Geometry")

    def even(self, distance, seed=0):
        self.spread.distribute_method = "POISSON"
        self.spread.inputs["Distance Min"].default_value = distance
        self.spread.inputs["Seed"].default_value = seed

    def only(self, name):
        self.named = self.add("GeometryNodeInputNamedAttribute")
        self.named.inputs["Name"].default_value = name
        self.wire(self.named, "Attribute", self.spread, "Selection")

    def sizes(self, low, high):
        self.size = self.add("FunctionNodeRandomValue")
        for name, value in (("Min", low), ("Max", high)):
            next(socket for socket in self.size.inputs if socket.enabled and socket.name == name).default_value = value
        self.wire(self.size, "Value", self.put, "Scale")

    def turns(self, most):
        self.turn = self.add("FunctionNodeRandomValue")
        self.turn.data_type = "FLOAT_VECTOR"
        next(socket for socket in self.turn.inputs if socket.enabled and socket.name == "Max").default_value = most
        self.wire(self.turn, "Value", self.put, "Rotation")

    def realize(self):
        self.real = self.add("GeometryNodeRealizeInstances")
        self.drop(self.real, "Geometry", "Geometry")


TURN, DISTANCE, SEED = 6.28, 0.8, 5
# What the steps do, one after another, and the shape that each one ends with.
STEPS = [
    ("points", lambda it: it.points()),
    ("empty", lambda it: it.copies()),
    ("floating", lambda it: it.model("Stone")),
    ("joined", lambda it: it.join()),
    ("even", lambda it: it.even(DISTANCE, SEED)),
    ("ring", lambda it: it.only("Rubble")),
    ("sizes", lambda it: it.sizes(0.6, 1.4)),
    ("rubble", lambda it: it.turns([TURN] * 3)),
]


def follow(until):
    """The starter with the steps done until this shape."""
    starter()
    if until == "start":
        return None
    it = Scatter(bpy.data.objects["Ground"])
    it.name()
    for name, do in STEPS:
        do(it)
        if name == until:
            break
    return it


def grass():
    """The exercise as its picture shows it, with the rubble of the steps beside it."""
    follow("rubble")
    return grow()


def grow(name="Yard", model="Tuft"):
    it = Scatter(bpy.data.objects[name])
    it.points()
    it.copies()
    it.model(model)
    it.join()
    it.even(0.65)
    it.only("Grass")
    it.sizes(0.7, 1.3)
    it.turns([0, 0, TURN])
    return it


def placed(obj):
    """What an object shows: the points of its mesh, and those of each copy, or of each bare point."""
    bpy.context.view_layer.update()
    depsgraph = bpy.context.evaluated_depsgraph_get()
    shown = obj.evaluated_get(depsgraph)
    geometry = shown.evaluated_geometry()
    mesh = [obj.matrix_world @ vert.co for vert in geometry.mesh.vertices] if geometry.mesh else []
    copies = [[one.matrix_world @ vert.co for vert in one.object.data.vertices] for one in depsgraph.object_instances if one.is_instance and one.object.type == "MESH" and one.parent.original == obj]
    points = [obj.matrix_world @ point.co for point in geometry.pointcloud.points] if geometry.pointcloud else []
    return mesh, copies, points


COPIES, TUFTS = 20, 17
FLAT = [(0.0, 0.0, 0.0)]
DOT = 0.14


def _same_slots(copies, before):
    """Each copy gets the slot of the nearest one in the shape before, so on the page a stone stays where it is or slides a little."""
    middles = [sum(copy, Vector()) / len(copy) for copy in copies]
    slots = [None] * len(before)
    ways = sorted((((middle - place).length if place else 99), number, slot) for number, middle in enumerate(middles) for slot, place in enumerate(before))
    given = set()
    for _way, number, slot in ways:
        if number not in given and slots[slot] is None:
            slots[slot] = number
            given.add(number)
    return [None if number is None else copies[number] for number in slots], [place if number is None else middles[number] for number, place in zip(slots, before)]


def export(path):
    """Writes build.json: the two grounds, the two models and a place for each copy. What a shape lacks is folded to a point."""
    starter()
    models = {name: bpy.data.objects[name] for name in ("Ground", "Stone", "Yard", "Tuft")}
    sides = {name: [tuple(face.vertices) for face in obj.data.polygons] for name, obj in models.items()}
    rest = {name: placed(obj)[0] for name, obj in models.items()}
    middle = models["Stone"].data.vertices
    looks = [face.material_index for face in models["Yard"].data.polygons]
    dot = [Vector(vert.co) * DOT for vert in middle]

    faces, groups, first = [], {}, 0
    for group, name, count in (("sand", "Ground", 1), ("stone", "Stone", 1), ("lawn", "Yard", 1), ("tuft", "Tuft", 1), ("stones", "Stone", COPIES), ("tufts", "Tuft", TUFTS)):
        for _copy in range(count):
            for number, side in enumerate(sides[name]):
                key = "path" if group == "lawn" and looks[number] else group
                groups.setdefault(key, []).append(len(faces))
                faces.append(tuple(first + vertex for vertex in side))
            first += len(rest[name])

    shapes, where = {}, [None] * COPIES
    for shape in ["start", *(name for name, _do in STEPS), "grass"]:
        if shape == "grass":
            grass()
            tufts = placed(bpy.data.objects["Yard"])[1]
        else:
            follow(shape)
            tufts = []
        mesh, copies, dots = placed(bpy.data.objects["Ground"])
        if max(len(copies) - COPIES, len(tufts) - TUFTS) > 0:
            common.fail(f"{shape} has {len(copies)} stones and {len(tufts)} tufts")
        slots, where = _same_slots(copies or [[at + corner for corner in dot] for at in dots], where)
        points = [*(mesh or FLAT * len(rest["Ground"])), *rest["Stone"], *rest["Yard"], *rest["Tuft"]]
        for copy in slots:
            points += copy or FLAT * len(rest["Stone"])
        for number in range(TUFTS):
            points += tufts[number] if number < len(tufts) else FLAT * len(rest["Tuft"])
        # A millimeter is fine enough here, and it keeps the file small.
        shapes[shape] = [tuple(round(value, 3) for value in point) for point in points]
    common.reset_scene()
    joined = bpy.data.meshes.new("Scatter")
    joined.from_pydata(shapes["start"], [], faces)
    colors = {"sand": SAND, "stone": STONE, "stones": STONE, "lawn": LAWN, "path": PATH, "tuft": GRASS, "tufts": GRASS}
    looks = {group: {"color": paint["color"], "metallic": 0, "roughness": paint["roughness"]} for group, paint in colors.items()}
    objects = {"ground": ["sand", "stones"], "stone": ["stone"], "yard": ["lawn", "path", "tufts"], "tuft": ["tuft"]}
    common.export_build(path, joined, shapes, groups, objects=objects, paints={shape: looks for shape in shapes})
    # A copy that a shape lacks is ten times 0.0, 0.0, 0.0. Written as 0 it takes half the room.
    path.write_text(re.sub(r"(?<=[\[,])(-?\d+)\.0(?=[,\]])", r"\1", path.read_text()), newline="\n")


def _loose(it, node, into):
    """Takes the wire away that the step before the one with the wire does not have yet."""
    it.tree.links.remove(node.inputs[into].links[0])


def _named(it):
    it.only("Rubble")
    _loose(it, it.spread, "Selection")


def _sized(it):
    it.sizes(0.6, 1.4)
    _loose(it, it.put, "Scale")


def _turned(it):
    it.turns([TURN] * 3)
    _loose(it, it.put, "Rotation")


def _info(it):
    it.model("Stone")
    _loose(it, it.put, "Instance")


def _join(it):
    it.join()
    first = next(link for link in it.both.inputs[0].links if link.from_node == it.first)
    it.tree.links.remove(first)


# What each step does to the nodes. The keys are the steps of the lesson with a picture of them.
BY_STEP = {
    "s5": lambda it: None,
    "s6": lambda it: (it.name(), setattr(it.tree.nodes, "active", it.last)),
    "s7": lambda it: it.points(),
    "s8": lambda it: it.copies(),
    "s9": _info,
    "s10": lambda it: it.wire(it.info, "Geometry", it.put, "Instance"),
    "s11": _join,
    "s12": lambda it: it.wire(it.first, "Geometry", it.both, "Geometry"),
    "s13": lambda it: it.even(DISTANCE, SEED),
    "s14": _named,
    "s15": lambda it: it.wire(it.named, "Attribute", it.spread, "Selection"),
    "s16": _sized,
    "s17": lambda it: it.wire(it.size, "Value", it.put, "Scale"),
    "s18": _turned,
    "s19": lambda it: it.wire(it.turn, "Value", it.put, "Rotation"),
    "s20": lambda it: None,
    "s21": lambda it: it.realize(),
}
# What a text has to say for each number that the steps set.
SAID = {
    "s7": ("Density, type 1 ",),
    "s13": ("Poisson Disk", f"Distance Min: {DISTANCE:g}", f"Seed: {SEED}", f"keep {DISTANCE:g} m apart"),
    "s14": ("Rubble",),
    "s16": ("Min, type 0.6 ", "Max to 1.4 "),
    "s18": ("Vector", f"Max: {TURN:g} each"),
}
OBJECTS = {"ground": "Ground", "stone": "Stone", "yard": "Yard", "tuft": "Tuft"}


def prove_steps(lesson, build):
    """Does the steps one after another. The model, the nodes and the selection of each must be those of the page."""
    steps = {step["id"]: step for step in lesson["steps"]}
    facts.load_starter(lesson)
    common.assert_objects_selected(steps["s2"], OBJECTS, "step 2")
    facts.click(bpy.data.objects["Ground"])
    for number in ("s3", "s4"):
        common.assert_objects_selected(steps[number], OBJECTS, number)
    it, count = Scatter(bpy.data.objects["Ground"]), 0
    for number, do in BY_STEP.items():
        do(it)
        if number == "s9":
            # A name that is dragged in the Outliner is selected and does not become active, so the editor keeps the ground.
            it.obj.select_set(False)
            bpy.data.objects["Stone"].select_set(True)
        step = steps[number]
        studio.said(step["text"], *SAID.get(number, ()))
        # The page leaves out the active object where it is not selected.
        selected = [name for name, obj in OBJECTS.items() if bpy.data.objects[obj].select_get()]
        if selected != step["select"] or bpy.context.view_layer.objects.active != it.obj or step.get("active", "ground") != "ground":
            common.fail(f"{number} selects {step['select']}, and in Blender {selected} is selected")
        count += common.assert_nodes(step, it.obj, number)
        _assert_shape(build, step["model"], it.obj, number)
    if [step["id"] for step in lesson["steps"] if "nodes" in step] != list(BY_STEP):
        common.fail("a step has nodes that nothing compares")
    copies = placed(it.obj)
    if copies[1] or len(copies[0]) <= 81:
        common.fail("after Realize Instances there are still instances")
    return f"{len(BY_STEP)} steps have the nodes, the stones and the selection of Blender, {count} nodes in all"


def _assert_shape(build, shape, obj, what):
    """The page must show the ground and the stones where Blender has them."""
    mesh, copies, dots = placed(obj)
    flat = build["shapes"][shape]
    known = {tuple(flat[start : start + 3]) for start in range(0, len(flat), 3)}
    wanted = [*mesh, *(point for copy in copies for point in copy), *(at + Vector(vert.co) * DOT for at in dots for vert in bpy.data.objects["Stone"].data.vertices)]
    lost = [point for point in wanted if tuple(round(value, 3) + 0.0 for value in point) not in known]
    stones = [number for number in build["groups"]["stones"] if len({tuple(flat[3 * v : 3 * v + 3]) for v in build["faces"][number]}) > 2]
    count = len(copies) or len(dots) or (len(mesh) - 81) // 10
    if lost or len(stones) != 16 * max(count, 0):
        common.fail(f"{what} shows {len(stones)} faces of stones and lacks {len(lost)} points, Blender has {count} stones")


def new_yard(change=None):
    """The exercise from the file of the steps, with one thing changed."""
    starter()
    it = grow()
    if change:
        change(it)
    return it


def _set(node, name, value):
    next(socket for socket in node.inputs if socket.enabled and socket.name == name).default_value = value


def _cut(it, node, name):
    it.tree.links.remove(next(socket for socket in node.inputs if socket.name == name).links[0])


def _apply(obj):
    facts.click(obj)
    bpy.ops.object.modifier_apply(modifier=obj.modifiers[-1].name)


def _heavy(_it):
    bpy.data.objects["Tuft"].modifiers.new("Subdivision", "SUBSURF").levels = 2


def _sunk(it):
    lower = it.add("GeometryNodeTranslateInstances")
    _set(lower, "Translation", (0, 0, -0.22))
    it.drop(lower, "Instances", "Instances")
    # Only the tufts go down, not the yard.
    it.tree.links.remove(lower.inputs["Instances"].links[0])
    it.tree.links.remove(it.last.inputs[0].links[0])
    for link in list(it.both.inputs[0].links):
        if link.from_node == it.put:
            it.tree.links.remove(link)
    it.wire(it.put, "Instances", lower, "Instances")
    it.wire(lower, "Instances", it.both, "Geometry")
    it.wire(it.both, "Geometry", it.last, "Geometry")


def prove_checks(lesson):
    proofs = studio.Proofs(lesson)
    good, bad = proofs.good, proofs.bad
    grass()
    good("the yard of the picture, with the rubble beside it")
    new_yard(lambda it: it.realize())
    good("with Realize Instances at the end")
    for seed in range(12):
        new_yard(lambda it: it.even(0.65, seed))
        facts.passes(lesson, f"seed {seed}")
    good("with 12 other seeds")
    new_yard(lambda it: (it.even(0.4), _set(it.turn, "Max", (0, 0, 360)), _set(it.size, "Min", 0.5)))
    good("more grass, and 360 typed for a turn")
    it = new_yard(lambda it: (_cut(it, it.spread, "Selection"), it.wire(it.named, "Attribute", it.spread, "Density Factor")))
    good("the vertex group wired to Density Factor")

    everything = [check["label"] for check in lesson["checks"][1:]]
    follow("rubble")
    bad("the ground of the steps, with nothing done to the yard", *(label for label in everything if label != "The yard itself is still there"))
    new_yard(lambda it: _cut(it, it.last, "Geometry") or it.wire(it.put, "Instances", it.last, "Geometry"))
    bad("no Join Geometry", "The yard itself", "Every tuft stands", "No tuft stands on the path")
    new_yard(lambda it: it.even(0))
    bad("too many", "It has 12 to 60", "At most 700")
    new_yard(lambda it: it.even(1.5))
    bad("too few", "It has 12 to 60")
    new_yard(lambda it: setattr(it.info, "transform_space", "RELATIVE"))
    bad("Object Info on Relative", "Every tuft stands")
    new_yard(_sunk)
    bad("sunk in", "Every tuft stands")
    new_yard(lambda it: _cut(it, it.spread, "Selection"))
    bad("all over the path", "No tuft stands on the path")
    new_yard(lambda it: _set(it.turn, "Max", (TURN,) * 3))
    bad("turned like the stones", "Every tuft stands", "Every tuft grows")
    new_yard(lambda it: _cut(it, it.put, "Rotation"))
    bad("all turned alike", "The tufts are turned")
    new_yard(lambda it: _set(it.turn, "Max", (0, 0, 1)))
    bad("Max left at 1", "The tufts are turned")
    new_yard(lambda it: _cut(it, it.put, "Scale"))
    bad("one size", "The tufts have different sizes")
    new_yard(_heavy)
    bad("a heavy tuft", "At most 700")
    _apply(new_yard(lambda it: it.realize()).obj)
    bad("applied", "Yard has Geometry Nodes")
    new_yard(lambda it: setattr(it.info.inputs["Object"], "default_value", bpy.data.objects["Stone"]))
    bad("stones in the yard", "It has 12 to 60", "Every tuft grows", "The tufts are turned", "The tufts have different sizes")
    return proofs


def _in_fbx(only, **settings):
    """How many points each object has in an .fbx of these objects."""
    from io_scene_fbx import parse_fbx

    with shipping.folder() as ship:
        ship("ground.fbx", only, **settings)
        root, _version = parse_fbx.parse(str(Path(bpy.data.filepath).parent / "ground.fbx"))
    things = next(part for part in root.elems if part.id == b"Objects").elems
    models = [thing.props[1].split(b"\0")[0].decode() for thing in things if thing.id == b"Model"]
    return models, [len(next(part.props[0] for part in thing.elems if part.id == b"Vertices")) // 3 for thing in things if thing.id == b"Geometry"]


def prove_facts(lesson):
    keys = facts.Keys()
    text = {step["id"]: step["text"] for step in lesson["steps"]}
    starter()
    if any(face.normal.z <= 0 for name in ("Ground", "Yard") for face in bpy.data.objects[name].data.polygons):
        common.fail("a face of the ground looks down")
    proofs = [facts.opens_with_starter(lesson), facts.expect("the workspace of step 3", facts.workspace("Geometry Nodes")[0], "OBJECT")]
    proofs.append(facts.expect("Shift + A and Home in the node editor", [keys.on("Node Editor", "A", shift=True), keys.on("Node Editor", "HOME")], [["NODE_MT_add"], ["node.view_all"]]))
    for kind, title, menu in (
        ("GeometryNodeDistributePointsOnFaces", "Distribute Points on Faces", "point"),
        ("GeometryNodeInstanceOnPoints", "Instance on Points", "instance"),
        ("GeometryNodeJoinGeometry", "Join Geometry", "geometry"),
        ("GeometryNodeRealizeInstances", "Realize Instances", "instance"),
        ("FunctionNodeRandomValue", "Random Value", "utilities"),
        ("GeometryNodeInputNamedAttribute", "Named Attribute", "geometry"),
        ("GeometryNodeObjectInfo", "Object Info", "input"),
    ):
        # The menus themselves were read in the window. Here only the names.
        proofs.append(facts.expect(f"the name of a node ({menu})", bpy.types.Node.bl_rna_get_subclass(kind).name, title))
    it = follow("rubble")
    _mesh, copies, _dots = placed(it.obj)
    studio.said(text["s20"], f"it says {len(copies)}.")
    studio.said(lesson["goal"]["caption"], f"with {len(copies)} stones")
    free = min(point.xy.length for copy in copies for point in copy)
    proofs.append(f"{len(copies)} stones, the nearest {free:.2f} m from the middle")
    with_instances = _in_fbx(["Ground"])
    it = follow("rubble")
    it.realize()
    proofs.append(facts.expect("points in the .fbx with instances, and after Realize Instances", [with_instances, _in_fbx(["Ground"])], [(["Ground"], [81]), (["Ground"], [81 + 10 * len(copies)])]))
    it = follow("rubble")
    _apply(it.obj)
    proofs.append(facts.expect("points after Apply without Realize Instances", len(it.obj.data.vertices), 81))
    it = follow("rubble")
    heights = [min(point.z for point in copy) for copy in copies]
    proofs.append(f"the stones reach down to {min(heights):.2f} m, so they sit in the sand")
    it = follow("points")
    proofs.append(facts.expect("dots with Density 1", len(placed(it.obj)[2]), 17))
    return proofs


if __name__ == "__main__":

    def prove(lesson):
        build = json.loads((common.repo_root() / "lessons" / "assets" / LESSON_ID / "build.json").read_text())
        return [prove_steps(lesson, build), *prove_checks(lesson), *prove_facts(lesson)]

    studio.write_lesson_files(LESSON_ID, starter, export, prove, {}, limits=(80_000, 0), near=0.02)
