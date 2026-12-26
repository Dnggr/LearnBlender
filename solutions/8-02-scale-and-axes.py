"""Makes the chest of lesson 8-02 the right size, turns it to the front as the steps do, exports it and proves the checks.

Run it with `node scripts/run-blender.mjs solutions/8-02-scale-and-axes.py`, then `npm run sync`.
"""

import math
import sys
from pathlib import Path
from types import SimpleNamespace

import bmesh
import bpy
from bl_operators.presets import AddPresetOperator
from mathutils import Matrix

sys.path.insert(0, str(Path(__file__).resolve().parent))

import animating  # noqa: E402
import animator  # noqa: E402
import common  # noqa: E402
import facts  # noqa: E402
import shipping  # noqa: E402
import studio  # noqa: E402

LESSON_ID = "8-02-scale-and-axes"
FILE = "signpost.fbx"
TOO_BIG = 2
LONG, DEEP, BODY, LID = 0.9, 0.55, 0.36, 0.2
WOOD, IRON, GOLD = {"color": "#8A5A32"}, {"color": "#5F6570", "roughness": 0.5}, {"color": "#D9A441", "roughness": 0.35}
SIGN = {"color": "#E8D9B0"}


def painted(obj, paints: dict, pick):
    """Gives each face the material that `pick` names for its place and its direction."""
    obj.data.materials.clear()
    for name, paint in paints.items():
        obj.data.materials.append(studio._material(name, paint["color"], paint.get("roughness", 0.7)))
    for face in obj.data.polygons:
        face.material_index = list(paints).index(pick(face))
    return obj


def chest():
    """A treasure chest with its origin under it. The lock looks to the front."""
    bm = bmesh.new()
    x, y = LONG / 2, DEEP / 2
    animating.box(bm, (-x, -y, 0), (x, y, BODY))
    arch = [(math.cos(turn * math.pi / 6) * y, BODY + 0.005 + math.sin(turn * math.pi / 6) * LID) for turn in range(7)]
    ends = [[bm.verts.new((side, across, up)) for across, up in arch] for side in (-x, x)]
    for one, other in zip(range(7), [*range(1, 7), 0]):
        bm.faces.new((ends[0][one], ends[0][other], ends[1][other], ends[1][one]))
    bm.faces.new(ends[0])
    bm.faces.new(ends[1])
    for side in (-0.3, 0.3):
        animating.box(bm, (side - 0.03, -y - 0.012, 0.02), (side + 0.03, -y + 0.02, BODY))
    animating.box(bm, (-0.08, -y - 0.035, BODY - 0.13), (0.08, -y + 0.02, BODY + 0.05))
    obj = animating.made("Chest", bm, WOOD)
    # The boxes were added one after the other: the body, the lid, two bands and the lock.
    lid = 6 + 9
    parts = {number: "Iron" for number in range(lid, lid + 12)} | {number: "Lock" for number in range(lid + 12, lid + 18)}
    return painted(obj, {"Wood": WOOD, "Iron": IRON, "Lock": GOLD}, lambda face: parts.get(face.index, "Wood"))


def start():
    """As somebody left it: two times too big, and with the lock to the right."""
    obj = chest()
    obj.data.transform(Matrix.Scale(TOO_BIG, 4) @ Matrix.Rotation(math.radians(90), 4, "Z"))
    bm = bmesh.new()
    animating.box(bm, (-0.22, -0.13, 0), (0.22, 0.13, 1.8))
    person = animating.made("Person", bm, {"color": "#8D9099"})
    person.location = (-1.25, -0.2, 0)
    bpy.context.view_layer.update()
    return obj


def small():
    obj = start()
    facts.click(obj)
    with facts.in_viewport():
        bpy.ops.transform.resize(value=(0.5, 0.5, 0.5))
    bpy.context.view_layer.update()
    return obj


def turned(apply=True):
    obj = small()
    facts.click(obj)
    with facts.in_viewport():
        bpy.ops.transform.rotate(value=math.radians(-90), orient_axis="Z", constraint_axis=(False, False, True))  # R, Z, -90
    bpy.context.view_layer.update()
    if apply:
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
        bpy.context.view_layer.update()
    return obj


def signpost(high=1.8, turn=0.0, name="Signpost"):
    """The answer to the exercise: a post with a board. The side with the writing has the material Front."""
    bm = bmesh.new()
    animating.box(bm, (-0.06, -0.05, 0), (0.06, 0.05, high))
    animating.box(bm, (-0.5, -0.09, high - 0.5), (0.5, -0.05, high - 0.1))
    animating.box(bm, (-0.36, -0.1, high - 0.26), (0.36, -0.09, high - 0.22))
    animating.box(bm, (-0.36, -0.1, high - 0.38), (0.16, -0.09, high - 0.34))
    obj = animating.made(name, bm, WOOD)
    painted(obj, {"Wood": WOOD, "Front": SIGN, "Letters": IRON}, lambda face: "Letters" if face.index >= 12 else "Front" if face.index >= 6 and face.normal.y < -0.9 else "Wood")
    obj.data.transform(Matrix.Rotation(math.radians(turn), 4, "Z"))
    bpy.context.view_layer.update()
    return obj


STAGES = {"start": start, "small": small, "front": turned, "unity": chest, "own": signpost}
PARTS = {
    "wood": ("Chest", lambda _at, _normal, slot: slot == 0),
    "iron": ("Chest", lambda _at, _normal, slot: slot == 1),
    "lock": ("Chest", lambda _at, _normal, slot: slot == 2),
    "person": "Person",
    "post": ("Signpost", lambda _at, _normal, slot: slot == 0),
    "sign": ("Signpost", lambda _at, _normal, slot: slot == 1),
    "letters": ("Signpost", lambda _at, _normal, slot: slot == 2),
}
PAINTS = {"wood": WOOD, "iron": IRON, "lock": GOLD, "person": {"color": "#8D9099"}, "post": WOOD, "sign": SIGN, "letters": IRON}


def export(path):
    shipping.export(path, STAGES, PARTS, PAINTS)


def starter():
    common.reset_scene()
    start()
    return [bpy.data.objects["Chest"], bpy.data.objects["Person"]]


def prove_checks(lesson):
    proofs = studio.Proofs(lesson)
    good, bad = proofs.good, proofs.bad
    steps = {step["id"]: step for step in lesson["steps"]}
    for number, make in (("s2", small), ("s3", lambda: turned(apply=False)), ("s4", turned)):
        common.reset_scene()
        make()
        print(" ", common.assert_objects_selected(steps[number], {"chest": "Chest", "person": "Person"}, f"step {number}"))

    def scene(**options):
        common.reset_scene()
        return signpost(**options)

    with shipping.folder() as ship:
        scene()
        ship(FILE, ["Signpost"], **shipping.PROP)
        good("the signpost of the picture")
        ship(FILE, ["Signpost"], **{**shipping.PROP, "apply_scale_options": "FBX_SCALE_UNITS"})
        good("FBX Units Scale does the same")
        ship(FILE, ["Signpost"])
        bad("the settings that Blender starts with", "In the file its scale", "In the file it is not turned")
        ship(FILE, ["Signpost"], apply_scale_options="FBX_SCALE_ALL")
        bad("without Apply Transform", "In the file it is not turned")
        ship(FILE, ["Signpost"], **shipping.PROP, global_scale=0.01)
        bad("Scale was changed", "In the file its scale", "The file is up to date")
        scene(turn=180)
        ship(FILE, ["Signpost"], **shipping.PROP)
        bad("the board looks to the back", "The board looks")
        scene(turn=180)
        ship(FILE, ["Signpost"], **shipping.PROP)
        for vert in bpy.data.objects["Signpost"].data.vertices:
            vert.co.x, vert.co.y = -vert.co.x, -vert.co.y
        bad("turned to the front after the export", "The file is up to date")
        scene()
        camera = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
        camera.rotation_euler = (1, 0, 1)
        bpy.context.scene.collection.objects.link(camera)
        ship(FILE, **shipping.PROP)
        bad("without Selected Objects", "The file holds the signpost")
        scene(high=18)
        ship(FILE, ["Signpost"], **shipping.PROP)
        bad("ten times too tall", "It is as tall")
        obj = scene()
        obj.rotation_euler.z = 0.5
        ship(FILE, ["Signpost"], **shipping.PROP)
        bad("turned and not applied", "The board looks", "In the file it is not turned")
        obj = scene()
        obj.scale = (1.1, 1.1, 1.1)
        ship(FILE, ["Signpost"], **shipping.PROP)
        bad("a scale that is not applied", "The scale is applied", "In the file its scale")
    return proofs


def prove_facts(lesson):
    from blearn import fbx_rules

    lines = []
    common.reset_scene()
    chest()
    with shipping.folder() as ship:
        ship("chest.fbx", ["Chest"], **shipping.PROP)
        path = str(Path(bpy.data.filepath).parent / "chest.fbx")
        from io_scene_fbx import parse_fbx

        root, _version = parse_fbx.parse(path)
        things = next(part for part in root.elems if part.id == b"Objects").elems
        points = next(part.props[0] for shape in things if shape.id == b"Geometry" for part in shape.elems if part.id == b"Vertices")
        # The lock stands out by 3.5 cm on one side only: that side is the front.
        lines.append(facts.expect("the lock looks along +Z in the file, and the floor is at Y = 0", ([round(max(points[2::3]), 3), round(-min(points[2::3]), 3)], round(min(points[1::3]), 3)), ([round(DEEP / 2 + 0.035, 3), DEEP / 2], 0.0)))
        lines.append(facts.expect("how many centimeters 1 is in the file", round(fbx_rules._File(path).unit), 100))
    settings = bpy.ops.export_scene.fbx.get_rna_type().properties
    kept = AddPresetOperator.preset_values.fget(SimpleNamespace(operator="EXPORT_SCENE_OT_fbx"))
    lines += [
        animator.assert_transforms(lesson),
        # The path is written into the preset too, but the open window keeps its own folder and name (seen in 5.2.6).
        facts.expect("a preset also writes", [name for name in ("op.use_selection", "op.filepath") if name in kept], ["op.use_selection", "op.filepath"]),
        facts.expect("the settings", [settings[name].name for name in ("apply_scale_options", "bake_space_transform", "axis_forward", "axis_up")], ["Apply Scalings", "Apply Transform", "Forward", "Up"]),
        facts.expect("their first values", [settings[name].default for name in ("apply_scale_options", "bake_space_transform", "axis_forward", "axis_up")], ["FBX_SCALE_NONE", False, "-Z", "Y"]),
        facts.expect("the choice FBX All", settings["apply_scale_options"].enum_items["FBX_SCALE_ALL"].name, "FBX All"),
        facts.expect("the presets", bpy.types.WM_MT_operator_presets.bl_label, "Operator Presets"),
        facts.expect("Ctrl + A has Rotation & Scale", "Rotation & Scale" in facts.menu_rows("VIEW3D_MT_object_apply"), True),
    ]
    common.reset_scene()
    lines.append(f"the chest is {[round(value, 2) for value in start().dimensions]} m at the start, and {[round(value, 2) for value in small().dimensions]} after S, 0.5")
    return lines


if __name__ == "__main__":
    studio.write_lesson_files(LESSON_ID, starter, export, lambda lesson: [*prove_checks(lesson), *prove_facts(lesson), shipping.prove_window(lesson, {"use_selection": True, **shipping.PROP})], {}, limits=(80_000, 0), near=0.02)
