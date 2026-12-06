## 最初のツール呼び出しの前に書くこと

full-auto で完走する。質問はせず、判断点は暫定裁定で決めて報告に載せる。

### 判断点と推奨(先に決めておく)
1. 置き場: research-history スキルがある tapoh22334/ways-of-working に置く(研究の進め方の型とその記録のため)。
   反証行: 他リポジトリから使う共通ツールになったら ops へ移す。
2. 道具: 自作より OSS を優先する。prior-art-survey で「採用・一部採用・自作」を比べ、自作は根拠が揃ったときだけ選ぶ。
3. データモデル: 正本は Issue。グラフは Issue から導出する(主張・根拠・反論・派生の辺)。二重管理はしない。
4. 表示: 既存の配信(research-reports の nuc11:8780)に静的ページで載せる。新しい常駐サービスは作らない。
5. 変換対象: 既存の 3 件の研究の記録。変換は元の記録を書き換えず、新しいモデル側に生成する。
6. セッションの種類: 調査の報告と推奨を所有者が見て判断する依頼のため「結果ごと」として終える。
止まって確認するのは、取り消せない操作(削除・force push・main への直接 merge)と外部への公開だけ。

## 工程と委譲先

| # | 工程 | 委譲先・経路 |
|---|---|---|
| 0 | チケット | `gh issue list --state open --search "議論 グラフ"` などで既存を探す。既存があれば着手コメント+親子付け。無ければ structuring-work → github-tickets(manifest + apply.sh)で Epic/Story を起票。素の gh issue create は使わない |
| 1 | 先行研究・OSS の調査 | prior-art-survey を起動。調べる範囲(議論グラフ: IBIS/Compendium、AIF/Argdown、Toulmin、ADR ツール、Issue→グラフの可視化 OSS など)は fable-orchestrate で sonnet に並列 fan-out、統合は opus、比較と推奨の判断は自分 |
| 2 | 推奨の確定 | 比較表から データモデルと道具を裁定(根拠・反証行・veto 可を記録)。調査の報告として md にまとめる |
| 3 | 画面の要否の確認 | 作る前に usecase-review で、表示の各要素について「見て変わる判断」の証拠を確かめる |
| 4 | 実装 | 新しい振る舞い・新しい画面・触るファイル 3 つ以上に当たるため vf-pipeline(orient → articulate → requirements → userflows → harness → construct → acceptance → trace)。ゲートは飛ばさない |
| 5 | 既存 3 件の変換 | vf の construct 内で変換スクリプトを TDD(superpowers:test-driven-development)で作り、3 件を新モデルへ載せる。件数・ノード数・辺数を実出力で確かめる |
| 6 | 検証 | 変換結果とページの表示を自分で確かめる(ファイルの実在、ブラウザのスクリーンショット)。独立の検証が 2 本以上あれば並列で回す |
| 7 | レビュー | PR 前にプロジェクトのレビューエージェント(code-practice-reviewer など)、画面はスクリーンショットで product-design-reviewer。CONFIRMED は直す。日本語の文書は ja-review |
| 8 | PR | ブランチ → PR(本文に「なぜ」と Closes #N)→ CI を確認 → 戻せるのでマージ(gh pr merge --delete-branch) |
| 9 | 報告の配置 | 調査の報告と推奨を `~/research-reports/bin/publish-report` で置き、URL を得る。グラフのページの URL も確かめる |
| 10 | バックログの後始末 | apply.sh --verify で Project 登録を確認。閉じるのは PR の Closes で |
| 11 | 終了処理 | safe-close の段 1〜3(記録・作業データと worktree の削除)。結果ごとのため段 4(Tower の完了)はせず、所有者が見たことを確かめるまで待つ |

## 連鎖と見張り
- 各工程の終わりに、証拠を確かめ、コミットし、次の工程をすぐ投入する。「待つ」と書いてターンを終えない。
- CI や長い処理は Monitor で見張り、期限切れなら同じターンで張り直す。
- サブエージェントの DONE は成果物の実在で裏を取る。

## 完了報告の形(§8)
① 成果: 調査の報告の URL、グラフ表示の URL、変換した 3 件の証拠
② 暫定裁定の一覧(上の 1〜6 と途中の裁定)
③ バックログ: 使った/作った Issue 番号(URL 付き)、verify の結果、閉じ方
④ 所有者にしか決められない残件(推奨の採否など)
⑤ 終了処理: safe-close の段 1〜3 の結果、報告の URL、段 4 を保留した理由
