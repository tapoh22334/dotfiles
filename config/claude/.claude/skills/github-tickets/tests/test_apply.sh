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
  "19": {"title": "開いた Task", "state": "OPEN", "labels": ["type::task", "idea"], "parent": 1},
  "21": {"title": "閉じた Task", "state": "CLOSED", "labels": ["type::task"]}
 }}
JSON
cp "$FAKE_GH_DATA" "$WORK/base.json"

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

# ---- the board is read from the project's side (dotfiles#154) -----------------
# fresh <json>: replaces the fake GitHub.
fresh() { printf '%s' "$1" >"$FAKE_GH_DATA"; rm -f "$FAKE_GH_DATA.calls"; }
# An org repo's issue on a user's board: the issue's own projectItems came back
# empty for this pair, so verify used to say "NOT on project board".
printf 'repo: org/r\nproject:\n  number: 4\n  owner: o\ntasks:\n  - issue: 5\n    title: 組織の Task\n' >"$WORK/org.yml"
ORGM="$WORK/org.yml"
fresh '{"repo": "org/r", "owners": {"org": "Organization"}, "labels": ["type::task"],
 "issues": {"5": {"title": "組織の Task", "state": "OPEN", "labels": ["type::task"]}}}'
check "org issue on a user board verifies" 0 "✓ #5 組織の Task" "NOT on project board" --verify "$ORGM"
fresh '{"repo": "org/r", "labels": ["type::task"], "other_board": [["o/r", 5]],
 "issues": {"5": {"title": "組織の Task", "state": "OPEN", "labels": ["type::task"], "board": false}}}'
check "off the board fails, even when another repo has the same number" 1 "✗ #5 NOT on project board" "" --verify "$ORGM"
fresh '{"repo": "org/r", "labels": ["type::task"],
 "issues": {"5": {"title": "組織の Task", "state": "OPEN", "labels": ["type::task"], "archived": true}}}'
check "an archived item is reported" 1 "✗ #5 is archived on the project board" "" --verify "$ORGM"
# A transferred repo: the old name redirects, and the board lists the new one.
fresh '{"repo": "org/r", "aliases": ["old/r"], "labels": ["type::task"],
 "issues": {"5": {"title": "組織の Task", "state": "OPEN", "labels": ["type::task"]}}}'
sed 's#^repo: org/r#repo: old/r#' "$ORGM" >"$WORK/moved.yml"
check "a transferred repo is checked under its new name" 0 "✓ #5 組織の Task" "" --verify "$WORK/moved.yml"

# ---- a rate limit reads as a rate limit (dotfiles#155) -------------------------
# with_limit <fail> <reset_in>: the base data, behind a limit for <fail> calls.
with_limit() {
  rm -f "$FAKE_GH_DATA.calls"
  python3 -c 'import json,sys;d=json.load(open(sys.argv[1]));d["rate_limit"]={"fail":int(sys.argv[2]),"reset_in":int(sys.argv[3]),"resource":"graphql"};print(json.dumps(d,ensure_ascii=False))' \
    "$WORK/base.json" "$1" "$2" >"$FAKE_GH_DATA"
}
export GT_NO_SLEEP=1
with_limit 99 3600
check "a long limit in preflight is reported as a limit" 75 "GitHub API rate limit \(resource: graphql\).*resets around" \
  "check the number|not authenticated|not reachable|cannot list" --check "$GOOD"
with_limit 99 3600
check "a long limit in verify stops the run" 75 "stopped: nothing after this point ran" "unreadable|NOT on project board" --verify "$GOOD"
with_limit 2 10
check "a short limit is waited out and retried" 0 "rate limited; waiting" "" --verify "$GOOD"
with_limit 99 10
export GT_RATE_RETRIES=2
check "the retries are bounded" 75 "before retry 2/2" "retry 3/" --verify "$GOOD"
unset GT_RATE_RETRIES GT_NO_SLEEP

# ---- numbers are pinned, and closed nodes are found (dotfiles#69) --------------
cp "$WORK/base.json" "$FAKE_GH_DATA"
UNPIN="$(manifest unpin '
tasks:
  - title: 閉じた Task')"
check "verify finds a closed node without a number by its title" 0 "✓ #21 閉じた Task \(closed\)  \(found by title" "" --verify "$UNPIN"
NEW="$(manifest new '
epics:
  - issue: 1
    title: 親の Epic
    children:
      - title: 新しい Story
        body: |
          ## ユーザーストーリー
          試す
        children:
          - title: "新しい Subtask: 一"
          - title: 新しい Subtask 二')"
check "apply creates, links and boards a tree, then verifies" 0 "verified: manifest matches GitHub" "✗" "$NEW"
if grep -qx '      - issue: 22' "$NEW" && grep -qx '          - issue: 23' "$NEW" && grep -qx '          - issue: 24' "$NEW"; then
  echo "ok   apply writes the created numbers into the manifest"; PASS=$((PASS+1))
else
  echo "FAIL apply writes the created numbers into the manifest"; indent "$(cat "$NEW")"; FAILED=$((FAILED+1))
fi
check "the pinned manifest verifies" 0 "verified: manifest matches GitHub" "no issue|found by title" --verify "$NEW"
check "a rerun adopts the pinned tree instead of filing it again" 0 "#22 \(existing\) 新しい Story" "" "$NEW"

# Right after an add, GitHub's filtered item list does not show the new item yet.
python3 -c 'import json,sys;d=json.load(open(sys.argv[1]));d["board_lag"]=True;print(json.dumps(d,ensure_ascii=False))' "$WORK/base.json" >"$FAKE_GH_DATA"
LAG="$(manifest lag '
tasks:
  - title: 追加の直後の Task')"
check "verify right after apply trusts the add it just made" 0 "verified: manifest matches GitHub" "NOT on project board" "$LAG"

# A label with a space is one label.
fresh '{"labels": ["type::task", "help wanted"], "issues": {"40": {"title": "空白のラベル", "state": "OPEN", "labels": ["type::task", "help wanted"]}}}'
SPACE="$(manifest space '
tasks:
  - issue: 40
    title: 空白のラベル
    labels: ["help wanted"]')"
check "a label with a space is one label" 0 "✓ #40 空白のラベル" "missing label" --verify "$SPACE"
# A parent found by title still has its children's links checked.
fresh '{"labels": ["type::story", "type::subtask"], "issues": {
 "41": {"title": "番号のない Story", "state": "CLOSED", "labels": ["type::story"]},
 "42": {"title": "付いていない Subtask", "state": "CLOSED", "labels": ["type::subtask"]},
 "43": {"title": "付いた Subtask", "state": "CLOSED", "labels": ["type::subtask"], "parent": 41}}}'
FOUNDP="$(manifest foundp '
stories:
  - title: 番号のない Story
    children:
      - title: 付いていない Subtask
      - title: 付いた Subtask')"
check "children of a parent found by title are checked" 1 "✗ #42 not linked under #41" "✗ #43" --verify "$FOUNDP"

echo; echo "$PASS passed, $FAILED failed"
[ "$FAILED" -eq 0 ]
