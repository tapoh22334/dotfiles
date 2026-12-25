---
id: scan-merge-commits-with-remerge-diff
kind: decision
scope: design
parent: 002-global-secret-hooks-build
decided_by: session
title: "push の前の検査は、範囲にマージがあるときだけ、--remerge-diff の差分を gitleaks に渡す"
date: 2026-12-25
based_on: ["remerge-diff-shows-only-content-added-in-merge"]
closes: ["which-merge-diff-can-gitleaks-check"]
reversibility: easy
sources: ["https://github.com/tapoh22334/dotfiles/issues/235", "value/002-global-secret-hooks/design.md", "docs/workflows/2026-12-25-merge-commit-secret-scan.json"]
---

決めたこと:

- 範囲にマージがなければ、gitleaks に渡す引数を変えない。
- 範囲にマージがあれば、`--remerge-diff` を追加する。親が 3 つ以上のマージは、`--diff-merges=separate`(それぞれの親との差分)で別に検査する。
- `--remerge-diff` の差分を出力できるかを、先に git で確かめる。出力できなければ `--diff-merges=separate` を使う。

なぜ: 取り込んだだけのマージで、push 先に既にある値まで再び検出すると、修正できない検出で push が止まる(`remerge-diff-shows-only-content-added-in-merge`)。
gitleaks は git の失敗を検出なしとして扱うため、使えるかを先に確かめないと、古い git で検査が実行されないまま push が成功する。

捨てた案:

- `--diff-merges=first-parent`。CI の検査はこの指定を使う。push の前の検査では、既定の枝を取り込むたびに、取り込んだ内容の全部を検査することになる。
- `-m` を常に使う。同じ理由による。加えて、利用者の設定(`log.diffMerges`)で出力の形が変わり、追加した値を検出できないことを、レビューが見つけた。
- `--cc`。gitleaks が解釈できない。

決めたのはセッションである。所有者には聞いていない。
