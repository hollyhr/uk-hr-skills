#!/usr/bin/env python3
"""UK statutory holiday sums, with the working shown.

Standard library only. Python 3.8 or later. Reads the dated rules in rates/holiday.json.
Great Britain only. It sends nothing anywhere and keeps nothing.

It refuses, with a reason, when a fact is missing, when the kind of contract
does not match the facts given, or when a rule is past its "use until" date.

Examples
  Three days a week, all year:
    holiday.py --contract regular --why "same 3 days every week, all year" \\
      --nation england --started before --days-per-week 3

  Leaver, 4 days a week, 10 days taken:
    holiday.py --contract regular --why "same 4 days every week, all year" \\
      --nation wales --leave-year-start 2026-04-01 --started before \\
      --leaving-date 2026-07-25 --days-per-week 4 --taken-days 10

  Zero hours, paid monthly, hours worked in each pay period so far:
    holiday.py --contract irregular --why "hours change every week" \\
      --nation scotland --leave-year-start 2026-04-01 --hours-worked 68,74,51.5

Exit codes: 0 answer given, 2 more facts needed, 3 refused.
"""
import re
import sys
from datetime import date, timedelta
from fractions import Fraction

from common import (
    NATIONS, NeedFacts, Refuse, Rulebook, day, days_a_year, days_between, load_rules, many, months_started, nearest_hour, new_parser, nice,
    number, round_down, round_up, round_up_half, run, show, shown_exact, year_end)

CALCULATOR = "https://www.gov.uk/calculate-your-holiday-entitlement"
CONTRACTS = {
    "regular": "the same hours all year round (regular hours)",
    "irregular": "irregular hours",
    "part-year": "part-year work",
}
HEADS = (("CONTRACT", "contract_text"), ("BECAUSE", "why"), ("ANSWER", "answer"))


# ---------- the sums ----------

ASK = {
    "contract": "Do they work the same hours all year round, irregular hours, or only part of the year "
                "(with unpaid weeks they don't work)?",
    "why": "What in the contract or working pattern makes it that kind? (say it in a few words)",
    "nation": "Is the job in England, Scotland or Wales? (Northern Ireland has its own rules)",
    "started": "Were they in the job before this leave year began, or what date did they start?",
    "leave_year_start": "What date does the leave year start? (if the contract doesn't say, "
                        "it starts on the first day of the job, and on the same date each year after)",
    "pattern": "How many days a week do they work? (for shifts: how many shifts in how many days)",
    "hours_worked": "How many hours did they work in each pay period since the leave year began?",
    "until": "What date do you want the balance on? (the day the job really ends, or a date to check. Notice paid instead of worked doesn't move it)",
    "taken": "How much of this leave year's holiday have they already taken? (0 if none)",
}


SHARED = {"contract", "why", "nation", "leave_year_start", "started", "leaving_date", "on", "taken_hours", "carried_over_hours",
          "contract_weeks"}
BELONGS = {
    "regular": SHARED | {"days_per_week", "hours_per_week", "shifts", "every", "contract_days", "full_time_holiday",
                         "full_time_week", "taken_days", "carried_over_days"},
    "irregular": SHARED | {"hours_worked", "usual_day_hours"},
}
BELONGS["part-year"] = BELONGS["irregular"]


def check_belongs(f):
    """Refuse a fact this kind of contract can't use. Leaving it out quietly would give a wrong figure."""
    extra = sorted(set(f) - BELONGS[f["contract"]])
    if not extra:
        return
    names = ", ".join("--" + e.replace("_", "-") for e in extra)
    if f["contract"] == "regular":
        raise Refuse("%s can't be used for regular hours. Hours worked in each pay period are only for irregular hours or "
                     "part-year work. Someone with the same hours all year gets 5.6 weeks of their own working week, not 12.07%%." % names)
    raise Refuse("%s can't be used for irregular hours or part-year work. That holiday is worked out from the hours actually "
                 "worked, and is kept in hours." % names)


def has_balance(f):
    return any(f.get(k) is not None for k in ("taken_days", "taken_hours", "carried_over_days", "carried_over_hours"))


def check_common(f, today):
    if f.get("nation") == "northern-ireland":
        raise Refuse("These sums are checked for England, Scotland and Wales only. Northern Ireland has its own "
                     "holiday law: see https://www.nidirect.gov.uk/articles/holiday-entitlements")
    missing = [ASK[k] for k in ("contract", "why", "nation") if not f.get(k)]
    if missing:
        raise NeedFacts(missing + extra_questions(f))
    if len(f["why"].split()) < 2:
        raise NeedFacts([ASK["why"]] + extra_questions(f))
    if hours_changed(f["why"], f["contract"]):
        raise Refuse("The reason given (\"%s\") says their days or hours changed. If that's during this leave year, one sum isn't right for all of it, and this script can't split it. "
                     "Ask Acas: 0300 123 1100. If it was before this leave year began, leave it out of --why." % f["why"])
    if contradicts(f["contract"], f["why"]):
        raise NeedFacts(["The reason given (\"%s\") doesn't sound like %s. Which is right? Under the contract, are the paid hours the same every week, all year; "
                         "do they change from one pay period to the next; or are there weeks with no work and no pay?" % (f["why"], CONTRACTS[f["contract"]])])
    if f["contract"] == "regular":
        given = [day(f[k], k.replace("_", "-")) if f.get(k) and f[k] != "before" else None for k in ("leave_year_start", "started")]
        when = unclear_date(f["why"], *given, today=today)
        if when:
            raise NeedFacts(["The reason given (\"%s\") has a date in it: \"%s\". Have their days or hours a week changed since this leave year began, or are they about to? "
                             "If they have, one sum isn't right for the whole year: ask Acas on 0300 123 1100. If they haven't, leave the date out of --why." % (f["why"], when)])


NOT = r"(?<!not )(?<!never )(?<!no )(?<!n't )(?<!without )(?<!isn't )"
CHANGES = (r"\bbank (staff|worker|shifts)\b|\bad[- ]?hoc\b(?! overtime)|\b(called|come|comes|brought|asked) in (when|if|as)\b|" + NOT + r"\bzero[- ]hours?\b|\bcasual\b|" + NOT + r"\birregular\b|\bno (fixed|set|regular|guaranteed) (days|hours|pattern)|\bguarantees? no (days|hours|work)|\bfluctuat|\bannuali[sz]ed\b|\bas and when\b|" + NOT + r"\b(variable|varying|changing) (paid |contracted |weekly )?(hours|shifts|rota)\b|"
           r"\b(hours|days|shifts|rota)\b[^,.;]{0,20}" + NOT + r"\b(vary|varies|varied|change|changes|differ|differs|variable)\b(?! (between|within) (the )?(two|weeks? (one|1|a)))(?! (in length|by day|(from )?(each )?day to day|between days))")
UNPAID_WEEKS = NOT + r"\bterm[- ]time\b|" + NOT + r"\bseasonal\b|" + NOT + r"\bunpaid\b(?! (lunch|meal|tea|rest|dinner|coffee))[^,.;]{0,20}\b(weeks?|holidays?|breaks?|vacations?|summers?)\b|" + NOT + r"\b(weeks?|summers?|holidays?) (off )?unpaid\b|" + NOT + r"\bweeks? (off )?(with no|without) (work|pay)\b|\b(no|without) pay\b[^,.;]{0,25}\b(weeks?|holidays?|breaks?|vacations?|summers?|closure|shutdown)\b|" + NOT + r"\bunpaid (\w+ )?(closure|shutdown)\b"
SAME = r"\b(same|fixed|set) (\d+(\.\d+)? |\w+ )?(days|hours|shifts|days and hours|hours and days|pattern)\b[^,.;]{0,20}\b(every|each) week\b[^.;]{0,12}\ball year\b"


TOO_MANY_WEEKS = "%s weeks' holiday a year can't be right. If that's days, use --contract-days. If not, check the contract."


CHANGED = (NOT + r"\b(reduced|cut|increased|changed|dropped) (\w+ ){0,3}(hours|days|shifts)\b[^.;]{0,12}\b(in|on|from|since|during|half ?way|part|last|this|after|mid)\b|"
           r"\b(hours|days|shifts) (\w+ )?" + NOT + r"(reduced|cut|increased|dropped|changed)\b(?![^.;]{0,20}\b(every|each)\b)|\b(was|were)\b[^.;]{0,30}\b(until|till|now)\b|"
           r"\b(until|till)\b[^.;]{0,20}\b(then|now)\b|\b(reduced|cut|increased|dropped|moved|changed|switched|went|gone|going) (down |up |over )?(from|to)\b|\b(reduced|increased|changed|cut|went (up|down)) (in|on|since|part[- ]?way)\b|\bused to (work|do)\b|\bfrom \w+ (days?|hours?) (a week )?to \w+\b|"
           r"\d( ?(days?|hours?|hrs?))?( a week)? (until|till|before) (\d|(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec|christmas|easter|summer|the )[a-z]*\b)")
THEN = r"\bthen \w+ (days?|hours?|hrs?|from|since|after)\b|\bthen \d"  # a change, unless it's a rota that goes round again
REPEATS = r"\b(rota|repeat(s|ing|ed)?|fortnight(ly)?|alternat(e|es|ing)|week (one|two|1|2|a|b)|every (other|second) week)\b"
CLOCK = r"\d{1,2}([:.]\d\d)?\s?([ap]\.?m\b\.?)?"
# "9 until 5", "from 8.30am to 4pm" and "until 3pm" are the time of day. "From 5 to 3 days" and "until 3 June" aren't.
TIMES = (r"\b(from )?" + CLOCK + r"\s?(-|\u2013|to|until|till)\s?" + CLOCK + r"(?![\d/.-])(?!\s?(days?|hours?|hrs?|shifts?|a week)\b)|"
         r"\b(from|until|till|by) \d{1,2}([:.]\d\d)?\s?[ap]\.?m\b\.?")
MONTHS = ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec")
MONTH = r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sept?(?:ember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
WHEN = re.compile(r"\b(?P<word>since|from|until|till|before|after|starting|as of|as from)\s+(?:the\s+)?(?:(?:start|end|beginning|middle) of\s+|mid[- ]|early\s+|late\s+)?(?:the\s+)?(?P<date>"
                  r"(?P<iso>\d{4}-\d\d-\d\d)|(?P<slash>\d{1,2}[/.-]\d{1,2}[/.-]\d{2,4})|(?:\d{1,2}(?:st|nd|rd|th)?\s+(?:of\s+)?)?(?P<month>" + MONTH + r")\b(?:\s+\d{1,2}(?:st|nd|rd|th)?\b(?!\d))?,?(?:\s*(?P<year>(?:19|20)\d\d))?|"
                  r"(?P<only>(?:19|20)\d\d)\b|(?:christmas|xmas|new year|easter|spring|summer|autumn|winter|(?:next|last|this) (?!leave|job)\w+|now|today|tomorrow|yesterday)\b[^,.;]{0,20})", re.I)


def latest(found):
    """The last day a date in the reason could be, or None when it doesn't say which year."""
    if found["iso"]:
        return date(*map(int, found["iso"].split("-")))
    if found["slash"]:
        d, m, y = map(int, re.split(r"[/.-]", found["slash"]))
        return date(y + 2000 if y < 100 else y, m, d)
    if found["only"]:
        return date(int(found["only"]), 12, 31)
    if found["month"] and found["year"]:
        month, year = MONTHS.index(found["month"][:3].lower()) + 1, int(found["year"])
        return date(year + month // 12, month % 12 + 1, 1) - timedelta(days=1)
    return None


def unclear_date(why, start, began, today):
    """A date in the reason that could be when their hours changed. None if there isn't one: "3 days a week since June 2024" is how
    long they've done it, when that's before this leave year, and "from 14 September" is only when they joined."""
    for found in WHEN.finditer(re.sub(TIMES, " ", why, flags=re.I)):
        try:
            on = latest(found)
        except ValueError:
            on = None
        since = found["word"].lower() not in ("until", "till", "before")
        if since and on and on < (start or date(today.year - 1, today.month, 1)):
            continue
        if since and began and found["month"] and MONTHS.index(found["month"][:3].lower()) + 1 == began.month and int(found["year"] or began.year) == began.year:
            continue
        return found.group(0).strip()
    return None


def hours_changed(why, contract="regular"):
    """True when the reason given says that their days or hours changed part-way through. Hours that change are the whole point
    of irregular work, so there it's only a move to or from fixed hours."""
    why = re.sub(TIMES, " ", why, flags=re.I)
    if contract != "regular":
        return bool(re.search(r"\b(was|were|used to|until|till|moved|switched|previously|formerly|then|now)\b", why, re.I)
                    and re.search(NOT + r"\b(fixed|set|regular|permanent|salaried|full[- ]time)\b(?! by)", why, re.I)
                    and re.search(CHANGES, why, re.I))
    return bool(re.search(CHANGED, why, re.I) or re.search(THEN, why, re.I) and not re.search(REPEATS, why, re.I))


def contradicts(contract, why):
    """True when the reason given describes another kind of contract: the easiest way to get a right sum on the wrong facts."""
    if contract == "regular":
        return bool(re.search(CHANGES + "|" + UNPAID_WEEKS, why, re.I))
    return bool(re.search(SAME, why, re.I)) and not re.search(CHANGES + "|" + UNPAID_WEEKS, why, re.I)


def extra_questions(f):
    """Everything else still missing, so the person is asked once."""
    out = []
    if f.get("contract") in ("irregular", "part-year"):
        # Hours worked since 1 April 2025 are always in a leave year that began on or after 1 April 2024, so 12.07% needs no date.
        if not f.get("leave_year_start") and any(f.get(k) is not None for k in ("started", "leaving_date", "on", "taken_hours", "carried_over_hours", "usual_day_hours")):
            out.append(ASK["leave_year_start"])
        if not re.search(r"\d", f.get("hours_worked") or ""):
            out.append(ASK["hours_worked"])
        if (f.get("leaving_date") or f.get("on") or f.get("carried_over_hours") is not None) and f.get("taken_hours") is None:
            out.append(ASK["taken"])
    elif f.get("contract") == "regular":
        if not f.get("started"):
            out.append(ASK["started"])
        dated = f.get("leaving_date") or f.get("on") or has_balance(f) or (f.get("started") and f["started"] != "before")
        if dated and not f.get("leave_year_start"):
            out.append(ASK["leave_year_start"])
        if not f.get("days_per_week") and not (f.get("shifts") and f.get("every")):
            out.append(ASK["pattern"])
        if (f.get("leaving_date") or f.get("on") or has_balance(f)) and f.get("taken_days") is None and f.get("taken_hours") is None:
            out.append(ASK["taken"])
        if has_balance(f) and not f.get("leaving_date") and not f.get("on"):
            out.append(ASK["until"])
    return out


def pattern(f, book, on):
    """Average days (or shifts) a week, and the average working day in hours."""
    if f.get("days_per_week") and (f.get("shifts") or f.get("every")):
        raise Refuse("Give days a week or a shift pattern, not both.")
    if f.get("shifts"):
        shifts, every = number(f["shifts"], "shifts"), number(f["every"], "every")
        if not 0 < shifts <= every:
            raise Refuse("A shift pattern needs at least one shift, and no more shifts than days.")
        per_week, unit = shifts / every * 7, "shift"
        lines = ["%s shifts every %s days: %s ÷ %s × 7 = %s shifts a week"
                 % (show(shifts), show(every), show(shifts), show(every), shown_exact(per_week, 3))]
    else:
        per_week, unit, lines = number(f["days_per_week"], "days-per-week"), "day", []
        if not 0 < per_week <= 7:
            raise Refuse("Days a week must be more than 0 and no more than 7.")
    average_day = None
    if f.get("hours_per_week"):
        hours = number(f["hours_per_week"], "hours-per-week")
        average_day = hours / per_week
        if not 0 < average_day <= 24:
            raise Refuse("%s hours over %s a week can't be right. Check both numbers."
                         % (show(hours), many(per_week, unit)))
        book.get("holiday-hours", on)
        lines.append("Average working %s: %s hours ÷ %s = %s hours"
                     % (unit, show(hours), show(per_week), shown_exact(average_day)))
    elif unit == "shift":
        book.get("holiday-hours", on)
    return per_week, unit, average_day, lines


def read_dates(f):
    """The leave year and the dates in it. Any date outside the leave year is refused."""
    start = day(f["leave_year_start"], "leave-year-start") if f.get("leave_year_start") else None
    end = year_end(start) if start else None
    began = None if f.get("started") in (None, "before") else day(f["started"], "started")
    leaving = day(f["leaving_date"], "leaving-date") if f.get("leaving_date") else None
    on = day(f["on"], "on") if f.get("on") else None
    if leaving and on:
        raise Refuse("Give a leaving date or a date to check, not both.")
    for d, name in ((began, "start date"), (leaving, "leaving date"), (on, "date to check")):
        if d and not start <= d <= end:
            raise Refuse("The %s, %s, is outside the leave year %s to %s. Check the leave year, or do each year on its own."
                         % (name, nice(d), nice(start), nice(end)))
    if began and (leaving or on) and (leaving or on) < began:
        raise Refuse("That date is before the job started.")
    return start, end, began, leaving, on


def regular(f, book):
    """Someone who works the same hours all year round."""
    missing = extra_questions(f)
    if missing:
        raise NeedFacts(missing)

    start, end, began, leaving, on = read_dates(f)
    until = leaving or on
    rule = book.get("holiday-weeks", start)
    weeks, cap = Fraction(rule["weeks"]), Fraction(rule["cap_days"])

    per_week, unit, avg, working = pattern(f, book, start)
    uncapped = weeks * per_week
    legal = min(uncapped, cap)
    if uncapped > cap:
        working.append("Legal minimum for a full year: 5.6 × %s = %s, but the law stops at %s"
                       % (shown_exact(per_week, 3), shown_exact(uncapped), many(cap, unit)))
    else:
        working.append("Legal minimum for a full year: 5.6 weeks × %s = %s"
                       % (shown_exact(per_week, 3), shown_exact(legal) + (" " + unit + "s")))

    # what the contract gives, if more is known
    contract = None
    if unit == "shift" and (f.get("contract_days") or f.get("full_time_holiday")):
        raise Refuse("A shift isn't the same as a day's holiday, so days can't be used with a shift pattern. "
                     "Give the contract's holiday in weeks: --contract-weeks.")
    if sum(1 for k in ("contract_days", "contract_weeks", "full_time_holiday") if f.get(k)) > 1:
        raise Refuse("Give this person's own contract holiday, in days or in weeks, or the full-timers' holiday. Only one of them.")
    if f.get("full_time_week") and not f.get("full_time_holiday"):
        raise Refuse("A full-time week needs the full-timers' holiday with it.")
    if f.get("contract_days"):
        contract = days_a_year(f["contract_days"], "contract-days")
        working.append("Their contract gives %s for a full year" % many(contract, unit))
    elif f.get("contract_weeks"):
        given = number(f["contract_weeks"], "contract-weeks")
        if given > 26:
            raise Refuse(TOO_MANY_WEEKS % show(given))
        contract = given * per_week
        working.append("Their contract gives %s weeks: %s × %s = %s %ss for a full year"
                       % (show(given), show(given), shown_exact(per_week, 3), shown_exact(contract), unit))
    elif f.get("full_time_holiday"):
        full, week = days_a_year(f["full_time_holiday"], "full-time-holiday"), number(f.get("full_time_week") or "5", "full-time-week")
        if not 0 < week <= 7:
            raise Refuse("The full-time week must be more than 0 and no more than 7 days.")
        if per_week > week:
            raise Refuse("They work more days than a full-timer, so a full-timer's holiday can't be shared out in proportion. "
                         "Leave it out for the legal minimum, or give what their own contract says.")
        book.get("part-time-equal", start)
        contract = full * per_week / week
        working.append("In proportion to full-timers: %s ÷ %s × %s = %s for a full year"
                       % (many(full, unit), show(week), shown_exact(per_week, 3), shown_exact(contract) + " " + unit + "s"))
    checks = []
    year = legal
    if contract is not None:
        if contract < legal:
            checks.append("BELOW THE LEGAL MINIMUM: %s is less than %s. The legal minimum is used here."
                          % (many(round_down(contract), unit), many(round_up(legal), unit)))
        year = max(legal, contract)

    result = {"unit": unit, "full_year": year, "legal_full_year": legal}

    def in_hours(value):
        return round_up(value * avg) if avg else None

    def spoken(value):
        text = many(value, unit)
        return text + (" (%s)" % many(in_hours(value), "hour") if avg else "")

    if not until and began in (None, start):
        amount = round_up(year)
        where = " (%s to %s)" % (nice(start), nice(end)) if start else ""
        result.update(kind="full-year", amount=amount, months=12, hours=in_hours(year))
        answer = "%s for a full leave year%s." % (spoken_exact(year, avg, unit), where)
    elif not until:
        book.get("holiday-starter", start)
        months = months_started(began, end)
        exact = year * months / 12
        amount = round_up_half(exact)
        working.append("Months started from %s to %s: %d" % (nice(began), nice(end), months))
        working.append("%s × %d ÷ 12 = %s, rounded up to the next half or whole %s = %s"
                       % (show(year), months, shown_exact(exact), unit, show(amount)))
        result.update(kind="starter", amount=amount, months=months, hours=in_hours(amount))
        answer = "%s from %s to the end of the leave year on %s." % (spoken(amount), nice(began), nice(end))
        if amount > round_up(year):
            checks.append("That's a little over a full year's %s, because GOV.UK rounds a starter's holiday up to the next half %s." % (many(round_up(year), unit), unit))
        checks.append("An employer may work out the first month by days worked instead of a full twelfth. This uses the full twelfth.")
        if contract is not None and contract > legal:
            checks.append("Above the legal minimum, the contract decides how a part year is worked out. This uses the same method for all of it.")
    else:
        book.get("holiday-leaver", start)
        first = began or start
        employed, length = days_between(first, until), days_between(start, end)
        exact = year * employed / length
        amount = round_up(exact)
        carried, taken, in_unit = balance_inputs(f, avg, unit)
        working.append("In the job for %d of the %d calendar days in the leave year (%s to %s)"
                       % (employed, length, nice(first), nice(until)))
        working.append("%s × %d ÷ %d = %s, rounded up = %s" % (show(year), employed, length, shown_exact(exact, 3), many(amount, unit)))
        if in_unit == "hour":
            earned = in_hours(exact)
            working.append("In hours: %s × %s = %s" % (shown_exact(exact, 3), shown_exact(avg), many(earned, "hour")))
        else:
            earned = amount
        left = earned + carried - taken
        working.append(balance_line(earned, carried, taken, left))
        result.update(kind="leaver" if leaving else "on-date", amount=earned, taken=taken, carried=carried,
                      left=left, balance_unit=in_unit, days_employed=employed, days_in_year=length)
        verb = "By %s they have earned %s%s" % (
            nice(until), many(earned, in_unit), " and carried over %s" % show(carried) if carried else "")
        if left >= 0:
            answer = "%s, taken %s, and have %s left%s." % (verb, many(taken, in_unit), many(left, in_unit),
                                                            " to take or be paid for" if leaving else "")
        else:
            answer = "%s and taken %s: %s more than earned." % (verb, many(taken, in_unit), many(-left, in_unit))
            if leaving:
                book.get("holiday-overtaken", start)
                checks.append("Pay can only be taken back for the extra if that was agreed in writing beforehand.")
        if leaving and contract is not None and contract > legal:
            legal_part = legal * employed / length
            legal_part = in_hours(legal_part) if in_unit == "hour" else round_up(legal_part)
            result["legal_amount"] = legal_part
            checks.append("The legal minimum part is %s. Untaken legal minimum holiday must be paid when someone leaves; "
                          "above that, the contract decides." % many(legal_part, in_unit))
        if on:
            checks.append("This is the share of the year earned so far. Someone past their first year can normally book the "
                          "whole year's holiday, subject to the employer agreeing the dates.")
            if began:
                book.get("holiday-starter", start)
                months = months_started(began, on)
                so_far = round_up_half(year * months / 12)
                so_far = in_hours(so_far) if in_unit == "hour" else so_far
                result["can_take_so_far"] = so_far
                checks[-1] = ("In the first year of a job a twelfth is added at the start of each month. By this date that "
                              "makes %s they could have taken in all. The figure above is what they would be owed if they left."
                              % many(so_far, in_unit))
            else:
                checks.append("If they are still in their first 12 months in the job, what they can take so far is limited "
                              "to a twelfth for each month started. This sum doesn't work that out across two leave years.")
    if f.get("hours_per_week") and until and f.get("taken_hours") is None:
        checks.append("This counts days of equal length. If their days differ in length, give the holiday taken in hours.")
    if f.get("hours_per_week") is None and f.get("shifts") is None:
        checks.append("This counts days of equal length. If their days differ in length, give the hours a week and work in hours.")
    if contract is None:
        checks.append("This is the legal minimum. Their contract may give more, never less.")
    checks.append("Bank holidays can be part of this or on top of it: the contract decides.")
    return result, answer, working, checks


def spoken_exact(year, avg, unit):
    text = many(round_up(year), unit)
    return text + (" (%s)" % many(round_up(year * avg), "hour") if avg else "")


def balance_line(earned, carried, taken, left):
    end = "%s left" % show(left) if left >= 0 else "%s taken beyond what was earned" % show(-left)
    return "%s earned%s, less %s taken = %s" % (
        show(earned), " + %s carried over" % show(carried) if carried else "", show(taken), end)


def balance_inputs(f, avg, unit):
    """Taken and carried over, all in one unit."""
    if f.get("taken_hours") is not None or f.get("carried_over_hours") is not None:
        if f.get("taken_days") is not None or f.get("carried_over_days") is not None:
            raise Refuse("Give holiday taken and carried over in days or in hours, not a mix.")
        if not avg:
            raise NeedFacts(["How many hours a week do they work? (needed to work in hours)"])
        return (number(f.get("carried_over_hours") or "0", "carried-over-hours"),
                number(f.get("taken_hours") or "0", "taken-hours"), "hour")
    return (number(f.get("carried_over_days") or "0", "carried-over-days"),
            number(f.get("taken_days") or "0", "taken-days"), unit)


def irregular(f, book):
    """Irregular hours, or only part of the year."""
    missing = extra_questions(f)
    if missing:
        raise NeedFacts(missing)
    start, end, began, leaving, on = read_dates(f)
    until = leaving or on
    rule = book.get("holiday-irregular", start)
    legal = book.get("holiday-weeks", start)
    percent, weeks = Fraction(rule["percent"]), Fraction(legal["weeks"])
    above_legal, working, checks = False, [], []
    if f.get("contract_weeks"):
        given = number(f["contract_weeks"], "contract-weeks")
        if given > 26:
            raise Refuse(TOO_MANY_WEEKS % show(given))
        if given < weeks:
            checks.append("BELOW THE LEGAL MINIMUM: the contract's %s weeks is less than 5.6 weeks. The legal minimum is used here."
                          % show(given))
        above_legal = given > weeks
        if above_legal:
            percent = Fraction(round(given / (52 - given) * 10000), 100)
            working.append("Contract gives %s weeks: %s ÷ (52 − %s) = %s%% of hours worked"
                           % (show(given), show(given), show(given), show(percent)))
    typed = f["hours_worked"].strip()
    # "8,05" could be 8.05 and "1,600" one number. "04 05" can only be two short weeks.
    if re.search(r"(^|[\s,])0\d" if "," in typed else r"(^|\s)0\d\d", typed) or re.search(r"(^|[\s,])[1-4],\d{3}(?!\d)", typed):
        raise Refuse("hours worked: it isn't clear whether that's one number over a thousand or two pay periods. Leave out commas inside a number, and put a space "
                     "between pay periods. Got: %s" % f["hours_worked"])
    periods = [p for p in re.split(r"[,\s]+", f["hours_worked"].strip()) if p]
    if len(periods) > 53:
        raise Refuse("That's more than a year of pay periods. Do each leave year on its own.")
    total, zero = Fraction(0), False
    for index, text in enumerate(periods, 1):
        hours = number(text, "hours worked")
        if hours > 744:
            raise Refuse("%s hours in one pay period can't be right. Give each pay period on its own." % show(hours))
        if hours > 320:
            checks.append("%s hours in one pay period is a lot. Check it isn't several pay periods added up, or part of a bigger number." % show(hours))
        exact = hours * percent / 100
        earned = nearest_hour(exact)
        zero = zero or (hours > 0 and earned == 0)
        total += earned
        working.append("Pay period %d: %s hours × %s%% = %s, to the nearest hour = %s"
                       % (index, show(hours), show(percent), shown_exact(exact, 4), show(earned)))
    if until or began:
        lasted = days_between(began or start, until or end)
        worked = sum((number(p, "hours worked") for p in periods), Fraction(0))
        if worked > lasted * 24:
            raise Refuse("%s hours can't fit between %s and %s. Give only the hours worked between those dates." % (show(worked), nice(began or start), nice(until or end)))
        if worked > lasted * 12:
            checks.append("%s hours between %s and %s is more than 12 hours a day, every day. Check the hours are only from those dates." % (show(worked), nice(began or start), nice(until or end)))
    if len(periods) > 1:
        working.append("Added together: %s" % many(total, "hour"))
    usual = number(f["usual_day_hours"], "usual-day-hours") if f.get("usual_day_hours") else None
    if usual is not None and not 0 < usual <= 24:
        raise Refuse("A usual working day must be more than 0 and no more than 24 hours.")
    if above_legal and usual:
        checks.append("The 28-day limit is only for the legal minimum. This contract gives more, so the limit wasn't used.")
    if not above_legal and usual:
        limit = round_up(Fraction(legal["cap_days"]) * usual)
        if total > limit:
            total = limit
            working.append("The law stops at 28 days: 28 × %s hours = %s" % (show(usual), many(total, "hour")))
    elif not above_legal:
        checks.append("The law stops at 28 days a year. To check that, give the length of their usual working day.")
    result = {"kind": "irregular", "unit": "hour", "amount": total, "percent": percent}
    span = "from %s to %s" % (nice(began or start), nice(until) if until else "the end of the last pay period given") if start else "in %s, if the hours were all worked since 1 April 2025" % (
        "that pay period" if len(periods) == 1 else "those %d pay periods" % len(periods))
    if not start:
        checks.append("For hours worked before 1 April 2025, the date the leave year starts is needed: 12.07% only covers leave years that began on or after 1 April 2024.")
    if has_balance(f):
        taken = number(f["taken_hours"], "taken-hours")
        carried = number(f.get("carried_over_hours") or "0", "carried-over-hours")
        left = total + carried - taken
        working.append(balance_line(total, carried, taken, left))
        result.update(taken=taken, carried=carried, left=left)
        answer = "%s earned %s%s, %s taken" % (many(total, "hour"), span, " and %s carried over" % show(carried) if carried else "", show(taken))
        if left >= 0:
            answer += ", %s left%s." % (show(left), " to take or be paid for" if leaving else "")
        else:
            book.get("holiday-overtaken", start)
            answer += ": %s more than earned." % many(-left, "hour")
            checks.append("If they are leaving, pay can only be taken back for the extra if that was agreed in writing beforehand.")
    else:
        answer = "%s earned %s." % (many(total, "hour"), span)
    if until:
        checks.append("The hours must run up to %s and no further. Check that the last pay period given ends there." % nice(until))
    if zero:
        checks.append("A pay period with only a few hours rounds to no holiday. GOV.UK says rounding up may be right for "
                      "someone paid weekly who works 4 hours a week or less.")
    checks += [
        "Give each pay period on its own: adding them up first can change the rounding.",
        "Pay periods that include sick leave or family leave need a different sum, which this doesn't do. See %s" % rule["source"],
        "Holiday is added at the end of each pay period, so nobody can say in advance what the year will come to.",
    ]
    if not above_legal:
        checks.append("This is the legal minimum. Their contract may give more, never less.")
    return result, answer, working, checks


def before_any_pay(f):
    """What to confirm before final pay. Each of these can turn a right sum into a wrong payment."""
    out = ["is %s the day the job really ends? Notice they work, or spend at home on normal pay, counts. Notice you pay instead of having them work it doesn't: the job ends when they "
           "go, and no more holiday builds up after that." % nice(day(f["leaving_date"], "leaving-date")),
           "does the holiday taken include every bank holiday they had off? Leave out any that fell during sick leave, maternity leave or other family leave: those don't use up holiday."]
    if f.get("started") in (None, "before") and f.get("carried_over_days") is None and f.get("carried_over_hours") is None:
        out.append("was any holiday carried over from last year? None is counted here.")
    if not any(f.get(k) for k in ("contract_days", "contract_weeks", "full_time_holiday")):
        out.append("does the contract give more than the legal minimum? Only the minimum is counted here.")
    return ["BEFORE ANY PAY, CONFIRM: " + question for question in out]


def work_out(facts, today=None, rules=None):
    """The one way in. Facts are the command-line names with underscores."""
    f = {k: v for k, v in facts.items() if v is not None and v != ""}
    unknown = f.get("contract") and f["contract"] not in CONTRACTS
    if unknown:
        raise Refuse("The kind of contract must be regular, irregular or part-year.")
    if f.get("nation") and f["nation"] not in NATIONS:
        raise Refuse("The nation must be one of: " + ", ".join(NATIONS))
    check_common(f, today or date.today())
    check_belongs(f)
    book = Rulebook(today or date.today(), rules or load_rules("holiday"), "leave years beginning",
                    "Or use GOV.UK's calculator: " + CALCULATOR)
    result, answer, working, checks = (regular if f["contract"] == "regular" else irregular)(f, book)
    if f.get("leaving_date"):
        book.get("notice-paid", day(f["leaving_date"], "leaving-date"))
        checks = before_any_pay(f) + checks
    return {
        "contract": f["contract"], "contract_text": "treated as " + CONTRACTS[f["contract"]], "why": f["why"], "answer": answer,
        "working": working, "check": checks, "result": result, "sources": book.sources(),
    }


def parser():
    p = new_parser(__doc__)
    p.add_argument("--contract", help="regular, irregular or part-year")
    p.add_argument("--why", help="what makes it that kind of contract, in a few words")
    p.add_argument("--nation", help=", ".join(NATIONS))
    p.add_argument("--leave-year-start", help="first day of the leave year, year-month-day")
    p.add_argument("--started", help="'before' if in the job when the leave year began, or the start date")
    p.add_argument("--leaving-date", help="the day the job really ends, not the end of any notice that's paid instead of worked")
    p.add_argument("--on", help="work out what is earned, taken and left on this date")
    p.add_argument("--days-per-week", help="regular hours: days a week, 4.5 for a nine-day fortnight")
    p.add_argument("--hours-per-week", help="regular hours: hours a week, when days differ in length")
    p.add_argument("--shifts", help="regular shifts: how many shifts in the pattern")
    p.add_argument("--every", help="regular shifts: how many calendar days the pattern takes")
    p.add_argument("--contract-days", help="this person's own full-year holiday in days, if their contract says")
    p.add_argument("--full-time-holiday", help="what a full-timer gets in days, bank holidays included if they are part of it")
    p.add_argument("--full-time-week", help="days in a full-time week (5 if not given)")
    p.add_argument("--hours-worked", help="irregular or part-year: hours in each pay period, like 68,74,51.5")
    p.add_argument("--usual-day-hours", help="irregular or part-year: length of a usual working day")
    p.add_argument("--contract-weeks", help="weeks of holiday, if the contract gives it in weeks")
    p.add_argument("--taken-days")
    p.add_argument("--taken-hours")
    p.add_argument("--carried-over-days")
    p.add_argument("--carried-over-hours")
    return p


def main(argv=None):
    return run(parser(), work_out, HEADS, argv)


if __name__ == "__main__":
    sys.exit(main())
