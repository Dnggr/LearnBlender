"""The rules of the project 9-08: a whole scene, with pieces of a kit on a ground and a free middle for a fight.

They ask what a game asks: can the fighter stand, walk and get in, does anything hang in the air, is it light enough.
So they measure what is shown in the world and know no names but the ground and the collection of the pieces. The figure
in the middle stands for the fighter, and nothing is in the way of itself: `_is_fighter` says what is left out.
"""

import math
from statistics import median
from typing import NamedTuple

from mathutils import Vector
from mathutils.bvhtree import BVHTree

from . import fbx_rules, kit_rules, node_rules, palette_rules, rules
from .places import Fault, objects_at
from .press import kept
from .rules import OK, Result

DOWN = Vector((0, 0, -1))
# How high a step the fighter can take, and how much room he needs over his feet. 0.3 is the Step Offset of a new
# Character Controller in Unity.
STEP, ROOM = 0.3, 2.0
# How far a piece may be from what it stands on, in meters.
NEAR = 0.1
# Something with more faces than this is taken as its box, so that a sculpt in the scene does not hold Blender up.
MOST = 60_000


class _Thing(NamedTuple):
    obj: object
    points: list
    faces: list
    tree: BVHTree
    low: Vector
    high: Vector

    @property
    def size(self) -> Vector:
        return self.high - self.low


class _Ground(NamedTuple):
    obj: object
    tree: BVHTree
    low: Vector
    high: Vector
    # The points of each stone that the nodes put on it.
    copies: list

    @property
    def middle(self) -> Vector:
        return (self.low + self.high) / 2

    def height(self, x: float, y: float) -> float | None:
        place = self.tree.ray_cast(Vector((x, y, self.high.z + 1)), DOWN)[0]
        return None if place is None else place.z


def _box(points) -> tuple[Vector, Vector]:
    low, high = (Vector([pick(point[axis] for point in points) for axis in range(3)]) for pick in (min, max))
    return low, high


def _is_fighter(obj) -> bool:
    """The figure of the starter file, or a fighter with bones and what hangs on them."""
    if obj.name.lower().startswith(("figure", "fighter")) or any(modifier.type == "ARMATURE" for modifier in obj.modifiers):
        return True
    while obj := obj.parent:
        if obj.type == "ARMATURE":
            return True
    return False


@kept
def _thing(context, obj) -> _Thing | None:
    """What is shown of a mesh or a curve, in the world. None when it has no faces."""
    shown = obj.evaluated_get(context.evaluated_depsgraph_get())
    mesh = shown.to_mesh()
    if mesh is None or not mesh.polygons:
        return None
    try:
        if len(mesh.polygons) > MOST:
            places = node_rules._world(obj.matrix_world, node_rules._places(mesh))
            return _as_box(obj, Vector(places.min(axis=0)), Vector(places.max(axis=0)))
        points = [obj.matrix_world @ vert.co for vert in mesh.vertices]
        faces = [tuple(face.vertices) for face in mesh.polygons]
    finally:
        shown.to_mesh_clear()
    return _Thing(obj, points, faces, BVHTree.FromPolygons(points, faces), *_box([points[number] for face in faces for number in face]))


def _as_box(obj, low: Vector, high: Vector) -> _Thing:
    points = [Vector((x, y, z)) for z in (low.z, high.z) for x, y in ((low.x, low.y), (high.x, low.y), (high.x, high.y), (low.x, high.y))]
    faces = [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    return _Thing(obj, points, faces, BVHTree.FromPolygons(points, faces), low, high)


def _shown(context) -> list:
    return [obj for obj in context.scene.objects if obj.type in {"MESH", "CURVE"} and obj.visible_get(view_layer=context.view_layer) and not obj.hide_render and not rules.no_place(obj)]


@kept
def _things(context, ground: str) -> list[_Thing]:
    """Everything with faces that stands on the ground, without the ground and the fighter."""
    found = [_thing(context, obj) for obj in _shown(context) if obj.name != ground and not _is_fighter(obj)]
    return [thing for thing in found if thing]


@kept
def _ground(context, name: str) -> tuple[_Ground | None, Result | None]:
    with node_rules._open_scatter(context, name) as (scatter, failure):
        if failure:
            return None, failure
        if not scatter.ground:
            return None, (False, f'There is no surface to walk on in "{name}"')
        places = scatter.ground.points
        low, high = Vector(places.min(axis=0)), Vector(places.max(axis=0))
        ground = _Ground(scatter.obj, scatter.tree, low, high, [piece.points for piece in scatter.copies])
    if min(ground.high.x - ground.low.x, ground.high.y - ground.low.y) < 4:
        return None, Fault(f'"{name}" is too small: {ground.high.x - ground.low.x:.1f} x {ground.high.y - ground.low.y:.1f} m', objects_at(ground.obj))
    if max(ground.high.x - ground.low.x, ground.high.y - ground.low.y) > 100:
        return None, Fault(f'"{name}" is too large: {ground.high.x - ground.low.x:.1f} x {ground.high.y - ground.low.y:.1f} m', objects_at(ground.obj))
    return ground, None


def _solids(thing: _Thing, x: float, y: float) -> list[tuple]:
    """From where to where a thing is solid over a place, as (low, high)."""
    if not (thing.low.x <= x <= thing.high.x and thing.low.y <= y <= thing.high.y):
        return []
    found, top, at = [], None, thing.high.z + 1
    for _look in range(40):
        place, normal, _face, _far = thing.tree.ray_cast(Vector((x, y, at)), DOWN)
        if place is None:
            break
        if top is None:
            top = place.z
        elif normal.z < 0:
            found.append((place.z, top))
            top = None
        at = place.z - 1e-4
    return found if top is None else [*found, (top, top)]


class _Scene:
    """The ground with everything on it, seen from above."""

    def __init__(self, context, ground: _Ground, things: list[_Thing]):
        self.ground, self.things = ground, things
        self.middle = ground.middle
        levels = [found[0] for found in (self.stand(self.middle.x + x, self.middle.y + y) for x, y in _disk(4)) if found]
        self.level = median(levels) if levels else None
        # A stone is measured as a box. A low one is only a step.
        self.stones = [(low, high) for low, high in map(_box, ground.copies)]

    def solids(self, x: float, y: float) -> list[tuple]:
        return [(low, high, thing.obj) for thing in self.things for low, high in _solids(thing, x, y)]

    def stand(self, x: float, y: float, room: float = ROOM) -> tuple | None:
        """How high the feet of someone are who stands here, and on what. A thing with `room` under it is overhead."""
        height = self.ground.height(x, y)
        if height is None:
            return None
        below = self.ground.obj
        for low, high, obj in sorted(self.solids(x, y), key=lambda one: one[:2]):
            if high > height and low - height < room:
                height, below = high, obj
        return height, below


def _disk(radius: float, step: float = 0.4) -> list[tuple]:
    """Places in a circle around the middle, evenly apart, and close together along its edge."""
    count = math.ceil(radius / step)
    inside = [(x * step, y * step) for x in range(-count, count + 1) for y in range(-count, count + 1) if math.hypot(x, y) * step < radius]
    return inside + [(radius * math.cos(turn * math.pi / 32), radius * math.sin(turn * math.pi / 32)) for turn in range(64)]


@kept
def _open_scene(context, ground: str) -> tuple[_Scene | None, Result | None]:
    found, failure = _ground(context, ground)
    if failure:
        return None, failure
    scene = _Scene(context, found, _things(context, ground))
    return (scene, None) if scene.level is not None else (None, Fault(f'"{ground}" has a hole in the middle', objects_at(found.obj)))


def _pieces(context, collection: str) -> tuple[list, Result | None]:
    """The visible meshes and curves in a collection and in those inside it, without the fighter."""
    if problem := rules.no_collection(context, collection):
        return [], (False, problem)
    held = context.blend_data.collections[collection].all_objects
    shown = [obj for obj in _shown(context) if obj.name in held and not _is_fighter(obj)]
    if not shown:
        return [], (False, f'The collection "{collection}" has no piece that is shown')
    return shown, None


def _sign(obj) -> tuple:
    """What two meshes of the same shape have in common, however they are placed."""
    corners = obj.bound_box
    size = tuple(round(max(corner[axis] for corner in corners) - min(corner[axis] for corner in corners), 2) for axis in range(3))
    return len(obj.data.vertices), len(obj.data.polygons), size


def arena_pieces(context, collection: str, at_least: int, kinds: int) -> Result:
    """The collection holds at least this many pieces of this many kinds. Pieces of one shape are linked copies."""
    pieces, failure = _pieces(context, collection)
    if failure:
        return failure
    meshes = [obj for obj in pieces if obj.type == "MESH"]
    signs, places = {}, {}
    for obj in meshes:
        first = signs.setdefault(_sign(obj), obj)
        if first.data != obj.data:
            return Fault(f'"{obj.name}" looks like "{first.name}", but it has a mesh of its own', objects_at(obj))
        spot = (obj.data.name, *(round(value, 2) for row in obj.matrix_world for value in row))
        if other := places.setdefault(spot, obj) if spot not in places else places[spot]:
            if other != obj:
                return Fault(f'"{other.name}" and "{obj.name}" are in the same place, so you see only one', objects_at(obj))
    if len(pieces) < at_least:
        return False, f'"{collection}" holds {len(pieces)} {"piece" if len(pieces) == 1 else "pieces"}, needs {at_least}'
    # A rope that is still a curve is a kind of its own.
    found = len(signs) + len({obj.data for obj in pieces if obj.type == "CURVE"})
    if found < kinds:
        return False, f'"{collection}" holds {found} different {"piece" if found == 1 else "pieces"}, needs {kinds}'
    return OK


def arena_on_grid(context, collection: str, step: float = 0.5, share: float = 0.75, tolerance: float = 0.01) -> Result:
    """Most pieces stand straight, with a side on a line of the grid along X and along Y. A fallen one may lie anywhere."""
    pieces, failure = _pieces(context, collection)
    if failure:
        return failure
    off, why = [], ""
    meshes = [obj for obj in pieces if obj.type == "MESH"]
    for obj in meshes:
        piece, problem = kit_rules._piece(context, obj)
        if problem:
            return problem
        ways = [min(abs(value - round(value / step) * step) for value in (piece.low[axis], piece.high[axis])) for axis in (0, 1)]
        if piece.turned > 0.5:
            why = why or f'"{obj.name}" is turned by {round(piece.turned)}°'
        elif max(ways) > tolerance:
            why = why or f'"{obj.name}" is {max(ways) * 100:.0f} cm beside a line'
        else:
            continue
        off.append(obj)
    if len(off) <= (1 - share) * len(meshes) + 1e-6:
        return OK
    return Fault(f"{len(off)} of {len(meshes)} pieces are not on the grid. {why}", objects_at(*off))


def _feet(thing: _Thing) -> list[Vector]:
    """Places on the underside of a piece, a little inside its edge."""
    low = [point for point in thing.points if point.z < thing.low.z + 0.03]
    middle = sum(low, Vector()) / len(low)
    return [middle, *(point.lerp(middle, 0.06) for point in low)]


def _hangs(thing: _Thing) -> bool:
    """A banner, a rope or a chain is thin and not flat on the ground. It may hang on the side of another piece."""
    thin = min(thing.size.x, thing.size.y)
    return thin <= 0.35 and thing.size.z >= 0.9 * thin


def _held_by(thing: _Thing, things: list[_Thing], ground: _Ground) -> list:
    """The names of what a piece stands or hangs on. The ground is None."""
    feet = _feet(thing)
    needed = max(1, len(feet) / 4)
    heights = [ground.height(foot.x, foot.y) for foot in feet]
    held = [None] if sum(height is not None and height >= foot.z - NEAR for foot, height in zip(feet, heights)) >= needed else []
    near = [other for other in things if other is not thing and all(other.low[axis] - 0.05 <= thing.high[axis] and other.high[axis] + 0.05 >= thing.low[axis] - NEAR for axis in range(3))]
    below = 0
    for foot in feet:
        under = [other.obj.name for other in near for low, high in _solids(other, foot.x, foot.y) if high >= foot.z - NEAR and low < foot.z + 0.05]
        below += bool(under)
        held += under
    if below < needed and held != [None]:
        held = held[:1] if held[:1] == [None] else []
    if not held and _hangs(thing):
        tree = BVHTree.FromPolygons(thing.points, thing.faces, epsilon=0.03)
        held = [other.obj.name for other in near if tree.overlap(BVHTree.FromPolygons(other.points, other.faces, epsilon=0.03))]
        far = [obj for obj in near if obj.tree.find_nearest(thing.points[0])[3] is not None]
        held += [other.obj.name for other in far if min(other.tree.find_nearest(point)[3] for point in thing.points) < 0.08]
    return held


def arena_stands(context, collection: str, ground: str, seen: float = 0.4) -> Result:
    """Every piece stands on the ground, or on one that does. A share of `seen` of its height must be over the ground."""
    pieces, failure = _pieces(context, collection)
    if failure:
        return failure
    land, failure = _ground(context, ground)
    if failure:
        return failure
    things = _things(context, ground)
    held = {thing.obj.name: _held_by(thing, things, land) for thing in things}
    firm = {name for name, by in held.items() if None in by}
    while more := {name for name, by in held.items() if name not in firm and firm.intersection(by)}:
        firm |= more
    names = {obj.name for obj in pieces}
    beside, over, under = [], [], []
    for thing in (thing for thing in things if thing.obj.name in names):
        spots = [land.height(thing.low.x + thing.size.x * a, thing.low.y + thing.size.y * b) for a in (0.1, 0.5, 0.9) for b in (0.1, 0.5, 0.9)]
        spots = [spot for spot in spots if spot is not None]
        if not spots:
            beside.append(thing.obj)
        elif thing.obj.name not in firm:
            over.append(thing.obj)
        elif thing.high.z - median(spots) < seen * thing.size.z:
            under.append(thing.obj)
    for wrong, one, more in (
        (beside, "stands beside the ground, over nothing", "stand beside the ground, over nothing"),
        (over, "hangs in the air", "hang in the air"),
        (under, "is mostly under the ground", "are mostly under the ground"),
    ):
        if wrong:
            who = f'"{wrong[0].name}" {one}' if len(wrong) == 1 else f'"{wrong[0].name}" and {len(wrong) - 1} more {more}'
            return Fault(who, objects_at(*wrong))
    return OK


def arena_free(context, ground: str, radius: float) -> Result:
    """In a circle around the middle the floor is nearly level, and nothing stands or lies on it."""
    scene, failure = _open_scene(context, ground)
    if failure:
        return failure
    spots = [scene.stand(scene.middle.x + x, scene.middle.y + y) for x, y in _disk(radius)]
    if not all(spots):
        return Fault("There is no ground in a part of the middle", objects_at(scene.ground.obj))
    level = median(height for height, _obj in spots)
    # Something thin can stand between two of the places that were looked at.
    inside = lambda point: math.hypot(point[0] - scene.middle.x, point[1] - scene.middle.y) < radius - 0.05  # noqa: E731
    tall = {obj.name: obj for height, obj in spots if height > level + STEP + 0.005 and obj != scene.ground.obj}
    tall |= {thing.obj.name: thing.obj for thing in scene.things if any(inside(point) and level + STEP + 0.005 < point.z < level + ROOM for point in thing.points)}
    if tall:
        first = next(iter(tall))
        return Fault(f'"{first}" stands in the middle' if len(tall) == 1 else f'"{first}" and {len(tall) - 1} more stand in the middle', objects_at(*tall.values()))
    heights = [height for height, _obj in spots]
    rise = max(heights) - min(heights)
    if rise > STEP + 0.005:
        return Fault(f"Within {radius:g} m of the middle the floor goes up and down by {rise * 100:.0f} cm. The fighter can step over {STEP * 100:.0f} cm", objects_at(scene.ground.obj))
    lying = sum(any(inside(point) for point in stone) for stone in scene.ground.copies)
    if lying:
        return Fault(f"{lying} of {len(scene.ground.copies)} stones {'lies' if lying == 1 else 'lie'} in the middle, less than {radius:g} m from the center", objects_at(scene.ground.obj))
    return OK


def arena_rubble(context, ground: str, other: str, at_least: int, at_most: int, slack: float = 0.1) -> Result:
    """The nodes put this many copies of `other` on the ground. Nearly all of them touch it and can be seen.

    A stone on a hill is deep in it on one side, so this is milder than `scatter_on_ground`.
    """
    result = node_rules.scatter_count(context, ground, other, at_least, at_most)
    if not result[0]:
        return result
    with node_rules._open_scatter(context, ground) as (scatter, failure):
        if failure:
            return failure
        if not scatter.ground:
            return False, f'The ground of "{ground}" is gone, so no stone lies on it'
        gaps = [node_rules._gaps(scatter, piece.points) for piece in scatter.copies]
    over = sum(bool(one) and min(one) > 0.05 for one in gaps)
    under = sum(bool(one) and max(one) < 0.02 for one in gaps)
    if over + under <= slack * len(gaps):
        return OK
    what = f"{over} of {len(gaps)} stones hang over the ground" if over >= under else f"{under} of {len(gaps)} stones are under the ground"
    return Fault(what, objects_at(context.scene.objects[ground]))


def arena_closed(context, ground: str, high: float = 1.5, share: float = 0.5) -> Result:
    """On at least this share of the way around, a wall or a hill of this height stands between the middle and the edge."""
    scene, failure = _open_scene(context, ground)
    if failure:
        return failure
    shut = 0
    size = scene.ground.high - scene.ground.low
    for turn in range(72):
        way = Vector((math.cos(turn * math.pi / 36), math.sin(turn * math.pi / 36)))
        reach = min(size[axis] / 2 / max(abs(way[axis]), 1e-6) for axis in (0, 1))
        for step in range(int((reach - 2) / 0.25)):
            x, y = scene.middle.xy + way * (2 + step * 0.25)
            top = max([scene.ground.height(x, y) or -math.inf, *(one[1] for one in scene.solids(x, y))])
            if top >= scene.level + high - 0.01:
                shut += 1
                break
    if shut >= share * 72:
        return OK
    return Fault(f"Walls and hills of {high:g} m stand on {round(shut / 0.72)}% of the way around, needs {share * 100:.0f}%", objects_at(scene.ground.obj))


def arena_way(context, ground: str, width: float, height: float) -> Result:
    """A way leads from the edge of the ground to the middle, as wide and as high as this, without a high step."""
    scene, failure = _open_scene(context, ground)
    if failure:
        return failure
    if _leads_in(scene, width, height):
        return OK
    here = objects_at(scene.ground.obj)
    if _leads_in(scene, width, 0.5):
        return Fault(f"The way in is too low. The fighter needs {height:g} m over his feet", here)
    if _leads_in(scene, 0.5, height):
        return Fault(f"The way in is too narrow. It must be {width:g} m wide all along", here)
    return Fault("No way leads from the edge of the ground to the middle. Walls, stones or steep hills are in the way", here)


def _leads_in(scene: _Scene, width: float, height: float, cell: float = 0.25) -> bool:
    size = scene.ground.high - scene.ground.low
    if max(size.x, size.y) > 40:
        cell = max(size.x, size.y) / 160
    across, along = (max(2, round(size[axis] / cell)) for axis in (0, 1))
    feet = {}
    for i in range(across):
        for j in range(along):
            found = scene.stand(scene.ground.low.x + (i + 0.5) * size.x / across, scene.ground.low.y + (j + 0.5) * size.y / along, height)
            if found:
                feet[i, j] = found[0]
    # A stone that is higher than a step is in the way.
    for low, high in scene.stones:
        for i in range(math.ceil((low.x - scene.ground.low.x) / cell - 0.5), math.floor((high.x - scene.ground.low.x) / cell - 0.5) + 1):
            for j in range(math.ceil((low.y - scene.ground.low.y) / cell - 0.5), math.floor((high.y - scene.ground.low.y) / cell - 0.5) + 1):
                if (i, j) in feet:
                    feet[i, j] = max(feet[i, j], high.z)
    reach = math.ceil(width / 2 / cell)
    near = [(i, j) for i in range(-reach, reach + 1) for j in range(-reach, reach + 1) if math.hypot(i, j) * cell <= width / 2 - 0.02]
    # The steps on the way are a part of it: a slope of 45 degrees rises as much as one cell is wide.
    most = max(STEP, cell) + 0.005
    wide = {at for at, own in feet.items() if all((at[0] + i, at[1] + j) not in feet or abs(feet[at[0] + i, at[1] + j] - own) <= max(most, math.hypot(i, j) * cell) for i, j in near)}
    start = [at for at in wide if math.hypot(at[0] + 0.5 - across / 2, at[1] + 0.5 - along / 2) * cell <= 2]
    seen, todo = set(start), start
    while todo:
        i, j = todo.pop()
        if i in (0, across - 1) or j in (0, along - 1):
            return True
        for step in ((i + 1, j), (i - 1, j), (i, j + 1), (i, j - 1)):
            if step in wide and step not in seen and abs(feet[step] - feet[i, j]) <= most:
                seen.add(step)
                todo.append(step)
    return False


def arena_material(context, collection: str) -> Result:
    """All pieces have one and the same material, with a picture as its Base Color."""
    pieces, failure = _pieces(context, collection)
    if failure:
        return failure
    meshes = {}
    for obj in pieces:
        if obj.type == "MESH":
            meshes.setdefault((obj.data.name, *(slot.material.name if slot.material else "" for slot in obj.material_slots)), obj.name)
    if not meshes:
        return False, f'"{collection}" holds no mesh'
    result = palette_rules.one_palette(context, list(meshes.values()), None)
    if not result[0]:
        return result
    material = context.scene.objects[next(iter(meshes.values()))].active_material
    for obj in pieces:
        if obj.type == "CURVE" and obj.active_material != material:
            return Fault(f'"{obj.name}" does not have the material "{material.name}" yet', objects_at(obj))
    return OK


def arena_scale(context, collection: str, names: list[str], tolerance: float = 0.001) -> Result:
    """No piece has a scale of its own, and neither have the objects in `names`."""
    pieces, failure = _pieces(context, collection)
    if failure:
        return failure
    others = [obj for obj in map(context.scene.objects.get, names) if obj]
    wrong = [obj for obj in [*pieces, *others] if any(abs(axis - 1) > tolerance for axis in obj.scale)]
    if not wrong:
        return OK
    scale = ", ".join(f"{axis:.2f}".rstrip("0").rstrip(".") for axis in wrong[0].scale)
    more = f" and {len(wrong) - 1} more" if len(wrong) > 1 else ""
    return Fault(f'"{wrong[0].name}"{more} has the scale ({scale}), needs 1 along each axis' if not more else f'"{wrong[0].name}"{more} have a scale of their own. The first has ({scale})', objects_at(*wrong))


def _triangles_now(context) -> dict[str, int]:
    """How many triangles each object shows, with its instances."""
    found, counts = {}, {}
    for one in context.evaluated_depsgraph_get().object_instances:
        obj = one.object
        owner = (one.parent if one.is_instance else obj).original
        # A curve comes twice: once as a curve and once as the mesh that it shows.
        if obj.type != "MESH" or (owner.type == "CURVE" and owner.name in found):
            continue
        key = obj.data.as_pointer()
        if key not in counts:
            # A mesh that is open in Edit Mode shows no faces here.
            mesh = obj.data if obj.data.polygons else obj.to_mesh()
            counts[key] = sum(face.loop_total - 2 for face in mesh.polygons)
            if mesh != obj.data:
                obj.to_mesh_clear()
        found[owner.name] = found.get(owner.name, 0) + counts[key]
    return found


def arena_triangles(context, at_most: int) -> Result:
    """The whole scene without the fighter, counted in triangles as a graphics card does."""
    shown = {obj.name for obj in _shown(context) if not _is_fighter(obj)}
    counts = {name: count for name, count in _triangles_now(context).items() if name in shown}
    if not counts:
        return False, "There is nothing in the scene yet"
    total = sum(counts.values())
    if total <= at_most:
        return OK
    most = max(counts, key=counts.get)
    return Fault(f'The scene has {total} triangles, needs {at_most} or fewer. "{most}" alone has {counts[most]}', objects_at(context.scene.objects[most]))


def arena_fbx(context, file: str, collection: str, names: list[str]) -> Result:
    """The exported file holds every piece and the objects in `names`, each with as many triangles as it shows now and in the same place."""
    found, problem = fbx_rules._file(context, file)
    if problem:
        return problem
    pieces, failure = _pieces(context, collection)
    if failure:
        return failure
    wanted = [*names, *(obj.name for obj in pieces)]
    missing = [name for name in wanted if name not in found.objects or found.objects[name]["triangles"] is None]
    if missing:
        more = f" and {len(missing) - 1} more" if len(missing) > 1 else ""
        return False, f'"{missing[0]}"{more} {"are" if more else "is"} not in "{file}"'
    now = _triangles_now(context)
    for name in wanted:
        there, here = found.objects[name]["triangles"], now.get(name, 0)
        if there != here:
            return False, f'"{name}" has {there} triangles in "{file}", and shows {here} here'
    # Lengths, because the axes in the file are others. The place of a child is measured from its parent there.
    objects = context.scene.objects
    free = [objects[name] for name in wanted if objects[name].parent is None]
    ways = [
        ((Vector(found.objects[obj.name]["place"]) - Vector(found.objects[first.name]["place"])).length * found.unit / 100, (obj.matrix_world.translation - first.matrix_world.translation).length, obj)
        for first in free[:1]
        for obj in free[1:]
    ]
    # Scale in the export window makes all of them longer, and that is not a piece that was moved.
    larger = median([there / here for there, here, _obj in ways if here > 0.01] or [1])
    moved = [obj for there, here, obj in ways if abs(there - here * larger) > 0.01 * larger]
    if moved:
        more = f" and {len(moved) - 1} more were" if len(moved) > 1 else " was"
        return Fault(f'"{moved[0].name}"{more} moved after the export. Export "{file}" again', objects_at(*moved))
    return OK


ARENA_RULES = {
    "arena_pieces": arena_pieces,
    "arena_on_grid": arena_on_grid,
    "arena_stands": arena_stands,
    "arena_free": arena_free,
    "arena_rubble": arena_rubble,
    "arena_closed": arena_closed,
    "arena_way": arena_way,
    "arena_material": arena_material,
    "arena_scale": arena_scale,
    "arena_triangles": arena_triangles,
    "arena_fbx": arena_fbx,
}
rules.RULES |= ARENA_RULES
