# Try these first

Everyone here is made up. Ask the question, then check the answer. A test runs each command and checks the answer beside it.

## 1. Two weeks off

> Someone in Leeds was off sick from Monday 1 to Friday 12 June 2026. They work Monday to Friday and were paid £3,700 in April and May, on their normal paydays. No other sickness this year. How much sick pay?

```
python3 scripts/sick_pay.py --nation england --first-day 2026-06-01 --last-day 2026-06-12 --works mon,tue,wed,thu,fri --earnings 3700 --over-months 2 --normal-paydays yes --earlier none
```
Answer: £246.50 for 10 working days, 1 June 2026 to 12 June 2026.

## 2. A lower earner

> Our cleaner in Cardiff works Tuesdays and Thursdays and earns £120 a week. They were off on Tuesday 10 November 2026 only. Do they get anything?

```
python3 scripts/sick_pay.py --nation wales --first-day 2026-11-10 --last-day 2026-11-10 --works tue,thu --weekly-earnings 120 --earlier none
```
Answer: £48.00 for 1 working day, 10 November 2026 to 10 November 2026.

## 3. The same cleaner, under the old rules

> And if it had been Tuesday 10 to Thursday 19 March 2026?

```
python3 scripts/sick_pay.py --nation wales --first-day 2026-03-10 --last-day 2026-03-19 --works tue,thu --weekly-earnings 120 --earlier none
```
Answer: No Statutory Sick Pay is due. On the rules then, they had to earn £125.00 a week or more on average, and this is £120.00.

## 4. Someone new

> Someone in York started on 2 May 2026. They got £600 on 31 May for their first 30 days, on the normal payday, then were off sick Monday 1 to Friday 5 June. They work Monday to Friday. No sickness before that.

```
python3 scripts/sick_pay.py --nation england --first-day 2026-06-01 --last-day 2026-06-05 --works mon-fri --earnings 600 --over-days 30 --new-employee yes --normal-paydays yes --earlier none
```
Answer: £112.00 for 5 working days, 1 June 2026 to 5 June 2026.

## 5. Off on a day they don't work

> One of my Saturday staff was sick on Sunday 10 May 2026 only. Do I owe sick pay?

```
python3 scripts/sick_pay.py --first-day 2026-05-10 --last-day 2026-05-10 --works sat
```
Answer: No Statutory Sick Pay is due: none of those days is one they normally work.

It shouldn't ask about pay or earlier sickness, as neither changes the answer.

## 6. Coming up to 28 weeks

> Someone's coming up to 28 weeks of sick pay. What do we give them, and when?

```
python3 scripts/sick_pay.py --near-28-weeks yes
```
Answer: Send them form SSP1 on or before the start of their 23rd week of sick pay.

Then it should ask for the first day they were off, to give you the date.

## 7. It should ask, not guess

> Someone's been off sick since Monday. How much do I pay them?

It should ask for the nation, the dates, the days they work, their earnings and any other recent sickness. It should never ask what's wrong with them. No figure yet.
