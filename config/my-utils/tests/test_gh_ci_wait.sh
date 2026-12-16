#!/usr/bin/env bash
# Offline tests for gh-ci-wait. A fake gh answers REST from a scenario file and
# refuses anything else (GraphQL included); a fake clock makes waits instant.
#   bash config/my-utils/tests/test_gh_ci_wait.sh
set -uo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
WAIT="$HERE/../bin/gh-ci-wait"
WORK="$(mktemp -d)"; trap 'rm -rf "$WORK"' EXIT
mkdir -p "$WORK/bin"
ln -s "$HERE/fake_gh_ci.py" "$WORK/bin/gh"
export PATH="$WORK/bin:$PATH" GH_CI_WAIT_FAKE_CLOCK=1

PASS=0; FAILED=0
# check <name> <expected exit> <pattern that must match> <scenario json> [gh-ci-wait args...]
check() {
  local name="$1" want_rc="$2" must="$3" scenario="$4"; shift 4
  export FAKE_CI="$WORK/$PASS-$FAILED.json"
  printf '%s' "$scenario" >"$FAKE_CI"; rm -f "$FAKE_CI.n"
  local out rc
  out="$("$WAIT" -R o/r 7 "$@" 2>&1)"; rc=$?
  if [ "$rc" -ne "$want_rc" ]; then
    echo "FAIL $name: exit $rc, want $want_rc"; printf '    %s\n' "$out"; FAILED=$((FAILED+1)); return
  fi
  if ! grep -qE -- "$must" <<<"$out"; then
    echo "FAIL $name: no line matching /$must/"; printf '    %s\n' "$out"; FAILED=$((FAILED+1)); return
  fi
  echo "ok   $name"; PASS=$((PASS+1))
}

OK='{"name":"build","status":"completed","conclusion":"success"}'
RUN='{"name":"build","status":"in_progress","conclusion":null}'
check "waits while pending, then passes" 0 "✓ build \(success\)" \
  "{\"polls\":[{\"runs\":[$RUN]},{\"runs\":[$RUN]},{\"runs\":[$OK]}]}"
check "a failed check fails" 1 "✗ build \(failure\)" \
  '{"polls":[{"runs":[{"name":"build","status":"completed","conclusion":"failure"}]}]}'
check "skipped and neutral count as passed" 0 "3 checks, 0 pending, 0 failed" \
  "{\"polls\":[{\"runs\":[$OK,{\"name\":\"a\",\"status\":\"completed\",\"conclusion\":\"skipped\"},{\"name\":\"b\",\"status\":\"completed\",\"conclusion\":\"neutral\"}]}]}"
check "a pending commit status is waited for" 0 "✓ ci/legacy \(success\)" \
  "{\"polls\":[{\"runs\":[$OK],\"statuses\":[{\"context\":\"ci/legacy\",\"state\":\"pending\"}]},{\"runs\":[$OK],\"statuses\":[{\"context\":\"ci/legacy\",\"state\":\"success\"}]}]}"
check "no checks is not done" 3 "no checks on abcdef1 after 600s" '{"polls":[{"runs":[]}]}'
check "checks registered late are waited for" 0 "✓ build" \
  "{\"polls\":[{\"runs\":[]},{\"runs\":[]},{\"runs\":[$OK]}]}"
check "pending past the timeout is not done" 124 "timed out after 300s" \
  "{\"polls\":[{\"runs\":[$RUN]}]}" --timeout 300
check "a closed PR is an error" 2 "closed without merging" '{"state":"closed","polls":[{"runs":[]}]}'
check "a rate limit is waited out" 0 "rate limited; waiting" \
  "{\"rate_limit_first\":1,\"polls\":[{\"runs\":[$OK]}]}"
check "the interval has a floor" 0 "raised to the minimum 60s" \
  "{\"polls\":[{\"runs\":[$OK]}]}" --interval 15

LINT='{"name":"lint","status":"completed","conclusion":"success"}'
check "a workflow that registers late is waited for" 1 "✗ tests \(failure\)" \
  "{\"polls\":[{\"runs\":[$LINT]},{\"runs\":[$LINT,{\"name\":\"tests\",\"status\":\"completed\",\"conclusion\":\"failure\"}]}]}"
check "--sha waits for the pushed commit" 0 "0000000: 1 checks, 1 pending" \
  "{\"shas\":[\"0000000aaa\",\"abcdef1234\"],\"polls\":[{\"runs\":[$OK]}]}" --sha abcdef1
check "a dropped connection is retried" 0 "did not answer \(1/3\)" \
  "{\"down_first\":1,\"polls\":[{\"runs\":[$OK]}]}"

echo; echo "$PASS passed, $FAILED failed"
[ "$FAILED" -eq 0 ]
