"""The Modifiers page of the site must name every modifier that Blender offers for a mesh, with Blender's own words."""

import re
import unittest
from pathlib import Path

import bpy

PAGE = Path(__file__).parents[2] / "web" / "src" / "lib" / "modifierList.ts"
# Ready-made node groups. The menu Add Modifier shows them between the others.
NODE_GROUPS = {"Array", "Curve to Tube", "Scatter on Surface", "Smooth by Angle"}
# A volume can have them, a mesh can't, or they are never in the menu.
LEFT_OUT = {"Volume to Mesh", "Mesh to Volume", "Surface"}


class ModifierPageTest(unittest.TestCase):
    def test_names_are_those_of_blender(self):
        text = PAGE.read_text(encoding="utf-8").split('id: "grease-pencil"')[0]
        named = set(re.findall(r'\b(?:taught|other)\("([^"]+)"', text))
        thing = bpy.data.objects.new("Thing", bpy.data.meshes.new("Thing"))
        offered = set()
        for kind in bpy.types.Modifier.bl_rna.properties["type"].enum_items:
            try:
                thing.modifiers.new("Try", kind.identifier)
            except (TypeError, RuntimeError):
                continue
            if thing.modifiers:
                offered.add("Array (Legacy)" if kind.name == "Array" else kind.name)
                thing.modifiers.clear()
        self.assertEqual(named - NODE_GROUPS, offered - LEFT_OUT)


if __name__ == "__main__":
    unittest.main()
