[![CI](https://github.com/iwase22334/dotfiles/actions/workflows/main.yml/badge.svg)](https://github.com/iwase22334/dotfiles/actions/workflows/main.yml)

Usage
-----

```
git clone https://github.com/iwase22334/dotfiles .dotfiles
(cd .dotfiles && chmod +x setup.sh && ./setup.sh)
```

Claude skills
-------------

`config/claude` パッケージが `~/.claude/` へ `CLAUDE.md` / `settings.json` /
`agents` / `commands` / `skills` を配置する。`CLAUDE.md` には PC に依存しない
共通の指示だけを書き、その PC に固有の指示は `~/CLAUDE.md` に置く。`setup.sh` が自動で stow するので追加操作は不要。

**他のリポジトリが所有するスキル**(value-forge の `vf-*`、claude-tower の
`tower`、proactive-work)は `config/claude/.claude/skill-sources.yml` が台帳で、
`setup.sh` → `scripts/sync-skill-sources.sh` が clone と配置を行う。スキルが
どこにあるかはこの 1 ファイルで分かる。台帳に無い symlink は
`scripts/sync-skill-sources.sh --check` が警告する(散らかり検査)。
新しい外部スキルを作ったら台帳に 1 エントリ足す。

次のものは意図的に管理外なので、`setup.sh` では復元されない:

| 対象 | 理由 | 復元方法 |
|---|---|---|
| `skills/*-workspace/` | スキル作成時の作業スクラッチ | 復元不要 |
| `skills/**/.cache.json` | 実行時キャッシュ。セッション履歴を含むため公開しない | 初回実行時に再生成 |
| `skills/doc-coauthoring` | `~/.agents/` のスキルマネージャが管理(台帳の `unmanaged`) | 同マネージャで再取得 |

頼んで使うスキルと仕組み
------------------------

上のスキルのうち、利用者が名前を指定して直接頼むものと、その出力の例である。例の中の作業の内容は架空である。
`/` で始まる名前は、Claude Code の入力欄に入力する。

### full-auto

作業を最後まで任せる。途中で質問せず、推奨の案で進める。

```text
/full-auto 設定の画面に、文字の大きさの項目を足す。マージまで。リリースはしない

① 成果: 設定の画面で文字の大きさを 3 段から選べる。試験 42 件が合格し、PR をマージした
② 自分で決めたこと(覆せる): 段の数を 3 にした。根拠は、既にあるほかの項目も 3 段であること
③ Issue: #12(PR のマージで閉じた)
④ あなたにしか決められないこと: なし
⑤ 終了処理: 作業ツリーとブランチを削除した
```

### safe-close

セッションを閉じる。ほかのセッションの作業は変更しない。

```text
/safe-close

主題: #12 は完了した
保存したもの: 判断の記録 1 件
削除したもの: このセッションの作業ツリー 1 つと一時ファイル
残したもの: feature/export の変更(別のセッションの作業のため)
```

### brief

しばらく中断した作業を再開するときに、現在の状態を確かめる。

```text
/brief

現在地: 設定の画面の作り直しは、3 段階のうち 2 段階目である
前回までに終わったこと: 項目の並べ替え(a1b2c3d)、保存の試験の追加(d4e5f6a)
いま動いているもの: PR #14 の検査
あなた待ち: 初期値を「中」にするか「大」にするかの判断
次の一手: 判断を受けて、初期値を設定する
```

### five-whys-root-fix

失敗の原因をたどり、同じ種類の失敗が起きないように直す。

```text
/five-whys-root-fix 夜の自動の保存が 3 日前から止まっていた

事実: 3 日前から保存先のファイルが増えていない
なぜ 1: 保存のコマンドが失敗していた ← 記録に「容量がない」とある
なぜ 2: 古い保存が消えていなかった ← 削除の設定が別のフォルダーを指していた
なぜ 3: 失敗しても通知が届かなかった ← 終了コードを見ていなかった
直したこと: 削除の対象のフォルダー、失敗したときの通知
確かめたこと: わざと失敗させ、通知が届いた
```

### skill-improver

スキルや CLAUDE.md の指示が守られなかったときに、原因を調べ、文を直す。

```text
/skill-improver レビューの前に試験を実行する決まりが、守られなかった

失敗の実物: 試験を実行せずにレビューを頼んだ会話の記録
原因: 決まりが手順の一覧の外にあり、手順だけを読むと目に入らない
直した文: 手順の 3 番目に「試験を実行し、結果を貼る」を入れた
比べた結果: 直す前は 5 回中 1 回、直した後は 5 回中 5 回守られた
```

### session-map

長いセッションで起動した作業を、依頼ごとの木で表示する。

```text
/session-map

session: 書き出しの機能の調査(3 agents)
├─ 「CSV で書き出したい」
│  ├─ [Explore] 今の保存の形式 → JSON だけ
│  └─ [gp] 既にあるライブラリの調査 → 標準の機能で足りる
└─ 「Excel でも開ける?」
   └─ [gp] 文字コードの確認 → BOM を付ければ開ける
```

### ja-review

日本語の文章を検査し、原文と修正案を並べる。

```text
/ja-review docs/guide.md

12 [言葉] 「サクッと設定できる」→「短時間で設定できる」
30 [文体・表記] 「することが出来る」→「することができる」

言葉 1 件 / 文体・表記 1 件
```

### issue-session

Issue に `auto-run` のラベルを付けると、その Issue を担当するセッションが始まる。タイマーが 10 分ごとにラベルを確かめる。
端末からすぐに始めることもできる。

```bash
issue-session start owner/repo#12   # すぐに始める
issue-session status                # 始めたセッションの一覧
issue-session tick --dry-run        # 次に始まる Issue を、始めずに確かめる
```

秘密情報の流出防止
------------------

この repo は公開されている。しかも stow の symlink 越しに、ツールが repo 内のファイルを
直接書き換える。そのため、秘密情報が気づかないうちに差分へ混ざりやすい。次の層で止める。

| 層 | 止めるもの | 実体 |
|---|---|---|
| コミット時 | トークンなどの値、`.env` や鍵のファイル、LAN の IP、メールアドレス | `.githooks/pre-commit`(gitleaks と `.gitleaks.toml`) |
| コミット時 | Claude Code が `settings.json` に書き込む `autoMode.environment` | `.gitattributes` の clean フィルタ(`jq` で削除する) |
| push 時 | 正規表現で拾えない内部情報(ホスト名、秘密の置き場所の一覧など) | `.githooks/pre-push`(gitleaks と `claude -p` によるレビュー) |
| PR・push 後 | フックを迂回した変更 | CI の gitleaks と、GitHub の secret scanning・push protection |
| repo 外 | 秘密ファイルを他のユーザーが読めること | `scripts/setup-secret-guard.sh` がパーミッションを直す |

フック・フィルタの登録とパーミッションの修正は `setup.sh` が
`scripts/setup-secret-guard.sh` を呼び出して実行する。clone しただけではフックが有効にならない。

フィルタは、主の作業ツリーにある `scripts/claude-env-filter.sh` の絶対パスで登録する。相対パスで登録すると、
`git worktree add` の checkout でフィルタが見つからず、worktree を作れない
(dotfiles#157(https://github.com/tapoh22334/dotfiles/issues/157))。相対パスで登録したマシンでは、
`scripts/setup-secret-guard.sh` を再び実行すると、絶対パスに置き換わる。主の作業ツリーを別の場所へ移したときも、再び実行する。
移したまま実行しないと、checkout が `external filter ... smudge failed 127` で失敗する。

運用上の注意:

- clean フィルタは手元の `settings.json` を変えない。`environment` は手元に残り、
  コミットされる版からだけ消える。
- gitleaks が誤検知したときは `.gitleaks.toml` の allowlist を直す。`--no-verify` で
  黙らせると、CI で止まる。
- AI レビューは push のたびに 20 秒前後かかる。止まった理由を確かめたうえで
  省略するときは `SKIP_AI_REVIEW=1 git push` とする。
- 公開済みの履歴にある検出(LAN の IP など)は、履歴を書き換えずに
  `.gitleaks.toml` の allowlist でコミット単位で許可している。
