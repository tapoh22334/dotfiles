---
id: 001-ja-review-gate
kind: question
form: goal
title: ja-review を通していない日本語の本文が、Issue・PR・コメント・研究の報告に載らない
themes: [text-review]
status: active
date: 2026-12-16
sources: ["https://github.com/tapoh22334/dotfiles/issues/158", "value/001-ja-review-gate/orient.md"]
activity: implementation
---

#158 の本文(そのまま引用):「規則の文は既にあり、守られなかった。文を足しても守られないため、仕組みで止める方法を検討する。」

ja-review を通す前の本文が公開の場に載り、あとから書き換える出来事が、2026-12-04 から 2026-12-16 までに 8 回あった。
Claude Code のセッションが Issue・PR・コメント・研究の報告を出す前に、フックが、ja-review を通した記録のない日本語の本文を止める。
達成の条件は、value/001-ja-review-gate/acceptance/ の受入シナリオがすべて通り、PR がマージされることである(#158 の完了とする範囲)。~/.dotfiles の更新でフックを有効にするのは所有者である。
