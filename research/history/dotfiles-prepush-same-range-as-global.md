---
id: dotfiles-prepush-same-range-as-global
kind: decision
scope: design
parent: 002-global-secret-hooks-build
decided_by: session
title: "このリポジトリの pre-push も、push 先のリモートにあるコミットだけを検査から除く"
date: 2026-12-25
based_on: ["prepush-scan-excludes-only-push-remote"]
reversibility: easy
sources: [".githooks/pre-push", "scripts/tests/test_pre_push_range.sh", "https://github.com/tapoh22334/dotfiles/issues/238"]
---

決めたこと:

- `.githooks/pre-push` の検査の範囲を、全体のフックと同じにする。push 先のリモートの枝から到達できるコミットだけを除き、判定できない push では除かない。
- マージコミットは、手で加えた内容だけを gitleaks に渡す(`--diff-merges=remerge`)。

なぜ: これまでの範囲では、既にある枝への push で、取り込んだ master の公開済みのコミットまで検査した。差分が上限を超え、push が 3 回止まった。
マージコミットの差分は gitleaks に渡っていなかった。競合の解消で書いた試験用の秘密の値が、push の前の gitleaks で検出されないことを再現した。

残る限界:

- push 先にあるかどうかは、手元の追跡の枝で判定する。追跡の枝が古いと、push 先から消したコミットを再び公開しても検査しない。
- 親が 3 つ以上のマージコミットの内容は、手元の gitleaks に渡らない。AI のレビューと CI の gitleaks が検査する。

捨てた案:

- `git ls-remote` で push 先の実際の枝を調べる方法。master が進んで手元にない間は、取り込んだ公開済みのコミットを除けない。

- どのリモートにあるコミットも除く範囲(Issue の案)。ほかのリモートにだけあるコミットを公開のリモートに push するときに、検査しない。
- マージコミットを、1 つ目の親との差分で検査する方法(CI の gitleaks の方法)。取り込んだ公開済みの内容も検査の対象になる。

決めた者: セッション。Issue の案から範囲を狭めたことは、完了の報告に書く。
