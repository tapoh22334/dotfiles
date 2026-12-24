---
id: session-map-skill
kind: artifact
artifact: tool
title: "session-map(セッションの中の作業を木で読むスキル)"
themes: [work-status-reading]
activity: implementation
status: active
date: 2026-12-23
url: https://github.com/tapoh22334/dotfiles/blob/master/config/claude/.claude/skills/session-map/SKILL.md
catalog: tool
does: "1 つの長いセッションで起動した作業と結果を、依頼ごとの木で読める"
use: "Claude のセッションに `/session-map` と入力する。リポジトリの全セッションの一覧は「プロジェクト全体で」と頼む"
sample: https://github.com/tapoh22334/dotfiles#session-map
checked: 2026-12-23
sources:
  - "config/claude/.claude/skills/session-map/SKILL.md"
  - "config/claude/.claude/skills/session-map/scripts/collect.py"
---

2026-12-23 に、木の材料を集める `collect.py` を実行し、このセッションの構成が出ることを確かめた。スキル全体を本人が呼び出した直近の日は 2026-11-25 である。
