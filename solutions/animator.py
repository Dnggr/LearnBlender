"""Proves the pictures of Unity's Animator window in lesson 8-04, without Unity.

`Controller` is a small stand-in for an Animator Controller. It reads the text of each step and does what it says, and the
picture of the step must be what comes out, with a ring round what the step made. Then the last one must do what the
script asks of it. How the window looks is from Unity's manual, and nothing here proves it.
"""

import re

import common

ANY = "Any State"


class Controller:
    def __init__(self):
        self.states, self.parameters, self.arrows = [], None, []
        self.clips = {}  # the clip in each state, by the name of the state
        self.made, self.spots = [], []

    # What the texts say. Each pattern has the method that does it, and its groups are the arguments.

    def drag(self, names):
        for name in re.findall(r"Rig\|\w+", names):
            self.states.append(name)
            self.clips[name] = name
            self.made.append(name)

    def rename(self, names):
        new = re.findall(r"\w+", names.replace(" and ", " "))
        self.clips = {name: self.clips[old] for old, name in zip(self.states, new, strict=True)}
        self.states, self.made = new, list(new)

    def open_parameters(self):
        self.parameters = {}
        self.spots.append("Parameters")

    def parameter(self, kind, name):
        self.parameters[name] = kind
        self.made.append((name,))
        if "plus" not in self.spots:
            self.spots.append("plus")

    def arrow(self, start, end):
        # As Unity makes it: AddAnyStateTransition in its C# source turns Has Exit Time off, and a state's own arrow has it on.
        self.arrows.append({"from": start, "to": end, **({} if start == ANY else {"exit": True})})
        self.click()
        if start == ANY:
            self.spots.append(ANY)

    def two_arrows(self, first, first_end, second, second_end):
        self.arrow(first, first_end)
        self.arrow(second, second_end)

    def click(self):
        self.made.append((self.arrows[-1]["from"], self.arrows[-1]["to"]))

    def exit_off(self):
        self.arrows[-1].pop("exit", None)

    def condition(self, name, value=None):
        self.arrows[-1]["when"] = name
        if value:
            self.arrows[-1]["is"] = value == "true"

    RULES = [
        (r"Drag (Rig\|\w+ )into the Animator window", drag),
        (r"[Tt]hen drag ((?:Rig\|\w+(?:, | and )?)+)", drag),
        (r"type a short name at the top of the Inspector: ([\w, ]+)\.", rename),
        (r"open the tab Parameters", open_parameters),
        (r"choose (Bool|Trigger) and name it (\w+)", parameter),
        (r"one more (Bool|Trigger) with the name (\w+)", parameter),
        (r"Right-click (?:the box )?(Any State|\w+), choose Make Transition and click (\w+)", arrow),
        (r"Make (?:an arrow|the arrow back,) from (Any State|\w+) to (\w+)(?=[:,])", arrow),
        (r"Make an arrow from (\w+) to (\w+) and one from (\w+) to (\w+)\.", two_arrows),
        (r"^In the Inspector, turn Has Exit Time off", lambda self: (self.click(), self.exit_off())),
        (r": Has Exit Time off", exit_off),
        (r"Under Conditions, click the plus and choose (\w+)(?: and (true|false))?", condition),
        (r"the condition (\w+)(?: is (true|false))?", condition),
    ]

    def follow(self, text):
        """Do what a step says, in the order in which it says it."""
        self.made, self.spots = [], []
        found = [(match.start(), index, match) for index, (pattern, _) in enumerate(self.RULES) for match in re.finditer(pattern, text)]
        for _, index, match in sorted(found, key=lambda one: one[:2]):
            self.RULES[index][1](self, *match.groups())

    def picture(self) -> dict:
        """What the page must show after the last step that was followed."""

        def ring(part, key):
            return {**part, "point": True} if key in self.made else part

        shown = {"states": [ring({"name": name}, name) for name in self.states]}
        if self.parameters is not None:
            shown["parameters"] = [ring({"name": name, "kind": kind}, (name,)) for name, kind in self.parameters.items()]
        if self.arrows:
            shown["arrows"] = [ring(dict(arrow), (arrow["from"], arrow["to"])) for arrow in self.arrows]
        if self.spots:
            shown["point"] = self.spots
        return shown

    def play(self, state, on=(), over=False):
        """The state that comes next. `on` holds the parameters that are on, and `over` says that the clip is at its end. The arrows of Any State come first."""
        for arrow in sorted(self.arrows, key=lambda arrow: arrow["from"] != ANY):
            kept = "when" not in arrow or (arrow["when"] in on) == arrow.get("is", True)
            if arrow["from"] in (ANY, state) and kept and (over or not arrow.get("exit")):
                return arrow["to"]
        return state


def _expect(what, found, wanted):
    if found != wanted:
        common.fail(f"{what}: found {found}, expected {wanted}")


def _inspector(step, controller, where):
    """The rows of the Inspector must be those of the arrow or the state that its step made."""
    panel = step["panel"]
    rows = {row.get("label"): row for row in panel["rows"] if row.get("label")}
    if "typed" in panel["rows"][0]:
        first = controller.states[0]
        _expect(f"{where}: the name and the clip", (panel["rows"][0]["typed"], rows["Motion"]["object"]), (first, controller.clips[first]))
        return
    arrow = next(arrow for arrow in controller.arrows if (arrow["from"], arrow["to"]) in controller.made)
    _expect(f"{where}: the arrow in the Inspector", panel["of"], f"{arrow['from'].replace(' ', '')} -> {arrow['to']}")
    _expect(f"{where}: Has Exit Time", rows["Has Exit Time"]["tick"], arrow.get("exit", False))
    said = re.search(r"Transition Duration (?:to )?([\d.]*\d)", step["text"])
    _expect(f"{where}: Transition Duration", rows["Transition Duration (s)"]["number"], said and said[1])
    wanted = [(arrow["when"], None if "is" not in arrow else str(arrow["is"]).lower())] if "when" in arrow else []
    _expect(f"{where}: Conditions", [(row["menu"], row.get("is")) for row in panel["rows"] if "menu" in row], wanted)


def assert_animator(lesson: dict) -> tuple[Controller, str]:
    """Every picture of the Animator window, and of the Inspector beside it, against what the texts up to that step say."""
    controller, count, panels = Controller(), 0, 0
    for step in lesson["steps"]:
        controller.follow(step["text"])
        if "animator" not in step:
            if controller.made or controller.spots:
                common.fail(f"step {step['id']} changes the Animator and does not show it")
            continue
        count += 1
        where = f"step {step['id']}"
        shown, wanted = step["animator"], controller.picture()
        for key in ("states", "parameters", "arrows", "point"):
            _expect(f"{where}: {key} of the Animator", shown.get(key), wanted.get(key))
        if "panel" in step:
            panels += 1
            _inspector(step, controller, where)
    return controller, f"{count} pictures of the Animator window and {panels} of the Inspector are what the texts make"


def assert_transforms(lesson: dict) -> str:
    """The numbers under Transform in the Inspector must be those that the text of the step says, and no line that it names may be left out."""
    count = 0
    for step in lesson["steps"]:
        rows = {row["label"]: row for row in step.get("panel", {}).get("rows", ()) if "xyz" in row}
        said = {}
        for label in ("Position", "Rotation", "Scale") if step["mode"] == "unity" else ():
            number = r"(-?\d+(?:\.\d+)?)"
            all_three = re.search(rf"{label}\b[^.]*? (?:to|be|is) {number}, {number}, {number}", step["text"])
            one = re.search(rf"{label}(?: ([XYZ]))? (?:to|is)(?: about)? {number}(?!, )", step["text"])
            if all_three:
                said[label] = list(all_three.groups())
            elif one:
                said[label] = [one[2] if one[1] in (None, axis) else "0" for axis in "XYZ"]
        shown = {label: row["xyz"] for label, row in rows.items() if row.get("point")}
        _expect(f"step {step['id']}: the numbers with a ring under Transform", shown, said)
        count += len(said)
    if not count:
        common.fail("no step has numbers for Transform")
    return f"{count} lines under Transform in the Inspector are what the texts say"


def assert_plays(controller: Controller, script: str) -> str:
    """The states and the parameters are those of the script, and each state is reached and left as the script needs it."""
    code = re.sub(r"//.*", "", script)
    named = lambda call: sorted(set(re.findall(rf'{call}\("(\w+)"', code)))  # noqa: E731
    of_kind = lambda kind: sorted(name for name, one in controller.parameters.items() if one == kind)  # noqa: E731
    _expect("the Bool of the script", named("SetBool"), of_kind("Bool"))
    _expect("the Triggers of the script", named("SetTrigger"), of_kind("Trigger"))
    missing = set(named("Plays")) - set(controller.states)
    if missing:
        common.fail(f"the script asks for the states {sorted(missing)}, which the Animator does not have")
    # The comment at its top tells the learner what to make.
    _expect("the states in the comment of the script", re.search(r"the states +([\w, ]+)", script)[1].split(", "), controller.states)
    _expect("the parameters in the comment of the script", dict(re.findall(r"(\w+) \((Bool|Trigger)\)", script)), controller.parameters)

    # What must come after what: the state, the parameters that are on, whether its clip is over, and the next state.
    walk = {"Walking"}
    for state, on, over, wanted in [
        ("Idle", (), True, "Idle"),
        ("Idle", walk, False, "Walk"),
        ("Walk", walk, True, "Walk"),
        ("Walk", (), False, "Idle"),
        *((state, {name, *more}, False, name) for state in ("Idle", "Walk") for name in ("Attack", "Hit") for more in ((), walk)),
        ("Attack", {"Hit"}, False, "Hit"),
        # While they play, the script keeps Walking off and sends no Attack.
        *((state, (), False, state) for state in ("Attack", "Hit")),
        *((state, (), True, "Idle") for state in ("Attack", "Hit")),
    ]:
        _expect(f"after {state} with {sorted(on)} on{' at the end of its clip' if over else ''}", controller.play(state, on, over), wanted)
    return f"the script finds its states and parameters, and all of {', '.join(controller.states)} are reached and left as it needs"


def script_rows(script: str) -> dict:
    """What Unity's Inspector shows of a script: its name and its public numbers, with a space before each capital letter."""
    spaced = lambda name: re.sub(r"(?<=[a-z])(?=[A-Z])", " ", name[0].upper() + name[1:])  # noqa: E731
    return {"title": f"{spaced(re.search(r'class (\w+)', script)[1])} (Script)", **{spaced(name): f"{float(value):g}" for name, value in re.findall(r"public float (\w+) = ([\d.]+)f", script)}}
