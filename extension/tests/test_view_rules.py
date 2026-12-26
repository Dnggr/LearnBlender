"""Tests of the rules that judge the selection and the view: only_selected, objects_in_place, view_from and selection_fills_view.

Blender has a 3D viewport also without a window, and its view operators run there. So the views in
these tests are the ones that the real keys give. Smooth View must be off, or a view would still be
on its way when the rule looks at it.
"""

import unittest
from contextlib import contextmanager
from math import radians

import bpy
from mathutils import Euler, Quaternion, Vector

import scenes
from blearn import checker, rules

OK = (True, "")
NO_VIEW = "This check needs the 3D viewport. Press Check my work in the Blearn tab of the 3D viewport"
CAMERA = "The viewport looks through the camera"
QUAD = "The viewport is split into four views"


def view_area():
    window = bpy.context.window_manager.windows[0]
    area = next(area for area in window.screen.areas if area.type == "VIEW_3D")
    return window, area


@contextmanager
def in_viewport(region_type="WINDOW"):
    """The context of a 3D viewport: of its picture, or with "UI" of its sidebar, where the Blearn tab is."""
    window, area = view_area()
    region = next(region for region in area.regions if region.type == region_type)
    with bpy.context.temp_override(window=window, area=area, region=region):
        yield


def view():
    return view_area()[1].spaces.active.region_3d


def press(operator, **options):
    """A key or menu entry of the View menu."""
    with in_viewport():
        result = getattr(bpy.ops.view3d, operator)(**options)
    if result != {"FINISHED"}:
        raise AssertionError(f"view3d.{operator} gave {result}")


def click(*names):
    """A click on an object, or a Shift + Click on each one after the first. No name is a click on nothing."""
    for obj in bpy.context.view_layer.objects:
        obj.select_set(False)
    for name in names:
        bpy.data.objects[name].select_set(True)
        bpy.context.view_layer.objects.active = bpy.data.objects[name]


def new_yard():
    """A block of 2 by 1 m and 1.5 m high in the middle, and a small box behind it."""
    scenes.reset()
    bpy.context.preferences.view.smooth_view = 0
    scenes.make_box((2, 1, 1.5), "Block", (0, 0, 0.75))
    scenes.make_box((0.5, 0.5, 0.5), "Box", (0.5, 2, 0.25))
    scenes.make_box((0.5, 0.5, 0.5), "Other", (-2, -1, 0.25))
    bpy.context.view_layer.update()


PLACES = {
    "Block": [[-1, -0.5, 0], [1, 0.5, 1.5]],
    "Box": [[0.25, 1.75, 0], [0.75, 2.25, 0.5]],
    "Other": [[-2.25, -1.25, 0], [-1.75, -0.75, 0.5]],
}


class OnlySelectedTests(unittest.TestCase):
    def setUp(self):
        new_yard()

    def selected(self, name="Box"):
        return rules.only_selected(bpy.context, name)

    def test_the_clicked_object_passes(self):
        click("Box")
        self.assertEqual(self.selected(), OK)

    def test_the_starter_file_loaded_twice(self):
        # The second copy lies in the same place, so a click may well select that one.
        twin = bpy.data.objects["Box"].copy()
        bpy.context.scene.collection.objects.link(twin)
        click(twin.name)
        ok, detail = self.selected()
        self.assertFalse(ok)
        self.assertIn('"Box.001" is a copy of the right object, probably because the starter file was loaded twice', detail)
        bpy.data.objects.remove(twin)
        click("Box")
        self.assertEqual(self.selected(), OK)

    def test_it_need_not_be_the_active_one(self):
        # As after a box select around it.
        click("Box")
        bpy.context.view_layer.objects.active = None
        self.assertEqual(self.selected(), OK)

    def test_nothing_selected(self):
        click()
        self.assertEqual(self.selected(), (False, "Nothing is selected"))

    def test_another_object_does_not_give_the_answer_away(self):
        click("Other")
        self.assertEqual(self.selected(), (False, '"Other" is selected, and that is not the right object'))

    def test_the_right_one_among_others(self):
        click("Other", "Box")
        self.assertEqual(self.selected(), (False, "2 objects are selected, needs only one"))
        click("Block", "Other", "Box")
        self.assertEqual(self.selected(), (False, "3 objects are selected, needs only one"))

    def test_everything_selected_as_after_load_starter_file(self):
        click("Block", "Box", "Other")
        self.assertFalse(self.selected()[0])

    def test_a_missing_object(self):
        click("Other")
        self.assertEqual(self.selected("Chest"), (False, "The object to select is not in this scene"))

    def test_a_hidden_selected_object_does_not_count(self):
        click("Box")
        bpy.data.objects["Other"].select_set(True)
        bpy.data.objects["Other"].hide_set(True)
        self.assertEqual(self.selected(), OK)

    def test_it_reads_only(self):
        click("Other")
        self.selected()
        self.assertEqual([obj.name for obj in bpy.context.selected_objects], ["Other"])
        self.assertEqual(bpy.context.view_layer.objects.active.name, "Other")


class ObjectsInPlaceTests(unittest.TestCase):
    def setUp(self):
        new_yard()

    def in_place(self, **options):
        return rules.objects_in_place(bpy.context, PLACES, **options)

    def change(self, name, **values):
        for key, value in values.items():
            setattr(bpy.data.objects[name], key, value)
        bpy.context.view_layer.update()

    def test_untouched_objects_pass(self):
        self.assertEqual(self.in_place(), OK)

    def test_a_selection_and_a_view_change_nothing(self):
        click("Box")
        press("view_axis", type="BACK")
        press("view_selected")
        self.assertEqual(self.in_place(), OK)

    def test_a_moved_object(self):
        self.change("Box", location=(0.5, 2.3, 0.25))
        self.assertEqual(self.in_place(), (False, '"Box" was moved, turned or resized'))

    def test_a_small_slip_within_the_tolerance(self):
        self.change("Box", location=(0.505, 2, 0.25))
        self.assertEqual(self.in_place(), OK)
        self.change("Box", location=(0.52, 2, 0.25))
        self.assertFalse(self.in_place()[0])

    def test_a_turned_object(self):
        self.change("Block", rotation_euler=(0, 0, radians(20)))
        self.assertEqual(self.in_place(), (False, '"Block" was moved, turned or resized'))

    def test_a_resized_object(self):
        self.change("Other", scale=(1.2, 1.2, 1.2))
        self.assertEqual(self.in_place(), (False, '"Other" was moved, turned or resized'))

    def test_several_objects(self):
        self.change("Box", location=(3, 3, 0.25))
        self.change("Other", location=(3, -3, 0.25))
        self.assertEqual(self.in_place(), (False, '"Box" and "Other" were moved, turned or resized'))
        self.change("Block", location=(0, 0, 3))
        self.assertEqual(self.in_place(), (False, '"Block", "Box" and "Other" were moved, turned or resized'))

    def test_a_deleted_object(self):
        bpy.data.objects.remove(bpy.data.objects["Box"])
        self.assertEqual(self.in_place(), (False, '"Box" is not in this scene any more'))

    def test_a_deleted_and_a_moved_object(self):
        bpy.data.objects.remove(bpy.data.objects["Box"])
        self.change("Other", location=(3, -3, 0.25))
        self.assertEqual(self.in_place(), (False, '"Box" is not in this scene any more'))

    def test_an_object_moved_inside_edit_mode(self):
        # The mesh moved and the object's Location did not.
        mesh = bpy.data.objects["Box"].data
        for vert in mesh.vertices:
            vert.co.x += 0.4
        mesh.update()
        bpy.context.view_layer.update()
        self.assertEqual(self.in_place(), (False, '"Box" was moved, turned or resized'))

    def test_a_put_back_object_passes(self):
        self.change("Box", location=(3, 3, 0.25))
        self.change("Box", location=(0.5, 2, 0.25))
        self.assertEqual(self.in_place(), OK)

    def test_extra_objects_are_not_its_business(self):
        scenes.make_box(name="New")
        self.assertEqual(self.in_place(), OK)


class ViewSideTests(unittest.TestCase):
    """The side a view looks from, worked out from made-up rotations. No viewport is needed for these."""

    def side(self, x, y, z, **options):
        """A view that was turned like Blender's own: first around Z, then tilted. (0, 0, 0) looks straight down."""
        return rules.side_seen(Euler((radians(x), radians(y), radians(z))).to_quaternion(), **options)

    def test_the_six_sides(self):
        for wanted, turn in {
            "top": (0, 0, 0),
            "bottom": (180, 0, 0),
            "front": (90, 0, 0),
            "back": (90, 0, 180),
            "right": (90, 0, 90),
            "left": (90, 0, -90),
        }.items():
            with self.subTest(wanted):
                self.assertEqual(self.side(*turn), wanted)

    def test_a_roll_of_the_view_changes_nothing(self):
        self.assertEqual(self.side(0, 0, 77), "top")

    def test_the_first_view_of_a_new_file_is_no_side(self):
        self.assertIsNone(rules.side_seen(Quaternion((0.7124, 0.4411, 0.2874, 0.4641))))

    def test_the_tolerance(self):
        self.assertEqual(self.side(90, 0, 9), "front")
        self.assertIsNone(self.side(90, 0, 11))
        self.assertEqual(self.side(90, 0, 25, tolerance=30), "front")
        self.assertEqual(self.side(81, 0, 0), "front")
        self.assertIsNone(self.side(79, 0, 0))

    def test_a_quaternion_that_is_not_normalized(self):
        self.assertEqual(rules.side_seen(Quaternion((2, 0, 0, 0))), "top")


class ViewFromTests(unittest.TestCase):
    def setUp(self):
        new_yard()

    def view_from(self, side="back", **options):
        with in_viewport("UI"):
            return rules.view_from(bpy.context, side, **options)

    def test_every_viewpoint_of_the_view_menu(self):
        for kind in ("FRONT", "BACK", "LEFT", "RIGHT", "TOP", "BOTTOM"):
            with self.subTest(kind):
                press("view_axis", type=kind)
                self.assertEqual(self.view_from(kind.lower()), OK)

    def test_the_first_view_fails(self):
        self.assertEqual(self.view_from(), (False, "The view looks from an angle, needs straight from the back"))

    def test_another_side_is_named(self):
        for kind, words in {"FRONT": "the front", "TOP": "the top", "BOTTOM": "below", "LEFT": "the left", "RIGHT": "the right"}.items():
            with self.subTest(kind):
                press("view_axis", type=kind)
                self.assertEqual(self.view_from(), (False, f"The view looks from {words}, needs straight from the back"))

    def test_the_words_for_each_wanted_side(self):
        for side, words in {"front": "the front", "top": "the top", "bottom": "below", "left": "the left", "right": "the right"}.items():
            with self.subTest(side):
                press("view_axis", type="BACK")
                self.assertEqual(self.view_from(side), (False, f"The view looks from the back, needs straight from {words}"))

    def test_perspective_or_orthographic_makes_no_difference(self):
        press("view_axis", type="BACK")
        self.assertEqual(view().view_perspective, "ORTHO")
        press("view_persportho")
        self.assertEqual(view().view_perspective, "PERSP")
        self.assertEqual(self.view_from(), OK)

    def test_a_small_orbit_passes_and_a_larger_one_fails(self):
        press("view_axis", type="BACK")
        press("view_orbit", type="ORBITLEFT", angle=radians(8))
        self.assertEqual(self.view_from(), OK)
        press("view_orbit", type="ORBITLEFT", angle=radians(8))
        self.assertEqual(self.view_from(), (False, "The view looks from an angle, needs straight from the back"))

    def test_panning_and_zooming_change_nothing(self):
        press("view_axis", type="BACK")
        view().view_location = view().view_location + Vector((3, 0, 1))  # a pan moves the point the view turns round
        press("zoom", delta=1)
        self.assertEqual(self.view_from(), OK)

    def test_the_camera_view(self):
        scenes.add_object("Camera", bpy.data.cameras.new("Camera"))
        bpy.context.scene.camera = bpy.data.objects["Camera"]
        press("view_axis", type="BACK")
        press("view_camera")
        self.assertEqual(view().view_perspective, "CAMERA")
        self.assertEqual(self.view_from(), (False, CAMERA))
        press("view_camera")
        self.assertEqual(self.view_from(), OK)

    def test_without_a_viewport(self):
        self.assertIsNone(bpy.context.space_data)
        self.assertEqual(rules.view_from(bpy.context, "back"), (False, NO_VIEW))

    def test_in_another_editor(self):
        window = bpy.context.window_manager.windows[0]
        area = next(area for area in window.screen.areas if area.type != "VIEW_3D")
        with bpy.context.temp_override(window=window, area=area):
            self.assertEqual(rules.view_from(bpy.context, "back"), (False, NO_VIEW))

    def test_from_the_picture_and_from_the_sidebar(self):
        press("view_axis", type="BACK")
        for region in ("WINDOW", "UI"):
            with self.subTest(region), in_viewport(region):
                self.assertEqual(rules.view_from(bpy.context, "back"), OK)

    def test_an_unknown_side(self):
        with self.assertRaises(KeyError):
            self.view_from("behind")

    def test_it_reads_only(self):
        before = (view().view_perspective, tuple(view().view_rotation), view().view_distance, tuple(view().view_location))
        self.view_from()
        self.assertEqual((view().view_perspective, tuple(view().view_rotation), view().view_distance, tuple(view().view_location)), before)


class ViewProblemTests(unittest.TestCase):
    """What stops a view from being judged, with made-up views."""

    def problem(self, **changes):
        values = {"kind": "PERSP", "rotation": Quaternion(), "location": Vector(), "distance": 5.0, "lens": 50.0, "quad": False}
        return rules.view_problem(rules.View(**{**values, **changes}))

    def test_a_plain_view_has_none(self):
        self.assertEqual(self.problem(), "")
        self.assertEqual(self.problem(kind="ORTHO"), "")

    def test_no_view(self):
        self.assertEqual(rules.view_problem(None), NO_VIEW)

    def test_the_camera(self):
        self.assertEqual(self.problem(kind="CAMERA"), CAMERA)

    def test_the_quad_view(self):
        self.assertEqual(self.problem(quad=True), QUAD)
        self.assertEqual(self.problem(quad=True, kind="CAMERA"), QUAD)


class ViewFillTests(unittest.TestCase):
    """How much of the view a ball takes up, with made-up numbers."""

    def test_as_frame_selected_leaves_the_cube_of_a_new_file(self):
        # Read from Blender 5.2.6: a cube of 2 m, framed, is 3.208 m from the view.
        self.assertAlmostEqual(rules.view_fill(3**0.5, 3.208, 50), 0.75, places=2)

    def test_twice_as_far_is_half_as_large(self):
        self.assertAlmostEqual(rules.view_fill(1, 10, 50) * 2, rules.view_fill(1, 5, 50))

    def test_a_longer_lens_shows_it_larger(self):
        self.assertAlmostEqual(rules.view_fill(1, 5, 100), rules.view_fill(1, 5, 50) * 2)

    def test_no_distance(self):
        self.assertEqual(rules.view_fill(1, 0, 50), float("inf"))


class SelectionFillsViewTests(unittest.TestCase):
    def setUp(self):
        new_yard()

    def fills(self, **options):
        with in_viewport("UI"):
            return rules.selection_fills_view(bpy.context, **options)

    def test_frame_selected_passes_from_every_side(self):
        click("Box")
        for kind in ("FRONT", "BACK", "LEFT", "RIGHT", "TOP", "BOTTOM"):
            with self.subTest(kind):
                press("view_axis", type=kind)
                press("view_selected")
                self.assertEqual(self.fills(), OK)

    def test_frame_selected_passes_in_perspective(self):
        click("Box")
        press("view_selected")
        self.assertEqual(view().view_perspective, "PERSP")
        self.assertEqual(self.fills(), OK)

    def test_frame_selected_passes_for_a_large_object_and_for_several(self):
        click("Block")
        press("view_selected")
        self.assertEqual(self.fills(), OK)
        click("Block", "Box", "Other")
        press("view_selected")
        self.assertEqual(self.fills(), OK)

    def test_the_first_view_is_too_far(self):
        click("Box")
        self.assertEqual(self.fills(), (False, "What is selected is not in the middle of the view"))

    def test_frame_all_is_too_far(self):
        click("Box")
        press("view_all", center=False)
        self.assertFalse(self.fills()[0])

    def test_framed_and_then_zoomed_out_a_little_passes(self):
        click("Box")
        press("view_selected")
        press("zoom", delta=-1)
        press("zoom", delta=-1)
        self.assertEqual(self.fills(), OK)

    def test_framed_and_then_zoomed_far_out_fails(self):
        click("Box")
        press("view_selected")
        view().view_distance *= 6
        self.assertEqual(self.fills(), (False, "What is selected is small in the view. The view is too far away"))

    def test_framed_and_then_zoomed_in_passes(self):
        click("Box")
        press("view_selected")
        press("zoom", delta=1)
        self.assertEqual(self.fills(), OK)

    def test_another_object_framed_and_this_one_selected(self):
        click("Other")
        press("view_selected")
        click("Box")
        self.assertEqual(self.fills(), (False, "What is selected is not in the middle of the view"))

    def test_framed_and_then_panned_away(self):
        click("Box")
        press("view_selected")
        view().view_location = view().view_location + Vector((0, 0, 0.6))
        self.assertEqual(self.fills(), (False, "What is selected is not in the middle of the view"))

    def test_framed_and_then_panned_a_little_passes(self):
        click("Box")
        press("view_selected")
        view().view_location = view().view_location + Vector((0.1, 0, 0.1))
        self.assertEqual(self.fills(), OK)

    def test_nothing_selected(self):
        click("Box")
        press("view_selected")
        click()
        self.assertEqual(self.fills(), (False, "Nothing is selected"))

    def test_an_orbit_keeps_it_framed(self):
        click("Box")
        press("view_selected")
        press("view_orbit", type="ORBITLEFT", angle=radians(120))
        press("view_orbit", type="ORBITUP", angle=radians(30))
        self.assertEqual(self.fills(), OK)

    def test_an_empty_has_no_size_and_fails_plainly(self):
        scenes.add_object("Point")
        click("Point")
        press("view_selected")
        self.assertEqual(self.fills(), (False, "What is selected is small in the view. The view is too far away"))

    def test_the_camera_view(self):
        scenes.add_object("Camera", bpy.data.cameras.new("Camera"))
        bpy.context.scene.camera = bpy.data.objects["Camera"]
        click("Box")
        press("view_selected")
        press("view_camera")
        self.assertEqual(self.fills(), (False, CAMERA))

    def test_without_a_viewport(self):
        click("Box")
        self.assertEqual(rules.selection_fills_view(bpy.context), (False, NO_VIEW))

    def test_a_stricter_share(self):
        click("Box")
        press("view_selected")
        press("zoom", delta=-1)
        press("zoom", delta=-1)
        self.assertFalse(self.fills(at_least=0.7)[0])


class ViewChecksTests(unittest.TestCase):
    """The four rules as a lesson uses them, through the checker."""

    CHECKS = [
        {"rule": "objects_in_place", "label": "Nothing was moved", "places": PLACES, "hint": "Press Ctrl + Z."},
        {"rule": "only_selected", "label": "The box behind the block is selected", "name": "Box", "hint": "Click it."},
        {"rule": "view_from", "label": "You look at it from the back", "side": "back", "hint": "View > Viewpoint > Back."},
        {"rule": "selection_fills_view", "label": "It fills the view", "hint": "View > Frame Selected."},
    ]

    def setUp(self):
        new_yard()

    def results(self):
        with in_viewport("UI"):
            return checker.run_checks(bpy.context, {"checks": self.CHECKS})

    def test_the_rules_are_registered(self):
        for check in self.CHECKS:
            self.assertIn(check["rule"], rules.RULES)

    def test_done_right(self):
        click("Box")
        press("view_axis", type="BACK")
        press("view_selected")
        self.assertEqual(checker.summarize(self.results()), (4, 4))

    def test_in_the_other_order(self):
        click("Box")
        press("view_selected")
        press("view_axis", type="BACK")
        self.assertEqual(checker.summarize(self.results()), (4, 4))

    def test_a_new_scene_fails_three_with_their_hints(self):
        click("Block", "Box", "Other")
        results = self.results()
        self.assertEqual([result["ok"] for result in results], [True, False, False, False])
        self.assertEqual([result["hint"] for result in results], ["", "Click it.", "View > Viewpoint > Back.", "View > Frame Selected."])

    def test_the_wrong_box(self):
        click("Other")
        press("view_axis", type="BACK")
        press("view_selected")
        results = self.results()
        self.assertEqual([result["ok"] for result in results], [True, False, True, True])
        self.assertNotIn("Box", results[1]["detail"])

    def test_without_a_viewport_the_view_checks_say_so(self):
        click("Box")
        results = checker.run_checks(bpy.context, {"checks": self.CHECKS})
        self.assertEqual([result["detail"] for result in results], ["", "", NO_VIEW, NO_VIEW])

    def test_the_checks_change_nothing(self):
        click("Box")
        press("view_axis", type="BACK")
        press("view_selected")
        before = (view().view_perspective, tuple(view().view_rotation), view().view_distance, tuple(view().view_location))
        placed = [tuple(map(tuple, obj.matrix_world)) for obj in bpy.data.objects]
        self.results()
        self.assertEqual((view().view_perspective, tuple(view().view_rotation), view().view_distance, tuple(view().view_location)), before)
        self.assertEqual([tuple(map(tuple, obj.matrix_world)) for obj in bpy.data.objects], placed)
        self.assertEqual([obj.name for obj in bpy.context.selected_objects], ["Box"])


if __name__ == "__main__":
    unittest.main()
