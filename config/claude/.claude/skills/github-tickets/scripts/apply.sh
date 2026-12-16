#!/usr/bin/env bash
# Apply a ticket manifest (YAML) to GitHub: issues, labels, sub-issue links, project.
#
# Why a manifest instead of ad-hoc gh calls: the manifest is a declaration of
# intended end state, so it can be diffed against reality afterwards. That diff
# is what catches a step that failed while earlier steps succeeded -- the exact
# way a tree once landed with every issue created but none on the project board.
#
#   apply.sh --check   tickets.yml   # preflight only: auth, scopes, labels, project
#   apply.sh --plan    tickets.yml   # print what would be created, touch nothing
#   apply.sh           tickets.yml   # create, then verify and report the diff
#   apply.sh --verify  tickets.yml   # verify an existing tree against the manifest
#
# Every GitHub call is REST, through scripts/ghapi.py. GraphQL's limit is shared
# by every session on the account and ran out for an hour at a time. A rate
# limit now stops the run with exit 75 and the time it lifts, instead of
# reading as a wrong number or an unreachable project.
#
# Requires: gh, python3. Manifest schema: see references/manifest.md
set -uo pipefail

# Options are accepted anywhere: `apply.sh tickets.yml --plan` once ran as a
# full apply, because only the first argument was checked for a mode.
MODE=apply
MANIFEST=
for a in "$@"; do
  case "$a" in
    --check)  MODE=check ;;
    --plan)   MODE=plan ;;
    --verify) MODE=verify ;;
    -h|--help) sed -n '2,19p' "$0"; exit 0 ;;
    -*) echo "unknown option: $a" >&2; exit 2 ;;
    *) [ -z "$MANIFEST" ] || { echo "only one manifest, got: $MANIFEST $a" >&2; exit 2; }
       MANIFEST="$a" ;;
  esac
done

[ -n "$MANIFEST" ] || { echo "usage: apply.sh [--check|--plan|--verify] <manifest.yml>" >&2; exit 2; }
[ -f "$MANIFEST" ] || { echo "manifest not found: $MANIFEST" >&2; exit 2; }

# ---- parse manifest into a flat TSV the shell can loop over -------------------
# python3 is used only as a YAML reader; all GitHub work stays in gh.
# miniyaml.py sits next to this script; without this, running apply.sh from
# anywhere but its own directory fails to import it when PyYAML is absent.
export GT_SCRIPTS="${GT_SCRIPTS:-$(cd "$(dirname "$0")" && pwd)}"

# ---- GitHub access -------------------------------------------------------------
# api runs inside $( ), where an exit cannot stop the script, so ghapi.py writes
# a rate limit to LIMITED and limit_stop, called in the main shell after a
# failed call, ends the run there. Without this, a limit read as "cannot be
# read -- check the number" and sessions went looking for a wrong number.
LIMITED="$(mktemp -u)"
export GT_LIMIT_FILE="$LIMITED" GT_QUIET_ERRORS=1
api() { python3 "$GT_SCRIPTS/ghapi.py" "$@"; }
limit_stop() {
  if [ -s "$LIMITED" ]; then
    echo >&2
    cat "$LIMITED" >&2
    echo "stopped: nothing after this point ran. Issues created so far are pinned in the manifest." >&2
    exit 75
  fi
}
jget() { python3 -c "import json,sys;d=json.load(sys.stdin);$1"; }
# number<TAB>title per issue. The REST issue list also returns pull requests.
issue_lines() { python3 -c '
import json,sys
for i in json.load(sys.stdin):
    if "pull_request" not in i:
        print(str(i["number"])+chr(9)+" ".join(i["title"].replace(chr(9)," ").split(chr(10))).strip())'; }

# The REST path of a board depends on whether its owner is a user or an org.
PROJ_BASE=
# Issues this run put on the board (or found there already), one per line.
ON_BOARD=""
resolve_project() {
  local owner="$PROJ_OWNER" kind
  if [ -z "$owner" ] || [ "$owner" = "@me" ]; then owner="$(api user | jget 'print(d["login"])')" || return 1; fi
  kind="$(api "users/$owner" | jget 'print(d["type"])')" || return 1
  if [ "$kind" = Organization ]; then PROJ_BASE="orgs/$owner/projectsV2/$PROJ_NUM"
  else PROJ_BASE="users/$owner/projectsV2/$PROJ_NUM"; fi
}

read_manifest() {
  python3 - "$MANIFEST" <<'PY'
import sys, json, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(sys.argv[0])) or ".", "."))
try:
    import yaml
    doc = yaml.safe_load(open(sys.argv[1], encoding="utf-8")) or {}
except ImportError:
    # PyYAML is often absent on a bare system, and asking the user to pip
    # install to file a ticket is friction the skill should not impose.
    sys.path.insert(0, os.environ.get("GT_SCRIPTS", ""))
    from miniyaml import load
    doc = load(open(sys.argv[1], encoding="utf-8").read())
repo    = doc.get("repo", "")
# A missing block used to mean "issues only", so forgetting it filed issues
# that never reached the board. Opting out now has to be written: `project: none`.
project = doc.get("project", "missing")
if project == "none":
    project_state, project = "none", {}
elif project == "missing":
    project_state, project = "missing", {}
elif isinstance(project, dict) and project.get("number"):
    project_state = "set"
else:
    sys.exit(f"project must be a block with number (and owner), or 'none'; got {project!r}")
rows, seen, violations = [], set(), []

def as_list(n, field):
    v = n.get(field) or []
    # A string here is iterated character by character, which once created
    # twelve one-letter labels on a real repo. Refuse rather than guess.
    if not isinstance(v, list) or any(isinstance(x, (list, dict)) for x in v):
        sys.exit(f"{field} must be a list of names, got {v!r} (near {n.get('title')!r})")
    return [str(x) for x in v]

def walk(nodes, parent_key, level, depth):
    for i, n in enumerate(nodes or []):
        if not isinstance(n, dict) or "title" not in n:
            sys.exit(f"every node needs a title (near parent {parent_key or 'root'})")
        if not isinstance(n["title"], str):
            # YAML reads `title: [RFC] x` as a list. Quote such titles.
            sys.exit(f"title must be a string; quote it: {n['title']!r}")
        kids = n.get("children") or []
        # Under an Epic, a node that splits further is a Story; one that does
        # not is a Task, the Story's peer. Under a Story, it is a Subtask.
        # An adopted node may be listed without its children, so nesting
        # cannot tell its level; `level:` says it, or no type label is checked.
        if level == "child-of-epic":
            if n.get("level") in ("story", "task"):
                level_here = n["level"]
            elif n.get("issue") and not kids:
                level_here = "adopted"
            else:
                level_here = "story" if kids else "task"
        else:
            level_here = level
        # Top-level nodes of different sections (epics/stories/tasks) must not
        # share a prefix, or a manifest with two sections dies on "duplicate key".
        key = n.get("key") or f"{parent_key or level_here[0]}.{i}"
        if key in seen:
            sys.exit(f"duplicate key: {key}")
        seen.add(key)
        # Count rules apply to new nodes only: an adopted parent may list just
        # the children being added now.
        if not n.get("issue") and level_here in ("epic", "story") and len(kids) < 2:
            fix = "make it a Task" if level_here == "story" else "drop the Epic"
            violations.append(f"{level_here} {n['title']!r} has {len(kids)} child(ren); needs 2+ ({fix})")
        # A Task or Subtask never splits, adopted or not: a child under a pinned
        # Subtask would be filed as a fourth level.
        if level_here in ("task", "subtask") and kids:
            violations.append(f"{level_here} {n['title']!r} has children; only Epic and Story split")
        labels = as_list(n, "labels")
        typed = [l for l in labels if l.startswith("type::")]
        if typed:
            sys.exit(f"type:: is set from the manifest's nesting; remove {typed} from {n['title']!r}")
        if level_here != "adopted":
            labels.append(f"type::{level_here}")
        rows.append({
            "key": key, "parent": parent_key or "", "level": level_here,
            "title": n["title"], "body": n.get("body", "") or "",
            "labels": ",".join(labels),
            "assignees": ",".join(as_list(n, "assignees")),
            "milestone": n.get("milestone", "") or "",
            "issue": str(n.get("issue", "") or ""),
            "fields": json.dumps(n.get("fields") or {}, ensure_ascii=False),
            "depth": depth,
        })
        child_level = {"epic": "child-of-epic", "story": "subtask"}.get(level_here, "subtask")
        walk(kids, key, child_level, depth + 1)

walk(doc.get("epics"),   None, "epic",  0)
walk(doc.get("stories"), None, "story", 0)
walk(doc.get("tasks"),   None, "task",  0)
if not rows:
    sys.exit("manifest has no epics/stories/tasks")

print(json.dumps({
    "repo": repo,
    "project_number": str(project.get("number", "") or ""),
    "project_owner": project.get("owner", "") or "",
    "project_state": project_state,
    "rows": rows,
    "violations": violations,
}, ensure_ascii=False))
PY
}

PARSED="$(read_manifest)" || exit 1
jqp() { printf '%s' "$PARSED" | python3 -c "import json,sys;d=json.load(sys.stdin);print($1)"; }

REPO="$(jqp 'd["repo"]')"
PROJ_NUM="$(jqp 'd["project_number"]')"
PROJ_OWNER="$(jqp 'd["project_owner"]')"
PROJ_STATE="$(jqp 'd["project_state"]')"
[ -n "$REPO" ] || REPO="$(git remote get-url origin 2>/dev/null | sed -E 's#[.]git$##; s#.*[:/]([^/]+/[^/]+)$#\1#' || true)"
[ -n "$REPO" ] || { echo "repo not set in manifest and not inside a gh repo" >&2; exit 2; }
# The name GitHub uses now; preflight replaces it when the repo was transferred.
CANON_REPO="$REPO"

# Empty fields are written as "-" because bash collapses consecutive tabs when
# IFS is whitespace, which silently shifts every later column. A blank issue
# number reading as a title is how duplicate issues get created.
EMPTY='-'
ROWS_TSV="$(printf '%s' "$PARSED" | python3 -c '
import json,sys
d=json.load(sys.stdin)
for r in d["rows"]:
    vals=[]
    for k in ("key","parent","level","title","labels","assignees","milestone","issue","fields","depth"):
        v=str(r[k]).replace("\t"," ").replace("\n"," ").strip()
        vals.append(v if v else "-")
    print("\t".join(vals))
')"
unblank() { [ "$1" = "$EMPTY" ] && printf '' || printf '%s' "$1"; }

# ---- preflight ---------------------------------------------------------------
# Every prerequisite is checked BEFORE the first write. A tree half-created
# because a scope was missing is the failure this whole script exists to prevent.
PREFLIGHT_FAIL=0
note_fail() { echo "  ✗ $1"; PREFLIGHT_FAIL=1; }
note_ok()   { echo "  ✓ $1"; }

preflight() {
  echo "preflight:"
  # Any REST response carries the token's scopes, so one call answers both
  # "authenticated?" and "which scopes?".
  local scopes
  if scopes="$(api --scopes user)"; then note_ok "gh authenticated"; else
    limit_stop
    note_fail "gh not authenticated — run: gh auth login"; return; fi
  scopes="$(tr ',' '\n' <<<"$scopes" | tr -d ' ')"
  # A fine-grained or app token reports no scopes; its permissions show up as
  # failed calls later instead.
  if [ -z "$scopes" ]; then
    echo "  · the token reports no scopes (fine-grained or app token); scopes not checked"
    scopes="$(printf 'repo\nproject')"
  fi
  if grep -qx "repo" <<<"$scopes"; then
    note_ok "scope: repo"
  else
    note_fail "scope: repo missing"
  fi

  # A transferred repo answers under its new name, and the board lists it so.
  local canon
  if canon="$(api "repos/$REPO" | jget 'print(d["full_name"])')"; then
    CANON_REPO="$canon"
    [ "$canon" = "$REPO" ] || echo "  · $REPO is now $canon"
  else
    limit_stop
    note_fail "repo $REPO not found"; return
  fi

  if [ -n "$PROJ_NUM" ]; then
    if grep -qx "project" <<<"$scopes"; then
      note_ok "scope: project"
      if resolve_project && api "$PROJ_BASE" >/dev/null; then
        note_ok "project #$PROJ_NUM reachable"
      else
        limit_stop
        note_fail "project #$PROJ_NUM not reachable as ${PROJ_OWNER:-@me}"
      fi
    else
      # This is the exact gap that let a tree land with zero project items.
      note_fail "scope: project missing — the board step WILL fail.
       Run this yourself (interactive browser flow):  gh auth refresh -s project"
    fi
  elif [ "$PROJ_STATE" = none ]; then
    note_ok "project: none (issues only, opted out explicitly)"
  else
    note_fail "no project: block — the issues would never reach a board.
       Add a project: block with number: and owner: under it, or write  project: none
       only when the user asked for issues without a board."
  fi

  # A one-child Story is a Task with extra ceremony, and its parent stays open
  # after the only child closes. Refuse before anything exists.
  while read -r v; do
    [ -n "$v" ] && note_fail "structure: $v"
  done < <(printf '%s' "$PARSED" | python3 -c 'import json,sys;print("\n".join(json.load(sys.stdin)["violations"]))')

  # Created numbers live only for one run, so a rerun would file the whole tree
  # again. An open issue with the same title means this node already exists.
  # Compared as plain strings in bash: awk -v rewrites backslashes and compares
  # number-like titles numerically. A failed listing must not pass as "no dups".
  local open_titles
  if open_titles="$(api --paginate "repos/$REPO/issues?state=open&per_page=100" | issue_lines)"; then
    while IFS=$'\t' read -r _k _p _lv title _l _a _m issue _f; do
      [ "$issue" = "-" ] || continue
      while IFS=$'\t' read -r onum otitle; do
        [ "$otitle" = "$title" ] && {
          note_fail "already open as #$onum: $title — put  issue: $onum  on that node"; break; }
      done <<<"$open_titles"
    done <<<"$ROWS_TSV"
  else
    limit_stop
    note_fail "cannot list open issues in $REPO — duplicate-title check did not run"
  fi

  # A pinned number is trusted by every later step: apply re-links it under the
  # node's parent, and verify used to check only its labels. A typo once could
  # move an unrelated open issue under another parent and still verify, so the
  # title on GitHub has to be the node's title. The state is kept for the plan.
  while IFS=$'\t' read -r key _p _lv title _l _a _m issue _f; do
    [ "$issue" = "-" ] && continue
    local got
    if ! got="$(api "repos/$REPO/issues/$issue" |
         python3 -c 'import json,sys;d=json.load(sys.stdin);print(d["state"].upper()+"\t"+" ".join(d["title"].replace("\t"," ").split("\n")).strip())')"; then
      limit_stop
      note_fail "#$issue cannot be read — check the number on '$title'"; continue
    fi
    local gstate="${got%%$'\t'*}" gtitle="${got#*$'\t'}"
    printf '%s\t%s\t%s\n' "$key" "$issue" "$gstate" >>"$PINNED"
    [ "$gtitle" = "$title" ] ||
      note_fail "#$issue is titled '$gtitle' on GitHub, but the node says '$title' — wrong number, or update the node's title"
  done <<<"$ROWS_TSV"

  # New work under a closed issue stays open where closed views hide it.
  while IFS=$'\t' read -r _k parent _lv title _l _a _m issue _f; do
    if [ "$issue" != "-" ] || [ "$parent" = "-" ]; then continue; fi
    local pinfo; pinfo="$(grep -P "^\Q$parent\E\t" "$PINNED" || true)"
    [ "$(cut -f3 <<<"$pinfo")" = CLOSED ] &&
      echo "  · warning: new node '$title' goes under closed #$(cut -f2 <<<"$pinfo") — reopen it, or place the node elsewhere"
  done <<<"$ROWS_TSV"

  # grep -vx '-' strips the placeholder; without it a label named "-" gets created.
  local want; want="$(cut -f5 <<<"$ROWS_TSV" | tr ',' '\n' | sort -u | grep -v '^$' | grep -vx -- '-' || true)"
  local have
  if ! have="$(api --paginate "repos/$REPO/labels?per_page=100" | jget 'print(chr(10).join(l["name"] for l in d))')"; then
    limit_stop; note_fail "cannot list labels in $REPO"
  fi
  while read -r l; do
    [ -z "$l" ] && continue
    grep -qxF "$l" <<<"$have" && note_ok "label: $l" || echo "  · label: $l (will be created)"
  done <<<"$want"
}

# key, number and state of every pinned node, filled by preflight.
PINNED="$(mktemp)"; STATE="$(mktemp)"; trap 'rm -f "$PINNED" "$STATE" "$LIMITED"' EXIT
preflight
limit_stop
if [ "$MODE" = check ]; then
  [ "$PREFLIGHT_FAIL" -eq 0 ] && echo "preflight OK" || echo "preflight FAILED"
  exit "$PREFLIGHT_FAIL"
fi
# --verify never writes, so it must still run when preflight fails -- diagnosing
# an already-broken tree is exactly when you need it most.
if [ "$PREFLIGHT_FAIL" -ne 0 ] && [ "$MODE" != verify ]; then
  echo
  echo "Refusing to write: fix the above first. Nothing was created." >&2
  echo "(This guard exists because a partial run leaves issues on GitHub that" >&2
  echo " cannot be cleanly undone.)" >&2
  exit 1
fi

# ---- plan --------------------------------------------------------------------
show_plan() {
  echo; echo "plan ($REPO${PROJ_NUM:+, project #$PROJ_NUM}):"
  while IFS=$'\t' read -r key _p _lv title labels _a _m issue _f depth; do
    labels="$(unblank "$labels")"; issue="$(unblank "$issue")"
    local indent; indent="$(printf '%*s' $((depth * 2 + 2)) '')"
    local closed=""
    [ "$(grep -P "^\Q$key\E\t" "$PINNED" | cut -f3)" = CLOSED ] && closed="  (closed)"
    printf '%s%s %s%s%s\n' "$indent" "$([ -n "$issue" ] && echo "#$issue" || echo "+")" \
      "$title" "${labels:+  [$labels]}" "$closed"
  done <<<"$ROWS_TSV"
}
show_plan
[ "$MODE" = plan ] && exit 0

# ---- ensure labels -----------------------------------------------------------
if [ "$MODE" = apply ]; then
  # Canonical labels get their color and description from labels.tsv, so a
  # repo's first ticket leaves the same labels every other repo has.
  LABELS_TSV="$GT_SCRIPTS/labels.tsv"
  while read -r l; do
    [ -z "$l" ] && continue
    spec="$(awk -F'\t' -v n="$l" '$1==n' "$LABELS_TSV")"
    if [ -n "$spec" ]; then
      color="$(cut -f2 <<<"$spec")"; desc="$(cut -f3 <<<"$spec")"
    else
      color=ededed; desc=""
    fi
    # 422 means the label exists already, which is the state we want.
    api -X POST "repos/$REPO/labels" --input "$(python3 -c 'import json,sys;print(json.dumps({"name":sys.argv[1],"color":sys.argv[2],"description":sys.argv[3]},ensure_ascii=False))' "$l" "$color" "$desc")" >/dev/null || true
    limit_stop
  done < <(cut -f5 <<<"$ROWS_TSV" | tr ',' '\n' | sort -u | grep -v '^$' | grep -vx -- '-')
fi

# ---- create ------------------------------------------------------------------
if [ "$MODE" = apply ]; then
  echo; echo "creating:"
  while IFS=$'\t' read -r key parent _lv title labels assignees milestone issue _; do
    parent="$(unblank "$parent")"; labels="$(unblank "$labels")"; issue="$(unblank "$issue")"
    assignees="$(unblank "$assignees")"; milestone="$(unblank "$milestone")"
    if [ -n "$issue" ]; then
      echo "  #$issue (existing) $title"; printf '%s\t%s\n' "$key" "$issue" >>"$STATE"; continue
    fi
    body="$(printf '%s' "$PARSED" | python3 -c "
import json,sys
d=json.load(sys.stdin)
print(next(r['body'] for r in d['rows'] if r['key']=='$key'))")"
    # The manifest names a milestone by title; REST takes its number.
    msnum=""
    if [ -n "$milestone" ]; then
      msnum="$(api --paginate "repos/$REPO/milestones?state=all&per_page=100" |
        python3 -c 'import json,sys;print(next((str(m["number"]) for m in json.load(sys.stdin) if m["title"]==sys.argv[1]),""))' "$milestone")" || {
        limit_stop; echo "  ✗ cannot list milestones in $REPO" >&2; break; }
      [ -n "$msnum" ] || { echo "  ✗ milestone not found: $milestone" >&2; break; }
    fi
    payload="$(python3 -c '
import json,sys
t,b,l,a,m=sys.argv[1:6]
d={"title":t,"body":b,"labels":[x for x in l.split(",") if x],"assignees":[x for x in a.split(",") if x]}
if m: d["milestone"]=int(m)
print(json.dumps(d,ensure_ascii=False))' "$title" "$body" "$labels" "$assignees" "$msnum")"
    num="$(api -X POST "repos/$REPO/issues" --input "$payload" | jget 'print(d["number"])')" || {
      limit_stop; echo "  ✗ failed: $title" >&2; break; }
    echo "  #$num $title"
    printf '%s\t%s\n' "$key" "$num" >>"$STATE"
    # Pinned at once, so a run stopped by a limit (or anything else) can be
    # rerun without filing this issue twice, and --verify works after the PR
    # closes it. Numbers used to live only for one run (dotfiles#69).
    python3 "$GT_SCRIPTS/pin.py" "$MANIFEST" "$title" "$num" ||
      echo "  · write  issue: $num  on '$title' in the manifest by hand (title not unique there)"
  done <<<"$ROWS_TSV"

  # link children (needs both node IDs, so it runs after all issues exist)
  while IFS=$'\t' read -r key parent _lv title _l _a _m _i _f; do
    parent="$(unblank "$parent")"
    [ -z "$parent" ] && continue
    cnum="$(grep -P "^\Q$key\E\t" "$STATE" | cut -f2)"
    pnum="$(grep -P "^\Q$parent\E\t" "$STATE" | cut -f2)"
    if [ -z "$cnum" ] || [ -z "$pnum" ]; then continue; fi
    # The child's record names its parent and carries the database id REST
    # needs, so one read decides whether to link and how.
    child="$(api "repos/$REPO/issues/$cnum" | jget 'print(str(d["id"])+chr(9)+(d.get("parent_issue_url") or "").rsplit("/",1)[-1])')" || {
      limit_stop; echo "  ✗ link failed #$cnum → #$pnum: #$cnum cannot be read" >&2; continue; }
    cid="$(cut -f1 <<<"$child")"; cur="$(cut -f2 <<<"$child")"
    if [ "$cur" = "$pnum" ]; then
      # Already linked. Re-running a manifest is meant to be safe, so this is
      # not a failure -- reporting it as one trains people to ignore ✗ lines.
      echo "  linked #$cnum → #$pnum (already)"
    elif link_err="$(GT_QUIET_ERRORS=0 api -X POST "repos/$REPO/issues/$pnum/sub_issues" \
           --input "{\"sub_issue_id\":$cid,\"replace_parent\":true}" 2>&1 >/dev/null)"; then
      echo "  linked #$cnum → #$pnum"
    else
      limit_stop
      echo "  ✗ link failed #$cnum → #$pnum: $link_err" >&2
    fi
  done <<<"$ROWS_TSV"

  # project
  if [ -n "$PROJ_NUM" ]; then
    while IFS=$'\t' read -r key _p _lv _t _l _a _m _i _f; do
      num="$(grep -P "^\Q$key\E\t" "$STATE" | cut -f2)"; [ -z "$num" ] && continue
      # REST takes the issue's database id. 422 "already exists" means it is
      # on the board, which is the state we want.
      iid="$(api "repos/$REPO/issues/$num" | jget 'print(d["id"])')" || {
        limit_stop; echo "  ✗ board add failed #$num: it cannot be read" >&2; continue; }
      if out="$(api -X POST "$PROJ_BASE/items" --input "{\"type\":\"Issue\",\"id\":$iid}")"; then
        echo "  board += #$num"; ON_BOARD="$ON_BOARD$num"$'\n'
      elif grep -qi "already exists" <<<"$out"; then
        echo "  board += #$num (already)"; ON_BOARD="$ON_BOARD$num"$'\n'
      else
        limit_stop
        echo "  ✗ board add failed #$num" >&2
      fi
    done <<<"$ROWS_TSV"
  fi
fi

# ---- verify: compare intended end state against what GitHub actually has -----
# This is the step whose absence let a whole tree sit off the board for a month.
echo; echo "verify:"
FAIL=0
# The board is read from the project's side, once per run. The issue's own
# projectItems came back empty for an org repo's issue on a user's board, so
# every teasimulation issue verified as "NOT on project board".
BOARD=""; BOARD_OK=0
if [ -n "$PROJ_NUM" ]; then
  if { [ -n "$PROJ_BASE" ] || resolve_project; } &&
     BOARD="$(api --paginate "$PROJ_BASE/items?per_page=100&q=repo:$CANON_REPO" | python3 -c '
import json,sys
repo=sys.argv[1].lower()
for i in json.load(sys.stdin):
    c=i.get("content") or {}
    if c.get("repository_url","").lower().endswith("/repos/"+repo):
        print(str(c["number"])+chr(9)+("archived" if i.get("archived_at") else "active"))' "$CANON_REPO")"; then
    BOARD_OK=1
    # The item list is filtered through search, which lags a few seconds behind
    # an add: a verify right after apply once reported the issue it had just
    # added as missing. What this run added is on the board. These lines go
    # last, so an archived entry from the list still wins.
    while IFS= read -r n; do
      [ -n "$n" ] && BOARD="$BOARD"$'\n'"$n"$'\t'active
    done <<<"$ON_BOARD"
  else
    limit_stop
    echo "  ✗ cannot read project #$PROJ_NUM — board membership not checked"; FAIL=1
  fi
fi
# A node without a number is looked up by title, closed issues included: an
# older apply.sh did not pin numbers, and once the PR closed the issues the
# open list no longer had them. Read once, and only when needed.
ALL_TITLES=""; ALL_READ=0; FOUND=""; FOUND_NOTE=""
find_by_title() {
  FOUND=""; FOUND_NOTE=""
  if [ "$ALL_READ" -eq 0 ]; then
    if ! ALL_TITLES="$(api --paginate "repos/$REPO/issues?state=all&per_page=100" | issue_lines)"; then
      limit_stop; FOUND_NOTE=" (could not list the repo's issues to look it up)"; return
    fi
    ALL_READ=1
  fi
  local n=0 onum otitle
  while IFS=$'\t' read -r onum otitle; do
    if [ "$otitle" = "$1" ]; then n=$((n + 1)); FOUND="$onum"; fi
  done <<<"$ALL_TITLES"
  if [ "$n" -gt 1 ]; then FOUND=""; FOUND_NOTE=" ($n issues have this title; pin the right one with  issue: N)"; fi
}
while IFS=$'\t' read -r key parent _lv title labels _a _m issue _f; do
  parent="$(unblank "$parent")"; labels="$(unblank "$labels")"; issue="$(unblank "$issue")"
  num="$issue"
  [ -z "$num" ] && [ -f "$STATE" ] && num="$(grep -P "^\Q$key\E\t" "$STATE" 2>/dev/null | cut -f2 || true)"
  found=""
  if [ -z "$num" ]; then
    find_by_title "$title"; num="$FOUND"
    if [ -n "$num" ]; then
      found="  (found by title; pin it with  issue: $num)"
      # Recorded so this node's children can check they are linked under it.
      printf '%s\t%s\n' "$key" "$num" >>"$STATE"
    fi
  fi
  if [ -z "$num" ]; then echo "  ✗ $title — no issue$FOUND_NOTE"; FAIL=1; continue; fi

  info="$(api "repos/$REPO/issues/$num")" || {
    limit_stop; echo "  ✗ #$num unreadable"; FAIL=1; continue; }
  # Set per node, so a node after a failure still reports its own ✓.
  NODE_FAIL=0

  # Without this, a pinned number pointing at another issue with the same
  # labels and parent verified as a match.
  gtitle="$(python3 -c 'import json,sys;print(" ".join(json.load(sys.stdin)["title"].replace("\t"," ").split("\n")).strip())' <<<"$info")"
  [ "$gtitle" = "$title" ] || { echo "  ✗ #$num is titled '$gtitle', but the node says '$title'"; NODE_FAIL=1; }
  closed=""
  [ "$(jget 'print(d["state"])' <<<"$info")" = closed ] && closed=" (closed)"

  # Names are read from the JSON: a substring match would also hit the title.
  have_labels="$(python3 -c 'import json,sys;print("\n".join(l["name"] for l in json.load(sys.stdin)["labels"]))' <<<"$info")"
  # Read line by line: a label like "help wanted" must not split in two.
  while IFS= read -r l; do
    [ -z "$l" ] && continue
    grep -qxF -- "$l" <<<"$have_labels" || { echo "  ✗ #$num missing label $l"; NODE_FAIL=1; }
  done < <(tr ',' '\n' <<<"$labels")

  if [ -n "$parent" ]; then
    pnum="$(grep -P "^\Q$parent\E\t" "$STATE" 2>/dev/null | cut -f2 || true)"
    [ -z "$pnum" ] && pnum="$(printf '%s' "$PARSED" | python3 -c "
import json,sys
d=json.load(sys.stdin)
print(next((r['issue'] for r in d['rows'] if r['key']=='$parent'), ''))")"
    if [ -n "$pnum" ]; then
      # The child's record names its parent, so no extra call is needed.
      got_parent="$(jget 'print((d.get("parent_issue_url") or "").rsplit("/",1)[-1])' <<<"$info")"
      [ "$got_parent" = "$pnum" ] || { echo "  ✗ #$num not linked under #$pnum"; NODE_FAIL=1; }
    fi
  fi

  if [ -n "$PROJ_NUM" ] && [ "$BOARD_OK" -eq 1 ]; then
    case "$(grep -P "^$num\t" <<<"$BOARD" | cut -f2 | head -1)" in
      active) ;;
      archived) echo "  ✗ #$num is archived on the project board"; NODE_FAIL=1 ;;
      *) echo "  ✗ #$num NOT on project board"; NODE_FAIL=1 ;;
    esac
  fi
  if [ "$NODE_FAIL" -eq 0 ]; then
    echo "  ✓ #$num $title$closed$found"
  else
    FAIL=1
  fi
done <<<"$ROWS_TSV"

echo
if [ "$FAIL" -eq 0 ]; then
  echo "verified: manifest matches GitHub."
else
  echo "MISMATCH — the tree on GitHub does not match the manifest (see ✗ above)." >&2
  echo "Report this to the user rather than rerunning; issues already created are not undone by a rerun." >&2
fi
exit "$FAIL"
