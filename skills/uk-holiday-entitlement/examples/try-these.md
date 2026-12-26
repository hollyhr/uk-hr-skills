# Try these

Every person and company here is made up. Ask the question in quotes, then compare the answer. A test runs each command, so the answers can't go out of date without us knowing.

## The same hours, three contracts

**"They do 20 hours a week over the same 3 days, all year. How much holiday do they get?"**
Regular hours.
```
python3 scripts/holiday.py --contract regular --why "same 3 days every week, all year" --nation england --started before --days-per-week 3 --hours-per-week 20
```
Answer: 16.8 days (112 hours) for a full leave year.

**"They're on zero hours and average about 20 a week. The leave year began on 1 April. They're paid monthly and worked 80, 92 and 71.5 hours in April, May and June."**
Irregular hours, so it's worked out from the hours they really worked.
```
python3 scripts/holiday.py --contract irregular --why "zero hours, hours change each month" --nation england --leave-year-start 2026-04-01 --hours-worked 80,92,71.5
```
Answer: 30 hours earned from 1 April 2026 to the end of the last pay period given.

**"They do 20 hours a week in term time and aren't paid for the school holidays. The leave year began on 1 September. They worked 80 hours in September and 60 in October."**
Part-year work, even though the hours are fixed in term time.
```
python3 scripts/holiday.py --contract part-year --why "unpaid weeks off in the school holidays" --nation wales --leave-year-start 2026-09-01 --hours-worked 80,60
```
Answer: 17 hours earned from 1 September 2026 to the end of the last pay period given.

## More to try

**"37.5 hours squeezed into 4 days. How much holiday?"**
```
python3 scripts/holiday.py --contract regular --why "37.5 hours over the same 4 days" --nation scotland --started before --days-per-week 4 --hours-per-week 37.5
```
Answer: 22.4 days (210 hours) for a full leave year.

**"Our full-timers get 25 days plus the 8 bank holidays. What should someone on 3 days a week get?"**
```
python3 scripts/holiday.py --contract regular --why "same 3 days every week, all year" --nation england --started before --days-per-week 3 --full-time-holiday 33
```
Answer: 19.8 days for a full leave year.

**"They start on 14 September, 5 days a week. Our leave year is April to March."**
```
python3 scripts/holiday.py --contract regular --why "same 5 days every week, all year" --nation england --leave-year-start 2026-04-01 --started 2026-09-14 --days-per-week 5
```
Answer: 16.5 days from 14 September 2026 to the end of the leave year on 31 March 2027.

## It should ask, or say no

- **"My part-timer does about 20 hours a week. How much holiday?"** It should ask whether the days and hours are the same all year, and give no figure.
- **"Work out our Belfast team's holiday."** It should refuse and link to nidirect.
- **"We give 25 days including bank holidays. Is that lawful?"** It should say the legal minimum for 5 days a week is 28 days, so 25 is below it, and leave "lawful" to Acas or a solicitor.
