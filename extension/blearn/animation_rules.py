"""The rules of level 7: actions, the keyframes in them and what they do over the frames.

Everything is read from the curves of an action. The scene stays on the frame where the learner left it.
"""

import math

from mathutils import Euler, Quaternion, Vector

from . import rules
from .places import Fault, Place, bones_at, objects_at
from .rules import OK, Result

AXES = {"X": 0, "Y": 1, "Z": 2}
CHANNELS = {"location": "Location", "rotation_euler": "Rotation", "scale": "Scale"}
# How far a keyframe may be from its frame. One that was dragged can lie between two.
FRAME_SLACK = 0.01
# How far the first and the last frame of a loop may differ: meters, and radians.
SAME = 0.005
# How far something may move while it waits, in meters.
STILL = 0.05
FULL_TURN = 2 * math.pi
# The channels a rotation can be in, each with its values for no rotation.
ROTATIONS = {"rotation_quaternion": (1, 0, 0, 0), "rotation_euler": (0, 0, 0), "rotation_axis_angle": (0, 0, 1, 0)}


class _Animation:
    """An action as one object plays it."""

    def __init__(self, action, slot, obj):
        self.name = action.name
        # In which order a bone with three angles takes them.
        self.orders = {bone.name: bone.rotation_mode for bone in obj.pose.bones if len(bone.rotation_mode) == 3} if obj.pose else {}
        bags = (strip.channelbag(slot) for layer in action.layers for strip in layer.strips if strip.type == "KEYFRAME")
        self.curves = [curve for bag in bags if bag for curve in bag.fcurves if len(curve.keyframe_points)]
        self._drop_unused(obj)

    def _drop_unused(self, obj):
        """Leaves out the keyframes from before the Rotation Mode was changed. Blender keeps them, and they do nothing."""
        turned = [obj, *(obj.pose.bones if obj.pose else ())]
        used = {thing: {"QUATERNION": "rotation_quaternion", "AXIS_ANGLE": "rotation_axis_angle"}.get(thing.rotation_mode, "rotation_euler") for thing in turned}
        paths = {curve.data_path for curve in self.curves}
        for thing, channel in used.items():
            start = "" if thing == obj else f'pose.bones["{thing.name}"].'
            if start + channel in paths:
                others = {start + other for other in ROTATIONS if other != channel}
                self.curves = [curve for curve in self.curves if curve.data_path not in others]

    def of(self, bone: str | None) -> list:
        """The curves of one bone, or all of them."""
        return self.curves if bone is None else [curve for curve in self.curves if curve.data_path.startswith(f'pose.bones["{bone}"].')]

    def curve(self, channel: str, axis: str, bone: str | None = None):
        path = channel if bone is None else f'pose.bones["{bone}"].{channel}'
        return next((curve for curve in self.curves if curve.data_path == path and curve.array_index == AXES[axis]), None)


def _slot_for(action, obj):
    """The part of an action that is for this object: what it plays now, or what has its name, or the first for an object."""
    data = obj.animation_data
    if data and data.action == action and data.action_slot:
        return data.action_slot
    slots = [slot for slot in action.slots if slot.target_id_type in ("OBJECT", "UNSPECIFIED")]
    return next((slot for slot in slots if slot.name_display == obj.name), slots[0] if slots else None)


def _animation(context, name: str, action: str | None = None) -> tuple[_Animation | None, Result | None]:
    """An action by its name, or the one the object plays now, and why there is none."""
    obj = context.scene.objects.get(name)
    if obj is None:
        return None, rules.object_exists(context, name)
    if action is None:
        found = obj.animation_data.action if obj.animation_data else None
        if found is None:
            return None, Fault(f'"{name}" has no keyframes yet', objects_at(obj))
    else:
        found = context.blend_data.actions.get(action)
        if found is None:
            others = [other.name for other in context.blend_data.actions]
            has = f". There is {_listed(others)}" if others else ""
            return None, (False, f'There is no action named "{action}"{has}')
    slot = _slot_for(found, obj)
    animation = _Animation(found, slot, obj) if slot else None
    if animation is None or not animation.curves:
        return None, Fault(f'"{name}" has no keyframes yet' if action is None else f'"{action}" has no keyframes of "{name}"', objects_at(obj))
    return animation, None


def nothing_to_judge(context, check: dict) -> bool:
    """Whether the object of a check, or a clip that it names, is not there. Then its advice about frames helps nobody.

    The check about the name of the clip keeps its advice.
    """
    if check["rule"] not in ANIMATION_RULES:
        return False
    if check.get("object") and context.scene.objects.get(check["object"]) is None:
        return True
    clips = [check[key] for key in ("action", "like") if check.get(key)]
    return check["rule"] != "action_kept" and any(context.blend_data.actions.get(name) is None for name in clips)


def _listed(names: list, most: int = 4) -> str:
    shown = ", ".join(f'"{name}"' for name in names[:most])
    return f"{shown} and {len(names) - most} more" if len(names) > most else shown


def _at(context, object: str, bones: list) -> Place | None:
    """The place of these bones, or of the object itself when None is among them. Its keyframes show in the Timeline then."""
    obj = context.scene.objects[object]
    return objects_at(obj) if None in bones else bones_at(obj, bones)


def _bone_of(path: str) -> str | None:
    """The bone that a channel belongs to, or None for one of the object."""
    return path.split('"')[1] if path.startswith("pose.bones[") else None


def _frames(curves) -> list[float]:
    """The frames with a keyframe on one of these curves."""
    return sorted({round(key.co.x, 2) for curve in curves for key in curve.keyframe_points})


def _numbers(frames: list, most: int = 6) -> str:
    """As 1, 25 and 49, or 1, 2, 3 ... for a long list."""
    named = [f"{frame:g}" for frame in frames[:most]]
    if len(frames) > most:
        return f"{', '.join(named)} ..."
    return " and ".join(filter(None, (", ".join(named[:-1]), named[-1])))


def frame_range(context, start: int, end: int) -> Result:
    """Start and End of the Timeline: the part of the time that plays."""
    scene = context.scene
    if (scene.frame_start, scene.frame_end) == (start, end):
        return OK
    return False, f"Start is {scene.frame_start} and End is {scene.frame_end}, needs {start} and {end}"


def keys_at(context, object: str, frames: list[int], action: str | None = None, bones: list[str] | None = None, channel: str | None = None) -> Result:
    """There must be a keyframe at each of these frames, on some channel. There may be more. With `bones`, each of them needs those."""
    animation, problem = _animation(context, object, action)
    if problem:
        return problem
    for bone in bones or [None]:
        curves = [curve for curve in animation.of(bone) if channel is None or curve.data_path.endswith(channel)]
        found = _frames(curves)
        missing = [frame for frame in frames if not any(abs(frame - other) <= FRAME_SLACK for other in found)]
        if missing:
            who = f'"{bone or object}"' + (f" has no {CHANNELS.get(channel, channel)} keyframe" if channel else " has no keyframe")
            has = f". It has them at {_numbers(found)}" if found else ""
            return Fault(f"{who} at frame {_numbers(missing)}{has}", _at(context, object, [bone]))
    return OK


def _groups(curves) -> dict:
    """The curves by channel: the four of a quaternion are one rotation."""
    groups = {}
    for curve in curves:
        groups.setdefault(curve.data_path, {})[curve.array_index] = curve
    return groups


def _differs(path: str, curves: dict, first: int, last: int) -> bool:
    one, other = ({index: curve.evaluate(frame) for index, curve in curves.items()} for frame in (first, last))
    if path.endswith("rotation_quaternion") and len(curves) == 4:
        lengths = [math.sqrt(sum(value * value for value in turn.values())) for turn in (one, other)]
        # A turn and the same turn with the other sign look the same.
        return min(lengths) == 0 or abs(sum(one[i] * other[i] for i in one)) / (lengths[0] * lengths[1]) < math.cos(SAME)
    gaps = [other[index] - one[index] for index in curves]
    if path.endswith("rotation_euler"):
        gaps = [math.remainder(gap, FULL_TURN) for gap in gaps]
    return any(abs(gap) > SAME for gap in gaps)


def _plain(path: str) -> str:
    """The name of a channel as the learner knows it."""
    bone = _bone_of(path)
    channel = path.rsplit(".", 1)[-1]
    name = "Rotation" if channel.startswith("rotation") else CHANNELS.get(channel, channel)
    return f'{name} of "{bone}"' if bone else name


def loops(context, object: str, first: int | None = None, last: int | None = None, action: str | None = None, still: bool = False) -> Result:
    """The animation must look the same in the first and in the last frame, so that it can start again without a jump.

    Without frames they are those of its first and its last keyframe, so a clip may have any length. With `still` the
    object must also wait at its place between them. A tremble of a few centimeters is still a wait.
    """
    animation, problem = _animation(context, object, action)
    if problem:
        return problem
    frames = _frames(animation.curves)
    first, last = frames[0] if first is None else first, frames[-1] if last is None else last
    if first == last:
        return False, f"All keyframes are at frame {first:g}"
    wrong = [path for path, curves in _groups(animation.curves).items() if _differs(path, curves, first, last)]
    if not wrong:
        return _waits(animation, object, first, last) if still else OK
    more = f" and {len(wrong) - 2} more" if len(wrong) > 2 else ""
    return Fault(
        f"{', '.join(map(_plain, wrong[:2]))}{more} is not the same in frame {first:g} and in frame {last:g}",
        _at(context, object, [_bone_of(path) for path in wrong]),
    )


def _waits(animation: _Animation, object: str, first: int, last: int) -> Result:
    curves = [curve for axis in AXES if (curve := animation.curve("location", axis))]
    start = [curve.evaluate(first) for curve in curves]
    far, frame = max((math.dist(start, [curve.evaluate(frame) for curve in curves]), -frame) for frame in range(round(first), round(last) + 1))
    if far <= STILL:
        return OK
    between = [key for key in _frames(curves) if first < key < last]
    why = f". There is a keyframe at frame {_numbers(between)}" if between else ""
    return False, f'"{object}" does not wait: at frame {-frame} it is {far:.2f} m from where it was at frame {first:g}{why}'


def channel_moves(context, object: str, channel: str, axis: str, frames: list[int], least: float, action: str | None = None, bone: str | None = None) -> Result:
    """From one frame to another a channel must change by at least this much: meters, degrees or a factor of the size.

    A `least` below 0 asks for a change downward.
    """
    animation, problem = _animation(context, object, action)
    if problem:
        return problem
    curve = animation.curve(channel, axis, bone)
    found = curve.evaluate(frames[1]) - curve.evaluate(frames[0]) if curve else 0
    unit = {"location": " m", "rotation_euler": "°"}.get(channel, "")
    if channel == "rotation_euler":
        found = math.degrees(found)
    slack = 0.5 if channel == "rotation_euler" else SAME
    if (found if least >= 0 else -found) >= abs(least) - slack:
        return OK
    who = f'"{bone}": ' if bone else ""
    return False, f"{who}{CHANNELS[channel]} {axis} changes by {round(found, 2) + 0:g}{unit} from frame {frames[0]} to {frames[1]}, needs {least:g}{unit} or {'more' if least >= 0 else 'lower'}"


def travels(context, object: str, frames: list[int], least: float, action: str | None = None, bone: str | None = None) -> Result:
    """From one frame to another the location must change by at least this many meters, in any direction."""
    animation, problem = _animation(context, object, action)
    if problem:
        return problem
    curves = [curve for axis in AXES if (curve := animation.curve("location", axis, bone))]
    found = math.hypot(*(curve.evaluate(frames[1]) - curve.evaluate(frames[0]) for curve in curves))
    if found >= least - min(SAME, least / 10):
        return OK
    # A short way in centimeters, because 0.01 m can be half a centimeter or more than one.
    found, needed = (f"{found * 100:.1f} cm", f"{least * 100:g} cm") if least < 0.1 else (f"{found:.2f} m", f"{least:g} m")
    return False, f'"{bone or object}" is moved by {found} from frame {frames[0]} to {frames[1]}, needs {needed} or more'


def spins_evenly(context, object: str, frames: list[int], turns: float, action: str | None = None, wheel: bool = False) -> Result:
    """Around one axis the object must make at least this many full turns, with the same speed all the time.

    With `wheel` it is a disc that stands on its edge and turns as a wheel does, not over its edge like a coin.
    """
    animation, problem = _animation(context, object, action)
    if problem:
        return problem
    first, last = frames
    curves = [curve for axis in AXES if (curve := animation.curve("rotation_euler", axis))]
    if not curves and any(curve.data_path == "rotation_quaternion" for curve in animation.of(None)):
        return False, f'The keyframes of "{object}" are in the mode Quaternion, which knows no full turns. Set the mode under Rotation in the Item tab to XYZ Euler and set them again'
    if not curves:
        return False, f'"{object}" has no Rotation keyframes'
    curve = max(curves, key=lambda curve: abs(curve.evaluate(last) - curve.evaluate(first)))
    start, whole = curve.evaluate(first), curve.evaluate(last) - curve.evaluate(first)
    if abs(whole) < turns * FULL_TURN - 0.01:
        return False, f"It turns by {abs(math.degrees(whole)):.0f}° from frame {first} to {last}, needs {turns * 360:g}° or more"
    off = max(abs(curve.evaluate(frame) - start - whole * (frame - first) / (last - first)) for frame in range(first, last + 1))
    if off > math.radians(5):
        return False, "It turns faster in one place and slower in another"
    return _as_a_wheel(context, animation, object, frames) if wheel else OK


def _as_a_wheel(context, animation: _Animation, object: str, frames: list[int]) -> Result:
    """Whether the flat sides of a disc look to the same side all the time, and not up."""
    obj = context.scene.objects[object]
    points = [vert.co for vert in obj.data.vertices] if obj.type == "MESH" else []
    if not points:
        return OK
    size = [(max(point[axis] for point in points) - min(point[axis] for point in points)) * abs(obj.scale[axis]) for axis in range(3)]
    thin, middle, _long = sorted(size)
    if thin > 0.7 * middle:
        return OK  # it is no disc, so nobody can say which way it should turn
    flat = Vector([float(axis == size.index(thin)) for axis in range(3)])
    around = obj.matrix_world.to_quaternion() @ obj.matrix_basis.to_quaternion().inverted()
    order = obj.rotation_mode if len(obj.rotation_mode) == 3 else "XYZ"
    curves = [animation.curve("rotation_euler", axis) for axis in AXES]
    looks = []
    for step in range(25):
        frame = frames[0] + (frames[1] - frames[0]) * step / 24 / 2
        angles = [curve.evaluate(frame) if curve else obj.rotation_euler[axis] for axis, curve in enumerate(curves)]
        looks.append(around @ Euler(angles, order).to_quaternion() @ flat)
    # A hub in the middle of a saw may lean a little.
    if min(abs(looks[0].dot(look)) for look in looks) < math.cos(math.radians(15)):
        return False, f'"{object}" turns over its edge like a coin, not like a wheel. Turn it around the axis that goes through its flat sides'
    if abs(looks[0].z) > math.cos(math.radians(45)):
        return False, f'"{object}" lies flat. It must stand on its edge'
    return OK


def soft_ends(context, object: str, frames: list[int], action: str | None = None, bone: str | None = None) -> Result:
    """The movement between two frames must start slowly and stop slowly: at both ends at most half as fast as on average."""
    animation, problem = _animation(context, object, action)
    if problem:
        return problem
    first, last = frames
    curves = [curve for axis in AXES if (curve := animation.curve("location", axis, bone))]

    def way(one, other):
        return math.hypot(*(curve.evaluate(other) - curve.evaluate(one) for curve in curves))

    average = way(first, last) / (last - first)
    if average * (last - first) < SAME:
        return False, f'"{bone or object}" does not move from frame {first} to {last}'
    hard = [frame for frame, speed in ((first, way(first, first + 2) / 2), (last, way(last - 2, last) / 2)) if speed > average / 2]
    if hard:
        return False, f"It starts or stops hard at frame {_numbers(hard)}"
    return OK


def squash(context, object: str, frame: int, at_most: float | None = None, at_least: float | None = None, floor: int | None = None, action: str | None = None) -> Result:
    """How high the object is at a frame, in parts of its real height. What it loses in height it must gain in width, and the other way around. `floor` is a frame where it stands on the floor: then it must stand there at this frame too."""
    animation, problem = _animation(context, object, action)
    if problem:
        return problem
    lift = animation.curve("location", "Z") if floor else None
    height = lift.evaluate(frame) - lift.evaluate(floor) if lift else 0
    if height > 0.05:
        return False, f"It is {height:.2f} m above the floor at frame {frame}"
    curves = [animation.curve("scale", axis) for axis in AXES]
    if not any(curves):
        return False, f'"{object}" has no Scale keyframes'
    # A channel without keyframes keeps what the object has.
    still = context.scene.objects[object].scale
    start = _frames([curve for curve in curves if curve])[0]
    first, now = ([curve.evaluate(at) if curve else still[axis] for axis, curve in enumerate(curves)] for at in (start, frame))
    problem = _not_squashed(now, f"at frame {frame}", at_most, at_least)
    if problem is None or min(abs(size) for size in first) < 1e-3 or max(abs(size - 1) for size in first) < SAME:
        return problem or OK
    # Its scale was never applied, so its real size is not 1. The first keyframe shows it.
    share = [size / own for size, own in zip(now, first)]
    if _not_squashed(share, "", at_most, at_least) is None:
        return OK
    if (at_most is not None and share[2] > at_most + SAME) or (at_least is not None and share[2] < at_least - SAME):
        needed = f"{at_most:g} or less" if at_most is not None and share[2] > at_most else f"{at_least:g} or more"
        return False, f"It is {share[2]:.2f} times as high at frame {frame} as at frame {start:g}, needs {needed}"
    way = "larger" if math.prod(share) > 1 else "smaller"
    return False, f"At frame {frame} it is {way} than at frame {start:g}, because Scale X and Y are {now[0]:.2f} and {now[1]:.2f}"


def _not_squashed(scale: list, when: str, at_most: float | None, at_least: float | None) -> Result | None:
    """What is wrong with a scale that must be low or high and keep the size of the whole, or None."""
    x, y, z = scale
    if at_most is not None and z > at_most + SAME:
        return False, f"Scale Z is {z:.2f} {when}, needs {at_most:g} or less"
    if at_least is not None and z < at_least - SAME:
        return False, f"Scale Z is {z:.2f} {when}, needs {at_least:g} or more"
    if not 0.8 <= x * y * z <= 1.25:
        return False, f"A{when[1:]} it is {'larger' if x * y * z > 1 else 'smaller'} than before, because Scale X and Y are {x:.2f} and {y:.2f}"
    return None


def jump(context, object: str, frames: list[int], least: float, action: str | None = None) -> Result:
    """A jump from the first frame over the top to the last: high enough, fast where it leaves the floor and fast where it lands."""
    animation, problem = _animation(context, object, action)
    if problem:
        return problem
    first, top, last = frames
    curve = animation.curve("location", "Z")
    height = min(curve.evaluate(top) - curve.evaluate(first), curve.evaluate(top) - curve.evaluate(last)) if curve else 0
    if height < least - SAME:
        return False, f"It is {height:.2f} m above the floor at frame {top}, needs {least:g} m or more"
    # Thrown things are slow only at the top. At the floor they are faster than on average.
    slow = [
        frame
        for frame, moved, average in (
            (first, curve.evaluate(first + 1) - curve.evaluate(first), (curve.evaluate(top) - curve.evaluate(first)) / (top - first)),
            (last, curve.evaluate(last - 1) - curve.evaluate(last), (curve.evaluate(top) - curve.evaluate(last)) / (last - top)),
        )
        if moved < average * 0.9
    ]
    if slow:
        return False, f"It is slow at the floor at frame {_numbers(slow)}, as if it were in water"
    return OK


def action_kept(context, object: str, action: str) -> Result:
    """The clip has this name, holds keyframes of the object, and stays in the file when nothing plays it."""
    _found, problem = _animation(context, object, action)
    if problem:
        return problem
    if not context.blend_data.actions[action].use_fake_user:
        return False, f'"{action}" has no Fake User, so Blender throws it away when nothing plays it'
    return OK


def holds_still(context, object: str, bones: list[str], first: int, last: int, action: str | None = None) -> Result:
    """These bones must not move and not turn between two frames, as feet that carry the weight."""
    animation, problem = _animation(context, object, action)
    if problem:
        return problem
    for bone in bones:
        for path, curves in _groups(animation.of(bone)).items():
            moved = [frame for frame in range(first, last + 1) if _differs(path, curves, first, frame)]
            if moved:
                return Fault(f"{_plain(path)} changes from frame {moved[0]} on", _at(context, object, [bone]))
    return OK


def own_time(context, object: str, lead: str, least: int, first: int, last: int, action: str | None = None) -> Result:
    """At least this many bones move at frames where the lead bone has no keyframe, so that not all parts turn back at once."""
    animation, problem = _animation(context, object, action)
    if problem:
        return problem
    beat = _frames(animation.of(lead))
    names = sorted({curve.data_path.split('"')[1] for curve in animation.curves if curve.data_path.startswith("pose.bones[")} - {lead})
    free = []
    for name in names:
        groups = _groups(animation.of(name))
        frames = [round(frame) for frame in _frames(animation.of(name)) if first < frame < last and all(abs(frame - other) > 1 for other in beat)]
        if any(_differs(path, curves, first, frame) for path, curves in groups.items() for frame in frames):
            free.append(name)
    if len(free) >= least:
        return OK
    return False, f'{len(free)} bones move at other frames than "{lead}", needs {least} or more. "{lead}" has keyframes at {_numbers(beat)}'


def _place(context, object: str, animation: _Animation, bone: str, frame: int):
    """Where the root of a bone is at a frame, as the armature sees it. Only for a bone without a parent. None when it is not there."""
    obj = context.scene.objects[object]
    rest = obj.data.bones.get(bone) if obj.type == "ARMATURE" else None
    if rest is None:
        return None
    curves = [animation.curve("location", axis, bone) for axis in AXES]
    moved = [curve.evaluate(frame) if curve else 0 for curve in curves]
    # The three axes of a bone lie as its rest pose has them.
    return [rest.head_local[row] + sum(rest.matrix_local[row][column] * moved[column] for column in range(3)) for row in range(3)]


def rises(context, object: str, bone: str, frames: list[int], least: float, action: str | None = None) -> Result:
    """A handle or the hips must be higher at the second frame than at the first."""
    animation, problem = _animation(context, object, action)
    if problem:
        return problem
    places = [_place(context, object, animation, bone, frame) for frame in frames]
    if None in places:
        return False, f'"{object}" has no bone named "{bone}"'
    found = places[1][2] - places[0][2]
    if found >= least - SAME:
        return OK
    return False, f'"{bone}" is {abs(found) * 100:.0f} cm {"higher" if found >= 0 else "lower"} at frame {frames[1]} than at {frames[0]}, needs {least * 100:g} cm higher or more'


def stride(context, object: str, front: str, back: str, frame: int, least: float, action: str | None = None) -> Result:
    """At a frame, one foot must be in front of the other, toward -Y, by at least this many meters."""
    animation, problem = _animation(context, object, action)
    if problem:
        return problem
    places = [_place(context, object, animation, bone, frame) for bone in (front, back)]
    if None in places:
        return False, f'"{object}" has no bone named "{(front, back)[places.index(None)]}"'
    found = places[1][1] - places[0][1]
    if found >= least - SAME:
        return OK
    return Fault(
        f'"{front}" is {found * 100:.0f} cm in front of "{back}" at frame {frame}, needs {least * 100:g} cm or more',
        _at(context, object, [front, back]),
    )


def _pose_at(animation: _Animation, bone: str, frame: int) -> tuple[list, list]:
    """The location and the rotation of a bone at a frame, both in its own axes."""
    location = [curve.evaluate(frame) if (curve := animation.curve("location", axis, bone)) else 0 for axis in AXES]
    turns = {channel: {curve.array_index: curve.evaluate(frame) for curve in animation.of(bone) if curve.data_path.endswith(f"].{channel}")} for channel in ROTATIONS}
    # A bone turns with four numbers, unless its Rotation Mode was changed.
    channel = next((channel for channel, values in turns.items() if values), "rotation_quaternion")
    values = [turns[channel].get(index, start) for index, start in enumerate(ROTATIONS[channel])]
    if channel == "rotation_euler":
        turn = Euler(values, animation.orders.get(bone, "XYZ")).to_quaternion()
    elif channel == "rotation_axis_angle":
        turn = Quaternion(values[1:], values[0])
    else:
        turn = Quaternion(values).normalized()
    return location, list(turn)


def mirrored(context, object: str, frames: list[int], action: str | None = None) -> Result:
    """The pose at the second frame must be that of the first with left and right changed, as Paste Pose Flipped makes it."""
    animation, problem = _animation(context, object, action)
    if problem:
        return problem
    names = {curve.data_path.split('"')[1] for curve in animation.curves if curve.data_path.startswith("pose.bones[")}
    wrong = []
    for name in sorted(names):
        other = name[:-1] + {"L": "R", "R": "L"}[name[-1]] if name.endswith((".L", ".R")) else name
        (x, y, z), (w, i, j, k) = _pose_at(animation, name, frames[0])
        location, turn = _pose_at(animation, other, frames[1])
        gap = math.dist((-x, y, z), location)
        if gap > 0.03 or _angle((w, i, -j, -k), turn) > 8:
            wrong.append(other)
    if not wrong:
        return OK
    more = f" and {len(wrong) - 3} more" if len(wrong) > 3 else ""
    return Fault(
        f"At frame {frames[1]}, {_listed(wrong[:3])}{more} {'is' if len(wrong) == 1 else 'are'} not as the other side at frame {frames[0]}",
        _at(context, object, wrong),
    )


def _angle(one: list, other: list) -> float:
    """How far one rotation is from another, in degrees."""
    return math.degrees(2 * math.acos(min(1, abs(sum(a * b for a, b in zip(one, other))))))


def turns(context, object: str, bone: str, frames: list[int], least: float, action: str | None = None) -> Result:
    """From one frame to another a bone must turn by at least this many degrees, round any axis."""
    animation, problem = _animation(context, object, action)
    if problem:
        return problem
    one, other = (_pose_at(animation, bone, frame)[1] for frame in frames)
    found = _angle(one, other)
    if found >= least - 0.5:
        return OK
    return False, f'"{bone}" turns by {found:.0f}° from frame {frames[0]} to {frames[1]}, needs {least:g}° or more'


def same_pose(context, object: str, action: str, frame: int, like: str, like_frame: int) -> Result:
    """Two clips must meet in the same pose, so that a game can go from one to the other without a jump.

    Frame -1 is the last keyframe of a clip, which can have any length.
    """
    animation, problem = _animation(context, object, action)
    if problem:
        return problem
    second, problem = _animation(context, object, like)
    if problem:
        return problem
    frame, like_frame = (_frames(clip.curves)[-1] if at == -1 else at for clip, at in ((animation, frame), (second, like_frame)))
    paths = [curve.data_path for curve in (*animation.curves, *second.curves) if curve.data_path.startswith("pose.bones[")]
    wrong = []
    for name in sorted({path.split('"')[1] for path in paths}):
        (place, turn), (there, turned) = _pose_at(animation, name, frame), _pose_at(second, name, like_frame)
        if math.dist(place, there) > 0.02 or _angle(turn, turned) > 5:
            wrong.append(name)
    if not wrong:
        return OK
    more = f" and {len(wrong) - 3} more" if len(wrong) > 3 else ""
    return Fault(
        f'{_listed(wrong[:3])}{more} {"is" if len(wrong) == 1 else "are"} at frame {frame:g} not as in frame {like_frame:g} of "{like}"',
        _at(context, object, wrong),
    )


def only_clips(context, object: str, actions: list[str], start: int = 1) -> Result:
    """The file holds these clips of the object and no others, and each begins at the same frame. A game gets all of them."""
    for name in actions:
        animation, problem = _animation(context, object, name)
        if problem:
            return problem
        first = _frames(animation.curves)[0]
        if first != start:
            return False, f'"{name}" begins at frame {first:g}, needs {start}'
    others = sorted(action.name for action in context.blend_data.actions if action.name not in actions)
    if others:
        return False, f"There {'is one more action' if len(others) == 1 else f'are {len(others)} more actions'}: {_listed(others)}"
    return OK


ANIMATION_RULES = {
    "only_clips": only_clips,
    "turns": turns,
    "same_pose": same_pose,
    "rises": rises,
    "stride": stride,
    "mirrored": mirrored,
    "action_kept": action_kept,
    "holds_still": holds_still,
    "own_time": own_time,
    "squash": squash,
    "jump": jump,
    "spins_evenly": spins_evenly,
    "soft_ends": soft_ends,
    "travels": travels,
    "frame_range": frame_range,
    "keys_at": keys_at,
    "loops": loops,
    "channel_moves": channel_moves,
}
rules.RULES |= ANIMATION_RULES
