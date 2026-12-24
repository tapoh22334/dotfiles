---
id: repo-hookspath-overrides-global-hookspath
kind: proposition
form: result
evidence: experiment
parent: which-mechanism-applies-check-to-all-repos
title: "リポジトリの設定に core.hooksPath があると、全体の設定の core.hooksPath のフックは実行されなかった"
status: confirmed
date: 2026-12-24
sources: ["https://github.com/tapoh22334/dotfiles/issues/221#issuecomment-8023373683", "docs/research/2026-12-24-global-secret-hooks/prior-art.md"]
---

観測したこと: 検証用の一時的なリポジトリで、全体の設定とリポジトリの設定の両方に `core.hooksPath` を書き、コミットを 1 回実行した(git 2.53.0)。
実行されたのは、リポジトリの設定が指すフックだけであった。全体の設定が指すフックは実行されなかった。

親の問いについて言えること: 全体の `core.hooksPath` だけでは、独自の `core.hooksPath` を持つリポジトリに検査が適用されない。そのリポジトリには、別の扱いが要る。
言えないこと: 作業用のサーバーで独自の値を持つリポジトリの数と、値を書いた者は、この試作では確かめていない。
