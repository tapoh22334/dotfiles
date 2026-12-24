---
id: session-hook-stops-whole-env-display
kind: decision
scope: design
parent: 002-global-secret-hooks-build
decided_by: session
title: "セッションのフックは、環境変数の全体を表示する形を、絞り込みを付けていても止める"
date: 2026-12-24
based_on: ["secret-hooks-applied-without-false-stop"]
reversibility: easy
sources: ["config/claude/.claude/hooks/secret-guard.py", "value/002-global-secret-hooks/requirements.md", "value/002-global-secret-hooks/deviations.md", "https://github.com/tapoh22334/dotfiles/pull/231"]
---

決めたこと:

- 引数のない `env`・`printenv`・`export`・`set` と、名前の指定のない `declare`・`typeset`、`/proc` の environ の表示を止める。`env | grep <語>` のように、出力を絞り込む形も止める。名前を指定する `printenv <名前>` は通す。
- 秘密を入れる慣習の名前のファイルは、glob で書いた形と、二重引用符の中のコマンド置換の中でも判定する。
- フック自体が失敗したとき(例外・時間切れ)は、コマンドを止めない。
- 受入の結果には、止めたコマンドの件数と分類ごとの数だけを残す。止めたコマンドの骨組みの一覧は、セッションの記録から作った内容のため、公開のリポジトリに置かない。

なぜ: 絞り込みの語は、値を持つ変数にも一致する(`env | grep TOKEN` など)。フックは、絞り込みの結果に値が含まれるかを、実行の前に判定できない。
7 日間のコマンド 77,248 件のうち、この形は約 20 件であった。どれも `printenv <名前>` か、名前だけを読むコマンドで置き換えられる(`secret-hooks-applied-without-false-stop`)。
フックの失敗で止めないのは、フックの誤りで全セッションの Bash が止まることを避けるためである。

捨てた案:

- 絞り込みを付けた形を通す。値を持つ変数に一致する語で絞り込むと、値が出力に残る。
- フックの失敗で止める。作業用のサーバーでは数十本のセッションが並行して作業しており、影響が大きい。

決めた者: セッション。この形を使うセッションでは、そのコマンドが止まる。止めたときの文面が、置き換える書き方を示す。
