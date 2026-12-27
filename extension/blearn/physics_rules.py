"""The rules of 12-01 and 12-02: rigid bodies that became keyframes, and cloth.

A check never changes the frame, never plays and never bakes. So a fall is judged by its keyframes, which hold all of it.
Before Bake to Keyframes these rules look at the settings of the bodies instead, and say what would go wrong.
"""

import math

import bmesh
import numpy as np
from mathutils import Euler, Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree

from . import rules
from .animation_rules import _Animation, _frames, _slot_for
from .places import Fault, objects_at
from .press import kept
from .rules import OK, Result

# How far one body may be in another when the simulation starts, and when all lies still: a part of the smaller one's size.
APART, SUNK = 0.02, 0.12
# From here on a piece has moved, in parts of its size. The first is a settling that nobody sees.
SETTLED, FALLEN = 0.03, 0.4
# From this turn on a piece has fallen over, in radians.
TIPPED = math.radians(40)
# How near the other body must be when the first piece moves, in parts of a piece.
NEAR = 0.4
# A piece that moves more than this in the last frame, so far from everything else, hangs in the air then. In parts of its size.
RESTS, AIR = 0.05, 0.1
# So many frames with a keyframe make a fall. What was made by hand has fewer.
BAKED = 10
# The Shapes that no floor, ramp or crate has.
ROUND = ("SPHERE", "CAPSULE", "CYLINDER", "CONE")
# More of them take too long to compare one by one.
MOST = 80


# Where things are in a frame, without going there.


class _Move:
    """An object in time: its keyframes, and where it is in any frame."""

    def __init__(self, obj):
        self.obj = obj
        data = obj.animation_data
        slot = _slot_for(data.action, obj) if data and data.action else None
        curves = _Animation(data.action, slot, obj).curves if slot else []
        self.curves = {(curve.data_path, curve.array_index): curve for curve in curves if not curve.mute and "." not in curve.data_path}
        self.frames = _frames([curve for (path, _index), curve in self.curves.items() if path != "scale"])

    def _values(self, path: str, frame: float) -> list[float]:
        return [self.curves[path, index].evaluate(frame) if (path, index) in self.curves else value for index, value in enumerate(getattr(self.obj, path))]

    def at(self, frame: float) -> Matrix:
        """The matrix of the object in the world. Its own place, and not where a simulation has it now."""
        obj = self.obj
        if obj.rotation_mode == "QUATERNION":
            turn = Quaternion(self._values("rotation_quaternion", frame))
        elif obj.rotation_mode == "AXIS_ANGLE":
            angle, *axis = self._values("rotation_axis_angle", frame)
            turn = Quaternion(axis, angle)
        else:
            turn = Euler(self._values("rotation_euler", frame), obj.rotation_mode)
        here = Matrix.LocRotScale(Vector(self._values("location", frame)), turn, Vector(self._values("scale", frame)))
        if obj.parent is None:
            return here
        above = _Move(obj.parent).at(frame) if obj.parent_type == "OBJECT" else obj.parent.matrix_world
        return above @ obj.matrix_parent_inverse @ here


@kept
def _shape(context, name: str) -> tuple:
    """The skin around an object, as Convex Hull makes it: its corners, the directions of its faces and of its edges, and a tree of
    the mesh itself when it is hollow, its size and its points. All in its own axes. Or why there is none."""
    with rules._open_shown(context, name) as (_obj, bm, failure):
        if failure:
            return None, failure
        points = [vert.co.copy() for vert in bm.verts if vert.link_faces]
        flat = [face.normal.copy() for face in bm.faces]
        closed = all(len(edge.link_faces) == 2 for edge in bm.edges)
        volume = abs(bm.calc_volume()) if closed else 0
        tree = BVHTree.FromBMesh(bm)
    skin = bmesh.new()
    try:
        for point in points:
            skin.verts.new(point)
        made = bmesh.ops.convex_hull(skin, input=list(skin.verts))["geom"] if len(points) > 3 else []
        faces = [part for part in made if isinstance(part, bmesh.types.BMFace) and part.calc_area() > 1e-9]
        for face in faces:
            face.normal_update()
        around = abs(skin.calc_volume()) if faces else 0
        normals = [face.normal.copy() for face in faces] or flat
        edges = [(edge.verts[0].co - edge.verts[1].co).normalized() for edge in {edge for face in faces for edge in face.edges} if edge.calc_length() > 1e-6 and edge.calc_face_angle(1) > 0.01]
        corners = [tuple(vert.co) for vert in {vert for face in faces for vert in face.verts}] or [tuple(point) for point in points]
    finally:
        skin.free()
    ways = [np.unique(np.round([tuple(-way if tuple(way) < (0, 0, 0) else way) for way in ways], 3), axis=0) if ways else np.zeros((0, 3)) for ways in (normals, edges)]
    size = np.ptp(np.array(corners), axis=0)
    # A thin sheet and a full body are as their skin. A bowl or a floor with walls is not.
    hollow = closed and around > 1e-9 and volume < 0.95 * around
    return (np.array(corners), *ways, tree if hollow else None, size, np.array(points)), None


def _size(shape, matrix) -> float:
    """About how large a body is: the middle one of its three sides."""
    return float(np.median(shape[4] * np.array(matrix.to_scale()))) or 1e-6


def _depth(one, at, other, there) -> float:
    """How deep two skins are in each other, in meters. Below 0 it is the least gap between them."""
    corners, normals, edges = [], [], []
    for shape, matrix in ((one, at), (other, there)):
        turn = np.array(matrix.to_3x3())
        corners.append(shape[0] @ turn.T + np.array(matrix.translation))
        normals.append(shape[1] @ np.linalg.pinv(turn))
        edges.append(shape[2] @ turn.T)
    crossed = np.cross(edges[0][:, None], edges[1][None]).reshape(-1, 3) if 0 < len(edges[0]) * len(edges[1]) <= 400 else np.zeros((0, 3))
    ways = np.concatenate([*normals, crossed, [corners[0].mean(axis=0) - corners[1].mean(axis=0)]])
    long = np.linalg.norm(ways, axis=1)
    ways = ways[long > 1e-5] / long[long > 1e-5][:, None]
    if not len(ways):
        return 0.0
    first, second = (points @ ways.T for points in corners)
    return float(np.min(np.minimum(first.max(axis=0), second.max(axis=0)) - np.maximum(first.min(axis=0), second.min(axis=0))))


def _inside(tree, point) -> bool:
    """Whether a point is in a closed mesh: a line from there to far away goes through its surface an odd number of times."""
    way, times = Vector((0.137, 0.291, 0.947)), 0
    for _hit in range(200):
        there = tree.ray_cast(point, way)[0]
        if there is None:
            break
        times += 1
        point = there + way * 1e-5
    return times % 2 == 1


def _between(one, at, other, there) -> float:
    """How deep two bodies are in each other, in meters, and below 0 how far apart they are. One of them may be hollow."""
    if other[3] is None:
        if one[3] is None:
            return _depth(one, at, other, there)
        one, at, other, there = other, there, one, at
    # `other` is hollow. The corners of each are looked for in the other one.
    into, deepest = there.inverted_safe() @ at, -math.inf
    for corner in one[0]:
        point = into @ Vector(corner)
        near, _normal, _index, far = other[3].find_nearest(point)
        if near is not None:
            far = (there @ near - there @ point).length
            deepest = max(deepest, far if _inside(other[3], point) else -far)
    back = at.inverted_safe() @ there
    walls = one[1] @ one[0].T
    low, high = walls.min(axis=1), walls.max(axis=1)
    points = other[5] @ np.array(back.to_3x3()).T + np.array(back.translation)
    along = points @ one[1].T
    if len(along) and len(low):
        deepest = max(deepest, float(np.minimum(along - low, high - along).min(axis=1).max()) * min(at.to_scale()))
    return deepest


# The bodies.


def _pieces(context, start: str) -> list:
    """The visible meshes whose name starts this way: Crate, Crate.001 and Crate 2."""
    return [obj for obj in context.scene.objects if obj.type == "MESH" and obj.name.lower().startswith(start.lower()) and obj.visible_get()]


def _few(context, pieces: str, least: int) -> tuple[list, Result | None]:
    found = _pieces(context, pieces)
    if len(found) < least:
        there = "is no object" if not found else "is 1 object" if len(found) == 1 else f"are {len(found)} objects"
        return found, (False, f'There {there} with a name that starts with "{pieces}", needs {least} or more')
    if len(found) > MOST:
        return found, (False, f'There are {len(found)} objects with a name that starts with "{pieces}". {MOST} is the most that can be looked at')
    return found, None


def _named(context, name: str) -> tuple:
    obj = context.scene.objects.get(name)
    if rules.not_a_mesh(context, name):
        return obj, rules.object_exists(context, name, mesh=True)
    return obj, None


def _listed(objects) -> str:
    names = [f'"{obj.name}"' for obj in objects[:2]]
    return " and ".join(names) if len(objects) < 3 else f"{', '.join(names)} and {len(objects) - 2} more"


def _kind(body) -> str:
    """The Shape of a body as the menu names it."""
    return body.bl_rna.properties["collision_shape"].enum_items[body.collision_shape].name


def body_holds(context, name: str) -> Result:
    """The object is a passive body: things land on it and it does not move. A hollow one needs the Shape Mesh."""
    obj, problem = _named(context, name)
    if problem:
        return problem
    body = obj.rigid_body
    if body is None:
        return Fault(f'"{name}" is no rigid body, so everything falls through it', objects_at(obj))
    if body.type != "PASSIVE":
        return Fault(f'"{name}" is Active, so it falls too', objects_at(obj))
    shape, problem = _shape(context, name)
    if problem:
        return problem
    kind = _kind(body)
    if body.collision_shape in ROUND:
        return Fault(f'"{name}" has the Shape {kind}, which is not its real form', objects_at(obj))
    if shape[3] and body.collision_shape != "MESH":
        return Fault(f'"{name}" is hollow, and its Shape is {kind}. That fills the hollow', objects_at(obj))
    return OK


def _skins(context, objects) -> tuple[dict, Result | None]:
    skins = {}
    for obj in objects:
        skins[obj], failure = _shape(context, obj.name)
        if failure:
            return skins, failure
    return skins, None


def _start(context, moves) -> float:
    return min((move.frames[0] for move in moves if move.frames), default=context.scene.frame_start)


def _smaller(skins: dict, places: dict, one, other) -> float:
    return min(_size(skins[obj], places[obj]) for obj in (one, other))


def _worst(skins: dict, places: dict, objects: list) -> tuple:
    """The two bodies that are deepest in each other, and how deep that is in parts of the smaller one. Two passive ones never meet."""
    worst = 0, None, None
    radius = {obj: float(np.linalg.norm(skins[obj][4] * np.array(places[obj].to_scale()))) / 2 for obj in objects}
    middle = {obj: places[obj] @ Vector(skins[obj][0].mean(axis=0)) for obj in objects}
    still = {obj for obj in objects if obj.rigid_body and obj.rigid_body.type == "PASSIVE"}
    for number, one in enumerate(objects):
        for other in objects[number + 1 :]:
            if (middle[one] - middle[other]).length > radius[one] + radius[other] or {one, other} <= still:
                continue
            deep = _between(skins[one], places[one], skins[other], places[other]) / _smaller(skins, places, one, other)
            worst = max(worst, (deep, one, other), key=lambda pair: pair[0])
    return worst


def bodies_apart(context, pieces: str, names: list[str], least: int) -> Result:
    """When the simulation starts, no body is inside another."""
    found, problem = _few(context, pieces, least)
    for name in names if not problem else ():
        obj, problem = _named(context, name)
        if problem:
            break
        found.append(obj)
    if problem:
        return problem
    skins, problem = _skins(context, found)
    if problem:
        return problem
    moves = {obj: _Move(obj) for obj in found}
    start = _start(context, moves.values())
    places = {obj: move.at(start) for obj, move in moves.items()}
    deep, one, other = _worst(skins, places, found)
    if deep > APART:
        return Fault(f'"{one.name}" is {deep * _smaller(skins, places, one, other) * 100:.0f} cm inside "{other.name}" when the simulation starts', objects_at(one, other))
    return OK


# What is said of a fall that is not there yet. The check about the keyframes says why.
NOT_YET = "This can be seen only when the fall is saved as keyframes"


def _saved(context, pieces: str, name: str, least: int) -> tuple[dict, object, Result | None]:
    """The moves of all pieces and of the body that hits them, or why they are not saved as keyframes."""
    found, problem = _few(context, pieces, least)
    hitter, missing = _named(context, name)
    if problem or missing:
        return {}, hitter, problem or missing
    everything = [*found, hitter]
    moves = {obj: _Move(obj) for obj in everything}
    bare = [obj for obj in everything if not moves[obj].frames]
    if bare:
        without = [obj for obj in bare if obj.rigid_body is None]
        if without:
            return moves, hitter, Fault(f"{_listed(without)} {'is' if len(without) == 1 else 'are'} no rigid body, so nothing moves {'it' if len(without) == 1 else 'them'}", objects_at(*without))
        stiff = [obj for obj in bare if obj.rigid_body.type != "ACTIVE" or not obj.rigid_body.enabled or obj.rigid_body.kinematic]
        if stiff:
            one = stiff[0]
            why = "is Passive" if one.rigid_body.type != "ACTIVE" else "has a tick at Animated" if one.rigid_body.kinematic else "has no tick at Dynamic"
            return moves, hitter, Fault(f'"{one.name}" {why}, so it does not fall', objects_at(*stiff))
        return moves, hitter, Fault(f"{'Nothing is' if len(bare) == len(everything) else _listed(bare) + (' is' if len(bare) == 1 else ' are') + ' not'} saved as keyframes yet", objects_at(*bare))
    if max(len(move.frames) for move in moves.values()) < BAKED:
        most = max(moves, key=lambda obj: len(moves[obj].frames))
        return moves, hitter, Fault(f'"{most.name}" has only {len(moves[most].frames)} keyframes. A baked fall has one in nearly every frame', objects_at(most))
    return moves, hitter, None


def fall_saved(context, pieces: str, name: str, least: int) -> Result:
    """All that moves has the keyframes of the simulation, so a game can play it."""
    return _saved(context, pieces, name, least)[2] or OK


def _first_move(context, moves: dict, hitter, skins: dict) -> tuple:
    """The first frame in which a piece has left its place, and that piece."""
    start, last = _start(context, moves.values()), max(move.frames[-1] for move in moves.values())
    rest = {obj: move.at(start) for obj, move in moves.items()}
    for frame in range(math.floor(start) + 1, math.ceil(last) + 1):
        for obj, move in moves.items():
            if obj is not hitter and _gone(rest[obj], move.at(frame), _size(skins[obj], rest[obj])) > SETTLED:
                return start, frame, obj
    return start, None, None


def _gone(before: Matrix, now: Matrix, size: float) -> float:
    """How far a piece has moved, in parts of its size. A turn counts too."""
    return (now.translation - before.translation).length / size + before.to_quaternion().rotation_difference(now.to_quaternion()).angle / 2


def stands_first(context, pieces: str, name: str, least: int, wait: int = 8) -> Result:
    """The pieces stand still until the other body hits them."""
    moves, hitter, problem = _saved(context, pieces, name, least)
    skins, failure = _skins(context, moves) if not problem else ({}, None)
    if problem or failure:
        return failure or (False, NOT_YET)
    start, frame, piece = _first_move(context, moves, hitter, skins)
    if frame is None:
        return OK
    here = max(frame - 1, start)
    gap = min(-_depth(skins[hitter], moves[hitter].at(at), skins[obj], moves[obj].at(at)) for obj in moves if obj is not hitter for at in (here, frame))
    size = _size(skins[piece], moves[piece].at(start))
    if gap > NEAR * size:
        return Fault(f'"{piece.name}" moves at frame {frame}, and "{name}" is still {gap * 100:.0f} cm away', objects_at(piece))
    if frame < start + wait:
        return Fault(f'"{name}" hits at frame {frame} already, so nobody sees it stand. Needs {start + wait:g} or later', objects_at(hitter))
    return OK


def falls_down(context, pieces: str, name: str, least: int, part: float = 0.5, heavier: float = 5) -> Result:
    """Enough pieces are knocked down. Before there are keyframes, the masses say whether that can work."""
    moves, hitter, problem = _saved(context, pieces, name, least)
    if problem:
        if hitter and hitter.rigid_body and moves:
            heaviest = max((obj.rigid_body.mass for obj in moves if obj is not hitter and obj.rigid_body), default=0)
            if hitter.rigid_body.mass < heavier * heaviest:
                return Fault(f'"{name}" weighs {hitter.rigid_body.mass:g} kg and a piece {heaviest:g} kg, so it only bumps against them', objects_at(hitter))
        return False, NOT_YET
    skins, failure = _skins(context, moves)
    if failure:
        return failure
    start, last = _start(context, moves.values()), max(move.frames[-1] for move in moves.values())
    down = stay = 0
    for obj, move in moves.items():
        if obj is hitter:
            continue
        before, after = move.at(start), move.at(last)
        fell = (after.translation - before.translation).length > FALLEN * _size(skins[obj], before)
        if fell or before.to_quaternion().rotation_difference(after.to_quaternion()).angle > TIPPED:
            down += 1
        else:
            stay += 1
    if down < part * (down + stay):
        return Fault(f"{down} of {down + stay} pieces {'is' if down == 1 else 'are'} knocked down, needs {math.ceil(part * (down + stay))} or more", objects_at(hitter))
    return OK


def lies_on_ground(context, pieces: str, name: str, on: str, least: int) -> Result:
    """At the end the pieces lie on the ground and not in it, not below it and not in each other. Then nothing moves any more."""
    moves, hitter, problem = _saved(context, pieces, name, least)
    ground, missing = _named(context, on)
    if missing:
        return missing
    if problem:
        # The wrong shapes can be seen before the bake.
        for obj in moves:
            body = obj.rigid_body
            if body and obj is not hitter and body.collision_shape in ROUND:
                return Fault(f'"{obj.name}" has the Shape {_kind(body)}, so it rolls and sinks in', objects_at(obj))
        return False, NOT_YET
    skins, failure = _skins(context, [*moves, ground])
    if failure:
        return failure
    last = max(move.frames[-1] for move in moves.values())
    places = {obj: move.at(last) for obj, move in moves.items()}
    places[ground] = _Move(ground).at(last)
    low = min((places[ground] @ Vector(corner)).z for corner in skins[ground][0])
    stones = [obj for obj in moves if obj is not hitter]  # the other one may roll on, and off the ground
    lost = [obj for obj in stones if places[obj].translation.z < low]
    if lost:
        return Fault(f'{_listed(lost)} {"is" if len(lost) == 1 else "are"} below "{on}" at the end', objects_at(*lost))
    for obj in stones:
        size = _size(skins[obj], places[obj])
        if _gone(moves[obj].at(last - 1), places[obj], size) < RESTS:
            continue
        nearest = max(_between(skins[obj], places[obj], skins[ground], places[ground]), *(_between(skins[obj], places[obj], skins[other], places[other]) for other in moves if other is not obj))
        if nearest < -AIR * size:
            return Fault(f'"{obj.name}" is still in the air in the last frame', objects_at(obj))
    deep, one, other = _worst(skins, places, [*stones, ground])
    if deep > SUNK:
        return Fault(f'"{one.name}" lies {deep * _smaller(skins, places, one, other) * 100:.0f} cm deep in "{other.name}" at the end', objects_at(one, other))
    return OK


def fall_fits(context, pieces: str, name: str, least: int, shortest: int, longest: int) -> Result:
    """Start and End of the Timeline are those of the keyframes, and the clip is not too long for a game."""
    moves, _hitter, problem = _saved(context, pieces, name, least)
    scene = context.scene
    long = scene.frame_end - scene.frame_start + 1
    if not shortest <= long <= longest:
        return False, f"Start is {scene.frame_start} and End is {scene.frame_end}. That is {long} frames, needs {shortest} to {longest}"
    if problem:
        return False, NOT_YET
    first, last = _start(context, moves.values()), max(move.frames[-1] for move in moves.values())
    if abs(first - scene.frame_start) > 1 or abs(last - scene.frame_end) > 1:
        return False, f"The keyframes go from {first:g} to {last:g}, and the Timeline from {scene.frame_start} to {scene.frame_end}"
    return OK


def nothing_moved_yet(context, check: dict) -> bool:
    """Whether a check about a fall has none to look at. Then only the check about the keyframes gives advice, and one that found a wrong setting."""
    if check["rule"] not in ("stands_first", "falls_down", "lies_on_ground", "fall_fits"):
        return False
    given = {key: value for key, value in check.items() if key not in ("rule", "label", "hint")}
    return PHYSICS_RULES[check["rule"]](context, **given)[1] == NOT_YET


PHYSICS_RULES = {
    "body_holds": body_holds,
    "bodies_apart": bodies_apart,
    "fall_saved": fall_saved,
    "stands_first": stands_first,
    "falls_down": falls_down,
    "lies_on_ground": lies_on_ground,
    "fall_fits": fall_fits,
}
rules.RULES |= PHYSICS_RULES
