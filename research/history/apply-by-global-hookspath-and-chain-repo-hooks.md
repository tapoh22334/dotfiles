---
id: apply-by-global-hookspath-and-chain-repo-hooks
kind: decision
scope: design
parent: 002-global-secret-hooks-build
decided_by: session
title: "全リポジトリには全体の core.hooksPath の仕組みで適用し、リポジトリ自身のフックは全体のフックから実行する"
date: 2026-12-24
based_on: ["global-hookspath-covers-existing-and-new-clones", "config-hooks-not-run-on-git-2-53", "repo-hookspath-overrides-global-hookspath"]
closes: ["which-mechanism-applies-check-to-all-repos"]
reversibility: easy
sources: ["value/002-global-secret-hooks/orient.md", "docs/research/2026-12-24-global-secret-hooks/prior-art.md", "https://github.com/tapoh22334/dotfiles/issues/221#issuecomment-8023373683", "docs/workflows/2026-12-24-global-secret-hooks.json"]
---

決めたこと:

- git の全体の設定の `core.hooksPath` に、このリポジトリの全体のフックのディレクトリを登録する。登録先は、マシンごとの設定のファイルにする。このリポジトリが管理する設定のファイルに書くと、取り込んだ全マシンで有効になり、範囲を超えるためである。
- 全体のフックは、検査のあとに、リポジトリの `.git/hooks` にある同じ名前のフックを実行する。検査の対象でないフック名は、そのまま渡す。
- 独自の `core.hooksPath` を持つリポジトリは、3 通りに分ける。このリポジトリは、自身のフックから全体のフックを呼ぶ。値が自身の `.git/hooks` を指すリポジトリには、その場所に全体のフックを呼ぶファイルを置く。それ以外は変えず、一覧に出力する。

なぜ: 4 つの候補のうち、リポジトリごとの作業なしで既存の作業ツリーに適用されるのは、全体の `core.hooksPath` だけである(`global-hookspath-covers-existing-and-new-clones`)。
リポジトリの設定が全体の設定より優先されるため(`repo-hookspath-overrides-global-hookspath`)、独自の値を持つリポジトリの扱いを追加した。

捨てた案:

- `init.templateDir`。新しい clone にしか適用されない。
- pre-commit の枠組み。clone ごとに install が要り、忘れると適用されない。
- git の設定によるフック。このサーバーの git では実行されなかった(`config-hooks-not-run-on-git-2-53`)。
- 独自の `core.hooksPath` の設定を削除する方式。値を書く者が分からず、書き直されると検査から外れる。

決めた者: セッション。依頼を渡した指揮者のセッションの暫定の判断(全体の `core.hooksPath` か、同じ効果の方法)と同じ方式で、変えていない。
ほかのマシンに適用するときの先例になり、捨てた案が再び候補になりうるため、記録する。登録は設定の 1 行を消せば戻る。
