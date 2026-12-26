"""What a lesson says about Blender's keys and menus, read from the Blender that runs it.

A solution script calls these to prove its text. They end the run when Blender says something else.
"""

from pathlib import Path

import bpy

import common

SCRIPTS = Path(bpy.utils.resource_path("LOCAL")) / "scripts"


def expect(what: str, found, wanted) -> str:
    """One line for the report, or the end of the run when they differ."""
    if found != wanted:
        common.fail(f"{what}: found {found}, expected {wanted}")
    return f"{what}: {found}"


class Keys:
    """The keymap that this Blender builds for its default keys."""

    def __init__(self):
        keymap = bpy.utils.execfile(str(SCRIPTS / "presets/keyconfig/keymap_data/blender_default.py"))
        self._items = {name: data["items"] for name, _where, data in keymap.generate_keymaps(keymap.Params(select_mouse="LEFT"))}

    def on(self, where: str, key: str, value: str | None = None, **held) -> list[str]:
        """What a key starts in one part of the window: the names of the menus and operators."""
        found = []
        for name, event, options in (item[:3] for item in self._items[where]):
            pressed = {part: on for part, on in event.items() if part not in ("type", "value", "repeat") and on}
            if event["type"] == key and pressed == held and (value is None or event["value"] == value):
                found.append(dict((options or {}).get("properties", ())).get("name", name))
        return found


class _Row:
    """What a menu gets for a row, to set the options of the operator on."""

    def __init__(self, **shown):
        self.__dict__.update(shown)

    def __getattr__(self, name):
        if name.startswith("__"):
            raise AttributeError(name)
        return self.__dict__.setdefault(name, _Row())


class _Recorder:
    def __init__(self):
        self.rows = []

    def operator(self, name, text=None, **_rest):
        kind = eval(f"bpy.ops.{name}").get_rna_type()
        row = _Row(operator=name, text=text or kind.name)
        self.rows.append(row)
        return row

    def menu(self, name, text=None, **_rest):
        # A menu that Blender draws itself has no class here, and so no name unless the row gives one.
        kind = getattr(bpy.types, name, None)
        self.rows.append(_Row(operator=name, text=text or (kind.bl_label if kind else name)))

    def menu_contents(self, name):
        menu = getattr(bpy.types, name)
        # A menu can have helpers or a list of its own, as Weights in Weight Paint and the meta-rigs of Rigify do.
        helpers = {name: item for name, item in vars(menu).items() if isinstance(item, (staticmethod, list))}
        menu.draw(type("Menu", (), {**helpers, "layout": self, "bl_label": menu.bl_label})(), bpy.context)

    def row(self, *_args, **_options):
        return self

    column = split = box = row

    def __getattr__(self, _name):
        return lambda *_args, **_options: None


def menu_rows(menu: str) -> list[str]:
    """The texts of the rows of a menu, from top to bottom."""
    layout = _Recorder()
    layout.menu_contents(menu)
    return [row.text for row in layout.rows]


def grey_in_solid_view(workspace: str, *materials) -> str:
    """The viewport of a workspace starts in Solid view, and these materials are plain grey there. Opens a new file, so what was made is gone."""
    plain = tuple(bpy.data.materials.new("Plain").diffuse_color)
    for material in materials:
        expect(f"the color of {material.name} under Viewport Display", tuple(material.diffuse_color), plain)
    bpy.ops.wm.read_factory_settings()
    areas = bpy.data.workspaces[workspace].screens[0].areas
    shading = next(area for area in areas if area.type == "VIEW_3D").spaces.active.shading
    return expect(f"the viewport of {workspace} starts in, colored by", (shading.type, shading.color_type), ("SOLID", "MATERIAL"))


def in_viewport():
    """The 3D viewport, for an operator that a key starts there."""
    window = bpy.context.window_manager.windows[0]
    area = next(area for area in window.screen.areas if area.type == "VIEW_3D")
    region = next(region for region in area.regions if region.type == "WINDOW")
    return bpy.context.temp_override(window=window, area=area, region=region)


def workspace(name: str) -> tuple:
    """The mode, the shading and the color of the 3D viewport of a workspace in Blender's own new file, which this opens."""
    bpy.ops.wm.read_factory_settings()
    space = bpy.data.workspaces[name]
    view = next(area for area in space.screens[0].areas if area.type == "VIEW_3D").spaces.active.shading
    return space.object_mode, view.type, view.color_type


def click(obj):
    """A click on an object in Object Mode."""
    for other in bpy.context.scene.objects:
        other.select_set(other is obj)
    bpy.context.view_layer.objects.active = obj


def load_starter(lesson: dict) -> list:
    """What the button Load starter file does, in Blender's own new file without its cube."""
    bpy.ops.wm.read_factory_settings()
    bpy.data.objects.remove(bpy.data.objects["Cube"])
    file = common.repo_root() / "lessons" / "assets" / lesson["id"] / lesson["starter"]
    with bpy.data.libraries.load(str(file)) as (there, here):
        here.objects = there.objects
        here.actions = there.actions
    for obj in here.objects:
        bpy.context.collection.objects.link(obj)
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
    for action in here.actions:
        action.use_fake_user = True
    return here.objects


def passes(lesson: dict, what: str) -> str:
    """The scene must pass every check of the exercise."""
    passed, total = common.summarize(common.assert_checks(lesson, expect_failed=[]))
    return f"{what}: {passed}/{total} checks pass"


def fails(lesson: dict, what: str, **details) -> str:
    """The scene must fail exactly these checks, with these messages. A message of None may be any."""
    results = common.run_checks(bpy.context, lesson)
    found = {result["rule"]: result["detail"] for result in results if not result["ok"]}
    if set(found) != set(details) or any(detail is not None and found[rule] != detail for rule, detail in details.items()):
        common.fail(f"{what} says\n  {found}\nexpected\n  {details}")
    if not all(result["hint"] for result in results if not result["ok"]):
        common.fail(f"{what} fails a check without a hint")
    return f"{what}: fails " + "; ".join(f"{rule}: {detail}" for rule, detail in found.items())


def check_hotspots(lesson: dict, build: dict, near: float = 0.01) -> dict:
    """The numbers must lie on every shape they are for. Returns how many there are on each.

    `near` is how far off one may be, in meters. Clay moves a little with every stroke, so there it is more.
    """
    counts = {}
    for name in sorted(common.lesson_models(lesson)):
        flat = build["shapes"][name]
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata([flat[start : start + 3] for start in range(0, len(flat), 3)], [], build["faces"])
        mesh.update()
        obj = bpy.data.objects.new(name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        bpy.context.view_layer.update()
        counts[name] = common.assert_hotspots_on_surface(lesson, name, obj, near)
        bpy.data.objects.remove(obj)
    return counts
