# auto mode でのスクリプトの分け方

auto mode で、Agent などの送る呼び出しをするとき、または `.claude` の下などの保護されたファイルに書くときに読む。

auto mode では、次の 2 種類の呼び出しは、ツールの呼び出しだけを並べ、値をすべて書いたスクリプトからしか実行されない。この条件を満たさないと、スクリプトの全体が実行されない。

- 外へ送る呼び出し:Agent・SendMessage・Skill・ScheduleWakeup・Workflow・CronCreate と、読み取り専用と宣言されていない MCP のツール(tower の `find_sessions` や `read_sessions` のように、読むだけの操作でも該当するものがある)
- 保護されたファイルへの書き込み:`.claude` の下・`.mcp.json`・`.bashrc` など。dotfiles の `config/claude/.claude/` の下(スキル・フック・CLAUDE.md・settings.json)も対象である

準備(ファイルの書き込み・値の取得・検査・git)と、上の呼び出しを、2 つのスクリプトに分ける。1 つ目の書き方に制限はない。2 つ目には次の形だけを書き、値を書き換えて使う。結果に応じた処理は、その次のスクリプトに書く。

```js
const r = await Promise.allSettled([tools.Agent({description: "本文のレビュー", subagent_type: "ja-word-reviewer", prompt: "/home/<user>/tmp/ja-review/2026-12-23-example/text.md を検査してください。"}), tools.Skill({skill: "vf-compose"})]); r
```

```js
const e = await Promise.allSettled([tools.Edit({file_path: "/home/<user>/working/dotfiles/config/claude/.claude/skills/example/run.sh", old_string: "echo \"${OLD}\"", new_string: "echo \"${NEW}\""})]); e
```

- 2 つのスクリプトは、同じ返答で続けて送れる。順に実行されるため、分けてもやり取りは増えない。続けて送るのは、1 つ目が短い `write()`・`edit()` だけで、2 つ目がその結果の値を使わないときに限る。1 つ目が失敗したら、2 つ目の結果を使わずにやり直す。
- 引数に、変数・`${}`・`+`・関数・ループ・コメント・`\u` のエスケープを使わない。
- 保護されたファイルは `tools.Edit`・`tools.Write` で書く。`edit()`・`write()` と、`edit` の一括の形(配列)は使わない。値をすべて書いても、スクリプトの全体が拒否される。
- 変数を含むパスの `rm`(`rm "$d/$x.svg"` や `rm $F/*` など)を、ほかの処理と同じスクリプトに書かない。安全検査がスクリプトの全体を止め、
  ほかの処理も実行されない。削除は別のコマンドに分け、対象を絶対パスで書く。
- `${` を含む文字列(シェルのコードなど)は、二重引用符か一重引用符の JS の文字列で渡す。テンプレート文字列(バッククォート)の中では、`\${` と書いても、スクリプトの全体が拒否される。
