---
id: which-merge-diff-can-gitleaks-check
kind: question
parent: 002-global-secret-hooks-build
activity: implementation
themes: [secret-check-hooks]
title: "マージコミットで足した内容だけを gitleaks に検査させられる、差分の出し方はどれか"
status: answered
date: 2026-12-25
sources: ["https://github.com/tapoh22334/dotfiles/issues/235"]
---

push の前の検査は、マージコミットで足した内容を検査していなかった。`git log` は、指定がなければマージコミットの差分を出力しないためである。
達成の条件: マージで足した値を検出し、取り込んだだけの値を検出しない差分の出し方を、一時のリポジトリで確かめる。
