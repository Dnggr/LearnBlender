"""Tests for the proof of Unity's Animator window in solutions/animator.py, on lesson 8-04."""

import contextlib
import copy
import io
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "solutions"))

import animator  # noqa: E402

LESSON = json.loads((ROOT / "lessons/8-04-fighter-in-unity.json").read_text(encoding="utf-8"))
SCRIPT = (ROOT / "lessons/assets/8-04-fighter-in-unity/FighterMove.cs").read_text(encoding="utf-8")


class AnimatorProof(unittest.TestCase):
    def refuses(self, words, work):
        said = io.StringIO()
        with contextlib.redirect_stderr(said), self.assertRaises(SystemExit):
            work()
        self.assertIn(words, said.getvalue())

    def changed(self, step_id, change):
        lesson = copy.deepcopy(LESSON)
        change(next(step for step in lesson["steps"] if step["id"] == step_id))
        return lambda: animator.assert_animator(lesson)

    def test_the_lesson_and_its_script(self):
        controller, _ = animator.assert_animator(LESSON)
        animator.assert_plays(controller, SCRIPT)
        self.assertEqual(controller.clips, {"Idle": "Rig|Idle", "Walk": "Rig|Walk", "Attack": "Rig|Attack", "Hit": "Rig|Hit"})

    def test_a_picture_that_is_not_what_the_text_makes(self):
        self.refuses("step s7: arrows", self.changed("s7", lambda step: step["animator"]["arrows"][0].update(to="Hit")))
        self.refuses("step s9: arrows", self.changed("s9", lambda step: step["animator"]["arrows"].pop(0)))
        self.refuses("step s6: parameters", self.changed("s6", lambda step: step["animator"]["parameters"][1].update(kind="Bool")))
        self.refuses("step s5: point", self.changed("s5", lambda step: step["animator"].update(point=["plus"])))
        self.refuses("step s4: states", self.changed("s4", lambda step: step.update(text=step["text"].replace("Hit", "Stagger"))))
        self.refuses("step s7 changes the Animator", self.changed("s7", lambda step: step.pop("animator")))

    def test_an_inspector_that_is_not_that_of_the_arrow(self):
        row = lambda step, label: next(row for row in step["panel"]["rows"] if label in row.values())  # noqa: E731
        self.refuses("step s8: Has Exit Time", self.changed("s8", lambda step: row(step, "Has Exit Time").update(tick=True)))
        self.refuses("step s9: Conditions", self.changed("s9", lambda step: row(step, "Walking").update({"is": "true"})))
        self.refuses("step s10: Transition Duration", self.changed("s10", lambda step: step.update(text=step["text"].replace("0.1", "0.2"))))
        self.refuses("step s12: the arrow", self.changed("s12", lambda step: step["panel"].update(of="Hit -> Walk")))

    def test_an_animator_that_does_not_do_what_the_script_needs(self):
        controller, _ = animator.assert_animator(LESSON)
        for index, arrow in enumerate(controller.arrows):
            broken = copy.deepcopy(controller)
            del broken.arrows[index]
            with self.subTest(gone=arrow):
                self.refuses("after ", lambda: animator.assert_plays(broken, SCRIPT))
        self.refuses("the Triggers of the script", lambda: animator.assert_plays(controller, SCRIPT.replace('SetTrigger("Hit")', 'SetTrigger("Stagger")')))
        self.refuses("the states ['Strike']", lambda: animator.assert_plays(controller, SCRIPT.replace('Plays("Attack")', 'Plays("Strike")')))
        self.refuses("in the comment", lambda: animator.assert_plays(controller, SCRIPT.replace("Idle, Walk, Attack, Hit", "Idle, Walk")))


if __name__ == "__main__":
    unittest.main()
