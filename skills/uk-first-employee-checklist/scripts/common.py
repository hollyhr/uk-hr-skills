"""What every script here shares: exact numbers, dates, the dated rules, and how an answer is printed.

Standard library only. Python 3.8 or later. It sends nothing anywhere and keeps nothing.
Exit codes: 0 answer given, 2 more facts needed, 3 refused.
"""
import argparse
import json
import math
import os
import re
import sys
from datetime import date, timedelta
from fractions import Fraction

NEWEST = "https://github.com/hollyhr/uk-hr-skills"
NATIONS = ("england", "scotland", "wales", "great-britain", "northern-ireland")


class NeedFacts(Exception):
    """Facts are missing. Carries the questions to ask."""

    def __init__(self, questions):
        super().__init__("; ".join(questions))
        self.questions = questions


class Refuse(Exception):
    """The sum must not be done. Carries the reason."""


# ---------- numbers ----------

PARTS = {"½": ".5", "¼": ".25", "¾": ".75"}


def digits(text):
    """1,600 as 1600, £1,600 as 1600, and 3½ as 3.5. Anything else is left alone: 7,5 is seven and a half in some countries."""
    text = str(text).strip()
    if re.fullmatch(r"£?\s?[1-9]\d{0,2}(,\d{3})+(\.\d+)?", text):
        text = text.replace(",", "")
    if re.fullmatch(r"\d*\s?[½¼¾]", text):
        text = (text[:-1].strip() or "0") + PARTS[text[-1]]
    return re.sub(r"^£\s?(?=\d)", "", text)


def number(text, name="number"):
    """An exact number from text such as 22.5 or 1,600. Never a float."""
    text = digits(text)
    if not re.fullmatch(r"\d+(\.\d+)?", text):
        raise Refuse("%s must be a plain number, 0 or more, like 22.5. Got: %s" % (name, text))
    return Fraction(text)


def days_a_year(text, name):
    """Holiday for a year, in days. Hours typed in by mistake would share out as days, so a figure that size is refused."""
    days = number(text, name)
    if days > 75:
        raise Refuse("%s: %s days' holiday a year can't be right. If that's hours, give it in days." % (name, show(days)))
    return days


def round_up(value, places=2):
    """Round up to so many decimal places. Statutory holiday is never rounded down."""
    scale = 10 ** places
    return Fraction(math.ceil(value * scale), scale)


def round_down(value, places=2):
    scale = 10 ** places
    return Fraction(math.floor(value * scale), scale)


def round_up_half(value):
    """Round up to the next half or whole day. An exact half stays as it is."""
    return Fraction(math.ceil(value * 2), 2)


def nearest_hour(value):
    """Nearest whole hour; exactly half an hour goes up."""
    return Fraction(math.floor(value + Fraction(1, 2)))


def show(value, places=2):
    """Print a number without needless zeros: 16.8, 28, 7.1."""
    rounded = Fraction(round(value * 10 ** places), 10 ** places)
    text = "%.*f" % (places, float(rounded))
    return text.rstrip("0").rstrip(".") if "." in text else text


def shown_exact(value, places=2):
    """As show(), with 'about' in front when the figure has been cut short."""
    return ("" if value * 10 ** places == int(value * 10 ** places) else "about ") + show(value, places)


def pounds(value):
    """£1,234.50. Whole pence only: round before you print."""
    pence = value * 100
    if pence.denominator != 1:
        raise ValueError("Round to a penny first")
    return "£{:,}.{:02d}".format(*divmod(int(pence), 100))


def many(value, unit):
    """1 day, 16.8 days."""
    return "%s %s" % (show(value), unit if value == 1 else unit + "s")


# ---------- dates ----------

def day(text, name):
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(text)):
        raise Refuse("%s must be written year-month-day, like 2026-04-01. Got: %s" % (name, text))
    try:
        found = date(*map(int, str(text).split("-")))
    except ValueError:
        raise Refuse("%s is not a real date: %s" % (name, text))
    if not 1950 <= found.year <= 2100:
        raise Refuse("%s can't be right: %s" % (name, text))
    return found


DAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
NAMES = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
DAY_WORDS = {word: i for i, name in enumerate(NAMES) for word in (name.lower(), name.lower() + "s", DAYS[i], DAYS[i] + "s")}
DAY_WORDS.update({"tues": 1, "weds": 2, "thur": 3, "thurs": 3})


def weekdays(text, name):
    """Days of the week from 'mon,tue,wed', 'Monday to Friday' or 'mon-wed, sat', in order. Every word must be understood:
    a list read in part would give a wrong figure that looks right."""
    wrong = Refuse("%s must be days of the week, like mon,tue,wed or mon-fri. Got: %s" % (name, text))
    if re.search(r"^\W*(and|to|through)\b|\b(and|to|through)\W*$|[-\u2013\u2014,;&/]\s*$|^\W|\.\.", str(text).strip().lower()):
        raise wrong  # "mon and", "& wed", "mon... fri": there's a day missing, or it could be a range
    tidy = re.sub(r"\s*(?:[-\u2013\u2014]|\bto\b|\bthrough\b)\s*", "-", str(text).strip().lower())
    if re.search(r"/[^,;]*-|-[^,;]*/", tidy):
        raise wrong  # "mon/tue to thu/fri" could be two days, four or five
    found = []
    for piece in re.split(r"[,;&/\s]+|\band\b", tidy):
        if not piece:
            continue
        ends = piece.rstrip(".").split("-")
        if len(ends) > 2 or any(e not in DAY_WORDS for e in ends):
            raise wrong
        first, last = DAY_WORDS[ends[0]], DAY_WORDS[ends[-1]]
        if len(ends) == 2 and first == last:
            raise wrong  # "Monday to Monday" could be one day or all seven
        found += [(first + i) % 7 for i in range((last - first) % 7 + 1)]
    if not found or len(set(found)) != len(found):
        raise wrong
    return sorted(found)


def yes_or_no(text, name):
    answer = str(text).strip().lower()
    if answer not in ("yes", "no"):
        raise Refuse("%s must be yes or no. Got: %s" % (name, text))
    return answer == "yes"


def nice(d):
    return "%d %s" % (d.day, d.strftime("%B %Y"))


def year_end(start):
    """The last day of a leave year that starts on this date."""
    try:
        following = date(start.year + 1, start.month, start.day)
    except ValueError:  # 29 February
        following = date(start.year + 1, 3, 1)
    return following - timedelta(days=1)


def days_between(first, last):
    """Calendar days, counting both ends."""
    return (last - first).days + 1


def add_months(d, months):
    """The same day so many months on, or the last day of a shorter month."""
    index = d.month - 1 + months
    y, m = d.year + index // 12, index % 12 + 1
    after = date(y + (m == 12), m % 12 + 1, 1)
    return date(y, m, min(d.day, (after - timedelta(days=1)).day))


def months_done(start, months):
    """The day someone completes so many months, their first day counting: 31 August and 6 months is 28 February."""
    after = add_months(start, months)
    return after - timedelta(days=1) if after.day == start.day else after


def months_started(start, upto):
    """Months begun by a date, the first one starting on the first day of the job. 31 August to 28 February is 6, as GOV.UK's
    calculator has it: the sixth month ends that day, and no seventh one starts."""
    count = 1 if start <= upto else 0
    while 0 < count < 12 and months_done(start, count) < upto:
        count += 1
    return count


# ---------- rules ----------

def load_rules(*names):
    """The rules in rates/<name>.json, or in another folder: "govuk-data/bank-holidays". Each rule becomes a
    list of versions, oldest first."""
    rules = {}
    for name in names:
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)), *(name if "/" in name else "rates/" + name).split("/")) + ".json"
        with open(path, encoding="utf-8") as handle:
            for key, versions in json.load(handle)["rules"].items():
                rules[key] = versions if isinstance(versions, list) else [versions]
    return rules


class Rulebook:
    """Hands out the version of a rule in force on a date, and refuses when there isn't one it can trust.

    Three dates matter. in_force_from and in_force_to: the days a version covers (no in_force_to means it still
    runs). use_until: the last day this copy may be used before someone reads the official page again.
    """

    def __init__(self, today, rules, dates="dates", instead=""):
        self.today, self.rules, self.dates, self.instead, self.used = today, rules, dates, instead, []

    def get(self, name, on=None):
        versions = self.rules[name]
        when = on or self.today
        rule = next((v for v in reversed(versions) if day(v["in_force_from"], "in_force_from") <= when), versions[0])
        first, last = day(rule["in_force_from"], "in_force_from"), day(rule["use_until"], "use_until")
        ends = day(rule["in_force_to"], "in_force_to") if rule.get("in_force_to") else None
        instead = "\n" + self.instead if self.instead else ""
        if self.today > last:
            raise Refuse(
                "This copy is out of date. This rule was last checked on %s and may not be used after %s: %s\n"
                "Get the newest copy: %s\nOr read the official page: %s%s"
                % (nice(day(rule["read_on"], "read_on")), nice(last), rule["says"], NEWEST, rule["source"], instead))
        if when < first:
            raise Refuse("This rule starts with %s on or after %s, and this is %s.%s"
                         % (self.dates, nice(first), nice(when), instead))
        if when > (ends or last):
            raise Refuse(
                "There is no checked rule here for %s: the newest one covers %s up to %s, and the law may change after that.\n"
                "Nearer the time, get the newest copy: %s\nOr read the official page: %s"
                % (nice(when), self.dates, nice(ends or last), NEWEST, rule["source"]))
        if rule not in self.used:
            self.used.append(rule)
        return rule

    def sources(self):
        return [{"title": r["source_title"], "url": r["source"], "read_on": r["read_on"]} for r in self.used]


# ---------- printing ----------

def as_text(out, heads):
    """The answer as plain text. heads: the opening lines, as (label, key) pairs. Then any "sections", each with
    a title and lines, then the working, the checks and the sources."""
    lines = ["%s: %s" % (label, out[key]) for label, key in heads]
    for section in out.get("sections", []):
        lines += ["", section["title"]] + ["- " + line for line in section["lines"]]
    for title in ("working", "check"):
        if out.get(title):
            lines += ["", title.upper()]
            lines += ["%d. %s" % (i, w) if title == "working" else "- " + w for i, w in enumerate(out[title], 1)]
    lines += ["", "SOURCES"]
    seen = set()
    for s in out["sources"]:
        if s["url"] not in seen:
            seen.add(s["url"])
            lines.append("- %s: %s (read %s)" % (s["title"], s["url"], nice(day(s["read_on"], "read_on"))))
    return "\n".join(lines)


def plain(value):
    if isinstance(value, Fraction):
        return float(value)
    if isinstance(value, date):
        return value.isoformat()
    raise TypeError(value)


def new_parser(doc):
    # No short forms: "--start" would be taken as "--started" and give a different sum.
    p = argparse.ArgumentParser(description=doc, formatter_class=argparse.RawDescriptionHelpFormatter, allow_abbrev=False)
    p.add_argument("--json", action="store_true", help="print the result as JSON")
    return p


def run(parser, work_out, heads, argv=None):
    """Run a sum from the command line. Returns the exit code."""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    args = vars(parser.parse_args(argv))
    as_json = args.pop("json")
    typed = [word.split("=")[0] for word in (sys.argv[1:] if argv is None else argv)]
    twice = sorted({o for a in parser._actions if not isinstance(a.default, bool) and type(a).__name__ != "_AppendAction"
                    for o in a.option_strings if typed.count(o) > 1})
    try:
        if twice:
            raise Refuse("%s was given more than once, so it isn't clear which to use." % ", ".join(twice))
        out = work_out(args)
    except NeedFacts as need:
        if as_json:
            print(json.dumps({"need": need.questions}, ensure_ascii=False, indent=2))
        else:
            print("NO ANSWER YET. Ask for these, and don't guess them:")
            print("\n".join("- " + q for q in need.questions))
        return 2
    except Exception as fault:
        # Say so plainly, and never show what was in the file: it could be someone's name.
        if not isinstance(fault, Refuse):
            fault = Refuse("Something in what was given couldn't be read, so nothing was worked out (%s). Check it for odd cells or characters. "
                           "If it looks right, tell us, with a made-up example: %s" % (type(fault).__name__, NEWEST))
        no = fault
        print(json.dumps({"refused": str(no)}, ensure_ascii=False, indent=2) if as_json else "REFUSED: " + str(no))
        return 3
    print(json.dumps(out, default=plain, ensure_ascii=False, indent=2) if as_json else as_text(out, heads))
    return 0
