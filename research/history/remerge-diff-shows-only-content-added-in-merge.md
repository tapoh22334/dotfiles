---
id: remerge-diff-shows-only-content-added-in-merge
kind: proposition
form: result
evidence: experiment
parent: which-merge-diff-can-gitleaks-check
title: "gitleaks に --remerge-diff の差分を渡すと、マージで追加した値だけを検出し、取り込んだだけの値を検出しない"
status: confirmed
date: 2026-12-25
sources: ["https://github.com/tapoh22334/dotfiles/issues/235#issuecomment-8051701051", "scripts/tests/test_global_hooks.sh"]
---

観測したこと: 一時のリポジトリで、マージの差分の指定だけを変えて gitleaks 8.30.1 を実行した。git は 2.53.0 である。

- 指定なしと `--cc` では、マージコミットに追加した値を検出しない。`--cc` の形の差分を、gitleaks が解釈できないためである。
- `-m` と `--diff-merges=first-parent` では、追加した値を検出する。push 先に既にある値を取り込んだだけのマージでも検出する。
- `--remerge-diff` では、追加した値を検出し、取り込んだだけの値を検出しない。競合の解消で push 先の側を残した行も検出しない。
- git に知らない指定を渡すと、git は失敗するが、gitleaks は検出なしの終了コード 0 で終える。

作業用のサーバーの、マージを含む 38 のリポジトリで、過去のマージに `--remerge-diff` を使った。検出、git の失敗、親が 3 つ以上のマージは、どれも 0 件であった。

言えないこと: `--remerge-diff` は、親が 3 つ以上のマージを扱わない。git 2.35 より前の git にはない。
