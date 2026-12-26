#!/usr/bin/env python3
"""Copy GOV.UK's list of bank holidays into sums/govuk-data/bank-holidays.json.

Run by hand: python3 tools/fetch_bank_holidays.py --use-until 2028-04-30
Read the change before you keep it: extra bank holidays are announced now and then.
"""
import argparse
import json
import urllib.request
from datetime import date
from pathlib import Path

TARGET = Path(__file__).resolve().parent.parent / "sums/govuk-data/bank-holidays.json"


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--use-until", required=True, help="the last day this copy may be used, year-month-day")
    use_until = date.fromisoformat(p.parse_args().use_until).isoformat()
    with urllib.request.urlopen("https://www.gov.uk/bank-holidays.json", timeout=30) as reply:
        found = json.load(reply)
    lists = {k: [[e["date"], e["title"].replace("\u2019", "'") + (" (substitute day)" if e["notes"] else "")]
                 for e in found[k]["events"]] for k in ("england-and-wales", "scotland")}
    years = [{e[0][:4] for e in events} for events in lists.values()]
    first, last = max(min(y) for y in years), min(max(y) for y in years)
    rule = {
        "says": "The bank holidays in England and Wales, and in Scotland.",
        "in_force_from": first + "-01-01", "in_force_to": last + "-12-31", "where": "Great Britain",
        "source_title": "UK bank holidays", "source": "https://www.gov.uk/bank-holidays",
        "read_on": date.today().isoformat(), "use_until": use_until, "days": lists}
    out = {"about": "GOV.UK's list of bank holidays. Contains public sector information licensed under the Open Government "
                    "Licence v3.0: https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/",
           "rules": {"bank-holidays": rule}}
    text = json.dumps(out, ensure_ascii=False, indent=2)
    TARGET.write_text(text + "\n", encoding="utf-8")
    print("%s to %s, %s" % (first, last, ", ".join("%s: %d" % (k, len(v)) for k, v in lists.items())))


if __name__ == "__main__":
    main()
