"""The same facts, written the ways people really write them, must give the same figure or a refusal. Never another figure.

The other tests mostly check that we read the law right. These check that we read the person right.
Made-up facts, picked at random from a fixed start so a failure can be repeated. Run from the sums folder: python3 -m unittest discover tests
"""
import io
import os
import random
import sys
import tempfile
import unittest
from datetime import date, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
import bank_holidays  # noqa: E402
import first_employee  # noqa: E402
import holiday  # noqa: E402
import policy_check  # noqa: E402
import sick_pay  # noqa: E402
from common import DAYS, NAMES, NeedFacts, Refuse, run, weekdays  # noqa: E402

TODAY, TRIES = date(2026, 12, 26), 150
DAY_WAYS = (
    lambda ds: ",".join(DAYS[d] for d in ds), lambda ds: ", ".join(NAMES[d] for d in ds), lambda ds: " ".join(DAYS[d].title() for d in ds),
    lambda ds: " and ".join(NAMES[d] + "s" for d in ds), lambda ds: ",".join(DAYS[d] for d in reversed(ds)),
    lambda ds: "%s-%s" % (DAYS[ds[0]], DAYS[ds[-1]]) if 1 < len(ds) == ds[-1] - ds[0] + 1 else "/".join(DAYS[d] for d in ds),
    lambda ds: "%s to %s" % (NAMES[ds[0]], NAMES[ds[-1]]) if 1 < len(ds) == ds[-1] - ds[0] + 1 else "; ".join(NAMES[d] for d in ds),
)
HALF_READ = ("monday... friday", "& wed, thu", ", tue, wed", "mon/tue to thu/fri", "mon-fri except wed", "mon to", "weekdays", "mon,tue,wednesdayish", "monthly", "mon-wed-fri", "3 days", "mon,mon", "mon-mon", "Monday to Monday", "m,t,w", "sunrise", "every day", "mon tue or wed", "-", "", "mon and", "and tue", "mon,tue,", "mon-", "to fri")


def figure(work, facts, key):
    """The figure, or None when it refuses or asks."""
    try:
        return work({k: v for k, v in facts.items() if v is not None}, today=TODAY)["result"][key]
    except (Refuse, NeedFacts):
        return None


class SameFacts(unittest.TestCase):
    def setUp(self):
        self.pick = random.Random(231)

    def same(self, work, key, ways, must_answer=True):
        got = [figure(work, w, key) for w in ways]
        answers = {g for g in got if g is not None}
        self.assertLessEqual(len(answers), 1, list(zip(ways, got)))
        if must_answer:
            self.assertNotIn(None, got, list(zip(ways, got)))
        return got

    def days(self):
        return sorted(self.pick.sample(range(7), self.pick.randrange(1, 6)))

    def test_days_of_the_week(self):
        for _ in range(TRIES):
            ds = self.days()
            for way in DAY_WAYS:
                self.assertEqual(weekdays(way(ds), "works"), ds, way(ds))
        for text in HALF_READ:
            with self.subTest(text), self.assertRaises(Refuse):
                weekdays(text, "works")

    def test_sick_pay(self):
        for _ in range(TRIES):
            first, ds, weeks = date(2026, 6, 1) + timedelta(days=self.pick.randrange(90)), self.days(), self.pick.randrange(1, 8)
            base = {"nation": "england", "first_day": first.isoformat(), "last_day": (first + timedelta(days=self.pick.randrange(1, 40))).isoformat(), "earlier": ["none"]}
            total = str(self.pick.randrange(60, 250) * weeks)
            self.same(sick_pay.work_out, "total", [dict(base, works=way(ds), weekly_earnings="140") for way in DAY_WAYS])
            new = dict(base, works=DAY_WAYS[0](ds), earnings=total, new_employee="yes", normal_paydays="yes")
            got = self.same(sick_pay.work_out, "total", [dict(new, over_weeks=str(weeks)), dict(new, over_days=str(weeks * 7)), dict(new, over_days=str(weeks * 7), new_employee="Yes")])
            yearly = self.pick.randrange(20, 200) * 52
            unpaid = dict(base, works=DAY_WAYS[0](ds), worked="yes")
            self.same(sick_pay.work_out, "total", [dict(unpaid, contract_weekly_pay=str(yearly // 52)), dict(unpaid, contract_yearly_pay=str(yearly)), dict(unpaid, contract_monthly_pay=str(yearly // 12))] if yearly % 12 == 0 else
                      [dict(unpaid, contract_weekly_pay=str(yearly // 52)), dict(unpaid, contract_yearly_pay=str(yearly)), dict(unpaid, contract_yearly_pay="%d.00" % yearly)])
            # Four weeks isn't a month, so a month is asked about and never worked out as something else.
            if got[0]:  # off only on days they don't work: nothing is due, whatever they earned
                self.assertIsNone(figure(sick_pay.work_out, dict(new, over_months="1"), "total"))
            old = dict(base, works=DAY_WAYS[1](ds), earnings=total, normal_paydays="no", over_weeks="8", wages_weeks=str(weeks))
            self.assertEqual(figure(sick_pay.work_out, old, "total"), got[0])
            self.same(sick_pay.work_out, "total", [dict(new, over_weeks=None, over_months="2", new_employee=None), dict(new, over_days="61", new_employee=None)], must_answer=False)

    def test_bank_holidays(self):
        for _ in range(TRIES):
            ds = sorted(self.pick.sample(range(5), self.pick.randrange(1, 6)))
            base = {"nation": self.pick.choice(["england", "scotland"]), "leave_year_start": self.pick.choice(["2026-04-01", "2027-01-01"]), "on_top_of": "25", "has_off": "all", "same_length": "yes"}
            ways = [dict(base, works=way(ds)) for way in DAY_WAYS] + [dict(base, works=DAY_WAYS[0](ds), full_time_works="Monday to Friday")]
            self.same(bank_holidays.work_out, "left_to_book", ways)
            self.same(bank_holidays.work_out, "holiday_in_all", ways + [dict(base, days_per_week=str(len(ds))), dict(base, days_per_week="%d.0" % len(ds))])

    def test_hours_worked(self):
        for _ in range(TRIES):
            hours = [self.pick.choice([str(self.pick.randrange(1, 200)), "%d.5" % self.pick.randrange(1, 200)]) for _ in range(self.pick.randrange(1, 9))]
            base = {"contract": "irregular", "why": "hours change every week", "nation": "england", "leave_year_start": "2026-04-01"}
            ways = [dict(base, hours_worked=text) for text in (", ".join(hours), " ".join(hours), "\n".join(hours), ",".join(hours))]
            self.same(holiday.work_out, "amount", ways[:3])
            self.same(holiday.work_out, "amount", ways, must_answer=False)  # "1,150" is one number or two: refused

    def test_first_employee(self):
        for _ in range(TRIES):
            start = date(2026, 12, 1) + timedelta(days=self.pick.randrange(200))
            pay = self.pick.choice(["12.71", "13.20", "13.21", "11", "14"])
            base = {"nation": "wales", "start": start.isoformat(), "first_payday": (start + timedelta(days=20)).isoformat(), "age": "21-or-over"}
            got = self.same(first_employee.work_out, "below_minimum_wage", [dict(base, hourly_pay=p) for p in (pay, pay + "0" if "." in pay else pay + ".00")])
            self.assertEqual(got[0], float(pay) < (13.21 if start >= date(2027, 4, 1) else 12.71), (start, pay))  # on their first day, with no exception

    def test_an_option_given_twice_or_cut_short_is_refused(self):
        facts = ["--nation", "england", "--leave-year-start", "2027-01-01", "--works", "mon-fri"]
        out, sys.stdout = sys.stdout, io.StringIO()
        try:
            self.assertEqual(run(bank_holidays.parser(), lambda f: bank_holidays.work_out(f, today=TODAY), bank_holidays.HEADS, facts), 0)
            self.assertEqual(run(bank_holidays.parser(), bank_holidays.work_out, bank_holidays.HEADS, facts + ["--works", "mon"]), 3)
        finally:
            sys.stdout = out
        # A fault of ours is a refusal too, and shows nothing from the file.
        out, sys.stdout = sys.stdout, io.StringIO()
        try:
            self.assertEqual(run(bank_holidays.parser(), lambda f: float("Casey Example"), bank_holidays.HEADS, facts), 3)
            self.assertNotIn("Casey", sys.stdout.getvalue())
            self.assertEqual(run(bank_holidays.parser(), bank_holidays.work_out, bank_holidays.HEADS, facts[:3] + ["9999-01-01"] + facts[4:]), 3)
        finally:
            sys.stdout = out
        err, sys.stderr = sys.stderr, io.StringIO()
        try:
            with self.assertRaises(SystemExit):
                run(holiday.parser(), holiday.work_out, holiday.HEADS, ["--start", "2027-01-01"])  # not --started
        finally:
            sys.stderr = err


class SamePolicy(unittest.TestCase):
    def test_an_old_amount_is_found_however_it_is_put(self):
        pick = random.Random(231)
        subjects = (("Statutory Sick Pay", "123.25", "a week"), ("Statutory Maternity Pay", "194.32", "a week"), ("Statutory Paternity Pay", "194.32", "a week"))
        ways = ("%s is £%s %s.", "%s\nThe rate is £%s %s.", "%s is a share of average weekly earnings or £%s %s, whichever is lower.", "%s\nIt's a share of average earnings, or £%s %s.")
        for _ in range(TRIES // 3):
            name, right, per = pick.choice(subjects)
            old = "%d.%02d" % (pick.randrange(105, 190), pick.randrange(100))
            for way in ways:
                for amount, count in ((old, 1), (right, 0)):
                    with tempfile.TemporaryDirectory() as folder:
                        path = os.path.join(folder, "policy.txt")
                        with open(path, "w", encoding="utf-8") as handle:
                            handle.write(way % (name, amount, per))
                        found = policy_check.work_out({"file": path, "nation": "england"}, today=TODAY)["result"]["figures"]
                    self.assertEqual(found, count, way % (name, amount, per))


if __name__ == "__main__":
    unittest.main()
