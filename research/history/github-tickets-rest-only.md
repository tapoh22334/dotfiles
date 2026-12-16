---
id: github-tickets-rest-only
kind: decision
scope: design
title: apply.sh の GitHub の呼び出しを、すべて REST にする
parent: github-api-limits
date: 2026-12-16
based_on: [graphql-limit-misread, org-board-false-negative]
opens: []
closes: [why-apply-misreports]
sources:
  - https://github.com/tapoh22334/dotfiles/issues/153
  - config/claude/.claude/skills/github-tickets/scripts/ghapi.py
---

決めたこと:apply.sh の呼び出し(認証と権限、Project、Issue の一覧・読み取り・作成、ラベル、親子付け、ボードへの追加、ボードの確認)を、すべて scripts/ghapi.py 経由の REST(gh api)にする。ボードは Project の側の items を q=repo:<リポジトリ> で 1 回だけ読む。Issue の親は、子の REST の parent_issue_url で確かめる。

なぜ:GraphQL の上限は全セッションで共有される。rate_limit の残りも信頼できない。REST は応答のヘッダーで上限を判定できる。また、gh の issue と project のサブコマンドが内部で使う GraphQL を避けられる。

捨てた案:GraphQL のまま上限の語を見分けて表示だけ直す案は、上限の間に登録が止まることを変えない。REST に切り替えるのを上限のときだけにする案は、経路が 2 つになり、片方が試されないまま残る。

決めた者:セッション(依頼は実装の判断を推奨で決めることを任せた)。
