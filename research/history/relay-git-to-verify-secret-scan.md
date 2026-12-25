---
id: relay-git-to-verify-secret-scan
kind: decision
scope: design
parent: 002-global-secret-hooks-build
decided_by: session
title: "全体のフックは、gitleaks が実行する git を中継し、git の終了コードで検査が実行されたかを判定する"
date: 2026-12-25
based_on: ["gitleaks-exits-zero-without-scanning"]
closes: ["how-to-know-secret-scan-ran"]
reversibility: easy
sources: ["https://github.com/tapoh22334/dotfiles/issues/242", "value/002-global-secret-hooks/design.md", "global-githooks/scan-git/git", "docs/workflows/2026-12-25-secret-scan-not-run.json"]
---

決めたこと:

- gitleaks がコマンドを探す場所の先頭に、git を中継するスクリプトを置く。差分の形と内容に影響する設定を固定し、git の終了コードを記録する。
- 記録が 0 でないか、記録がないか、gitleaks が検査を途中でやめたと出力していれば、検出がなくても、コミットと push を止める。
- git が標準エラーに出力しただけでは止めない。標準エラーを gitleaks に渡さないため、検査は最後まで実行される。

なぜ: gitleaks の終了コードでは、検出なしと、検査が実行されなかったことを区別できない(`gitleaks-exits-zero-without-scanning`)。

採らなかった案:

- 検査の前に、同じ `git log` を実行して確かめる。時間が 2 倍になる。警告が出ただけの push も止めるか、検査しないまま通すかになる。
- gitleaks の標準エラーの文(「0 commits scanned」など)で判定する。文は版で変わりうる。差分のないコミットでも同じ文が出力される。
- 設定の固定だけをする。値が無効な設定と、git の失敗を判定できない。

決めたのはセッションである。所有者には聞いていない。
