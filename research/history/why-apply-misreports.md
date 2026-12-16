---
id: why-apply-misreports
kind: question
title: apply.sh が、上限のときと Organization の Issue のときに誤った結果を返すのはなぜか
parent: github-api-limits
status: answered
date: 2026-12-16
sources:
  - https://github.com/tapoh22334/dotfiles/issues/153
---

問い:apply.sh の ✓ と ✗ をそのまま信頼できないのはなぜか。答えは、子の結果の 2 件(上限を GraphQL の失敗として読み違える・Issue の側の projectItems が空を返す)である。
