---
id: does-secret-hooks-apply-stop-normal-work
kind: question
parent: 002-global-secret-hooks-build
activity: implementation
title: "全体のフックとセッションのフックを作業用のサーバーに適用すると、秘密の値を含まない作業が止まるか"
status: answered
date: 2026-12-24
sources: ["value/002-global-secret-hooks/nfr.md", "https://github.com/tapoh22334/dotfiles/issues/221"]
---

親への寄与: 作業用のサーバーでは、数十本のセッションが並行して作業している。適用が作業を止めるなら、適用の前に規則か逃がし方を直す必要がある。

答え: 適用した時点では、全体のフックとセッションのフックは、秘密の値を含まない作業を止めていない(`secret-hooks-applied-without-false-stop`)。
