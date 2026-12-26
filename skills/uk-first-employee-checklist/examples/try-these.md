# Try these first

The businesses here are made up. Ask the question, then check the answer. A test runs each command and checks the answer beside it.

## 1. A January start

> I'm hiring my first employee for my shop in Leeds. They start on 11 January 2027 and get paid on 29 January. They're 34 and I'm paying £13 an hour. What do I have to do, and by when?

```
python3 scripts/first_employee.py --nation england --start 2027-01-11 --first-payday 2027-01-29 --age 21-or-over --hourly-pay 13
```
Answer: 20 tasks, from now to 10 June 2027.

It should also say that £13 will be too low from the first pay period that starts on or after 1 April 2027.

## 2. Pay that's too low

> Same, but in Swansea, starting 5 April 2027, first paid 30 April, aged 19, on £11 an hour.

```
python3 scripts/first_employee.py --nation wales --start 2027-04-05 --first-payday 2027-04-30 --age 18-to-20 --turns-21 no --hourly-pay 11
```
Answer: 20 tasks, from now to 4 September 2027. The pay is BELOW THE MINIMUM WAGE, so sort that first.

It should say £11.27 is the least from their first day, with no exception for starting in April.

## 3. Nothing known yet

> I'm taking on my first member of staff. What do I need to do?

```
python3 scripts/first_employee.py
```
Answer: 20 tasks, in the order to do them.

It should give the tasks and when each is due, such as "by their first day", then ask for the nation, the first day, the first payday and the minimum wage group. It should never ask for a date of birth.

## 4. One question

> I'm hiring for our cafe in Cardiff, starting in May 2026. They're 19. Is £10 an hour enough?

```
python3 scripts/first_employee.py --only minimum-wage --nation wales --start 2026-05-01 --age 18-to-20 --turns-21 no --hourly-pay 10
```
Answer: £10.85 an hour at least on 1 May 2026, before tax. The pay is BELOW THE MINIMUM WAGE, so sort that first.

It should answer that, and not ask for a payday first.
