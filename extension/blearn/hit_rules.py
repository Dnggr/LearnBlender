"""The rules of lesson 10-07: a blow that finds the enemy.

A game asks three things of a weapon: which point of it hits, in which frame, and whether both are in the file. The point
is an empty or a bone. The frame is a marker of the Timeline with the name of the clip. Where the point is in that frame
is read from the .fbx itself, which holds each clip frame by frame, after IK and all rules. So this sees what Unity gets,
and the scene stays on the frame where the learner left it.
"""

import os
from functools import lru_cache
from math import radians

from mathutils import Euler, Matrix, Vector
from mathutils.bvhtree import BVHTree

from . import fbx_rules, rules
from .places import Fault, bones_at, objects_at
from .rules import OK, Result

# How far the point may be from the surface of the weapon, in meters.
NEAR = 0.06
# How far up the weapon it must be: a part of the way from the hand to the far end.
UP = 0.35
# How far in front of the hips a blow must reach, in meters.
REACH = 0.4
# Over so many frames a blow is measured, and how fast it must be against the fastest part of its clip.
STRIKE, FAST = 3, 0.5
# A point that goes less than this in so many frames does not strike at all, in meters.
STILL = 0.3
# How much of these a small fighter needs, for each meter that its hips are high in the rest pose. A grown one needs all of them.
FOR_ITS_SIZE = 1.6
# Two blows are not the same when they meet the enemy so far apart, or come from directions that differ so much.
APART, OTHER_WAY = 0.15, 0.8
CHANNELS = {b"Lcl Translation": 0, b"Lcl Rotation": 1, b"Lcl Scaling": 2}


# The point in the scene.


def _point(context, rig: str, point: str) -> tuple:
    """The hit point: an object, or a bone of the rig. And why there is none."""
    armature = context.scene.objects.get(rig)
    if armature is None or armature.type != "ARMATURE":
        return None, None, (False, f'No armature named "{rig}" in this scene')
    obj = context.scene.objects.get(point)
    if obj is None and point in armature.pose.bones:
        return armature, armature.pose.bones[point], None
    if obj is None:
        near = next((other for other in context.scene.objects if other.type == "EMPTY" and other.parent), None)
        there = f'. The empty "{near.name}" has another name' if near else ""
        return armature, None, (False, f'No object named "{point}" in this scene{there}')
    return armature, obj, None


def _hand(thing, armature, bones: list[str]) -> tuple:
    """The bone of a hand that carries this object or bone, on the way up through its parents. Else what it hangs on at last."""
    seen = None
    for _step in range(100):
        if hasattr(thing, "bone"):  # a bone in its pose
            if thing.name in bones:
                return thing, None
            seen = seen or f'the bone "{thing.name}"'
            thing = thing.parent
        else:
            above = thing.parent
            if above is None:
                break
            seen = seen or f'"{above.name}"'
            if above == armature and thing.parent_type == "BONE":
                seen = f'the bone "{thing.parent_bone}"'
                thing = armature.pose.bones.get(thing.parent_bone)
            else:
                thing = above
        if thing is None:
            break
    return None, seen


def _at(armature, thing):
    return bones_at(armature, [thing.name]) if hasattr(thing, "bone") else objects_at(thing)


def _place(armature, thing) -> Vector:
    return armature.matrix_world @ thing.head if hasattr(thing, "bone") else thing.matrix_world.translation


def hit_point_held(context, rig: str, point: str, bones: list[str]) -> Result:
    """The point goes where the hand goes: it hangs on the weapon, or on the bone of a hand."""
    armature, thing, problem = _point(context, rig, point)
    if problem:
        return problem
    hand, last = _hand(thing, armature, bones)
    if hand:
        return OK
    if last is None:
        return Fault(f'"{point}" hangs on nothing, so it stays in the air when the weapon moves', _at(armature, thing))
    return Fault(f'"{point}" hangs on {last}, and not on a hand', _at(armature, thing))


def hit_point_in_blade(context, rig: str, point: str, bones: list[str]) -> Result:
    """The point is in the part of the weapon that cuts, and not at the grip and not beside it."""
    armature, thing, problem = _point(context, rig, point)
    if problem:
        return problem
    hand, _last = _hand(thing, armature, bones)
    if hand is None:
        return False, f'"{point}" does not hang on a hand yet'
    weapons = [obj for obj in context.scene.objects if obj.type == "MESH" and _hand(obj, armature, [hand.name])[0]]
    if not weapons:
        return False, f'No weapon hangs on the bone "{hand.name}"'
    here = _place(armature, thing)
    middle = armature.matrix_world @ ((hand.head + hand.tail) / 2)
    found = []
    graph = context.evaluated_depsgraph_get()
    for obj in weapons:
        with rules._open_shown(context, obj.name) as (_obj, bm, failure):
            if failure or not bm.faces:
                continue
            tree = BVHTree.FromBMesh(bm)
            corners = [vert.co.copy() for vert in bm.verts]
        world = obj.evaluated_get(graph).matrix_world
        near = tree.find_nearest(world.inverted_safe() @ here)[0]
        if near is not None:
            found.append(((world @ near - here).length, max((world @ corner - middle).length for corner in corners), obj))
    if not found:
        return False, f'The weapon on the bone "{hand.name}" has no faces'
    beside, long, weapon = min(found, key=lambda one: one[0])
    if beside > NEAR:
        return Fault(f'"{point}" is {beside * 100:.0f} cm away from "{weapon.name}"', _at(armature, thing))
    up = (here - middle).length
    if up < UP * long:
        return Fault(f'"{point}" is at the grip, {up * 100:.0f} cm from the hand. "{weapon.name}" reaches {long * 100:.0f} cm', _at(armature, thing))
    return OK


# The frame.


def _marker(context, action: str) -> tuple[int | None, Result | None]:
    """The frame of the marker with the name of this clip, and why there is none."""
    markers = context.scene.timeline_markers
    named = sorted(marker.frame for marker in markers if marker.name.strip().lower() == action.lower())
    if len(named) == 1:
        return named[0], None
    if named:
        return None, (False, f'{len(named)} markers have the name "{action}", at the frames {" and ".join(map(str, named))}')
    others = [f'"{marker.name}" at {marker.frame}' for marker in sorted(markers, key=lambda marker: marker.frame)]
    there = f". There is {', '.join(others[:4])}" if others else ""
    return None, (False, f'No marker in the Timeline has the name "{action}"{there}')


def hit_marked(context, actions: list[str], later: int = 0) -> Result:
    """Each of these clips has a marker with its name, inside the clip. With `later`, each hits so many frames after the one before."""
    before = None
    for name in actions:
        frame, problem = _marker(context, name)
        if problem:
            return problem
        action = context.blend_data.actions.get(name)
        if action is None:
            return False, f'There is no action named "{name}" in this file'
        first, last = action.frame_range
        if not first < frame < last:
            return False, f'The marker "{name}" is at frame {frame}, and the clip goes from {first:g} to {last:g}'
        if later and before is not None and frame < before + later:
            return False, f'"{name}" hits at frame {frame} and "{actions[0]}" at {before}. "{name}" must hit at frame {before + later} or later'
        before = frame
    return OK


# The point in the file.


class _Moves:
    """Where the parts of an .fbx are in each frame of its clips, in meters and with Z up, as in Blender."""

    def __init__(self, path: str):
        from io_scene_fbx import parse_fbx

        root, _version = parse_fbx.parse(path)
        parts = {part.id: part for part in root.elems}
        self.unit = fbx_rules._settings(parts[b"GlobalSettings"]).get("UnitScaleFactor", [1.0])[0] / 100
        self.names, self.parents, self.rest = {}, {}, {}
        kinds, layers, curves = {}, {}, {}
        for thing in parts[b"Objects"].elems:
            number = thing.props[0]
            kinds[number] = thing.id
            if thing.id == b"Model":
                self.names[number] = fbx_rules._name(thing)
                said = fbx_rules._settings(thing)
                self.rest[number] = [said.get(name, start) for name, start in (("Lcl Translation", [0.0] * 3), ("Lcl Rotation", [0.0] * 3), ("Lcl Scaling", [1.0] * 3))]
            elif thing.id == b"AnimationStack":
                layers[number] = fbx_rules._name(thing)
            elif thing.id == b"AnimationCurve":
                curves[number] = [time / fbx_rules.SECOND for time in fbx_rules._part(thing, b"KeyTime")], list(fbx_rules._part(thing, b"KeyValueFloat"))
        above, moved, axes = {}, {}, {}
        for link in parts[b"Connections"].elems:
            child, parent = link.props[1:3]
            what = link.props[3] if len(link.props) > 3 else None
            kind = kinds.get(child)
            if kind == b"Model" and parent in self.names:
                self.parents[child] = parent
            elif kind == b"AnimationLayer" or (kind == b"AnimationCurveNode" and what is None):
                above[child] = parent
            elif kind == b"AnimationCurveNode" and what in CHANNELS:
                moved[child] = parent, CHANNELS[what]
            elif kind == b"AnimationCurve" and what in (b"d|X", b"d|Y", b"d|Z"):
                axes.setdefault(parent, {})[b"XYZ".index(what[-1:])] = curves[child]
        # By the name of the clip, then by the part and what moves of it: a curve for each axis.
        self.clips = {name: {} for name in layers.values()}
        for node, (model, channel) in moved.items():
            clip = layers.get(above.get(above.get(node)))
            if clip:
                self.clips[clip][model, channel] = axes.get(node, {})

    def find(self, name: str) -> int | None:
        return next((number for number, other in self.names.items() if other == name), None)

    def clip(self, rig: str, action: str) -> dict | None:
        return self.clips.get(f"{rig}|{action}", self.clips.get(action))

    def way_up(self, number: int) -> list[int]:
        """The part and all that it hangs on."""
        way = [number]
        while way[-1] in self.parents:
            way.append(self.parents[way[-1]])
        return way

    def matrix(self, way: list[int], clip: dict | None = None, second: float = 0) -> Matrix:
        """Where the first of these is, as the last one's parent sees it, in the units of the file."""
        whole = Matrix()
        for number in reversed(way):
            place, turn, size = (
                [_value(clip[number, channel][axis], second) if clip and axis in clip.get((number, channel), {}) else value for axis, value in enumerate(values)]
                for channel, values in enumerate(self.rest[number])
            )
            whole = whole @ Matrix.LocRotScale(Vector(place), Euler([radians(angle) for angle in turn]), Vector(size))
        return whole

    def place(self, number: int, clip: dict | None = None, second: float = 0) -> Vector:
        x, y, z = self.matrix(self.way_up(number), clip, second).translation * self.unit
        return Vector((x, -z, y))


def _value(curve: tuple, second: float) -> float:
    times, values = curve
    after = next((number for number, time in enumerate(times) if time >= second), None)
    if after is None:
        return values[-1]
    if after == 0:
        return values[0]
    part = (second - times[after - 1]) / (times[after] - times[after - 1])
    return values[after - 1] + (values[after] - values[after - 1]) * part


@lru_cache(maxsize=2)
def _read(path: str, _changed: int, _bytes: int) -> _Moves:
    return _Moves(path)


def _moves(context, file: str) -> tuple[_Moves | None, Result | None]:
    _found, problem = fbx_rules._file(context, file)
    if problem:
        return None, problem
    path = rules._beside(context.blend_data.filepath, file)
    state = os.stat(path)
    return _read(path, state.st_mtime_ns, state.st_size), None


def fbx_hit_point(context, file: str, rig: str, point: str, bones: list[str]) -> Result:
    """The point is in the file, hangs on a hand there, and is where it is now."""
    moves, problem = _moves(context, file)
    if problem:
        return problem
    number = moves.find(point)
    if number is None:
        return False, f'"{point}" is not in "{file}"'
    way = moves.way_up(number)
    hand = next((part for part in way[1:] if moves.names[part] in bones), None)
    if hand is None:
        return False, f'"{point}" does not hang on a hand in "{file}"'
    armature, thing, problem = _point(context, rig, point)
    if problem:
        return problem
    bone = armature.pose.bones.get(moves.names[hand])
    if bone is None:
        return False, f'"{rig}" has no bone named "{moves.names[hand]}"'
    # Lengths, because the axes of a bone are others in the file. The hand can stand in any pose.
    there = (moves.place(number) - moves.place(hand)).length
    now = (_place(armature, thing) - armature.matrix_world @ bone.head).length
    if abs(there - now) > 0.01:
        return Fault(f'"{point}" is {there * 100:.0f} cm from the hand in "{file}", and {now * 100:.0f} cm now. Export it again', _at(armature, thing))
    return OK


def hit_lands(context, file: str, rig: str, point: str, action: str, body: str = "Hips", unlike: str | None = None) -> Result:
    """In the frame of its marker the blow is in front of the fighter and still fast. `unlike` is a clip that must hit in another way."""
    moves, problem = _moves(context, file)
    if problem:
        return problem
    frame, problem = _marker(context, action)
    if problem:
        return problem
    number, hips = moves.find(point), moves.find(body)
    if number is None or hips is None:
        return False, f'"{point if number is None else body}" is not in "{file}"'
    clip = moves.clip(rig, action)
    if clip is None:
        return False, f'"{action}" is not in "{file}"'
    render, found = context.scene.render, context.blend_data.actions.get(action)
    first, last = (round(end) for end in found.frame_range) if found else (1, 1)
    if not first < frame < last:
        return False, f'The marker "{action}" is at frame {frame}, outside the clip'

    second = render.fps_base / render.fps

    def places(name: str) -> dict:
        begin, end = (round(end) for end in context.blend_data.actions[name].frame_range)
        moving = moves.clip(rig, name)
        return {at: moves.place(number, moving, (at - begin) * second) for at in range(begin, end + 1)}

    way = places(action)
    here = way[frame]
    speed = {at: (way[at] - way[max(at - STRIKE, first)]).length for at in way}
    part = min(1.0, max(FOR_ITS_SIZE * moves.place(hips).z, 0.1))
    if max(speed.values()) < STILL * part:
        return Fault(f'"{point}" does not move in "{action}" in "{file}"', _point_at(context, rig, point))
    front = moves.place(hips, clip, (frame - first) * second).y - here.y
    reach = REACH * part
    if front < reach:
        armature = context.scene.objects.get(rig)
        # Which way the rig looks in the file. In the scene it may be turned for a picture.
        above = moves.find(rig)
        ahead = moves.matrix(moves.way_up(hips if above is None else above)[-1 if above is None else 0 :]).to_3x3() @ Vector((0, -1, 0))
        if ahead.normalized().z < 0.8:
            return Fault(f'"{rig}" is turned in "{file}", so the fighter does not look to the front, along -Y. In Object Mode, click it, press Alt + R, and export again', objects_at(armature))
        where = "behind" if front < 0 else "in front of"
        return Fault(f'At frame {frame} of "{action}", "{point}" is {abs(front) * 100:.0f} cm {where} the hips, needs {reach * 100:.0f} cm in front or more', _point_at(context, rig, point))
    if speed[frame] < FAST * max(speed.values()):
        top = max(speed, key=lambda at: speed[at])
        when = "The blow is over at" if frame > top else "The blow is still slow at"
        return False, f'{when} frame {frame} of "{action}". The weapon is fastest just before frame {top}'
    if unlike:
        other, problem = _marker(context, unlike)
        if problem or moves.clip(rig, unlike) is None or unlike not in context.blend_data.actions:
            return problem or (False, f'"{unlike}" is not in "{file}"')
        begin, end = context.blend_data.actions[unlike].frame_range
        if not begin < other < end:
            return False, f'The marker "{unlike}" is at frame {other}, outside the clip'
        # The whole stroke of the other clip, four places a frame, because a slower copy hits between two of its frames.
        moving = moves.clip(rig, unlike)
        path = [moves.place(number, moving, max(other + step / 4 - begin, 0) * second) for step in range(-4 * STRIKE, 4 * STRIKE + 1)]
        line = (here - way[max(frame - 1, first)]).normalized()
        if any((here - there).length < APART and line.dot((there - before).normalized()) > OTHER_WAY for before, there in zip(path, path[1:])):
            return False, f'"{action}" hits the same place as "{unlike}", from the same side'
    return OK


def _point_at(context, rig, point):
    armature, thing, problem = _point(context, rig, point)
    return None if problem else _at(armature, thing)


# Like all rules about an .fbx, these give no advice while there is no file to look at.
_IN_THE_FILE = {"fbx_hit_point": fbx_hit_point, "hit_lands": hit_lands}
fbx_rules.FBX_RULES |= _IN_THE_FILE
HIT_RULES = {"hit_point_held": hit_point_held, "hit_point_in_blade": hit_point_in_blade, "hit_marked": hit_marked, **_IN_THE_FILE}
rules.RULES |= HIT_RULES
