"""Runs the checks of one lesson against the current scene."""

from .rules import RULES, Result, no_file_to_judge, not_a_mesh

# Every other key in a check is a keyword argument for its rule.
NOT_ARGUMENTS = {"rule", "label", "hint"}


def run_checks(context, lesson: dict) -> list[dict]:
    """Return one result per check, in lesson order."""
    results = []
    for check in lesson["checks"]:
        ok, detail = _run_check(context, check)
        results.append(
            {
                "rule": check["rule"],
                "label": check["label"],
                "ok": ok,
                "detail": detail,
                "hint": "" if ok else _hint(context, check),
            }
        )
    return results


def summarize(results: list[dict]) -> tuple[int, int]:
    """Return (passed, total)."""
    return sum(result["ok"] for result in results), len(results)


def _hint(context, check: dict) -> str:
    """The lesson's advice for a failed check.

    A rule that never got a mesh to look at has nothing to advise on, and its
    detail already says so. object_exists is the check that is about that.
    """
    if no_file_to_judge(context, check):
        # The same for a check about a file that is not there to look at.
        return ""
    if check["rule"] != "object_exists":
        # `other` is the object that a rule compares `name` with, and `names` is a list of them.
        names = [check[key] for key in ("name", "other") if key in check]
        if any(not_a_mesh(context, name) for name in [*names, *check.get("names", [])]):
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
        return False, f"This check could not run: {error}"
