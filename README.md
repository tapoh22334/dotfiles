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
`tower` など)は `config/claude/.claude/skill-sources.yml` が台帳で、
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
- push のときに検査するのは、push 先のリモートにまだないコミットだけである。master を取り込むか rebase した枝でも、
  公開済みの master のコミットは検査しない。マージコミットは、競合の解消など、手で加えた内容だけを検査する。
- push 先にあるかどうかは、手元の追跡の枝(`origin/*`)で判定する。push 先で枝を消したか戻したときは、
  `git fetch --prune` を実行してから push する。実行しないと、消したコミットを再び公開しても検査しない。
- 公開済みの履歴にある検出(LAN の IP など)は、履歴を書き換えずに
  `.gitleaks.toml` の allowlist でコミット単位で許可している。

シェルのファイルを変更したら、push の前に次のコマンドを実行する。CI も同じスクリプトを実行する。

```bash
scripts/shellcheck.sh
```

このスクリプトは、版を固定した ShellCheck を取得し、`~/.cache/dotfiles-shellcheck/` に置く。手元に導入済みの `shellcheck` は
使わない。版が違うと検査の内容が変わり、CI だけが失敗するためである。版を更新する方法は、スクリプトの先頭に書いてある。


全体のフックとセッションのフック
--------------------------------

上の節のフックが検査するのは、この repo だけである。同じマシンのほかのリポジトリにも秘密の値の検査を適用するために、
git の全体の設定に登録するフック(全体のフック)と、Claude Code のセッションが検査を省くことを止めるフック
(セッションのフック)を置いている。どちらも誤ってコミットすることを防ぐ層であり、回避できない層ではない。
回避できない層は、各リポジトリの CI の検査である。

| 対象 | 止めるもの | 実体 |
|---|---|---|
| どのリポジトリでも、コミット時 | ステージした差分にある、トークンなどの値と、秘密を入れる慣習の名前のファイル | `global-githooks/pre-commit`(gitleaks) |
| どのリポジトリでも、push 時 | push される範囲のコミットにある、同じもの | `global-githooks/pre-push`(gitleaks) |
| Claude Code のセッション | `--no-verify` などの検査を省く指定と、秘密を含みうるファイルの値を表示するコマンド | `config/claude/.claude/hooks/secret-guard.py`(PreToolUse) |

### 導入の手順

全体のフックは、マシンごとに登録する。この repo を取り込んだだけでは有効にならない。

```bash
brew install gitleaks                # Brewfile にもある(brew bundle でも導入できる)
./scripts/setup-global-hooks.sh      # マシンごとの設定に core.hooksPath を登録する
./scripts/setup-global-hooks.sh --status ~/working   # 検査が実行されない作業ツリーを一覧にする
```

- 登録先は、マシンごとの設定のファイル(`~/.gitconfig.local`)である。この repo が管理する `.gitconfig` には書かない。
  書くと、取り込んだ全マシンで有効になるためである。
- 登録する値は、スクリプトを実行した clone の主の作業ツリーにある `global-githooks/` の絶対パスである。
  通常使う clone(`setup.sh` で stow し、通常 pull して使う clone)で実行する。開発用の clone で実行すると、その作業ツリーが全リポジトリのフックの場所になる。
  登録した場所の `global-githooks/` がなくなると、全リポジトリで検査もフックも実行されなくなる。この状態は、`--status` が出力する。
  clone を別の場所へ移したときは、再び実行する。
- gitleaks が見つからないマシンでは、スクリプトは登録しない。
- `setup.sh` も同じスクリプトを呼び出す。失敗しても、`setup.sh` の残りの処理は続く。
- ほかのマシンに適用するときも、手順は同じである。適用の前に、`--status` と、後の「適用の前に確かめること」を実行する。
- 登録を削除する(戻す)には、`./scripts/setup-global-hooks.sh --unregister` を実行する。セッションのフックは、`settings.json` の PreToolUse から 1 項を削除すれば元に戻る。

セッションのフックは、`settings.json` の PreToolUse に登録してある。`~/.claude/hooks` と `settings.json` が
この repo への symlink になっているマシンでは、この repo を取り込んだ時点で、新しく始めるセッションに適用される。
全体のフックと違い、マシンごとの登録は要らない。
取り込んだあと、`python3 ~/.claude/hooks/secret-guard.py names` を実行し、環境変数の名前が出力されることを確かめる。

### リポジトリ自身のフックとの関係

git は、全体の設定に `core.hooksPath` があると、リポジトリの `.git/hooks` を使わなくなる。そのため全体のフックは、
検査のあとに、リポジトリの `.git/hooks` にある同じ名前のフックを実行する。検査をしないフック名(commit-msg など)では、
リポジトリのフックをそのまま実行する。reference-transaction は置いていない。

リポジトリの設定に独自の `core.hooksPath` があると、git はそちらを優先し、全体のフックを実行しない。
`--status` は、こうした作業ツリーを「全体のフックを呼んでいない」と出力する。扱いは次のとおりである。

- この repo は、`.githooks/` のフックから全体のフックを呼び出している。
- `core.hooksPath` の値がそのリポジトリ自身の `.git/hooks` を指しているリポジトリには、`./scripts/setup-global-hooks.sh --install-shim <リポジトリ>` で、
  全体のフックを呼び出す小さなファイルを置く。既に別のフックがある場所には、上書きしない。
- それ以外のリポジトリでは、そのリポジトリのフックに、全体のフックの呼び出しを追加する。書き方は `.githooks/pre-commit` にある。

### 検査が止めたとき

出力は値を伏せている(`--redact`)。規則の名前とファイルの場所を読み、値をコマンドで表示しない。

検出が実際の値だったときは、次の順に対処する。

1. コミットの前なら、その変更をステージから外す。そのあと、値をファイルから除く。
2. push の前なら、値を含むコミットを作り直す(push していないコミットに限る)。
3. 既にリモートにあるなら、履歴を自分で書き換えず、所有者に渡す。リモートにある値は、交換するかを所有者が決める。

検出が誤りだったときは、検査を省かず、次の順で逃がす。

1. 行の末尾に `gitleaks:allow` のコメントを書く。その行だけが対象から外れる。
2. リポジトリの直下の `.gitleaksignore` に、出力にある Fingerprint を 1 行で書く。
3. リポジトリの直下の `.gitleaks.toml` に allowlist を書く。`.gitleaks.toml` を新しく作るときは、
   `[extend]` に `useDefault = true` を必ず書く。書かないと、gitleaks の標準の規則が読み込まれず、
   そのリポジトリの検査が規則を持たなくなる。リポジトリに `.gitleaks.toml` があると、全体の検査の設定
   (`global-githooks/gitleaks.toml`)は使われない。ファイル名の規則が要るなら、そこから写す。

ファイルの名前だけで検出する規則(`sensitive-file`)の検出は、1 の方法では逃がせない。検出の行の番号が 0 で、印を書く行がないためである。
この検出は、`.gitleaksignore` に `<パス>:sensitive-file:0` の 1 行を書いて逃がす。`<パス>` は、リポジトリの直下からのファイルの場所である。
追跡してよい見本のファイルなら、名前の末尾を `.example` などにする。この規則は、末尾が `.example`・`.sample`・`.template`・`.dist`・`.pub` の名前を検出しない。

`--no-verify` と `core.hooksPath` の上書きで検査を省かない。Claude Code のセッションでは、セッションのフックがこれらの指定を止める。

### gitleaks がないとき

全体のフックは、gitleaks を PATH で探し、なければ Homebrew などの既定の場所を探す。見つからなければ、
導入の方法を出力し、コミットと push を止める。通すと、検査が実行されていないことに誰も気づかないためである。
gitleaks を導入する(`brew install gitleaks`)か、導入できないマシンでは `--unregister` で登録を削除する。検査をしないフック名は、gitleaks がなくても実行される。

### 検査の時間

小さな差分では、コミットごとに 0.5〜2 秒かかる。差分が大きいほど長くなる。作業用のサーバーで測った中央値は、1 MB の差分で約 4 秒、10 MB の差分で約 38 秒であった。負荷の高いときは、この 2〜4 倍かかることがある。
push の検査の範囲は、まだ push 先のリモートにないコミットである。push 先のリモートの枝から到達できるコミットは検査しない。ほかのリモートにあるコミットは検査する。
新しい枝の最初の push は、push 先のリモートにないコミットをすべて検査するため、長くなることがある。同じサーバーで測った中央値は、100 コミット(合計 1 MB)の新しい枝で約 3 秒であった。
URL を直接指定した push では、push 先にあるコミットを手元の記録から判定できない。そのため、新しい枝では、枝の全部のコミットを検査する。
`pushurl` を設定したリモートへの push も、同じ理由で、push 先のリモートの枝を除かずに検査する。
時間がかかっても、時間切れで通すことはしない。

### セッションのフックが止めるもの

- `git commit` の `--no-verify` と `-n`、`git push`・`merge`・`am`・`pull`・`rebase` の `--no-verify`。`git push -n` は `--dry-run` であり、止めない。
- これらのコマンドに付けた `core.hooksPath` の上書きと、検査を無効にする `git config` の書き込み(全体の設定への書き込みと削除、
  リポジトリの設定からの削除、値が `/dev/null` か空のもの)。リポジトリの設定への書き込みは、値が `/dev/null` でも空でもなければ止めない。
- 秘密を入れる慣習の名前のファイル(環境変数のファイル、鍵、認証情報の型。`.example` などの見本は除く)を、
  `cat` や `grep` などで表示するコマンド。名前を glob で書いた形(`cat .env*`)も止める。
  コマンドを書かずに、コマンド置換の中の入力のリダイレクトで読む形(`"$(< .env)"`)も止める。
- 環境変数の全体を出力するコマンド。引数のない `env`・`printenv`・`export`・`set`、名前の指定のない `declare`・`typeset`(引数なし、`-p`、`-x`)、
  `/proc/self/environ` と `/proc/<数字>/environ` の表示である。
- 包んだ形も、同じように判定する。`bash -c` の文字列の中、`&&` でつないだ 2 つ目のコマンド、二重引用符の中のコマンド置換(`"$(cat .env)"`)などである。
  ヒアドキュメントの本文は判定しない。

止められたときは、値を表示せずに済む方法を使う。

```bash
python3 ~/.claude/hooks/secret-guard.py names ./.env   # 変数の名前だけを出力する
set -a; . ./.env; set +a; <コマンド>                     # 値を表示せずに、コマンドに渡す
```

残るリスクは次のとおりである。フックはコマンドの文字列を調べるだけで、安全の境界ではない。次の形は、止まらずに通る。

- Read の道具でファイルを開く操作は、対象にしていない。Edit の前に Read が要るためである。
- 名前を判定できない形の表示は通る。変数で渡した名前(`cat "$f"`)、ディレクトリを再帰的に読む検索(`grep -r`)、
  ふつうの名前にも当たる glob(`cat *`・`cat .*`)、名前の一部だけを書いた glob(`cat cred*`)、波かっこで書いた名前(`cat .{env,envrc}`)である。
- 表示するコマンドの一覧にないコマンドを通した表示は通る。`while read` で 1 行ずつ出力する形、`xargs cat`、`tee < 名前`、
  `docker compose config`、別の名前に写したファイルの表示である。
- コンテナとプロセスの設定を表示するコマンドは止められない。該当するのは、`docker inspect`、`docker exec <コンテナ> env`、`ps` である。
- マージコミットで足した内容は、コミットの前には検査するが、push の前の全体のフックでは検査しない。gitleaks が読む差分に、マージコミットの差分が含まれないためである。
- エディタやスクリプトの中からの表示は通る(`python3 -c` でファイルを開く形、スクリプトのファイルの中のコマンド)。
  環境変数の値を名前で 1 つずつ出力する形(`echo "$NAME"`)も通る。
- 引用符のない区切りの語で始めたヒアドキュメントの本文の中のコマンド置換は通る。本文を判定しないためである。
- シェルに渡すヒアドキュメントの本文は通る(`bash <<'EOF'`、`ssh <ホスト> bash -s <<'EOF'`)。本文を判定しないためである。
- 鍵などの型の末尾を、文字の集合で書いた glob(`cat *.p[e]m`)は通る。
- 読み取り専用の変数の一覧(`readonly -p`・`declare -r`)は通る。
- 配列の代入と `[[ ]]` のかっこの中に書いたバッククォートのコマンド置換、`[[ ]]` の中のコマンド置換のさらに中のかっこ、二重引用符の中のコマンド置換に書いた case の本体は、判定しない。
- git の履歴の表示のうち、`-p` をほかのオプションと束ねた `git log -5p -- 名前` と、`git stash show -p` は通る。
- 検査を省く形のうち、次のものは通る。git の別名に入れた `--no-verify`、別の単純なコマンドで export した `GIT_CONFIG_GLOBAL`、
  `git config --global --remove-section core` と `git config --global --edit` である。
- `git remote set-url` でリモートの URL を別のリポジトリに変えたあとの push では、全体のフックは、前の URL から取得した追跡の枝にあるコミットを検査しない。URL を変えたことを、手元の記録から判定できないためである。`url.<base>.pushInsteadOf` で push の URL だけを別のリポジトリに変えたリモートでも、同じである。
- リポジトリの設定の `core.hooksPath` への書き込みは、値がリポジトリの外の場所でも通る(`git config core.hooksPath /tmp/empty`)。
  止めるのは、値が `/dev/null` か空のときだけである。
- `.gitleaks.toml` に標準の規則を読み込む指定(`[extend]` の `useDefault = true`)がないリポジトリでは、全体のフックは警告を出力するだけである。
  検査は、標準の規則なしで実行される。
- フック自体が失敗したときは、コマンドを止めない。フックの不具合で、全セッションの作業が止まることを避けるためである。

### 適用の前に確かめること

全体のフックを有効にすると、そのマシンの全リポジトリのコミットと push に検査が実行される。有効にする前に、既存の作業ツリーで、
まだ push していないコミットとステージした差分を、同じ設定で検査する(`./scripts/scan-before-global-hooks.sh ~/working`。出力は、規則の名前と件数だけである)。
push 先は、枝の追跡先のリモートとし、なければ origin とする。リモートのない作業ツリーでは、直近の 50 コミットだけを検査する。検出があれば、有効にする前に、
全体の規則の誤りか、そのリポジトリに固有の誤検出か、実際の値かを分ける。固有の誤検出は、そのリポジトリの中で逃がす。
全体の検査の設定には、特定のリポジトリの名前や場所を書かない。
