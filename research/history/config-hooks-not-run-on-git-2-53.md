---
id: config-hooks-not-run-on-git-2-53
kind: proposition
form: result
evidence: experiment
parent: which-mechanism-applies-check-to-all-repos
title: "git 2.53.0 では、設定によるフックを定義し、コミットしても、フックは実行されなかった"
status: confirmed
date: 2026-12-24
sources: ["https://github.com/tapoh22334/dotfiles/issues/221#issuecomment-8023373683", "docs/research/2026-12-24-global-secret-hooks/prior-art.md"]
---

観測したこと: 検証用の一時的なリポジトリで、`hook.<名前>.command` と `hook.<名前>.event` を設定し、コミットを 1 回実行した。フックは実行されなかった。
対象は、作業用のサーバーの git 2.53.0 である。`git hook run` のコマンドはあるが、設定によるフックの定義は、この版では使えなかった。

親の問いについて言えること: git の設定によるフックは、このサーバーでは候補にならない。
言えないこと: これより新しい版の git で使えるかは、確かめていない。
