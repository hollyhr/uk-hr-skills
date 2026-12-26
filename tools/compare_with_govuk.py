#!/usr/bin/env python3
"""Ask GOV.UK's own holiday and sick pay calculators the same made-up questions and compare the answers.

Run by hand before a release: python3 tools/compare_with_govuk.py > checks/results/govuk-calculator.md
Needs the internet. It opens about 80 public pages, a few at a time, with made-up patterns and dates only.

GOV.UK's calculator rounds up to one decimal place and ours rounds up to two, so an answer matches when
ours, rounded up to one place, is the same.
"""
import html
import os
import re
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "sums"))
import holiday  # noqa: E402
import sick_pay  # noqa: E402

START, REGULAR = "https://www.gov.uk/calculate-your-holiday-entitlement/y/", {
    "contract": "regular", "why": "made-up fixed pattern", "nation": "england", "started": "before"}


def cases():
    for days in ("1", "2.5", "3", "4.5", "5", "6"):
        yield "regular/days-worked-per-week/full-year/%s" % float(days), dict(REGULAR, days_per_week=days), "amount"
    for hours, days in (("20", "3"), ("37.5", "4"), ("22.5", "5"), ("48", "6")):
        yield ("regular/hours-worked-per-week/full-year/%s/%s" % (float(hours), float(days)),
               dict(REGULAR, days_per_week=days, hours_per_week=hours), "hours")
    for shifts, every in (("4", "8"), ("4", "9"), ("7", "14")):
        yield ("regular/shift-worker/full-year/8.0/%s/%s" % (shifts, float(every)),
               dict(REGULAR, shifts=shifts, every=every), "amount")
    for year, start, days in (("2026-01-01", "2026-01-13", "5"), ("2026-04-01", "2026-09-14", "3"), ("2026-04-01", "2026-04-30", "4"),
                              ("2026-04-06", "2026-04-30", "5"), ("2026-09-01", "2027-02-28", "2"), ("2026-01-01", "2026-12-31", "5"),
                              # starts at the end of a month, in leave years that end in a shorter one
                              ("2026-03-01", "2026-08-31", "5"), ("2026-03-01", "2026-08-30", "5"), ("2026-03-01", "2026-08-29", "5"), ("2026-03-01", "2026-08-28", "5"),
                              ("2026-03-01", "2026-03-31", "5"), ("2026-03-01", "2027-01-31", "5"), ("2027-03-01", "2027-08-30", "5"), ("2027-03-01", "2027-08-29", "5"),
                              ("2026-04-01", "2026-08-31", "3"), ("2025-07-01", "2026-05-31", "5"), ("2026-03-31", "2026-08-31", "5")):
        yield ("regular/days-worked-per-week/starting/%s/%s/%s" % (start, year, float(days)),
               dict(REGULAR, leave_year_start=year, started=start, days_per_week=days), "amount")
    for year, end, days in (("2026-01-01", "2026-06-30", "5"), ("2026-04-01", "2026-07-25", "4"), ("2027-04-01", "2027-10-31", "3"),
                            ("2026-04-01", "2026-04-02", "5"), ("2026-01-01", "2026-12-31", "2.5"), ("2026-07-01", "2026-11-16", "6")):
        yield ("regular/days-worked-per-week/leaving/%s/%s/%s" % (end, year, float(days)),
               dict(REGULAR, leave_year_start=year, leaving_date=end, days_per_week=days, taken_days="0"), "amount")
    for start, end, days in (("2026-06-03", "2026-08-09", "5"), ("2026-07-15", "2027-01-17", "4.5"), ("2026-10-03", "2026-10-04", "1")):
        yield ("regular/days-worked-per-week/starting-and-leaving/%s/%s/%s" % (start, end, float(days)),
               dict(REGULAR, leave_year_start=start, started=start, leaving_date=end, days_per_week=days, taken_days="0"), "amount")
    for year, end, hours, days in (("2026-04-01", "2026-07-25", "45", "4"), ("2026-01-01", "2026-09-30", "20", "3")):
        yield ("regular/hours-worked-per-week/leaving/%s/%s/%s/%s" % (end, year, float(hours), float(days)),
               dict(REGULAR, leave_year_start=year, leaving_date=end, hours_per_week=hours, days_per_week=days, taken_hours="0"), "amount")
    for hours in ("4", "4.2", "12.42", "12.43", "30", "68", "151.5"):
        yield ("irregular-hours-and-part-year/2026-04-01/%s" % float(hours),
               {"contract": "irregular", "why": "made-up changing hours", "nation": "england", "leave_year_start": "2026-04-01",
                "hours_worked": hours}, "amount")


def ask(case):
    path, facts, key = case
    ours = holiday.work_out(facts)["result"][key]
    request = urllib.request.Request(START + path, headers={"User-Agent": "Mozilla/5.0 (holiday sums comparison)"})
    page = urllib.request.urlopen(request, timeout=30).read().decode("utf-8")
    text = html.unescape(re.sub(r"<[^>]+>", " ", page))
    found = re.search(r"entitlement (?:for this pay period )?is\s+([\d.]+)\s+(days?|hours?|shifts?)", text)
    if not found:
        return path, holiday.show(ours), "no answer found", False
    theirs = found.group(1)
    return path, holiday.show(ours), theirs, float(holiday.round_up(ours, 1)) == float(theirs)


SICK = "https://www.gov.uk/calculate-statutory-sick-pay/y/none/yes/no/"
OLD, NEW = ("2026-02-27", "2026-01-02"), ("2026-05-29", "2026-04-03")  # the last payday, and the one 8 weeks before


def sick_cases():
    """First day, last day, paydays, earnings over the 8 weeks, days worked (0 is Sunday)."""
    for first, last, days in (("2026-06-01", "2026-06-01", "1,3"), ("2026-06-01", "2026-06-04", "1,2,3,4,5,6"), ("2026-06-03", "2026-06-17", "1,2,3,4,5"),
                              ("2026-06-06", "2026-06-15", "0,1,2,3,4,5,6"), ("2026-06-01", "2027-01-15", "1,2,3,4,5")):
        for total in ("1000", "1111.11", "1232.5", "1480"):
            yield first, last, NEW, total, days
    for first, last, days in (("2026-03-02", "2026-03-05", "1,2,3,4,5"), ("2026-03-02", "2026-03-13", "1,2,3,4,5"), ("2026-03-06", "2026-03-17", "1,2,3,4,5,6"),
                              ("2026-03-07", "2026-04-05", "2,4")):
        for total in ("999", "1000", "1480"):
            yield first, last, OLD, total, days


def ask_sick(case):
    first, last, paydays, total, days = case
    path = "%s/%s/no/eight_weeks_more/weekly/%s/%s/%s/%s" % (first, last, paydays[0], paydays[1], float(total), days)
    names = ("sun",) + sick_pay.DAYS[:6]
    ours = sick_pay.pounds(sick_pay.work_out({
        "nation": "england", "first_day": first, "last_day": last, "works": ",".join(names[int(d)] for d in days.split(",")),
        "earnings": total, "over_weeks": "8", "normal_paydays": "yes", "earlier": ["none"]})["result"]["total"])
    request = urllib.request.Request(SICK + path, headers={"User-Agent": "Mozilla/5.0 (sick pay sums comparison)"})
    text = html.unescape(re.sub(r"<[^>]+>", " ", urllib.request.urlopen(request, timeout=30).read().decode("utf-8")))
    found = re.search(r"Total\s+SSP\s*:\s*£([\d.,]+)", text)
    none = re.search(r"isn.t entitled to Statutory Sick Pay", text)
    theirs = sick_pay.pounds(sick_pay.Fraction(found.group(1).replace(",", ""))) if found else "£0.00" if none else "no answer found"
    return path, ours, theirs, ours == theirs


def main():
    with ThreadPoolExecutor(4) as pool:
        rows = list(pool.map(ask, cases()))
        sick = list(pool.map(ask_sick, sick_cases()))
    wrong = [r for r in rows if not r[3]]
    print("# Our holiday sums against GOV.UK's calculator\n")
    print("Run on %s. **%d of %d the same.** All patterns and dates are made up.\n" % (
        holiday.nice(date.today()), len(rows) - len(wrong), len(rows)))
    print("GOV.UK's calculator rounds up to one decimal place and ours to two, so a match means ours, rounded up to one place, is the same.\n")
    print("| Question (the end of the calculator's address) | Ours | GOV.UK | Same |\n| --- | --- | --- | --- |")
    for path, ours, theirs, same in rows:
        print("| `%s` | %s | %s | %s |" % (path, ours, theirs, "yes" if same else "**no**"))
    print("\nCalculator: <https://www.gov.uk/calculate-your-holiday-entitlement>")
    off = [r for r in sick if not r[3]]
    print("\n# Our sick pay sums against GOV.UK's calculator\n")
    print("Run on %s. **%d of %d the same**, to the penny. The dates are on both sides of 6 April 2026, when the rules changed.\n" % (
        holiday.nice(date.today()), len(sick) - len(off), len(sick)))
    print("| Question (the end of the calculator's address) | Ours | GOV.UK | Same |\n| --- | --- | --- | --- |")
    for path, ours, theirs, same in sick:
        print("| `%s` | %s | %s | %s |" % (path, ours, theirs, "yes" if same else "**no**"))
    print("\nCalculator: <https://www.gov.uk/calculate-statutory-sick-pay>")
    return 1 if wrong or off else 0


if __name__ == "__main__":
    sys.exit(main())
