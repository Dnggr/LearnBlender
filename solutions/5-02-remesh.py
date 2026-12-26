"""Joins and remeshes the duck of lesson 5-02 and the cactus of its exercise, proves the checks and exports the shapes.

Run it with `node scripts/run-blender.mjs solutions/5-02-remesh.py`, then `npm run sync`.
"""

import json
import re
import sys
from pathlib import Path

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

import common  # noqa: E402
import facts  # noqa: E402
import sculpting  # noqa: E402
import studio  # noqa: E402
from replay import Replay  # noqa: E402

LESSON_ID = "5-02-remesh"
COLOR = "#C99A3B"
GREEN = "#5E8C4A"
# The parts of the duck: the middle, half the size on each axis, and how even the ball is.
DUCK = {
    "Body": ((0, 0.1, 0.45), (0.38, 0.55, 0.35), 6),
    "Head": ((0, -0.32, 0.95), (0.25, 0.27, 0.25), 4),
    "Beak": ((0, -0.62, 0.9), (0.13, 0.17, 0.055), 4),
    "Tail": ((0, 0.64, 0.68), (0.13, 0.2, 0.09), 4),
    "Wing.L": ((-0.36, 0.14, 0.5), (0.08, 0.32, 0.19), 4),
    "Wing.R": ((0.36, 0.14, 0.5), (0.08, 0.32, 0.19), 4),
}
CACTUS = {
    "Trunk": ((0, 0, 0.8), (0.22, 0.22, 0.8), 8),
    "Arm.L": ((-0.36, 0, 0.62), (0.27, 0.12, 0.12), 4),
    "Hand.L": ((-0.52, 0, 0.88), (0.12, 0.12, 0.36), 4),
    "Arm.R": ((0.36, 0, 0.86), (0.27, 0.12, 0.12), 4),
    "Hand.R": ((0.52, 0, 1.08), (0.12, 0.12, 0.32), 4),
}


def parts(plan=DUCK, color=COLOR):
    material = bpy.data.materials.new("Clay")
    material.diffuse_color = common.linear_of(color)
    material.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = common.linear_of(color)
    found = []
    for name, (middle, half, cuts) in plan.items():
        obj = sculpting.add_ball(name, cuts, 1, (0, 0, 0))
        for vert in obj.data.vertices:
            vert.co = [vert.co[axis] * half[axis] for axis in range(3)]
        obj.location = middle
        obj.data.materials.append(material)
        found.append(obj)
    bpy.context.view_layer.update()
    return found


def joined(plan=DUCK, name="Duck"):
    """Select all, make the first part the active one, Ctrl + J, F2."""
    found = parts(plan)
    facts.click(found[0])
    for obj in found:
        obj.select_set(True)
    bpy.ops.object.join()
    obj = bpy.context.object
    obj.name = name
    # Join leaves the origin where the first part has it, in the middle of the body.
    return obj


# Where two parts of the duck meet, from the origin in the middle of the body: the neck, and the tail and the wings.
NECK = ((0, -0.3, 0.33), (0.16, -0.12, 0.3), (0, -0.42, 0.4))
SIDES = ((0, 0.36, 0.2), (0.34, 0.0, 0.05), (0.34, 0.2, 0.05))


def soft(obj, places, times=6):
    """Shift over the places where two parts meet: they are the ones that bend inward."""
    clay = sculpting.Clay(obj)
    for at in places:
        clay.smooth(at, 0.26, 0.9, times)
    return seen(clay.put().obj)


def seen(obj):
    return np.array([tuple(obj.matrix_world @ vert.co) for vert in obj.data.vertices])


def export(path):
    common.reset_scene()
    layers = sculpting.Layers(core=(0, 0, 0.6))
    duck, faces, first = joined(), {}, 0
    for name, (_middle, _half, cuts) in DUCK.items():
        # Join puts the parts one after another.
        faces[name.lower().replace(".", "_")] = range(first, first := first + 6 * cuts * cuts)
    layers.add("parts", duck, faces)
    inside = {}
    for layer, voxel in (("coarse", 0.1), ("skin", 0.05)):
        common.reset_scene()
        obj = sculpting.even_skin(joined(), voxel)
        points = layers.add(layer, obj)
        # A little inside the parts, so it can grow where nobody sees it, and the parts can shrink inside it.
        inside[layer] = points + (layers.core - points) * 0.02
    neck, smoothed = soft(obj, NECK), soft(obj, SIDES)
    long_tail = seen(sculpting.Clay(obj).grab((0, 0.7, 0.24), (0, 0.16, 0.05), 0.3).put().obj)
    points = layers.add("even", sculpting.even_skin(obj, 0.05))
    inside["even"] = points + (layers.core - points) * 0.02
    common.reset_scene()
    layers.add("cactus", sculpting.even_skin(joined(CACTUS, "Cactus"), 0.075))
    shapes = {
        "parts": layers.shape(parts=True),
        "parts_coarse": layers.shape(parts=True, coarse=inside["coarse"]),
        "coarse": layers.shape(coarse=True),
        "coarse_skin": layers.shape(coarse=inside["coarse"], skin=True),
        "skin": layers.shape(skin=True),
        "neck": layers.shape(skin=neck),
        "soft": layers.shape(skin=smoothed),
        "long_tail": layers.shape(skin=long_tail),
        "long_even": layers.shape(skin=long_tail, even=inside["even"]),
        "even": layers.shape(even=True),
        "cactus": layers.shape(cactus=True),
    }
    yellow, green = ({"*": {"color": color, "metallic": 0, "roughness": 0.7}} for color in (COLOR, GREEN))
    common.export_build(
        path,
        layers.mesh(),
        shapes,
        layers.groups,
        paints={name: green if name == "cactus" else yellow for name in shapes},
        objects=[*faces, "coarse", "skin", "even", "cactus"],
        smooth=list(shapes),
        clay=list(shapes),
        between={"parts": {"coarse": ["parts_coarse"]}, "coarse": {"skin": ["coarse_skin"]}, "long_tail": {"even": ["long_even"]}},
    )


def cactus(voxel=0.06, plan=CACTUS):
    common.reset_scene()
    obj = joined(plan, "Cactus")
    return sculpting.even_skin(obj, voxel) if voxel else obj


def prove_checks(lesson):
    proofs = studio.Proofs(lesson)
    good, bad = proofs.good, proofs.bad
    cactus()
    good("a cactus")
    cactus(0.03)
    good("with smaller faces")
    facts.click(cactus())
    bpy.ops.object.mode_set(mode="SCULPT")
    good("still in Sculpt Mode")

    cactus(None)
    bad("joined and not remeshed", "The cactus is one skin", "The faces are small")
    common.reset_scene()
    for obj in parts(CACTUS):
        if obj.name == "Trunk":
            obj.name = "Cactus"
    bad("not joined", "The faces are small", "It has an arm")
    cactus(0.1)
    bad("the Voxel Size Blender starts with", "The faces are small")
    cactus(plan={name: part for name, part in CACTUS.items() if name == "Trunk"})
    bad("a trunk without arms", "It has an arm")
    cactus(plan={name: part for name, part in CACTUS.items() if not name.endswith(".R")})
    bad("only one arm", "It has an arm")
    cactus(plan={name: (tuple(value * (2 if axis == 0 and name != "Trunk" else 1) for axis, value in enumerate(middle)), half, cuts) for name, (middle, half, cuts) in CACTUS.items()})
    bad("arms that don't touch the trunk", "The cactus is one skin")
    obj = cactus()
    obj.scale = (1, 1, 1.3)
    bpy.context.view_layer.update()
    bad("a scale that is not applied", "The scale is applied")
    return proofs


def prove_facts(lesson):
    keys = facts.Keys()
    proofs = [
        facts.expect("Ctrl + J", keys.on("Object Mode", "J", ctrl=True), ["object.join"]),
        facts.expect("Ctrl + R in Sculpt Mode", keys.on("Sculpt", "R", ctrl=True), ["sculpt.detail_flood_fill", "object.voxel_remesh"]),
        facts.expect("R in Sculpt Mode", keys.on("Sculpt", "R"), ["sculpt.dyntopo_detail_size_edit", "object.voxel_size_edit"]),
        facts.expect("Join in the Object menu", "Join" in " ".join(facts.menu_rows("VIEW3D_MT_object")), True),
    ]
    panel = (facts.SCRIPTS / "startup/bl_ui/space_view3d_toolbar.py").read_text()
    start = panel.index("class VIEW3D_PT_sculpt_voxel_remesh")
    text = panel[start : panel.index("\nclass ", start + 10)]
    proofs.append(facts.expect("the panel", 'bl_label = "Remesh"' in text and '"remesh_voxel_size"' in text and 'text="Remesh"' in text, True))
    proofs.append(facts.expect("the panel is in the header too", 'popover_group(context=".sculpt_mode"' in (facts.SCRIPTS / "startup/bl_ui/space_view3d.py").read_text(), True))
    facts.load_starter(lesson)
    names = {name.lower().replace(".", "_"): name for name in DUCK}
    proofs.append(common.assert_objects_selected(lesson["steps"][0], names, "step 1, after the button"))
    proofs += prove_steps(lesson)
    obj = fresh()
    proofs.append(facts.expect("Voxel Size at first", round(obj.data.remesh_voxel_size, 3), 0.1))
    proofs.append(facts.expect("its name", type(obj.data).bl_rna.properties["remesh_voxel_size"].name, "Voxel Size"))
    before = len(obj.data.polygons)
    for voxel in (0.1, 0.05):
        mesh = sculpting.even_skin(fresh(), voxel).data
        kinds = {len(face.vertices) for face in mesh.polygons}
        proofs.append(facts.expect(f"faces at Voxel Size {voxel}, corners", kinds, {4}))
        proofs.append(f"faces: {before} before, {len(mesh.polygons)} at {voxel}, smooth: {mesh.polygons[0].use_smooth}")
    return proofs


def prove_steps(lesson):
    """The steps from the starter to the even skin, but for the strokes, which need a window."""
    build = json.loads((common.repo_root() / "lessons" / "assets" / LESSON_ID / "build.json").read_text())
    steps = {step["id"]: step for step in lesson["steps"]}
    facts.load_starter(lesson)
    names = {name.lower().replace(".", "_"): name for name in DUCK}
    lines = []
    view = bpy.context.view_layer.objects

    def click(name, shift=False):
        for obj in view:
            obj.select_set(obj.name == name or shift and obj.select_get())
        view.active = view[name]

    replay = Replay(lesson, build)
    replay.step(2, lambda: (click("Body"), click("Head")))
    lines.append(common.assert_objects_selected(steps["s2"], names, "step 2"))
    replay.step(3, lambda: bpy.ops.object.select_all(action="SELECT"))
    lines.append(common.assert_objects_selected(steps["s3"], names, "step 3"))
    replay.step(4, lambda: click("Body", shift=True))
    lines.append(common.assert_objects_selected(steps["s4"], names, "step 4"))
    replay.step(5, bpy.ops.object.join).step(6, lambda: setattr(bpy.context.object, "name", "Duck"))
    replay.step(7, lambda: bpy.ops.object.mode_set(mode="SCULPT"))
    duck = bpy.context.object
    typed = float(re.search(r"beside Voxel Size, type ([\d.]*\d)", steps["s12"]["text"])[1])
    joined_mesh = duck.data.copy()

    def remesh(number, voxel):
        """In Object Mode, because Remesh in Sculpt Mode needs a window. See `sculpting.even_skin`."""
        bpy.ops.object.mode_set(mode="OBJECT")
        sculpting.even_skin(duck, voxel)
        replay.compare({**steps[number], "mode": "object"})

    remesh("s9", duck.data.remesh_voxel_size)
    # Ctrl + Z.
    duck.data = joined_mesh
    bpy.ops.object.mode_set(mode="SCULPT")
    replay.step(11).step(12)
    remesh("s13", typed)
    replay.step(14, lambda: (bpy.ops.object.mode_set(mode="EDIT"), bpy.ops.mesh.select_mode(type="EDGE"))).step(15, lambda: bpy.ops.object.mode_set(mode="SCULPT"))
    return [*lines, f"Remesh at 0.1 and at {typed:g} gives the shapes of steps 9 and 13", replay.line()]


def fresh():
    common.reset_scene()
    return joined()


def starter():
    common.reset_scene()
    return parts()


if __name__ == "__main__":
    studio.write_lesson_files(LESSON_ID, starter, export, lambda lesson: [*prove_checks(lesson), *prove_facts(lesson)], {}, limits=(1_300_000, 0), near=0.05)
