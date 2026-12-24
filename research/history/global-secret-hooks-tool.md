---
id: global-secret-hooks-tool
kind: artifact
artifact: tool
parent: 002-global-secret-hooks-build
title: "全体のフックとセッションのフック(秘密の値を含むコミットを、コミットの前に止める)"
status: active
date: 2026-12-24
url: https://github.com/tapoh22334/dotfiles/blob/master/scripts/setup-global-hooks.sh
catalog: tool
scenes: [build, machine]
does: "マシンのどのリポジトリでも、秘密の値を含むコミットと push を実行の前に止め、セッションが検査を省くコマンドも止める"
use: "dotfiles のルートで ./scripts/setup-global-hooks.sh を実行する。適用の状態は ./scripts/setup-global-hooks.sh --status で確かめる"
sample: https://github.com/tapoh22334/dotfiles#全体のフックとセッションのフック
checked: 2026-12-24
note: "gitleaks が要る。リポジトリの設定に core.hooksPath を持つリポジトリには適用されない。ほかのマシンには、マシンごとに導入の手順を実行する"
sources:
  - "scripts/setup-global-hooks.sh"
  - "global-githooks/secret-guard-hook"
  - "config/claude/.claude/hooks/secret-guard.py"
  - "https://github.com/tapoh22334/dotfiles/pull/231"
---

全体のフックとセッションのフックを作業用のサーバーに適用し、試験用の値を含むコミットが止まることと、セッションの `--no-verify` が止まることを、2026-12-24 に確かめた(`secret-hooks-applied-without-false-stop`)。
