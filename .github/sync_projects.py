"""Keep the Projects list in README.md in step with each project's own README.

Tagline: taken from the hero image alt text ("Name — tagline").
Blurb: the paragraph right under the bold tagline. A project whose README opens
with another bold line keeps its hand-written blurb, and that line is stored in
a "lead" comment so a later change to it is reported.
Problems a script cannot fix (outdated About text, an unlisted project, a
changed lead) end the run with an error, after README.md has been updated.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

OWNER = "zubin-li"
README = Path(__file__).resolve().parent.parent / "README.md"
ENTRY = re.compile(
    r"^- \*\*\[(?P<name>[^\]]+)\]\(https://github\.com/" + OWNER + r"/(?P<repo>[\w.-]+)\)\*\*"
    r" — \*(?P<tagline>[^*]+)\* (?P<blurb>.*?)(?: <!-- lead: (?P<lead>.*?) -->)?$", re.M)


def sync(entry, source, about):
    """Return (new entry line, problems) for one project."""
    name, repo, blurb, lead = entry["name"], entry["repo"], entry["blurb"], entry["lead"]
    hero = re.search(r'alt="' + re.escape(name) + r' — ([^"]+)"', source)
    bold = re.search(r"^\*\*(.+)\*\*\n\n(.+)$", source, re.M)
    if not hero or not bold:
        return entry[0], [f"{repo}: no hero tagline or bold opening line in its README"]
    tagline, problems = hero[1].strip(), []
    note = ""
    if bold[1].strip() == tagline:
        blurb = bold[2].strip()
    else:
        note = f" <!-- lead: {lead or bold[1]} -->"
        if lead and lead != bold[1]:
            problems.append(f"{repo}: opening line is now '{bold[1]}'; rewrite its blurb and lead comment")
    if tagline not in about:
        problems.append(f"{repo}: About text does not contain the tagline '{tagline}'")
    line = f"- **[{name}](https://github.com/{OWNER}/{repo})** — *{tagline}* {blurb}{note}"
    return line, problems


def gh(*args):
    return subprocess.run(["gh", *args], check=True, capture_output=True, text=True).stdout


def main():
    text, problems, listed = README.read_text(encoding="utf-8"), [], set()
    repos = {r["name"]: r for r in json.loads(gh(
        "repo", "list", OWNER, "--visibility", "public", "--source", "--no-archived",
        "--limit", "200", "--json", "name,description"))}

    def replace(entry):
        repo = entry["repo"]
        listed.add(repo)
        if repo not in repos:
            problems.append(f"{repo}: listed, but not an active public repository")
            return entry[0]
        source = gh("api", f"repos/{OWNER}/{repo}/readme", "-H", "Accept: application/vnd.github.raw")
        line, found = sync(entry, source, repos[repo]["description"] or "")
        problems.extend(found)
        return line

    updated = ENTRY.sub(replace, text)
    problems += [f"{r}: public, but missing from Projects" for r in sorted(set(repos) - listed - {OWNER})]
    if updated != text:
        README.write_text(updated, encoding="utf-8")
        print("README.md updated")
    for p in problems:
        print(f"::error::{p}")
    return 1 if problems else 0


def test():
    old = ENTRY.search(f"- **[App](https://github.com/{OWNER}/app)** — *Old.* Old blurb.")
    src = '<img alt="App — New.">\n\n**New.**\n\nNew blurb.\n'
    line, bad = sync(old, src, "New. About.")
    assert line.endswith("— *New.* New blurb.") and not bad
    assert sync(old, src, "Old. About.")[1]
    story = src.replace("**New.**", "**A story.**")
    line, bad = sync(old, story, "New.")
    assert line.endswith("— *New.* Old blurb. <!-- lead: A story. -->") and not bad
    kept = ENTRY.search(line)
    assert sync(kept, story, "New.") == (line, [])
    assert sync(kept, story.replace("A story", "Another"), "New.")[1]
    assert sync(old, "nothing", "New.")[1]
    print("ok")


if __name__ == "__main__":
    sys.exit(test() if "--test" in sys.argv else main())
