---
id: org-board-false-negative
kind: proposition
form: result
title: Organization の Issue をユーザーの Project に載せると、Issue の側の projectItems は空を返す
parent: why-apply-misreports
status: confirmed
date: 2026-12-16
sources:
  - https://github.com/tapoh22334/ways-of-working/blob/main/proposals/open/2026-12-16-apply-verify-board-org-false-negative-f80a.md
  - https://github.com/tapoh22334/dotfiles/issues/154
---

観測したこと:直す前の apply.sh で ~/working/ops/docs/tickets/2026-12-16-github-api-limits-ops.yml を --verify すると、teasimulation/ops#79〜#81 の 3 件がすべて「NOT on project board」になった。同じ時刻に、REST の GET users/tapoh22334/projectsV2/4/items?q=repo:teasimulation/ops は 58 件を返し、そこに 3 件があった。直したあとの apply.sh は 3 件とも ✓ を返した。提案箱には同じ誤判定が 15 件ほどある。

言えること:ボードに載っているかは、Project の側の項目で確かめる必要がある。
