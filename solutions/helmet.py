"""The helmet and the shield of lesson 10-01, built from the numbers of their drawings in `drawings.py`.

The rows of the helmet are given by hand. Its strip, its crest and its eyes come from Blender's own operators, the same
ones as in the steps. Each point remembers where it was before each of them, so every step gets its shape.
"""

import bmesh
import bpy
import numpy as np

import common
from drawings import HELMET, SHIELD

RINGS = [(-1, -1), (0, -1), (1, -1), (1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0)]
# Every point of the block with its three cuts: its row, and whether it is left or right, and in front or at the back.
POINTS = [(row, *way) for row in range(6) for way in RINGS] + [(0, 0, 0), (5, 0, 0)]
BLOCK = (0.1, 0.16, 0.3)
CREST, SLIT, DEEP = 0.05, HELMET["slit"], 0.03
CREST_FROM = 3  # the row where the crest begins
EYES_BETWEEN = (2, 3)


def _faces():
    number = {point: index for index, point in enumerate(POINTS)}
    faces = []
    for row in range(5):
        for one, two in zip(RINGS, RINGS[1:] + RINGS[:1]):
            faces.append([number[(row, *one)], number[(row, *two)], number[(row + 1, *two)], number[(row + 1, *one)]])
    for start in (1, 3, 5, 7):
        ring = [RINGS[(start + step) % 8] for step in (0, 1, 2)]
        faces.append([number[(5, *way)] for way in ring] + [number[(5, 0, 0)]])
        faces.append([number[(0, *way)] for way in reversed(ring)] + [number[(0, 0, 0)]])
    return faces


def rows(height=None, wide=None, deep=None, side=True, middle=True, rounded=True):
    """The points of the block. The lists give a row its height, its width and its depth, and None where it is as it was cut.

    Without `side` or `middle` that cut is not made yet, and its points lie on a corner.
    """
    plan, found = HELMET, []
    for row, x, y in POINTS:
        z = plan["rows"][row] if height and height[row] else BLOCK[2] * row / 5
        across = plan["wide"][row] / plan["round"] if wide and wide[row] else BLOCK[0]
        front, back = (plan["front"][row], plan["back"][row]) if deep and deep[row] else (-BLOCK[1] * plan["round"], BLOCK[1] * plan["round"])
        half, shift = (back - front) / 2 / plan["round"], (back + front) / 2
        x_part, y_part = x or (0 if middle else 1), y or (0 if side else 1)
        bulge = plan["round"] if rounded else 1
        found.append((across * x_part * (bulge if y == 0 else 1), shift + half * y_part * (bulge if x == 0 else 1), z))
    return found


def folded(points):
    """The block before its rows are cut: the four rows between lie on the lowest one."""
    return [(x, y, z if row in (0, 5) else 0.0) for (row, _x, _y), (x, y, z) in zip(POINTS, points)]


def new(name, points, faces):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(points, [], faces)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    return obj


def _where(obj):
    return np.array([tuple(vert.co) for vert in obj.data.vertices])


def _pick(test, kind):
    """Selects in Edit Mode what `test` is true for."""
    bpy.ops.mesh.select_mode(type=kind)
    bpy.ops.mesh.select_all(action="DESELECT")
    bm = bmesh.from_edit_mesh(bpy.context.object.data)
    for part in bm.edges if kind == "EDGE" else bm.faces:
        if test(part):
            part.select_set(True)
    bmesh.update_edit_mesh(bpy.context.object.data)


def in_crest(face) -> bool:
    """A face of the strip that the crest grows from."""
    line = HELMET["rows"][CREST_FROM] - 0.001
    return all(abs(vert.co.x) < HELMET["crest_wide"] + 0.002 and vert.co.z > line for vert in face.verts)


def is_eye(face) -> bool:
    low, high = (HELMET["rows"][row] for row in EYES_BETWEEN)
    middle = face.calc_center_median()
    return low < middle.z < high and middle.y < 0 and 0.03 < abs(middle.x) and face.normal.y < -0.5


def _grown(obj, before, act):
    """Runs an operator that adds points, each on an edge from an old one. Gives for each point its number in `before`, and for a new one that of the old point beside it."""
    bpy.ops.object.mode_set(mode="EDIT")
    act()
    bpy.ops.object.mode_set(mode="OBJECT")
    after = _where(obj)
    old = [next((number for number, place in enumerate(before) if np.abs(place - spot).max() < 1e-6), None) for spot in after]
    beside = list(old)
    for edge in obj.data.edges:
        for one, two in (edge.vertices, reversed(edge.vertices)):
            if old[one] is None and old[two] is not None:
                beside[one] = old[two]
    if None in beside:
        common.fail("a new point of the helmet has no old one beside it")
    return after, beside, [number is None for number in old]


def helmet(name="Helmet"):
    """The finished helmet in the scene, and its points in each of the shapes of the lesson."""
    all_rows, none = [True] * 6, [False] * 6
    fitted = {"height": all_rows, "wide": all_rows, "deep": all_rows}
    stages = {
        "block": folded(rows(side=False, middle=False, rounded=False)),
        "columns": rows(side=False, rounded=False),
        "cuts": rows(rounded=False),
        "round": rows(),
        "first_row": rows(all_rows[:1] + none[1:], all_rows[:1] + none[1:]),
        "front_fit": rows(all_rows, all_rows),
        "side_rows": rows(all_rows, all_rows, none[:1] + all_rows[1:]),
        "side_fit": rows(**fitted),
    }
    obj = new(name, stages["side_fit"], _faces())
    before = _where(obj)
    bpy.ops.object.mode_set(mode="EDIT")
    _pick(lambda edge: all(abs(vert.co.x) < 1e-6 for vert in edge.verts), "EDGE")
    bpy.ops.mesh.bevel(offset=HELMET["crest_wide"], affect="EDGES")
    bpy.ops.object.mode_set(mode="OBJECT")
    after = _where(obj)
    # A point of the strip was the nearest one on the middle line.
    middle = [number for number, spot in enumerate(before) if abs(spot[0]) < 1e-6]
    first = [min(middle if abs(spot[0]) < 0.02 else range(len(before)), key=lambda number: np.abs(before[number] - spot).sum()) for spot in after]
    stages = {key: np.array(points)[first] for key, points in stages.items()} | {"strip": after}
    origin = [POINTS[number] for number in first]

    def grow(act, key, move=None):
        nonlocal origin
        last = next(reversed(stages.values()))
        after, beside, fresh = _grown(obj, last, act)
        for one, points in stages.items():
            stages[one] = points[beside]
        origin = [None if new else origin[number] for number, new in zip(beside, fresh)]
        stages[key] = after
        return beside, fresh

    def raise_crest():
        _pick(in_crest, "FACE")
        bpy.ops.mesh.extrude_region_shrink_fatten(TRANSFORM_OT_shrink_fatten={"value": CREST})

    beside, fresh = grow(raise_crest, "crest_up")
    pairs = {number: crest_pair(stages["strip"][number]) for number, new in enumerate(fresh) if new}
    corners = stages["crest_up"].copy()
    for number, pair in pairs.items():
        corners[number][1:] = HELMET["crest"][pair]
    # All points of the crest keep their place across, as when a pair moves with G in the side view.
    stages["crest"] = corners
    for vert, spot in zip(obj.data.vertices, corners):
        vert.co = spot
    obj.data.update()

    def inset():
        _pick(is_eye, "FACE")
        bpy.ops.mesh.inset(thickness=SLIT, use_individual=False)

    grow(inset, "eye_rims")

    def push():
        _pick(lambda face: len(face.verts) == 4 and all(any((vert.co - other).length < 1e-6 for other in rims) for vert in face.verts), "FACE")
        bm = bmesh.from_edit_mesh(obj.data)
        along = sum((face.normal * face.calc_area() for face in bm.faces if face.select), 0 * bm.faces[:][0].normal).normalized() * -DEEP
        bpy.ops.mesh.extrude_region_move(TRANSFORM_OT_translate={"value": along})

    from mathutils import Vector

    rims = [Vector(spot) for spot, home, other in zip(stages["eye_rims"], stages["crest"], origin) if other is None and home[2] < 0.19 and home[1] < 0 and abs(home[2] - spot[2]) > 0.001]
    grow(push, "helmet")
    in_order(obj)
    return obj, stages, origin


def in_order(obj):
    """Extrude makes its new faces in another order each time. Sorted by their points, the file stays the same."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.index_update()
    for number, face in enumerate(sorted(bm.faces, key=lambda face: sorted(vert.index for vert in face.verts))):
        face.index = number
    bm.faces.sort()
    bm.to_mesh(obj.data)
    bm.free()


def crest_pair(spot) -> int:
    """Which of the seven pairs of the crest grew from this place of the strip, from the front to the back."""
    row = int(np.argmin([abs(spot[2] - height) for height in HELMET["rows"]]))
    if row == 5 and abs(spot[1]) < 0.02:
        return 3
    return row - CREST_FROM if spot[1] < 0 else 6 - (row - CREST_FROM)


def groups_of(obj, stages) -> dict:
    """The faces of the finished helmet by what they are."""
    crest, strip, rims, end = (stages[key] for key in ("crest_up", "strip", "eye_rims", "helmet"))
    moved = {
        "crest": np.abs(crest - strip).max(axis=1) > 1e-6,
        "rim": np.abs(rims - stages["crest"]).max(axis=1) > 1e-6,
        "floor": np.abs(end - rims).max(axis=1) > 1e-6,
    }
    groups = {name: [] for name in ("dome", "strip_front", "strip_rest", "crest_sides", "crest_top", "eye_rims", "eye_walls", "eye_floors")}
    for face in obj.data.polygons:
        verts = list(face.vertices)
        count = {key: sum(bool(flags[vert]) for vert in verts) for key, flags in moved.items()}
        if count["crest"]:
            name = "crest_top" if count["crest"] == 4 else "crest_sides"
        elif count["floor"]:
            name = "eye_floors" if count["floor"] == 4 else "eye_walls"
        elif count["rim"]:
            name = "eye_rims"
        elif all(abs(strip[vert][0]) < 0.014 for vert in verts):
            name = "strip_front" if strip[verts][:, 1].mean() < -0.1 else "strip_rest"
        else:
            name = "dome"
        groups[name].append(face.index)
    return groups


def shield(name="Shield"):
    """A board bent forward in the middle, with a row of points for each bend of its drawings."""
    plan, points, faces = SHIELD, [], []
    for z, wide, front, back in zip(plan["rows"], plan["wide"], plan["front"], plan["back"]):
        rim = back - plan["thick"]
        points += [(-wide, rim, z), (0, front, z), (wide, rim, z), (wide, back, z), (0, front + plan["thick"], z), (-wide, back, z)]
    for row in range(len(plan["rows"]) - 1):
        low = 6 * row
        faces += [[low + one, low + (one + 1) % 6, low + 6 + (one + 1) % 6, low + 6 + one] for one in range(6)]
    top = len(points) - 6
    faces += [[1, 0, 5, 4], [2, 1, 4, 3], [top, top + 1, top + 4, top + 5], [top + 1, top + 2, top + 3, top + 4]]
    return new(name, points, faces)
