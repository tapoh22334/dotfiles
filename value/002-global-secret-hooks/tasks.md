# どのリポジトリでも、秘密の値を含むコミットを止める全体のフック — 作業の記録

feature-id: 002-global-secret-hooks

この文書は、構築の段(vf-construct、エンジンは native)の作業の記録(契約の O3)である。実施した作業と、要求の ID の対応を書く。
この記録は、実装が終わったあとに、作業ツリーの差分と 2 つの回帰テストの出力から書いた。記録を書いた担当は、実装をしていない。
そのため、作業の順(試験を先に書いたか)は、この記録からは確かめられない。確かめたのは、完成したファイルと、試験の結果である。
要求の番号は、`REQ-002-` のあとの 3 桁で書く。要求ごとの実装の箇所と検証の件は、impl-map.json にある。

## 実施した作業

| 番号 | 作業 | 作った・変えたファイル | 要求 | 状態 |
|---|---|---|---|---|
| T-01 | 全体のフックの本体を書く。呼ばれた名前で動作を分ける | `global-githooks/secret-guard-hook`(新しい) | 002〜009・011・038・046〜054・072・073 | 済み |
| T-02 | フック名ごとの symlink を 20 置く。reference-transaction は置かない | `global-githooks/` の 20 の symlink(新しい) | 001・010 | 済み |
| T-03 | 全体の検査の設定を書く | `global-githooks/gitleaks.toml`(新しい) | 012・013・041 | 済み |
| T-04 | gitleaks の探し方を、全体のフックと導入のスクリプトに書く | `global-githooks/secret-guard-hook`、`scripts/setup-global-hooks.sh` | 014・047 | 済み |
| T-05 | 導入のスクリプトの、登録と登録の削除を書く | `scripts/setup-global-hooks.sh`(新しい)の register()・unregister() | 001・039〜042・067〜070 | 済み |
| T-06 | 導入のスクリプトの、一覧(`--status`)を書く | 同じファイルの status()・own_hooks_path()・calls_global() | 018・019・074 | 済み |
| T-07 | 導入のスクリプトの、呼び出すファイルの配置(`--install-shim`)を書く | 同じファイルの install_shim()・shim_body() | 016・017・020・057〜060 | 済み |
| T-08 | `setup.sh` から、導入のスクリプトを呼ぶ | `setup.sh`(10 行の追加) | 043・071 | 済み |
| T-09 | このリポジトリのフックから、全体のフックを呼ぶ | `.githooks/pre-commit`、`.githooks/pre-push` | 015・055・056 | 済み |
| T-10 | セッションのフックの、コマンドの文字列の解析を書く | `config/claude/.claude/hooks/secret-guard.py`(新しい)の tokenize()・segments()・strip_prefix() など | 021・062・065 | 済み |
| T-11 | セッションのフックの、検査を省く指定の判定を書く | 同じファイルの no_verify()・check_git()・check_git_config() | 022〜026 | 済み |
| T-12 | セッションのフックの、値を表示するコマンドの判定を書く | 同じファイルの check_words()・display_files()・grep_files()・check_git_display()・is_sensitive() | 028〜032・063・064 | 済み |
| T-13 | 止めたときの文面を書く | 同じファイルの bypass_message()・display_message() | 036・037・073 | 済み |
| T-14 | names の下位コマンドを書く | 同じファイルの cmd_names()・names_of()・json_keys() | 033〜035・066 | 済み |
| T-15 | フックの入口と、失敗したときの扱いを書く | 同じファイルの hook()・main() | 026・027・061 | 済み |
| T-16 | `settings.json` に、セッションのフックを登録する | `config/claude/.claude/settings.json`(1 項の追加) | 027・075 | 済み |
| T-17 | セッションのフックの回帰テストを書く | `config/claude/.claude/hooks/tests/test_secret_guard.sh`(新しい) | 021〜037・045・061〜066・073・075 | 済み。ok 339、FAIL 0 |
| T-18 | 全体のフックと導入のスクリプトの回帰テストを書く | `scripts/tests/test_global_hooks.sh`(新しい) | 001〜020・038〜060・067〜074 | 済み。本物の gitleaks で ok 115、FAIL 0、skip 0 |
| T-19 | 代わりのスクリプトを書く | `scripts/tests/fake-gitleaks.sh`(新しい) | 045 | 済み。代わりのスクリプトで ok 101、FAIL 0、skip 14 |
| T-20 | README の節を書く | `README.md` の「全体のフックとセッションのフック」の節 | 044・073 | 別の担当が書いた。この記録を書いた時点で、回帰テストの AC-17 の 4 件は ok である |
| T-21 | CI に、回帰テストの step を追加する | `.github/workflows/main.yml` の ja-review-gate の job(step を 2 つ追加) | 045 | 別の担当が書いた。回帰テストの AC-28 の 3 件は ok である。CI の結果は、ship の段で確かめる |
| T-22 | 測定の道具を書く | `value/002-global-secret-hooks/acceptance/measure.sh`・`measure_session.py` | (品質シナリオ QS-002-003・011・014〜017) | 別の担当が書いた。この記録では確かめていない |
| T-23 | 契約が求める記録を書く | `value/002-global-secret-hooks/` の design.md・tasks.md・impl-map.json・deviations.md | 全部(対応の記録) | 済み |
| T-24 | 契約の検査と、非スコープの点検を実行する | (ファイルを変えない) | 全部 | 済み。結果は deviations.md にある |

要求 075 件のうち、上の表のどの作業にも現れない番号はない。

## 試験の実行の記録

2026-12-24 に、作業用のサーバーで次の試験を実行した。ほかのセッションが動いている状態である。

| 実行 | 条件 | 結果 |
|---|---|---|
| `bash config/claude/.claude/hooks/tests/test_secret_guard.sh` | git も gitleaks も使わない | ok 339、FAIL 0、終了コード 0 |
| `bash scripts/tests/test_global_hooks.sh` | 本物の gitleaks 8.30.1 | ok 115、FAIL 0、skip 0、終了コード 0。実行に約 10 分かかった |
| `SECRET_HOOKS_TEST_FORCE_FAKE=1 bash scripts/tests/test_global_hooks.sh` | 代わりのスクリプト(CI と同じ条件) | ok 101、FAIL 0、skip 14、終了コード 0 |

代わりのスクリプトのときに実行しない 14 件は、AC-1 の 1 件、AC-3 の 3 件、AC-14 の 5 件、AC-25 の 1 件、AC-26 の 3 件、AC-28 の 1 件である。どれも、本物の gitleaks が必要な件である。
本物と代わりのスクリプトの照合(GATE-standin-match)と、時間の測定は、受入の段が実行する。この記録では実行していない。

## 実施していない作業

| 作業 | 理由 |
|---|---|
| 適用の前の検査の道具(harness.md の「適用の段が使う手順と道具」の 3 つ目) | この記録を書いた時点で、作業ツリーに見つからなかった。deviations.md の 15 に書いた |
| 手元での ShellCheck の実行 | この記録を書いた担当は、実行していない。CI の既にある job が実行する |
| 実際の Claude Code でのセッションのフックの動作の確認 | harness.md が、適用の段(deploy の (1) と (6))で確かめると決めている |
| git commit と push | 工程の列を作ったセッションが実行する |
