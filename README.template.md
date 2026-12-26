# {{title}}

Skills that help an AI app do everyday UK HR sums and checks properly. They cover England, Scotland and Wales. They're free, with no sign-up and no tracking. Seven of them need nothing else. The last two are for people who already use HollyHR, and say so.

- **With the zip, a small tested script does the sums.** An app can still skip it, so check that it shows the script's working. If your app can't run it, the skill sends you to the official page or calculator instead of guessing.
- **It says which facts it used,** and what it took for granted, such as the kind of contract. Check those as well as the figure: a right sum on the wrong contract is still a wrong answer.
- **Every rule has its official page, the day we read it, and a last day to use it.** After that day it refuses, and says where to get the newest copy.
- **We publish how each app did, mistakes included.** See [checks/results](checks/results).

## The skills

| Skill | What it does | Download | For apps that can't take a zip |
| --- | --- | --- | --- |
{{skills}}

## Put a skill in your app

| App | How | Tried by us? |
| --- | --- | --- |
{{installs}}

These steps come from each app's own help pages, read on 25 or 26 December 2026. "Yes" means we installed it that way, asked it questions and saw the script run.

The plain copy has no script, so it never gives a figure. It helps you get the facts straight, then sends you to the official page or calculator. The two HollyHR skills have no script, so their plain copy is the whole skill.

## Try it first

Each skill has an `examples/try-these.md` with made-up people, questions and the right answers. Try those before you use your own facts. You never need to give anyone's name.

The two HollyHR skills never see more than you can see in HollyHR, and they don't see all of it. The payroll check only reads. When we asked for a holiday to be approved in the same message, two of the four models got ready to do it. HollyHR asked for a yes first, and nothing was saved. The decisions one saves a yes or no on time off, one at a time, after you've said yes to that exact change. We tested both with [a made-up company on our own computer](checks/stand-in), not the live HollyHR.

## What these don't do

They don't give legal advice, say that something is lawful, or decide anything about a person. They don't score or rank anyone, or write warning or dismissal letters. They don't cover Northern Ireland. The holiday skills don't cover farm workers, people whose days or hours changed during the leave year, annualised hours or holiday pay in pounds. For advice, call Acas on 0300 123 1100.

## How we keep this up to date

We read every official page again each spring, before April. Each rule shows the day it was read.

## Found a mistake?

Open an issue with a made-up example and the official page that shows the right answer. Please leave out anyone's real details.

## Licences

- The skills and code: [{{licence}}](LICENSE).
- The dated rates in [sums/rates](sums/rates): [CC0](sums/rates/LICENSE). Use them however you like.
- GOV.UK's worked examples in [sums/govuk-examples](sums/govuk-examples) and its bank holidays in [sums/govuk-data](sums/govuk-data): contains public sector information licensed under the [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/).
- {{brand_line}}

{{maker_line}}
