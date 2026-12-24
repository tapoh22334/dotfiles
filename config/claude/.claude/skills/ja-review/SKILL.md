---
name: ja-review
description: Review a Japanese text from every viewpoint at once — out-of-place words (話し言葉・広告・比喩), style rules (文末・表記), and more as they are added — by running one reviewer agent per viewpoint in parallel and merging their findings into one list of 「原文」→「修正案」. Use after writing or heavily revising a Japanese README, design doc, Issue or PR body, or note, and whenever the user says 日本語レビュー / 文章をチェックして / 全観点で見て / 書いた文書を検査して / 話し言葉を直して / 場違いな言葉 / 位相 / 広告っぽい / 文体チェック / ja-review. Also the place to look up each viewpoint's rules before writing.
---

# ja-review

Each viewpoint has its own rules file and its own reviewer agent, so each can be
fixed and measured on its own. This skill is the single entry: it picks the
viewpoints that apply, runs their reviewers in parallel, and merges the results.

## Viewpoints

| 観点 | Reviewer agent | Rules | Applies to |
|---|---|---|---|
| 言葉 | `ja-word-reviewer` | `viewpoints/word.md` | every text: repository documents, Issue/PR bodies, notes |
| 文体・表記 | `ja-style-reviewer` | `~/.claude/doc-style.md` | repository documents only |

Planned (dotfiles #44): 文書の構成, リスト・表・強調, 文の作り. Add a row when a
viewpoint's rules and reviewer exist.

Before writing, read the rules of every viewpoint that applies to the text.

## Steps

1. **Get the text into a file.** If it is an Issue/PR body, a draft in the
   conversation or a Notion page, write it to
   `~/tmp/ja-review/<YYYY-MM-DD>-<slug>/text.md` first; reviewers read files.
   In auto mode, do not start the reviewers in the script that writes the file
   (step 3 shows the two scripts).
2. **Pick the viewpoints** from the table by the kind of text. If the user names
   viewpoints, run only those.
3. **Run the reviewers in parallel**, all in one message, each given the file
   path and nothing about the other viewpoints. Each returns lines of
   `<file>:<line> [観点] 「原文」→「修正案」`, then a 要確認 section.
   The reviewers run on Haiku 5.5 (`model: haiku` in their agent files; decided
   2026-12-17 after comparing findings with Sonnet, ops#91). If a reviewer fails
   because the text is too long for it, run that viewpoint again with
   `model: sonnet` on the Agent call.

   In auto mode, send two REPL calls. If one script both writes the text and calls
   Agent, nothing in it runs, not even the write (dotfiles#195). The first script
   writes or edits the text. The second is only this, with your own values written out
   (no variables, no `${}`, no comments):

   ```js
   const r = await Promise.allSettled([tools.Agent({description: "言葉の観点のレビュー", subagent_type: "ja-word-reviewer", prompt: "/home/<user>/tmp/ja-review/2026-12-23-example/text.md を検査してください。GitHub の Issue のコメントです。"})]); r
   ```

   For a repository document, add the `ja-style-reviewer` call to the same array.
   Both REPL calls can go in one reply: they run in order, so splitting costs no extra
   round trip. Do that only when the first script is just a short `write()` or `edit()`;
   if it also runs git or other commands, read its result before sending the second.
   If the first script failed, discard the review and run it again: the reviewers read
   an old file or none.
4. **Merge.**
   - Sort by line.
   - When two viewpoints touch the same phrase, write one 修正案 that satisfies
     both, and tag it with both viewpoints. If they cannot both be satisfied,
     show both and say which you would take.
   - Keep each reviewer's 要確認 items in a separate section.
5. **Stamp the reviewed file** once the findings are reflected:
   `python3 ~/.claude/hooks/ja-review-gate.py stamp <file>`. Stamp the exact file that
   will be passed on (`--body-file`, the manifest, the report directory). A PreToolUse
   hook blocks `gh issue|pr create|edit|comment`, `gh pr review`, `gh pr merge` (`--body`), `gh issue|pr close` (`--comment`), `gh api ... body=`,
   `apply.sh` and `publish-report` when a Japanese body has no stamp. Stamps are keyed by
   sha256, so editing the file after stamping blocks again. Run the stamp as its own
   command, before the one that posts: the hook checks the whole command before any of it
   runs, so `stamp <file> && gh pr create ...` is blocked (dotfiles#196). Stamp only after this review
   ran: the stamp is the record that it did (dotfiles#158).

## Output

```
<line> [観点] 「原文」→「修正案」
...

要確認
<line> [観点] 「原文」→「修正案」 — <前提とした読み・迷った理由>

言葉 N 件 / 文体・表記 M 件
```

Apply the fixes only when the user asked for the text to be fixed, or when
CLAUDE.md says to reflect the findings. Then apply every finding. For a 要確認
item, decide by the reading you recommend, apply the fix, and leave one line on how
you read it where the text's record is kept (such as a comment on the PR or Issue).
Ask the user only about an item that depends on a fact or an intention only they
know. If they are away, take the recommended reading and record it the same way.
