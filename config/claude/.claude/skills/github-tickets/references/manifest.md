# Ticket manifest schema

A manifest declares the **intended end state** of a ticket tree. `scripts/apply.sh`
creates it and then diffs the manifest against GitHub, so a step that fails while
earlier steps succeed is caught rather than assumed.

## Minimal

```yaml
repo: owner/name          # optional inside a gh repo
project:                  # required; `project: none` to opt out
  number: 4
  owner: tapoh22334

epics:
  - title: iPad版をApp Storeで公開リリースする
    body: |
      ## 解決する課題
      iPad向けに動作するが、一般ユーザーが正規に入手できる状態にない。

      ## 成功指標
      App Storeで公開され、一般ユーザーが入手・利用できる。
    children:
      - title: 初見ユーザーが公開に耐えるモードだけを見られる状態にする
        body: |
          ## ユーザーストーリー
          初見ユーザーとして、完成度の低いモードを見せられたくない。
        children:
          - title: 全モードをリリース基準で評価し公開/据え置きを判定する
```

Nesting sets the level, and the matching `type::` label is added automatically:

| Where the node sits | Level |
|---|---|
| under `epics:` | epic |
| child of an epic, **with** children | story |
| child of an epic, **without** children | task |
| child of a story | subtask |
| under `stories:` / `tasks:` | story / task |

Do not put `type::` in `labels:` — it is refused, since nesting already decides
it. Preflight also refuses a new Epic or Story with fewer than two children (a
one-child Story is a Task) and a Task or Subtask that has children. Adopted nodes
(`issue:`) skip the child-count check, because a manifest may list only the
children being added. They do not skip the no-children rule for a Task or
Subtask: a child under an adopted Subtask would be filed as a fourth level.

Preflight also reads every adopted issue and refuses the run when its title on
GitHub differs from the node's title. A wrong number would otherwise be moved
under the node's parent on apply and still pass verify. If the issue was renamed
on purpose, copy the new title into the node. Adopted issues that are closed are
marked `(closed)` in the plan and in verify, and a new node planned under a
closed adopted parent prints a warning.

## Fields

| Field | Applies to | Meaning |
|---|---|---|
| `title` | all | Required. Ends in a verb; reads standalone in a list of eighty. |
| `body` | all | Markdown. Use `\|` block scalars. Follow the level's template. |
| `children` | all | Nested nodes, one level down. |
| `key` | all | Stable id for cross-references. Auto-generated if omitted. |
| `level` | child of an epic | `story` or `task`. Needed for an adopted node listed without its children, whose level nesting cannot tell. Without it, no type label is checked for that node, and a pinned Task under an Epic is not checked for `type::task`. |
| `issue` | all | An **existing** issue number. That node is not re-created — it is adopted and verified. Its title must match the issue's title on GitHub. This is how you retrofit a manifest onto tickets that already exist. |
| `labels` | all | A **list** (`[kind::bug]` or one `- item` per line), never a bare string. `kind::bug` / `kind::chore` / `idea` / `triage` go here. |
| `assignees` | all | GitHub logins. |
| `milestone` | all | Milestone title. |

Top-level `stories:` and `tasks:` are for work with no Epic. A single issue —
one bug, one chore, one idea — is a one-node `tasks:` manifest:

```yaml
repo: owner/name
project:
  number: 4
  owner: tapoh22334
tasks:
  - title: Navigator 起動時に古いプロセスを掃除する
    labels: [kind::bug]
    body: |
      ## やること
      ...
```

## Project block

```yaml
project:
  number: 1
  owner: tapoh22334      # defaults to @me
```

The block is required. Without it, preflight refuses to write: a forgotten block
used to file issues that never reached the board, and nothing reported it.

To file issues without a board, write `project: none`. Use it only when the user
asked for that. It is not the fix for a missing `project` scope; for that, the user
runs `gh auth refresh -s project`.

## Running it

Options may come before or after the manifest; an unknown option is refused.

```bash
export GT_SCRIPTS=~/.claude/skills/github-tickets/scripts

apply.sh --check   tickets.yml   # prerequisites only. Nothing is written.
apply.sh --plan    tickets.yml   # the tree that would be created.
apply.sh           tickets.yml   # create, then verify.
apply.sh --verify  tickets.yml   # diff an existing tree against the manifest.
```

`--check` runs automatically before any write, and a failure **refuses to write
anything**. This matters because a half-created tree cannot be cleanly undone —
closing an issue leaves it visible forever.

`--verify` deliberately still runs when preflight fails, since diagnosing an
already-broken tree is when it is most needed.

## Adopting an existing tree

Put the real issue numbers in `issue:` and run `--verify`. This answers "did that
actually land?" for trees created before the manifest existed:

```yaml
epics:
  - issue: 184
    title: iPad版をApp Storeで公開リリースする
    children:
      - issue: 185
        title: 初見ユーザーが公開に耐えるモードだけを見られる状態にする
```

## Notes

- YAML is read with PyYAML when installed, otherwise a bundled reader
  (`miniyaml.py`) that covers this schema. There is no install step.
- Re-running `apply.sh` on a manifest whose nodes all carry `issue:` numbers is
  safe — existing nodes are adopted, not duplicated. apply writes `issue: N` into
  the manifest as each issue is created, so after a run every node carries its
  number; commit the manifest then. When a title appears more than once in the
  file, apply asks you to write that number by hand.
- `--verify` looks up a node without `issue:` by its title among open and closed
  issues, and asks you to pin it. Two issues with the same title fail the node.
- A GitHub rate limit stops the run with exit code 75 and the time it lifts
  (see SKILL.md). Rerun after that time.
