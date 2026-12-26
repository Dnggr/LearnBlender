"""Tests of the rules of lesson 2-08: array_modifier, array_in_a_row, array_one_piece and array_no_inner_faces."""

import unittest
from math import cos, pi, sin
from pathlib import Path

import bmesh
import bpy

import scenes
from blearn import rules

NAME = "Column"
OK = (True, "")
HEIGHT = 0.5
# Radius and height of each ring of the drum. The first and the last are alike, so drums fit on each other.
RINGS = ((0.2, 0.0), (0.25, 0.06), (0.25, 0.14), (0.2, 0.2), (0.2, HEIGHT))
SIDES = 6

NO_ARRAY = f'"{NAME}" has no Array modifier'
NOTHING_TO_MEASURE = f'"{NAME}" has no Array modifier, so there are no copies to measure'
INNER = f'Faces of "{NAME}" are hidden inside it, where one copy meets the next'


def pieces(found):
    return False, f'"{NAME}" is {found} separate pieces, needs 1'


def along(found):
    return False, f'The copies of "{NAME}" follow each other along {found}, needs Z only'


def gaps(metres):
    return False, f'There are gaps of {metres} between the copies of "{NAME}"'


def overlap(metres):
    return False, f'Each copy of "{NAME}" overlaps the one before it by {metres}'


def make_drum(closed=False, name=NAME):
    """One section of a column: a tube with a collar, open at the top and the bottom unless `closed`."""
    bm = bmesh.new()
    rings = [
        [bm.verts.new((radius * cos(2 * pi * side / SIDES), radius * sin(2 * pi * side / SIDES), z)) for side in range(SIDES)]
        for radius, z in RINGS
    ]
    for low, high in zip(rings, rings[1:]):
        for side in range(SIDES):
            after = (side + 1) % SIDES
            bm.faces.new((low[side], low[after], high[after], high[side]))
    if closed:
        bm.faces.new(reversed(rings[0]))
        bm.faces.new(rings[-1])
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = scenes.add_object(name, mesh)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    return obj


def array_group():
    """Blender's own Array, linked from the file of node groups that it brings along, as Add Modifier does."""
    path = Path(bpy.utils.system_resource("DATAFILES")) / "assets" / "nodes" / "geometry_nodes_essentials.blend"
    with bpy.data.libraries.load(str(path), link=True) as (_source, target):
        target.node_groups = ["Array"]
    return target.node_groups[0]


def set_up(modifier, **settings):
    """Set fields of a node Array by the names its panel shows, with _ for a space."""
    for label, value in settings.items():
        label = label.replace("_", " ")
        socket = next(
            item
            for item in modifier.node_group.interface.items_tree
            if item.item_type == "SOCKET" and item.in_out == "INPUT" and item.name == label
        )
        getattr(modifier.properties.inputs, socket.identifier).value = value
    modifier.id_data.update_tag()
    bpy.context.view_layer.update()
    return modifier


def add_array(obj, **settings):
    """Add Modifier > Generate > Array, then the settings."""
    modifier = obj.modifiers.new("Array", "NODES")
    modifier.node_group = array_group()
    return set_up(modifier, **settings)


def make_column(closed=False, **settings):
    """Four drums on top of each other, joined, unless `settings` say otherwise."""
    obj = make_drum(closed)
    add_array(obj, **{"Count": 4, "Offset": (0, 0, 1), "Merge": True, **settings})
    return obj


def make_legacy_column(**settings):
    obj = make_drum()
    array = obj.modifiers.new("Array", "ARRAY")
    for key, value in {"count": 4, "relative_offset_displace": (0, 0, 1), "use_merge_vertices": True, **settings}.items():
        setattr(array, key, value)
    bpy.context.view_layer.update()
    return obj


def results(count=4):
    return {
        "modifier": rules.array_modifier(bpy.context, NAME, count=count),
        "row": rules.array_in_a_row(bpy.context, NAME),
        "piece": rules.array_one_piece(bpy.context, NAME),
        "inner": rules.array_no_inner_faces(bpy.context, NAME),
    }


def failures(count=4):
    return {rule: detail for rule, (passed, detail) in results(count).items() if not passed}


class ArrayRuleTests(unittest.TestCase):
    def setUp(self):
        scenes.reset()

    def test_in_rules_table(self):
        for name in ("array_modifier", "array_in_a_row", "array_one_piece", "array_no_inner_faces"):
            self.assertIs(rules.RULES[name], getattr(rules, name))

    def test_column_ok(self):
        make_column()
        self.assertEqual(failures(), {})

    def test_missing_object_and_other_kinds(self):
        missing = (False, f'No object named "{NAME}" in this scene')
        self.assertEqual(set(results().values()), {missing})
        scenes.add_object(NAME)  # an empty
        self.assertEqual(set(results().values()), {(False, f'"{NAME}" is an empty, not a mesh')})

    def test_mesh_without_faces(self):
        scenes.add_object(NAME, bpy.data.meshes.new(NAME))
        self.assertEqual(set(results().values()), {(False, f'"{NAME}" has no faces')})

    def test_other_ways_to_set_the_distance(self):
        for settings in (
            {"Offset_Method": "Offset", "Translation": (0, 0, HEIGHT)},
            {"Offset_Method": "Endpoint", "Translation": (0, 0, 3 * HEIGHT)},
            {"Offset": (0, 0, -1)},
            {"Merge_Distance": 0.01},
        ):
            with self.subTest(settings=settings):
                scenes.reset()
                make_column(**settings)
                self.assertEqual(failures(), {})

    def test_legacy_array_ok(self):
        make_legacy_column()
        self.assertEqual(failures(), {})
        scenes.reset()
        make_legacy_column(use_relative_offset=False, use_constant_offset=True, constant_offset_displace=(0, 0, HEIGHT))
        self.assertEqual(failures(), {})

    def test_ok_wherever_it_stands(self):
        for scale in ((1, 1, 1), (3, 0.5, 2), (-1, 1, 1), (0.01, 0.01, 0.01)):
            for turn in (0, 0.6, 2.2):
                with self.subTest(scale=scale, turn=turn):
                    scenes.reset()
                    obj = make_column()
                    obj.location, obj.scale = (3, -2, 1.5), scale
                    obj.rotation_euler = (turn / 2, 0, turn)
                    bpy.context.view_layer.update()
                    self.assertEqual(failures(), {})

    def test_ok_in_edit_mode(self):
        make_column()
        bpy.ops.object.mode_set(mode="EDIT")
        self.assertEqual(failures(), {})
        bpy.ops.object.mode_set(mode="OBJECT")

    def test_rules_change_nothing(self):
        obj = make_column()
        before = ([tuple(vert.co) for vert in obj.data.vertices], len(obj.modifiers), len(bpy.data.meshes))
        results()
        self.assertEqual(([tuple(vert.co) for vert in obj.data.vertices], len(obj.modifiers), len(bpy.data.meshes)), before)

    def test_no_modifier(self):
        make_drum()
        self.assertEqual(failures(), {"modifier": NO_ARRAY, "row": NOTHING_TO_MEASURE})

    def test_another_node_modifier_is_not_an_array(self):
        obj = make_drum()
        group = bpy.data.node_groups.new("Array", "GeometryNodeTree")
        obj.modifiers.new("Array", "NODES").node_group = group
        self.assertEqual(rules.array_modifier(bpy.context, NAME, count=4), (False, NO_ARRAY))
        obj.modifiers.new("Empty", "NODES")
        self.assertEqual(rules.array_modifier(bpy.context, NAME, count=4), (False, NO_ARRAY))

    def test_applied(self):
        obj = make_column()
        bpy.ops.object.modifier_apply(modifier="Array")
        self.assertEqual(len(obj.modifiers), 0)
        self.assertEqual(failures(), {"modifier": NO_ARRAY, "row": NOTHING_TO_MEASURE})

    def test_two_modifiers(self):
        obj = make_column()
        add_array(obj)
        self.assertEqual(
            rules.array_modifier(bpy.context, NAME, count=4),
            (False, f'"{NAME}" has 2 Array modifiers, needs 1. Click the X in the top row of a panel you don\'t need'),
        )
        self.assertEqual(
            rules.array_in_a_row(bpy.context, NAME),
            (False, f'"{NAME}" has 2 Array modifiers, so the copies can\'t be measured'),
        )

    def test_count(self):
        for count in (1, 2, 3, 5):
            with self.subTest(count=count):
                scenes.reset()
                make_column(Count=count)
                self.assertEqual(
                    rules.array_modifier(bpy.context, NAME, count=4),
                    (False, f"Count is {count} in the Array modifier, needs 4"),
                )
                self.assertEqual(rules.array_modifier(bpy.context, NAME, count=count), OK)
        self.assertEqual(
            rules.array_in_a_row(bpy.context, NAME),
            OK,
        )
        scenes.reset()
        make_column(Count=1)
        self.assertEqual(
            rules.array_in_a_row(bpy.context, NAME),
            (False, "The Array modifier makes no copies yet, so there is nothing to measure"),
        )

    def test_switched_off(self):
        obj = make_column()
        obj.modifiers[0].show_viewport = False
        self.assertEqual(
            rules.array_modifier(bpy.context, NAME, count=4),
            (False, "The Array modifier is switched off in the viewport. Click the icon called Realtime in the top row of its panel"),
        )
        obj.modifiers[0].show_viewport = True
        obj.modifiers[0].show_in_editmode = False
        self.assertEqual(
            rules.array_modifier(bpy.context, NAME, count=4),
            (False, "The Array modifier is switched off in Edit Mode. Click the icon called Edit Mode in the top row of its panel"),
        )
        obj.modifiers[0].show_in_editmode = True
        obj.modifiers[0].show_render = False
        obj.modifiers[0].show_on_cage = True
        self.assertEqual(rules.array_modifier(bpy.context, NAME, count=4), OK)

    def test_settings_that_are_not_a_plain_line(self):
        turned = (
            "{} is changed in the Array modifier, so every copy is {}. "
            "In its panel, set the three numbers of Rotation to 0 and those of Scale to 1"
        ).format
        for settings, detail in (
            (
                {"Shape": "Circle"},
                "The first field of the Array panel says Circle, needs Line. "
                "Click that field and choose Line, so the copies stand in a straight line",
            ),
            (
                {"Realize_Instances": False},
                "Realize Instances is off in the Array modifier, so the copies are not mesh. "
                "Tick Realize Instances in its panel",
            ),
            ({"Rotation": (0, 0, 0.3)}, turned("Rotation", "turned")),
            ({"Scale": (1, 1, 0.9)}, turned("Scale", "resized")),
            (
                {"Randomize": True},
                "Randomize is ticked in the Array modifier, so the copies are scattered. Untick Randomize in its panel",
            ),
            (
                {"Merge_Distance": 0.5},
                "The Distance under Merge in the Array panel is 0.5 m. "
                "Set it to 0.001 m, so only the points that touch are joined",
            ),
        ):
            with self.subTest(settings=settings):
                scenes.reset()
                make_column(**settings)
                self.assertEqual(rules.array_modifier(bpy.context, NAME, count=4), (False, detail))

    def test_legacy_settings(self):
        make_legacy_column(fit_type="FIT_LENGTH")
        self.assertEqual(
            rules.array_modifier(bpy.context, NAME, count=4),
            (False, "Fit Type is not Fixed Count in the Array modifier. Choose Fixed Count, so that Count says how many copies there are"),
        )
        scenes.reset()
        make_legacy_column(use_object_offset=True)
        self.assertEqual(
            rules.array_modifier(bpy.context, NAME, count=4),
            (False, "Object Offset is ticked in the Array modifier, so another object moves the copies. Untick it"),
        )
        scenes.reset()
        make_legacy_column(count=3)
        self.assertEqual(rules.array_modifier(bpy.context, NAME, count=4), (False, "Count is 3 in the Array modifier, needs 4"))

    def test_wrong_direction(self):
        for offset, found in (((1, 0, 0), "X"), ((0, 1, 0), "Y"), ((1, 0, 1), "X and Z"), ((0, 0.5, 1), "Y and Z")):
            with self.subTest(offset=offset):
                scenes.reset()
                make_column(Offset=offset)
                self.assertEqual(rules.array_in_a_row(bpy.context, NAME), along(found))
        scenes.reset()
        make_column(Offset=(1, 0, 0))
        self.assertEqual(rules.array_in_a_row(bpy.context, NAME, axis="X"), OK)

    def test_a_second_modifier_is_named(self):
        for kind, name in (("BEVEL", "Round"), ("SUBSURF", "Soft")):
            scenes.reset()
            column = make_column()
            other = column.modifiers.new(name, kind)
            bpy.context.view_layer.update()
            ok, detail = rules.array_in_a_row(bpy.context, NAME)
            self.assertFalse(ok)
            self.assertIn(f'The modifier "{name}" changes the shape of "{NAME}" too', detail)
            other.show_viewport = False
            bpy.context.view_layer.update()
            self.assertEqual(rules.array_in_a_row(bpy.context, NAME), OK)

    def test_copies_in_one_place(self):
        make_column(Offset=(0, 0, 0))
        self.assertEqual(rules.array_in_a_row(bpy.context, NAME), (False, f'All copies of "{NAME}" lie in the same place'))

    def test_gaps_and_overlaps(self):
        for settings, wanted in (
            ({"Offset": (0, 0, 1.5)}, gaps("0.25 m")),
            ({"Offset": (0, 0, 1.01)}, gaps("5 mm")),
            ({"Offset": (0, 0, 0.8)}, overlap("0.10 m")),
            ({"Offset": (0, 0, 0.99)}, overlap("5 mm")),
            ({"Offset_Method": "Offset", "Translation": (0, 0, 1)}, gaps("0.50 m")),
            ({"Offset_Method": "Offset", "Translation": (0, 0, 0.2)}, overlap("0.30 m")),
        ):
            with self.subTest(settings=settings):
                scenes.reset()
                make_column(**settings)
                self.assertEqual(rules.array_in_a_row(bpy.context, NAME), wanted)

    def test_a_distance_too_small_to_see_passes(self):
        make_column(Offset=(0, 0, 1.001))
        self.assertEqual(failures(), {})

    def test_distance_in_metres_on_a_resized_object(self):
        # The drum looks 1 m high, so 1 m seems right. The modifier counts in the mesh, where it is 0.5 m.
        obj = make_column(Offset_Method="Offset", Translation=(0, 0, 1))
        obj.scale = (1, 1, 2)
        bpy.context.view_layer.update()
        self.assertEqual(failures(), {"row": gaps("1.00 m")[1], "piece": pieces(4)[1]})
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        self.assertEqual(failures(), {})

    def test_not_merged(self):
        make_column(Merge=False)
        self.assertEqual(failures(), {"piece": pieces(4)[1]})
        scenes.reset()
        make_legacy_column(use_merge_vertices=False)
        self.assertEqual(failures(), {"piece": pieces(4)[1]})

    def test_merge_can_not_join_copies_that_are_apart(self):
        make_column(Offset=(0, 0, 1.5))
        self.assertEqual(rules.array_one_piece(bpy.context, NAME), pieces(4))

    def test_one_drum_is_one_piece(self):
        make_drum()
        self.assertEqual(rules.array_one_piece(bpy.context, NAME), OK)

    def test_closed_drums_hide_faces(self):
        for merge in (True, False):
            with self.subTest(merge=merge):
                scenes.reset()
                make_column(closed=True, Merge=merge)
                self.assertEqual(rules.array_no_inner_faces(bpy.context, NAME), (False, INNER))
        scenes.reset()
        make_drum(closed=True)
        self.assertEqual(rules.array_no_inner_faces(bpy.context, NAME), OK)

    def test_drums_that_touch_along_an_edge_hide_nothing(self):
        # Side by side, the collars meet at one edge, which then has four faces.
        make_column(Offset=(1, 0, 0))
        self.assertEqual(rules.array_no_inner_faces(bpy.context, NAME), OK)
        scenes.reset()
        make_column(closed=True, Offset=(1, 0, 0))
        self.assertEqual(rules.array_no_inner_faces(bpy.context, NAME), OK)

    def test_closed_drums_apart_hide_nothing(self):
        make_column(closed=True, Offset=(0, 0, 1.5))
        self.assertEqual(rules.array_no_inner_faces(bpy.context, NAME), OK)

    def test_applied_and_arrayed_again(self):
        # Sixteen drums pass these rules. corners_in_place is what stops it in the lesson.
        obj = make_column()
        bpy.ops.object.modifier_apply(modifier="Array")
        add_array(obj, Count=4, Offset=(0, 0, 1), Merge=True)
        self.assertEqual(failures(), {})


if __name__ == "__main__":
    unittest.main()
