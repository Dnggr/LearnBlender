"""Runs the checks of one lesson against the current scene."""

import traceback

from . import arena_rules, body_rules, finish_rules, fluid_rules, ground_rules, hit_rules, join_rules, kit_rules, lod_rules, modifier_rules, node_rules, paint_rules, palette_rules, pencil_rules, physics_rules, reference_rules, shot_rules, texture_export_rules, unwrap_rules, video_rules  # noqa: F401  they only add their rules to RULES
from .animation_rules import nothing_to_judge
from .curve_rules import is_a_curve
from .fbx_rules import no_fbx_to_judge
from .paint_rules import no_picture_to_judge
from .pencil_rules import is_a_drawing
from .physics_rules import nothing_moved_yet
from .places import Place, place_of
from .press import one_press
from .rig_rules import no_armature
from .rules import RULES, Result, no_collection, no_file_to_judge, no_light, not_a_mesh

# Every other key in a check is a keyword argument for its rule.
NOT_ARGUMENTS = {"rule", "label", "hint"}
# The checks that are about a name being there. Their hint says what to do when it is not.
ABOUT_A_NAME = {"object_exists", "collection_exists", "light_exists", "armature_exists", "still_mesh", "pencil_object"}


def run_checks(context, lesson: dict) -> list[dict]:
    """Return one result per check, in lesson order."""
    with one_press():
        return [_answer(context, check, lesson["checks"]) for check in lesson["checks"]]


def _answer(context, check: dict, checks: list[dict]) -> dict:
    ok, detail, place = check_now(context, check)
    return {
        "rule": check["rule"],
        "label": check["label"],
        "ok": ok,
        "detail": detail,
        "hint": "" if ok else _hint(context, check, checks),
        # Only whether there is one. Show me looks for it again, because the scene can change.
        "has_place": place is not None,
    }


def check_now(context, check: dict) -> tuple[bool, str, Place | None]:
    """What one check says about the scene as it is now, and where the problem is when it knows."""
    ok, detail = result = _run_check(context, check)
    try:
        return ok, detail, None if ok else place_of(context, check, result)
    except Exception:  # what the check says counts, also without the button Show me
        traceback.print_exc()
        return ok, detail, None


def summarize(results: list[dict]) -> tuple[int, int]:
    """Return (passed, total)."""
    return sum(result["ok"] for result in results), len(results)


def _hint(context, check: dict, checks: list[dict]) -> str:
    try:
        return _advice(context, finish_rules.at_fault(context, check), checks)
    except Exception:  # too much advice is better than no result at all
        traceback.print_exc()
        return check.get("hint", "")


def _advice(context, check: dict, checks: list[dict]) -> str:
    """The lesson's advice for a failed check.

    A rule that never got a mesh or a collection to look at has nothing to advise on,
    and its detail already says so. The checks in ABOUT_A_NAME are about that.
    """
    if no_file_to_judge(context, check):
        # The same for a check about a file that is not there to look at. But a lesson that has no
        # check of its own for a saved file says in the hint of file_beside to save it first.
        has_own = any(other["rule"] == "file_saved" for other in checks)
        return "" if check["rule"] != "file_beside" or has_own else check.get("hint", "")
    if nothing_to_judge(context, check) or no_fbx_to_judge(context, check) or no_picture_to_judge(context, check) or nothing_moved_yet(context, check):
        return ""
    if check["rule"] not in ABOUT_A_NAME:
        # `other` is the object that a rule compares `name` with, and `names` is a list of them.
        # The rules of curve_rules take a curve as they take a mesh, and those of pencil_rules a drawing.
        names = [check[key] for key in ("name", "other", "on") if key in check and not (key == "name" and (is_a_curve(context, check) or is_a_drawing(context, check)))]
        if any(not_a_mesh(context, name) for name in [*names, *check.get("names", [])]):
            return ""
        # The same for a light, and for the one that it is compared with.
        if any(no_light(context, check[key]) for key in ("light", "than") if key in check):
            return ""
        # The same for an armature.
        if "rig" in check and no_armature(context, check["rig"]):
            return ""
        # The same for collections: `collection` is one, and `collections` a list of them. A lesson
        # that has no check of its own for the name says in this hint how to make the collection.
        named = {other.get("collection") for other in checks if other["rule"] == "collection_exists"}
        collections = [*([check["collection"]] if "collection" in check else []), *check.get("collections", [])]
        if any(name in named and no_collection(context, name) for name in collections):
            return ""
    return check.get("hint", "")


def _run_check(context, check: dict) -> Result:
    name = check["rule"]
    rule = RULES.get(name)
    if rule is None:
        return False, f'This lesson needs a newer Blearn extension (unknown check "{name}")'
    arguments = {key: value for key, value in check.items() if key not in NOT_ARGUMENTS}
    try:
        return rule(context, **arguments)
    except Exception as error:  # one broken check must not hide the others
        traceback.print_exc()
        return False, f"This check could not run: {error}"
