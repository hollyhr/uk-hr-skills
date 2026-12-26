"""Tests for the sick pay sums. Run from the sums folder: python3 -m unittest discover tests"""
import json
import os
import sys
import unittest
from datetime import date, timedelta
from fractions import Fraction as F

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import sick_pay as s  # noqa: E402
from common import NeedFacts, Refuse, as_text  # noqa: E402

TODAY = date(2026, 12, 26)
WEEK = "mon,tue,wed,thu,fri"
with open(os.path.join(HERE, "..", "govuk-examples", "sick-pay.json"), encoding="utf-8") as handle:
    GOVUK = json.load(handle)


def pay(first, last, works=WEEK, average="185", earlier=("none",), **more):
    f = {"nation": "england", "first_day": first, "last_day": last, "works": works, "weekly_earnings": average, "earlier": list(earlier)}
    return s.work_out(dict(f, **more), today=TODAY)


def total(*args, **more):
    return pay(*args, **more)["result"]["total"]


class GovUk(unittest.TestCase):
    def test_every_amount_in_the_2026_to_2027_table(self):
        # Sunday 7 to Saturday 13 June 2026: sick from the Sunday until enough of their working days have passed.
        for works, amounts in GOVUK["tables"]["2026-to-2027"]["amounts"].items():
            days = (["sun"] + list(s.DAYS[:6]))[:int(works)]
            for sick, amount in amounts.items():
                with self.subTest(works=works, sick=sick):
                    last = date(2026, 6, 7) + timedelta(days=int(sick) - 1)
                    self.assertEqual(total("2026-06-07", last.isoformat(), ",".join(days)), F(amount))

    def test_every_amount_in_the_2025_to_2026_table(self):
        # The same, after a week off that uses up the 3 waiting days and more.
        for works, amounts in GOVUK["tables"]["2025-to-2026"]["amounts"].items():
            days = (["sun"] + list(s.DAYS[:6]))[:int(works)]
            for sick, amount in amounts.items():
                with self.subTest(works=works, sick=sick):
                    start = date(2025, 11, 2)
                    last = start + timedelta(days=28 + int(sick) - 1)
                    out = pay(start.isoformat(), last.isoformat(), ",".join(days))
                    before = pay(start.isoformat(), (start + timedelta(days=27)).isoformat(), ",".join(days))
                    self.assertEqual(out["result"]["total"] - before["result"]["total"], F(amount))

    def test_the_examples(self):
        for e in GOVUK["examples"]:
            with self.subTest(e["earnings"] + "/" + str(e["works"])):
                last = date(2026, 6, 1) + timedelta(days=e["sick"] - 1)
                ours = total("2026-06-01", last.isoformat(), ",".join(s.DAYS[:e["works"]]), e["earnings"])
                self.assertEqual(ours, F("82.17") if "note" in e else F(e["pay"]))

    def test_average_earnings_from_a_total(self):
        base = {"weekly_earnings": None, "normal_paydays": "yes"}
        # GOV.UK: weeks divide by 8; months are times 12, over 52; 17 days are over 17, times 7.
        for more, weekly in (({"earnings": "1160", "over_weeks": "8"}, F(145)), ({"earnings": "1300", "over_months": "2"}, F(150)),
                              ({"earnings": "340", "over_days": "17", "new_employee": "yes"}, F(140))):
            with self.subTest(more):
                self.assertEqual(pay("2026-06-01", "2026-06-05", **dict(base, **more))["result"]["weekly_rate"], weekly * F("0.8"))


    def test_less_than_8_weeks_pay_is_only_for_someone_new(self):
        for short in ({"over_weeks": "1"}, {"over_weeks": "7"}, {"over_months": "1"}, {"over_days": "55"}):
            for paydays in ({}, {"normal_paydays": "yes"}):
                with self.subTest((short, paydays)), self.assertRaisesRegex(NeedFacts, "less than 8 weeks"):
                    pay("2026-06-01", "2026-06-05", weekly_earnings=None, earnings="100", **dict(short, **paydays))


# https://www.gov.uk/guidance/statutory-sick-pay-manually-calculate-your-employees-payments, read on 26 December 2026
class Earnings(unittest.TestCase):
    def of(self, **more):
        return pay("2026-06-01", "2026-06-05", weekly_earnings=None, **more)["result"]["total"]

    def test_someone_new_goes_by_the_days_covered(self):
        # "dividing the earnings ... by the number of days in the relevant period" and times 7: £600 over 30 days is £140 a week
        new = {"new_employee": "yes", "normal_paydays": "yes"}
        self.assertEqual(self.of(earnings="600", over_days="30", **new), 112)
        # "exact number of weeks pay": £560 for the 28 days of February is four weeks, so £140 a week
        self.assertEqual(self.of(earnings="560", over_days="28", **new), 112)
        self.assertEqual(self.of(earnings="560", over_weeks="4", **new), 112)
        with self.assertRaisesRegex(NeedFacts, "How many calendar days"):
            self.of(earnings="600", over_months="1", **new)

    def test_a_payment_that_was_early_or_late(self):
        # HMRC's own example: two weeks' holiday pay paid in advance leaves 6 weeks' wages in the 8 weeks, so divide by 6
        self.assertEqual(self.of(earnings="600", over_weeks="8", normal_paydays="no", wages_weeks="6"), 80)
        with self.assertRaisesRegex(NeedFacts, "normal payday"):
            self.of(earnings="600", over_weeks="8")
        with self.assertRaisesRegex(NeedFacts, "how many weeks' wages"):
            self.of(earnings="600", over_weeks="8", normal_paydays="no")
        with self.assertRaisesRegex(Refuse, "worked out differently"):
            self.of(earnings="2600", over_months="2", normal_paydays="no")
        with self.assertRaisesRegex(Refuse, "only for when"):
            self.of(earnings="600", over_weeks="8", normal_paydays="yes", wages_weeks="6")

    def test_a_length_that_would_give_a_slightly_different_figure(self):
        for length in ({"over_days": "61"}, {"over_weeks": "8.7"}, {"over_months": "2.5"}):
            with self.subTest(length), self.assertRaises(Refuse):
                self.of(earnings="3700", normal_paydays="yes", **length)


class TheRightEightWeeks(unittest.TestCase):
    def test_pay_from_before_the_eight_weeks(self):
        # https://www.gov.uk/guidance/statutory-sick-pay-manually-calculate-your-employees-payments: £1,440 over 12 weeks was £1,280 in the last 8.
        # Shared over 12 it would pay £96. The right 8 weeks pay £123.25.
        for facts in ({"earnings": "1440", "over_weeks": "12"}, {"earnings": "1440", "over_weeks": "9"}, {"earnings": "44400", "over_months": "12"}, {"earnings": "1900", "over_months": "3"}):
            with self.subTest(facts), self.assertRaisesRegex(NeedFacts, "covers too long"):
                pay("2026-12-28", "2026-12-28", works="mon", average=None, normal_paydays="yes", **facts)
        self.assertEqual(total("2026-12-28", "2026-12-28", works="mon", average=None, earnings="1,280", over_weeks="8", normal_paydays="yes"), F("123.25"))

    def test_a_payroll_mistake_gets_one_line(self):
        checks = pay("2026-12-28", "2026-12-28", average=None, earnings="960", over_weeks="8", normal_paydays="yes")["check"]
        self.assertEqual(sum("payroll mistake" in c for c in checks), 1)


class NoWorkDoneYet(unittest.TestCase):
    """https://www.gov.uk/employers-sick-pay/eligibility-and-form-ssp1: they must "have done some work under their contract" """

    def test_it_asks_someone_who_has_not_been_paid(self):
        for facts in ({"contract_monthly_pay": "1350"}, {"contract_weekly_pay": "300"}, {"weekly_earnings": "300", "new_employee": "yes"}):
            with self.subTest(facts), self.assertRaisesRegex(NeedFacts, "any work for this employer yet"):
                pay("2026-12-29", "2026-12-30", works="tue,wed", **dict({"average": None}, **facts))

    def test_nothing_is_due_and_the_form_is(self):
        out = pay("2026-12-29", "2026-12-30", works="tue,wed", average=None, contract_monthly_pay="1350", worked="no")
        self.assertEqual(out["result"]["total"], 0)
        self.assertIn("No Statutory Sick Pay is due", out["answer"])
        self.assertTrue(any("SSP1 within 7 days" in c for c in out["check"]))
        self.assertEqual(total("2026-12-29", "2026-12-30", works="tue,wed", average=None, contract_weekly_pay="300", worked="yes"), F("123.25"))


class SomeoneNew(unittest.TestCase):
    """https://www.gov.uk/guidance/statutory-sick-pay-manually-calculate-your-employees-payments: "New employees who have not had 8 weeks earnings yet" """
    new = {"average": None, "new_employee": "yes", "normal_paydays": "yes"}

    def test_a_first_monthly_payday_nearly_two_months_in(self):
        # 1,140 over 57 days is 140 a week, and 80% of that is 112
        self.assertEqual(total("2026-06-01", "2026-06-05", earnings="1140", over_days="57", **self.new), F(112))

    def test_part_of_a_first_month_is_never_two_months(self):
        # Started 20 April, paid £200 then £600: 42 days, so 133.33 a week. As two months it would be 92.31.
        with self.assertRaisesRegex(NeedFacts, "whole months"):
            pay("2026-06-01", "2026-06-05", earnings="800", over_months="2", **self.new)
        self.assertEqual(total("2026-06-01", "2026-06-05", earnings="800", over_days="42", **self.new), F("106.67"))

    def test_not_paid_anything_yet(self):
        # "When the PIW is before any earnings have been paid, use the employee's contractual earnings"
        for facts in ({"contract_monthly_pay": "600"}, {"contract_yearly_pay": "7200"}):
            facts["worked"] = "yes"
            with self.subTest(facts):  # 600 x 12 / 52 = 138.46 a week, and 80% of that is 110.77
                self.assertEqual(total("2026-06-01", "2026-06-05", average=None, **facts), F("110.77"))
        with self.assertRaisesRegex(Refuse, "one of these"):
            pay("2026-06-01", "2026-06-05", average="140", contract_monthly_pay="600", worked="yes")

    def test_only_whole_days(self):
        for days in ("0.5", "10.5"):
            with self.subTest(days), self.assertRaisesRegex(Refuse, "whole calendar days"):
                total("2026-06-01", "2026-06-05", earnings="100", over_days=days, **self.new)

    def test_an_exact_number_of_weeks(self):
        self.assertEqual(total("2026-05-25", "2026-05-29", earnings="450", over_weeks="3", **self.new), F(120))


class EitherSideOfTheChange(unittest.TestCase):
    def test_the_last_day_of_the_old_rules_and_the_first_of_the_new(self):
        self.assertEqual(total("2026-03-31", "2026-04-02"), 0)                     # 3 days: too short then
        self.assertEqual(total("2026-04-02", "2026-04-05", "thu,fri,sat,sun"), F("29.69"))  # 4 days, 3 of them waiting days
        self.assertEqual(total("2026-04-06", "2026-04-06"), F("24.65"))            # paid from the first day
        self.assertEqual(total("2026-04-06", "2026-04-08", average="100"), 48)    # low earners are paid too

    def test_low_earnings(self):
        self.assertIn("£125.00 a week or more", pay("2026-03-02", "2026-03-13", average="124.99")["answer"])
        self.assertEqual(total("2026-03-02", "2026-03-13", average="125"), F("166.25"))

    def test_sickness_across_the_change_is_refused(self):
        for more in ({"first": "2026-04-05", "last": "2026-04-06"}, {"first": "2026-05-04", "last": "2026-05-05", "earlier": ["2026-03-30:2026-04-05"]}):
            with self.subTest(more), self.assertRaisesRegex(Refuse, "sickness-absences-that-start-before"):
                pay(**more)
        self.assertEqual(total("2026-06-02", "2026-06-02", earlier=["2026-03-30:2026-04-05"]), F("24.65"))  # 57 days apart: not linked

    def test_the_first_and_last_day_with_a_rule(self):
        self.assertEqual(total("2025-04-06", "2025-04-12"), F("47.50"))
        with self.assertRaisesRegex(Refuse, "starts with"):
            pay("2025-04-05", "2025-04-12")
        self.assertEqual(total("2027-04-05", "2027-04-05"), F("24.65"))
        with self.assertRaisesRegex(Refuse, "no checked rule"):
            pay("2027-04-05", "2027-04-06")


class LinkedSpells(unittest.TestCase):
    def test_two_spells_with_no_day_between_are_one(self):
        # https://www.gov.uk/guidance/statutory-sick-pay-manually-calculate-your-employees-payments
        for first, last, earlier in (("2026-03-04", "2026-03-05", "2026-03-02:2026-03-03"), ("2026-04-06", "2026-04-10", "2026-04-03:2026-04-05")):
            with self.subTest(first), self.assertRaisesRegex(Refuse, "one spell: give it as"):
                pay(first, last, earlier=(earlier,))

    def test_56_days_apart_links_and_57_does_not(self):
        for first, words in (("2026-07-01", "Linked with"), ("2026-07-02", "isn't linked")):
            out = pay(first, first, earlier=["2026-05-04:2026-05-05"])
            self.assertIn(words, " ".join(out["working"]))

    def test_old_rules_waiting_days_are_used_once(self):
        # Two waiting days used in the first spell leave one for the second, and one leaves two.
        self.assertEqual(total("2026-03-02", "2026-03-06", earlier=["2026-01-30:2026-02-03"], works="mon,tue,wed"), F("79.17"))
        self.assertEqual(total("2026-03-02", "2026-03-06", earlier=["2026-01-31:2026-02-03"], works="mon,wed,thu"), F("39.59"))

    def test_28_weeks_and_no_more(self):
        out = pay("2026-06-01", "2027-01-15")
        self.assertEqual((out["result"]["days_paid"], out["result"]["total"]), (140, 28 * F("123.25")))
        # https://www.gov.uk/employers-sick-pay/eligibility-and-form-ssp1: used up is not "near", and SSP1 is due by the 23rd week
        self.assertTrue(any("They've reached the 28-week limit" in c for c in out["check"]))
        spent = pay("2026-06-01", "2026-12-11")
        self.assertEqual(spent["result"]["days_paid"], 140)
        self.assertTrue(any("28 weeks are now used up" in c for c in spent["check"]))
        near = pay("2026-06-01", "2026-12-04")
        self.assertTrue(any("5 paid days left of the 28 weeks" in c for c in near["check"]), near["check"])
        self.assertFalse(any("28 weeks" in c for c in pay("2026-06-01", "2026-10-23")["check"]))
        out = pay("2026-12-21", "2027-01-08", earlier=["2026-04-20:2026-10-30"])
        self.assertEqual((out["result"]["days_paid"], out["result"]["days_off"]), (0, 15))


class AsksAndRefuses(unittest.TestCase):
    def test_what_it_asks(self):
        with self.assertRaises(NeedFacts) as caught:
            s.work_out({}, today=TODAY)
        self.assertEqual(len(caught.exception.questions), 6)

    def test_refusals(self):
        for more, words in (({"nation": "northern-ireland"}, "nidirect"), ({"works": "weekdays"}, "days of the week"), ({"average": "0"}, "can mean two things"), ({"earlier": ["none", "2026-05-01:2026-05-02"]}, "both none and"), ({"new_employee": "maybe"}, "yes or no"),
                            ({"earlier": ["2026-05-30:2026-06-02"]}, "overlap"), ({"earlier": ["2026-07-01:2026-07-02"]}, "must end before"),
                            ({"last": "2026-05-01"}, "before the first day")):
            with self.subTest(more), self.assertRaisesRegex(Refuse, words):
                pay(**dict({"first": "2026-06-01", "last": "2026-06-05"}, **more))

    def test_an_average_is_never_mistaken_for_a_total(self):
        # The official page shares a total over its weeks. £1,000 over 8 weeks is £125 a week, not £1,000.
        for more in ({"over_weeks": "8"}, {"over_months": "2"}, {"over_days": "14"}, {"normal_paydays": "no", "wages_weeks": "9"}, {"normal_paydays": "no"}):
            with self.subTest(more), self.assertRaisesRegex(Refuse, "only goes? with --earnings"):
                pay("2026-06-01", "2026-06-05", average="1000", **more)

    def test_too_little_earned_is_not_28_weeks_used_up(self):
        # https://www.gov.uk/employers-sick-pay/eligibility-and-form-ssp1: SSP1 within 7 days if they don't qualify
        words = as_text(pay("2025-04-06", "2025-11-30", average="100"), s.HEADS)
        self.assertIn("within 7 days of their first day off sick", words)
        self.assertNotIn("28-week limit", words)
        self.assertNotIn("used up", words)

    def test_it_says_which_spell_the_earnings_come_before(self):
        for earlier, words in (("2026-03-16:2026-03-17", "from before this one, 4 May 2026"), ("2026-04-20:2026-04-22", "from before the first one, 20 April 2026")):
            with self.subTest(earlier):
                self.assertIn(words, " ".join(pay("2026-05-04", "2026-05-08", earlier=[earlier])["check"]))

    def test_nothing_earned_says_what_it_can_mean(self):
        with self.assertRaisesRegex(Refuse, "form SSP1 within 7 days"):
            pay("2026-06-01", "2026-06-05", average="0")

    def test_a_short_spell_under_the_old_rules_does_not_link(self):
        # Before 6 April 2026 a spell needed 4 days in a row, so 2 days in March is nothing to link to.
        self.assertEqual(total("2026-04-13", "2026-04-17", average="300", earlier=["2026-03-16:2026-03-17"]), F("123.25"))
        for earlier in ("2026-03-16:2026-03-19", "2026-04-04:2026-04-06"):
            with self.subTest(earlier), self.assertRaisesRegex(Refuse, "6 April 2026"):
                pay("2026-04-13", "2026-04-17", average="300", earlier=[earlier])

    def test_days_they_do_not_work(self):
        self.assertIn("none of those days", pay("2026-06-06", "2026-06-07")["answer"])

    def test_only_off_on_a_day_they_do_not_work_needs_no_more_questions(self):
        # https://www.gov.uk/guidance/statutory-sick-pay-manually-calculate-your-employees-payments: "You only need to pay SSP for qualifying days"
        facts = {"first_day": "2026-05-10", "last_day": "2026-05-10", "works": "sat"}
        out = s.work_out(facts, today=TODAY)
        self.assertEqual(out["result"]["total"], 0)
        self.assertIn("No Statutory Sick Pay is due", out["answer"])
        for more in ({"last_day": "2026-05-16"}, {"first_day": "2026-05-09"}):  # a Saturday is in there
            with self.subTest(more), self.assertRaises(NeedFacts):
                s.work_out(dict(facts, **more), today=TODAY)
        with self.assertRaisesRegex(Refuse, "nidirect"):
            s.work_out(dict(facts, nation="northern-ireland"), today=TODAY)

    def test_earnings_are_what_national_insurance_is_due_on(self):
        # The same page: "all earnings on which Class 1 National Insurance contributions are due, or would be due"
        self.assertRegex(s.ASK["earnings"], "National Insurance.*not expenses")
        for facts in ({}, {"average": None, "earnings": "3700", "over_months": "2", "normal_paydays": "yes"}):
            self.assertTrue(any("National Insurance is due on" in c and "expenses" in c for c in pay("2026-06-01", "2026-06-05", **facts)["check"]))


class ComingUpTo28Weeks(unittest.TestCase):
    """https://www.gov.uk/employers-sick-pay/eligibility-and-form-ssp1: SSP1 "on or before the beginning of the 23rd week, if their SSP is
    expected to end before their sickness does"."""

    def ask(self, **facts):
        return s.work_out(dict(facts, near_28_weeks="yes"), today=TODAY)

    def test_it_answers_with_no_facts_at_all(self):
        out = self.ask()
        self.assertIn("form SSP1 on or before the start of their 23rd week", out["answer"])
        self.assertIn("first full day they were off sick", out["result"]["ask"])

    def test_the_dates_agree_with_the_sick_pay_sum(self):
        out = self.ask(first_day="2026-08-03", earlier=["none"])
        self.assertEqual((out["result"]["send_by"], out["result"]["last_day"]), (date(2027, 1, 4), date(2027, 2, 14)))
        for first in ("2026-08-03", "2026-07-01", "2026-06-06"):
            got = self.ask(first_day=first, earlier=["none"])["result"]
            self.assertEqual(pay(first, got["last_day"].isoformat())["result"]["days_paid"], 140)
            self.assertEqual(pay(first, (got["send_by"] - timedelta(days=1)).isoformat())["result"]["days_paid"], 22 * 5)
        self.assertIn("now: it was due by 2 November 2026", self.ask(first_day="2026-06-01", earlier=["none"])["answer"])

    def test_no_dates_when_they_could_be_wrong(self):
        for facts, words in (({"first_day": "2026-03-01", "earlier": ["none"]}, "before the rules changed"), ({"first_day": "2026-08-03", "earlier": ["2026-07-01:2026-07-03"]}, "come sooner"),
                             ({"first_day": "2026-08-03"}, "off sick at all in the 8 weeks before")):
            with self.subTest(facts):
                out = self.ask(**facts)
                self.assertIn(words, " ".join(out["check"]))
                self.assertNotIn("send_by", out["result"])
        for facts, words in (({"nation": "northern-ireland"}, "nidirect"), ({"first_day": "2027-08-03"}, "in the future")):
            with self.subTest(facts), self.assertRaisesRegex(Refuse, words):
                self.ask(**facts)


if __name__ == "__main__":
    unittest.main()
