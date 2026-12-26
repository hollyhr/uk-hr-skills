"""Tests for the holiday sums. Run from the sums folder: python3 -m unittest discover tests"""
import io
import json
import os
import sys
import unittest
from contextlib import redirect_stdout
from datetime import date, timedelta
from fractions import Fraction as F

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import holiday as h  # noqa: E402
from common import NEWEST, as_text  # noqa: E402

TODAY = date(2026, 12, 25)
LAST = min(date.fromisoformat(rule["use_until"]) for versions in h.load_rules("holiday").values() for rule in versions)
BASE = {"contract": "regular", "why": "same days every week", "nation": "england", "started": "before"}


def sums(today=TODAY, **facts):
    return h.work_out(dict(BASE, **facts), today=today)


def hours(today=TODAY, **facts):
    base = {"contract": "irregular", "why": "hours change every week", "nation": "england", "leave_year_start": "2026-04-01"}
    return h.work_out(dict(base, **facts), today=today)


class GovUkExamples(unittest.TestCase):
    def test_every_worked_example(self):
        with open(os.path.join(HERE, "..", "govuk-examples", "holiday.json"), encoding="utf-8") as handle:
            examples = json.load(handle)["examples"]
        done = 0
        for example in examples:
            if example["facts"] is None:
                continue
            with self.subTest(example["who"]):
                facts = dict(example["facts"])
                if example.get("contract"):
                    facts.update(contract=example["contract"], started=None)
                result = h.work_out(dict(BASE, **facts), today=TODAY)["result"]
                for key, expected in example["gives"].items():
                    self.assertAlmostEqual(float(result[key]), expected, delta=example.get("within", 0.1 if key in ("amount", "hours") else 0.001))
                done += 1
        self.assertEqual(done, len(examples) - 3)


class SameHoursThreeContracts(unittest.TestCase):
    """The biggest risk: a correct sum on the wrong kind of contract. Twenty hours a week, three ways."""

    def test_fixed(self):
        out = sums(days_per_week="3", hours_per_week="20")
        self.assertEqual(out["result"]["amount"], F("16.8"))
        self.assertEqual(out["result"]["hours"], 112)
        self.assertIn("same hours all year", out["contract_text"])

    def test_irregular_and_part_year_use_hours_worked(self):
        for kind in ("irregular", "part-year"):
            out = hours(contract=kind, hours_worked="80,80,80")
            self.assertEqual(out["result"]["amount"], 30)

    def test_the_wrong_facts_for_the_contract_are_refused(self):
        with self.assertRaisesRegex(h.Refuse, "not 12.07%"):
            sums(days_per_week="3", hours_worked="80")
        for extra in ({"days_per_week": "3"}, {"shifts": "4", "every": "9"}, {"full_time_holiday": "33"}):
            with self.assertRaisesRegex(h.Refuse, "hours actually worked"):
                hours(contract="part-year", hours_worked="80", **extra)

    def test_the_contract_and_reason_come_before_the_figure(self):
        text = as_text(sums(days_per_week="3"), h.HEADS)
        self.assertLess(text.index("CONTRACT:"), text.index("BECAUSE:"))
        self.assertLess(text.index("BECAUSE:"), text.index("ANSWER:"))


class MissingFacts(unittest.TestCase):
    def need(self, facts):
        with self.assertRaises(h.NeedFacts) as caught:
            h.work_out(facts, today=TODAY)
        return caught.exception.questions

    def test_nothing_known(self):
        self.assertEqual(self.need({}), [h.ASK["contract"], h.ASK["why"], h.ASK["nation"]])

    def test_everything_missing_is_asked_at_once(self):
        asked = self.need({"contract": "regular", "nation": "wales", "leaving_date": "2026-09-30"})
        for key in ("why", "started", "leave_year_start", "pattern", "taken"):
            self.assertIn(h.ASK[key], asked)
        asked = self.need({"contract": "irregular", "nation": "wales"})
        self.assertEqual(asked, [h.ASK["why"], h.ASK["hours_worked"]])
        self.assertIn(h.ASK["leave_year_start"], self.need({"contract": "irregular", "nation": "wales", "leaving_date": "2026-09-30"}))

    def test_one_month_on_zero_hours_needs_no_leave_year(self):
        # https://www.gov.uk/government/publications/simplifying-holiday-entitlement-and-holiday-pay-calculations/holiday-pay-and-entitlement-reforms-from-1-january-2024
        # 12.07% is for leave years beginning on or after 1 April 2024. The last one before that ended by 30 March 2025.
        out = h.work_out({"contract": "irregular", "why": "zero hours waitress", "nation": "great-britain", "hours_worked": "64"}, today=TODAY)
        self.assertEqual(out["result"]["amount"], 8)
        self.assertIn("8 hours earned in that pay period, if the hours were all worked since 1 April 2025", out["answer"])
        self.assertTrue(any("before 1 April 2025, the date the leave year starts is needed" in c for c in out["check"]))

    def test_a_reason_must_say_something(self):
        self.assertEqual(self.need(dict(BASE, why="regular", days_per_week="3")), [h.ASK["why"]])

    def test_figures_that_are_really_hours_or_days(self):
        for more, words in (({"contract_weeks": "28"}, "If that's days"), ({"contract_days": "168"}, "If that's hours"), ({"full_time_holiday": "224"}, "If that's hours")):
            with self.subTest(more), self.assertRaisesRegex(h.Refuse, words):
                h.work_out(dict(BASE, days_per_week="3", **more), today=TODAY)

    def test_starting_on_the_first_day_is_a_full_year(self):
        out = h.work_out(dict(BASE, days_per_week="3", leave_year_start="2026-04-01", started="2026-04-01"), today=TODAY)
        self.assertEqual(h.show(out["result"]["amount"]), "16.8")
        out = h.work_out(dict(BASE, days_per_week="3", leave_year_start="2026-04-01", started="2026-04-02"), today=TODAY)
        self.assertEqual(h.show(out["result"]["amount"]), "17")  # as GOV.UK's calculator, asked on 26 December 2026
        self.assertTrue(any("a little over a full year" in c for c in out["check"]))

    def test_days_taken_still_warn_about_uneven_days(self):
        out = h.work_out(dict(BASE, days_per_week="4", hours_per_week="30", leave_year_start="2026-04-01", leaving_date="2026-07-25", taken_days="5"), today=TODAY)
        self.assertTrue(any("holiday taken in hours" in c for c in out["check"]))

    def test_a_usual_day_is_always_checked(self):
        f = {"contract": "irregular", "why": "hours change every week", "nation": "england", "leave_year_start": "2026-04-01", "hours_worked": "500", "contract_weeks": "6"}
        with self.assertRaises(h.Refuse):
            h.work_out(dict(f, usual_day_hours="banana"), today=TODAY)
        self.assertTrue(any("28-day limit" in c for c in h.work_out(dict(f, usual_day_hours="8"), today=TODAY)["check"]))

    def test_a_reason_that_describes_another_kind_is_questioned(self):
        for contract, why in (("regular", "zero hours changes each week"), ("regular", "shifts vary from week to week"), ("regular", "term-time only"),
                              ("irregular", "same hours every week, all year"), ("regular", "same 3 days, variable hours")):
            with self.subTest(why):
                self.assertIn("doesn't sound like", self.need(dict(BASE, contract=contract, why=why, days_per_week="3"))[0])
        for contract, why in (("regular", "not zero hours, same three days"), ("regular", "hours never change"), ("regular", "fixed 4 on 4 off shifts"),
                              ("part-year", "same hours every week in term time"), ("irregular", "hours change every week"),
                              # The skill's own words. A day can be longer than another and the week still the same.
                              ("regular", "same 3 days every week, days differ in length"), ("regular", "the days vary in length, same every week"),
                              # https://www.gov.uk/government/publications/simplifying-holiday-entitlement-and-holiday-pay-calculations, section 2.1:
                              # it's the paid hours in each pay period that count, so fixed days with variable hours can be irregular.
                              ("irregular", "same 3 days every week, all year, paid hours wholly variable")):
            with self.subTest(why):
                self.assertFalse(h.contradicts(contract, why))

    def test_a_reason_that_says_the_hours_changed(self):
        # https://www.acas.org.uk/checking-holiday-entitlement/calculating-holiday-pay
        for why in ("fixed hours reduced from 5 days to 3 days on 1 July 2026", "5 days until 30 June then 3 days", "went from full time to part time", "used to work 5 days a week",
                    "35 hours before July and 21 hours after July", "hours changed from 3 to 5 days on 1 October", "days reduced in July"):
            with self.subTest(why), self.assertRaisesRegex(h.Refuse, "days or hours changed"):
                h.work_out(dict(BASE, why=why, days_per_week="3"), today=TODAY)
        for why in ("same 3 days from Monday to Wednesday", "Tuesday to Thursday every week", "9 to 5 every weekday", "same hours from week to week", "fixed 4 on 4 off shifts"):
            with self.subTest(why):
                h.work_out(dict(BASE, why=why, days_per_week="3"), today=TODAY)

    def test_a_reason_that_is_another_kind_of_contract(self):
        # https://www.gov.uk/government/publications/simplifying-holiday-entitlement-and-holiday-pay-calculations: section 2 has both definitions
        for why in ("paid hours fluctuate in every pay period", "contract guarantees no hours at all", "fixed hours but long unpaid school breaks", "fixed hours, unpaid summer vacation", "annualised hours, 1820 hours over the year"):
            with self.subTest(why), self.assertRaisesRegex(h.NeedFacts, "doesn't sound like"):
                h.work_out(dict(BASE, why=why, days_per_week="5"), today=TODAY)
        h.work_out(dict(BASE, why="same hours every week with unpaid lunch breaks", days_per_week="5"), today=TODAY)

    def test_a_comma_in_the_middle_of_a_list(self):
        # 12.07%, to the nearest hour each pay period: https://www.acas.org.uk/irregular-hours-and-part-year-workers
        f = {"contract": "irregular", "why": "zero hours, changes each month", "nation": "england", "leave_year_start": "2026-04-01"}
        with self.assertRaisesRegex(h.Refuse, "one number over a thousand"):
            h.work_out(dict(f, hours_worked="68,1,200"), today=TODAY)
        self.assertIn("32 hours", h.work_out(dict(f, hours_worked="8,120,140"), today=TODAY)["answer"])
        self.assertIn("400 hours in one pay period is a lot", " ".join(h.work_out(dict(f, hours_worked="10,400"), today=TODAY)["check"]))

    def test_a_number_over_a_thousand_is_not_two_pay_periods(self):
        f = {"contract": "irregular", "why": "hours change every week", "nation": "england", "leave_year_start": "2026-04-01"}
        for text in ("1,200", "68,1,074", "080 92"):
            with self.subTest(text), self.assertRaisesRegex(h.Refuse, "two pay periods"):
                h.work_out(dict(f, hours_worked=text), today=TODAY)
        self.assertEqual(h.work_out(dict(f, hours_worked="68"), today=TODAY)["result"]["amount"], 8)

    def test_never_assumes_nothing_was_taken(self):
        self.assertIn(h.ASK["taken"], self.need(dict(BASE, days_per_week="3", leave_year_start="2026-04-01", leaving_date="2026-09-30")))

    def test_hours_taken_need_a_working_day(self):
        self.need(dict(BASE, days_per_week="3", leave_year_start="2026-04-01", leaving_date="2026-09-30", taken_hours="8"))


class DatesWithNoRule(unittest.TestCase):
    def test_whole_sums_refuse_at_both_ends(self):
        after = LAST + timedelta(days=1)
        for run in (lambda: sums(today=after, days_per_week="3"), lambda: hours(today=after, hours_worked="68")):
            with self.assertRaisesRegex(h.Refuse, NEWEST):
                run()
        with self.assertRaisesRegex(h.Refuse, "starts with leave years"):
            hours(leave_year_start="2024-03-31", hours_worked="68")
        self.assertEqual(hours(leave_year_start="2024-04-01", hours_worked="68")["result"]["amount"], 8)
        with self.assertRaisesRegex(h.Refuse, "starts with leave years"):
            sums(leave_year_start="2009-03-31", days_per_week="3")
        self.assertEqual(sums(leave_year_start="2009-04-01", days_per_week="3")["result"]["amount"], F("16.8"))

    def test_a_leave_year_too_far_ahead_is_refused(self):
        self.assertTrue(sums(leave_year_start=LAST.isoformat(), days_per_week="3"))
        with self.assertRaisesRegex(h.Refuse, "law may change"):
            sums(leave_year_start=(LAST + timedelta(days=1)).isoformat(), days_per_week="3")

    def test_northern_ireland_is_refused(self):
        with self.assertRaisesRegex(h.Refuse, "Northern Ireland"):
            sums(nation="northern-ireland", days_per_week="3")


class RegularHours(unittest.TestCase):
    def test_the_28_day_limit(self):
        self.assertEqual(sums(days_per_week="5")["result"]["amount"], 28)
        self.assertEqual(sums(days_per_week="5.5")["result"]["amount"], 28)
        self.assertEqual(sums(days_per_week="7", hours_per_week="56")["result"]["hours"], 224)

    def test_compressed_hours_are_the_same_weeks_in_longer_days(self):
        out = sums(days_per_week="4", hours_per_week="37.5")["result"]
        self.assertEqual((out["amount"], out["hours"]), (F("22.4"), 210))

    def test_never_rounded_down(self):
        out = sums(shifts="4", every="9")["result"]["amount"]
        self.assertEqual(out, F("17.43"))
        self.assertGreater(out, F("5.6") * 28 / 9)

    def test_part_timer_in_proportion_to_full_timers(self):
        self.assertEqual(sums(days_per_week="3", full_time_holiday="33")["result"]["amount"], F("19.8"))
        self.assertEqual(sums(days_per_week="2", full_time_holiday="30", full_time_week="4")["result"]["amount"], 15)

    def test_a_contract_below_the_minimum_is_flagged_and_not_used(self):
        out = sums(days_per_week="5", contract_days="20")
        self.assertEqual(out["result"]["amount"], 28)
        self.assertTrue(out["check"][0].startswith("BELOW THE LEGAL MINIMUM: 20 days is less than 28 days"))

    def test_months_follow_the_first_day_of_the_job(self):
        cases = {"2026-04-01": 12, "2026-04-30": 12, "2026-05-01": 11, "2026-05-02": 11, "2027-03-31": 1, "2027-02-28": 2, "2027-03-01": 1}
        for start, months in cases.items():
            with self.subTest(start):
                self.assertEqual(sums(leave_year_start="2026-04-01", started=start, days_per_week="5")["result"]["months"], months)
        self.assertEqual(h.months_started(date(2026, 1, 31), date(2026, 2, 27)), 1)
        self.assertEqual(h.months_started(date(2026, 1, 31), date(2026, 3, 1)), 2)

    def test_an_exact_half_is_not_rounded_again(self):
        out = sums(leave_year_start="2026-01-01", started="2026-07-01", days_per_week="5")["result"]
        self.assertEqual(out["amount"], 14)
        self.assertEqual(h.round_up_half(F("2.5")), F("2.5"))

    def test_the_first_day_and_a_whole_year(self):
        first = sums(leave_year_start="2026-04-01", leaving_date="2026-04-01", days_per_week="5", taken_days="0")["result"]
        self.assertEqual(first["days_employed"], 1)
        whole = sums(leave_year_start="2026-04-01", leaving_date="2027-03-31", days_per_week="5", taken_days="0")["result"]
        self.assertEqual(whole["amount"], 28)

    def test_different_leave_years_give_different_answers(self):
        given = {start: sums(leave_year_start=start, started="2026-09-14", days_per_week="5")["result"]["amount"]
                 for start in ("2026-01-01", "2026-04-01", "2026-09-01")}
        self.assertEqual(given, {"2026-01-01": F("9.5"), "2026-04-01": F("16.5"), "2026-09-01": 28})

    def test_leaver_balance(self):
        out = sums(leave_year_start="2026-01-01", leaving_date="2026-06-30", days_per_week="5", taken_days="10", carried_over_days="2")
        self.assertEqual(out["result"]["amount"], F("13.89"))
        self.assertEqual(out["result"]["left"], F("5.89"))
        self.assertIn("carried over 2", out["answer"])

    def test_too_much_taken_says_what_the_law_says(self):
        out = sums(leave_year_start="2026-01-01", leaving_date="2026-03-31", days_per_week="5", taken_days="12")
        self.assertIn("more than earned", out["answer"])
        self.assertTrue(any("agreed in writing" in c for c in out["check"]))

    def test_leaver_with_a_better_contract_shows_the_legal_part(self):
        out = sums(leave_year_start="2026-01-01", leaving_date="2026-06-30", days_per_week="5", contract_days="33", taken_days="0")
        self.assertEqual(out["result"]["amount"], F("16.37"))
        self.assertEqual(out["result"]["legal_amount"], F("13.89"))

    def test_a_date_in_the_first_year(self):
        out = sums(leave_year_start="2026-04-01", started="2026-09-14", on="2026-12-25", days_per_week="5", taken_days="3")
        self.assertEqual(out["result"]["can_take_so_far"], 9.5)
        self.assertEqual(out["result"]["days_employed"], 103)

    def test_impossible_facts_are_refused(self):
        for facts in ({"days_per_week": "8"}, {"days_per_week": "0"}, {"days_per_week": "-3"}, {"days_per_week": "three"},
                      {"days_per_week": "2", "hours_per_week": "60"}, {"shifts": "9", "every": "7"},
                      {"days_per_week": "3", "leave_year_start": "2026-02-30"},
                      {"days_per_week": "3", "leave_year_start": "2026-04-01", "started": "2027-04-01"},
                      {"days_per_week": "3", "leave_year_start": "2026-04-01", "started": "2026-10-01", "leaving_date": "2026-09-01", "taken_days": "0"}):
            with self.subTest(facts), self.assertRaises(h.Refuse):
                sums(**facts)


class IrregularHours(unittest.TestCase):
    def test_half_an_hour_rounds_up_and_less_rounds_down(self):
        self.assertEqual(hours(hours_worked="12.43")["result"]["amount"], 2)   # 1.5003
        self.assertEqual(hours(hours_worked="12.42")["result"]["amount"], 1)   # 1.4991
        self.assertEqual(hours(hours_worked="4")["result"]["amount"], 0)

    def test_each_pay_period_is_rounded_on_its_own(self):
        self.assertEqual(hours(hours_worked="68,74,51.5")["result"]["amount"], 23)
        self.assertEqual(hours(hours_worked="193.5")["result"]["amount"], 23)
        self.assertEqual(hours(hours_worked="4,4,4,4,4")["result"]["amount"], 0)
        self.assertEqual(hours(hours_worked="20")["result"]["amount"], 2)

    def test_the_28_day_limit_when_the_day_is_known(self):
        self.assertEqual(hours(hours_worked=",".join(["200"] * 12), usual_day_hours="8")["result"]["amount"], 224)

    def test_balance_and_units(self):
        out = hours(hours_worked="68,74", taken_hours="10", carried_over_hours="3")
        self.assertEqual(out["result"]["left"], 10)
        with self.assertRaisesRegex(h.Refuse, "in hours"):
            hours(hours_worked="68", taken_days="1")

    def test_a_contract_below_5_6_weeks_uses_the_legal_rate(self):
        self.assertEqual(hours(hours_worked="100", contract_weeks="5")["result"]["percent"], F("12.07"))


    def test_leaving_dates_are_checked_and_taken_is_asked_for(self):
        with self.assertRaisesRegex(h.Refuse, "outside the leave year"):
            hours(hours_worked="68", leaving_date="2027-05-01", taken_hours="0")
        for facts in ({"leaving_date": "2026-06-30"}, {"on": "2026-06-30"}, {"carried_over_hours": "5"}):
            with self.subTest(facts), self.assertRaises(h.NeedFacts) as caught:
                hours(hours_worked="68", **facts)
            self.assertEqual(caught.exception.questions, [h.ASK["taken"]])

    def test_too_much_taken_counts_what_was_carried_over(self):
        out = hours(hours_worked="68", carried_over_hours="5", taken_hours="20", leaving_date="2026-04-30")
        self.assertIn("8 hours earned from 1 April 2026 to 30 April 2026 and 5 carried over, 20 taken: 7 hours more than earned", out["answer"])
        self.assertTrue(any("agreed in writing" in c for c in out["check"]))

    def test_the_28_day_limit_holds_when_the_contract_gives_no_more(self):
        year = ",".join(["200"] * 12)
        for weeks in ("5", "5.6"):
            self.assertEqual(hours(hours_worked=year, usual_day_hours="8", contract_weeks=weeks)["result"]["amount"], 224)
        self.assertEqual(hours(hours_worked=year, usual_day_hours="8", contract_weeks="6")["result"]["amount"], 312)

    def test_no_hours_is_a_question_not_a_nought(self):
        with self.assertRaises(h.NeedFacts):
            hours(hours_worked=" , ")


class NothingIsQuietlyIgnored(unittest.TestCase):
    """A fact the sum can't use is refused or asked about. It is never dropped."""

    def test_facts_for_the_other_kind_of_contract(self):
        for name in h.BELONGS["regular"] - h.BELONGS["irregular"]:
            with self.subTest(name), self.assertRaises(h.Refuse):
                hours(hours_worked="68", **{name: "3"})
        for name in h.BELONGS["irregular"] - h.BELONGS["regular"]:
            with self.subTest(name), self.assertRaises(h.Refuse):
                sums(days_per_week="3", **{name: "3"})

    def test_hours_that_changed_however_it_is_put(self):
        # https://www.acas.org.uk/checking-holiday-entitlement: a change of hours part-way through needs its own sum
        for why in ("was full-time until June, now 3 days a week", "reduced hours in July", "changed hours part-way through the year", "cut working days on 1 October 2026",
                    "his hours were reduced last month", "full-time till August, then 3 days", "5 days until June, 3 since"):
            with self.subTest(why), self.assertRaisesRegex(h.Refuse, "changed"):
                sums(why=why, days_per_week="3")

    def test_a_reason_that_describes_another_contract(self):
        # https://www.legislation.gov.uk/uksi/1998/1833/regulation/15F: "periods within that year ... of at least a week", so one week is enough
        for why in ("works in a school, no pay in the school holidays", "same 5 days every week, one week off without pay at Christmas", "bank staff, called in when busy",
                    "ad hoc shifts when needed", "same hours, unpaid Christmas shutdown"):
            with self.subTest(why), self.assertRaisesRegex(h.NeedFacts, "Which is right"):
                sums(why=why, days_per_week="3")
        for why in ("same 3 days every week, all year", "fixed 37.5 hours every week, all year"):
            with self.subTest(why), self.assertRaisesRegex(h.NeedFacts, "Which is right"):
                hours(why=why, hours_worked="80 80")

    def test_ordinary_reasons_still_get_an_answer(self):
        for why in ("started part-way through the year, same hours each week", "same 5 days every week, overtime when needed", "hours haven't changed all year", "was hired in June, same hours every week",
                    "shifts vary between days and nights but same hours", "same hours every week, works bank holidays when required", "reduced hours contract, 3 days every week"):
            with self.subTest(why):
                self.assertEqual(sums(why=why, days_per_week="5")["result"]["amount"], 28)
        for why in ("hours changed every month", "same days each week but the hours change", "casual, called in when busy"):
            with self.subTest(why):
                self.assertEqual(hours(why=why, hours_worked="100")["result"]["amount"], 12)

    def test_the_reasons_apps_really_gave(self):
        """Every reason the four AI models gave this script in our checks. Only the ones about a change of days are stopped."""
        with open(os.path.join(HERE, "files", "reasons-apps-gave.tsv"), encoding="utf-8") as handle:
            lines = [line.rstrip("\n").split("\t") for line in handle]
        self.assertGreater(len(lines), 100)
        for expected, contract, why in lines:
            with self.subTest(why):
                self.assertEqual("stop" if h.hours_changed(why) or h.contradicts(contract, why) else "answer", expected)

    def test_hours_that_cannot_fit_between_the_dates(self):
        facts = {"started": "2026-06-01", "taken_hours": "0"}
        with self.assertRaisesRegex(h.Refuse, "can't fit"):
            hours(hours_worked="160 160 160", leaving_date="2026-06-05", **facts)
        self.assertIn("more than 12 hours a day", " ".join(hours(hours_worked="160 160", leaving_date="2026-06-20", **facts)["check"]))

    def test_every_command_line_fact_belongs_somewhere(self):
        flags = {a.dest for a in h.parser()._actions} - {"help", "json"}
        self.assertEqual(flags, h.BELONGS["regular"] | h.BELONGS["irregular"])

    def test_holiday_taken_needs_a_date(self):
        with self.assertRaises(h.NeedFacts) as caught:
            sums(days_per_week="5", taken_days="10")
        self.assertEqual(caught.exception.questions, [h.ASK["leave_year_start"], h.ASK["until"]])

    def test_contract_weeks_for_regular_hours(self):
        self.assertEqual(sums(days_per_week="3", contract_weeks="6")["result"]["amount"], 18)

    def test_a_longer_week_than_full_time_is_not_shared_out(self):
        with self.assertRaisesRegex(h.Refuse, "more days than a full-timer"):
            sums(days_per_week="6", full_time_holiday="28")

    def test_days_are_not_mixed_with_shifts(self):
        for facts in ({"contract_days": "30"}, {"full_time_holiday": "33"}):
            with self.subTest(facts), self.assertRaisesRegex(h.Refuse, "contract-weeks"):
                sums(shifts="4", every="8", **facts)
        with self.assertRaises(h.Refuse):
            sums(days_per_week="4", every="8")

    def test_what_to_confirm_before_final_pay(self):
        leaving = {"leave_year_start": "2026-04-01", "leaving_date": "2026-07-25", "days_per_week": "4", "taken_days": "10"}
        ask = lambda **more: [c for c in sums(**leaving, **more)["check"] if c.startswith("BEFORE ANY PAY")]  # noqa: E731
        self.assertEqual(len(ask()), 4)
        self.assertEqual(len(ask(carried_over_days="0")), 3)
        self.assertEqual(len(ask(carried_over_days="0", contract_days="30")), 2)
        self.assertEqual(len(ask(started="2026-05-01")), 3)

    def test_notice_paid_instead_of_worked_adds_no_holiday(self):
        # https://www.acas.org.uk/notice-periods/when-an-employee-is-not-required-to-work-their-notice: "The contract will end straight away"
        out = sums(leave_year_start="2026-04-01", leaving_date="2026-07-25", days_per_week="4", taken_days="5")
        self.assertIn("is 25 July 2026 the day the job really ends?", out["check"][0])
        self.assertIn("Notice you pay instead of having them work it doesn't", out["check"][0])
        self.assertTrue(any("not-required-to-work-their-notice" in s["url"] for s in out["sources"]))

    def test_everything_missing_is_asked_at_once(self):
        with self.assertRaises(h.NeedFacts) as caught:
            sums(days_per_week="5", carried_over_days="2")
        self.assertEqual(caught.exception.questions, [h.ASK["leave_year_start"], h.ASK["taken"], h.ASK["until"]])

    def test_checks_are_in_the_same_unit_as_the_answer(self):
        out = sums(leave_year_start="2026-01-01", leaving_date="2026-06-30", days_per_week="4", hours_per_week="30",
                   contract_days="25", taken_hours="40")
        self.assertEqual(out["result"]["legal_amount"], F("83.31"))
        self.assertTrue(any("legal minimum part is 83.31 hours" in c for c in out["check"]))


class CommandLine(unittest.TestCase):
    def run_it(self, *args):
        out = io.StringIO()
        with redirect_stdout(out):
            code = h.main(list(args))
        return code, out.getvalue()

    def test_exit_codes_tell_the_three_outcomes_apart(self):
        self.assertEqual(self.run_it("--contract", "regular")[0], 2)
        self.assertEqual(self.run_it("--contract", "regular", "--why", "same days", "--nation", "northern-ireland")[0], 3)

    def test_no_way_to_change_today_from_the_command_line(self):
        self.assertNotIn("--today", h.parser().format_help())


class OrdinaryReasons(unittest.TestCase):
    """The words people really use for a pattern of work. A time of day or how long they've been there isn't a change of hours."""

    def got(self, why, contract="regular", **more):
        facts = {"days_per_week": "3"} if contract == "regular" else {"hours_worked": "80 90", "started": None}
        try:
            h.work_out(dict(BASE, contract=contract, why=why, leave_year_start="2026-04-01", **dict(facts, **more)), today=TODAY)
            return "answer"
        except h.NeedFacts as need:
            self.assertIn("since this leave year began", str(need))
            return "ask"
        except h.Refuse:
            return "refuse"

    def test_no_change_at_all(self):
        for why in ("Works 9 until 5", "3 days a week, 9 to 5", "9am to 5.30pm Monday to Friday", "works from 8.30am until 4pm, same 3 days", "same hours, 9-5",
                    "4 days a week since June 2024", "working 30 hours a week since 1 March 2025", "has worked the same 3 days since 2019",
                    "with us since 12/03/2024, same days every week", "fixed days, been here from May 2023", "Mondays to Wednesdays until 2:30pm",
                    "Tuesday, Wednesday and Thursday mornings, 8 to 1", "Monday to Wednesday, 6 till 2", "week one 3 days then week two 4 days, repeating rota",
                    "in the job before this leave year, same hours", "same 3 days a week from the start of the leave year"):
            with self.subTest(why):
                self.assertEqual(self.got(why), "answer")
        self.assertEqual(self.got("same 3 days since 14 September 2026", started="2026-09-14"), "answer")

    def test_a_date_that_could_be_a_change(self):
        for why in ("3 days a week from 1 November 2026", "3 days a week since October", "20 hours a week from next month", "20 hours from Christmas Day 2026",
                    "3 days a week since 14 September 2026", "20 hours from January 2027"):
            with self.subTest(why):
                self.assertEqual(self.got(why), "ask")

    def test_a_change_is_refused(self):
        for why in ("30 hours then 20 from Christmas Day 2026", "30 then 20 from Christmas", "5 days then 3", "5 days until October", "30 hours until Christmas, 20 after",
                    "moved from 5 to 3 days in October", "went from 5 days to 3", "cut from 40 to 24 hours"):
            with self.subTest(why):
                self.assertEqual(self.got(why), "refuse")

    def test_irregular_hours_can_change_as_much_as_they_like(self):
        for why in ("hours went from 8 to 30 each week", "zero hours, since June 2024", "hours vary: 20 until October, more since", "hours change each week, 10 then 25 then 8"):
            with self.subTest(why):
                self.assertEqual(self.got(why, "irregular"), "answer")
        for why in ("fixed 20 hours until October, now zero hours", "was full-time, now casual"):  # a new kind of contract part-way
            with self.subTest(why):
                self.assertEqual(self.got(why, "irregular"), "refuse")

    def test_short_weeks_typed_with_a_nought_in_front(self):
        # https://www.gov.uk/holiday-entitlement-rights/calculate-leave-entitlement: 12.07%, to the nearest hour. 4 is 0.48 and 5 is 0.60.
        self.assertEqual(hours(hours_worked="04 04 04 05 05")["result"]["amount"], 2)
        for text in ("8,05", "1 050", "1,600", "8, 05"):
            with self.subTest(text), self.assertRaises(h.Refuse):
                hours(hours_worked=text)

    def test_a_leaver_on_maternity_leave(self):
        # https://www.acas.org.uk/checking-holiday-entitlement/bank-holidays-and-christmas: bank holidays still build up on maternity leave
        text = as_text(sums(leave_year_start="2027-01-01", leaving_date="2027-01-31", days_per_week="5", taken_days="0"), h.HEADS)
        self.assertIn("Leave out any that fell during sick leave, maternity leave or other family leave", text)


if __name__ == "__main__":
    unittest.main()
