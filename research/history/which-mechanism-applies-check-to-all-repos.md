---
id: which-mechanism-applies-check-to-all-repos
kind: question
parent: 002-global-secret-hooks-build
activity: research
themes: [check-mechanism-survey]
title: "1 台のマシンの全リポジトリに、コミットの前の検査をどの仕組みで適用するか"
status: answered
date: 2026-12-24
sources: ["docs/research/2026-12-24-global-secret-hooks/prior-art.md", "https://github.com/tapoh22334/dotfiles/issues/221#issuecomment-8023373683"]
---

親への寄与: 仕組みによって、既存の作業ツリーに適用されるか、リポジトリごとの作業が要るか、リポジトリ自身のフックが実行されるかが変わる。全体のフックの構成は、この答えで決まる。
答えは、ほかのマシンに適用するときにも使える。

達成の条件(事後に補った。試作を、問いを書く前に実行したためである): 候補の仕組みごとに、既存の作業ツリーと新しい clone の両方に、リポジトリごとの作業なしで適用されるかを、文書か実行で確かめる。
候補は、git の全体の `core.hooksPath`、`init.templateDir`、pre-commit の枠組み、git の設定によるフックの 4 つである。
