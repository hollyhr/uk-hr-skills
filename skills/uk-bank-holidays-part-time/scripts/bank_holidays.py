#!/usr/bin/env python3
"""Bank holidays for people who don't work every weekday, with the working shown.

Counts the bank holidays in a leave year, the ones that fall on someone's working days, and their fair share.
Standard library only. Python 3.8 or later. Reads GOV.UK's list in govuk-data/bank-holidays.json and the rules in rates/.
Great Britain only. It sends nothing anywhere and keeps nothing.

Examples
  Full-timers get 25 days plus bank holidays. This person works Tuesday to Thursday:
    bank_holidays.py --nation england --leave-year-start 2026-04-01 --works tue,wed,thu --same-length yes --on-top-of 25 --has-off all

  Full-timers get 28 days with bank holidays counted in:
    bank_holidays.py --nation scotland --leave-year-start 2027-01-01 --works mon,fri --same-length yes --included-in 28 --has-off all

  Their days aren't all the same length, so it's worked out in hours:
    bank_holidays.py --nation england --leave-year-start 2026-01-01 --day-hours mon=8,tue=8,wed=4 --included-in 28 --has-off all

  Just the count, and a fair share:
    bank_holidays.py --nation wales --leave-year-start 2027-01-01 --works mon,tue --same-length yes

Exit codes: 0 answer given, 2 more facts needed, 3 refused.
"""
import re
import sys
from datetime import date
from fractions import Fraction

from common import (
    DAYS, NAMES, NATIONS, NeedFacts, Refuse, Rulebook, day, days_a_year, load_rules, many, new_parser, nice, number, round_down, round_up, run, show,
    shown_exact, weekdays, year_end, yes_or_no)

HEADS = (("COUNTED FOR", "who"), ("ANSWER", "answer"))
ASK = {
    "nation": "Is the job in England, Wales or Scotland? (Scotland has different bank holidays, and so does Northern Ireland)",
    "leave_year_start": "What date does the leave year start?",
    "off": "Do they have those bank holidays off, or do they work them? (then use --has-off all, --has-off none, or how many they have off)",
    "same_length": "Is every one of their working days the same length? (then use --same-length yes. If not, the hours they work on each day, with --day-hours)",
    "day_hours": "How many hours do they work on each of those days? (then use --day-hours, like mon=8,tue=8,wed=4)",
    "works": "Which days of the week do they work? (if the days change from week to week, how many days a week on average)",
}


def hours_by_day(text):
    """{0: 8, 2: 4} from "mon=8,wed=4". Every part must be understood."""
    hours = {}
    for piece in re.split(r"[,;\s]+", re.sub(r"\s*[=:]\s*", "=", str(text).strip())):
        name, equals, amount = piece.partition("=")
        if not equals:
            raise Refuse("day-hours must be each working day and its hours, like mon=8,tue=8,wed=4. Got: %s" % text)
        for d in weekdays(name, "day-hours"):
            value = number(amount, "day-hours")
            if d in hours or not 0 < value <= 24:
                raise Refuse("day-hours must give each working day once, with more than 0 and no more than 24 hours. Got: %s" % text)
            hours[d] = value
    return hours


def those_off(text, mine):
    """The bank holidays on their days that they have off: how many, and which when that's known."""
    if text in ("all", "none"):
        return (len(mine), mine) if text == "all" else (0, [])
    if re.search(r"\d{4}-\d", text):
        dates = {day(d, "has-off") for d in re.split(r"[,;\s]+", text.strip())}
        if not dates <= {d for d, _ in mine}:
            raise Refuse("has-off has a date that isn't a bank holiday on one of their working days in this leave year.")
        return len(dates), [(d, title) for d, title in mine if d in dates]
    count = number(text, "has-off")
    if count > len(mine) or count.denominator != 1:
        raise Refuse("has-off must be all, none, or a whole number up to %d, the bank holidays on their working days." % len(mine))
    return int(count), mine if count == len(mine) else [] if not count else None


def work_out(facts, today=None, rules=None):
    f = {k: v for k, v in facts.items() if v is not None and v != ""}
    nation = f.get("nation")
    if nation and nation not in NATIONS:
        raise Refuse("The nation must be one of: " + ", ".join(NATIONS))
    if nation == "northern-ireland":
        raise Refuse("These sums are checked for England, Scotland and Wales only. Northern Ireland has its own bank holidays "
                     "and its own holiday law: see https://www.nidirect.gov.uk/articles/holiday-entitlements")
    missing = [ASK["nation"]] if nation in (None, "great-britain") else []
    missing += [ASK["leave_year_start"]] if not f.get("leave_year_start") else []
    hours = hours_by_day(f["day_hours"]) if f.get("day_hours") else None
    if hours:
        if f.get("days_per_week") or f.get("works") and weekdays(f["works"], "works") != sorted(hours):
            raise Refuse("The days in --day-hours must be the days they work, and it can't be used with --days-per-week.")
        f["works"] = ",".join(DAYS[d] for d in sorted(hours))
    alike = yes_or_no(f["same_length"], "same-length") if f.get("same_length") else None
    if hours and alike and len(set(hours.values())) > 1:
        raise Refuse("Those hours aren't the same every day, so --same-length can't be yes. Which is right?")
    missing += [ASK["works"]] if not f.get("works") and not f.get("days_per_week") else []
    holiday = f.get("on_top_of") or f.get("included_in")
    if not hours:
        if alike is False and f.get("days_per_week"):
            raise Refuse("When the days change and aren't all the same length, holiday has to be kept in hours, and this script can't count the bank holidays in advance. Work out the "
                         "year's holiday in hours at https://www.gov.uk/calculate-your-holiday-entitlement, then take off the hours they'd have worked on each bank holiday that counts as holiday.")
        one_day = f.get("works") and len(weekdays(f["works"], "works")) == 1
        if alike is False and not one_day:
            missing.append(ASK["day_hours"])
        elif alike is None and holiday and not one_day:
            missing.append(ASK["same_length"])
        alike = alike or one_day
    if missing:
        raise NeedFacts(missing + ([ASK["off"]] if holiday and f.get("works") and not f.get("has_off") else []))
    if f.get("works") and f.get("days_per_week"):
        raise Refuse("Give the days of the week they work, or a number of days a week. Not both.")
    if f.get("on_top_of") and f.get("included_in"):
        raise Refuse("Full-timers' bank holidays are either on top of their holiday or counted in it. Give one of the two.")

    book = Rulebook(today or date.today(), rules or load_rules("holiday", "govuk-data/bank-holidays"), "dates")
    start = day(f["leave_year_start"], "leave-year-start")
    end = year_end(start)
    listed = book.get("bank-holidays", start)
    book.get("bank-holidays", end)
    events = [(day(d, "bank holiday"), title) for d, title in
              listed["days"]["scotland" if nation == "scotland" else "england-and-wales"]]
    events = [(d, title) for d, title in events if start <= d <= end]

    full = weekdays(f.get("full_time_works") or "mon,tue,wed,thu,fri", "full-time-works")
    works = weekdays(f["works"], "works") if f.get("works") else None
    per_week = Fraction(len(works)) if works else number(f["days_per_week"], "days-per-week")
    if not 0 < per_week <= 7:
        raise Refuse("Days a week must be more than 0 and no more than 7.")
    if per_week > len(full):
        raise Refuse("They work more days than a full-timer, so a full-timer's bank holidays can't be shared out in proportion.")
    book.get("part-time-equal", start)

    total = sum(1 for d, _ in events if d.weekday() in full)
    share = Fraction(total) * per_week / len(full)
    a_week = sum(hours.values(), Fraction(0)) if hours else None
    average = a_week / per_week if hours else 1  # hours in an average working day, so days times this is hours
    unit = "hour" if hours else "day"
    result = {"bank_holidays": len(events), "full_timers_get": total, "share": round_up(share * average), "unit": unit}
    working = ["%s in the leave year %s to %s" % (many(Fraction(len(events)), "bank holiday"), nice(start), nice(end))]
    if total != len(events):
        working.append("%d of them fall on a full-timer's working days" % total)
    if hours:
        working.append("Hours a week: %s = %s, and %s ÷ %s = %s in an average working day" % (
            " + ".join(show(hours[d]) for d in sorted(hours)), show(a_week), show(a_week), many(per_week, "day"), shown_exact(average)))
        working.append("Fair share: %d ÷ %d × %s hours a week = %s" % (total, len(full), show(a_week), shown_exact(share * average)))
    elif alike or holiday:
        working.append("Fair share: %d ÷ %d × %s = %s" % (total, len(full), show(per_week), shown_exact(share)))
    checks = []
    falls = None
    if works:
        mine = [(d, title) for d, title in events if d.weekday() in works]
        falls = Fraction(len(mine))
        falls_hours = sum((hours[d.weekday()] for d, _ in mine), Fraction(0)) if hours else falls
        result["on_their_days"] = len(mine)
        working.append("On their working days: %d%s" % (len(mine), " (%s)" % "; ".join(
            "%s %s, %s%s" % (NAMES[d.weekday()][:3], nice(d), title, ", " + many(hours[d.weekday()], "hour") if hours else "") for d, title in mine) if mine else ""))

    if f.get("on_top_of") or f.get("included_in"):
        rule = book.get("holiday-weeks", start)
        given = days_a_year(f.get("on_top_of") or f["included_in"], "full-time holiday")
        whole = given + total if f.get("on_top_of") else given
        if f.get("on_top_of"):
            working.append("Full-timers: %s + %d bank holidays = %s" % (show(given), total, many(whole, "day")))
        for who, days, gets in (("full-timers", Fraction(len(full)), whole), ("this person", per_week, whole * per_week / len(full))):
            legal = min(Fraction(rule["weeks"]) * days, Fraction(rule["cap_days"]))
            if gets < legal:
                checks.append("BELOW THE LEGAL MINIMUM in this leave year: %s get%s %s, and the minimum is %s." % (
                    who, "s" if who == "this person" else "", *([many(round_down(gets * average), unit), many(round_up(legal * average), unit)] if who == "this person" else
                                                                [many(round_down(gets), "day"), many(round_up(legal), "day")])))
        legal = min(Fraction(rule["weeks"]) * per_week, Fraction(rule["cap_days"]))
        entitled = max(whole * per_week / len(full), legal)
        working.append("In proportion: %s ÷ %d × %s = %s" % (show(whole), len(full), show(per_week), shown_exact(whole * per_week / len(full))))
        if entitled == legal and legal > whole * per_week / len(full):
            uncapped = Fraction(rule["weeks"]) * per_week
            working.append("Legal minimum used instead: 5.6 weeks × %s = %s%s" % (
                show(per_week), shown_exact(uncapped), ", and the law stops at %s days" % rule["cap_days"] if uncapped > legal else ""))
        if hours:
            working.append("In hours: %s days × %s hours in an average working day = %s" % (shown_exact(entitled), shown_exact(average), shown_exact(entitled * average)))
        entitled = round_up(entitled * average)
        result["holiday_in_all"] = entitled
        answer = "%s in all for the leave year, bank holidays included." % many(entitled, unit)
        off = 0 if works and not falls else None
        if works and f.get("has_off"):
            off, which = those_off(str(f["has_off"]).strip().lower(), mine)
        charged = Fraction(off or 0)
        if hours and off:
            lengths = {hours[d.weekday()] for d, _ in mine}
            if which is None and len(lengths) > 1:
                raise NeedFacts(["Which of these bank holidays do they have off? Their days aren't all the same length, so it changes the hours: %s (then use --has-off with the dates, like %s)" % (
                    ", ".join("%s %s" % (NAMES[d.weekday()][:3], nice(d)) for d, _ in mine), mine[0][0].isoformat())])
            charged = off * lengths.pop() if which is None else sum((hours[d.weekday()] for d, _ in which), Fraction(0))
        lands = "1 bank holiday falls" if falls == 1 else "%s bank holidays fall" % show(falls or Fraction(0))
        if works and off is None:
            answer = "%s in all for the leave year, bank holidays included. %s on their working days. How many are left to book depends on whether they have %s off, so ask that first." % (
                many(entitled, unit), lands, "that day" if falls == 1 else "those days")
            result["ask"] = ASK["off"]
            checks.append("ASK BEFORE SAYING WHAT'S LEFT TO BOOK: " + ASK["off"])
        elif works:
            left = entitled - charged
            result["left_to_book"] = left
            working.append("%s less %s%s = %s" % (show(entitled), "%s hours for " % show(charged) if hours and off else "", "%s on their working days, all of them off" % show(falls) if off == falls else "%d they have off" % off, show(left)))
            answer = "%s in all for the leave year. %s on their working days%s, which leaves %s to book%s." % (
                many(entitled, unit), lands, "" if not falls else " and they have %s off" % (
                    "it" if falls == 1 and off else "them" if off == falls else "none of them" if not off else "%d of them" % off), many(left, unit),
                "" if not off else ", if %s out of their holiday" % ("it comes" if off == 1 else "those come"))
            if left < 0:
                answer = answer.replace("which leaves %s to book" % many(left, unit), "which is %s more than they have" % many(-left, unit))
                checks.append("They don't have enough holiday for every bank holiday on their working days, and there's none left to book. Agree before then "
                              "what happens on the extra %s: work it, work another day, or have it off as well." % many(-left, unit))
            if off:
                book.get("bank-holiday-notice", start)
                checks.insert(0, "BEFORE TAKING THEM OFF THEIR HOLIDAY: being closed that day isn't enough. Either the contract says bank holidays come out of their holiday, or you give them notice, at least "
                                 "twice as many days as the holiday: 2 days before, for 1 day.")
    elif works and not alike and not hours:
        del result["share"]
        answer = "%s in the leave year, and %s on their working days." % (many(Fraction(len(events)), "bank holiday"), "1 falls" if falls == 1 else "%s fall" % show(falls))
        if works != full:
            result["ask"] = ASK["same_length"]
            checks.append("ASK BEFORE SAYING WHAT A FAIR SHARE IS: " + ASK["same_length"])
    elif works:
        gap = round_up(share * average) - falls_hours
        result["gap"] = gap
        fair = "%s on their working days%s. A fair share is %s off" % (
            "1 bank holiday falls" if falls == 1 else "%s bank holidays fall" % show(falls), ", %s in all" % many(falls_hours, "hour") if hours else "", many(round_up(share * average), unit))
        if gap > 0:
            answer = "%s, so %s more off would make it even." % (fair, many(gap, unit))
        elif gap < 0:
            answer = "%s. If they have them all off, %s would come out of their other holiday." % (fair, many(-gap, unit))
        else:
            answer = "%s, so it's even." % fair
    elif not alike:
        del result["share"]
        answer = "%s in the leave year. A fair share depends on whether every one of their working days is the same length, so ask that first." % many(Fraction(len(events)), "bank holiday")
        result["ask"] = ASK["same_length"]
    else:
        answer = "A fair share of the %d bank holidays is %s." % (total, many(round_up(share), "day"))

    if not works:
        checks.append("Their days change, so nobody can count in advance which bank holidays they'll be due to work. Take one off "
                      "their holiday each time they're off on a bank holiday they were due to work.")
    checks += [
        "Bank holidays are only a right to time off if the contract says so. The law only asks for 5.6 weeks' holiday in all.",
        "Only count a bank holiday against someone's holiday if it's a day they usually work and they have it off.",
        "A bank holiday that falls while they're off sick or on family leave doesn't use up their holiday.",
    ]
    if hours:
        checks.append("Holiday here is in hours. A day off uses up the hours they'd have worked that day.")
    elif alike:
        checks.append("Every day here is one of their own working days, all the same length.")
    checks += [
        "This is for a whole leave year in the job, on the same number of days a week.",
    ]
    usual = 9 if nation == "scotland" else 8
    if f.get("on_top_of") and total != usual:
        checks.append("This leave year has %d bank holidays for a full-timer, not the usual %d. If the contract promises a set number, "
                      "such as 25 days plus 8, add them up and use --included-in 33 instead." % (total, usual))
    if start.month != 1:
        checks.append("Easter moves, so a leave year that doesn't start in January can have more or fewer bank holidays than the last one.")
    if nation == "scotland":
        checks.append("In Scotland many employers choose which bank holidays to give. If full-timers don't get all %d, this count is too high." % total)
    checks.append("Extra bank holidays are sometimes announced later. The contract decides whether they're given.")
    who = "%s, leave year %s to %s, works %s" % (
        nation.capitalize(), nice(start), nice(end), ", ".join(NAMES[d] + (" (%s)" % many(hours[d], "hour") if hours else "") for d in works) if works else many(per_week, "day") + " a week")
    return {"who": who, "answer": answer, "working": working, "check": checks, "result": result, "sources": book.sources()}


def parser():
    p = new_parser(__doc__)
    p.add_argument("--nation", help="england, wales or scotland")
    p.add_argument("--leave-year-start", help="first day of the leave year, year-month-day")
    p.add_argument("--works", help="the days of the week they work, like tue,wed,thu")
    p.add_argument("--days-per-week", help="days a week on average, if the days change from week to week")
    p.add_argument("--same-length", help="is every one of their working days the same length? yes or no")
    p.add_argument("--day-hours", help="when the days differ in length: the hours on each, like mon=8,tue=8,wed=4")
    p.add_argument("--on-top-of", help="a full-timer's holiday in days, when bank holidays are given on top of it")
    p.add_argument("--included-in", help="a full-timer's holiday in days, when bank holidays are counted in it")
    p.add_argument("--has-off", help="do they have the bank holidays on their working days off? all, none, how many, or the dates")
    p.add_argument("--full-time-works", help="a full-timer's days of the week (mon,tue,wed,thu,fri if not given)")
    return p


def main(argv=None):
    return run(parser(), work_out, HEADS, argv)


if __name__ == "__main__":
    sys.exit(main())
