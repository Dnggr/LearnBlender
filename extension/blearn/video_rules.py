"""The rules of 10-06: a camera that goes around a model, and the video that comes out of it.

Where the camera is in another frame is worked out from the keyframes, so the scene stays on the frame of the learner.
All that counts is how the camera and the model move to each other. So a model that turns in front of a still camera
is a turntable too.
"""

import math
import os
from functools import lru_cache

import numpy
from mathutils import Euler, Matrix, Quaternion, Vector

from . import arrays, node_rules, rules
from .animation_rules import ROTATIONS, _Animation
from .places import Fault, objects_at
from .press import kept
from .rules import OK, Result

# How much faster or slower than on average a step may be.
UNEVEN = 0.15
# How many places on the way are looked at.
LOOKS = 48
_AXIS_OF = {"TRACK_X": "X", "TRACK_Y": "Y", "TRACK_Z": "Z", "TRACK_NEGATIVE_X": "-X", "TRACK_NEGATIVE_Y": "-Y", "TRACK_NEGATIVE_Z": "-Z"}
_VIDEOS = (".mp4", ".m4v", ".mkv", ".mov", ".webm", ".avi", ".ogv", ".ogg", ".mpg", ".mpeg", ".dv", ".flv")
_CODECS = {"avc1": "H.264", "avc3": "H.264", "hvc1": "H.265", "hev1": "H.265", "av01": "AV1", "mp4v": "MPEG-4 (divx)"}


class _Unreadable(Exception):
    """Something moves in a way that can't be worked out here. It holds what the learner can do about it, and the object."""

    def __init__(self, detail: str, obj):
        super().__init__(detail)
        self.obj = obj


class _Mover:
    """Where an object is in each frame, with all its parents."""

    def __init__(self, context, obj, seen=()):
        self.obj = obj
        data = obj.animation_data
        action, slot = (data.action, data.action_slot) if data else (None, None)
        self.animation = _Animation(action, slot, obj) if action and slot else None
        if self.animation:
            # A curve or a whole action that is switched off does nothing.
            self.animation.curves = [curve for curve in self.animation.curves if not curve.mute and not (curve.group and curve.group.mute)]
        channels = ("location", "scale", *ROTATIONS)
        if data and any(driver.data_path in channels for driver in data.drivers):
            raise _Unreadable(f'"{obj.name}" is moved by a driver, which Blearn can\'t follow. Move it with keyframes', obj)
        if data and data.use_nla and any(not track.mute and track.strips for track in data.nla_tracks) and obj.type != "ARMATURE":
            raise _Unreadable(f'"{obj.name}" is moved by strips in the Nonlinear Animation editor, which Blearn can\'t follow. Move it with keyframes', obj)
        if obj in seen:
            raise _Unreadable(f'"{obj.name}" follows itself', obj)
        seen = (*seen, obj)
        self.parent = _Mover(context, obj.parent, seen) if obj.parent else None
        self.rules = []
        for rule in obj.constraints:
            if rule.mute or rule.influence == 0:
                continue
            if rule.type not in ("TRACK_TO", "DAMPED_TRACK") or rule.influence < 1:
                raise _Unreadable(f'"{obj.name}" has the constraint "{rule.name}", which Blearn can\'t follow. Let an empty turn the camera, with Ctrl + P', obj)
            if rule.target:
                self.rules.append((rule, _Mover(context, rule.target, seen)))
        self.fixed = None
        if self.parent and obj.parent_type != "OBJECT":
            self.fixed = obj.parent.matrix_world.inverted_safe() @ obj.matrix_world

    def _values(self, channel: str, frame: float) -> list[float]:
        values = list(getattr(self.obj, channel))
        for curve in self.animation.curves if self.animation else ():
            if curve.data_path == channel:
                values[curve.array_index] = curve.evaluate(frame)
        return values

    def at(self, frame: float) -> Matrix:
        if self.fixed:
            return self.parent.at(frame) @ self.fixed
        obj = self.obj
        if obj.rotation_mode == "QUATERNION":
            turn = Quaternion(self._values("rotation_quaternion", frame)).normalized()
        elif obj.rotation_mode == "AXIS_ANGLE":
            angle, *axis = self._values("rotation_axis_angle", frame)
            turn = Quaternion(axis, angle)
        else:
            turn = Euler(self._values("rotation_euler", frame), obj.rotation_mode).to_quaternion()
        matrix = Matrix.LocRotScale(Vector(self._values("location", frame)), turn, Vector(self._values("scale", frame)))
        if self.parent:
            matrix = self.parent.at(frame) @ obj.matrix_parent_inverse @ matrix
        for rule, target in self.rules:
            place = matrix.translation.copy()
            way = target.at(frame).translation - place
            if way.length < 1e-6:
                continue
            turn = matrix.to_quaternion()
            axis = _AXIS_OF[rule.track_axis]
            if rule.type == "TRACK_TO":
                up = rule.up_axis[-1]
                turn = way.to_track_quat(axis, up) if up != axis[-1] else turn
            else:
                ahead = turn @ (Vector([float(name == axis[-1]) for name in "XYZ"]) * (-1 if axis[0] == "-" else 1))
                turn = ahead.rotation_difference(way) @ turn
            matrix = Matrix.LocRotScale(place, turn, matrix.to_scale())
        return matrix


def _root(obj):
    while obj.parent:
        obj = obj.parent
    return obj


def _renders(context, obj) -> bool:
    """Whether a render shows the object. The eye in the Outliner does not count for that, and the camera icon does."""

    def shown_in(collection) -> bool:
        return not collection.hide_render and (obj.name in collection.objects or any(map(shown_in, collection.children)))

    return not obj.hide_render and obj.name in context.view_layer.objects and shown_in(context.scene.collection)


def _family(context, name: str) -> list:
    """The model and all that hangs on the same rig: its weapon and its shield."""
    obj = context.scene.objects[name]
    top = obj.parent if obj.parent and obj.parent.type == "ARMATURE" else obj
    children = [other for other in top.children_recursive if other.type == "MESH" and other.name in context.scene.objects and other != obj and (other.visible_get() or _renders(context, other))]
    return [obj, *children]


class _Turntable:
    """The way of the active camera around a model, in all frames of the video."""

    def __init__(self, context, name: str):
        scene = context.scene
        self.start, self.end = scene.frame_start, scene.frame_end
        self.camera, self.model = scene.camera, scene.objects[name]
        for obj in (_root(self.model), self.model, self.camera):
            if min(map(abs, obj.matrix_world.to_scale())) < 1e-6:
                raise _Unreadable(f'"{obj.name}" is flat, because a Scale is 0. Set it to 1', obj)
        self.eye = _Mover(context, self.camera)
        top = _root(self.model)
        # A model that hangs on the same empty as the camera does not turn for it.
        self.stand = _Mover(context, top)
        self.now = top.matrix_world.normalized()
        low, high = _box_of(context, self.model)
        self.middle = self.now.inverted_safe() @ ((low + high) / 2)

    def frames(self) -> range:
        return range(self.start, self.end + 1)

    def moved(self, frame: int) -> Matrix:
        """What brings a point of the model from where it is now to where it is in a frame."""
        return self.stand.at(frame).normalized() @ self.now.inverted_safe()

    def seen_from(self, frame: int) -> Vector:
        """The way from the middle of the model to the camera, as the model feels it."""
        stand = self.stand.at(frame).normalized()
        way = self.eye.at(frame).translation - stand @ self.middle
        return self.now.to_3x3() @ stand.to_3x3().inverted_safe() @ way


def _box_of(context, obj) -> tuple[Vector, Vector]:
    places = _points(context, obj)
    return Vector(places.min(axis=0)), Vector(places.max(axis=0))


@kept
def _points(context, obj) -> numpy.ndarray:
    """Where the corners of a mesh are now in the world, with what its modifiers do."""
    with rules._open_shown(context, obj.name) as (_obj, bm, failure):
        if not failure:
            return arrays.world(obj, bm).astype(float)
    return numpy.array([obj.matrix_world @ Vector(corner) for corner in obj.bound_box])


def _turntable(context, name: str) -> tuple[_Turntable | None, Result | None]:
    camera, problem = rules._active_camera(context)
    problem = problem or rules.not_a_mesh(context, name)
    if problem:
        return None, (False, problem)
    if context.scene.frame_end <= context.scene.frame_start:
        return None, (False, "Start and End are the same frame, so the video is one picture")
    try:
        return _Turntable(context, name), None
    except _Unreadable as why:
        return None, Fault(str(why), objects_at(why.obj))


def _steps(table: _Turntable) -> tuple[list[float], float]:
    """By how many degrees the camera goes on from frame to frame, and from the last frame to the first one."""
    ways = [table.seen_from(frame) for frame in table.frames()]
    angles = [math.atan2(way.y, way.x) for way in ways]
    turned = [math.degrees(math.remainder(after - before, 2 * math.pi)) for before, after in zip(angles, [*angles[1:], angles[0]])]
    return turned[:-1], turned[-1]


def turntable_round(context, name: str) -> Result:
    """In the frames of the video the camera must go all the way around the model, once or more, in one direction."""
    table, problem = _turntable(context, name)
    if problem:
        return problem
    steps, _back = _steps(table)
    whole = sum(steps)
    if max(map(abs, steps)) < 0.01:
        camera = table.camera
        turned = camera.parent and _Mover(context, camera.parent).animation
        why = "" if turned or camera.parent else f'. "{camera.name}" has no parent, so nothing turns it'
        return Fault(f'The camera does not go around "{name}"{why}', objects_at(camera))
    if min(abs(whole), 360) + 2.2 * abs(whole) / len(steps) < 360:
        return Fault(f'The camera goes only {abs(whole):.0f}° around "{name}" from frame {table.start} to {table.end}, needs 360°', objects_at(table.camera.parent or table.camera))
    if any(step * whole < 0 and abs(step) > 0.05 for step in steps):
        return Fault("The camera goes back for a part of the way", objects_at(table.camera.parent or table.camera))
    # Round a place beside the model it comes close and goes away again.
    far = [table.seen_from(frame).length for frame in table.frames()]
    if max(far) > 1.5 * min(far):
        return Fault(f'The camera is {min(far):.1f} m from "{name}" in one frame and {max(far):.1f} m in another. The empty must stand in the middle of the model', objects_at(table.camera.parent))
    return OK


def turntable_even(context, name: str) -> Result:
    """The camera must have the same speed in each frame, and from the last frame back to the first one."""
    table, problem = _turntable(context, name)
    if problem:
        return problem
    steps, back = _steps(table)
    mean = sum(steps) / len(steps)
    if abs(mean) < 0.05:
        return Fault(f'The camera does not go around "{name}"', objects_at(table.camera))
    turner = objects_at(table.camera.parent or table.camera)
    slow, fast = min(steps, key=lambda step: step / mean), max(steps, key=lambda step: step / mean)
    if slow / mean < 1 - UNEVEN or fast / mean > 1 + UNEVEN:
        far = [table.seen_from(frame).length for frame in table.frames()]
        if max(far) > 1.15 * min(far):
            return Fault(f'The empty is not in the middle of "{name}", so the camera goes past one side faster than past the other', turner)
        return Fault(
            f"The camera is slow at frame {table.start + steps.index(slow)} and fast at frame {table.start + steps.index(fast)}. Its keyframes are not Linear",
            turner,
        )
    if abs(back / mean) < 0.5:
        return Fault(f"The picture of frame {table.end} is that of frame {table.start} again, so each loop stops for a moment. End must be one frame before the last keyframe", turner)
    if abs(back / mean - 1) > 0.5:
        return Fault(f"The camera jumps by {abs(back):.0f}° from frame {table.end} back to frame {table.start}, and all other steps are {abs(mean):.1f}°", turner)
    first, last = table.seen_from(table.start), table.seen_from(table.end)
    if abs(first.length - last.length) > 0.05 * first.length or abs(first.z - last.z) > 0.05 * first.length:
        return Fault(f"The camera is at another height or distance in frame {table.end} than in frame {table.start}, so it jumps in each loop", turner)
    return OK


class _Hands:
    """Where the things on the bones of a rig are in each frame: a sword on a hand."""

    def __init__(self, rig):
        data = rig.animation_data
        self.rig = rig
        action, slot = (data.action, data.action_slot) if data else (None, None)
        self.animation = _Animation(action, slot, rig) if action and slot else None

    def _bone(self, bone, frame: float) -> Matrix:
        rest = bone.bone.matrix_local
        if bone.parent:
            rest = self._bone(bone.parent, frame) @ bone.parent.bone.matrix_local.inverted_safe() @ rest
        # The keyframes of this bone, and for the rest what it has now.
        values = {channel: list(getattr(bone, channel)) for channel in ("location", "scale", "rotation_quaternion", "rotation_euler")}
        for curve in self.animation.of(bone.name) if self.animation else ():
            channel = curve.data_path.rsplit(".", 1)[-1]
            if channel in values and not curve.mute:
                values[channel][curve.array_index] = curve.evaluate(frame)
        turn = Quaternion(values["rotation_quaternion"]).normalized() if bone.rotation_mode == "QUATERNION" else Euler(values["rotation_euler"], bone.rotation_mode if len(bone.rotation_mode) == 3 else "XYZ").to_quaternion()
        return rest @ Matrix.LocRotScale(Vector(values["location"]), turn, Vector(values["scale"]))

    def moved(self, thing, frame: int, now: int) -> Matrix | None:
        """What brings a thing on a bone from where it is now to where it is in a frame, or None when that can't be worked out."""
        bone = self.rig.pose.bones.get(thing.parent_bone)
        if thing.parent_type != "BONE" or bone is None or self.rig.data.pose_position == "REST":
            return None
        way = (bone, *bone.parent_recursive)
        if any(not rule.mute and rule.influence > 0 for one in way for rule in one.constraints):
            return None
        here = self._bone(bone, now)
        # A pose without a keyframe, or a setting that is not counted here.
        if (here.translation - bone.matrix.translation).length > 0.02:
            return None
        world = self.rig.matrix_world
        return world @ self._bone(bone, frame) @ bone.matrix.inverted_safe() @ world.inverted_safe()


def turntable_sees(context, name: str, least: float, most: float = 1.0, without: list[str] = ()) -> Result:
    """In each frame of the video the whole model must be on the picture, large enough, and nothing may stand in front of it.

    The body counts in the pose that it has now. What hangs on its bones, such as a sword, is looked at where it is in
    each frame, because that goes further than the body. `without` are objects that must not be in the video.
    """
    table, problem = _turntable(context, name)
    if problem:
        return problem
    scene = context.scene
    extra = next((obj for obj in map(scene.objects.get, without) if obj and _renders(context, obj)), None)
    if extra:
        hidden = "" if extra.visible_get() else ", also when you hide it with H"
        return Fault(f'"{extra.name}" is still in the video{hidden}. In Object Mode, click it in the Outliner, move the mouse over the viewport and press Delete', objects_at(extra))
    body, *things = _family(context, name)
    missing = next((part for part in (body, *things) if not _renders(context, part)), None)
    if missing:
        beside = f'"{missing.name}"' if missing.hide_render else "its collection"
        return Fault(f'"{missing.name}" is not in the render, so the video does not show it. In the Outliner, click the camera icon beside {beside}, and render again', objects_at(missing))
    parts = {part: _points(context, part) for part in (body, *things)}
    # Each of them is looked at in each frame, and only those on the outside can be at the edge of the picture.
    places = {part: arrays.outermost(points) for part, points in parts.items()}
    rig = body.parent if body.parent and body.parent.type == "ARMATURE" else None
    hands = _Hands(rig) if rig else None
    frame_of = table.camera.data.view_frame(scene=scene)
    left, right = min(corner.x for corner in frame_of), max(corner.x for corner in frame_of)
    low, top = min(corner.y for corner in frame_of), max(corner.y for corner in frame_of)
    depth, flat = -frame_of[0].z, table.camera.data.type != "PERSP"
    camera_at = objects_at(table.camera)
    shares = {}
    by = max(1, len(table.frames()) // LOOKS)
    for frame in table.frames()[::by]:
        to_camera = table.eye.at(frame).normalized().inverted_safe()
        model = table.moved(frame)
        for part, points in places.items():
            own = hands.moved(part, frame, scene.frame_current) if hands and part is not body else None
            matrix = to_camera @ model @ (own or Matrix())
            seen = node_rules._world(matrix, points)
            if seen[:, 2].max() >= -1e-4:
                return Fault(f'In frame {frame} "{part.name}" is beside or behind the camera', camera_at)
            spots = (seen[:, :2] * (1 if flat else -depth / seen[:, 2:]) - (left, low)) / (right - left, top - low)
            least_at, most_at = spots.min(axis=0), spots.max(axis=0)
            if least_at.min() < -0.002 or most_at.max() > 1.002:
                return Fault(f'In frame {frame} "{part.name}" is cut off at the edge of the picture', camera_at)
            if part is body:
                shares[frame] = float((most_at - least_at).max())
    small = min(shares, key=shares.get)
    if not least - 0.005 <= shares[small]:
        return Fault(f'In frame {small} "{name}" fills only {shares[small] * 100:.0f}% of the picture, needs {least * 100:.0f}% or more. Move the camera closer', camera_at)
    if max(shares.values()) > most + 0.005:
        return Fault(f'"{name}" fills {max(shares.values()) * 100:.0f}% of the picture. Move the camera back', camera_at)
    return _free_sight(context, table, parts, by)


def _free_sight(context, table: _Turntable, parts: dict, by: int) -> Result:
    """Lines from the camera to the model. The model stands still here and the camera goes around it."""
    scene, graph = context.scene, context.evaluated_depsgraph_get()
    body = next(iter(parts))
    points = parts[body]
    aims = [Vector(points[number * (len(points) - 1) // 11]) for number in range(12)]
    # What the camera brings along can't be tested in this way, and nobody hangs a wall on it.
    for frame in table.frames()[::by]:
        eye = (table.moved(frame).inverted_safe() @ table.eye.at(frame)).translation
        covered = {}
        for aim in aims:
            way = aim - eye
            hit, _place, _normal, _index, other, _matrix = scene.ray_cast(graph, eye, way.normalized(), distance=way.length - 0.01)
            if hit and other.original not in parts and not other.original.hide_render:
                covered[other.name] = covered.get(other.name, 0) + 1
        if sum(covered.values()) > len(aims) / 3:
            front = max(covered, key=covered.get)
            return Fault(f'In frame {frame} "{front}" is in front of "{body.name}"', objects_at(scene.objects.get(front)))
    return OK


def clip_in_video(context, object: str, action: str) -> Result:
    """The rig must play this clip, and all of it must be inside the frames of the video."""
    scene = context.scene
    rig = scene.objects.get(object)
    if rig is None or rig.type != "ARMATURE":
        return False, f'No armature named "{object}" in this scene'
    if rig.data.pose_position == "REST":
        return Fault(f'"{object}" stands in its Rest Position, so no clip shows. Set it to Pose Position in the Data tab', objects_at(rig))
    data = rig.animation_data
    ranges = []
    if data and data.action and data.action.name == action:
        # A clip that goes on in circles is whole when one of them is.
        ranges.append(tuple(data.action.frame_range))
    elif data and data.use_nla:
        ranges += [(strip.frame_start, strip.frame_end) for track in data.nla_tracks if not track.mute for strip in track.strips if strip.action and strip.action.name == action and not strip.mute]
    if not ranges:
        plays = f'plays "{data.action.name}"' if data and data.action else "plays no clip"
        return Fault(f'"{object}" {plays}, needs "{action}"', objects_at(rig))
    if any(scene.frame_start <= first + 0.5 and last - 0.5 <= scene.frame_end + 1 for first, last in ranges):
        return OK
    first, last = ranges[0]
    return Fault(f'"{action}" goes from frame {first:.0f} to {last:.0f}, and the video from {scene.frame_start} to {scene.frame_end}. A part of it is missing', objects_at(rig))


def _rate(context) -> float:
    render = context.scene.render
    return render.fps / render.fps_base


def video_length(context, seconds: list[float], rates: list[float]) -> Result:
    """The range must be this many seconds long, at a Frame Rate between these two, and no frame may be left out."""
    scene, rate = context.scene, _rate(context)
    if not rates[0] - 0.05 <= rate <= rates[1] + 0.05:
        return False, f"Frame Rate is {rate:g} fps, needs {rates[0]:g} to {rates[1]:g}"
    if scene.frame_step != 1:
        return False, f"Step under Frame Range is {scene.frame_step}, so the video leaves out frames. Set it to 1"
    frames = scene.frame_end - scene.frame_start + 1
    if seconds[0] - 0.05 <= frames / rate <= seconds[1] + 0.05:
        return OK
    return False, f"{frames} frames at {rate:g} fps are {frames / rate:.1f} seconds, needs {seconds[0]:g} to {seconds[1]:g}"


def video_format(context, containers: list[str] = ("MPEG4",), codecs: list[str] = ("H264",)) -> Result:
    """The Output tab must be set to a video of one of these kinds."""
    settings = context.scene.render.image_settings
    if settings.media_type != "VIDEO":
        names = settings.bl_rna.properties["media_type"].enum_items
        return False, f"Media Type is {names[settings.media_type].name}, needs Video"
    video = context.scene.render.ffmpeg
    for value, wanted, what in ((video.format, containers, "format"), (video.codec, codecs, "codec")):
        if value not in wanted:
            names = {item.identifier: item.name for item in video.bl_rna.properties[what].enum_items}
            title = "Container" if what == "format" else "Video Codec"
            return False, f"{title} is {names.get(value, value)}, needs {' or '.join(names[one] for one in wanted)}"
    return OK


# The file.


def _boxes(data: bytes, start: int = 0, end: int | None = None):
    """The parts of an MPEG-4 file: the name of each, and where its content starts and ends."""
    end = len(data) if end is None else end
    while start + 8 <= end:
        size, name, head = int.from_bytes(data[start : start + 4]), data[start + 4 : start + 8], 8
        if size == 1:
            size, head = int.from_bytes(data[start + 8 : start + 16]), 16
        elif size == 0:
            size = end - start
        if size < head or start + size > end:
            return
        yield name, start + head, start + size
        start += size


def _inside(data: bytes, place: tuple[int, int], *names: bytes) -> tuple[int, int] | None:
    for name in names:
        place = next(((first, last) for found, first, last in _boxes(data, *place) if found == name), None)
        if place is None:
            return None
    return place


@lru_cache(maxsize=16)
def _read_mp4(path: str, _changed: int, _bytes: int) -> dict | None:
    """The number of pictures, the rate, the size and the codec of an MPEG-4 file, from the list at its start or end. None when it has none."""
    with open(path, "rb") as file:
        whole, start = os.fstat(file.fileno()).st_size, 0
        listing = None
        while start + 8 <= whole:
            file.seek(start)
            head = file.read(16)
            size = int.from_bytes(head[:4])
            size = int.from_bytes(head[8:16]) if size == 1 else size or whole - start
            if size < 8:
                break
            if head[4:8] == b"moov" and size < 50_000_000:
                file.seek(start)
                listing = file.read(size)
            start += size
    if not listing:
        return None
    moov = _inside(listing, (0, len(listing)), b"moov")
    for name, *track in _boxes(listing, *moov) if moov else ():
        kind = name == b"trak" and _inside(listing, track, b"mdia", b"hdlr")
        if not kind or listing[kind[0] + 8 : kind[0] + 12] != b"vide":
            continue
        clock, times, looks = (_inside(listing, track, b"mdia", *way) for way in ((b"mdhd",), (b"minf", b"stbl", b"stts"), (b"minf", b"stbl", b"stsd")))
        at = clock[0] + (20 if listing[clock[0]] == 1 else 12)
        ticks = int.from_bytes(listing[at : at + 4])
        count = int.from_bytes(listing[times[0] + 4 : times[0] + 8])
        runs = [[int.from_bytes(listing[times[0] + 8 + 8 * run + side : times[0] + 12 + 8 * run + side]) for side in (0, 4)] for run in range(count)]
        frames, length = sum(many for many, _each in runs), sum(many * each for many, each in runs)
        look = looks[0] + 8
        return {
            "frames": frames,
            "rate": frames * ticks / length if length else 0.0,
            "width": int.from_bytes(listing[look + 32 : look + 34]),
            "height": int.from_bytes(listing[look + 34 : look + 36]),
            "codec": listing[look + 4 : look + 8].decode("latin-1"),
        }
    return None


def _video(path: str) -> dict | None:
    try:
        state = os.stat(path)
        return _read_mp4(path, state.st_mtime_ns, state.st_size)
    except Exception:  # half a file, or another kind of file with this name
        return None


def video_beside(context, width: int, of_steps: str = "") -> Result:
    """An .mp4 must be in the folder of the open file, with as many pictures as the range has now, at its rate, and this wide or wider.

    Its name does not matter. When there are several, one of them has to be right, and the message is about the newest.
    `of_steps` is the video that the steps of the lesson make. It does not count, unless the Output Path writes to it now.
    """
    path = context.blend_data.filepath
    if not path:
        return False, rules._NEVER_SAVED
    folder = os.path.dirname(path)
    try:
        files = [file for file in os.listdir(folder) if file.casefold().endswith(_VIDEOS)]
        files.sort(key=lambda file: os.stat(os.path.join(folder, file)).st_mtime_ns, reverse=True)
    except OSError:
        return False, f'The folder "{os.path.basename(folder) or folder}" of this file is not there any more. Save the file again'
    ours = [file for file in files if file.casefold().endswith((".mp4", ".m4v"))]
    if not files:
        return False, f'There is no video in the folder "{os.path.basename(folder) or folder}", where the open file is'
    if not ours:
        return False, f'"{files[0]}" is no .mp4. Set Container to MPEG-4 and render it again'
    target = os.path.basename(context.scene.render.filepath.replace("\\", "/")).casefold()
    if of_steps and of_steps.casefold() not in (target, f"{target}.mp4"):
        ours = [file for file in ours if file.casefold() != of_steps.casefold()]
        if not ours:
            return False, f'"{of_steps}" is the video of the steps. Set the path in the Output tab to a new name, and render this one'
    problems = [_wrong_with(context, os.path.join(folder, file), width) for file in ours]
    return OK if None in problems else (False, problems[0])


def _wrong_with(context, path: str, width: int) -> str | None:
    file, video = os.path.basename(path), _video(path)
    if video is None:
        return f'"{file}" can\'t be played yet. The render still runs, or it was stopped in a hard way'
    if video["codec"] not in ("avc1", "avc3"):
        return f'"{file}" has the codec {_CODECS.get(video["codec"], video["codec"])}, needs H.264'
    if video["width"] < width:
        return f'"{file}" is {video["width"]} x {video["height"]}, so it is a small test. The video must be {width} pixels wide or more'
    scene = context.scene
    frames = scene.frame_end - scene.frame_start + 1
    if abs(video["frames"] - frames) > 1:
        return f'"{file}" has {video["frames"]} pictures, and Start and End say {frames}. Render it to the end'
    if abs(video["rate"] - _rate(context)) > 0.1:
        return f'"{file}" plays {video["rate"]:.3g} pictures in a second, and Frame Rate is {_rate(context):g} now. Render it again'
    return None


VIDEO_RULES = {
    "turntable_round": turntable_round,
    "turntable_even": turntable_even,
    "turntable_sees": turntable_sees,
    "clip_in_video": clip_in_video,
    "video_length": video_length,
    "video_format": video_format,
    "video_beside": video_beside,
}
rules.RULES |= VIDEO_RULES
