# PR の CI の待ち方と、チェックが 0 件のときの扱い

`~/.claude/CLAUDE.md` の「main への取り込みは PR 経由」から参照する文書である。次のときに、マージの前に読む。

- チェックが 0 件のとき
- `gh-ci-wait` がないマシンで待つとき
- 待つコマンドにマージをつなぐとき
- `gh pr` が GraphQL の上限で失敗したとき

## 完了の条件

CI の完了は、チェックの一覧で確かめる。完了の条件は、PR の最新のコミットにチェックが 1 件以上あり、
どれも pass か skipping であることである。pending が残るか、チェックが 0 件(`no checks reported`)なら、完了ではない。

- 待つコマンドの終了を、それだけで完了と読まない。`gh pr checks --watch` は、チェックが 0 件のときにも
  終了コード 0 で終わる。`timeout` の時間切れも、パイプの後ろのコマンドが成功すれば、全体は成功で終わる。
- マージは、一覧で完了の条件を確かめたあとに実行する。待つコマンドに `&&` でつないでマージしてよいのは、
  そのコマンドが完了の条件を自分で確かめ、満たさないときに 0 以外で終わる場合だけである。

## 待ち方

- CI は `gh-ci-wait <PR の番号か URL>`(dotfiles の `config/my-utils/bin`)で待つ。このコマンドは REST を 60 秒以上の
  間隔で読み、上の完了の条件を自分で確かめる。終了コードは、0 が完了、1 が失敗、2 が使い方の誤り(PR が閉じているか見つからないとき、GitHub が応答しないときも 2)、3 がチェックが 0 件、75 が API の上限が時間切れまでに解けないとき、124 が時間切れである。
  check-runs の success・neutral・skipped を pass か skipping として扱う。commit status は success だけを pass とする。
- `gh pr checks --watch` で待たない。GraphQL を呼び続け、全セッションが共有する GraphQL の上限を使い切るためである。
- `gh-ci-wait` がないマシンでは、`gh api repos/<owner>/<repo>/commits/<sha>/check-runs` を 60 秒以上の間隔で読む。

## チェックが 0 件のとき

- PR を作った直後は、チェックがまだ登録されていないことがある。間隔をおいて確かめる。
- 間隔をおいても 0 件のままなら、理由を確かめる。0 件のままマージしてよいのは、次の 2 つの場合だけである。
  どちらの場合も、手元で試験と検査を実行する。コマンドと結果と、0 件の理由を PR に書いたあとで、マージする。
  - ワークフローの `paths` などの絞り込みで実行されない。
  - リポジトリにワークフローが 1 つもない。`gh api repos/<owner>/<repo>/actions/workflows -q .total_count` の出力が
    0 であることで確かめる。
- PR のコンフリクトでワークフローが起動しないなら、コンフリクトを解く。
- 0 件の理由がわからないなら、マージせずに利用者に渡す。

## gh pr が GraphQL の上限で失敗したとき

`gh pr` と `gh issue` の代わりに、`gh api` で REST を呼ぶ。REST の上限は、GraphQL の上限とは別に数えられる。
日本語の本文はファイルに書く。ja-review の記録のあとで、`-F body=@<ファイル>` で渡す。

- PR の作成:`gh api repos/<owner>/<repo>/pulls -f title=<題> -f head=<ブランチ> -f base=<取り込む先のブランチ> -F body=@<ファイル>`
- Issue と PR へのコメント:`gh api repos/<owner>/<repo>/issues/<n>/comments -F body=@<ファイル>`
- マージ:`gh api -X PUT repos/<owner>/<repo>/pulls/<n>/merge` のあと、
  `gh api -X DELETE repos/<owner>/<repo>/git/refs/heads/<ブランチ>` を実行する。
