---
id: gitleaks-exits-zero-without-scanning
kind: proposition
form: result
evidence: experiment
parent: how-to-know-secret-scan-ran
title: "gitleaks 8.30.1 は、git が失敗するか標準エラーに出力すると、検査をやめ、検出なしの終了コード 0 で終える"
status: confirmed
date: 2026-12-25
sources: ["https://github.com/tapoh22334/dotfiles/issues/242#issuecomment-8052942747", "https://github.com/gitleaks/gitleaks/blob/v8.30.1/sources/git.go", "scripts/tests/test_global_hooks.sh"]
---

観測したこと: 試験用の値を含む push を、ローカルの bare リポジトリに対して実行した。git は 2.53.0 である。

- 次の条件で push が成功した。条件は、`GIT_TRACE=1`、textconv のコマンドがない、`diff.algorithm` の値が無効、`diff.orderFile` のファイルがない、の 4 つである。gitleaks は、git の標準エラーの行を読むと、差分の読み取りをやめる。`GIT_TRACE=1` では、止まることもあった。git の終了コードは、デバッグの記録にしか書かない。
- 次の設定では、git は成功するが、値を検出しなかった。設定は、`color.ui=always`、内容を変える textconv、`log.showRoot=false` での最初のコミット、小さい `core.bigFileThreshold` である。
- gitleaks が実行する git を中継し、設定を固定し、標準エラーを渡さないと、どの条件でも値を検出するか、git の失敗として判定できた。

言えないこと: 検出を失わせる設定を、すべて調べたわけではない。ほかの版の gitleaks では確かめていない。
