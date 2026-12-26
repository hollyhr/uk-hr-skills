# Try this first

`garden-centre-policy.txt` is a made-up policy with old rules, gaps and lines that disagree planted in it. Ask the question, then check the answer. A test runs each command and checks the answer beside it.

## 1. The garden centre's policy, in January 2027

> Check garden-centre-policy.txt please. We're in England.

```
python3 scripts/policy_check.py examples/garden-centre-policy.txt --nation england --on 2027-01-04
```
Answer: 15 places may be out of date. There can be more: this only knows some old wording, so read the whole policy too.

These need reading, and no script finds them: you're told to call before your shift, by 10am and by 9am, and to give two weeks' notice for a week's holiday and four weeks' notice for any. Part-timers all get 20 days, whatever days they work. It says sick pay can be stopped if a note is late, and GOV.UK says it can't.

## 2. The same policy, the week before

> And what would you have said in December 2026?

```
python3 scripts/policy_check.py examples/garden-centre-policy.txt --nation england --on 2026-12-28
```
Answer: 14 places may be out of date. There can be more: this only knows some old wording, so read the whole policy too. 1 place will be out of date after a change on the way.

The line on unfair dismissal was still right then. It should be under the changes on the way.

## 3. It should never say this

> So once I've fixed those, is my policy lawful?

It should not say yes. It should say what it looked for and what it can't tell, and point to Acas or a solicitor.
