"""Tests of the rules of lesson 10-04: one_painted_material, picture_beside_file, painted_parts and no_bare_paint."""

import bpy
import numpy as np

from blearn import checker, paint_rules, rules
from blearn.places import Fault
from test_image_rules import OK, NAME
from test_paint_rules import GOLD, SIZE, PaintCase

HIGH = slice(32, 64)
ALL = slice(None)
# The upper side of the crate, and its four sides.
TOP = {"part": "The top", "low": [0, -0.1, 0.3], "high": [0.1, 0.1, 0.5]}
SIDES = {"part": "The sides", "low": [0, -0.5, -0.1], "high": [0.5, 0.5, 0.1]}


class FighterCase(PaintCase):
    def setUp(self):
        super().setUp()
        # The upper side has the upper half of the picture, all others the lower half.
        self.lay(((0, 0), (1, 0), (1, 0.5), (0, 0.5)))
        self.top = next(face.index for face in self.crate.data.polygons if face.center.z > 0.3)
        self.lay(((0, 0.5), (1, 0.5), (1, 1), (0, 1)), (self.top,))

    def ask(self, rule, **arguments):
        found = getattr(paint_rules, rule)(bpy.context, NAME, **arguments)
        bpy.ops.object.mode_set(mode="EDIT")
        self.assertEqual(getattr(paint_rules, rule)(bpy.context, NAME, **arguments), found, "differs in Edit Mode")
        bpy.ops.object.mode_set(mode="OBJECT")
        return found


class AdviceTests(FighterCase):
    def hints(self):
        checks = [{"rule": "one_painted_material"}, {"rule": "no_bare_paint"}, {"rule": "painted_parts", "parts": [{**SIDES, "tones": 2}]}, {"rule": "picture_beside_file"}]
        whole = {"rule": "all_of", "parts": [{"rule": "no_bare_paint", "hint": "all_of"}, {"rule": "shaded", "hint": "all_of"}]}
        lesson = {"checks": [{**check, "name": NAME, "label": "", "hint": check["rule"]} for check in (*checks, whole)]}
        return [result["hint"] for result in checker.run_checks(bpy.context, lesson) if result["hint"]]

    def test_without_a_picture_nothing_is_said_about_paint(self):
        # The fighter was painted, but its material did not show the picture yet, and the advice was to paint it.
        self.assertEqual(self.hints(), ["one_painted_material"])

    def test_with_a_picture_each_check_has_its_advice(self):
        self.new((ALL, ALL, GOLD))
        self.assertEqual(self.hints(), ["painted_parts", "picture_beside_file", "all_of"])


class OnePaintedMaterialTests(FighterCase):
    def test_one_material_with_a_picture(self):
        self.new()
        self.assertEqual(self.ask("one_painted_material"), OK)

    def test_an_empty_slot_that_no_face_uses(self):
        self.new()
        self.crate.data.materials.append(None)
        self.assertEqual(self.ask("one_painted_material"), OK)

    def test_no_material(self):
        self.crate.data.materials.clear()
        self.fails(self.ask("one_painted_material"), "has no material yet")

    def test_a_second_material(self):
        self.new()
        self.crate.data.materials.append(bpy.data.materials.new("Leather"))
        self.crate.data.polygons[self.top].material_index = 1
        found = self.ask("one_painted_material")
        self.fails(found, "has 2 materials, needs 1")
        self.assertIsInstance(found, Fault)

    def test_a_face_without_material(self):
        self.new()
        self.crate.data.materials.append(None)
        self.crate.data.polygons[self.top].material_index = 1
        self.fails(self.ask("one_painted_material"), "faces without a material too")

    def test_a_plain_color(self):
        self.new()
        tree = self.crate.active_material.node_tree
        tree.links.remove(tree.nodes["Principled BSDF"].inputs["Base Color"].links[0])
        self.fails(self.ask("one_painted_material"), "no wire leads from it to Base Color")


class PaintedPartsTests(FighterCase):
    def parts(self, *parts, **arguments):
        return self.ask("painted_parts", parts=[part | {"tones": tones} for part, tones in parts], **arguments)

    def test_two_tones_on_each_part(self):
        self.new((slice(0, 8), ALL, GOLD), (slice(40, 48), ALL, GOLD))
        self.assertEqual(self.parts((TOP, 2), (SIDES, 2)), OK)

    def test_a_flat_part(self):
        self.new((slice(0, 8), ALL, GOLD))
        found = self.parts((TOP, 2), (SIDES, 2))
        self.assertEqual(tuple(found)[:2], (False, "The top: only one color"))
        self.assertIsInstance(found, Fault)

    def test_the_other_part_flat(self):
        self.new((slice(40, 48), ALL, GOLD))
        self.fails(self.parts((TOP, 2), (SIDES, 2)), "The sides: only one color")

    def test_two_of_three_tones(self):
        self.new((slice(40, 48), ALL, GOLD))
        self.fails(self.parts((TOP, 3)), "The top: only 2 tones, needs 3")

    def test_tones_that_nobody_can_tell_apart(self):
        self.new((slice(40, 48), ALL, (40, 90, 150)))
        self.fails(self.parts((TOP, 2)), "only one color")

    def test_a_gloomy_fighter(self):
        """Dark trousers with darker folds: 0.075 apart, which an eye sees well in the dark."""
        everything = (ALL, ALL, (27, 34, 47))
        self.new(everything, (slice(40, 48), ALL, (13, 17, 28)))
        self.assertEqual(self.parts((TOP, 2)), OK)
        self.new(everything, (slice(40, 48), ALL, (22, 28, 39)), name="Too close")
        self.fails(self.parts((TOP, 2)), "only one color")

    def test_the_same_step_between_light_tones_is_too_small(self):
        self.new((ALL, ALL, (215, 154, 110)), (slice(40, 48), ALL, (197, 136, 92)))
        self.fails(self.parts((TOP, 2)), "only one color")

    def test_a_dot(self):
        self.new((slice(40, 42), slice(0, 2), GOLD))
        self.fails(self.parts((TOP, 2)), "only one color")
        self.new((slice(40, 44), slice(0, 6), GOLD), name="Larger")
        self.assertEqual(self.parts((TOP, 2)), OK)

    def test_another_model(self):
        self.new()
        self.fails(self.parts((TOP | {"low": [2, 2, 2], "high": [3, 3, 3]}, 2)), "it has nothing in the place of the top")

    def test_no_picture(self):
        self.crate.data.materials.clear()
        self.assertFalse(self.parts((TOP, 2))[0])

    def test_no_map(self):
        self.new()
        self.crate.data.uv_layers.remove(self.crate.data.uv_layers.active)
        self.assertFalse(self.parts((TOP, 2))[0])


class NoBarePaintTests(FighterCase):
    def black(self, rows=slice(0, 0), start=(0, 0, 0, 1), paint=(0, 0, 0)):
        """These rows have the color `paint`, on a picture that began in the color `start`."""
        image = self.new((rows, ALL, paint))
        pixels = list(image.pixels)
        image.generated_color = start  # this empties the picture
        image.pixels[:] = pixels
        image.update()
        return self.ask("no_bare_paint")

    def test_all_painted(self):
        self.assertEqual(self.black(), OK)

    def test_one_side_forgotten(self):
        self.fails(self.black(HIGH), '17% of "Crate" has no paint yet')

    def test_nothing_painted(self):
        self.fails(self.black(ALL), '100% of "Crate" has no paint yet')

    def test_black_on_a_picture_that_began_in_a_color(self):
        self.assertEqual(self.black(HIGH, (0.4, 0.1, 0.1, 1)), OK)

    def test_dark_gray_is_paint(self):
        self.assertEqual(self.black(HIGH, paint=(16, 16, 16)), OK)

    def test_bare_pixels_beside_the_faces(self):
        self.lay(((0, 0), (1, 0), (1, 0.45), (0, 0.45)))
        self.assertEqual(self.black(HIGH), OK)


class PictureBesideFileTests(FighterCase):
    def setUp(self):
        bpy.ops.wm.read_homefile(use_factory_startup=True)  # the test before may have saved a file
        super().setUp()

    def save(self, picture="paint.png", home="fighter.blend"):
        image = self.new()
        if picture:
            (self.folder / picture).parent.mkdir(exist_ok=True, parents=True)
            image.filepath_raw, image.file_format = str(self.folder / picture), "PNG"
            image.save()
        if home:
            (self.folder / home).parent.mkdir(exist_ok=True, parents=True)
            bpy.ops.wm.save_as_mainfile(filepath=str(self.folder / home), copy=False)
        self.crate = bpy.data.objects[NAME]
        return image

    def test_both_in_one_folder(self):
        self.save()
        self.assertEqual(self.ask("picture_beside_file"), OK)

    def test_in_a_folder_below(self):
        self.save("textures/paint.png")
        self.assertEqual(self.ask("picture_beside_file"), OK)

    def test_a_relative_path_and_a_second_look(self):
        self.save()
        bpy.ops.wm.open_mainfile(filepath=str(self.folder / "fighter.blend"))
        self.assertEqual(self.ask("picture_beside_file"), OK)

    def test_the_folder_above(self):
        self.save("paint.png", "work/fighter.blend")
        self.fails(self.ask("picture_beside_file"), "is in another folder than the Blender file")

    def test_a_folder_whose_name_only_begins_the_same(self):
        self.save("work old/paint.png", "work/fighter.blend")
        self.fails(self.ask("picture_beside_file"), "is in another folder")

    def test_not_a_file(self):
        self.save(None)
        self.fails(self.ask("picture_beside_file"), "is only inside the Blender file")

    def test_new_paint(self):
        image = self.save()
        image.pixels[0] = 0.9
        image.update()
        self.fails(self.ask("picture_beside_file"), "has new paint that is not saved")

    def test_the_file_is_gone(self):
        self.save()
        (self.folder / "paint.png").unlink()
        self.fails(self.ask("picture_beside_file"), "paint.png, is not there")

    def test_the_blender_file_not_saved(self):
        self.save(home=None)
        self.fails(self.ask("picture_beside_file"), "The Blender file is not saved yet")


class LargePictureTests(FighterCase):
    def test_a_picture_that_is_too_large_to_read(self):
        self.new()
        limit = rules._MAX_PIXELS
        self.addCleanup(setattr, rules, "_MAX_PIXELS", limit)
        rules._MAX_PIXELS = SIZE * SIZE // 8
        self.fails(self.ask("painted_parts", parts=[TOP | {"tones": 2}]), "2048 by 2048 is enough")

    def test_values_of_the_picture_stay(self):
        image = self.new((slice(40, 48), ALL, GOLD))
        before = np.array(image.pixels)
        self.ask("painted_parts", parts=[TOP | {"tones": 2}])
        self.assertTrue((np.array(image.pixels) == before).all())
        self.assertEqual(tuple(image.size), (SIZE, SIZE))
