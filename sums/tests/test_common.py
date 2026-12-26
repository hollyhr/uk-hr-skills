"""Tests for the shared numbers. Run from the sums folder: python3 -m unittest discover tests"""
import os
import sys
import unittest
from datetime import date
from fractions import Fraction as F

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from common import Refuse, months_started, number, pounds  # noqa: E402


class Pounds(unittest.TestCase):
    def test_pounds_and_pence(self):
        for value, text in ((F("123.25"), "£123.25"), (F(1234), "£1,234.00"), (F("0.05"), "£0.05")):
            self.assertEqual(pounds(value), text)
        with self.assertRaises(ValueError):
            pounds(F("17.607"))


class Numbers(unittest.TestCase):
    def test_the_way_people_type_them(self):
        for text, value in (("1,600", 1600), ("£1,600", 1600), ("£ 1,234.50", F("1234.5")), ("½", F("0.5")), ("3½", F("3.5")), ("3 ¼", F("3.25")), ("04", 4), (" 22.5 ", F("22.5"))):
            with self.subTest(text):
                self.assertEqual(number(text), value)

    def test_what_could_mean_two_things(self):
        for text in ("7,5", "1,60", "0,600", "1.600,50", "-3", "3 to 4", "1 600", "", "£"):
            with self.subTest(text), self.assertRaises(Refuse):
                number(text)


class MonthsStarted(unittest.TestCase):
    def test_the_end_of_a_short_month(self):
        # Every one is what GOV.UK's own calculator gave on 26 December 2026: checks/results/govuk-calculator.md
        for start, end, months in ((date(2026, 8, 31), date(2027, 2, 28), 6), (date(2026, 8, 29), date(2027, 2, 28), 6), (date(2026, 8, 28), date(2027, 2, 28), 7),
                                   (date(2027, 1, 31), date(2027, 2, 28), 1), (date(2026, 3, 31), date(2027, 2, 28), 11), (date(2027, 8, 29), date(2028, 2, 29), 7),
                                   (date(2027, 8, 30), date(2028, 2, 29), 6), (date(2026, 8, 31), date(2027, 3, 31), 8), (date(2026, 5, 31), date(2026, 6, 30), 1),
                                   (date(2026, 4, 1), date(2027, 3, 31), 12)):
            with self.subTest(start):
                self.assertEqual(months_started(start, end), months)


if __name__ == "__main__":
    unittest.main()
