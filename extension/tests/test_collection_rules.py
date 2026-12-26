"""Tests of the rules about collections: objects_named, collection_exists, collection_holds,
collections_apart, all_shown and no_parents."""

import unittest

import bpy

import scenes
from blearn import checker, rules

OK = (True, "")
COLOURS = ("Red", "Blue", "Yellow")
KINDS = ("Crate", "Barrel")
GOODS = [f"{colour} {kind}" for colour in COLOURS for kind in KINDS]
EXACTLY = "The name must be the same letter for letter, with the same capital letters and spaces"

CHECKS = [
    {"rule": "objects_named", "label": "All six", "wanted": GOODS, "hint": "Load a fresh starter."},
    *(
        {"rule": "collection_exists", "label": f"{colour} exists", "collection": colour, "hint": "Name it."}
        for colour in COLOURS
    ),
    *(
        {
            "rule": "collection_holds",
            "label": f"{colour} holds",
            "collection": colour,
            "names": [f"{colour} {kind}" for kind in KINDS],
            "hint": "Move it.",
        }
        for colour in COLOURS
    ),
    {"rule": "collections_apart", "label": "Apart", "collections": list(COLOURS), "hint": "Drag it out."},
    {"rule": "all_shown", "label": "Shown", "collections": list(COLOURS), "hint": "Click the eye."},
    {"rule": "no_parents", "label": "No children", "names": GOODS, "hint": "Clear the parent."},
]


def new_collection(name, parent=None):
    """A collection in the scene, under the Scene Collection or under `parent`."""
    collection = bpy.data.collections.new(name)
    (parent or bpy.context.scene.collection).children.link(collection)
    return collection


def move(obj, collection):
    """What M does: the object is in this collection and in no other."""
    for other in obj.users_collection:
        other.objects.unlink(obj)
    collection.objects.link(obj)


def layer(name):
    """The line of a collection in the Outliner, which has its tick box and its eye."""

    def find(line):
        if line.collection.name == name:
            return line
        return next((found for child in line.children if (found := find(child))), None)

    return find(bpy.context.view_layer.layer_collection)


class CollectionRuleTests(unittest.TestCase):
    """The six objects of lesson 1-04 in the collection of a new file, with its camera and light."""

    def setUp(self):
        self.unsorted()

    def unsorted(self):
        scenes.reset()
        self.first = new_collection("Collection")
        self.first.objects.link(bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera")))
        self.first.objects.link(bpy.data.objects.new("Light", bpy.data.lights.new("Light", "POINT")))
        for name in GOODS:
            mesh = bpy.data.meshes.new(name)
            mesh.from_pydata([(0, 0, 0), (1, 0, 0), (0, 1, 0)], [], [(0, 1, 2)])
            self.first.objects.link(bpy.data.objects.new(name, mesh))
        bpy.context.view_layer.update()

    def sort(self, inside=None, leave=()):
        """The exercise done: one collection for each colour, maybe inside another. Objects in `leave` stay."""
        self.unsorted()
        for colour in COLOURS:
            collection = new_collection(colour, inside and bpy.data.collections[inside])
            for kind in KINDS:
                if f"{colour} {kind}" not in leave:
                    move(self.get(f"{colour} {kind}"), collection)
        bpy.context.view_layer.update()

    def get(self, name):
        return bpy.context.scene.objects[name]

    def run_checks(self):
        return checker.run_checks(bpy.context, {"checks": CHECKS})

    def failed(self):
        """The label and the message of every check that fails."""
        bpy.context.view_layer.update()
        return {result["label"]: result["detail"] for result in self.run_checks() if not result["ok"]}

    def holds(self, colour="Red"):
        return rules.collection_holds(bpy.context, colour, [f"{colour} {kind}" for kind in KINDS])

    # What passes.

    def test_sorted_under_the_scene_collection_passes(self):
        self.sort()
        self.assertEqual(self.failed(), {})
        self.assertEqual([result["hint"] for result in self.run_checks()], [""] * len(CHECKS))

    def test_sorted_inside_the_first_collection_passes(self):
        self.sort(inside="Collection")
        self.assertEqual(self.failed(), {})

    def test_made_in_another_order_passes(self):
        self.unsorted()
        for colour in reversed(COLOURS):
            collection = new_collection(colour)
            for kind in reversed(KINDS):
                move(self.get(f"{colour} {kind}"), collection)
        self.assertEqual(self.failed(), {})

    def test_empty_collections_left_over_pass(self):
        self.sort()
        new_collection("Collection 5")
        new_collection("Crates", bpy.data.collections["Collection"])
        self.assertEqual(self.failed(), {})

    def test_first_collection_deleted_passes(self):
        self.sort()
        for name in ("Camera", "Light"):
            move(bpy.data.objects[name], bpy.context.scene.collection)
        bpy.data.collections.remove(self.first)
        self.assertEqual(self.failed(), {})

    def test_camera_and_light_anywhere_else_pass(self):
        self.sort()
        move(bpy.data.objects["Camera"], new_collection("Film"))
        bpy.data.objects.remove(bpy.data.objects["Light"])
        self.assertEqual(self.failed(), {})

    def test_objects_moved_turned_and_selected_pass(self):
        self.sort()
        crate = self.get("Red Crate")
        crate.location, crate.rotation_euler, crate.scale = (4, -2, 1), (0.3, 0.2, 1), (2, 2, 2)
        crate.select_set(True)
        self.assertEqual(self.failed(), {})

    def test_a_collection_outside_the_scene_is_not_looked_at(self):
        """Ctrl + G puts the selected objects in a collection that no scene has, so the Outliner does not list it."""
        self.sort()
        bpy.data.collections.new("Boxes").objects.link(self.get("Red Crate"))
        self.assertEqual(self.failed(), {})

    def test_hidden_things_that_are_not_asked_for_pass(self):
        self.sort()
        layer("Collection").exclude = True
        self.assertEqual(self.failed(), {})

    # What fails.

    def test_unsorted_scene(self):
        missing = {colour: f'No collection named "{colour}" in this scene' for colour in COLOURS}
        self.assertEqual(
            self.failed(),
            {
                **{f"{colour} exists": text for colour, text in missing.items()},
                **{f"{colour} holds": text for colour, text in missing.items()},
                "Apart": missing["Red"],
                "Shown": missing["Red"],
            },
        )

    def test_a_check_on_a_missing_collection_gets_no_hint(self):
        hints = {result["label"]: result["hint"] for result in self.run_checks()}
        self.assertEqual(hints["Red exists"], "Name it.")
        self.assertEqual([hints[label] for label in ("Red holds", "Apart", "Shown")], [""] * 3)

    def test_sorted_by_kind_as_the_steps_do(self):
        for kind in KINDS:
            collection = new_collection(f"{kind}s")
            for colour in COLOURS:
                move(self.get(f"{colour} {kind}"), collection)
        self.assertEqual(len(self.failed()), 8)
        bpy.data.collections["Crates"].name = "Red"
        self.assertEqual(
            self.holds(),
            (
                False,
                '"Red Barrel" is not in "Red". It is in "Barrels". '
                '"Blue Crate" is in "Red" and does not belong there, and 1 more',
            ),
        )

    def test_default_name_left(self):
        self.sort()
        bpy.data.collections["Red"].name = "Collection 2"
        text = 'No collection named "Red" in this scene'
        self.assertEqual(self.failed(), {"Red exists": text, "Red holds": text, "Apart": text, "Shown": text})

    def test_name_in_small_letters_or_with_a_space(self):
        for wrong in ("red", "RED", "Red ", " red"):
            with self.subTest(wrong):
                self.sort()
                bpy.data.collections["Red"].name = wrong
                self.assertEqual(
                    rules.collection_exists(bpy.context, "Red"),
                    (False, f'No collection named "Red" in this scene. There is one named "{wrong}". {EXACTLY}'),
                )
                bpy.data.collections[wrong].name = "Red"
                self.assertEqual(self.failed(), {})

    def test_name_with_a_number_behind_it(self):
        self.sort()
        bpy.data.collections["Red"].name = "Red.001"
        self.assertEqual(
            rules.collection_exists(bpy.context, "Red"),
            (False, 'No collection named "Red" in this scene. There is one named "Red.001"'),
        )

    def test_collection_that_is_not_in_the_scene(self):
        """Ctrl + G, with the name typed in its box."""
        self.sort(leave=("Red Crate", "Red Barrel"))
        bpy.data.collections.remove(bpy.data.collections["Red"])
        made = bpy.data.collections.new("Red")
        for kind in KINDS:
            made.objects.link(self.get(f"Red {kind}"))
        text = 'A collection named "Red" is in this file, but not in this scene, so the Outliner does not list it'
        self.assertEqual(self.failed(), {"Red exists": text, "Red holds": text, "Apart": text, "Shown": text})

    def test_object_named_like_the_collection(self):
        self.sort()
        bpy.data.collections["Red"].name = "Collection 2"
        self.get("Red Crate").name = "Red"
        self.assertEqual(
            rules.collection_exists(bpy.context, "Red"),
            (False, 'No collection named "Red" in this scene. An object has that name, but no collection has'),
        )

    def test_object_left_outside(self):
        self.sort(leave=("Yellow Barrel",))
        self.assertEqual(self.failed(), {"Yellow holds": '"Yellow Barrel" is not in "Yellow". It is in "Collection"'})
        move(self.get("Yellow Barrel"), bpy.data.collections["Yellow"])
        self.assertEqual(self.failed(), {})

    def test_object_left_directly_in_the_scene_collection(self):
        self.sort()
        move(self.get("Blue Crate"), bpy.context.scene.collection)
        self.assertEqual(self.failed(), {"Blue holds": '"Blue Crate" is not in "Blue". It is in "Scene Collection"'})

    def test_object_in_the_wrong_collection(self):
        self.sort()
        move(self.get("Blue Crate"), bpy.data.collections["Red"])
        self.assertEqual(
            self.failed(),
            {
                "Red holds": '"Blue Crate" is in "Red" and does not belong there',
                "Blue holds": '"Blue Crate" is not in "Blue". It is in "Red"',
            },
        )

    def test_camera_in_a_collection(self):
        self.sort()
        move(bpy.data.objects["Camera"], bpy.data.collections["Red"])
        self.assertEqual(self.failed(), {"Red holds": '"Camera" is in "Red" and does not belong there'})

    def test_object_linked_into_two_collections(self):
        """Ctrl and a drag in the Outliner, or Shift + M."""
        self.sort()
        self.first.objects.link(self.get("Red Crate"))
        also = '"Red Crate" is in "Red" and also in "Collection". An object belongs in one collection only'
        self.assertEqual(self.failed(), {"Red holds": also})
        bpy.data.collections["Blue"].objects.link(self.get("Red Crate"))
        self.assertEqual(
            self.failed(),
            {
                "Red holds": '"Red Crate" is in "Red" and also in "Collection" and "Blue". '
                "An object belongs in one collection only",
                "Blue holds": '"Red Crate" is in "Blue" and does not belong there',
            },
        )
        move(self.get("Red Crate"), bpy.data.collections["Red"])
        self.assertEqual(self.failed(), {})

    def test_object_in_a_collection_inside_the_right_one(self):
        self.sort()
        move(self.get("Red Crate"), new_collection("Red 1", bpy.data.collections["Red"]))
        self.assertEqual(self.failed(), {"Red holds": '"Red Crate" is not in "Red". It is in "Red 1"'})

    def test_object_deleted(self):
        self.sort()
        bpy.data.objects.remove(self.get("Red Crate"))
        text = 'No object named "Red Crate" in this scene'
        self.assertEqual(self.failed(), {"All six": text, "Red holds": text, "No children": text})
        hints = {result["label"]: result["hint"] for result in self.run_checks() if not result["ok"]}
        self.assertEqual(hints, {"All six": "Load a fresh starter.", "Red holds": "", "No children": ""})

    def test_objects_renamed(self):
        self.sort()
        self.get("Red Crate").name = "red crate"
        self.assertEqual(
            rules.objects_named(bpy.context, GOODS),
            (False, f'No object named "Red Crate" in this scene. There is one named "red crate". {EXACTLY}'),
        )
        self.get("Blue Barrel").name = "Cask"
        self.get("Yellow Barrel").name = "Tub"
        self.assertEqual(
            rules.objects_named(bpy.context, GOODS),
            (
                False,
                f'No object named "Red Crate" in this scene. There is one named "red crate". {EXACTLY}. '
                'Also missing: "Blue Barrel" and "Yellow Barrel"',
            ),
        )

    def test_collection_inside_another(self):
        self.sort()
        blue, red = bpy.data.collections["Blue"], bpy.data.collections["Red"]
        bpy.context.scene.collection.children.unlink(blue)
        red.children.link(blue)
        self.assertEqual(self.failed(), {"Apart": '"Blue" is inside "Red"'})
        yellow = bpy.data.collections["Yellow"]
        bpy.context.scene.collection.children.unlink(yellow)
        new_collection("Between", blue).children.link(yellow)
        self.assertEqual(self.failed(), {"Apart": '"Blue" is inside "Red". "Yellow" is inside "Blue"'})

    def test_collection_without_its_tick(self):
        self.sort()
        layer("Red").exclude = True
        self.assertEqual(self.failed(), {"Shown": '"Red" has no tick in its box, so Blender leaves out everything in it'})
        layer("Red").exclude = False
        self.assertEqual(self.failed(), {})

    def test_collection_hidden_with_the_eye(self):
        self.sort()
        layer("Blue").hide_viewport = True
        self.assertEqual(self.failed(), {"Shown": '"Blue" is hidden: the eye on its line is closed'})
        layer("Blue").hide_viewport = False
        self.assertEqual(self.failed(), {})

    def test_collection_switched_off_in_all_viewports(self):
        self.sort()
        bpy.data.collections["Yellow"].hide_viewport = True
        self.assertEqual(self.failed(), {"Shown": '"Yellow" is switched off in all viewports'})

    def test_collection_inside_one_that_is_hidden(self):
        self.sort(inside="Collection")
        layer("Collection").hide_viewport = True
        self.assertEqual(
            self.failed(),
            {"Shown": '"Red" is inside "Collection", and "Collection" is hidden: the eye on its line is closed'},
        )
        layer("Collection").hide_viewport = False
        # Taking the tick off a collection takes it off the ones inside it too. Each has its own box.
        layer("Collection").exclude = True
        self.assertEqual(self.failed(), {"Shown": '"Red" has no tick in its box, so Blender leaves out everything in it'})
        for colour in COLOURS:
            layer(colour).exclude = False
        self.assertTrue(layer("Collection").exclude)
        self.assertEqual(self.failed(), {})
        self.assertTrue(self.get("Red Crate").visible_get())

    def test_the_objects_by_name(self):
        """The names of objects in place of collections: it says what hides the first of them."""
        self.sort(inside="Collection")

        def shown():
            return rules.all_shown(bpy.context, names=GOODS)

        self.assertEqual(shown(), OK)
        self.get("Blue Crate").hide_set(True)
        self.assertEqual(shown(), (False, '"Blue Crate" is hidden: the eye on its line is closed'))
        self.get("Blue Crate").hide_set(False)
        self.get("Blue Crate").hide_viewport = True
        self.assertEqual(shown(), (False, '"Blue Crate" is hidden: the screen on its line, Disable in Viewports, is off'))
        self.get("Blue Crate").hide_viewport = False
        layer("Yellow").exclude = True
        tick = '"Yellow" has no tick in its box, so Blender leaves out everything in it'
        self.assertEqual(shown(), (False, f'"Yellow Crate" is hidden. {tick}'))
        layer("Yellow").exclude = False
        layer("Collection").hide_viewport = True
        eye = '"Red" is inside "Collection", and "Collection" is hidden: the eye on its line is closed'
        self.assertEqual(shown(), (False, f'"Red Crate" is hidden. {eye}'))

    def test_the_hint_for_a_missing_collection_that_no_other_check_names(self):
        check = next(check for check in CHECKS if check["rule"] == "collection_holds")
        results = checker.run_checks(bpy.context, {"checks": [check]})
        self.assertEqual([result["hint"] for result in results], ["Move it."])

    def test_disabled_in_viewports(self):
        self.sort()
        self.get("Red Barrel").hide_viewport = True
        self.assertEqual(
            self.failed(), {"Shown": '"Red Barrel" is hidden: the screen on its line, Disable in Viewports, is off'}
        )

    def test_object_hidden_on_its_own(self):
        self.sort()
        self.get("Red Barrel").hide_set(True)
        self.assertEqual(self.failed(), {"Shown": '"Red Barrel" is hidden: the eye on its line is closed'})
        self.get("Red Barrel").hide_set(False)
        self.assertEqual(self.failed(), {})

    def test_object_parented_and_left_in_its_collection(self):
        self.sort(leave=("Red Barrel",))
        self.get("Red Barrel").parent = self.get("Red Crate")
        self.assertEqual(
            self.failed(),
            {
                "Red holds": '"Red Barrel" is not in "Red". It is in "Collection"',
                "No children": '"Red Barrel" is a child of "Red Crate": its line in the Outliner is under that object',
            },
        )

    def test_object_parented_inside_the_right_collection(self):
        self.sort()
        self.get("Red Barrel").parent = self.get("Red Crate")
        self.get("Blue Barrel").parent = self.get("Blue Crate")
        self.assertEqual(
            self.failed(),
            {
                "No children": '"Red Barrel" is a child of "Red Crate": its line in the Outliner is under that object. '
                '"Blue Barrel" is a child of "Blue Crate": its line in the Outliner is under that object'
            },
        )
        self.get("Red Barrel").parent = None
        self.get("Blue Barrel").parent = None
        self.assertEqual(self.failed(), {})

    def test_rules_are_registered(self):
        for name in (
            "objects_named",
            "collection_exists",
            "collection_holds",
            "collections_apart",
            "all_shown",
            "no_parents",
        ):
            self.assertIs(rules.RULES[name], getattr(rules, name))
