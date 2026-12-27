"""What a lesson says about Blender's keys and menus, read from the Blender that runs it.

A solution script calls these to prove its text. They end the run when Blender says something else.
"""

from pathlib import Path

import bpy
from mathutils import Vector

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


def gray_in_solid_view(workspace: str, *materials) -> str:
    """The viewport of a workspace starts in Solid view, and these materials are plain gray there. Opens a new file, so what was made is gone."""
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


def turn_view(operator: str, **options):
    """A key or a menu entry that changes the view, without Blender's smooth way there."""
    bpy.context.preferences.view.smooth_view = 0
    with in_viewport():
        result = getattr(bpy.ops.view3d, operator)(**options)
    if result != {"FINISHED"}:
        common.fail(f"view3d.{operator} gave {result}")


def on_screen(points) -> tuple[list, list, tuple]:
    """Where places are in the 3D viewport, in pixels to the right of its middle and above it, and half its size.

    Blender works out its own matrices for this only when it draws, so they are worked out here.
    """
    with in_viewport():
        region, view = bpy.context.region, bpy.context.space_data.region_3d
        lens = bpy.context.space_data.lens
    right, up, back = view.view_rotation.to_matrix().col
    # Blender's viewport has a sensor of 72 mm, over the longer side of the view.
    zoom = max(region.width, region.height) * lens / 72
    across, above = [], []
    for point in points:
        way = Vector(point) - view.view_location
        depth = view.view_distance - way.dot(back) if view.view_perspective == "PERSP" else view.view_distance
        across.append(way.dot(right) * zoom / depth)
        above.append(way.dot(up) * zoom / depth)
    return across, above, (region.width / 2, region.height / 2)


NOTCHES = {4: "four", 6: "six"}
FRAME = "ress the period key on the numpad (View > Frame Selected)"


def goes_close(lesson: dict, step: dict, small, whole, least: int, notches: int = 0, side: str | None = None, closer: bool = True) -> str:
    """Prove a step that goes close: with Frame Selected, the mouse wheel or both, as its text says.

    `small` are corners of what the learner clicks or looks at after it. Before the step it must be less than
    `least` pixels one way, and after it at least that much both ways. With `closer` off it may be larger before,
    when the step is there to bring the rest into the view. All of `whole` must be in the view after it.
    `notches` is how far the wheel is rolled, with a minus for toward the learner. `side` is from where the
    small part is seen, when a later step turns the view. The scene must be as it is before the step.
    A learner who follows only the last hint needs Frame Selected too, so it must say it.
    """
    with in_viewport():
        view = bpy.context.space_data.region_3d

    def size() -> tuple[int, int]:
        turned = view.view_rotation.copy()
        if side:
            turn_view("view_axis", type=side)
        across, above, _half = on_screen(small)
        view.view_rotation, view.view_perspective = turned, "PERSP"
        return round(max(across) - min(across)), round(max(above) - min(above))

    before = size()
    keys = Keys()
    if step["key"] == "Numpad .":
        expect("Numpad . in the 3D viewport starts", keys.on("3D View", "NUMPAD_PERIOD"), ["view3d.view_selected"])
        with in_viewport():
            if step["menu"] != "View > Frame Selected" or "Frame Selected" not in menu_rows("VIEW3D_MT_view"):
                common.fail("Numpad . is View > Frame Selected in the menus")
        # In Edit Mode with nothing selected, Frame Selected does nothing.
        if step["mode"] != "object" or not bpy.context.selected_objects:
            common.fail("the step goes close with nothing selected or in Edit Mode")
        if FRAME not in lesson["hints"][2] or "Press Tab" in lesson["hints"][2].split(FRAME)[0]:
            common.fail("the last hint does not go close before Edit Mode")
        turn_view("view_selected")
    elif step["key"] != "Mouse Wheel":
        common.fail(f"the key {step['key']} does not go close")
    if notches:
        words = f"{NOTCHES[abs(notches)]} notches {'away from' if notches > 0 else 'toward'} you"
        if words not in step["text"] or (step["key"] == "Numpad ." and words not in lesson["hints"][2]):
            common.fail(f"the step or the last hint does not say {words}")
        expect("the wheel in the 3D viewport starts", keys.on("3D View", "WHEELINMOUSE" if notches > 0 else "WHEELOUTMOUSE"), ["view3d.zoom"])
        for _notch in range(abs(notches)):
            turn_view("zoom", delta=1 if notches > 0 else -1)
    across, above, half = on_screen(whole)
    far = [round(max(map(abs, places))) for places in (across, above)]
    # The menus of the viewport lie over its upper edge.
    if far[0] > half[0] or far[1] > half[1] * 0.9:
        common.fail(f"after going close, something is {far} pixels from the middle, and the view ends at {half}")
    after = size()
    if (closer and min(before) >= least) or min(after) < least:
        common.fail(f"the small part is {before} pixels before going close and {after} after it, and {least} is the limit")
    return f"step {lesson['steps'].index(step) + 1}, {step['key']}: what to click next is {before[0]} x {before[1]} pixels before it and {after[0]} x {after[1]} after it, and the whole model fits in the view"


def opens_with_starter(lesson: dict) -> str:
    """Steps 1 and 2 of a lesson with a starter file: Delete for the cube of the new file, and N for the sidebar."""
    clear, load = lesson["steps"][:2]
    keys = Keys()
    expect("the keys and menus of steps 1 and 2", [(step["key"], step["menu"]) for step in (clear, load)], [("Delete", "Object > Delete"), ("N", "View > Sidebar")])
    # The picture of step 1 is ahead of Blender, and its text says so.
    if clear["model"] != load["model"] or clear.get("select") or "in step 2" not in clear["text"] or "Load starter file" not in load["text"]:
        common.fail("step 1 must show what step 2 loads, and say so")
    expect("Delete in Object Mode starts", keys.on("Object Mode", "DEL", "PRESS"), ["object.delete"])
    expect("N in the 3D viewport starts", keys.on("3D View Generic", "N"), ["wm.context_toggle"])
    if "Delete" not in menu_rows("VIEW3D_MT_object"):
        common.fail("the Object menu has no Delete")
    bpy.ops.wm.read_factory_settings()
    expect("selected in a new file", [obj.name for obj in bpy.context.selected_objects], ["Cube"])
    bpy.ops.object.delete(use_global=False, confirm=False)
    expect("the meshes after Delete", [obj.name for obj in bpy.context.scene.objects if obj.type == "MESH"], [])
    return "steps 1 and 2: Delete takes the cube of the new file away, N opens the sidebar"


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
        flat = common.shape_of(build, name)
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata([flat[start : start + 3] for start in range(0, len(flat), 3)], [], build["faces"])
        mesh.update()
        obj = bpy.data.objects.new(name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        bpy.context.view_layer.update()
        counts[name] = common.assert_hotspots_on_surface(lesson, name, obj, near)
        bpy.data.objects.remove(obj)
    return counts
