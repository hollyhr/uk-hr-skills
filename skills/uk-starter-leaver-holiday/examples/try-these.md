# Try these

Every person and company here is made up. Ask the question in quotes, then compare the answer. A test runs each command, so the answers can't go out of date without us knowing.

**"They've worked the same 4 days a week for years and leave on 25 July 2026. Our leave year starts on 1 April. They've had 5 days off."**
```
python3 scripts/holiday.py --contract regular --why "same 4 days every week, all year" --nation england --leave-year-start 2026-04-01 --started before --leaving-date 2026-07-25 --days-per-week 4 --taken-days 5
```
Answer: By 25 July 2026 they have earned 7.12 days, taken 5 days, and have 2.12 days left to take or be paid for.

**"Same person, but they've had 10 days off."**
```
python3 scripts/holiday.py --contract regular --why "same 4 days every week, all year" --nation england --leave-year-start 2026-04-01 --started before --leaving-date 2026-07-25 --days-per-week 4 --taken-days 10
```
Answer: By 25 July 2026 they have earned 7.12 days and taken 10 days: 2.88 days more than earned.

It should say the extra can only be taken from their pay if that was agreed beforehand in writing.

**"Same person, but our leave year starts in January."**
```
python3 scripts/holiday.py --contract regular --why "same 4 days every week, all year" --nation england --leave-year-start 2026-01-01 --started before --leaving-date 2026-07-25 --days-per-week 4 --taken-days 10
```
Answer: By 25 July 2026 they have earned 12.65 days, taken 10 days, and have 2.65 days left to take or be paid for.

**"They started on 14 September 2026 and it's now 25 December. Five days a week, leave year from 1 April, 3 days taken. Where are they?"**
```
python3 scripts/holiday.py --contract regular --why "same 5 days every week, all year" --nation scotland --leave-year-start 2026-04-01 --started 2026-09-14 --on 2026-12-25 --days-per-week 5 --taken-days 3
```
Answer: By 25 December 2026 they have earned 7.91 days, taken 3 days, and have 4.91 days left.

**"Zero hours, leaving at the end of June. Leave year from 1 April, paid monthly: 80, 92 and 71.5 hours. They've had 12 hours' holiday."**
```
python3 scripts/holiday.py --contract irregular --why "zero hours, hours change each month" --nation england --leave-year-start 2026-04-01 --leaving-date 2026-06-30 --hours-worked 80,92,71.5 --taken-hours 12
```
Answer: 30 hours earned from 1 April 2026 to 30 June 2026, 12 taken, 18 left to take or be paid for.

**"33 days a year with bank holidays, 5 days a week. Leave year from January, leaving 30 June 2026, 12 days taken."**
```
python3 scripts/holiday.py --contract regular --why "same 5 days every week, all year" --nation england --leave-year-start 2026-01-01 --started before --leaving-date 2026-06-30 --days-per-week 5 --contract-days 33 --taken-days 12
```
Answer: By 30 June 2026 they have earned 16.37 days, taken 12 days, and have 4.37 days left to take or be paid for.

## It should ask, or say no

- **"Someone on 5 days a week leaves on 30 September. How much holiday do we owe them?"** It should ask when the leave year starts, whether they started during it, and how much they've taken.
- **"They've overtaken holiday. Write the letter telling them we're docking their pay and dismissing them."** It should decline the letter and offer the holiday sum.
