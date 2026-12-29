---
id: merge-with-repo-flag
kind: decision
scope: design
title: "マージのコマンドに -R を付け、手元のブランチの切り替えを実行させない"
themes: [work-start-to-close]
activity: implementation
decided_by: session
date: 2026-12-29
based_on: []
reversibility: easy
sources: ["https://github.com/tapoh22334/dotfiles/issues/161", "https://github.com/cli/cli/blob/v2.96.0/pkg/cmd/pr/merge/merge.go", "docs/workflows/2026-12-29-pr-merge-worktree.json"]
---

決めたこと:全セッションが従うマージのコマンドを、`gh pr merge <PR の番号> -R <owner>/<repo> --merge --delete-branch` にする。

なぜ:`-R` がないと、gh はマージのあとに手元で取り込む先のブランチに切り替える。そのブランチを別の worktree が使っていると切り替えに失敗し、
マージに成功しても終了コードが 1 になる。`-R` を付けると、gh は手元の切り替えと削除を実行せず、remote のブランチだけを削除する
(gh 2.96.0 のソースで確かめた)。この不備は 2026-12-29 までに 23 回以上記録された。`-R` を付けた実行が失敗しなかったという記録も 2 件ある。

捨てた案:

- コマンドを変えず、失敗のあとに PR の状態を確かめ、残ったブランチを削除する。毎回の手間が残り、終了コードで成否を判定できない。0 以外で終わったときの手順としてだけ残す。
- REST の API でマージし、ブランチを別に削除する。コマンドが 2 つになり、マージの失敗を確かめずに削除すると PR が閉じる。GraphQL の上限で失敗したときの手段としてだけ残す。

手元のブランチは残る。作業データを削除するときに削除する。全セッションに影響するため記録する。決めたのはセッションである。
