<!-- Made from README.template.md by tools/build.py. Edit that instead. -->
# UK HR skills

Skills that help an AI app do everyday UK HR sums and checks properly. They cover England, Scotland and Wales. They're free, with no sign-up and no tracking. Seven of them need nothing else. The last two are for people who already use HollyHR, and say so.

- **With the zip, a small tested script does the sums.** An app can still skip it, so check that it shows the script's working. If your app can't run it, the skill sends you to the official page or calculator instead of guessing.
- **It says which facts it used,** and what it took for granted, such as the kind of contract. Check those as well as the figure: a right sum on the wrong contract is still a wrong answer.
- **Every rule has its official page, the day we read it, and a last day to use it.** After that day it refuses, and says where to get the newest copy.
- **We publish how each app did, mistakes included.** See [checks/results](checks/results).

## The skills

| Skill | What it does | Download | For apps that can't take a zip |
| --- | --- | --- | --- |
| [UK holiday entitlement](skills/uk-holiday-entitlement/SKILL.md) | How much holiday someone should get: part-time, compressed hours, shifts, zero hours, term time and part years. | [zip](dist/uk-holiday-entitlement.zip) | [plain copy](dist/uk-holiday-entitlement.txt) |
| [UK starter and leaver holiday](skills/uk-starter-leaver-holiday/SKILL.md) | What a starter or leaver has earned, taken and has left on a date. | [zip](dist/uk-starter-leaver-holiday.zip) | [plain copy](dist/uk-starter-leaver-holiday.txt) |
| [UK bank holidays for part-timers](skills/uk-bank-holidays-part-time/SKILL.md) | How many bank holidays fall on a part-timer's days, their fair share, and what's left to book. | [zip](dist/uk-bank-holidays-part-time.zip) | [plain copy](dist/uk-bank-holidays-part-time.txt) |
| [UK first employee checklist](skills/uk-first-employee-checklist/SKILL.md) | A dated list of what to do for your first employee, with the official page for each task. | [zip](dist/uk-first-employee-checklist.zip) | [plain copy](dist/uk-first-employee-checklist.txt) |
| [UK Statutory Sick Pay check](skills/uk-sick-pay-check/SKILL.md) | Statutory Sick Pay on the rules in force on the days someone was off. | [zip](dist/uk-sick-pay-check.zip) | [plain copy](dist/uk-sick-pay-check.txt) |
| [UK HR policy check](skills/uk-hr-policy-check/SKILL.md) | Finds what's out of date, missing or contradictory in a staff policy. Never says it's lawful. | [zip](dist/uk-hr-policy-check.zip) | [plain copy](dist/uk-hr-policy-check.txt) |
| [Get ready for a one-to-one, probation review or return to work meeting](skills/uk-one-to-one-prep/SKILL.md) | Gets a manager ready for a one-to-one, probation review or return to work meeting. No scores. | [zip](dist/uk-one-to-one-prep.zip) | [plain copy](dist/uk-one-to-one-prep.txt) |
| [What needs my decision today](skills/hollyhr-decisions-today/SKILL.md) | Needs HollyHR. Shows what's waiting for you, and saves a yes or no on time off one at a time. Asks first. | [zip](dist/hollyhr-decisions-today.zip) | [plain copy](dist/hollyhr-decisions-today.txt) |
| [Month-end payroll check](skills/hollyhr-month-end-payroll/SKILL.md) | Needs HollyHR. Shows what payroll is missing before month end. Reads only. | [zip](dist/hollyhr-month-end-payroll.zip) | [plain copy](dist/hollyhr-month-end-payroll.txt) |

## Put a skill in your app

| App | How | Tried by us? |
| --- | --- | --- |
| Claude Code | `/plugin marketplace add hollyhr/uk-hr-skills`, then `/plugin install uk-hr-skills@uk-hr-skills`. Or unzip a skill into `~/.claude/skills/`. | Yes, from a copy on our own computer |
| Codex | Unzip a skill into `~/.agents/skills/`, or `.agents/skills/` in a project. Restart Codex if it doesn't show. | Yes, in a project |
| Gemini (Antigravity command line) | Unzip a skill into `~/.agents/skills/`, or `.agents/skills/` in a project. | Yes, in a project |
| Claude, web and desktop | Turn on code execution in Settings, Capabilities. Then Customize, Skills (or Plugins), Add, Upload skill (or Upload plugin), and choose the zip. [Claude's help page](https://claude.com/docs/skills/how-to) says it takes one (read 26 December 2026). | Not tried |
| ChatGPT | Start with the plain copy. [ChatGPT's help page](https://help.openai.com/en/articles/20001066-skills-in-chatgpt) says Business, Enterprise, Healthcare and Edu plans can have skills: Skills, Add, Upload from your computer. It doesn't say that a zip works, or that it runs a skill's script (read 26 December 2026). | Not tried |
| Gemini, web | Skills, Create, Upload, and choose the zip. [Gemini's help page](https://support.google.com/gemini/answer/17094296?hl=en) says it takes a zip or a folder (read 26 December 2026). If the zip doesn't work, unzip it and choose the folder. | Not tried |
| Cursor | Unzip a skill into `~/.cursor/skills/`, or `.cursor/skills/` in a project. | Not tried |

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

- The skills and code: [MIT](LICENSE).
- The dated rates in [sums/rates](sums/rates): [CC0](sums/rates/LICENSE). Use them however you like.
- GOV.UK's worked examples in [sums/govuk-examples](sums/govuk-examples) and its bank holidays in [sums/govuk-data](sums/govuk-data): contains public sector information licensed under the [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/).
- The HollyHR name and logo aren't covered by either licence.

Made by [HollyHR](https://www.hollyhr.com), which makes HR software for small UK teams. You don't need an account to use these.
