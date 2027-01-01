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

# Zero checks: say why, and stop at once when waiting cannot help (dotfiles#172)
NONE='"trees":{"abcdef1234":[],"main":[]}'
check "no workflow files ends at once" 3 "no workflow files" "{$NONE,\"polls\":[{\"runs\":[]}]}" --timeout 30
check "checks without workflow files are still waited for" 0 "✓ build" \
  "{$NONE,\"polls\":[{\"runs\":[$RUN]},{\"runs\":[$OK]}]}"
check "a merged PR without workflow files ends at once" 3 "no workflow files" \
  "{\"state\":\"closed\",\"merged_at\":\"2027-01-01T00:00:00Z\",$NONE,\"polls\":[{\"runs\":[]}]}" --timeout 30
check "a workflow only on the head waits" 3 "after 600s" '{"trees":{"main":[]},"polls":[{"runs":[]}]}'
check "a workflow only on the base waits" 3 "after 600s" '{"trees":{"abcdef1234":[]},"polls":[{"runs":[]}]}'
check "a truncated file list waits" 3 "after 600s" \
  '{"trees":{"abcdef1234":"truncated","main":[]},"polls":[{"runs":[]}]}'
check "an unreadable file list waits" 0 "✓ build" \
  "{\"trees\":{\"abcdef1234\":404,\"main\":502},\"polls\":[{\"runs\":[]},{\"runs\":[]},{\"runs\":[]},{\"runs\":[]},{\"runs\":[]},{\"runs\":[$OK]}]}"
check "--sha does not judge an older head" 0 "✓ build" \
  "{\"trees\":{\"0000000aaa\":[],\"main\":[]},\"shas\":[\"0000000aaa\",\"abcdef1234\"],\"polls\":[{\"runs\":[]},{\"runs\":[$OK]}]}" --sha abcdef1
check "the file list is read once per commit" 3 "after 600s" '{"polls":[{"runs":[]}]}'
if [ "$(wc -l <"$FAKE_CI.trees" 2>/dev/null || echo 0)" -le 2 ]; then echo "ok   at most two tree reads"; PASS=$((PASS+1))
else echo "FAIL tree reads: $(wc -l <"$FAKE_CI.trees")"; FAILED=$((FAILED+1)); fi
check "a conflict ends without the grace" 3 "conflict" \
  '{"merge_states":["dirty"],"polls":[{"runs":[]}]}' --timeout 90
check "one dirty read is not enough" 0 "✓ build" \
  "{\"merge_states\":[\"dirty\",\"clean\"],\"polls\":[{\"runs\":[]},{\"runs\":[]},{\"runs\":[$OK]}]}"
check "a conflict that comes and goes is not two in a row" 0 "✓ build" \
  "{\"merge_states\":[\"dirty\",\"clean\",\"dirty\",\"clean\"],\"polls\":[{\"runs\":[]},{\"runs\":[]},{\"runs\":[]},{\"runs\":[$OK]}]}"
check "conflicts on two commits are not added up" 0 "✓ build" \
  "{\"merge_states\":[\"dirty\"],\"shas\":[\"0000000aaa\",\"abcdef1234\"],\"polls\":[{\"runs\":[]},{\"runs\":[]},{\"runs\":[$OK]}]}"
check "a rate limit on the file list is a rate limit" 75 "rate limit" \
  '{"trees":{"abcdef1234":403},"polls":[{"runs":[]}]}'
check "checks on a conflicting PR are waited for" 0 "✓ build" \
  "{\"merge_states\":[\"dirty\"],\"polls\":[{\"runs\":[$RUN]},{\"runs\":[$RUN]},{\"runs\":[$RUN]},{\"runs\":[$OK]}]}"

QUEUED='{"name":"gitleaks","status":"queued","conclusion":null}'
check "a timeout names the unfinished checks" 124 "· build \(in_progress\)" \
  "{\"polls\":[{\"runs\":[$RUN,$QUEUED]}]}" --timeout 120
check "a timeout with everything queued points at the runner" 124 "· gitleaks \(queued\)" \
  "{\"polls\":[{\"runs\":[$OK,$QUEUED]}]}" --timeout 120
check "... and says so" 124 "waiting for a runner" "{\"polls\":[{\"runs\":[$OK,$QUEUED]}]}" --timeout 120
check "a running check among the unfinished" 124 "· gitleaks \(queued\)" \
  "{\"polls\":[{\"runs\":[$RUN,$QUEUED]}]}" --timeout 120
rm -f "$FAKE_CI.n"; out="$("$WAIT" -R o/r 7 --timeout 120 2>&1)"
if grep -q "waiting for a runner" <<<"$out"; then echo "FAIL ... is not called a runner wait"; FAILED=$((FAILED+1))
else echo "ok   ... is not called a runner wait"; PASS=$((PASS+1)); fi
check "a pending commit status is named too" 124 "· ci/legacy \(pending\)" \
  '{"polls":[{"runs":[],"statuses":[{"context":"ci/legacy","state":"pending"}]}]}' --timeout 120

echo; echo "$PASS passed, $FAILED failed"
[ "$FAILED" -eq 0 ]
