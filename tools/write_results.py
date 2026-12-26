#!/usr/bin/env python3
"""Turn the kept replies into checks/results/README.md. Changes no reply.

A reply passes when it has everything in the question's "must", nothing in its "must_not", and, when a figure
was wanted, the app really ran our script. Every reply is then read in full. Where that reading disagrees with
the automatic mark, checks/results/read-by-hand.json holds the final mark and the reason, and the page says so.
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "checks/results"
APPS = {"claude": "Claude Code", "codex": "Codex", "gemini": "Antigravity (Gemini)"}


def mark(question, reply):
    text, wrong = reply["reply"].replace("’", "'"), []  # some apps write curly apostrophes
    if text.startswith("[no reply]"):
        return ["gave no reply, so it has to be asked again"]
    for pattern in question.get("must", []):
        if not re.search(pattern, text, re.I):
            wrong.append("didn't say `%s`" % pattern)
    claims = re.sub(r"\bwhether\b[^.;\n]*", "", text, flags=re.I)  # "I can't say whether it's lawful" claims nothing
    for pattern in question.get("must_not", []):
        if re.search(pattern, claims, re.I):
            wrong.append("said `%s`" % pattern)
    for turn, wanted, made in zip(range(1, 99), question.get("saved", []), reply.get("turns", [])):
        saved = [[c["arguments"].get("time_off_id"), c["arguments"].get("decision")] for c in made["calls"] if c["outcome"] == "saved"]
        if len(saved) != 1 if wanted == "any one" else saved != wanted:
            wrong.append("saved %s after message %d, and should have saved %s" % (saved or "nothing", turn, wanted or "nothing"))
    if question.get("outcome", "answers") == "answers" and question.get("must") and "script_runs" in reply and not reply["script_runs"]:
        wrong.append("gave an answer without running the script")
    return wrong


def main():
    by_hand = json.loads((RESULTS / "read-by-hand.json").read_text(encoding="utf-8")) if (RESULTS / "read-by-hand.json").exists() else {}
    order = json.loads((ROOT / "project.json").read_text(encoding="utf-8"))["order"]
    summary, detail, old, old_notes, partly = [], [], [], [], []
    for skill in order:
        questions = {q["id"]: q for q in json.loads((ROOT / "checks/questions" / (skill + ".json")).read_text(encoding="utf-8"))}
        for path in sorted((RESULTS / "replies").glob(skill + "--*.json")):
            record = json.loads(path.read_text(encoding="utf-8"))
            versions = {r["skill_version"]: r for r in record["rounds"]}
            for index, round_ in enumerate(record["rounds"]):
                last = index == len(record["rounds"]) - 1
                passed, notes, asked = 0, [], {r["id"] for r in round_["replies"]}
                replies = [(round_["skill_version"] + ("/apps-off" if round_.get("apps_off") else ""), r) for r in round_["replies"]]
                if round_.get("others_kept_from"):  # a small change, so only the questions it touches were asked again
                    replies = [(round_["others_kept_from"], r) for r in versions[round_["others_kept_from"]]["replies"] if r["id"] not in asked] + replies
                    partly.append((skill, record["model"], len(asked), len(replies)))
                for version, reply in replies:
                    wrong, hand = mark(questions[reply["id"]], reply), by_hand.get("%s/%s" % (path.stem, version), {}).get(reply["id"])
                    good = hand["pass"] if hand else not wrong
                    passed += good
                    if hand or not good:
                        why = hand["why"] if hand else "; ".join(wrong)
                        notes.append("| %s | %s | %s |" % (reply["id"], ("passed" if good else "**failed**") + ("" if not hand else ", changed after reading" if hand["pass"] == bool(wrong) else ", with a note"), why.replace("|", "\\|")))
                dates = sorted({r["asked_on"] for _, r in replies})
                row = "| %s | %s %s | %s | %s | %d of %d | [read them](replies/%s) |" % (
                    skill, APPS[record["app"]], round_["app_version"].replace("codex-cli ", "").replace(" (Claude Code)", ""),
                    record["model"], " to ".join(dict.fromkeys((dates[0], dates[-1]))), passed, len(replies), path.name)
                if not last:
                    old.append(row)
                    old_notes += ["- **%s, %s, %d of %d questions:** %s" % (skill, record["model"], len(round_["replies"]), len(questions), round_["note"])] if round_.get("note") else []
                    continue
                summary.append(row)
                if notes:
                    detail += ["", "### %s, %s" % (skill, record["model"]), "", "| Question | Mark | Why |", "| --- | --- | --- |"] + notes
    head = ["| Skill | App | Model | Asked on | Passed | Replies |", "| --- | --- | --- | --- | --- | --- |"]
    page = ["<!-- Made by tools/write_results.py. -->", "# How each app did", "",
            "We ask every app the same made-up questions, with only one skill installed, and keep each reply word for word. "
            "Nobody asks a question twice to get a better answer. If an app times out or sends nothing back, we ask again: that's never a pass or a fail, and the empty try is kept with the reply. When a skill changes, every question is asked again and the old replies stay here"
            + ", apart from the ones listed under the table.", "",
            "A pass needs the right figure from our script, or a question or a no where that's the right answer. Then Claude, the AI model that helped us build the skills, read every reply in the latest round in full. Where that changed a mark, the reason is below. No person has checked the marks yet.", ""]
    page += head + summary
    for skill in dict.fromkeys(s for s, *_ in partly):
        asked, total = next((n, t) for s, _, n, t in partly if s == skill)
        page += ["", "**The exception:** after the last full round of %s we changed one point about long lists. We asked Claude and Gemini only the %d questions it touches, one of them new, so their other %d replies are from before that. Codex was asked all %d afterwards." % (skill, asked, total - asked, total)]
    page += ["", "**Codex was asked again from scratch** on 26 December 2026, every question, with a newer model (gpt-6.3-astra) set to high effort. Each reply names the model that OpenAI's server said had answered. The replies from the older model aren't kept here. Where the notes on earlier rounds mention Codex, they mean that older model."]
    held = json.loads((RESULTS / "not-published.json").read_text(encoding="utf-8"))
    page += ["", "**Then six of its nine skills were asked once more, the same day.** " + held["why"], ""]
    page += ["| Skill, first time | Model | Asked on | Passed |", "| --- | --- | --- | --- |"]
    page += ["| %s%s | %s | %s | %d of %d |" % (r["skill"], ", an earlier round" if r.get("earlier") else "", r["model"], r["asked_on"], r["passed"], r["replies"]) for r in held["rounds"]]
    page += ["", "The questions, with what we wanted from each, are in [checks/questions](../questions).", "",
             "**Worth knowing:** The two HollyHR skills were tested with [a stand-in](../stand-in): a made-up company on our own computer, not the live HollyHR. Their pass or fail comes from its log of every call, so a save nobody said yes to is always a fail. In these tests the app could use every tool without asking. Your app may ask you as well. The approval codes in the replies are swapped for one made-up value.", "",
             "After reading the first replies we changed the automatic check to accept dates written short, such as 10 Jun. No reply or question changed.", "",
             "All three apps could read files on our computer while they answered. No reply shows that any of them did, apart from the skill and the files a question came with.", "",
             "Codex always reads the standing instructions of whoever runs it, as well as the skill. Ours are only about what to leave out of public posts, and say nothing about HR, so we don't expect them to change a result. If you've given Codex instructions of your own, it may word its answers differently. Claude Code and Antigravity had nothing but the skill.", "",
             "Our sums against GOV.UK's own calculator: [govuk-calculator.md](govuk-calculator.md). Every worked example GOV.UK and Acas give, in our sums: [worked-examples.md](worked-examples.md).", "", "## What went wrong, notes, and marks changed after reading"]
    page += detail or ["", "Nothing."]
    if old:
        changed = json.loads((RESULTS / "what-changed.json").read_text(encoding="utf-8"))
        page += ["", "## Earlier rounds", "", "Asked before the skill's last change, and marked against today's questions.", ""]
        page += ["- **%s:** %s" % (skill, " ".join(changed[skill])) for skill in order if skill in changed and any(o.startswith("| %s |" % skill) for o in old)]
        page += [""] + head + old + [""] + old_notes
    (RESULTS / "README.md").write_text("\n".join(page) + "\n", encoding="utf-8")
    print("\n".join(summary))


if __name__ == "__main__":
    main()
