# userflows

| ID | 誰が | 流れ | 得るもの | 要求 |
|---|---|---|---|---|
| UF-1 | Issue を登録するセッション | manifest を書く → apply.sh → ✓ を読む | teasimulation の Issue でも、ボードに載ったことを確かめ直さずに信頼できる | REQ-1・REQ-2・REQ-3・REQ-6 |
| UF-2 | 閉じたあとに確かめるセッション | PR で Issue を閉じる → apply.sh --verify | 番号のない古い manifest でも ✓ になる | REQ-7 |
| UF-3 | 上限の間に登録するセッション | apply.sh → 上限 → 短ければ待ち、続ける / 長ければ時刻を見て、止まる → 時刻のあとに再実行 | 原因を番号の誤りと取り違えず、作った Issue が重複しない | REQ-4・REQ-5・REQ-6 |
| UF-4 | CI を待つセッション | PR を作る → gh-ci-wait → 終了コードで判断してマージ | GraphQL を使わずに待て、0 件や時間切れを完了と読まない | REQ-8・REQ-9・REQ-10 |
