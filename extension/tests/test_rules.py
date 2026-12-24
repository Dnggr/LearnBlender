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
        "face_count": rules.face_count(bpy.context, NAME, count=6),
        "top_slope": rules.top_slope(bpy.context, NAME, drop=0.8, low=0.2),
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
                "face_count": rules.face_count,
                "top_slope": rules.top_slope,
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


LEVEL_TOP = "The top is level, so it does not slope yet"
BENT_TOP = "The top is bent, so its corners do not lie on one flat slope"
MORE_FACES = "Has more than 6 faces, and some of them may lie hidden on top of others"


def goes_down(found, wanted="0.80"):
    return f"The top goes down {found} m from its high side to its low side, needs {wanted} m"


def low_side(found, wanted="0.20"):
    return f"The low side of the top is {found} m above the lowest point of the object, needs {wanted} m"


class RampTests(unittest.TestCase):
    """face_count and top_slope, on blocks of 1 m whose top corners were moved."""

    def setUp(self):
        scenes.reset()

    def faces(self, count=6):
        return rules.face_count(bpy.context, "Ramp", count)

    def slope(self, drop=0.8, low=0.2, **options):
        return rules.top_slope(bpy.context, "Ramp", drop, low, **options)

    def edit(self, obj, change):
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        change(bm)
        bm.to_mesh(obj.data)
        bm.free()

    def test_ramp_ok(self):
        scenes.make_ramp()
        self.assertEqual(self.faces(), (True, ""))
        self.assertEqual(self.slope(), (True, ""))

    def test_slope_to_any_side_ok(self):
        for moved in ((0, -0.8, -0.8, 0), (0, 0, -0.8, -0.8), (-0.8, 0, 0, -0.8)):
            with self.subTest(moved):
                scenes.reset()
                scenes.make_ramp(moved)
                self.assertEqual(self.slope(), (True, ""))

    def test_block_and_moved_top_are_level(self):
        for moved in ((0, 0, 0, 0), (-0.8, -0.8, -0.8, -0.8), (1.5, 1.5, 1.5, 1.5)):
            with self.subTest(moved):
                scenes.reset()
                scenes.make_ramp(moved)
                self.assertEqual(self.faces(), (True, ""))
                self.assertEqual(self.slope(), (False, LEVEL_TOP))

    def test_one_or_three_corners_moved_is_bent(self):
        moves = ((-0.8, 0, 0, 0), (-0.8, -0.8, -0.8, 0), (-0.8, 0, -0.8, 0), (0, 0, 0.5, 0))
        for moved in moves:
            with self.subTest(moved):
                scenes.reset()
                scenes.make_ramp(moved)
                self.assertEqual(self.slope(), (False, BENT_TOP))

    def test_the_lesson_crystal_is_bent(self):
        scenes.make_ramp((1.0, 1.0, 2.0, 1.5))
        self.assertEqual(self.slope(), (False, BENT_TOP))

    def test_wrong_drop(self):
        for down, found in ((-0.5, "0.50"), (-1.6, "1.60"), (-8.0, "8.00")):
            with self.subTest(down):
                scenes.reset()
                scenes.make_ramp((down, down, 0, 0))
                self.assertEqual(self.slope(), (False, goes_down(found)))

    def test_edge_that_reaches_the_ground(self):
        # The front has no area then, and the top ends on the bottom's edge.
        scenes.make_ramp((-1, -1, 0, 0))
        self.assertEqual(self.slope(), (False, goes_down("1.00")))
        self.assertEqual(self.slope(drop=1.0, low=0.0), (True, ""))

    def test_edge_that_went_up(self):
        scenes.make_ramp((0.8, 0.8, 0, 0))
        self.assertEqual(self.slope(), (False, low_side("1.00")))
        self.assertEqual(self.slope(low=None), (True, ""))
        self.assertEqual(self.slope(low=1.0), (True, ""))

    def test_edge_moved_sideways_is_level(self):
        """Without Z the edge slides along the top's own height, and the side below it leans."""
        for axis in ("x", "y"):
            for sign in (-1, 1):
                for corners in ((0, 1), (1, 2), (2, 3), (3, 0)):
                    with self.subTest(axis=axis, sign=sign, corners=corners):
                        scenes.reset()
                        block = scenes.make_ramp((0, 0, 0, 0))
                        for corner in corners:
                            setattr(
                                block.data.vertices[4 + corner].co,
                                axis,
                                getattr(block.data.vertices[4 + corner].co, axis) + 0.8 * sign,
                            )
                        self.assertEqual(self.slope(), (False, LEVEL_TOP))

    def test_edge_moved_down_and_into_the_block_is_bent(self):
        """The leaning side points up more than the slope, but it is not the whole top."""
        for inwards in (0.3, 0.9):
            with self.subTest(inwards):
                scenes.reset()
                block = scenes.make_ramp()
                for vert in block.data.vertices:
                    if abs(vert.co.z - 0.2) < 1e-5:
                        vert.co.y += inwards
                self.assertEqual(self.slope(), (False, BENT_TOP))

    def test_a_side_moved_with_its_bottom_edge(self):
        block = scenes.make_ramp()
        for vert in block.data.vertices:
            if vert.co.y < 0 and vert.co.z < 0.1:
                vert.co.z -= 0.8
        self.assertEqual(self.slope(), (False, low_side("1.00")))

    def test_resized_ramps_ok(self):
        for scale in ((3, 2, 1), (1, 0.5, 1), (-1, 0.5, 1), (0.5, 4, 1)):
            for turn in (0, 2.1):
                with self.subTest(scale=scale, turn=turn):
                    scenes.reset()
                    ramp = scenes.make_ramp(location=(3, -2, 1.5), rotation_z=turn)
                    ramp.scale = scale
                    bpy.context.view_layer.update()
                    self.assertEqual(self.slope(), (True, ""))

    def test_tolerance(self):
        for down, ok in ((0.78, True), (0.82, True), (0.775, False), (0.825, False)):
            with self.subTest(down):
                scenes.reset()
                scenes.make_ramp((-down, -down, 0, 0), location=(3, -2, 1.5), rotation_z=0.6)
                self.assertEqual(self.slope(low=None)[0], ok)
                self.assertTrue(self.slope(low=None, tolerance=0.05)[0])
        for low, ok in ((0.18, True), (0.22, True), (0.175, False), (0.225, False)):
            with self.subTest(low=low):
                scenes.reset()
                scenes.make_ramp((low - 1, low - 1, low - 0.2, low - 0.2), rotation_z=2.2)
                self.assertEqual(self.slope()[0], ok)

    def test_a_small_tolerance_shows_millimetres(self):
        scenes.make_ramp((-0.805, -0.805, 0, 0))
        self.assertEqual(self.slope(), (True, ""))
        self.assertEqual(
            self.slope(tolerance=0.001), (False, goes_down("0.805", wanted="0.800"))
        )
        self.assertEqual(
            self.slope(drop=0.805, tolerance=0.001),
            (False, low_side("0.195", wanted="0.200")),
        )

    def test_moved_turned_and_mirrored(self):
        for turn in TURNS:
            for mirror in (1, -1):
                with self.subTest(turn=turn, mirror=mirror):
                    scenes.reset()
                    ramp = scenes.make_ramp(location=(3, -2, 1.5), rotation_z=turn)
                    ramp.scale.x = mirror
                    bpy.context.view_layer.update()
                    self.assertEqual(self.faces(), (True, ""))
                    self.assertEqual(self.slope(), (True, ""))
                    scenes.reset()
                    block = scenes.make_ramp((0, 0, 0, 0), location=(3, -2, 1.5), rotation_z=turn)
                    block.scale.x = mirror
                    bpy.context.view_layer.update()
                    self.assertEqual(self.slope(), (False, LEVEL_TOP))

    def test_heights_are_in_world_space(self):
        ramp = scenes.make_ramp((-0.4, -0.4, 0, 0))
        self.assertEqual(self.slope(), (False, goes_down("0.40")))
        ramp.scale.z = 2
        bpy.context.view_layer.update()
        self.assertEqual(self.slope(low=1.2), (True, ""))

    def test_a_block_that_is_only_tilted_is_not_a_ramp(self):
        for angle in (0.3, 0.9273, 1.2):  # at 0.9273 the top goes down 0.8 m
            with self.subTest(angle):
                scenes.reset()
                block = scenes.make_ramp((0, 0, 0, 0))
                block.rotation_euler.x = angle
                bpy.context.view_layer.update()
                self.assertFalse(self.slope()[0])

    def test_inside_out_mesh(self):
        reverse = lambda bm: bmesh.ops.reverse_faces(bm, faces=bm.faces)  # noqa: E731
        self.edit(scenes.make_ramp(), reverse)
        self.assertEqual(self.slope(), (True, ""))
        scenes.reset()
        self.edit(scenes.make_ramp((0, 0, 0, 0)), reverse)
        self.assertEqual(self.slope(), (False, LEVEL_TOP))
        scenes.reset()
        self.edit(scenes.make_ramp((-0.8, 0, 0, 0)), reverse)
        self.assertEqual(self.slope(), (False, BENT_TOP))

    def test_a_steep_slope_is_still_the_top(self):
        scenes.make_ramp((-3, -3, 0, 0), location=(0, 0, 3))
        self.assertEqual(self.slope(drop=3.0, low=None), (True, ""))

    def test_a_top_cut_into_more_faces_is_one_slope(self):
        def cut(bm):
            geometry = [*bm.verts, *bm.edges, *bm.faces]
            bmesh.ops.bisect_plane(bm, geom=geometry, plane_co=(0.1, 0, 0), plane_no=(1, 0, 0))

        self.edit(scenes.make_ramp(), cut)
        self.assertEqual(self.slope(), (True, ""))
        self.assertEqual(self.faces(), (False, MORE_FACES))
        self.assertEqual(self.faces(10), (True, ""))

    def test_a_cancelled_extrude_adds_faces_nobody_sees(self):
        def extrude_in_place(bm):
            top = [face for face in bm.faces if face.normal.z > 0.5]
            bmesh.ops.extrude_face_region(bm, geom=top)

        ramp = scenes.make_ramp()
        self.edit(ramp, extrude_in_place)
        self.assertEqual(len(ramp.data.polygons), 11)
        self.assertEqual(self.faces(), (False, MORE_FACES))
        self.assertEqual(self.slope(), (True, ""))

    def test_a_cancelled_extrude_of_everything_is_not_called_bent(self):
        def double(bm):
            for face in [face.copy() for face in list(bm.faces)]:
                face.normal_flip()

        for moved in ((-0.8, -0.8, 0, 0), (0, 0, 0, 0)):
            with self.subTest(moved):
                scenes.reset()
                self.edit(scenes.make_ramp(moved), double)
                self.assertEqual(
                    self.slope(),
                    (False, "Some faces lie on top of each other, so the top can't be measured"),
                )

    def test_fewer_faces(self):
        def delete_under(bm):
            under = [face for face in bm.faces if face.normal.z < -0.99]
            bmesh.ops.delete(bm, geom=under, context="FACES_ONLY")

        self.edit(scenes.make_ramp(), delete_under)
        self.assertEqual(self.faces(), (False, "Has fewer than 6 faces"))
        self.assertEqual(self.slope(), (True, ""))

    def test_nothing_points_up(self):
        def keep_the_bottom(bm):
            rest = [face for face in bm.faces if face.normal.z > -0.99]
            bmesh.ops.delete(bm, geom=rest, context="FACES")

        self.edit(scenes.make_ramp(), keep_the_bottom)
        self.assertEqual(
            self.slope(), (False, "No face points up, so there is no top to measure")
        )

    def test_edit_mode_reads_live_mesh_and_changes_nothing(self):
        block = scenes.make_ramp((0, 0, 0, 0))
        enter_edit_mode(block)
        bm = bmesh.from_edit_mesh(block.data)
        self.assertEqual(self.slope(), (False, LEVEL_TOP))
        for vert in bm.verts:
            if vert.co.z > 0.5 and vert.co.y < 0:
                vert.co.z -= 0.8
        before = [tuple(vert.co) for vert in bm.verts], len(bm.faces)
        self.assertEqual(self.slope(), (True, ""))
        self.assertEqual(self.faces(), (True, ""))
        self.assertEqual(([tuple(vert.co) for vert in bm.verts], len(bm.faces)), before)
        self.assertEqual(block.mode, "EDIT")
