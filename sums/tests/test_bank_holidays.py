"""Tests for the bank holiday sums. Run from the sums folder: python3 -m unittest discover tests"""
import os
import sys
import unittest
from datetime import date
from fractions import Fraction as F

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import bank_holidays as b  # noqa: E402
from common import NeedFacts, Refuse, as_text  # noqa: E402

TODAY = date(2026, 12, 26)


def sums(**facts):
    base = {"nation": "england", "leave_year_start": "2027-01-01"}
    if "day_hours" not in facts:
        base["same_length"] = "yes"
    return b.work_out(dict(base, **facts), today=TODAY)


class BankHolidays(unittest.TestCase):
    def test_how_many_fall_in_each_leave_year(self):
        # Counted by hand from https://www.gov.uk/bank-holidays
        for nation, start, count in (
                ("england", "2026-01-01", 8), ("wales", "2026-04-01", 10), ("england", "2027-04-01", 6), ("england", "2028-04-01", 9),
                ("scotland", "2026-01-01", 10), ("scotland", "2026-04-01", 11), ("scotland", "2027-01-01", 9)):
            with self.subTest((nation, start)):
                self.assertEqual(sums(nation=nation, leave_year_start=start, works="mon")["result"]["bank_holidays"], count)

    def test_more_bank_holidays_than_holiday(self):
        out = sums(leave_year_start="2026-04-01", works="mon", included_in="28", has_off="all")  # 6 Mondays, 5.6 days
        self.assertIn("which is 0.4 days more than they have", out["answer"])
        self.assertTrue(any("Agree before then" in c for c in out["check"]))

    def test_hours_given_as_days(self):
        with self.assertRaisesRegex(Refuse, "If that's hours"):
            sums(works="tue,wed", included_in="224")

    def test_scotland_usually_has_nine(self):
        self.assertFalse(any("not the usual" in c for c in sums(nation="scotland", works="tue", on_top_of="20")["check"]))
        self.assertTrue(any("not the usual 9" in c for c in sums(nation="scotland", leave_year_start="2026-01-01", works="tue", on_top_of="20")["check"]))

    def test_acas_example_same_days_a_week_different_days(self):
        # Acas: Ali works 3 days including Mondays, Jo 3 days without. Both get 16.8, and Ali uses more of it for bank holidays.
        ali, jo = (sums(works=w, included_in="28", has_off="all")["result"] for w in ("mon,tue,wed", "tue,wed,thu"))
        self.assertEqual((ali["holiday_in_all"], jo["holiday_in_all"]), (F("16.8"), F("16.8")))
        self.assertGreater(ali["on_their_days"], jo["on_their_days"])
        self.assertLess(ali["left_to_book"], jo["left_to_book"])

    def test_it_asks_whether_they_have_them_off(self):
        # https://www.acas.org.uk/checking-holiday-entitlement/bank-holidays-and-christmas: a cafe worker who works all 7 keeps all 11.2 days
        facts = {"leave_year_start": "2027-01-01", "works": "mon,fri", "included_in": "28"}
        out = sums(**facts)
        self.assertNotIn("left_to_book", out["result"])
        self.assertIn("11.2 days in all", out["answer"])
        self.assertNotIn("4.2", as_text(out, b.HEADS))
        self.assertIn("ask that first", out["answer"])
        for off, left in (("all", F("4.2")), ("none", F("11.2")), ("3", F("8.2"))):
            with self.subTest(off):
                self.assertEqual(sums(has_off=off, **facts)["result"]["left_to_book"], left)
        for off in ("8", "2.5", "some"):
            with self.subTest(off), self.assertRaises(Refuse):
                sums(has_off=off, **facts)
        self.assertEqual(sums(leave_year_start="2026-04-01", works="tue,wed,thu", on_top_of="25")["result"]["left_to_book"], 21)  # none on their days: nothing to ask

    def test_on_top_and_counted_in_agree(self):
        self.assertEqual(sums(works="tue,wed", on_top_of="25")["result"], sums(works="tue,wed", included_in="33")["result"])

    def test_a_year_with_six_bank_holidays_can_fall_below_the_minimum(self):
        out = sums(leave_year_start="2027-04-01", works="mon,tue", on_top_of="20")
        self.assertEqual(sum("BELOW THE LEGAL MINIMUM" in c for c in out["check"]), 2)
        self.assertEqual(out["result"]["holiday_in_all"], F("11.2"))
        self.assertFalse(any("BELOW" in c for c in sums(works="mon,tue", on_top_of="20")["check"]))

    def test_more_or_fewer_than_a_fair_share(self):
        self.assertEqual(sums(works="thu")["result"]["gap"], F("1.6"))
        self.assertEqual(sums(works="mon,tue")["result"]["gap"], F("-2.8"))
        self.assertIn("it's even", sums(nation="scotland", leave_year_start="2026-01-01", works="mon,tue,wed")["answer"])

    def test_changing_days_give_a_share_and_no_count(self):
        out = sums(days_per_week="2.5", on_top_of="25")
        self.assertEqual(out["result"]["share"], 4)
        self.assertNotIn("left_to_book", out["result"])

    def test_asks_and_refuses(self):
        with self.assertRaises(NeedFacts) as caught:
            b.work_out({"nation": "great-britain"}, today=TODAY)
        self.assertEqual(caught.exception.questions, [b.ASK["nation"], b.ASK["leave_year_start"], b.ASK["works"]])
        for facts, words in (({"nation": "northern-ireland"}, "nidirect"), ({"works": "mon,mon"}, "days of the week"),
                             ({"works": "mon", "on_top_of": "20", "included_in": "28"}, "one of the two"),
                             ({"works": "mon,tue,wed,thu,fri,sat"}, "more days than a full-timer"),
                             ({"works": "mon", "leave_year_start": "2029-04-01"}, "no checked rule here")):
            with self.subTest(facts), self.assertRaisesRegex(Refuse, words):
                sums(**facts)

    def test_days_that_are_not_the_same_length_are_only_ever_in_hours(self):
        # https://www.gov.uk/holiday-entitlement-rights: 5.6 weeks. 5.6 x 20 hours is 112, and a Monday off uses its own 8 hours.
        facts = {"leave_year_start": "2026-01-01", "included_in": "28", "has_off": "all"}
        out = sums(day_hours="mon=8,tue=8,wed=4", **facts)
        self.assertEqual((out["result"]["holiday_in_all"], out["result"]["left_to_book"], out["result"]["unit"]), (112, 72, "hour"))
        self.assertIn("112 hours in all", out["answer"])
        self.assertNotRegex(out["answer"], r"\d days")
        self.assertFalse(any("don't have enough" in c for c in out["check"]))
        # Six short days: the 28-day limit is 28 average days, so 28 x 30.5 / 6 hours
        self.assertEqual(sums(day_hours="mon-fri=6,sat=0.5", full_time_works="mon-sat", **facts)["result"]["holiday_in_all"], b.round_up(28 * F("30.5") / 6))
        self.assertEqual(sums(day_hours="mon=8,tue=4", leave_year_start="2026-01-01")["result"]["gap"], F("-20.8"))  # 40 hours, and a fair share of 19.2

    def test_it_asks_whether_every_day_is_the_same_length(self):
        # https://www.acas.org.uk/part-time-workers: "Pro rata means in proportion to hours worked"
        facts = {"works": "mon,tue,wed", "included_in": "28", "has_off": "all"}
        for given, question in ((None, "same_length"), ("no", "day_hours")):
            with self.subTest(given), self.assertRaises(NeedFacts) as caught:
                sums(same_length=given, **facts)
            self.assertEqual(caught.exception.questions, [b.ASK[question]])
        self.assertEqual(sums(works="mon", same_length=None, included_in="28", has_off="all")["result"]["left_to_book"], F("0.6"))  # one day a week: nothing to ask
        out = sums(works="mon,tue", same_length=None)
        self.assertIn("6 fall on their working days", out["answer"])
        self.assertNotIn("share", out["result"])
        self.assertIn("same length", out["result"]["ask"])
        for facts, words in (({"same_length": "no", "days_per_week": "2.5", "included_in": "28"}, "calculate-your-holiday-entitlement"), ({"day_hours": "mon=8,tue=4", "same_length": "yes"}, "Which is right"),
                             ({"day_hours": "mon=8,tue"}, "each working day and its hours"), ({"day_hours": "mon=8,tue=4", "works": "mon,wed"}, "must be the days they work"), ({"day_hours": "mon=25"}, "no more than 24")):
            with self.subTest(facts), self.assertRaisesRegex(Refuse, words):
                sums(**facts)

    def test_which_ones_they_have_off_matters_when_the_hours_differ(self):
        facts = {"leave_year_start": "2026-01-01", "day_hours": "mon=8,wed=4,fri=6", "included_in": "28"}
        with self.assertRaisesRegex(NeedFacts, "Which of these bank holidays"):
            sums(has_off="2", **facts)
        self.assertEqual(sums(has_off="2026-12-25,2026-05-04", **facts)["result"]["left_to_book"], F("86.8"))
        with self.assertRaisesRegex(Refuse, "isn't a bank holiday on one of their working days"):
            sums(has_off="2026-12-26", **facts)

    def test_being_closed_is_not_enough_to_take_it_from_their_holiday(self):
        # https://www.acas.org.uk/checking-holiday-entitlement/bank-holidays-and-christmas: "make this clear in the employment contract" or
        # "give the workers notice", at least twice as many days before
        out = sums(works="mon,tue", included_in="28", has_off="all")
        self.assertTrue(out["check"][0].startswith("BEFORE TAKING THEM OFF THEIR HOLIDAY"))
        self.assertIn("if those come out of their holiday", out["answer"])
        self.assertIn("bank-holidays-and-christmas", as_text(out, b.HEADS))
        self.assertFalse(any("BEFORE TAKING" in c for c in sums(works="mon,tue", included_in="28", has_off="none")["check"]))


if __name__ == "__main__":
    unittest.main()
