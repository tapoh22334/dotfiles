---
id: prepush-scan-excludes-only-push-remote
kind: decision
scope: design
parent: 002-global-secret-hooks-build
decided_by: session
title: "push の検査の範囲からは、push 先のリモートにあるコミットだけを除く"
date: 2026-12-24
based_on: ["secret-hooks-applied-without-false-stop"]
reversibility: easy
sources: ["global-githooks/secret-guard-hook", "value/002-global-secret-hooks/deviations.md", "value/002-global-secret-hooks/requirements.md", "https://github.com/tapoh22334/dotfiles/pull/231"]
---

決めたこと:

- 全体の pre-push は、push する範囲から、push 先のリモートの枝から到達できるコミットを除いて検査する。ほかのリモートにあるコミットは除かない。
- URL を直接指定した push と、`pushurl` を設定したリモートへの push では、push 先にあるコミットを手元の記録から判定できないため、除かずに検査する。
- 呼び出すファイル(リポジトリの設定が自身の `.git/hooks` を指すリポジトリに置くファイル)は、環境変数で検査を省かない。再帰は、全体のフックが、印のあるファイルをリポジトリ自身のフックとして実行しないことで防ぐ。

なぜ: 最初の実装は、既にある枝では「リモートの側の ID から手元の ID まで」、新しい枝では「どのリモートにもないコミット」を範囲にしていた。コードレビューが、次の 2 つを再現した。
既定の枝を取り込んだ枝の push が、push 先に既にあるコミットの検出で止まる。非公開のリモートにあるコミットを、別のリモートに初めて push すると、検査されない。
後者は、非公開の履歴を公開のリモートに push する場合に当たり、この検査が防ぐべき場合である。

捨てた案:

- どのリモートにあるコミットも除く範囲。別のリモートへの最初の push が検査されない。
- 呼び出すファイルが、全体のフックから呼ばれたことを環境変数で判定する方式。環境変数を設定すると、検査なしでコミットできる。

決めた者: セッション。コードレビューの指摘を採用した。このリポジトリのこれまでの pre-push は、範囲の作り方を変えていない。依頼の範囲の外としたためである。
適用のあと、作業用のサーバーで検出のある作業ツリーは 0 であった(`secret-hooks-applied-without-false-stop`)。
