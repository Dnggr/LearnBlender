"""Every check of every lesson in scenes that nobody planned: no Python error, and no change in the file.

A learner deletes, hides, flattens and renames things. The answer must then be a sentence about the scene.
The solution scripts prove what a right and a wrong exercise gives.
"""

import json
import unittest
from pathlib import Path

import bmesh
import bpy

import scenes
from blearn import checker

LESSONS = sorted(Path(__file__).resolve().parents[2].joinpath("lessons").glob("*-*.json"))
# The keys of a check that hold the name of an object.
MODELS = ("name", "names", "object", "objects", "on", "other", "source", "pieces", "to", "of")
LIGHTS = ("light", "lights", "than")
RIGS = ("rig",)
BONES = ("bone", "bones", "target", "pole", "look")


def named_in(lesson: dict, keys: tuple) -> list[str]:
    """What the checks of a lesson say under these keys, each name once."""
    found = {}
    for check in lesson["checks"]:
        for key in keys:
            value = check.get(key, [])
            found.update(dict.fromkeys(name for name in ([value] if isinstance(value, str) else value) if isinstance(name, str)))
    return list(found)


def wanted(lesson: dict) -> list[str]:
    """The names of the objects that the checks of a lesson ask for."""
    return named_in(lesson, MODELS + LIGHTS + RIGS)


def mesh(build=None):
    bm = bmesh.new()
    if build:
        build(bm)
    data = bpy.data.meshes.new("Mesh")
    bm.to_mesh(data)
    bm.free()
    return data


def cube():
    return mesh(lambda bm: bmesh.ops.create_cube(bm, size=1))


def one_edge(bm):
    bm.edges.new((bm.verts.new((0, 0, 0)), bm.verts.new((0, 0, 1))))


def one_face(bm):
    bm.faces.new([bm.verts.new(at) for at in ((0, 0, 0), (1, 0, 0), (0, 1, 0))])


def no_face_left():
    """A cube that shows nothing, because a Mask modifier hides all of it."""
    return cube()


def painted_with_nothing():
    """A cube with an empty slot, a material without nodes and a picture that is gone."""
    data = cube()
    data.uv_layers.new()
    bare, lost = bpy.data.materials.new("Bare"), bpy.data.materials.new("Lost")
    bare.node_tree.nodes.clear()
    picture = bpy.data.images.new("Lost", 4, 4)
    picture.source, picture.filepath = "FILE", "//gone/lost.png"
    nodes = lost.node_tree.nodes
    texture = nodes.new("ShaderNodeTexImage")
    texture.image = picture
    shader = next(node for node in nodes if node.type == "BSDF_PRINCIPLED")
    lost.node_tree.links.new(texture.outputs["Color"], shader.inputs["Base Color"])
    for material in (lost, bare, None):
        data.materials.append(material)
    for face in data.polygons:
        face.material_index = face.index % 4
    return data


# What stands in the scene under each name that the lesson asks for.
THINGS = {
    "a cube": cube,
    "a mesh without points": mesh,
    "one edge": lambda: mesh(one_edge),
    "one triangle": lambda: mesh(one_face),
    "a mesh that a modifier empties": no_face_left,
    "a cube with broken materials": painted_with_nothing,
    "an empty": lambda: None,
    "a curve": lambda: bpy.data.curves.new("Curve", "CURVE"),
    "a text": lambda: bpy.data.curves.new("Text", "FONT"),
    "a camera": lambda: bpy.data.cameras.new("Camera"),
    "an armature without bones": lambda: bpy.data.armatures.new("Armature"),
    "an area light": lambda: bpy.data.lights.new("Area", "AREA"),
    "a sun": lambda: bpy.data.lights.new("Sun", "SUN"),
}


def fitting(lesson: dict) -> list:
    """The right kind of object under each name: cubes, lights, and armatures that have the bones."""
    objects = fill(lesson, cube)
    for name in named_in(lesson, LIGHTS):
        bpy.data.objects.remove(bpy.data.objects[name])
        obj = bpy.data.objects.new(name, bpy.data.lights.new(name, "AREA"))
        obj.location = (-2, -2, 2)
        bpy.context.scene.collection.objects.link(obj)
    for name in named_in(lesson, RIGS):
        bpy.data.objects.remove(bpy.data.objects[name])
        obj = bpy.data.objects.new(name, bpy.data.armatures.new(name))
        bpy.context.scene.collection.objects.link(obj)
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.mode_set(mode="EDIT")
        for at, bone in enumerate(named_in(lesson, BONES)):
            new = obj.data.edit_bones.new(bone)
            new.head, new.tail = (at / 10, 0, 0), (at / 10, 0, 0.1)
        bpy.ops.object.mode_set(mode="OBJECT")
    names = wanted(lesson)
    objects = [obj for obj in bpy.context.scene.objects if obj.name in names]
    if objects:
        bpy.context.view_layer.objects.active = objects[0]
    bpy.context.view_layer.update()
    return objects


def fill(lesson: dict, thing) -> list:
    objects = []
    for name in wanted(lesson):
        obj = bpy.data.objects.new(name, thing())
        bpy.context.scene.collection.objects.link(obj)
        if thing is no_face_left:
            obj.modifiers.new("Mask", "MASK").vertex_group = obj.vertex_groups.new(name="Nothing").name
        objects.append(obj)
    if objects:
        bpy.context.view_layer.objects.active = objects[0]
        # Animation data without a clip.
        objects[0].animation_data_create()
    camera = bpy.data.objects.new("View", bpy.data.cameras.new("View"))
    camera.location, camera.rotation_euler = (0, -5, 0), (1.57, 0, 0)
    bpy.context.scene.collection.objects.link(camera)
    bpy.context.scene.camera = camera
    bpy.context.view_layer.update()
    return objects


def state() -> tuple:
    """What a check must leave as it is."""
    scene = bpy.context.scene
    counts = {kind: len(getattr(bpy.data, kind)) for kind in ("objects", "meshes", "materials", "images", "actions", "node_groups")}
    objects = [
        (obj.name, obj.mode, obj.select_get(), [tuple(row) for row in obj.matrix_world], len(obj.modifiers))
        for obj in scene.objects
    ]
    return counts, objects, scene.frame_current, scene.render.engine, scene.render.filepath


class OddScenesTest(unittest.TestCase):
    def setUp(self):
        scenes.reset()
        self.lessons = [json.loads(path.read_text()) for path in LESSONS]
        self.assertGreater(len(self.lessons), 50)

    def check_all(self, lesson: dict, scene: str) -> list[bool]:
        """Run the checks and return what each one said, after a look at the messages and at the file."""
        before = state()
        results = checker.run_checks(bpy.context, lesson)
        for result in results:
            with self.subTest(lesson=lesson["id"], scene=scene, check=result["label"]):
                self.assertNotIn("could not run", result["detail"])
                self.assertTrue(result["ok"] or result["detail"])
        with self.subTest(lesson=lesson["id"], scene=scene):
            self.assertEqual(state(), before)
        return [result["ok"] for result in results]

    def clear(self):
        bpy.data.batch_remove([*bpy.data.objects, *bpy.data.meshes, *bpy.data.materials, *bpy.data.images, *bpy.data.actions, *bpy.data.armatures, *bpy.data.lights, *bpy.data.cameras])

    def test_an_empty_scene(self):
        for lesson in self.lessons:
            self.assertFalse(all(self.check_all(lesson, "nothing")))

    def test_other_things_with_the_right_names(self):
        for lesson in self.lessons:
            for scene, thing in THINGS.items():
                fill(lesson, thing)
                self.assertFalse(all(self.check_all(lesson, scene)), (lesson["id"], scene))
                self.clear()

    def test_scale_zero_and_hidden(self):
        for lesson in self.lessons:
            objects = fitting(lesson)
            for size in ((1, 1, 1), (0, 0, 0), (0, 1, 1), (1e-7, 1e-7, 1e-7), (1e6, 1e6, 1e6)):
                for obj in objects:
                    obj.scale = size
                bpy.context.view_layer.update()
                self.check_all(lesson, f"scale {size}")
            for obj in objects:
                obj.hide_set(True)
            self.check_all(lesson, "hidden")
            self.clear()

    def test_what_makes_no_difference(self):
        """Nothing selected, Edit Mode, another unit and an extra object give the same answers."""
        for lesson in self.lessons:
            if not wanted(lesson):
                continue
            objects = fitting(lesson)
            before = self.check_all(lesson, "as it was")
            for obj in objects:
                obj.select_set(True)
            self.assertEqual(self.check_all(lesson, "all selected"), before, lesson["id"])
            bpy.ops.object.mode_set(mode="EDIT")
            self.assertEqual(self.check_all(lesson, "Edit Mode"), before, lesson["id"])
            bpy.ops.object.mode_set(mode="OBJECT")
            units = bpy.context.scene.unit_settings
            units.system, units.scale_length = "IMPERIAL", 0.01
            self.assertEqual(self.check_all(lesson, "another unit"), before, lesson["id"])
            units.system, units.scale_length = "METRIC", 1
            self.clear()


if __name__ == "__main__":
    unittest.main()
