#!/usr/bin/env python3
"""Put every worked example GOV.UK and Acas give through our own sums, and list what we make of each one.

  python3 tools/worked_examples.py > checks/results/worked-examples.md

The facts and answers of GOV.UK's examples are in sums/govuk-examples/. Acas's are below, in our own words.
"""
import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "sums"))
import bank_holidays  # noqa: E402
import holiday  # noqa: E402
import sick_pay  # noqa: E402
from common import NeedFacts, Refuse, pounds, show  # noqa: E402

READ = date(2026, 12, 26)
SAME = {"contract": "regular", "why": "same days every week", "nation": "england"}
ACAS, SICK = "https://www.acas.org.uk/", "https://www.gov.uk/guidance/statutory-sick-pay-manually-calculate-your-employees-payments"
IRREGULAR = {"contract": "irregular", "why": "hours change every week", "nation": "england", "leave_year_start": "2026-04-01"}
CAFE = {"nation": "england", "leave_year_start": "2027-01-01", "included_in": "28", "has_off": "all", "same_length": "yes"}
NOT_OURS = "Not a sum we do"


def holiday_sum(facts, key="amount", unit="days"):
    return lambda: "%s %s" % (show(holiday.work_out(facts, today=READ)["result"][key]), unit)


def acas():
    """(page, the example, what the page says, our sum or the reason we don't do it)"""
    book, part = ACAS + "checking-holiday-entitlement", ACAS + "irregular-hours-and-part-year-workers"
    left = lambda works: bank_holidays.work_out(dict(CAFE, works=works), today=READ)["result"]  # noqa: E731
    yield book, "5 days a week", "28 days", holiday_sum(dict(SAME, started="before", days_per_week="5"))
    yield book, "3 days a week", "16.8 days", holiday_sum(dict(SAME, started="before", days_per_week="3"))
    yield book, "2 days a week", "11.2 days", holiday_sum(dict(SAME, started="before", days_per_week="2"))
    yield (book, "Jo starts on 1 January, 5 days a week, and leaves after 26 weeks", "14 days",
           holiday_sum(dict(SAME, leave_year_start="2027-01-01", started="2027-01-01", leaving_date="2027-07-01", days_per_week="5", taken_days="0")))
    yield part, "Jamie has irregular hours and works 70 in June", "8 hours", holiday_sum(dict(IRREGULAR, hours_worked="70"), unit="hours")
    yield (book + "/bank-holidays-and-christmas", "Ali and Jo both work 3 days a week, and only Ali works Mondays", "the same holiday, and Ali uses more of it on bank holidays",
           lambda: "%s days each. In 2027 Ali uses %s on bank holidays, and Jo %s" % tuple(show(n) for n in (
               left("mon,tue,wed")["holiday_in_all"], left("mon,tue,wed")["on_their_days"], left("tue,wed,thu")["on_their_days"])))
    yield (book + "/calculating-holiday-pay", "Pat goes from 40 hours a week to 20, 3 months into the leave year", "work out each part of the year on its own hours",
           holiday_sum(dict(SAME, why="40 hours a week, then 20 from July", started="before", leave_year_start="2027-01-01", days_per_week="5", hours_per_week="20")))
    for page, what in ((book + "/asking-for-and-taking-holiday", "3 examples of how much notice to give"), (book + "/calculating-holiday-pay", "a week's holiday pay in pounds"),
                       (part + "/calculating-holiday-pay", "2 examples of a week's holiday pay in pounds"), (part + "/rolled-up-holiday-pay", "3 examples of holiday pay in pounds"),
                       (ACAS + "part-time-workers", "half of a full-time salary")):
        yield page, what, "", NOT_OURS


def govuk_holiday():
    data = json.loads((ROOT / "sums/govuk-examples/holiday.json").read_text(encoding="utf-8"))
    for e in data["examples"]:
        page, gives = data["pages"][e["page"]], dict(e["gives"]) if e.get("gives") else {}
        if e["facts"] is None:
            yield page, e["who"], "", "Not done: " + e["skipped"]
            continue
        facts = dict(SAME, started="before", **{k: v for k, v in e["facts"].items() if k != "started"})
        facts.update({"started": e["facts"].get("started", "before")} if not e.get("contract") else {"contract": e["contract"], "why": "hours change every week"})
        if e.get("contract"):
            facts.pop("started")
        key = next(k for k in ("hours", "amount", "percent") if k in gives)
        in_hours = key == "hours" or e.get("contract") or facts.get("taken_hours") is not None
        unit = "percent of hours worked" if key == "percent" else "hours" if in_hours else "shifts" if facts.get("shifts") else "days"
        yield page, e["who"], "%s %s" % (show(gives[key]), unit), holiday_sum(facts, key, unit)
    reforms = data["pages"]["reforms"]
    for who in ("Section 3.3, Harriet on maternity leave", "Section 3.3, Sharon, 3 examples of family leave and sickness"):
        yield reforms, who, "", "Not done: weeks of sick or family leave on irregular hours need a different sum. The answer says so and gives this page"
    yield reforms, "Section 6, holiday pay in pounds", "", NOT_OURS


def govuk_sick():
    def total(**facts):
        return lambda: pounds(sick_pay.work_out(dict({"nation": "england", "earlier": ["none"]}, **facts), today=READ)["result"]["total"])
    for e in json.loads((ROOT / "sums/govuk-examples/sick-pay.json").read_text(encoding="utf-8"))["examples"]:
        last = date(2026, 6, e["sick"]).isoformat()
        yield (e["source"], "Earns £%s a week, works %d days, sick for %d" % (e["earnings"], e["works"], e["sick"]), "£" + e["pay"],
               total(first_day="2026-06-01", last_day=last, works=",".join(sick_pay.DAYS[:e["works"]]), weekly_earnings=e["earnings"]))
    yield SICK, "How to share out 8 weeks, 2 months, 5 weeks for someone new, 17 days for someone new, and 6 weeks' wages in 8 weeks", "no figures given", "The same method. Our tests cover each one"


def rows():
    for name, group in (("Holiday, GOV.UK", govuk_holiday()), ("Holiday and bank holidays, Acas", acas()), ("Sick pay, GOV.UK", govuk_sick())):
        yield name, None
        for page, what, theirs, ours in group:
            if callable(ours):
                try:
                    ours = ours()
                except NeedFacts as need:
                    ours = "Asks first: " + need.questions[0]
                except Refuse as no:
                    ours = "Refused: " + str(no).split(". ")[0] + "."
            yield page, (what, theirs, ours)


def main():
    print("# GOV.UK's and Acas's worked examples, in our sums\n")
    print("Read on %s. Where GOV.UK rounds to one decimal place, we round up to two, so ours can differ by less than 0.1. Two others differ, and here's why:\n" % holiday.nice(READ))
    print("- **6 days a week, sick for 4:** that page rounds the daily rate first and gets £82.16. GOV.UK's own table and calculator say £82.17, and so do we.")
    print("- **Jo at Acas:** 26 weeks is 182 days of 365, which is a little under half a year. Acas calls it 14 days.\n")
    for page, row in rows():
        if row is None:
            print("\n## %s\n\n| Example | The page says | Ours | Page |\n| --- | --- | --- | --- |" % page)
        else:
            print("| %s | %s | %s | [page](%s) |" % (*(cell.replace("|", "/") for cell in row), page))
    return 0


if __name__ == "__main__":
    sys.exit(main())
