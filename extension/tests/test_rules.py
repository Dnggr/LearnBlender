import unittest

import bmesh
import bpy

import scenes
from blearn import rules

NAME = "Table"
MISSING = 'No object named "Table" in this scene'


def mesh_rule_results():
    """The three rules that need a mesh, run on the object named Table."""
    return {
        "scale_applied": rules.scale_applied(bpy.context, NAME),
        "no_ngons": rules.no_ngons(bpy.context, NAME),
        "ground_contacts": rules.ground_contacts(bpy.context, NAME, count=4),
    }


def enter_edit_mode(obj):
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode="EDIT")


def merge_with_neighbour(obj, z):
    """Turn the middle face at height z and one neighbour into a single 6-sided face."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    faces = [
        f
        for f in bm.faces
        if all(abs(v.co.z - z) < 1e-4 and abs(v.co.y) < 0.5 for v in f.verts)
        and f.calc_center_median().x > -0.5
    ]
    bmesh.ops.dissolve_faces(bm, faces=faces)
    bm.to_mesh(obj.data)
    bm.free()


def raise_one_foot(obj, height):
    for vert in obj.data.vertices:
        if vert.co.z < 0.001 and vert.co.x > 0 and vert.co.y > 0:
            vert.co.z = height


class RuleTests(unittest.TestCase):
    def setUp(self):
        scenes.reset()

    def test_rules_table(self):
        self.assertEqual(
            rules.RULES,
            {
                "object_exists": rules.object_exists,
                "scale_applied": rules.scale_applied,
                "no_ngons": rules.no_ngons,
                "ground_contacts": rules.ground_contacts,
            },
        )

    def test_object_exists_ok(self):
        scenes.make_table()
        self.assertEqual(rules.object_exists(bpy.context, NAME), (True, ""))

    def test_object_exists_missing(self):
        scenes.make_table(name="Slab")
        self.assertEqual(rules.object_exists(bpy.context, NAME), (False, MISSING))
        for rule, result in mesh_rule_results().items():
            with self.subTest(rule):
                self.assertEqual(result, (False, MISSING))

    def test_object_in_another_scene_is_missing(self):
        obj = scenes.make_table()
        bpy.context.scene.collection.objects.unlink(obj)
        bpy.data.scenes.new("Other").collection.objects.link(obj)
        self.assertEqual(rules.object_exists(bpy.context, NAME), (False, MISSING))

    def test_scale_applied_ok(self):
        scenes.make_table()
        self.assertEqual(rules.scale_applied(bpy.context, NAME), (True, ""))

    def test_scale_applied_broken(self):
        scenes.make_table(scale=(2, 1, 1))
        self.assertEqual(
            rules.scale_applied(bpy.context, NAME),
            (False, "Scale is (2.000, 1.000, 1.000). Apply it with Ctrl+A > Scale"),
        )

    def test_scale_message_shows_a_small_difference(self):
        scenes.make_table(scale=(1.002, 1, 1))
        self.assertEqual(
            rules.scale_applied(bpy.context, NAME),
            (False, "Scale is (1.002, 1.000, 1.000). Apply it with Ctrl+A > Scale"),
        )

    def test_no_ngons_ok(self):
        scenes.make_table()
        self.assertEqual(rules.no_ngons(bpy.context, NAME), (True, ""))

    def test_no_ngons_broken(self):
        obj = scenes.make_table()
        merge_with_neighbour(obj, scenes.SLAB_TOP)
        self.assertEqual(
            rules.no_ngons(bpy.context, NAME),
            (False, "1 face has more than 4 sides"),
        )
        merge_with_neighbour(obj, scenes.SLAB_BOTTOM)
        self.assertEqual(
            rules.no_ngons(bpy.context, NAME),
            (False, "2 faces have more than 4 sides"),
        )

    def test_ground_contacts_ok(self):
        scenes.make_table()
        self.assertEqual(rules.ground_contacts(bpy.context, NAME, 4), (True, ""))

    def test_ground_contacts_three_legs(self):
        scenes.make_table(legs=3)
        self.assertEqual(
            rules.ground_contacts(bpy.context, NAME, 4),
            (False, "Rests on 3 places, needs 4"),
        )

    def test_ground_contacts_slab_only(self):
        scenes.make_table(legs=0)
        self.assertEqual(
            rules.ground_contacts(bpy.context, NAME, 4),
            (False, "Rests on 1 place, needs 4"),
        )

    def test_ground_contacts_moved_and_rotated(self):
        scenes.make_table(location=(3, -2, 1.5), rotation_z=0.6)
        self.assertEqual(rules.ground_contacts(bpy.context, NAME, 4), (True, ""))

    def test_ground_contacts_uses_world_space(self):
        # Upside down, the flat table top is the lowest part.
        obj = scenes.make_table()
        obj.rotation_euler.x = 3.14159265
        bpy.context.view_layer.update()
        self.assertEqual(
            rules.ground_contacts(bpy.context, NAME, 4),
            (False, "Rests on 1 place, needs 4"),
        )

    def test_ground_contacts_leg_within_tolerance(self):
        obj = scenes.make_table()
        raise_one_foot(obj, 0.005)
        self.assertEqual(rules.ground_contacts(bpy.context, NAME, 4), (True, ""))

        scenes.reset()
        obj = scenes.make_table()
        raise_one_foot(obj, 0.05)
        self.assertEqual(
            rules.ground_contacts(bpy.context, NAME, 4),
            (False, "Rests on 3 places, needs 4"),
        )

    def test_ground_contacts_one_longer_leg(self):
        raise_one_foot(scenes.make_table(), -0.02)
        self.assertEqual(
            rules.ground_contacts(bpy.context, NAME, 4),
            (False, "Rests on 1 place, needs 4"),
        )

    def test_ground_contacts_ignores_loose_vertices(self):
        for height in (0.0, -0.5):
            with self.subTest(height):
                scenes.reset()
                mesh = scenes.make_table().data
                mesh.vertices.add(1)
                mesh.vertices[-1].co = (0, 0, height)
                self.assertEqual(
                    rules.ground_contacts(bpy.context, NAME, 4), (True, "")
                )

    def test_rules_on_non_mesh(self):
        scenes.add_object(NAME)
        self.assertEqual(rules.object_exists(bpy.context, NAME), (True, ""))
        for rule, result in mesh_rule_results().items():
            with self.subTest(rule):
                self.assertEqual(result, (False, '"Table" is not a mesh (type: EMPTY)'))

    def test_rules_on_empty_mesh(self):
        scenes.add_object(NAME, bpy.data.meshes.new(NAME))
        for rule, result in mesh_rule_results().items():
            with self.subTest(rule):
                self.assertEqual(result, (False, '"Table" has no faces'))

    def test_edit_mode_reads_live_mesh(self):
        obj = scenes.make_table(legs=3)
        enter_edit_mode(obj)
        self.assertFalse(rules.ground_contacts(bpy.context, NAME, 4)[0])
        scenes.add_leg(bmesh.from_edit_mesh(obj.data), scenes.CORNERS[3])
        self.assertEqual(rules.ground_contacts(bpy.context, NAME, 4), (True, ""))
        self.assertEqual(obj.mode, "EDIT")

    def test_edit_mode_on_a_linked_duplicate_reads_live_mesh(self):
        obj = scenes.make_table(legs=3)
        duplicate = scenes.add_object("Duplicate", obj.data)
        enter_edit_mode(duplicate)
        scenes.add_leg(bmesh.from_edit_mesh(obj.data), scenes.CORNERS[3])
        self.assertEqual(rules.ground_contacts(bpy.context, NAME, 4), (True, ""))

    def test_checks_do_not_change_scene(self):
        for mode in ("OBJECT", "EDIT"):
            with self.subTest(mode):
                scenes.reset()
                obj = scenes.make_table()
                other = scenes.make_table(name="Other")
                bpy.context.view_layer.objects.active = other
                for vert in obj.data.vertices:
                    vert.select = vert.index % 3 == 0
                obj.select_set(True)
                if mode == "EDIT":
                    other.select_set(True)
                    enter_edit_mode(obj)

                before = self.snapshot(obj)
                self.assertEqual(before["mode"], mode)
                self.assertTrue(before["selected_verts"])
                rules.object_exists(bpy.context, NAME)
                mesh_rule_results()
                self.assertEqual(self.snapshot(obj), before)

    def snapshot(self, obj):
        if obj.mode == "EDIT":
            bm = bmesh.from_edit_mesh(obj.data)
            verts, faces = bm.verts, bm.faces
        else:
            verts, faces = obj.data.vertices, obj.data.polygons
        return {
            "mode": obj.mode,
            "selected": sorted(o.name for o in bpy.context.selected_objects),
            "active": bpy.context.view_layer.objects.active.name,
            "coords": [tuple(v.co) for v in verts],
            "faces": len(faces),
            "selected_verts": {v.index for v in verts if v.select},
            "matrix": [tuple(row) for row in obj.matrix_world],
            "meshes": len(bpy.data.meshes),
        }
