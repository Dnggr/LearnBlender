"""Tests of the rules about reference pictures and a model that fits their outline."""

import math
import time
import unittest

import bmesh
import bpy

import scenes
from blearn import checker

FRONT, SIDE = "vase-front.png", "vase-side.png"
FILES = {"front": FRONT, "side": SIDE}
# A shape of 0.4 m wide at the foot, 0.6 m wide in the middle and 0.2 m at the top, 1 m high, on a sheet of 2 m.
WIDE = [(0.2, 0), (0.3, 0.5), (0.1, 1)]
SHEET, GROUND = 2.0, 0.2


def share(points):
    return [[x / SHEET + 0.5, z / SHEET + GROUND] for x, z in points]


OUTLINE = share([*WIDE, *((-x, z) for x, z in reversed(WIDE))])


def picture(file, turn=0.0, size=SHEET, at=(0, 0, 0), pixels=(64, 64)):
    """An empty with the picture, its ground line at the height 0, as Add > Image > Reference makes it and G moves it."""
    image = bpy.data.images.new(file, *pixels)
    obj = bpy.data.objects.new(file[:-4], None)
    obj.empty_display_type, obj.empty_display_size, obj.data = "IMAGE", size, image
    obj.empty_image_offset = (-0.5, -0.5)
    obj.rotation_euler = (math.radians(90), 0, math.radians(turn))
    obj.location = (at[0], at[1], at[2] + (0.5 - GROUND) * size)
    obj.hide_select = True
    bpy.context.scene.collection.objects.link(obj)
    return obj


def vase(rows=WIDE, name="Vase", deep=1.0):
    """Four sides, with its corners at the front, the back, the left and the right."""
    bm = bmesh.new()
    rings = [[bm.verts.new((x * wide, y * wide * deep, z)) for x, y in ((1, 0), (0, 1), (-1, 0), (0, -1))] for wide, z in rows]
    for low, high in zip(rings, rings[1:]):
        for one in range(4):
            bm.faces.new((low[one], low[(one + 1) % 4], high[(one + 1) % 4], high[one]))
    bm.faces.new(rings[0][::-1])
    bm.faces.new(rings[-1])
    return scenes._placed(bm, name, (0, 0, 0))


class ReferenceRuleTests(unittest.TestCase):
    def setUp(self):
        scenes.reset()
        self.front = picture(FRONT, at=(0, 1, 0))
        self.side = picture(SIDE, 90, at=(-1, 0, 0))
        self.vase = vase()

    def check(self, rule, detail="", place=None, **options):
        bpy.context.view_layer.update()
        [result] = checker.run_checks(bpy.context, {"checks": [{"rule": rule, "label": "", "hint": "Do this.", **options}]})
        self.assertEqual((result["ok"], result["detail"]), (not detail, detail))
        self.assertEqual(result["has_place"], bool(detail) if place is None else place)

    def edit(self, obj):
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.mode_set(mode="EDIT")

    # reference_pictures

    def pictures(self, detail="", place=None, **more):
        self.check("reference_pictures", detail, place, **FILES, **more)

    def test_two_pictures_at_right_angles(self):
        self.pictures()
        self.edit(self.vase)
        self.pictures()

    def test_a_second_download_and_a_second_image_count(self):
        self.front.data.name = "vase-front.png.001"
        self.side.data.filepath = "//pictures/vase-side (1).png"
        self.side.data.name = "Image"
        self.pictures()

    def test_a_missing_picture(self):
        bpy.data.objects.remove(self.side)
        self.pictures(f"No reference picture {SIDE} in this scene", place=False)

    def test_a_picture_added_in_the_first_view(self):
        self.front.rotation_euler = (1.1, 0, 0.8)
        self.pictures(f'"vase-front" with {FRONT} does not stand straight in the view of Numpad 1')

    def test_both_pictures_in_one_view(self):
        self.side.rotation_euler.z = 0
        self.pictures(f'"vase-side" with {SIDE} does not stand straight in the view of Numpad 3')

    def test_a_picture_from_behind(self):
        self.side.rotation_euler.z = math.radians(-90)
        self.pictures(f'"vase-side" with {SIDE} is seen from its back in the view of Numpad 3')

    def test_a_picture_on_a_mesh(self):
        bpy.data.objects.remove(self.front)
        plane = scenes.make_box((1, 0.01, 1), name="Plane")
        material = bpy.data.materials.new("Picture")
        material.node_tree.nodes.new("ShaderNodeTexImage").image = bpy.data.images[FRONT]
        plane.data.materials.append(material)
        self.pictures(f'"Plane" is a mesh with the picture {FRONT} on it, so it would be in your renders')

    def test_an_empty_without_a_picture_and_a_spare_one(self):
        empty = bpy.data.objects.new("Empty", None)
        empty.empty_display_type = "IMAGE"
        bpy.context.scene.collection.objects.link(empty)
        picture(FRONT).rotation_euler = (0, 0, 0)
        self.pictures()

    def test_a_picture_that_is_not_behind_the_model(self):
        self.pictures(behind="Vase")
        self.front.location.y = 0
        self.pictures('"vase-front" is not behind "Vase" in the view of Numpad 1. In the tab Object, give it a larger Location Y', behind="Vase")
        self.front.empty_image_depth = "BACK"
        self.side.location.x = 1
        self.pictures('"vase-side" is not behind "Vase" in the view of Numpad 3. In the tab Object, give it a smaller Location X', behind="Vase")
        # A model that is not there is for its own check.
        self.pictures(behind="Shield")

    # reference_lined_up

    def lined_up(self, detail="", place=None, **more):
        self.check("reference_lined_up", detail, place, **{**FILES, "ground": GROUND, "top": GROUND + 1 / SHEET, "high": 1, **more})

    def test_pictures_that_match(self):
        self.lined_up()

    def test_size_by_scale_and_by_offset(self):
        self.front.empty_display_size, self.front.scale = 1, (2, 2, 2)
        self.side.empty_image_offset[1], self.side.location.z = -GROUND, 0
        self.lined_up()

    def test_another_shape_of_paper(self):
        # A sheet of 128 by 64: the size is its longer side, so the drawing is as high as on a square of half of that.
        self.front.data.scale(128, 64)
        self.front.empty_display_size = 2 * SHEET
        self.lined_up()

    def test_the_size_that_a_new_picture_has(self):
        for obj in (self.front, self.side):
            obj.empty_display_size = 5
        self.lined_up('What is drawn on "vase-front" is 2.50 m high, needs 1 m')

    def test_one_picture_is_larger(self):
        self.side.empty_display_size *= 1.03
        self.lined_up('"vase-side" is larger than "vase-front": the same drawing is 3 cm higher on it')

    def test_one_picture_is_higher(self):
        self.side.location.z += 0.05
        self.lined_up('The ground line of "vase-side" is 5 cm higher than that of "vase-front"')
        self.side.location.z -= 0.09
        self.lined_up('The ground line of "vase-side" is 4 cm lower than that of "vase-front"')

    def test_a_middle_line_beside_the_middle(self):
        self.front.location.x = -0.03
        self.lined_up('The middle line of "vase-front" is 3 cm to the left of the middle of the grid')

    def test_a_stretched_picture(self):
        self.front.scale.x = 1.2
        self.lined_up('"vase-front" is stretched: it was scaled along one axis only')

    def test_a_hair_off_is_right(self):
        self.side.location.z += 0.008
        self.front.location.x = 0.008
        self.lined_up()

    # reference_locked

    def locked(self, detail="", place=None):
        self.check("reference_locked", detail, place, **FILES)

    def test_locked_pictures(self):
        self.locked()

    def test_a_picture_that_a_click_takes(self):
        self.front.hide_select = False
        self.locked('A click still selects "vase-front"')

    def test_locked_by_their_collection(self):
        inner, outer = bpy.data.collections.new("Pictures"), bpy.data.collections.new("Outer")
        bpy.context.scene.collection.children.link(outer)
        outer.children.link(inner)
        for obj in (self.front, self.side):
            obj.hide_select = False
            bpy.context.scene.collection.objects.unlink(obj)
            inner.objects.link(obj)
        self.locked('A click still selects "vase-front" and "vase-side"')
        outer.hide_select = True
        self.locked()

    def test_hidden_pictures(self):
        for obj in (self.front, self.side):
            obj.hide_select = False
            obj.hide_set(True)
        self.locked()

    # outline_fits

    def fits(self, detail="", place=None, view="front", within=0.03, **more):
        self.check("outline_fits", detail, place, name="Vase", picture=FILES[view], view=view, outline=OUTLINE, within=within, **more)

    def test_a_model_on_its_outline(self):
        for view in FILES:
            self.fits(view=view)
        self.edit(self.vase)
        self.fits()

    def test_finer_rows_and_a_modifier(self):
        bpy.data.objects.remove(self.vase)
        self.vase = vase([(0.2, 0), (0.25, 0.25), (0.3, 0.5), (0.2, 0.75), (0.1, 1)])
        self.vase.modifiers.new("Weld", "WELD")
        self.fits()

    def test_a_dense_model_is_fast(self):
        """Each edge was held against each of 80 rows and 80 columns."""
        bm = bmesh.new()
        bm.from_mesh(self.vase.data)
        bmesh.ops.subdivide_edges(bm, edges=bm.edges, cuts=120, use_grid_fill=True)
        bm.to_mesh(self.vase.data)
        bm.free()
        bpy.context.view_layer.update()
        start = time.perf_counter()
        for view in FILES:
            self.fits(view=view)
        self.assertLess(time.perf_counter() - start, 2.5)

    def test_half_a_model_with_a_mirror(self):
        bm = bmesh.new()
        bm.from_mesh(self.vase.data)
        cut = bmesh.ops.bisect_plane(bm, geom=[*bm.verts, *bm.edges, *bm.faces], plane_co=(0, 0, 0), plane_no=(1, 0, 0), clear_inner=True)
        self.assertTrue(cut["geom_cut"])
        bm.to_mesh(self.vase.data)
        bm.free()
        self.fits("From the front, the model is 29 cm inside the drawn line 47 cm above its lower end, in the middle")
        self.vase.modifiers.new("Mirror", "MIRROR")
        self.fits()

    def test_too_wide_in_the_middle(self):
        bpy.data.objects.remove(self.vase)
        self.vase = vase([(0.2, 0), (0.4, 0.5), (0.1, 1)])
        self.fits("From the front, the model is 10 cm outside the drawn line 49 cm above its lower end, on the left")

    def test_too_thin_in_the_middle(self):
        bpy.data.objects.remove(self.vase)
        self.vase = vase([(0.2, 0), (0.15, 0.5), (0.1, 1)])
        self.fits("From the front, the model is 14 cm inside the drawn line 48 cm above its lower end, on the left")

    def test_too_low(self):
        bpy.data.objects.remove(self.vase)
        self.vase = vase([(0.2, 0), (0.3, 0.5), (0.18, 0.8)])
        self.fits("From the front, the model is 19 cm inside the drawn line 100 cm above its lower end, in the middle")

    def test_right_from_the_front_and_flat_from_the_side(self):
        bpy.data.objects.remove(self.vase)
        self.vase = vase(deep=0.2)
        self.fits()
        self.fits("From the side, the model is 23 cm inside the drawn line 48 cm above its lower end, in the middle", view="side")

    def test_a_model_beside_its_picture(self):
        self.vase.location.x = 0.2
        self.fits("From the front, the model is 20 cm outside the drawn line 49 cm above its lower end, on the right")

    def test_a_model_far_below_its_picture(self):
        self.vase.location.z = -2
        self.fits("From the front, the model is 200 cm outside the drawn line 200 cm below its lower end, in the middle")

    def test_the_middle_comes_forward(self):
        self.fits(view="side", bulge=0.05)
        bpy.data.objects.remove(self.vase)
        # The same outline from both sides, and as thick at its left and right rim as in the middle.
        bm = bmesh.new()
        rings = [[bm.verts.new((x * wide, y * wide, z)) for x, y in ((1, 1), (-1, 1), (-1, -1), (1, -1))] for wide, z in WIDE]
        for low, high in zip(rings, rings[1:]):
            for one in range(4):
                bm.faces.new((low[one], low[(one + 1) % 4], high[(one + 1) % 4], high[one]))
        self.vase = scenes._placed(bm, "Vase", (0, 0, 0))
        self.fits(view="side")
        self.fits("The outline fits, but the front is flat. Only the middle comes forward, and the left and the right rim lie as far back as the thin line of the drawing", view="side", bulge=0.05)

    def test_the_picture_is_not_there(self):
        bpy.data.objects.remove(self.front)
        self.fits(f"No reference picture {FRONT} in this scene", place=False)

    def test_the_place_is_the_wrong_corner(self):
        bm = bmesh.new()
        bm.from_mesh(self.vase.data)
        [wrong] = [vert for vert in bm.verts if vert.co.x > 0.25]
        wrong.co.x += 0.1
        number = wrong.index
        bm.to_mesh(self.vase.data)
        bm.free()
        bpy.context.view_layer.update()
        check = {"rule": "outline_fits", "label": "", "name": "Vase", "picture": FRONT, "view": "front", "outline": OUTLINE, "within": 0.03}
        _ok, _detail, place = checker.check_now(bpy.context, check)
        self.assertEqual((place.kind, place.parts), ("VERT", (number,)))

    def test_the_place_is_every_point_that_lies_there_in_this_view(self):
        """A flat board with a middle column: from the side, its left, middle and right points are one."""
        bpy.data.objects.remove(self.vase)
        bm = bmesh.new()
        columns = [[bm.verts.new((x, y, z)) for y, z in ((-0.05, 0), (0.05, 0), (0.05, 0.5), (0.05, 1), (-0.05, 1), (-0.05, 0.5))] for x in (-0.3, 0, 0.3)]
        for left, right in zip(columns, columns[1:]):
            for one in range(6):
                bm.faces.new((left[one], left[(one + 1) % 6], right[(one + 1) % 6], right[one]))
        self.vase = scenes._placed(bm, "Vase", (0, 0, 0))
        bpy.context.view_layer.update()
        check = {"rule": "outline_fits", "label": "", "name": "Vase", "picture": SIDE, "view": "side", "outline": OUTLINE, "within": 0.03}
        _ok, _detail, place = checker.check_now(bpy.context, check)
        for number in place.parts:
            here = self.vase.data.vertices[number].co.yz
            self.assertEqual(sum((self.vase.data.vertices[one].co.yz - here).length < 1e-4 for one in place.parts), 3)


if __name__ == "__main__":
    unittest.main()
