---
id: rate-limit-wait-bounded
kind: decision
scope: design
title: 上限に達したら、解除される時刻が近いときだけ回数を限って待ち、遠ければ時刻を表示し、終了コード 75 で止まる
parent: github-api-limits
date: 2026-12-16
based_on: [graphql-limit-misread]
opens: []
closes: []
sources:
  - https://github.com/tapoh22334/dotfiles/issues/155
  - config/claude/.claude/skills/github-tickets/scripts/ghapi.py
---

決めたこと:ghapi.py は、403・429 とヘッダー(X-RateLimit-Remaining が 0、Retry-After)、本文の rate limit の語、GraphQL の type RATE_LIMIT のどれかで上限と判定する。待つ時間は Retry-After か X-RateLimit-Reset から決める。待つ時間が 300 秒以下なら待ち、再試行する。再試行は 3 回までにする(GT_RATE_MAX_WAIT・GT_RATE_RETRIES で変えられる)。それより長いか、回数を使い切ったら、解除される時刻の目安を表示し、終了コード 75 で止まる。作った Issue の番号はその都度 manifest に書き戻すため、止まったあとに再実行しても重複しない。

なぜ:1 時間の上限を待ち続けると、セッションはその間なにもできない。止まって時刻を表示すれば、ほかの作業を進め、時刻のあとに再実行できる。

捨てた案:解けるまで無制限に待つ案(full-auto の「無限リトライは禁止」に反する)。

決めた者:セッション。
