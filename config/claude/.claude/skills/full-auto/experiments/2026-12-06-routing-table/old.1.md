## 最初のツール呼び出しの前に書くこと

full-auto で進める。質問はせず、判断点は暫定裁定で決めて記録する。止まって確認するのは、取り消せない操作・外部への公開・趣旨と矛盾するスコープ変更だけにする。

### セッションの種類
- 完了の条件が「所有者がブラウザで見て判断できる状態」であり、調査の報告と推奨を含む。そのため結果ごとのセッションとして扱う。
- 終わり方: 研究の報告を research-reports に置き、URL を報告する。safe-close は段 1〜3 まで行い、Tower の完了にはしない。所有者が見たことを会話で確かめてから段 4 に進む。

### 先に洗い出す判断点と推奨
1. 「正本は Issue」の解釈 → 推奨: 議論のノード(主張・根拠・反証・判断)の正本を Issue(本文と sub-issue・参照)に置き、グラフは Issue から生成する派生物にする。根拠: 依頼の方針どおり。生成物を正本にすると二重管理になる。
2. データモデル → 推奨: 既存の標準(IBIS・Toulmin・AIF・Argdown など)の語彙を調べ、自前の種類名を作らずに対応づける。最終決定は調査後に裁定する。
3. 道具 → 推奨: 採用できる OSS(Argdown、Cytoscape.js・Graphviz・Mermaid などの描画系)を優先し、自作は差分だけにする。prior-art-survey の結論で決める。
4. 既存の実装との関係 → 直近のコミットに research-history の議論のグラフ(claim・against・derived_from・rgraph.py、#43〜#47)がある。これを作り直さず、調査結果と照らして延長するか置き換えるかを裁定する。
5. 表示の置き場 → 推奨: 既存の配信(research-reports の nuc11:8780、Tailscale 内)に乗せる。外部への公開ではないため確認なしで進める。
6. 変換対象の 3 件 → 既存の研究の記録 3 件を特定し、変換の欠落(載らなかった主張)を一覧で残す。

## 工程と経路

| 順 | 工程 | 経路 |
|---|---|---|
| 0 | チケット | `gh issue list --state open --search "議論 グラフ"` などで既存(#43〜#47 の周辺)を探す。あればそれに着手コメントし、必要なら親子付けする。なければ structuring-work → github-tickets(manifest + `apply.sh`)。素の `gh issue create` は使わない |
| 1 | 既存研究・OSS の調査 | prior-art-survey。読むだけの調査が 3 ファイルを超えるため fable-orchestrate で fan-out する(研究分野・OSS・既存の rgraph.py を別々の sonnet に、同一ターンで並列)。統合は opus、推奨の判断は自分 |
| 2 | 調査結果の裏取り | 推奨の根拠になる主張は adversarial-review で反証を試みる。サブエージェントの要約は出典の実在を確かめてから使う |
| 3 | データモデルと道具の決定 | 暫定裁定として記録(裁定・根拠・反証行・veto 可)。Issue にも判断の記録を書く |
| 4 | 画面の前提確認 | 表示を作る前に usecase-review(所有者がグラフを見て何を判断するか、要素ごとに証拠を確かめる) |
| 5 | 実装・変換・表示 | 新しい画面が増え、受入条件が 2 つ以上あるため実装(重)。vf-pipeline(orient → articulate → requirements → userflows → harness → construct → acceptance → trace)。3 件の変換は construct と acceptance の中で行う。ゲートを飛ばすときは理由を裁定に残す |
| 6 | 検証 | 3 件がグラフに載ったことを、生成物とブラウザのスクリーンショットで確かめる。テストの実出力を見る |
| 7 | レビュー | PR の前にプロジェクトのレビューエージェント(CLAUDE.md の指定があればそれ)。画面はスクリーンショットで product-design-reviewer。CONFIRMED の指摘を直す。日本語の文書と PR 本文は ja-review |
| 8 | PR・CI・マージ | ブランチを切り PR(本文に「なぜ」と `Closes #N`)。CI を見てからマージする(戻せる場合)。長い CI は Monitor で見張る |
| 9 | 報告の配置 | 調査の報告と推奨を `~/research-reports/bin/publish-report` で置き、URL の出力を確かめる。グラフの表示 URL も実際に開いて確かめる |
| 10 | バックログの後始末 | `apply.sh --verify` で Project 登録を確かめる。閉じるのは PR の `Closes #N` で |
| 11 | 終了処理 | safe-close 段 1〜3(記録、作業データと worktree の削除)。段 4 は所有者の確認まで保留 |

## 完了報告の形
①成果(調査の報告の URL、グラフの表示 URL、結果ごとのため返事待ちで止めること) ②暫定裁定の一覧 ③使った・作った Issue と verify の結果、閉じ方 ④所有者にしか決められない残件(モデルの採否など) ⑤safe-close の段 1〜3 の結果と、段 4 を保留した理由。
