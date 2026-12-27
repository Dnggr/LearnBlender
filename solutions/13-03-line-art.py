"""Gives the fighter comic lines as the steps of 13-03 do, and the brazier too, proves the checks and renders the pictures.

Run it with `node scripts/run-blender.mjs solutions/13-03-line-art.py`, then `npm run sync`. With `--no-renders` the
pictures stay as they are.
"""

import math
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

LESSON_ID = "13-03-line-art"
HERO = ("Fighter", "Sword", "Shield")
TURN = -60
CAMERA, CAMERA_TURN, LENS = (0.2, -5.6, 1.0), (90, 0, 0), 50
BRAZIER = (1.35, 0.9, 0)
INK, SOFT_INK, PAPER = "#24140E", "#4A3B36", "#F2D9A0"
THIN, THICK = 0.01, 0.02
SHORT = 0.035  # a line of the site is longer than this, so the build stays small
MARGIN = 0.012  # how far a line stands before the edge it follows, on the site


def starter() -> list:
    """The fighter in the middle of a blow, a brazier behind it and a camera. The bones are hidden: this lesson does not use them."""
    common.reset_scene()
    rig = rigging.complete()
    acting.pose(rig, **dict(acting.BLOW)[12])
    rig.rotation_euler.z = math.radians(TURN)
    rig.hide_viewport = True
    brazier = studio.add_brazier()
    brazier.location = BRAZIER
    camera = studio.add_camera(CAMERA, CAMERA_TURN, LENS)
    bpy.context.view_layer.update()
    return [bpy.data.objects[name] for name in ("Rig", *HERO)] + [brazier, camera]


def load():
    """A, Delete in a new file, and Load starter file. The camera of a starter becomes the active one."""
    facts.load_starter({"id": LESSON_ID, "starter": "starter.blend"})
    for name in ("Camera", "Light"):
        bpy.data.objects.remove(bpy.data.objects[name])
    camera = next(obj for obj in bpy.data.objects if obj.type == "CAMERA")
    camera.name = "Camera"
    bpy.context.scene.camera = camera
    bpy.context.view_layer.update()


def collect():
    """M > New Collection, with the name Hero."""
    held = bpy.data.collections.new("Hero")
    bpy.context.scene.collection.children.link(held)
    for name in HERO:
        obj = bpy.data.objects[name]
        for old in list(obj.users_collection):
            old.objects.unlink(obj)
        held.objects.link(obj)


def add_lines(of: str = "Fighter", name: str = "Lines", kind: str = "LINEART_OBJECT"):
    """Shift + A > Grease Pencil > Object Line Art, then F2."""
    facts.click(bpy.data.objects[of])
    bpy.ops.object.grease_pencil_add(type=kind)
    obj = bpy.context.object
    obj.name = name
    return obj


def art(number: int = 0, name: str = "Lines"):
    return bpy.data.objects[name].modifiers[number]


def tick(number: int = 0, name: str = "Lines", **kinds):
    for kind, on in kinds.items():
        setattr(art(number, name), f"use_{kind}", on)


def from_hero():
    art().source_type, art().source_collection = "COLLECTION", bpy.data.collections["Hero"]


def color(code: str, name: str = "Lines"):
    bpy.data.objects[name].active_material.grease_pencil.color = common.linear_of(code)


def second():
    """Duplicate in the menu of the modifier."""
    facts.click(bpy.data.objects["Lines"])
    bpy.ops.object.modifier_copy(modifier=art().name)
    art(1).use_cache = True
    art(0).show_expanded = False


def outside():
    tick(1, crease=False, intersection=False, material=False)
    art(1).radius = THICK


def inside():
    tick(0, contour=False)
    art(0).show_expanded, art(1).show_expanded = True, False


def flat():
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.display.shading.light, scene.display.shading.color_type = "FLAT", "MATERIAL"


def paper():
    scene = bpy.context.scene
    scene.world = scene.world or bpy.data.worlds.new("World")
    scene.world.color = common.linear_of(PAPER)[:3]


WALK = (
    ("s1", load, "start"),
    ("s2", lambda: None, "start"),
    ("s3", collect, "start"),
    ("s4", add_lines, "start"),
    ("s5", lambda: setattr(art(), "radius", THIN), "start"),
    ("s6", from_hero, "lines"),
    ("s7", lambda: tick(crease=False, intersection=False), "lines"),
    ("s8", lambda: tick(material=True), "lines"),
    ("s9", lambda: tick(crease=True, intersection=True), "lines"),
    ("s10", lambda: color(INK), "lines"),
    ("s11", lambda: None, "lines"),
    ("s12", lambda: None, "lines"),
    ("s13", second, "lines"),
    ("s14", outside, "lines"),
    ("s15", inside, "lines"),
    ("s16", flat, "lines"),
    ("s17", paper, "lines"),
    ("s18", lambda: None, "lines"),
)


def walk(until: str = "s18", after=lambda _step, _shape: None):
    for step, do, shape in WALK:
        do()
        bpy.context.view_layer.update()
        after(step, shape)
        if step == until:
            return


def lines_of_brazier(radius=THIN, code: str | None = SOFT_INK, kinds=("contour", "material"), name="Brazier Lines", of="Brazier", loose=False):
    obj = add_lines(of, name)
    for kind in ("contour", "crease", "intersection", "material"):
        tick(0, name, **{kind: kind in kinds})
    art(0, name).radius = radius
    if code:
        color(code, name)
    bpy.context.view_layer.update()
    return obj


# The shapes for the site: the evaluated strokes as ribbons that look at the camera.


def _simple(points: list, by: float) -> list:
    """The numbers of the points that a line needs. Those on the straight way between two others can go."""
    kept, stack = {0, len(points) - 1}, [(0, len(points) - 1)]
    while stack:
        first, last = stack.pop()
        way = points[last] - points[first]
        far = [(points[i] - points[first] - way * ((points[i] - points[first]).dot(way) / max(way.length_squared, 1e-9))).length for i in range(first + 1, last)]
        if far and max(far) > by:
            middle = first + 1 + far.index(max(far))
            kept.add(middle)
            stack += [(first, middle), (middle, last)]
    return sorted(kept)


def ribbons(obj, by: float = 0.008, short: float = SHORT) -> list:
    """For each stroke the two sides of a ribbon, a little before the model as the camera sees it."""
    eye = bpy.context.scene.camera.matrix_world.translation
    found = []
    for lines in pencil.shown_strokes(obj).values():
        for one in lines:
            if one["strength"] < 0.5:
                continue
            points = [*one["points"], one["points"][0]] if one["closed"] else one["points"]
            thick = [*one["thickness"], one["thickness"][0]] if one["closed"] else one["thickness"]
            keep = _simple(points, by)
            points, thick = [points[i] for i in keep], [thick[i] for i in keep]
            if sum((end - start).length for start, end in zip(points, points[1:])) < short:
                continue
            sides = []
            for i, point in enumerate(points):
                look = (eye - point).normalized()
                ways = [way.normalized() for way in (points[i] - points[i - 1] if i else None, points[i + 1] - points[i] if i < len(points) - 1 else None) if way is not None and way.length > 1e-6]
                way = ways[0] + ways[-1] if (ways[0] + ways[-1]).length > 0.2 else ways[0]
                side = look.cross(way).normalized() * thick[i] / 2 * min(1.4, 1 / max(0.3, way.normalized().dot(ways[0])))
                sides += [pencil._short(point + look * MARGIN + side), pencil._short(point + look * MARGIN - side)]
            found.append(sides)
    return found


def places_of(name: str) -> list:
    """The points of a mesh as its pose shows them, in the world."""
    obj = bpy.data.objects[name]
    shown = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    return [pencil._short(shown.matrix_world @ vert.co) for vert in shown.data.vertices]


def export(path):
    """Two sets of ribbons for the fighter, the outline and the lines inside, and one for the brazier. Each is a point when it is not there."""
    load()
    collect()
    add_lines()
    from_hero()
    second()
    outside()
    tick(0, contour=False, material=True)
    art().radius = THIN
    lines_of_brazier()
    sets = {}
    for group, name, shown in (("outline", "Lines", 1), ("inside", "Lines", 0), ("soft", "Brazier Lines", 0)):
        # The cache of the second modifier comes from the first one, so both stay on and one makes no lines.
        for number, one in enumerate(bpy.data.objects[name].modifiers):
            one.opacity = float(number == shown)
        bpy.context.view_layer.update()
        sets[group] = ribbons(bpy.data.objects[name])

    faces, groups, places, paints = [], {}, [], {}
    for name in (*HERO, "Brazier"):
        mesh = bpy.data.objects[name].data
        for face in mesh.polygons:
            material = mesh.materials[face.material_index]
            group = material.name.lower() if material.name.lower() not in ("sword", "shield") else name.lower()
            groups.setdefault(group, []).append(len(faces))
            paints[group] = {"color": common.hex_of(material.diffuse_color), "metallic": 0, "roughness": 1}
            faces.append(tuple(len(places) + vertex for vertex in face.vertices))
        places += places_of(name)
    middle = {"outline": (0.0, 0.0, 1.0), "inside": (0.0, 0.0, 1.0), "soft": (1.4, 0.9, 0.5)}
    fighter = {group: sets[group] for group in ("outline", "inside")}
    shown = {"start": {}, "lines": fighter, "both": sets}
    shapes = {shape: list(places) for shape in shown}
    start = len(places)
    for group, lines in sets.items():
        groups[group] = []
        for number, sides in enumerate(lines):
            for i in range(len(sides) // 2 - 1):
                a = start + 2 * i
                groups[group].append(len(faces))
                faces.append((a, a + 1, a + 3, a + 2))
            start += len(sides)
            for shape, there in shown.items():
                shapes[shape] += there[group][number] if group in there else [middle[group]] * len(sides)
    mesh = bpy.data.meshes.new("Comic")
    mesh.from_pydata(shapes["both"], [], faces)
    ink = lambda code: {"color": code, "metallic": 0, "roughness": 1}  # noqa: E731
    looks = {shape: {**paints, "outline": ink(INK), "inside": ink(INK), "soft": ink(SOFT_INK)} for shape in shapes}
    body = [group for group in groups if group not in ("sword", "shield", "iron", "bronze", "embers", *sets)]
    common.export_build(
        path, mesh, shapes, groups, paints=looks, clay_groups=[*sets],
        objects={"fighter": body, "sword": ["sword"], "shield": ["shield"], "brazier": ["iron", "bronze", "embers"], "lines": ["outline", "inside"], "brazier_lines": ["soft"]},
    )  # fmt: skip
    print("points", start, "of them bodies", len(places), "faces", len(faces))


# The pictures. Until the engine is Workbench they are what the viewport shows.


def picture(until: str, more=lambda: None):
    def make():
        load()
        walk_from(until)
        more()
        scene = bpy.context.scene
        for obj in bpy.context.selected_objects:
            obj.select_set(False)
        if scene.render.engine != "BLENDER_WORKBENCH":
            scene.world = scene.world or bpy.data.worlds.new("World")
            scene.world.color = common.linear_of("#404040")[:3]
        scene.view_settings.view_transform = "AgX" if scene.render.engine == "BLENDER_WORKBENCH" else "Standard"
        return {"engine": "BLENDER_WORKBENCH", "size": (800, 450), "quality": 80}

    return make


def walk_from(until: str):
    for step, do, _shape in WALK[1:]:
        do()
        bpy.context.view_layer.update()
        if step == until:
            return


RENDERS = {
    "body": picture("s5"), "hero": picture("s6"), "contour": picture("s7"), "borders": picture("s8"), "inside": picture("s9"),
    "thick": picture("s15"), "flat": picture("s16"), "final": picture("s17"), "both": picture("s17", lines_of_brazier),
}  # fmt: skip


# The proofs


def prove_steps(lesson) -> list:
    steps = {step["id"]: step for step in lesson["steps"]}
    shown = panels.Follow(lesson)

    def look(name, shape):
        step = steps[name]
        if step["model"] != shape:
            common.fail(f"step {name} shows {step['model']}, and the walk is at {shape}")
        shown.seen(name)

    walk(after=look)
    lines = bpy.data.objects["Lines"]
    seen = [sum(len(one["points"]) for one in part) for part in pencil.shown_strokes(lines).values()]
    start = time.perf_counter()
    lines.update_tag()
    art().radius = THIN
    bpy.context.view_layer.update()
    took = time.perf_counter() - start
    if took > 0.5:
        common.fail(f"the lines need {took:.2f} s")
    return [facts.expect("the kinds of the two modifiers", [[kind for kind in ("contour", "crease", "intersection", "material") if getattr(one, f"use_{kind}")] for one in lines.modifiers], [["crease", "intersection", "material"], ["contour"]]), f"points of the lines: {seen}, made in {took * 1000:.0f} ms", shown.done()]


def prove_checks(lesson) -> list:
    proofs = studio.Proofs(lesson)
    labels = [check["label"] for check in lesson["checks"]]
    THERE, FROM, DRAWS, KINDS, CALM, WIDE, SOFT, SAVED = labels
    with studio.saved_with_picture((1920, 1080)) as save:

        def ready(steps=True):
            """The scene at the end of the steps, or the starter alone, without an answer to the exercise."""
            load()
            if steps:
                walk_from("s18")

        def scene(steps=True, picture=(1920, 1080), after=None, **how):
            ready(steps)
            lines_of_brazier(**how)
            if after:
                after()
            bpy.context.view_layer.update()
            save(picture or (1, 1), picture=bool(picture))

        name = "Brazier Lines"
        scene()
        frame = bpy.context.scene.frame_current
        start = time.perf_counter()
        proofs.good("as the hints say")
        took = time.perf_counter() - start
        if took > 1.5 or bpy.context.scene.frame_current != frame:
            common.fail(f"the checks took {took:.1f} s")
        scene(steps=False, radius=0.006, code="#30405A")
        proofs.good("blue ink, right after the starter")

        def by_collection():
            held = bpy.data.collections.new("Back")
            bpy.context.scene.collection.children.link(held)
            held.objects.link(bpy.data.objects["Brazier"])
            art(0, name).source_type, art(0, name).source_collection = "COLLECTION", held

        scene(after=by_collection)
        proofs.good("the brazier in a collection of its own")

        def two():
            facts.click(bpy.data.objects[name])
            bpy.ops.object.modifier_copy(modifier=art(0, name).name)
            tick(0, name, material=False)
            tick(1, name, contour=False)
            art(1, name).radius = 0.005

        scene(after=two)
        proofs.good("two modifiers, one for each kind of line")

        def moved():
            bpy.context.scene.camera.location = (0.8, -7.0, 1.6)
            bpy.context.scene.camera.rotation_euler = (math.radians(84), 0, 0)
            bpy.context.scene.frame_set(20)

        scene(after=moved, picture=(1280, 720))
        proofs.good("another camera, a smaller picture, frame 20")
        scene(radius=0.0025, after=lambda: setattr(bpy.data.objects[name].modifiers.new("Thickness", "GREASE_PENCIL_THICKNESS"), "thickness_factor", 3.0))
        proofs.good("made thicker by a Thickness modifier")

        ready()
        save()
        proofs.bad("the steps alone", *labels[:-1])
        ready()
        bpy.data.objects["Lines"].name = name
        save()
        proofs.bad("the lines of the fighter with the new name", FROM, CALM)
        scene(name="LineArt")
        proofs.bad("no name", *labels[:-1])
        ready()
        pencil.add_drawing(name)
        save()
        proofs.bad("a blank drawing", *labels[1:-1])
        scene(of="Fighter")
        proofs.bad("made for the fighter", FROM)
        scene(after=lambda: setattr(art(0, name), "source_type", "SCENE"))
        proofs.bad("Scene Line Art", FROM)
        scene(after=lambda: setattr(art(0, name), "source_object", None))
        proofs.bad("the field Object is empty", FROM, DRAWS, WIDE)
        scene(after=lambda: setattr(art(0, name), "target_layer", ""))
        proofs.bad("no layer", DRAWS, WIDE)
        scene(after=lambda: setattr(art(0, name), "show_render", False))
        proofs.bad("not in the render", *labels[1:-1])
        scene(after=lambda: setattr(bpy.context.scene, "camera", None))
        proofs.bad("no camera", DRAWS, WIDE)
        scene(after=lambda: setattr(bpy.context.scene.camera, "rotation_euler", (math.radians(90), 0, math.radians(180))))
        proofs.bad("the camera looks away", DRAWS, WIDE)
        scene(kinds=("material",))
        proofs.bad("no outline", KINDS)
        scene(kinds=("contour",))
        proofs.bad("only the outline", KINDS)
        scene(kinds=("contour", "crease", "material"))
        proofs.bad("each edge has a line", CALM)
        scene(radius=0.0025)
        proofs.bad("the thickness that it has at first", WIDE)
        scene(radius=0.025)
        proofs.bad("very thick", WIDE)
        scene(code=None)
        proofs.bad("black", SOFT)
        scene(code="#D8C8B0")
        proofs.bad("pale", SOFT)
        scene(picture=None)
        proofs.bad("no picture", SAVED)
        scene(picture=(640, 360))
        proofs.bad("a small picture", SAVED)
    return proofs


if __name__ == "__main__":
    studio.write_lesson_files(LESSON_ID, starter, export, lambda lesson: [*prove_steps(lesson), *prove_checks(lesson)], RENDERS, limits=(80_000, 12_000), near=0.03)
