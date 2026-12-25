---
id: which-merge-diff-can-gitleaks-check
kind: question
parent: 002-global-secret-hooks-build
themes: [secret-check-hooks]
title: "マージコミットで追加した内容だけを gitleaks に検査させられる、差分の出力方法はどれか"
status: answered
date: 2026-12-25
sources: ["https://github.com/tapoh22334/dotfiles/issues/235"]
---

push の前の検査は、マージコミットで追加した内容を検査していなかった。`git log` は、指定がなければマージコミットの差分を出力しないためである。
達成の条件: マージで追加した値を検出し、取り込んだだけの値を検出しない差分の出力方法を、一時のリポジトリで確かめる。
