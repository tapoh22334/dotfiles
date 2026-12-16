---
id: ci-wait-rest-floor
kind: decision
scope: design
title: CI は REST を 60 秒以上の間隔で読む gh-ci-wait で待ち、チェックが 0 件なら完了としない
parent: github-api-limits
date: 2026-12-16
based_on: [graphql-limit-misread]
opens: []
closes: []
sources:
  - https://github.com/tapoh22334/dotfiles/issues/156
  - https://github.com/tapoh22334/ways-of-working/blob/main/proposals/closed/2026-12-16-ci-polling-burns-graphql-fca5.md
  - config/my-utils/bin/gh-ci-wait
---

決めたこと:CI の待ち方を、REST の pulls・check-runs・commit status を読む共通のコマンド gh-ci-wait にする。間隔の下限は 60 秒で、短い値は 60 秒に上げる。完了は #165 の条件(チェックが 1 件以上で、どれも pass か skipping)に合わせる。check-runs の success・neutral・skipped と commit status の success を pass とする。0 件のまま猶予(既定 600 秒)を過ぎたら、終了コード 3 で止まる。

なぜ:gh pr checks --watch --interval 15 は GraphQL を 15 秒ごとに呼ぶ。並行する監視が共有の上限を使い切った。60 秒なら、10 本の監視でも REST の 1 時間 5,000 回のうち約 1,800 回である。

捨てた案:gh run watch は REST であるが、実行の ID ごとに 1 本しか見ず、commit status も見ない。間隔の既定も 3 秒である。

決めた者:セッション。
