# 用語集

記録に出てくる記号と呼び名を 1 語 1 行で定義する。規則は research-history の SKILL.md にある。

## ドメインの用語

| 呼び名 | 定義 | 初出 |
|---|---|---|
| PR | GitHub の pull request。ブランチの変更を既定のブランチに取り込む依頼 | 001-ja-review-gate |
| API | Application Programming Interface。ここでは GitHub がプログラムからの操作に開いている窓口 | owner-wants-mechanism-not-rule |
| MCP | Model Context Protocol。Claude Code が外部のツール(GitHub の Issue の作成など)を呼ぶ仕組み | ja-review-gate-hook |
| REST | GitHub の API のうち、URL ごとに資源を読み書きする方式。上限は GraphQL と別に数える | ci-wait-rest-floor |
| GET | REST で資源を読む呼び出し | org-board-false-negative |
| CI | PR ごとに GitHub Actions が実行する検査 | ci-wait-rest-floor |
| ID | GitHub の実行や Issue に付く識別子 | ci-wait-rest-floor |
| JST | 日本標準時 | graphql-limit-misread |
| URL | Web の資源の所在を表す文字列。GitHub は文中の URL を空白までリンクにする | github-body-link-format |
| NOT | apply.sh の出力「NOT on project board」の一部。ボードに載っていないという判定 | org-board-false-negative |
| AI | 人工知能。ここでは、push の前に差分を読む Claude を指す | dotfiles-prepush-same-range-as-global |
| QS | 品質シナリオ。品質の目標を、刺激・環境・応答・応答の測定の形で書き、満たしたかを測って判定できるようにしたもの。番号は QS-002-001 の形で、value/002-global-secret-hooks/nfr.md にある | secret-hooks-quality-goals-order |

## 作業の途中で付けた呼び名

| 呼び名 | 定義 | 初出 |
|---|---|---|
