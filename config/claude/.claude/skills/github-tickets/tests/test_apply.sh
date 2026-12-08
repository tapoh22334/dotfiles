#!/usr/bin/env bash
# Offline regression tests for apply.sh's --check, --plan and --verify.
# A fake gh (fake_gh.py) answers from a JSON file, so no GitHub access is needed.
#   bash tests/test_apply.sh
set -uo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
APPLY="$HERE/../scripts/apply.sh"
WORK="$(mktemp -d)"; trap 'rm -rf "$WORK"' EXIT
mkdir -p "$WORK/bin"
ln -s "$HERE/fake_gh.py" "$WORK/bin/gh"
export PATH="$WORK/bin:$PATH" FAKE_GH_DATA="$WORK/gh.json"

# Epic #1 > Story #13 (closed) > Subtasks #14, #15 (closed); Task #19 (open) under #1.
cat >"$FAKE_GH_DATA" <<'JSON'
{"labels": ["type::epic", "type::story", "type::subtask", "type::task", "idea"],
 "issues": {
  "1":  {"title": "親の Epic", "state": "OPEN", "labels": ["type::epic"]},
  "13": {"title": "閉じた Story", "state": "CLOSED", "labels": ["type::story"], "parent": 1},
  "14": {"title": "閉じた Subtask", "state": "CLOSED", "labels": ["type::subtask"], "parent": 13},
  "15": {"title": "別の Subtask", "state": "CLOSED", "labels": ["type::subtask"], "parent": 13},
  "19": {"title": "開いた Task", "state": "OPEN", "labels": ["type::task", "idea"], "parent": 1}
 }}
JSON

PASS=0; FAILED=0
indent() { while IFS= read -r line; do printf '    %s\n' "$line"; done <<<"$1"; }
# check <name> <expected exit> <pattern that must match> <pattern that must not match> <apply.sh args...>
check() {
  local name="$1" want_rc="$2" must="$3" mustnot="$4"; shift 4
  local out rc
  out="$("$APPLY" "$@" 2>&1)"; rc=$?
  if [ "$rc" -ne "$want_rc" ]; then
    echo "FAIL $name: exit $rc, want $want_rc"; indent "$out"; FAILED=$((FAILED+1)); return
  fi
  if [ -n "$must" ] && ! grep -qE -- "$must" <<<"$out"; then
    echo "FAIL $name: no line matching /$must/"; indent "$out"; FAILED=$((FAILED+1)); return
  fi
  if [ -n "$mustnot" ] && grep -qE -- "$mustnot" <<<"$out"; then
    echo "FAIL $name: a line matches /$mustnot/"; indent "$out"; FAILED=$((FAILED+1)); return
  fi
  echo "ok   $name"; PASS=$((PASS+1))
}
# manifest <name> <yaml body>: writes $WORK/<name>.yml with the common header.
manifest() {
  printf 'repo: o/r\nproject:\n  number: 4\n  owner: o\n%s\n' "$2" >"$WORK/$1.yml"
  echo "$WORK/$1.yml"
}

GOOD="$(manifest good '
epics:
  - issue: 1
    title: 親の Epic
    children:
      - issue: 13
        title: 閉じた Story
        children:
          - issue: 14
            title: 閉じた Subtask
          - issue: 15
            title: 別の Subtask
      - issue: 19
        level: task
        title: 開いた Task
        labels: [idea]')"
check "matching tree verifies" 0 "verified: manifest matches GitHub" "" --verify "$GOOD"

# A pinned number that points at another issue must not pass as a match.
SWAP="$(manifest swap "$(sed -e 's/issue: 14$/issue: X/' -e 's/issue: 15$/issue: 14/' -e 's/issue: X$/issue: 15/' "$GOOD" | tail -n +5)")"
check "swapped pins fail preflight" 1 "#15 is titled" "" --check "$SWAP"
check "swapped pins fail verify" 1 "✗ #15 is titled" "" --verify "$SWAP"

# A pinned Subtask or Task with a child would be a level the hierarchy has no room for.
KID="$(manifest kid '
epics:
  - issue: 1
    title: 親の Epic
    children:
      - issue: 13
        title: 閉じた Story
        children:
          - issue: 14
            title: 閉じた Subtask
            children:
              - title: 四段目')"
check "child under pinned subtask is refused" 1 "subtask '閉じた Subtask' has children" "" --check "$KID"
TASKKID="$(manifest taskkid '
epics:
  - issue: 1
    title: 親の Epic
    children:
      - issue: 19
        level: task
        title: 開いた Task
        labels: [idea]
        children:
          - title: Task の子')"
check "child under pinned task is refused" 1 "task '開いた Task' has children" "" --check "$TASKKID"

# Closed issues are marked; new work under a closed parent is warned about.
check "plan marks closed issues" 0 "#13 閉じた Story .*\(closed\)" "#19 .*\(closed\)" --plan "$GOOD"
check "verify marks closed issues" 0 "✓ #14 閉じた Subtask \(closed\)" "" --verify "$GOOD"
UNDER="$(manifest under '
epics:
  - issue: 1
    title: 親の Epic
    children:
      - issue: 13
        title: 閉じた Story
        children:
          - title: 閉じた親の下の新しい作業')"
check "new child under closed parent is warned" 0 "new node .* goes under closed #13" "" --plan "$UNDER"

# After one node fails, later nodes that match are still reported.
BADLABEL="$(manifest badlabel "$(sed 's/^        title: 閉じた Story$/        title: 閉じた Story\n        labels: [missing]/' "$GOOD" | tail -n +5)")"
check "verify reports nodes after a failure" 1 "✓ #19 開いた Task" "" --verify "$BADLABEL"

# A label is read from the label list, not found anywhere in the JSON.
QUOTE="$(manifest quote '
tasks:
  - issue: 30
    title: 末尾が引用符の題名 x"idea
    labels: [idea]')"
python3 - "$FAKE_GH_DATA" <<'PY'
import json, sys
d = json.load(open(sys.argv[1], encoding="utf-8"))
d["issues"]["30"] = {"title": '末尾が引用符の題名 x"idea', "state": "OPEN", "labels": ["type::task"]}
json.dump(d, open(sys.argv[1], "w", encoding="utf-8"), ensure_ascii=False)
PY
check "label in the title is not a label" 1 "✗ #30 missing label idea" "" --verify "$QUOTE"

echo; echo "$PASS passed, $FAILED failed"
[ "$FAILED" -eq 0 ]
