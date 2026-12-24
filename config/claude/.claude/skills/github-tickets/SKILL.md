---
name: github-tickets
description: Register and organize work as a three-level Epic/Story/Task hierarchy of GitHub Issues, linked with native sub-issues and tracked on a GitHub Project. Use whenever the user wants to file, plan, or restructure work in GitHub — チケット登録 / チケット切って / Epic に分解して / Story 起こして / issue 立てて / GitHub Projects に積んで / 親子つけて / 階層整理して / チケット一覧 / file tickets / break this into epics and stories / create issues for this / put it on the project board / re-parent these issues. Also use when a plan, design doc, or brainstorm needs to become tracked work, when existing issues are orphaned or wrongly nested, or when someone asks about ticket granularity. Use it for a single issue too (a lone bug, a chore, an idea): it is the only path that labels the issue and puts it on the board, so never fall back to ad-hoc `gh issue create`.
---

# GitHub Tickets — Epic / Story / Task / Subtask

Turn work into a three-level hierarchy of GitHub Issues that a future reader can act on without asking anyone what was meant.

Two commitments shape everything here:

**意味論で書く (write by meaning).** A ticket records *what outcome is wanted and why* — not the steps to get there. Steps rot the moment someone finds a better approach, and a ticket full of steps quietly becomes a plan nobody is allowed to improve. Meaning survives. When you catch yourself writing "まず〜を修正し、次に〜" you are writing a plan; compress it back to the outcome and let the implementer choose the route.

**KISS.** Every heading must earn its place. A ticket nobody finishes reading is worse than a short one. If a section would be empty, boilerplate, or a restatement of the title, drop it.

## Which level is this?

Level decisions (Epic / Story / Task, the Story test, what is not a ticket) live in
the structuring-work skill. This skill assumes the tree already passed its 検査表.
The one-line reminder:

```
Epic                     why invest. Outcome outside the repo. 2+ Stories/Tasks
├─ Story ─┬─ Subtask     what someone can now do end to end. 2+ Subtasks
│         └─ Subtask     a change that is one part of a Story
└─ Task                  a self-contained change. Never has children
Task                     may stand alone with no parent at all
```

Story and Task sit on the same tier: both deliver on their own. A Story is big
enough to split; a Task is not. A Story that would have one Subtask is a Task.

## Body templates

Use the level's template. Headings are fixed so tickets are scannable in bulk; content is yours.

**Epic**
```markdown
## 解決する課題
<Who is hurting, and how. Observable, not abstract.>

## 成功指標
<How we will know this worked. Prefer something measurable; a
 clearly-observable qualitative change is acceptable when numbers
 aren't available. Do not invent metrics you cannot read.>

## スコープ外
<Only what a reader would plausibly assume is included but isn't.
 Omit this heading if nothing needs excluding.>
```

**Story**
```markdown
## ユーザーストーリー
<Xとして>、<Yしたい>。<なぜならZだから>。

## 受入条件
- [ ] <Observable behavior, phrased so someone else can verify it>
- [ ] <Include the notable failure/edge path, not just the happy one>
```

**Task / Subtask**
```markdown
## やること
<The change, in one or two sentences. The outcome — not the procedure.>

## 完了条件
- [ ] <What must be true when this is merged>
```

**Idea** (any level carrying the `idea` label — not committed yet)
```markdown
## 何を
<What might be done, as an outcome.>

## なぜ
<What it would change, for whom.>

## 発動条件
<Only for a deferred decision: the observable condition that means
 "now decide". Omit for a plain idea.>
```
When it is committed, remove `idea` and rewrite the body to the level's template.

**Triage** (a Task carrying the `triage` label — may need action, not yet investigated)
```markdown
## 観測したこと
<What was seen, with where: output, log line, file, how often.>

## 調べること
<What would settle whether action is needed.>
```
When investigated, either remove `triage` and rewrite the body to the Task
template, or close it with a comment saying why no action is needed.

### Tasks that ask for research

When the deliverable is an answer (a survey, a measurement, a comparison), the 完了条件 say
what must be known, never what to do about it. A condition such as 「各項目に、変える・変えない・
根拠が足りない、のどれかが付いている」 pulls recommendations into the report, and forces an
answer where the evidence is thin.

- Ask for findings: 「各項目について、分かったことと根拠の強さが報告にある。分からなければ、分からないと書かれている」.
- If a decision is needed too, make it a separate 完了条件 that names its own place:
  「推奨が議論のグラフに判断として書かれ、報告の結果を根拠に指している」. When someone else
  decides, or it is decided later, file a separate issue (`needs-human` if the user decides).

What each kind of document holds, with a before/after example, is in
`~/working/ways-of-working/docs/document-kinds.md`.

Write bodies in the language the user is using (default 日本語 here). Keep the headings as written above so tooling and skimming stay consistent.

### Titles

A title is read in a list of eighty. Make it stand alone: `<動詞で終わる具体的な成果>`.

- Good: `予約のキャンセルをユーザー自身で行えるようにする`
- Bad: `キャンセル機能` (a noun — what about it?), `修正` (nothing), `BookingService.cancel() を実装` (an implementation, not an outcome)

## Labels

Four independent axes. Each answers one question; do not use one to answer another.

| Axis | Labels | Rule |
|---|---|---|
| Level — how big | `type::epic` `type::story` `type::task` `type::subtask` | **Exactly one, always.** An issue with no `type::` label is unclassified, and that is detectable |
| Kind — what sort of work | `kind::bug` (doesn't work as expected) `kind::chore` (works, needs upkeep: refactor, CI, deps, tests, docs) | Optional. No `kind::` means a feature |
| Commitment — decided yet? | `idea` `triage` | Optional, at most one. `idea`: not committed, including a decision deferred until a condition holds. `triage`: something noticed that may need action, but whether it does is not yet investigated; the body says what was observed and what to check. Investigate, then drop the label (it becomes normal work) or close it |
| Waiting — on whom? | `needs-human` | Optional. AI cannot resolve it; assigned to the user. Announced on Slack only when it blocks the work or is urgent and important (see "Handing an item to the user"). Remove when the user has acted |

`apply.sh` sets `type::` from the manifest's nesting — never write it by hand.
`kind::`, `idea` and `triage` go in `labels:`. Colors and descriptions come from
`scripts/labels.tsv`; to bring a whole repo in line (including renaming the
default `bug` to `kind::bug`), run `scripts/labels.sh owner/repo`.

### Project fields

Priority lives on the deliverable tier — Story and Task. Set it on a Subtask and the board holds two answers that drift apart the first time one is edited.

- Story, Task → set Priority (when the board has the field)
- Subtask → leave Priority blank, even though the board offers it
- Epic → leave blank unless the user asks

"The board has a Priority field" is not an instruction to fill it at every level. Size and other fields are not covered by this rule.

## Handing an item to the user (needs-human)

**First check that the user's judgment creates value** (the user's provisional decision,
2026-12-22; record: `decisions/2026-12-22-needs-human-value-test.md` in teasimulation/ops).
Label an issue `needs-human` only when one of these holds:

- The user's answer changes the next step or the outcome.
- Work that is under way needs something only the user has: a fact, an access right,
  hands on a device, their taste.

If neither holds, do not hand it over:

- **The outcome is already settled** (already published, replaced by a later decision):
  decide it yourself, write why in a comment, and close the issue.
- **It is a detail** (a value, a layout, a wording, a variant: anything below the upstream
  fork that `~/.claude/CLAUDE.md` describes under「利用者に聞く判断は、上流の分岐点に限る」):
  finish with your recommendation and record it as a provisional decision.
- **It only asks the user to look at something finished**: no issue. Put the URL in the
  report. A session does not wait for the user to have looked.
- **The work around it is paused for another reason** (the project is on hold, an earlier
  step is unfinished): leave the issue open without `needs-human` and without `auto-run`,
  as a question to ask when the project resumes. Comment with the current state and
  how to resume: in what situation, what is already done, the first step, and where the
  related issues, reports and ledger files are. Put `needs-human` back when the resumed
  work reaches the step only the user can do.

When the user's decision is the only thing stopping the work, the work is not "paused for
another reason": hand it over in the decide-and-instruct form below.

Decisions on money, contracts, legal matters, publishing and irreversible steps still go to
the user. Ask the same question when reviewing issues that already carry `needs-human`.

### Two forms: a task for the user, not a question

An item handed to the user is a task the user does, never a question put to the user
(the user's provisional decision, 2026-12-23; record:
`decisions/2026-12-23-owner-task-issue-form.md` in teasimulation/ops). File it as a
one-node manifest with `labels: [needs-human]` and `assignees: [<the user>]`, in one of
two forms.

| Form | When | Title |
|---|---|---|
| **Do** | Only the user's hands can do it: a manual test before a release, a check on a real device, a login or a permission, a purchase, a publish, an operation the automatic check refused | What the user does: `リリース前に実機で通知の動作を確かめる` |
| **Decide and instruct** | Only the user can decide it: an upstream fork you cannot settle from evidence; money, contracts, legal matters, publishing, an irreversible step; a fact only the user knows | `<対象>を決めて、次の作業を指示する`. Never a question (`A か B か`) or a pick (`5 案から選ぶ`) |

Body of **Do**:

```markdown
## 本人がすること
<手順。1 回で終えられるように、場所・コマンド・確認する箇所を書く>

## 準備ができているもの
<本人が使うもの(ビルド・ページ・アカウントなど)の場所>

## 終わったら始まること
<本人の結果を受けて、誰が何を再開するか>

## それまでの状態
<何が止まっているか。止まっていなければ「止まっていない」>
```

Body of **Decide and instruct**:

```markdown
## 本人がすること
<対象>を決め、次の作業をこの Issue に指示する。

## 見るもの
- 報告:<研究の報告の URL>
- 議論のグラフ:<節点の id。ページがあれば、その URL>

## 選択肢と推奨
<2〜4 つ。AI の推奨と理由を先に書く。「推奨で」と答えれば足りるようにする>

## 決めたら始まること
<選択肢ごとに、次の作業と、それを担当するセッションかリポジトリ>

## 決めるまでの状態
<「推奨で進めている(どこまで進めるか)」か「この判断だけを待って止まっている」のどちらか>
```

The user decides how a project moves on by reading its report and its argument graph, so
the body links to them and does not retell them. If neither exists yet, write them first.
When the recommendation is safe to follow, keep working on it and say so under
「決めるまでの状態」. When the work has stopped, say that plainly: this line is how the user
learns that something they wanted is stuck.

If the repo has no `needs-human` label yet, create it first with `scripts/labels.sh owner/repo`.
Quote a title that contains ` #` (`"... PR #8 ..."`): unquoted, YAML reads the rest as a comment.

Then decide whether to announce it with `notify-human <issue URL> [note]`.
A Slack ping interrupts the user wherever they are, so it is for items that
cannot wait. Notify only when one of these holds:

- **It blocks the work.** What you were asked to do cannot move forward until
  the user acts, and nothing else in the request can proceed meanwhile — an
  expired login in the middle of a deploy, a merge or approval the next step
  depends on.
- **It is urgent and important.** Waiting costs something real soon: data
  loss, an outage, money, a security exposure, a deadline within the day.

Everything else goes on the board without a ping: the issue, plus one line
in your reply, is enough for the user to pick it up at their own pace. For
example, whether to close a PR whose content was already merged elsewhere, a
permission that would only save time, or a policy question whose answer
affects later work. When unsure, ask: if the user first saw this tomorrow,
would anything be lost or stuck? If not, do not notify.

In your reply, say in one line whether you notified and why, so the user can
correct the call. If `notify-human` fails, report it as failed.

## Doing the work

### 1. Understand before proposing

Find out what's already there: the repo, the target Project, existing Epics that this work might belong under, and the label state. Never create a second Epic for something an existing Epic already covers — check first.

If the user handed you a plan or doc, read it fully. The decomposition should reflect *their* structure where it exists, not one you invented.

### 2. Take the structured tree, print it, then create

**One standalone item** (a bug, a chore, a single change, an idea) needs no tree, so
do not open structuring-work for it. Write this one line where the work is recorded,
then go to step 3 with a one-node `tasks:` manifest:

```
検査: 題名は単独で読める成果 ✓ / 他者の承認待ちではない ✓ / 前提が外に残っていない ✓ / 完了条件を今書ける ✓ / 既存の Issue と重複しない ✓
```

Any ✗ means it is not ready as a plain Task: fix the title, comment on the existing
issue, or file it with `idea` and the condition that would start it. An `idea` skips the
完了条件 check. If the item turns out to need two or more tickets, use structuring-work.

**Two or more items, or any parent and child — REQUIRED INPUT:** the output of the
structuring-work skill — its 検査表, the tree, and the 保留 list. If the request arrives
as raw items (a plan, 残件, a Backlog.md export), run structuring-work first; do not
slice the tree here. This skill does not change levels, merge, or drop nodes — it
registers what structuring-work produced.

Always print the tree with titles and one-line intents before creating anything, so
the record exists. Do not wait for approval.

```
Epic: 予約キャンセルをセルフサービス化する  [type::epic]
├─ Story: ユーザーが自分の予約をキャンセルできる  [type::story]
│  ├─ Subtask: キャンセルAPIエンドポイントを追加する
│  └─ Subtask: 予約一覧にキャンセル操作を追加する
└─ Story: キャンセル済み予約の在庫が即時戻る  [type::story]
   └─ Subtask: 在庫解放をキャンセル処理に接続する
```

A real Story has 2+ Subtasks; the second Story shows one to keep the example short.

Run the checks before creating: structuring-work's 検査表 on the tree, then the preflight of `apply.sh` in step 3. They matter because issue creation is hard to undo — closing an issue leaves it visible forever, and a mis-sliced hierarchy pollutes the repo and the board for everyone. The tree is cheap to fix; twelve issues are not.

Confirm with the user only when the tree contains a new Epic (a decision to invest) and that decision meets the conditions in `~/.claude/CLAUDE.md` under「利用者に聞く判断は、上流の分岐点に限る」. When to confirm and when to file the Epic provisionally is in the Epic row of structuring-work's level table. If the user is away, write in the Epic's body that it is the AI's provisional decision, and proceed.

### 3. Write a manifest, then apply it

Write the approved tree as a YAML manifest and hand it to `scripts/apply.sh`. This holds for a single issue too — a one-node `tasks:` manifest. Do not issue `gh issue create` by hand: it skips the type label, the board, and verify.

Before `apply.sh`, run the `ja-review` skill on the manifest's Japanese titles and bodies, and fix the manifest to reflect its findings. Once the findings are reflected, run `python3 ~/.claude/hooks/ja-review-gate.py stamp <manifest>` as its own command, and only then run `apply.sh`. The rule itself lives in `~/.claude/CLAUDE.md`; it is repeated here because a run that follows only these steps reaches `apply.sh` without it. craft-lab#425 was filed that way, and its title carried wording the later PR review had to correct.

```bash
export GT_SCRIPTS=~/.claude/skills/github-tickets/scripts

$GT_SCRIPTS/apply.sh --check tickets.yml    # prerequisites. Writes nothing.
$GT_SCRIPTS/apply.sh tickets.yml            # create, then verify
```

Schema and every field: `references/manifest.md`.

The manifest is worth the extra file because it states the **intended end state**, which makes the result checkable. Ad-hoc `gh` calls leave nothing to compare against, so a step that fails after earlier steps succeeded looks identical to success — issues exist, labels are right, and only the board is empty. That is not hypothetical: a tree once landed with all five issues created, correctly labelled and linked, and **zero of them on the board**, because the `project` scope was missing. Nobody noticed for a month.

Two properties of the script address that directly:

- **Preflight refuses to write.** Auth, scopes, board reachability, labels and structure (an Epic or Story with fewer than two children) are checked before the first `gh issue create`, along with a missing `project:` block and an open issue that already has a node's title (a rerun would file the tree twice). A missing `project` scope stops the run *before* anything is created, rather than after. A half-built tree cannot be cleanly undone — closing an issue leaves it visible forever.
- **Verify diffs the result.** After creating, every node is re-read from GitHub and compared to the manifest: issue exists with the node's title, labels present, linked under the right parent, on the board if one was requested. Each node prints its own `✓` or `✗` lines, and closed issues are marked `(closed)`. The board is read from the project's side (its item list, filtered to the repo), because an issue's own `projectItems` comes back empty for an org repo's issue on a user's board — every teasimulation issue used to verify as "NOT on project board". A node without `issue:` is looked up by title, closed issues included.
- **A rate limit reads as a rate limit.** Every call is REST, through `scripts/ghapi.py`; nothing uses GraphQL, whose limit every session on the account shares. When GitHub answers with a limit, a short one (300 s or less) is waited out and retried up to 3 times. A longer one stops the run with exit code **75** and `✗ GitHub API rate limit … resets around HH:MM` — not a wrong number, not an auth problem. Do other work and rerun after that time; do not hunt for a typo. `gh api rate_limit` is no evidence either way: it reported thousands of GraphQL points left while calls were refused.
- **Pinned numbers are checked before use.** Preflight reads every `issue:` number and refuses the run when that issue's title differs from the node's, since apply would move the wrong issue under the node's parent.

Every manifest names its board. If preflight reports a missing `project` scope, stop and ask the user to run `gh auth refresh -s project` themselves (interactive browser flow, you cannot do it for them). Do not swap the block for `project: none` to get past it: `none` is for when the user has said they want issues without a board, not a way around a missing scope. **Do not create issues while intending to add the board "after"**; that is precisely the sequence that failed.

Each issue is pinned into the manifest as `issue: N` the moment it is created, so a run that stops partway (a rate limit, a failed call) can simply be rerun: pinned nodes are adopted, not filed again. Commit the manifest after the run so its numbers stay. If apply prints `write  issue: N  on '…' by hand`, the title was not unique in the file; add that line yourself before rerunning.

### 4. Report

Give the tree again with real issue numbers and links, and note anything you deviated from. Report the verify result — if any `✗` lines appeared, say so plainly rather than describing the run as successful.

### Checking a tree later

`apply.sh --verify tickets.yml` re-checks an existing tree against its manifest. Use it when someone asks "did that actually get registered?" — it answers in seconds what would otherwise mean clicking through the board. Keep the manifest next to the work (or in the repo) so this stays possible.

To adopt tickets that predate the manifest, list their real numbers under `issue:` and run `--verify`.

## Organizing existing tickets

**Show the tree.** Read a parent's children and progress in one GraphQL round trip (`subIssuesSummary` gives total/completed/percentCompleted). Render it as the same tree shape as above, with state and progress. For a whole-project view, list project items and group by parent.

**Re-parent.** `addSubIssue` with `replaceParent:true` moves a child that already has a parent — you don't remove first. Use `removeSubIssue` only to make an issue top-level. Confirm before re-parenting issues you didn't just create; someone may have nested them deliberately.

**Fix granularity.** When asked to review structure, look for the failure modes that actually recur:
- A Story that isn't independently valuable → its parts are Subtasks of some real Story
- A Story with a single Subtask → it's a Task; fold the two into one issue
- An issue with no `type::` label → unclassified; propose its level
- An idea filed as a Task or Story without `idea` → it reads as committed work
- A Story with a dozen Subtasks, or whose acceptance criteria describe several unrelated behaviors → it's really multiple Stories
- Orphan issues that belong under an existing Epic

Report these as proposals with reasoning, not as edits already made. Granularity is a judgment call and the user owns it — you're surfacing what looks off, not correcting them.

**Bulk status updates.** Set Project fields across many items. Before closing an Epic, check `subIssuesSummary.completed == total` and say so if it isn't — closing a parent with open children usually means something was forgotten rather than finished.

## Mechanics

`scripts/apply.sh` handles tree creation; prefer it over hand-rolled commands. For everything else — Project field resolution, bulk status updates, re-parenting, reading progress — the commands are in `references/gh-commands.md`. Read it before executing writes; the node-ID vs database-ID distinction and the `gh` version split on `item-edit` both cause silent failures if you improvise.

Sub-issue GraphQL mutations take **node IDs** (`I_kwD...`), not issue numbers; the REST endpoints apply.sh uses take **database ids** (`.id`, an integer). The script resolves these for you; you only need this when working outside it. While GraphQL is rate-limited, `gh issue …`, `gh project …` and `gh pr …` fail too, since they use it underneath — the REST equivalents are in `references/gh-commands.md` ("When GraphQL is rate-limited").
