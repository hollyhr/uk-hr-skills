#!/usr/bin/env python3
"""A dated checklist for taking on a first employee, with the official page for each task.

Standard library only. Python 3.8 or later. Reads rates/first-employee.json and rates/minimum-wage.json.
Great Britain only. It sends nothing anywhere and keeps nothing.

Example
  first_employee.py --nation england --start 2027-01-11 --first-payday 2027-01-29 --age 21-or-over --hourly-pay 12.50

  Some facts aren't known yet: it lists every task, dates the ones it can, and says what to ask:
    first_employee.py --nation wales --age 18-to-20

  One question, such as insurance or the minimum wage:
    first_employee.py --only insurance
    first_employee.py --only minimum-wage --age 18-to-20 --hourly-pay 10

Exit codes: 0 answer given, 2 more facts needed, 3 refused.
"""
import sys
from datetime import date, timedelta
from fractions import Fraction

from common import NATIONS, Refuse, Rulebook, add_months, day, load_rules, months_done, new_parser, nice, number, pounds, round_down, show, run, yes_or_no

HEADS = (("FOR", "who"), ("ANSWER", "answer"))
AGES = ("21-or-over", "18-to-20", "under-18", "apprentice")
ASK = {
    "nation": "Is the job in England, Scotland or Wales? (Northern Ireland has different rules)",
    "start": "What's their first day at work?",
    "first_payday": "What's their first payday?",
    "turns": "Will they turn %s in their first year in the job? (yes or no, never a date: then use --turns-%s yes, or no)",
    "age": "For the minimum wage: are they 21 or over, 18 to 20, under 18 (but over school leaving age), or an apprentice who is under 19 or in their first year? If they're under 21, will they turn 18 or 21 in their first year in the job? "
           "(a group and yes or no, never a date of birth)",
}


# What --only takes, and the tasks each one covers. The first is the one the question is nearly always about.
ONLY = {
    "right-to-work": ("right-to-work",), "criminal-record": ("criminal-record",), "employee-check": ("employee-check",),
    "insurance": ("insurance",), "written-terms": ("statement", "wider-statement"), "trade-union": ("union-statement",),
    "paye": ("register", "starter-details", "tell-hmrc", "payslip", "pay-hmrc"), "pension": ("pension-start", "pension-letter", "pension-declare"),
    "minimum-wage": (), "health-and-safety": ("safety", "poster"), "data-protection": ("data-fee",), "records": ("holiday-records", "payroll-records"),
}
# How each date is worked out, for when the first day or the first payday isn't known yet.
BEFORE, FIRST, PAYDAY = "Before their first day", "By their first day", "By the first payday"
NO_DATE = {
    "employee-check": BEFORE, "right-to-work": BEFORE, "criminal-record": BEFORE, "register": "Before the first payday, and no more than 2 months before it",
    "starter-details": PAYDAY, "tell-hmrc": PAYDAY, "payslip": PAYDAY, "pay-hmrc": "By the 22nd after the end of the tax month (6th to 5th) that payday falls in",
    "pension-letter": "Within 6 weeks of their first day", "wider-statement": "Within 2 months of their first day", "pension-declare": "Within 5 months of their first day",
}
NEXT = {"18-to-20": ("21", "21-or-over"), "under-18": ("18", "18-to-20")}


def pay_hmrc_by(payday):
    """The 22nd after the end of the tax month (6th to 5th) that the payday falls in."""
    return add_months(payday.replace(day=22), 0 if payday.day < 6 else 1)


def pay_hmrc_quarterly_by(payday):
    """The same for someone who pays every 3 months: quarters end on 5 July, 5 October, 5 January and 5 April."""
    ends = pay_hmrc_by(payday).replace(day=5)
    return add_months(ends, -(ends.month - 1) % 3).replace(day=22)


def tasks(start, payday):
    """(heading, rule, earliest day or None, last day or None), in the order to do them. Either date can be None: not known yet."""
    one = timedelta(days=1)
    eve = start and start - one
    before, first, pay, after = "BEFORE THEY START", "BY THEIR FIRST DAY", "BY THE FIRST PAYDAY", "AFTER THAT"
    return [
        (before, "employee-check", None, eve), (before, "right-to-work", None, eve), (before, "criminal-record", None, eve),
        (before if start and payday and payday - one < start else pay, "register", payday and add_months(payday, -2), payday and payday - one),
        (first, "insurance", None, start), (first, "safety", None, start), (first, "poster", None, start), (first, "data-fee", None, start),
        (first, "statement", None, start), (first, "union-statement", None, start), (first, "pension-start", None, start),
        (first, "holiday-records", None, start),
        (pay, "starter-details", None, payday), (pay, "tell-hmrc", None, payday), (pay, "payslip", None, payday),
        (after, "pay-hmrc", None, payday and pay_hmrc_by(payday)),
    ] + [(pay if last and payday and last <= payday else after, name, None, last) for name, last in (  # a late first payday can come after these
        ("pension-letter", start and start + timedelta(days=41)), ("wider-statement", start and months_done(start, 2)), ("pension-declare", start and months_done(start, 5)))
    ] + [(after, "payroll-records", None, None)]


def to_the_penny(value):
    """£12.71, or £12.705 when an hourly rate doesn't come to a whole penny. Never rounded up to look high enough."""
    return pounds(value) if (value * 100).denominator == 1 else "£" + show(round_down(value, 4), 4)


def wage(f, book, first_day, today):
    """The minimum hourly rate on the first day, and the next one if it's known. With no first day yet, the rate now."""
    start = first_day or today
    rule = book.get("minimum-wage", start)
    if not f.get("age"):
        lines = ["On %s: " % nice(start) + ", ".join("%s at %s" % (pounds(number(rule[a], "rate")), words) for a, words in (
            ("21-or-over", "21 or over"), ("18-to-20", "18 to 20"), ("under-18", "under 18"))) + ", and %s for an apprentice who is under 19 or in their first year. An hour, before tax" % (
                pounds(number(rule["apprentice"], "rate")))]
        for v in book.rules["minimum-wage"]:
            if v["in_force_from"] > start.isoformat():
                lines.append("From %s: %s, %s, %s and %s" % ((nice(day(v["in_force_from"], "from")),) + tuple(pounds(number(v[a], "rate")) for a in AGES)))
        if f.get("hourly_pay"):
            lines.append("%s an hour can't be checked until you know which of those groups they're in" % to_the_penny(number(f["hourly_pay"], "hourly-pay")))
        return lines, None
    rate = number(rule[f["age"]], "rate")
    lines = ["%s an hour at least on %s, before tax" % (pounds(rate), nice(start))]
    coming = [v for v in book.rules["minimum-wage"] if v["in_force_from"] > start.isoformat()]
    if coming:
        lines.append("%s an hour from %s" % (pounds(number(coming[0][f["age"]], "rate")), nice(day(coming[0]["in_force_from"], "from"))))
    if coming:
        lines.append(book.get("minimum-wage-pay-period", start)["says"])
    else:
        ends = day(rule["in_force_to"], "to") + timedelta(days=1)
        lines.append("The rates change again on %s, and the new ones weren't out when this was checked. Check them before then: %s" % (nice(ends), rule["source"]))
    if first_day and (start - day(rule["in_force_from"], "from")).days <= 31:
        lines.append(book.get("minimum-wage-first-day", start)["says"])
    older = None
    if f.get("turns") in ("yes", "not known"):
        birthday, group = NEXT[f["age"]]
        older = number(rule[group], "rate")
        lines.append("After they turn %s: %s an hour%s. %s" % (birthday, pounds(older), ", or %s if that's from %s" % (
            pounds(number(coming[0][group], "rate")), nice(day(coming[0]["in_force_from"], "from"))) if coming else "",
            book.get("minimum-wage-birthday", start)["says"]))
    if f["age"] == "under-18":
        lines.append(book.get("minimum-wage-school-age", start)["says"])
    if f["age"] == "apprentice":
        lines.append(book.get("minimum-wage-apprentice", start)["says"] + " Until then, turning 18 or 21 doesn't change it. Put a note in your calendar for the day that happens")
    low = None
    if f.get("hourly_pay"):
        pay = number(f["hourly_pay"], "hourly-pay")
        low = pay < rate
        if pay > 500:
            raise Refuse("%s an hour can't be right. If that's pay for a week, month or year, divide it by the hours worked in it." % to_the_penny(pay))
        shown = to_the_penny(pay)
        lines.append("%s is %s" % (shown, "BELOW THE MINIMUM WAGE by %s an hour" % (to_the_penny(rate - pay) if rate - pay >= Fraction(1, 1000) else "a fraction of a penny") if low else "at or above it on that day"))
        if not low and coming and pay < number(coming[0][f["age"]], "rate"):
            lines.append("%s will be too low from the first pay period that starts on or after %s" % (shown, nice(day(coming[0]["in_force_from"], "from"))))
        if older and pay < older:
            lines.append("%s will be too low from the first pay period that starts on or after the day they turn %s" % (shown, NEXT[f["age"]][0]))
        elif older and coming and pay < number(coming[0][NEXT[f["age"]][1]], "rate"):
            lines.append("%s will be too low once they've turned %s and it's %s or later, from the first pay period that starts after both" % (
                shown, NEXT[f["age"]][0], nice(day(coming[0]["in_force_from"], "from"))))
    return lines, low


def work_out(facts, today=None, rules=None):
    f = {k: v for k, v in facts.items() if v is not None and v != ""}
    nation = f.get("nation")
    if nation and nation not in NATIONS:
        raise Refuse("The nation must be one of: " + ", ".join(NATIONS))
    if nation == "northern-ireland":
        raise Refuse("This checklist is for England, Scotland and Wales only. For Northern Ireland, see "
                     "https://www.nibusinessinfo.co.uk/content/hire-staff")
    if f.get("age") and f["age"] not in AGES:
        raise Refuse("age must be one of: " + ", ".join(AGES))
    given = {birthday: f.get("turns_" + birthday) for birthday in ("18", "21")}
    wanted = NEXT[f["age"]][0] if f.get("age") in NEXT else None
    if f.get("age") and f["age"] != "apprentice" and any(answer and birthday != wanted and yes_or_no(answer, "turns-" + birthday) for birthday, answer in given.items()):
        raise Refuse("--turns-18 is only for someone under 18 now, and --turns-21 for someone who's 18 to 20.")
    only = [name for name in str(f.get("only") or "").replace(" ", "").split(",") if name]
    if any(name not in ONLY for name in only):
        raise Refuse("only must be one or more of: " + ", ".join(ONLY))
    # Nothing that's missing holds up the rest. Ask only for what would change the tasks being shown.
    shown = [task for name in only for task in ONLY[name]]
    needs = {"nation": not only or "criminal-record" in only, "start": not only or any(t not in ONLY["paye"] and t != "payroll-records" for t in shown) or "minimum-wage" in only,
             "first_payday": not only or "paye" in only, "age": not only or "minimum-wage" in only}
    missing = [ASK[k] for k in ("nation", "start", "first_payday", "age") if needs[k] and not f.get(k)]
    if wanted and needs["age"] and not given[wanted]:
        missing.append(ASK["turns"] % (wanted, wanted))
    if wanted:
        f["turns"] = "not known" if not given[wanted] else "yes" if yes_or_no(given[wanted], "turns-" + wanted) else "no"
    start, payday = day(f["start"], "start") if f.get("start") else None, day(f["first_payday"], "first-payday") if f.get("first_payday") else None
    if start and payday and payday < start:
        raise Refuse("The first payday (%s) is before their first day (%s). Check the dates." % (nice(payday), nice(start)))
    today = today or date.today()
    book = Rulebook(today, rules or load_rules("first-employee", "minimum-wage"), "jobs starting")

    sections, late, dated = [], 0, []
    union = day(book.rules["union-statement"][0]["in_force_from"], "from")
    on = start or today
    for heading, name, earliest, last in tasks(start, payday):
        if only and name not in shown:
            continue
        no_date = NO_DATE.get(name, FIRST)
        if name == "union-statement" and not start and today < union:
            rule = book.get(name, union)
            says = rule["says"]
            no_date = "By their first day, if that's %s or later. If they start before that, by %s" % (nice(union), nice(date(union.year, 4, 5)))
        elif name == "union-statement" and on < union:
            last = date(union.year, 4, 5)
            heading = "AFTER THAT" if not payday or last > payday else "BY THE FIRST PAYDAY"
            rule = book.get(name, last)
            says = "Give every worker the government's statement about the right to join a trade union, or tell them in writing where to find it. Then again each year. "
            says += "If the details of a union you recognise, or one with an access agreement, change, tell every worker within 1 month."
        else:
            rule = book.get(name, on)
            says = rule["says"]
        if name == "pension-start":
            who_must = book.rules["pension-who"][-1]
            if day(who_must["in_force_from"], "from") <= on <= day(who_must["in_force_to"], "to") and today <= day(who_must["use_until"], "until"):
                says += " %s %s" % (book.get("pension-who", on)["says"], who_must["source"])
            else:
                says += " It depends on their age and pay, and the amounts are looked at every April, so check them: %s" % who_must["source"]
        if name == "register":
            only_if = book.rules["register-if"][-1]
            if day(only_if["in_force_from"], "from") <= (payday or on) <= day(only_if["in_force_to"], "to") and today <= day(only_if["use_until"], "until"):
                says += " %s %s" % (book.get("register-if", payday or on)["says"], only_if["source"])
            else:
                says += " A few employers whose staff earn very little don't have to. The amount changes every April, so check it: %s" % only_if["source"]
        if name == "pay-hmrc" and payday:
            quarterly = pay_hmrc_quarterly_by(payday)
            says += " If you pay every 3 months, it's %s." % ("the same date this time" if quarterly == last else "by " + nice(quarterly))
        order_by = (last or date.max) if heading in ("AFTER THAT", "BY THE FIRST PAYDAY") else date.min
        if last is None:
            when = "From the first payday" if name == "payroll-records" else no_date
        elif earliest and today < earliest:
            when = "Between %s and %s" % (nice(earliest), nice(last))
        elif last < today:
            when, late = "THE DATE HAS PASSED (%s). If it isn't done, do it now" % nice(last), late + 1
        else:
            when = "By " + nice(last)
        if not sections or sections[-1]["title"] != heading:
            sections = sections + [{"title": heading, "lines": []}] if heading not in [s["title"] for s in sections] else sections
        next(s for s in sections if s["title"] == heading)["lines"].append((order_by, "%s. %s %s" % (when, says, rule["source"])))
        dated.append({"task": name, "earliest": earliest, "by": last, "line": "%s. %s" % (when, says)})
    order = ("BEFORE THEY START", "BY THEIR FIRST DAY", "BY THE FIRST PAYDAY", "AFTER THAT")
    sections.sort(key=lambda s: order.index(s["title"]))
    for section in sections:
        section["lines"] = [line for _, line in sorted(section["lines"], key=lambda pair: pair[0])]
    lines, low = [], None
    if not only or "minimum-wage" in only:
        lines, low = wage(f, book, start, today)
        sections.insert(0, {"title": "MINIMUM WAGE", "lines": lines})

    checks = ["Dates given as \"by\" are the last safe day. Do them sooner if you can.",
              "This covers what nearly every first employer has to do. Some jobs need more, such as licences, sector rules, or limits on hours for under-18s.",
              "It doesn't check tax, National Insurance or how much to pay into a pension. Your payroll software or an accountant does that."]
    if f.get("age") == "under-18":
        checks.insert(0, "Young workers have extra rules on hours, nights and breaks: https://www.gov.uk/child-employment")
    if late:
        checks.insert(0, "%s already passed. Check those are done first." % ("1 date has" if late == 1 else "%d dates have" % late))
    if start and payday and payday > add_months(start, 1):
        checks.insert(0, "The first payday is more than a month after they start. Check that's what you meant.")
    count = len(dated)
    if only:
        checks = [c for c in checks if "passed" in c or "Young workers" in c]
        first = [next(d["line"] for d in dated if d["task"] == ONLY[name][0]) if ONLY[name] else lines[0] + "." for name in only]
        answer = " ".join(first)
    elif start:
        answer = "%d tasks, from now to %s." % (count, nice(max(d["by"] for d in dated if d["by"])))
    else:
        answer = "%d tasks, in the order to do them." % count
    if low:
        answer += " The pay is BELOW THE MINIMUM WAGE, so sort that first."
    if not nation or nation == "great-britain":
        checks.append("This is for England, Scotland and Wales. Northern Ireland has its own rules: https://www.nibusinessinfo.co.uk/content/hire-staff")
    if missing:
        sections.append({"title": "STILL TO ASK, TO FILL IN THE REST" if not only else "ONLY IF THEY WANT THE EXACT DATE OR RATE", "lines": missing})
    for d in dated:
        del d["line"]
    who = "a first employee in %s" % ("Great Britain" if nation in (None, "great-britain") else nation.title())
    who += (", starting " + nice(start) if start else "") + (", first paid " + nice(payday) if payday else "")
    return {"who": who, "answer": answer, "sections": sections, "check": checks,
            "result": {"tasks": dated, "late": late, "below_minimum_wage": low, "ask": missing}, "sources": book.sources()}


def parser():
    p = new_parser(__doc__)
    p.add_argument("--nation", help="england, scotland or wales")
    p.add_argument("--start", help="their first day at work, year-month-day")
    p.add_argument("--first-payday", help="the first day they'll be paid, year-month-day")
    p.add_argument("--age", help="for the minimum wage: " + ", ".join(AGES))
    p.add_argument("--turns-18", help="for someone under 18: will they turn 18 in their first year in the job? yes or no")
    p.add_argument("--turns-21", help="for someone who's 18 to 20: will they turn 21 in their first year in the job? yes or no")
    p.add_argument("--only", help="for one question, just these: " + ", ".join(ONLY))
    p.add_argument("--hourly-pay", help="what you plan to pay an hour, before tax, to check it against the minimum wage")
    return p


def main(argv=None):
    return run(parser(), work_out, HEADS, argv)


if __name__ == "__main__":
    sys.exit(main())
