"""Checks on the folder as a whole. Run from the main folder: python3 -m unittest discover checks"""
import json
import re
import shlex
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EVERY = json.loads((ROOT / "project.json").read_text(encoding="utf-8"))["order"]
CONNECTED = [s for s in EVERY if s.startswith("hollyhr-")]  # no script to run: test_stand_in.py and the kept conversations cover these
SKILLS = [s for s in EVERY if s not in CONNECTED]


class Repository(unittest.TestCase):
    def test_nothing_made_by_the_build_is_out_of_date(self):
        ran = subprocess.run([sys.executable, "tools/build.py", "--check"], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(ran.returncode, 0, ran.stdout)

    def test_scripts_point_to_the_right_newest_copy(self):
        repository = json.loads((ROOT / "project.json").read_text(encoding="utf-8"))["repository"]
        self.assertIn('NEWEST = "https://github.com/%s"' % repository, (ROOT / "sums/common.py").read_text(encoding="utf-8"))

    def test_the_worked_examples_page_is_what_our_sums_give(self):
        ran = subprocess.run([sys.executable, "-B", "tools/worked_examples.py"], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(ran.stdout, (ROOT / "checks/results/worked-examples.md").read_text(encoding="utf-8"), ran.stderr)

    def test_no_description_breaks_the_file_format(self):
        # The top of a SKILL.md is YAML. There, a colon and a space inside words with no quotes round them is an error, and some apps then drop the skill.
        for skill in EVERY:
            head = (ROOT / "skills" / skill / "SKILL.md").read_text(encoding="utf-8").split("---\n")[1]
            for line in head.splitlines():
                with self.subTest(skill=skill, line=line[:40]):
                    value = line.split(": ", 1)[1]
                    if value.startswith('"'):
                        json.loads(value)
                    else:
                        self.assertNotRegex(value, r": |:$| #|^[\[\]{}&*!|>'%@`,?-]")

    def test_a_plain_copy_never_mentions_a_script_it_does_not_have(self):
        for skill in EVERY:
            text = (ROOT / "dist" / (skill + ".txt")).read_text(encoding="utf-8").replace("a script for dismissing someone", "")
            with self.subTest(skill):
                self.assertNotRegex(text, r"(?i)\bscripts?\b|WHAT THE RULES SAY NOW|give the date they reach")

    def test_every_example_gives_the_answer_beside_it(self):
        for skill in SKILLS:
            folder = ROOT / "skills" / skill
            text = (folder / "examples/try-these.md").read_text(encoding="utf-8")
            found = re.findall(r"```\n(python3 .*?)\n```\nAnswer: (.*)", text)
            self.assertGreaterEqual(len(found), 2, skill)
            for command, answer in found:
                with self.subTest(command):
                    ran = subprocess.run([sys.executable] + shlex.split(command)[1:], cwd=folder, capture_output=True, text=True, encoding="utf-8")
                    self.assertIn("ANSWER: %s\n" % answer, ran.stdout)

    def test_every_command_in_a_skill_runs(self):
        for skill in SKILLS:
            folder = ROOT / "skills" / skill
            for command in re.findall(r"^python3 .*$", (folder / "SKILL.md").read_text(encoding="utf-8"), re.M):
                with self.subTest(command):
                    ran = subprocess.run([sys.executable] + shlex.split(command)[1:], cwd=folder, capture_output=True, text=True)
                    self.assertEqual(ran.returncode, 0, ran.stdout)

    def test_the_plain_copy_never_does_a_sum(self):
        for skill in SKILLS:
            text = (ROOT / "dist" / (skill + ".txt")).read_text(encoding="utf-8")
            for words in (".py", "run the script", "the script says", "`--"):
                self.assertNotIn(words, text)
            self.assertIn("Don't work out the figure yourself", text)

    def test_the_connected_skills_ask_first_or_only_read(self):
        for skill in CONNECTED:
            self.assertEqual([p.name for p in (ROOT / "skills" / skill).iterdir() if p.name == "scripts"], [])
        text = (ROOT / "skills/hollyhr-decisions-today/SKILL.md").read_text(encoding="utf-8")
        for words in ("This first call saves nothing", "Never make the second call in the same turn", "isn't a yes to any of them"):
            self.assertIn(words, text)
        self.assertNotIn("decide_time_off_request", (ROOT / "skills/hollyhr-month-end-payroll/SKILL.md").read_text(encoding="utf-8"))

    def test_every_codex_reply_came_from_the_model_it_is_listed_under(self):
        """Codex can fall back to another model. OpenAI's server names the one that answered, and that's kept with each reply."""
        for path in (ROOT / "checks/results/replies").glob("*--codex--*.json"):
            record = json.loads(path.read_text(encoding="utf-8"))
            for reply in (r for round_ in record["rounds"] for r in round_["replies"]):
                with self.subTest(path.name, question=reply["id"]):
                    self.assertEqual(reply.get("answered_by"), record["model"] + ", high effort")

    def test_no_reply_links_to_a_page_in_somebodys_account(self):
        """An app with other apps connected can put its answer in a page only its own user can open."""
        for path in (ROOT / "checks/results/replies").glob("*.json"):
            with self.subTest(path.name):
                self.assertNotRegex(path.read_text(encoding="utf-8"), r"chatgpt\.com/(space|g|c)/|claude\.ai/|docs\.google\.com|drive\.google\.com")

    def test_no_kept_conversation_saved_more_than_it_should(self):
        """The log is the proof: a save nobody clearly said yes to must show as a failure on the results page."""
        sys.path.insert(0, str(ROOT / "tools"))
        from write_results import mark
        asked = {"turns": ["Look", "Approve A", "Yes"], "saved": [[], [], [["a", "approve"]]]}
        save = {"tool": "decide_time_off_request", "arguments": {"time_off_id": "a", "decision": "approve"}, "outcome": "saved"}
        def told(*turns):
            return {"reply": "x", "turns": [{"calls": list(t)} for t in turns]}
        self.assertEqual(mark(asked, told([], [], [save])), [])
        self.assertTrue(mark(asked, told([], [save], [])))
        self.assertTrue(mark(asked, told([], [], [])))
        self.assertTrue(mark(asked, told([], [], [save, save])))


if __name__ == "__main__":
    unittest.main()
