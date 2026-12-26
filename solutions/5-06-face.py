"""Builds the head of lesson 5-06 and the ogre of its exercise, proves the checks and exports both.

Run it with `node scripts/run-blender.mjs solutions/5-06-face.py`, then `npm run sync`.
"""

import json
import re
import sys
from pathlib import Path

import bmesh
import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))

import common  # noqa: E402
import facts  # noqa: E402
import growing  # noqa: E402
import heads  # noqa: E402
import sculpting  # noqa: E402
import studio  # noqa: E402
from replay import Replay, choose, cut  # noqa: E402

LESSON_ID = "5-06-face"
BLACK, GRAY = "#16181D", "#8E929C"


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


def first_eye(points):
    """The ball as Add makes it, and then in the socket. The other eye is not there yet, so it is one point."""
    middle, size = heads.HEAD["eye_at"], heads.HEAD["eyeball"]
    ball = [tuple((at - to) / size for at, to in zip(point, middle)) if point[0] > 0 else (0, 0, 0) for point in points.tolist()]
    return ball, [tuple(point) if point[0] > 0 else middle for point in points.tolist()]


def export(path):
    common.reset_scene()
    grown = heads.head(heads.HEAD)
    head = grown.mesh("ears")
    skin = smooth_of(head, "Skin")
    ogre = heads.head(heads.OGRE, "Ogre").obj
    layers = sculpting.Layers()
    middle = (0, 0, 1.2)
    groups = grown.split_groups()
    layers.add("head", head, groups, core=middle)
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
    wide, deep, high = heads.HEAD["size"]
    shapes = {stage: layers.shape(head=grown.positions(stage)) for stage in grown.stages}
    # The same block as the cube of a new file.
    shapes["start"] = layers.shape(head=[(x / wide, y / deep, z / high - 1) for x, y, z in grown.positions("block")])
    shapes["ball"], shapes["one_eye"] = (layers.shape(head=True, eyeballs=points) for points in first_eye(layers.places["eyeballs"]))
    shapes["dark_eye"] = shapes["one_eye"]
    shapes["head"] = layers.shape(head=True, eyeballs=True)
    shapes["rounded"] = shapes["smooth"] = layers.shape(skin=True, eyeballs=True)
    shapes["ogre"] = layers.shape(ogre=True, ogre_eyes=True)
    gray, black = ({"color": color, "metallic": 0, "roughness": rough} for color, rough in ((GRAY, 0.6), (BLACK, 0.2)))
    mesh = layers.mesh()

    def lines(axis, count, first, size):
        """The lines that Ctrl + R puts across the block in even places."""
        return growing.edge_numbers(mesh, growing.loops(grown, *(lambda at, place=first + size * number / count: abs(at[axis] - place) < 0.001 for number in range(1, count))))

    loops = {
        "column_lines": lines(0, 5, -wide, 2 * wide), "row_lines": lines(2, 7, 0, 2 * high), "side_lines": lines(1, 3, -deep, 2 * deep),
        "nose_edge": growing.edge_numbers(mesh, {tuple(grown.points["nose_edge"])}),
    }
    common.export_build(
        path, mesh, shapes, layers.groups, smooth=["smooth"], clay=["smooth"],
        paints={name: {"*": gray, **({} if name in ("ball", "one_eye") else {"eye_first": black, "eye_copy": black, "ogre_eyes": black})} for name in shapes},
        objects={"head": [*groups, "skin"], "eye_first": ["eye_first"], "eye_copy": ["eye_copy"], "ogre": ["ogre"], "ogre_eyes": ["ogre_eyes"]},
        edge_groups=loops, vertex_groups={"jaw_points": grown.points["jaw_points"]}, apart=["start"],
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
    bad("the head of the steps", "Its head is broad", "Its jaw comes far forward")
    exercise(eye_rings=(0.06,))
    bad("one ring around the eyes", "Two rings go around each eye")
    exercise(lip_rings=(0.04,))
    bad("one ring around the mouth", "Two rings go around the mouth")
    exercise(lips_each=True)
    bad("each face of the mouth inset alone", "Two rings go around the mouth")
    exercise(chin=0.6, chin_forward=0.1, jaw=0.8)
    bad("a small chin that lies far back", "Its jaw comes far forward")
    exercise(nose_out=0.03, nose_top=0)
    bad("a flat nose", "Its nose sticks out")
    exercise(in_edit_mode(bpy.ops.mesh.quads_convert_to_tris))
    bad("triangles", "Every face has four corners", "Two rings go around each eye", "Two rings go around the mouth")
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

    def extrude_and_escape(obj):
        facts.click(obj)
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_mode(type="FACE")
        choose(lambda face: face.normal.z > 0.9 and abs(face.calc_center_median().x) < 0.2)
        bpy.ops.mesh.extrude_region()
        bpy.ops.object.mode_set(mode="OBJECT")

    exercise(extrude_and_escape)
    bad("E and then Esc on the top", "No double points")
    return proofs


def prove_steps(lesson):
    """The steps from the cube of a new file to the smooth head, with the keys and numbers of their texts."""
    build = json.loads((common.repo_root() / "lessons" / "assets" / LESSON_ID / "build.json").read_text())
    common.reset_scene()
    bpy.ops.mesh.primitive_cube_add()
    head = bpy.context.object
    replay = Replay(lesson, build)
    wide, deep, high = heads.HEAD["size"]

    def name():
        head.name = "Head"

    def along(axis):
        return lambda edge: abs((edge.verts[0].co - edge.verts[1].co)[axis]) > 0.1

    def mode(kind):
        bpy.ops.mesh.select_mode(type=kind)

    def lines(count, axis):
        """Ctrl + R. A window goes back to vertex select when the slide ends. See `cut`."""
        def made():
            cut(count, along(axis))
            mode("VERT")
        return made

    def nothing():
        bpy.ops.mesh.select_all(action="DESELECT")

    def box(low, top):
        """A box in the front view with X-ray on takes every point between two heights."""
        return lambda: choose(lambda vert: low < vert.co.z < top, "vertex")

    def number_faces():
        """Gives each face of the block its place in the grid, so that a click finds it again after To Sphere."""
        size = (2 * wide / 5, 2 * deep / 3, 2 * high / 7)
        bm = bmesh.from_edit_mesh(head.data)
        layer = bm.faces.layers.int.new("place")
        for face in bm.faces:
            at = face.calc_center_median()
            column, depth, row = int((at.x + wide) / size[0]), int((at.y + deep) / size[1]), int(at.z / size[2])
            face[layer] = place("front", row, column) if face.normal.y < -0.9 else place("right", row, depth) if face.normal.x > 0.9 else place("left", row, depth) if face.normal.x < -0.9 else -1
        bmesh.update_edit_mesh(head.data)

    def place(side, row, column):
        return ("front", "right", "left").index(side) * 100 + row * 10 + column

    def click(*places):
        """Faces by their side, their row from below and their column, both counted from 0."""
        def clicked():
            mode("FACE")
            layer = bmesh.from_edit_mesh(head.data).faces.layers.int["place"]
            wanted = [place(*each) for each in places]
            # The new side faces of the nose have the numbers of their neighbors, and they look to the side or down.
            if choose(lambda face: face[layer] in wanted and max(-face.normal.y, abs(face.normal.x)) > 0.7) != len(places):
                common.fail(f"the clicks on {places} take other faces too")
        return clicked

    def skull():
        number_faces()
        bpy.ops.mesh.select_all(action="SELECT")

    def nose_edge():
        mode("EDGE")

        def between(edge):
            one, two = (vert.co for vert in edge.verts)
            return abs(one.x + two.x) < 0.001 and abs(one.x - two.x) > 0.1 and one.y < -deep - 0.2

        edges = [edge for edge in bmesh.from_edit_mesh(head.data).edges if between(edge)]
        top = max(edge.verts[0].co.z for edge in edges)
        choose(lambda edge: between(edge) and edge.verts[0].co.z > top - 0.001, "edge")

    def each_ear():
        """Alt + E, Extrude Faces Along Normals. The step types its number without a key of its own."""
        bpy.ops.mesh.extrude_region_shrink_fatten(TRANSFORM_OT_shrink_fatten={"value": typed(24, r"Type (\S+) and press Enter")})

    def typed(number, words):
        return float(re.search(words, replay.steps[f"s{number}"]["text"])[1])

    def ball():
        bpy.ops.object.mode_set(mode="OBJECT")
        bpy.ops.mesh.primitive_uv_sphere_add(segments=int(typed(26, r"Segments to (\d+)")), ring_count=int(typed(26, r"Rings to (\d+)")))

    def in_socket():
        """The panel at the bottom left makes the ball again with the new numbers."""
        bpy.ops.object.delete()
        where = [typed(27, words) for words in (r"Location X to ([\d.-]*\d)", r"Y to ([\d.-]*\d)", r"Z to ([\d.-]*\d)")]
        bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=8, radius=typed(27, r"Radius to ([\d.]*\d)"), location=where)

    def dark():
        material = bpy.data.materials.new("Eye")
        bpy.context.object.data.materials.append(material)
        if f"type {BLACK[1:]} at Hex" not in replay.steps["s28"]["text"]:
            common.fail(f"the eyes on the page are {BLACK}, and step 28 types something else")
        inputs = material.node_tree.nodes["Principled BSDF"].inputs
        inputs["Base Color"].default_value, inputs["Roughness"].default_value = common.linear_of(BLACK), typed(28, r"Roughness to ([\d.]*\d)")

    def copied():
        if bpy.context.object.data.materials[0].name != "Eye":
            common.fail("the copy of the eye has no dark color")

    def rounded():
        facts.click(head)
        bpy.ops.object.subdivision_set(level=2, relative=False)

    eyes, nose = [("front", 3, 1), ("front", 3, 3)], [("front", 3, 2), ("front", 2, 2)]
    right, left = ([(side, 3, 1), (side, 2, 1)] for side in ("right", "left"))
    replay.step(1, name).step(2, lambda: bpy.ops.object.mode_set(mode="EDIT"))
    replay.step(3, lines(4, 0)).step(4, lines(6, 2)).step(5, lines(2, 1))
    replay.step(6, skull).step(7, nothing).step(8, box(-1, 0.24)).step(9).step(10, box(0.24, 0.45)).step(11)
    replay.step(12, click(*eyes)).step(13, inset={"use_individual": True}).step(14)
    replay.step(15, click(*nose)).step(16).step(17, nose_edge)
    replay.step(18, click(*(("front", 1, column) for column in (1, 2, 3)))).step(19).step(20).step(21)
    replay.step(22, click(*right)).step(23, click(*right, *left)).step(24, each_ear).step(25)
    replay.step(26, ball).step(27, in_socket).step(28, dark).step("28b").step(29, after=copied)
    replay.step(30, rounded).step(31, bpy.ops.object.shade_smooth).step(32)
    return replay.line()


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
    steps = prove_steps(lesson)
    common.reset_scene()
    head = heads.head(plan).obj
    import bl_ui.space_view3d as panels  # noqa: PLC0415

    source = Path(panels.__file__).read_text()
    if 'text="Extrude Faces Along Normals"' not in source and "Extrude Faces Along Normals" not in source:
        common.fail("the menu of Alt + E has no Extrude Faces Along Normals")
    return [
        "every number that made the head is in a step, and Blender's own tools made it",
        steps,
        facts.expect("faces of the head", len(head.data.polygons), 192),
        facts.expect("Shift + Alt + S", keys.on("Mesh", "S", shift=True, alt=True), ["transform.tosphere"]),
        facts.expect("Alt + E", keys.on("Mesh", "E", alt=True), ["VIEW3D_MT_edit_mesh_extrude"]),
    ]


if __name__ == "__main__":
    studio.write_lesson_files(LESSON_ID, None, export, lambda lesson: [*prove_checks(lesson), *prove_facts(lesson)], {}, limits=(1_400_000, 0), near=0.03)
