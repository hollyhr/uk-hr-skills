"""Tests for the first employee checklist. Run from the sums folder: python3 -m unittest discover tests"""
import os
import sys
import unittest
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import first_employee as e  # noqa: E402
from common import Refuse, as_text  # noqa: E402

TODAY = date(2026, 12, 26)


def plan(today=TODAY, **facts):
    base = {"nation": "england", "start": "2027-01-11", "first_payday": "2027-01-29", "age": "21-or-over"}
    base.update({"18-to-20": {"turns_21": "no"}, "under-18": {"turns_18": "no"}}.get(facts.get("age"), {}))
    return e.work_out(dict(base, **facts), today=today)


def dates(out):
    return {t["task"]: (t["earliest"], t["by"]) for t in out["result"]["tasks"]}


class Dates(unittest.TestCase):
    def test_each_deadline(self):
        got = dates(plan())
        self.assertEqual(got["right-to-work"][1], date(2027, 1, 10))
        self.assertEqual(got["register"], (date(2026, 11, 29), date(2027, 1, 28)))
        self.assertEqual((got["statement"][1], got["insurance"][1]), (date(2027, 1, 11),) * 2)
        self.assertEqual(got["tell-hmrc"][1], date(2027, 1, 29))
        self.assertEqual(got["pension-letter"][1], date(2027, 2, 21))   # 6 weeks
        self.assertEqual(got["wider-statement"][1], date(2027, 3, 10))  # 2 months

    def test_pay_that_is_not_a_whole_penny(self):
        out = plan(hourly_pay="12.705")
        lines = " ".join(line for section in out["sections"] for line in section["lines"])
        self.assertIn("£12.705 is BELOW THE MINIMUM WAGE by £0.005 an hour", lines)

    def test_a_salary_is_not_an_hourly_rate(self):
        with self.assertRaisesRegex(Refuse, "divide it by the hours"):
            plan(hourly_pay="25000")

    def test_a_limited_company_is_told_about_insurance_for_family(self):
        # HSE leaflet HSE40: the family exemption "does not apply to family businesses which are incorporated as limited companies".
        self.assertIn("a limited company needs it even then", as_text(plan(), e.HEADS))

    def test_the_pension_declaration_is_never_later_than_the_regulator_says(self):
        # The Pensions Regulator's own timeline tool, asked on 26 December 2026. Where its date is later than ours,
        # ours falls on a weekend and theirs is the next Monday.
        for start, theirs in (("2026-08-01", (2026, 12, 31)), ("2026-10-01", (2027, 3, 1)), ("2026-10-15", (2027, 3, 15)),
                              ("2026-10-31", (2027, 3, 30)), ("2027-01-04", (2027, 6, 3)), ("2026-09-01", (2027, 2, 1))):
            with self.subTest(start):
                ours, theirs = dates(plan(start=start, first_payday=start))["pension-declare"][1], date(*theirs)
                self.assertTrue(ours == theirs or (ours.weekday() > 4 and 0 < (theirs - ours).days < 3), (ours, theirs))

    def test_someone_new_gets_the_union_statement_once_in_a_year(self):
        """Acas, duty to inform workers: "They do not need it again within the same year."
        https://www.acas.org.uk/duty-to-inform-workers-of-their-right-to-join-a-trade-union"""
        self.assertIn("Someone new doesn't need it again in the same year", as_text(plan(), e.HEADS))

    def test_the_union_statement_starts_on_1_january_2027(self):
        for start, by in (("2026-12-31", date(2027, 4, 5)), ("2027-01-01", date(2027, 1, 1))):
            with self.subTest(start):
                self.assertEqual(dates(plan(start=start, first_payday="2027-01-29"))["union-statement"][1], by)

    def test_what_has_passed_is_marked(self):
        out = plan(today=date(2027, 1, 12))
        self.assertEqual(out["result"]["late"], 11)
        self.assertIn("THE DATE HAS PASSED (11 January 2027)", as_text(out, e.HEADS))
        self.assertEqual(plan()["result"]["late"], 0)


class MinimumWage(unittest.TestCase):
    def test_every_rate_either_side_of_1_april(self):
        # https://www.gov.uk/national-minimum-wage-rates, read on 26 December 2026
        for start, rates in (("2026-04-06", ("12.71", "10.85", "8.00", "8.00")),
                             ("2027-03-31", ("12.71", "10.85", "8.00", "8.00")), ("2027-04-01", ("13.21", "11.27", "8.31", "8.31"))):
            for age, rate in zip(e.AGES, rates):
                with self.subTest((start, age)):
                    self.assertIn("£%s an hour at least" % rate, plan(start=start, first_payday="2027-04-30", age=age)["sections"][0]["lines"][0])

    def test_pay_that_is_too_low_now_or_soon(self):
        self.assertIn("BELOW THE MINIMUM WAGE", plan(hourly_pay="12.70")["answer"])
        out = plan(hourly_pay="12.71")
        self.assertFalse(out["result"]["below_minimum_wage"])
        self.assertTrue(any("too low from the first pay period that starts on or after 1 April 2027" in line for line in out["sections"][0]["lines"]))
        self.assertTrue(any("first day of each pay period" in line for line in out["sections"][0]["lines"]))
        self.assertFalse(any("too low" in line for line in plan(hourly_pay="13.21")["sections"][0]["lines"]))


    def test_a_new_starter_gets_the_new_rate_from_their_first_day(self):
        # HMRC, https://www.gov.uk/hmrc-internal-manuals/national-minimum-wage-manual/nmwm09020: a new worker's first pay period starts
        # when their contract does. So nobody who starts on or after 1 April 2027 can be paid the old rate.
        for start in ("2027-04-01", "2027-04-05", "2027-04-30"):
            out = plan(start=start, first_payday="2027-04-30", hourly_pay="12.71")
            text = " ".join(out["sections"][0]["lines"])
            self.assertIn("£12.71 is BELOW THE MINIMUM WAGE by £0.50 an hour", text)
            self.assertIn("first pay period starts on their first day", text)
            for doubt in ("unless", "began before", "£12.71 an hour is the minimum"):
                self.assertNotIn(doubt, text)

    def test_a_birthday_in_the_first_year(self):
        # HMRC, https://www.gov.uk/hmrc-internal-manuals/national-minimum-wage-manual/nmwm03110: from the first pay period on or after it
        text = " ".join(plan(age="18-to-20", turns_21="yes", hourly_pay="11")["sections"][0]["lines"])
        self.assertIn("After they turn 21: £12.71 an hour, or £13.21 if that's from 1 April 2027", text)
        self.assertIn("£11.00 will be too low from the first pay period that starts on or after the day they turn 21", text)
        self.assertIn("After they turn 18: £10.85", " ".join(plan(age="under-18", turns_18="yes")["sections"][0]["lines"]))
        self.assertNotIn("After they turn", " ".join(plan(age="18-to-20")["sections"][0]["lines"]))
        self.assertIn("After that they get the rate for their age", " ".join(plan(age="apprentice")["sections"][0]["lines"]))
        # https://www.gov.uk/national-minimum-wage-rates: "at least school leaving age to get the National Minimum Wage"
        self.assertIn("starts at school leaving age", " ".join(plan(age="under-18")["sections"][0]["lines"]))
        for age, birthday in (("18-to-20", "21"), ("under-18", "18")):
            out = plan(age=age, **{"turns_" + birthday: None})  # not known: both rates, and the question
            self.assertRegex(" ".join(out["result"]["ask"]), "turn %s in their first year.*never a date" % birthday)
            self.assertIn("After they turn %s" % birthday, " ".join(out["sections"][0]["lines"]))
        for facts in ({"turns_21": "yes"}, {"age": "18-to-20", "turns_18": "yes"}, {"age": "18-to-20", "turns_21": "15 February"}):
            with self.subTest(facts), self.assertRaises(Refuse):
                plan(**facts)


class PayAfterABirthday(unittest.TestCase):
    def test_pay_that_is_only_too_low_once_both_have_happened(self):
        # https://www.gov.uk/national-minimum-wage-rates: 13.21 at 21 and 11.27 at 18, from 1 April 2027
        for age, turns, pay_, birthday in (("18-to-20", "turns_21", "13.00", "21"), ("under-18", "turns_18", "11.00", "18")):
            lines = " ".join(plan(age=age, hourly_pay=pay_, start="2027-01-11", first_payday="2027-01-29", **{turns: "yes"})["sections"][0]["lines"])
            self.assertIn("will be too low once they've turned %s and it's 1 April 2027 or later" % birthday, lines)
        self.assertNotIn("too low", " ".join(plan(age="18-to-20", hourly_pay="13.21", turns_21="yes")["sections"][0]["lines"]))

    def test_a_shortfall_under_a_penny_is_not_nothing(self):
        self.assertIn("BELOW THE MINIMUM WAGE by a fraction of a penny", " ".join(plan(hourly_pay="12.70999")["sections"][0]["lines"]))


class WhereEachTaskGoes(unittest.TestCase):
    def section(self, task_words, **facts):
        return next(s["title"] for s in plan(**facts)["sections"] for line in s["lines"] if task_words in line)

    def test_training_they_must_do_is_a_day_one_detail(self):
        # https://www.gov.uk/employment-contracts-and-conditions/written-statement-of-employment-particulars
        self.assertEqual(self.section("any training they must do"), "BY THEIR FIRST DAY")
        self.assertEqual(self.section("any optional training you offer"), "AFTER THAT")

    def test_very_low_pay_and_registering(self):
        # https://www.gov.uk/paye-for-employers: "You must register for PAYE if ... they're paid £96 or more a week", "they've had another job" and so on
        facts = {"nation": "wales", "start": "2027-01-09", "first_payday": "2027-01-30", "age": "under-18", "turns_18": "yes"}

        def line(**changed):
            return next(x for s in e.work_out(dict(facts, **changed), today=date(2026, 12, 26))["sections"] for x in s["lines"] if "Register as an employer" in x)
        self.assertIn("paid £96 or more a week", line())
        self.assertIn("https://www.gov.uk/paye-for-employers", line())
        self.assertIn("still have to keep payroll records", line())
        later = line(start="2027-03-20", first_payday="2027-04-06")  # the next tax year's amount isn't known yet
        self.assertNotIn("£96", later)
        self.assertIn("The amount changes every April", later)

    def test_registering_is_due_by_payday_not_by_the_start(self):
        # https://www.gov.uk/register-employer: "You must register before the first payday", and no more than 2 months ahead
        self.assertEqual(self.section("Register as an employer"), "BY THE FIRST PAYDAY")
        self.assertEqual(self.section("Register as an employer", first_payday="2027-01-11"), "BEFORE THEY START")

    def test_a_late_first_payday_comes_after_the_pension_letter(self):
        # Six weeks from the start, and two months from the start, wherever payday falls: https://www.gov.uk/employment-contracts-and-conditions/written-statement-of-employment-particulars
        late = {"start": "2027-01-04", "first_payday": "2027-03-10"}
        self.assertEqual(self.section("Write to them about", **late), "BY THE FIRST PAYDAY")
        self.assertEqual(self.section("rest of the written", **late), "BY THE FIRST PAYDAY")
        self.assertEqual(self.section("Write to them about"), "AFTER THAT")

    def test_rates_that_are_not_out_yet(self):
        # https://www.gov.uk/national-minimum-wage-rates has rates up to 31 March 2028
        self.assertIn("change again on 1 April 2028", as_text(plan(start="2028-03-27", first_payday="2028-04-28"), e.HEADS))
        self.assertNotIn("change again", as_text(plan(), e.HEADS))

    def test_paying_hmrc(self):
        # https://www.gov.uk/pay-paye-tax: the 22nd of the next tax month. Tax months run from the 6th to the 5th.
        for payday, by in (("2027-01-29", date(2027, 2, 22)), ("2027-02-05", date(2027, 2, 22)), ("2027-02-06", date(2027, 3, 22)), ("2027-12-31", date(2028, 1, 22))):
            with self.subTest(payday):
                self.assertEqual(e.pay_hmrc_by(e.day(payday, "x")), by)

    def test_paying_hmrc_every_3_months(self):
        # https://www.gov.uk/pay-paye-tax: "the 22nd after the end of the quarter", such as 22 July for 6 April to 5 July
        for payday, by in (("2027-03-31", date(2027, 4, 22)), ("2027-04-05", date(2027, 4, 22)), ("2027-04-06", date(2027, 7, 22)), ("2027-07-05", date(2027, 7, 22)),
                           ("2027-07-06", date(2027, 10, 22)), ("2027-01-29", date(2027, 4, 22)), ("2026-12-31", date(2027, 1, 22)), ("2027-01-05", date(2027, 1, 22)),
                           ("2026-10-06", date(2027, 1, 22))):
            with self.subTest(payday):
                self.assertEqual(e.pay_hmrc_quarterly_by(e.day(payday, "x")), by)
        text = as_text(plan(start="2027-03-03", first_payday="2027-03-31"), e.HEADS)
        self.assertIn("By 22 April 2027. Pay HMRC", text)
        self.assertIn("If you pay every 3 months, it's the same date this time.", text)
        self.assertIn("If you pay every 3 months, it's by 22 April 2027.", as_text(plan(first_payday="2027-01-29"), e.HEADS))

    def test_union_details_that_change(self):
        # https://www.acas.org.uk/duty-to-inform-workers-of-their-right-to-join-a-trade-union: "within 1 month of the change taking effect"
        for start in ("2026-12-28", "2027-01-11"):
            line = next(line for s in plan(start=start, first_payday="2027-01-29")["sections"] for line in s["lines"] if "right to join a trade union" in line)
            self.assertIn("within 1 month", line)
        self.assertEqual(self.section("right to join a trade union", start="2026-12-28", first_payday="2027-04-15"), "BY THE FIRST PAYDAY")

    def test_an_apprentice_with_a_birthday(self):
        # https://www.gov.uk/national-minimum-wage-rates: under 19, or 19 and over in the first year of the apprenticeship
        for facts in ({"turns_18": "yes"}, {"turns_21": "yes"}, {"turns_18": "no"}):
            text = " ".join(plan(age="apprentice", hourly_pay="8", **facts)["sections"][0]["lines"])
            self.assertIn("turning 18 or 21 doesn't change it", text)
            self.assertNotIn("too low once", text)
        self.assertIn("£12.71 an hour at least", plan(age="21-or-over", turns_21="no")["sections"][0]["lines"][0])

    def test_the_last_part_is_in_date_order(self):
        lines = plan(start="2026-12-14", first_payday="2026-12-31")["sections"][-1]["lines"]
        got = [next(i for i, line in enumerate(lines) if words in line) for words in ("Pay HMRC", "Write to them about", "rest of the written", "trade union", "Pensions Regulator what")]
        self.assertEqual(got, sorted(got))


class AsksAndRefuses(unittest.TestCase):
    def test_what_it_asks(self):
        self.assertEqual(len(e.work_out({}, today=TODAY)["result"]["ask"]), 4)
        self.assertEqual(plan()["result"]["ask"], [])

    def test_a_missing_fact_never_holds_up_the_rest(self):
        # Every task's own page has the rule without needing a date: https://www.gov.uk/employ-someone
        out = e.work_out({}, today=TODAY)
        text = as_text(out, e.HEADS)
        self.assertEqual(len(out["result"]["tasks"]), len(plan()["result"]["tasks"]))
        for words in ("Before their first day. Check their right to work", "By their first day. Have employers' liability insurance", "By their first day. Give them their written statement",
                      "Before the first payday, and no more than 2 months before it. Register", "By the first payday. Tell HMRC", "Within 6 weeks of their first day. Write to them",
                      "Within 2 months of their first day. Give them the rest", "Within 5 months of their first day. Tell The Pensions Regulator", "£12.71 at 21 or over, £10.85 at 18 to 20",
                      "if that's 1 January 2027 or later. If they start before that, by 5 April 2027"):
            self.assertIn(words, text)
        self.assertNotIn("None", text)
        # What is known is dated, and the same as with every fact.
        full = dates(plan())
        for gone in ("first_payday", "start"):
            got = dates(plan(**{gone: None}))
            dated = {k: v for k, v in got.items() if v[1]}
            self.assertGreater(len(dated), 3)
            self.assertTrue(all(full[k] == v for k, v in dated.items()), dated)

    def test_one_question_gets_one_answer(self):
        def ask(only, **facts):
            return e.work_out(dict(facts, only=only), today=TODAY)
        for only, words, page in (
                ("right-to-work", "Before their first day. Check their right to work", "https://www.gov.uk/check-job-applicant-right-to-work"),
                ("insurance", "By their first day. Have employers' liability insurance", "https://www.gov.uk/employers-liability-insurance"),
                ("written-terms", "By their first day. Give them their written statement", "https://www.gov.uk/employment-contracts-and-conditions/written-statement-of-employment-particulars"),
                ("pension", "from 22 to State Pension age and earn £10,000 a year or more", "https://www.gov.uk/workplace-pensions/joining-a-workplace-pension"),
                ("paye", "Before the first payday, and no more than 2 months before it. Register", "https://www.gov.uk/register-employer")):
            with self.subTest(only):
                out = ask(only)
                self.assertIn(words, out["answer"])
                self.assertIn(page, as_text(out, e.HEADS))
                self.assertNotIn("minimum wage", as_text(out, e.HEADS).lower())
        # https://www.gov.uk/national-minimum-wage-rates: 18 to 20, April 2026
        out = ask("minimum-wage", age="18-to-20", start="2026-05-04", hourly_pay="10", turns_21="no")
        self.assertEqual((out["answer"], out["result"]["ask"]), ("£10.85 an hour at least on 4 May 2026, before tax. The pay is BELOW THE MINIMUM WAGE, so sort that first.", []))
        self.assertEqual(ask("paye", first_payday="2027-01-29")["result"]["ask"], [])
        self.assertIn("£10.00 an hour can't be checked until", as_text(ask("minimum-wage", hourly_pay="10"), e.HEADS))  # never dropped without a word
        with self.assertRaisesRegex(Refuse, "only must be"):
            ask("pensions please")

    def test_who_must_be_put_in_a_pension_is_only_said_for_this_tax_year(self):
        # https://www.gov.uk/workplace-pensions/joining-a-workplace-pension: the amount is looked at every April
        self.assertIn("£10,000", as_text(plan(), e.HEADS))
        self.assertNotIn("£10,000", as_text(plan(start="2027-04-06", first_payday="2027-04-30"), e.HEADS))

    def test_refusals(self):
        for facts, words in (({"nation": "northern-ireland"}, "nibusinessinfo"), ({"first_payday": "2027-01-01"}, "before their first day"),
                             ({"start": "2028-04-01", "first_payday": "2028-04-28"}, "no checked rule"), ({"start": "2026-04-05"}, "starts with"), ({"age": "30"}, "must be one of")):
            with self.subTest(facts), self.assertRaisesRegex(Refuse, words):
                plan(**facts)

    def test_every_task_gives_its_official_page(self):
        for section in plan()["sections"][1:]:
            for line in section["lines"]:
                self.assertRegex(line, r"https://\S+$")


if __name__ == "__main__":
    unittest.main()
