---
id: global-hookspath-covers-existing-and-new-clones
kind: proposition
form: result
evidence: survey
parent: which-mechanism-applies-check-to-all-repos
title: "全体の core.hooksPath だけが、1 回の設定で既存のリポジトリと新しい clone の両方に適用された"
status: confirmed
date: 2026-12-24
sources: ["docs/research/2026-12-24-global-secret-hooks/prior-art.md", "https://git-scm.com/docs/githooks", "https://git-scm.com/docs/git-config", "https://github.com/pre-commit/pre-commit/blob/main/pre_commit/commands/install_uninstall.py"]
---

観測したこと(先行の調査の判定。公式の文書と、道具のコードを読んだ結果である):

- git の全体の設定の `core.hooksPath` は、1 回の設定で、既存のリポジトリと新しい clone の両方に適用される。
- `init.templateDir` は、新しい clone にしか適用されない。既存の作業ツリーには適用されない。
- pre-commit の枠組みは、clone ごとに install が要る。`core.hooksPath` が設定されていると、install を拒否する。
- 全体の `core.hooksPath` を設定すると、git はリポジトリの `.git/hooks` を使わなくなる。両方を実行する既存のものは見つからなかった。
- 検出の道具は、このリポジトリが既に使っている gitleaks 8.30.1 を採用できる。

親の問いについて言えること: 4 つの候補のうち、リポジトリごとの作業なしで既存の作業ツリーに適用されるのは、全体の `core.hooksPath` である。
言えないこと: git の設定によるフックが使えるかと、リポジトリの設定との優先の順は、この調査では未確認であった。試作で確かめた(同じ問いの下の 2 つの結果)。
