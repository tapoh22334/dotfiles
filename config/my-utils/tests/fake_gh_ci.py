#!/usr/bin/env python3
"""Stand-in for 'gh' in test_gh_ci_wait.sh. Answers only 'gh api -i' (REST).

$FAKE_CI is a JSON scenario: {"state": "open", "polls": [{"runs": [...], "statuses": [...]}, ...],
"rate_limit_first": N}. Each read of the pull request moves to the next poll (the last one
repeats). A run is {"name", "status", "conclusion"}; a status is {"context", "state"}.
"merge_states" gives the PR's mergeable_state per read (default "clean"). "trees" maps a ref (the
head's SHA or the base branch "main") to its workflow files, "truncated", or an HTTP status to
fail with; a ref left out has one workflow. Every tree read is appended to $FAKE_CI.trees.
"""
import json
import os
import sys
import time

NL = chr(10)
sc = json.load(open(os.environ["FAKE_CI"]))
counter = os.environ["FAKE_CI"] + ".n"
a = sys.argv[1:]
if a[:2] != ["api", "-i"] or "graphql" in a:
    print(f"fake gh: unhandled call: {a}", file=sys.stderr)
    sys.exit(2)
path = a[2].split("?")[0]


def reply(status, body, headers=None):
    lines = [f"HTTP/2.0 {status} X"] + [f"{k}: {v}" for k, v in (headers or {}).items()]
    sys.stdout.write(NL.join(lines) + NL + NL + json.dumps(body))
    sys.exit(0 if status < 400 else 1)


n = int(open(counter).read()) if os.path.exists(counter) else 0
if n < sc.get("down_first", 0) and "/pulls/" in path:
    open(counter, "w").write(str(n + 1))
    print("gh: connect: connection refused", file=sys.stderr)
    sys.exit(1)
if "/pulls/" in path:
    n += 1
    open(counter, "w").write(str(n))
    if n <= sc.get("rate_limit_first", 0):
        reply(403, {"message": "API rate limit exceeded"},
              {"X-Ratelimit-Remaining": "0", "X-Ratelimit-Reset": str(int(time.time()) + 30)})
    shas = sc.get("shas", ["abcdef1234"])
    states = sc.get("merge_states", ["clean"])
    reply(200, {"state": sc.get("state", "open"), "merged_at": sc.get("merged_at"), "head": {"sha": shas[min(n, len(shas)) - 1]},
                "base": {"ref": "main"}, "mergeable_state": states[min(n, len(states)) - 1]})
if "/git/trees/" in path:
    ref = path.split("/git/trees/")[1]
    open(os.environ["FAKE_CI"] + ".trees", "a").write(ref + NL)
    files = sc.get("trees", {}).get(ref, [".github/workflows/ci.yml"])
    if isinstance(files, int):
        # 403 stands for a rate limit that lifts in two hours
        reply(files, {"message": "API rate limit exceeded" if files == 403 else "no"},
              {"X-Ratelimit-Remaining": "0", "X-Ratelimit-Reset": str(int(time.time()) + 7200)} if files == 403 else None)
    cut = files == "truncated"
    reply(200, {"truncated": cut, "tree": [{"path": "README.md"}, {"path": ".github/workflows"}]
                + [{"path": f} for f in ([] if cut else files)]})
poll = sc["polls"][min(max(n - 1, 0), len(sc["polls"]) - 1)]
if "/check-runs" in path:
    reply(200, {"check_runs": poll.get("runs", [])})
if path.endswith("/status"):
    reply(200, {"statuses": poll.get("statuses", [])})
print(f"fake gh: unhandled path: {path}", file=sys.stderr)
sys.exit(2)
