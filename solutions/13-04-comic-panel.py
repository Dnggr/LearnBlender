"""Makes the comic panel of 13-04 as its steps do, a second one for the exercise, proves the checks and renders the pictures.

Run it with `node scripts/run-blender.mjs solutions/13-04-comic-panel.py`, then `npm run sync`. With `--no-renders` the
pictures stay as they are.
"""

import importlib
import math
import random
import sys
import time
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))

import acting
import common
import facts
import panels
import pencil
import rigging
import studio

line_art = importlib.import_module("13-03-line-art")

LESSON_ID = "13-04-comic-panel"
HERO = ("Fighter", "Sword", "Shield")
BLOW, STRUCK = 12, 4  # the frames of the two moments
TURN = -60
CAMERA, LENS = (0, -6, 1), 45
YELLOW, RAY, WHITE, INK, LETTER = "#EFB64A", "#FFF3C4", "#FFFFFF", "#24140E", "#FAF5E6"
THIN, THICK = 0.01, 0.02
RAYS = 18
WORD = {"text": "KLANG!", "at": (0.4, -0.8, 1.45), "tilt": -10, "scale": 0.42}
WIDE, TALL = (1920, 1080), (1080, 1350)


def starter() -> list:
    """The fighter of level 7 with four clips. It has no camera: the place of the camera is part of the project."""
    common.reset_scene()
    rig = rigging.complete()
    acting.idle(rig)
    acting.walk(rig)
    acting.attack(rig)
    acting.attack(rig, acting.stagger(), name="Hit")
    play(rig, "Idle", 1)
    made = acting.kit()
    studio.color_solid_view()
    return made


def play(rig, clip: str, frame: int):
    rig.animation_data.action = bpy.data.actions[clip]
    bpy.context.scene.frame_set(frame)
    bpy.context.view_layer.update()


def load():
    facts.load_starter({"id": LESSON_ID, "starter": "starter.blend"})
    for obj in [obj for obj in bpy.data.objects if obj.type in {"CAMERA", "LIGHT"}]:
        bpy.data.objects.remove(obj)
    bpy.context.view_layer.update()


def moment(clip="Attack", frame=BLOW, turn=TURN):
    rig = bpy.data.objects["Rig"]
    play(rig, clip, frame)
    rig.rotation_euler.z = math.radians(turn)
    bpy.context.view_layer.update()


def camera(at=CAMERA, lens=LENS):
    made = bpy.context.scene.camera or studio.add_camera(at, (90, 0, 0), lens)
    made.location, made.data.lens = at, lens
    bpy.context.scene.camera = made
    bpy.context.view_layer.update()


def flat(color=YELLOW):
    line_art.flat()
    scene = bpy.context.scene
    scene.view_settings.view_transform = "Standard"
    scene.world = scene.world or bpy.data.worlds.new("World")
    scene.world.color = common.linear_of(color)[:3]


def word(text=WORD["text"], at=WORD["at"], tilt=WORD["tilt"], scale=WORD["scale"], color=LETTER):
    """Shift + A > Text, Tab, the word, Tab, and the numbers of the Item tab."""
    bpy.ops.object.text_add()
    obj = bpy.context.object
    obj.name, obj.data.body = "Word", text
    obj.location, obj.rotation_euler, obj.scale = at, (math.radians(90), math.radians(tilt), 0), (scale,) * 3
    obj.data.offset = 0.02
    material = bpy.data.materials.new("Word")
    material.diffuse_color = common.linear_of(color)
    obj.data.materials.append(material)
    bpy.context.view_layer.update()


def lines():
    """Scene Line Art, and the two modifiers of 13-03."""
    line_art.add_lines("Fighter", "Lines", "LINEART_SCENE")
    line_art.art().radius = THIN
    line_art.tick(material=True)
    line_art.second()
    line_art.outside()
    line_art.inside()
    line_art.color(INK)


def drawing(name: str, y: float, color: str):
    """Shift + A > Grease Pencil > Blank, F2, the place, the ink, and Use Lights off."""
    obj = pencil.add_drawing(name)
    obj.location.y = y
    obj.active_material.grease_pencil.color = common.linear_of(color)
    obj.data.layers[0].use_lights = False
    return obj


def now() -> int:
    """A new drawing begins in the frame that the Timeline is in, and not in frame 1."""
    return bpy.context.scene.frame_current


def view_at(y: float) -> tuple:
    """What the camera sees of the plane at this depth: the middle and half of the width and of the height."""
    scene = bpy.context.scene
    lens, place = scene.camera.data.lens, scene.camera.location
    long = (y - place.y) * 36 / lens / 2
    wide, high = scene.render.resolution_x, scene.render.resolution_y
    return place.x, place.z, long * wide / max(wide, high), long * high / max(wide, high)


def rays(count=RAYS, middle=(-0.35, 1.05), size=0.02, seed=4, keep=(), name="Speed", color=RAY, y=1.0):
    """Lines from the fighter to the edge. Each begins a hand away from everything that stands in the picture."""
    obj = drawing(name, y, color)
    x, z, wide, high = view_at(y)
    near = view_at(0)
    grow = wide / near[2]
    blocks = [*boxes(), *keep]
    dice = random.Random(seed)
    for i in range(count):
        turn = 2 * math.pi * (i + dice.uniform(-0.2, 0.2)) / count
        way = Vector((math.cos(turn), math.sin(turn)))
        first = Vector((x + (middle[0] - x) * grow, z + (middle[1] - z) * grow))
        steps = [first + way * 0.02 * k for k in range(400)]
        inside = [point for point in steps if abs(point.x - x) < wide * 1.02 and abs(point.y - z) < high * 1.02]
        hits = [k for k, point in enumerate(inside) if any(low_x < x + (point.x - x) / grow < top_x and low_z < z + (point.y - z) / grow < top_z for low_x, low_z, top_x, top_z in blocks)]
        begin = (hits[-1] if hits else 0) + round(dice.uniform(4, 16))
        if len(inside) - begin < 18:
            continue
        a, b = inside[begin], inside[-1]
        pencil.stroke(obj, obj.data.layers[0].name, [tuple(a.lerp(b, k / 8)) for k in range(9)], size, frame=now())
    thick = obj.modifiers.new("Thickness", "GREASE_PENCIL_THICKNESS")
    thick.thickness_factor, thick.use_custom_curve = 6, True
    bpy.context.view_layer.update()
    return obj


def boxes() -> list:
    """What stands in the picture, as boxes from the front: parts of the fighter, and the word."""
    camera_at = bpy.context.scene.camera.location
    flat_ = lambda point: (camera_at.x + (point[0] - camera_at.x) * -camera_at.y / (point[1] - camera_at.y), camera_at.z + (point[2] - camera_at.z) * -camera_at.y / (point[1] - camera_at.y))  # noqa: E731
    found = []
    for name in HERO:
        points = [flat_(point) for point in line_art.places_of(name)]
        slices = 6 if name == "Fighter" else 5
        low, top = min(z for _x, z in points), max(z for _x, z in points)
        for i in range(slices):
            here = [x for x, z in points if low + (top - low) * (i - 0.3) / slices <= z <= low + (top - low) * (i + 1.3) / slices]
            if here:
                found.append((min(here) - 0.06, low + (top - low) * i / slices, max(here) + 0.06, low + (top - low) * (i + 1) / slices))
    text = bpy.data.objects.get("Word")
    if text:
        shown = [flat_(text.matrix_world @ Vector(corner)) for corner in text.bound_box]
        found.append((min(x for x, _z in shown) - 0.05, min(z for _x, z in shown) - 0.05, max(x for x, _z in shown) + 0.05, max(z for _x, z in shown) + 0.05))
    return found


def box(obj, layer: str, inset: float, size: float, **more):
    x, z, wide, high = view_at(obj.location.y)
    wide, high = wide - inset, high - inset
    pencil.stroke(obj, layer, pencil.straight([(x - wide, z - high), (x + wide, z - high), (x + wide, z + high), (x - wide, z + high)], 4), size, closed=True, frame=now(), **more)


def frame(name="Frame", y=-1.0, inset=0.1):
    """A white border over the edge, and on it a dark box: a layer and a material for each."""
    obj = drawing(name, y, WHITE)
    layer = obj.data.layers[0]
    layer.name = "Paper"
    box(obj, "Paper", 0.0, 2 * inset)
    ink = obj.data.layers.new("Ink")
    ink.frames.new(now())
    ink.use_lights = False
    pencil.add_material(obj, "Ink", INK).grease_pencil.color = common.linear_of(INK)
    box(obj, "Ink", inset, 0.03)
    bpy.context.view_layer.update()
    return obj


WALK = (
    ("s1", load, "start"),
    ("s2", moment, "strike"),
    ("s3", camera, "strike"),
    ("s4", lambda: None, "strike"),
    ("s5", flat, "strike"),
    ("s7", word, "strike"),
    ("s8", lines, "strike"),
    ("s12", rays, "strike"),
    ("s15", frame, "panel"),
)


def walk(until="s15"):
    for step, do, _shape in WALK:
        do()
        bpy.context.view_layer.update()
        if step == until:
            return


def own(clip="Hit", at=STRUCK, turn=60, lens=62, place=(-0.12, -6, 1.12), text="OOF!", where=(-0.62, -0.8, 1.88), letters=0.45, sky="#5FB3C9", ray="#E3F6F4", without=(), size=TALL):
    """The panel of the exercise: another moment, in a tall picture. `without` leaves parts out."""
    load()
    bpy.context.scene.render.resolution_x, bpy.context.scene.render.resolution_y = size
    moment(clip, at, turn)
    camera(place, lens)
    flat(sky)
    if "word" not in without:
        word(text, where, 9, letters)
    if "lines" not in without:
        lines()
    if "rays" not in without:
        rays(16, (0, 1.0), color=ray, seed=9)
    if "frame" not in without:
        frame(inset=0.07)
    bpy.context.view_layer.update()


# The shapes for the site


def export(path):
    walk("s1")
    start = {name: line_art.places_of(name) for name in HERO}
    walk()
    bpy.data.objects["Word"].data.resolution_u = 2  # rounder letters would be half of the file
    bpy.context.view_layer.update()
    faces, groups, paints, places = [], {}, {}, {"start": [], "strike": []}
    for name in HERO:
        mesh = bpy.data.objects[name].data
        base = len(places["start"])
        for face in mesh.polygons:
            material = mesh.materials[face.material_index]
            group = material.name.lower()
            groups.setdefault(group, []).append(len(faces))
            paints[group] = {"color": common.hex_of(material.diffuse_color), "metallic": 0, "roughness": 1}
            faces.append(tuple(base + vertex for vertex in face.vertices))
        places["start"] += start[name]
        places["strike"] += line_art.places_of(name)
    text = bpy.data.objects["Word"]
    letters = text.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
    parts = {"word": ([pencil._short(text.matrix_world @ vert.co) for vert in letters.vertices], [tuple(face.vertices) for face in letters.polygons], LETTER, (1.0, -0.8, 1.7))}
    of_lines = line_art.ribbons(bpy.data.objects["Lines"], by=0.012, short=0.06)
    parts["ink"] = (*sewn(of_lines), INK, (0, 0, 1))
    speed, shown = [], pencil.shown_strokes(bpy.data.objects["Speed"])
    for one in [one for part in shown.values() for one in part]:
        speed.append(pencil.ribbon(one, 2, 0))
    parts["speed"] = (*sewn(speed), RAY, (0, 1, 1))
    shown = pencil.shown_strokes(bpy.data.objects["Frame"])
    for layer, color, depth in (("Paper", WHITE, 0), ("Ink", INK, 0.01)):
        found = pencil.ribbon(shown[layer][0], 4, depth)
        parts["paper" if layer == "Paper" else "edge"] = (found, pencil.ribbon_faces(0, 4, True), color, (0, -1, 1))
    shapes = {"start": list(places["start"]), "strike": list(places["strike"]), "panel": list(places["strike"])}
    seen = {"start": (), "strike": (), "panel": tuple(parts)}
    for group, (points, made, color, middle) in parts.items():
        base = len(shapes["panel"])
        groups[group] = list(range(len(faces), len(faces) + len(made)))
        faces += [tuple(base + vertex for vertex in face) for face in made]
        paints[group] = {"color": color, "metallic": 0, "roughness": 1}
        for shape in shapes:
            shapes[shape] += points if group in seen[shape] else [middle] * len(points)
    mesh = bpy.data.meshes.new("Panel")
    mesh.from_pydata(shapes["panel"], [], faces)
    body = [group for group in groups if group not in ("sword", "shield", *parts)]
    common.export_build(
        path, mesh, shapes, groups, paints={shape: paints for shape in shapes}, clay_groups=[*parts],
        objects={"fighter": body, "sword": ["sword"], "shield": ["shield"], "word": ["word"], "lines": ["ink"], "speed": ["speed"], "frame": ["paper", "edge"]},
    )  # fmt: skip
    print("points", len(shapes["panel"]), {group: len(part[0]) for group, part in parts.items()})


def sewn(ribbons: list) -> tuple[list, list]:
    points, faces = [], []
    for sides in ribbons:
        faces += pencil.ribbon_faces(len(points), len(sides) // 2, False)
        points += sides
    return points, faces


# The pictures


def picture(until: str):
    def make():
        walk(until)
        return shot()

    return make


def shot(size=(800, 450)):
    for obj in bpy.context.selected_objects:
        obj.select_set(False)
    return {"engine": "BLENDER_WORKBENCH", "size": size, "quality": 80}


def second_panel():
    own()
    return shot((520, 650))


RENDERS = {"flat": picture("s5"), "word": picture("s7"), "lines": picture("s8"), "speed": picture("s12"), "final": picture("s15"), "own": second_panel}


# The proofs


def prove_steps(lesson) -> list:
    shown = panels.Follow(lesson)
    models = {step["id"]: step["model"] for step in lesson["steps"]}
    for name, do, shape in WALK:
        do()
        bpy.context.view_layer.update()
        if models[name] != shape:
            common.fail(f"step {name} shows {models[name]}, and the walk is at {shape}")
        if name in ("s8", "s12"):
            facts.click(bpy.data.objects["Lines" if name == "s8" else "Speed"])
        shown.seen(name)
    rig = bpy.data.objects["Rig"]
    check = next(check for check in lesson["checks"] if check["rule"] == "other_moment")
    now = {bone: [round(value, 3) for value in rig.pose.bones[bone].matrix_basis.to_quaternion()] for bone in check["seen"]}
    return [facts.expect("the pose of the steps, as the check knows it", now, check["seen"]), f"{len(bpy.data.objects['Speed'].data.layers[0].frames[0].drawing.strokes)} speed lines", shown.done()]


def prove_checks(lesson) -> list:
    proofs = studio.Proofs(lesson)
    MOMENT, SEEN, FLAT, FROM, DRAWN, SPEED, FRAME, SAVED = [check["label"] for check in lesson["checks"]]
    with studio.saved_with_picture(TALL) as save:

        def scene(after=None, picture=TALL, **how):
            own(**how)
            if after:
                after()
            bpy.context.view_layer.update()
            save(picture or (1, 1), picture=bool(picture))

        scene()
        before, start = bpy.context.scene.frame_current, time.perf_counter()
        proofs.good("as the hints say")
        if time.perf_counter() - start > 1.5 or bpy.context.scene.frame_current != before:
            common.fail("the checks are slow or changed the frame")

        def by_hand():
            """A pose from Pose Mode, without a clip."""
            rig = bpy.data.objects["Rig"]
            rig.animation_data.action = None
            acting.pose(rig, turns=[("Upper Arm.R", "Y", -70), ("Lower Arm.R", "Y", -40), ("Upper Arm.L", "Y", 50), ("Chest", "X", -12), ("Head", "X", -15)])

        scene(by_hand, text="HA!")
        proofs.good("a pose made by hand")
        scene(clip="Walk", at=7, turn=-70, without=("word",))
        proofs.good("a walk, without a word")
        scene(size=(1080, 1080), picture=(1440, 1440), lens=65)
        proofs.good("a square picture")

        def brush():
            """Wobbly lines with the brush, and a frame of four strokes."""
            bpy.data.objects.remove(bpy.data.objects["Speed"])
            bpy.data.objects.remove(bpy.data.objects["Frame"])
            speed, edge = drawing("Speed", 0.0, "#24140E"), drawing("Frame", -0.5, "#24140E")
            x, z, wide, high = view_at(0)
            for i in range(9):
                turn = 0.7 * i
                line = [(x + math.cos(turn) * wide * part, z + math.sin(turn) * high * part) for part in [0.75 + 0.3 * k / 20 for k in range(21)]]
                pencil.stroke(speed, speed.data.layers[0].name, pencil.by_hand(line, 0.02, i), 0.03, frame=now())
            x, z, wide, high = (part * scale for part, scale in zip(view_at(-0.5), (1, 1, 0.93, 0.94)))
            corners = [(x - wide, z - high), (x + wide, z - high), (x + wide, z + high), (x - wide, z + high)]
            for i, (a, b) in enumerate(zip(corners, corners[1:] + corners[:1])):
                pencil.stroke(edge, edge.data.layers[0].name, pencil.by_hand([(a[0] + (b[0] - a[0]) * k / 30, a[1] + (b[1] - a[1]) * k / 30) for k in range(31)], 0.015, i), 0.05, frame=now())

        scene(brush)
        proofs.good("all by hand with the brush")

        def emission():
            """EEVEE with materials that only glow."""
            bpy.context.scene.render.engine = "BLENDER_EEVEE"
            for slot in bpy.data.objects["Fighter"].material_slots:
                tree = slot.material.node_tree
                glow = tree.nodes.new("ShaderNodeEmission")
                tree.links.new(glow.outputs[0], next(node for node in tree.nodes if node.type == "OUTPUT_MATERIAL").inputs[0])

        scene(emission)
        proofs.good("EEVEE with emission")

        load()
        save(picture=False)
        proofs.bad("the starter alone, whose guard is a moment too", SEEN, FLAT, FROM, DRAWN, SPEED, FRAME, SAVED)
        walk()
        save(WIDE)
        proofs.bad("the panel of the steps", MOMENT, SAVED)

        def resting():
            bpy.data.objects["Rig"].animation_data.action = None
            acting.pose(bpy.data.objects["Rig"])

        scene(resting)
        proofs.bad("no pose", MOMENT)
        scene(lens=25)
        proofs.bad("a small fighter", SEEN)
        scene(lens=95)
        proofs.bad("cut off, with no place for the speed lines", SEEN, SPEED)
        scene(lambda: setattr(bpy.context.scene, "camera", None))
        proofs.bad("no camera", SEEN, DRAWN, SPEED, FRAME)
        scene(lambda: setattr(bpy.context.scene.display.shading, "light", "STUDIO"))
        proofs.bad("Workbench with Studio light", FLAT)
        scene(lambda: setattr(bpy.context.scene.render, "engine", "BLENDER_EEVEE"))
        proofs.bad("EEVEE with soft light", FLAT)
        scene(without=("lines",))
        proofs.bad("no Line Art", FROM, DRAWN)

        def only_body():
            for one in bpy.data.objects["Lines"].modifiers:
                one.source_type, one.source_object = "OBJECT", bpy.data.objects["Fighter"]

        scene(only_body)
        proofs.bad("lines for the body alone", FROM)
        scene(without=("rays",))
        proofs.bad("no speed lines", SPEED)

        def few():
            made = bpy.data.objects["Speed"].data.layers[0].frames[0].drawing
            made.remove_strokes(indices=list(range(5, len(made.strokes))))

        scene(few)
        proofs.bad("five speed lines", SPEED)
        scene(lambda: setattr(bpy.data.objects["Speed"], "scale", (0.1, 1, 0.1)))
        proofs.bad("tiny speed lines", SPEED)
        scene(without=("frame",))
        proofs.bad("no frame", FRAME)
        scene(lambda: setattr(bpy.data.objects["Frame"], "scale", (0.7, 1, 0.7)))
        proofs.bad("a frame far away from the edge", FRAME)
        scene(lambda: setattr(bpy.data.objects["Frame"], "hide_render", True))
        proofs.bad("a frame that is not in the render", FRAME)

        def earlier():
            bpy.context.scene.frame_set(3)

        scene(earlier)
        proofs.bad("one frame before the drawings begin", SPEED, FRAME)
        scene(picture=None)
        proofs.bad("no picture", SAVED)
        scene(picture=WIDE)
        proofs.bad("only the wide picture of the steps", SAVED)
        scene(picture=(540, 675))
        proofs.bad("a small picture", SAVED)
    return proofs


if __name__ == "__main__":
    studio.write_lesson_files(LESSON_ID, starter, export, lambda lesson: [*prove_steps(lesson), *prove_checks(lesson)], RENDERS, limits=(80_000, 25_000), near=0.03)
