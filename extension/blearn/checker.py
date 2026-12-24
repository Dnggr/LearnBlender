"""Runs the checks of one lesson against the current scene."""

from .rules import RULES, Result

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
                "hint": check.get("hint", ""),
            }
        )
    return results


def summarize(results: list[dict]) -> tuple[int, int]:
    """Return (passed, total)."""
    return sum(result["ok"] for result in results), len(results)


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
