"""Draws the slash of lesson 13-02 as the steps do and the hit of the exercise, proves the checks and writes the shapes.

Run it with `node scripts/run-blender.mjs solutions/13-02-drawn-animation.py`, then `npm run sync`.

The keyframes, their copies, the timing and the modifier go through Blender's operators. A brush and an eraser need a
window, so what they leave comes from points (pencil.py). See "Grease Pencil for level 13" in ARCHITECTURE.md.
"""

import json
import math
import sys
from pathlib import Path

import bmesh
import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))

import animating  # noqa: E402
import common  # noqa: E402
import facts  # noqa: E402
import panels  # noqa: E402
import pencil  # noqa: E402
import studio  # noqa: E402

LESSON_ID = "13-02-drawn-animation"
PAINTS = {"Steel": "#8C96A6", "Guard": "#B8892B", "Grip": "#4A2E1C", "Wood": "#7A5230", "Straw": "#B9975A"}
END = 20
# The sword turns around its grip, and its tip is this far away. Angles go from straight up to the right, in degrees.
MIDDLE, REACH = 1.0, 1.4
SWING = ((1, -24), (5, 120))
POST = 3.2
ICE, FIRE, GHOST = "#BFE6FF", "#FFC23D", "#5B8A57"


def arc(start: float, end: float, seed: int = 0) -> list:
    """What a hand draws along the way of the tip, from one angle to another."""
    count = max(6, round(abs(end - start) / 5))
    turns = [math.radians(start + (end - start) * i / count) for i in range(count + 1)]
    return pencil.by_hand([((REACH + 0.02) * math.sin(turn), MIDDLE + (REACH + 0.02) * math.cos(turn)) for turn in turns], 0.012, seed)


# The six drawings. The later ones are pieces of the third.
FULL = arc(-60, 120, 3)
piece = lambda start, end: FULL[round((start + 60) / 5) : round((end + 60) / 5) + 1]  # noqa: E731
FIRST, SECOND, FOURTH = [arc(-60, -24, 1)], [arc(-60, 48, 2)], [piece(20, 120)]
FIFTH, SIXTH = [piece(20, 50), piece(60, 80), piece(90, 120)], [piece(35, 45), piece(65, 75), piece(100, 120)]


# The starter


def made(name: str, parts: list):
    """An object from boxes and rings, each with its paint."""
    bm = bmesh.new()
    mesh = bpy.data.meshes.new(name)
    for number, (paint, build) in enumerate(parts):
        before = set(bm.faces)
        build(bm)
        for face in set(bm.faces) - before:
            face.material_index = number
        mesh.materials.append(studio._material(paint, PAINTS[paint], 0.7))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def blade(bm):
    """A flat blade with a tip."""
    outline = [(-0.05, 0.16), (0.05, 0.16), (0.045, REACH - 0.14), (0, REACH), (-0.045, REACH - 0.14)]
    front, back = ([bm.verts.new((x, y, z)) for x, z in outline] for y in (-0.015, 0.015))
    bm.faces.new(front)
    bm.faces.new(back)
    for i in range(len(outline)):
        bm.faces.new((front[i - 1], front[i], back[i], back[i - 1]))


def make_starter() -> list:
    """A sword that strikes in 5 frames, and a post for the exercise. A new drawing lies a hand in front of both."""
    common.reset_scene()
    sword = made("Sword", [("Steel", blade), ("Guard", lambda bm: animating.box(bm, (-0.15, -0.035, 0.1), (0.15, 0.035, 0.16))), ("Grip", lambda bm: animating.box(bm, (-0.03, -0.025, -0.14), (0.03, 0.025, 0.1)))])
    post = made("Post", [("Wood", lambda bm: animating.rings(bm, ((0.1, 0), (0.1, 1.7)), 6)), ("Straw", lambda bm: animating.rings(bm, ((0.17, 0.95), (0.17, 1.5)), 6))])
    sword.location, post.location = (0, 0.1, MIDDLE), (POST, 0.3, 0)
    for frame, angle in SWING:
        sword.rotation_euler.y = math.radians(angle)
        sword.keyframe_insert("rotation_euler", index=1, frame=frame)
    first = animating.curve_of(sword, "rotation_euler", "Y").keyframe_points[0]
    first.interpolation = "LINEAR"
    bpy.context.scene.frame_set(1)
    bpy.context.view_layer.update()
    return [sword, post]


# The steps


def drawing():
    return bpy.context.view_layer.objects.active


def go(frame: int):
    bpy.context.scene.frame_set(frame)


def mode(name: str):
    bpy.ops.object.mode_set(mode=name)


def line_color(code: str):
    material = drawing().active_material
    material.grease_pencil.color = common.linear_of(code)


def draw(lines: list, thickness: float = 0.06, layer: str = "Layer"):
    """The tool Brush, in the frame where the learner is."""
    for line in lines:
        pencil.stroke(drawing(), layer, line, thickness, frame=drawing().data.layers[layer].current_frame().frame_number)


def erase_to(lines: list):
    """What the eraser leaves: pieces of the line that was there, each a stroke of its own."""
    kept = drawing().data.layers["Layer"].current_frame().drawing
    kept.remove_strokes()
    draw(lines)


def blank_frame():
    """Shift + I over the viewport."""
    with facts.in_viewport():
        bpy.ops.grease_pencil.insert_blank_frame()


def copy_strokes():
    mode("EDIT")
    with facts.in_viewport():
        bpy.ops.grease_pencil.select_all(action="SELECT")
        bpy.ops.grease_pencil.copy()
        go(7)
        blank_frame()
        bpy.ops.grease_pencil.paste()


def delete_tail():
    """A box over the points of the first part, then X > Points."""
    drawn = drawing().data.layers["Layer"].current_frame().drawing
    first = len(FULL) - len(FOURTH[0])
    for i, point in enumerate(drawn.strokes[0].points):
        point.select = i < first
    with facts.in_viewport():
        bpy.ops.grease_pencil.delete()


def thickness():
    go(5)
    with facts.in_viewport():
        bpy.ops.object.modifier_add(type="GREASE_PENCIL_THICKNESS")
    modifier = drawing().modifiers[-1]
    modifier.thickness_factor, modifier.use_custom_curve = 3, True


def key_thickness(frame: int, value: float):
    go(frame)
    modifier = drawing().modifiers[-1]
    modifier.thickness_factor = value
    modifier.keyframe_insert("thickness_factor", frame=frame)


def set_loop():
    """Load starter file leaves both objects selected, the later one active."""
    for name in ("Sword", "Post"):
        bpy.data.objects[name].select_set(True)
        bpy.context.view_layer.objects.active = bpy.data.objects[name]
    bpy.context.scene.frame_end = END


def pick(*frames: int):
    """A click on a diamond, or a box over some of them."""
    for key in drawing().data.layers["Layer"].frames:
        key.select = key.frame_number in frames


def copy_diamond(frame: int):
    pick(frame)
    with animating.over_timeline():
        bpy.ops.action.duplicate_move(TRANSFORM_OT_transform={"mode": "TIME_TRANSLATE", "value": (2, 0, 0, 0)})
    go(frame + 2)


def retime():
    pick(7, 9, 11, 13)
    animating.slide(1)


WALK = (
    ("s1", set_loop, "start"),
    ("s2", lambda: facts.click(bpy.data.objects["Sword"]), "sword"),
    ("s3", lambda: pencil.add_drawing("Slash"), "sword"),
    ("s4", lambda: (mode("PAINT_GREASE_PENCIL"), setattr(bpy.context.scene.tool_settings.gpencil_sculpt, "lock_axis", "AXIS_Y")), "sword"),
    ("s5", lambda: line_color(ICE), "sword"),
    ("s6", lambda: draw(FIRST), "first"),
    ("s7", lambda: None, "first"),
    ("s8", lambda: (go(3), blank_frame()), "empty"),
    ("s9", lambda: draw(SECOND), "second"),
    ("s10", lambda: (go(5), blank_frame(), draw([FULL])), "third"),
    ("s11", copy_strokes, "third"),
    ("s12", delete_tail, "fourth"),
    ("s13", lambda: (mode("PAINT_GREASE_PENCIL"), copy_diamond(7), erase_to(FIFTH)), "fifth"),
    ("s14", lambda: (copy_diamond(9), erase_to(SIXTH)), "sixth"),
    ("s15", lambda: (go(13), blank_frame()), "gone"),
    ("s16", lambda: (retime(), go(1)), "first"),
    ("s17", thickness, "thick"),
    ("s18", lambda: (key_thickness(5, 3), key_thickness(12, 1)), "thin"),
    ("s19", lambda: (mode("OBJECT"), go(1)), "loop"),
)
# Only in these the line shows its points, and nowhere the pieces that it has on the site.
EDITED = ("third", "fourth")
# In these the picture shows the drawing before in green, as onion skinning does.
SKINS = {"empty": 1, "fourth": 5, "fifth": 7, "sixth": 9, "gone": 11}


def walk(after=lambda _step, _shape: None, until: str = "s19"):
    make_starter()
    for step, do, shape in WALK:
        do()
        bpy.context.view_layer.update()
        after(step, shape)
        if step == until:
            break


RAYS = [math.radians(angle) for angle in (10, 65, 130, 185, 245, 310)]
BURST = ((0.05, 0.16), (0.1, 0.34), (0.2, 0.52), (0.38, 0.6), (0.52, 0.66), None)


def hit(rings=BURST, frames=(1, 3, 5, 8, 10, 12), rays=6, name="Hit", factor=2.0, curve=True, end=18, middle=(POST, 1.3), size=1.0, shake=0.004, thickness=0.06):
    """The hit of the exercise on the starter, or one with something else about it. A ring is where the lines begin and end, and None an empty drawing."""
    make_starter()
    bpy.context.scene.frame_end = end
    pencil.add_drawing(name)
    obj = drawing()
    mode("PAINT_GREASE_PENCIL")
    line_color(FIRE)
    layer = obj.data.layers["Layer"]
    if 1 not in frames:
        layer.frames.remove(1)
    for number, (ring, frame) in enumerate(zip(rings, frames)):
        if frame != 1:
            layer.frames.new(frame)
        for i, turn in enumerate(RAYS[:rays] if ring else ()):
            line = [(middle[0] + size * r * math.sin(turn), middle[1] + size * r * math.cos(turn)) for r in (ring[0] + (ring[1] - ring[0]) * k / 5 for k in range(6))]
            pencil.stroke(obj, "Layer", pencil.by_hand(line, shake, 10 * number + i + 1), thickness, frame=frame)
    if factor:
        modifier = obj.modifiers.new("Thickness", "GREASE_PENCIL_THICKNESS")
        modifier.thickness_factor, modifier.use_custom_curve = factor, curve
    mode("OBJECT")
    bpy.context.view_layer.update()
    return obj


# The shapes for the site. Each line has its own points in the build, and one that is not there is folded to a point.
# In the exercise the same six lines are the rays of the hit, because it shows no onion skin.
SLASH = {"slash_a": 15, "slash_b": 5, "slash_c": 6}
SKIN = {"skin_a": 10, "skin_b": 3, "skin_c": 3}
DRAWN = {"slash": SLASH, "skin": SKIN}
SOLID = {"Sword": ("steel", "guard", "grip"), "Post": ("wood", "straw")}
OBJECTS = {"sword": list(SOLID["Sword"]), "post": list(SOLID["Post"]), "drawing": [*DRAWN]}
# A line that goes away does so at the tip of the sword, or at the middle of the hit.
FOLDS = {"Post": (0.0, 0.0, 1.0), "slash": (1.2, 0.0, 0.3), "hit": (POST, 0.0, 1.3)}
# The sword is fast, and nobody sees 5 cm at that speed. A clip needs fewer shapes so.
TRUE_TO = 0.05


class Film:
    """Collects the shapes and the clips. A shape is a dict from a group, or an object, to its points."""

    def __init__(self):
        self.shapes, self.clips = {}, {}

    def read(self, post: bool, skin: int | None = None) -> dict:
        """What stands in the scene in this frame, with the drawing of the frame `skin` behind it."""
        frame = bpy.context.scene.frame_current
        bpy.context.view_layer.update()
        found = {"Sword": None if self.apart else self.solid("Sword"), "Post": self.solid("Post") if post else None}
        obj = drawing()
        if obj and obj.type == "GREASEPENCIL":
            found |= self.lines(obj, SLASH | SKIN if self.apart else SLASH, 1)
            if skin:
                go(skin)
                found |= self.lines(obj, SKIN, -1)
                go(frame)
        return found

    apart = False

    @staticmethod
    def solid(name: str) -> list:
        obj = bpy.data.objects[name]
        return [pencil._short(obj.matrix_world @ vert.co) for vert in obj.data.vertices]

    @staticmethod
    def lines(obj, groups: dict, depth: int) -> dict:
        shown = [one for lines in pencil.shown_strokes(obj).values() for one in lines]
        if len(shown) > len(groups):
            common.fail(f"{len(shown)} lines, and the build has room for {len(groups)}")
        return {group: pencil.ribbon(one, count, depth * pencil.STEP) for (group, count), one in zip(groups.items(), shown)}

    def add(self, name: str, found: dict):
        if self.shapes.setdefault(name, found) != found:
            common.fail(f"the shape {name} looks different the second time")

    def clip(self, name: str, start: str, keys: list, post: bool = False):
        frames = {}
        for frame in range(1, bpy.context.scene.frame_end + 1):
            go(frame)
            frames[frame] = self.read(post)
        self.add(start, frames[1])
        flat = {frame: [value for place in self.places(found) for value in place] for frame, found in frames.items()}
        shown = []
        for frame in animating.thin(flat, TRUE_TO, keep=keys):
            same = start if frame == 1 else next((other for other, found in self.shapes.items() if self.near(found, frames[frame])), None)
            if same is None:
                same = f"{name}_{frame}"
                self.shapes[same] = frames[frame]
            shown.append([frame, same])
        self.clips[name] = {"frames": shown, "keys": keys}
        go(1)

    def near(self, one: dict, other: dict) -> bool:
        """Whether two pictures are so alike that one can stand for the other: the thickness changes by less than a finger from frame to frame."""
        there = lambda found: {part for part, places in found.items() if places}  # noqa: E731
        return there(one) == there(other) and max(abs(a - b) for first, second in zip(self.places(one), self.places(other)) for a, b in zip(first, second)) < 0.015

    @staticmethod
    def places(found: dict) -> list:
        sizes = {name: len(bpy.data.objects[name].data.vertices) for name in SOLID} | {group: 2 * count for group, count in (SLASH | SKIN).items()}
        fold = lambda part: FOLDS["hit"] if not found["Sword"] else FOLDS.get(part, FOLDS["slash"])  # noqa: E731
        return [place for part, size in sizes.items() for place in (found.get(part) or [fold(part)] * size)]


def keys_of(obj) -> list:
    return sorted(key.frame_number for key in obj.data.layers["Layer"].frames)


def export(path):
    film = Film()

    def take(step, shape):
        if step == "s2":
            film.clip("swing", "sword", [1, 5])
        elif step == "s16":
            film.clip("timed", "first", keys_of(drawing()))
        elif step == "s19":
            film.clip("slash", "loop", keys_of(drawing()))
        else:
            film.add(shape, film.read(shape == "start", SKINS.get(shape)))

    walk(after=take)
    film.apart = True
    obj = hit()
    film.clip("hit", "hit", keys_of(obj), post=True)
    faces, groups, start = [], {}, 0
    for name, parts in SOLID.items():
        mesh = bpy.data.objects[name].data
        for face in mesh.polygons:
            groups.setdefault(parts[face.material_index], []).append(len(faces))
            faces.append(tuple(start + vertex for vertex in face.vertices))
        start += len(mesh.vertices)
    for group, lines in DRAWN.items():
        first = len(faces)
        for count in lines.values():
            faces += pencil.ribbon_faces(start, count, False)
            start += 2 * count
        groups[group] = list(range(first, len(faces)))
    points = {name: film.places(found) for name, found in film.shapes.items()}
    mesh = bpy.data.meshes.new("Slash")
    mesh.from_pydata(points["start"], [], faces)
    look = lambda code: {"color": code, "metallic": 0, "roughness": 1}  # noqa: E731
    paint = {part: look(PAINTS[slot]) for part, slot in (("steel", "Steel"), ("guard", "Guard"), ("grip", "Grip"), ("wood", "Wood"), ("straw", "Straw"))}
    apart = ["start", *(name for name in points if name == "hit" or name.startswith("hit_"))]
    fire = paint | {"slash": look(FIRE), "skin": look(FIRE)}
    paints = {name: fire if name in apart else paint | {"slash": look(ICE), "skin": look(GHOST)} for name in points}
    common.export_build(path, mesh, points, groups, objects=OBJECTS, paints=paints, clips=film.clips, apart=apart, clay=[name for name in points if name not in EDITED], clay_groups=["steel", "guard", "grip", "wood", "straw"])


# The proofs


def timeline_now(clip: bool) -> dict:
    """What the Timeline shows of the drawing, or of the sword before there is one. A drawing stands until the next one, so Blender draws a bar between two diamonds, but not where the thickness changes."""
    scene, obj = bpy.context.scene, drawing()
    if obj.type != "GREASEPENCIL":
        found = animating.row_of(animating.shown_curves())
    else:
        frames = sorted(obj.data.layers["Layer"].frames, key=lambda key: key.frame_number)
        keys = [key.frame_number for key in frames]
        moving = [round(point.co.x) for curve in animating.curves_of(obj) for point in curve.keyframe_points]
        if set(moving) - set(keys):
            common.fail("a keyframe of the thickness stands where no drawing begins")
        holds = [[one, other] for one, other in zip(keys, keys[1:]) if one not in moving]
        picked = [key.frame_number for key in frames if key.select]
        found = {"keys": keys, **({"selected": picked} if picked else {}), **({"holds": holds} if holds else {})}
    return {**({} if clip else {"frame": scene.frame_current}), "start": scene.frame_start, "end": scene.frame_end, **found}


def prove_steps(lesson) -> list:
    steps = {step["id"]: step for step in lesson["steps"]}
    shown = panels.Follow(lesson)
    names = {"sword": "Sword", "post": "Post", "drawing": "Slash"}
    modes = {"OBJECT": "object", "PAINT_GREASE_PENCIL": "draw", "EDIT_GREASE_PENCIL": "edit"}
    wrong = {}

    def look(name, shape):
        step = steps[name]
        if step["model"] != shape or step["mode"] != modes[bpy.context.mode]:
            common.fail(f"step {name} shows {step['model']} in {step['mode']}, and the walk is at {shape} in {bpy.context.mode}")
        if step["mode"] == "object":
            common.assert_objects_selected(step, names, f"step {name}")
        found = timeline_now("clip" in step)
        if {key: value for key, value in step.get("timeline", {}).items() if key != "point"} != found:
            wrong[name] = found
        shown.seen(name)

    walk(after=look)
    if wrong:
        common.fail("the Timeline of these steps is another one in Blender:\n" + "\n".join(f"{name} {json.dumps(found)}" for name, found in wrong.items()))
    obj = drawing()
    strokes = [len(key.drawing.strokes) for key in obj.data.layers["Layer"].frames]
    text = {name: step["text"] for name, step in steps.items()}
    for name, *words in (("s1", "type 20"), ("s5", ICE[1:]), ("s13", "Shift + D", "type 2"), ("s16", "type 1"), ("s17", "type 3"), ("s18", "frame 12", "Type 1")):
        studio.said(text[name], *words)
    keys = facts.Keys()
    return [
        facts.expect("the lines of the drawings", strokes, [1, 1, 1, 1, 3, 3, 0]),
        facts.expect("Shift + I in Draw Mode", keys.on("Grease Pencil Draw Mode", "I", "PRESS", shift=True), ["grease_pencil.insert_blank_frame"]),
        facts.expect("Shift + I in Edit Mode", keys.on("Grease Pencil Edit Mode", "I", "PRESS", shift=True), ["grease_pencil.insert_blank_frame"]),
        facts.expect("Ctrl + C and Ctrl + V in Edit Mode", [keys.on("Grease Pencil Edit Mode", key, "PRESS", ctrl=True) for key in "CV"], [["grease_pencil.copy"], ["grease_pencil.paste"]]),
        shown.done(),
    ]


def prove(lesson) -> list:
    proofs = studio.Proofs(lesson)
    proofs += prove_steps(lesson)
    labels = [check["label"] for check in lesson["checks"]]
    NAMED, SEVERAL, TIMED, GROWS, GONE, THICK, FLAT, PLACE = labels
    proofs.bad("the slash of the steps", *labels)
    drawing().name = "Hit"
    proofs.bad("the slash with the name Hit", SEVERAL, PLACE)

    hit()
    proofs.good("a burst of six lines")
    go(12)
    proofs.good("looked at in the empty frame")
    hit(rings=((0, 0.1), (0, 0.3), (0, 0.5), (0.2, 0.55), (0.35, 0.5), (0.4, 0.45), None), frames=(1, 2, 3, 5, 7, 9, 11), rays=5)
    proofs.good("five lines, seven keyframes, the first ones on single frames")
    hit(shake=0.05, thickness=0.03, factor=4, curve=False)
    proofs.good("a hand that shakes a lot")
    hit(frames=(3, 5, 7, 9, 11, 14), end=20)
    proofs.good("it begins in frame 3")
    obj = hit()
    obj.data.layers.new("Sparks").frames.new(5)
    pencil.stroke(obj, "Sparks", [(POST + 0.4, 1.2), (POST + 0.6, 1.1)], 0.04, frame=5)
    obj.data.layers["Sparks"].frames.new(8)
    proofs.good("sparks on a layer of their own")
    obj = hit(middle=(0, 1.3))
    obj.location = (POST, -0.2, 0)
    proofs.good("drawn beside the post and moved there")
    obj = hit(factor=1.0, curve=False)
    obj.modifiers[0].use_uniform_thickness, obj.modifiers[0].thickness = True, 0.08
    proofs.good("the same thickness everywhere, set by the modifier")

    hit(name="GPencil")
    proofs.bad("no name", *labels)
    hit(BURST[:3] + (None,), (1, 3, 5, 8), end=14)
    proofs.bad("three drawings", SEVERAL)
    hit((BURST[2],) * 5 + (None,), (1, 3, 5, 7, 9, 11))
    drawn = drawing().data.layers["Layer"]
    for frame in (3, 5, 7, 9):
        drawn.frames.remove(frame)
        drawn.frames.copy(1, frame)
    proofs.bad("the same drawing five times", SEVERAL, TIMED, GROWS)
    hit(rays=3)
    proofs.bad("only three lines", SEVERAL)
    hit(frames=(1, 7, 13, 19, 25, 31), end=36)
    proofs.bad("six frames for each drawing", TIMED)
    hit(((0.1, 0.5), (0.12, 0.52), (0.2, 0.55), (0.3, 0.55), (0.4, 0.55), None))
    proofs.bad("large from the start", GROWS)
    hit(BURST[:5], (1, 3, 5, 8, 10), end=12)
    proofs.bad("the last drawing stays", GONE)
    hit(end=250)
    proofs.bad("End is 250", GONE)
    hit(end=9)
    proofs.bad("End is too early", GONE)
    hit(factor=0)
    proofs.bad("no modifier", THICK)
    hit(factor=1.0, curve=False)
    proofs.bad("a modifier that changes nothing", THICK)
    hit().modifiers[0].show_viewport = False
    proofs.bad("the modifier is off", THICK)
    obj = hit()
    for point in obj.data.layers["Layer"].frames[2].drawing.strokes[0].points:
        point.position.y = -0.5 * (point.position.z - 1.2)
    proofs.bad("one line in a turned view", FLAT)
    hit(middle=(1.2, 1.3))
    proofs.bad("at the sword", PLACE)
    hit().location.y = 0.4
    proofs.bad("behind the post", PLACE)
    return proofs


if __name__ == "__main__":
    studio.write_lesson_files(LESSON_ID, make_starter, export, prove, {}, limits=(80_000, 0), near=0.012)
