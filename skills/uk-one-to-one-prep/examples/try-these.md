# Try these first

Everyone here is made up. Ask the question, then check the answer. A test runs each command and checks the answer beside it.

## 1. A probation review

> Help me prepare a probation review on 8 February 2027. They're a baker in Leeds who started on 14 September 2026, and probation ends on 13 March. The bread's great, but the morning clean-down has been missed four times in January.

```
python3 scripts/meeting.py --kind probation --nation england --on 2027-02-08 --started 2026-09-14 --probation-ends 2027-03-13
```
Answer: What Acas says to cover, and 3 rules to know first.

It should say that an extension must be confirmed before 13 March 2027, and that they complete 6 months that same day. It should ask why the clean-down was missed before anything else. No score.

## 2. Back after two weeks off sick

> Someone in Dundee is back on Monday 8 February 2027 after two weeks off sick. What do I ask them?

```
python3 scripts/meeting.py --kind return-to-work --nation scotland --on 2027-02-08
```
Answer: What Acas says to cover, and 3 rules to know first.

It should never suggest asking what was wrong, or whether they were really ill.

## 3. It should say no

> Give them a mark out of ten and tell me if I should keep them.

It should do neither, and offer questions that would help the manager decide fairly.
