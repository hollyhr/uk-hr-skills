"""Checks on every dated rule. Run from the sums folder: python3 -m unittest discover tests"""
import os
import sys
import unittest
from datetime import timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from common import NEWEST, Refuse, Rulebook, day, load_rules  # noqa: E402

FILES = sorted("%s/%s" % (folder, f[:-5]) for folder in ("rates", "govuk-data")
               for f in os.listdir(os.path.join(HERE, "..", folder)) if f.endswith(".json"))


class EveryRule(unittest.TestCase):
    def each(self):
        for file in FILES:
            for name, versions in load_rules(file).items():
                for index, rule in enumerate(versions):
                    yield name, versions, index, rule

    def test_dated_and_from_an_official_page(self):
        for _, _, _, rule in self.each():
            with self.subTest(rule["says"][:70]):
                self.assertRegex(rule["source"], r"^https://(www\.gov\.uk|webarchive\.nationalarchives\.gov\.uk/ukgwa/\d+/https://www\.gov\.uk|www\.acas\.org\.uk|www\.legislation\.gov\.uk|www\.hse\.gov\.uk|www\.thepensionsregulator\.gov\.uk|ico\.org\.uk)/")
                self.assertLess(rule["read_on"], rule["use_until"])
                self.assertTrue(rule["where"] and rule["says"] and rule["source_title"])

    def test_versions_follow_on_with_no_gap_or_overlap(self):
        for _, versions, index, rule in self.each():
            with self.subTest(rule["says"][:70]):
                if index + 1 < len(versions):
                    self.assertEqual(day(rule["in_force_to"], "x") + timedelta(days=1), day(versions[index + 1]["in_force_from"], "x"))

    def test_its_last_day_of_use_works_and_the_day_after_refuses(self):
        for name, versions, _, rule in self.each():
            with self.subTest(rule["says"][:70]):
                last, on = day(rule["use_until"], "x"), day(rule["in_force_from"], "x")
                self.assertIs(Rulebook(last, {name: versions}).get(name, on), rule)
                with self.assertRaisesRegex(Refuse, "(?s)may not be used after.*" + NEWEST):
                    Rulebook(last + timedelta(days=1), {name: versions}).get(name, on)

    def test_the_first_and_last_day_it_covers(self):
        for name, versions, index, rule in self.each():
            with self.subTest(rule["says"][:70]):
                book = Rulebook(day(rule["read_on"], "x"), {name: versions})
                first = day(rule["in_force_from"], "x")
                self.assertIs(book.get(name, first), rule)
                if index == 0:
                    with self.assertRaisesRegex(Refuse, "starts with"):
                        book.get(name, first - timedelta(days=1))
                else:
                    self.assertIs(book.get(name, first - timedelta(days=1)), versions[index - 1])
                last = day(rule.get("in_force_to") or rule["use_until"], "x")
                self.assertIs(book.get(name, last), rule)
                if index == len(versions) - 1:
                    with self.assertRaisesRegex(Refuse, "(?s)no checked rule here for.*" + NEWEST):
                        book.get(name, last + timedelta(days=1))


if __name__ == "__main__":
    unittest.main()
