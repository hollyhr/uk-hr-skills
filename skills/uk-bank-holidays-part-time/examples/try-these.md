# Try these first

Everyone here is made up. Ask the question, then check the answer. A test runs each command and checks the answer beside it.

## 1. Tuesday to Thursday, when most bank holidays are Mondays

> Full-timers get 25 days plus bank holidays. One of our team in Leeds works Tuesday to Thursday, 8 hours each day. Our leave year runs April to March. How much holiday should they get this year?

```
python3 scripts/bank_holidays.py --nation england --leave-year-start 2026-04-01 --works tue,wed,thu --same-length yes --on-top-of 25
```
Answer: 21 days in all for the leave year. 0 bank holidays fall on their working days, which leaves 21 days to book.

## 2. The same, for someone who works Mondays

> And their colleague, who works Monday to Wednesday, the same hours each day? We close on bank holidays.

```
python3 scripts/bank_holidays.py --nation england --leave-year-start 2026-04-01 --works mon,tue,wed --same-length yes --on-top-of 25 --has-off all
```
Answer: 21 days in all for the leave year. 6 bank holidays fall on their working days and they have them off, which leaves 15 days to book, if those come out of their holiday.

It should also say that being closed isn't enough on its own: the contract has to count bank holidays as holiday, or the employer gives notice.

## 3. A leave year with only six bank holidays

> We give 20 days plus bank holidays, April to March, in England. What does someone on Mondays and Tuesdays, 7 hours each, get from April 2027?

```
python3 scripts/bank_holidays.py --nation england --leave-year-start 2027-04-01 --works mon,tue --same-length yes --on-top-of 20
```
Answer: 11.2 days in all for the leave year, bank holidays included. 6 bank holidays fall on their working days. How many are left to book depends on whether they have those days off, so ask that first.

It should ask whether they have those 6 days off or work them. It should also warn that 20 days plus 6 is below the legal minimum of 28 for a full-timer that year.

## 4. Scotland

> We're in Glasgow and count bank holidays in our 28 days. Our leave year is the calendar year. Our cafe opens on bank holidays, and someone on Mondays and Fridays, both 6 hours, works all of theirs. What do they have left to book in 2027?

```
python3 scripts/bank_holidays.py --nation scotland --leave-year-start 2027-01-01 --works mon,fri --same-length yes --included-in 28 --has-off none
```
Answer: 11.2 days in all for the leave year. 7 bank holidays fall on their working days and they have none of them off, which leaves 11.2 days to book.

## 5. Days that aren't the same length

> We're a nursery in England with 28 days including bank holidays, January to December. Someone works Monday 8 hours, Tuesday 8 hours and Wednesday 4 hours. We're closed on bank holidays. What do they get in 2026?

```
python3 scripts/bank_holidays.py --nation england --leave-year-start 2026-01-01 --day-hours mon=8,tue=8,wed=4 --included-in 28 --has-off all
```
Answer: 112 hours in all for the leave year. 5 bank holidays fall on their working days and they have them off, which leaves 72 hours to book, if those come out of their holiday.

It should give hours and never days, because a Monday off uses up twice as much holiday as a Wednesday.

## 6. It should ask, not guess

> How many bank holidays does my part-timer get?

It should ask which nation, when the leave year starts and which days they work. No figure yet.
