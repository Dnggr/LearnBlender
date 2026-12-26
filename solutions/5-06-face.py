"""Builds the head of lesson 5-06 and the ogre of its exercise, proves the checks and exports both.

Run it with `node scripts/run-blender.mjs solutions/5-06-face.py`, then `npm run sync`.
"""

import re
import sys
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))

import common  # noqa: E402
import facts  # noqa: E402
import heads  # noqa: E402
import sculpting  # noqa: E402
import studio  # noqa: E402

LESSON_ID = "5-06-face"
BLACK, GREY = "#16181D", "#8E929C"


def smooth_of(obj, name):
    facts.click(obj)
    bpy.ops.object.subdivision_set(level=2, relative=False)
    graph = bpy.context.evaluated_depsgraph_get()
    made = bpy.data.objects.new(name, bpy.data.meshes.new_from_object(obj.evaluated_get(graph)))
    made.location = obj.location
    bpy.context.scene.collection.objects.link(made)
    obj.modifiers.clear()
    bpy.context.view_layer.update()
    return made


def export(path):
    common.reset_scene()
    grown = heads.head(heads.HEAD)
    head = grown.mesh("ears")
    skin = smooth_of(head, "Skin")
    ogre = heads.head(heads.OGRE, "Ogre").obj
    layers = sculpting.Layers()
    middle = (0, 0, 1.2)
    layers.add("head", head, grown.groups, core=middle)
    # Two objects in Blender: the first eyeball, and the copy that Shift + D makes.
    balls = heads.eyeballs(heads.HEAD)
    sides = {"eye_first": [], "eye_copy": []}
    for face in balls.data.polygons:
        sides["eye_first" if face.center.x > 0 else "eye_copy"].append(face.index)
    layers.add("eyeballs", balls, sides, core=middle)
    layers.add("skin", skin, core=middle)
    layers.add("ogre", ogre, core=middle)
    balls = heads.eyeballs(heads.OGRE, "OgreEyes")
    balls.location = ogre.location
    bpy.context.view_layer.update()
    layers.add("ogre_eyes", balls, core=middle)
    shapes = {stage: layers.shape(head=grown.positions(stage)) for stage in grown.stages}
    shapes["head"] = layers.shape(head=True, eyeballs=True)
    shapes["smooth"] = layers.shape(skin=True, eyeballs=True)
    shapes["ogre"] = layers.shape(ogre=True, ogre_eyes=True)
    grey, black = ({"color": color, "metallic": 0, "roughness": rough} for color, rough in ((GREY, 0.6), (BLACK, 0.2)))
    common.export_build(
        path, layers.mesh(), shapes, layers.groups, smooth=["smooth"], clay=["smooth"],
        paints={name: {"*": grey, "eye_first": black, "eye_copy": black, "ogre_eyes": black} for name in shapes},
        objects={"head": [*grown.groups, "skin"], "eye_first": ["eye_first"], "eye_copy": ["eye_copy"], "ogre": ["ogre"], "ogre_eyes": ["ogre_eyes"]},
    )


def exercise(change=None, eyes=True, **other):
    common.reset_scene()
    grown = heads.head({**heads.OGRE, **other}, "Ogre")
    if change:
        change(grown.obj)
    if eyes:
        balls = heads.eyeballs(heads.OGRE, "OgreEyes")
        balls.location = grown.obj.location
    facts.click(grown.obj)
    bpy.context.view_layer.update()
    return grown.obj


def in_edit_mode(run):
    def change(obj):
        facts.click(obj)
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        run()
        bpy.ops.object.mode_set(mode="OBJECT")
    return change


def prove_checks(lesson):
    proofs = studio.Proofs(lesson)
    good, bad = proofs.good, proofs.bad
    obj = exercise()
    good("an ogre")
    bpy.ops.object.mode_set(mode="EDIT")
    good("still in Edit Mode")
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.subdivision_set(level=2, relative=False)
    good("with Subdivision Surface")
    exercise(eyes=False)
    good("without eyeballs")
    exercise(ear_out=0.6)
    good("with long ears")

    common.reset_scene()
    heads.head(heads.HEAD, "Ogre")
    bad("the head of the steps", "Its head is broad")
    exercise(eye_rings=(0.06,))
    bad("one ring round the eyes", "Two rings go round each eye")
    exercise(lip_rings=(0.04,))
    bad("one ring round the mouth", "Two rings go round the mouth")
    exercise(nose_out=0.03, nose_top=0)
    bad("a flat nose", "Its nose sticks out")
    exercise(in_edit_mode(bpy.ops.mesh.quads_convert_to_tris))
    bad("triangles", "Every face has four corners", "Two rings go round each eye", "Two rings go round the mouth")
    exercise(in_edit_mode(bpy.ops.mesh.flip_normals))
    bad("inside out", "The faces point outward")

    def pull(obj):
        for vert in obj.data.vertices:
            if vert.co.x > 0.3:
                vert.co.z += 0.12

    exercise(pull)
    bad("one side higher", "Both sides are alike")

    def hole(obj):
        in_edit_mode(lambda: None)(obj)
        for face in obj.data.polygons:
            face.select = face.center.z > 1.9 and abs(face.center.x) < 0.2
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.delete(type="FACE")
        bpy.ops.object.mode_set(mode="OBJECT")

    exercise(hole)
    bad("a hole in the top", "The surface is closed")
    return proofs


def prove_facts(lesson):
    keys = facts.Keys()
    plan = heads.HEAD
    text = " ".join(step["text"] for step in lesson["steps"])
    typed = {float(number) for number in re.findall(r"-?\d+\.\d+", text)}
    numbers = [*plan["size"], plan["size"][2], plan["round"], plan["chin"], plan["chin_forward"], plan["jaw"], *plan["eye_rings"], plan["eye_in"]]
    numbers += [plan[name] for name in ("nose_out", "nose_wide", "nose_top", "lips_high", "lips_wide", "mouth_in", "ear_out", "ear_back", "ear_wide", "eyeball")]
    numbers += [*plan["lip_rings"], *plan["eye_at"], -2 * plan["eye_at"][0]]
    missing = sorted(set(numbers) - typed)
    if missing:
        common.fail(f"no step types {missing}")
    common.reset_scene()
    head = heads.head(plan).obj
    import bl_ui.space_view3d as panels  # noqa: PLC0415

    source = Path(panels.__file__).read_text()
    if 'text="Extrude Faces Along Normals"' not in source and "Extrude Faces Along Normals" not in source:
        common.fail("the menu of Alt + E has no Extrude Faces Along Normals")
    return [
        "every number that made the head is in a step, and Blender's own tools made it",
        facts.expect("faces of the head", len(head.data.polygons), 192),
        facts.expect("Shift + Alt + S", keys.on("Mesh", "S", shift=True, alt=True), ["transform.tosphere"]),
        facts.expect("Alt + E", keys.on("Mesh", "E", alt=True), ["VIEW3D_MT_edit_mesh_extrude"]),
    ]


if __name__ == "__main__":
    studio.write_lesson_files(LESSON_ID, None, export, lambda lesson: [*prove_checks(lesson), *prove_facts(lesson)], {}, limits=(900_000, 0), near=0.03)
