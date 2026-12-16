# harness — 品質の門

articulation は置かない。受入条件はすべて core として扱い、どれも自動の試験か実際の gh での確認で受け持つ。

| 門 | いつ | 何を検出するか |
|---|---|---|
| github-tickets の回帰テスト(tests/test_apply.sh) | PR の CI | 誤判定・上限の誤表示・書き戻しの漏れ。偽の gh は gh api -i 以外と GraphQL を終了コード 2 で拒むため、GraphQL に戻った変更も失敗する |
| gh-ci-wait のテスト(config/my-utils/tests/test_gh_ci_wait.sh) | PR の CI | 0 件や時間切れを完了と読む誤り、間隔の下限の抜け |
| ShellCheck | PR の CI | シェルの誤り |
| 実際の gh での --verify | code-review の段 | 偽の gh と実際の API の食い違い(ページ送り・q の絞り込み・応答の形) |
| code-review のサブエージェント | PR の前 | 差分の誤り |
