#!/usr/bin/env python3
"""Fill in everything that is made from something else, so nothing is repeated by hand.

  python3 tools/build.py          write it all
  python3 tools/build.py --check  change nothing, and fail if anything is out of date

What it makes: the shared paragraphs and scripts inside each skill, README.md, the plugin files,
and dist/ with one zip and one plain-text copy of each skill.
"""
import io
import json
import re
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROJECT = json.loads((ROOT / "project.json").read_text(encoding="utf-8"))
# What each skill's scripts folder gets from sums/. rates/LICENSE and common.py come with any of them.
SCRIPTS = {
    "uk-holiday-entitlement": ["holiday.py", "rates/holiday.json"],
    "uk-starter-leaver-holiday": ["holiday.py", "rates/holiday.json"],
    "uk-bank-holidays-part-time": ["bank_holidays.py", "rates/holiday.json", "govuk-data/bank-holidays.json", "govuk-data/README.md"],
    "uk-first-employee-checklist": ["first_employee.py", "rates/first-employee.json", "rates/minimum-wage.json"],
    "uk-sick-pay-check": ["sick_pay.py", "rates/sick-pay.json"],
    "uk-hr-policy-check": ["policy_check.py", "rates/policy.json", "rates/sick-pay.json", "rates/family-pay.json", "rates/minimum-wage.json",
                           "rates/redundancy.json", "rates/old-rates.json"],
    "uk-one-to-one-prep": ["meeting.py", "rates/meetings.json"],
}


def read(path):
    return (ROOT / path).read_text(encoding="utf-8")


def with_shared(text):
    def fill(match):
        return "<!-- shared:%s -->\n%s\n<!-- /shared -->" % (match.group(1), read("shared/%s.md" % match.group(1)).strip())
    return re.sub(r"<!-- shared:([\w-]+) -->\n.*?<!-- /shared -->", fill, text, flags=re.S)


def front_matter(text):
    head, body = re.match(r"---\n(.*?)\n---\n(.*)", text, re.S).groups()
    fields = dict(line.split(": ", 1) for line in head.splitlines())
    fields = {k: json.loads(v) if v.startswith('"') else v for k, v in fields.items()}
    # Some apps read this as YAML, where a colon and a space inside plain words is an error.
    assert not any(re.search(r": | #|^[\[{&*!|>'%@`-]", v) and '%s: "' % k not in head for k, v in fields.items()), "Put quotes round it: " + head[:60]
    return fields, body.strip()


NI = "https://www.nidirect.gov.uk/articles/holiday-entitlements"
NI_HIRING = "https://www.nibusinessinfo.co.uk/content/hire-staff"
NI_SICK = "https://www.nidirect.gov.uk/articles/statutory-sick-pay"
# Words that only make sense with a script, and what the plain copy says instead. Every one must be found.
KINDS = [
    ("Say what kind of contract it is and why, then run the script. Never work out a figure yourself: every number in your answer "
     "comes from the script.",
     "Say what kind of contract it is and why, then send the person to GOV.UK's calculator. Never work out a figure yourself."),
    (r"\*\*If you have .*?(?=\n## 3\. )", "If anything points to Northern Ireland, stop, and link to %s.\n" % NI),
    ("the script refuses. Pass on its link and stop.", "stop, and link to %s." % NI),
    ("Say what the legal minimum comes to, whether the figure they gave is above or below it, and that",
     "Send them to GOV.UK's calculator to compare the legal minimum with the figure they gave, and say that"),
    ("Offer the holiday sum instead.", "Offer to help with the holiday question instead."),
]
KEEP_THE_ANSWER = ("uk-one-to-one-prep",)  # its layout is worth having without a script
PLAIN = {
    "uk-holiday-entitlement": KINDS,
    "uk-starter-leaver-holiday": KINDS,
    "uk-bank-holidays-part-time": [
        ("Never count bank holidays or work out a share yourself: every number in your answer comes from the script.",
         "Never count bank holidays or work out a share yourself."),
        ("If it's Northern Ireland, use `northern-ireland` and pass on what the script says.",
         "If it's Northern Ireland, stop, and link to %s." % NI),
        ("the script refuses. Pass on its link and stop.", "stop, and link to %s." % NI),
        ("Give the figures, and say", "Show them the three steps, and say"),
    ],
    "uk-first-employee-checklist": [
        ("The dates and the minimum wage come from a tested script. Never", "Never"),
        ("Run the script with what they've told you. It lists every task and rule that doesn't need the missing fact, says how each date is worked out, and ends with what to ask. Give the answer first, then ask for what's missing in one short message.",
         "Send them to the official steps in section 2 straight away, whatever they haven't told you."),
        ("Use `--only` in section 2, give its answer in a line or two with the link, and offer the whole list. \"Do I need insurance?\", \"When's the contract due?\" and \"Is £10 enough at 19?\" don't need a payday.",
         "Send them to the page for that one, and offer the rest."),
        ("These fill in the dates and the wage. Use the ones they've given, and ask for the rest after the answer:", "These change which steps apply. Use the ones they've given, and don't wait for the rest:"),
        ("If it's Northern Ireland, use `northern-ireland` and pass on what the script says.", "If it's Northern Ireland, stop, and link to %s." % NI_HIRING),
        ("the script refuses. Pass on its link and stop.", "stop, and link to %s." % NI_HIRING),
    ],
    "uk-sick-pay-check": [
        ("the rate changes every April. Every number in your answer comes from the script.", "the rate changes every April."),
        ("If it's Northern Ireland, use `northern-ireland` and pass on what the script says.", "If it's Northern Ireland, stop, and link to %s." % NI_SICK),
        ("Give the figure, and say", "Send them to GOV.UK's calculator, and say"),
        ("Run the script with just the first day, the last day and the days they work. Don't ask", "Don't ask"),
        ("Run the script with `--near-28-weeks yes`, give that answer, then ask for what it needs to give the dates.",
         "Give that answer, and don't work out the date. See https://www.gov.uk/employers-sick-pay/eligibility-and-form-ssp1"),
        ("For any other sum you need these. If any are missing, ask for all of them in one short message, and give no figure yet:", "For any other sum, GOV.UK's calculator needs these:"),
        ("use what they've had and `--new-employee yes`. If", "use what they've had. If"),
        (" The script turns monthly or yearly pay into weeks.", ""),
        ("If the script says that they're linked, the earnings must be from before the first linked one. If it says that they aren't, they must be from before this one.",
         "GOV.UK's calculator asks for them too, as they can change which weeks of earnings count."),
        ("the script refuses. Pass on its link and stop.", "stop, and link to %s." % NI_SICK),
    ],
    "uk-hr-policy-check": [
        ("Show each one, with the official page. Never", "Never"),
        ("so every statement about the law in your answer comes from the script's output.", "so don't say what the law is now. Send them to the official page."),
        ("If it's Northern Ireland, use `northern-ireland` and pass on what the script says.", "If it's Northern Ireland, stop, and link to https://www.lra.org.uk."),
        ("You can still do section 3's reading for gaps and for parts that disagree.", "You can still read it for gaps and for parts that disagree."),
        ("The script only searches for old wording, and only compares the amounts it lists under CHECK. Read", "Read"),
        ("- **Other amounts:** any figure in pounds that the script doesn't list. Say it wasn't checked. Never check it from memory.\n",
         "- **Amounts:** list any figure in pounds, and say it wasn't checked. Never check it from memory.\n"),
        ("- **Old rules the script didn't match:** compare each line with the rules it prints under WHAT THE RULES SAY NOW. If a line says something older, list it with that rule's link.\n", ""),
        (" Then compare it with the script's rules on the subjects it covers.", ""),
        ("- **Rules that go further than the script's rules allow,** such as stopping sick pay, or a flat \"no\" where the rules say there are exceptions.\n", ""),
        ("- **The script's own matches:** read the whole paragraph. If a match isn't really a mistake, say why and leave it out of the list.\n", ""),
        ("the script refuses. Pass on its link and stop.", "stop, and link to https://www.lra.org.uk."),
    ],
    "uk-one-to-one-prep": [
        ("If it's Northern Ireland, use `northern-ireland` and pass on what the script says.", "If it's Northern Ireland, stop, and link to https://www.lra.org.uk."),
        ("You can still plan the talk from section 3.", "You can still plan the talk from section 3."),
        ("the script refuses. Pass on its link and stop.", "stop, and link to https://www.lra.org.uk."),
        ("what to do first, from the script, three things at most. Put any date that matters first.", "what to do first, three things at most."),
        ("the rules from the script that matter here, with links and the date they were read.", "the Acas page for this meeting."),
        ("before the end date the script gives.", "before probation ends."),
        ("or on when to act: give the date they reach 6 months, and never suggest", "or on when to act, and never suggest"),
    ],
}


CONNECTED = ("hollyhr-decisions-today", "hollyhr-month-end-payroll")  # these have no script: HollyHR's connector gives the facts


def plain_copy(name, text):
    """The skill as one page to paste. It has no script, so it must never do the sum: what the skill says to do
    when the script can't run takes the place of running it, and of the answer's layout."""
    _, body = front_matter(text)
    body = re.sub(r"<!-- /?shared[^>]*-->\n?", "", body)
    if name in CONNECTED:
        return body.strip() + "\n"
    for old, new in PLAIN[name]:
        body, count = re.subn(old if old.startswith(r"\*\*If you have") else re.escape(old), lambda _: new, body, flags=re.S)
        assert count, "%s no longer says: %s" % (name, old)
    keep = r"\n## \d\. (?!Answer)|\n## What" if name not in KEEP_THE_ANSWER else r"\n## "  # the answer's layout is for the script's figures
    before, number, run, rest = re.match(r"(.*?)\n## (\d)\. Run the script\n(.*?)(?=\n## )(.*)", body, re.S).groups()
    after = rest[re.search(keep, rest).start():]
    if name not in KEEP_THE_ANSWER:
        after = re.sub(r"\n## \d\. Answer\n.*?(?=\n## What)", "", after, flags=re.S)
    instead = re.search(r"If you can't run the script, or it fails, \*\*don't work(.*)", run, re.S).group(1)
    body = "%s\n## %s. What this copy can't do\n\nIt's one page of words, with no sums or dates built in, so:\n\n**Don't work%s\n%s" % (
        before, number, instead, after)
    return re.sub(r"\n{3,}", "\n\n", body).strip() + "\n"


def zipped(files):
    """A zip that comes out the same every time."""
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for name in sorted(files):
            info = zipfile.ZipInfo(name, (2026, 1, 1, 0, 0, 0))
            info.external_attr = 0o644 << 16
            z.writestr(info, files[name])
    return out.getvalue()


def as_json(value):
    return json.dumps(value, ensure_ascii=False, indent=2) + "\n"


def made():
    out, rows = {}, []
    for name in PROJECT["order"]:
        base = "skills/%s/" % name
        skill = with_shared(read(base + "SKILL.md"))
        fields, _ = front_matter(skill)
        assert fields["name"] == name and len(fields["description"]) <= 1024, name
        out[base + "SKILL.md"] = skill
        assert (name in SCRIPTS) != (name in CONNECTED), name
        for script in ["common.py", "rates/LICENSE"] + SCRIPTS[name] if name in SCRIPTS else []:
            out[base + "scripts/" + script] = read("sums/" + script)
        out[base + "LICENSE"] = read("LICENSE")
        files = {f: t for f, t in out.items() if f.startswith(base)}
        for example in sorted((ROOT / base / "examples").iterdir()):
            files["%sexamples/%s" % (base, example.name)] = example.read_text(encoding="utf-8")
        out["dist/%s.zip" % name] = zipped({f[len("skills/"):]: t for f, t in files.items()})
        out["dist/%s.txt" % name] = plain_copy(name, skill)
        rows.append("| [%s](skills/%s/SKILL.md) | %s | [zip](dist/%s.zip) | [plain copy](dist/%s.txt) |" % (
            read(base + "SKILL.md").split("\n# ")[1].split("\n")[0], name,
            PROJECT["cards"][name], name, name))
    author = {"name": PROJECT["maker"]}
    out[".claude-plugin/plugin.json"] = as_json({
        "name": PROJECT["name"], "description": PROJECT["description"], "version": PROJECT["version"],
        "author": author, "license": PROJECT["licence"]})
    out[".claude-plugin/marketplace.json"] = as_json({
        "name": PROJECT["name"], "owner": author,
        "plugins": [{"name": PROJECT["name"], "source": "./", "description": PROJECT["description"]}]})
    out["plugin.json"] = as_json({"name": PROJECT["name"], "description": PROJECT["description"], "version": PROJECT["version"]})
    installs = "\n".join("| %s |" % " | ".join(row) for row in PROJECT["installs"])
    page = read("README.template.md").replace("{{skills}}", "\n".join(rows)).replace("{{installs}}", installs)
    for key, value in PROJECT.items():
        if isinstance(value, str):
            page = page.replace("{{%s}}" % key, value)
    assert "{{" not in page, "README.template.md has a gap nothing fills"
    out["README.md"] = "<!-- Made from README.template.md by tools/build.py. Edit that instead. -->\n" + page
    return out


def main():
    stale = []
    for path, content in made().items():
        data = content if isinstance(content, bytes) else content.encode("utf-8")
        target = ROOT / path
        if not target.exists() or target.read_bytes() != data:
            stale.append(path)
            if "--check" not in sys.argv:
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
    if "--check" in sys.argv and stale:
        print("Out of date. Run python3 tools/build.py:\n" + "\n".join("- " + s for s in stale))
        return 1
    print("%d files %s" % (len(stale), "written" if stale else "changed: all up to date"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
