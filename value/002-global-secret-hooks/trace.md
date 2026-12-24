# トレーサビリティ報告 — 002-global-secret-hooks

> この文書は `generate-trace.py` の生成物。**手で編集しない。**
> 直したくなったら元の ID かスクリプトを直す。

- 要求 75 件 / ユーザフロー 24 件 / シナリオ 60 件
- 実行結果: 20261224-205556
- 穴: **0 件**
- 判定待ち: **10 件**

## 追跡表

| 要求 | 型 | 由来 | UF | シナリオ | 実装 | 結果 |
|---|---|---|---|---|---|---|
| REQ-002-001 | State-driven | VH-001 / E-001 / E-002 | UF-002-001,UF-002-002,UF-002-014 | 7 | scripts/setup-global-hooks.sh の regist… | 判定待ち |
| REQ-002-002 | Event-driven | VH-001 / E-001 | UF-002-001,UF-002-007 | 3 | global-githooks/secret-guard-hook の pr… | 通過 |
| REQ-002-003 | Event-driven | VH-003 / E-001 | UF-002-001,UF-002-002 | 2 | global-githooks/secret-guard-hook の pr… | 通過 |
| REQ-002-004 | Ubiquitous | VH-002 / E-001 / E-002 | UF-002-001,UF-002-003 | 2 | global-githooks/secret-guard-hook の 2 … | 通過 |
| REQ-002-005 | Event-driven | VH-001 / E-002 | UF-002-002,UF-002-003 | 3 | global-githooks/secret-guard-hook の pr… | 通過 |
| REQ-002-006 | Event-driven | VH-003 / E-002 | UF-002-023 | 1 | global-githooks/secret-guard-hook の pr… | 通過 |
| REQ-002-007 | Event-driven | VH-001 / VH-003 / E-003 | UF-002-004,UF-002-023 | 3 | global-githooks/secret-guard-hook の re… | 判定待ち |
| REQ-002-008 | Event-driven | VH-003 / E-003 | UF-002-004,UF-002-023 | 2 | global-githooks/secret-guard-hook の pr… | 通過 |
| REQ-002-009 | Event-driven | VH-003 / E-003 | UF-002-002,UF-002-004,UF-002-016 | 5 | global-githooks/secret-guard-hook の ca… | 通過 |
| REQ-002-010 | Ubiquitous | VH-003 / E-003 | UF-002-004,UF-002-024 | 1 | global-githooks/ の symlink(pre-commit・… | 通過 |
| REQ-002-011 | Event-driven | VH-001 / VH-003 / E-004 | UF-002-001,UF-002-007,UF-002-021 | 3 | global-githooks/secret-guard-hook の、設定… | 通過 |
| REQ-002-012 | Ubiquitous | VH-001 / VH-003 / E-004 | UF-002-001,UF-002-024 | 2 | global-githooks/gitleaks.toml([extend]… | 通過 |
| REQ-002-013 | Ubiquitous | VH-003 / E-004 | UF-002-007 | 1 | gitleaks 自身の機能である。global-githooks/secr… | 通過 |
| REQ-002-014 | Event-driven | VH-003 / E-005 | UF-002-014,UF-002-017 | 2 | global-githooks/secret-guard-hook の fi… | 通過 |
| REQ-002-015 | Event-driven | VH-001 / E-006 | UF-002-005 | 1 | .githooks/pre-commit の、全体のフックを呼ぶ箇所(git… | 通過 |
| REQ-002-016 | Event-driven | VH-001 / E-006 | UF-002-006 | 2 | scripts/setup-global-hooks.sh の instal… | 判定待ち |
| REQ-002-017 | Event-driven | VH-001 / E-006 | UF-002-006 | 1 | scripts/setup-global-hooks.sh の shim_b… | 通過 |
| REQ-002-018 | Event-driven | VH-001 / E-006 / E-011 | UF-002-018 | 3 | scripts/setup-global-hooks.sh の status… | 判定待ち |
| REQ-002-019 | Ubiquitous | VH-001 / E-006 | UF-002-018 | 1 | scripts/setup-global-hooks.sh の status… | 通過 |
| REQ-002-020 | Ubiquitous | VH-003 / E-006 | UF-002-006,UF-002-018 | 2 | scripts/setup-global-hooks.sh(リポジトリに書く… | 通過 |
| REQ-002-021 | Ubiquitous | VH-002 / E-007 / E-008 | UF-002-008,UF-002-010 | 2 | config/claude/.claude/hooks/secret-gua… | 通過 |
| REQ-002-022 | Event-driven | VH-002 / E-007 | UF-002-008 | 2 | config/claude/.claude/hooks/secret-gua… | 判定待ち |
| REQ-002-023 | Event-driven | VH-002 / E-007 | UF-002-008 | 1 | config/claude/.claude/hooks/secret-gua… | 通過 |
| REQ-002-024 | Event-driven | VH-002 / E-007 | UF-002-008 | 1 | config/claude/.claude/hooks/secret-gua… | 通過 |
| REQ-002-025 | Event-driven | VH-002 / E-007 | UF-002-008 | 1 | config/claude/.claude/hooks/secret-gua… | 通過 |
| REQ-002-026 | Ubiquitous | VH-003 / E-007 | UF-002-009,UF-002-011 | 3 | config/claude/.claude/hooks/secret-gua… | 通過 |
| REQ-002-027 | Ubiquitous | VH-002 / VH-003 / E-007 / E-008 | UF-002-009,UF-002-011,UF-002-016 | 4 | config/claude/.claude/hooks/secret-gua… | 判定待ち |
| REQ-002-028 | Event-driven | VH-002 / E-008 | UF-002-010 | 2 | config/claude/.claude/hooks/secret-gua… | 判定待ち |
| REQ-002-029 | Event-driven | VH-002 / E-008 | UF-002-012 | 1 | config/claude/.claude/hooks/secret-gua… | 通過 |
| REQ-002-030 | Event-driven | VH-002 / E-008 | UF-002-012 | 1 | config/claude/.claude/hooks/secret-gua… | 通過 |
| REQ-002-031 | Ubiquitous | VH-003 / E-008 | UF-002-010,UF-002-011 | 3 | config/claude/.claude/hooks/secret-gua… | 通過 |
| REQ-002-032 | Ubiquitous | VH-002 / E-008 / E-004 | UF-002-010,UF-002-024 | 1 | config/claude/.claude/hooks/secret-gua… | 通過 |
| REQ-002-033 | Event-driven | VH-002 / VH-003 / E-009 | UF-002-010,UF-002-013 | 3 | config/claude/.claude/hooks/secret-gua… | 判定待ち |
| REQ-002-034 | Event-driven | VH-002 / E-009 | UF-002-012 | 1 | config/claude/.claude/hooks/secret-gua… | 通過 |
| REQ-002-035 | Ubiquitous | VH-002 / E-009 | UF-002-010,UF-002-012,UF-002-013 | 3 | config/claude/.claude/hooks/secret-gua… | 通過 |
| REQ-002-036 | Ubiquitous | VH-002 / VH-003 / E-010 | UF-002-010,UF-002-012 | 2 | config/claude/.claude/hooks/secret-gua… | 通過 |
| REQ-002-037 | Ubiquitous | VH-002 / VH-003 / E-010 | UF-002-008 | 1 | config/claude/.claude/hooks/secret-gua… | 通過 |
| REQ-002-038 | Event-driven | VH-003 / E-010 | UF-002-001,UF-002-003,UF-002-007 | 2 | global-githooks/secret-guard-hook の st… | 通過 |
| REQ-002-039 | Event-driven | VH-001 / E-011 | UF-002-014 | 2 | scripts/setup-global-hooks.sh の regist… | 判定待ち |
| REQ-002-040 | Event-driven | VH-003 / E-011 | UF-002-014 | 1 | scripts/setup-global-hooks.sh の regist… | 通過 |
| REQ-002-041 | Ubiquitous | VH-003 / E-011 | UF-002-014 | 1 | global-githooks/ は、リポジトリの直下にある(config/… | 通過 |
| REQ-002-042 | Event-driven | VH-003 / E-011 | UF-002-015,UF-002-019 | 4 | scripts/setup-global-hooks.sh の unregi… | 通過 |
| REQ-002-043 | Event-driven | VH-001 / E-011 | UF-002-014,UF-002-016 | 2 | setup.sh の「>>> global-secret-hooks」の区画… | 通過 |
| REQ-002-044 | Ubiquitous | VH-003 / E-012 | UF-002-014,UF-002-016,UF-002-019,UF-002-021 | 1 | README.md の「全体のフックとセッションのフック」の節(別の担当が書… | 通過 |
| REQ-002-045 | Ubiquitous | VH-001 / VH-002 / VH-003 / E-012 | UF-002-024 | 2 | config/claude/.claude/hooks/tests/test… | 通過 |
| REQ-002-046 | Unwanted | VH-001 / E-005 | UF-002-016 | 1 | global-githooks/secret-guard-hook の「if… | 通過 |
| REQ-002-047 | Unwanted | VH-003 / E-005 | UF-002-017 | 2 | global-githooks/secret-guard-hook の fi… | 判定待ち |
| REQ-002-048 | Unwanted | VH-001 / E-001 / E-002 / E-004 | UF-002-021 | 1 | global-githooks/secret-guard-hook の、gi… | 通過 |
| REQ-002-049 | Unwanted | VH-001 / E-003 | UF-002-003,UF-002-004 | 2 | global-githooks/secret-guard-hook の pr… | 通過 |
| REQ-002-050 | Unwanted | VH-003 / E-003 | UF-002-004 | 1 | global-githooks/secret-guard-hook(pre-… | 通過 |
| REQ-002-051 | Unwanted | VH-003 / E-003 | UF-002-004 | 1 | global-githooks/secret-guard-hook の re… | 通過 |
| REQ-002-052 | Unwanted | VH-003 / E-003 / E-006 | UF-002-005 | 1 | global-githooks/secret-guard-hook の re… | 通過 |
| REQ-002-053 | Unwanted | VH-003 / E-002 / E-003 | UF-002-023 | 1 | global-githooks/secret-guard-hook の pr… | 通過 |
| REQ-002-054 | Unwanted | VH-003 / E-002 / E-003 | UF-002-022 | 1 | global-githooks/secret-guard-hook の pr… | 通過 |
| REQ-002-055 | Unwanted | VH-003 / E-006 | UF-002-005,UF-002-019 | 1 | .githooks/pre-commit と .githooks/pre-p… | 通過 |
| REQ-002-056 | Unwanted | VH-001 / E-006 | UF-002-005 | 1 | .githooks/pre-commit と .githooks/pre-p… | 通過 |
| REQ-002-057 | Unwanted | VH-003 / E-006 | UF-002-006 | 1 | global-githooks/secret-guard-hook の re… | 通過 |
| REQ-002-058 | Unwanted | VH-003 / E-006 | UF-002-019 | 1 | scripts/setup-global-hooks.sh の shim_b… | 通過 |
| REQ-002-059 | Unwanted | VH-003 / E-006 | UF-002-006 | 1 | scripts/setup-global-hooks.sh の instal… | 通過 |
| REQ-002-060 | Unwanted | VH-003 / E-006 | UF-002-006 | 1 | scripts/setup-global-hooks.sh の instal… | 通過 |
| REQ-002-061 | Unwanted | VH-003 / E-007 / E-008 | UF-002-020 | 1 | config/claude/.claude/hooks/secret-gua… | 通過 |
| REQ-002-062 | Unwanted | VH-003 / E-007 / E-008 | UF-002-020 | 1 | config/claude/.claude/hooks/secret-gua… | 通過 |
| REQ-002-063 | Unwanted | VH-002 / E-008 | UF-002-010 | 1 | config/claude/.claude/hooks/secret-gua… | 通過 |
| REQ-002-064 | Unwanted | VH-003 / E-008 | UF-002-011 | 2 | config/claude/.claude/hooks/secret-gua… | 通過 |
| REQ-002-065 | Unwanted | VH-002 / E-007 | UF-002-008 | 1 | config/claude/.claude/hooks/secret-gua… | 通過 |
| REQ-002-066 | Unwanted | VH-003 / E-009 | UF-002-013 | 1 | config/claude/.claude/hooks/secret-gua… | 通過 |
| REQ-002-067 | Unwanted | VH-003 / E-011 / E-005 | UF-002-016 | 1 | scripts/setup-global-hooks.sh の regist… | 通過 |
| REQ-002-068 | Unwanted | VH-003 / E-011 | UF-002-015 | 1 | scripts/setup-global-hooks.sh の regist… | 通過 |
| REQ-002-069 | Unwanted | VH-001 / E-011 | UF-002-015 | 1 | scripts/setup-global-hooks.sh の regist… | 通過 |
| REQ-002-070 | Unwanted | VH-003 / E-011 | UF-002-015 | 1 | scripts/setup-global-hooks.sh の末尾の cas… | 通過 |
| REQ-002-071 | Unwanted | VH-003 / E-011 | UF-002-016 | 1 | setup.sh の「>>> global-secret-hooks」の区画… | 通過 |
| REQ-002-072 | Unwanted | VH-001 / E-004 / UF-002-007 | UF-002-007 | 1 | global-githooks/secret-guard-hook の、設定… | 通過 |
| REQ-002-073 | Ubiquitous | VH-001 / E-010 / E-012 / UF-002-001 / UF-002-003 / UF-002-007 | UF-002-001,UF-002-003,UF-002-007,UF-002-008,UF-002-014 | 4 | global-githooks/secret-guard-hook の st… | 通過 |
| REQ-002-074 | Unwanted | VH-001 / E-006 / E-011 / UF-002-018 | UF-002-018 | 1 | scripts/setup-global-hooks.sh の status… | 通過 |
| REQ-002-075 | Unwanted | VH-003 / E-007 / QS-002-008 | UF-002-020 | 1 | config/claude/.claude/settings.json の登… | 通過 |

## 穴

なし。判定待ちを除く全要求が UF・シナリオ・実装・実行結果まで繋がっている。

## 判定待ち

人の判定か、前提がそろうのを待っている要求である。失敗ではないが、通過でもない。

- REQ-002-001
- REQ-002-007
- REQ-002-016
- REQ-002-018
- REQ-002-022
- REQ-002-027
- REQ-002-028
- REQ-002-033
- REQ-002-039
- REQ-002-047

誰がいつ判定するかを、この文書の末尾に追記すること。

## 中核フローの要求

中核 32 件中 **27 件が通過**。

未通過: REQ-002-001, REQ-002-007, REQ-002-022, REQ-002-028, REQ-002-033
