"""The Blearn tab in the 3D viewport sidebar, its operators and preferences."""

import re
import time
import tomllib
from pathlib import Path

import blf
import bpy
from bpy.app.handlers import persistent
from mathutils import Vector

from . import lessons, show_me
from .checker import run_checks, summarize
from .result_link import make_payload, result_url
from .show_me import BLEARN_OT_show_me

_MANIFEST = Path(__file__).with_name("blender_manifest.toml")
EXT_VERSION = tomllib.loads(_MANIFEST.read_text(encoding="utf-8"))["version"]

# The last Check. Memory only, so nothing is saved into the user's file.
_last_results: dict | None = None
# The lesson the learner picked. Blender forgets it when a file is opened or started new.
_picked_lesson: str | None = None


def _preferences():
    """The settings of this extension, or None where it runs without being installed."""
    addon = bpy.context.preferences.addons.get(__package__)
    return addon.preferences if addon else None


def current_results(context) -> list[dict] | None:
    """Return the last Check's results if they are for the selected lesson."""
    if _last_results and _last_results["lesson_id"] == context.window_manager.blearn_lesson:
        return _last_results["results"]
    return None


def _set_last_results(value: dict | None):
    global _last_results
    _last_results = value
    show_me.last_shown = None


def _on_lesson_change(window_manager, _context):
    global _picked_lesson
    _picked_lesson = window_manager.blearn_lesson
    preferences = _preferences()
    if preferences and preferences.lesson != _picked_lesson:
        preferences.lesson = _picked_lesson
        bpy.context.preferences.is_dirty = True  # so that Blender saves them when it closes
    if _last_results and _last_results["lesson_id"] != window_manager.blearn_lesson:
        _set_last_results(None)


@persistent  # without this, Blender drops the handler when a file is opened
def _on_file_load(*_args):
    """Keep the lesson. Results describe the file they were checked in, not the one just opened."""
    _set_last_results(None)
    window_manager = bpy.context.window_manager
    if _picked_lesson and window_manager.blearn_lesson != _picked_lesson:
        window_manager.blearn_lesson = _picked_lesson


def _selected_lesson(context) -> dict | None:
    return lessons.get_lesson(context.window_manager.blearn_lesson)


def _heading(lesson: dict) -> str:
    return f"{lesson['level']}-{lesson['order']:02}  {lesson['title']}"


class BLEARN_OT_check(bpy.types.Operator):
    """Check the exercise. This does not change your scene"""

    bl_idname = "blearn.check"
    bl_label = "Check my work"

    @classmethod
    def poll(cls, context):
        return _selected_lesson(context) is not None

    def execute(self, context):
        lesson = _selected_lesson(context)
        # A heavy model takes a while, and Blender stands still in that time.
        if context.window:
            context.window.cursor_modal_set("WAIT")
        try:
            results = run_checks(context, lesson)
        finally:
            if context.window:
                context.window.cursor_modal_restore()
        _set_last_results({"lesson_id": lesson["id"], "results": results})
        passed, total = summarize(results)
        self.report({"INFO"}, f"{passed} / {total} checks passed")
        return {"FINISHED"}


class BLEARN_OT_load_starter(bpy.types.Operator):
    """Add the starter object for this lesson to your scene"""

    bl_idname = "blearn.load_starter"
    bl_label = "Load starter file"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        lesson = _selected_lesson(context)
        if lesson is None:
            return False
        if lessons.starter_path(lesson):
            return True
        cls.poll_message_set("The starter file is missing. Install the Blearn extension again" if lesson.get("starter") else "This lesson has no starter file")
        return False

    def execute(self, context):
        path = lessons.starter_path(_selected_lesson(context))
        if context.mode != "OBJECT":
            bpy.ops.object.mode_set(mode="OBJECT")
        try:
            with bpy.data.libraries.load(str(path), link=False) as (source, target):
                target.objects = source.objects
                # Clips that no object plays right now. The others come with their object.
                target.actions = source.actions
                names = list(source.objects)
        except OSError:
            self.report({"ERROR"}, "The starter file can't be read. Install the Blearn extension again")
            return {"CANCELLED"}

        for obj in context.selected_objects:
            obj.select_set(False)
        # Nothing can be put into a collection that is linked from another file.
        collection = context.collection if context.collection.is_editable else context.scene.collection
        for obj in target.objects:
            collection.objects.link(obj)
            obj.select_set(True)
            context.view_layer.objects.active = obj
        for action in target.actions:
            action.use_fake_user = True  # or Blender drops it when nothing plays it
        # A camera from a file is not the one that renders until the scene says so.
        camera = next((obj for obj in target.objects if obj.type == "CAMERA"), None)
        if camera:
            context.scene.camera = camera

        context.view_layer.update()  # so the new objects have their world matrix
        added = _added_message(names, target.objects)
        covering = _overlapping_meshes(context, target.objects)
        if covering:
            self.report({"WARNING"}, f"{added}, {_covered_message(covering, len(names) > 1)}")
        else:
            self.report({"INFO"}, added)
        return {"FINISHED"}


def _added_message(names: list[str], objects) -> str:
    """Say what was added. Blender renames an object whose name is taken."""
    if len(names) > 2:
        # The bar at the bottom cuts a long text in the middle, and that is where the warning begins.
        taken = [name for name, obj in zip(names, objects, strict=True) if obj.name != name]
        note = f' ({len(taken)} names were already taken, such as "{taken[0]}")' if len(taken) > 1 else f' (the name "{taken[0]}" was already taken)' if taken else ""
        return f"Added {len(names)} objects{note}"
    parts = []
    for name, obj in zip(names, objects, strict=True):
        renamed = f' (the name "{name}" was already taken)' if obj.name != name else ""
        parts.append(f'"{obj.name}"{renamed}')
    return "Added " + ", ".join(parts)


def _covered_message(covering: list[str], many: bool) -> str:
    names = " or ".join(f'"{name}"' for name in covering)
    return (
        f"but {'one' if many else 'it'} may be hidden inside {names}. "
        "Click what you don't need and press Delete"
    )


def _overlapping_meshes(context, added) -> list[str]:
    """Name the other visible meshes whose bounding box overlaps an added object's.

    A new Blender file has a cube that hides the 2-03 slab completely.
    """
    boxes = [_world_box(obj) for obj in added]
    return [
        obj.name
        for obj in context.view_layer.objects
        if obj.type == "MESH"
        and obj not in added
        and obj.visible_get()
        and any(_boxes_overlap(_world_box(obj), box) for box in boxes)
    ]


def _world_box(obj) -> tuple[Vector, Vector]:
    corners = [obj.matrix_world @ Vector(corner) for corner in obj.bound_box]
    return Vector(map(min, zip(*corners))), Vector(map(max, zip(*corners)))


def _boxes_overlap(a, b, margin: float = 0.001) -> bool:
    """Boxes that only touch, like a slab lying on a table, do not count."""
    (a_min, a_max), (b_min, b_max) = a, b
    return all(
        a_min[axis] < b_max[axis] - margin and b_min[axis] < a_max[axis] - margin
        for axis in range(3)
    )


class BLEARN_OT_send_to_site(bpy.types.Operator):
    """Open the Blearn site in your web browser with this result"""

    bl_idname = "blearn.send_to_site"
    bl_label = "Send to site"

    @classmethod
    def poll(cls, context):
        if current_results(context):
            return True
        cls.poll_message_set("Press Check my work first")
        return False

    def execute(self, context):
        payload = make_payload(
            _selected_lesson(context),
            current_results(context),
            EXT_VERSION,
            ".".join(map(str, bpy.app.version)),
            int(time.time()),
        )
        return bpy.ops.wm.url_open(url=result_url(lessons.site_url(), payload))


# As in web/src/lib/course.ts.
LEVELS = (
    "First steps", "Modeling", "Materials and textures", "Light and render", "Sculpt and character",
    "Rigging", "Animation", "Into Unity", "Build a world", "Your fighter, finished",
    "More modifiers", "Physics", "Grease Pencil",
)  # fmt: skip


def _menu_of_level(level: int, name: str) -> type:
    """The lessons of one level. A menu can't be told which level it is for, so each level has a menu of its own."""

    def draw(self, context):
        for lesson in lessons.all_lessons():
            if lesson["level"] == level:
                self.layout.prop_enum(context.window_manager, "blearn_lesson", lesson["id"])

    return type(f"BLEARN_MT_level_{level}", (bpy.types.Menu,), {"bl_idname": f"BLEARN_MT_level_{level}", "bl_label": f"Level {level}: {name}", "draw": draw})


LEVEL_MENUS = [_menu_of_level(level, name) for level, name in enumerate(LEVELS, 1)]


class BLEARN_MT_lessons(bpy.types.Menu):
    """All levels, each with its lessons. One long list would not fit on the screen, and only a tiny arrow would say so."""

    bl_idname = "BLEARN_MT_lessons"
    bl_label = "Pick a lesson"

    def draw(self, context):
        for menu in LEVEL_MENUS:
            self.layout.menu(menu.bl_idname)


class BLEARN_PT_lesson(bpy.types.Panel):
    bl_label = "Blearn"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Blearn"

    def draw(self, context):
        layout = self.layout
        lesson = _selected_lesson(context)
        layout.menu(BLEARN_MT_lessons.bl_idname, text=_heading(lesson) if lesson else BLEARN_MT_lessons.bl_label)
        if lesson is None:
            return
        # Above the results, so that a long list never pushes them out of view.
        buttons = layout.column()
        buttons.operator(BLEARN_OT_load_starter.bl_idname, icon="IMPORT")
        buttons.operator(BLEARN_OT_check.bl_idname, icon="VIEWZOOM")
        buttons.operator(BLEARN_OT_send_to_site.bl_idname, icon="URL")

        results = current_results(context)
        if results:
            passed, total = summarize(results)
            layout.label(text=f"{passed} of {total} checks pass", translate=False)
            _draw_results(layout.box(), results, _room(context))


_TAB_TO_EDIT = re.compile(r"Tab (?:for|to enter) Edit Mode|press Tab,? (?:and )?then")
_IN_EDIT_MODE = "You are in Edit Mode already, so leave out the first Tab"


def _draw_results(layout, results: list[dict], room: float):
    """One entry for each check, first those that fail: a long list goes on under the edge of the window. Blender cuts a label that is too long, so the text is broken into lines of `room` pixels.

    Each line says that it is not for translation. Blender in another language would else change a line that is by chance one of its own
    words: "Head", the name of a bone, became "Kopf" in German.
    """
    said = set()
    for number, result in sorted(enumerate(results), key=lambda entry: entry[1]["ok"]):
        column = layout.column(align=True)
        first, *rest = _wrap(result["label"], room)
        row = column.row(align=True)
        row.label(text=first, icon="CHECKMARK" if result["ok"] else "ERROR", translate=False)
        for line in rest:
            column.label(text=line, icon="BLANK1", translate=False)
        if result["ok"]:
            continue
        # While an object is missing, every check of it says the same. Once is enough.
        detail, hint = ("" if text in said else text for text in (result["detail"], result["hint"]))
        said.update((detail, hint))
        for line in _wrap(detail, room):
            column.label(text=line, icon="BLANK1", translate=False)
        if result["has_place"]:
            button = column.row()
            button.label(text="", icon="BLANK1")
            button.operator(BLEARN_OT_show_me.bl_idname, icon="VIEWZOOM").number = number
            if show_me.last_shown and show_me.last_shown[0] == number:
                first, *rest = _wrap(show_me.last_shown[1], room)
                column.label(text=first, icon="RESTRICT_SELECT_OFF", translate=False)
                for line in rest:
                    column.label(text=line, icon="BLANK1", translate=False)
        # In Edit Mode, Tab would leave it, and the number keys after it would hide things.
        if bpy.context.mode.startswith("EDIT") and _TAB_TO_EDIT.search(hint):
            first, *rest = _wrap(_IN_EDIT_MODE, room)
            column.label(text=first, icon="EDITMODE_HLT", translate=False)
            for line in rest:
                column.label(text=line, icon="BLANK1", translate=False)
        for line in _wrap(hint, room):
            column.label(text=line, icon="BLANK1", translate=False)


def _room(context) -> float:
    """How many pixels a line of the results has for its text, at a UI scale of 1."""
    if context.region is None:
        return 260
    # The rest goes to the margins, the icon and the strip with the tabs.
    return max(80, context.region.width / context.preferences.system.ui_scale - 90)


def _wrap(text: str, room: float) -> list[str]:
    """Break a text into lines that fit, at the spaces, but not within a key combination such as Ctrl + Z or a size such as 0.05 m."""
    blf.size(0, 11)  # the size of Blender's own labels
    lines = []
    for word in re.findall(r"\S*\d (?:mm|cm|m|W|px)\b\S*|\S+(?:\s+\+\s+\S+)*", text):
        if lines and blf.dimensions(0, f"{lines[-1]} {word}")[0] <= room:
            lines[-1] += f" {word}"
        else:
            lines.append(word)
    return lines


class BlearnPreferences(bpy.types.AddonPreferences):
    bl_idname = __package__

    site_url: bpy.props.StringProperty(
        name="Site address",
        description="Leave empty to use the built-in address",
    )
    # The lesson of the last time, so that nobody has to look for it after a restart.
    lesson: bpy.props.StringProperty(options={"HIDDEN"})

    def draw(self, _context):
        self.layout.prop(self, "site_url")


_register_classes, _unregister_classes = bpy.utils.register_classes_factory(
    (
        BLEARN_OT_check,
        BLEARN_OT_show_me,
        BLEARN_OT_load_starter,
        BLEARN_OT_send_to_site,
        *LEVEL_MENUS,
        BLEARN_MT_lessons,
        BLEARN_PT_lesson,
        BlearnPreferences,
    )
)


def register():
    global _picked_lesson
    # Read the lessons first, so a broken one can't leave the add-on half registered.
    items = [(item["id"], _heading(item), "") for item in lessons.all_lessons()]
    _register_classes()
    # On WindowManager, not Scene, so it is not saved into the user's file.
    bpy.types.WindowManager.blearn_lesson = bpy.props.EnumProperty(
        name="Lesson",
        description="The lesson to check",
        items=items,
        update=_on_lesson_change,
    )
    bpy.app.handlers.load_post.append(_on_file_load)
    preferences = _preferences()
    # When Blender starts, it opens a file after this, and _on_file_load picks the lesson.
    if preferences and lessons.get_lesson(preferences.lesson):
        _picked_lesson = preferences.lesson
        bpy.context.window_manager.blearn_lesson = _picked_lesson


def unregister():
    global _picked_lesson
    if _on_file_load in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.remove(_on_file_load)
    del bpy.types.WindowManager.blearn_lesson
    _unregister_classes()
    _set_last_results(None)
    _picked_lesson = None
