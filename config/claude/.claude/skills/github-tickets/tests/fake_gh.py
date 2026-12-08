#!/usr/bin/env python3
"""Stand-in for `gh`, so apply.sh's --check, --plan and --verify can run offline.

Reads the fake GitHub from $FAKE_GH_DATA (JSON):
  {"issues": {"13": {"title": "...", "state": "OPEN", "labels": ["type::story"],
                     "parent": 1, "board": true}},
   "labels": ["type::story"]}
Only the calls apply.sh makes in those three modes are answered. Anything else
exits 2, so a new gh call shows up as a test failure instead of passing silently.
"""
import json
import os
import re
import sys

data = json.load(open(os.environ["FAKE_GH_DATA"], encoding="utf-8"))
issues = data["issues"]
a = sys.argv[1:]


def opt(name):
    return a[a.index(name) + 1] if name in a else None


if a[:2] == ["auth", "status"]:
    print("  - Token scopes: 'gist', 'project', 'repo'", file=sys.stderr)
elif a[:2] == ["project", "view"]:
    print("{}")
elif a[:2] == ["issue", "list"]:
    for n, i in issues.items():
        if i["state"] == "OPEN":
            print(f"{n}\t{i['title']}")
elif a[:2] == ["label", "list"]:
    print("\n".join(data.get("labels", [])))
elif a[:2] == ["issue", "view"]:
    n = a[2]
    if n not in issues:
        sys.exit(1)
    i = issues[n]
    full = {"number": int(n), "title": i["title"], "state": i["state"],
            "labels": [{"name": l} for l in i["labels"]],
            "projectItems": [{"title": "All Work"}] if i.get("board", True) else []}
    out = {k: full[k] for k in opt("--json").split(",")}
    print(json.dumps(out, ensure_ascii=False, separators=(",", ":")))
elif a[:2] == ["api", "graphql"]:
    q = next(x for x in a if x.startswith("query="))
    p = int(re.search(r"issue\(number:(\d+)\)", q).group(1))
    for n, i in issues.items():
        if i.get("parent") == p:
            print(n)
else:
    print(f"fake gh: unhandled call: {a}", file=sys.stderr)
    sys.exit(2)
