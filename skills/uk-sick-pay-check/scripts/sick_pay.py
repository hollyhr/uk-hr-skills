#!/usr/bin/env python3
"""Statutory Sick Pay on the rules in force on the days someone was off, with the working shown.

Standard library only. Python 3.8 or later. Reads the dated rules in rates/sick-pay.json.
Great Britain only. It sends nothing anywhere and keeps nothing.

Examples
  Off sick Monday 1 to Friday 12 June 2026, works Monday to Friday, earned £3,700 in the 2 months before:
    sick_pay.py --nation england --first-day 2026-06-01 --last-day 2026-06-12 --works mon,tue,wed,thu,fri --earnings 3700 --over-months 2 --normal-paydays yes

  The same, when their average weekly earnings are already known, with an earlier spell in the 8 weeks before:
    sick_pay.py --nation wales --first-day 2026-06-01 --last-day 2026-06-12 --works mon,wed --weekly-earnings 145 --earlier 2026-05-04:2026-05-06

  Someone is coming up to 28 weeks of sick pay (the first day off is only needed for the dates):
    sick_pay.py --nation england --near-28-weeks yes --first-day 2026-08-03 --earlier none

Exit codes: 0 answer given, 2 more facts needed, 3 refused.
"""
import re
import sys
from datetime import date, timedelta
from fractions import Fraction

from common import (
    DAYS, NATIONS, NeedFacts, Refuse, Rulebook, add_months, day, days_between, load_rules, new_parser, nice, number, pounds, round_up, run, show,
    weekdays, yes_or_no)

HEADS = (("RULES USED", "rules"), ("ANSWER", "answer"))
EARNINGS_PAGE = "https://www.gov.uk/guidance/statutory-sick-pay-manually-calculate-your-employees-payments"
CALCULATOR = "Or use GOV.UK's calculator: https://www.gov.uk/calculate-statutory-sick-pay"
ASK = {
    "nation": "Is the job in England, Scotland or Wales? (Northern Ireland has its own guidance)",
    "first_day": "What was the first full day they were off sick? Count days they don't normally work, and don't count a day they did any work on.",
    "last_day": "What was the last day they were off sick? If they're still off, which day should it be worked out up to?",
    "works": "Which days of the week do they normally work?",
    "earnings": "What were they paid in total, before deductions, in the 8 weeks up to and including the last payday before they went sick (2 months if they're paid monthly)? "
                "Only count pay that National Insurance is due on, or would be if they earned enough: wages, overtime and bonuses, but not expenses you paid back. "
                "Or the average for one week, if it's already worked out from those weeks.",
    "worked": "Have they done any work for this employer yet, even part of a day? Statutory Sick Pay is only for someone who has. (then use --worked yes, or no)",
    "normal_paydays": "Was every payment in that total made on its normal payday, and were they paid the same way throughout, such as always weekly? "
                      "Holiday pay paid in advance is the usual reason it wasn't. (then use --normal-paydays yes, or no)",
    "earlier": "Were they off sick for a full day or more in the 8 weeks before that? If so, the first and last day each time, and the same again "
               "for the 8 weeks before each of those.",
}


def money(value):
    """Pounds, with 'about' in front when there's a part of a penny."""
    exact = (value * 100).denominator == 1
    return pounds(value) if exact else "about " + pounds(Fraction(round(value * 100), 100))


def count(n, thing):
    return "%d %s" % (n, thing if n == 1 else thing + "s")


def short_period(f):
    """Pay for less than 8 weeks only counts for someone new. Two months of monthly pay always covers it."""
    for key, least in (("over_weeks", 8), ("over_months", 2), ("over_days", 56)):
        if f.get("earnings") and f.get(key):
            return number(f[key], key.replace("_", "-")) < least
    return False


PAY_FACTS = ("weekly_earnings", "earnings", "contract_weekly_pay", "contract_monthly_pay", "contract_yearly_pay")
MOST = {"over_weeks": (8, "8 weeks"), "over_months": (2, "2 months")}


def average_earnings(f):
    """Average weekly earnings, never rounded, and how it was reached."""
    given = [k for k in PAY_FACTS if f.get(k)]
    if len(given) > 1:
        raise Refuse("Give one of these, not more: the average weekly earnings, the total and how long it covers, or the pay in their contract if they haven't been paid anything yet.")
    length_given = ["--" + k.replace("_", "-") for k in ("over_weeks", "over_months", "over_days", "wages_weeks") if f.get(k)]
    if given != ["earnings"] and (length_given or f.get("normal_paydays") and not yes_or_no(f["normal_paydays"], "normal-paydays")):
        raise Refuse("%s only goes with --earnings, a total. If the figure given is a total, use --earnings. If it's already an average for one week, leave the rest out."
                     % " and ".join(length_given or ["--normal-paydays no"]))
    if given[0].startswith("contract"):
        pay = number(f[given[0]], given[0].replace("_", "-"))
        average, how = {"contract_weekly_pay": (pay, " a week"), "contract_monthly_pay": (pay * 12 / 52, " × 12 ÷ 52 = %s a week (not rounded)"),
                        "contract_yearly_pay": (pay / 52, " ÷ 52 = %s a week (not rounded)")}[given[0]]
        return average, ["Not paid anything yet, so this uses the pay in their contract: %s%s" % (pounds(round_up(pay)), how % money(average) if "%s" in how else how)]
    if f.get("weekly_earnings"):
        return number(f["weekly_earnings"], "weekly-earnings"), []
    total = number(f["earnings"], "earnings")
    over = [k for k in ("over_weeks", "over_months", "over_days") if f.get(k)]
    if len(over) != 1:
        raise NeedFacts(["How many weeks or months of pay is that total for? (one of weeks, months or days)"])
    length = number(f[over[0]], over[0].replace("_", "-"))
    if not length:
        raise Refuse("The earnings must cover more than nothing.")
    if over[0] == "over_days" and length.denominator != 1:
        raise Refuse("Count whole calendar days. Got: %s" % f["over_days"])
    if over[0] == "over_days" and length >= (62 if str(f.get("new_employee")).strip().lower() == "yes" else 56):  # a first monthly payday can be nearly 2 months in
        raise Refuse("For 8 weeks or more, give the weeks if they're paid weekly, every 2 weeks or every 4 weeks, or the months if they're paid monthly. "
                     "Days give a slightly different figure. For any other pay pattern, follow the official page: %s" % EARNINGS_PAGE)
    if over[0] == "over_weeks" and length.denominator != 1:
        raise Refuse("Use whole weeks. For someone new who's had part of a week, count the calendar days and use --over-days.")
    most = MOST.get(over[0])
    if most and length > most[0] and length.denominator == 1:
        # GOV.UK: it starts the day after the last payday that's at least 8 weeks before the end one. Older, lower pay would bring the average down.
        raise NeedFacts(["That total covers too long, and pay from before the right weeks changes the answer. What were they paid in just the last %s, up to and including the last "
                         "payday before they went sick? (then use --%s %d. If their paydays don't fit that, follow the official page: %s)" % (
                             most[1], over[0].replace("_", "-"), most[0], EARNINGS_PAGE)])
    if over[0] == "over_months" and length >= 2 and f.get("new_employee") and yes_or_no(f["new_employee"], "new-employee"):
        raise NeedFacts(["Does that pay cover %s whole months? If so, leave out --new-employee. If they started part-way through one of them, how many calendar days does it "
                         "cover, counting the first and last? (then use --over-days: for someone new it goes by days, not months)" % show(length)])
    if over[0] == "over_months" and length < 2:
        # GOV.UK: someone new without 8 weeks' pay is worked out by weeks if it's an exact number, and if not by days. Never by months.
        raise NeedFacts(["How many calendar days does that pay cover, counting the first and last? (then use --over-days: for someone new it goes by days, not months)"])
    if not f.get("normal_paydays"):
        raise NeedFacts([ASK["normal_paydays"]])
    if not yes_or_no(f["normal_paydays"], "normal-paydays"):
        if over[0] != "over_weeks":
            raise Refuse("When a payment was early or late, or how often they're paid changed, the earnings are worked out differently. This script only does that "
                         "for someone paid weekly. Follow the official page: %s" % EARNINGS_PAGE)
        if not f.get("wages_weeks"):
            raise NeedFacts(["If they changed between weekly and monthly pay, this can't work it out: use %s. If a payment was early or late: how many weeks' wages "
                             "do the payments in that total add up to? (then use --wages-weeks)" % EARNINGS_PAGE])
        paid_for = number(f["wages_weeks"], "wages-weeks")
        if not 0 < paid_for <= 26 or paid_for.denominator != 1:
            raise Refuse("wages-weeks must be a whole number of weeks, from 1 to 26. Got: %s" % f["wages_weeks"])
        average = total / paid_for
        return average, ["Average weekly earnings: %s ÷ %s wages actually paid = %s (not rounded). A payment was early or late, so it's shared over the wages paid, not the %s weeks" % (
            pounds(round_up(total)), "1 week's" if paid_for == 1 else "%d weeks'" % paid_for, money(average), f["over_weeks"])]
    if f.get("wages_weeks"):
        raise Refuse("--wages-weeks is only for when a payment was early or late. If one was, use --normal-paydays no.")
    if over[0] == "over_months":
        if length.denominator != 1:
            raise Refuse("Use whole months. For anything else, count the days and use --over-days.")
        average, how = total / length * 12 / 52, "%s ÷ %s × 12 ÷ 52" % (pounds(round_up(total)), count(int(length), "month"))
    elif over[0] == "over_days":
        average, how = total / length * 7, "%s ÷ %s × 7" % (pounds(round_up(total)), f["over_days"] + " days")
    else:
        average, how = total / length, "%s ÷ %s weeks" % (pounds(round_up(total)), f["over_weeks"])
    return average, ["Average weekly earnings: %s = %s (not rounded)" % (how, money(average))]


def spells(f):
    """Every spell of sickness given, oldest first, as (first day, last day)."""
    out = [(day(f["first_day"], "first-day"), day(f["last_day"], "last-day"))]
    given = [text.strip() for text in f.get("earlier") or []]
    if len(given) > 1 and any(text.lower() == "none" for text in given):
        raise Refuse("--earlier can't be both none and a spell of sickness. Which is right?")
    for text in given:
        if text.lower() == "none":
            continue
        ends = re.split(r"\s*(?::|\bto\b)\s*", text)
        if len(ends) != 2:
            raise Refuse("--earlier must be the first and last day of one spell, like 2026-05-04:2026-05-08. Got: %s" % text)
        out.append((day(ends[0], "earlier"), day(ends[1], "earlier")))
    main = out[0]
    for first, last in out:
        if last < first:
            raise Refuse("The last day (%s) is before the first day (%s)." % (nice(last), nice(first)))
    out.sort()
    for before, after in zip(out, out[1:]):
        if after[0] <= before[1]:
            raise Refuse("Two spells of sickness overlap: check the dates from %s to %s." % (nice(before[0]), nice(after[1])))
        if days_between(before[1], after[0]) == 2:
            raise Refuse("There's no day between two of these spells, so they're one spell: give it as %s to %s." % (nice(before[0]), nice(after[1])))
    if out[-1] != main:
        raise Refuse("An earlier spell must end before the first day of this one, %s." % nice(main[0]))
    return out


def near_28_weeks(f, today, rules):
    """What to send when sick pay is about to run out, and by when. The dates need one unbroken spell on today's rules."""
    book = Rulebook(today, rules, "sickness", CALCULATOR)
    form = book.get("ssp1", today)
    changed = [v for v in rules["sick-pay"] if v.get("rules_changed")][0]
    checks = ["It's for up to 28 weeks of sick pay in all. Earlier spells count towards it when they're 8 weeks or less apart.",
              "The form lets them apply for benefits, such as Employment and Support Allowance. You can send it sooner than this.",
              "If their contract gives company sick pay, that can go on for longer. The contract decides."]
    working, result, date_it = [], {}, None
    answer = "Send them form SSP1 on or before the start of their 23rd week of sick pay."
    earlier = [e for e in f.get("earlier") or [] if e.strip().lower() != "none"]
    if not f.get("first_day"):
        date_it = "What was the first full day they were off sick? Have they been off ever since, with no other sickness in the 8 weeks before? (then add --first-day, and --earlier none)"
    else:
        first = day(f["first_day"], "first-day")
        if first < day(changed["in_force_from"], "from"):
            checks.insert(0, "Their sickness began before the rules changed on 6 April 2026, so the first days may not have been paid and this can't give the dates. See %s" % changed["rules_changed"])
        elif first > today:
            raise Refuse("The first day off sick, %s, is in the future. Check the date." % nice(first))
        elif earlier:
            checks.insert(0, "Earlier linked spells use up some of the 28 weeks, so the dates come sooner than 22 weeks from %s. To see how many days are left, work out the sick pay up to today." % nice(first))
        elif not f.get("earlier"):
            date_it = "Were they off sick at all in the 8 weeks before %s? (then add --earlier none, or each spell)" % nice(first)
        else:
            book.get("sick-pay", first)
            send, last = first + timedelta(weeks=form["form_after_weeks"]), first + timedelta(weeks=changed["weeks"], days=-1)
            result = {"send_by": send, "last_day": last}
            working = ["22 weeks from %s: the 23rd week starts on %s" % (nice(first), nice(send)), "28 weeks from %s: the last day is %s" % (nice(first), nice(last))]
            checks.insert(0, "Those dates are for someone who's been off the whole time since %s." % nice(first))
            answer = ("Send them form SSP1 on or before %s, the start of their 23rd week of sick pay. " % nice(send) if send >= today else
                      "Send them form SSP1 now: it was due by %s, the start of their 23rd week of sick pay. " % nice(send))
            answer += "Statutory Sick Pay %s on %s." % ("runs out" if last >= today else "ran out", nice(last))
    if date_it:
        result["ask"] = date_it
        checks.insert(0, "TO GIVE THE DATES, ASK: " + date_it)
    return {"rules": form["says"], "answer": answer, "working": working, "check": checks, "result": result, "sources": book.sources()}


def work_out(facts, today=None, rules=None):
    f = {k: v for k, v in facts.items() if v is not None and v != "" and v != []}
    nation = f.get("nation")
    if nation and nation not in NATIONS:
        raise Refuse("The nation must be one of: " + ", ".join(NATIONS))
    if nation == "northern-ireland":
        raise Refuse("These sums are checked for England, Scotland and Wales only. For Northern Ireland, see "
                     "https://www.nidirect.gov.uk/articles/statutory-sick-pay")
    if f.get("near_28_weeks") and yes_or_no(f["near_28_weeks"], "near-28-weeks"):
        return near_28_weeks(f, today or date.today(), rules or load_rules("sick-pay"))
    if f.get("first_day") and f.get("last_day") and f.get("works"):
        works, (first_day, last_day) = weekdays(f["works"], "works"), spells(dict(f, earlier=None))[0]
        if not any((first_day + timedelta(days=i)).weekday() in works for i in range(min(days_between(first_day, last_day), 7))):
            book = Rulebook(today or date.today(), rules or load_rules("sick-pay"), "sickness", CALCULATOR)
            rule = book.get("sick-pay", first_day)
            return {"rules": "%s to %s: %s" % (nice(day(rule["in_force_from"], "from")), nice(day(rule["in_force_to"], "to")), rule["says"]),
                    "answer": "No Statutory Sick Pay is due: none of those days is one they normally work.",
                    "working": ["%s to %s: 0 working days" % (nice(first_day), nice(last_day))] if first_day != last_day else ["%s isn't a day they normally work" % nice(first_day)],
                    "check": ["It's only paid for days they normally work, so their pay and any earlier sickness don't change this.",
                              "If they were still off on a day they do normally work, give the dates for the whole time: pay is due for that day.",
                              "If they'd agreed to work that day, such as a swapped shift, count it as a working day."],
                    "result": {"total": Fraction(0), "days_paid": 0, "days_off": 0}, "sources": book.sources()}
    missing = [ASK[k] for k in ("nation", "first_day", "last_day", "works") if not f.get(k)]
    if not any(f.get(k) for k in PAY_FACTS):
        missing.append(ASK["earnings"])
    elif missing and f.get("earnings") and not f.get("normal_paydays"):
        missing.append(ASK["normal_paydays"])
    starting = any(f.get(k) for k in PAY_FACTS if k.startswith("contract")) or f.get("weekly_earnings") and str(f.get("new_employee")).strip().lower() == "yes"
    if starting and not f.get("worked"):
        missing.append(ASK["worked"])  # someone with a total has already been paid for work
    if not f.get("earlier"):
        missing.append(ASK["earlier"] + " (then use --earlier, or --earlier none)")
    if missing:
        raise NeedFacts(missing)

    works = weekdays(f["works"], "works")
    new = bool(f.get("new_employee")) and yes_or_no(f["new_employee"], "new-employee")
    if short_period(f) and not new:
        raise NeedFacts(([] if f.get("normal_paydays") else [ASK["normal_paydays"]]) + ["That's less than 8 weeks' pay. Have they only just started, so there's no 8 weeks of pay yet? If so, use --new-employee yes, and the weeks or calendar days it covers. If not, "
                         "send the total before deductions for the 8 weeks (2 months if they're paid monthly) up to the last payday before they went sick."])
    average, working = average_earnings(f)
    if not average:
        raise Refuse("Average earnings of nothing can mean two things. If they hadn't had their first payday yet, use the pay in their contract. "
                     "If they'd had paydays but earned nothing in those 8 weeks, 80% of nothing is nothing, so there's no Statutory Sick Pay to work out. "
                     "Check with HMRC, and give them form SSP1 within 7 days if they don't qualify: https://www.gov.uk/employers-sick-pay/eligibility-and-form-ssp1"
                     ". How earnings are worked out: https://www.gov.uk/guidance/statutory-sick-pay-manually-calculate-your-employees-payments")
    offs = spells(f)
    first_day, last_day = offs[-1]

    book = Rulebook(today or date.today(), rules or load_rules("sick-pay"), "sickness", CALCULATOR)
    rule, checks = book.get("sick-pay", first_day), []
    book.get("sick-pay", last_day)

    # Which earlier spells link to this one: working back, each no more than 56 days before the next.
    linked = [offs[-1]]
    for spell in reversed(offs[:-1]):
        gap = days_between(spell[1], linked[0][0]) - 2
        if gap > rule["link_days"]:
            working.append("%s to %s is %d days before the next spell. That's more than 8 weeks, so it isn't linked" % (
                nice(spell[0]), nice(spell[1]), gap))
            break
        # A spell that was over before the rules changed had to be long enough under the rules then.
        shortest = [v for v in book.rules["sick-pay"] if v["in_force_from"] <= spell[1].isoformat()][-1:] or [rule]
        if days_between(*spell) < shortest[0]["shortest_spell"]:
            working.append("%s to %s is under %d days in a row, so it doesn't count" % (nice(spell[0]), nice(spell[1]), shortest[0]["shortest_spell"]))
            continue
        linked.insert(0, spell)
    changed = rule.get("rules_changed")
    began_under = [v for v in book.rules["sick-pay"] if v["in_force_from"] <= linked[0][0].isoformat()]
    if not began_under:
        book.get("sick-pay", linked[0][0])
    if began_under[-1] is not rule or book.get("sick-pay", last_day) is not rule:
        changed = changed or book.get("sick-pay", last_day).get("rules_changed")
        if changed:
            raise Refuse("This sickness, or an earlier spell linked to it, started before the rules changed on %s and this script can't split it. "
                         "Follow the official page for exactly that: %s" % (nice(day("2026-04-06", "change")), changed))
    if add_months(linked[0][0], 36) < last_day:
        raise Refuse("These linked spells run for more than 3 years, and Statutory Sick Pay stops then. See "
                     "https://www.gov.uk/employers-sick-pay/eligibility-and-form-ssp1")
    if len(linked) > 1:
        working.append("Linked with %s: 8 weeks or less apart, so they count as one" % ", ".join(
            "%s to %s" % (nice(a), nice(b)) for a, b in linked[:-1]))

    # Is anything due at all?
    none = None
    length = days_between(first_day, last_day)
    if f.get("worked") and not yes_or_no(f["worked"], "worked"):
        none = "They have to have done some work for this employer first, and they haven't."
        checks.append("Give them form SSP1 within 7 days of their first day off sick: https://www.gov.uk/employers-sick-pay/eligibility-and-form-ssp1")
    elif length < rule["shortest_spell"]:
        none = "On the rules then, sickness had to last %d days in a row or more, and this is %s." % (rule["shortest_spell"], count(length, "day"))
    elif rule["lowest_earnings"] and average < Fraction(rule["lowest_earnings"]):
        none = "On the rules then, they had to earn %s a week or more on average, and this is %s." % (
            pounds(Fraction(rule["lowest_earnings"])), money(average))
        checks.append("Give them form SSP1 within 7 days of their first day off sick: https://www.gov.uk/employers-sick-pay/eligibility-and-form-ssp1")

    flat = Fraction(rule["weekly"])
    weekly = flat
    if rule["percent"]:
        share = average * Fraction(rule["percent"]) / 100
        weekly = min(flat, share)
        working.append("%s%% of %s = %s. The flat rate is %s. The lower is %s a week" % (
            rule["percent"], money(average), money(share), pounds(flat), money(weekly)))
    else:
        working.append("The rate was %s a week for everyone earning %s or more on average" % (pounds(flat), pounds(Fraction(rule["lowest_earnings"]))))
    daily = weekly / len(works)
    if len(works) > 1:
        working.append("A day: %s ÷ %d working days a week = %s (not rounded)" % (money(weekly), len(works), money(daily)))

    # Walk every working day off, oldest spell first, using up any waiting days and the 28 weeks.
    waiting, limit = rule["waiting_days"], rule["weeks"] * len(works)
    used = waited = off = unpaid = 0
    weeks = {}
    for spell in linked:
        this_one = spell == offs[-1]
        for i in range(days_between(*spell)):
            d = spell[0] + timedelta(days=i)
            if d.weekday() not in works:
                continue
            saturday = d + timedelta(days=(5 - d.weekday()) % 7)
            off += this_one
            if waiting:
                waiting -= 1
                waited += this_one
            elif used >= limit:
                unpaid += this_one
            else:
                used += 1
                if this_one:
                    weeks[saturday] = weeks.get(saturday, 0) + 1
    working.append("Working days off sick from %s to %s: %d" % (nice(first_day), nice(last_day), off))
    if waited:
        working.append("Less %s: the first 3 working days weren't paid on the rules then" % count(waited, "waiting day"))
    earlier_paid = used - sum(weeks.values())
    if earlier_paid:
        working.append("%s of the 28 weeks used in earlier linked spells" % count(earlier_paid, "day"))
    if unpaid and not none:
        working.append("28 weeks is %d working days for them. That's used up, so %s not paid" % (
            limit, "1 day is" if unpaid == 1 else "%d days are" % unpaid))
        checks.append("They've reached the 28-week limit. Give them form SSP1: https://www.gov.uk/employers-sick-pay/eligibility-and-form-ssp1")
    amounts = [(saturday, n, round_up(daily * n)) for saturday, n in sorted(weeks.items())]
    total = Fraction(0) if none else sum((a for _, _, a in amounts), Fraction(0))
    paid_days = 0 if none else sum(weeks.values())
    if none:
        answer, amounts = "No Statutory Sick Pay is due. " + none, []
    elif not paid_days:
        answer = "No Statutory Sick Pay is due: %s." % ("none of those days is one they normally work" if not off else
                                                        "the first 3 working days weren't paid on the rules then" if waited else "their 28 weeks are used up")
    else:
        working.append("Each week, Sunday to Saturday, is rounded up to a penny")
        answer = "%s for %s, %s to %s." % (pounds(total), count(paid_days, "working day"), nice(first_day), nice(last_day))

    if len(linked) > 1:
        checks.append("Because the spells are linked, use the average earnings from before the first one, %s." % nice(linked[0][0]))
    elif len(offs) > 1:
        checks.append("No earlier spell is linked to this one, so use the average earnings from before this one, %s." % nice(first_day))
    checks += [
        "This is the least the law allows. If their contract gives company sick pay, they get whatever it says when it's more.",
        "It isn't due if they're getting maternity pay or allowance, are off with a pregnancy-related illness in the last 4 weeks, were on strike "
        "or in custody on the first day, or got Employment and Support Allowance in the 12 weeks before. Ask before you refuse it.",
        "You don't have to pay for days they were late telling you, unless there was a good reason. The limit is yours, or 7 days if you haven't set one.",
    ]
    if length > 7:
        checks.append("You can ask for a fit note after 7 days in a row, counting days they don't work. You can't hold back sick pay because it's late.")
    if not none and not unpaid and used == limit:
        checks.append("Their 28 weeks are now used up, so nothing more is due if they're still off, or off again within 8 weeks. If they're still off, "
                      "form SSP1 was due by the start of the 23rd week. If you haven't sent it, send it now: https://www.gov.uk/employers-sick-pay/eligibility-and-form-ssp1")
    elif not none and not unpaid and used >= 22 * len(works):
        checks.append("They have %s left of the 28 weeks. If they may still be off when that runs out, form SSP1 is due by the start of the 23rd week: "
                      "https://www.gov.uk/employers-sick-pay/eligibility-and-form-ssp1" % count(limit - used, "paid day"))
    if f.get("earnings"):
        checks.append("Count what they were really paid in those weeks: everything National Insurance is due on, or would be if they earned enough, so not expenses you paid back. If a payroll mistake made that wrong, there's a rule for it: %s" % EARNINGS_PAGE)
    if any(f.get(k) for k in PAY_FACTS if k.startswith("contract")):
        checks.append("The pay in the contract is only for someone who hadn't had their first payday when they went sick. If they had, use what they were paid.")
    if f.get("weekly_earnings"):
        checks.append("The average was used as given. It should be all the pay that National Insurance is due on, or would be if they earned enough (so not expenses), in the 8 weeks (2 months if they're paid monthly) up to the last payday before they went sick, shared over the weeks "
                      "of wages that pay was for: %s" % EARNINGS_PAGE)
    checks.append("It's paid like wages, with tax and National Insurance taken off. An employer can't claim it back.")
    return {"rules": "%s to %s: %s" % (nice(day(rule["in_force_from"], "from")), nice(day(rule["in_force_to"], "to")), rule["says"]),
            "answer": answer, "working": working, "check": checks,
            "sections": [{"title": "WEEK BY WEEK", "lines": ["week ending Saturday %s: %s, %s" % (nice(s), count(n, "day"), pounds(a))
                                                             for s, n, a in amounts]}] if amounts else [],
            "result": {"total": total, "days_paid": paid_days, "days_off": off, "weekly_rate": weekly}, "sources": book.sources()}


def parser():
    p = new_parser(__doc__)
    p.add_argument("--nation", help="england, scotland or wales")
    p.add_argument("--first-day", help="first full day off sick, year-month-day")
    p.add_argument("--last-day", help="last day off sick, year-month-day")
    p.add_argument("--works", help="the days of the week they normally work, like mon,tue,fri")
    p.add_argument("--weekly-earnings", help="average weekly earnings before deductions, if already known")
    p.add_argument("--earnings", help="total earnings before deductions, in the weeks or months up to the last payday before they went sick")
    p.add_argument("--over-weeks", help="how many weeks' pay the total covers: 8, or fewer for someone new")
    p.add_argument("--over-months", help="how many months' pay the total covers: 2")
    p.add_argument("--over-days", help="how many calendar days the total covers, for someone new with less than 8 weeks' pay")
    p.add_argument("--normal-paydays", help="yes, if every payment in the total was on its normal payday and they were paid the same way throughout. If not, no")
    p.add_argument("--wages-weeks", help="with --normal-paydays no: how many weeks' wages the total was for")
    p.add_argument("--new-employee", help="yes, if they've been paid for less than 8 weeks because they're new")
    p.add_argument("--worked", help="for someone new: have they done any work for this employer yet? yes or no")
    p.add_argument("--contract-weekly-pay", help="only if they hadn't been paid anything yet: the weekly pay in their contract, before deductions")
    p.add_argument("--contract-monthly-pay", help="only if they hadn't been paid anything yet: the monthly pay in their contract, before deductions")
    p.add_argument("--contract-yearly-pay", help="only if they hadn't been paid anything yet: the yearly pay in their contract, before deductions")
    p.add_argument("--near-28-weeks", help="yes, to ask what to do when their 28 weeks of sick pay are running out. Needs no pay or working days")
    p.add_argument("--earlier", action="append", help="an earlier spell in the 8 weeks before, first:last. Can be used again. Or: none")
    return p


def main(argv=None):
    return run(parser(), work_out, HEADS, argv)


if __name__ == "__main__":
    sys.exit(main())
