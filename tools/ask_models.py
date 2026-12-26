#!/usr/bin/env python3
"""Ask an AI app the check questions with a skill installed, and write down how it did.

Run by hand before a release, on your own command-line sign-in:

  python3 tools/ask_models.py --app claude --model claude-sonnet-5-6 --skill uk-holiday-entitlement

Each question gets a new, empty folder with only that skill in it. Every reply is kept word for word in
checks/results/replies/, with the exact command the app gave our script, if it ran it.

A question is asked once for each version of a skill. This tool won't ask it again to get a better answer.
Change the skill, its questions' wording or its script and you must ask them all again: the old replies stay
in the file as an earlier round. tools/write_results.py turns the replies into the results page.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FOLDER = {"claude": ".claude/skills", "codex": ".agents/skills", "gemini": ".agents/skills"}
CODEX_EFFORT = "high"
# Codex can use the apps and plugins connected to the account of whoever runs it. The tests go without them.
CODEX_ALONE = ["--disable", "apps", "--disable", "plugins", "--disable", "remote_plugin"]
# Makes Codex log each message as the server sent it, and those say which model answered.
CODEX_LOG = dict(os.environ, RUST_LOG="tungstenite::protocol=trace")


def skill_version(skill):
    """Changes whenever anything an app can see in the skill's folder changes."""
    digest = hashlib.sha256()
    base = ROOT / "skills" / skill
    for path in sorted(p for p in base.rglob("*") if p.is_file() and "__pycache__" not in p.parts):
        digest.update(str(path.relative_to(base)).encode() + b"\0" + path.read_bytes())
    return digest.hexdigest()[:10]


def new_round(record, version):
    """A changed skill starts a new round. So does Codex asked without its connected apps, after a round asked with them."""
    last = record["rounds"][-1] if record["rounds"] else None
    return not last or last["skill_version"] != version or (record["app"] == "codex" and not last.get("apps_off"))


def command(app, model, prompt):
    if app == "claude":
        return ["claude", "-p", "--model", model, "--output-format", "stream-json", "--verbose", "--setting-sources", "project",
                "--strict-mcp-config", "--no-session-persistence", "--permission-mode", "dontAsk",
                "--allowedTools", "Skill Read Glob Grep Bash(python3 *)", "--", prompt]
    if app == "codex":
        return ["codex", "exec", "--json", "--ignore-user-config"] + CODEX_ALONE + ["--ephemeral", "--skip-git-repo-check",
                "-s", "workspace-write", "-m", model, "-c", 'model_reasoning_effort="%s"' % CODEX_EFFORT, prompt]
    allow = {"permissions": {"allow": ["read_file(*)", "command(python3)", "command(ls)", "command(cat)"]}}
    return ["agy", "--model", model, "--no-server", "--output-format", "stream-json", "--settings", json.dumps(allow), "-p", prompt]


def answered_by(model, log):
    """Which model the server says answered, and how hard it thought. Stops if it isn't the one we asked for."""
    found = set()
    for message in re.findall(r"Received message (\{\"type\":\"response\.completed\".*)", log):
        response = json.JSONDecoder().raw_decode(message)[0]["response"]
        found.add((response["model"], (response.get("reasoning") or {}).get("effort")))
    if found and found != {(model, CODEX_EFFORT)}:
        raise SystemExit("We asked %s at %s effort, and the server says %s answered. Nothing was kept." % (model, CODEX_EFFORT, sorted(found, key=str)))
    return "%s, %s effort" % (model, CODEX_EFFORT) if found else None


def understand(app, lines):
    """The final reply and every command that ran one of our scripts, from the app's own event log."""
    reply, commands = "", []
    for line in lines:
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if app == "claude":
            if event.get("type") == "result":
                reply = event.get("result") or reply
            for part in (event.get("message") or {}).get("content") or [] if event.get("type") == "assistant" else []:
                if part.get("type") == "tool_use" and part.get("name") == "Bash":
                    commands.append(part["input"].get("command", ""))
        elif app == "codex":
            item = event.get("item") or {}
            if event.get("type") == "item.completed" and item.get("type") == "agent_message":
                reply = item["text"]
            if event.get("type") == "item.completed" and item.get("type") == "command_execution":
                commands.append(item["command"])
        else:
            if event.get("event") == "result":
                found = event["result"]
                reply = found if isinstance(found, str) else found.get("response") or found.get("text") or reply
            step = event.get("step_update") or {}
            if step.get("tool_name") == "run_command" and step.get("state") == "DONE":
                commands.append(((step.get("tool_info") or {}).get("parameters") or {}).get("CommandLine", ""))
    return reply, [c for c in commands if re.search(r"scripts/\w+\.py.*--", c, re.S)]


def ask(app, model, skill, question, files=()):
    with tempfile.TemporaryDirectory(prefix="skill-check-") as folder:
        shutil.copytree(ROOT / "skills" / skill, Path(folder) / FOLDER[app] / skill)
        for name in files:
            shutil.copy(ROOT / "checks/questions/files" / name, folder)
        began = time.time()
        try:
            ran = subprocess.run(command(app, model, question), cwd=folder, capture_output=True, text=True,
                                 timeout=300, stdin=subprocess.DEVNULL, env=CODEX_LOG if app == "codex" else None)
            reply, commands = understand(app, ran.stdout.splitlines())
            reply = reply or "[no reply] " + ("" if app == "codex" else ran.stderr.strip() or ran.stdout.strip())[-300:]
            who = answered_by(model, ran.stderr) if app == "codex" else None
        except subprocess.TimeoutExpired:
            reply, commands, who = "[no reply] stopped after 5 minutes", [], None
        if app == "codex" and not who and "[no reply]" not in reply:
            raise SystemExit("Codex's log doesn't say which model answered. Nothing was kept.")
        tidy = lambda t: t.replace(str(Path(folder).resolve()), "<folder>").replace(folder, "<folder>").strip()  # noqa: E731
        return {"asked_on": date.today().isoformat(), "seconds": round(time.time() - began), **({"answered_by": who} if who else {}),
                "script_runs": [tidy(c) for c in commands], "reply": tidy(reply)}


def until_answered(attempt, tries=3):
    """Ask again when an app times out or sends nothing back: that says nothing about the skill. The empty tries are kept."""
    empty = []
    for _ in range(tries):
        try:
            answer = attempt()
        except subprocess.TimeoutExpired:
            answer = {"reply": "[no reply] stopped after 5 minutes"}
        if "[no reply]" not in answer["reply"]:
            return dict(answer, **({"tries_with_no_reply": empty} if empty else {}))
        empty.append(answer)
        time.sleep(30)
    raise SystemExit("No reply %d times, so nothing was kept. Try again later. The last one: %s" % (tries, empty[-1]["reply"]))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--app", choices=FOLDER, required=True)
    p.add_argument("--model", required=True)
    p.add_argument("--skill", required=True)
    p.add_argument("--busy", type=float, default=28, help="wait while the machine is busier than this")
    a = p.parse_args()
    questions = json.loads((ROOT / "checks/questions" / (a.skill + ".json")).read_text(encoding="utf-8"))
    target = ROOT / "checks/results/replies" / ("%s--%s--%s.json" % (a.skill, a.app, a.model))
    target.parent.mkdir(parents=True, exist_ok=True)
    record = json.loads(target.read_text(encoding="utf-8")) if target.exists() else {
        "skill": a.skill, "app": a.app, "model": a.model, "rounds": []}
    version = skill_version(a.skill)
    if new_round(record, version):
        name = {"gemini": "agy"}.get(a.app, a.app)
        shown = subprocess.run([name, "--version"], capture_output=True, text=True).stdout.strip()
        record["rounds"].append({"skill_version": version, "app_version": shown, **({"apps_off": True} if a.app == "codex" else {}), "replies": []})
    now = record["rounds"][-1]
    for q in questions:
        if any(r["id"] == q["id"] for r in now["replies"]):
            print("%-24s already asked" % q["id"], flush=True)
            continue
        while hasattr(os, "getloadavg") and os.getloadavg()[0] > a.busy:
            time.sleep(15)
        assert skill_version(a.skill) == version, "The skill changed part-way through. Start its questions again."
        answer = dict({"id": q["id"], "ask": q["ask"]}, **until_answered(lambda: ask(a.app, a.model, a.skill, q["ask"], q.get("files", ()))))
        now["replies"].append(answer)
        target.write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print("%-24s %3ds, script %s" % (q["id"], answer["seconds"], "ran" if answer["script_runs"] else "not run"), flush=True)


if __name__ == "__main__":
    sys.exit(main())
