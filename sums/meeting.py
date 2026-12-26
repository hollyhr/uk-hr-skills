#!/usr/bin/env python3
"""What Acas says to do before, in and after a one-to-one, a probation review or a return to work meeting,
with the rules in force on the day and the dates that matter.

Standard library only. Python 3.8 or later. Reads rates/meetings.json. Great Britain only.
It sends nothing anywhere and keeps nothing.

Example
  meeting.py --kind probation --nation england --on 2027-02-08 --started 2026-09-14 --probation-ends 2027-03-13

Exit codes: 0 answer given, 2 more facts needed, 3 refused.
"""
import sys
from datetime import date, timedelta

from common import NATIONS, NeedFacts, Refuse, Rulebook, months_done, day, load_rules, new_parser, nice, run

HEADS = (("FOR", "who"), ("ANSWER", "answer"))
KINDS = {"one-to-one": "a one-to-one", "probation": "a probation review", "return-to-work": "a return to work meeting"}
PARTS = (("before", "BEFORE"), ("meeting", "IN THE MEETING"), ("after", "AFTER"), ("rules", "RULES TO KNOW FIRST"))


def work_out(facts, today=None, rules=None):
    f = {k: v for k, v in facts.items() if v is not None and v != ""}
    if f.get("kind") and f["kind"] not in KINDS:
        raise Refuse("kind must be one of: " + ", ".join(KINDS))
    nation = f.get("nation")
    if nation and nation not in NATIONS:
        raise Refuse("The nation must be one of: " + ", ".join(NATIONS))
    if nation == "northern-ireland":
        raise Refuse("This is for England, Scotland and Wales only. For Northern Ireland, see https://www.lra.org.uk")
    missing = []
    if not f.get("kind"):
        missing.append("Is this a one-to-one, a probation review or a return to work meeting?")
    if not nation:
        missing.append("Do they work in England, Scotland or Wales? (Northern Ireland has different rules)")
    if f.get("kind") == "probation":
        missing += ["What date did they start?"] if not f.get("started") else []
        missing += ["What date does their probation end?"] if not f.get("probation_ends") else []
    if missing:
        raise NeedFacts(missing)
    today = today or date.today()
    on = day(f["on"], "on") if f.get("on") else today
    started = day(f["started"], "started") if f.get("started") else None
    ends = day(f["probation_ends"], "probation-ends") if f.get("probation_ends") else None
    if started and started > on:
        raise Refuse("They start on %s, after the meeting on %s. Check the dates." % (nice(started), nice(on)))
    if ends and started and ends <= started:
        raise Refuse("Probation ends on %s, before they've started. Check the dates." % nice(ends))

    rules = rules or load_rules("meetings")
    # Rules that already applied when we read them say nothing about earlier days.
    known = max(v["in_force_from"] for n in rules for v in rules[n] if v["in_force_from"] <= v["read_on"])
    if on.isoformat() < known:
        raise Refuse("These notes were read on %s, so they can't be used for a meeting before then." % nice(day(known, "known")))
    book = Rulebook(today, rules, "meetings")
    parts = {key: [] for key, _ in PARTS}
    for name, versions in book.rules.items():
        rule = versions[-1]
        if f["kind"] not in rule["kinds"]:
            continue
        if name == "dismissal-two-years" and on.isoformat() > rule["in_force_to"] or name == "dismissal-six-months" and on.isoformat() < rule["in_force_from"]:
            continue
        rule = book.get(name, on)
        parts[rule["part"]].append("%s %s" % (rule["says"], rule["source"]))

    dates = []
    six = months_done(started, 6) if started else None
    change = day(book.rules["dismissal-six-months"][0]["in_force_from"], "from")
    if on < change:
        coming = book.get("dismissal-six-months", change)
        at = next(i for i, line in enumerate(parts["rules"]) if "2 years" in line) if any("2 years" in line for line in parts["rules"]) else len(parts["rules"]) - 1
        parts["rules"].insert(at + 1, "The unfair dismissal rule changes on %s: %s %s" % (nice(change), coming["says"], coming["source"]))
    if ends:
        if today <= ends < on:
            dates.append("Probation ends on %s, before this meeting, and that day hasn't passed yet. An extension has to be confirmed before then, so don't leave it until the meeting." % nice(ends))
        elif ends < on:
            dates.append("Probation ended on %s, before this meeting. If nothing was agreed in writing before then, check their contract: they may already have passed." % nice(ends))
        else:
            dates.append("Probation ends on %s. An extension has to be confirmed before then." % nice(ends))
    if six:
        done, two = "completed" if six <= on else "complete", months_done(started, 24)
        if two < change:
            dates.append("They %s 2 years in the job on %s, so their protection from unfair dismissal %s then, before the rules %s on %s." % (
                *(("completed", nice(two), "started") if two <= on else ("complete", nice(two), "starts")), "changed" if change <= on else "change", nice(change)))
        elif six < change:
            dates.append("They %s 6 months in the job on %s, before the rules %s. So for them, protection from unfair dismissal %s on %s." % (
                done, nice(six), *(("changed", "started") if change <= on else ("change", "starts")), nice(change)))
        else:
            dates.append("They %s 6 months in the job on %s. That's when protection from unfair dismissal %s for them." % (done, nice(six), "started" if six <= on else "starts"))
    who = "%s on %s" % (KINDS[f["kind"]], nice(on))
    sections = [{"title": "DATES THAT MATTER", "lines": dates}] if dates else []
    sections += [{"title": title, "lines": parts[key]} for key, title in PARTS if parts[key]]
    return {"who": who, "answer": "What Acas says to cover, and %d %s to know first." % (len(parts["rules"]), "rules"),
            "sections": sections,
            "check": ["This helps you prepare. It doesn't rate anyone or decide anything about them.",
                      "If the meeting could end in a warning or dismissal, stop: that needs a formal procedure. Call Acas on 0300 123 1100."],
            "result": {"six_months": six, "probation_ends": ends}, "sources": book.sources()}


def parser():
    p = new_parser(__doc__)
    p.add_argument("--kind", help=", ".join(KINDS))
    p.add_argument("--nation", help="england, scotland or wales")
    p.add_argument("--on", help="the day of the meeting, year-month-day (today if not given)")
    p.add_argument("--started", help="their first day in the job, year-month-day")
    p.add_argument("--probation-ends", help="the last day of their probation, year-month-day")
    return p


def main(argv=None):
    return run(parser(), work_out, HEADS, argv)


if __name__ == "__main__":
    sys.exit(main())
