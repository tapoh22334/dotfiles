---
id: 002-global-secret-hooks
kind: question
form: goal
activity: strategy
themes: [secrets-stopped-before-commit]
title: "どのリポジトリでも、秘密の値を含むコミットがコミットの前に止まる"
status: active
date: 2026-12-24
sources: ["https://github.com/tapoh22334/dotfiles/issues/221", "https://github.com/tapoh22334/dotfiles/issues/219", "value/002-global-secret-hooks/orient.md"]
---

#221 の題(そのまま引用):「どのリポジトリでも、秘密の値を含むコミットをコミットの前に止め、検査を省くコミットをセッションにさせない」
依頼者の言葉は `owner-wants-secret-check-tooling` に引用した。

作業用のサーバーでは、秘密の値の検査が、約 95 の作業ツリーのうち 5 でしか実行されない。検査を全リポジトリに適用し、Claude Code のセッションが検査を省くコマンドと、秘密を含みうるファイルの値を表示するコマンドを止める。
価値仮説・作らない選択肢・非スコープは value/002-global-secret-hooks/orient.md にある。

達成の条件は 2 つある。#221 の完了条件 6 つを満たす。作業用のサーバーに適用し、確かめる。
打ち切りの条件は 2 つある。適用の前の検査で、秘密の値を含まないコミットが止まる作業ツリーが残り、規則を減らしても扱いが決まらないときは、全体のフックの登録を見送る。
依頼者が実行の前の確認を求めた変更(`owner-confirm-before-disruptive-change`)が要ると分かったときは、実行せずに止まる。
どちらのときも、止まった理由と、検査で止まった件数と規則の名前を #221 に報告する。
