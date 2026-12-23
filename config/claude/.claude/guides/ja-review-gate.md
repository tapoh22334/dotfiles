# ja-review のフックの対象と、止まったときの扱い

`~/.claude/CLAUDE.md` の「日本語の文章は観点ごとの基準に従う」から参照する文書である。
Issue・PR・コメント・研究の報告を投稿するコマンドが、フックに止められたときに読む。

## フックの対象

フック(`~/.claude/hooks/ja-review-gate.py`)は、次のコマンドが渡す日本語の本文を検査する。

- `gh issue create`・`gh pr create`・`gh issue edit`・`gh pr edit`・`gh issue comment`・`gh pr comment`・`gh pr review`・`gh pr merge`(`--body`)・`gh issue close`・`gh pr close`(`--comment`)・`gh api`(`body=` と `--input`)
- github-tickets の manifest を渡す `apply.sh`
- 研究の報告を置く `publish-report`

コミット・アーティファクトの公開・MCP のツールでの投稿は、フックの対象にない。フックの対象にない操作でも、
ja-review は実行する。

## 投稿の手順

1. 本文をファイルに書く。コマンドには `--body-file` などで渡す。
2. ja-review を実行し、指摘を反映する。
3. `python3 ~/.claude/hooks/ja-review-gate.py stamp <ファイル>` を実行して記録する。
4. 別のコマンドで、作る・書き換える・投稿するコマンドを実行する。

## 止まったとき

- 記録と投稿を `&&` などで 1 つのコマンドに連結すると、止まる。フックは、コマンドを実行する前に全体を検査するためである。
  記録と投稿を、別のコマンドに分ける。
- 記録は、本文の sha256 で照合する。記録のあとで本文を変えたら、もう一度レビューし、記録する。
- フックは、`#16(URL)を` のように、番号のあとに括弧で URL を続けた本文も止める。GitHub は文中の URL を空白まで
  リンクにするため、後ろの日本語までリンクになる。`[#16](URL)` の形の Markdown のリンクにする。

経緯は dotfiles#158(https://github.com/tapoh22334/dotfiles/issues/158)にある。
