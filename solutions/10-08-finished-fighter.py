"""Finishes the fighter of lesson 10-08 as the plan does, and other fighters too, proves the checks and renders the goal.

Run it with `node scripts/run-blender.mjs solutions/10-08-finished-fighter.py`, then `npm run sync`.
"""

import math
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))

import acting
import arena
import common
import facts
import fighter
import painted_fighter as paint
import rigging
import shipping
import studio
import unwrapping
from brushing import runs_of
from painting import Canvas

LESSON_ID = "10-08-finished-fighter"
painting_lesson, film, hit = (arena.lesson(name) for name in ("10-04-paint-character", "10-06-video", "10-07-the-hit"))
clips = hit.clips_lesson.clips

# --- The fighter --------------------------------------------------------------------------------------------------------

_MAP, _PAINTED = [], {}


def the_map() -> list:
    """The UV map of lesson 10-03, corner by corner. Each fighter that grew in the same steps can wear it."""
    if not _MAP:
        common.reset_scene()
        obj = rigging.add_body()
        unwrapping.body_steps(obj)
        unwrapping.finish(obj)
        _MAP.extend(tuple(corner.uv) for corner in obj.data.uv_layers.active.data)
        parts, brush = paint.parts_of(obj), paint.start(obj, 2048)
        paint.base(brush, parts)
        _PAINTED["flat"] = brush.finish().copy()
        _PAINTED["painted"] = paint.paint(obj, 2048)
        common.reset_scene()
    return _MAP


def wear_map(obj):
    layer = obj.data.uv_layers.new(name="UVMap")
    for corner, place in zip(layer.data, the_map()):
        corner.uv = place


def wear_picture(obj, pixels, name="Fighter paint"):
    """One material with the picture, as lesson 10-04 leaves it."""
    image = bpy.data.images.new(name, len(pixels), len(pixels))
    painting_lesson.put(image, pixels)
    if bpy.context.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    facts.click(obj)
    painting_lesson.one_material(obj, image)
    return image


def half(pixels):
    """A picture of 1024 pixels a side. It saves faster, and the checks see no difference."""
    return pixels[::2, ::2]


def ready(plan=fighter.FIGHTER, stance=rigging.STANCE, blow=acting.BLOW, blown=None, mark=hit.HIT_FRAME, colors=lambda pixels: pixels):
    """A finished fighter in fighter.blend, before the export. It plays its attack."""
    the_map()
    common.reset_scene()
    rig = rigging.complete(plan=plan)
    body = bpy.data.objects["Fighter"]
    wear_map(body)
    wear_picture(body, colors(half(_PAINTED["painted"])))
    armed(rig, stance, blow, blown, mark)


def armed(rig, stance=rigging.STANCE, blow=acting.BLOW, blown=None, mark=hit.HIT_FRAME, weapon="Sword", up=hit.UP_THE_BLADE):
    """The clips, the hit point and its marker."""
    clips(rig, stance, blow, blown or acting.stagger(stance))
    hit.add_point(weapon, up)
    hit.add_marker("Attack", mark)
    play(rig, "Attack")


def play(rig, name: str):
    rig.animation_data.action = bpy.data.actions[name]
    bpy.context.scene.frame_set(1)
    bpy.context.view_layer.update()


def brute():
    """The broad fighter in blue and gray, with a blow from above and a clip Heavy too."""
    ready(fighter.BRUTE, rigging.LUNGE, acting.HEAVY_BLOW, mark=hit.HEAVY_FRAME, colors=painting_lesson.blue_one)
    rig = bpy.data.objects["Rig"]
    acting.attack(rig, hit.OWN_BLOW, name="Heavy")
    play(rig, "Attack")


def lent():
    """The painted body of lesson 10-04 on the rig of the broad fighter, bound with automatic weights."""
    brute()
    rig, own = bpy.data.objects["Rig"], bpy.data.objects["Fighter"]
    own.name = "Own"
    bpy.data.objects.remove(own)
    bpy.data.images.remove(bpy.data.images["Fighter paint"])
    body = rigging.add_body()
    wear_map(body)
    wear_picture(body, half(_PAINTED["painted"]))
    rig.data.pose_position = "REST"
    rigging.bind(body, rig)
    rigging.clean_weights(body, rig)
    rig.data.pose_position = "POSE"
    play(rig, "Attack")


def hands_as_objects():
    """The broad fighter whose hands are two things of their own, which hang on the bones."""
    brute()
    rig, body = bpy.data.objects["Rig"], bpy.data.objects["Fighter"]
    rig.data.pose_position = "REST"
    wrist = rig.data.bones["Hand.L"].head_local.x
    for side, sign in (("L", 1), ("R", -1)):
        hand = body.copy()
        hand.data, hand.name = body.data.copy(), f"Glove.{side}"
        bpy.context.scene.collection.objects.link(hand)
        hand.modifiers.clear()
        hand.vertex_groups.clear()
        without(hand, lambda at, sign=sign: at.x * sign < wrist)
        hand.parent = None
        bpy.context.view_layer.update()
        rigging.hang(hand, rig, f"Hand.{side}")
    without(body, lambda at: abs(at.x) > wrist)
    rig.data.pose_position = "POSE"
    play(rig, "Attack")


def without(obj, test):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.delete(bm, geom=[face for face in bm.faces if test(face.calc_center_median())], context="FACES")
    bm.to_mesh(obj.data)
    bm.free()


def small(by=0.5):
    """A goblin half as tall as the others. All scales are applied."""
    ready(colors=lambda pixels: pixels[:, :, [1, 0, 2]])
    rig, size = bpy.data.objects["Rig"], Matrix.Scale(by, 4)
    for name in ("Fighter", "Sword", "Shield"):
        bpy.data.objects[name].data.transform(size)
    rig.data.transform(size)
    for name in ("Sword", "Shield", hit.POINT):
        thing = bpy.data.objects[name]
        thing.location *= by
        thing.matrix_parent_inverse.translation *= by
    for action in bpy.data.actions:
        for bag in action.layers[0].strips[0].channelbags:
            for curve in bag.fcurves:
                if curve.data_path.endswith(".location"):
                    for point in curve.keyframe_points:
                        for handle in (point.co, point.handle_left, point.handle_right):
                            handle.y *= by
    bpy.context.view_layer.update()


# Bodies from separate parts: a box for each bone, and each box follows its bone alone.


def _boxed(plan, wide: dict, color_of, extra=(), stance=rigging.STANCE, blow=acting.BLOW, mark=hit.HIT_FRAME, hammer=None):
    common.reset_scene()
    rig = rigging.complete(plan=plan)
    old = bpy.data.objects["Fighter"]
    old.name = "Old"
    bpy.data.objects.remove(old)
    ends = rigging.skeleton(plan)
    points, faces, bones = [], [], []

    def add(bone, corners, sides):
        faces.extend(tuple(len(points) + corner for corner in side) for side in sides)
        bones.extend([bone] * len(sides))
        points.extend(corners)

    for bone, (start, end) in ends.items():
        thick = wide.get(bone.removesuffix(".L").removesuffix(".R"))
        if not thick:
            continue
        across, deep, *longer = thick
        way = end - start
        long = way.length + sum(longer)
        corners, sides = rigging._box((-across / 2, -deep / 2, -sum(longer) / 2), (across / 2, deep / 2, long - sum(longer) / 2))
        if bone.startswith("Foot"):
            # A sole is level, whatever the bone does.
            x = start.x
            corners, sides = rigging._box((x - across / 2, end.y - 0.02, 0), (x + across / 2, start.y + 0.09, start.z + 0.02))
            add(bone, corners, sides)
            continue
        turn = way.to_track_quat("Z", "Y").to_matrix()
        if turn.determinant() < 0:
            turn = -turn
        add(bone, [tuple(start + turn @ Vector(corner)) for corner in corners], sides)
    for bone, low, high in extra:
        middle = (ends[bone][0] + ends[bone][1]) / 2
        corners, sides = rigging._box(low, high)
        add(bone, [tuple(middle + Vector(corner)) for corner in corners], sides)
    mesh = bpy.data.meshes.new("Fighter")
    mesh.from_pydata(points, [], faces)
    body = bpy.data.objects.new("Fighter", mesh)
    bpy.context.scene.collection.objects.link(body)
    for bone in dict.fromkeys(bones):
        own = {corner for face, name in zip(faces, bones) if name == bone for corner in face}
        body.vertex_groups.new(name=bone).add(sorted(own), 1, "REPLACE")
    body.parent = rig
    body.modifiers.new("Armature", "ARMATURE").object = rig
    facts.click(body)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.uv.smart_project(island_margin=0.01)
    bpy.ops.object.mode_set(mode="OBJECT")
    canvas = Canvas(body, 1024, "#808080")
    for bone in dict.fromkeys(bones):
        for order, number in enumerate([number for number, name in enumerate(bones) if name == bone]):
            face = faces[number]
            low, high = (pick(points[corner][2] for corner in face) for pick in (min, max))
            base, dark, light = color_of(bone, order)
            canvas.paint(base, [number])
            canvas.paint(dark, [number], lambda x, y, z, low=low, high=high: (low + 0.35 * (high - low) - z) / max(0.2 * (high - low), 0.004))
            canvas.paint(light, [number], lambda x, y, z, low=low, high=high: (z - high + 0.25 * (high - low)) / max(0.15 * (high - low), 0.004))
    mesh.materials.append(bpy.data.materials.new("Fighter"))
    mesh.materials[0].node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.7
    wear_picture(body, canvas.pixels)
    weapon, up = "Sword", hit.UP_THE_BLADE
    if hammer:
        weapon, up = "Hammer", 0.66
        points, faces = [], []
        for low, high in hammer:
            corners, sides = rigging._box(low, high)
            faces += [tuple(len(points) + corner for corner in side) for side in sides]
            points += corners
        sword = bpy.data.objects["Sword"]
        sword.data, sword.name = rigging.add_prop("Iron", points, faces, "#6E737C", 0.0).data, "Hammer"
        bpy.data.objects.remove(bpy.data.objects["Iron"])
    armed(rig, stance, blow, None, mark, weapon, up)


ROBOT = {
    "Hips": (0.34, 0.24), "Spine": (0.2, 0.18), "Chest": (0.5, 0.32), "Neck": (0.09, 0.09), "Head": (0.3, 0.28), "Upper Arm": (0.14, 0.14), "Lower Arm": (0.18, 0.18), "Hand": (0.13, 0.13),
    "Upper Leg": (0.15, 0.16), "Lower Leg": (0.19, 0.2), "Foot": (0.2, 0.2),
}
SKELETON = {
    "Hips": (0.22, 0.1), "Spine": (0.05, 0.05), "Neck": (0.045, 0.045), "Chest": (0.05, 0.05), "Head": (0.17, 0.19), "Shoulder": (0.035, 0.035), "Upper Arm": (0.045, 0.045), "Lower Arm": (0.04, 0.04),
    "Hand": (0.06, 0.035), "Upper Leg": (0.055, 0.055), "Lower Leg": (0.05, 0.05), "Foot": (0.075, 0.2),
}
HAMMER = (((-0.022, -0.022, -0.12), (0.022, 0.022, 0.6)), ((-0.17, -0.08, 0.58), (0.17, 0.08, 0.76)))


def robot():
    """A robot from boxes that touch nowhere, in steel and yellow."""

    def color(bone, number):
        yellow = bone.startswith(("Chest", "Lower Arm", "Lower Leg", "Head"))
        return ("#D9A21B", "#8A5F10", "#F6D060") if yellow else ("#5F6A75", "#343B43", "#97A4B1")

    eyes = [("Head", (side * 0.07 - 0.03, -0.16, 0.0), (side * 0.07 + 0.03, -0.13, 0.05)) for side in (-1, 1)]
    _boxed(fighter.BRUTE, ROBOT, color, eyes, rigging.LUNGE, hit.OWN_BLOW)


def bones_with_hammer():
    """A skeleton of thin bones with ribs and a jaw. Its weapon is a hammer named Hammer, and it strikes from above."""

    def color(bone, number):
        if bone == "Head" and 6 <= number < 18:
            return ("#1B1D22", "#101114", "#3A3E48")
        return ("#C9BC9A", "#7E7258", "#F1E8CF")

    ribs = [("Chest", (-0.17 + 0.012 * row, -0.1, -0.12 + 0.065 * row), (0.17 - 0.012 * row, 0.07, -0.09 + 0.065 * row)) for row in range(4)]
    eyes = [("Head", (side * 0.045 - 0.026, -0.112, 0.0), (side * 0.045 + 0.026, -0.08, 0.05)) for side in (-1, 1)]
    jaw = [("Head", (-0.06, -0.1, -0.14), (0.06, 0.03, -0.1)), ("Hips", (-0.15, -0.06, -0.13), (0.15, 0.06, 0.03))]
    _boxed(fighter.FIGHTER, SKELETON, color, [*eyes, *jaw, *ribs], rigging.LUNGE, acting.HEAVY_BLOW, hit.HEAVY_FRAME, HAMMER)


# --- The place, the picture and the video -------------------------------------------------------------------------------

ASSETS = common.repo_root() / "lessons" / "assets" / LESSON_ID
ARENA = ASSETS / "arena.blend"
OLD_ARENA = ARENA.read_bytes() if ARENA.exists() else None
FLOOR = 0.2
TURN, STRONGEST = -70, 12
CAMERA, CAMERA_TURN, LENS = (-0.3, -6, 1.15), (89.5, 0, -1), 56
KEY, KEY_TURN, KEY_POWER, KEY_COLOR = (-3.4, -2, 3.2), (64, 0, -60), 260, "#FFEBD6"
RIM_TURN, RIM, RIM_COLOR = (60, 0, 160), 7, "#FFB070"
SKY, SKY_STRENGTH = "#8FB2DA", 0.6
ROUND_PLACE, ROUND_TILT, ROUND_LENS = (0, -4.8, 1.9), 79, 28


def write_arena():
    """The arena of lesson 9-08 for those who have none: its ruins, its ground and its stone, with the palette inside."""
    arena.plan("rubble")
    bpy.data.objects.remove(bpy.data.objects["Figure"])
    for image in bpy.data.images:
        if image.source == "FILE" and not image.packed_file:
            image.pack()
    studio.color_solid_view()
    held = bpy.data.collections[arena.RUINS]
    bpy.data.libraries.write(str(ARENA), {held, bpy.data.objects["Ground"], bpy.data.objects["Stone"]}, compress=True)
    common.keep_if_same(ARENA, OLD_ARENA)


def append_arena():
    """File > Append: the collection Ruins, and then the object Ground."""
    file = f"{ARENA}/"
    bpy.ops.wm.append(directory=f"{file}Collection/", filename=arena.RUINS)
    bpy.ops.wm.append(directory=f"{file}Object/", filename="Ground")
    bpy.data.objects["Rig"].location.z = FLOOR


def light():
    studio.set_world(SKY, SKY_STRENGTH)
    studio.add_light("Key", KEY, KEY_TURN, KEY_POWER, 1, KEY_COLOR)
    studio.add_light("Rim", (0, 0, 5), RIM_TURN, RIM, 0.0, RIM_COLOR, "SUN")
    bpy.context.scene.view_settings.look = arena.LOOK


def portrait():
    """The camera and the pose of step 16."""
    bpy.data.objects["Rig"].rotation_euler.z = math.radians(TURN)
    bpy.context.scene.frame_set(STRONGEST)
    studio.add_camera(CAMERA, CAMERA_TURN, LENS)


def turntable(place=ROUND_PLACE, tilt=ROUND_TILT, lens=ROUND_LENS, **more):
    empty, camera = film.machine(place, tilt, **more)
    camera.data.lens = lens
    film.output(path="//fighter.mp4")
    render = bpy.context.scene.render
    render.resolution_x, render.resolution_y = 1920, 1080
    return empty, camera


# --- The proofs ---------------------------------------------------------------------------------------------------------


def starter():
    """A body in flat colors with its map and without bones, and beside it the rig with its clips, still in the rest position."""
    the_map()
    common.reset_scene()
    rig = rigging.complete(bound=False)
    wear_map(bpy.data.objects["Fighter"])
    clips(rig)
    made = acting.kit()
    rig.data.pose_position = "REST"
    bpy.context.view_layer.update()
    return made


def by_the_plan():
    """The starter with stages s6 to s11 of the plan done, as the button Load starter file gives it."""
    facts.load_starter({"id": LESSON_ID, "starter": "starter.blend"})
    for name in ("Camera", "Light"):
        bpy.data.objects.remove(bpy.data.objects[name])
    body, rig = bpy.data.objects["Fighter"], bpy.data.objects["Rig"]
    before = common.uvs_of(body.data)
    wear_picture(body, half(_PAINTED["painted"]))
    rigging.bind(body, rig)
    if common.uvs_of(body.data) != before:
        common.fail("binding changes the UV map, and step s8 says that it stays")
    for bone, box in rigging.BOOTS.items():
        rigging.paint(body, bone, *box)
    rigging.paint(body, rigging.HEAD, *rigging.FACE)
    rigging.clean_weights(body, rig)
    rig.data.pose_position = "POSE"
    hit.add_point()
    hit.add_marker("Attack", hit.HIT_FRAME)
    play(rig, "Attack")


def prove_checks(lesson) -> list:
    proofs = studio.Proofs(lesson)
    good, bad = proofs.good, proofs.bad
    exists, clean, on_map, saved, shades, bound, acts, hits, shipped, place, still, round_ = (check["label"] for check in lesson["checks"])
    with film.folder() as make_video:

        def answer(build=ready, before=None, after=None, video="fighter.mp4", picture=(1920, 1080), save=True, only=None, settings=hit.SHIPPED, show=True, **more):
            """All stages of the plan in their order. `before` changes the fighter before the export, and `after` the show file."""
            build()
            if before:
                before()
            bpy.context.view_layer.update()
            make_video(video)
            here = Path(bpy.data.filepath).parent
            image = bpy.data.images.get("Fighter paint")
            if image and save:
                image.filepath_raw, image.file_format = str(here / "Fighter paint.png"), "PNG"
                image.save()
            if settings:
                for obj in bpy.context.scene.objects:
                    obj.select_set(only is None or obj.name in only)
                bpy.ops.export_scene.fbx(filepath=str(here / "fighter.fbx"), use_selection=only is not None, **settings)
            if show:
                append_arena()
                bpy.data.objects["Rig"].rotation_euler.z = math.radians(TURN)
                turntable(**more)
            if after:
                after()
            if picture:
                shot = bpy.data.images.new("shot", *picture)
                bpy.context.scene.render.image_settings.media_type = "IMAGE"
                shot.save_render(str(here / "portrait.png"))
                bpy.data.images.remove(shot)
                bpy.context.scene.render.image_settings.media_type = "VIDEO"
            bpy.ops.wm.save_as_mainfile(filepath=str(here / "work.blend"))

        body = lambda: bpy.data.objects["Fighter"]
        rig = lambda: bpy.data.objects["Rig"]

        # Right results.
        answer(by_the_plan)
        good("the starter, with the plan done as it says")
        answer()
        good("the fighter of the course")
        bpy.context.scene.frame_set(STRONGEST)
        good("at the frame of the picture")
        facts.click(body())
        bpy.ops.object.mode_set(mode="EDIT")
        good("in Edit Mode of the body")
        for build in (brute, small, robot, bones_with_hammer):
            near = {"place": (0, -3, 1.2), "tilt": 80} if build is small else {}
            answer(build, **near)
            good(f"{build.__name__}: {build.__doc__.split('.')[0].lower()}")
        answer(hands_as_objects)
        good("hands that are objects of their own, so that the bones for them stick out of the body")
        answer(lambda: small(0.3), place=(0, -2.2, 0.9), tilt=80, lens=35)
        good("a goblin that is 60 cm tall, with a short reach")
        answer(after=lambda: facts.click(rig()), video="reel.mp4", picture=(1080, 1350))
        good("an upright picture, and another name for the video")
        answer(after=lambda: rename_place())
        good("an arena whose ground and collection have other names")
        answer(after=ring_of_stones)
        good("a ring of standing stones on a flat floor in place of the arena")
        answer(after=lambda: play(rig(), "Attack"), before=lambda: twins(body()))
        good("a map on which the right glove lies on the left one")

        # In fighter.blend, before the arena.
        answer(show=False, video=None, picture=None)
        bad("fighter.blend before the arena comes in", place, still, round_)
        starter()
        wrong = [result["label"] for result in common.run_checks(bpy.context, lesson) if not result["ok"]]
        proofs.append(f"the starter alone fails {len(wrong)} of 12 checks, and passes: {', '.join(check['label'] for check in lesson['checks'] if check['label'] not in wrong)}")
        if len(wrong) < 8:
            common.fail(proofs[-1])

        # Wrong results.
        answer(before=lambda: painting_lesson.put(bpy.data.images["Fighter paint"], half(_PAINTED["flat"])))
        bad("only the flat colors", shades)
        answer(before=lambda: half_painted())
        bad("legs that were never shaded", shades)
        answer(save=False)
        bad("the picture is only inside the .blend", saved)
        answer(before=second_material)
        bad("a second material on the boots", saved)
        answer(before=shrink_map)
        # The body then shows a small corner of the picture, so its shades are not where they were painted.
        bad("a map in one corner of the square", on_map, shades)
        answer(before=lambda: pile_up(body()))
        bad("two pieces of the map on each other", on_map)
        answer(before=lambda: loosen(body(), 1.55))
        bad("a new head without weights", bound, shipped)
        answer(before=lambda: [group for group in body().vertex_groups if body().vertex_groups.remove(group)])
        bad("no weights at all", bound, shipped)
        answer(lent)
        bad("the painted body of lesson 10-04 on the rig of the broad fighter", bound)
        answer(before=lambda: setattr(bpy.data.actions["Hit"], "name", "Ouch"))
        bad("no clip named Hit", acts, shipped)
        answer(before=lambda: bpy.data.actions.remove(bpy.data.actions["Walk"]))
        bad("appended with one clip missing", acts, shipped)
        answer(before=lambda: bpy.data.objects.remove(bpy.data.objects[hit.POINT]))
        bad("no hit point", hits, shipped)
        answer(before=lambda: setattr(bpy.context.scene.timeline_markers["Attack"], "frame", 24))
        bad("the marker long after the blow", shipped)
        answer(settings=None)
        bad("no export", shipped)
        answer(settings=shipping.RIGGED)
        bad("Empty off in the export", shipped)
        answer(after=lambda: export_again())
        bad("exported from the show file, with the turn of the camera", shipped)
        answer(before=lambda: setattr(body().modifiers["Armature"], "object", None), after=lambda: setattr(body().modifiers["Armature"], "object", rig()))
        bad("exported before the body was bound", shipped)
        answer(after=lambda: other_map(body()))
        bad("a new map after the export", shipped)
        answer(after=lambda: longer(body()))
        bad("the body changed after the export", shipped)
        answer(after=lambda: setattr(rig(), "location", (0, 0, 0.35)))
        bad("it hangs in the air", place)
        answer(after=lambda: setattr(rig(), "location", (0, 0, 0)))
        bad("it stands 20 cm deep in the slabs", place)
        answer(after=lambda: remove_walls())
        bad("an open field in place of an arena", place)
        answer(picture=None)
        bad("only the paint as a .png", still)
        answer(picture=(480, 270))
        bad("a small picture", still)
        answer(place=(0, -7.5, 2.8), tilt=76, lens=45)
        bad("the camera goes through the walls", round_)
        answer(after=lambda: play(rig(), "Idle"))
        bad("the idle in the video", round_)
        answer(video=None)
        bad("no video", round_)
        answer(linear=False)
        bad("a turntable without Linear", round_)
        answer(before=lambda: setattr(body(), "name", "Body"))
        bad("another name", exists, clean, on_map, saved, shades, bound, shipped, place, round_)
        answer(before=lambda: dense(body()))
        bad("a Subdivision Surface with 5,000 faces", clean)
        answer(before=lambda: inside_out(body()))
        bad("faces that look inward", clean)
    return list(proofs)


def rename_place():
    bpy.data.collections[arena.RUINS].name = "Old temple"
    bpy.data.objects["Ground"].name = "Sand"


def remove_walls():
    """The ground is flat, and nothing stands on it but slabs."""
    for obj in list(bpy.data.collections[arena.RUINS].all_objects):
        if not obj.name.startswith("Floor"):
            bpy.data.objects.remove(obj)
    for vert in bpy.data.objects["Ground"].data.vertices:
        vert.co.z = min(vert.co.z, 0)


def ring_of_stones():
    """No arena of the course at all: a disc and twelve blocks around it."""
    for obj in [*bpy.data.collections[arena.RUINS].all_objects, bpy.data.objects["Ground"]]:
        bpy.data.objects.remove(obj)
    bpy.ops.mesh.primitive_cylinder_add(vertices=40, radius=8, depth=0.4, location=(0, 0, 0))
    for number in range(12):
        angle = math.tau * number / 12
        bpy.ops.mesh.primitive_cube_add(size=1, location=(6.5 * math.cos(angle), 6.5 * math.sin(angle), 1.5), rotation=(0, 0, angle))
        bpy.context.object.scale = (0.7, 1.9, 3)


def half_painted():
    """The paint of the body above the belt, and flat colors below it."""
    obj = bpy.data.objects["Fighter"]
    low = [face.index for face in obj.data.polygons if face.center.z < 0.95]
    canvas = Canvas(obj, 1024, "#000000")
    pixels = half(_PAINTED["painted"]).copy()
    under = np.isin(canvas.face, low)
    pixels[under] = half(_PAINTED["flat"])[under]
    painting_lesson.put(bpy.data.images["Fighter paint"], pixels)


def second_material():
    obj = bpy.data.objects["Fighter"]
    obj.data.materials.append(bpy.data.materials.new("Leather"))
    for face in obj.data.polygons:
        face.material_index = int(face.center.z < 0.15)


def shrink_map():
    for corner in bpy.data.objects["Fighter"].data.uv_layers.active.data:
        corner.uv = corner.uv * 0.3


def pile_up(obj):
    """The front of the shirt lies on its back."""
    uvs = obj.data.uv_layers.active.data
    front = [face for face in obj.data.polygons if face.center.z > 1.0 and face.center.z < 1.4 and face.normal.y < -0.5 and abs(face.center.x) < 0.2]
    back = [face for face in obj.data.polygons if face.center.z > 1.0 and face.center.z < 1.4 and face.normal.y > 0.5 and abs(face.center.x) < 0.2]
    for one, other in zip(front, back):
        for corner, there in zip(one.loop_indices, other.loop_indices):
            uvs[corner].uv = uvs[there].uv


def twins(obj):
    """The right glove takes the place of the left one, as lesson 10-03 allows it."""
    gloves = arena.lesson("10-03-unwrap-character")
    for loop, place in list(gloves.twins(obj, gloves.glove_faces(obj, -1))):
        loop.uv = place


def loosen(obj, above: float):
    points = [vert.index for vert in obj.data.vertices if vert.co.z > above]
    for group in obj.vertex_groups:
        group.remove(points)


def export_again():
    here = Path(bpy.data.filepath).parent
    bpy.ops.export_scene.fbx(filepath=str(here / "fighter.fbx"), **hit.SHIPPED)


def longer(obj):
    for vert in obj.data.vertices:
        if vert.co.z > 1.75:
            vert.co.z += 0.12


def other_map(obj):
    """The same pieces on the other side of the square. The paint would have to move along."""
    for corner in obj.data.uv_layers.active.data:
        corner.uv.x = 1 - corner.uv.x


def dense(obj):
    more = obj.modifiers.new("Subdivision", "SUBSURF")
    more.levels = more.render_levels = 2


def inside_out(obj):
    facts.click(obj)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.flip_normals()
    bpy.ops.object.mode_set(mode="OBJECT")


# --- What the page draws ------------------------------------------------------------------------------------------------


def rest():
    rigging.complete()
    hit.add_ball(0, hit.FEET)


GUARD = rigging.STANCE
POINTED = {"size": hit.SIZE, "up": hit.UP_THE_BLADE}
STAGES = {"flat": rest, "guard": hit.still(GUARD, size=0, at=hit.FEET), "point": hit.still(GUARD, **POINTED), "blow": hit.still(hit.STRIKE, size=0, at=hit.FEET)}


def wait():
    rest()
    acting.idle(bpy.data.objects["Rig"])
    bpy.context.scene.frame_set(1)


CLIPS = {"wait": ("guard", wait, 1, 49, 48), "strike": ("guard", hit.swing(size=0, at=hit.FEET), 1, 33, None)}
LOOK = {"metallic": 0, "roughness": 0.8}


def export(path):
    """The rig as in the lessons before, and on its body the two pictures of the plan: flat colors, and light and dark."""
    the_map()
    images, flat = {}, None
    images["paint01"], flat = runs_of(_PAINTED["flat"], 512)
    images["paint02"], _small = runs_of(_PAINTED["painted"], 512, ("paint01", flat))
    write = common.export_build

    def painted(path, mesh, shapes, groups, paints=None, **more):
        body = bpy.data.objects["Fighter"].data
        parts = list(rigging.color_groups(bpy.data.objects["Fighter"])[0])
        places = [list(_MAP[face.loop_start : face.loop_start + face.loop_total]) for face in body.polygons]
        for shape in ("base", "painted"):
            shapes[shape] = shapes["flat"]
        colors = paints["flat"]
        for shape in shapes:
            image = {"flat": None, "base": "paint01"}.get(shape, "paint02")
            paints[shape] = colors | ({part: {"image": image, "uv": "map", **LOOK} for part in parts} if image else {})
        nowhere = [[(0.0, 0.0)] * len(face.vertices) for face in mesh.polygons[len(places) :]]
        write(path, mesh, shapes, groups, paints=paints, images=images, uvs={"map": in_order(body, places) + nowhere}, **more)

    common.export_build = painted
    try:
        handles = rigging.HANDLES
        rigging.export_rig(
            path, STAGES, [*rigging.PARENTS, *handles], loose=(rigging.HIPS, *rigging.LOOSE, *handles),
            props={"sword": "Sword", "shield": "Shield", "ball": "Ball"}, clips=CLIPS, true_to=0.06,
        )
    finally:
        common.export_build = write


def in_order(mesh, places: list) -> list:
    """The places of the map as `common.uvs_of` gives them."""
    layer = mesh.uv_layers.new(name="UVMap")
    for corner, place in zip(layer.data, (place for face in places for place in face)):
        corner.uv = place
    return common.uvs_of(mesh)


# --- The pictures -------------------------------------------------------------------------------------------------------


def on_stage():
    """The painted fighter on the slabs of the arena. Its paint has all of its 2048 pixels here."""
    the_map()
    common.reset_scene()
    rig = rigging.complete()
    body = bpy.data.objects["Fighter"]
    wear_map(body)
    wear_picture(body, _PAINTED["painted"])
    clips(rig)
    play(rig, "Attack")
    append_arena()
    return rig


PLAIN = {"size": (960, 540), "engine": "CYCLES", "samples": 48}


def seen_place():
    play(on_stage(), "Idle")
    studio.set_world("#E0E0E0", 1.6)
    studio.add_camera((3.4, -6.2, 3.3), studio.aim((3.4, -6.2, 3.3), (0, 0.3, 0.9)), 42)
    return PLAIN


def seen_camera():
    on_stage()
    portrait()
    studio.set_world("#E0E0E0", 1.6)
    return PLAIN


def goal():
    on_stage()
    portrait()
    light()
    return {"size": (1280, 720), "engine": "CYCLES", "samples": 128}


def seen_own():
    """The skeleton at night, in the middle of its blow from above."""
    bones_with_hammer()
    bpy.data.objects.remove(bpy.data.objects["Shield"])
    append_arena()
    bpy.data.objects["Rig"].rotation_euler.z = math.radians(20)
    bpy.context.scene.frame_set(9)
    studio.add_camera((0, -6, 1.1), studio.aim((0, -6, 1.1), (0, 0, 1.3)), 50)
    studio.set_world("#2C4470", 0.7)
    studio.add_light("Key", (-3, -2.4, 3), (65, 0, -54), 420, 1, "#BBD3FF")
    studio.add_light("Rim", (0, 0, 5), RIM_TURN, 3.5, 0.0, "#8FC2FF", "SUN")
    bpy.context.scene.view_settings.look = arena.LOOK
    return {"size": (960, 540), "engine": "CYCLES", "samples": 96}


def render_sheet(path: Path) -> int:
    """Six pictures of the turntable in one."""
    on_stage()
    light()
    turntable()
    scene, (wide, high), gap = bpy.context.scene, (400, 225), 6
    sheet = np.full((high * 2 + gap, wide * 3 + gap * 2, 4), 0.05, dtype=np.float32)
    sheet[:, :, 3] = 1
    with scratch_folder() as scratch:
        for number, frame in enumerate((1, 12, 41, 61, 81, 101)):
            scene.frame_set(frame)
            scene.render.image_settings.media_type = "IMAGE"
            scene.render.resolution_percentage = 100
            scene.render.resolution_x, scene.render.resolution_y = wide, high
            scene.render.image_settings.file_format = "PNG"
            scene.render.engine, scene.cycles.samples = "CYCLES", 32
            scene.render.filepath = str(scratch / f"{frame}.png")
            bpy.ops.render.render(write_still=True)
            image = bpy.data.images.load(scene.render.filepath)
            pixels = np.empty(wide * high * 4, dtype=np.float32)
            image.pixels.foreach_get(pixels)
            top, left = (1 - number // 3) * (high + gap), number % 3 * (wide + gap)
            sheet[top : top + high, left : left + wide] = pixels.reshape(high, wide, 4)
    whole = bpy.data.images.new("Sheet", sheet.shape[1], sheet.shape[0])
    whole.pixels.foreach_set(sheet.ravel())
    whole.filepath_raw, whole.file_format = str(path), "WEBP"
    whole.save(quality=80)
    return path.stat().st_size


@contextmanager
def scratch_folder():
    with tempfile.TemporaryDirectory(prefix="blearn-") as folder:
        yield Path(folder)


# --- The text -----------------------------------------------------------------------------------------------------------


def prove_text(lesson) -> list:
    """The numbers that the plan tells the learner to type are the ones that made the pictures."""
    steps = {step["id"]: step["text"] for step in lesson["steps"]}
    show = lambda number: f"{number:g}"
    studio.said(steps["s15"], show(FLOOR))
    studio.said(steps["s16"], str(STRONGEST), str(TURN), *map(show, (*CAMERA, *CAMERA_TURN, LENS)))
    studio.said(steps["s17"], SKY[1:], str(SKY_STRENGTH), *map(show, (*KEY, *KEY_TURN, KEY_POWER)), KEY_COLOR[1:], ", ".join(map(str, RIM_TURN)), str(RIM), RIM_COLOR[1:])
    studio.said(steps["s19"], *map(show, (*ROUND_PLACE, ROUND_TILT, ROUND_LENS)), "360", "121", "120")
    if arena.LOOK != "AgX - Medium High Contrast":
        common.fail(f"step s18 names another look than {arena.LOOK}")
    # What step s1 says about Append: the rig brings only the clip it plays.
    ready()
    play(bpy.data.objects["Rig"], "Idle")
    with scratch_folder() as folder:
        file = folder / "fighter.blend"
        bpy.ops.wm.save_as_mainfile(filepath=str(file))
        common.reset_scene()
        bpy.ops.wm.append(directory=f"{file}/Object/", filename="Fighter")
    came = sorted(action.name for action in bpy.data.actions)
    facts.expect("the clips that come with File > Append", came, ["Idle"])
    return ["the numbers of steps s15 to s19 are the ones of the pictures", f"File > Append of the fighter brings the clips {came}"]


def main():
    made = common.repo_root() / "lessons" / "assets" / LESSON_ID

    def write(path):
        write_arena()
        export(path)

    renders = {"final": goal, "place": seen_place, "camera": seen_camera, "own": seen_own}
    # The pictures need arena.blend, which is written with build.json.
    studio.write_lesson_files(LESSON_ID, starter, write, lambda lesson: [*prove_text(lesson), *prove_checks(lesson)], renders, limits=(1_500_000, 60_000), near=0.05)
    if "--no-renders" not in sys.argv:
        size = render_sheet(made / "turn.webp")
        if size > 60_000:
            common.fail(f"turn.webp is {size} bytes, the limit is 60000")
        print(f"  turn.webp: {size} bytes")
    print(f"  arena.blend: {ARENA.stat().st_size} bytes")


if __name__ == "__main__":
    main()
