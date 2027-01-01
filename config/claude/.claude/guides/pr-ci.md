# PR の CI の待ち方と、チェックが 0 件のときの扱いと、マージのコマンド

`~/.claude/CLAUDE.md` の「main への取り込みは PR 経由」から参照する文書である。次のときに読む。

- チェックが 0 件のとき
- `gh-ci-wait` がないマシンで待つとき
- 待つコマンドにマージをつなぐとき
- `gh pr` が GraphQL の上限で失敗したとき
- マージのコマンドが 0 以外で終わったとき

## 完了の条件

CI の完了は、チェックの一覧で確かめる。完了の条件は、PR の最新のコミットにチェックが 1 件以上あり、
どれも pass か skipping であることである。pending が残るか、チェックが 0 件(`no checks reported`)なら、完了ではない。

- 待つコマンドの終了を、それだけで完了と読まない。`gh pr checks --watch` は、チェックが 0 件のときにも
  終了コード 0 で終わる。`timeout` の時間切れも、パイプの後ろのコマンドが成功すれば、全体は成功で終わる。
- マージは、一覧で完了の条件を確かめたあとに実行する。待つコマンドに `&&` でつないでマージしてよいのは、
  そのコマンドが完了の条件を自分で確かめ、満たさないときに 0 以外で終わる場合だけである。

## 待ち方

- CI は `gh-ci-wait <PR の番号か URL>`(dotfiles の `config/my-utils/bin`)で待つ。このコマンドは REST を 60 秒以上の
  間隔で読み、上の完了の条件を自分で確かめる。終了コードは、0 が完了、1 が失敗、2 が使い方の誤り(PR が閉じているか見つからないとき、GitHub が応答しないときも 2)、3 がチェックが 0 件、75 が API の上限が時間切れまでに解除されないとき、124 が時間切れである。
  チェックが 0 件で、待っても CI が始まらない理由が分かれば、猶予(既定 600 秒)を待たずに 3 で終わり、理由を出力する。理由は、
  PR の最新のコミットと取り込む先のブランチのどちらにもワークフローのファイルがないことか、PR のコンフリクトである。
  ワークフローのファイルがなくても、外部のアプリなどがチェックをあとから登録することがある。3 で終わったら、マージの前に、チェックの一覧をもう一度確かめる。
  時間切れのときは、終わっていないチェックの名前と状態を出力する。すべて `queued` なら、ランナーの空きを待っている。
  check-runs の success・neutral・skipped を pass か skipping として扱う。commit status は success だけを pass とする。
- `gh pr checks --watch` で待たない。GraphQL を呼び続け、全セッションが共有する GraphQL の上限を使い切るためである。
- `gh-ci-wait` がないマシンでは、`gh api repos/<owner>/<repo>/commits/<sha>/check-runs` を 60 秒以上の間隔で読む。

## チェックが 0 件のとき

- PR を作った直後は、チェックがまだ登録されていないことがある。間隔をおいて確かめる。
- 間隔をおいても 0 件のままなら、理由を確かめる。0 件のままマージしてよいのは、次の 3 つの場合だけである。
  どの場合も、手元で試験と検査を実行する。コマンドと結果と、0 件の理由を PR に書いたあとで、マージする。
  - ワークフローのファイルが 1 つもない。下の「ワークフローのファイルの確かめ方」の一覧が空である。
  - PR で起動するワークフローがない。どのファイルの `on` にも、`pull_request`・`pull_request_target`・`push` など、
    PR の作成と更新で起動するイベントがない。例:`schedule` と `workflow_dispatch` だけである。
  - PR で起動するイベントはあるが、`paths`・`branches`・`types` などの絞り込みで実行されない。
- PR のコンフリクトでワークフローが起動しないなら、コンフリクトを解消する。
- 0 件の理由がわからないなら、マージせずに本人に渡す。

### ワークフローのファイルの確かめ方

次のコマンドを、`<ref>` を PR の最新のコミットにした場合と、取り込む先のブランチにした場合の 2 回実行する。
1 行目は、一覧が途中で切れたかどうかである。`true` なら、この一覧で判定しない。2 行目からが、ワークフローのファイルである。

```bash
gh api "repos/<owner>/<repo>/git/trees/<ref>?recursive=1" -q '.truncated, (.tree[].path | select(startswith(".github/workflows/")))'
```

ファイルの `on` は、次のコマンドの出力で読む。

```bash
gh api -H 'Accept: application/vnd.github.raw' "repos/<owner>/<repo>/contents/<ファイルの path>?ref=<ref>"
```

`actions/workflows` の `total_count` では判定しない。Dependabot を有効にすると、GitHub が自動で作るワークフロー
(`path` が `dynamic/` で始まる)が数えられ、ファイルがなくても 1 以上になるためである。

## マージのコマンド

```bash
gh pr merge <PR の番号> -R <owner>/<repo> --merge --delete-branch
```

- `-R` を省かない。省くと、gh はマージのあとに、手元の作業ツリーを取り込む先のブランチに切り替え、手元の head ブランチを
  削除する。取り込む先のブランチを別の worktree が使っていると、この切り替えが
  `fatal: 'main' is already used by worktree` で失敗する。マージは済んでいるのに終了コードは 1 になり、remote の head ブランチが
  残ることがある。`-R` を付けると、gh は手元のブランチを変更せず、マージと remote の head ブランチの削除だけを実行する。
- `-R` を付けるときは、PR の番号か URL を必ず指定する。
- マージコミットを禁じたリポジトリでは、`--merge` を `--squash` にする。
- 手元のブランチと worktree は残る。作業データを削除するときに、あわせて削除する。

0 以外で終わったら、再実行やブランチの削除の前に、PR の状態を確かめる。

```bash
gh pr view <PR の番号> -R <owner>/<repo> --json state -q .state
```

- `MERGED` なら、マージは済んでいる。`git ls-remote --heads origin <ブランチ>` で remote の head ブランチを確かめる。残っていれば、
  `gh api -X DELETE repos/<owner>/<repo>/git/refs/heads/<ブランチ>` で削除する。
- `OPEN` なら、マージされていない。ブランチを削除しない。マージの前に削除すると、PR が閉じる。出力の原因を直してから、マージし直す。

## gh pr が GraphQL の上限で失敗したとき

`gh pr` と `gh issue` の代わりに、`gh api` で REST を呼ぶ。REST の上限は、GraphQL の上限とは別に数えられる。
日本語の本文はファイルに書く。ja-review の記録のあとで、`-F body=@<ファイル>` で渡す。

- PR の作成:`gh api repos/<owner>/<repo>/pulls -f title=<題> -f head=<ブランチ> -f base=<取り込む先のブランチ> -F body=@<ファイル>`
- Issue と PR へのコメント:`gh api repos/<owner>/<repo>/issues/<n>/comments -F body=@<ファイル>`
- マージ:`gh api -X PUT repos/<owner>/<repo>/pulls/<n>/merge` を実行し、応答の `merged` が `true` であることを
  確かめる。その後、別のコマンドで `gh api -X DELETE repos/<owner>/<repo>/git/refs/heads/<ブランチ>` を実行する。
  1 つのコマンドにまとめない。マージがコンフリクトなどで失敗しても削除が実行されると、PR が閉じる。
