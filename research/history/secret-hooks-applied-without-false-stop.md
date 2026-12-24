---
id: secret-hooks-applied-without-false-stop
kind: proposition
form: result
evidence: experiment
parent: does-secret-hooks-apply-stop-normal-work
title: "作業用のサーバーへの適用で、検出のある作業ツリーは 0、セッションのフックが誤って止めたコマンドは 0 件であった"
status: confirmed
date: 2026-12-24
sources: ["https://github.com/tapoh22334/dotfiles/pull/231", "value/002-global-secret-hooks/acceptance/results/", "value/002-global-secret-hooks/deviations.md"]
---

観測したこと:

- 全体のフックを登録する前に、111 の作業ツリーで、ステージした差分・まだ push していないコミット・作業ツリーの先頭のコミットを、全体のフックと同じ設定で検査した。検出は 0 件であった。まだ push していないコミットの検査に 120 秒を超えた作業ツリーが 2 つあった。
- 登録の直後に、リポジトリの設定に `core.hooksPath` を持たない 86 の作業ツリーで、先頭のコミットの検査と pre-commit のフックを実行した。0 でない終了コードで終えたものは 0 件であった。
- 直近 7 日間のセッションが実行した Bash のコマンド 77,248 件(同じ文字列は 1 件に数えた)を、セッションのフックに通した。止めたのは 36 件であった。どれも止めるべき形であった。フックが例外で終わった件は 0 件であった。
- 検査の時間の中央値は、1 KB の差分のコミットで約 0.5 秒、1 MB で約 4 秒、10 MB で約 38 秒、1 コミットの push で約 1 秒であった。負荷の高いときの 1 回目の測定では、1 MB で約 18 秒であった。
- リポジトリの設定に `core.hooksPath` を持ち、全体のフックを呼んでいない作業ツリーが 12 残った(`.githooks` を使う 3 つのリポジトリ)。

親の問いについて言えること: 適用した時点では、全体のフックとセッションのフックは、秘密の値を含まない作業を止めていない。
言えないこと: 測ったのは 7 日間のコマンドである。その期間に現れなかった形のコマンドを止めないかは、確かめていない。ほかのマシンでは測っていない。
