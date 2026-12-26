"""Films the brazier of lesson 10-06 as the steps do, proves the checks with real video files and exports the shapes.

Run it with `node scripts/run-blender.mjs solutions/10-06-video.py`, then `npm run sync`.
"""

import json
import math
import shutil
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))

import acting  # noqa: E402
import animating  # noqa: E402
import common  # noqa: E402
import facts  # noqa: E402
import panels  # noqa: E402
import rigging  # noqa: E402
import studio  # noqa: E402

LESSON_ID = "10-06-video"
# What the learner types, for the brazier and for the fighter.
PLACE, TILT, FRAMES = (0, -4.4, 2), 72, 120
OWN_PLACE, OWN_TILT = (0, -7.5, 2.8), 76
BESIDE = 2  # where the fighter stands in the starter file
NAMES = {"brazier": "Brazier", "turntable": "Turntable", "camera": "Camera"}
PAINTS = {"brazier": "#8A8F98", "turntable": "#D8D8D8", "camera": "#5A6070"}
# The shapes of the turn, in degrees. The viewer turns the camera from one to the next. The two near the ends are for the soft start and end.
EVENLY = tuple(range(45, 360, 45))
SOFTLY = (15, *EVENLY, 345)


def add_floor():
    bpy.ops.mesh.primitive_circle_add(vertices=64, radius=14, fill_type="NGON")
    floor = bpy.context.object
    floor.name = floor.data.name = "Floor"
    floor.data.materials.append(studio._material("Slate", "#4A4D55", 0.8))
    return floor


def starter():
    common.reset_scene()
    rig = rigging.complete()
    acting.attack(rig)
    rig.location.x = BESIDE
    made = [*acting.kit(), studio.add_brazier(), add_floor(), *studio.add_three_lamps()]
    animating.set_range(1, 250)
    bpy.context.view_layer.update()
    return made


def without(*names: str):
    """The starter without a model and what hangs on it, as Delete Hierarchy leaves it."""
    starter()
    for name in names:
        obj = bpy.data.objects[name]
        for each in [*obj.children_recursive, obj]:
            bpy.data.objects.remove(each)


def add_empty():
    with facts.in_viewport():
        bpy.ops.object.empty_add(type="PLAIN_AXES")
    empty = bpy.context.object
    empty.name = "Turntable"
    return empty


def machine(place=PLACE, tilt=TILT, frames=FRAMES, first=0.0, turn=360.0, linear=True, end=None, link=True, keys=True):
    """An empty that turns the camera, as the steps build it. Returns both."""
    empty = add_empty()
    camera = studio.add_camera(place, (tilt, 0, 0), 50)
    if link:
        facts.click(camera)
        empty.select_set(True)
        bpy.context.view_layer.objects.active = empty
        bpy.ops.object.parent_set(type="OBJECT")
    if keys:
        animating.key(empty, 1, rotation_euler=(0, 0, first))
        animating.key(empty, frames + 1, rotation_euler=(0, 0, first + turn))
        if linear:
            make_linear(empty)
    animating.set_range(1, end or frames)
    bpy.context.scene.frame_set(1)
    return empty, camera


def make_linear(obj):
    for curve in animating.curves_of(obj):
        for point in curve.keyframe_points:
            point.interpolation = "LINEAR"


def output(percent=50, container="MPEG4", path="//turntable.mp4"):
    """The Output tab as the steps leave it."""
    render = bpy.context.scene.render
    render.resolution_percentage = percent
    render.image_settings.media_type = "VIDEO"
    render.ffmpeg.format = container
    render.filepath = path


def own(place=OWN_PLACE, tilt=OWN_TILT, **more):
    """The answer to the exercise."""
    without("Brazier")
    bpy.data.objects["Rig"].location = (0, 0, 0)
    made = machine(place, tilt, **more)
    output(path="//attack.mp4")
    bpy.context.view_layer.update()
    return made


# --- What the viewer draws ----------------------------------------------------------------------------------------------


def _axes(bm, matrix):
    """An empty as Plain Axes: three thin bars, each a meter to both sides."""
    for axis in range(3):
        size = [2.0 if other == axis else 0.025 for other in range(3)]
        studio._box_at(bm, matrix, size, (0, 0, 0))


def _line(bm, start, end, width=0.012):
    """The dashed line from a parent to its child."""
    way = end - start
    matrix = Matrix.Translation(start) @ (way.to_track_quat("Z", "Y").to_matrix().to_4x4() if way.length else Matrix())
    dashes = 7
    for number in range(dashes):
        studio._box_at(bm, matrix, (width, width, way.length / dashes / 2), (0, 0, way.length * (number + 0.5) / dashes))


def picture() -> tuple:
    """The faces, their groups and where the corners are, of the scene as it is now. What is not there yet is folded to a point."""
    objects = bpy.context.scene.objects
    bm, groups, points = bmesh.new(), {}, []
    bpy.context.view_layer.update()

    def add(group, draw, there=True, fold=Vector((0, 0, 0))):
        faces, first = len(bm.faces), len(bm.verts)
        draw()
        bm.verts.ensure_lookup_table()
        groups[group] = list(range(faces, len(bm.faces)))
        points.extend(tuple(vert.co if there else fold) for vert in bm.verts[first:])

    def mesh(name):
        part = objects[name].data.copy()
        part.transform(objects[name].matrix_world)
        bm.from_mesh(part)

    empty, camera = objects.get("Turntable"), objects.get("Camera")
    linked = bool(camera and camera.parent)
    add("brazier", lambda: mesh("Brazier"))
    add("turntable", lambda: _axes(bm, empty.matrix_world if empty else Matrix()), bool(empty))
    # Larger than Blender draws it, because the turn needs so much room that it would be a speck.
    add("camera", lambda: studio.camera_shape(bm, (camera.matrix_world if camera else Matrix()) @ Matrix.Scale(2, 4), 50), bool(camera), Vector(PLACE))
    add("link", lambda: _line(bm, Vector(), camera.matrix_world.translation if linked else Vector(PLACE)), linked)
    made = bpy.data.meshes.new("Film")
    bm.to_mesh(made)
    bm.free()
    return made, groups, points


def turned(degrees: float):
    """The scene in the moment when the empty has turned this far."""
    without("Rig")
    empty, _camera = machine(keys=False)
    empty.rotation_euler.z = math.radians(degrees)


def at_angle(linear: bool, degrees: float) -> int:
    """The frame in which the empty has turned this far, to the nearest whole one."""
    without("Rig")
    empty, _camera = machine(linear=linear)
    curve = animating.curve_of(empty, "rotation_euler", "Z")
    low, high = 1.0, FRAMES + 1.0
    for _ in range(40):
        middle = (low + high) / 2
        low, high = (middle, high) if curve.evaluate(middle) < math.radians(degrees) else (low, middle)
    return round(high)


def placed_camera():
    without("Rig")
    machine(link=False, keys=False)


STAGES = {
    "room": lambda: without("Rig"),
    "empty": lambda: (without("Rig"), add_empty()),
    "camera": placed_camera,
    "linked": lambda: turned(0),
    **{f"turn_{angle:03}": lambda angle=angle: turned(angle) for angle in SOFTLY},
}


def export(path):
    shapes, first = {}, None
    for name, make in STAGES.items():
        make()
        mesh, groups, points = picture()
        shapes[name] = points
        if first is None:
            first = mesh, groups, bpy.data.meshes[mesh.name].copy()
        elif groups != first[1]:
            common.fail(f"{name} has other faces than the first shape")
    clips = {}
    for name, linear, angles in (("even", True, EVENLY), ("soft", False, SOFTLY)):
        frames = [[at_angle(linear, angle), f"turn_{angle:03}"] for angle in angles]
        clips[name] = {"frames": [[1, "linked"], *frames, [FRAMES + 1, "linked"]], "keys": [1, FRAMES + 1], "end": FRAMES}
    colors = {group: {"color": color, "metallic": 0, "roughness": 0.6} for group, color in PAINTS.items()}
    colors["link"] = {"color": "#1A1A1A", "metallic": 0, "roughness": 1}
    common.reset_scene()
    # The mesh is gone with its scene, so it is built once more.
    STAGES["linked"]()
    mesh, groups, _points = picture()
    common.export_build(path, mesh, shapes, groups, objects=list(NAMES), clips=clips, paints=dict.fromkeys(shapes, colors))


# --- The checks ---------------------------------------------------------------------------------------------------------


@contextmanager
def folder():
    """Gives a function that saves the open file in a scratch folder with a real video beside it.

    The pictures come from a plain color and not from the scene. What is on them no check can see. Each kind of
    video is made once.
    """
    place, store = Path(tempfile.mkdtemp(prefix="blearn-")), Path(tempfile.mkdtemp(prefix="blearn-"))

    def video(frames, width, rate, container, codec) -> Path:
        file = store / f"{frames}_{width}_{rate}_{container}_{codec}.film"
        if file.exists():
            return file
        scene = bpy.data.scenes.new("Film")
        scene.sequence_editor_create().strips.new_effect("Plain", "COLOR", 1, frame_start=1, length=frames)
        scene.frame_start, scene.frame_end = 1, frames
        render = scene.render
        render.resolution_x, render.resolution_y, render.resolution_percentage, render.fps = width, 32, 100, rate
        render.image_settings.media_type, render.use_file_extension = "VIDEO", False
        render.ffmpeg.format, render.ffmpeg.codec, render.filepath = container, codec, str(file)
        bpy.ops.render.render(animation=True, scene=scene.name)
        bpy.data.scenes.remove(scene)
        return next(store.glob(f"{file.name}*")).rename(file)

    def film(name="attack.mp4", frames=FRAMES, width=960, rate=24, container="MPEG4", codec="H264"):
        for old in place.glob("*.*"):
            old.unlink()
        if name:
            shutil.copy(video(frames, width, rate, container, codec), place / name)
        bpy.ops.wm.save_as_mainfile(filepath=str(place / "work.blend"))

    try:
        yield film
    finally:
        shutil.rmtree(place)
        shutil.rmtree(store)


ROUND, EVEN, SEES, CLIP, LENGTH, FORMAT, FILE = ("The camera goes all", "It has the same speed", "It is whole", "The whole attack", "It takes 4 to 10", "The output is", "The video is in")


def prove_checks(lesson):
    proofs = studio.Proofs(lesson)
    good, bad = proofs.good, proofs.bad
    with folder() as film:

        def answer(**more):
            made = own(**more)
            film()
            return made

        answer()
        good("the exercise as the last hint does it")
        bpy.context.scene.frame_set(12)
        good("with the playhead in the strike")
        bpy.ops.object.select_all(action="DESELECT")
        good("with nothing selected")
        answer(turn=-360)
        good("the other way around")
        answer(first=90)
        good("from another side")
        own(frames=119)
        film(frames=119)
        good("keyframes at 1 and 120, and End 119")
        own(frames=240)
        film(frames=240)
        good("ten seconds")
        own(frames=150)
        bpy.context.scene.render.fps = 30
        film(frames=150, rate=30)
        good("30 fps")
        _empty, camera = answer(tilt=60)
        aim = add_empty()
        aim.name, aim.location = "Aim", (0, 0, 1)
        rule = camera.constraints.new("TRACK_TO")
        rule.target, rule.track_axis, rule.up_axis = aim, "TRACK_NEGATIVE_Z", "UP_Y"
        good("a camera that Track To aims")
        answer(keys=False)
        rig = bpy.data.objects["Rig"]
        for frame, turn in ((1, 0), (121, 360)):
            rig.rotation_euler = (0, 0, math.radians(turn))
            rig.keyframe_insert("rotation_euler", frame=frame)
        make_linear(rig)
        bpy.context.scene.frame_set(1)
        good("the fighter turns in front of the camera")
        answer()
        for name in ("Rig", "Turntable"):
            bpy.data.objects[name].location.x = BESIDE
            for curve in animating.curves_of(bpy.data.objects[name]):
                if curve.data_path == "location" and curve.array_index == 0:
                    for point in curve.keyframe_points:
                        point.co.y = BESIDE
        good("beside the middle, with the empty in its feet")

        answer()
        bpy.context.scene.render.image_settings.media_type = "IMAGE"
        bad("Media Type is Image", FORMAT)
        answer(linear=False)
        bad("without Linear", EVEN)
        answer(end=121)
        bad("End on the last keyframe", EVEN)
        answer(end=110)
        bad("End before the turn is done", ROUND, EVEN, FILE)
        answer(turn=180)
        bad("half a turn", ROUND, EVEN)
        answer(keys=False)
        bad("no keyframes", ROUND, EVEN)
        answer(link=False)
        bad("the camera does not hang on the empty", ROUND, EVEN)
        answer(place=PLACE, tilt=TILT)
        bad("the camera as near as for the brazier", SEES)
        answer(place=(0, -16, 5))
        bad("the camera far away", SEES)
        answer()
        bpy.data.objects["Rig"].location.x = BESIDE
        bad("the fighter is not in the middle", ROUND, EVEN, SEES)
        answer()
        with bpy.data.libraries.load(str(studio.MODELS_OF)) as (_there, here):
            here.objects = ["Crate"]
        crate = here.objects[0]
        bpy.context.scene.collection.objects.link(crate)
        crate.location, crate.scale = (0, 4, 0), (3, 1, 3)
        bad("a crate between the camera and the fighter", SEES)
        answer()
        bpy.data.objects["Sword"].hide_render = True
        bad("a sword that no render shows", SEES)
        answer()
        studio.add_brazier()
        bad("the brazier is still there", SEES)
        answer()
        bpy.data.objects["Rig"].animation_data.action = None
        bad("no clip", CLIP)
        own(frames=24)
        film(frames=24)
        bad("a video of one second", CLIP, LENGTH)
        own()
        film(name=None)
        bad("no video", FILE)
        film(width=480)
        bad("only the small test", FILE)
        film("turntable.mp4")
        bad("only the video of the steps", FILE)
        film(frames=40)
        bad("stopped after 40 pictures", FILE)
        film("attack.mkv", container="MKV")
        output(container="MKV", path="//attack.mkv")
        bad("a Matroska file", FORMAT, FILE)
        without("Rig")
        machine()
        output()
        film("turntable.mp4")
        bad("the turntable of the steps", ROUND, EVEN, SEES, CLIP, silent=("No object", "No armature"))
        starter()
        film(name=None)
        results = common.run_checks(bpy.context, lesson)
        proofs.append(f"the starter alone: {common.summarize(results)[0]} of {len(results)} checks pass")
        if common.summarize(results)[0] > 1:
            common.fail(proofs[-1])
    return proofs


# --- The steps ----------------------------------------------------------------------------------------------------------


def follow(lesson) -> list[str]:
    """Does the steps one after another with Blender's operators, and compares what they show with the scene."""
    steps = {step["id"]: step for step in lesson["steps"]}
    build = json.loads((common.repo_root() / "lessons/assets" / LESSON_ID / "build.json").read_text())
    line, tabs, seen = animating.Following(lesson), panels.Follow(lesson), 0
    scene = bpy.context.scene

    def done(name: str):
        nonlocal seen
        step = steps[name]
        common.assert_objects_selected(step, NAMES, f"step {name}")
        if "timeline" in step:
            line.at(name)
        tabs.seen(name)
        frame = scene.frame_current
        scene.frame_set(1 if frame > FRAMES else frame)
        _mesh, _groups, points = picture()
        far = max(abs(a - b) for a, b in zip([value for point in points for value in point], build["shapes"][step["model"]]))
        scene.frame_set(frame)
        if far > 2e-3:
            wrong = [group for group, faces in _groups.items() if any(abs(points[v][i] - build["shapes"][step["model"]][3 * v + i]) > 2e-3 for f in faces for v in build["faces"][f] for i in range(3))]
            common.fail(f"step {name} shows {step['model']}, and in Blender {wrong} is up to {far:.3f} m away from it")
        seen += 1

    bpy.ops.object.select_all(action="DESELECT")
    # What a new file has. The learner deletes it before the starter comes.
    for name in ("Camera", "Light", "Cube"):
        if name in bpy.data.objects:
            bpy.data.objects.remove(bpy.data.objects[name])
    rig = bpy.data.objects["Rig"]
    for each in [*rig.children_recursive, rig]:
        bpy.data.objects.remove(each)
    for name in ("s1", "s2", "s3"):
        done(name)
    empty = add_empty()
    done("s4")
    done("s5")
    with facts.in_viewport():
        bpy.ops.object.camera_add()
    camera = bpy.context.object
    camera.location, camera.rotation_euler = PLACE, (math.radians(TILT), 0, 0)
    done("s6")
    empty.select_set(True)
    bpy.context.view_layer.objects.active = empty
    with facts.in_viewport():
        bpy.ops.object.parent_set(type="OBJECT")
    done("s7")
    done("s8")
    scene.frame_end = FRAMES
    done("s9")
    facts.click(empty)
    animating.insert_key(1)
    done("s10")
    scene.frame_set(FRAMES + 1)
    empty.rotation_euler.z = math.radians(360)
    animating.insert_key()
    for name in ("s11", "s12", "s13"):
        done(name)
    with animating.over_timeline():
        bpy.ops.action.select_all(action="SELECT")
        bpy.ops.action.interpolation_type(type="LINEAR")
    done("s14")
    render = scene.render
    render.resolution_percentage = 25
    done("s15")
    render.image_settings.media_type = "VIDEO"
    found = [facts.expect("a new video", (render.ffmpeg.format, render.ffmpeg.codec, render.ffmpeg.constant_rate_factor), ("MKV", "H264", "MEDIUM"))]
    done("s16")
    render.ffmpeg.format = "MPEG4"
    done("s17")
    render.filepath = "//test.mp4"
    for name in ("s18", "s19", "s20", "s21"):
        done(name)
    render.resolution_percentage, render.filepath = 50, "//turntable.mp4"
    done("s22")
    scene.eevee.taa_render_samples = 16
    done("s23")
    done("s24")
    if seen != len(steps):
        common.fail(f"{seen} of {len(steps)} steps were done")
    # The camera of the steps must also be right for the rules that look at it.
    from blearn import video_rules

    for rule in (video_rules.turntable_round, video_rules.turntable_even, lambda *what: video_rules.turntable_sees(*what, 0.4)):
        if not rule(bpy.context, "Brazier")[0]:
            common.fail(f"the brazier of the steps: {rule(bpy.context, 'Brazier')}")
    return [*found, line.done(), tabs.done(), f"all {seen} steps lead to their pictures"]


def assert_text(lesson) -> str:
    studio.listed(lesson, "s6", studio.in_list("Location", PLACE), studio.in_list("Rotation", (TILT, 0, 0)))
    last = lesson["hints"][2]
    studio.said(last, "Location X to {:g}, Y to {:g} and Z to {:g}".format(*OWN_PLACE), f"Rotation X to {OWN_TILT}", f"End {FRAMES}", f"frame {FRAMES + 1}")
    return "the steps and the last hint say every number of the camera"


def prove_facts():
    keys = facts.Keys()
    common.reset_scene()
    return [
        facts.expect("Ctrl + F12", keys.on("Screen", "F12", ctrl=True), ["render.render"]),
        facts.expect("F12", keys.on("Screen", "F12"), ["render.render"]),
        facts.expect("Ctrl + F11", keys.on("Screen", "F11", ctrl=True), ["render.play_rendered_anim"]),
        facts.expect("a new file has 64 samples", bpy.context.scene.eevee.taa_render_samples, 64),
    ]


# --- The pictures -------------------------------------------------------------------------------------------------------


def seen_start():
    starter()
    studio.set_world("#404040")
    studio.add_camera((4.6, -5.2, 2.9), studio.aim((4.6, -5.2, 2.9), (0.9, 0, 0.8)), 50)
    return {"size": (960, 540)}


def seen_first():
    without("Rig")
    machine()
    studio.set_world("#404040")  # as in a new file
    return {"size": (960, 540)}


def render_sheet(path: Path) -> int:
    """Six pictures of the video of the exercise in one."""
    import numpy as np

    size, frames = (400, 225), (1, 9, 12, 20, 60, 90)
    scratch = Path(tempfile.mkdtemp(prefix="blearn-"))
    own()
    studio.set_world("#404040")
    scene = bpy.context.scene
    render = scene.render
    render.engine, scene.eevee.taa_render_samples = "BLENDER_EEVEE", 32
    render.resolution_x, render.resolution_y, render.resolution_percentage = *size, 100
    render.image_settings.media_type, render.image_settings.file_format = "IMAGE", "PNG"
    sheet = np.ones((size[1] * 2 + 6, size[0] * 3 + 12, 4), dtype=np.float32)
    sheet[:, :, :3] = 0.05
    for number, frame in enumerate(frames):
        scene.frame_set(frame)
        render.filepath = str(scratch / f"{frame}.png")
        bpy.ops.render.render(write_still=True)
        image = bpy.data.images.load(render.filepath)
        pixels = np.empty(size[0] * size[1] * 4, dtype=np.float32)
        image.pixels.foreach_get(pixels)
        row, column = 1 - number // 3, number % 3
        top, left = row * (size[1] + 6), column * (size[0] + 6)
        sheet[top : top + size[1], left : left + size[0]] = pixels.reshape(size[1], size[0], 4)
    whole = bpy.data.images.new("Sheet", sheet.shape[1], sheet.shape[0])
    whole.pixels.foreach_set(sheet.ravel())
    whole.filepath_raw, whole.file_format = str(path), "WEBP"
    whole.save(quality=84)
    shutil.rmtree(scratch)
    return path.stat().st_size


if __name__ == "__main__":
    studio.write_lesson_files(
        LESSON_ID, starter, export,
        lambda lesson: [assert_text(lesson), *prove_checks(lesson), *follow(lesson), *prove_facts()],
        {"start": seen_start, "first": seen_first}, limits=(80_000, 40_000), near=0.03,
    )
    sheet = common.repo_root() / "lessons/assets" / LESSON_ID / "own.webp"
    if "--no-renders" not in sys.argv:
        print(f"  own.webp: {render_sheet(sheet)} bytes")
