"""The rows of a tab of the Properties editor or of the export window, read from the Blender that runs, for the `panel` of a step.

Blender draws no panel without a window. Four things take the place of that:

- Most tabs are drawn by Python scripts that come with Blender. They run here, on a layout that writes down what
  it is told to draw. So the labels, their order and what is left out are the script's own.
- The panel of a node group, as the new Array is one, lists the inputs of the group. The modifier says which show.
- The panels of the older modifiers are drawn in C++. Their rows are copied into `DRAWN_IN_C` from the source of
  5.2.6 (source/blender/modifiers/intern/MOD_mirror.cc, MOD_subsurf.cc, MOD_shrinkwrap.cc, MOD_armature.cc and
  MOD_boolean.cc), and those of Decimate from its panel in the window of 5.2.6.
- The row of an action, the row of its slot and the row Operator Presets are drawn in C++ too. `Layout.template_action`,
  `Layout.template_search` and `_export` say what they copy.

The Surface of a world and of a material is a list of the inputs of its nodes, drawn in C++ too: `template_node_view`.
In the Material tab the script only asks for a list of slots and for the row with the name. What stands in them is drawn in
C++: `template_list` and `template_ID` say what they copy.

Every value is read from the property that the row belongs to.
"""

import itertools
import sys
from math import degrees, floor, log10
from types import SimpleNamespace

import bpy

import common

# The name that the mouse shows over a tab, and what its panels have as `bl_context`.
TABS = {item.name: item.identifier.lower() for item in bpy.types.SpaceProperties.bl_rna.properties["context"].enum_items_static}

# The settings at the right side of the window that exports. The name is that of the button in the window.
EXPORT_WINDOW = "Export FBX"

XYZ = ("X", "Y", "Z")
DRAWN_IN_C = {
    "MIRROR": (
        lambda out, mod: out.toggles("Axis", XYZ, mod.use_axis),
        lambda out, mod: out.toggles("Bisect", XYZ, mod.use_bisect_axis),
        lambda out, mod: out.toggles("Flip", XYZ, mod.use_bisect_flip_axis),
        lambda out, mod: out.prop(mod, "mirror_object"),
        lambda out, mod: out.prop(mod, "use_clip", text="Clipping"),
        lambda out, mod: out.ticked_number("Merge", mod, "use_mirror_merge", "merge_threshold"),
        lambda out, mod: out.prop(mod, "bisect_threshold", text="Bisect Distance"),
        lambda out, mod: out.header("Data", inside=True, closed=True),
    ),
    "SUBSURF": (
        lambda out, mod: out.toggles(None, *_choices(mod, "subdivision_type")),
        lambda out, mod: out.prop(mod, "levels", text="Levels Viewport"),
        lambda out, mod: out.prop(mod, "render_levels", text="Render"),
        lambda out, mod: out.prop(mod, "show_only_control_edges"),
        lambda out, mod: out.header("Advanced", inside=True, closed=True),
    ),
    # As it is with a Wrap Method that is not Project.
    "SHRINKWRAP": (
        lambda out, mod: out.prop(mod, "wrap_method"),
        lambda out, mod: out.prop(mod, "wrap_mode"),
        lambda out, mod: out.prop(mod, "target"),
        lambda out, mod: out.prop(mod, "offset"),
        lambda out, mod: out.prop(mod, "vertex_group"),
    ),
    # As it is with one object as the cutter.
    "BOOLEAN": (
        lambda out, mod: out.toggles(None, *_choices(mod, "operation")),
        lambda out, mod: out.prop(mod, "operand_type"),
        lambda out, mod: out.prop(mod, "object"),
        lambda out, mod: out.toggles("Solver", *_choices(mod, "solver")),
        lambda out, mod: out.header("Solver Options", inside=True, closed=True),
    ),
    # Lattice and Solidify are read from the window of 5.2.6. Solidify is as it is with Mode Simple.
    "LATTICE": (
        lambda out, mod: out.prop(mod, "object"),
        lambda out, mod: out.prop(mod, "vertex_group"),
        lambda out, mod: out.prop(mod, "strength"),
    ),
    "SIMPLE_DEFORM": (
        lambda out, mod: out.toggles(None, *_choices(mod, "deform_method")),
        lambda out, mod: out.prop(mod, "angle" if mod.deform_method in ("TWIST", "BEND") else "factor"),
        lambda out, mod: out.prop(mod, "origin"),
        lambda out, mod: out.prop(mod, "deform_axis", text="Axis", expand=True),
        lambda out, mod: _restrictions(out, mod),
    ),
    "SCREW": (
        lambda out, mod: out.prop(mod, "angle"),
        lambda out, mod: out.prop(mod, "screw_offset"),
        lambda out, mod: out.prop(mod, "iterations"),
        lambda out, mod: out.prop(mod, "axis", text="Axis", expand=True),
        lambda out, mod: out.prop(mod, "object", text="Axis Object"),
        lambda out, mod: out.prop(mod, "use_object_screw_offset", text="Object Screw"),
        lambda out, mod: out.prop(mod, "steps", text="Steps Viewport"),
        lambda out, mod: out.prop(mod, "render_steps", text="Render"),
        lambda out, mod: out.ticked_number("Merge", mod, "use_merge_vertices", "merge_threshold"),
        lambda out, mod: out.toggles("Stretch UVs", ["U", "V"], [mod.use_stretch_u, mod.use_stretch_v]),
        lambda out, mod: out.header("Normals", inside=True, closed=True),
    ),
    # As it is in Object Mode. Below are two rows of buttons that are gray there.
    "SKIN": (
        lambda out, mod: out.prop(mod, "branch_smoothing"),
        lambda out, mod: out.toggles("Symmetry", ["X", "Y", "Z"], [mod.use_x_symmetry, mod.use_y_symmetry, mod.use_z_symmetry]),
        lambda out, mod: out.prop(mod, "use_smooth_shade"),
        lambda out, mod: [out._add(None, button=name) for name in ("Create Armature", "Add Skin Data", "Mark Loose", "Clear Loose", "Mark Root", "Equalize Radii")],
    ),
    "SOLIDIFY": (
        lambda out, mod: out.prop(mod, "solidify_mode"),
        lambda out, mod: out.prop(mod, "thickness"),
        lambda out, mod: out.prop(mod, "offset"),
        lambda out, mod: out.prop(mod, "use_even_offset", text="Even Thickness"),
        lambda out, mod: out.ticks("Rim", mod, use_rim="Fill", use_rim_only="Only Rim"),
        lambda out, mod: out.prop(mod, "vertex_group"),
        lambda out, mod: out.prop(mod, "thickness_vertex_group", text="Factor"),
        *(lambda out, mod, name=name: out.header(name, inside=True, closed=True) for name in ("Normals", "Materials", "Edge Data", "Thickness Clamp", "Output Vertex Groups")),
    ),
    # As it is with Collapse.
    "DECIMATE": (
        lambda out, mod: out.toggles(None, *_choices(mod, "decimate_type")),
        lambda out, mod: out.prop(mod, "ratio"),
        lambda out, mod: out.prop(mod, "use_symmetry", text="Symmetry"),
        lambda out, mod: out.prop(mod, "use_collapse_triangulate"),
        lambda out, mod: out.prop(mod, "vertex_group"),
        lambda out, mod: out.prop(mod, "vertex_group_factor"),
        lambda out, mod: out.label(text="Face Count"),
    ),
    # Displace and Wireframe are read from the window of 5.2.6.
    "DISPLACE": (
        lambda out, mod: out.template_ID(mod, "texture"),
        lambda out, mod: out.prop(mod, "texture_coords", text="Coordinates"),
        lambda out, mod: out.prop(mod, "texture_coords_object", text="Object") if mod.texture_coords == "OBJECT" else None,
        lambda out, mod: out.prop(mod, "direction"),
        lambda out, mod: out.prop(mod, "strength"),
        lambda out, mod: out.prop(mod, "mid_level"),
        lambda out, mod: out.prop(mod, "vertex_group"),
    ),
    "WIREFRAME": (
        lambda out, mod: out.prop(mod, "thickness"),
        lambda out, mod: out.prop(mod, "offset"),
        lambda out, mod: out.prop(mod, "use_boundary", text="Boundary"),
        lambda out, mod: out.prop(mod, "use_replace", text="Replace Original"),
        lambda out, mod: out.ticks("Thickness", mod, use_even_offset="Even", use_relative_offset="Relative"),
        lambda out, mod: out.ticked_number("Crease Edges", mod, "use_crease", "crease_weight"),
        lambda out, mod: out.prop(mod, "material_offset", text="Material Offset"),
        lambda out, mod: out.header("Vertex Group", inside=True, closed=True),
    ),
    "ARMATURE": (
        lambda out, mod: out.prop(mod, "object"),
        lambda out, mod: out.prop(mod, "vertex_group"),
        lambda out, mod: out.prop(mod, "use_deform_preserve_volume"),
        lambda out, mod: out.prop(mod, "use_multi_modifier"),
        lambda out, mod: out.ticks("Bind To", mod, use_vertex_groups="Vertex Groups", use_bone_envelopes="Bone Envelopes"),
    ),
    # As it is with Influence open. The curve itself is left out.
    "GREASE_PENCIL_THICKNESS": (
        lambda out, mod: out.prop(mod, "use_uniform_thickness"),
        lambda out, mod: out.prop(mod, "thickness_factor"),
        lambda out, mod: out.header("Influence", inside=True),
        lambda out, mod: out._add(None, other="filters"),
        lambda out, mod: out.prop(mod, "use_custom_curve", text="Custom Curve"),
        lambda out, mod: out._add(None, other="curve"),
    ),
    # As it is with Edge Types open. The field shows a radius with two places, and the silhouette and the angle are left out.
    "LINEART": (
        lambda out, mod: out.prop(mod, "use_cache") if mod != next(one for one in mod.id_data.modifiers if one.type == "LINEART") else None,
        lambda out, mod: out.prop(mod, "source_type"),
        lambda out, mod: out.prop(mod, f"source_{mod.source_type.lower()}") if mod.source_type != "SCENE" else None,
        lambda out, mod: out._add(None, other="Layer and Material"),
        lambda out, mod: out._add("Line Radius", number=f"{mod.radius:.2f}"),
        lambda out, mod: out._add(None, other="Opacity and Fill Strokes"),
        lambda out, mod: out.header("Edge Types", inside=True),
        lambda out, mod: out._add(None, other="Illumination Filtering"),
        lambda out, mod: out.prop(mod, "use_contour", text="Contour"),
        lambda out, mod: out.prop(mod, "use_crease", text="Crease"),
        lambda out, mod: out.prop(mod, "use_intersection", text="Intersections"),
        lambda out, mod: out.prop(mod, "use_material", text="Material Borders"),
        lambda out, mod: out._add(None, other="more kinds and closed panels"),
    ),
}
# The panels inside Principled BSDF, each with its first input. All start closed. Python can't read them, so they are copied
# from node_shader_bsdf_principled.cc.
PRINCIPLED = {
    "Diffuse Roughness": "Diffuse", "Subsurface Weight": "Subsurface", "Specular IOR Level": "Specular", "Transmission Weight": "Transmission",
    "Coat Weight": "Coat", "Sheen Weight": "Sheen", "Emission Color": "Emission", "Thin Film Thickness": "Thin Film",
}
# The scripts of the constraint panels are named after the C struct.
CONSTRAINTS = {"DAMPED_TRACK": "bDampTrack", "LIMIT_ROTATION": "bRotLimit", "COPY_ROTATION": "bRotateLike", "IK": "bKinematic"}


def _choices(owner, name: str) -> tuple:
    """The names of an enum's items, and which of them is chosen. Some enums can have more than one."""
    items = [item for item in owner.bl_rna.properties[name].enum_items if item.identifier]
    value = getattr(owner, name)
    return [item.name for item in items], [item.identifier in value if isinstance(value, set) else item.identifier == value for item in items]


def number_text(prop, value: float) -> str:
    """A number as its field shows it, by the rules of `but_build_drawstr_float` and `but_build_drawstr_int` in interface.cc."""
    if prop.type == "INT":
        return str(value) + {"PIXEL": " px", "PERCENTAGE": "%"}.get(prop.subtype, "")
    sign, amount = {
        "NONE": ("", value),
        "LENGTH": (" m", value),
        "ROTATION": ("°", degrees(value)),
        "CAMERA": (" mm", value),
        "COLOR_TEMPERATURE": (" K", value),
        "TIME_ABSOLUTE": (" s", value),
        "VELOCITY": (" m/s", value),
        "ACCELERATION": (" m/s²", value),
        "MASS": (" kg", value),
    }[prop.unit]
    if prop.unit == "TIME_ABSOLUTE" and value >= 60:
        common.fail(f"{prop.name} is {value}: Blender shows minutes, which are not worked out here")
    if sign:
        # A number with a unit has fewer places when it is large, and no zeros at its end.
        whole = floor(log10(abs(amount))) + 1 if abs(amount) > 1e-9 else 0
        places = min(6, max(0, (2 if prop.precision < 0 else prop.precision) - whole))
        text = f"{amount:.{places}f}"
        return (text.rstrip("0").rstrip(".") if places else text) + sign
    if value == int(value) and prop.step >= 100 and prop.step % 100 == 0:
        return str(int(value))
    places = prop.precision if prop.precision >= 0 else 3 if prop.hard_max < 10.001 else 2
    if 0 < abs(value) < 0.999 * 10**-places:
        common.fail(f"{prop.name} is {value}: Blender shows more places for so small a number, which is not worked out here")
    return f"{value:.{places}f}"


class Layout:
    """What a script gets for the layout of its panel. It writes down one dict for each row, as a step's `panel` has them.

    `label` is in the left half of the panel and `name` in the right half, beside a box or before a number.
    """

    def __init__(self, rows: list, outer: "Layout | None" = None, across: bool = False, heading: str = "", opened=()):
        self.rows, self._outer, self._across, self._heading, self._now, self._used = rows, outer, across, heading, None, False
        self._beside = False
        self._opened = outer._opened if outer else opened

    def row(self, align=False, heading="", **_rest):
        return Layout(self.rows, self, True, heading)

    def column(self, align=False, heading="", **_rest):
        return Layout(self.rows, self, False, heading)

    def split(self, **_rest):
        return Layout(self.rows, self, True)

    def box(self):
        return Layout(self.rows, self)

    column_flow = grid_flow = lambda self, **_rest: Layout(self.rows, self)

    def _around(self):
        layout = self
        while layout is not None:
            yield layout
            layout = layout._outer

    def _add(self, label: str | None, **part):
        """One control: a row of its own, or more of the row that it stands in."""
        line = next((layout for layout in self._around() if layout._across), None)
        # A column in a row: what it holds stands below each other. Only its first control can go on in the line of the row,
        # and then the ones below it are in the right half too, such as Max under Min.
        inner = list(itertools.takewhile(lambda layout: not layout._across, self._around()))
        if line and any(layout._used for layout in inner):
            if label and any(layout._beside for layout in inner):
                label, part["name"] = None, label
            line = None
        for layout in inner:
            layout._used = True
        while line and line._outer and line._outer._across:
            line = line._outer  # a row in a row goes on in the same line
        if line and line._now is not None:
            for layout in inner:
                layout._beside = True
            if label:
                part["name"] = label
            if "buttons" in part and "buttons" in line._now:
                line._now["buttons"] += part["buttons"]
                line._now["on"] += part["on"]
                return
            if not part.keys() & line._now.keys():
                line._now.update(part)
                return
            label = None
        titled = next((layout for layout in self._around() if layout._heading), None)
        if titled and not label:
            label, titled._heading = titled._heading, ""
        row = {**({"label": label} if label else {}), **part}
        self.rows.append(row)
        if line:
            line._now = row

    def prop(self, owner, name, text=None, icon="NONE", expand=False, toggle=False, icon_only=False, invert_checkbox=False, index=-1, **_rest):
        prop = owner.bl_rna.properties[name]
        value = not getattr(owner, name) if invert_checkbox else getattr(owner, name)
        label = prop.name if text is None else text
        if expand and prop.type == "ENUM" and isinstance(owner, bpy.types.View3DShading):
            label = None  # the panels of Workbench have no labels on the left. Seen in the window of 5.2.6
        if icon_only or (icon != "NONE" and not label):
            return  # only a small icon at the end of a row
        if index >= 0 and getattr(prop, "is_array", False):
            self._add(label, number=number_text(prop, value[index]))
            return
        several = prop.type == "ENUM" and prop.is_enum_flag
        if prop.type == "ENUM" and not (expand or several):
            # The list in `prop` is empty when a script makes it, as for the render engines.
            chosen = next((item for item, on in zip(*_choices(owner, name)) if on), None)
            self._add(label, menu=chosen or bpy.types.UILayout.enum_item_name(owner, name, value))
            return
        self.value(label, prop, value, *(_choices(owner, name) if prop.type == "ENUM" else ()), expand=expand or several, toggle=toggle)
        # Blender always opens an enum with more than one choice, in the direction of the layout (`Layout::prop` in interface_layout.cc).
        if several and not any(layout._across for layout in self._around()):
            self.rows[-1]["stacked"] = True

    def value(self, label, prop, value, names=(), chosen=(), expand=False, toggle=False):
        if prop.type == "BOOLEAN" and toggle:
            self._add(None, buttons=[label], on=[label] if value else [])
        elif prop.type == "BOOLEAN":
            self._add(None, tick=value, **({"name": label} if label else {}))
        elif prop.type == "ENUM" and expand:
            self.toggles(label, names, chosen)
        elif prop.type == "ENUM":
            self._add(label, menu=names[list(chosen).index(True)])
        elif prop.type == "POINTER":
            self._add(label, object=value.name if value else "")
        elif prop.type == "STRING":
            self._add(label, text=value)
        elif prop.subtype == "COLOR":
            self._add(label, color=common.hex_of(value))
        elif getattr(prop, "is_array", False):
            for index, (letter, part) in enumerate(zip("XYZ", value)):
                self._add(f"{label} {letter}" if index == 0 else letter, number=number_text(prop, part))
        else:
            self._add(label, number=number_text(prop, value))

    def toggles(self, label, names, chosen):
        self._add(label, buttons=list(names), on=[name for name, on in zip(names, chosen) if on])

    def ticked_number(self, label, owner, box, number):
        line = self.row(heading=label)
        line.prop(owner, box, text="")
        line.prop(owner, number, text="")

    def ticks(self, heading, owner, **names):
        column = self.column(heading=heading)
        for name, text in names.items():
            column.prop(owner, name, text=text)

    def prop_search(self, owner, name, _place, collection, text=None, **_rest):
        label = owner.bl_rna.properties[name].name if text is None else text
        self._add(label, **{{"bones": "bone", "vertex_groups": "group"}.get(collection, "text"): getattr(owner, name)})

    def template_node_view(self, _tree, _node, socket):
        """An input and what is connected to it, as `ui_node_draw_input` in node_templates.cc draws them. Each has a small dot before its field, which the page adds."""
        self._node_input(socket, always_open=True)

    def _node_input(self, put, panel="", always_open=False):
        label = put.name.removeprefix(f"{panel} ")  # node_socket_get_label in node_draw.cc
        if put.is_unavailable:
            return
        node = put.links[0].from_node if put.is_linked else None
        if node:
            # A node with a picture has the name of the picture (`node_image_label` in node_util.cc).
            picture = getattr(node, "image", None)
            self._add(label, node=node.label or (picture.name if picture else node.bl_label))
            if always_open or put.show_expanded:
                self._node_rows(node)
        elif put.type == "SHADER":
            self._add(label, node="None")
        elif put.hide_value or not hasattr(put, "default_value"):
            self._add(label, other="nothing to set")
        elif put.type == "BOOLEAN":
            self._add(label, tick=put.default_value)
        else:
            self.value(label, put.bl_rna.properties["default_value"], put.default_value)

    def _node_rows(self, node):
        """The settings of a node and its inputs. Python can read the inputs. The rest is copied from the source, for the nodes that lessons use."""
        if node.bl_idname == "ShaderNodeTexImage" and not node.image:
            # node_shader_buts_tex_image in drawnode.cc. The first row also has a small button with a list of pictures.
            self._add(None, buttons=["New", "Open"], on=[])
            for name in ("interpolation", "projection", "extension"):
                self.prop(node, name, text="")
        elif node.bl_idname == "ShaderNodeTexImage":
            # The same function, for a node with a picture: the row of the picture, its settings, and those of the file.
            self._add(None, other="the row of the picture")
            for name in ("interpolation", "projection", "extension"):
                self.prop(node, name, text="")
            self._add(None, other="where the picture comes from, Color Space and Alpha")
        elif node.bl_idname not in ("ShaderNodeBackground", "ShaderNodeBsdfPrincipled", "ShaderNodeVolumePrincipled"):
            self._add(None, other="rows that are not known here")
            return
        panel, closed = "", False
        for put in node.inputs:
            if node.bl_idname == "ShaderNodeBsdfPrincipled" and put.name in PRINCIPLED:
                panel = PRINCIPLED[put.name]
                closed = panel not in self._opened
                if not closed and panel != "Emission":
                    common.fail(f"the rows of {panel} in Principled BSDF are not known here")
                self.header(panel, inside=True, closed=closed)
            if not closed:
                self._node_input(put, panel)

    def template_list(self, kind, _id, owner, *_place, **_rest):
        """The slots of an object, as `MATERIAL_UL_matslots` draws each and interface_template_list.cc the list around them.

        The icon before a name is a small render of the material on a ball (`icon_from_rnaptr` in interface_icons.cc). The page
        gives it the Base Color, and an empty slot the plain icon.
        """
        if kind not in ("MATERIAL_UL_matslots", "GPENCIL_UL_matslots"):
            self._add(None, other="template_list")
            return
        slots = [{"name": slot.material.name, **_ball(slot.material)} if slot.material else {"name": ""} for slot in owner.material_slots]
        self.rows.append({"slots": slots, **({"chosen": owner.active_material_index} if slots else {})})

    def template_grease_pencil_layer_tree(self):
        """The layers of a drawing, the last one on top, as interface_template_grease_pencil_layer_tree.cc draws them. A folder is not known here."""
        data = bpy.context.object.data
        names = [layer.name for layer in reversed(data.layers)]
        self.rows.append({"layers": [{"name": layer.name, **({"hidden": True} if layer.hide else {})} for layer in reversed(data.layers)], "chosen": names.index(data.layers.active.name)})

    def template_ID(self, owner, name, **_operators):
        """The material of the chosen slot, as `template_ID` in interface_template_id.cc draws it.

        It is a button with a list, the name, the number of users when there is more than one, the shield, New as a small sign
        for a copy, and X. Without a material it is the button with the list, and New.
        """
        if name == "texture":  # of a modifier, with the same parts
            texture = owner.texture
            users = texture.users - texture.use_fake_user if texture else 0
            self.rows.append({"texture": texture.name if texture else "", **({"users": users} if users > 1 else {})})
            return
        if name != "active_material":
            self._add(None, other="template_ID")
            return
        material = owner.active_material
        users = material.users - material.use_fake_user if material else 0
        self.rows.append({"material": material.name if material else "", **({"users": users} if users > 1 else {})})

    def header(self, title, inside=False, closed=False, tick=None):
        self.rows.append({"header": title, **({"inside": True} if inside else {}), **({"closed": True} if closed else {}), **({} if tick is None else {"tick": tick})})

    def panel(self, _idname, default_closed=False):
        """A panel that a script makes in its own layout. Its title comes later, so `_unfolded` works out whether its rows show."""
        self.rows.append({"title": [], "body": [], "default_closed": default_closed})
        return Layout(self.rows[-1]["title"]), Layout(self.rows[-1]["body"])

    def template_texture_user(self):
        """What the texture is for, as `template_texture_user` in buttons_texture.cc draws it: a menu with the name of the modifier."""
        self._add(None, menu=bpy.context.object.modifiers.active.name)

    def template_action(self, owner, **_operators):
        """The action of an object, as `template_ID` in interface_template_id.cc draws it for `template_action`.

        It is a button with a list, the name, the shield, New as a small sign for a copy, and X. Without an action it is
        the button with the list, and New. Behind the name stands the number of users, when more than one has the action.
        The script gives no label. The list is `id_search_cb`: every action in the order of the file, by name, and before
        the name an F when it has Fake User, or a 0 when nothing uses it (`BKE_id_full_name_ui_prefix_get` in lib_id.cc).
        """
        action = owner.animation_data.action if owner.animation_data else None
        if action and action.users - action.use_fake_user > 1:
            common.fail(f"{action.name} has more than one user. Blender shows how many, and the page does not")
        self.rows.append({"action": action.name, "shield": action.use_fake_user} if action else {"action": ""})
        self.rows += [{"item": f"{'F' if one.use_fake_user else ' ' if one.users else '0'} {one.name}".strip()} for one in bpy.data.actions]

    def template_search(self, owner, name, *_place, **_operators):
        """The slot of the action, as `template_search_buttons` in interface_template_search.cc draws it: a button with a list, the name, New as a small sign, and X."""
        slot = getattr(owner, name)
        if slot is None:
            common.fail("the action has no slot for the object, and Blender then shows the button New")
        self.rows.append({"slot": slot.name_display})

    def template_image_settings(self, settings, **_rest):
        """What a render is saved as, as `template_image_settings` in interface_template_image.cc draws it. Checked in the window of 5.2.6 for a video and for a .png."""
        self.prop(settings, "media_type")
        if settings.media_type == "VIDEO":
            self.toggles("Color", ["BW", "RGB"], [settings.color_mode == "BW", settings.color_mode != "BW"])
        elif settings.file_format == "PNG":
            names, chosen = _choices(settings, "file_format")
            self._add("File Format", menu=names[chosen.index(True)])
            self.toggles("Color", ["BW", "RGB", "RGBA"], [settings.color_mode == mode for mode in ("BW", "RGB", "RGBA")])
            self.toggles("Color Depth", ["8", "16"], [settings.color_depth == depth for depth in ("8", "16")])
            self.prop(settings, "compression")
        else:
            self._add(None, other="template_image_settings")

    def operator(self, name, text=None, **_rest):
        if text is None:
            place, name = name.split(".")
            text = getattr(getattr(bpy.ops, place), name).get_rna_type().name
        line = next((layout for layout in self._around() if layout._across), None)
        before = line._now if line and text else None
        if before and "button" in before:
            before["buttons"], before["on"] = [before.pop("button"), text], []
        elif before and before.get("on") == [] and "buttons" in before:
            before["buttons"].append(text)
        elif text:
            self._add(None, button=text)
        return SimpleNamespace()

    def menu(self, _name, text=None, **_rest):
        if text != "":
            self._add(None, other="menu")

    operator_menu_enum = lambda self, _name, _prop, text="", **_rest: self._add(None, button=text)

    def label(self, text="", icon="NONE", **_rest):
        line = next((layout for layout in self._around() if layout._across), None)
        if icon == "ERROR" and not text and line and line._now:
            line._now["warning"] = True
        elif text:
            self._add(None, other=text)

    def __getattr__(self, name):
        if name.startswith("_"):
            raise AttributeError(name)
        if name.startswith(("template_", "menu")):
            return lambda *_args, **_rest: self._add(None, other=name)
        # Spaces, dots for keyframes and what a layout is set to change no row.
        return lambda *_args, **_rest: None


class _Seen(SimpleNamespace):
    """The context that a script gets. What was not given is None."""

    def __getattr__(self, name):
        if name.startswith("__"):
            raise AttributeError(name)
        return None


def _ball(material) -> dict:
    """The color of the ball before the name of a material. It has none when the color comes from a node.

    The ball of a material for Grease Pencil shows both of its colors. It has room for one here, that of the fill.
    """
    if material.grease_pencil:
        return {"color": common.hex_of(material.grease_pencil.fill_color)}
    shader = next((node for node in material.node_tree.nodes if node.bl_idname == "ShaderNodeBsdfPrincipled"), None)
    color = shader.inputs["Base Color"] if shader else None
    return {"color": common.hex_of(color.default_value)} if color and not color.is_linked else {}


# The panels inside a modifier that the step shows open.
OPENED = set()


def _restrictions(out, mod):
    is_open = "Restrictions" in OPENED
    out.header("Restrictions", inside=True, closed=not is_open)
    if is_open:
        low, high = mod.limits
        out._add("Limits", number=f"{low:.2f}")
        out._add(None, number=f"{high:.2f}")
        # The axis itself can't be locked. Bend has no Lock.
        if mod.deform_method != "BEND":
            out.toggles("Lock", [axis for axis in "XYZ" if axis != mod.deform_axis], [getattr(mod, f"lock_{axis.lower()}") for axis in "XYZ" if axis != mod.deform_axis])
        out.prop(mod, "vertex_group")


def _draw(panel, seen, rows, method="draw", opened=(), **more):
    """Run one of a panel's own functions, with everything the panel has to help it."""
    helpers = {name: item for base in reversed(panel.__mro__) if base.__module__ != "builtins" for name, item in vars(base).items() if callable(item) or isinstance(item, (staticmethod, classmethod, str))}
    helpers = {name: item for name, item in helpers.items() if not name.startswith(("__", "bl_"))}
    getattr(type("Panel", (), {**helpers, "bl_space_type": "PROPERTIES", "layout": Layout(rows, opened=opened), **more})(), method)(seen)


def _modifiers(obj, rows):
    _draw(bpy.types.DATA_PT_modifiers, _Seen(object=obj), rows)
    del rows[1:]  # Add Modifier. What comes under it is drawn in C++.
    for modifier in obj.modifiers:
        layout = Layout(rows)
        layout.header(modifier.name, closed=not modifier.show_expanded)
        if not modifier.show_expanded:
            continue
        if modifier.type == "NODES":
            _inputs(layout, modifier)
        elif modifier.type in DRAWN_IN_C:
            for add in DRAWN_IN_C[modifier.type]:
                add(layout, modifier)
        else:
            common.fail(f"the rows of a {modifier.type} modifier are not known here")


def _inputs(layout, modifier):
    """The inputs of a node group, as node_caller_ui.cc and geometry_nodes_caller_ui.cc draw them: in the group's order, without those that do nothing now."""
    if modifier.show_group_selector:
        layout._add(None, other="node group")
    for item in modifier.node_group.interface.items_tree:
        if item.item_type == "PANEL":
            sockets = [part for part in item.interface_items if part.item_type == "SOCKET"]
            if any(modifier.is_input_visible(part.identifier) for part in sockets):
                box = next((part for part in sockets if part.is_panel_toggle), None)
                tick = getattr(modifier.properties.inputs, box.identifier).value if box else None
                # They start closed, and no lesson opens one.
                layout.header(item.name, inside=True, closed=True, tick=tick)
            continue
        if item.in_out != "INPUT" or item.parent.index != -1 or item.hide_in_modifier or not hasattr(getattr(modifier.properties.inputs, item.identifier), "value"):
            continue
        if not modifier.is_input_visible(item.identifier):
            continue
        field = getattr(modifier.properties.inputs, item.identifier)
        prop = field.bl_rna.properties["value"]
        if prop.type == "ENUM":
            names, chosen = _choices(field, "value")
            layout.value(item.name, prop, field.value, names, chosen, expand=item.menu_expanded)
        else:
            layout.value(item.name, prop, field.value)
    if modifier.show_manage_panel:
        layout.header("Manage", inside=True, closed=True)


def _bone_constraints(bone, rows):
    _draw(bpy.types.BONE_PT_constraints, _Seen(pose_bone=bone), rows)
    del rows[1:]
    for constraint in bone.constraints:
        Layout(rows).header(constraint.name)
        _draw(getattr(bpy.types, f"BONE_PT_{CONSTRAINTS[constraint.type]}Constraint"), _Seen(object=bone.id_data, pose_bone=bone), rows, custom_data=constraint)


def _unfolded(rows, open_panels, inside=False):
    """The rows of a layout with panels in it, without those of the closed ones."""
    for row in rows:
        if "body" not in row:
            yield row
            continue
        title = next(part["other"] for part in row["title"] if "other" in part)
        closed = row["default_closed"] and title not in open_panels
        Layout(line := []).header(title, inside, closed, next((part["tick"] for part in row["title"] if "tick" in part), None))
        yield from line
        if not closed:
            yield from _unfolded(row["body"], open_panels, True)


def _export(open_panels, settings, rows):
    """The right side of the export window, drawn by the add-on that comes with Blender. The operator gets `settings`, and has its own first values for all others."""
    from io_scene_fbx import ExportFBX

    values = {}

    def look(operator, _context):
        kinds = operator.properties.bl_rna
        values.update(bl_rna=kinds, **{name: getattr(operator, name) for name in kinds.properties.keys() if name != "rna_type"})
        return {"CANCELLED"}

    write, ExportFBX.execute = ExportFBX.execute, look
    try:
        bpy.ops.export_scene.fbx(filepath="nothing.fbx", **settings)
    finally:
        ExportFBX.execute = write
    # Over what the script draws, `template_operator_property_buts_draw_single` in interface_template_operator_property.cc
    # puts the menu with the presets, a plus and a minus. The menu keeps the title that it was registered with, also after a
    # preset is made or chosen: scripts then change it only for themselves (`pyrna_struct_meta_idprop_setattro` in bpy_rna.cc).
    drawn = [{"menu": "Operator Presets", "plus": True}]
    ExportFBX.draw(SimpleNamespace(layout=Layout(drawn), **values), _Seen(space_data=SimpleNamespace(type="FILE_BROWSER")))
    rows += _unfolded(drawn, open_panels)


def _place(panel) -> tuple:
    """Where a panel stands among those of its tab: those without a title first, then by its number, then in the order that its script registers them (`rna_Panel_register` in rna_ui.cc)."""
    classes = getattr(sys.modules[panel.__module__], "classes", ())
    return "HIDE_HEADER" not in getattr(panel, "bl_options", ()), getattr(panel, "bl_order", 0), classes.index(panel) if panel in classes else len(classes)


def _scripted(tab, open_panels, rows):
    """A tab whose panels are all scripts."""
    obj, scene = bpy.context.object, bpy.context.scene
    data = obj.data if obj else None
    bones = data.edit_bones if obj and obj.type == "ARMATURE" and obj.mode == "EDIT" else None
    seen = _Seen(
        scene=scene,
        space_data=SimpleNamespace(type="PROPERTIES", use_pin_id=False, pin_id=None),
        view_layer=bpy.context.view_layer,
        workspace=bpy.context.workspace,
        preferences=bpy.context.preferences,
        engine=scene.render.engine,
        world=scene.world,
        object=obj,
        selected_editable_objects=list(bpy.context.selected_objects),
        rigid_body=obj.rigid_body if obj else None,
        cloth=next((modifier for modifier in obj.modifiers if modifier.type == "CLOTH"), None) if obj else None,
        collision=next((modifier for modifier in obj.modifiers if modifier.type == "COLLISION"), None) if obj else None,
        camera=data if obj and obj.type == "CAMERA" else None,
        light=data if obj and obj.type == "LIGHT" else None,
        armature=data if obj and obj.type == "ARMATURE" else None,
        lattice=data if obj and obj.type == "LATTICE" else None,
        edit_bone=bones.active if bones else None,
        bone=data.bones.active if obj and obj.type == "ARMATURE" and not bones else None,
        material=obj.active_material if obj else None,
        material_slot=obj.material_slots[obj.active_material_index] if obj and obj.material_slots else None,
        mesh=data if obj and obj.type == "MESH" else None,
        curve=data if obj and obj.type == "CURVE" else None,
        fluid=next((modifier for modifier in obj.modifiers if modifier.type == "FLUID"), None) if obj else None,
        grease_pencil=data if obj and obj.type == "GREASEPENCIL" else None,
    )
    displaced = obj.modifiers.active if obj and obj.modifiers and obj.modifiers.active.type == "DISPLACE" else None
    if displaced:
        seen.texture, seen.texture_user, seen.texture_user_property = displaced.texture, displaced, displaced.bl_rna.properties["texture"]
    seen.path_resolve = lambda path: getattr(seen, path)  # how Custom Properties finds what it is about
    panels = sorted((panel for panel in bpy.types.Panel.__subclasses__() if getattr(panel, "bl_space_type", "") == "PROPERTIES"), key=_place)

    def shows(panel):
        return seen.engine in getattr(panel, "COMPAT_ENGINES", {seen.engine}) and (not hasattr(panel, "poll") or panel.poll(seen))

    def add(parent, inside):
        for panel in panels:
            if getattr(panel, "bl_parent_id", "") != parent:
                continue
            # A part of a panel is where its panel is, whatever tab it names itself: Cycles' Aperture says "render" (area.cc).
            if (not parent and getattr(panel, "bl_context", "") != TABS[tab]) or not shows(panel):
                continue
            options = getattr(panel, "bl_options", set())
            if "HIDE_HEADER" in options:
                _draw(panel, seen, rows)
                continue
            closed = panel.bl_label not in open_panels if "DEFAULT_CLOSED" in options else False
            head = []
            if hasattr(panel, "draw_header"):
                _draw(panel, seen, head, "draw_header")
            Layout(rows).header(panel.bl_label, inside, closed, next((row["tick"] for row in head if "tick" in row), None))
            if not closed:
                _draw(panel, seen, rows, opened=open_panels)
                add(panel.__name__, True)

    add("", False)
    for row in rows:
        # A word at the left of a split is the label of what comes after it, as Type in the Texture tab.
        if row.keys() == {"other", "menu"}:
            row["label"] = row.pop("other")


def rows_of(tab: str, open_panels=(), settings=None) -> list[dict]:
    """The rows of a tab for the active object or bone. `open_panels` are the ones the learner opened, among those that start closed.

    `settings` are what the learner changed in the export window. After an action stand the rows of its list, as if it were open.
    """
    rows = []
    if tab == "Modifiers":
        _modifiers(bpy.context.object, rows)
    elif tab == EXPORT_WINDOW:
        _export(open_panels, settings or {}, rows)
    elif tab == "Bone Constraints":
        _bone_constraints(bpy.context.object.pose.bones[bpy.context.object.data.bones.active.name], rows)
    else:
        _scripted(tab, open_panels, rows)
    return rows


def rings_of(said: dict) -> set:
    """The names of what has a ring in a panel: a part of a row, or the row itself."""
    rings = {said["tab"]} if said.get("point") else set()
    for row in said["rows"]:
        for point in row["point"] if isinstance(row.get("point"), list) else [row.get("point")]:
            if point is True:
                rings.add(next(row[key] for key in ("header", "button", "name", "label") if key in row))
            elif point:
                rings.add(f"{point} of {row['header']}" if "header" in row else point)
    return rings


def assert_panel(step: dict, what: str = "it", settings=None) -> int:
    """A step with a `panel` must show rows that Blender has now, in its order. Returns how many rows.

    A row `more` must stand wherever rows are left out, and nowhere else. What is above the first panel that the
    step shows, and under its last one, is not part of the picture. Which panels are open belongs to the window, so
    the step says that.
    """
    said = step.get("panel")
    if said is None:
        return 0
    OPENED.clear()
    OPENED.update(row["header"] for row in said["rows"] if row.get("inside") and not row.get("closed"))
    if said["tab"] not in (*TABS, EXPORT_WINDOW):
        common.fail(f"{what} shows the tab {said['tab']}. Blender has {', '.join(TABS)}")
    if said["tab"] == "Data":
        active = bpy.context.object
        # An empty with a picture has a sign of its own.
        kind = "image" if active.type == "EMPTY" and active.empty_display_type == "IMAGE" else active.type.lower()
        if said["kind"] != kind:
            common.fail(f"{what} shows the Data tab of kind {said['kind']}, and in Blender the active object is of kind {kind}")
    rows = [{key: value for key, value in row.items() if key != "point"} for row in said["rows"]]
    found = rows_of(said["tab"], [row["header"] for row in rows if "header" in row and not row.get("closed")], settings)
    if not any("item" in row for row in rows):
        found = [row for row in found if "item" not in row]  # the list of actions is closed
    for row in said["rows"]:
        if row.get("point") == "cage" and not bpy.context.object.modifiers[row["header"]].show_on_cage:
            common.fail(f"{what} points at On Cage, and it is off in Blender")
    listed = "\n  ".join(map(str, found))
    at, more = None, False
    for row in rows:
        if row == {"more": True}:
            more = True
            continue
        start = at or 0
        if row not in found[start:]:
            common.fail(f"{what} shows the row {row}. In Blender the tab {said['tab']} has\n  {listed}")
        place = found.index(row, start)
        if at is not None and more != (place > at):
            common.fail(f"{what} {'has a sign for more rows' if more else 'leaves out rows without a sign'} before {row}. In Blender the tab {said['tab']} has\n  {listed}")
        at, more = place + 1, False
    rest = found[at:]
    end = next((index for index, row in enumerate(rest) if "header" in row and not row.get("inside")), len(rest))
    # Only a button, such as Add Modifier, is a picture of the tab and not of a panel.
    if any("header" in row for row in rows) and more != (end > 0):
        common.fail(f"{what} {'has a sign for more rows' if more else 'leaves out rows without a sign'} at its end. In Blender the tab {said['tab']} has\n  {listed}")
    return len(rows)


def assert_panels(lesson: dict, scenes: dict) -> str:
    """Every step with a `panel` against the scene that `scenes` makes for it. The scene of a step with `before` is the one before it."""
    shown = {step["id"]: step for step in lesson["steps"] if "panel" in step}
    if shown.keys() != scenes.keys():
        common.fail(f"the steps {sorted(shown)} show a panel, and there is a scene for {sorted(scenes)}")
    count = 0
    for key, build in scenes.items():
        build()
        count += assert_panel(shown[key], f"step {key}")
    return f"{len(shown)} steps show a panel of the Properties editor, and its {count} rows are Blender's"


class Follow:
    """The panels of a lesson whose script does the steps one after another. `seen` is called after each step that has a panel, and before one with `before`."""

    def __init__(self, lesson: dict):
        self._steps, self._left, self._rows = lesson["steps"], {step["id"] for step in lesson["steps"] if "panel" in step}, 0
        self._shown = len(self._left)

    def seen(self, name: str):
        at = next(index for index, step in enumerate(self._steps) if step["id"] == name)
        for step, before in ((self._steps[at], False), *((step, True) for step in self._steps[at + 1 : at + 2])):
            if step["id"] in self._left and before == ("before" in step["panel"]):
                self._rows += assert_panel(step, f"step {step['id']}")
                self._left.remove(step["id"])

    def done(self) -> str:
        if self._left:
            common.fail(f"nothing was compared with the panels of the steps {sorted(self._left)}")
        return f"{self._shown} steps show a panel of the Properties editor, and its {self._rows} rows are Blender's"
