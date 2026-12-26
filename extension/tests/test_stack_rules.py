"""Tests of the rules for a pile of several named objects: the project of level 1."""

import unittest
from math import radians

import bpy
from mathutils import Matrix

import scenes
from blearn import checker, rules

OK = (True, "")
CRATES, BARRELS = ["Big", "Small"], ["Barrel 1", "Barrel 2", "Barrel 3"]
NAMES = [*CRATES, *BARRELS]


class StackRuleTests(unittest.TestCase):
    """Two crates and three barrels on the grid, in the collections Crates and Barrels."""

    def setUp(self):
        scenes.reset()
        self.big = scenes.make_box((1.5, 1.5, 1.5), "Big", (0, 0, 0.75))
        self.small = scenes.make_box((0.5, 0.5, 0.5), "Small", (3, 0, 0.25))
        for number, name in enumerate(BARRELS):
            scenes.make_cylinder(name=name, location=(number * 2, 3, 0.5))
        for title, names in (("Crates", CRATES), ("Barrels", BARRELS)):
            self.sort(title, *names)

    def get(self, name):
        return bpy.data.objects[name]

    def sort(self, title, *names, parent=None):
        """Move objects to a collection, which is made when it is not there."""
        home = bpy.data.collections.get(title)
        if home is None:
            home = bpy.data.collections.new(title)
            (parent or bpy.context.scene.collection).children.link(home)
        for name in names:
            for old in self.get(name).users_collection:
                old.objects.unlink(self.get(name))
            home.objects.link(self.get(name))
        bpy.context.view_layer.update()
        return home

    def named(self, *wanted):
        return rules.objects_named(bpy.context, wanted=list(wanted or NAMES))

    def each(self, check, names=NAMES, **arguments):
        return rules.each(bpy.context, names=list(names), check=check, **arguments)

    def grid(self, name="Big"):
        return rules.stands_on_grid(bpy.context, name)

    def sorted(self, names=CRATES, into="Crates"):
        return rules.collection_holds(bpy.context, collection=into, names=list(names))

    def shown(self):
        return rules.all_shown(bpy.context, NAMES)

    def own(self, names=NAMES):
        return rules.own_meshes(bpy.context, list(names))

    def test_a_modifier_adds_more(self):
        names = [*CRATES, *BARRELS]
        self.assertEqual(rules.nothing_else(bpy.context, names, plain=True), (True, ""))
        self.small.modifiers.new("Array", "ARRAY")
        self.assertEqual(rules.nothing_else(bpy.context, names), (True, ""))
        ok, detail = rules.nothing_else(bpy.context, names, plain=True)
        self.assertFalse(ok)
        self.assertIn('"Small" has a modifier, Array', detail)
        self.small.modifiers["Array"].show_viewport = False
        self.assertFalse(rules.nothing_else(bpy.context, names, plain=True)[0], "the final picture has it still")
        self.small.modifiers["Array"].show_render = False
        self.assertEqual(rules.nothing_else(bpy.context, names, plain=True), (True, ""))

    def test_a_modifier_for_the_shading_adds_nothing(self):
        self.small.modifiers.new("Normals", "WEIGHTED_NORMAL")
        self.assertEqual(rules.nothing_else(bpy.context, [*CRATES, *BARRELS], plain=True), (True, ""))
        self.small.modifiers.new("Array", "ARRAY")
        self.assertIn("a modifier, Array,", rules.nothing_else(bpy.context, [*CRATES, *BARRELS], plain=True)[1])

    def test_hidden_object_exists_but_is_not_shown(self):
        self.small.hide_set(True)
        self.assertEqual(rules.object_exists(bpy.context, "Small"), (True, ""))
        self.assertEqual(
            rules.object_exists(bpy.context, "Small", shown=True),
            (False, '"Small" is there, but it is hidden. In Object Mode, press Alt + H with the mouse over the model'),
        )

    def test_all_ok(self):
        found = [self.named(), self.each("scale_applied"), self.own(), self.grid(), self.sorted(), self.shown()]
        self.assertEqual(found, [OK] * 6)
        self.assertEqual(self.sorted(BARRELS, "Barrels"), OK)

    def test_rules_are_in_the_table(self):
        for name in ("objects_named", "each", "own_meshes", "stands_on_grid"):
            self.assertIs(rules.RULES[name], getattr(rules, name))

    def test_missing_names(self):
        self.big.name = "big"
        exactly = "The name must be the same letter for letter, with the same capital letters and spaces"
        text = f'No object named "Big" in this scene. There is one named "big". {exactly}'
        self.assertEqual(self.named(), (False, text))
        self.small.name = "Cube"
        self.get("Barrel 3").name = "Cylinder"
        self.assertEqual(self.named(), (False, f'{text}. Also missing: "Small" and "Barrel 3"'))

    def test_a_name_on_something_that_is_no_mesh(self):
        bpy.data.objects.remove(self.big)
        scenes.add_object("Big")
        self.assertEqual(self.named(), (False, '"Big" is an empty, not a mesh'))
        for found in (self.own(), self.grid(), self.sorted(), self.shown()):
            self.assertEqual(found, (False, '"Big" is an empty, not a mesh'))

    def test_each_names_the_object_and_stops_after_two(self):
        self.small.scale = (0.5, 0.5, 0.5)
        text = '"Small": Scale is (0.500, 0.500, 0.500). Apply it with Ctrl + A > Scale'
        self.assertEqual(self.each("scale_applied"), (False, text))
        for name in BARRELS:
            self.get(name).scale = (0.5, 0.5, 0.5)
        found = self.each("scale_applied")
        self.assertEqual(found, (False, f"{text}. {text.replace('Small', 'Barrel 1')}. And 2 more"))

    def test_each_passes_the_arguments_on(self):
        size = {"sides": 12, "radius": 0.4, "depth": 1}
        self.assertEqual(self.each("round_shape", BARRELS, **size), OK)
        found = self.each("round_shape", ["Barrel 1", "Big"], **size)
        self.assertEqual(found, (False, '"Big" has 4 sides around it, needs 12'))

    def test_own_meshes(self):
        self.get("Barrel 3").data = self.get("Barrel 1").data
        text = "The two share one mesh, so a change to one changes the other too"
        self.assertEqual(self.own(), (False, f'"Barrel 3" is a linked copy of "Barrel 1". {text}'))
        self.assertEqual(self.own(CRATES), OK)
        # The other one need not be in the list.
        self.assertEqual(self.own(["Big", "Barrel 1"]), (False, f'"Barrel 1" is a linked copy of "Barrel 3". {text}'))

    def test_stands_on_grid(self):
        for height, detail in (
            (0.0, 'The underside of "Big" is 0.75 m below the grid'),
            (1.0, 'The underside of "Big" is 0.25 m above the grid'),
        ):
            self.big.location.z = height
            bpy.context.view_layer.update()
            self.assertEqual(self.grid(), (False, detail))
        self.big.location = (4, -2, 0.755)
        self.big.rotation_euler.z = radians(33)
        bpy.context.view_layer.update()
        self.assertEqual(self.grid(), OK)
        self.big.rotation_euler.x = radians(20)
        bpy.context.view_layer.update()
        self.assertEqual(self.grid(), (False, '"Big" is tilted, so it does not stand flat'))

    def test_stands_on_grid_reads_the_mesh_and_not_the_location(self):
        self.big.data.transform(self.big.matrix_world)
        self.big.matrix_world = Matrix()
        bpy.context.view_layer.update()
        self.assertEqual(self.grid(), OK)

    def test_sorted_wrong(self):
        self.sort("Barrels", "Small")
        self.assertEqual(self.sorted(), (False, '"Small" is not in "Crates". It is in "Barrels"'))
        self.assertEqual(
            self.sorted(BARRELS, "Barrels"), (False, '"Small" is in "Barrels" and does not belong there')
        )
        bpy.data.collections["Crates"].objects.link(self.small)
        self.assertEqual(self.sorted(), (False, '"Small" is in "Crates" and also in "Barrels". An object belongs in one collection only'))

    def test_sorted_without_the_collection(self):
        missing = 'No collection named "Crates" in this scene'
        bpy.data.collections["Crates"].name = "crates"
        self.assertEqual(self.sorted(), (False, f'{missing}. There is one named "crates". The name must be the same letter for letter, with the same capital letters and spaces'))
        bpy.data.collections["crates"].name = "Boxes"
        self.assertEqual(self.sorted(), (False, missing))
        # In the file, but not in the scene, as Ctrl + G makes it.
        bpy.data.collections.new("Crates")
        outside = 'A collection named "Crates" is in this file, but not in this scene, so the Outliner does not list it'
        self.assertEqual(self.sorted(), (False, outside))

    def test_sorted_in_a_collection_that_is_inside_another(self):
        self.sort("Pile")
        scene = bpy.context.scene.collection
        inner = bpy.data.collections["Crates"]
        scene.children.unlink(inner)
        bpy.data.collections["Pile"].children.link(inner)
        self.assertEqual(self.sorted(), OK)

    def test_shown(self):
        self.small.hide_set(True)
        self.assertEqual(self.shown(), (False, '"Small" is hidden: the eye on its line is closed'))
        self.small.hide_set(False)
        bpy.context.view_layer.layer_collection.children["Barrels"].exclude = True
        self.assertEqual(self.shown(), (False, '"Barrel 1" is hidden. "Barrels" has no tick in its box, so Blender leaves out everything in it'))

    def test_hints(self):
        """The hint about names is always shown. One about an object that is missing is not."""
        bpy.data.objects.remove(self.big)
        checks = [
            {"rule": "objects_named", "label": "Names", "wanted": NAMES, "hint": "Name it."},
            {"rule": "each", "label": "Scale", "names": NAMES, "check": "scale_applied", "hint": "Apply it."},
            {"rule": "collection_holds", "label": "Sorted", "names": BARRELS, "collection": "Tins", "hint": "Press M."},
        ]
        results = checker.run_checks(bpy.context, {"checks": checks})
        self.assertEqual([result["hint"] for result in results], ["Name it.", "", "Press M."])
