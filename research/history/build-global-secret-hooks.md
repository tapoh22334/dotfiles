---
id: build-global-secret-hooks
kind: decision
parent: 002-global-secret-hooks
decided_by: session
title: "全リポジトリに適用する全体のフックと、セッションが検査を省くことを止めるフックを作る"
date: 2026-12-24
based_on: ["owner-wants-secret-check-tooling", "global-hookspath-covers-existing-and-new-clones"]
opens: ["002-global-secret-hooks-build"]
reversibility: easy
sources: ["value/002-global-secret-hooks/orient.md", "https://github.com/tapoh22334/dotfiles/issues/221", "https://github.com/tapoh22334/dotfiles/issues/219", "docs/workflows/2026-12-24-global-secret-hooks.json"]
---

決めたこと: 作る。git の全体のフックで、作業用のサーバーの全リポジトリのコミットと push を検査する。Claude Code の PreToolUse のフックで、検査を省くコマンドと、秘密を含みうるファイルの値を表示するコマンドを止める。

なぜ: 検査が実行されるのは、約 95 の作業ツリーのうち 5 である。会話の記録にトークンの値が出力された出来事が 1 回あり、交換の判断が所有者に渡った(#219 の 1 つ目)。
既存のものは、どれもリポジトリごとの作業が要るか、既存の作業ツリーに適用されない(`global-hookspath-covers-existing-and-new-clones`)。

捨てた案(value/002-global-secret-hooks/orient.md の「作らない選択肢」):

- 何もしない。約 90 の作業ツリーで検査が実行されないままになる。
- 既存のもので代用する。リポジトリごとの導入、pre-commit の枠組み、`init.templateDir`、CI の検査だけ、`permissions.deny` を比べた。CI の検査は、別の作業が導入し、併用する。
- 問題の方を変える。秘密の値をファイルに置かない運用は、動いているサービスの設定を変える必要があり、依頼者が実行の前の確認を求めた変更(`owner-confirm-before-disruptive-change`)に当たりうる。決まりの文だけでは守られなかった先例がある(`ja-review-gate-hook`)。

決めた者: セッション。依頼者の仮決め(`owner-wants-secret-check-tooling`)に沿っている。所有者には聞いていない。
全体のフックは設定の 1 行で、セッションのフックは settings.json の 1 項で戻せる。作らないもの(全体の決まりの文、CI の検査のジョブ、ほかのマシンへの適用など)は value/002-global-secret-hooks/orient.md の非スコープにある。
