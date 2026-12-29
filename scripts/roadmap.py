#!/usr/bin/env python3
"""Keep the GitHub milestones in step with docs/roadmap.md.

  roadmap.py          report what differs, change nothing (exit 1 if anything does)
  roadmap.py --apply  create missing milestones and assign the issues to them

The table in docs/roadmap.md gives the milestones and their order. An issue belongs to the one
its title names, as in "[M4] ...". Issues are never created here, so running it again duplicates
nothing. It also checks that every gate depends on the one before it and links its own issues.
Needs `gh`, logged in.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
RELEASE = 99  # The tracker of the issues marked [1.0].


def gh(*words, data=None):
    done = subprocess.run(["gh", *words], input=None if data is None else json.dumps(data),
                          capture_output=True, text=True, encoding="utf-8", cwd=ROOT)
    if done.returncode:
        raise SystemExit(f"gh {' '.join(words[:3])}: {done.stderr.strip()}")
    return json.loads(done.stdout) if done.stdout.strip() else None


def gates(page):
    """[(tag, title, gate issue, what it must demonstrate)] in execution order."""
    rows = re.findall(r"^\| \[(M\d+) · (.+?) \(#(\d+)\)\]\([^)]*\) \| \d+ \| (.+?) \|$", page, re.M)
    return [(tag, title, int(issue), proof) for tag, title, issue, proof in rows]


def tag_of(title):
    found = re.match(r"\[(M\d+|1\.0)\] ", title)
    return found and found.group(1)


def wanted(rows):
    """Tag to (title, description). Numbers in front keep GitHub's list in execution order."""
    out = {}
    for i, (tag, title, issue, proof) in enumerate(rows):
        after = f" After {rows[i - 1][0]}." if i else ""
        out[tag] = (f"{i + 1:02} · {tag} {title}", f"Gate: #{issue}.{after} {proof}")
    out["1.0"] = (f"{len(rows) + 1:02} · 1.0 Release", f"Tracker: #{RELEASE}.")
    return out


def link_problems(rows, issues):
    """Gates that do not follow each other, and issues their gate does not list."""
    out = []
    for before, (tag, _, gate, _) in zip([None, *rows], rows):
        if gate not in issues:
            out.append(f"{tag}: its gate #{gate} does not exist")
            continue
        body = issues[gate]["body"] or ""
        needs = re.search(r"^\*\*Depends on:\*\*(.*)$", body, re.M)
        if before and not (needs and re.search(rf"#{before[2]}\b", needs.group(1))):
            out.append(f"{tag}: #{gate} does not depend on #{before[2]}")
        for number, issue in issues.items():
            if number != gate and tag_of(issue["title"]) == tag and not re.search(rf"#{number}\b", body):
                out.append(f"{tag}: #{gate} does not list #{number}")
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--apply", action="store_true")
    apply = parser.parse_args().apply
    rows = gates((ROOT / "docs/roadmap.md").read_text(encoding="utf-8"))
    plan = wanted(rows)
    pages = gh("api", "--paginate", "--slurp", "repos/{owner}/{repo}/issues?state=all&per_page=100")
    issues = {i["number"]: i for page in pages for i in page if "pull_request" not in i}
    there = {m["title"]: m for page in gh("api", "--paginate", "--slurp",
             "repos/{owner}/{repo}/milestones?state=all&per_page=100") for m in page}
    problems = link_problems(rows, issues)

    numbers = {}
    for tag, (title, about) in plan.items():
        old = there.get(title)
        if old is None and apply:
            old = gh("api", "repos/{owner}/{repo}/milestones", "--input", "-", data={"title": title, "description": about})
            print("created", title)
        if old is None:
            problems.append(f"no milestone \"{title}\"")
            continue
        numbers[tag] = old["number"]
        # A milestone is done when all its issues are.
        mine = [i for i in issues.values() if tag_of(i["title"]) == tag]
        state = "closed" if mine and all(i["state"] == "closed" for i in mine) else "open"
        if (old["state"], old["description"]) != (state, about):
            if apply:
                gh("api", "-X", "PATCH", f"repos/{{owner}}/{{repo}}/milestones/{old['number']}", "--input", "-",
                   data={"state": state, "description": about})
                print(state, title)
            else:
                problems.append(f"\"{title}\" should be {state} and say: {about}")

    moves = []
    for number, issue in sorted(issues.items()):
        tag = tag_of(issue["title"])
        if tag and (issue["milestone"] or {}).get("title") != plan[tag][0]:
            moves.append((number, tag))
    if apply:
        def move(item):
            gh("api", "-X", "PATCH", f"repos/{{owner}}/{{repo}}/issues/{item[0]}", "--input", "-",
               data={"milestone": numbers[item[1]]})
        with ThreadPoolExecutor(4) as pool:
            list(pool.map(move, moves))
        print(f"assigned {len(moves)} issues")
    else:
        problems += [f"#{number} is not in {tag}" for number, tag in moves]
    print("\n".join(problems) or f"{len(plan)} milestones match docs/roadmap.md")
    return bool(problems)


if __name__ == "__main__":
    sys.exit(main())
