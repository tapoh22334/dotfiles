## 最初のツール呼び出しの前に書くこと(最初の返答=Issue を立てるまでの正本)

### 委譲表
| 工程 | 当たるか | 観測した証拠 | 使う経路(当たらないなら —) |
|---|---|---|---|
| チケット | はい | 着手前、毎回 | `gh issue list --state open --search "議論 グラフ"` 等で既存を探す → あれば着手コメント+親子付け。無ければ structuring-work → github-tickets(manifest + `apply.sh`)。Epic(議論グラフ)/Story(調査・モデル・実装・変換・表示) |
| 実装(重) | はい | 新しい画面(グラフの表示ページ)が増える/新しいデータモデルとコマンドが増える/受入条件が 2 つ以上(報告・表示・3 件の変換) | vf-pipeline(orient → articulate → requirements → userflows → harness → construct → acceptance → trace)。ゲートは飛ばさない |
| 実装(軽) | いいえ | 既存挙動の回復でも 1 関数の修正でもない | —(vf の construct 内の TDD は vf に従う) |
| 探索・検証 | はい | 既存研究・OSS の調査は読む対象が 3 ファイルを優に超える/独立の調査軸が 2 本以上(研究文献・OSS・既存記録の形式) | prior-art-survey を枠にし、fable-orchestrate で fan-out(探索は sonnet、統合は opus、比較と推奨の判断は自分)。同一ターンでまとめて投入 |
| レビュー | はい | PR を作る前、毎回 | プロジェクトのレビューエージェント(CLAUDE.md の名指しがあればそれ、無ければ code-practice-reviewer + test-pyramid-reviewer)→ CONFIRMED を直してから PR |
| 画面のレビュー | はい | 所有者がブラウザで見て判断するページを作る | 作る前に usecase-review(要素ごとに「見て変わる判断」の証拠、判定表は Issue のコメントに残す)→ PR 前にスクリーンショットで product-design-reviewer |
| バックログの後始末 | はい | 完了報告の前、毎回 | `apply.sh --verify` で Project 登録を確認。閉じるのは PR の `Closes #N` |

### 先に決めておく判断点(推奨と根拠)
1. 採用 OSS と自作の境界 → 推奨: 調査で要件(有向グラフ・根拠の辺・種類・ブラウザ表示)を満たす OSS があれば採用。表示は既存の可視化ライブラリ(Cytoscape.js 等)を使い、自作はデータ変換と薄い接着部だけにする。根拠: 依頼の「OSS を自作より優先」。
2. データモデル → 推奨: 調査結果で決めるが、既定案は IBIS/AIF 系(主張・根拠・反論・決定のノードと支持/反論/導出の辺)を YAML/JSON で git に置く形。根拠: 既存の議論モデルの先例があり、差分を git で追える。
3. 置き場 → 推奨: 作業と Issue は research-history を持つリポジトリ(ways-of-working)。表示は既存の配信の仕組み(research-reports の配信)に乗せる。根拠: 依頼が既存配信の利用を許可しており、所有者の閲覧先を一つに保てる。
4. 既存 3 件の変換で情報が欠ける場合 → 推奨: 欠けた辺は推測で埋めず「出典なし」の印を付けて表示する。根拠: 根拠付きを謳うグラフで捏造を避ける。
5. 外部公開に当たるか → 推奨: Tailscale 内の既存配信と private の artifact は外部公開ではないとして進める。インターネット公開が必要になったら止まって確認(§2 の例外)。
6. セッションの種類 → 結果ごと(所有者が見て判断する依頼)。研究の報告の置き場に報告を置き、Tower は完了にしない。

## 工程の計画(各工程の経路)
1. チケット: 既存検索 → structuring-work → github-tickets(manifest + apply.sh)。委譲表と裁定を Issue 本文に転記し、以後は Issue を正本にする。
2. 調査: prior-art-survey + fable-orchestrate で並列 fan-out(議論モデルの文献/argument mapping・graph 系 OSS/既存 3 件の記録の形式)。結果を統合し、比較表と推奨(採用 OSS・データモデル)を文書化してコミット。成果物の実在を確認。
3. 推奨を暫定裁定として記録(反証行・veto 可つき)し、Issue にコメント。
4. 画面の事前審査: usecase-review で表示要素ごとの判定表を Issue のコメントに残す。
5. 実装: vf-pipeline の全ゲート(モデル・変換器・表示)。construct 内は TDD。
6. 変換: 既存 3 件をモデルに載せ、検証スクリプトで辺の参照切れ・出典なしを数える。数値は自分で再計算する。
7. 表示: 既存の配信に乗せ、実際の URL をブラウザ相当(スクリーンショット)で確認。
8. レビュー: コードレビュー → product-design-reviewer(スクリーンショット)→ CONFIRMED を直す。ja-review で日本語の文書を直す。
9. PR(`Closes #N`、なぜ直すかを本文に)→ CI を確認 → 戻せるのでマージ(`--delete-branch`)→ 配信を確認。
10. 報告: `publish-report` で研究の報告(調査・推奨・グラフの URL)を置き、URL を確認。
11. 後始末: `apply.sh --verify`。safe-close の段 1〜3(記録・作業データ・worktree の削除)まで。段 4 は所有者が見たのを確かめてから。
12. 完了報告: ①成果と URL ②暫定裁定の一覧(委譲表の当たった行・飛ばした行) ③Issue 番号と verify 結果 ④所有者にしか決められない残件と、採らなかった審査の指摘の原文 ⑤終了処理と報告の URL。
