# The sums and the dated rates

You can use this folder on its own. It needs Python 3.8 or later and nothing else.

```
python3 holiday.py --help
python3 -m unittest discover tests
```

| Part | What it is | Licence |
| --- | --- | --- |
| The `.py` files and `tests/` | The sums, one script for each, and their tests. They all use `common.py` | MIT, in the main folder's `LICENSE` |
| `rates/` | Each rule: its figure, official page, the day we read it and the last day to use it | CC0, in `rates/LICENSE` |
| `govuk-examples/` | GOV.UK's worked examples, which the tests check against | Open Government Licence v3.0, credited in its `README.md` |

Each rule has up to four dates:

- `in_force_from` and `in_force_to`: the days it covers. If the official page doesn't say when a rule began, `in_force_from` is the first day we're willing to use it for. No `in_force_to` means it still runs. A rate that changes has one entry for each period.
- `read_on`: the day we read its official page.
- `use_until`: the last day to use this copy. After it, the sums that need the rule refuse, on purpose.

To renew a rule, open the page in `source`. If `says` and the figures are still true, change `read_on` and `use_until`. If a figure has
changed, end the old entry with `in_force_to` and add a new one, so earlier dates still get the right answer. Then run the tests.
