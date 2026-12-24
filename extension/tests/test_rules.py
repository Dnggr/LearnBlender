import math
import unittest

import bmesh
import bpy
from mathutils import Matrix

import scenes
from blearn import rules

NAME = "Table"
MISSING = 'No object named "Table" in this scene'
FLAT_TOP = "The highest part covers 100% of the object seen from above, needs 20% or less"
TURNS = (0, 0.6, 1.5, 2.2)  # float noise differs with the rotation
WALL_CUTS = (-0.7, -0.5, -0.3, -0.1, 0.1, 0.3, 0.5, 0.7)


def mesh_rule_results():
    """The rules that need a mesh, run on the object named Table."""
    return {
        "scale_applied": rules.scale_applied(bpy.context, NAME),
        "no_ngons": rules.no_ngons(bpy.context, NAME),
        "ground_contacts": rules.ground_contacts(bpy.context, NAME, count=4),
        "top_coverage": rules.top_coverage(bpy.context, NAME, at_most=0.2),
        "top_parts": rules.top_parts(bpy.context, NAME, count=4),
        "top_parts_even": rules.top_parts_even(bpy.context, NAME),
        "sunken_panels": rules.sunken_panels(bpy.context, NAME, count=3),
        "panel_depth": rules.panel_depth(bpy.context, NAME, depth=0.06),
        "no_crossed_faces": rules.no_crossed_faces(bpy.context, NAME),
        "narrow_rings": rules.narrow_rings(bpy.context, NAME, count=1),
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
                "top_coverage": rules.top_coverage,
                "top_parts": rules.top_parts,
                "top_parts_even": rules.top_parts_even,
                "sunken_panels": rules.sunken_panels,
                "panel_depth": rules.panel_depth,
                "no_crossed_faces": rules.no_crossed_faces,
                "narrow_rings": rules.narrow_rings,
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

    def test_top_coverage_bench_ok(self):
        bench = scenes.make_bench()
        self.assertEqual(len(bench.data.polygons), 54)  # none left inside
        self.assertEqual(self.top_coverage(), (True, ""))

    def test_top_coverage_plain_table_fails(self):
        scenes.make_table(name="Bench")
        self.assertEqual(self.top_coverage(), (False, FLAT_TOP))

    def test_top_coverage_middle_backrest_ok(self):
        scenes.make_bench(backrest="middle")
        self.assertEqual(self.top_coverage(), (True, ""))

    def test_top_coverage_moved_and_rotated_ok(self):
        scenes.make_bench(location=(3, -2, 1.5), rotation_z=0.6)
        self.assertEqual(self.top_coverage(), (True, ""))

    def test_top_coverage_edge_and_one_short_side_ok(self):
        # 0.4575 of 2.4 square metres, about 19%.
        scenes.make_bench(backrest="edge and side")
        self.assertEqual(self.top_coverage(), (True, ""))

    def test_top_coverage_both_edges_fail_at_every_rotation(self):
        for turn in TURNS:
            with self.subTest(turn):
                scenes.reset()
                scenes.make_bench(backrest="both edges", rotation_z=turn)
                self.assertEqual(
                    self.top_coverage(), (False, FLAT_TOP.replace("100%", "25%"))
                )

    def test_top_coverage_exactly_at_the_limit_passes_at_every_rotation(self):
        for turn in TURNS:
            with self.subTest(turn):
                scenes.reset()
                scenes.make_bench(backrest="both edges", rotation_z=turn)
                self.assertEqual(self.top_coverage(at_most=0.25), (True, ""))

    def test_top_coverage_message_never_contradicts_itself(self):
        # This backrest covers 10.625%.
        scenes.make_bench(backrest="middle")
        for at_most, needs in ((0.1051, 10), (0.1, 10), (0.05, 5)):
            with self.subTest(at_most):
                self.assertEqual(
                    self.top_coverage(at_most),
                    (
                        False,
                        "The highest part covers 11% of the object seen from above, "
                        f"needs {needs}% or less",
                    ),
                )

    def test_top_coverage_uses_the_limit(self):
        # The backrest covers 0.3 of 2.4 square metres, which is 12.5%.
        scenes.make_bench()
        self.assertTrue(self.top_coverage(at_most=0.13)[0])
        self.assertFalse(self.top_coverage(at_most=0.12)[0])

    def test_top_coverage_uses_world_space(self):
        # Upside down, the four feet are the highest part.
        table = scenes.make_table(name="Bench")
        table.rotation_euler.x = 3.14159265
        bpy.context.view_layer.update()
        self.assertEqual(self.top_coverage(), (True, ""))

    def test_top_coverage_mirrored_object(self):
        # A negative scale turns the corner order round, but up is still up.
        table = scenes.make_table(name="Bench")
        table.scale.x = -1
        bpy.context.view_layer.update()
        self.assertEqual(self.top_coverage(), (False, FLAT_TOP))

    def test_top_coverage_ignores_loose_vertices(self):
        mesh = scenes.make_table(name="Bench").data
        mesh.vertices.add(1)
        mesh.vertices[-1].co = (0, 0, 5)
        self.assertEqual(self.top_coverage(), (False, FLAT_TOP))

    def test_top_coverage_nothing_faces_up(self):
        mesh = bpy.data.meshes.new("Bench")
        mesh.from_pydata([(0, 0, 0), (1, 0, 0), (1, 0, 1), (0, 0, 1)], [], [(0, 1, 2, 3)])
        scenes.add_object("Bench", mesh)
        self.assertEqual(
            self.top_coverage(), (False, '"Bench" has no faces that point up')
        )

    def test_top_coverage_edit_mode_reads_live_mesh(self):
        obj = scenes.make_table(name="Bench")
        enter_edit_mode(obj)
        self.assertEqual(self.top_coverage(), (False, FLAT_TOP))
        scenes.add_backrest(bmesh.from_edit_mesh(obj.data))
        self.assertEqual(self.top_coverage(), (True, ""))
        self.assertEqual(obj.mode, "EDIT")

    def test_top_coverage_non_mesh_and_missing(self):
        self.assertEqual(
            self.top_coverage(), (False, 'No object named "Bench" in this scene')
        )
        bench = scenes.add_object("Bench")
        self.assertEqual(
            self.top_coverage(), (False, '"Bench" is not a mesh (type: EMPTY)')
        )
        bench.name = "Other"
        scenes.add_object("Bench", bpy.data.meshes.new("Bench"))
        self.assertEqual(self.top_coverage(), (False, '"Bench" has no faces'))

    def test_top_coverage_does_not_change_scene(self):
        for mode in ("OBJECT", "EDIT"):
            with self.subTest(mode):
                scenes.reset()
                obj = scenes.make_bench()
                for vert in obj.data.vertices:
                    vert.select = vert.index % 3 == 0
                obj.select_set(True)
                bpy.context.view_layer.objects.active = obj
                if mode == "EDIT":
                    enter_edit_mode(obj)
                before = self.snapshot(obj)
                self.assertTrue(before["selected_verts"])
                self.assertEqual(self.top_coverage(), (True, ""))
                self.assertEqual(self.snapshot(obj), before)

    def top_coverage(self, at_most=0.2):
        return rules.top_coverage(bpy.context, "Bench", at_most)

    def wall_results(self):
        """top_parts for 4 parts, then top_parts_even."""
        return [
            rules.top_parts(bpy.context, "Wall", 4),
            rules.top_parts_even(bpy.context, "Wall"),
        ]

    def test_top_parts_ok_at_every_rotation(self):
        for turn in TURNS:
            with self.subTest(turn):
                scenes.reset()
                scenes.make_battlements(WALL_CUTS, (0, 2, 4, 6), rotation_z=turn)
                self.assertEqual(self.wall_results(), [(True, ""), (True, "")])

    def test_top_parts_one_missing_at_the_end(self):
        scenes.make_battlements(WALL_CUTS, (0, 2, 4))
        self.assertEqual(
            self.wall_results(),
            [(False, "3 separate parts reach the full height, needs 4"), (True, "")],
        )

    def test_top_parts_one_missing_in_the_middle(self):
        scenes.make_battlements(WALL_CUTS, (0, 2, 6))
        self.assertEqual(
            self.wall_results(),
            [
                (False, "3 separate parts reach the full height, needs 4"),
                (False, "The gaps at the top are 0.20 m to 0.60 m wide, but should all be equally wide"),
            ],
        )

    def test_top_parts_flat_top(self):
        scenes.make_battlements(WALL_CUTS, ())
        self.assertEqual(
            self.wall_results(),
            [
                (False, "1 part reaches the full height, needs 4"),
                (False, "Only 1 part reaches the full height, so there is no spacing to measure"),
            ],
        )

    def test_top_parts_neighbours_are_one_part(self):
        scenes.make_battlements(WALL_CUTS, (0, 1, 3, 5))
        self.assertEqual(
            self.wall_results()[0],
            (False, "3 separate parts reach the full height, needs 4"),
        )

    def test_top_parts_one_higher_or_lower(self):
        for height, found in ((0.3, "1 part reaches"), (0.1, "3 separate parts reach")):
            with self.subTest(height):
                scenes.reset()
                scenes.make_battlements(WALL_CUTS, (0, 2, 4, 6), heights={2: height})
                self.assertEqual(
                    self.wall_results()[0], (False, f"{found} the full height, needs 4")
                )
        scenes.reset()
        scenes.make_battlements(WALL_CUTS, (0, 2, 4, 6), heights={2: 0.205})
        self.assertEqual(self.wall_results(), [(True, ""), (True, "")])

    def test_top_parts_even_slid_cuts(self):
        # All cuts moved the same way, so the gaps are still equal.
        for slide, expected in (
            (0.08, (False, "The parts at the top are 0.12 m to 0.28 m wide, but should all be equally wide")),
            (0.005, (True, "")),
        ):
            for turn in TURNS:
                with self.subTest((slide, turn)):
                    scenes.reset()
                    inner = [x + slide for x in WALL_CUTS[1:-1]]
                    scenes.make_battlements([-0.7, *inner, 0.7], (0, 2, 4, 6), rotation_z=turn)
                    self.assertEqual(self.wall_results(), [(True, ""), expected])

    def test_top_parts_even_uses_the_difference(self):
        inner = [x + 0.08 for x in WALL_CUTS[1:-1]]
        scenes.make_battlements([-0.7, *inner, 0.7], (0, 2, 4, 6))
        self.assertTrue(rules.top_parts_even(bpy.context, "Wall", difference=0.6)[0])
        self.assertFalse(rules.top_parts_even(bpy.context, "Wall", difference=0.5)[0])

    def both_ends(self):
        return rules.top_parts_even(bpy.context, "Wall", both_ends=True)

    def test_top_parts_even_both_ends_ok_moved_turned_and_resized(self):
        for turn in TURNS:
            with self.subTest(turn):
                scenes.reset()
                wall = scenes.make_battlements(WALL_CUTS, (0, 2, 4, 6), rotation_z=turn)
                for vert in wall.data.vertices:  # what applying a scale does
                    vert.co.x *= 3
                    vert.co.z *= 1.5
                wall.location = (4, -3, 2)
                bpy.context.view_layer.update()
                self.assertEqual(self.both_ends(), (True, ""))

    def test_top_parts_even_both_ends_flat(self):
        for strips, raised, where in ((8, (0, 2, 4, 6), "one end"), (9, (1, 3, 5, 7), "both ends")):
            for turn in TURNS:
                with self.subTest((strips, turn)):
                    scenes.reset()
                    edges = [-0.7 + 1.4 * i / strips for i in range(strips + 1)]
                    scenes.make_battlements(edges, raised, rotation_z=turn)
                    # Off unless a lesson asks for it.
                    self.assertEqual(self.wall_results(), [(True, ""), (True, "")])
                    self.assertEqual(
                        self.both_ends(),
                        (
                            False,
                            f"The top is flat at {where}, but should start and end with a raised part. "
                            "You need one cut fewer than strips, so count the strips",
                        ),
                    )

    def test_top_parts_even_touching_parts(self):
        # Extrude Individual Faces lifts neighbours as separate parts, with no gap at all.
        wall = scenes.make_battlements(WALL_CUTS, ())
        bm = bmesh.new()
        bm.from_mesh(wall.data)
        tops = [f for f in bm.faces if all(abs(v.co.z - 0.9) < 1e-4 for v in f.verts)]
        tops.sort(key=lambda f: f.calc_center_median().x)
        for face in bmesh.ops.extrude_discrete_faces(bm, faces=tops[:4])["faces"]:
            for vert in face.verts:
                vert.co.z += 0.2
        bm.to_mesh(wall.data)
        bm.free()
        self.assertEqual(
            self.wall_results(),
            [
                (True, ""),
                (False, "Some parts at the top touch each other, but there should be a gap between them"),
            ],
        )

    def test_top_parts_min_height(self):
        low = (False, "The parts at the top rise only 0.02 m, needs at least 0.1 m")
        for height, expected in ((0.02, low), (0.1, (True, "")), (0.2, (True, ""))):
            with self.subTest(height):
                scenes.reset()
                raised = (0, 2, 4, 6)
                scenes.make_battlements(WALL_CUTS, raised, heights=dict.fromkeys(raised, height))
                self.assertEqual(rules.top_parts(bpy.context, "Wall", 4, min_height=0.1), expected)
                self.assertEqual(rules.top_parts(bpy.context, "Wall", 4), (True, ""))

    def test_top_parts_ignore_loose_vertices(self):
        mesh = scenes.make_battlements(WALL_CUTS, (0, 2, 4, 6)).data
        mesh.vertices.add(1)
        mesh.vertices[-1].co = (0, 0, 5)
        self.assertEqual(self.wall_results(), [(True, ""), (True, "")])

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


DOUBLED_WALLS = (
    "Some walls lie on top of each other. Press Ctrl + Z until the front is flat, "
    "inset the faces, then push them in once"
)
THROUGH_THE_BACK = (
    "A panel reaches the back or goes through it. Press Ctrl + Z until it is flat again, "
    "then press E and type a smaller number with a minus sign"
)


class SunkenPanelTests(unittest.TestCase):
    """sunken_panels and panel_depth, on boards with panels in their front."""

    def setUp(self):
        scenes.reset()

    def count(self, count=3):
        return rules.sunken_panels(bpy.context, "Board", count)

    def depth(self, depth=0.06, **options):
        return rules.panel_depth(bpy.context, "Board", depth, **options)

    def edit(self, obj, change):
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        change(bm)
        bm.to_mesh(obj.data)
        bm.free()

    def test_three_panels_ok(self):
        scenes.make_board()
        self.assertEqual(self.count(), (True, ""))
        self.assertEqual(self.depth(), (True, ""))

    def test_two_panels(self):
        scenes.make_board(panels=2)
        self.assertEqual(self.count(), (False, "Has 2 sunken panels, needs 3"))
        self.assertEqual(self.depth(), (True, ""))

    def test_flat_board_has_none(self):
        scenes.make_board(panels=0)
        self.assertEqual(self.count(), (False, "Has 0 sunken panels, needs 3"))
        self.assertEqual(self.depth(), (False, "There is no sunken panel to measure"))

    def test_inset_that_is_not_pushed_in_does_not_count(self):
        scenes.make_board(depth=0)  # also what a cancelled extrude leaves behind
        self.assertEqual(self.count(), (False, "Has 0 sunken panels, needs 3"))

    def test_raised_panels_do_not_count(self):
        scenes.make_board(depth=-0.06)
        self.assertEqual(self.count(), (False, "Has 0 sunken panels, needs 3"))

    def test_faces_inset_as_one_region_are_one_panel(self):
        def region(bm):
            front = [face for face in bm.faces if face.normal.y < -0.99]
            bmesh.ops.inset_region(bm, faces=front, thickness=0.1, use_even_offset=True)
            scenes.push_in(bm, front, 0.06)

        self.edit(scenes.make_board(panels=0), region)
        self.assertEqual(self.count(), (False, "Has 1 sunken panel, needs 3"))
        self.assertEqual(self.depth(), (True, ""))

    def test_wrong_depth(self):
        scenes.make_board(depth=0.02)
        self.assertEqual(self.count(), (True, ""))
        self.assertEqual(
            self.depth(), (False, "At least one panel is 0.020 m deep, needs 0.060 m")
        )

    def test_one_panel_with_the_wrong_depth(self):
        scenes.make_board(depth=(0.06, 0.09, 0.06))
        self.assertEqual(
            self.depth(), (False, "At least one panel is 0.090 m deep, needs 0.060 m")
        )
        scenes.reset()
        scenes.make_board(panels=1, depth=0.02)
        self.assertEqual(self.depth(), (False, "The panel is 0.020 m deep, needs 0.060 m"))

    def test_depth_tolerance(self):
        for deep, ok in ((0.05, True), (0.07, True), (0.045, False), (0.075, False)):
            with self.subTest(deep):
                scenes.reset()
                scenes.make_board(depth=deep, location=(3, -2, 1.5), rotation_z=0.6)
                self.assertEqual(self.depth()[0], ok)
                self.assertTrue(self.depth(tolerance=0.02)[0])

    def test_moved_turned_and_mirrored(self):
        for turn in TURNS:
            for mirror in (1, -1):
                with self.subTest(turn=turn, mirror=mirror):
                    scenes.reset()
                    board = scenes.make_board(location=(3, -2, 1.5), rotation_z=turn)
                    board.scale.x = mirror
                    bpy.context.view_layer.update()
                    self.assertEqual(self.count(), (True, ""))
                    self.assertEqual(self.depth(), (True, ""))

    def test_depth_is_in_world_space(self):
        board = scenes.make_board(depth=0.03)
        board.scale.y = 2
        bpy.context.view_layer.update()
        self.assertEqual(self.depth(), (True, ""))

    def test_inside_out_mesh(self):
        board = scenes.make_board()
        self.edit(board, lambda bm: bmesh.ops.reverse_faces(bm, faces=bm.faces))
        self.assertEqual(self.count(), (True, ""))

    def test_extra_ring_and_cut_faces_still_count(self):
        def cut(bm):
            geometry = [*bm.verts, *bm.edges, *bm.faces]
            bmesh.ops.bisect_plane(bm, geom=geometry, plane_co=(0.1, 0, 0), plane_no=(1, 0, 0))
            geometry = [*bm.verts, *bm.edges, *bm.faces]
            bmesh.ops.bisect_plane(bm, geom=geometry, plane_co=(0, -0.02, 0), plane_no=(0, 1, 0))

        self.edit(scenes.make_board(), cut)
        self.assertEqual(self.count(), (True, ""))
        self.assertEqual(self.depth(), (True, ""))

    def test_slanted_walls_count(self):
        def slant(bm):
            for vert in bm.verts:
                if abs(vert.co.y - 0.01) < 1e-4:
                    vert.co.x *= 0.7

        self.edit(scenes.make_board(), slant)
        self.assertEqual(self.count(), (True, ""))
        self.assertEqual(self.depth(), (True, ""))

    def test_edit_mode_reads_live_mesh_and_changes_nothing(self):
        board = scenes.make_board(panels=2)
        enter_edit_mode(board)
        bm = bmesh.from_edit_mesh(board.data)
        self.assertFalse(self.count()[0])
        low = next(f for f in bm.faces if f.normal.y < -0.99 and f.calc_center_median().z < 0.5)
        bmesh.ops.inset_individual(bm, faces=[low], thickness=0.1, use_even_offset=True)
        scenes.push_in(bm, [low], 0.06)
        before = [tuple(vert.co) for vert in bm.verts], len(bm.faces)
        self.assertEqual(self.count(), (True, ""))
        self.assertEqual(self.depth(), (True, ""))
        self.assertEqual(([tuple(vert.co) for vert in bm.verts], len(bm.faces)), before)
        self.assertEqual(board.mode, "EDIT")

    def test_a_table_has_no_panels(self):
        scenes.make_table(name="Board")
        self.assertEqual(self.count(0), (True, ""))

    def test_no_crossed_faces(self):
        # The lowest face is 0.5 high, so its border fits below 0.25 and only touches there.
        for thickness, crossed in ((0.1, 0), (0.24, 0), (0.25, 0), (0.3, 2), (1, 12)):
            for turn in TURNS:
                with self.subTest(thickness=thickness, turn=turn):
                    scenes.reset()
                    scenes.make_board(thickness=thickness, location=(3, -2, 1), rotation_z=turn)
                    found = rules.no_crossed_faces(bpy.context, "Board")
                    wanted = f"{crossed} faces are folded over, with edges that cross"
                    self.assertEqual(found, (False, wanted) if crossed else (True, ""))

    def test_panels_with_crossed_faces_are_not_counted(self):
        # The direction and depth of such panels mean nothing.
        for thickness in (0.3, 0.5, 1):
            with self.subTest(thickness):
                scenes.reset()
                scenes.make_board(thickness=thickness)
                folded = "Some faces are folded over, so the panels can't be judged"
                self.assertEqual(self.count(), (False, folded))
                self.assertEqual(self.depth(), (False, folded))

    def push_again(self, bm, depth):
        """Extrude the floor of each panel once more."""
        # The panels made with depth 0 lie inside their border, which is 0.1 wide.
        for face in self.floors(bm):
            scenes.push_in(bm, [face], depth)

    def floors(self, bm):
        return [
            face
            for face in bm.faces
            if face.normal.y < -0.99 and all(abs(vert.co.x) < 0.36 for vert in face.verts)
        ]

    def test_cancelled_extrude_changes_nothing(self):
        for depth in (0.06, 0.02):
            for turn in TURNS:
                with self.subTest(depth=depth, turn=turn):
                    scenes.reset()
                    board = scenes.make_board(depth=0, location=(3, -2, 1.5), rotation_z=turn)
                    self.edit(board, lambda bm: self.push_again(bm, 0))
                    self.assertEqual(self.count(0), (True, ""))
                    self.edit(board, lambda bm: self.push_again(bm, depth))
                    self.edit(board, lambda bm: self.push_again(bm, 0))
                    self.assertEqual(self.count(), (True, ""))
                    self.assertEqual(self.depth(depth), (True, ""))
                    self.assertEqual(self.depth(depth + 0.02)[0], False)

    def test_sunken_without_a_border(self):
        def front(bm):
            return [face for face in bm.faces if face.normal.y < -0.99]

        def together(bm):
            scenes.push_in(bm, front(bm), 0.06)

        def one_at_a_time(bm):
            for face in front(bm):
                scenes.push_in(bm, [face], 0.06)

        def only_the_lowest(bm):
            low = min(front(bm), key=lambda face: face.calc_center_median().z)
            scenes.push_in(bm, [low], 0.06)

        for push, panels in ((together, 0), (one_at_a_time, 0), (only_the_lowest, 2)):
            for turn in TURNS:
                with self.subTest(push.__name__, turn=turn):
                    scenes.reset()
                    board = scenes.make_board(panels=panels, location=(3, -2, 1.5), rotation_z=turn)
                    self.edit(board, push)
                    self.assert_both_say(DOUBLED_WALLS)

    def assert_both_say(self, detail):
        self.assertEqual(self.count(), (False, detail))
        self.assertEqual(self.depth(), (False, detail))

    def test_pushed_more_than_once(self):
        for what, depths in (
            ("out, then in", (-0.06, 0.12)),
            ("out, flush, then in", (-0.06, 0.06, 0.06)),
            ("out, then flush", (-0.06, 0.06)),
            ("too far, then back", (0.12, -0.06)),
            ("to the back, then back", (0.1, -0.04)),
        ):
            for turn in TURNS:
                with self.subTest(what, turn=turn):
                    scenes.reset()
                    board = scenes.make_board(depth=0, location=(3, -2, 1.5), rotation_z=turn)
                    for depth in depths:
                        self.edit(board, lambda bm: self.push_again(bm, depth))
                    self.assert_both_say(DOUBLED_WALLS)

    def test_pushed_in_two_steps_in_the_same_direction_ok(self):
        board = scenes.make_board(depth=0.03)
        self.edit(board, lambda bm: self.push_again(bm, 0.03))
        self.assertEqual(self.count(), (True, ""))
        self.assertEqual(self.depth(), (True, ""))

    def test_pushed_through_the_back(self):
        for panels in (1, 2, 3):
            for depth in (0.1, 0.12, 0.2, 0.3, 0.6, 5):
                for turn in TURNS:
                    for mirror in (1, -1):
                        with self.subTest(panels=panels, depth=depth, turn=turn, mirror=mirror):
                            scenes.reset()
                            board = scenes.make_board(
                                panels, depth, location=(3, -2, 1.5), rotation_z=turn
                            )
                            board.rotation_euler.x = turn / 2
                            board.scale.x = mirror
                            bpy.context.view_layer.update()
                            self.assert_both_say(THROUGH_THE_BACK)

    def test_knob_on_a_panel_is_not_the_back(self):
        def knob(bm):
            # Its underside lies on the middle panel, which is at y = 0.01.
            at = Matrix.Translation((0, -0.015, 0.85))
            bmesh.ops.create_cube(bm, size=0.05, matrix=at)

        self.edit(scenes.make_board(), knob)
        self.assertEqual(self.count(), (True, ""))
        self.assertEqual(self.depth(), (True, ""))

    def test_narrow_border_and_small_board(self):
        scenes.make_board(thickness=0.0005)
        self.assertEqual(self.count(), (True, ""))
        self.assertEqual(self.depth(), (True, ""))
        scenes.reset()
        board = scenes.make_board(location=(300, 300, 0), rotation_z=0.6)
        board.scale = (0.01, 0.01, 0.01)
        bpy.context.view_layer.update()
        self.assertEqual(self.count(), (True, ""))
        self.assertEqual(self.depth(0.0006, tolerance=0.0001), (True, ""))

    def test_inset_with_a_depth_ok(self):
        # Holding Ctrl during an inset sets a depth. The borders themselves slant, right from the edge.
        def slanted_borders(bm):
            front = [face for face in bm.faces if face.normal.y < -0.99]
            bmesh.ops.inset_individual(
                bm, faces=front, thickness=0.1, depth=-0.06, use_even_offset=True
            )

        for turn in TURNS:
            with self.subTest(turn):
                scenes.reset()
                board = scenes.make_board(panels=0, location=(3, -2, 1.5), rotation_z=turn)
                self.edit(board, slanted_borders)
                self.assertEqual(self.count(), (True, ""))
                self.assertEqual(self.depth(), (True, ""))

    def test_bevelled_edges_are_not_panels(self):
        def bevel(bm):
            bmesh.ops.bevel(
                bm, geom=bm.edges[:], offset=0.005, segments=2, profile=0.5, affect="EDGES"
            )

        self.edit(scenes.make_board(), bevel)
        self.assertEqual(self.count(), (True, ""))
        self.assertEqual(self.depth(), (True, ""))

    def test_one_reversed_face_is_not_a_doubled_wall(self):
        def reverse_one(bm):
            back = [face for face in bm.faces if face.normal.y > 0.99]
            bmesh.ops.reverse_faces(bm, faces=back[:1])

        self.edit(scenes.make_board(), reverse_one)
        self.assertEqual(self.count(), (True, ""))

    def test_no_crossed_faces_allows_a_table_and_a_folded_face(self):
        scenes.make_table(name="Board")
        self.assertEqual(rules.no_crossed_faces(bpy.context, "Board"), (True, ""))
        scenes.reset()
        scenes.make_board(depth=0)  # its walls have no area
        self.assertEqual(rules.no_crossed_faces(bpy.context, "Board"), (True, ""))


NO_RING = "No whole ring of faces is narrower than the parts above and below it"
WIDER_RING = "A ring is wider than the parts above and below it, but it should be narrower"
HARDLY_NARROWER = (
    "A ring is only a little narrower than the parts above and below it. "
    "Select all of it and scale it in further"
)
LOPSIDED = "A ring goes in further on some sides than on others. It must be narrower all the way round"
AT_AN_END = (
    "The narrow part reaches the very top or the very bottom. It needs a wider part above it and "
    "below it, in one piece with it"
)
ONE_LINE = (
    "Only one line round the model is narrower than the parts above and below it. "
    "A ring of faces has two. Press Ctrl + Z, then scale one whole ring of faces"
)
LINES_APART = (
    "Some narrow lines have a wider line between them, so they don't make one ring. "
    "Press Ctrl + Z, then scale one whole ring of faces"
)
SHUT = "A ring is squeezed shut or almost shut, so hardly anything is left of its width"
UNEVEN = (
    "Some points are not level with the points next to them, so the rings can't be measured. "
    "Press Ctrl + Z until the lines round the model are level again"
)
WAIST = {2: 0.5, 3: 0.5}


def middle_of(verts):
    """The median point of some vertices, which S scales them around."""
    total = verts[0].co.copy()
    for vert in verts[1:]:
        total += vert.co
    return total / len(verts)


class NarrowRingTests(unittest.TestCase):
    """narrow_rings, on round posts with a loose cap on top."""

    def setUp(self):
        scenes.reset()

    def rings(self, count=1, **options):
        return rules.narrow_rings(bpy.context, "Post", count, **options)

    def edit(self, obj, change):
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        change(bm)
        bm.to_mesh(obj.data)
        bm.free()

    def test_one_narrow_ring_ok(self):
        scenes.make_post(WAIST)
        self.assertEqual(self.rings(), (True, ""))

    def test_ring_that_also_got_lower_ok(self):
        # S without Shift + Z: the two lines of the ring also move towards each other.
        scenes.make_post({2: (0.5, 0.45), 3: (0.5, 0.55)})
        self.assertEqual(self.rings(), (True, ""))

    def test_square_post_and_post_without_a_cap_ok(self):
        for sides, cap in ((4, 1.0), (12, None), (32, None)):
            with self.subTest(sides=sides, cap=cap):
                scenes.reset()
                scenes.make_post(WAIST, cap=cap, sides=sides)
                self.assertEqual(self.rings(), (True, ""))

    def test_plain_post_has_none(self):
        scenes.make_post()
        self.assertEqual(self.rings(), (False, NO_RING))

    def test_moved_turned_resized_and_mirrored(self):
        for turn in TURNS:
            with self.subTest(turn):
                scenes.reset()
                scenes.make_post(WAIST, location=(4, -3, 2), rotation_z=turn, scale=(-2, 1.5, 1.2))
                self.assertEqual(self.rings(), (True, ""))
                scenes.reset()
                scenes.make_post(location=(4, -3, 2), rotation_z=turn, scale=(-2, 1.5, 1.2))
                self.assertEqual(self.rings(), (False, NO_RING))

    def test_width_is_in_world_space(self):
        # Wider at the foot and the top only through the object's own scale: still one shape.
        post = scenes.make_post({2: 0.95, 3: 0.95}, scale=(3, 3, 1))
        self.assertEqual(self.rings(), (False, HARDLY_NARROWER))
        post.scale = (1, 1, 40)
        bpy.context.view_layer.update()
        self.assertEqual(self.rings(), (False, HARDLY_NARROWER))

    def test_wider_ring(self):
        scenes.make_post({2: 1.5, 3: 1.5})
        self.assertEqual(self.rings(), (False, WIDER_RING))

    def test_hardly_narrower_ring(self):
        scenes.make_post({2: 0.95, 3: 0.95})
        self.assertEqual(self.rings(), (False, HARDLY_NARROWER))
        self.assertEqual(self.rings(at_most=0.96), (True, ""))

    def test_uses_the_limit(self):
        scenes.make_post({2: 0.7, 3: 0.7})
        self.assertEqual(self.rings(), (True, ""))
        self.assertEqual(self.rings(at_most=0.6), (False, HARDLY_NARROWER))

    def test_exactly_at_the_limit_passes_at_every_rotation(self):
        for turn in TURNS:
            with self.subTest(turn):
                scenes.reset()
                scenes.make_post({2: 0.9, 3: 0.9}, rotation_z=turn)
                self.assertEqual(self.rings(), (True, ""))

    def test_one_narrow_line_is_not_a_ring(self):
        scenes.make_post({2: 0.5})
        self.assertEqual(self.rings(), (False, ONE_LINE))

    def test_narrow_end_is_not_a_ring(self):
        for what, loops in (("top", {4: 0.5, 5: 0.5}), ("foot", {0: 0.5, 1: 0.5})):
            with self.subTest(what):
                scenes.reset()
                scenes.make_post(loops)
                self.assertEqual(self.rings(), (False, AT_AN_END))

    def test_whole_post_made_smaller_has_none(self):
        scenes.make_post({number: 0.5 for number in range(6)})
        self.assertEqual(self.rings(), (False, NO_RING))

    def test_parts_are_measured_apart(self):
        # An urn: a belly, a neck at the top and a lid. The lid is wider than the neck,
        # but it is another part, so the neck has nothing wider above it.
        urn = {2: (1.3, 0.37), 3: (1.3, 0.63), 4: 0.5, 5: 0.5}
        scenes.make_post(urn, cap=0.6)
        self.assertEqual(self.rings(), (False, WIDER_RING))
        scenes.reset()
        scenes.make_post({4: 0.5, 5: 0.5}, cap=1.0)
        self.assertEqual(self.rings(), (False, AT_AN_END))

    def test_counts_the_rings(self):
        scenes.make_post({1: 0.5, 2: 0.5, 3: 0.5, 4: 0.5})
        self.assertEqual(self.rings(), (True, ""), "rings next to each other are one")
        scenes.reset()
        scenes.make_post(WAIST)
        self.assertEqual(self.rings(count=2), (False, "Has 1 narrow ring, needs 2"))
        scenes.reset()
        wide, narrow = 0.25, 0.125
        widths = (wide, wide, narrow, narrow, wide, narrow, narrow, wide, wide)
        bm = bmesh.new()
        scenes.add_tube(bm, wide, [(number * 0.1, width) for number, width in enumerate(widths)])
        mesh = bpy.data.meshes.new("Post")
        bm.to_mesh(mesh)
        bm.free()
        scenes.add_object("Post", mesh)
        bpy.context.view_layer.update()
        self.assertEqual(self.rings(), (False, "Has 2 narrow rings, needs 1"))
        self.assertEqual(self.rings(count=2), (True, ""))

    def test_ring_with_a_slope_on_both_sides_ok(self):
        scenes.make_post({1: 0.8, 2: 0.5, 3: 0.5, 4: 0.8})
        self.assertEqual(self.rings(), (True, ""))

    def make_tube(self, levels):
        """A tube named Post with a line round it at each height and radius."""
        bm = bmesh.new()
        scenes.add_tube(bm, 0.25, levels)
        mesh = bpy.data.meshes.new("Post")
        bm.to_mesh(mesh)
        bm.free()
        scenes.add_object("Post", mesh)
        bpy.context.view_layer.update()

    def test_ring_between_flat_steps_ok(self):
        # A spool. At each step two lines are at one height, a wide one and a narrow one.
        self.make_tube([(0, 0.5), (0.2, 0.5), (0.2, 0.25), (0.8, 0.25), (0.8, 0.5), (1, 0.5)])
        self.assertEqual(self.rings(), (True, ""))

    def test_ring_that_stands_on_a_flat_step_ok(self):
        # What S does to a ring when the pivot is the 3D cursor on the floor: narrower and lower.
        self.make_tube([(0, 0.5), (0.4, 0.5), (0.4, 0.25), (0.6, 0.25), (1.6, 0.5), (2, 0.5)])
        self.assertEqual(self.rings(), (True, ""))

    def test_a_step_is_not_a_ring(self):
        for what, levels in (
            ("a mushroom", [(0, 0.2), (1, 0.2), (1, 0.5), (1.2, 0.5)]),
            ("a plinth", [(0, 0.5), (0.2, 0.5), (0.2, 0.2), (1, 0.2)]),
            ("one narrow line on a step", [(0, 0.5), (0.4, 0.5), (0.4, 0.25), (1, 0.5), (1.4, 0.5)]),
        ):
            with self.subTest(what):
                scenes.reset()
                self.make_tube(levels)
                wanted = ONE_LINE if "line" in what else AT_AN_END
                self.assertEqual(self.rings(), (False, wanted))

    def test_squeezed_shut(self):
        for what, loops in (
            ("to a line", {2: 0.0, 3: 0.0}),
            ("to a point", {2: (0.0, 0.5), 3: (0.0, 0.5)}),
            ("nearly", {2: 0.04, 3: 0.04}),
        ):
            with self.subTest(what):
                scenes.reset()
                scenes.make_post(loops)
                self.assertEqual(self.rings(), (False, SHUT))

    def test_one_side_scaled_is_uneven(self):
        def squeeze_a_strip(bm):
            # What S does to the strip of faces from top to bottom that Alt + Click gives
            # in face select when the mouse is nearest a line that lies flat.
            strip = [v for v in bm.verts if v.co.x > 0.2 and v.co.y > -0.01 and v.co.z < 0.99]
            middle = middle_of(strip)
            for vert in strip:
                vert.co = middle + (vert.co - middle) * 0.5

        post = scenes.make_post()
        self.edit(post, squeeze_a_strip)
        self.assertEqual(self.rings(), (False, UNEVEN))

    def test_half_a_ring_scaled_is_uneven_or_lopsided(self):
        def squeeze_the_front(keep_height):
            def squeeze(bm):
                front = [v for v in bm.verts if v.co.y < 0.01 and 0.3 < v.co.z < 0.7]
                middle = middle_of(front)
                for vert in front:
                    moved = middle + (vert.co - middle) * 0.5
                    vert.co = (moved.x, moved.y, vert.co.z if keep_height else moved.z)

            return squeeze

        self.edit(scenes.make_post(), squeeze_the_front(keep_height=False))
        self.assertEqual(self.rings(), (False, UNEVEN))
        scenes.reset()
        self.edit(scenes.make_post(), squeeze_the_front(keep_height=True))
        self.assertEqual(self.rings(), (False, LOPSIDED))

    def test_one_point_moved_is_uneven(self):
        def lift_a_point(bm):
            next(v for v in bm.verts if abs(v.co.z - 0.4) < 1e-4).co.z += 0.05

        self.edit(scenes.make_post(WAIST), lift_a_point)
        self.assertEqual(self.rings(), (False, UNEVEN))

    def test_points_within_tolerance_are_level(self):
        def lift_a_point(bm):
            next(v for v in bm.verts if abs(v.co.z - 0.4) < 1e-4).co.z += 0.005

        self.edit(scenes.make_post(WAIST), lift_a_point)
        self.assertEqual(self.rings(), (True, ""))
        self.assertEqual(self.rings(tolerance=0.001), (False, UNEVEN))

    def test_a_pointed_top_is_level(self):
        def add_a_point(bm):
            top = max((f for f in bm.faces if len(f.verts) > 4), key=lambda f: f.calc_center_median().z)
            bmesh.ops.poke(bm, faces=[top], offset=0.3)

        self.edit(scenes.make_post(WAIST, cap=None), add_a_point)
        self.assertEqual(self.rings(), (True, ""))

    def test_ignores_loose_vertices(self):
        post = scenes.make_post(WAIST)
        self.edit(post, lambda bm: bm.verts.new((3, 3, 0.5)))
        self.assertEqual(self.rings(), (True, ""))

    def test_a_table_and_a_board_have_none(self):
        scenes.make_table(name="Post")
        self.assertEqual(self.rings(), (False, NO_RING))
        scenes.reset()
        # The panels are narrow, but the board goes on beside them at every height.
        scenes.make_board(name="Post")
        self.assertEqual(self.rings(), (False, NO_RING))

    def test_ignores_edges_without_a_face(self):
        def add_a_wire(bm):
            start = next(v for v in bm.verts if abs(v.co.z - 0.4) < 1e-4)
            bm.edges.new((start, bm.verts.new((3, 3, 0.9))))

        self.edit(scenes.make_post(WAIST), add_a_wire)
        self.assertEqual(self.rings(), (True, ""))

    def test_edit_mode_reads_live_mesh_and_changes_nothing(self):
        post = scenes.make_post()
        enter_edit_mode(post)
        self.assertEqual(self.rings(), (False, NO_RING))
        bm = bmesh.from_edit_mesh(post.data)
        for vert in bm.verts:
            if 0.3 < vert.co.z < 0.7:
                vert.co.x *= 0.5
                vert.co.y *= 0.5
        before = [tuple(vert.co) for vert in bm.verts], [vert.select for vert in bm.verts]
        self.assertEqual(self.rings(), (True, ""))
        self.assertEqual(post.mode, "EDIT")
        after = bmesh.from_edit_mesh(post.data)
        self.assertEqual(([tuple(v.co) for v in after.verts], [v.select for v in after.verts]), before)

    def test_leaning_and_lying_down_ok(self):
        for degrees in (1, 3, 10, 45, 90, 180):
            for axis in (0, 1):
                with self.subTest(degrees=degrees, axis=axis):
                    scenes.reset()
                    post = scenes.make_post(WAIST, location=(4, -3, 2), scale=(-2, 1.5, 1.2))
                    post.rotation_euler[axis] = math.radians(degrees)
                    bpy.context.view_layer.update()
                    self.assertEqual(self.rings(), (True, ""))

    def test_leaning_is_measured_the_same(self):
        for loops, wanted in (
            ({}, NO_RING),
            ({4: 0.5, 5: 0.5}, AT_AN_END),
            ({2: 0.95, 3: 0.95}, HARDLY_NARROWER),
        ):
            with self.subTest(wanted):
                scenes.reset()
                scenes.make_post(loops).rotation_euler.x = math.radians(30)
                bpy.context.view_layer.update()
                self.assertEqual(self.rings(), (False, wanted))

    def test_leaning_under_a_stretched_parent_ok(self):
        # The parent's scale shears the post. Its lines are still level with each other.
        parent = scenes.add_object("Parent", bpy.data.meshes.new("Parent"))
        parent.scale = (1, 1, 2)
        post = scenes.make_post(WAIST)
        post.parent = parent
        post.rotation_euler.x = math.radians(30)
        bpy.context.view_layer.update()
        self.assertEqual(self.rings(), (True, ""))

    def test_a_tiny_post_is_measured_like_a_big_one(self):
        for size in (0.001, 0.02, 100):
            for loops, wanted in ((WAIST, (True, "")), ({}, (False, NO_RING))):
                with self.subTest(size=size, wanted=wanted):
                    scenes.reset()
                    scenes.make_post(loops, scale=(size, size, size))
                    self.assertEqual(self.rings(), wanted)

    def test_ring_scaled_along_one_axis(self):
        def flatten(bm):
            for vert in bm.verts:
                if 0.3 < vert.co.z < 0.7:
                    vert.co.x *= 0.5

        for turn in TURNS:
            with self.subTest(turn):
                scenes.reset()
                self.edit(scenes.make_post(rotation_z=turn), flatten)
                self.assertEqual(self.rings(), (False, LOPSIDED))

    def test_part_of_a_ring_scaled(self):
        # Whatever the number is, the ring is not "only a little narrower" when one side stays out.
        for corners in (2, 3, 6, 8, 11):
            for times in (0.3, 0.5, 0.7):
                with self.subTest(corners=corners, times=times):

                    def squeeze(bm):
                        ring = [v for v in bm.verts if 0.3 < v.co.z < 0.7]
                        ring.sort(key=lambda v: round(math.atan2(v.co.y, v.co.x), 3))
                        chosen = ring[: 2 * corners]
                        middle = middle_of(chosen)
                        for vert in chosen:
                            vert.co.xy = middle.xy + (vert.co.xy - middle.xy) * times

                    scenes.reset()
                    self.edit(scenes.make_post(), squeeze)
                    self.assertEqual(self.rings(at_most=0.75), (False, LOPSIDED))

    def test_ring_hardly_wider(self):
        scenes.make_post({2: 1.05, 3: 1.05})
        self.assertEqual(self.rings(), (False, WIDER_RING))
        self.assertEqual(self.rings(at_most=0.75), (False, WIDER_RING))

    def test_only_the_top_line_narrower(self):
        scenes.make_post({5: 0.5})
        self.assertEqual(self.rings(), (False, AT_AN_END))

    def test_narrow_lines_with_a_wider_one_between(self):
        scenes.make_post({2: 0.5, 4: 0.5})
        self.assertEqual(self.rings(), (False, LINES_APART))

    def test_ring_pushed_through_the_line_under_it(self):
        # S with 0.4 round the 3D cursor on the floor. The ring's lower line is inside the foot.
        scenes.make_post({2: (0.4, 0.16), 3: (0.4, 0.24)})
        self.assertEqual(self.rings(), (False, ONE_LINE))

    def test_a_ring_hidden_inside_the_foot(self):
        # The same with 0.3: the ring is inside the foot, whose wall is as wide as before.
        scenes.make_post({2: (0.3, 0.12), 3: (0.3, 0.18)})
        self.assertEqual(self.rings(), (False, NO_RING))

    def test_faces_left_behind_in_the_same_place_count_once(self):
        # E on everything and then Esc leaves a second copy exactly on the first.
        self.edit(
            scenes.make_post(WAIST),
            lambda bm: bmesh.ops.duplicate(bm, geom=[*bm.verts, *bm.edges, *bm.faces]),
        )
        self.assertEqual(self.rings(), (True, ""))
