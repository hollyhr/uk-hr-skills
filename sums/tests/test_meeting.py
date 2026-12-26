"""Tests for the meeting notes. Run from the sums folder: python3 -m unittest discover tests"""
import os
import sys
import unittest
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import meeting as m  # noqa: E402
from common import NeedFacts, Refuse, as_text  # noqa: E402

TODAY = date(2026, 12, 26)


def notes(kind="probation", today=TODAY, **facts):
    base = {"kind": kind, "nation": "england", "on": "2027-02-08"}
    if kind == "probation":
        base.update(started="2026-09-14", probation_ends="2027-03-13")
    return as_text(m.work_out(dict(base, **facts), today=today), m.HEADS)


class Meetings(unittest.TestCase):
    def test_each_kind_has_every_part(self):
        for kind in m.KINDS:
            with self.subTest(kind):
                for _, title in m.PARTS:
                    self.assertIn("\n%s\n" % title, notes(kind))

    def test_the_six_month_date(self):
        self.assertIn("They complete 6 months in the job on 13 March 2027", notes())
        self.assertIn("They completed 6 months in the job on 28 February 2027", notes(started="2026-08-31", on="2027-02-28"))
        self.assertIn("They complete 6 months in the job on 30 April 2027", notes(started="2026-10-31"))  # there's no 31 April
        self.assertIn("They complete 6 months in the job on 28 February 2027", notes(started="2026-09-01"))

    def test_when_protection_starts_for_each_person(self):
        # https://www.acas.org.uk/dismissals/law-changes: for jobs that end from 1 January 2027
        self.assertIn("completed 6 months in the job on 30 September 2026, before the rules changed. So for them, protection from unfair dismissal started on 1 January 2027",
                      notes("one-to-one", on="2027-01-01", started="2026-03-31"))
        self.assertIn("completed 6 months in the job on 31 December 2026, before", notes("one-to-one", started="2026-07-01"))
        self.assertIn("complete 6 months in the job on 13 March 2027. That's when protection", notes("one-to-one", started="2026-09-14"))
        self.assertIn("completed 2 years in the job on 1 March 2022, so their protection from unfair dismissal started then, before the rules changed", notes("one-to-one", started="2020-03-02"))
        self.assertIn("complete 2 years in the job on 31 December 2026", notes("one-to-one", on="2026-12-30", started="2025-01-01"))

    def test_a_meeting_before_the_notes_were_read(self):
        with self.assertRaisesRegex(Refuse, "read on 26 December 2026"):
            notes(on="2026-12-25")

    def test_the_change_on_1_january_names_its_page(self):
        self.assertIn("Dismissals: law changes: https", notes(on="2026-12-31"))

    def test_the_dismissal_rule_either_side_of_1_january_2027(self):
        before, after = notes(on="2026-12-31"), notes(on="2027-01-01")
        self.assertIn("after 2 years", before)
        self.assertIn("The unfair dismissal rule changes on 1 January 2027", before)
        self.assertNotIn("2 years", after)
        self.assertIn("in the job 6 months, counted from their first day", after)

    def test_probation_that_has_already_ended(self):
        self.assertIn("they may already have passed", notes(probation_ends="2027-02-01", today=date(2027, 2, 2)))
        self.assertIn("confirmed before then", notes(probation_ends="2027-02-08"))

    def test_probation_that_ends_before_the_meeting_but_not_yet(self):
        """Acas: an extension must be confirmed before the original probation ends. https://www.acas.org.uk/probation-periods/extension"""
        for today, still_time in ((date(2026, 12, 26), True), (date(2026, 12, 31), True), (date(2027, 1, 1), False)):
            with self.subTest(today):
                got = notes(on="2027-01-20", started="2026-10-01", probation_ends="2026-12-31", today=today)
                self.assertEqual("don't leave it until the meeting" in got, still_time)
                self.assertEqual("may already have passed" in got, not still_time)

    def test_asks_and_refuses(self):
        with self.assertRaises(NeedFacts) as caught:
            m.work_out({"kind": "probation"}, today=TODAY)
        self.assertEqual(len(caught.exception.questions), 3)
        for facts, words in (({"kind": "disciplinary"}, "must be one of"), ({"nation": "northern-ireland"}, "lra.org.uk"),
                             ({"started": "2027-03-01"}, "after the meeting"), ({"probation_ends": "2026-09-01"}, "before they've started")):
            with self.subTest(facts), self.assertRaisesRegex(Refuse, words):
                notes(**facts)


if __name__ == "__main__":
    unittest.main()
