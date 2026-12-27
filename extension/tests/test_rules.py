import math
import unittest

import bmesh
import bpy
from mathutils import Matrix, Vector

import scenes
from blearn import animation_rules, arena_rules, body_rules, curve_rules, fbx_rules, finish_rules, fluid_rules, ground_rules, hit_rules, join_rules, kit_rules, lod_rules, modifier_rules, node_rules, paint_rules, palette_rules, pencil_rules, physics_rules, reference_rules, rig_rules, rules, shot_rules, texture_export_rules, unwrap_rules, video_rules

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
        "top_parts with modifiers": rules.top_parts(bpy.context, NAME, count=4, modifiers=True),
        "mirror_modifier": rules.mirror_modifier(bpy.context, NAME),
        "mirror_one_side": rules.mirror_one_side(bpy.context, NAME),
        "mirror_joined": rules.mirror_joined(bpy.context, NAME),
        "mirror_no_inner_faces": rules.mirror_no_inner_faces(bpy.context, NAME),
        "face_count": rules.face_count(bpy.context, NAME, count=6),
        "top_slope": rules.top_slope(bpy.context, NAME, drop=0.8, low=0.2),
        "no_intersecting_faces": rules.no_intersecting_faces(bpy.context, NAME),
        "no_sharp_edges": rules.no_sharp_edges(bpy.context, NAME),
        "round_shape": rules.round_shape(bpy.context, NAME, sides=12, radius=0.4, depth=1),
        "box_shape": rules.box_shape(bpy.context, NAME, size=[1, 1, 1]),
        "alike_objects": rules.alike_objects(bpy.context, NAME, count=2),
        "stands_free": rules.stands_free(bpy.context, NAME),
        "material_on_faces": rules.material_on_faces(bpy.context, NAME),
        "material_texture": rules.material_texture(bpy.context, NAME),
        "material_ramp": rules.material_ramp(bpy.context, NAME),
        "material_setting": rules.material_setting(bpy.context, NAME, setting="Metallic", at_most=0.1),
        "material_slots": rules.material_slots(bpy.context, NAME, count=2),
        "material_slots_used": rules.material_slots_used(bpy.context, NAME),
        "material_look": rules.material_look(bpy.context, NAME, part="top", at=[0.5, 0.5, 0.5], look="wood"),
        "no_doubled_vertices": rules.no_doubled_vertices(bpy.context, NAME),
        "faces_outward": rules.faces_outward(bpy.context, NAME),
        "no_holes": rules.no_holes(bpy.context, NAME),
        "no_loose_parts": rules.no_loose_parts(bpy.context, NAME),
        "corners_in_place": rules.corners_in_place(bpy.context, NAME, places=[(0, 0, 0), (1, 1, 1)]),
        "narrow_rings": rules.narrow_rings(bpy.context, NAME, count=1),
        "uv_map": rules.uv_map(bpy.context, NAME),
        "uv_seams": rules.uv_seams(bpy.context, NAME, at_most=6),
        "uv_area": rules.uv_area(bpy.context, NAME),
        "uv_stretch": rules.uv_stretch(bpy.context, NAME),
        "uv_no_overlap": rules.uv_no_overlap(bpy.context, NAME),
        "uv_inside": rules.uv_inside(bpy.context, NAME),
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
                "mirror_modifier": rules.mirror_modifier,
                "mirror_one_side": rules.mirror_one_side,
                "mirror_joined": rules.mirror_joined,
                "mirror_no_inner_faces": rules.mirror_no_inner_faces,
                "face_count": rules.face_count,
                "top_slope": rules.top_slope,
                "no_intersecting_faces": rules.no_intersecting_faces,
                "no_sharp_edges": rules.no_sharp_edges,
                "box_size": rules.box_size,
                "stands_on": rules.stands_on,
                "stands_beside": rules.stands_beside,
                "turned_from": rules.turned_from,
                "round_shape": rules.round_shape,
                "box_shape": rules.box_shape,
                "alike_objects": rules.alike_objects,
                "stands_free": rules.stands_free,
                "nothing_else": rules.nothing_else,
                "collection_exists": rules.collection_exists,
                "collection_holds": rules.collection_holds,
                "collections_apart": rules.collections_apart,
                "no_parents": rules.no_parents,
                "material_on_faces": rules.material_on_faces,
                "material_texture": rules.material_texture,
                "material_ramp": rules.material_ramp,
                "material_setting": rules.material_setting,
                "material_slots": rules.material_slots,
                "material_slots_used": rules.material_slots_used,
                "material_look": rules.material_look,
                "no_doubled_vertices": rules.no_doubled_vertices,
                "faces_outward": rules.faces_outward,
                "no_holes": rules.no_holes,
                "no_loose_parts": rules.no_loose_parts,
                "corners_in_place": rules.corners_in_place,
                "stands_on_ground": rules.stands_on_ground,
                "height_and_width": rules.height_and_width,
                "slim_stem": rules.slim_stem,
                "hollow_bowl": rules.hollow_bowl,
                "face_budget": rules.face_budget,
                "one_piece": rules.one_piece,
                "not_from_lesson": rules.not_from_lesson,
                "narrow_rings": rules.narrow_rings,
                "file_saved": rules.file_saved,
                "file_unchanged": rules.file_unchanged,
                "file_later_version": rules.file_later_version,
                "file_beside": rules.file_beside,
                "file_objects": rules.file_objects,
                "only_selected": rules.only_selected,
                "objects_in_place": rules.objects_in_place,
                "view_from": rules.view_from,
                "selection_fills_view": rules.selection_fills_view,
                "array_modifier": rules.array_modifier,
                "array_in_a_row": rules.array_in_a_row,
                "array_one_piece": rules.array_one_piece,
                "array_no_inner_faces": rules.array_no_inner_faces,
                "objects_named": rules.objects_named,
                "each": rules.each,
                "own_meshes": rules.own_meshes,
                "stands_on_grid": rules.stands_on_grid,
                "all_shown": rules.all_shown,
                "subdivision_modifier": rules.subdivision_modifier,
                "shaded_smooth": rules.shaded_smooth,
                "faces_at_most": rules.faces_at_most,
                "tight_ends": rules.tight_ends,
                "round_sides": rules.round_sides,
                "uv_map": rules.uv_map,
                "uv_seams": rules.uv_seams,
                "uv_area": rules.uv_area,
                "uv_stretch": rules.uv_stretch,
                "uv_no_overlap": rules.uv_no_overlap,
                "uv_inside": rules.uv_inside,
                "image_on_color": rules.image_on_color,
                "uv_whole_picture": rules.uv_whole_picture,
                "baked_colors": rules.baked_colors,
                "baked_normals": rules.baked_normals,
                "normal_map": rules.normal_map,
                "image_own": rules.image_own,
                "image_kept": rules.image_kept,
                "painted_colors": rules.painted_colors,
                "light_exists": rules.light_exists,
                "light_aimed": rules.light_aimed,
                "light_from": rules.light_from,
                "light_bright": rules.light_bright,
                "light_weaker": rules.light_weaker,
                "light_tone": rules.light_tone,
                "only_lights": rules.only_lights,
                "camera_active": rules.camera_active,
                "camera_lens": rules.camera_lens,
                "camera_frames": rules.camera_frames,
                "camera_raised": rules.camera_raised,
                "camera_focus": rules.camera_focus,
                "render_engine": rules.render_engine,
                "render_samples": rules.render_samples,
                "render_denoised": rules.render_denoised,
                "render_size": rules.render_size,
                "render_transparent": rules.render_transparent,
                "picture_saved": rules.picture_saved,
                "camera_clear": rules.camera_clear,
                "hidden_in_render": rules.hidden_in_render,
                "relief": rules.relief,
                "symmetric": rules.symmetric,
                "proportion": rules.proportion,
                "even_faces": rules.even_faces,
                "parts_at": rules.parts_at,
                "only_quads": rules.only_quads,
                "faces_between": rules.faces_between,
                "hugs": rules.hugs,
                "faces_off": rules.faces_off,
                "rings_between": rules.rings_between,
                "rings_round": rules.rings_round,
                "triangles_at_most": rules.triangles_at_most,
            }
            | rig_rules.RIG_RULES
            | body_rules.BODY_RULES
            | animation_rules.ANIMATION_RULES
            | fbx_rules.FBX_RULES
            | node_rules.SCATTER_RULES
            | curve_rules.CURVE_RULES
            | ground_rules.GROUND_RULES
            | kit_rules.KIT_RULES
            | palette_rules.PALETTE_RULES
            | pencil_rules.PENCIL_RULES
            | unwrap_rules.UNWRAP_RULES
            | paint_rules.FIGHTER_PAINT_RULES
            | lod_rules.LOD_RULES
            | modifier_rules.MODIFIER_RULES
            | arena_rules.ARENA_RULES
            | hit_rules.HIT_RULES
            | finish_rules.FINISH_RULES
            | reference_rules.REFERENCE_RULES
            | join_rules.JOIN_RULES
            | video_rules.VIDEO_RULES
            | texture_export_rules.TEXTURE_EXPORT_RULES
            | physics_rules.PHYSICS_RULES
            | fluid_rules.FLUID_RULES
            | shot_rules.SHOT_RULES,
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
            (False, "Scale is (2.000, 1.000, 1.000). Apply it with Ctrl + A > Scale"),
        )

    def test_scale_zero_must_not_be_applied(self):
        scenes.make_table(scale=(1, 0, 1))
        self.assertEqual(
            rules.scale_applied(bpy.context, NAME),
            (False, f'The scale of "{NAME}" is 0, so it has no size. Press Alt + S in Object Mode'),
        )

    def test_scale_message_shows_a_small_difference(self):
        scenes.make_table(scale=(1.002, 1, 1))
        self.assertEqual(
            rules.scale_applied(bpy.context, NAME),
            (False, "Scale is (1.002, 1.000, 1.000). Apply it with Ctrl + A > Scale"),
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
            self.top_coverage(), (False, '"Bench" is an empty, not a mesh')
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

    def test_top_parts_min_height_ignores_slanted_tips(self):
        """A tip that slopes belongs to its own part. It is not the next level down."""
        high = (False, "The parts at the top rise only 0.20 m, needs at least 0.3 m")
        for drop in (0.02, 0.05, 0.1, 0.19):
            for lines in (0, 3):  # lines across a slanted top make faces that don't touch the highest edge
                for turn in TURNS:
                    with self.subTest((drop, lines, turn)):
                        scenes.reset()
                        wall = scenes.make_battlements(WALL_CUTS, (0, 2, 4, 6), rotation_z=turn)
                        bm = bmesh.new()
                        bm.from_mesh(wall.data)
                        for vert in bm.verts:
                            if vert.co.z > 1 and any(abs(vert.co.x - x) < 1e-4 for x in WALL_CUTS[1::2]):
                                vert.co.z -= drop
                        across = [
                            edge
                            for edge in bm.edges
                            if all(vert.co.z > 0.905 for vert in edge.verts)
                            and abs(edge.verts[0].co.x - edge.verts[1].co.x) > 0.1
                        ]
                        self.assertEqual(len(across), 8)
                        if lines:
                            bmesh.ops.subdivide_edges(bm, edges=across, cuts=lines)
                        bm.to_mesh(wall.data)
                        bm.free()
                        self.assertEqual(rules.top_parts(bpy.context, "Wall", 4, min_height=0.2), (True, ""))
                        self.assertEqual(rules.top_parts(bpy.context, "Wall", 4, min_height=0.3), high)

    def test_top_parts_min_height_measures_a_zigzag(self):
        """Ridges with only slopes between them rise as far as the valleys are deep."""
        for depth, expected in (
            (0.05, (False, "The parts at the top rise only 0.05 m, needs at least 0.1 m")),
            (0.2, (True, "")),
        ):
            with self.subTest(depth):
                scenes.reset()
                wall = scenes.make_battlements(WALL_CUTS, ())
                for vert in wall.data.vertices:
                    if vert.co.z > 0.5 and any(abs(vert.co.x - x) < 1e-4 for x in WALL_CUTS[1::2]):
                        vert.co.z -= depth
                wall.data.update()
                self.assertEqual(rules.top_parts(bpy.context, "Wall", 4, min_height=0.1), expected)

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
                self.assertEqual(result, (False, '"Table" is an empty, not a mesh'))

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
        self.assertEqual(self.depth(tolerance=0.005), (True, ""))

    def test_two_panels(self):
        scenes.make_board(panels=2)
        self.assertEqual(self.count(), (False, "Has 2 sunken panels, needs 3"))
        self.assertEqual(self.depth(), (True, ""))

    def test_nearly_deep_enough_fails_with_the_tolerance_of_the_lesson(self):
        scenes.make_board(depth=0.05)
        self.assertFalse(self.depth(tolerance=0.005)[0])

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


HALF = "Half"
NO_MIRROR = '"Half" has no Mirror modifier'
BOTH_SIDES = 'Parts of "Half" lie on both sides of the middle, but only one half should be modelled'
CLOSED = '"Half" is closed all round, but a half needs an open side in the middle'
CLOSED_IN_MIDDLE = '"Half" is closed in the middle, but a half needs its open side there'
GAP = 'The open side of "Half" does not reach the middle, so there is a gap between the two halves'
OVERLAP = 'The open side of "Half" lies past the middle, so the two halves overlap'
PARTLY = (
    'The open side of "Half" has points that are not in the middle, '
    "or a face next to it is missing"
)
INNER = 'At least one face of "Half" lies flat in the middle, hidden between the two halves'


class MirrorTests(unittest.TestCase):
    """A half with a Mirror modifier, as lesson 2-07 asks for."""

    def setUp(self):
        scenes.reset()

    def results(self, **options):
        axis = {key: value for key, value in options.items() if key == "axis"}
        return {
            "modifier": rules.mirror_modifier(bpy.context, HALF, **axis),
            "one_side": rules.mirror_one_side(bpy.context, HALF, **options),
            "joined": rules.mirror_joined(bpy.context, HALF, **options),
            "inner": rules.mirror_no_inner_faces(bpy.context, HALF, **options),
        }

    def failures(self, **options):
        return {rule: detail for rule, (passed, detail) in self.results(**options).items() if not passed}

    def parts(self, count, **options):
        return rules.top_parts(bpy.context, HALF, count=count, modifiers=True, **options)

    def move(self, obj, pick, offset):
        for vert in obj.data.vertices:
            if pick(vert.co):
                vert.co.x += offset
        obj.data.update()
        bpy.context.view_layer.update()

    def test_half_ok(self):
        for side in (1, -1):
            for raised in ((), (0,), (2,), (0, 2)):
                with self.subTest(side=side, raised=raised):
                    scenes.reset()
                    scenes.make_half(raised, side=side)
                    self.assertEqual(self.failures(), {})

    def test_half_ok_wherever_it_stands(self):
        for scale in ((1, 1, 1), (3, 0.5, 2), (-1, 1, 1), (0.01, 0.01, 0.01)):
            for turn in TURNS:
                with self.subTest(scale=scale, turn=turn):
                    scenes.reset()
                    obj = scenes.make_half((0, 2), location=(3, -2, 1.5), rotation_z=turn)
                    obj.rotation_euler.x = turn / 2
                    obj.scale = scale
                    bpy.context.view_layer.update()
                    self.assertEqual(self.failures(), {})

    def test_other_axes(self):
        obj = scenes.make_half(axis="Y")
        obj.data.transform(Matrix.Rotation(1.5707963267948966, 4, "Z"))  # the open side now faces y
        self.assertEqual(self.failures(axis="Y"), {})
        self.assertEqual(
            self.failures(axis="X"),
            {
                "modifier": "The Mirror modifier mirrors along Y, needs X only. "
                "In its row called Axis, click the letters until only X is highlighted",
                "one_side": BOTH_SIDES,
                "joined": OVERLAP,
            },
        )
        self.assertEqual(self.failures(axis="y"), {})
        obj.modifiers[0].use_axis = (True, True, False)
        self.assertEqual(rules.mirror_modifier(bpy.context, HALF, axis="XY"), (True, ""))
        self.assertEqual(
            rules.mirror_modifier(bpy.context, HALF, axis="Y"),
            (False, "The Mirror modifier mirrors along X and Y, needs Y only. "
                "In its row called Axis, click the letters until only Y is highlighted"),
        )
        self.assertEqual(
            rules.mirror_modifier(bpy.context, HALF, axis="XZ"),
            (False, "The Mirror modifier mirrors along X and Y, needs X and Z only. "
                "In its row called Axis, click the letters until only X and Z are highlighted"),
        )

    def test_mirror_modifier_missing_or_doubled(self):
        obj = scenes.make_half(axis=None)
        self.assertEqual(rules.mirror_modifier(bpy.context, HALF), (False, NO_MIRROR))
        obj.modifiers.new("Bevel", "BEVEL")
        self.assertEqual(rules.mirror_modifier(bpy.context, HALF), (False, NO_MIRROR))
        obj.modifiers.new("Mirror", "MIRROR")
        self.assertEqual(rules.mirror_modifier(bpy.context, HALF), (True, ""))
        obj.modifiers.new("Mirror", "MIRROR")
        self.assertEqual(
            rules.mirror_modifier(bpy.context, HALF),
            (
                False,
                '"Half" has 2 Mirror modifiers, needs 1. '
                "Click the X in the top row of a panel you don't need",
            ),
        )

    def test_mirror_modifier_axis(self):
        obj = scenes.make_half()
        for axes, found in (
            ((False, True, False), "Y"),
            ((False, False, True), "Z"),
            ((True, True, False), "X and Y"),
            ((True, True, True), "X and Y and Z"),
            ((False, False, False), "no axis"),
        ):
            with self.subTest(found):
                obj.modifiers[0].use_axis = axes
                self.assertEqual(
                    rules.mirror_modifier(bpy.context, HALF),
                    (False, f"The Mirror modifier mirrors along {found}, needs X only. "
                "In its row called Axis, click the letters until only X is highlighted"),
                )

    def test_mirror_modifier_settings(self):
        target = scenes.add_object("Empty")
        for setting, value, detail in (
            ("show_viewport", False, "The Mirror modifier is switched off in the viewport. "
                "Click the icon called Realtime in the top row of its panel"),
            ("show_in_editmode", False, "The Mirror modifier is switched off in Edit Mode. "
                "Click the icon called Edit Mode in the top row of its panel"),
            (
                "mirror_object",
                target,
                'The Mirror modifier has a Mirror Object, "Empty". '
                'Clear that field, so the middle is at the origin of "Half"',
            ),
            (
                "use_bisect_axis",
                (True, False, False),
                "Bisect is on in the Mirror modifier. Switch it off, so nothing is cut away",
            ),
            (
                "use_mirror_merge",
                False,
                "Merge is off in the Mirror modifier, so the two halves touch but are not joined. "
                "Tick Merge in its panel",
            ),
            (
                "merge_threshold",
                0.5,
                "The number beside Merge in the Mirror panel is 0.5 m. "
                "Set it to 0.001 m, so only the points in the middle are joined",
            ),
        ):
            with self.subTest(setting):
                obj = scenes.make_half(name=HALF)
                setattr(obj.modifiers[0], setting, value)
                self.assertEqual(rules.mirror_modifier(bpy.context, HALF), (False, detail))
                bpy.data.objects.remove(obj)

    def test_mirror_modifier_allows_what_changes_nothing(self):
        mirror = scenes.make_half().modifiers[0]
        mirror.use_clip = True
        mirror.show_render = False
        mirror.show_on_cage = True
        mirror.use_bisect_axis = (False, True, True)  # only cuts along an axis that is mirrored
        mirror.use_bisect_flip_axis = (True, False, False)
        mirror.merge_threshold = 0.01
        self.assertEqual(rules.mirror_modifier(bpy.context, HALF), (True, ""))

    def test_one_side(self):
        obj = scenes.make_half()
        self.move(obj, lambda co: co.x > 0.5 and co.z > 0.5, -0.7)
        self.assertEqual(rules.mirror_one_side(bpy.context, HALF), (False, BOTH_SIDES))
        self.assertEqual(rules.mirror_one_side(bpy.context, HALF, axis="Y"), (False, BOTH_SIDES))
        self.assertEqual(rules.mirror_one_side(bpy.context, HALF, axis="Z"), (True, ""))

    def test_one_side_tolerance_and_loose_points(self):
        obj = scenes.make_half()
        self.move(obj, lambda co: co.x < 0.001, -0.0004)
        self.assertEqual(self.failures(), {})
        self.move(obj, lambda co: co.x < 0.001, -0.0002)
        self.assertEqual(self.failures(), {"one_side": BOTH_SIDES, "joined": OVERLAP})
        self.assertEqual(self.failures(tolerance=0.002), {})
        scenes.reset()
        mesh = scenes.make_half().data
        mesh.vertices.add(1)
        mesh.vertices[-1].co = (-2, 0, 0)
        self.assertEqual(self.failures(), {})

    def test_whole_model_is_not_a_half(self):
        scenes.make_table(name=HALF)
        self.assertEqual(
            self.failures(), {"modifier": NO_MIRROR, "one_side": BOTH_SIDES, "joined": CLOSED}
        )
        scenes.reset()
        obj = scenes.make_half((0, 2))
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.modifier_apply(modifier="Mirror")
        self.assertEqual(
            self.failures(), {"modifier": NO_MIRROR, "one_side": BOTH_SIDES, "joined": CLOSED}
        )
        # A new mirror on a whole model doubles it, and nothing shows that.
        obj.modifiers.new("Mirror", "MIRROR")
        self.assertEqual(self.failures(), {"one_side": BOTH_SIDES, "joined": CLOSED})

    def test_gap_and_overlap(self):
        for side in (1, -1):
            for start, expected in (
                (0.03, {"joined": GAP}),
                (0.0006, {"joined": GAP}),
                (-0.03, {"one_side": BOTH_SIDES, "joined": OVERLAP}),
            ):
                with self.subTest(side=side, start=start):
                    scenes.reset()
                    scenes.make_half((0, 2), start=start, side=side)
                    self.assertEqual(self.failures(), expected)

    def test_open_side_partly_in_the_middle(self):
        for side in (1, -1):
            for offset, expected in (
                (0.02, {"joined": PARTLY}),
                (-0.02, {"one_side": BOTH_SIDES, "joined": PARTLY}),
            ):
                with self.subTest(side=side, offset=offset):
                    scenes.reset()
                    obj = scenes.make_half(side=side)
                    self.move(obj, lambda co: abs(co.x) < 0.001 and co.z > 0.5, offset * side)
                    self.assertEqual(self.failures(), expected)

    def test_passes_only_when_merge_joins_the_halves(self):
        """Merge joins points up to 1 mm apart, and a point and its copy are twice as far apart as the point is out."""
        for offset in (0.0, 0.0002, 0.0004, 0.0006, 0.0009, 0.002):
            for side in (1, -1):
                with self.subTest(offset=offset, side=side):
                    scenes.reset()
                    obj = scenes.make_half(side=side)
                    self.move(obj, lambda co: abs(co.x) < 0.001 and co.z < 0.5, offset * side)
                    shown = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
                    bm = bmesh.new()
                    bm.from_mesh(shown.to_mesh())
                    closed = all(len(edge.link_faces) == 2 for edge in bm.edges)
                    bm.free()
                    self.assertEqual(closed, offset < 0.0005)
                    self.assertEqual(rules.mirror_joined(bpy.context, HALF), (True, "") if closed else (False, PARTLY))

    def test_missing_face_next_to_the_open_side(self):
        """The hole and the open side are then one loop, and the halves do meet."""
        obj = scenes.make_half()
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        under = [face for face in bm.faces if all(vert.co.z < 0.001 and vert.co.x < 0.3 for vert in face.verts)]
        self.assertEqual(len(under), 1)
        bmesh.ops.delete(bm, geom=under, context="FACES")
        bm.to_mesh(obj.data)
        bm.free()
        self.assertEqual(self.failures(), {"joined": PARTLY})

    def test_other_holes_are_not_judged(self):
        obj = scenes.make_half()
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        end = [face for face in bm.faces if all(vert.co.x > 0.5 for vert in face.verts)]
        bmesh.ops.delete(bm, geom=end, context="FACES")
        bm.to_mesh(obj.data)
        bm.free()
        self.assertEqual(self.failures(), {})

    def test_wall_in_the_middle(self):
        scenes.make_half((0,), clip=False)
        self.assertEqual(self.failures(), {"inner": INNER})
        self.assertEqual(rules.mirror_no_inner_faces(bpy.context, HALF, axis="Y"), (True, ""))
        scenes.reset()
        scenes.make_half((2,), clip=False)
        self.assertEqual(self.failures(), {})
        # A closed half has a wall over the whole middle.
        scenes.reset()
        obj = scenes.make_half()
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        bm.faces.new([vert for vert in bm.verts if vert.co.x < 0.001])
        bm.to_mesh(obj.data)
        bm.free()
        self.assertEqual(self.failures(), {"joined": CLOSED, "inner": INNER})
        # With a hole somewhere else it is still closed in the middle.
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        end = [face for face in bm.faces if all(vert.co.x > 0.5 for vert in face.verts)]
        bmesh.ops.delete(bm, geom=end, context="FACES")
        bm.to_mesh(obj.data)
        bm.free()
        self.assertEqual(self.failures(), {"joined": CLOSED_IN_MIDDLE, "inner": INNER})

    def test_face_without_area_in_the_middle_is_ignored(self):
        # A cancelled extrude with Clipping on leaves the new points where the old ones are.
        obj = scenes.make_half((0,), clip=False)
        for vert in obj.data.vertices:
            vert.co.z = min(vert.co.z, 0.9)
        obj.data.update()
        self.assertEqual(self.failures(), {})

    def test_top_parts_with_modifiers(self):
        for raised, alone, mirrored in (((2,), 1, 2), ((0,), 1, 1), ((0, 2), 2, 3), ((1,), 1, 2)):
            for side in (1, -1):
                with self.subTest(raised=raised, side=side):
                    scenes.reset()
                    scenes.make_half(raised, side=side)
                    self.assertEqual(rules.top_parts(bpy.context, HALF, count=alone), (True, ""))
                    self.assertEqual(self.parts(mirrored), (True, ""))
                    self.assertEqual(self.parts(mirrored, min_height=0.2), (True, ""))
                    self.assertEqual(
                        self.parts(mirrored, min_height=0.3),
                        (False, "The parts at the top rise only 0.20 m, needs at least 0.3 m"),
                    )

    def test_sharpened_prongs_keep_their_height(self):
        """A trident with 0.5 m prongs, each sharpened by lowering its outer top edge."""
        for width, drop in ((0.1, 0.1), (0.1, 0.15), (0.1, 0.2), (0.15, 0.2), (0.2, 0.2)):
            for side in (1, -1):
                with self.subTest(width=width, drop=drop, side=side):
                    scenes.reset()
                    obj = scenes.make_half((0, 2), side=side)
                    for vert in obj.data.vertices:
                        x, top = abs(vert.co.x), vert.co.z > 1
                        if x > 0.5:
                            vert.co.x = (0.4 + width) * side
                        if top:
                            vert.co.z = 1.4 - (drop if abs(x - 0.2) < 1e-4 or x > 0.5 else 0)
                    obj.data.update()
                    bpy.context.view_layer.update()
                    self.assertEqual(self.parts(3, min_height=0.2), (True, ""))
                    self.assertEqual(
                        self.parts(3, min_height=0.6),
                        (False, "The parts at the top rise only 0.50 m, needs at least 0.6 m"),
                    )

    def test_top_parts_with_modifiers_counts_what_is_shown(self):
        obj = scenes.make_half((0, 2))
        mirror = obj.modifiers[0]
        self.assertEqual(self.parts(3), (True, ""))
        # Points in the same place count as one, joined or not.
        mirror.use_mirror_merge = False
        self.assertEqual(self.parts(3), (True, ""))
        mirror.use_mirror_merge = True
        mirror.show_viewport = False
        self.assertEqual(
            self.parts(3), (False, "2 separate parts reach the full height, needs 3")
        )
        mirror.show_viewport = True
        mirror.use_axis = (False, True, False)
        self.assertEqual(
            self.parts(3), (False, "2 separate parts reach the full height, needs 3")
        )
        obj.modifiers.remove(mirror)
        self.assertEqual(
            self.parts(3), (False, "2 separate parts reach the full height, needs 3")
        )
        self.assertEqual(self.parts(2), (True, ""))

    def test_gap_splits_the_part_in_the_middle(self):
        scenes.make_half((0, 2), start=0.03)
        self.assertEqual(
            self.parts(3), (False, "4 separate parts reach the full height, needs 3")
        )

    def test_edit_mode_reads_live_mesh_and_modifier(self):
        obj = scenes.make_half((0, 2))
        enter_edit_mode(obj)
        self.assertEqual(self.failures(), {})
        self.assertEqual(self.parts(3), (True, ""))
        bm = bmesh.from_edit_mesh(obj.data)
        for vert in bm.verts:
            if vert.co.x > 0.3 and vert.co.z > 1:
                vert.co.z = 0.9
        bmesh.update_edit_mesh(obj.data)
        self.assertEqual(
            self.parts(3), (False, "1 part reaches the full height, needs 3")
        )
        for vert in bm.verts:
            if vert.co.x < 0.001:
                vert.co.x = 0.03
        bmesh.update_edit_mesh(obj.data)
        self.assertEqual(self.failures(), {"joined": GAP})
        self.assertEqual(
            self.parts(3), (False, "2 separate parts reach the full height, needs 3")
        )
        self.assertEqual(obj.mode, "EDIT")

    def test_checks_do_not_change_scene(self):
        for mode in ("OBJECT", "EDIT"):
            with self.subTest(mode):
                scenes.reset()
                obj = scenes.make_half((0, 2))
                bpy.context.view_layer.objects.active = obj
                obj.select_set(True)
                if mode == "EDIT":
                    enter_edit_mode(obj)
                before = self.snapshot(obj)
                self.results()
                self.parts(3)
                self.assertEqual(self.snapshot(obj), before)

    def snapshot(self, obj):
        if obj.mode == "EDIT":
            coords = [tuple(vert.co) for vert in bmesh.from_edit_mesh(obj.data).verts]
        else:
            coords = [tuple(vert.co) for vert in obj.data.vertices]
        mirror = obj.modifiers[0]
        return {
            "mode": obj.mode,
            "coords": coords,
            "meshes": sorted(mesh.name for mesh in bpy.data.meshes),
            "objects": sorted(item.name for item in bpy.data.objects),
            "modifiers": [(item.name, item.type) for item in obj.modifiers],
            "settings": (tuple(mirror.use_axis), mirror.use_clip, mirror.use_mirror_merge, mirror.show_viewport),
            "matrix": [tuple(row) for row in obj.matrix_world],
        }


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
        for inward in (0.3, 0.9):
            with self.subTest(inward):
                scenes.reset()
                block = scenes.make_ramp()
                for vert in block.data.vertices:
                    if abs(vert.co.z - 0.2) < 1e-5:
                        vert.co.y += inward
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


BLOCK = "Block"
SHARP = "Some edges are still sharp"
CANT_JUDGE = "Some faces pass through each other, so the edges can't be judged"
NARROW = (
    "Some edges still look sharp, because the bevel is too narrow to see "
    "or leaves only a thin strip of a side"
)
MODIFIER = "Some edges are still sharp in the mesh itself. A modifier that is not applied only changes what you see"
# Tilted as well as turned, so no face stays square to an axis.
TILTS = ((0, 0, 0), (0, 0, 0.6), (0.4, 0.9, 1.5), (2.0, -0.7, 2.2))


class BevelTests(unittest.TestCase):
    """no_sharp_edges and no_intersecting_faces, on stone blocks with bevelled edges."""

    def setUp(self):
        scenes.reset()

    def sharp(self, min_width=0.03, **arguments):
        return rules.no_sharp_edges(bpy.context, BLOCK, min_width=min_width, **arguments)

    def intersecting(self):
        return rules.no_intersecting_faces(bpy.context, BLOCK)

    def edit(self, obj, change):
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        change(bm)
        bm.to_mesh(obj.data)
        bm.free()

    def test_every_edge_bevelled_ok_however_it_stands(self):
        for segments in (1, 2, 3):
            for rotation in TILTS:
                with self.subTest(segments=segments, rotation=rotation):
                    scenes.reset()
                    scenes.make_block(segments=segments, location=(3, -2, 1), rotation=rotation)
                    self.assertEqual(self.sharp(), (True, ""))
                    self.assertEqual(self.intersecting(), (True, ""))

    def test_plain_box(self):
        for rotation in TILTS:
            with self.subTest(rotation=rotation):
                scenes.reset()
                scenes.make_block("none", rotation=rotation)
                self.assertEqual(self.sharp(), (False, SHARP))
                self.assertEqual(self.intersecting(), (True, ""))

    def test_some_edges_bevelled(self):
        for edges in ("top", "front top", "upright"):
            for segments in (1, 2, 3, 6):
                for rotation in TILTS:
                    with self.subTest(edges=edges, segments=segments, rotation=rotation):
                        scenes.reset()
                        scenes.make_block(edges, segments=segments, rotation=rotation)
                        self.assertEqual(self.sharp(), (False, SHARP))

    def test_one_edge_left(self):
        def bevel_all_but_one(bm):
            scenes.bevel(bm, bm.edges[1:], 0.1)

        self.edit(scenes.make_block("none"), bevel_all_but_one)
        self.assertEqual(self.sharp(), (False, SHARP))

    def test_a_missing_face_counts_only_when_asked(self):
        scenes.delete_faces(scenes.make_block(), lambda face: face.normal.z > 0.9)
        self.assertEqual(self.sharp(), (True, ""))
        self.assertEqual(self.sharp(closed=True), (False, "A face is missing, so the surface has a hole"))
        scenes.reset()
        scenes.make_block()
        self.assertEqual(self.sharp(closed=True), (True, ""))

    def test_bevelled_vertices_leave_every_edge_sharp(self):
        scenes.make_block(affect="VERTICES")
        self.assertEqual(self.sharp(), (False, SHARP))
        self.assertEqual(rules.no_ngons(bpy.context, BLOCK), (False, "6 faces have more than 4 sides"))

    def test_an_edge_cut_in_pieces_is_still_sharp(self):
        def cut(bm):
            for x in (-0.2, 0.3):
                geometry = [*bm.verts, *bm.edges, *bm.faces]
                bmesh.ops.bisect_plane(bm, geom=geometry, plane_co=(x, 0, 0), plane_no=(1, 0, 0))

        self.edit(scenes.make_block("none", rotation=TILTS[2]), cut)
        self.assertEqual(self.sharp(), (False, SHARP))

    def test_bevel_too_narrow_to_see(self):
        for width in (0.001, 0.01, 0.02):
            for segments in (1, 3, 6):
                for rotation in TILTS:
                    with self.subTest(width=width, segments=segments, rotation=rotation):
                        scenes.reset()
                        scenes.make_block(width=width, segments=segments, rotation=rotation)
                        self.assertEqual(self.sharp(), (False, NARROW))
                        self.assertEqual(self.sharp(min_width=0), (True, ""))

    def test_bevel_just_wide_enough(self):
        # A flat bevel of 0.025 m makes a face 0.035 m wide.
        for width, segments in ((0.025, 1), (0.03, 1), (0.03, 3), (0.05, 1)):
            for rotation in TILTS:
                with self.subTest(width=width, segments=segments, rotation=rotation):
                    scenes.reset()
                    scenes.make_block(width=width, segments=segments, rotation=rotation)
                    self.assertEqual(self.sharp(), (True, ""))

    def test_narrow_segments_of_a_wide_bevel_are_fine(self):
        # Each face of the round part is narrower than min_width, but the bevel is not.
        for width, segments in ((0.05, 3), (0.05, 6), (0.1, 6), (0.1, 12), (0.15, 4)):
            for rotation in TILTS:
                with self.subTest(width=width, segments=segments, rotation=rotation):
                    scenes.reset()
                    scenes.make_block(width=width, segments=segments, rotation=rotation)
                    self.assertEqual(self.sharp(), (True, ""))
                    self.assertEqual(self.intersecting(), (True, ""))

    def test_fine_mesh(self):
        # Every face is smaller than min_width, so only the turns of the surface count.
        def cut_up(bm):
            bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=4, use_grid_fill=True)

        for width, segments, expected in (
            (0.1, 1, (True, "")),
            (0.1, 3, (True, "")),
            (0.03, 1, (True, "")),
            (0.02, 1, (False, NARROW)),
            (0.01, 3, (False, NARROW)),
        ):
            for rotation in TILTS[::3]:
                with self.subTest(width=width, segments=segments, rotation=rotation):
                    scenes.reset()
                    self.edit(scenes.make_block(width=width, segments=segments, rotation=rotation), cut_up)
                    self.assertEqual(self.sharp(), expected)
        scenes.reset()
        self.edit(scenes.make_block("none"), cut_up)
        self.assertEqual(self.sharp(), (False, SHARP))

    def test_bevel_so_wide_that_a_sliver_is_left(self):
        scenes.make_block(width=0.19)
        self.assertEqual(self.sharp(), (False, NARROW))
        self.assertEqual(self.sharp(min_width=0), (True, ""))
        self.assertEqual(self.intersecting(), (True, ""))

    def test_bevels_that_meet_leave_a_sharp_edge(self):
        scenes.make_block(width=0.2)  # half the height, so nothing is left of the sides
        self.assertEqual(self.sharp(), (False, SHARP))

    def test_bevel_too_wide(self):
        for width in (0.25, 0.3, 0.5, 1.0):
            for rotation in TILTS[:2]:
                with self.subTest(width=width, rotation=rotation):
                    scenes.reset()
                    scenes.make_block(width=width, rotation=rotation)
                    self.assertEqual(self.intersecting(), (False, "Some faces pass through each other"))
                    self.assertEqual(self.sharp(), (False, CANT_JUDGE))

    def test_bevelled_twice(self):
        def again(width):
            return lambda bm: scenes.bevel(bm, bm.edges[:], width)

        self.edit(scenes.make_block(), again(0.03))
        self.assertEqual(self.intersecting(), (True, ""))
        self.assertEqual(self.sharp(), (True, ""))
        scenes.reset()
        self.edit(scenes.make_block(), again(0.1))
        self.assertEqual(self.intersecting(), (False, "Some faces pass through each other"))
        self.assertEqual(self.sharp(), (False, CANT_JUDGE))

    def test_max_angle(self):
        scenes.make_block()
        self.assertEqual(self.sharp(max_angle=65), (True, ""))  # the corner faces turn 60 degrees
        self.assertFalse(self.sharp(max_angle=40)[0])  # a bevel turns 45 degrees
        scenes.reset()
        scenes.make_block("none")
        self.assertEqual(self.sharp(max_angle=95), (True, ""))
        self.assertEqual(self.sharp(max_angle=85), (False, SHARP))

    def test_bevels_that_meet_at_a_corner_are_not_sharp(self):
        # The four flat strips around the top meet at 60 degrees. The rest of the stone is cut off.
        def keep_the_top(bm):
            low = [vert for vert in bm.verts if vert.co.z < 0.25]
            bmesh.ops.delete(bm, geom=low, context="VERTS")

        self.edit(scenes.make_block("top", rotation=TILTS[3]), keep_the_top)
        self.assertEqual(self.sharp(max_angle=65), (True, ""))
        self.assertEqual(self.sharp(max_angle=55), (False, SHARP))

    def test_unapplied_modifier_that_changes_the_shape_does_not_count(self):
        # A new Displace or Remesh modifier isn't shown in Edit Mode, so there the block looks as sharp as it is.
        for kind, modes in (
            ("BEVEL", ("OBJECT", "EDIT")),
            ("SUBSURF", ("OBJECT", "EDIT")),
            ("REMESH", ("OBJECT",)),
            ("DISPLACE", ("OBJECT",)),
        ):
            for mode in modes:
                with self.subTest(kind=kind, mode=mode):
                    scenes.reset()
                    obj = scenes.make_block("none")
                    modifier = obj.modifiers.new("Modifier", kind)
                    self.assertEqual(modifier.show_in_editmode, "EDIT" in modes)
                    if mode == "EDIT":
                        enter_edit_mode(obj)
                    self.assertEqual(self.sharp(), (False, MODIFIER))
                    self.assertEqual(obj.mode, mode)
        scenes.reset()
        scenes.make_block().modifiers.new("Bevel", "BEVEL")
        self.assertEqual(self.sharp(), (True, ""))

    def test_modifier_that_changes_nothing_you_see_is_not_blamed(self):
        for kind in ("WEIGHTED_NORMAL", "TRIANGULATE", "SUBSURF"):
            with self.subTest(kind=kind):
                scenes.reset()
                modifier = scenes.make_block("none").modifiers.new("Modifier", kind)
                if kind == "SUBSURF":
                    modifier.show_viewport = False
                self.assertEqual(self.sharp(), (False, SHARP))

    def test_resized_mirrored_and_inside_out(self):
        scenes.make_block(scale=(-1, 1, 1), rotation=TILTS[2])
        self.assertEqual(self.sharp(), (True, ""))
        self.assertEqual(self.intersecting(), (True, ""))
        scenes.reset()
        # Measured in the world: stretched, a bevel turns 63 degrees on one side.
        scenes.make_block(scale=(2, 1, 1), rotation=TILTS[1])
        self.assertEqual(self.sharp(), (True, ""))
        self.assertFalse(self.sharp(max_angle=60)[0])
        scenes.reset()
        self.edit(scenes.make_block(), lambda bm: bmesh.ops.reverse_faces(bm, faces=bm.faces[:]))
        self.assertEqual(self.sharp(), (True, ""))
        scenes.reset()
        self.edit(scenes.make_block(), lambda bm: bmesh.ops.reverse_faces(bm, faces=bm.faces[:3]))
        self.assertEqual(self.sharp(), (True, ""))
        scenes.reset()
        self.edit(scenes.make_block("none"), lambda bm: bmesh.ops.reverse_faces(bm, faces=bm.faces[:3]))
        self.assertEqual(self.sharp(), (False, SHARP))

    def test_edges_that_point_inwards_count(self):
        scenes.make_bench(name=BLOCK)
        self.assertFalse(self.sharp()[0])
        self.assertEqual(self.intersecting(), (True, ""))

    def test_loose_vertex_and_other_objects_are_ignored(self):
        obj = scenes.make_block()
        obj.data.vertices.add(1)
        obj.data.vertices[-1].co = (0, 0, 5)
        scenes.make_block("none", name="Other")
        self.assertEqual(self.sharp(), (True, ""))
        self.assertEqual(self.intersecting(), (True, ""))

    def test_cancelled_extrude_changes_nothing(self):
        def extrude_nowhere(bm):
            top = [face for face in bm.faces if face.normal.z > 0.99]
            bmesh.ops.extrude_face_region(bm, geom=[*top, *top[0].edges])

        for edges, expected in (("all", (True, "")), ("none", (False, SHARP))):
            with self.subTest(edges=edges):
                scenes.reset()
                self.edit(scenes.make_block(edges), extrude_nowhere)
                self.assertEqual(self.sharp(), expected)
                self.assertEqual(self.intersecting(), (True, ""))

    def test_parts_that_pass_through_each_other(self):
        def add_box(offset):
            def add(bm):
                box = bmesh.ops.create_cube(bm, size=0.3)["verts"]
                bmesh.ops.translate(bm, verts=box, vec=offset)

            return add

        self.edit(scenes.make_block(), add_box((0.6, 0, 0.2)))
        self.assertEqual(self.intersecting(), (False, "Some faces pass through each other"))
        scenes.reset()
        self.edit(scenes.make_block(), add_box((2, 0, 0.2)))  # beside it, not touching
        self.assertEqual(self.intersecting(), (True, ""))

    def test_edit_mode_reads_live_mesh_and_changes_nothing(self):
        obj = scenes.make_block("none")
        enter_edit_mode(obj)
        self.assertEqual(self.sharp(), (False, SHARP))
        bm = bmesh.from_edit_mesh(obj.data)
        scenes.bevel(bm, bm.edges[:], 0.1)
        before = [tuple(vert.co) for vert in bm.verts], len(bm.faces), len(bpy.data.meshes)
        self.assertEqual(self.sharp(), (True, ""))
        self.assertEqual(self.intersecting(), (True, ""))
        bm = bmesh.from_edit_mesh(obj.data)
        self.assertEqual(([tuple(vert.co) for vert in bm.verts], len(bm.faces), len(bpy.data.meshes)), before)
        self.assertEqual(obj.mode, "EDIT")


DOUBLES = "Some points lie on top of each other, so there are more than you see"
SOME_INWARD = "Some faces look inward, with their back to the outside"
ALL_INWARD = "All faces look inward, so the model is inside out"
HOLE = "The surface has a hole or a gap in it"
CROWDED = (
    "More than two faces meet at some edges, "
    "so a face probably lies inside the model or on top of another one"
)
LOOSE = "Some points or edges are loose: they belong to no face"
MOVED = "Some corners of the model are missing or not in their place"


class CleanMeshTests(unittest.TestCase):
    """no_doubled_vertices, faces_outward, no_holes, no_loose_parts and corners_in_place."""

    def setUp(self):
        scenes.reset()

    def edit(self, obj, change):
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        change(bm)
        bm.to_mesh(obj.data)
        bm.free()

    def corners(self):
        """Where the corners of the plain block are, in its mesh."""
        x, y, z = (size / 2 for size in scenes.BLOCK_SIZE)
        return [(sx * x, sy * y, z + sz * z) for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)]

    def in_place(self, places=None):
        return rules.corners_in_place(bpy.context, BLOCK, places=places or self.corners())

    def failures(self):
        """What the rules that need no numbers say about Block, without the ones that pass."""
        results = {
            "doubled": rules.no_doubled_vertices(bpy.context, BLOCK),
            "outward": rules.faces_outward(bpy.context, BLOCK),
            "holes": rules.no_holes(bpy.context, BLOCK),
            "loose": rules.no_loose_parts(bpy.context, BLOCK),
        }
        return {rule: detail for rule, (ok, detail) in results.items() if not ok}

    def test_clean_models_pass(self):
        for make in (
            lambda **place: scenes.make_block("none", **place),
            lambda **place: scenes.make_block(**place),
        ):
            for rotation in TILTS:
                for scale in ((1, 1, 1), (-1, 1, 1), (-2, -0.5, 3), (-1, -1, -1)):
                    with self.subTest(rotation=rotation, scale=scale):
                        scenes.reset()
                        obj = make(rotation=rotation, scale=scale)
                        obj.location = (50, -20, 3)
                        bpy.context.view_layer.update()
                        self.assertEqual(self.failures(), {})
                        obj.select_set(True)
                        bpy.context.view_layer.objects.active = obj
                        bpy.ops.object.transform_apply()
                        self.assertEqual(self.failures(), {})
        for legs in (4, 3):
            scenes.reset()
            scenes.make_bench(legs, name=BLOCK)
            self.assertEqual(self.failures(), {})

    def test_split_faces_are_only_doubled(self):
        def split(bm):
            bmesh.ops.split_edges(bm, edges=bm.edges[:])

        self.edit(scenes.make_block("none", rotation=TILTS[2]), split)
        self.assertEqual(self.failures(), {"doubled": DOUBLES})

    def test_split_and_turned(self):
        def split_and_turn(bm):
            bmesh.ops.reverse_faces(bm, faces=bm.faces[:2])
            bmesh.ops.split_edges(bm, edges=bm.edges[:])

        self.edit(scenes.make_block("none"), split_and_turn)
        self.assertEqual(self.failures(), {"doubled": DOUBLES, "outward": SOME_INWARD})

    def test_doubled_distance(self):
        def add_beside(distance):
            def add(bm):
                corner = max(bm.verts, key=lambda vert: vert.co.z)
                bm.verts.new(corner.co + Vector((distance, 0, 0)))

            return add

        for distance, limit, close in (
            (0.00005, 0.0001, True),
            (0.0001, 0.0001, False),  # exactly the limit, where rounding could go either way
            (0.001, 0.0001, False),
            (0.001, 0.01, True),
        ):
            with self.subTest(distance=distance, limit=limit):
                scenes.reset()
                self.edit(scenes.make_block("none"), add_beside(distance))
                found = rules.no_doubled_vertices(bpy.context, BLOCK, distance=limit)
                self.assertEqual(found, (False, DOUBLES) if close else (True, ""))

    def test_merge_by_distance_always_mends_doubles(self):
        # Chains of points, each a little less than the limit from the next.
        def add_chain(bm):
            for number in range(40):
                bm.verts.new((number * 0.00007, (number % 3) * 0.00005, 5))

        obj = scenes.make_block("none")
        self.edit(obj, add_chain)
        self.assertEqual(self.failures()["doubled"], DOUBLES)
        enter_edit_mode(obj)
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.mesh.remove_doubles()
        self.assertNotIn("doubled", self.failures())

    def test_faces_turned(self):
        for count in range(1, 7):
            for scale in ((1, 1, 1), (-1, 1, 1)):
                with self.subTest(count=count, scale=scale):
                    scenes.reset()
                    obj = scenes.make_block("none", rotation=TILTS[1], scale=scale)
                    self.edit(obj, lambda bm: bmesh.ops.reverse_faces(bm, faces=bm.faces[:][:count]))
                    self.assertEqual(self.failures(), {"outward": ALL_INWARD if count == 6 else SOME_INWARD})

    def test_separate_parts_are_judged_by_themselves(self):
        def add_box(inside_out, offset=(3, 0, 0)):
            def add(bm):
                verts = bmesh.ops.create_cube(bm, size=0.3)["verts"]
                bmesh.ops.translate(bm, verts=verts, vec=offset)
                if inside_out:
                    faces = {face for vert in verts for face in vert.link_faces}
                    bmesh.ops.reverse_faces(bm, faces=list(faces))

            return add

        self.edit(scenes.make_block("none"), add_box(False))
        self.assertEqual(self.failures(), {})
        scenes.reset()
        self.edit(scenes.make_block("none"), add_box(True))
        self.assertEqual(self.failures(), {"outward": SOME_INWARD})

    def test_agrees_with_recalculate_outside(self):
        for make in (scenes.make_bench, scenes.make_block):
            scenes.reset()
            obj = make(name=BLOCK)
            self.edit(obj, lambda bm: bmesh.ops.reverse_faces(bm, faces=bm.faces[:][::3]))
            self.assertEqual(self.failures()["outward"], SOME_INWARD)
            enter_edit_mode(obj)
            bpy.ops.mesh.select_all(action="SELECT")
            bpy.ops.mesh.normals_make_consistent(inside=False)
            self.assertEqual(self.failures(), {})
            bpy.ops.mesh.normals_make_consistent(inside=True)
            self.assertEqual(self.failures(), {"outward": ALL_INWARD})

    def test_flat_part_has_no_outside(self):
        def keep_one(bm):
            bmesh.ops.delete(bm, geom=bm.faces[1:], context="FACES")

        for turned in (False, True):
            scenes.reset()
            obj = scenes.make_block("none")
            self.edit(obj, keep_one)
            if turned:
                self.edit(obj, lambda bm: bmesh.ops.reverse_faces(bm, faces=bm.faces[:]))
            self.assertEqual(self.failures(), {"holes": HOLE})

    def test_open_part_only_needs_faces_that_agree(self):
        for turned, expected in ((0, {}), (5, {}), (1, {"outward": SOME_INWARD}), (4, {"outward": SOME_INWARD})):
            with self.subTest(turned=turned):
                scenes.reset()
                obj = scenes.make_block("none")
                self.edit(obj, lambda bm: bmesh.ops.delete(bm, geom=bm.faces[:1], context="FACES_ONLY"))
                self.edit(obj, lambda bm: bmesh.ops.reverse_faces(bm, faces=bm.faces[:][:turned]))
                self.assertEqual(self.failures(), {"holes": HOLE, **expected})

    def test_missing_face(self):
        def delete_one(bm):
            bmesh.ops.delete(bm, geom=bm.faces[:1], context="FACES_ONLY")

        self.edit(scenes.make_block("none"), delete_one)
        self.assertEqual(self.failures(), {"holes": HOLE})

    def test_face_inside(self):
        def close_the_middle(bm):
            geometry = [*bm.verts, *bm.edges, *bm.faces]
            middle = sum((vert.co for vert in bm.verts), Vector()) / len(bm.verts)
            cut = bmesh.ops.bisect_plane(bm, geom=geometry, plane_co=middle, plane_no=(0, 0, 1))
            edges = [item for item in cut["geom_cut"] if isinstance(item, bmesh.types.BMEdge)]
            bmesh.ops.contextual_create(bm, geom=edges)

        self.edit(scenes.make_block("none"), close_the_middle)
        self.assertEqual(self.failures(), {"holes": CROWDED})

    def test_face_twice(self):
        def again(bm):
            bmesh.ops.duplicate(bm, geom=[*bm.verts, *bm.edges, *bm.faces])

        self.edit(scenes.make_block("none"), again)
        self.assertEqual(self.failures(), {"doubled": DOUBLES, "holes": CROWDED})

    def test_loose_parts(self):
        def add_vertex(bm):
            bm.verts.new((0, 0, 3))

        def add_edge(bm):
            bm.edges.new((bm.verts.new((0, 0, 3)), bm.verts.new((0, 0, 4))))

        def add_line_across(bm):
            face = bm.faces[:][0]
            bm.edges.new((face.verts[0], face.verts[2]))

        for change in (add_vertex, add_edge, add_line_across):
            with self.subTest(change.__name__):
                scenes.reset()
                self.edit(scenes.make_block("none"), lambda bm: (bm.verts.ensure_lookup_table(), change(bm)))
                self.assertEqual(self.failures(), {"loose": LOOSE})

    def test_corners_in_place(self):
        scenes.make_block("none")
        self.assertEqual(self.in_place(), (True, ""))
        self.assertEqual(self.in_place([*self.corners(), (0, 0, 0.1)]), (False, MOVED))

    def test_corners_stay_in_place_when_the_object_or_the_whole_mesh_moves(self):
        for rotation in TILTS:
            for scale in ((1, 1, 1), (-1, 1, 1), (3, 3, 3), (0.2, 1.5, 4)):
                with self.subTest(rotation=rotation, scale=scale):
                    scenes.reset()
                    obj = scenes.make_block("none", rotation=rotation, scale=scale, location=(50, -20, 3))
                    self.assertEqual(self.in_place(), (True, ""))
                    obj.select_set(True)
                    bpy.context.view_layer.objects.active = obj
                    # Apply > Location and Apply > Scale move and resize the mesh itself.
                    bpy.ops.object.transform_apply(location=True, rotation=False, scale=True)
                    self.assertEqual(self.in_place(), (True, ""))
        scenes.reset()
        self.edit(scenes.make_block("none"), lambda bm: bmesh.ops.translate(bm, verts=bm.verts[:], vec=(4, 0, -2)))
        self.assertEqual(self.in_place(), (True, ""))

    def test_corners_of_a_turned_mesh_are_in_place(self):
        # Apply > Rotation turns the mesh itself. It is still the model that was handed out.
        for number, scale in enumerate((1, 2, 0.5)):
            for turn in TILTS:
                with self.subTest(turn=turn, scale=scale):
                    scenes.reset()
                    obj = scenes.make_block("none", rotation=turn, scale=(scale,) * 3)
                    obj.location = (number, -2, 1)
                    obj.select_set(True)
                    bpy.context.view_layer.objects.active = obj
                    bpy.ops.object.transform_apply()
                    self.assertEqual(self.in_place(), (True, ""))

    def apply_all(self, obj):
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.transform_apply()

    def test_corners_of_a_mesh_turned_and_resized_along_one_axis_are_in_place(self):
        # R and S on one axis, in either order, each with Apply after it or once at the end.
        for turn in TILTS:
            for scale in ((2, 1, 1), (1, 1, 0.4), (3, 0.5, 1.5), (-1, 1, 1), (-2, 1, 0.7)):
                for first in ("both at once", "turned first"):
                    with self.subTest(turn=turn, scale=scale, first=first):
                        scenes.reset()
                        obj = scenes.make_block("none", rotation=turn)
                        if first == "turned first":
                            self.apply_all(obj)
                        obj.scale = scale
                        self.apply_all(obj)
                        self.assertEqual(self.in_place(), (True, ""))

    def test_a_turned_and_resized_mesh_with_a_moved_part_is_not_in_place(self):
        def corner(verts):
            verts[0].co.x += 0.05

        def side(verts):
            top = max(vert.co.z for vert in verts)
            for vert in verts:
                vert.co.x += 0.3 * (vert.co.z > top - 0.001)

        for turn in TILTS:
            for move in (corner, side):
                with self.subTest(turn=turn, move=move.__name__):
                    scenes.reset()
                    obj = scenes.make_block("none", rotation=turn, scale=(2, 1, 1))
                    move(obj.data.vertices)
                    self.apply_all(obj)
                    self.assertEqual(self.in_place(), (False, MOVED))

    def test_a_turned_mesh_with_a_moved_corner_is_not_in_place(self):
        for turn in TILTS:
            for distance in (0.05, -0.05, 0.4):
                with self.subTest(turn=turn, distance=distance):
                    scenes.reset()
                    obj = scenes.make_block("none", rotation=turn)
                    obj.data.vertices[0].co.x += distance
                    obj.select_set(True)
                    bpy.context.view_layer.objects.active = obj
                    bpy.ops.object.transform_apply()
                    self.assertEqual(self.in_place(), (False, MOVED))

    def test_a_smaller_copy_inside_is_found(self):
        def add_copy(times, offset=(0, 0, 0)):
            def add(bm):
                found = bmesh.ops.duplicate(bm, geom=[*bm.verts, *bm.edges, *bm.faces])["geom"]
                middle = sum((vert.co for vert in bm.verts), Vector()) / len(bm.verts)
                for vert in (part for part in found if isinstance(part, bmesh.types.BMVert)):
                    vert.co = middle + (vert.co - middle) * times + Vector(offset)

            return add

        hidden = {"holes": "A separate part lies hidden inside the model"}
        for turn in TILTS:
            for times, offset, wanted in ((0.8, (0, 0, 0), hidden), (0.2, (0, 0, 0), hidden), (0.8, (5, 0, 0), {})):
                with self.subTest(turn=turn, times=times, offset=offset):
                    scenes.reset()
                    self.edit(scenes.make_block("none", rotation=turn), add_copy(times, offset))
                    self.assertEqual(self.failures(), wanted)

    def test_corners_missing_or_moved(self):
        def merge_edge(bm):
            edge = bm.edges[:][0]
            bmesh.ops.pointmerge(bm, verts=edge.verts[:], merge_co=edge.verts[0].co)

        def move_one(distance):
            return lambda bm: bmesh.ops.translate(bm, verts=bm.verts[:1], vec=(distance, 0, 0))

        def delete_one(bm):
            bmesh.ops.delete(bm, geom=bm.verts[:1], context="VERTS")

        def flatten(bm):
            for vert in bm.verts:
                vert.co.z = 0

        def add_box_beside(bm):
            bmesh.ops.translate(bm, verts=bmesh.ops.create_cube(bm, size=0.3)["verts"], vec=(3, 0, 0))

        for change in (merge_edge, move_one(0.01), move_one(-0.01), move_one(0.3), delete_one, flatten, add_box_beside):
            with self.subTest(change.__name__):
                scenes.reset()
                self.edit(scenes.make_block("none"), change)
                self.assertEqual(self.in_place(), (False, MOVED))
        scenes.reset()
        self.edit(scenes.make_block("none"), move_one(0.0005))
        self.assertEqual(self.in_place(), (True, ""))

    def test_another_model_does_not_have_the_corners(self):
        for add in (
            bpy.ops.mesh.primitive_uv_sphere_add,
            bpy.ops.mesh.primitive_ico_sphere_add,
            bpy.ops.mesh.primitive_torus_add,
            lambda: bpy.ops.mesh.primitive_cylinder_add(vertices=20, end_fill_type="TRIFAN"),
        ):
            scenes.reset()
            add()
            bpy.context.object.name = BLOCK
            self.assertEqual(self.in_place(), (False, MOVED))
            self.assertEqual(self.failures(), {})
        scenes.reset()
        scenes.make_block()  # bevelled all round, so no corner is left where it was
        self.assertEqual(self.in_place(), (False, MOVED))

    def test_corners_in_place_allows_doubles_loose_points_and_cuts(self):
        obj = scenes.make_block("none")
        self.edit(obj, lambda bm: bmesh.ops.split_edges(bm, edges=bm.edges[:]))
        self.edit(obj, lambda bm: bm.verts.new((0, 0, 3)))
        self.edit(obj, lambda bm: bmesh.ops.triangulate(bm, faces=bm.faces[:1]))
        self.edit(obj, lambda bm: bmesh.ops.poke(bm, faces=bm.faces[:][-1:]))
        self.edit(obj, lambda bm: bmesh.ops.delete(bm, geom=bm.faces[:][2:3], context="FACES_ONLY"))
        self.assertEqual(self.in_place(), (True, ""))

    def test_edit_mode_reads_live_mesh_and_changes_nothing(self):
        obj = scenes.make_block("none")
        enter_edit_mode(obj)
        bm = bmesh.from_edit_mesh(obj.data)
        bmesh.ops.reverse_faces(bm, faces=bm.faces[:][:1])
        before = [tuple(vert.co) for vert in bm.verts], [tuple(face.normal) for face in bm.faces]
        self.assertEqual(self.failures(), {"outward": SOME_INWARD})
        bm = bmesh.from_edit_mesh(obj.data)
        after = [tuple(vert.co) for vert in bm.verts], [tuple(face.normal) for face in bm.faces]
        self.assertEqual(after, before)
        self.assertEqual(obj.mode, "EDIT")


NO_RING = "No whole ring of faces is narrower than the parts above and below it"
WIDER_RING = "A ring is wider than the parts above and below it, but it should be narrower"
HARDLY_NARROWER = (
    "A ring is only a little narrower than the parts above and below it. "
    "Select all of it and scale it in further"
)
LOPSIDED = "A ring goes in further on some sides than on others. It must be narrower all the way around"
AT_AN_END = (
    "The narrow part reaches the very top or the very bottom. It needs a wider part above it and "
    "below it, in one piece with it"
)
ONE_LINE = (
    "Only one line around the model is narrower than the parts above and below it. "
    "A ring of faces has two. Press Ctrl + Z until that line is as wide as before, "
    "then scale one whole ring of faces"
)
LINES_APART = (
    "Some narrow lines have a wider line between them, so they don't make one ring. "
    "Press Ctrl + Z until those lines are as wide as before, then scale one whole ring of faces"
)
SHUT = "A ring is squeezed shut or almost shut, so hardly anything is left of its width"
UNEVEN = (
    "Some points are not level with the points next to them, so the rings can't be measured. "
    "Press Ctrl + Z until the lines around the model are level again"
)
TWISTED = (
    "A ring was turned, so the faces above and below it are twisted. "
    "Press Ctrl + Z until they are straight again, and scale the ring without turning it"
)
BULGING = (
    "A line around the model is wider than the top and the bottom. "
    "Press Ctrl + Z until it is as wide as before, then make a ring narrower instead"
)
TURNED = (
    "A ring is turned inside out. Its points went through the middle to the other side, so the "
    "model is pinched above and below the ring. A minus sign before the number does that, as in "
    "-0.5. Press Ctrl + Z until the pinch is gone, then scale the ring with a number between 0 and 1"
)
FLAT = (
    "A ring is squeezed flat from two sides, so it is much thinner one way than the other. "
    "Press Ctrl + Z until it is round again"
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
        # S without Shift + Z: the two lines of the ring also move toward each other.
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
        """A tube named Post with a line around it at each height and radius."""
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
        # S with 0.4 around the 3D cursor on the floor. The ring's lower line is inside the foot.
        scenes.make_post({2: (0.4, 0.16), 3: (0.4, 0.24)})
        self.assertEqual(self.rings(), (False, ONE_LINE))

    def test_a_ring_hidden_inside_the_foot(self):
        # The same with 0.3: the ring is inside the foot, whose wall is as wide as before.
        scenes.make_post({2: (0.3, 0.12), 3: (0.3, 0.18)})
        self.assertEqual(self.rings(), (False, NO_RING))

    def test_a_ring_moved_to_one_side(self):
        moved = (False, "A ring was moved to one side, so it is not in the middle any more. Press Ctrl + Z until it is back, and scale it without moving it")
        for distance, wanted in ((0.01, (True, "")), (0.02, moved), (0.04, moved), (0.1, moved), (0.25, moved)):
            with self.subTest(distance=distance):
                scenes.reset()
                post = scenes.make_post(WAIST)
                for vert in post.data.vertices:
                    if 0.3 < vert.co.z < 0.7:
                        vert.co.x += distance
                self.assertEqual(self.rings(), wanted)

    def test_a_ring_without_its_faces(self):
        def delete_ring(bm):
            ring = [face for face in bm.faces if all(0.3 < vert.co.z < 0.7 for vert in face.verts)]
            bmesh.ops.delete(bm, geom=ring, context="FACES_ONLY")

        self.edit(scenes.make_post(WAIST), delete_ring)
        self.assertEqual(self.rings(), (False, "Some faces were deleted and only their edges are left. Press Ctrl + Z until they are back"))

    def test_faces_left_behind_in_the_same_place_count_once(self):
        # E on everything and then Esc leaves a second copy exactly on the first.
        self.edit(
            scenes.make_post(WAIST),
            lambda bm: bmesh.ops.duplicate(bm, geom=[*bm.verts, *bm.edges, *bm.faces]),
        )
        self.assertEqual(self.rings(), (True, ""))

    def test_ring_scaled_with_a_negative_number_is_turned_inside_out(self):
        # S with -0.5: every point of the ring lands on the other side of the middle, so the
        # faces above and below the ring cross there. The ring itself is as wide as with 0.5.
        for times in (-0.25, -0.5, -0.75, -1, -2):
            for what, loops in (
                ("with Shift + Z", {2: times, 3: times}),
                # Without it the two lines also change places in height.
                ("with S alone", {2: (times, 0.5 - 0.1 * times), 3: (times, 0.5 + 0.1 * times)}),
                ("another ring", {1: times, 2: times}),
            ):
                with self.subTest(times=times, what=what):
                    scenes.reset()
                    scenes.make_post(loops)
                    self.assertEqual(self.rings(), (False, TURNED))
                    self.assertEqual(self.rings(at_most=0.75), (False, TURNED))

    def test_turned_inside_out_on_any_post(self):
        for sides, cap in ((4, 1.0), (12, None), (32, None)):
            with self.subTest(sides=sides, cap=cap):
                scenes.reset()
                scenes.make_post({2: -0.5, 3: -0.5}, cap=cap, sides=sides)
                self.assertEqual(self.rings(), (False, TURNED))
        for turn in TURNS:
            with self.subTest(turn):
                scenes.reset()
                post = scenes.make_post(
                    {2: -0.5, 3: -0.5}, location=(4, -3, 2), rotation_z=turn, scale=(-2, 1.5, 1.2)
                )
                post.rotation_euler.x = math.radians(30)
                bpy.context.view_layer.update()
                self.assertEqual(self.rings(), (False, TURNED))

    def test_one_line_turned_inside_out(self):
        scenes.make_post({2: -0.5})
        self.assertEqual(self.rings(), (False, TURNED))

    def turn_the_ring(self, post, change):
        def turn(bm):
            for vert in bm.verts:
                if 0.3 < vert.co.z < 0.7:
                    vert.co.xy = change(vert.co.xy)

        self.edit(post, turn)

    def test_ring_turned_half_way_round_is_turned_inside_out(self):
        # R, Z and 180 put every point where S with -1 puts it.
        for degrees in (150, 180, 210):
            with self.subTest(degrees):
                scenes.reset()
                turn = Matrix.Rotation(math.radians(degrees), 2)
                self.turn_the_ring(scenes.make_post(WAIST), lambda place: turn @ place)
                self.assertEqual(self.rings(), (False, TURNED))

    def test_ring_mirrored_from_side_to_side_is_turned_inside_out(self):
        # S, X and -1: the points at the two sides change places, and the faces there cross.
        self.turn_the_ring(scenes.make_post(WAIST), lambda place: (-place.x, place.y))
        self.assertEqual(self.rings(), (False, TURNED))

    def test_ring_turned_a_little_ok(self):
        for degrees in (10, 30, -30):
            with self.subTest(degrees):
                scenes.reset()
                turn = Matrix.Rotation(math.radians(degrees), 2)
                self.turn_the_ring(scenes.make_post(WAIST), lambda place: turn @ place)
                self.assertEqual(self.rings(), (True, ""))

    def test_ring_turned_too_far(self):
        for degrees in (60, 90, -90, 110):
            for sides in (4, 12):
                with self.subTest(degrees=degrees, sides=sides):
                    scenes.reset()
                    turn = Matrix.Rotation(math.radians(degrees), 2)
                    self.turn_the_ring(scenes.make_post(WAIST, sides=sides), lambda place: turn @ place)
                    self.assertEqual(self.rings(), (False, TWISTED))

    def test_lines_above_and_below_made_wider_instead(self):
        for sides in (4, 12):
            with self.subTest(sides=sides):
                scenes.reset()
                scenes.make_post({1: 1.5, 4: 1.5}, sides=sides)
                self.assertEqual(self.rings(at_most=0.75), (True, ""))
                self.assertEqual(self.rings(at_most=0.75, ends_widest=True), (False, BULGING))
                scenes.reset()
                scenes.make_post(WAIST, sides=sides)
                self.assertEqual(self.rings(at_most=0.75, ends_widest=True), (True, ""))

    def test_post_cut_into_triangles_ok(self):
        # The new edges run to the next upright line, a quarter of the way around a square post.
        for sides in (4, 12):
            with self.subTest(sides=sides):
                scenes.reset()
                post = scenes.make_post(WAIST, sides=sides)
                self.edit(post, lambda bm: bmesh.ops.triangulate(bm, faces=bm.faces[:]))
                self.assertEqual(self.rings(), (True, ""))

    def test_ring_squeezed_flat_from_two_sides(self):
        # S with 0.5, then S, X and 0: the ring is a sheet, as wide as before from the front.
        for times in (0.0, 0.02, 0.05):
            for turn in TURNS:
                with self.subTest(times=times, turn=turn):
                    scenes.reset()
                    post = scenes.make_post(WAIST, rotation_z=turn, scale=(-2, 1.5, 1.2))
                    self.turn_the_ring(post, lambda place: (place.x * times, place.y))
                    self.assertEqual(self.rings(), (False, FLAT))

    def test_thin_oval_ring(self):
        for turn in TURNS:
            with self.subTest(turn):
                scenes.reset()
                self.turn_the_ring(scenes.make_post(WAIST, rotation_z=turn), lambda place: (place.x * 0.3, place.y))
                self.assertEqual(self.rings(), (False, FLAT))

    def test_oval_ring_ok(self):
        self.turn_the_ring(scenes.make_post(WAIST), lambda place: (place.x * 0.5, place.y))
        self.assertEqual(self.rings(), (True, ""))

    def test_a_thin_post_is_not_squeezed_flat(self):
        # A plank with a waist: every line around it is thin, so the ring is no thinner than the rest.
        scenes.make_post(WAIST, scale=(1, 0.02, 1))
        self.assertEqual(self.rings(), (True, ""))


BROWNS = ((0.10, 0.03, 0.01, 1), (0.39, 0.16, 0.05, 1))


class MaterialTests(unittest.TestCase):
    """The material_ rules, on a block with a wave texture, a ramp and a shader in a row."""

    def setUp(self):
        scenes.reset()
        self.obj = scenes.make_block("none")
        self.material = bpy.data.materials.new("Wood")
        self.obj.data.materials.append(self.material)
        self.nodes, self.links = self.material.node_tree.nodes, self.material.node_tree.links
        self.shader = self.nodes["Principled BSDF"]
        self.output = self.nodes["Material Output"]
        self.wave = self.nodes.new("ShaderNodeTexWave")
        self.ramp = self.nodes.new("ShaderNodeValToRGB")
        for stop, color in zip(self.ramp.color_ramp.elements, BROWNS):
            stop.color = color
        self.links.new(self.wave.outputs["Color"], self.ramp.inputs[0])
        self.links.new(self.ramp.outputs["Color"], self.shader.inputs["Base Color"])

    def test_see_through_or_glowing(self):
        self.assertEqual(self.texture(), (True, ""))
        self.shader.inputs["Alpha"].default_value = 0
        self.assertEqual(self.texture(), (False, "Alpha is 0, so the material can't be seen. Set Alpha to 1"))
        self.shader.inputs["Alpha"].default_value = 1
        self.shader.inputs["Emission Strength"].default_value = 5
        self.assertEqual(self.texture(), (False, "The material glows. Under Emission, set Strength to 0, not 5"))
        self.shader.inputs["Emission Color"].default_value = (0, 0, 0, 1)
        self.assertEqual(self.texture(), (True, ""))

    def test_a_texture_that_is_far_too_large(self):
        self.wave.inputs["Scale"].default_value = 0.01
        ok, detail = self.texture()
        self.assertFalse(ok)
        self.assertIn("is only 0.01, so the texture looks like one flat color. Set it to 5", detail)
        self.wave.inputs["Scale"].default_value = 0.5
        self.assertEqual(self.texture(), (True, ""))

    def on_faces(self):
        return rules.material_on_faces(bpy.context, BLOCK)

    def texture(self):
        return rules.material_texture(bpy.context, BLOCK)

    def colors(self, colors=2, look=None):
        return rules.material_ramp(bpy.context, BLOCK, colors=colors, look=look)

    def test_wood_needs_two_browns(self):
        self.assertEqual(self.colors(look="wood"), (True, ""))
        stops = self.ramp.color_ramp.elements
        message = "The Color Ramp needs 2 browns, a dark one and a light one, and it has another color instead"
        # Green, blue, a bright orange and a bright yellow.
        for color in ((0.04, 0.19, 0.02, 1), (0.01, 0.03, 0.5, 1), (1, 0.2, 0.01, 1), (1, 0.8, 0.05, 1)):
            with self.subTest(color=color):
                stops[1].color = color
                self.assertEqual(self.colors(), (True, ""))
                self.assertEqual(self.colors(look="wood"), (False, message))
        # A third stop may have any color, such as the dark line between two planks.
        stops[1].color = BROWNS[1]
        stops.new(0.5).color = (0, 0, 0, 1)
        self.assertEqual(self.colors(look="wood"), (True, ""))

    def setting(self, name="Roughness", **limits):
        return rules.material_setting(bpy.context, BLOCK, setting=name, **limits)

    def assert_good(self):
        self.assertEqual((self.on_faces(), self.texture(), self.colors()), ((True, ""),) * 3)

    def test_good_material(self):
        self.assert_good()
        self.assertEqual(self.setting(at_least=0.5, at_most=0.5), (True, ""))

    def test_no_material(self):
        self.obj.data.materials.clear()
        self.assertEqual(self.on_faces(), (False, f'"{BLOCK}" has no material yet'))
        self.obj.data.materials.append(None)
        self.assertEqual(self.on_faces(), (False, f'"{BLOCK}" has no material yet'))
        nothing = (False, f'"{BLOCK}" has no material on its faces, so there is nothing to look at yet')
        self.assertEqual((self.texture(), self.colors(), self.setting()), (nothing,) * 3)

    def test_material_on_the_object_instead_of_the_mesh(self):
        self.obj.data.materials[0] = None
        self.obj.material_slots[0].link = "OBJECT"
        self.obj.material_slots[0].material = self.material
        self.assert_good()

    def test_faces_on_an_empty_slot(self):
        self.obj.data.materials.append(None)
        self.assert_good()
        self.obj.data.polygons[0].material_index = 1
        empty = f'faces of "{BLOCK}" use a material slot that is empty'
        self.assertEqual(self.on_faces(), (False, f"Some of the {empty}"))
        for face in self.obj.data.polygons:
            face.material_index = 1
        self.assertEqual(self.on_faces(), (False, f"The {empty}"))

    def test_slot_number_past_the_last_slot_shows_the_last(self):
        for face in self.obj.data.polygons:
            face.material_index = 7
        self.assert_good()

    def test_the_material_on_most_of_the_object_is_judged(self):
        self.obj.data.materials.append(bpy.data.materials.new("Plain"))
        self.obj.data.polygons[0].material_index = 1
        self.assertEqual(self.texture(), (True, ""))
        for face in self.obj.data.polygons:
            face.material_index = 1
        self.assertEqual(self.texture(), (False, "There is no texture node in the material yet"))

    def test_edit_mode_reads_the_live_faces(self):
        self.obj.data.materials.append(None)
        enter_edit_mode(self.obj)
        bmesh.from_edit_mesh(self.obj.data).faces.ensure_lookup_table()
        bmesh.from_edit_mesh(self.obj.data).faces[0].material_index = 1
        self.assertFalse(self.on_faces()[0])
        self.assertEqual(self.texture(), (True, ""))
        self.assertEqual(self.obj.mode, "EDIT")

    def test_texture_without_a_wire(self):
        self.links.remove(self.ramp.inputs[0].links[0])
        self.assertEqual(
            self.texture(), (False, '"Wave Texture" is in the material, but no wire leads from it to Base Color')
        )
        self.assertEqual(self.colors(), (False, "Nothing is wired to Factor on the Color Ramp, so it gives one flat color"))
        self.nodes.remove(self.wave)
        self.assertEqual(self.texture(), (False, "There is no texture node in the material yet"))

    def test_texture_coordinate_is_no_texture(self):
        place = self.nodes.new("ShaderNodeTexCoord")
        self.nodes.remove(self.wave)
        self.links.new(place.outputs["Object"], self.ramp.inputs[0])
        self.assertEqual(self.texture(), (False, "There is no texture node in the material yet"))
        self.assertEqual(self.colors(), (False, "No texture reaches Factor on the Color Ramp"))

    def test_texture_on_another_input(self):
        for socket in ("Roughness", "Metallic"):
            with self.subTest(socket):
                self.links.clear()
                self.links.new(self.shader.outputs[0], self.output.inputs["Surface"])
                self.links.new(self.wave.outputs["Color"], self.shader.inputs[socket])
                self.assertEqual(self.texture(), (False, f'"Wave Texture" is wired to {socket}, not to Base Color'))
                self.assertEqual(
                    self.setting(socket, at_most=1),
                    (False, f"A wire is connected to {socket}, so the number you set there is not used"),
                )

    def test_straight_to_the_output(self):
        self.links.new(self.wave.outputs["Color"], self.output.inputs["Surface"])
        message = (
            '"Wave Texture" is wired straight to the Material Output, so light and shadow don\'t work on it. '
            "A Principled BSDF belongs between them"
        )
        self.assertEqual((self.texture(), self.colors(), self.setting()), ((False, message),) * 3)

    def test_nothing_reaches_the_output(self):
        self.nodes.remove(self.shader)
        self.assertEqual(
            self.texture(), (False, "No wire reaches Surface on the Material Output node, so the material is not used")
        )
        self.nodes.remove(self.output)
        self.assertEqual(
            self.texture(), (False, "The material has no Material Output node, so nothing of it can be seen")
        )

    def test_the_active_output_counts(self):
        other = self.nodes.new("ShaderNodeOutputMaterial")
        for output in (self.output, other):
            output.is_active_output = output == other
        self.assertFalse(self.texture()[0])
        self.output.is_active_output = True
        self.assertEqual(self.texture(), (True, ""))

    def test_output_for_cycles_only(self):
        self.output.target = "CYCLES"
        self.assert_good()

    def test_other_shaders(self):
        choose = "Principled BSDF lets you choose"
        for kind, title, wrong in (
            (
                "ShaderNodeBsdfDiffuse",
                "Diffuse BSDF",
                {"Metallic": "which is never a metal", "Roughness": "which is always dull"},
            ),
            ("ShaderNodeBsdfAnisotropic", "Glossy BSDF", {"Metallic": "which makes it a metal"}),
            ("ShaderNodeBsdfMetallic", "Metallic BSDF", {"Metallic": "which makes it a metal"}),
        ):
            with self.subTest(title):
                shader = self.nodes.new(kind)
                self.links.new(self.ramp.outputs["Color"], shader.inputs[0])
                self.links.new(shader.outputs[0], self.output.inputs["Surface"])
                self.assert_good()
                for setting, reason in wrong.items():
                    # What the shader is suits one of the two limits, and the message is for the other.
                    limits = [{"at_most": 0.1}, {"at_least": 0.7}]
                    if reason == "which is never a metal":
                        limits.reverse()
                    message = f'The material uses "{title}", {reason}. {choose}'
                    self.assertEqual(self.setting(setting, **limits[0]), (False, message))
                    self.assertEqual(self.setting(setting, **limits[1]), (True, ""))
        glow = self.nodes.new("ShaderNodeEmission")
        self.links.new(self.ramp.outputs["Color"], glow.inputs["Color"])
        self.links.new(glow.outputs[0], self.output.inputs["Surface"])
        self.assertEqual(self.texture(), (False, 'The material uses "Emission" instead of Principled BSDF'))

    def test_shader_without_the_setting(self):
        toon = self.nodes.new("ShaderNodeBsdfToon")
        self.links.new(toon.outputs[0], self.output.inputs["Surface"])
        self.assertEqual(
            self.setting("Metallic", at_most=0.1),
            (False, 'The material uses "Toon BSDF", which has no Metallic. Principled BSDF has it'),
        )

    def test_mix_shader_is_followed_and_its_factor_counts(self):
        mix, plain = self.nodes.new("ShaderNodeMixShader"), self.nodes.new("ShaderNodeBsdfPrincipled")
        self.links.new(plain.outputs[0], mix.inputs[1])
        self.links.new(self.shader.outputs[0], mix.inputs[2])
        self.links.new(mix.outputs[0], self.output.inputs["Surface"])
        self.assertEqual(self.texture(), (True, ""))
        mix.inputs[0].default_value = 0
        self.assertFalse(self.texture()[0])
        mix.inputs[0].default_value = 1
        self.assertEqual(self.texture(), (True, ""))

    def test_node_group_and_reroute(self):
        group = bpy.data.node_groups.new("Pattern", "ShaderNodeTree")
        group.interface.new_socket("Value", in_out="INPUT", socket_type="NodeSocketFloat")
        group.interface.new_socket("Color", in_out="OUTPUT", socket_type="NodeSocketColor")
        inner_ramp = group.nodes.new("ShaderNodeValToRGB")
        for stop, color in zip(inner_ramp.color_ramp.elements, BROWNS):
            stop.color = color
        group.links.new(group.nodes.new("NodeGroupInput").outputs[0], inner_ramp.inputs[0])
        group.links.new(inner_ramp.outputs[0], group.nodes.new("NodeGroupOutput").inputs[0])
        node, knot = self.nodes.new("ShaderNodeGroup"), self.nodes.new("NodeReroute")
        node.node_tree = group
        self.nodes.remove(self.ramp)
        self.links.new(self.wave.outputs["Color"], knot.inputs[0])
        self.links.new(knot.outputs[0], node.inputs[0])
        self.links.new(node.outputs[0], self.shader.inputs["Base Color"])
        self.assertEqual(self.texture(), (True, ""))
        # The ramp in a group is found. What reaches it comes from outside the group.
        self.assertEqual(self.colors(), (True, ""))

    def test_a_ring_of_wires_ends(self):
        self.links.new(self.ramp.outputs["Color"], self.wave.inputs["Scale"])
        self.texture(), self.colors()

    def test_muted(self):
        self.wave.mute = True
        self.assertIn("switched off (muted)", self.texture()[1])
        self.wave.mute, self.ramp.mute = False, True
        self.assertEqual(self.texture(), (True, ""))
        self.assertIn("switched off (muted)", self.colors()[1])
        self.ramp.mute = False
        self.shader.inputs["Base Color"].links[0].is_muted = True
        self.assertIn("switched off (muted)", self.texture()[1])

    def test_mix_color_with_a_factor_that_leaves_the_texture_out(self):
        mix = self.nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        inputs = {socket.name: socket for socket in mix.inputs if socket.enabled}
        self.links.new(self.ramp.outputs["Color"], inputs["B"])
        self.links.new(next(s for s in mix.outputs if s.enabled), self.shader.inputs["Base Color"])
        for factor, good in ((0.5, True), (0, False), (1, True)):
            with self.subTest(factor=factor):
                inputs["Factor"].default_value = factor
                self.assertEqual(self.texture()[0], good)

    def test_textures_that_show_nothing(self):
        self.wave.inputs["Scale"].default_value = 0
        self.assertEqual(
            self.texture(), (False, 'Scale on "Wave Texture" is 0, so the texture is one flat color. Set it to 5')
        )
        picture = self.nodes.new("ShaderNodeTexImage")
        self.links.new(picture.outputs["Color"], self.ramp.inputs[0])
        self.assertIn("has no image in it", self.texture()[1])
        picture.image = bpy.data.images.new("Planks", 4, 4)
        while self.obj.data.uv_layers:
            self.obj.data.uv_layers.remove(self.obj.data.uv_layers[0])
        self.assertIn("needs a UV map", self.texture()[1])
        self.obj.data.uv_layers.new()
        self.assertEqual(self.texture(), (True, ""))

    def test_ramp_colors(self):
        def stops(*colors):
            for stop, color in zip(self.ramp.color_ramp.elements, colors):
                stop.color = (*color, 1)
            return self.colors()

        black, white, dark, light = (0, 0, 0), (1, 1, 1), BROWNS[0][:3], BROWNS[1][:3]
        self.assertEqual(stops(black, white), (False, "The Color Ramp has only black, white or gray in it"))
        self.assertIn("a stop is still black, white or gray", stops(dark, white)[1])
        self.assertIn("almost the same color", stops(dark, dark)[1])
        self.assertEqual(stops(dark, light), (True, ""))
        self.ramp.color_ramp.elements.new(0.5).color = (0, 0, 0, 1)
        self.assertEqual(self.colors(), (True, ""))
        self.assertFalse(self.colors(colors=3)[0])

    def test_ramp_stops_at_one_end(self):
        self.ramp.color_ramp.elements[1].position = 0.05
        self.assertIn("only one color shows", self.colors()[1])

    def test_ramp_that_is_not_in_between(self):
        self.links.new(self.wave.outputs["Color"], self.shader.inputs["Base Color"])
        self.assertEqual(
            self.colors(),
            (False, "There is a Color Ramp in the material, but it is not between the texture and Base Color"),
        )
        self.nodes.remove(self.ramp)
        self.assertEqual(self.colors(), (False, "There is no Color Ramp between the texture and Base Color"))

    def test_setting_limits(self):
        self.assertEqual(self.setting(at_least=0.7), (False, "Roughness is 0.5, needs 0.7 or more"))
        self.assertEqual(self.setting(at_most=0.2), (False, "Roughness is 0.5, needs 0.2 or less"))
        # Blender keeps 0.7 as 0.69999999.
        self.shader.inputs["Roughness"].default_value = 0.7
        self.assertEqual(self.setting(at_least=0.7), (True, ""))

    def test_wire_from_alpha_on_the_ramp_shows_no_colors(self):
        # Alpha is the dot under Color. With solid stops it is 1 everywhere, so the surface is white.
        self.links.new(self.ramp.outputs["Alpha"], self.shader.inputs["Base Color"])
        alpha = (
            False,
            "The wire to Base Color starts at Alpha on the Color Ramp, which is one number and has no colors. "
            "It must start at Color, the dot above it",
        )
        self.assertEqual((self.texture(), self.colors()), (alpha, alpha))
        # Stops that are not equally solid do make a pattern of it.
        self.ramp.color_ramp.elements[0].alpha = 0
        self.assert_good()

    def test_alpha_beside_color_changes_nothing(self):
        self.links.new(self.ramp.outputs["Alpha"], self.shader.inputs["Alpha"])
        self.assert_good()

    def test_ramp_with_one_stop(self):
        stops = self.ramp.color_ramp.elements
        stops.remove(stops[1])
        self.assertEqual(
            self.colors(),
            (
                False,
                "The Color Ramp has only 1 stop, so it gives one flat color. "
                "Press the + button on the Color Ramp node to add a stop",
            ),
        )

    def test_nodes_on_a_shader_that_is_not_in_use(self):
        # A second Principled BSDF took the place of the first one on Surface.
        other = self.nodes.new("ShaderNodeBsdfPrincipled")
        self.links.new(other.outputs["BSDF"], self.output.inputs["Surface"])
        unused = (
            False,
            "Your nodes are wired to a Principled BSDF node that the material does not use. "
            "Drag from BSDF on that node to Surface on the Material Output",
        )
        self.assertEqual((self.texture(), self.colors()), (unused, unused))
        self.links.new(self.shader.outputs["BSDF"], self.output.inputs["Surface"])
        self.assert_good()

    def test_viewport_display_color_is_not_the_material(self):
        # The color and the numbers under Viewport Display only show in Solid view.
        for node in (self.wave, self.ramp):
            self.nodes.remove(node)
        self.material.diffuse_color, self.material.roughness = BROWNS[1], 0.9
        self.assertEqual(self.texture(), (False, "There is no texture node in the material yet"))
        self.assertEqual(self.setting(at_least=0.7), (False, "Roughness is 0.5, needs 0.7 or more"))


CYLINDER = '"Thing" is not an even cylinder with two flat ends'
NOT_A_BOX = '"Thing" is not a plain box'


class SimpleShapeTests(unittest.TestCase):
    """round_shape, box_shape, alike_objects, stands_free, nothing_else and the names object_exists finds."""

    def setUp(self):
        scenes.reset()

    def round(self, sides=12, radius=0.4, depth=1.0):
        return rules.round_shape(bpy.context, "Thing", sides=sides, radius=radius, depth=depth)

    def box(self, size=(1, 1, 1)):
        return rules.box_shape(bpy.context, "Thing", size=list(size))

    def alike(self, count=2):
        return rules.alike_objects(bpy.context, "Thing", count=count)

    def free(self, name="Thing"):
        return rules.stands_free(bpy.context, name)

    def nothing_else(self, names=("Thing",), copies=None):
        return rules.nothing_else(bpy.context, names=list(names), copies=copies)

    def test_cylinder(self):
        scenes.make_cylinder()
        self.assertEqual(self.round(), (True, ""))
        self.assertEqual(self.round(sides=8), (False, '"Thing" has 12 sides around it, needs 8'))
        self.assertEqual(self.round(radius=0.5), (False, '"Thing" has a radius of 0.40 m, needs 0.50 m'))
        self.assertEqual(self.round(depth=2), (False, '"Thing" has a depth of 1.00 m, needs 2.00 m'))
        self.assertEqual(self.box(), (False, NOT_A_BOX))

    def test_cylinder_with_other_numbers_of_sides(self):
        for sides in (3, 5, 8, 32, 200):
            with self.subTest(sides=sides):
                scenes.reset()
                obj = scenes.make_cylinder(sides=sides)
                self.assertEqual(self.round(sides=sides), (True, ""))
                scenes.bake(obj, Matrix.Rotation(1.1, 4, (3, 1, 2)))
                self.assertEqual(self.round(sides=sides), (True, ""))

    def test_thin_cylinder_far_away(self):
        away = Matrix.Translation((60, -80, 30)) @ Matrix.Rotation(2, 4, (1, 0.3, 0.8))
        # In the second one the ends are nearly as large as the sides.
        for size in ({"sides": 54, "radius": 0.25, "depth": 4.8}, {"sides": 6, "radius": 1, "depth": 2.7}):
            with self.subTest(size=size):
                scenes.reset()
                scenes.bake(scenes.make_cylinder(**size), away)
                self.assertEqual(self.round(**size), (True, ""))

    def test_turned_moved_mirrored_and_scaled(self):
        turn = Matrix.Translation((50, -3, 8)) @ Matrix.Rotation(0.9, 4, (1, 2, 3))
        for shape, passes in ((scenes.make_cylinder, self.round), (scenes.make_box, self.box)):
            for change in (turn, turn @ Matrix.Scale(-1, 4), turn @ Matrix.Scale(-1, 4, (1, 0, 0))):
                with self.subTest(shape=shape.__name__, change=change):
                    scenes.reset()
                    scenes.bake(shape(), change)
                    self.assertEqual(passes(), (True, ""))
                    scenes.reset()
                    shape().matrix_world = change
                    bpy.context.view_layer.update()
                    self.assertEqual(passes(), (True, ""))

    def test_scale_that_is_not_applied_counts(self):
        scenes.make_box(size=(2, 2, 2)).scale = (0.5, 0.5, 0.5)
        bpy.context.view_layer.update()
        self.assertEqual(self.box(), (True, ""))

    def test_cuts_change_nothing(self):
        for shape, passes in ((scenes.make_cylinder, self.round), (scenes.make_box, self.box)):
            with self.subTest(shape=shape.__name__):
                scenes.reset()
                scenes.cut(shape(), (0, 0, 0.1), (0, 0, 1))
                self.assertEqual(passes(), (True, ""))

    def test_shapes_that_are_no_cylinder(self):
        def sink(obj):
            next(vert for vert in obj.data.vertices if vert.co.z > 0).co.z -= 0.2

        for what, change in {
            "one corner lower": sink,
            "open": lambda obj: scenes.delete_faces(obj, lambda face: abs(face.normal.z) > 0.9),
            "one end open": lambda obj: scenes.delete_faces(obj, lambda face: face.normal.z > 0.9),
            "squashed": lambda obj: scenes.bake(obj, Matrix.Scale(0.5, 4, (1, 0, 0))),
        }.items():
            with self.subTest(what=what):
                scenes.reset()
                change(scenes.make_cylinder())
                self.assertEqual(self.round(), (False, CYLINDER))
        scenes.reset()
        scenes.make_cylinder(top=0.2)
        self.assertEqual(self.round(), (False, CYLINDER))

    def test_box(self):
        scenes.make_box(size=(1, 2, 3))
        self.assertEqual(self.box((3, 1, 2)), (True, ""))
        self.assertEqual(self.box(), (False, '"Thing" measures 1.00 by 2.00 by 3.00 m, needs 1.00 by 1.00 by 1.00 m'))

    def test_shapes_that_are_no_box(self):
        scenes.delete_faces(scenes.make_box(), lambda face: face.normal.z > 0.9)
        self.assertEqual(self.box(), (False, NOT_A_BOX))
        scenes.reset()
        scenes.make_box().data.vertices[0].co.x -= 0.2
        self.assertEqual(self.box(), (False, NOT_A_BOX))
        scenes.reset()
        scenes.make_ramp(name="Thing")
        self.assertEqual(self.box(), (False, NOT_A_BOX))
        scenes.reset()
        scenes.make_table(name="Thing")
        self.assertEqual(self.box(), (False, NOT_A_BOX))

    def test_alike(self):
        scenes.make_box()
        self.assertEqual(self.alike(), (False, '1 object has the shape and size of "Thing", needs 2'))
        other = scenes.make_box(name="Other", location=(3, 0, 0))
        other.rotation_euler = (1, 2, 3)
        bpy.context.view_layer.update()
        self.assertEqual(self.alike(), (True, ""))
        self.assertEqual(self.alike(3), (False, '2 objects have the shape and size of "Thing", needs 3'))
        other.scale = (1, 1, 1.5)
        bpy.context.view_layer.update()
        self.assertFalse(self.alike()[0])
        other.scale = (1, 1, 1)
        bpy.context.view_layer.update()
        other.hide_set(True)
        self.assertEqual(
            self.alike(),
            (
                False,
                '"Other" is hidden, so it does not count. '
                "Move the mouse over the 3D viewport and press Alt + H to show it",
            ),
        )
        # Showing it is not enough for three.
        self.assertEqual(self.alike(3), (False, '1 object has the shape and size of "Thing", needs 3'))
        other.hide_set(False)
        self.assertEqual(self.alike(), (True, ""))

    def test_stands_free(self):
        scenes.make_box()
        self.assertEqual(self.free(), (True, ""))
        other = scenes.make_box(name="Other", size=(1, 1, 1))
        wrong = (False, '"Thing" and "Other" are in the same place or overlap')
        for size in ((1, 1, 1), (2, 2, 2), (0.3, 0.3, 0.3), (0.2, 0.2, 5)):
            for location, expected in (
                ((0, 0, 0), wrong),
                ((0.4, 0, 0), wrong),
                ((0.5 + size[0] / 2, 0, 0), (True, "")),
                ((4, 0, 0), (True, "")),
            ):
                with self.subTest(size=size, location=location):
                    other.scale = size
                    other.location = location
                    bpy.context.view_layer.update()
                    self.assertEqual(self.free(), expected)

    def test_turned_objects_whose_boxes_overlap_can_be_apart(self):
        scenes.make_cylinder()
        other = scenes.make_box(name="Other", location=(0.78, 0.78, 0))
        other.rotation_euler.z = 0.7854
        bpy.context.view_layer.update()
        self.assertEqual(self.free(), (True, ""))

    def test_a_copy_may_not_stand_in_something_either(self):
        scenes.make_box()
        scenes.make_box(name="Copy", location=(5, 0, 0))
        scenes.make_cylinder(name="Barrel", location=(5, 0, 0))
        self.assertEqual(self.free(), (False, '"Copy" and "Barrel" are in the same place or overlap'))

    def test_a_ring_round_a_crate_does_not_overlap_it(self):
        scenes.make_box()
        # The middle of the ring is in the crate, and the ring itself is not.
        bpy.ops.mesh.primitive_torus_add(major_radius=2, minor_radius=0.3)
        self.assertEqual(self.free(), (True, ""))
        bpy.context.object.scale = (0.4, 0.4, 0.4)
        bpy.context.view_layer.update()
        self.assertFalse(self.free()[0])

    def test_an_open_mesh_beside_a_crate_does_not_overlap_it(self):
        scenes.make_box()
        # Two walls of a room and its ceiling, or its floor: the box around them holds the crate too.
        for kept in ((1, 1, 1), (-1, 1, 1), (1, -1, 1), (-1, -1, 1), (1, 1, -1), (-1, -1, -1)):
            with self.subTest(kept=kept):
                room = scenes.make_box(name="Room", size=(3, 3, 3))
                scenes.delete_faces(room, lambda face: face.normal.dot(Vector(kept)) < 0.5)
                self.assertEqual(len(room.data.polygons), 3)
                self.assertEqual(self.free(), (True, ""))
                bpy.data.objects.remove(room)

    def test_a_crate_in_an_open_box_is_inside_it(self):
        for side in ((0, 0, 1), (0, 0, -1), (1, 0, 0), (0, -1, 0)):
            with self.subTest(side=side):
                scenes.reset()
                scenes.make_box()
                room = scenes.make_box(name="Room", size=(3, 3, 3))
                scenes.delete_faces(room, lambda face: face.normal.dot(Vector(side)) > 0.9)
                self.assertEqual(self.free(), (False, '"Thing" and "Room" are in the same place or overlap'))

    def test_flat_and_hidden_objects_are_not_in_the_way(self):
        scenes.make_box()
        scenes.make_box(name="Ground", size=(20, 20, 0))
        self.assertEqual(self.free(), (True, ""))
        scenes.make_box(name="Hidden").hide_set(True)
        self.assertEqual(self.free(), (True, ""))

    def test_a_linked_copy_is_not_a_copy(self):
        obj = scenes.make_box()
        linked = scenes.add_object("Thing.001", obj.data)
        linked.location = (3, 0, 0)
        bpy.context.view_layer.update()
        self.assertEqual(
            self.alike(),
            (
                False,
                '"Thing.001" is a linked copy of "Thing". The two share one mesh, '
                "so a change to one changes the other too",
            ),
        )
        # A real copy beside the linked one is enough.
        scenes.make_box(name="Copy", location=(6, 0, 0))
        self.assertEqual(self.alike(), (True, ""))
        self.assertEqual(self.alike(3)[0], False)
        # The linked copy is still in the way of the others.
        linked.location = (0, 0, 0)
        bpy.context.view_layer.update()
        self.assertEqual(self.free(), (False, '"Thing" and "Thing.001" are in the same place or overlap'))

    def test_nothing_else(self):
        scenes.make_box()
        self.assertEqual(self.nothing_else(), (True, ""))
        # The camera and the light of a new file are no part of the model.
        scenes.add_object("Camera", bpy.data.cameras.new("Camera"))
        scenes.add_object("Light", bpy.data.lights.new("Light", "POINT"))
        self.assertEqual(self.nothing_else(), (True, ""))
        scenes.make_box(name="Cube", size=(2, 2, 2), location=(5, 0, 0))
        self.assertEqual(self.nothing_else(), (False, '"Cube" does not belong here'))
        scenes.make_cylinder(name="Barrel", location=(0, 5, 0))
        self.assertEqual(self.nothing_else(), (False, '2 objects do not belong here: "Cube" and "Barrel"'))
        self.assertEqual(self.nothing_else(names=("Thing", "Barrel")), (False, '"Cube" does not belong here'))
        self.assertEqual(self.nothing_else(names=("Thing", "Barrel", "Cube")), (True, ""))

    def test_nothing_else_counts_what_is_not_a_mesh_and_what_is_hidden(self):
        scenes.make_box()
        scenes.add_object("Empty")
        self.assertEqual(self.nothing_else(), (False, '"Empty" does not belong here'))
        scenes.make_box(name="Cube", location=(5, 0, 0)).hide_set(True)
        self.assertEqual(
            self.nothing_else(), (False, '2 objects do not belong here: "Empty" and "Cube" (hidden)')
        )
        for number in range(3):
            scenes.add_object(f"More {number}")
        self.assertEqual(
            self.nothing_else(),
            (False, '5 objects do not belong here: "Empty", "Cube" (hidden), "More 0" and 2 more'),
        )

    def test_nothing_else_allows_copies_by_their_shape(self):
        scenes.make_box()
        scenes.make_box(name="Any name", location=(3, 0, 0))
        self.assertEqual(self.nothing_else(), (False, '"Any name" does not belong here'))
        self.assertEqual(self.nothing_else(copies={"Thing": 1}), (True, ""))
        scenes.make_box(name="Third", location=(6, 0, 0))
        self.assertEqual(self.nothing_else(copies={"Thing": 1}), (False, '"Third" does not belong here'))
        self.assertEqual(self.nothing_else(copies={"Thing": 2}), (True, ""))
        # Another size is no copy.
        scenes.make_box(name="Big", size=(2, 2, 2), location=(9, 0, 0))
        self.assertEqual(self.nothing_else(copies={"Thing": 5}), (False, '"Big" does not belong here'))

    def test_nothing_else_leaves_swapped_names_to_other_rules(self):
        # The copy of the crate is "Barrel.001", because the crate has the name of the barrel.
        scenes.make_box(name="Barrel")
        scenes.make_box(name="Crate", size=(1, 1, 3), location=(3, 0, 0))
        scenes.make_box(name="Barrel.001", location=(6, 0, 0))
        both = {"names": ("Barrel", "Crate"), "copies": {"Crate": 1}}
        self.assertEqual(self.nothing_else(**both), (True, ""))
        scenes.make_box(name="Barrel.002", location=(9, 0, 0))
        self.assertEqual(self.nothing_else(**both), (False, '"Barrel.002" does not belong here'))
        # A real copy of the crate takes the place, so the other one is too many.
        scenes.make_box(name="Crate.001", size=(1, 1, 3), location=(12, 0, 0))
        self.assertEqual(self.nothing_else(**both)[0], False)

    def test_nothing_else_leaves_a_hidden_copy_to_alike_objects(self):
        scenes.make_box()
        copy = scenes.make_box(name="Copy", location=(3, 0, 0))
        copy.hide_set(True)
        self.assertEqual(self.nothing_else(), (False, '"Copy" (hidden) does not belong here'))
        self.assertEqual(self.nothing_else(copies={"Thing": 1}), (True, ""))
        # With a copy that can be seen, the hidden one is too many.
        scenes.make_box(name="Seen", location=(6, 0, 0))
        self.assertEqual(self.nothing_else(copies={"Thing": 1}), (False, '"Copy" (hidden) does not belong here'))

    def test_nothing_else_waits_for_the_names(self):
        scenes.make_box(name="Cube")
        missing = (False, 'No object named "Thing" in this scene')
        self.assertEqual(self.nothing_else(), missing)
        self.assertEqual(self.nothing_else(names=("Cube", "Thing")), missing)
        scenes.add_object("Thing")
        self.assertEqual(self.nothing_else(), (False, '"Thing" is an empty, not a mesh'))

    def test_object_exists_names_a_near_miss(self):
        missing = 'No object named "Thing" in this scene'
        exactly = "The name must be the same letter for letter, with the same capital letters and spaces"
        for name in ("thing", "Thing ", "T hing", "THING"):
            with self.subTest(name=name):
                scenes.reset()
                scenes.make_box(name=name)
                self.assertEqual(
                    rules.object_exists(bpy.context, "Thing"),
                    (False, f'{missing}. There is one named "{name}". {exactly}'),
                )
                # The rules that measure it stay short.
                self.assertEqual(self.box(), (False, missing))
        for name in ("Thing.001", "Things", "Cube"):
            with self.subTest(name=name):
                scenes.reset()
                scenes.make_box(name=name)
                self.assertEqual(rules.object_exists(bpy.context, "Thing"), (False, missing))

    def test_object_exists_names_a_mesh_that_got_the_name(self):
        obj = scenes.make_box(name="Cube")
        obj.data.name = "Thing"
        self.assertEqual(
            rules.object_exists(bpy.context, "Thing"),
            (
                False,
                'No object named "Thing" in this scene. The mesh inside "Cube" has that name, '
                "but the object itself does not",
            ),
        )

    def test_object_exists_can_ask_for_a_mesh(self):
        scenes.make_box()
        self.assertEqual(rules.object_exists(bpy.context, "Thing", mesh=True), (True, ""))
        scenes.reset()
        scenes.add_object("Thing")
        self.assertEqual(rules.object_exists(bpy.context, "Thing"), (True, ""))
        self.assertEqual(
            rules.object_exists(bpy.context, "Thing", mesh=True), (False, '"Thing" is an empty, not a mesh')
        )
        scenes.reset()
        scenes.add_object("Thing", bpy.data.curves.new("Thing", "SURFACE"))
        self.assertEqual(
            rules.object_exists(bpy.context, "Thing", mesh=True), (False, '"Thing" is a surface, not a mesh')
        )
        scenes.reset()
        scenes.add_object("Thing", bpy.data.speakers.new("Thing"))
        self.assertEqual(
            rules.object_exists(bpy.context, "Thing", mesh=True),
            (False, '"Thing" is another kind of object, not a mesh'),
        )

    def test_edit_mode_reads_live_mesh_and_changes_nothing(self):
        obj = scenes.make_box()
        enter_edit_mode(obj)
        bm = bmesh.from_edit_mesh(obj.data)
        self.assertEqual(self.box(), (True, ""))
        for vert in bm.verts:
            vert.co *= 2
        before = [tuple(vert.co) for vert in bm.verts], len(bpy.data.meshes)
        self.assertEqual(self.box((2, 2, 2)), (True, ""))
        self.assertEqual(self.nothing_else(), (True, ""))
        self.assertFalse(self.alike()[0])
        self.assertEqual(self.free(), (True, ""))
        bm = bmesh.from_edit_mesh(obj.data)
        self.assertEqual(([tuple(vert.co) for vert in bm.verts], len(bpy.data.meshes)), before)
        self.assertEqual(obj.mode, "EDIT")
