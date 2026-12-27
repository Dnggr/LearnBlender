"""The tools of level 7: keyframes as the learner sets them, and clips for the viewer.

A clip of build.json is a list of shapes with their frames. The viewer blends between them in a straight line, so
`clip_of` keeps as many frames as the movement needs, and no more.
"""

import json
import math
from contextlib import contextmanager

import bmesh
import bpy

import common
import facts
import studio

# How far the picture may be from Blender between two shapes, in meters.
TRUE_TO = 0.006
CHANNEL_NAMES = {"location": "Location", "rotation_euler": "Euler Rotation", "scale": "Scale"}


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
    """The Graph Editor, for an operator that a key starts there. The Timeline becomes it, as with Ctrl + Tab, and comes back at the end."""
    window = bpy.context.window_manager.windows[0]
    area = next(area for area in window.screen.areas if area.type in ("DOPESHEET_EDITOR", "GRAPH_EDITOR"))
    area.type = "GRAPH_EDITOR"
    region = next(region for region in area.regions if region.type == "WINDOW")
    try:
        with bpy.context.temp_override(window=window, area=area, region=region):
            yield
    finally:
        area.ui_type = "TIMELINE"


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
        graph.append({"label": f"{axis} {CHANNEL_NAMES[channel]}", "axis": axis.lower(), "points": [*slim, points[-1]], "keys": keys})
    return graph


class Show:
    """Collects the shapes and the clips of a lesson about objects, and writes its build.json."""

    def __init__(self, parts: dict, colors: dict):
        """`parts` maps a group of the build to the name of an object, and `colors` to its paint."""
        self.parts, self.colors = parts, colors
        self.shapes, self.clips, self.meshes = {}, {}, {}
        self.apart, self.ways, self.moved = set(), {}, {}
        self.rims = {}  # the name of some edges that a step selects: their part, and the numbers of their points in its mesh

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

    def clip(self, name: str, start: str, make, first: int, last: int, end: int | None = None, obj: str | None = None, graph=None, true_to: float = TRUE_TO, at=()):
        """What plays from frame to frame in the scene that `make` builds. `start` is the shape of its first frame.

        `obj` is the object whose keyframes the Timeline shows, and `graph` its channels for the Graph Editor.
        `at` are the frames to show, for a movement that a straight line can't follow well.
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
        keys = [frame for frame in key_frames(bpy.data.objects[obj]) if first <= frame <= last] if obj else []
        flat = {frame: [value for part in places.values() for value in part] for frame, places in frames.items()}
        shown = []
        baked = len(keys) > len(frames) / 2  # a keyframe in every frame says nothing about where the movement turns
        for frame in at or thin(flat, true_to, keep=() if baked else keys):
            same = start if frame == first else next((other for other, places in self.shapes.items() if self._off(places, frames[frame]) < 5e-4), None)
            if same is None:
                same = f"{name}_{frame:03}"
                self.shapes[same] = frames[frame]
                self.moved[same] = start
            shown.append([frame, same])
        self.clips[name] = {"frames": shown, "keys": keys}
        if end:
            self.clips[name]["end"] = end
        if graph:
            self.clips[name]["curves"] = graph_of(bpy.data.objects[obj], graph, first, last)

    @staticmethod
    def _edges_of(mesh, rims: dict) -> dict | None:
        """The numbers that the edges in `rims` have in the mesh of the build."""
        numbers = {tuple(sorted(edge.vertices)): edge.index for edge in mesh.edges}
        return {name: [numbers[tuple(sorted(edge))] for edge in edges] for name, edges in rims.items()} or None

    def groups_of(self, part: str, faces: list) -> dict:
        """The groups of the build that a part has, with their faces. A part with several colors needs one for each."""
        return {part: faces}

    def write(self, path, stiff: bool = False, bends: bool = False, **more):
        """Writes the file. With `stiff` the frames of the clips say only where each part is, because none changes its form.
        With `bends` every shape says only which parts are not as in the first one, and where the points of those are."""
        common.reset_scene()
        sizes = {part: next(len(places[part]) for places in self.shapes.values() if part in places) for part in self.meshes}
        faces, groups, objects, rims, first = [], {}, {}, {}, 0
        for part, own in self.meshes.items():
            made = self.groups_of(part, list(range(len(faces), len(faces) + len(own))))
            groups |= made
            objects[part] = list(made)
            rims |= {name: [tuple(first + point for point in edge) for edge in edges] for name, (at, edges) in self.rims.items() if at == part}
            faces += [tuple(first + vertex for vertex in face) for face in own]
            first += sizes[part] // 3
        points = {}
        for name, places in self.shapes.items():
            # A part that is not there is folded to a point, and that is not drawn.
            flat = [value for part, size in sizes.items() for value in places.get(part, [0, 0, 0.1] * (size // 3))]
            points[name] = [tuple(flat[i : i + 3]) for i in range(0, len(flat), 3)]
        mesh = bpy.data.meshes.new("Parts")
        mesh.from_pydata(next(iter(points.values())), [], faces)
        paint = {group: {"metallic": 0, "roughness": 0.7, **self.colors[group]} for group in groups}
        common.export_build(path, mesh, points, groups, objects=list(objects) if list(groups) == list(objects) else objects, edge_groups=self._edges_of(mesh, rims), clips=self.clips, paints=dict.fromkeys(points, paint), apart=sorted(self.apart) or None, between=self.ways or None, moved=dict.fromkeys(list(points)[1:], next(iter(points))) if bends else self.moved if stiff else None, bends=bends, **more)


# --- The Timeline on the page -----------------------------------------------------------------------------------------
# What a step's `timeline` says is read from Blender after the same keys and clicks, with Blender's own operators. Only a
# click has no place without a window: `pick` puts the playhead on the frame and selects what is there.


@contextmanager
def over_timeline():
    """The mouse over the Timeline of Layout, for an operator that a key starts there."""
    window = bpy.context.window_manager.windows[0]
    area = next(area for area in window.screen.areas if area.type == "DOPESHEET_EDITOR")
    region = next(region for region in area.regions if region.type == "WINDOW")
    with bpy.context.temp_override(window=window, area=area, region=region):
        yield area.spaces.active


@contextmanager
def same_frame():
    """For a script that has to look at other frames: the learner stays where they are, with a pose that has no keyframe yet."""
    scene = bpy.context.scene
    before = scene.frame_current
    things = [thing for obj in bpy.context.selected_objects for thing in (obj, *(obj.pose.bones if obj.pose else ()))]
    places = [(thing, thing.location.copy(), thing.rotation_euler.copy(), thing.rotation_quaternion.copy(), thing.scale.copy()) for thing in things]
    yield scene
    scene.frame_set(before)
    for thing, location, euler, quaternion, scale in places:
        thing.location, thing.rotation_euler, thing.rotation_quaternion, thing.scale = location, euler, quaternion, scale
    bpy.context.view_layer.update()


def pick(*frames: int):
    """A click on the diamond at a frame, and Shift + clicks on more."""
    with same_frame() as scene, over_timeline():
        bpy.ops.action.select_all(action="DESELECT")
        for frame in frames:
            scene.frame_set(frame)
            bpy.ops.action.select_column(mode="CFRA")


def slide(by: int):
    """G, a number and Enter over the Timeline."""
    with over_timeline():
        bpy.ops.transform.transform(mode="TIME_TRANSLATE", value=(by, 0, 0, 0))


def copy_diamond(frame: int, by: int):
    """A click on a diamond, then Shift + D, a number and Enter."""
    pick(frame)
    with over_timeline():
        bpy.ops.action.duplicate_move(TRANSFORM_OT_transform={"mode": "TIME_TRANSLATE", "value": (by, 0, 0, 0)})


def insert_key(frame: int | None = None):
    """I over the viewport, at a frame or where the playhead is."""
    if frame is not None:
        bpy.context.scene.frame_set(frame)
    with facts.in_viewport():
        bpy.ops.anim.keyframe_insert()


def shown_curves() -> list:
    """The curves of what is selected: with Only Show Selected on, the Timeline shows no others. A bone has to be selected itself."""
    curves = []
    for obj in bpy.context.selected_objects:
        for curve in curves_of(obj):
            bone = curve.data_path.split('"')[1] if curve.data_path.startswith("pose.bones[") else None
            if bone is None or obj.pose.bones[bone].select:
                curves.append(curve)
    return curves


def _frame(value: float):
    return round(value) if abs(value - round(value)) < 1e-3 else round(value, 2)


def _is_hold(one, other) -> bool:
    """Whether Blender draws a bar between two keyframes of a curve (`compute_keyblock_data` in keyframes_keylist.cc)."""
    level = lambda *values: all(abs(value - one.co.y) < 1e-6 for value in values)  # noqa: E731
    if not level(other.co.y):
        return False
    return level(one.handle_right.y, other.handle_left.y) if one.interpolation == "BEZIER" else one.interpolation != "ELASTIC"


def row_of(curves: list) -> dict:
    """One row of the Timeline that stands for these curves: its diamonds, the selected ones, and the bars of what stands still in all of them."""
    points = [sorted(curve.keyframe_points, key=lambda point: point.co.x) for curve in curves]
    keys = sorted({_frame(point.co.x) for part in points for point in part})
    picked = {_frame(point.co.x) for part in points for point in part if point.select_control_point or point.select_left_handle or point.select_right_handle}
    holds = []
    for start, end in zip(keys, keys[1:]):
        if all(any(_frame(one.co.x) <= start and end <= _frame(other.co.x) and _is_hold(one, other) for one, other in zip(part, part[1:])) for part in points):
            holds.append([start, end])
    return {"keys": keys, **({"selected": sorted(picked)} if picked else {}), **({"holds": holds} if holds else {})}


def _jumps() -> list[int]:
    """The frames that Up Arrow visits, which are the diamonds of the Timeline as Blender lists them."""
    found = []
    with same_frame() as scene, over_timeline():
        scene.frame_set(-100)
        while bpy.ops.screen.keyframe_jump(next=True) == {"FINISHED"} and scene.frame_current not in found:
            found.append(scene.frame_current)
    return found


def rows_of(graph: bool, unfolded: bool) -> list[dict]:
    """The lines of the list at the left. The Timeline has it after a tick at Channels, and the Graph Editor from the start.

    The names, which of them are folded and which curves are hidden come from Blender. No script can read whether an action
    is folded. In a window of Blender 5.2.6 its object is open at first and the action itself is folded, in both editors.
    `unfolded` says that the learner has clicked its arrow.
    """
    if not graph:
        window = bpy.context.window_manager.windows[0]
        opened = next(area for area in window.screen.areas if area.type == "DOPESHEET_EDITOR").spaces.active.dopesheet.show_expanded_summary
        rows = [{"name": "Summary", "depth": 0, "open": opened, **row_of(shown_curves())}]
        if not opened:
            return rows
    else:
        rows = []
    for obj in bpy.context.selected_objects:
        curves = [curve for curve in shown_curves() if curve.id_data == obj.animation_data.action] if curves_of(obj) else []
        if not curves:
            continue
        lines = ((obj.name, True), (obj.animation_data.action.name, unfolded))
        rows += [{"name": name, "depth": depth, "open": opened, **({} if graph else row_of(curves))} for depth, (name, opened) in enumerate(lines, 0 if graph else 1)]
        if not unfolded:
            continue
        for group in dict.fromkeys(curve.group for curve in curves):
            own = [curve for curve in curves if curve.group == group]
            opened = group.show_expanded_graph if graph else group.show_expanded
            rows.append({"name": group.name, "depth": 2 if graph else 3, "open": opened, **({} if graph else row_of(own))})
            for curve in own if opened else ():
                axis = "XYZ"[curve.array_index]
                row = {"name": f"{axis} {CHANNEL_NAMES[curve.data_path]}", "depth": 3 if graph else 4, "axis": axis.lower()}
                rows.append({**row, **({"hidden": True} if curve.hide else {"lit": True} if curve.select else {}), **({} if graph else row_of([curve]))})
    return rows


def _action_row(step: dict) -> dict:
    """The line of the action in the list of a step, or nothing when the step shows none."""
    depth = 1 if step.get("graph") else 2
    return next((row for row in step.get("timeline", {}).get("rows", []) if row["depth"] == depth), {})


def timeline_of(step: dict) -> dict:
    """What the editor under the viewport shows now, as a step's `timeline` has it."""
    scene = bpy.context.scene
    listed = step.get("timeline", {}).get("rows")
    if step.get("graph"):
        # Ctrl + Tab made it the Graph Editor, which has no fields for the frames.
        curves = [curve for curve in shown_curves() if not curve.hide]
        found = row_of(curves)
        found.pop("holds", None)
        for curve in curves:
            uneven = {_frame(point.co.x) for point in curve.keyframe_points if point.select_control_point != (_frame(point.co.x) in found.get("selected", []))}
            if uneven:
                common.fail(f"the keyframes at {uneven} are selected in one curve and not in another, which the page can't show")
        return {**found, "rows": rows_of(True, _action_row(step).get("open", False))}
    window = bpy.context.window_manager.windows[0]
    space = next(area for area in window.screen.areas if area.type == "DOPESHEET_EDITOR").spaces.active
    if (space.mode, scene.show_keys_from_selected_only) != ("TIMELINE", True):
        common.fail(f"the editor under the viewport is {space.mode}")
    if bool(listed) != space.show_region_channels:
        common.fail("the step shows a list of channels, or none, and Blender's Timeline has it the other way around")
    row = row_of(shown_curves())
    if row["keys"] != _jumps():
        common.fail(f"the keyframes are {row['keys']}, and Up Arrow goes to {_jumps()}")
    marks = [{"frame": marker.frame, "name": marker.name} for marker in sorted(scene.timeline_markers, key=lambda marker: marker.frame)]
    found = {"start": scene.frame_start, "end": scene.frame_end, **row, **({"markers": marks} if marks else {}), **({"rows": rows_of(False, _action_row(step).get("open", False))} if listed else {})}
    # While a clip plays, the playhead is where that is.
    return found if step.get("clip") else {"frame": scene.frame_current, **found}


class Following:
    """Goes through the steps of a lesson in Blender and compares what each one shows of the Timeline."""

    def __init__(self, lesson: dict, parts: dict | None = None, meshes=()):
        """`parts` maps the groups of the build to objects, and for a rig `meshes` are the names of its first ones. With one of these, the model of a step must be what stands in the scene at the frame of its playhead."""
        self.steps = {step["id"]: step for step in lesson["steps"]}
        self.build = json.loads((common.repo_root() / "lessons/assets" / lesson["id"] / "build.json").read_text())
        self.parts, self.meshes, self.seen, self.unfolded = parts, meshes, [], False
        self.show = None  # a Show of the lesson's own, when its parts are not just objects
        facts.load_starter(lesson)

    def at(self, name: str):
        """The scene is now as it is when this step is done."""
        step = self.steps[name]
        said = step["timeline"]
        if not step.get("graph") and not step.get("clip"):
            self._same_shape(name, step)
        action = _action_row(step)
        self.unfolded |= action.get("point") == "arrow"
        if action.get("open") and not self.unfolded:
            common.fail(f"{name} shows what is under {action['name']}, and Blender folds that line until its arrow is clicked, which no step does")
        found = timeline_of(step)
        plain = {key: value for key, value in said.items() if key != "point"}
        if "rows" in plain:
            plain["rows"] = [{key: value for key, value in row.items() if key != "point"} for row in plain["rows"]]
        if plain != found:
            common.fail(f"the Timeline of {name} is\n  {json.dumps(plain)}\nand in Blender it is\n  {json.dumps(found)}")
        if step.get("graph"):
            self._same_curves(name, step)
        elif step.get("clip"):
            clip = self.build["clips"][step["clip"]]
            if (clip["frames"][0][0], clip.get("end", clip["frames"][-1][0])) != (said["start"], said["end"]):
                common.fail(f"the clip of {name} does not play from the start to the end of the scene")
            extra = set(said["keys"]) - set(clip["keys"])
            if extra:
                common.fail(f"{name} shows keyframes at {sorted(extra)}, which its clip does not have")
        self.seen.append(name)

    def _same_shape(self, name: str, step: dict):
        shape = common.shape_of(self.build, step["model"])
        if self.meshes:
            bpy.context.view_layer.update()
            graph = bpy.context.evaluated_depsgraph_get()
            objects = [bpy.data.objects[mesh].evaluated_get(graph) for mesh in self.meshes]
            here = [value for obj in objects for vert in obj.data.vertices for value in obj.matrix_world @ vert.co]
            there = shape[: len(here)]
        elif self.parts or self.show:
            places = (self.show or Show(self.parts, {})).read()
            here = [value for places_of in places.values() for value in places_of]
            there = [value for part in places for vertex in common.corners_of(self.build, part) for value in shape[3 * vertex : 3 * vertex + 3]]
        else:
            return
        far = max((abs(a - b) for a, b in zip(here, there)), default=0)
        if len(here) != len(there) or far > 2e-3:
            common.fail(f"{name} shows the shape {step['model']}, and what stands at frame {step['timeline']['frame']} is up to {far * 100:.1f} cm away from it")

    def _same_curves(self, name: str, step: dict):
        """The curves of the clip that are not hidden must be those of the scene, with their handles."""
        clip = self.build["clips"][step["clip"]]
        obj = bpy.context.selected_objects[0]
        channels = [(curve.data_path, "XYZ"[curve.array_index]) for curve in shown_curves() if not curve.hide]
        now = {curve["label"]: curve for curve in graph_of(obj, channels, clip["frames"][0][0], clip["frames"][-1][0])}
        hidden = {row["name"] for row in step["timeline"]["rows"] if row.get("hidden")}
        drawn = {curve["label"]: curve for curve in clip["curves"] if curve["label"] not in hidden}
        if now != drawn:
            common.fail(f"{name} draws the curves {sorted(drawn)}, and Blender has {sorted(now)}, or with other places")

    def done(self) -> str:
        left = [name for name, step in self.steps.items() if "timeline" in step and name not in self.seen]
        if left:
            common.fail(f"no one looked at the Timeline of {left}")
        return f"the Timeline of these steps is that of Blender: {', '.join(self.seen)}"
