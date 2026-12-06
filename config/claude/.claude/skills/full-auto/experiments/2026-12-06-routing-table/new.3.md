## 最初の返答(最初のツール呼び出しの前に書く)

### 委譲表(Issue を立てる前なので最初の返答に置き、Issue 作成後に本文へ転記する)

| 工程 | 当たるか | 観測した証拠 | 使う経路(当たらないなら —) |
|---|---|---|---|
| チケット | はい | 着手前、毎回 | `gh issue list --state open --search "議論 グラフ"` 等で既存を探す → あれば着手コメント+親子付け。なければ structuring-work → github-tickets(manifest + `apply.sh`)で Epic/Story を起票 |
| 実装(重) | はい | 新しい画面(グラフの表示ページ)とデータモデル・変換コマンドが増える。受入条件が 2 つ以上(報告と推奨/動く表示) | vf-pipeline(orient → articulate → requirements → userflows → harness → construct → acceptance → trace)。ゲートは飛ばさない |
| 実装(軽) | いいえ | 既存挙動の回復や 1 関数の修正ではない。重に包含される | —(vf の construct 内で TDD を使う) |
| 探索・検証 | はい | 既存研究・OSS の調査が 3 ファイル(資料)を大きく超え、候補ごとに独立に調べられる | prior-art-survey を枠にし、fable-orchestrate で探索を sonnet に同一ターンで fan-out、統合は opus、比較と推奨の判断は自分 |
| レビュー | はい | PR を作る前、毎回 | CLAUDE.md が名指しするレビューエージェント(なければ code-practice-reviewer / architecture-reviewer)→ CONFIRMED は直してから PR |
| 画面のレビュー | はい | 所有者がブラウザで見て判断するページを作る | 作る前に usecase-review(表示要素ごとに「見て変わる判断」の証拠、判定表は Issue コメントに残す)→ PR 前にスクリーンショットで product-design-reviewer |
| バックログの後始末 | はい | 完了報告の前、毎回 | `apply.sh --verify` で Project 登録を確認。閉じるのは PR の `Closes #N` |

### 先に決める判断点(推奨+根拠。すべて暫定裁定、veto 可)

1. セッションの種類: **結果ごと**とする。根拠: 「所有者が見て判断できる状態で報告」が完了の条件で、推奨の採否は所有者が決める。反証行: 所有者が「実装まで任せた」と言えば目的ごとに戻し safe-close の段 4 まで進める。
2. OSS 採用か自作か: **採用を既定**にし、自作は「採用候補がデータモデルの必須要件(根拠付きの有向辺・反論・導出・プロジェクト横断参照)を満たさない」と調査で示せたときだけ選ぶ。根拠: 依頼の方針。反証行: 自作部分が既存製品の機能を追いかけ始めたら prior-art-survey に戻る。
3. データモデルの基準: 議論モデルの定石(IBIS / Toulmin / AIF 等)に寄せ、既存の research-history の claim・against・derived_from と対応がとれる形を推奨する。根拠: 既存の 3 件を変換するため。反証行: 変換で表現できない記録が出たら、モデル側を直す裁定を追記する。
4. 表示の配信: 既存の配信の仕組み(nuc11 の research 配信)に乗せる。根拠: 依頼が許容し、所有者が既に見ている置き場である。反証行: 配信の制約で動的表示ができなければ静的 HTML+JS に落とす。
5. 置き場のリポジトリ: 研究の進め方の型とその記録なので ways-of-working(research-history スキルの側)。根拠: `~/CLAUDE.md` の置き場の表の問い 4。
6. 公開: artifact・報告は限定公開(Tailscale 内/私的 artifact)に留める。外部公開は §2 の例外として確認する。

## 工程の計画

1. チケット: 既存 Issue の検索 → structuring-work → github-tickets(manifest + `apply.sh`)。Issue を正本にし、委譲表と判断点を本文へ転記する。
2. 調査: prior-art-survey を枠に、fable-orchestrate で fan-out(既存研究の議論モデル/グラフ表示の OSS/議論マッピング道具/既存の記録形式)。成果物の実在を確認してから統合し、比較表と推奨を書く。暫定裁定として Issue に記録する。
3. 画面の前段: usecase-review で、所有者がグラフを見て何を判断するかを要素ごとに検証し、判定表を Issue コメントに残す。
4. 実装: vf-pipeline の orient から trace まで。データモデル・変換コマンド・表示ページを construct で TDD により作る。既存の 3 件の記録を変換し、acceptance で 3 件すべてが表示されることを実出力で確かめる。
5. レビュー: レビューエージェント → 指摘を直す → スクリーンショットで product-design-reviewer → 直す。日本語の文書は ja-review を通す。
6. PR: 本文に「なぜ」と `Closes #N`、別件の起票番号を書く。CI を Monitor で見張り、緑を確かめてからマージする(戻せる範囲)。
7. 配信の確認: 実 URL をブラウザ相当で開き、グラフが描かれることを確かめる。
8. 研究の報告: 調査の報告と推奨を `~/research-reports/bin/publish-report` で置き、URL が出力されたことを確かめる。
9. 後始末: `apply.sh --verify` で Project 登録を確認する。safe-close の段 1〜3(記録・作業データと worktree の削除)まで行い、Tower の完了にはしない。
10. 完了報告(§8): ①成果と報告・グラフの URL ②暫定裁定の一覧(委譲表の当たった行、実装(軽)を当てなかった理由)③Issue 番号と verify 結果・閉じ方 ④所有者にしか決められない残件と、審査役の指摘で採らなかったものの原文 ⑤終了処理の状況と報告の URL。所有者が見たことを会話で確かめるまで返事を待つ。
