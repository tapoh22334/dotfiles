---
id: github-api-limits
kind: question
form: goal
title: 並行するセッションが GitHub の API の上限で止まらずに、Issue の登録と CI の確認を続けられる
themes: [github-api-callers]
status: active
date: 2026-12-16
sources:
  - https://github.com/teasimulation/ops/issues/79
  - https://github.com/tapoh22334/dotfiles/issues/153
  - https://github.com/tapoh22334/dotfiles/issues/156
activity: implementation
---

本人の言葉(ops に届いた依頼の要旨):「GitHub の API の利用上限(特に GraphQL)に、並行して動く Tower のセッションが何度も当たって作業が止まる問題を、提案箱の不備から直す(2026-12-16 本人決定)。実装レベルの判断は推奨で決め、本人に聞くのは上流の重要な分かれ目だけ」

dotfiles の範囲は、github-tickets の apply.sh と、全セッションの CI の待ち方である。publish-report は teasimulation/research-reports#101 が、ops の scripts/new-project は ops の Task が扱う。
