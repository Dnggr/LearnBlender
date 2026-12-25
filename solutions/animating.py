"""The tools of level 7: keyframes as the learner sets them, and clips for the viewer.

A clip of build.json is a list of shapes with their frames. The viewer blends between them in a straight line, so
`clip_of` keeps as many frames as the movement needs, and no more.
"""

import math
from contextlib import contextmanager

import bmesh
import bpy

import common
import studio

# How far the picture may be from Blender between two shapes, in meters.
TRUE_TO = 0.006


def made(name: str, bm, paint: dict):
    """An object from a mesh that is being built, in one color."""
    mesh = bpy.data.meshes.new(name)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(studio._material(name, paint["color"], paint.get("roughness", 0.7)))
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def rings(bm, stack, sides: int):
    """Closes a stack of rings, from bottom to top. A ring is its radius and its height, and a radius of 0 is a tip."""
    built = []
    for radius, height in stack:
        turns = [2 * math.pi * (i + 0.5) / sides for i in range(sides)] if radius else [0]
        built.append([bm.verts.new((radius * math.sin(turn), radius * math.cos(turn), height)) for turn in turns])
    for lower, upper in zip(built, built[1:]):
        for i in range(sides):
            corners = [lower[i % len(lower)], lower[(i + 1) % len(lower)], upper[(i + 1) % len(upper)], upper[i % len(upper)]]
            bm.faces.new(list(dict.fromkeys(corners)))
    for ring in (built[0], built[-1]):
        if len(ring) > 1:
            bm.faces.new(ring)


def box(bm, low, high):
    for corner in bmesh.ops.create_cube(bm, size=1)["verts"]:
        corner.co = [(one + other) / 2 + value * (other - one) for one, other, value in zip(low, high, corner.co)]


def add_pedestal(paint: dict):
    """The stone that a treasure floats over."""
    bm = bmesh.new()
    rings(bm, ((0.46, 0), (0.46, 0.12), (0.3, 0.2), (0.3, 0.46), (0.42, 0.54), (0.42, 0.66)), 8)
    return made("Pedestal", bm, paint)


def key(obj, frame: int, **values):
    """Sets values of an object, in degrees for a rotation, and presses I: a keyframe on each channel."""
    bpy.context.scene.frame_set(frame)
    for channel, value in values.items():
        setattr(obj, channel, [math.radians(angle) for angle in value] if channel == "rotation_euler" else value)
    press_i(obj, frame)


def press_i(obj, frame: int):
    """What I does in the viewport with the settings of a new file: Location, Rotation and Scale of what is selected."""
    for channel in ("location", "rotation_euler", "scale"):
        obj.keyframe_insert(channel, frame=frame)


def curves_of(obj) -> list:
    """The curves that an object plays now."""
    data = obj.animation_data
    if not (data and data.action and data.action_slot):
        return []
    bags = [strip.channelbag(data.action_slot) for layer in data.action.layers for strip in layer.strips]
    return [curve for bag in bags if bag for curve in bag.fcurves]


@contextmanager
def graph_editor():
    """The Graph Editor, for an operator that a key starts there. The Timeline becomes it, as with Ctrl + Tab."""
    window = bpy.context.window_manager.windows[0]
    area = next(area for area in window.screen.areas if area.type in ("DOPESHEET_EDITOR", "GRAPH_EDITOR"))
    area.type = "GRAPH_EDITOR"
    region = next(region for region in area.regions if region.type == "WINDOW")
    with bpy.context.temp_override(window=window, area=area, region=region):
        yield


def select_keys(obj, *wanted, frames=None):
    """Clicks on the keyframes of some channels, such as ("location", "Z"), and only at some frames."""
    channels = {(channel, "XYZ".index(axis)) for channel, axis in wanted}
    for curve in curves_of(obj):
        curve.select = (curve.data_path, curve.array_index) in channels
        for point in curve.keyframe_points:
            on = curve.select and (frames is None or round(point.co.x) in frames)
            point.select_control_point = point.select_left_handle = point.select_right_handle = on


def curve_of(obj, channel: str, axis: str):
    return next(curve for curve in curves_of(obj) if curve.data_path == channel and curve.array_index == "XYZ".index(axis))


def set_range(start: int, end: int):
    bpy.context.scene.frame_start, bpy.context.scene.frame_end = start, end


def _middle(one, other, part):
    return [a + (b - a) * part for a, b in zip(one, other)]


def thin(frames: dict, true_to: float = TRUE_TO, keep=()) -> list[int]:
    """The frames that a clip needs, out of the positions in each. Between two of them a straight line is close enough."""
    numbers = sorted(frames)
    kept = [numbers[0]]
    while kept[-1] != numbers[-1]:
        start = kept[-1]
        best = numbers[numbers.index(start) + 1]
        for end in numbers[numbers.index(start) + 1 :]:
            between = [frame for frame in numbers if start < frame < end]
            off = max((abs(a - b) for frame in between for a, b in zip(frames[frame], _middle(frames[start], frames[end], (frame - start) / (end - start)))), default=0)
            if off > true_to:
                break
            best = end
            if end in keep:
                break
        kept.append(best)
    return kept


def key_frames(obj) -> list[int]:
    """The frames with a diamond in the Timeline."""
    return sorted({round(point.co.x) for curve in curves_of(obj) for point in curve.keyframe_points})


def graph_of(obj, channels: list, first: int, last: int, degrees: bool = False) -> list:
    """What the Graph Editor draws of some channels, such as ("location", "Z"), between two frames."""
    names = {"location": "Location", "rotation_euler": "Euler Rotation", "scale": "Scale"}
    graph = []
    for channel, axis in channels:
        curve = curve_of(obj, channel, axis)
        by = 180 / math.pi if channel == "rotation_euler" else 1

        def place(co, by=by):
            return [round(co[0], 3) + 0.0, round(co[1] * by, 3) + 0.0]

        steps = (last - first) * 2
        points = [place((first + step / 2, curve.evaluate(first + step / 2))) for step in range(steps + 1)]
        # A straight part needs no points on the way.
        slim = [points[0]]
        for i in range(1, len(points) - 1):
            one, two, three = slim[-1], points[i], points[i + 1]
            if abs((two[1] - one[1]) * (three[0] - two[0]) - (three[1] - two[1]) * (two[0] - one[0])) > 1e-3:
                slim.append(two)
        keys = []
        for point in curve.keyframe_points:
            if first <= point.co.x <= last:
                mark = {"at": place(point.co)}
                if point.interpolation == "BEZIER":
                    mark |= {"left": place(point.handle_left), "right": place(point.handle_right)}
                keys.append(mark)
        graph.append({"label": f"{axis} {names[channel]}", "axis": axis.lower(), "points": [*slim, points[-1]], "keys": keys})
    return graph


class Show:
    """Collects the shapes and the clips of a lesson about objects, and writes its build.json."""

    def __init__(self, parts: dict, colors: dict):
        """`parts` maps a group of the build to the name of an object, and `colors` to its paint."""
        self.parts, self.colors = parts, colors
        self.shapes, self.clips, self.meshes = {}, {}, {}
        self.apart, self.ways = set(), {}

    def read(self) -> dict:
        """Where every corner of each part is now, as a list of numbers. A part that the scene does not have is left out."""
        bpy.context.view_layer.update()
        graph = bpy.context.evaluated_depsgraph_get()
        places = {}
        for part, name in self.parts.items():
            if name not in bpy.context.scene.objects:
                continue
            obj = bpy.data.objects[name].evaluated_get(graph)
            faces = [tuple(face.vertices) for face in obj.data.polygons]
            if self.meshes.setdefault(part, faces) != faces:
                common.fail(f"{name} has another mesh than in the first shape")
            places[part] = [value for vert in obj.data.vertices for value in obj.matrix_world @ vert.co]
        return places

    @staticmethod
    def _off(one: dict, other: dict) -> float:
        """How far apart two pictures are, at the corner where they differ most."""
        if set(one) != set(other):
            return math.inf
        return max(abs(a - b) for part in one for a, b in zip(one[part], other[part]))

    @contextmanager
    def second_scene(self):
        """The shapes that are made in here have nothing to do with the others, as those of the exercise."""
        before = set(self.shapes)
        yield
        self.apart |= set(self.shapes) - before

    def shape(self, name: str, make):
        """One picture, of the scene that `make` builds."""
        common.reset_scene()
        make()
        self.shapes[name] = self.read()

    def way(self, one: str, other: str, make, *parts: float):
        """The shapes on the way from one shape to another, for a part that turns far. `make` gets how far it is, from 0 to 1."""
        names = []
        for part in parts or (0.25, 0.5, 0.75):
            names.append(f"{one}_{other}_{round(part * 100)}")
            self.shape(names[-1], lambda part=part: make(part))
        self.ways.setdefault(one, {})[other] = names

    def clip(self, name: str, start: str, make, first: int, last: int, end: int | None = None, obj: str | None = None, graph=None, true_to: float = TRUE_TO):
        """What plays from frame to frame in the scene that `make` builds. `start` is the shape of its first frame.

        `obj` is the object whose keyframes the Timeline shows, and `graph` its channels for the Graph Editor.
        """
        common.reset_scene()
        make()
        frames = {}
        for frame in range(first, last + 1):
            bpy.context.scene.frame_set(frame)
            frames[frame] = self.read()
        if start in self.shapes and self._off(self.shapes[start], frames[first]) > 1e-4:
            common.fail(f"the clip {name} does not start with the shape {start}")
        self.shapes.setdefault(start, frames[first])
        keys = [frame for frame in key_frames(bpy.data.objects[obj]) if first <= frame <= last]
        flat = {frame: [value for part in places.values() for value in part] for frame, places in frames.items()}
        shown = []
        for frame in thin(flat, true_to, keep=keys):
            same = start if frame == first else next((other for other, places in self.shapes.items() if self._off(places, frames[frame]) < 5e-4), None)
            if same is None:
                same = f"{name}_{frame:03}"
                self.shapes[same] = frames[frame]
            shown.append([frame, same])
        self.clips[name] = {"frames": shown, "keys": keys}
        if end:
            self.clips[name]["end"] = end
        if graph:
            self.clips[name]["curves"] = graph_of(bpy.data.objects[obj], graph, first, last)

    def write(self, path):
        common.reset_scene()
        sizes = {part: next(len(places[part]) for places in self.shapes.values() if part in places) for part in self.meshes}
        faces, groups, first = [], {}, 0
        for part, own in self.meshes.items():
            groups[part] = list(range(len(faces), len(faces) + len(own)))
            faces += [tuple(first + vertex for vertex in face) for face in own]
            first += sizes[part] // 3
        points = {}
        for name, places in self.shapes.items():
            # A part that is not there is folded to a point, and that is not drawn.
            flat = [value for part, size in sizes.items() for value in places.get(part, [0, 0, 0.1] * (size // 3))]
            points[name] = [tuple(flat[i : i + 3]) for i in range(0, len(flat), 3)]
        mesh = bpy.data.meshes.new("Parts")
        mesh.from_pydata(next(iter(points.values())), [], faces)
        paint = {part: {"metallic": 0, "roughness": 0.7, **self.colors[part]} for part in self.meshes}
        common.export_build(path, mesh, points, groups, objects=list(self.meshes), clips=self.clips, paints=dict.fromkeys(points, paint), apart=sorted(self.apart) or None, between=self.ways or None)
