---
id: github-body-link-format
kind: decision
scope: design
activity: implementation
decided_by: requester
commitment: tentative
reversibility: easy
title: "GitHub に書く本文では番号の URL を [#16](URL) の形にし、表示が乱れる形をフックで止める"
themes: [text-review]
date: 2026-12-17
sources: ["https://github.com/tapoh22334/dotfiles/issues/179", "https://github.com/tapoh22334/dotfiles/pull/180", "https://github.com/teasimulation/business/issues/108"]
based_on: [ja-review-gate-hook]
---

CLAUDE.md の決まりどおりに `#16(URL)を` と書くと、GitHub は次の空白までをリンクにし、後ろの日本語もリンクになった(business#108)。
本人の言葉(2026-12-17):「linterみたいな軽量なチェックではじける?また、そもそも生成しないように一言ルールにかける?」
セッションが決まりとフックの両方を推奨し、本人が「マージまでお願い」と答えた。推奨をまとめて了承したため、仮決めとする。

比べた書き方は 3 つである。`#16(URL)` のままにすると、後ろに日本語が続くたびに表示が乱れる。`#16(<URL>)` は範囲が正しくなるが、GitHub が URL の表示を番号に置き換え、`#16(#16)` と表示される。
`[#16](URL)` は番号だけがリンクになるため、これを採用した。会話の返答は GitHub で表示しないため、`#16(URL)` のままとした。
決まりだけでは書き損じが残るため、ja-review-gate.py が、ja-review の記録があっても、日本語まで広がる URL を含む本文を止める。
ほかのリポジトリとセッションが従う決まりのため、記録する。
