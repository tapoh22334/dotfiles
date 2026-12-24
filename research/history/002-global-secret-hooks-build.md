---
id: 002-global-secret-hooks-build
kind: question
form: goal
means_for: 002-global-secret-hooks
activity: implementation
themes: [secret-check-hooks]
title: "全体のフックとセッションのフックが、作業用のサーバーの全リポジトリで動いている"
status: active
date: 2026-12-24
sources: ["https://github.com/tapoh22334/dotfiles/issues/221", "docs/workflows/2026-12-24-global-secret-hooks.json", "value/002-global-secret-hooks/orient.md"]
---

依頼者の言葉は `owner-wants-secret-check-tooling` に引用した。この目的は、作る判断(`build-global-secret-hooks`)が始めた実装の流れの起点である。

作るものは、git の全体のフック、全体の検査の設定、Claude Code の PreToolUse のフック、導入のスクリプト、文書である(value/002-global-secret-hooks/orient.md の要素の表)。
達成の条件は 3 つある。受入シナリオがすべて成功する。PR がマージされる。作業用のサーバーへの適用を確かめる。ほかのマシンには適用しない。
打ち切りの条件と、未達のときに報告することは、`002-global-secret-hooks` と同じである。
