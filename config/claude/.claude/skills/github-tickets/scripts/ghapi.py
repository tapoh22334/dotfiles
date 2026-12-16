#!/usr/bin/env python3
"""Call the GitHub REST API through 'gh api', and tell a rate limit apart from other errors.

Why this exists: apply.sh used to call gh issue view/list/create and GraphQL.
GraphQL's limit is shared by every session on the account, and while it was
exhausted the script reported "cannot be read -- check the number" or "project
not reachable", which sent sessions chasing a wrong number or an auth problem.
'gh api rate_limit' cannot be trusted either: it reported 3,128 GraphQL points
left while the same token's GraphQL calls returned RATE_LIMIT (2026-12-16).
So the limit is read from the failing response itself: its status, the
X-RateLimit-* and Retry-After headers, and the error message.

  ghapi.py [-X METHOD] [--paginate] [--input JSON] [--scopes] PATH

Prints the JSON body (a merged array with --paginate), or with --scopes the
X-OAuth-Scopes header. Exit codes:
  0   success
  1   HTTP error that is not a rate limit (the body is printed to stdout)
  75  rate limited, and waiting would take too long or the retries ran out
Environment:
  GT_RATE_RETRIES   how many times to wait and retry (default 3)
  GT_RATE_MAX_WAIT  longest single wait in seconds (default 300); a limit that
                    resets later than this stops at once instead of sleeping
  GT_NO_SLEEP=1     print the wait instead of sleeping (tests)
  GT_LIMIT_FILE     also write the rate-limit message here, so a caller that
                    ran this in a subshell can tell a limit from other errors
  GT_QUIET_ERRORS=1 do not print non-limit HTTP errors to stderr
"""
import json
import os
import re
import subprocess
import sys
import time

RATE_EXIT = 75
NL = chr(10)


def parse(raw):
    """Split 'gh api -i' output into (status, headers, body text)."""
    text = raw.replace(chr(13), "")
    head, sep, body = text.partition(NL + NL)
    if not sep or not head.startswith("HTTP/"):
        return None, {}, text
    lines = head.split(NL)
    m = re.match(r"HTTP/\S+\s+(\d+)", lines[0])
    status = int(m.group(1)) if m else None
    headers = {}
    for line in lines[1:]:
        k, _, v = line.partition(":")
        headers[k.strip().lower()] = v.strip()
    return status, headers, body


def call(method, path, payload):
    cmd = ["gh", "api", "-i", "-X", method, path]
    if payload is not None:
        cmd += ["--input", "-"]
    p = subprocess.run(cmd, input=payload, capture_output=True, text=True)
    status, headers, body = parse(p.stdout)
    return p.returncode, status, headers, body, p.stderr


def rate_limit_wait(status, headers, body, stderr):
    """Seconds until the limit lifts (None when unknown), or False if not a limit."""
    text = (body + " " + stderr).lower()
    graphql_limited = False
    try:
        doc = json.loads(body) if body.strip() else None
        errs = doc.get("errors") if isinstance(doc, dict) else None
        graphql_limited = any(isinstance(e, dict) and str(e.get("type", "")).upper().startswith("RATE_LIMIT")
                              for e in errs or [])
    except ValueError:
        pass
    limited = graphql_limited or "rate limit" in text or "rate_limit" in text or (
        status in (403, 429) and (headers.get("x-ratelimit-remaining") == "0" or "retry-after" in headers))
    if not limited:
        return False
    if headers.get("retry-after", "").isdigit():
        return int(headers["retry-after"])
    reset = headers.get("x-ratelimit-reset", "")
    if reset.isdigit():
        return max(0, int(reset) - int(time.time()))
    return None


def stop(headers, wait):
    resource = headers.get("x-ratelimit-resource") or ("secondary" if "retry-after" in headers else "unknown")
    if wait is None:
        when = "reset time unknown (a secondary limit usually lifts within minutes to an hour)"
    else:
        at = time.strftime("%H:%M %Z", time.localtime(time.time() + wait))
        when = f"resets around {at} (in {max(1, round(wait / 60))} min)"
    msg = (f"✗ GitHub API rate limit (resource: {resource}) — not a wrong number or an auth problem. "
           f"{when}. Rerun after that.")
    print(msg, file=sys.stderr)
    if os.environ.get("GT_LIMIT_FILE"):
        with open(os.environ["GT_LIMIT_FILE"], "w", encoding="utf-8") as f:
            f.write(msg + NL)
    sys.exit(RATE_EXIT)


def request(method, path, payload):
    retries = int(os.environ.get("GT_RATE_RETRIES", "3"))
    max_wait = int(os.environ.get("GT_RATE_MAX_WAIT", "300"))
    for attempt in range(retries + 1):
        rc, status, headers, body, stderr = call(method, path, payload)
        wait = rate_limit_wait(status, headers, body, stderr) if rc != 0 or status in (403, 429) else False
        if wait is False:
            return rc, status, headers, body, stderr
        nap = (wait if wait is not None else 60) + 1
        if attempt == retries or nap > max_wait:
            stop(headers, wait)
        print(f"  · rate limited; waiting {nap}s before retry {attempt + 1}/{retries}", file=sys.stderr)
        if os.environ.get("GT_NO_SLEEP") != "1":
            time.sleep(nap)
    stop({}, None)


def next_link(headers):
    for part in headers.get("link", "").split(","):
        m = re.search(r'<https://[^/]+/([^>]+)>;\s*rel="next"', part)
        if m:
            return m.group(1)
    return None


def main(argv):
    method, paginate, payload, scopes, path = "GET", False, None, False, None
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "-X":
            method = argv[i + 1]
            i += 1
        elif a == "--paginate":
            paginate = True
        elif a == "--input":
            payload = argv[i + 1]
            i += 1
        elif a == "--scopes":
            scopes = True
        else:
            path = a
        i += 1
    if not path:
        sys.exit("usage: ghapi.py [-X METHOD] [--paginate] [--input JSON] [--scopes] PATH")
    merged = []
    while path:
        rc, status, headers, body, stderr = request(method, path, payload)
        if rc != 0 or (status is not None and status >= 400):
            sys.stdout.write(body)
            msg = stderr.strip().splitlines()[-1] if stderr.strip() else f"HTTP {status}"
            if os.environ.get("GT_QUIET_ERRORS") != "1":
                print(msg, file=sys.stderr)
            return 1
        if scopes:
            print(headers.get("x-oauth-scopes", ""))
            return 0
        if not paginate:
            sys.stdout.write(body if body.endswith(NL) else body + NL)
            return 0
        page = json.loads(body or "[]")
        merged.extend(page if isinstance(page, list) else [page])
        path = next_link(headers)
    print(json.dumps(merged, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
