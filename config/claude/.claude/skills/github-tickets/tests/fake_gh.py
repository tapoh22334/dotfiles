#!/usr/bin/env python3
"""Stand-in for 'gh', so apply.sh can run offline in every mode.

apply.sh calls GitHub only through 'gh api -i' (REST, via ghapi.py), so this
answers only those calls, from the fake GitHub in $FAKE_GH_DATA (JSON):

  {"repo": "o/r",                        # the repo's real (canonical) name
   "aliases": ["old/r"],                 # names that redirect to it (a transfer)
   "owners": {"org": "Organization"},    # login -> type; default "User"
   "issues": {"13": {"title": "...", "state": "OPEN", "labels": ["type::story"],
                     "parent": 1, "board": true, "archived": false, "pr": false}},
   "other_board": [["o/other", 19]],     # board items from other repos
   "labels": ["type::story"],
   "milestones": [{"number": 1, "title": "M1"}],
   "rate_limit": {"fail": 2, "reset_in": 10, "resource": "graphql"}}

"board" defaults to true. With "rate_limit", the first "fail" calls answer 403
with the headers GitHub sends at a limit. Anything else -- gh issue/project
subcommands, GraphQL, unknown paths -- exits 2, so a call that slips back to
GraphQL shows up as a test failure instead of passing silently. Writes (POST)
change the JSON file, so a test can apply a manifest and then verify it.
"""
import json
import os
import sys
import time
from urllib.parse import parse_qs, urlsplit

NL = chr(10)
DATA = os.environ["FAKE_GH_DATA"]
data = json.load(open(DATA, encoding="utf-8"))
issues = data.setdefault("issues", {})
REPO = data.get("repo", "o/r")
a = sys.argv[1:]


def save():
    with open(DATA, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)


def reply(status, body, headers=None):
    lines = [f"HTTP/2.0 {status} X"] + [f"{k}: {v}" for k, v in (headers or {}).items()]
    sys.stdout.write(NL.join(lines) + NL + NL + json.dumps(body, ensure_ascii=False))
    if status >= 400:
        print(f"gh: {body.get('message', 'error')} (HTTP {status})", file=sys.stderr)
        sys.exit(1)
    sys.exit(0)


def unhandled():
    print(f"fake gh: unhandled call: {a}", file=sys.stderr)
    sys.exit(2)


if a[:2] != ["api", "-i"] or "graphql" in a:
    unhandled()
method = a[a.index("-X") + 1] if "-X" in a else "GET"
path = next(x for x in a[2:] if x not in ("-X", method, "--input", "-"))
payload = json.loads(sys.stdin.read() or "{}") if "--input" in a else {}
with open(DATA + ".log", "a", encoding="utf-8") as f:
    f.write(f"{method} {path}" + NL)

rl = data.get("rate_limit")
if rl:
    counter = DATA + ".calls"
    n = int(open(counter).read()) if os.path.exists(counter) else 0
    open(counter, "w").write(str(n + 1))
    if n < rl.get("fail", 0):
        headers = {"X-Ratelimit-Remaining": "0", "X-Ratelimit-Resource": rl.get("resource", "core"),
                   "X-Ratelimit-Reset": str(int(time.time()) + rl.get("reset_in", 60))}
        reply(403, {"message": "API rate limit exceeded for user ID 1."}, headers)

u = urlsplit(path.lstrip("/"))
parts = u.path.split("/")
q = {k: v[0] for k, v in parse_qs(u.query).items()}


def page(items, size=2):
    """Two per page, so every caller has to follow Link headers."""
    start = int(q.get("after", "0"))
    chunk = items[start:start + size]
    headers = {}
    if start + size < len(items):
        rest = "&".join(f"{k}={v}" for k, v in q.items() if k != "after")
        headers["Link"] = f'<https://api.github.com/{u.path}?{rest}&after={start + size}>; rel="next"'
    reply(200, chunk, headers)


def repo_ok(owner, name):
    full = f"{owner}/{name}"
    return full.lower() == REPO.lower() or full in data.get("aliases", [])


def issue_json(n, i):
    d = {"number": int(n), "id": 1000 + int(n), "title": i["title"], "state": i["state"].lower(),
         "labels": [{"name": x} for x in i.get("labels", [])]}
    if i.get("parent"):
        d["parent_issue_url"] = f"https://api.github.com/repos/{REPO}/issues/{i['parent']}"
    if i.get("pr"):
        d["pull_request"] = {"url": "x"}
    return d


def by_id(iid):
    return next((n for n in issues if 1000 + int(n) == iid), None)


if parts == ["user"]:
    reply(200, {"login": "o"}, {"X-Oauth-Scopes": data.get("scopes", "gist, project, repo")})
if len(parts) == 2 and parts[0] == "users":
    reply(200, {"login": parts[1], "type": data.get("owners", {}).get(parts[1], "User")})
if len(parts) >= 4 and parts[0] in ("users", "orgs") and parts[2] == "projectsV2":
    if len(parts) == 4:
        reply(200, {"id": 1, "number": int(parts[3])})
    if parts[4:] == ["items"] and method == "GET":
        items = [{"content": {"number": int(n), "repository_url": f"https://api.github.com/repos/{REPO}"},
                  "archived_at": "2026-01-01T00:00:00Z" if i.get("archived") else None}
                 for n, i in issues.items() if i.get("board", True) is True and not i.get("pr")]
        items += [{"content": {"number": num, "repository_url": f"https://api.github.com/repos/{r}"},
                   "archived_at": None} for r, num in data.get("other_board", [])]
        want = q.get("q", "")
        if want.startswith("repo:"):
            items = [x for x in items if x["content"]["repository_url"].lower().endswith("/" + want[5:].lower())]
        page(items)
    if parts[4:] == ["items"] and method == "POST":
        n = by_id(payload.get("id"))
        if n is None:
            reply(404, {"message": "Not Found"})
        if issues[n].get("board", True):
            reply(422, {"message": "Validation Failed", "errors": [{"message": "Content already exists in this project"}]})
        # "board_lag": the item list (filtered through search) does not show a
        # new item yet, as on GitHub right after an add.
        issues[n]["board"] = "lag" if data.get("board_lag") else True
        save()
        reply(201, {"id": 1})
if len(parts) >= 3 and parts[0] == "repos":
    if not repo_ok(parts[1], parts[2]):
        reply(404, {"message": "Not Found"})
    rest = parts[3:]
    if rest == []:
        reply(200, {"full_name": REPO})
    if rest == ["issues"] and method == "GET":
        state = q.get("state", "open")
        rows = [issue_json(n, i) for n, i in sorted(issues.items(), key=lambda x: int(x[0]))
                if state == "all" or i["state"].lower() == state]
        page(rows)
    if rest == ["issues"] and method == "POST":
        n = str(max([int(x) for x in issues] + [0]) + 1)
        issues[n] = {"title": payload["title"], "state": "OPEN", "labels": payload.get("labels", []),
                     "board": False}
        save()
        reply(201, issue_json(n, issues[n]))
    if len(rest) == 2 and rest[0] == "issues":
        if rest[1] not in issues:
            reply(404, {"message": "Not Found"})
        reply(200, issue_json(rest[1], issues[rest[1]]))
    if len(rest) == 3 and rest[0] == "issues" and rest[2] == "sub_issues" and method == "POST":
        child = by_id(payload.get("sub_issue_id"))
        if child is None or rest[1] not in issues:
            reply(404, {"message": "Not Found"})
        issues[child]["parent"] = int(rest[1])
        save()
        reply(201, issue_json(rest[1], issues[rest[1]]))
    if rest == ["labels"] and method == "GET":
        page([{"name": x} for x in data.get("labels", [])])
    if rest == ["labels"] and method == "POST":
        if payload["name"] in data.setdefault("labels", []):
            reply(422, {"message": "Validation Failed"})
        data["labels"].append(payload["name"])
        save()
        reply(201, {"name": payload["name"]})
    if rest == ["milestones"]:
        page(data.get("milestones", []))
unhandled()
