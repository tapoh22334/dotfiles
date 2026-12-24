---
id: graphql-limit-misread
kind: proposition
form: result
title: GraphQL の上限の間、apply.sh は上限を番号の誤りや到達できない Project として表示した
parent: why-apply-misreports
status: confirmed
date: 2026-12-16
sources:
  - https://github.com/tapoh22334/ways-of-working/blob/main/proposals/closed/2026-12-16-apply-preflight-rate-limit-misread-296e.md
  - https://github.com/tapoh22334/ways-of-working/blob/main/proposals/closed/2026-12-16-graphql-limit-blocks-tickets-first-cae9.md
  - https://github.com/teasimulation/ops/issues/79
---

観測したこと:2026-12-16 に、apply.sh の preflight は「#43 cannot be read — check the number」「project #4 not reachable」を出して止まった。同じ時刻の gh の呼び出しは「API rate limit already exceeded」を返した。12:31 JST に、gh api rate_limit は GraphQL の残りを 3,128 と返した。同時に、GraphQL の応答は RATE_LIMIT で、ヘッダーは X-Ratelimit-Remaining: 0 であった(ops#79 の観測)。

言えること:rate_limit の残りでは上限を判定できない。上限は失敗した応答のヘッダーと本文で判定する必要がある。
