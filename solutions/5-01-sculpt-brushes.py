"""Sculpts the head of lesson 5-01 and the goblin of its exercise, proves the checks and exports the shapes.

Run it with `node scripts/run-blender.mjs solutions/5-01-sculpt-brushes.py`, then `npm run sync`. The strokes are
those of `sculpting.py`, because Blender can't draw one without a window.
"""

import json
import sys
from pathlib import Path

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

import common  # noqa: E402
import facts  # noqa: E402
import sculpting  # noqa: E402
import studio  # noqa: E402

LESSON_ID = "5-01-sculpt-brushes"
CUTS = 18
CLAY = "#B4694F"


def ball():
    obj = sculpting.add_ball("Clay", CUTS)
    material = bpy.data.materials.new("Clay")
    material.diffuse_color = common.linear_of(CLAY)
    material.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = common.linear_of(CLAY)
    obj.data.materials.append(material)
    return obj


def head(seen=lambda step, clay: None, until=None):
    """The steps. `seen` is called after each stage of the clay."""
    clay = sculpting.Clay(ball())
    at = clay.surface

    def shape():
        clay.grab((0.5, 0, 0.45), (-0.13, 0, 0), 0.55)
        clay.grab((0, -0.35, 0.2), (0, -0.08, -0.14), 0.5)
        clay.grab((0.35, -0.1, 0.2), (-0.05, 0, 0), 0.35)
        clay.grab((0, 0.45, 0.75), (0, 0.06, 0), 0.5)

    def sockets():
        clay.draw([at(0.16, 0.64)], 0.17, -0.13)

    def brow():
        clay.draw([at(0.03, 0.79), at(0.16, 0.82), at(0.28, 0.76)], 0.1, 0.075)

    def nose():
        clay.draw([at(0, 0.72), at(0, 0.52)], 0.1, 0.11)
        seen("ridge", clay)
        clay.grab(at(0, 0.52), (0, -0.09, -0.02), 0.14)

    def mouth():
        clay.draw([at(0, 0.33), at(0.16, 0.36)], 0.07, -0.24, 12)
        seen("mouth_line", clay)
        clay.draw([at(0, 0.25), at(0.09, 0.26)], 0.07, 0.04)
        clay.draw([at(0, 0.41), at(0.09, 0.40)], 0.06, 0.025)

    def cheeks():
        clay.inflate(at(0.27, 0.42), 0.18, 0.04)
        seen("round_cheeks", clay)
        clay.grab(at(0, 0.14), (0, -0.07, -0.02), 0.22)

    def smooth():
        clay.smooth(strength=0.4)

    seen("ball", clay)
    for stage in (shape, sockets, brow, nose, mouth, cheeks, smooth):
        stage()
        seen(stage.__name__, clay)
        if until == stage.__name__:
            break
    return clay.put().obj


def goblin(nose=1.0, ears=1.0, eyes=1.0, mouth=1.0, mirror=True):
    """The exercise. The numbers make a part weaker, for the proofs."""
    clay = sculpting.Clay(ball(), mirror)
    at = clay.surface
    clay.grab((0.5, 0, 0.45), (-0.13, 0, 0), 0.55)
    clay.grab((0, -0.35, 0.2), (0, -0.08, -0.14), 0.5)
    clay.draw([at(0.16, 0.66)], 0.16, -0.13 * eyes)
    clay.draw([at(0.03, 0.80), at(0.16, 0.80), at(0.3, 0.86)], 0.1, 0.09 * eyes)
    if nose:
        clay.grab(at(0, 0.56), (0, -0.12 * nose, 0), 0.2)
        clay.grab(at(0, 0.56), (0, -0.16 * nose, -0.05), 0.16)
    if ears:
        clay.grab((0.44, 0.05, 0.7), (0.18 * ears, 0.05, 0.08), 0.2)
        clay.grab((0.44 + 0.16 * ears, 0.1, 0.76), (0.18 * ears, 0.08, 0.12), 0.14)
    clay.draw([at(0, 0.33), at(0.17, 0.40)], 0.07, -0.2 * mouth, 12)
    return clay.put().obj


def parts_of(stages: dict) -> dict:
    """Each face is in the part whose stroke moved it most, so a part of the page lights up what its brush made."""
    faces = [list(face.vertices) for face in ball().data.polygons]
    order = ["ball", "shape", "sockets", "brow", "nose", "mouth", "cheeks"]
    moved = {}
    for before, after in zip(order, order[1:]):
        points = np.linalg.norm(stages[after] - stages[before], axis=1)
        moved[after] = np.array([points[face].mean() for face in faces])
    groups = {name: [] for name in ("sockets", "brow", "nose", "mouth", "cheeks", "skull")}
    for number in range(len(faces)):
        best = max(("sockets", "brow", "nose", "mouth", "cheeks"), key=lambda name: moved[name][number])
        groups[best if moved[best][number] > 0.02 else "skull"].append(number)
    return groups


def export(path):
    common.reset_scene()
    stages = {}
    head(lambda step, clay: stages.update({step: clay.points.copy()}))
    # What is pulled in the front view goes sideways, up or down. The way to the front and to the back comes in the side view.
    stages["front_shape"] = stages["shape"].copy()
    stages["front_shape"][:, 1] = stages["ball"][:, 1]
    groups = parts_of(stages)
    common.reset_scene()
    stages["goblin"] = sculpting.Clay(goblin()).points
    common.reset_scene()
    paint = {"*": {"color": CLAY, "metallic": 0, "roughness": 0.7}}
    common.export_build(
        path,
        ball().data,
        {name: [tuple(point) for point in points] for name, points in stages.items()},
        groups,
        paints={name: paint for name in stages},
        smooth=list(stages),
        clay=list(stages),
    )


def prove_checks(lesson):
    proofs = studio.Proofs(lesson)
    good, bad = proofs.good, proofs.bad

    def on(make, **more):
        common.reset_scene()
        obj = make(**more)
        bpy.context.view_layer.update()
        return obj

    on(goblin)
    good("a goblin")
    obj = on(goblin, nose=0.75, ears=0.7, eyes=0.7)
    good("a goblin with smaller strokes")
    facts.click(obj)
    bpy.ops.object.mode_set(mode="SCULPT")
    good("still in Sculpt Mode")
    obj = on(goblin)
    obj.location, obj.scale = (3, 1, 0), (2, 2, 2)
    good("moved and larger")

    on(ball)
    bad("the ball of the starter", "The nose", "The left eye", "The right eye", "The mouth", "The right ear", "The left ear", "The head is")
    on(head)
    bad("the head of the steps", "The nose", "The right ear", "The left ear", "The head is")
    on(goblin, nose=0)
    bad("no nose", "The nose")
    on(goblin, ears=0)
    bad("no ears", "The right ear", "The left ear", "The head is")
    on(goblin, eyes=0)
    bad("no eye sockets and no brow", "The left eye", "The right eye")
    on(goblin, mouth=0)
    bad("no mouth", "The mouth")
    on(goblin, mirror=False)
    bad("Symmetry was off", "Both halves", "The left eye", "The left ear")
    obj = on(goblin)
    clay = sculpting.Clay(obj)
    clay.points *= (1, -1, 1)
    clay.put()
    obj.data.flip_normals()
    bad("a face on the back", "The nose", "The left eye", "The right eye", "The mouth")
    return proofs


def prove_facts(lesson):
    keys = facts.Keys()
    brushes = {}
    for _name, event, options in (item[:3] for item in keys._items["Sculpt"] if item[0] == "brush.asset_activate"):
        held = "Shift + " if event.get("shift") else ""
        brushes[held + event["type"]] = dict(options["properties"])["relative_asset_identifier"].split("/Brush/")[1]
    wanted = {"G": "Grab", "V": "Draw", "S": "Smooth", "I": "Inflate/Deflate", "Shift + C": "Crease Polish"}
    text = " ".join(step["text"] for step in lesson["steps"])
    proofs = []
    for key, brush in wanted.items():
        proofs.append(facts.expect(f"{key} in Sculpt Mode", brushes[key], brush))
        if brush not in text:
            common.fail(f"the steps don't say {brush}")
        used = [step for step in lesson["steps"] if step.get("key") == key]
        if not used:
            common.fail(f"no step has the key {key}")
    strokes = [
        ({}, {}), ({"ctrl": True}, {"mode": "INVERT"}), ({"shift": True}, {"brush_toggle": "SMOOTH"}),
    ]
    found = [(item[1], dict((item[2] or {}).get("properties", ()))) for item in keys._items["Sculpt"] if item[0] == "sculpt.brush_stroke"]
    for held, does in strokes:
        proofs.append(facts.expect(f"a stroke with {list(held) or 'nothing'} held", ({"type": "LEFTMOUSE", "value": "PRESS", **held}, does) in found, True))
    radial = [(item[1].get("shift", False), dict(item[2]["properties"])["data_path_primary"].rsplit(".", 1)[1]) for item in keys._items["Sculpt"] if item[0] == "wm.radial_control" and item[1]["type"] == "F" and not item[1].get("ctrl")]
    proofs.append(facts.expect("F and Shift + F", sorted(radial), [(False, "size"), (True, "strength")]))
    proofs.append(facts.expect("Ctrl + Tab", keys.on("Object Non-modal", "TAB", ctrl=True), ["view3d.object_mode_pie_or_toggle"]))
    modes = {item.identifier: item.name for item in bpy.types.Object.bl_rna.properties["mode"].enum_items}
    proofs.append(facts.expect("the name of the mode", modes["SCULPT"], "Sculpt Mode"))
    header = (facts.SCRIPTS / "startup/bl_ui/space_view3d.py").read_text()
    proofs.append(facts.expect("the X in the header", 'sub.prop(ob, "use_mesh_mirror_x", text="X", toggle=True)' in header, True))
    panel = (facts.SCRIPTS / "startup/bl_ui/space_view3d_toolbar.py").read_text()
    proofs.append(facts.expect("Symmetrize in the panel behind the arrow", 'layout.operator("sculpt.symmetrize")' in panel and "VIEW3D_PT_sculpt_symmetry_for_topbar" in header, True))
    common.reset_scene()
    obj = ball()
    facts.click(obj)
    bpy.ops.object.mode_set(mode="SCULPT")
    proofs.append(facts.expect("Symmetry X when Sculpt Mode opens", obj.use_mesh_mirror_x, False))
    proofs.append(facts.expect("the brush when Sculpt Mode opens", bpy.context.tool_settings.sculpt.brush.name, "Draw"))
    return proofs


def starter():
    common.reset_scene()
    return [ball()]


if __name__ == "__main__":
    studio.write_lesson_files(LESSON_ID, starter, export, lambda lesson: [*prove_checks(lesson), *prove_facts(lesson)], {}, limits=(640_000, 0), near=0.05)
