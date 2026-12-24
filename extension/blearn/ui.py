"""The Blearn tab in the 3D viewport sidebar, its operators and preferences."""

import textwrap
import time
import tomllib
from pathlib import Path

import bpy

from . import lessons
from .checker import run_checks, summarize
from .result_link import make_payload, result_url

_MANIFEST = Path(__file__).with_name("blender_manifest.toml")
EXT_VERSION = tomllib.loads(_MANIFEST.read_text(encoding="utf-8"))["version"]

# The last Check. Memory only, so nothing is saved into the user's file.
_last_results: dict | None = None


def last_results() -> dict | None:
    """Return {"lesson_id", "results"} from the last Check, or None."""
    return _last_results


def _set_last_results(value: dict | None):
    global _last_results
    _last_results = value


def _on_lesson_change(window_manager, _context):
    if _last_results and _last_results["lesson_id"] != window_manager.blearn_lesson:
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
            names = list(source.objects)

        for obj in context.selected_objects:
            obj.select_set(False)
        for obj in target.objects:
            context.collection.objects.link(obj)
            obj.select_set(True)
            context.view_layer.objects.active = obj

        self.report({"INFO"}, _added_message(names, target.objects))
        return {"FINISHED"}


def _added_message(names: list[str], objects) -> str:
    """Say what was added. Blender renames an object whose name is taken."""
    parts = []
    for name, obj in zip(names, objects, strict=True):
        renamed = f' (the name "{name}" was already taken)' if obj.name != name else ""
        parts.append(f'"{obj.name}"{renamed}')
    return "Added " + ", ".join(parts)


class BLEARN_OT_send_to_site(bpy.types.Operator):
    """Open the Blearn site in your web browser with this result"""

    bl_idname = "blearn.send_to_site"
    bl_label = "Send to site"

    @classmethod
    def poll(cls, context):
        lesson = _selected_lesson(context)
        last = last_results()
        if lesson and last and last["lesson_id"] == lesson["id"]:
            return True
        cls.poll_message_set("Press Check my work first")
        return False

    def execute(self, context):
        payload = make_payload(
            _selected_lesson(context),
            last_results()["results"],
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
        last = last_results()
        results = last["results"] if last else []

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


def _draw_results(layout, results: list[dict], line_length: int):
    column = layout.column(align=True)
    for result in results:
        icon = "CHECKMARK" if result["ok"] else "ERROR"
        column.label(text=result["label"], icon=icon)
        if result["ok"]:
            continue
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
        BLEARN_OT_load_starter,
        BLEARN_OT_send_to_site,
        BLEARN_PT_lesson,
        BlearnPreferences,
    )
)


def register():
    _register_classes()
    # On WindowManager, not Scene, so it is not saved into the user's file.
    bpy.types.WindowManager.blearn_lesson = bpy.props.EnumProperty(
        name="Lesson",
        description="The lesson to check",
        items=[(item["id"], _heading(item), "") for item in lessons.all_lessons()],
        update=_on_lesson_change,
    )


def unregister():
    del bpy.types.WindowManager.blearn_lesson
    _unregister_classes()
    _set_last_results(None)
