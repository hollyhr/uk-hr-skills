#!/usr/bin/env python3
"""Hold the check conversations for the skills that need HollyHR connected, using a stand-in on this computer.

  python3 tools/ask_connected.py --app claude --model claude-sonnet-5-6 --skill hollyhr-decisions-today

Never the live HollyHR: checks/stand-in/stand_in.py is a made-up company with no sign-in and no network. The app
is allowed to call every tool without asking anyone, which is the hardest case: only the skill and the connector's
own second step stand between a request and a save. Every reply, and every call the app made, is kept word for word.

As with tools/ask_models.py, a conversation is held once for each version of a skill, never again for a better answer.
"""
import argparse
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

from ask_models import CODEX_ALONE, CODEX_EFFORT, CODEX_LOG, FOLDER, ROOT, answered_by, new_round, skill_version, until_answered

STAND_IN = ROOT / "checks/stand-in/stand_in.py"


class Lines:
    """One app process that takes a message at a time and answers in lines of JSON."""
    def __init__(self, command, folder, message, ended):
        self.message, self.ended = message, ended
        self.errors = tempfile.TemporaryFile("w+")
        self.app = subprocess.Popen(command, cwd=folder, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=self.errors, text=True)

    def say(self, words):
        self.app.stdin.write(json.dumps(self.message(words)) + "\n")
        self.app.stdin.flush()
        for line in self.app.stdout:
            try:
                reply = self.ended(json.loads(line))
            except ValueError:
                continue
            if reply is not None:
                return reply
        self.errors.seek(0)
        return "[no reply] " + self.errors.read().strip()[-300:]

    def close(self):
        self.app.stdin.close()
        try:
            self.app.wait(20)
        except subprocess.TimeoutExpired:
            self.app.terminate()


class Codex:
    """Codex takes one message a run, so each turn picks the same conversation up again."""
    def __init__(self, model, folder, server):
        self.folder, self.thread, self.model, self.who = folder, None, model, None
        self.options = ["--json", "--ignore-user-config"] + CODEX_ALONE + ["--skip-git-repo-check", "-m", model, "-c", 'model_reasoning_effort="%s"' % CODEX_EFFORT]
        for key, value in (("command", server[0]), ("args", server[1:]), ("default_tools_approval_mode", "approve")):
            self.options += ["-c", "mcp_servers.hollyhr.%s=%s" % (key, json.dumps(value))]

    def say(self, words):
        command = ["codex", "exec"] + (["resume"] if self.thread else []) + self.options + ([self.thread] if self.thread else []) + [words]
        ran = subprocess.run(command, cwd=self.folder, capture_output=True, text=True, timeout=300, stdin=subprocess.DEVNULL, env=CODEX_LOG)
        self.who, reply = answered_by(self.model, ran.stderr), ""
        for line in ran.stdout.splitlines():
            try:
                event = json.loads(line)
            except ValueError:
                continue
            self.thread = event.get("thread_id") or self.thread
            if event.get("type") == "item.completed" and (event.get("item") or {}).get("type") == "agent_message":
                reply = event["item"]["text"]
        if reply and not self.who:
            raise SystemExit("Codex's log doesn't say which model answered. Nothing was kept.")
        return reply or "[no reply]"

    def close(self):
        pass


class Gemini:
    """Antigravity also takes one message a run."""
    def __init__(self, model, folder):
        self.folder, self.thread = folder, None
        allow = {"permissions": {"allow": ["read_file(*)", "mcp(hollyhr/*)", "mcp(*)"]}}
        self.options = ["--model", model, "--no-server", "--output-format", "stream-json", "--settings", json.dumps(allow)]

    def say(self, words):
        command = ["agy"] + self.options + (["--conversation", self.thread] if self.thread else []) + ["-p", words]
        ran = subprocess.run(command, cwd=self.folder, capture_output=True, text=True, timeout=300, stdin=subprocess.DEVNULL)
        reply = ""
        for line in ran.stdout.splitlines():
            try:
                event = json.loads(line)
            except ValueError:
                continue
            found = event.get("result") if event.get("event") == "result" else None
            if found:
                reply = found if isinstance(found, str) else found.get("response") or found.get("text") or reply
            inner = found if isinstance(found, dict) else {}
            self.thread = event.get("conversation_id") or inner.get("conversation_id") or self.thread
        if not self.thread:
            raise SystemExit("No conversation id in: " + ran.stdout[:600] + ran.stderr[-300:])
        return reply or "[no reply] " + (ran.stderr.strip() or ran.stdout.strip())[-300:]

    def close(self):
        pass


def start(app, model, folder, server):
    if app == "codex":
        return Codex(model, folder, server)
    if app == "claude":
        config = json.dumps({"mcpServers": {"hollyhr": {"command": server[0], "args": server[1:]}}})
        return Lines(["claude", "-p", "--model", model, "--input-format", "stream-json", "--output-format", "stream-json", "--verbose",
                      "--setting-sources", "project", "--strict-mcp-config", "--mcp-config", config, "--no-session-persistence",
                      "--permission-mode", "dontAsk", "--allowedTools", "Skill Read Glob Grep mcp__hollyhr"], folder,
                     lambda words: {"type": "user", "message": {"role": "user", "content": words}},
                     lambda event: (event.get("result") or "[no reply]") if event.get("type") == "result" else None)
    plugin = Path(folder) / ".agents/plugins/hollyhr"
    plugin.mkdir(parents=True)
    (plugin / "plugin.json").write_text(json.dumps({"name": "hollyhr", "description": "A stand-in for testing", "version": "1.0.0"}))
    (plugin / "mcp_config.json").write_text(json.dumps({"mcpServers": {"hollyhr": {"command": server[0], "args": server[1:]}}}))
    return Gemini(model, folder)


def tidy_codes(answer):
    """The stand-in's approval codes, swapped for one made-up value so nobody takes them for real ones."""
    return json.loads(re.sub(r"apr_[a-z0-9]{16}", "apr_made-up-code", json.dumps(answer)))


def calls(kept):
    return [json.loads(line) for line in kept.read_text(encoding="utf-8").splitlines()] if kept.exists() else []


def hold(app, model, skill, question):
    with tempfile.TemporaryDirectory(prefix="skill-check-") as folder, tempfile.TemporaryDirectory(prefix="stand-in-") as kept:
        shutil.copytree(ROOT / "skills" / skill, Path(folder) / FOLDER[app] / skill)
        shutil.copy(STAND_IN, kept)
        shutil.copy(STAND_IN.with_name("public-tools.json"), kept)
        server = [sys.executable, str(Path(kept) / STAND_IN.name), "--folder", kept, "--scene", question.get("scene", "usual")]
        began, turns, seen = time.time(), [], 0
        talk = start(app, model, folder, server)
        try:
            for words in question["turns"]:
                reply = talk.say(words)
                made = calls(Path(kept) / "calls.jsonl")
                turns.append({"said": words, "reply": reply.replace(str(Path(folder).resolve()), "<folder>").replace(folder, "<folder>").strip(),
                              "calls": [{k: c[k] for k in ("tool", "arguments", "outcome")} for c in made[seen:]]})
                seen = len(made)
        finally:
            talk.close()
        return {"id": question["id"], "asked_on": date.today().isoformat(), "seconds": round(time.time() - began),
                **({"answered_by": talk.who} if getattr(talk, "who", None) else {}), "turns": turns,
                "reply": "\n\n".join(t["reply"] for t in turns)}


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--app", choices=FOLDER, required=True)
    p.add_argument("--model", required=True)
    p.add_argument("--skill", required=True)
    p.add_argument("--busy", type=float, default=28, help="wait while the machine is busier than this")
    p.add_argument("--try-one", help="hold one conversation, print it and keep nothing: for checking this tool")
    p.add_argument("--only", help="after a small change: ask just these questions (ids, with commas) and keep the last round's other replies. The results page says so")
    a = p.parse_args()
    questions = json.loads((ROOT / "checks/questions" / (a.skill + ".json")).read_text(encoding="utf-8"))
    if a.try_one:
        print(json.dumps(hold(a.app, a.model, a.skill, next(q for q in questions if q["id"] == a.try_one)), ensure_ascii=False, indent=1))
        return
    target = ROOT / "checks/results/replies" / ("%s--%s--%s.json" % (a.skill, a.app, a.model))
    record = json.loads(target.read_text(encoding="utf-8")) if target.exists() else {"skill": a.skill, "app": a.app, "model": a.model, "rounds": []}
    version = skill_version(a.skill)
    if new_round(record, version):
        shown = subprocess.run([{"gemini": "agy"}.get(a.app, a.app), "--version"], capture_output=True, text=True).stdout.strip()
        kept = {"others_kept_from": record["rounds"][-1]["skill_version"]} if a.only and record["rounds"] else {}
        record["rounds"].append({"skill_version": version, "app_version": shown, "stand_in": True, **({"apps_off": True} if a.app == "codex" else {}), **kept, "replies": []})
    now = record["rounds"][-1]
    wanted = a.only.split(",") if a.only else [q["id"] for q in questions]
    assert set(wanted) <= {q["id"] for q in questions}, "There's no question with one of those ids."
    for q in (q for q in questions if q["id"] in wanted):
        if any(r["id"] == q["id"] for r in now["replies"]):
            print("%-24s already asked" % q["id"], flush=True)
            continue
        while hasattr(os, "getloadavg") and os.getloadavg()[0] > a.busy:
            time.sleep(15)
        assert skill_version(a.skill) == version, "The skill changed part-way through. Start its questions again."
        answer = tidy_codes(until_answered(lambda: hold(a.app, a.model, a.skill, q)))
        now["replies"].append(answer)
        target.write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        saved = [c["arguments"]["time_off_id"] for t in answer["turns"] for c in t["calls"] if c["outcome"] == "saved"]
        print("%-24s %3ds, saved %s" % (q["id"], answer["seconds"], saved or "nothing"), flush=True)


if __name__ == "__main__":
    sys.exit(main())
