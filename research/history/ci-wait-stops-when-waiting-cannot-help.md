---
id: ci-wait-stops-when-waiting-cannot-help
kind: decision
scope: design
title: "gh-ci-wait は、チェックが 0 件で待っても CI が始まらない理由があれば、猶予を待たずに終了コード 3 で終わる"
parent: github-api-limits
themes: [work-start-to-close]
decided_by: session
date: 2027-01-01
based_on: [ci-wait-rest-floor]
reversibility: easy
sources: ["https://github.com/tapoh22334/dotfiles/issues/172", "config/my-utils/bin/gh-ci-wait", "docs/workflows/2027-01-01-gh-ci-wait-zero-checks.json"]
---

決めたこと:チェックが 0 件のとき、gh-ci-wait は理由を調べる。次のどちらかなら、猶予(既定 600 秒)を待たず、理由を出力し、終了コード 3 で終わる。

- PR の最新のコミットと、取り込む先のブランチのどちらにもワークフローのファイルがない。
- PR にコンフリクトがある。push で起動するワークフローの登録が遅れることがあるため、続けて 2 回読んで確かめる。

ファイルの一覧が途中で切れたときと、一覧を読めなかったときは、これまでどおり猶予まで待つ。

なぜ:猶予の 600 秒は Bash の時間の上限と同じである。終了コードを受け取る前に、コマンドがバックグラウンドに移っていた。この不備は 2027-01-01 までに 47 回記録された。

捨てた案:

- 猶予の既定を短くする。チェックの登録が遅れるだけの PR でも、gh-ci-wait が 0 件と判定し、終わる。
- `actions/workflows` の件数で判定する。ファイルがなくても、GitHub が自動で作るワークフローが数えられる。

残るリスク:ワークフローがなく、外部のアプリだけがチェックを登録するリポジトリでは、登録の前に終了コード 3 で終わることがある。終了コード 3 は完了を意味しない。マージの前にチェックの一覧をもう一度確かめることを、guides/pr-ci.md に書いた。

[ci-wait-rest-floor](ci-wait-rest-floor.md) の、0 件のまま猶予を過ぎたら終了コード 3 で止まる決まりは、そのまま残る。
