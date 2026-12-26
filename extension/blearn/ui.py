"""The Blearn tab in the 3D viewport sidebar, its operators and preferences."""

import textwrap
import time
import tomllib
from pathlib import Path

import bpy
from bpy.app.handlers import persistent
from mathutils import Vector

from . import lessons
from .checker import run_checks, summarize
from .result_link import make_payload, result_url
from .show_me import BLEARN_OT_show_me

_MANIFEST = Path(__file__).with_name("blender_manifest.toml")
EXT_VERSION = tomllib.loads(_MANIFEST.read_text(encoding="utf-8"))["version"]

# The last Check. Memory only, so nothing is saved into the user's file.
_last_results: dict | None = None


def current_results(context) -> list[dict] | None:
    """Return the last Check's results if they are for the selected lesson."""
    if _last_results and _last_results["lesson_id"] == context.window_manager.blearn_lesson:
        return _last_results["results"]
    return None


def _set_last_results(value: dict | None):
    global _last_results
    _last_results = value


def _on_lesson_change(window_manager, _context):
    if _last_results and _last_results["lesson_id"] != window_manager.blearn_lesson:
        _set_last_results(None)


@persistent  # without this, Blender drops the handler when a file is opened
def _on_file_load(*_args):
    """Results describe the file they were checked in, not the one just opened."""
    _set_last_results(None)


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
        results = run_checks(context, lesson)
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
        return lesson is not None and lessons.starter_path(lesson) is not None

    def execute(self, context):
        path = lessons.starter_path(_selected_lesson(context))
        if context.mode != "OBJECT":
            bpy.ops.object.mode_set(mode="OBJECT")
        with bpy.data.libraries.load(str(path), link=False) as (source, target):
            target.objects = source.objects
            # Clips that no object plays right now. The others come with their object.
            target.actions = source.actions
            names = list(source.objects)

        for obj in context.selected_objects:
            obj.select_set(False)
        for obj in target.objects:
            context.collection.objects.link(obj)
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
            self.report({"WARNING"}, f"{added}, {_covered_message(covering)}")
        else:
            self.report({"INFO"}, added)
        return {"FINISHED"}


def _added_message(names: list[str], objects) -> str:
    """Say what was added. Blender renames an object whose name is taken."""
    parts = []
    for name, obj in zip(names, objects, strict=True):
        renamed = f' (the name "{name}" was already taken)' if obj.name != name else ""
        parts.append(f'"{obj.name}"{renamed}')
    return "Added " + ", ".join(parts)


def _covered_message(covering: list[str]) -> str:
    names = " or ".join(f'"{name}"' for name in covering)
    return (
        f"but it may be hidden inside {names}. To delete an object you don't need, "
        "click it in the viewport and press Delete"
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


class BLEARN_PT_lesson(bpy.types.Panel):
    bl_label = "Blearn"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Blearn"

    def draw(self, context):
        layout = self.layout
        layout.prop(context.window_manager, "blearn_lesson", text="")
        lesson = _selected_lesson(context)
        if lesson is None:
            return
        results = current_results(context)

        header = layout.row()
        header.label(text=f"Lesson {_heading(lesson)}")
        if results:
            passed, total = summarize(results)
            score = header.row()
            score.alignment = "RIGHT"
            score.label(text=f"{passed} / {total}")
            _draw_results(layout.box(), results, _line_length(context))

        buttons = layout.column()
        buttons.operator(BLEARN_OT_load_starter.bl_idname, icon="IMPORT")
        buttons.operator(BLEARN_OT_check.bl_idname, icon="VIEWZOOM")
        buttons.operator(BLEARN_OT_send_to_site.bl_idname, icon="URL")


# How many characters the button Show me is wide, with its margins.
_BUTTON_LENGTH = 12


def _draw_results(layout, results: list[dict], line_length: int):
    column = layout.column(align=True)
    for number, result in enumerate(results):
        icon = "CHECKMARK" if result["ok"] else "ERROR"
        row = column.row(align=True)
        row.label(text=result["label"], icon=icon)
        if result["ok"]:
            continue
        if result["has_place"]:
            # Beside a long label in a narrow panel it would leave no room to read the label.
            if len(result["label"]) + _BUTTON_LENGTH > line_length:
                row = column.row(align=True)
            button = row.row()
            button.alignment = "RIGHT"
            button.operator(BLEARN_OT_show_me.bl_idname).number = number
        for text in (result["detail"], result["hint"]):
            for line in textwrap.wrap(text, line_length):
                column.label(text=line, icon="BLANK1")


def _line_length(context) -> int:
    """Characters that fit on one line. Blender labels do not wrap by themselves."""
    region = context.region
    if region is None:
        return 40
    width = region.width / context.preferences.system.ui_scale
    # About 80 px go to margins, the icon and the tab strip, 6.5 px to a character.
    return max(16, int((width - 80) / 6.5))


class BlearnPreferences(bpy.types.AddonPreferences):
    bl_idname = __package__

    site_url: bpy.props.StringProperty(
        name="Site address",
        description="Leave empty to use the built-in address",
    )

    def draw(self, _context):
        self.layout.prop(self, "site_url")


_register_classes, _unregister_classes = bpy.utils.register_classes_factory(
    (
        BLEARN_OT_check,
        BLEARN_OT_show_me,
        BLEARN_OT_load_starter,
        BLEARN_OT_send_to_site,
        BLEARN_PT_lesson,
        BlearnPreferences,
    )
)


def register():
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


def unregister():
    if _on_file_load in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.remove(_on_file_load)
    del bpy.types.WindowManager.blearn_lesson
    _unregister_classes()
    _set_last_results(None)
