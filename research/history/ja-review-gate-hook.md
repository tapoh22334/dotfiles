---
id: ja-review-gate-hook
kind: decision
scope: design
decided_by: session
means_for: 001-ja-review-gate
title: "Claude Code の PreToolUse のフックで、ja-review を通した記録のない日本語の本文を止める"
date: 2026-12-16
based_on: ["owner-wants-mechanism-not-rule"]
sources: ["value/001-ja-review-gate/orient.md", "docs/workflows/2026-12-16-ja-review-gate.json"]
---

比べた案は、知らせるだけのフック・止めるフック・規則の文の追加・何もしないの 4 つである(orient.md の「作らない選択肢」と「方式の比較」)。
規則の文は既にあり、8 回守られなかったため、知らせるだけでは足りないと判断した。止めるフックは、本文の sha256 の記録と照合する。
ja-review を通したあとに本文を変えると、再び止まる。フックが失敗したときは止めない。

所有者の判断は要らないと判定した。#158 の本文が、判定をセッションに委ねている(「所有者の判断が要るなら」)。
フックは settings.json の 1 項を外せば戻せる。コミット・アーティファクトの公開・MCP のツールでの投稿は止めない(非スコープ)。
