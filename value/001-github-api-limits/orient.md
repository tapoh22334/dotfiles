# orient — GitHub の API の上限で止まらない Issue の登録と CI の確認

## 価値仮説(VH-1)

並行して動くセッションが、GitHub の GraphQL の上限に達しても、Issue の登録・ボードの確認・CI の確認を続けられる。
apply.sh の ✓ と ✗ を、セッションが確かめ直さずに信頼できる。

## 誰のためか

- Issue を登録し、ボードに載ったかを確かめるセッション(full-auto の「バックログの後始末」)。
- PR の CI を待ってからマージするセッション。
- 完了の報告で ✓ と ✗ を読む利用者。

## 根拠

- research/history の graphql-limit-misread:上限を番号の誤りや到達できない Project として表示した。
- research/history の org-board-false-negative:teasimulation の Issue は、ボードに載っていても ✗ になった。
- 提案箱の ci-polling-burns-graphql-fca5:gh pr checks --watch --interval 15 が GraphQL を使い続けた。

## 作らない選択肢と比べた結果

| 選択肢 | 判定 |
|---|---|
| 何もしない(セッションが毎回 REST で確かめ直す) | 採らない。確かめ直しが GraphQL をさらに使い、提案箱に 15 件ほどの再発がある |
| ops の毎時のワークフローにボードへの追加を任せる | 採らない。verify の誤判定と、上限の誤表示は残る |
| apply.sh と CI の待ち方を REST にする | 採る(research/history の github-tickets-rest-only・ci-wait-rest-floor) |

## 範囲

- 範囲:github-tickets の apply.sh、CI を待つ共通のコマンド(gh-ci-wait)、グローバルの CLAUDE.md の CI の項。
- 範囲外:research-reports の publish-report(teasimulation/research-reports#101)、ops の scripts/new-project(ops の Task)、
  vf-compose の ship の部品(提案 vf-compose-ship-uses-graphql-6622)。
