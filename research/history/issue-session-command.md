---
id: issue-session-command
kind: artifact
artifact: tool
title: "issue-session(Issue のラベルから作業を始める仕組み)"
themes: [work-start-to-close]
activity: implementation
status: active
date: 2026-12-23
url: https://github.com/tapoh22334/dotfiles/blob/master/config/issue-session/issue-session
catalog: tool
does: "GitHub の Issue にラベルを付けると、Claude が担当し、PR の作成まで進める"
use: "Issue に `auto-run` のラベルを付ける。すぐに始めるときは `issue-session start <リポジトリ>#<番号>`、様子を見るときは `issue-session status` を実行する"
sample: https://github.com/tapoh22334/dotfiles#issue-session
checked: 2026-12-23
note: "10 分ごとに確かめるため、始まるまでに待ち時間がある。同時に動くのは 3 件までである"
sources:
  - "config/issue-session/issue-session"
  - "config/issue-session/issue-session.timer"
  - "https://github.com/tapoh22334/dotfiles/issues/195"
---

2026-12-23 に、ラベルから始まったセッションが sources の Issue を完了させ、main に取り込んだ。
