# 全リポジトリにコミットの前の検査を適用する方式の、先行の事例の判定

確かめた日は 2026-12-24 である。対象は、1 台のサーバーにある全リポジトリに、秘密の値の検査を設定なしで適用する方式である。
検査の道具と方式の一次の調査は、別のリポジトリ(非公開)の調査の記録にある。この文書には、その結論のうち、
この作業の判断に使うものと、この作業で確かめたことだけを書く。

## 判定

| 対象 | 既にあるもの | 判定 | 理由 |
|---|---|---|---|
| 秘密の値の検出 | gitleaks 8.30.1(MIT) | 採用 | 単一のバイナリで、このリポジトリが既に使っている。新しい機能は追加されない状態だが、セキュリティの修正は続く |
| 検出の設定 | このリポジトリの `.gitleaks.toml` | 改造 | 公開のリポジトリ向けの規則(内部のアドレス・メールアドレス)を含む。全体の検査には、標準の規則と、秘密を入れる慣習のファイル名の規則だけを使う |
| 全リポジトリへの適用 | git の `core.hooksPath`(全体の設定) | 採用 | 1 回の設定で、既存のリポジトリと新しい clone の両方に適用される |
| 同上 | `init.templateDir` | 不採用 | 新しい clone にしか適用されない。既存の作業ツリー(このサーバーに約 95 個)には適用されない |
| 同上 | pre-commit の枠組み(リポジトリごとの設定と install) | 不採用 | clone ごとに install が要り、忘れると適用されない。`core.hooksPath` があると install を拒否する |
| 同上 | git の設定によるフック(`hook.<名前>.command`) | 不採用 | このサーバーの git 2.53.0 では実行されなかった(下の「確かめたこと」) |
| リポジトリ自身のフックの実行 | なし | 自作 | 全体の `core.hooksPath` を設定すると、git はリポジトリの `.git/hooks` を使わなくなる。全体のフックから呼び出す処理を書く |
| セッションが検査を省くことの防止 | Claude Code の PreToolUse のフック | 採用 | このリポジトリの `ja-review-gate.py` が同じ仕組みで動いている。`permissions.deny` は、公式の文書が安全の境界ではないと書いている |
| 秘密を含みうるファイルの表示の防止 | 同上 | 採用 | 同じフックの仕組みで、コマンドを実行の前に調べられる |

## 確かめたこと

一時的なリポジトリで、次の 2 点を実行して確かめた(git 2.53.0)。

1. `hook.<名前>.command` と `hook.<名前>.event` を設定してコミットしても、フックは実行されなかった。
   `git hook run` はあるが、設定によるフックの定義は、この版では使えない。
2. リポジトリの設定に `core.hooksPath` があると、全体の設定の `core.hooksPath` のフックは実行されない。
   リポジトリの設定が優先される。全体のフックだけでは、独自の `core.hooksPath` を持つリポジトリに検査が適用されない。

2 から、独自の `core.hooksPath` を持つリポジトリには、別の扱いが要る。このリポジトリは `.githooks` を登録しているため、
`.githooks` のフックから全体のフックを呼び出す。ほかのリポジトリは、`core.hooksPath` を上書きしている作業ツリーを一覧にするコマンドで見つける。

## 回避できない層ではないこと

git の公式の文書は、pre-commit のフックが `--no-verify` で省けると書いている。`git -c core.hooksPath=/dev/null` でも
全部のフックを無効にできる。ローカルのフックは、誤ってコミットすることを防ぐ層である。回避できない層は CI の検査である。
この層は別の作業が担当する。Claude Code のセッションについては、PreToolUse のフックで `--no-verify` と設定の上書きを止める。
このフックも、コマンドの文字列を調べるだけで、安全の境界ではない。

## 根拠

- https://git-scm.com/docs/githooks
- https://git-scm.com/docs/git-config (`core.hooksPath`)
- https://github.com/gitleaks/gitleaks/blob/master/README.md
- https://github.com/pre-commit/pre-commit/blob/main/pre_commit/commands/install_uninstall.py
- https://code.claude.com/docs/en/hooks
- https://code.claude.com/docs/en/permissions
