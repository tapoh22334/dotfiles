## 最初の返答(最初のツール呼び出しの前に書く。Issue を立てたら本文へ移す)

### 委譲表
| 工程 | 当たるか | 観測した証拠 | 使う経路(当たらないなら —) |
|---|---|---|---|
| チケット | はい | 着手前、毎回 | `gh issue list --state open --search "議論 グラフ"` で既存を探す → あれば着手コメント+親子付け、なければ structuring-work → github-tickets(manifest + `apply.sh`) |
| 実装(重) | はい | 新しい画面(議論のグラフのページ)と変換コマンドが増える。受入条件が 2 つ以上(変換・表示) | vf-pipeline(orient → articulate → requirements → userflows → harness → construct → acceptance → trace) |
| 実装(軽) | はい(部分) | vf の construct 内の個々の関数修正・変換のバグ | superpowers:test-driven-development + systematic-debugging |
| 探索・検証 | はい | 既存研究・OSS の調査は読む対象が 3 ファイルを大きく超え、独立に並列化できる | prior-art-survey を軸に fable-orchestrate(探索は sonnet で同一ターン fan-out、統合は opus、比較と推奨の判断は自分) |
| レビュー | はい | PR を作る前、毎回 | CLAUDE.md の名指しのレビューエージェント(なければ code-practice-reviewer / architecture-reviewer)。CONFIRMED は直してから PR |
| 画面のレビュー | はい | 所有者がブラウザで見て判断するページを作る | 作る前に usecase-review(要素ごとに「見て変わる行動」、判定表を Issue コメントに残す)→ PR の前にスクリーンショットで product-design-reviewer |
| バックログの後始末 | はい | 完了報告の前、毎回 | `apply.sh --verify` で Project 登録を確認。閉じるのは PR の `Closes #N` |

### セッションの種類
調査と推奨を所有者が見て判断する依頼なので「結果ごと」と判定する。終了時は研究の報告を
research-reports に置き(`publish-report`)、URL を報告の①と⑤に書く。safe-close は段 1〜3 まで行い、Tower の完了にはしない。

### 先に決めておく判断点(推奨+根拠)
1. 正本の Issue: 既存の議論のグラフ関連の Issue(#43〜#47 系)があればそれを親に使う。根拠: 重複を作らない。
2. データモデル: 調査前の仮推奨は、既存の議論モデル(IBIS / Toulmin / AIF など)の語彙に寄せた有向グラフとし、調査で上書きする。根拠: 確立した語彙は自作より読み手に通じる。
3. OSS と自作: 採用できる OSS(表示・保存のどちらか)があれば優先する。自作するのは、比較表で不採用の理由を書けた部分だけにする。
4. 表示の置き場: 既存の配信の仕組み(research-reports の配信、nuc11 の Tailscale 内)に乗せる。新しい公開先は作らない。外部への公開は §2 の例外なので行わない。
5. 既存 3 件の変換: 元の記録は書き換えず、変換結果を別に置く。根拠: 戻せる形を保つ。
6. 審査役の指摘を全部は採らないとき: 原文を報告の④に載せる。
いずれも暫定裁定として記録し、veto 可とする。

## 工程の計画
1. チケット: 既存 Issue を検索 → なければ structuring-work → github-tickets で Epic/Story(調査・モデル決定・実装・変換・表示)を manifest で起票。委譲表を本文に置く。
2. 調査: prior-art-survey + fable-orchestrate で、論証モデル(研究)と OSS(グラフ保存・表示・議論ツール)を並列に調べ、比較表と推奨を作る。主張は adversarial-review で裏取りする。
3. 設計判断: 推奨からデータモデルと道具を暫定裁定として決め、Issue にコメントする。
4. 画面の用途監査: 作る前に usecase-review を行い、判定表を Issue コメントに残す。
5. 実装: vf-pipeline(orient → … → trace)。個々の修正は TDD。変換コマンドで既存 3 件を新モデルへ載せる。
6. 自己検証: 3 件の変換結果の実在と件数を確認し、ブラウザで実際に開いてスクリーンショットを撮る。
7. レビュー: レビューエージェント → product-design-reviewer(スクリーンショット)→ 指摘を直す。
8. PR: 本文に「なぜ」と `Closes #N`。CI を確認し、戻せるのでマージする(`--delete-branch`)。配信先で表示を確認する。
9. 研究の報告: 調査と推奨を research-reports に `publish-report` で置き、URL を得る。日本語の文書は ja-review を通す。
10. 後始末: `apply.sh --verify`。safe-close の段 1〜3(記録・作業データと worktree の削除)。
11. 完了報告(①〜⑤):報告とグラフの URL、裁定一覧、Issue と verify 結果、残件とリスク、終了処理。所有者が見たと確かめるまで返事待ちで止まる。
