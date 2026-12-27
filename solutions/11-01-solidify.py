"""Makes the shoulder guard of lesson 11-01 as its steps do, proves the checks of the exercise and writes the shapes for the site.

The fighter is the one of level 5 in calm colors, as one mesh without bones. The guard is a copy of 8 faces of his left
arm, and Blender's own Solidify makes its wall. In build.json each side of the wall and each face of its rim has points
of its own, so that the rim can be folded away and the wall can be as thin as a sheet.

Run it with `node scripts/run-blender.mjs solutions/11-01-solidify.py`, then `npm run sync`.
"""

import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))

import common
import facts
import rigging
import shipping
import studio
from replay import Replay, choose

LESSON_ID = "11-01-solidify"
BUILD = common.repo_root() / "lessons" / "assets" / LESSON_ID / "build.json"
COLORS = {"Cloth": "#A39B8B", "Skin": "#C98A63", "Leather": "#4A2A1E", "Fire": "#F0641E", "Iron": "#6B7078"}
WAS = {"Shirt": "Cloth", "Trousers": "Leather", "Eyes": "Fire"}
IRON = list(COLORS).index("Iron")
NAMES = {"fighter": "Fighter", "guard": "ShoulderGuard"}
# The middles of the faces of the left arm that the steps copy: the first click, the five after it, and the two at the back.
FIRST = [(0.373, -0.034, 1.372)]
FIVE = [(0.373, 0.034, 1.372), (0.253, -0.037, 1.448), (0.253, 0.037, 1.448), (0.336, -0.068, 1.328), (0.235, -0.074, 1.393)]
BACK = [(0.336, 0.068, 1.328), (0.235, 0.074, 1.393)]
# The forearm of the left arm, from the elbow to the glove, and the ring of 6 faces around it.
FOREARM = ((0.413, 0, 1.264), (0.598, 0, 1.11))
# A sheet lies exactly on the cloth, and there two colors flicker. On the page it is this much higher.
LIFT = 0.0002
WALL, WIDER, SCALED = 0.02, 1.1, 1.5


def fighter():
    """The whole body with its corners on millimeters, and five materials. The body does not use the last one, Iron."""
    old = rigging.add_body()
    names = [slot.material.name for slot in old.material_slots]
    slots = [list(COLORS).index(WAS.get(names[face.material_index], names[face.material_index])) for face in old.data.polygons]
    old.data.materials.clear()
    for material in list(bpy.data.materials):
        bpy.data.materials.remove(material)
    for name, color in COLORS.items():
        old.data.materials.append(studio._material(name, color, 0.5 if name == "Iron" else 0.8))
    for vert in old.data.vertices:
        # The arms and the chest to a millimeter. For the legs and the hair a centimeter is enough.
        vert.co = [round(value, 3 if 0.9 < vert.co.z < 1.6 else 2) + 0.0 for value in vert.co]
    for face, slot in zip(old.data.polygons, slots):
        face.material_index = slot
    # Elbows and knees have three rings so that bones can bend them. One is enough here, and the page has less to load.
    bm = bmesh.new()
    bm.from_mesh(old.data)
    rings = [edge for edge in bm.edges if _ring(edge.verts[0].co) and _ring(edge.verts[0].co) == _ring(edge.verts[1].co)]
    if len(rings) != 2 * 2 * (8 + 6):
        common.fail(f"the extra rings have {len(rings)} edges")
    bmesh.ops.dissolve_edges(bm, edges=rings, use_verts=True)
    bm.to_mesh(old.data)
    bm.free()
    return old


def _ring(at) -> int:
    """Which of the extra rings of the knees and elbows a point is on, or 0."""
    side = abs(at.x)
    if side < 0.3:
        return next((number for number, height in ((1, 0.48), (2, 0.56)) if abs(at.z - height) < 0.002), 0)
    return next((number for number, ends in ((3, ((0.473, 1.289), (0.399, 1.201))), (4, ((0.496, 1.269), (0.422, 1.181)))) if _between(side, at.z, *ends)), 0)


def _between(x, z, one, two) -> bool:
    away = abs((x - one[0]) * (two[1] - one[1]) - (z - one[1]) * (two[0] - one[0])) / math.dist(one, two)
    return away < 0.004 and one[1] + 0.01 > z > two[1] - 0.01


def starter():
    common.reset_scene()
    return [fighter()]


def is_at(face, places, near=0.002) -> bool:
    middle = face.calc_center_median() if hasattr(face, "calc_center_median") else face.center
    return any((middle - Vector(place)).length < near for place in places)


def around_forearm(face, side=1) -> bool:
    """The ring of 6 faces between the elbow and the glove."""
    middle = face.calc_center_median() if hasattr(face, "calc_center_median") else face.center
    one, two = (Vector((side * x, y, z)) for x, y, z in FOREARM)
    along = (two - one).normalized()
    share = (middle - one).dot(along) / (two - one).length
    return 0.3 < share < 0.7 and (middle - one).cross(along).length < 0.09


def sheet(name, body, test):
    """A copy of some faces of the body, as Shift + D and P > Selection leave it, in iron."""
    bm = bmesh.new()
    bm.from_mesh(body.data)
    bmesh.ops.delete(bm, geom=[face for face in bm.faces if not test(face)], context="FACES")
    for face in bm.faces:
        face.material_index = IRON
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    for slot in body.material_slots:
        mesh.materials.append(slot.material)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def solidify(obj, thickness=WALL, offset=1.0, even=True, rim=True):
    """The modifier with the numbers of its panel."""
    modifier = obj.modifiers.new("Solidify", "SOLIDIFY")
    modifier.thickness, modifier.offset, modifier.use_even_offset, modifier.use_rim = thickness, offset, even, rim
    return modifier


def middle_of(obj) -> Vector:
    """The place that Origin to Geometry takes: the mean of the points."""
    return sum((vert.co for vert in obj.data.vertices), Vector()) / len(obj.data.vertices)


def larger(obj, by):
    middle = middle_of(obj)
    for vert in obj.data.vertices:
        vert.co = middle + (vert.co - middle) * by


def shown(obj):
    bpy.context.view_layer.update()
    return bpy.data.meshes.new_from_object(obj.evaluated_get(bpy.context.evaluated_depsgraph_get()))


def guard(edit=1.0, object_scale=1.0, flipped=False, rim=True, wall=True, **settings):
    """The guard of one stage, with every face of its wall in points of its own. The slots: 0 outside, 1 inside, 2 rim."""
    body = bpy.data.objects["Fighter"]
    obj = sheet("Sheet", body, lambda face: is_at(face, [*FIRST, *FIVE, *BACK]))
    larger(obj, edit)
    count, sides = len(obj.data.vertices), len(obj.data.polygons)
    if flipped:
        obj.data.flip_normals()
    solidify(obj, **settings)
    mesh = shown(obj)
    points = [vert.co.copy() for vert in mesh.vertices]
    own, moved = points[:count], points[count:]
    # Which half stays on the sheet depends on the side to which the wall grows.
    if (own[0] - obj.data.vertices[0].co).length > 1e-5:
        own, moved = moved, own
    if not wall:
        moved = own
    # Offset 1 keeps the sheet as the inside of the wall, and a flipped sheet as the outside of it.
    outside_is_own = flipped or settings.get("offset", 1) < 0
    outer, inner = (own, moved) if outside_is_own else (moved, own)
    middle = middle_of(obj)
    outer, inner = ([middle + (place - middle) * object_scale for place in side] for side in (outer, inner))
    outer, inner = ([Vector([round(value, 3) for value in place]) for place in side] for side in (outer, inner))
    if outside_is_own and not flipped or not wall:
        outer = [place + vert.normal * LIFT for place, vert in zip(outer, obj.data.vertices)]
    bm = bmesh.new()

    def face(places, slot):
        bm.faces.new([bm.verts.new(place) for place in places]).material_index = slot

    around = [tuple(side.vertices) for side in obj.data.polygons]
    if flipped:
        around = [side[::-1] for side in around]
    for side in around:
        face([outer[vert] for vert in side], 0)
    for side in around:
        face([inner[vert] for vert in side[::-1]], 1)
    edges = [(a, b) for side in around for a, b in zip(side, side[1:] + side[:1])]
    border = sorted((a, b) for a, b in edges if (b, a) not in edges)
    if len(mesh.polygons) != 2 * sides + len(border):
        common.fail(f"Solidify makes {len(mesh.polygons)} faces of {sides}, and the border has {len(border)} edges")
    ends = {vert: (bm.verts.new(outer[vert]), bm.verts.new(inner[vert] if rim else outer[vert])) for vert in sorted({vert for edge in border for vert in edge})}
    for a, b in border:
        bm.faces.new([ends[a][0], ends[a][1], ends[b][1], ends[b][0]]).material_index = 2
    made = bpy.data.meshes.new("ShoulderGuard")
    bm.to_mesh(made)
    bm.free()
    bpy.data.objects.remove(obj)
    obj = bpy.data.objects.new("ShoulderGuard", made)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def bracer(name="Bracer", side=1, thickness=WALL, **settings):
    obj = sheet(name, bpy.data.objects["Fighter"], lambda face: around_forearm(face, side))
    solidify(obj, thickness, **settings)
    return obj


def stage(options=None, wrist=False):
    fighter()
    if options is not None:
        guard(**options)
    if wrist:
        obj = bracer()
        mesh = shown(obj)
        for vert in mesh.vertices:
            vert.co = [round(value, 3) for value in vert.co]
        obj.modifiers.clear()
        obj.data = mesh


DONE = {"edit": WIDER}
STAGES = {
    "fighter": None,
    "sheet": {"wall": False},
    "inward": {"thickness": 0.01, "offset": -1, "even": False},
    "thick": {"even": False},
    "even": {},
    "hollow": {"rim": False},
    "scaled": {"object_scale": SCALED},
    "wider": DONE,
    "flipped": {**DONE, "flipped": True},
}

def slot(number):
    return lambda _at, _normal, own: own == number


PARTS = {
    "arm_first": ("Fighter", lambda at, _normal, _slot: is_at_place(at, FIRST)),
    "arm_five": ("Fighter", lambda at, _normal, _slot: is_at_place(at, FIVE)),
    "arm_back": ("Fighter", lambda at, _normal, _slot: is_at_place(at, BACK)),
    "arm": ("Fighter", lambda at, _normal, own: at.x > 0.2 and own != list(COLORS).index("Leather")),
    "cloth": ("Fighter", slot(0)),
    "skin": ("Fighter", slot(1)),
    "leather": ("Fighter", slot(2)),
    "fire": ("Fighter", slot(3)),
    "outside": ("ShoulderGuard", slot(0)),
    "inside": ("ShoulderGuard", slot(1)),
    "rim": ("ShoulderGuard", slot(2)),
    "bracer": "Bracer",
}


def is_at_place(at, places) -> bool:
    return any((at - Vector(place)).length < 0.002 for place in places)


def export(path):
    paint = lambda name: {"color": COLORS[name], "roughness": 0.5 if name == "Iron" else 0.8}
    paints = {"*": paint("Cloth"), "arm": paint("Skin"), "skin": paint("Skin"), "leather": paint("Leather"), "fire": paint("Fire")}
    paints |= dict.fromkeys(("outside", "inside", "rim", "bracer"), paint("Iron"))
    walls = [name for name in STAGES if name not in ("fighter", "sheet")]
    shipping.export(
        path, {**{name: lambda options=options: stage(options) for name, options in STAGES.items()}, "bracer": lambda: stage(DONE, wrist=True)}, PARTS, paints,
        by_modifier={name: ["inside", "rim"] if name in ("inward", "flipped") else ["outside", "rim"] for name in walls} | {"bracer": ["outside", "rim"]},
    )  # fmt: skip



def select(name):
    """A click on an object, in the viewport or in the Outliner."""
    return lambda: facts.click(bpy.data.objects[name])


def clicks(*places):
    return lambda: choose(lambda face: is_at(face, places))


def panel(**settings):
    def typed():
        modifier = bpy.context.object.modifiers["Solidify"]
        for name, value in settings.items():
            setattr(modifier, name, value)

    return typed


def prove_steps(lesson):
    """The keys of every step in the text, on the starter file."""
    facts.load_starter(lesson)
    names = {"fighter": "Fighter", "shoulderguard": "Fighter.001", "bracer": "Bracer"}
    replay = Replay(lesson, json.loads(BUILD.read_text()), plain=True, objects=names, near=0.0012)
    step = replay.step

    def numbered(number, *args, **more):
        # The sheet lies on the body, so some faces are there twice.
        step(number, *args, doubled=True, **more)

    def act(*acts):
        return lambda: [one() for one in acts]

    guard_ = lambda: bpy.data.objects["ShoulderGuard"]
    lines = [facts.expect("the starter holds", [obj.name for obj in bpy.context.selected_objects], ["Fighter"])]
    replay.seen += [1, 2]
    numbered(3, act(lambda: bpy.ops.object.mode_set(mode="EDIT"), lambda: bpy.ops.mesh.select_mode(type="FACE"), lambda: bpy.ops.object.mode_set(mode="OBJECT")))
    numbered(4, clicks(*FIRST))
    numbered(5, clicks(*FIRST, *FIVE))
    numbered(6, clicks(*FIRST, *FIVE, *BACK))

    def iron():
        bpy.ops.mesh.duplicate_move()
        bpy.context.object.active_material_index = IRON
        bpy.ops.object.material_slot_assign()

    numbered(7, iron)
    numbered(8, lambda: bpy.ops.mesh.separate(type="SELECTED"))
    numbered(9, select("Fighter.001"))

    def add():
        with facts.in_viewport():
            bpy.ops.object.modifier_add(type="SOLIDIFY")

    numbered(10, add)
    new = guard_().modifiers["Solidify"]
    lines.append(facts.expect("a new Solidify modifier", (new.solidify_mode, round(new.thickness, 4), new.offset, new.use_even_offset, new.use_rim, new.use_rim_only), ("EXTRUDE", 0.01, -1.0, False, True, False)))
    numbered(11, panel(offset=replay.says(11, r"type (1) and"), thickness=replay.says(11, r"Thickness (0\.02)")))
    wall = lambda: thickness_of(guard_())
    lines.append(f"without Even Thickness the thinnest place is {wall():.4f} m of {WALL}")
    if not 0.012 < wall() < 0.016:
        common.fail("the wall is not thinner at a corner")
    numbered(12, panel(use_even_offset=True))
    lines.append(f"with Even Thickness the thinnest place is {wall():.4f} m")
    if not 0.018 < wall() <= WALL:
        common.fail("Even Thickness does not make the wall even")
    numbered(13, panel(use_rim=False))
    numbered(14, panel(use_rim=True))
    numbered(15, lambda: bpy.ops.object.origin_set(type="ORIGIN_GEOMETRY", center="MEDIAN"))
    lines.append(facts.expect("the wall after S, 1.5", round(wall(), 3), 0.028))
    # Without a viewport, S takes the middle of the box and not that of the points.
    with facts.in_viewport():
        numbered(16)
    lines.append(facts.expect("the wall after S, 1.1 in Edit Mode", (round(wall(), 3), tuple(guard_().scale)), (0.018, (1, 1, 1))))
    numbered(17, lambda: bpy.ops.mesh.flip_normals())
    numbered(18)
    numbered(19)
    numbered(20)
    replay.all_after(0)
    return [*lines, replay.line()]


def thickness_of(obj) -> float:
    """The shortest way from a point of one side to the plane of a face of the other side, over all flat pieces of the wall."""
    mesh = shown(obj)
    mesh.transform(obj.matrix_world)
    half = len(mesh.vertices) // 2
    ways = []
    for face in mesh.polygons:
        if all(vert < half for vert in face.vertices):
            ways += [abs((mesh.vertices[vert + half].co - mesh.vertices[vert].co).dot(face.normal)) for vert in face.vertices]
    return min(ways)


def prove_checks(lesson):
    proofs = studio.Proofs(lesson)
    good, bad = proofs.good, proofs.bad
    THICK, EVEN, SINGLE, OUT, CLOSED, OUTWARD = "Its wall is", "The wall is just", "It is one wall", "The wall is outside", "The wall is closed", "All its faces"

    def scene(**settings):
        common.reset_scene()
        fighter()
        return bracer(**settings)

    def applied(obj):
        mesh = shown(obj)
        obj.modifiers.clear()
        obj.data = mesh

    scene()
    good("the bracer of the last hint")
    applied(scene())
    good("the same with the modifier applied")
    scene(side=-1, thickness=0.01)
    good("the right arm with 1 cm")
    scene(thickness=0.03)
    good("3 cm")
    obj = scene()
    larger(obj, 1.1)
    good("with some air, as the guard of the steps")
    guard(edit=WIDER)
    good("with the guard still there")
    obj = scene(offset=-1)
    obj.data.flip_normals()
    good("Offset -1 on faces that look inward")
    obj = scene()
    obj.modifiers["Solidify"].solidify_mode = "NON_MANIFOLD"
    obj.modifiers["Solidify"].nonmanifold_thickness_mode = "CONSTRAINTS"
    good("Mode Complex")

    def tube(sides=12, radius=0.105, inner=0.0, long=0.16):
        """A cylinder without its ends, turned into the arm. With `inner` it has a wall that was made by hand."""
        common.reset_scene()
        fighter()
        one, two = Vector(FOREARM[0]), Vector(FOREARM[1])
        turn = Matrix.Translation((one + two) / 2) @ (two - one).to_track_quat("Z", "Y").to_matrix().to_4x4()
        bm = bmesh.new()
        rings = [[bm.verts.new(turn @ Vector((r * math.cos(k * math.tau / sides), r * math.sin(k * math.tau / sides), z))) for k in range(sides)] for r, z in ([(radius, -long / 2), (radius, long / 2)] + ([(inner, long / 2), (inner, -long / 2)] if inner else []))]
        for one_, other in zip(rings, rings[1:] + (rings[:1] if inner else [])):
            for k in range(sides):
                bm.faces.new((one_[k], one_[(k + 1) % sides], other[(k + 1) % sides], other[k]))
        mesh = bpy.data.meshes.new("Bracer")
        bm.to_mesh(mesh)
        bm.free()
        obj = bpy.data.objects.new("Bracer", mesh)
        bpy.context.scene.collection.objects.link(obj)
        return obj

    solidify(tube())
    good("a cylinder without ends, with Solidify")
    solidify(tube(6), even=False)
    good("a cylinder of 6 sides without Even Thickness, thinner but the same everywhere")
    tube(inner=0.085)
    good("a wall made by hand, with Extrude and Scale")
    solidify(tube(radius=0.095), offset=0)
    good("a wider sheet with Offset 0")

    # Each mistake alone.
    everything = [check["label"] for check in lesson["checks"]]
    common.reset_scene()
    fighter()
    guard(edit=WIDER)
    bad("the guard of the steps", *everything, silent="No object")
    bpy.data.objects["ShoulderGuard"].name = "Bracer"
    bad("the guard with the name Bracer", "It goes all the way")
    obj = scene()
    obj.modifiers.clear()
    bad("a sheet", THICK, EVEN, SINGLE, CLOSED)
    scene(thickness=0.05)
    bad("5 cm", THICK)
    scene(thickness=0.004)
    bad("4 mm", THICK)
    scene(even=False)
    bad("without Even Thickness", EVEN)
    scene(offset=-1)
    bad("Offset -1", OUT)
    scene(offset=0)
    bad("Offset 0", OUT)
    obj = scene()
    obj.data.flip_normals()
    bad("faces that look inward", OUT)
    scene(rim=False)
    bad("Fill off", CLOSED)
    obj = scene()
    obj.modifiers["Solidify"].use_rim_only = True
    bad("Only Rim", THICK, EVEN, SINGLE, CLOSED)
    obj = scene()
    solidify(obj, 0.01)
    bad("two modifiers", THICK, EVEN, SINGLE, OUT, CLOSED, OUTWARD)
    obj = scene()
    applied(obj)
    solidify(obj, 0.02, offset=-1)
    bad("applied and added again", THICK, EVEN, SINGLE)
    obj = scene()
    obj.data.transform(Matrix.Scale(1 / 1.5, 4))
    obj.scale = [1.5] * 3
    bad("a scale of 1.5", "Its scale")
    applied(obj := scene())
    obj.data.flip_normals()
    bad("an applied wall that is inside out", OUTWARD)
    obj = scene()
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.faces.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=bm.faces[:3], context="FACES")
    bm.to_mesh(obj.data)
    bm.free()
    bad("half a ring", "It goes all the way")
    obj = scene()
    smooth = obj.modifiers.new("Subdivision", "SUBSURF")
    smooth.levels, smooth.subdivision_type = 3, "SIMPLE"
    bad("three times subdivided", "It is light")
    applied(obj := tube(8, 0.1, 0.0))
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.holes_fill(bm, edges=bm.edges)
    bm.to_mesh(obj.data)
    bm.free()
    bad("a solid block around the arm", THICK, OUT)
    return proofs


def prove_facts(_lesson):
    keys = facts.Keys()
    return [
        facts.expect("Alt + N in Edit Mode", keys.on("Mesh", "N", alt=True), ["VIEW3D_MT_edit_mesh_normals"]),
        facts.expect("P in Edit Mode", keys.on("Mesh", "P"), ["mesh.separate"]),
        facts.expect("the FBX export applies modifiers", bpy.ops.export_scene.fbx.get_rna_type().properties["use_mesh_modifiers"].default, True),
    ]


if __name__ == "__main__":
    studio.write_lesson_files(LESSON_ID, starter, export, lambda lesson: [*prove_steps(lesson), *prove_checks(lesson), *prove_facts(lesson)], {}, limits=(80_000, 0), near=0.012)
