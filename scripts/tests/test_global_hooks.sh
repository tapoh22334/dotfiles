#!/usr/bin/env bash
# 全体のフック(global-githooks/)、導入のスクリプト(scripts/setup-global-hooks.sh)、
# このリポジトリの .githooks からの呼び出しの回帰テストである。
# 受入シナリオ(value/002-global-secret-hooks/acceptance/global-hooks.feature)の AC の番号を、各件の名前の先頭に書く。
#
# 一時の HOME、一時の全体の設定、一時のリポジトリだけを使う。利用者の設定と、このリポジトリの設定は変えない。
# 試験用の秘密の値(検査が検出する形の作り物の値)は、ファイルに書かず、実行のときに組み立てる。
#
# 本物の gitleaks があればそれを使い、なければ代わりのスクリプト(fake-gitleaks.sh)を使う。
#   SECRET_HOOKS_TEST_REQUIRE_REAL=1  本物の gitleaks がなければ、失敗で終える(受入で使う)
#   SECRET_HOOKS_TEST_FORCE_FAKE=1    本物の gitleaks があっても、代わりのスクリプトを使う(CI と同じ条件を再現する)
# 本物の gitleaks が要る件は、代わりのスクリプトのときに skip と出力し、実行しない。
# shellcheck disable=SC2030,SC2031  # PATH は、件ごとに、かっこの中か 1 つのコマンドだけで変える
# shellcheck disable=SC2319  # 条件([ … ] と &&)の結果を、次の行の verdict に $? で渡す書き方を、全体で使う
# pipefail は付けない。「コマンド | grep -q」の結果を、grep の結果だけで判定するためである
set -u

HERE=$(cd "$(dirname "$0")" && pwd)
REPO=$(cd "$HERE/../.." && pwd)
G="$REPO/global-githooks"
SETUP="$REPO/scripts/setup-global-hooks.sh"
FAKE="$HERE/fake-gitleaks.sh"
PASSTHROUGH="commit-msg prepare-commit-msg post-commit post-checkout post-merge post-rewrite pre-rebase pre-merge-commit applypatch-msg pre-applypatch post-applypatch pre-auto-gc pre-receive update post-receive post-update push-to-checkout sendemail-validate"
INSTALL_HINT='brew install gitleaks'

unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE GIT_CONFIG_COUNT GIT_CONFIG_PARAMETERS SECRET_GUARD_NO_CHAIN SECRET_GUARD_CHAINED

TMP=$(cd "$(mktemp -d)" && pwd -P)
trap 'chmod -R u+rwx "$TMP" 2>/dev/null; rm -rf "$TMP"' EXIT

export HOME="$TMP/home"
export TMPDIR="$TMP/hooktmp"
mkdir -p "$HOME" "$TMPDIR"
export GIT_CONFIG_GLOBAL="$HOME/.gitconfig" GIT_CONFIG_NOSYSTEM=1
export GIT_AUTHOR_NAME=test GIT_AUTHOR_EMAIL=test@example.com
export GIT_COMMITTER_NAME=test GIT_COMMITTER_EMAIL=test@example.com
LOCALCFG="$HOME/.gitconfig.local"
printf '[include]\n\tpath = ~/.gitconfig.local\n[init]\n\tdefaultBranch = main\n' >"$GIT_CONFIG_GLOBAL"
printf '[alias]\n\tst = status\n' >"$LOCALCFG"

OUT="$TMP/out"
ERR="$TMP/err"
pass=0
fail=0
skip=0
ok() { pass=$((pass + 1)); echo "ok   $1"; }
ng() { fail=$((fail + 1)); echo "FAIL $1 ($2)"; }
verdict() { # $1 = 件の名前, $2 = 条件の終了コード, $3 = 失敗のときの理由
  if [ "$2" -eq 0 ]; then ok "$1"; else ng "$1" "$3"; fi
}
need_real() { # $1 = 件の名前。本物の gitleaks が要る件を、代わりのスクリプトのときに飛ばす
  [ "$MODE" = real ] && return 0
  skip=$((skip + 1))
  echo "skip $1 (本物の gitleaks が要る)"
  return 1
}

# --- gitleaks を選ぶ ---
ORIG_PATH=$PATH
real=""
if [ "${SECRET_HOOKS_TEST_FORCE_FAKE:-}" != 1 ]; then
  real=$(command -v gitleaks 2>/dev/null || true)
  if [ -z "$real" ]; then
    for d in /home/linuxbrew/.linuxbrew/bin /opt/homebrew/bin /usr/local/bin; do
      if [ -x "$d/gitleaks" ]; then real="$d/gitleaks"; break; fi
    done
  fi
fi
if [ "${SECRET_HOOKS_TEST_REQUIRE_REAL:-}" = 1 ] && [ -z "$real" ]; then
  echo "本物の gitleaks が要る指定であるが、本物の gitleaks を使えない" >&2
  exit 1
fi

# gitleaks のない PATH を作る。gitleaks と同じ場所にある git などは、gitleaks を除いた写しの場所から使う
CLEAN_PATH=""
n=0
old_ifs=$IFS
IFS=:
for d in $ORIG_PATH; do
  [ -n "$d" ] || continue
  if [ -e "$d/gitleaks" ]; then
    n=$((n + 1))
    shadow="$TMP/shadow/$n"
    mkdir -p "$shadow"
    ln -s "$d"/* "$shadow"/ 2>/dev/null
    rm -f "$shadow/gitleaks"
    d=$shadow
  fi
  CLEAN_PATH="${CLEAN_PATH:+$CLEAN_PATH:}$d"
done
IFS=$old_ifs

# 試験が使う gitleaks は、引数を 1 行で記録してから検査する
GLBIN="$TMP/glbin"
mkdir -p "$GLBIN"
GL="$TMP/gitleaks-args.log"
export SECRET_HOOKS_TEST_ARGS_LOG="$GL"
if [ -n "$real" ]; then
  MODE=real
  cat >"$GLBIN/gitleaks" <<EOF
#!/usr/bin/env bash
if [ -n "\${SECRET_HOOKS_TEST_ARGS_LOG:-}" ]; then printf '%s\n' "\$*" >>"\$SECRET_HOOKS_TEST_ARGS_LOG"; fi
exec "$real" "\$@"
EOF
  chmod +x "$GLBIN/gitleaks"
  echo "gitleaks: 本物を使う($("$real" version 2>&1 | head -1))"
else
  MODE=fake
  ln -s "$FAKE" "$GLBIN/gitleaks"
  echo "gitleaks: 代わりのスクリプトを使う(scripts/tests/fake-gitleaks.sh)"
fi
MODE_LINE_PRINTED=1
export PATH="$GLBIN:$CLEAN_PATH"

# 試験用の秘密の値を、実行のときに組み立てる。代わりのスクリプトは、同じ文字列を印として扱う
prefix=ghp
SECRET="${prefix}_$(head -c 4000 /dev/urandom | LC_ALL=C tr -dc 'A-Za-z0-9' | head -c 36)"
export SECRET_HOOKS_TEST_MARK="$SECRET"
SECRET_LINE="token = \"$SECRET\""

# --- 道具 ---
nohook() { git -c core.hooksPath=/dev/null "$@"; } # 試験の準備で、フックを実行せずに git を実行する
new_repo() { # $1 = 場所。最初のコミットを 1 つ持つリポジトリを作る
  git init -q "$1" && mkdir -p "$1/.git/hooks" && printf 'base\n' >"$1/base.txt" &&
    git -C "$1" add base.txt && nohook -C "$1" commit -qm base
}
new_remote() { # $1 = リポジトリ, $2 = リモートの場所。main を push しておく
  git init -q --bare "$2" && git -C "$1" remote add origin "$2" && nohook -C "$1" push -q origin main
}
count() { git -C "$1" rev-list --count HEAD; }
try_commit() { # $1 = リポジトリ, $2 = ファイル, $3 = 内容。出力は $OUT と $ERR に残る
  mkdir -p "$(dirname "$1/$2")"
  printf '%s\n' "$3" >"$1/$2"
  git -C "$1" add -f -- "$2"
  git -C "$1" commit -qm "add $2" >"$OUT" 2>"$ERR"
}
unstage() { git -C "$1" reset -q HEAD -- "$2"; rm -f "$1/$2"; }
prep_commit() { # $1 = リポジトリ, $2 = ファイル, $3 = 内容。フックを実行せずに、そのファイルだけをコミットする
  mkdir -p "$(dirname "$1/$2")"
  printf '%s\n' "$3" >"$1/$2"
  git -C "$1" add -f -- "$2" && nohook -C "$1" commit -qm "prep $2" -- "$2"
}
reg() { git config --file "$LOCALCFG" core.hooksPath "$1"; }
unreg() { git config --file "$LOCALCFG" --unset-all core.hooksPath 2>/dev/null; return 0; }
registered() { git config --file "$LOCALCFG" --get core.hooksPath; }
gl_reset() { : >"$GL"; }
gl_n() { wc -l <"$GL" | tr -d ' '; }
gl_count() { grep -c -F -- "$1" "$GL" || true; }
gl_has() { grep -q -F -- "$1" "$GL"; }
sum() { cksum <"$1"; }
no_secret() { ! grep -q -F -- "$SECRET" "$OUT" "$ERR"; }
escapes_in_order() { # $1 = ファイル。逃がし方が、行の末尾の印、.gitleaksignore、allowlist の順に出る
  local a b c
  a=$(grep -n -m1 -F 'gitleaks:allow' "$1" | cut -d: -f1)
  b=$(grep -n -m1 -F '.gitleaksignore' "$1" | cut -d: -f1)
  c=$(grep -n -m1 -F 'allowlist' "$1" | cut -d: -f1)
  [ -n "$a" ] && [ -n "$b" ] && [ -n "$c" ] && [ "$a" -le "$b" ] && [ "$b" -le "$c" ] &&
    [ "$(grep -c -F 'gitleaks:allow' "$1")" -ge 1 ]
}

# 実行の記録を残す、リポジトリ自身のフックを作る
REC="$TMP/rec"
mkdir -p "$REC"
mk_rec() { # $1 = 場所, $2 = 終了コード(省略すると 0)
  mkdir -p "$(dirname "$1")"
  cat >"$1" <<EOF
#!/usr/bin/env bash
n=\$(basename "\$0")
{
  printf 'run argc=%s chained=%s args=' "\$#" "\${SECRET_GUARD_CHAINED:-}"
  if [ \$# -gt 0 ]; then printf '[%s]' "\$@"; fi
  printf '\n'
} >>"$REC/\$n.log"
cat >"$REC/\$n.stdin"
exit ${2:-0}
EOF
  chmod +x "$1"
}
rec_reset() { rm -f "${REC:?}"/*; }
rec_n() { if [ -f "$REC/$1.log" ]; then grep -c '^run' "$REC/$1.log" || true; else echo 0; fi; }

# 全体のフックを包み、呼ばれたときの環境変数・引数・標準入力を記録する
GW="$TMP/gwrap"
GWLOG="$TMP/gwrap.log"
mkdir -p "$GW"
for n in pre-commit pre-push; do
  cat >"$GW/$n" <<EOF
#!/usr/bin/env bash
n=\$(basename "\$0")
in=\$(mktemp "$TMP/gwin.XXXXXX")
cat >"\$in"
{
  printf 'global %s no_chain=%s args=' "\$n" "\${SECRET_GUARD_NO_CHAIN:-}"
  if [ \$# -gt 0 ]; then printf '[%s]' "\$@"; fi
  printf '\n'
} >>"$GWLOG"
cp "\$in" "$TMP/gwrap.\$n.stdin"
"$G/\$n" "\$@" <"\$in"
rc=\$?
rm -f "\$in"
exit \$rc
EOF
  chmod +x "$GW/$n"
done

# AI のレビューの代わりの処理である
CLAUDEBIN="$TMP/claudebin"
mkdir -p "$CLAUDEBIN"
cat >"$CLAUDEBIN/claude" <<EOF
#!/usr/bin/env bash
cat >/dev/null
printf 'claude\n' >>"$GWLOG"
echo PASS
EOF
chmod +x "$CLAUDEBIN/claude"

# 導入のスクリプトを引数なしで実行する件は、このリポジトリの写し(一時のリポジトリ)から実行する。
# 引数なしの実行は、実行した clone の主の作業ツリーを登録するためである。
DOT="$TMP/dot"
git init -q "$DOT"
mkdir -p "$DOT/scripts" "$DOT/config/git"
cp -RP "$G" "$DOT/global-githooks" 2>/dev/null
cp "$SETUP" "$DOT/scripts/" 2>/dev/null
cp "$REPO/config/git/.gitconfig" "$DOT/config/git/"
git -C "$DOT" add -A && nohook -C "$DOT" commit -qm dot
DOT_SETUP="$DOT/scripts/setup-global-hooks.sh"

# gitleaks が見つからない場合と、PATH 以外の場所で見つかる場合の件は、探す場所の一覧の行を
# 一時の場所に書き換えた写しを使う(決まった場所に本物の gitleaks があるマシンでも成り立つようにする)。
NG="$TMP/ng"
DIRS="$TMP/dirs"
mkdir -p "$DIRS/1" "$DIRS/2" "$DIRS/3" "$DIRS/4" "$DIRS/5"
git init -q "$NG"
mkdir -p "$NG/scripts"
cp -RP "$G" "$NG/global-githooks" 2>/dev/null
cp "$SETUP" "$NG/scripts/" 2>/dev/null
IMPL=$(readlink "$G/pre-commit" 2>/dev/null || true)
dirs_line="GITLEAKS_FALLBACK_DIRS=\"$DIRS/1:$DIRS/2:$DIRS/3:$DIRS/4:$DIRS/5\""
rewrite_rc=0
for f in "$NG/global-githooks/${IMPL:-none}" "$NG/scripts/setup-global-hooks.sh"; do
  if [ -f "$f" ] && [ "$(grep -c '^GITLEAKS_FALLBACK_DIRS=' "$f")" = 1 ]; then
    sed "s|^GITLEAKS_FALLBACK_DIRS=.*|$dirs_line|" "$f" >"$f.new" && cat "$f.new" >"$f" && rm -f "$f.new"
    grep -q -x -F -- "$dirs_line" "$f" || rewrite_rc=1
  else
    rewrite_rc=1
  fi
done
git -C "$NG" add -A && nohook -C "$NG" commit -qm ng
NGH="$NG/global-githooks"
NG_SETUP="$NG/scripts/setup-global-hooks.sh"

global_toml_sum=$(sum "$G/gitleaks.toml")

# === AC-1・AC-2 新しく clone したリポジトリ ===
reg "$G"
new_repo "$TMP/src1"
git clone -q --bare "$TMP/src1" "$TMP/origin1.git"
git clone -q "$TMP/origin1.git" "$TMP/c1"
r="$TMP/c1"
before=$(count "$r")
gl_reset
try_commit "$r" notes.txt "$SECRET_LINE"
rc=$?
[ "$rc" -ne 0 ] && [ "$(count "$r")" = "$before" ] && [ ! -e "$r/.gitleaks.toml" ] &&
  ! git -C "$r" config --local --get core.hooksPath >/dev/null
verdict "AC-1 新しく clone したリポジトリで、試験用の秘密の値を含むコミットが、設定なしで止まる" $? "exit=$rc"
gl_has "--config $G/gitleaks.toml"
verdict "AC-1 検査に、全体の検査の設定が使われる" $? "記録に全体の検査の設定がない"
[ "$(gl_n)" -ge 1 ] && ! grep -q -v -- '--redact' "$GL"
verdict "AC-1 gitleaks は、--redact を付けて実行される" $? "--redact のない実行がある"
grep -q -F 'pre-commit' "$ERR" && escapes_in_order "$ERR"
verdict "AC-1 標準エラーに、止めたフックの名前と、誤検出の逃がし方が決めた順に出る" $? "名前か逃がし方がない"
grep -q -F 'useDefault = true' "$ERR"
verdict "AC-1 .gitleaks.toml を新しく作る方法に、標準の規則を読み込む指定が添えてある" $? "指定がない"
no_secret
verdict "AC-1 止めたときの出力に、試験用の秘密の値の文字列がない" $? "値が出力にある"
if need_real "AC-1 秘密を入れる慣習の名前のファイルをステージしたコミットも止まる"; then
  git clone -q "$TMP/origin1.git" "$TMP/c1b"
  try_commit "$TMP/c1b" .env "NAME=value"
  rc=$?
  [ "$rc" -ne 0 ] && [ "$(count "$TMP/c1b")" = "$before" ]
  verdict "AC-1 秘密を入れる慣習の名前のファイルをステージしたコミットも止まる" $? "exit=$rc"
fi

git -C "$r" reset -q HEAD -- notes.txt
try_commit "$r" other.txt "hello"
rc=$?
[ "$rc" -eq 0 ] && [ "$(count "$r")" = "$((before + 1))" ]
verdict "AC-2 値を含むファイルをステージから外すと、同じリポジトリでコミットができる" $? "exit=$rc"
! git -C "$r" show --name-only --format= HEAD | grep -q -x 'notes.txt'
verdict "AC-2 増えたコミットに、試験用の秘密の値を書いたファイルは含まれない" $? "ファイルが含まれる"

# === AC-3 全体の検査の設定の、名前の規則 ===
SENSITIVE_NAMES=".env .env.local .env_file .envrc .credentials.json credentials .git-credentials id_rsa id_ed25519 server.pem private.key cert.p12 prod.tfvars cloudflare.ini .netrc .pgpass .secrets/token sub/.env"
SAMPLE_NAMES=".env.example .env.sample .env.template .env.dist id_rsa.pub"
n1="AC-3 秘密を入れる慣習の名前のファイルは、どれもコミットが止まる"
n2="AC-3 末尾が 5 つのどれかである名前のファイルは、どれもコミットが通る"
n3="AC-3 内部のアドレスとメールアドレスを書いたファイルのコミットは通る"
if need_real "$n1"; then
  r="$TMP/a3"
  new_repo "$r"
  bad=""
  for name in $SENSITIVE_NAMES; do
    if try_commit "$r" "$name" "NAME=value"; then bad="$bad $name"; else unstage "$r" "$name"; fi
  done
  [ -z "$bad" ]
  verdict "$n1" $? "通った名前:$bad"
fi
if need_real "$n2"; then
  bad=""
  for name in $SAMPLE_NAMES; do
    try_commit "$r" "$name" "NAME=value" || { bad="$bad $name"; unstage "$r" "$name"; }
  done
  [ -z "$bad" ]
  verdict "$n2" $? "止まった名前:$bad"
fi
if need_real "$n3"; then
  try_commit "$r" hosts.txt "$(printf 'address %s.%s.%s.%s\ncontact someone@example.com' 192 168 10 20)"
  rc=$?
  verdict "$n3" "$rc" "exit=$rc"
fi

# === AC-4 秘密の値を含まない変更 ===
r="$TMP/a4"
new_repo "$r"
new_remote "$r" "$TMP/a4.git"
gl_reset
try_commit "$r" f1.txt "one"
rc1=$?
n_commit=$(gl_n)
n_staged=$(gl_count '--pre-commit --staged')
remote_sha=$(git -C "$r" rev-parse origin/main)
local_sha=$(git -C "$r" rev-parse HEAD)
gl_reset
git -C "$r" push -q origin main >"$OUT" 2>"$ERR"
rc2=$?
[ "$rc1" -eq 0 ] && [ "$rc2" -eq 0 ]
verdict "AC-4 秘密の値を含まない変更は、コミットも push も終了コード 0 で終わる" $? "commit=$rc1 push=$rc2"
[ "$n_commit" = 1 ] && [ "$n_staged" = 1 ]
verdict "AC-4 コミットでは検査が 1 回だけ実行され、commit-msg の名前では実行されない" $? "検査の回数=$n_commit"
[ "$(gl_n)" = 1 ] && gl_has "--log-opts=$remote_sha..$local_sha --not --remotes=origin --redact"
verdict "AC-4 既にある枝への push の検査の範囲は、リモートの側の ID から手元の ID までのうち、push 先のリモートの枝から到達できないコミットである" $? "範囲が違う"
git -C "$r" checkout -q -b feat
try_commit "$r" f2.txt "two"
local_sha=$(git -C "$r" rev-parse HEAD)
gl_reset
git -C "$r" push -q origin feat >"$OUT" 2>"$ERR"
rc=$?
[ "$rc" -eq 0 ] && [ "$(gl_n)" = 1 ] && gl_has "--log-opts=$local_sha --not --remotes=origin --redact"
verdict "AC-4 新しい枝の最初の push の検査の範囲は、push 先のリモートの枝から到達できないコミットである" $? "exit=$rc"
# リモートの枝が、手元にないコミットまで進んでいる(別の clone が push した)ときの、取得しない push
git clone -q "$TMP/a4.git" "$TMP/a4b" >/dev/null 2>&1
git -C "$TMP/a4b" checkout -q feat >/dev/null 2>&1
printf 'nine\n' >"$TMP/a4b/f9.txt"
git -C "$TMP/a4b" add f9.txt
git -C "$TMP/a4b" -c user.name=other -c user.email=other@example.com commit -q -m other >/dev/null 2>&1
git -C "$TMP/a4b" push -q origin feat >/dev/null 2>&1
try_commit "$r" f3.txt "three"
local_sha=$(git -C "$r" rev-parse HEAD)
gl_reset
git -C "$r" push -q --force origin feat >"$OUT" 2>"$ERR"
rc=$?
[ "$rc" -eq 0 ] && [ "$(gl_n)" = 1 ] && gl_has "--log-opts=$local_sha --not --remotes=origin --redact"
verdict "AC-4 リモートの側のコミットが手元にない push は、新しい枝と同じ範囲で検査される" $? "exit=$rc"
# push 先のリモートに既にあるコミット(既定の枝をマージした枝)は、検査の範囲に入らない
r="$TMP/a4m"
new_repo "$r"
new_remote "$r" "$TMP/a4m.git"
git -C "$r" checkout -q -b feat
prep_commit "$r" f1.txt "one"
nohook -C "$r" push -q origin feat
git -C "$r" checkout -q main
prep_commit "$r" onremote.txt "$SECRET_LINE"
nohook -C "$r" push -q origin main
git -C "$r" checkout -q feat
nohook -C "$r" merge -q --no-edit main >/dev/null 2>&1
prep_commit "$r" f2.txt "two"
remote_sha=$(git -C "$r" rev-parse origin/feat)
local_sha=$(git -C "$r" rev-parse HEAD)
gl_reset
git -C "$r" push -q origin feat >"$OUT" 2>"$ERR"
rc=$?
[ "$rc" -eq 0 ] && [ "$(gl_n)" = 1 ] && gl_has "--log-opts=--remerge-diff $remote_sha..$local_sha --not --remotes=origin --redact" &&
  [ "$(git -C "$r" rev-parse origin/feat)" = "$local_sha" ]
verdict "AC-4 push 先のリモートに既にあるコミットをマージした枝の push は、そのコミットを検査せず、終了コード 0 で終わる" $? "exit=$rc"
git -C "$r" checkout -q -b feat2 main
prep_commit "$r" f3.txt "three"
git -C "$r" push -q origin feat2 >"$OUT" 2>"$ERR"
rc=$?
verdict "AC-4 push 先のリモートに既にあるコミットの上に作った新しい枝の最初の push は、終了コード 0 で終わる" "$rc" "exit=$rc"
# 競合の解消で、push 先に既にある側の行を残したマージも、その行を追加した内容として扱わない
r="$TMP/a4k"
new_repo "$r"
new_remote "$r" "$TMP/a4k.git"
git -C "$r" checkout -q -b feat
prep_commit "$r" base.txt "ours"
git -C "$r" checkout -q main
prep_commit "$r" base.txt "$SECRET_LINE"
nohook -C "$r" push -q origin main
git -C "$r" checkout -q feat
nohook -C "$r" merge -q main >/dev/null 2>&1
mrc=$?
printf '%s\n' "$SECRET_LINE" >"$r/base.txt"
git -C "$r" add base.txt
nohook -C "$r" commit -qm merged
git -C "$r" push -q origin feat >"$OUT" 2>"$ERR"
rc=$?
[ "$mrc" -ne 0 ] && [ "$rc" -eq 0 ]
verdict "AC-4 競合の解消で、push 先のリモートに既にある側の行を残したマージの push は、終了コード 0 で終わる" $? "merge=$mrc exit=$rc"

# === AC-5 gitleaks がどの場所にもない ===
[ "$rewrite_rc" -eq 0 ]
verdict "AC-5 探す場所の一覧の行の書き換えが、フックと導入のスクリプトの写しに 1 か所ずつ適用された" $? "書き換えられなかった"
reg "$NGH"
r="$TMP/a5"
new_repo "$r"
new_remote "$r" "$TMP/a5.git"
mk_rec "$r/.git/hooks/pre-commit"
mk_rec "$r/.git/hooks/pre-push"
rec_reset
printf 'x\n' >"$r/x.txt"
git -C "$r" add x.txt
before=$(count "$r")
PATH="$CLEAN_PATH" git -C "$r" commit -qm x >"$OUT" 2>"$ERR"
rc=$?
(cd "$r" && PATH="$CLEAN_PATH" "$NGH/pre-commit" </dev/null >"$OUT.d" 2>"$ERR.d")
rcd=$?
[ "$rc" -ne 0 ] && [ "$(count "$r")" = "$before" ] && [ "$rcd" -eq 1 ] && grep -q -F "$INSTALL_HINT" "$ERR.d"
verdict "AC-5 gitleaks がどの場所にもないと、pre-commit は導入の方法を出力し、終了コード 1 で終わる" $? "commit=$rc hook=$rcd"
prep_commit "$r" y.txt "y"
line="refs/heads/main $(git -C "$r" rev-parse HEAD) refs/heads/main $(git -C "$r" rev-parse origin/main)"
PATH="$CLEAN_PATH" git -C "$r" push -q origin main >"$OUT" 2>"$ERR"
rc=$?
(cd "$r" && printf '%s\n' "$line" | PATH="$CLEAN_PATH" "$NGH/pre-push" origin "$TMP/a5.git" >"$OUT.d" 2>"$ERR.d")
rcd=$?
[ "$rc" -ne 0 ] && [ "$rcd" -eq 1 ] && grep -q -F "$INSTALL_HINT" "$ERR.d" &&
  [ "$(git -C "$r" rev-parse origin/main)" != "$(git -C "$r" rev-parse HEAD)" ]
verdict "AC-5 gitleaks がどの場所にもないと、pre-push は導入の方法を出力し、終了コード 1 で終わる" $? "push=$rc hook=$rcd"
[ "$(rec_n pre-commit)" = 0 ] && [ "$(rec_n pre-push)" = 0 ]
verdict "AC-5 gitleaks がないとき、リポジトリ自身の pre-commit と pre-push は実行されない" $? "実行された"
new_repo "$TMP/a5b"
bad=""
for name in $PASSTHROUGH; do
  (cd "$TMP/a5b" && PATH="$CLEAN_PATH" "$NGH/$name" a b </dev/null >/dev/null 2>&1) || bad="$bad $name"
done
[ -z "$bad" ]
verdict "AC-5 gitleaks がなくても、素通しのフック名 18 のすべてで、終了コード 0 で終わる" $? "0 でない名前:$bad"
PATH="$CLEAN_PATH" "$SETUP" --unregister >"$OUT" 2>"$ERR"
urc=$?
PATH="$CLEAN_PATH" git -C "$r" commit -qm x >"$OUT" 2>"$ERR"
rc=$?
[ "$urc" -eq 0 ] && [ "$rc" -eq 0 ] && [ "$(count "$r")" = "$((before + 2))" ]
verdict "AC-5 導入のスクリプトを --unregister で 1 回実行すると、同じコミットが終了コード 0 で終わる" $? "unregister=$urc commit=$rc"

# === AC-6 検査を通らずに作られたコミットの push ===
reg "$G"
r="$TMP/a6"
new_repo "$r"
new_remote "$r" "$TMP/a6.git"
mk_rec "$r/.git/hooks/pre-push"
rec_reset
git -C "$r" checkout -q -b leak
prep_commit "$r" s.txt "$SECRET_LINE"
git -C "$r" push -q -u origin leak >"$OUT" 2>"$ERR"
rc=$?
[ "$rc" -ne 0 ] && [ -z "$(git -C "$r" ls-remote origin refs/heads/leak)" ]
verdict "AC-6 検査を通らずに作られたコミットが、新しい枝の最初の push で止まり、リモートに枝ができない" $? "exit=$rc"
[ "$(rec_n pre-push)" = 0 ]
verdict "AC-6 検出があるとき、リポジトリ自身の pre-push は実行されない" $? "実行された"
grep -q -F 'pre-push' "$ERR" && escapes_in_order "$ERR"
verdict "AC-6 標準エラーに、止めたフックの名前と、3 つの逃がし方が出る" $? "名前か逃がし方がない"
no_secret
verdict "AC-6 push を止めたときの出力に、試験用の秘密の値の文字列がない" $? "値が出力にある"
printf 'token = removed\n' >"$r/s.txt"
git -C "$r" add s.txt
nohook -C "$r" commit -q --amend -m fixed
git -C "$r" push -q -u origin leak >"$OUT" 2>"$ERR"
rc=$?
[ "$rc" -eq 0 ] && [ "$(rec_n pre-push)" = 1 ]
verdict "AC-6 値を含むコミットを作り直したあとの push は、終了コード 0 で終わる" $? "exit=$rc"
# マージコミットで追加した内容も、push の前に検査する(dotfiles#235)。
# どの場合も、値はマージコミットだけにあり、マージの親のコミットにはない。
merge_repo() { # $1 = リポジトリ。main と feat が分かれ、main だけを push したリポジトリを作る。最後に feat に切り替える
  new_repo "$1"
  new_remote "$1" "$1.git"
  git -C "$1" checkout -q -b feat
  prep_commit "$1" ours.txt "ours"
  git -C "$1" checkout -q main
  prep_commit "$1" theirs.txt "theirs"
  nohook -C "$1" push -q origin main
  git -C "$1" checkout -q feat
}
merge_stopped() { # $1 = リポジトリ, $2 = マージの親の数。push が止まり、枝ができず、出力に値がない
  git -C "$1" push -q origin feat >"$OUT" 2>"$ERR"
  rc=$?
  parents=$(git -C "$1" rev-list --parents --max-count=1 HEAD | wc -w)
  [ "$((parents - 1))" -eq "$2" ] && [ "$rc" -ne 0 ] && [ -z "$(git -C "$1" ls-remote origin refs/heads/feat)" ] &&
    grep -q -F 'pre-push' "$ERR" && no_secret
}
r="$TMP/a6m"
merge_repo "$r"
nohook -C "$r" merge -q --no-commit main >/dev/null 2>&1
printf '%s\n' "$SECRET_LINE" >>"$r/theirs.txt"
git -C "$r" add theirs.txt
nohook -C "$r" commit -qm merged
merge_stopped "$r" 2
verdict "AC-6 競合のないマージのコミットに追加した値は、push で止まり、リモートに枝ができず、出力に値がない" $? "exit=$rc 親の数+1=$parents"
# --remerge-diff のない古い git でも、検査が実行されないまま push が成功することはない。
# git は、フックの PATH の先頭に自身の場所を追加する。そのため、代わりの git を使うときは、フックを直接実行する
OLDGIT="$TMP/oldgit"
mkdir -p "$OLDGIT"
cat >"$OLDGIT/git" <<EOF
#!/usr/bin/env bash
for a in "\$@"; do
  if [ "\$a" = --remerge-diff ]; then
    echo "fatal: unrecognized argument: --remerge-diff" >&2
    exit 128
  fi
done
exec "$(command -v git)" "\$@"
EOF
chmod +x "$OLDGIT/git"
line="refs/heads/feat $(git -C "$r" rev-parse HEAD) refs/heads/feat 0000000000000000000000000000000000000000"
(cd "$r" && printf '%s\n' "$line" | PATH="$OLDGIT:$PATH" "$G/pre-push" origin "$r.git" >"$OUT" 2>"$ERR")
rc=$?
[ "$rc" -ne 0 ] && no_secret
verdict "AC-6 --remerge-diff のない git でも、マージのコミットに追加した値は止まる" $? "exit=$rc"
# git が成功しても、標準エラーに出力があると、gitleaks は検査をやめ、検出なしで終える
NOISYGIT="$TMP/noisygit"
mkdir -p "$NOISYGIT"
sed -e 's/^    echo .*/    echo "warning: test" >\&2/' -e 's/^    exit 128/    break/' "$OLDGIT/git" >"$NOISYGIT/git"
chmod +x "$NOISYGIT/git"
(cd "$r" && printf '%s\n' "$line" | PATH="$NOISYGIT:$PATH" "$G/pre-push" origin "$r.git" >"$OUT" 2>"$ERR")
rc=$?
[ "$rc" -ne 0 ] && no_secret
verdict "AC-6 --remerge-diff で git が標準エラーに出力するときも、マージのコミットに追加した値は止まる" $? "exit=$rc"
# 利用者の設定で、マージの差分の既定の形が変わっていても止まる
git -C "$r" config log.diffMerges off
(cd "$r" && printf '%s\n' "$line" | PATH="$OLDGIT:$PATH" "$G/pre-push" origin "$r.git" >"$OUT" 2>"$ERR")
rc=$?
[ "$rc" -ne 0 ] && no_secret
verdict "AC-6 log.diffMerges の設定があり、--remerge-diff のない git でも、マージのコミットに追加した値は止まる" $? "exit=$rc"
r="$TMP/a6c"
merge_repo "$r"
prep_commit "$r" theirs.txt "conflict"
nohook -C "$r" merge -q main >/dev/null 2>&1
printf '%s\n' "$SECRET_LINE" >"$r/theirs.txt"
git -C "$r" add theirs.txt
nohook -C "$r" commit -qm merged
merge_stopped "$r" 2
verdict "AC-6 競合の解消で追加した値は、push で止まり、リモートに枝ができず、出力に値がない" $? "exit=$rc 親の数+1=$parents"
r="$TMP/a6o"
merge_repo "$r"
git -C "$r" checkout -q -b third main~1
prep_commit "$r" third.txt "third"
git -C "$r" checkout -q feat
nohook -C "$r" merge -q --no-commit main third >/dev/null 2>&1
printf '%s\n' "$SECRET_LINE" >"$r/added.txt"
git -C "$r" add added.txt
nohook -C "$r" commit -qm merged
git -C "$r" config log.diffMerges dense-combined
merge_stopped "$r" 3
verdict "AC-6 親が 3 つのマージのコミットに追加した値は、log.diffMerges の設定があっても、push で止まり、リモートに枝ができず、出力に値がない" $? "exit=$rc 親の数+1=$parents"
# --remerge-diff は、利用者のマージドライバを実行する。ドライバが標準入力を読んでも、残りの枝の行が失われない
r="$TMP/a6s"
new_repo "$r"
printf 'base.txt merge=reader\n' >"$r/.gitattributes"
git -C "$r" add .gitattributes
nohook -C "$r" commit -qm attributes
new_remote "$r" "$r.git"
git -C "$r" config merge.reader.driver 'cat >/dev/null; true'
git -C "$r" checkout -q -b feat
prep_commit "$r" base.txt "ours"
git -C "$r" checkout -q -b zsec main
prep_commit "$r" s.txt "$SECRET_LINE"
git -C "$r" checkout -q main
prep_commit "$r" base.txt "theirs"
nohook -C "$r" push -q origin main
git -C "$r" checkout -q feat
nohook -C "$r" merge -q --no-edit main >/dev/null 2>&1 </dev/null
gl_reset
git -C "$r" push -q origin feat zsec >"$OUT" 2>"$ERR"
rc=$?
[ "$(git -C "$r" rev-list --count --merges feat)" = 1 ] && [ "$rc" -ne 0 ] && [ "$(gl_n)" = 2 ] &&
  [ -z "$(git -C "$r" ls-remote origin refs/heads/zsec)" ]
verdict "AC-6 マージドライバが標準入力を読んでも、同時に push したほかの枝の値は止まる" $? "exit=$rc 検査の回数=$(gl_n)"
# --remerge-diff のない git でも、値のないマージの push は止まらない
r="$TMP/a6old"
merge_repo "$r"
nohook -C "$r" merge -q --no-edit main >/dev/null 2>&1
line="refs/heads/feat $(git -C "$r" rev-parse HEAD) refs/heads/feat 0000000000000000000000000000000000000000"
(cd "$r" && printf '%s\n' "$line" | PATH="$OLDGIT:$PATH" "$G/pre-push" origin "$r.git" >"$OUT" 2>"$ERR")
rc=$?
[ "$(git -C "$r" rev-list --count --merges feat)" = 1 ] && [ "$rc" -eq 0 ]
verdict "AC-6 --remerge-diff のない git でも、値のないマージの push は通る" $? "exit=$rc"

# === AC-6・AC-25 検査を実行できない、または検出を失わせる git の設定(dotfiles#242) ===
# gitleaks は、git が失敗するか標準エラーに出力すると、検査をやめ、検出なしで終える。差分の形や内容を変える設定でも、検出しない。
hard_env=""
hard_setup() { # $1 = リポジトリ, $2 = 条件の名前。設定を書く。環境変数で渡す条件は、hard_env に入れる
  hard_env=""
  case "$2" in
    trace) hard_env="GIT_TRACE=1" ;;
    # 中継のスクリプトを実行する bash 自身が、標準エラーに出力する条件である
    locale) hard_env="LC_ALL=xx_XX.UTF-8" ;;
    xtrace) hard_env="SHELLOPTS=xtrace" ;;
    bash-env) hard_env="BASH_ENV=$TMP/noisy-env" ;;
    textconv-missing) git -C "$1" config diff.conv.textconv /nonexistent/textconv ;;
    textconv-changes) git -C "$1" config diff.conv.textconv 'echo converted; true' ;;
    algorithm) git -C "$1" config diff.algorithm bogus ;;
    order-file) git -C "$1" config diff.orderFile /nonexistent/order ;;
    color-ui) git -C "$1" config color.ui always ;;
    color-diff) git -C "$1" config color.diff always ;;
    big-file) git -C "$1" config core.bigFileThreshold 1 ;;
    show-root) git -C "$1" config log.showRoot false ;;
  esac
}
hard_repo() { # $1 = リポジトリ, $2 = s.dat の内容。push していないコミットが 1 つあるリポジトリを作る
  new_repo "$1"
  prep_commit "$1" .gitattributes '*.dat diff=conv'
  new_remote "$1" "$1.git"
  git -C "$1" checkout -q --orphan feat # 最初のコミットの差分も検査することを、同じ形で確かめる
  prep_commit "$1" s.dat "$2"
}
hard_push() { # $1 = リポジトリ
  # shellcheck disable=SC2086  # 空なら、引数にしない
  env $hard_env git -C "$1" push -q origin feat >"$OUT" 2>"$ERR"
}
echo 'echo noisy >&2' >"$TMP/noisy-env"
HARD="trace locale xtrace bash-env textconv-missing textconv-changes algorithm order-file color-ui color-diff big-file show-root"
for c in $HARD; do
  r="$TMP/h1-$c"
  hard_repo "$r" "$SECRET_LINE"
  hard_setup "$r" "$c"
  hard_push "$r"
  rc=$?
  [ "$rc" -ne 0 ] && [ -z "$(git -C "$r" ls-remote origin refs/heads/feat 2>/dev/null)" ] && no_secret
  verdict "AC-6 値を含む push は、git の設定が検査を妨げる条件($c)でも止まり、出力に値がない" $? "exit=$rc"
  r="$TMP/h0-$c"
  hard_repo "$r" "hello"
  hard_setup "$r" "$c"
  hard_push "$r"
  rc=$?
  if [ "$c" = algorithm ]; then # git log 自体が失敗し、検査を実行できない
    [ "$rc" -ne 0 ] && grep -q -F '検査を実行できなかった' "$ERR" && grep -q -F 'diff.algorithm' "$ERR" && grep -q -F '対処' "$ERR" &&
      ! grep -q -F 'gitleaks:allow' "$ERR"
    verdict "AC-25 git が失敗して検査を実行できない push は、値がなくても止まり、標準エラーに理由と対処が出る" $? "exit=$rc"
  else
    verdict "AC-4 値のない push は、検査を続けられる条件($c)では通る" "$rc" "exit=$rc"
  fi
  # コミットの前の検査でも同じである
  [ "$c" = show-root ] && continue
  r="$TMP/h0-$c"
  before=$(count "$r")
  printf '%s\n' "$SECRET_LINE" >"$r/t.dat"
  git -C "$r" add t.dat >/dev/null 2>&1
  # shellcheck disable=SC2086
  env $hard_env git -C "$r" commit -qm t >"$OUT" 2>"$ERR"
  rc=$?
  [ "$rc" -ne 0 ] && [ "$(count "$r" 2>/dev/null)" = "$before" ] && no_secret
  verdict "AC-1 値を含むコミットは、git の設定が検査を妨げる条件($c)でも止まり、出力に値がない" $? "exit=$rc"
done
# 値がなくても、検査を実行できないコミットは止まる
r="$TMP/h0-algorithm"
printf 'hello\n' >"$r/t.dat"
git -C "$r" add t.dat >/dev/null 2>&1
# この設定では git commit 自体が、フックの前に失敗する。フックを直接実行する
(cd "$r" && "$G/pre-commit" </dev/null >"$OUT" 2>"$ERR")
rc=$?
[ "$rc" -ne 0 ] && grep -q -F '検査を実行できなかった' "$ERR" && grep -q -F 'diff.algorithm' "$ERR"
verdict "AC-25 git が失敗して検査を実行できないコミットは、値がなくても止まり、標準エラーに理由が出る" $? "exit=$rc"
n1="AC-3 diff.noprefix の設定があっても、.secrets/ の下のファイルの push は止まる"
if need_real "$n1"; then
  r="$TMP/h-noprefix"
  new_repo "$r"
  new_remote "$r" "$r.git"
  git -C "$r" checkout -q -b feat
  prep_commit "$r" .secrets/token "NAME=value"
  git -C "$r" config diff.noprefix true
  git -C "$r" push -q origin feat >"$OUT" 2>"$ERR"
  rc=$?
  [ "$rc" -ne 0 ]
  verdict "$n1" $? "exit=$rc"
fi
# リモートを登録していないリポジトリでは、gitleaks が実行する git ls-remote が失敗する。検査の結果に影響しない
r="$TMP/h-noremote"
new_repo "$r"
git init -q --bare "$r.git"
git -C "$r" push -q "$r.git" main >"$OUT" 2>"$ERR"
rc=$?
verdict "AC-4 リモートを登録していないリポジトリからの、URL を直接指定した push は、終了コード 0 で終わる" "$rc" "exit=$rc"
# 中継の git が実行されないと、検査が実行されたかを確かめられない
r="$TMP/h-norelay"
cp -RP "$G" "$TMP/norelay"
rm -rf "$TMP/norelay/scan-git"
new_repo "$r"
new_remote "$r" "$r.git"
prep_commit "$r" f.txt "hello"
git -C "$r" -c core.hooksPath="$TMP/norelay" push -q origin main >"$OUT" 2>"$ERR"
rc=$?
[ "$rc" -ne 0 ] && grep -q -F '検査を実行できなかった' "$ERR"
verdict "AC-25 検査が実行されたことを確かめられない push は、値がなくても止まる" $? "exit=$rc"
# 中継のスクリプトが標準エラーに出力すると、gitleaks は検査をやめる。git の終了コードは 0 である
r="$TMP/h-noisy"
cp -RP "$G" "$TMP/noisy"
{
  echo '#!/usr/bin/env bash'
  echo 'echo noisy >&2'
  tail -n +2 "$G/scan-git/git"
} >"$TMP/noisy/scan-git/git"
new_repo "$r"
new_remote "$r" "$r.git"
prep_commit "$r" f.txt "$SECRET_LINE"
git -C "$r" -c core.hooksPath="$TMP/noisy" push -q origin main >"$OUT" 2>"$ERR"
rc=$?
[ "$rc" -ne 0 ] && grep -q -F '検査を実行できなかった' "$ERR" && no_secret
verdict "AC-25 gitleaks が検査を途中でやめた push は、git が成功していても止まる" $? "exit=$rc"
# フックの場所が相対パスでも、中継の git が実行される。CDPATH があると、cd が場所を出力する
r="$TMP/h-relative"
new_repo "$r"
new_remote "$r" "$r.git"
ln -s "$G" "$r/gh"
prep_commit "$r" f.txt "hello"
CDPATH=. git -C "$r" -c core.hooksPath=gh push -q origin main >"$OUT" 2>"$ERR"
rc=$?
verdict "AC-4 フックの場所を相対パスで登録しても、値のない push は通る" "$rc" "exit=$rc"
# push の行を一時ファイルに書けないとき。書けるファイルの大きさを 1024 バイトに制限し、行の途中で失敗させる
r="$TMP/h-full"
new_repo "$r"
new_remote "$r" "$r.git"
main_sha=$(git -C "$r" rev-parse HEAD)
git -C "$r" checkout -q -b leak
prep_commit "$r" s.txt "$SECRET_LINE"
: >"$TMP/h-full.lines"
for i in 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 17 18 19 20; do
  printf 'refs/heads/b%s %s refs/heads/b%s %s\n' "$i" "$main_sha" "$i" "$main_sha" >>"$TMP/h-full.lines"
done
printf 'refs/heads/leak %s refs/heads/leak %s\n' "$(git -C "$r" rev-parse HEAD)" 0000000000000000000000000000000000000000 >>"$TMP/h-full.lines"
run_limited() ( # 制限は、このサブシェルの中だけで有効である
  cd "$r" || exit 99
  trap '' XFSZ
  SECRET_HOOKS_TEST_ARGS_LOG='' && export SECRET_HOOKS_TEST_ARGS_LOG
  if [ "$1" = limit ]; then ulimit -f 1 || exit 99; fi
  "$G/pre-push" origin "$r.git" <"$TMP/h-full.lines" 2>&1 >/dev/null | cat
  exit "${PIPESTATUS[0]}"
)
run_limited none >/dev/null
rc0=$?
ERR_TXT=$(run_limited limit)
rc=$?
[ "$rc0" -ne 0 ] && [ "$rc0" -ne 99 ] && [ "$rc" -ne 0 ] && [ "$rc" -ne 99 ] && printf '%s\n' "$ERR_TXT" | grep -q -F '検査を実行できなかった'
verdict "AC-25 push の行を一時ファイルに書けないと、push は止まり、標準エラーに理由が出る" $? "制限なし=$rc0 制限あり=$rc"
[ "$(find "$TMPDIR" -name 'secret-guard-*' 2>/dev/null | wc -l | tr -d ' ')" = 0 ]
verdict "AC-26 検査を実行できなかったときも、全体のフックが作った一時ファイルは残らない" $? "残った"

# 別のリモートにだけあるコミットは、push 先にないため、検査する。up と upstream は、名前の先頭が同じリモートである
r="$TMP/a6r"
new_repo "$r"
git init -q --bare "$TMP/a6r-up.git"
git init -q --bare "$TMP/a6r-upstream.git"
git -C "$r" remote add up "$TMP/a6r-up.git"
git -C "$r" remote add upstream "$TMP/a6r-upstream.git"
nohook -C "$r" push -q up main
nohook -C "$r" push -q upstream main
git -C "$r" checkout -q -b leak
prep_commit "$r" s.txt "$SECRET_LINE"
nohook -C "$r" push -q upstream leak
local_sha=$(git -C "$r" rev-parse HEAD)
gl_reset
git -C "$r" push -q up leak >"$OUT" 2>"$ERR"
rc=$?
[ "$rc" -ne 0 ] && [ -z "$(git -C "$r" ls-remote up refs/heads/leak)" ] && [ "$(gl_n)" = 1 ] &&
  gl_has "--log-opts=$local_sha --not --remotes=up --redact"
verdict "AC-6 別のリモートにだけあるコミットは、push 先のリモートへの最初の push で検査され、push が止まる" $? "exit=$rc"
gl_reset
git -C "$r" push -q "$TMP/a6r-up.git" leak >"$OUT" 2>"$ERR"
rc=$?
[ "$rc" -ne 0 ] && [ "$(gl_n)" = 1 ] && gl_has "--log-opts=$local_sha --redact" && ! gl_has "--remotes"
verdict "AC-6 URL を直接指定した新しい枝の push は、除外なしで検査され、ほかのリモートにあるコミットで止まる" $? "exit=$rc"
git -C "$r" config 'remote.u*.url' "$TMP/a6r-up.git"
gl_reset
git -C "$r" push -q 'u*' leak:leak3 >"$OUT" 2>"$ERR"
rc=$?
[ "$rc" -ne 0 ] && [ "$(gl_n)" = 1 ] && gl_has "--log-opts=$local_sha --redact" && ! gl_has "--remotes"
verdict "AC-6 リモートの名前に glob の文字があるときは、除外なしで検査され、ほかのリモートにあるコミットで止まる" $? "exit=$rc"
git -C "$r" config --unset 'remote.u*.url'
# 手で書いた設定の、ほかのリモートの名前の先頭の部分である名前(up と up/fork)。git remote add は、この名前を作らない
git -C "$r" config 'remote.up/fork.url' "$TMP/a6r-upstream.git"
git -C "$r" update-ref refs/remotes/up/fork/leak "$local_sha"
nohook -C "$r" push -q upstream --delete leak
git -C "$r" update-ref -d refs/remotes/upstream/leak
gl_reset
git -C "$r" push -q up leak >"$OUT" 2>"$ERR"
rc=$?
[ "$rc" -ne 0 ] && [ "$(gl_n)" = 1 ] && gl_has "--log-opts=$local_sha --redact" && ! gl_has "--remotes"
verdict "AC-6 push 先のリモートの名前が、ほかのリモートの名前の先頭の部分であるときは、除外なしで検査され、push が止まる" $? "exit=$rc"
git -C "$r" config --unset 'remote.up/fork.url'
git -C "$r" update-ref -d refs/remotes/up/fork/leak
git -C "$r" checkout -q main
prep_commit "$r" c.txt "clean"
remote_sha=$(git -C "$r" rev-parse up/main)
local_sha=$(git -C "$r" rev-parse HEAD)
gl_reset
git -C "$r" push -q "$TMP/a6r-up.git" main >"$OUT" 2>"$ERR"
rc=$?
[ "$rc" -eq 0 ] && [ "$(gl_n)" = 1 ] && gl_has "--log-opts=$remote_sha..$local_sha --redact" && ! gl_has "--remotes"
verdict "AC-4 URL を直接指定した、既にある枝への push の検査の範囲は、リモートの側の ID から手元の ID までである" $? "exit=$rc"
git clone -q "$TMP/a6r-up.git" "$TMP/a6rb" >/dev/null 2>&1
printf 'nine\n' >"$TMP/a6rb/f9.txt"
git -C "$TMP/a6rb" add f9.txt
nohook -C "$TMP/a6rb" commit -q -m other >/dev/null 2>&1
nohook -C "$TMP/a6rb" push -q origin main >/dev/null 2>&1
prep_commit "$r" d.txt "clean2"
local_sha=$(git -C "$r" rev-parse HEAD)
gl_reset
git -C "$r" push -q --force "$TMP/a6r-up.git" main >"$OUT" 2>"$ERR"
rc=$?
[ "$rc" -eq 0 ] && [ "$(gl_n)" = 1 ] && gl_has "--log-opts=$local_sha --redact" && ! gl_has "--remotes"
verdict "AC-4 URL を直接指定し、リモートの側のコミットが手元にない push は、手元の ID から到達できるコミットの全部が検査される" $? "exit=$rc"

# remote.<名前>.pushurl が、取得の URL と別のリポジトリを指すとき。追跡の枝は取得の側の記録であり、push 先にあるコミットを表さない
r="$TMP/a6p"
new_repo "$r"
git init -q --bare "$TMP/a6p-fetch.git"
git init -q --bare "$TMP/a6p-push.git"
git -C "$r" remote add origin "$TMP/a6p-fetch.git"
nohook -C "$r" push -q origin main
git -C "$r" checkout -q -b leak
prep_commit "$r" s.txt "$SECRET_LINE"
nohook -C "$r" push -q origin leak
git -C "$r" config remote.origin.pushurl "$TMP/a6p-push.git"
local_sha=$(git -C "$r" rev-parse HEAD)
gl_reset
git -C "$r" push -q origin leak >"$OUT" 2>"$ERR"
rc=$?
[ "$rc" -ne 0 ] && [ -z "$(git -C "$TMP/a6p-push.git" for-each-ref refs/heads/leak)" ] && [ "$(gl_n)" = 1 ] &&
  gl_has "--log-opts=$local_sha --redact" && ! gl_has "--remotes"
verdict "AC-6 pushurl が取得の URL と別のリポジトリを指すリモートへの push は、除外なしで検査され、追跡の枝にあるコミットで止まる" $? "exit=$rc 検査の回数=$(gl_n)"

# === AC-7 リポジトリ自身のフックがあるリポジトリ ===
r="$TMP/a7"
new_repo "$r"
new_remote "$r" "$TMP/a7.git"
for name in pre-commit commit-msg pre-push; do mk_rec "$r/.git/hooks/$name"; done
rec_reset
gl_reset
try_commit "$r" f.txt "one"
rc1=$?
remote_sha=$(git -C "$r" rev-parse origin/main)
local_sha=$(git -C "$r" rev-parse HEAD)
git -C "$r" push -q origin main >"$OUT" 2>"$ERR"
rc2=$?
[ "$rc1" -eq 0 ] && [ "$rc2" -eq 0 ] && [ "$(gl_count '--pre-commit --staged')" = 1 ] && [ "$(gl_count '--log-opts=')" = 1 ] &&
  [ "$(rec_n pre-commit)" = 1 ] && [ "$(rec_n commit-msg)" = 1 ] && [ "$(rec_n pre-push)" = 1 ]
verdict "AC-7 検査と、リポジトリ自身の pre-commit・commit-msg・pre-push が、それぞれ 1 回ずつ実行される" $? "commit=$rc1 push=$rc2"
grep -q -x -F 'run argc=0 chained=1 args=' "$REC/pre-commit.log" &&
  grep -q -x -F 'run argc=1 chained=1 args=[.git/COMMIT_EDITMSG]' "$REC/commit-msg.log" &&
  grep -q -x -F "run argc=2 chained=1 args=[origin][$TMP/a7.git]" "$REC/pre-push.log"
verdict "AC-7 リポジトリ自身のフックは、git が渡した引数と同じ引数を受け取り、SECRET_GUARD_CHAINED が 1 である" $? "引数か環境変数が違う"
[ "$(cat "$REC/pre-push.stdin" 2>/dev/null)" = "refs/heads/main $local_sha refs/heads/main $remote_sha" ]
verdict "AC-7 リポジトリ自身の pre-push が標準入力から受け取った行は、git が渡した行と同じである" $? "行が違う"
git -C "$r" worktree add -q "$TMP/a7wt" -b wt
n0=$(rec_n pre-commit)
try_commit "$TMP/a7wt" w.txt "w"
rc=$?
[ "$rc" -eq 0 ] && [ "$(rec_n pre-commit)" = "$((n0 + 1))" ]
verdict "AC-7 git worktree で作った作業ツリーでのコミットでも、主のリポジトリの hooks のフックが実行される" $? "exit=$rc"

# === AC-8 素通しのフック名 ===
reg "$NGH"
r="$TMP/a8"
new_repo "$r"
for name in $PASSTHROUGH; do mk_rec "$r/.git/hooks/$name" 5; done
rec_reset
bad=""
for name in $PASSTHROUGH; do
  (cd "$r" && printf 'in-%s\n' "$name" | PATH="$CLEAN_PATH" "$NGH/$name" one "two words" >/dev/null 2>&1)
  rc=$?
  if [ "$rc" -ne 5 ] || ! grep -q -x -F 'run argc=2 chained=1 args=[one][two words]' "$REC/$name.log" 2>/dev/null ||
    [ "$(cat "$REC/$name.stdin" 2>/dev/null)" != "in-$name" ]; then
    bad="$bad $name"
  fi
done
[ -z "$bad" ]
verdict "AC-8 素通しのフック名 18 で、リポジトリ自身のフックが同じ引数と標準入力を受け取り、その終了コードで終わる" $? "違う名前:$bad"
new_repo "$TMP/a8b"
bad=""
for name in $PASSTHROUGH; do
  (cd "$TMP/a8b" && printf 'in\n' | PATH="$CLEAN_PATH" "$NGH/$name" one >/dev/null 2>&1) || bad="$bad $name"
done
[ -z "$bad" ] && [ "$(gl_n)" -ge 0 ]
verdict "AC-8 リポジトリ自身のフックがなければ、素通しのフック名は終了コード 0 で終わる" $? "0 でない名前:$bad"
links=$(cd "$G" && for f in *; do if [ -L "$f" ]; then echo "$f"; fi; done | sort | tr '\n' ' ')
# shellcheck disable=SC2086  # 名前の一覧を、1 つずつの引数に分ける
expected=$(printf '%s\n' pre-commit pre-push $PASSTHROUGH | sort | tr '\n' ' ')
bad=""
for name in $links; do
  if [ ! -x "$G/$name" ] || [ "$(readlink "$G/$name")" != "$IMPL" ]; then bad="$bad $name"; fi
done
[ "$links" = "$expected" ] && [ -z "$bad" ] && [ ! -e "$G/reference-transaction" ] && [ ! -L "$G/reference-transaction" ]
verdict "AC-8 全体のフックのディレクトリには 20 の名前の symlink があり、reference-transaction の名前のファイルはない" $? "名前の一覧が違う"

# === AC-9 検出・失敗・実行できないフック ===
reg "$G"
r="$TMP/a9"
new_repo "$r"
mk_rec "$r/.git/hooks/pre-commit"
rec_reset
try_commit "$r" s.txt "$SECRET_LINE"
rc=$?
[ "$rc" -ne 0 ] && [ "$(rec_n pre-commit)" = 0 ]
verdict "AC-9 検出があるとき、コミットは止まり、リポジトリ自身の pre-commit は実行されない" $? "exit=$rc"
unstage "$r" s.txt
mk_rec "$r/.git/hooks/pre-commit" 3
before=$(count "$r")
printf 'c\n' >"$r/c.txt"
git -C "$r" add c.txt
(cd "$r" && "$G/pre-commit" </dev/null >"$OUT" 2>"$ERR")
rcd=$?
git -C "$r" commit -qm c >"$OUT" 2>"$ERR"
rc=$?
[ "$rcd" -eq 3 ] && [ "$rc" -ne 0 ] && [ "$(count "$r")" = "$before" ]
verdict "AC-9 リポジトリ自身の pre-commit が終了コード 3 を返すと、全体のフックは終了コード 3 で終わり、コミットは止まる" $? "hook=$rcd commit=$rc"
chmod -x "$r/.git/hooks/pre-commit"
rec_reset
git -C "$r" commit -qm c >"$OUT" 2>"$ERR"
rc=$?
[ "$rc" -eq 0 ] && [ "$(rec_n pre-commit)" = 0 ]
verdict "AC-9 実行の権限がないリポジトリ自身の pre-commit は実行されず、コミットは終了コード 0 で終わる" $? "exit=$rc"

# === AC-10・AC-11 このリポジトリの .githooks ===
c="$TMP/a10"
git init -q "$c"
cp -R "$REPO/.githooks" "$c/.githooks"
cp "$REPO/.gitleaks.toml" "$c/.gitleaks.toml"
printf 'base\n' >"$c/base.txt"
git -C "$c" add -A && nohook -C "$c" commit -qm base
git -C "$c" config core.hooksPath .githooks
new_remote "$c" "$TMP/a10.git"
mk_rec "$c/.git/hooks/pre-commit"
mk_rec "$c/.git/hooks/pre-push"
rec_reset
reg "$GW"
: >"$GWLOG"
gl_reset
(PATH="$CLAUDEBIN:$PATH" && try_commit "$c" f.txt "hello")
rc1=$?
[ "$rc1" -eq 0 ] && [ "$(gl_n)" = 2 ] && [ "$(gl_count '--pre-commit --staged')" = 2 ] &&
  [ "$(gl_count '--config .gitleaks.toml')" = 1 ] && [ "$(grep -c '^global pre-commit ' "$GWLOG")" = 1 ]
verdict "AC-10 pre-commit で、全体のフックの検査と、このリポジトリの .gitleaks.toml での検査が、1 回ずつ実行される" $? "exit=$rc1 検査の回数=$(gl_n)"
remote_sha=$(git -C "$c" rev-parse origin/main)
local_sha=$(git -C "$c" rev-parse HEAD)
gl_reset
PATH="$CLAUDEBIN:$PATH" git -C "$c" push -q origin main >"$OUT" 2>"$ERR"
rc2=$?
[ "$rc2" -eq 0 ] && [ "$(gl_n)" = 2 ] && [ "$(gl_count "--log-opts=$remote_sha..$local_sha")" = 2 ] &&
  [ "$(gl_count '--config .gitleaks.toml')" = 1 ] && [ "$(grep -c '^global pre-push ' "$GWLOG")" = 1 ]
verdict "AC-10 pre-push で、全体のフックの検査と、このリポジトリの .gitleaks.toml での検査が、1 回ずつ実行される" $? "exit=$rc2 検査の回数=$(gl_n)"
grep -q '^global pre-commit no_chain=1 ' "$GWLOG" && grep -q '^global pre-push no_chain=1 ' "$GWLOG" &&
  [ "$(rec_n pre-commit)" = 0 ] && [ "$(rec_n pre-push)" = 0 ]
verdict "AC-10 全体のフックは SECRET_GUARD_NO_CHAIN が 1 の状態で呼ばれ、リポジトリ自身のフックを実行しない" $? "環境変数がないか、フックが実行された"
[ "$(cat "$TMP/gwrap.pre-push.stdin" 2>/dev/null)" = "refs/heads/main $local_sha refs/heads/main $remote_sha" ] &&
  [ "$(gl_count "--log-opts=$remote_sha..$local_sha")" = 2 ]
verdict "AC-10 pre-push では、全体のフックとこれまでの検査が、同じ標準入力の行を受け取る" $? "行が違う"
g_at=$(grep -n -m1 '^global pre-push ' "$GWLOG" | cut -d: -f1)
c_at=$(grep -n -m1 '^claude' "$GWLOG" | cut -d: -f1)
[ -n "$g_at" ] && [ -n "$c_at" ] && [ "$g_at" -lt "$c_at" ]
verdict "AC-10 全体のフックは、AI のレビューより前に実行される" $? "順が違うか、どちらかが実行されていない"

old_only() { # $1 = 件の名前。これまでの検査だけが実行され、コミットと push が通ることを確かめる
  local rc1 rc2 n1 n2
  gl_reset
  (PATH="$CLAUDEBIN:$PATH" && try_commit "$c" "f$2.txt" "hello")
  rc1=$?
  n1=$(gl_n)
  gl_reset
  PATH="$CLAUDEBIN:$PATH" git -C "$c" push -q origin main >"$OUT" 2>"$ERR"
  rc2=$?
  n2=$(gl_n)
  [ "$rc1" -eq 0 ] && [ "$rc2" -eq 0 ] && [ "$n1" = 1 ] && [ "$n2" = 1 ]
  verdict "$1" $? "commit=$rc1 push=$rc2 検査の回数=$n1 と $n2"
}
unreg
old_only "AC-11 全体の設定に core.hooksPath がないとき、これまでの検査だけが実行され、コミットと push は終了コード 0 で終わる" 1
mkdir -p "$TMP/emptyhooks"
reg "$TMP/emptyhooks"
old_only "AC-11 登録先に同じ名前の実行できるフックがないとき、これまでの検査だけが実行され、コミットと push は終了コード 0 で終わる" 2
mkdir -p "$TMP/failhooks"
for name in pre-commit pre-push; do
  printf '#!/bin/sh\nexit 7\n' >"$TMP/failhooks/$name"
  chmod +x "$TMP/failhooks/$name"
done
reg "$TMP/failhooks"
: >"$GWLOG"
before=$(count "$c")
(PATH="$CLAUDEBIN:$PATH" && try_commit "$c" f3.txt "hello")
rc1=$?
[ "$(count "$c")" = "$before" ] || rc1=0
unstage "$c" f3.txt
prep_commit "$c" f4.txt "hello"
PATH="$CLAUDEBIN:$PATH" git -C "$c" push -q origin main >"$OUT" 2>"$ERR"
rc2=$?
[ "$rc1" -ne 0 ] && [ "$rc2" -ne 0 ]
verdict "AC-11 全体のフックが 0 でない終了コードを返すと、pre-commit と pre-push は 0 でない終了コードで終わる" $? "commit=$rc1 push=$rc2"
[ "$rc2" -ne 0 ] && ! grep -q '^claude' "$GWLOG"
verdict "AC-11 全体のフックが止めたとき、pre-push は AI のレビューを始めずに終わる" $? "AI のレビューが始まった"

# === AC-12 呼び出すファイルを置く ===
reg "$GW"
: >"$GWLOG"
r="$TMP/a12"
new_repo "$r"
new_remote "$r" "$TMP/a12.git"
git -C "$r" config core.hooksPath "$r/.git/hooks"
before_val=$(git -C "$r" config --local --get core.hooksPath)
"$SETUP" --install-shim "$r" >"$OUT" 2>"$ERR"
rc=$?
[ "$rc" -eq 0 ] && [ -f "$r/.git/hooks/pre-commit" ] && [ -x "$r/.git/hooks/pre-commit" ] &&
  [ -f "$r/.git/hooks/pre-push" ] && [ -x "$r/.git/hooks/pre-push" ]
verdict "AC-12 設定が自身の .git/hooks を指すリポジトリに、pre-commit と pre-push の呼び出すファイルが、実行できる権限で置かれる" $? "exit=$rc"
[ "$(git -C "$r" config --local --get core.hooksPath)" = "$before_val" ]
verdict "AC-12 リポジトリの設定の core.hooksPath は、実行の前と同じ値である" $? "値が変わった"
try_commit "$r" s.txt "$SECRET_LINE"
rc1=$?
unstage "$r" s.txt
try_commit "$r" f.txt "hello"
rc2=$?
remote_sha=$(git -C "$r" rev-parse origin/main)
local_sha=$(git -C "$r" rev-parse HEAD)
git -C "$r" push -q origin main >"$OUT" 2>"$ERR"
rc3=$?
[ "$rc1" -ne 0 ] && [ "$rc2" -eq 0 ] && [ "$rc3" -eq 0 ]
verdict "AC-12 呼び出すファイルを置いたリポジトリで、試験用の秘密の値を含むコミットは止まり、含まないコミットと push は通る" $? "secret=$rc1 commit=$rc2 push=$rc3"
grep -q -x -F 'global pre-commit no_chain=1 args=' "$GWLOG" &&
  grep -q -x -F "global pre-push no_chain=1 args=[origin][$TMP/a12.git]" "$GWLOG" &&
  [ "$(cat "$TMP/gwrap.pre-push.stdin" 2>/dev/null)" = "refs/heads/main $local_sha refs/heads/main $remote_sha" ]
verdict "AC-12 全体のフックは、SECRET_GUARD_NO_CHAIN が 1 の状態で、git が渡した引数と標準入力を受け取る" $? "環境変数・引数・標準入力のどれかが違う"
(export SECRET_GUARD_CHAINED=1 && try_commit "$r" s2.txt "$SECRET_LINE")
rc1=$?
unstage "$r" s2.txt
git -C "$r" checkout -q -b leak
prep_commit "$r" s3.txt "$SECRET_LINE"
SECRET_GUARD_CHAINED=1 git -C "$r" push -q origin leak >"$OUT" 2>"$ERR"
rc2=$?
[ "$rc1" -ne 0 ] && [ "$rc2" -ne 0 ] && [ -z "$(git -C "$r" ls-remote origin refs/heads/leak)" ]
verdict "AC-12 環境変数 SECRET_GUARD_CHAINED を export しても、呼び出すファイルを置いたリポジトリで、試験用の秘密の値を含むコミットと push は止まる" $? "commit=$rc1 push=$rc2"
git -C "$r" checkout -q main
new_repo "$TMP/a12rel"
git -C "$TMP/a12rel" config core.hooksPath .git/hooks
"$SETUP" --install-shim "$TMP/a12rel" >"$OUT" 2>"$ERR"
rc=$?
[ "$rc" -eq 0 ] && [ -x "$TMP/a12rel/.git/hooks/pre-commit" ] && [ -x "$TMP/a12rel/.git/hooks/pre-push" ]
verdict "AC-12 設定の値が相対の場所でも、呼び出すファイルが置かれる" $? "exit=$rc"

# === AC-13 呼び出すファイルを置けない場所 ===
reg "$G"
r="$TMP/a13a"
new_repo "$r"
git -C "$r" config core.hooksPath "$r/.git/hooks"
printf '#!/bin/sh\n# 別のフックである\nexit 0\n' >"$r/.git/hooks/pre-commit"
chmod +x "$r/.git/hooks/pre-commit"
s0=$(sum "$r/.git/hooks/pre-commit")
"$SETUP" --install-shim "$r" >"$OUT" 2>"$ERR"
rc=$?
[ "$rc" -ne 0 ] && [ "$(sum "$r/.git/hooks/pre-commit")" = "$s0" ] && [ ! -e "$r/.git/hooks/pre-push" ] &&
  cat "$OUT" "$ERR" | grep -q -F "$r/.git/hooks/pre-commit"
verdict "AC-13 置き先に別の pre-commit が既にあると、上書きせず、その場所を出力し、0 でない終了コードで終わる" $? "exit=$rc"
bad=""
r="$TMP/a13b"
new_repo "$r"
mkdir -p "$r/.hk"
git -C "$r" config core.hooksPath .hk
"$SETUP" --install-shim "$r" >"$OUT" 2>"$ERR"
rc=$?
if [ "$rc" -eq 0 ] || [ -e "$r/.hk/pre-commit" ] || [ -e "$r/.git/hooks/pre-commit" ] || [ ! -s "$ERR" ]; then bad="$bad ほかの場所"; fi
r="$TMP/a13c"
new_repo "$r"
"$SETUP" --install-shim "$r" >"$OUT" 2>"$ERR"
rc=$?
if [ "$rc" -eq 0 ] || [ -e "$r/.git/hooks/pre-commit" ] || [ ! -s "$ERR" ]; then bad="$bad 設定なし"; fi
mkdir -p "$TMP/a13d"
"$SETUP" --install-shim "$TMP/a13d" >"$OUT" 2>"$ERR"
rc=$?
if [ "$rc" -eq 0 ] || [ -n "$(ls -A "$TMP/a13d")" ] || [ ! -s "$ERR" ]; then bad="$bad リポジトリでない"; fi
[ -z "$bad" ]
verdict "AC-13 設定が自身の .git/hooks を指していない場所と、リポジトリでない場所には、何も置かれず、理由が出力される" $? "違う場合:$bad"
r="$TMP/a13e"
new_repo "$r"
git -C "$r" config core.hooksPath "$r/.git/hooks"
"$SETUP" --install-shim "$r" >"$OUT" 2>"$ERR"
s0="$(sum "$r/.git/hooks/pre-commit" 2>/dev/null) $(sum "$r/.git/hooks/pre-push" 2>/dev/null)"
"$SETUP" --install-shim "$r" >"$OUT" 2>"$ERR"
rc=$?
[ "$rc" -eq 0 ] && [ -x "$r/.git/hooks/pre-commit" ] &&
  [ "$(sum "$r/.git/hooks/pre-commit") $(sum "$r/.git/hooks/pre-push")" = "$s0" ]
verdict "AC-13 呼び出すファイルが既に置いてあるリポジトリでは、何も変わらず、終了コード 0 で終わる" $? "exit=$rc"
# リポジトリの設定が外れると、git は全体のフックを実行する。全体のフックは、.git/hooks に残った呼び出すファイルを実行しない
git -C "$r" config --unset core.hooksPath
new_remote "$r" "$TMP/a13e.git"
reg "$GW"
: >"$GWLOG"
gl_reset
try_commit "$r" f.txt "hello"
rc=$?
[ "$rc" -eq 0 ] && [ "$(gl_n)" = 1 ] && [ "$(grep -c '^global pre-commit ' "$GWLOG")" = 1 ] && [ -x "$r/.git/hooks/pre-commit" ]
verdict "AC-13 全体のフックは、呼び出すファイルをリポジトリ自身のフックとして実行せず、コミットの検査は 1 回だけ実行される" $? "exit=$rc 検査の回数=$(gl_n)"
gl_reset
git -C "$r" push -q origin main >"$OUT" 2>"$ERR"
rc=$?
[ "$rc" -eq 0 ] && [ "$(gl_n)" = 1 ] && [ "$(grep -c '^global pre-push ' "$GWLOG")" = 1 ] && [ -x "$r/.git/hooks/pre-push" ]
verdict "AC-13 全体のフックは、呼び出すファイルをリポジトリ自身のフックとして実行せず、push の検査は 1 回だけ実行される" $? "exit=$rc 検査の回数=$(gl_n)"
(export SECRET_GUARD_CHAINED=1 && try_commit "$r" s.txt "$SECRET_LINE")
rc=$?
unstage "$r" s.txt
[ "$rc" -ne 0 ]
verdict "AC-13 環境変数 SECRET_GUARD_CHAINED を export しても、全体のフックが実行するコミットの検査は省かれない" $? "exit=$rc"
! grep -q -F 'SECRET_GUARD_CHAINED' "$r/.git/hooks/pre-commit" "$r/.git/hooks/pre-push"
verdict "AC-13 呼び出すファイルは、環境変数 SECRET_GUARD_CHAINED を読まない" $? "読む記述がある"
reg "$G"

# === AC-14 3 つの逃がし方 ===
n1="AC-14 行の末尾に gitleaks:allow を書いた行は、コミットが通る"
n2="AC-14 印を付けていない別の行に試験用の秘密の値を足すと、コミットは止まる"
n3="AC-14 .gitleaksignore に足した検出は、コミットが通る"
n4="AC-14 リポジトリの .gitleaks.toml の allowlist に足したファイルは、コミットが通る"
n5="AC-14 .gitleaks.toml を置いたリポジトリでは、検査にその設定が使われる"
if need_real "$n1"; then
  r="$TMP/a14a"
  new_repo "$r"
  try_commit "$r" s.txt "$SECRET_LINE # gitleaks:allow"
  rc=$?
  verdict "$n1" "$rc" "exit=$rc"
fi
if need_real "$n2"; then
  try_commit "$r" s2.txt "$SECRET_LINE"
  rc=$?
  [ "$rc" -ne 0 ]
  verdict "$n2" $? "exit=$rc"
fi
if need_real "$n3"; then
  r="$TMP/a14b"
  new_repo "$r"
  try_commit "$r" s.txt "$SECRET_LINE"
  rc1=$?
  # 止めたときの出力が示すコマンド(--verbose を足した形)で、Fingerprint を表示する
  (cd "$r" && "$real" git --pre-commit --staged --redact --no-banner --verbose --config "$G/gitleaks.toml" . >"$TMP/a14.verbose" 2>&1)
  sed -n 's/^Fingerprint:[[:space:]]*//p' "$TMP/a14.verbose" >"$r/.gitleaksignore"
  git -C "$r" add .gitleaksignore
  git -C "$r" commit -qm ignore >"$OUT" 2>"$ERR"
  rc2=$?
  [ "$rc1" -ne 0 ] && [ -s "$r/.gitleaksignore" ] && [ "$rc2" -eq 0 ] && ! grep -q -F -- "$SECRET" "$TMP/a14.verbose"
  verdict "$n3" $? "before=$rc1 after=$rc2"
fi
r="$TMP/a14d"
new_repo "$r"
try_commit "$r" s.txt "$SECRET_LINE"
grep -F -- '--verbose' "$ERR" | grep -F -- '--redact' | grep -F -- '--pre-commit --staged' | grep -q -F -- "$G/gitleaks.toml"
verdict "AC-14 止めたときの出力に、検出の場所と Fingerprint を表示するコマンドが、--redact を付けた形で出る" $? "コマンドがない"
grep -q -F '<パス>:sensitive-file:0' "$ERR" && grep -q -F '.example' "$ERR" && escapes_in_order "$ERR"
verdict "AC-14 止めたときの出力に、ファイルの名前の検出の逃がし方(.gitleaksignore の 1 行と、見本の名前)が、3 つの逃がし方のあとに出る" $? "逃がし方がない"
n6="AC-14 ファイルの名前の検出は、行の末尾に gitleaks:allow を書いても、コミットが止まる"
n7="AC-14 .gitleaksignore に <パス>:sensitive-file:0 の 1 行を書くと、その名前のファイルのコミットが通る"
n8="AC-14 .gitleaksignore に <パス>:sensitive-file:0 の 1 行があると、その名前のファイルを含むコミットの push が通る"
if need_real "$n6"; then
  r="$TMP/a14e"
  new_repo "$r"
  new_remote "$r" "$TMP/a14e.git"
  git -C "$r" checkout -q -b env
  try_commit "$r" conf/.env "NAME=value # gitleaks:allow"
  rc=$?
  [ "$rc" -ne 0 ]
  verdict "$n6" $? "exit=$rc"
fi
if need_real "$n7"; then
  printf '%s\n' 'conf/.env:sensitive-file:0' >"$r/.gitleaksignore"
  git -C "$r" add .gitleaksignore
  git -C "$r" commit -qm env >"$OUT" 2>"$ERR"
  rc=$?
  [ "$rc" -eq 0 ] && git -C "$r" show --name-only --format= HEAD | grep -q -x 'conf/.env'
  verdict "$n7" $? "exit=$rc"
fi
if need_real "$n8"; then
  mv "$r/.gitleaksignore" "$TMP/a14e.ignore"
  git -C "$r" push -q origin env >"$OUT" 2>"$ERR"
  rc1=$?
  mv "$TMP/a14e.ignore" "$r/.gitleaksignore"
  git -C "$r" push -q origin env >"$OUT" 2>"$ERR"
  rc2=$?
  [ "$rc1" -ne 0 ] && [ "$rc2" -eq 0 ] && [ -n "$(git -C "$r" ls-remote origin refs/heads/env)" ]
  verdict "$n8" $? "印なし=$rc1 印あり=$rc2"
fi
if need_real "$n4"; then
  r="$TMP/a14c"
  new_repo "$r"
  printf 'title = "test"\n[extend]\nuseDefault = true\n[[allowlists]]\ndescription = "test"\npaths = [%s^s\\.txt$%s]\n' "'''" "'''" >"$r/.gitleaks.toml"
  git -C "$r" add .gitleaks.toml
  gl_reset
  try_commit "$r" s.txt "$SECRET_LINE"
  rc=$?
  verdict "$n4" "$rc" "exit=$rc"
fi
if need_real "$n5"; then
  gl_has "--config $(git -C "$r" rev-parse --show-toplevel)/.gitleaks.toml" && ! gl_has "--config $G/gitleaks.toml"
  verdict "$n5" $? "記録にリポジトリの設定がない"
fi

# === AC-15 標準の規則を読み込む指定のない .gitleaks.toml ===
r="$TMP/a15"
new_repo "$r"
prep_commit "$r" .gitleaks.toml "$(printf 'title = "test"\n[[allowlists]]\ndescription = "test"\npaths = [%s^nothing$%s]' "'''" "'''")"
gl_reset
try_commit "$r" f.txt "hello"
rc=$?
grep -q -F '標準の規則' "$ERR" && grep -q -F 'useDefault = true' "$ERR"
verdict "AC-15 標準の規則を読み込む指定のない .gitleaks.toml では、標準エラーに、標準の規則が使われないことと、足す指定が出る" $? "警告がない"
verdict "AC-15 警告だけを理由に、コミットを止めない" "$rc" "exit=$rc"
gl_has "--config $(git -C "$r" rev-parse --show-toplevel)/.gitleaks.toml" && ! gl_has "--config $G/gitleaks.toml"
verdict "AC-15 作業ツリーの直下に .gitleaks.toml があれば、検査にその設定が使われる" $? "記録にリポジトリの設定がない"
prep_commit "$r" .gitleaks.toml "$(printf 'title = "test"\n[extend]\nuseDefault = true')"
try_commit "$r" f2.txt "hello"
rc=$?
[ "$rc" -eq 0 ] && ! grep -q -F 'useDefault' "$ERR"
verdict "AC-15 標準の規則を読み込む指定を持つ .gitleaks.toml では、警告は出ない" $? "exit=$rc"

# === AC-16 導入のスクリプトを 1 回実行する ===
unreg
new_repo "$TMP/a16old"
cp "$LOCALCFG" "$TMP/local.before"
managed_sum=$(sum "$DOT/config/git/.gitconfig")
dot_top=$(git -C "$DOT" rev-parse --show-toplevel)
"$DOT_SETUP" >"$OUT" 2>"$ERR"
rc=$?
[ "$rc" -eq 0 ] && [ "$(registered)" = "$dot_top/global-githooks" ]
verdict "AC-16 導入のスクリプトを引数なしで実行すると、マシンごとの設定の core.hooksPath が、主の作業ツリーの global-githooks の絶対パスになる" $? "exit=$rc"
added=$(diff "$TMP/local.before" "$LOCALCFG" | grep -c '^>')
removed=$(diff "$TMP/local.before" "$LOCALCFG" | grep -c '^<')
[ "$added" = 2 ] && [ "$removed" = 0 ] && grep -q '^\[core\]' "$LOCALCFG"
verdict "AC-16 マシンごとの設定の差分は、core.hooksPath の 1 行と、その節の見出しだけである" $? "足した行=$added 消した行=$removed"
try_commit "$TMP/a16old" s.txt "$SECRET_LINE"
rc=$?
[ "$rc" -ne 0 ]
verdict "AC-16 登録の前に作ったリポジトリで、試験用の秘密の値を含むコミットが止まる" $? "exit=$rc"
unreg
git -C "$DOT" worktree add -q "$TMP/dotwt" -b wt
"$TMP/dotwt/scripts/setup-global-hooks.sh" >"$OUT" 2>"$ERR"
rc=$?
[ "$rc" -eq 0 ] && [ "$(registered)" = "$dot_top/global-githooks" ]
verdict "AC-16 git worktree で作った作業ツリーから実行しても、主の作業ツリーの場所が書かれる" $? "exit=$rc"
"$DOT_SETUP" >"$OUT" 2>"$ERR"
rc=$?
[ "$rc" -eq 0 ] && [ "$(grep -c -i 'hookspath' "$LOCALCFG")" = 1 ]
verdict "AC-16 もう一度実行しても、マシンごとの設定の core.hooksPath は 1 行のままで、終了コード 0 で終わる" $? "exit=$rc"
[ "$(sum "$DOT/config/git/.gitconfig")" = "$managed_sum" ] && [ -z "$(git -C "$DOT" status --porcelain)" ] &&
  [ -d "$REPO/global-githooks" ] && [ -z "$(find "$REPO/config" -name global-githooks 2>/dev/null)" ] &&
  ! grep -q -i 'hookspath' "$REPO/config/git/.gitconfig"
verdict "AC-16 管理する config/git/.gitconfig に差分がなく、全体のフックのディレクトリは config/ の下にない" $? "差分があるか、置き場が違う"
grep -q -E '^[[:space:]]*(if ! )?\./scripts/setup-global-hooks\.sh[[:space:]]*(;|\|\||$)' "$REPO/setup.sh"
verdict "AC-16 setup.sh に、導入のスクリプトを引数なしで実行する行がある" $? "行がない"

# === AC-17 README の節 ===
readme_section() { # 全体のフックの節(見出しから、同じ深さの次の見出しの前まで)を出力する
  # 見出しは、# で始まる形と、次の行が = か - だけの形(README の上位の見出し)の両方を読む
  awk '
    { line[NR] = $0 }
    END {
      for (i = 1; i <= NR; i++) {
        d = 0
        if (line[i] ~ /^#+ /) { split(line[i], w, " "); d = length(w[1]) }
        else if (i < NR && line[i] != "" && line[i + 1] ~ /^=+$/) d = 1
        else if (i < NR && line[i] != "" && line[i + 1] ~ /^-+$/) d = 2
        if (d) {
          if (on && d <= depth) on = 0
          if (!on && index(line[i], "全体のフック")) { on = 1; depth = d }
        }
        if (on) print line[i]
      }
    }
  ' "$REPO/README.md"
}
readme_section >"$TMP/readme.section" 2>/dev/null
has() { grep -q -F -- "$1" "$TMP/readme.section"; }
has './scripts/setup-global-hooks.sh' && has 'ほかのマシン' && has "$INSTALL_HINT" && has -- '--unregister' && has 'settings.json' &&
  has '時間' && has 'Read' && has '変数' && has '再帰' && has '--no-verify'
verdict "AC-17 README の節に、導入・ほかのマシンへの適用・gitleaks がないときの扱い・戻し方・検査の時間・残るリスクが書いてある" $? "節か語句がない"
escapes_in_order "$TMP/readme.section" && has 'useDefault = true'
verdict "AC-17 README の節に、誤検出の逃がし方が決めた順に書いてあり、標準の規則を読み込む指定が添えてある" $? "順が違うか、指定がない"
has 'ステージから外す' && has '作り直す' && has '所有者'
verdict "AC-17 README の節に、検出が実際の値だったときの手順が書いてある" $? "手順がない"
has '<パス>:sensitive-file:0' && has '1 の方法では逃がせない'
verdict "AC-17 README の節に、ファイルの名前の検出の逃がし方が書いてある" $? "逃がし方がない"
has '検査もフックも実行されなくなる'
verdict "AC-17 README の節に、通常使う clone で導入のスクリプトを実行する理由が書いてある" $? "理由がない"
has './scripts/setup-global-hooks.sh --unregister' && has 'gitleaks:allow' && has '.gitleaksignore' && has '[extend]'
verdict "AC-17 README の節が案内する導入・逃がし方・戻し方の手順は、この試験が実行して確かめたコマンドと同じである" $? "コマンドが違う"

# === AC-18 導入に失敗したとき ===
unreg
mkdir -p "$TMP/otherhooks"
reg "$TMP/otherhooks"
"$DOT_SETUP" >"$OUT" 2>"$ERR"
rc=$?
[ "$rc" -eq 1 ] && [ "$(registered)" = "$TMP/otherhooks" ] && cat "$OUT" "$ERR" | grep -q -F "$TMP/otherhooks" &&
  cat "$OUT" "$ERR" | grep -q -F -- '--unregister'
verdict "AC-18 別の core.hooksPath が既にあると、値を変えず、その値と --unregister の手順を出力し、終了コード 1 で終わる" $? "exit=$rc"
"$SETUP" --unregister >"$OUT" 2>"$ERR"
urc=$?
"$DOT_SETUP" >"$OUT" 2>"$ERR"
rc=$?
[ "$urc" -eq 0 ] && [ "$rc" -eq 0 ] && [ "$(registered)" = "$dot_top/global-githooks" ]
verdict "AC-18 出力された手順のとおりに --unregister を実行し、引数なしで実行し直すと、登録される" $? "unregister=$urc setup=$rc"
unreg
: >"$TMP/noinclude.gitconfig"
GIT_CONFIG_GLOBAL="$TMP/noinclude.gitconfig" "$DOT_SETUP" >"$OUT" 2>"$ERR"
rc=$?
[ "$rc" -eq 1 ] && cat "$OUT" "$ERR" | grep -q -F 'include'
verdict "AC-18 全体の設定がマシンごとの設定を include していないと、登録が有効でないことと理由を出力し、終了コード 1 で終わる" $? "exit=$rc"
unreg
s0=$(sum "$LOCALCFG")
"$DOT_SETUP" --bogus >"$OUT" 2>"$ERR"
rc=$?
[ "$rc" -ne 0 ] && [ "$rc" -ne 127 ] && [ "$rc" -ne 126 ] && [ "$(sum "$LOCALCFG")" = "$s0" ] && cat "$OUT" "$ERR" | grep -q -F '使い方'
verdict "AC-18 定義していない引数では、設定を変えず、使い方を出力し、0 でない終了コードで終わる" $? "exit=$rc"

# === AC-19 gitleaks がないマシン ===
unreg
s0=$(sum "$LOCALCFG")
PATH="$CLEAN_PATH" "$NG_SETUP" >"$OUT" 2>"$ERR"
rc=$?
[ "$rc" -eq 1 ] && [ "$(sum "$LOCALCFG")" = "$s0" ] && cat "$OUT" "$ERR" | grep -q -F "$INSTALL_HINT"
verdict "AC-19 gitleaks がないマシンでは、マシンごとの設定を変えず、導入の方法を出力し、終了コード 1 で終わる" $? "exit=$rc"
sb="$TMP/setupblock"
mkdir -p "$sb/scripts"
printf '#!/bin/sh\nexit 1\n' >"$sb/scripts/setup-global-hooks.sh"
chmod +x "$sb/scripts/setup-global-hooks.sh"
{
  printf 'set -e\n'
  sed -n '/^# >>> global-secret-hooks/,/^# <<< global-secret-hooks/p' "$REPO/setup.sh"
  printf 'echo AFTER-BLOCK\n'
} >"$sb/block.sh"
(cd "$sb" && bash block.sh >"$OUT" 2>"$ERR")
rc=$?
[ "$rc" -eq 0 ] && [ "$(wc -l <"$sb/block.sh")" -gt 4 ] && grep -q -x 'AFTER-BLOCK' "$OUT" && cat "$OUT" "$ERR" | grep -q -F '⚠️'
verdict "AC-19 導入のスクリプトが 0 でない終了コードを返すと、setup.sh は警告を出力し、そのあとの処理を続ける" $? "exit=$rc"

# === AC-20 PATH に gitleaks の置き場がない実行環境 ===
reg "$NGH"
r="$TMP/a20"
new_repo "$r"
ln -s "$GLBIN/gitleaks" "$DIRS/3/gitleaks"
(PATH="$CLEAN_PATH" && try_commit "$r" c.txt "hello")
rc1=$?
cat "$OUT" "$ERR" >"$TMP/a20.all"
(PATH="$CLEAN_PATH" && try_commit "$r" s.txt "$SECRET_LINE")
rc2=$?
cat "$OUT" "$ERR" >>"$TMP/a20.all"
unstage "$r" s.txt
[ "$rc1" -eq 0 ] && [ "$rc2" -ne 0 ]
verdict "AC-20 PATH に gitleaks の置き場がなくても、秘密の値を含まないコミットは通り、試験用の秘密の値を含むコミットは止まる" $? "clean=$rc1 secret=$rc2"
[ "$rc1" -eq 0 ] && ! grep -q -F "$INSTALL_HINT" "$TMP/a20.all"
verdict "AC-20 既定の場所に gitleaks があるとき、出力に gitleaks の導入の方法の文がない" $? "文がある"
mk_which() { # $1 = 場所, $2 = 記録する名前。使われた gitleaks の場所を記録してから検査する
  mkdir -p "$1"
  rm -f "$1/gitleaks"
  cat >"$1/gitleaks" <<EOF
#!/usr/bin/env bash
printf '%s\n' "$2" >>"$TMP/which.log"
exec "$GLBIN/gitleaks" "\$@"
EOF
  chmod +x "$1/gitleaks"
}
rm -f "$DIRS/3/gitleaks"
mk_which "$DIRS/2" second
mk_which "$DIRS/4" fourth
: >"$TMP/which.log"
(PATH="$CLEAN_PATH" && try_commit "$r" o1.txt "hello")
w1=$(cat "$TMP/which.log")
mk_which "$TMP/pathbin" path
: >"$TMP/which.log"
(PATH="$TMP/pathbin:$CLEAN_PATH" && try_commit "$r" o2.txt "hello")
w2=$(cat "$TMP/which.log")
[ "$w1" = second ] && [ "$w2" = path ]
verdict "AC-20 PATH と既定の場所の複数に gitleaks があるときは、PATH、次に既定の場所の決めた順で、最初に見つかったものが使われる" $? "使われた順が違う"
unreg
rm -f "$DIRS/2/gitleaks" "$DIRS/4/gitleaks"
ln -s "$GLBIN/gitleaks" "$DIRS/5/gitleaks"
PATH="$CLEAN_PATH" "$NG_SETUP" >"$OUT" 2>"$ERR"
rc=$?
[ "$rc" -eq 0 ] && [ "$(registered)" = "$(git -C "$NG" rev-parse --show-toplevel)/global-githooks" ]
verdict "AC-20 導入のスクリプトも、同じ探し方で gitleaks を見つけて登録する" $? "exit=$rc"
rm -f "$DIRS/5/gitleaks"

# === AC-21・AC-22 --status ===
st="$TMP/st"
mkdir -p "$st"
new_repo "$st/none"
call_line() { # $1 = フック名。全体のフックを呼ぶ記述である
  # shellcheck disable=SC2016  # 書き出すフックの中で展開する
  printf '%s\n' '#!/bin/sh' 'dir=$(git config --global --includes --type=path --get core.hooksPath) || exit 0' \
    "SECRET_GUARD_NO_CHAIN=1 \"\$dir/$1\" \"\$@\""
}
new_repo "$st/calls"
mkdir -p "$st/calls/.hk"
call_line pre-commit >"$st/calls/.hk/pre-commit"
call_line pre-push >"$st/calls/.hk/pre-push"
chmod +x "$st/calls/.hk/pre-commit" "$st/calls/.hk/pre-push"
git -C "$st/calls" config core.hooksPath .hk
new_repo "$st/own"
mkdir -p "$st/own/.hk"
for name in pre-commit pre-push; do
  printf '#!/bin/sh\ngitleaks git --pre-commit --staged --redact --no-banner .\n' >"$st/own/.hk/$name"
  chmod +x "$st/own/.hk/$name"
done
git -C "$st/own" config core.hooksPath .hk
new_repo "$st/half"
mkdir -p "$st/half/.hk"
call_line pre-commit >"$st/half/.hk/pre-commit"
printf '#!/bin/sh\nexit 0\n' >"$st/half/.hk/pre-push"
chmod +x "$st/half/.hk/pre-commit" "$st/half/.hk/pre-push"
git -C "$st/half" config core.hooksPath .hk
status_line() { grep -F -- "$(git -C "$st/$1" rev-parse --show-toplevel)	" "$OUT"; }
reg "$G"
"$SETUP" --status "$st" >"$OUT" 2>"$ERR"
rc=$?
[ "$rc" -eq 0 ] && [ "$(wc -l <"$OUT" | tr -d ' ')" = 4 ] && [ "$(grep -c 'core.hooksPath=' "$OUT")" = 4 ] &&
  status_line none | grep -q -F 'core.hooksPath=なし' && status_line calls | grep -q -F 'core.hooksPath=あり' &&
  status_line own | grep -q -F 'core.hooksPath=あり' && status_line half | grep -q -F 'core.hooksPath=あり'
verdict "AC-21 作業ツリーごとに 1 行で、場所、リポジトリの設定の core.hooksPath の有無、呼んでいるかどうかが出力される" $? "exit=$rc"
status_line none | grep -q -F '呼んでいる' && status_line calls | grep -q -F '呼んでいる' &&
  status_line own | grep -q -F '呼んでいない' && status_line half | grep -q -F '呼んでいない'
verdict "AC-21 設定のない作業ツリーと、両方のフックが全体のフックを呼ぶ作業ツリーだけが「呼んでいる」である" $? "判定が違う"
unreg
"$SETUP" --status "$st" >"$OUT" 2>"$ERR"
[ "$(wc -l <"$OUT" | tr -d ' ')" = 4 ] && [ "$(grep -c -F '呼んでいない' "$OUT")" = 4 ]
verdict "AC-22 全体の設定に core.hooksPath がないと、どの作業ツリーも「呼んでいない」と出力される" $? "判定が違う"
reg "$TMP/emptyhooks"
"$SETUP" --status "$st" >"$OUT" 2>"$ERR"
rc=$?
[ "$rc" -ne 0 ] && [ "$rc" -ne 127 ] && cat "$OUT" "$ERR" | grep -q -F '検査が実行されない'
verdict "AC-22 登録先に全体のフックの pre-commit か pre-push がないと、検査が実行されない状態であることを出力し、0 でない終了コードで終わる" $? "exit=$rc"

# === AC-23 指定されたもののほかを変えない ===
unreg
q="$TMP/a23"
mkdir -p "$q"
new_repo "$q/r1"
new_repo "$q/r2"
git -C "$q/r2" config core.hooksPath "$q/r2/.git/hooks"
new_repo "$q/r3"
mkdir -p "$q/r3/.hk"
printf '#!/bin/sh\nexit 0\n' >"$q/r3/.hk/pre-commit"
git -C "$q/r3" config core.hooksPath .hk
new_repo "$q/r4"
printf '#!/bin/sh\nexit 0\n' >"$q/r4/.git/hooks/pre-commit"
chmod +x "$q/r4/.git/hooks/pre-commit"
snap_cfg() { for name in r1 r2 r3 r4; do echo "$name"; git -C "$q/$name" config --local --list; done; }
snap_hooks() {
  for name in r1 r2 r3 r4; do
    (cd "$q/$name" && find .git/hooks .hk -type f 2>/dev/null | sort | while read -r f; do echo "$name/$f $(sum "$f")"; done)
  done
}
snap_cfg >"$TMP/a23.cfg0"
snap_hooks >"$TMP/a23.hooks0"
"$DOT_SETUP" >"$OUT" 2>"$ERR"
rc1=$?
"$SETUP" --status "$q" >"$OUT" 2>"$ERR"
rc2=$?
"$SETUP" --install-shim "$q/r2" >"$OUT" 2>"$ERR"
rc3=$?
"$SETUP" --unregister >"$OUT" 2>"$ERR"
rc4=$?
snap_cfg >"$TMP/a23.cfg1"
snap_hooks >"$TMP/a23.hooks1"
[ "$rc1" -eq 0 ] && [ "$rc2" -eq 0 ] && [ "$rc3" -eq 0 ] && [ "$rc4" -eq 0 ] && cmp -s "$TMP/a23.cfg0" "$TMP/a23.cfg1"
verdict "AC-23 導入のスクリプトの 4 つの実行の前後で、リポジトリの設定の差分は 0 行である" $? "exit=$rc1 $rc2 $rc3 $rc4"
[ "$(diff "$TMP/a23.hooks0" "$TMP/a23.hooks1" | grep -c '^<')" = 0 ] &&
  [ "$(diff "$TMP/a23.hooks0" "$TMP/a23.hooks1" | grep '^>' | cut -d' ' -f2 | tr '\n' ' ')" = "r2/.git/hooks/pre-commit r2/.git/hooks/pre-push " ]
verdict "AC-23 フックのディレクトリの差分は、--install-shim で指定したリポジトリの pre-commit と pre-push の 2 ファイルだけである" $? "差分が違う"
rm -f "$q/r2/.git/hooks/pre-commit" "$q/r2/.git/hooks/pre-push"
snap_hooks >"$TMP/a23.hooks2"
[ "$rc3" -eq 0 ] && cmp -s "$TMP/a23.hooks0" "$TMP/a23.hooks2"
verdict "AC-23 置いた 2 ファイルを消すと、フックのディレクトリは実行の前と同じになる" $? "差分が残る"

# === AC-24 登録を外す ===
unreg
"$DOT_SETUP" >"$OUT" 2>"$ERR"
r="$TMP/a24shim"
new_repo "$r"
git -C "$r" config core.hooksPath "$r/.git/hooks"
"$SETUP" --install-shim "$r" >"$OUT" 2>"$ERR"
new_repo "$TMP/a24plain"
was=$(registered)
"$SETUP" --unregister >"$OUT" 2>"$ERR"
rc=$?
[ -n "$was" ] && [ "$rc" -eq 0 ] && ! registered >/dev/null
verdict "AC-24 --unregister を実行すると、マシンごとの設定から core.hooksPath が消え、終了コード 0 で終わる" $? "exit=$rc"
git config --global --includes --get core.hooksPath >/dev/null 2>&1
rc=$?
[ "$rc" -eq 1 ]
verdict "AC-24 登録を外したあと、全体の設定の core.hooksPath を読むコマンドは終了コード 1 で終わる" $? "exit=$rc"
try_commit "$TMP/a24plain" s.txt "$SECRET_LINE"
rc=$?
verdict "AC-24 登録を外したあと、試験用の秘密の値を含むコミットは止まらない" "$rc" "exit=$rc"
try_commit "$r" f.txt "hello"
rc=$?
[ "$rc" -eq 0 ] && [ -x "$r/.git/hooks/pre-commit" ]
verdict "AC-24 登録を外したあと、呼び出すファイルを置いたリポジトリでも、コミットは終了コード 0 で終わる" $? "exit=$rc"
s0=$(sum "$LOCALCFG")
"$SETUP" --unregister >"$OUT" 2>"$ERR"
rc=$?
[ "$rc" -eq 0 ] && [ "$(sum "$LOCALCFG")" = "$s0" ]
verdict "AC-24 登録がない状態でもう一度 --unregister を実行しても、何も変わらず、終了コード 0 で終わる" $? "exit=$rc"
"$DOT_SETUP" >"$OUT" 2>"$ERR"
rc=$?
[ "$rc" -eq 0 ] && [ "$(grep -c -i 'hookspath' "$LOCALCFG")" = 1 ]
verdict "AC-24 引数なしで登録し直すと、マシンごとの設定の core.hooksPath は 1 行である" $? "exit=$rc"

# === AC-25 検査を実行できなかったコミット ===
unreg
reg "$G"
r="$TMP/a25"
new_repo "$r"
printf 'title = "test"\n[extend]\nuseDefault = true\n' >"$r/.gitleaks.toml"
chmod 000 "$r/.gitleaks.toml"
before=$(count "$r")
try_commit "$r" f.txt "hello"
rc=$?
[ "$rc" -ne 0 ] && [ "$(count "$r")" = "$before" ] && grep -v '^pre-commit:' "$ERR" | grep -q '[^[:space:]]'
verdict "AC-25 設定として読めない .gitleaks.toml があると、コミットは止まり、標準エラーに gitleaks の出力が残る" $? "exit=$rc"
chmod 644 "$r/.gitleaks.toml"
git -C "$r" commit -qm f >"$OUT" 2>"$ERR"
rc=$?
verdict "AC-25 .gitleaks.toml を読める内容に直すと、コミットは終了コード 0 で終わる" "$rc" "exit=$rc"
n1="AC-25 TOML として読めない .gitleaks.toml でも、コミットは止まる"
if need_real "$n1"; then
  printf 'title = "test\n[[[\n' >"$r/.gitleaks.toml"
  try_commit "$r" f2.txt "hello"
  rc=$?
  [ "$rc" -ne 0 ]
  verdict "$n1" $? "exit=$rc"
  unstage "$r" f2.txt
  printf 'title = "test"\n[extend]\nuseDefault = true\n' >"$r/.gitleaks.toml"
fi
SLOW="$TMP/slowbin"
mkdir -p "$SLOW"
cat >"$SLOW/gitleaks" <<EOF
#!/usr/bin/env bash
sleep 2
exec "$GLBIN/gitleaks" "\$@"
EOF
chmod +x "$SLOW/gitleaks"
(PATH="$SLOW:$PATH" && try_commit "$r" s.txt "$SECRET_LINE")
rc1=$?
unstage "$r" s.txt
(PATH="$SLOW:$PATH" && try_commit "$r" f3.txt "hello")
rc2=$?
[ "$rc1" -ne 0 ] && [ "$rc2" -eq 0 ]
verdict "AC-25 検査に時間がかかるときも、全体のフックは検査の終わりを待ち、その結果で終了コードを決める" $? "secret=$rc1 clean=$rc2"

# === AC-26 同時の実行と、一時ファイル ===
hook_tmp_n() { find "$TMPDIR" -name 'secret-guard-*' 2>/dev/null | wc -l | tr -d ' '; }
n1="AC-26 同時に実行した、秘密の値を含まない 9 つのコミットと 2 つの push は、すべて終了コード 0 で終わる"
n2="AC-26 同時に実行した中で、試験用の秘密の値を含むコミットだけが、0 でない終了コードで終わる"
n3="AC-26 同時の実行のあと、全体のフックが作った一時ファイルは 0 件である"
if need_real "$n1"; then
  p="$TMP/a26"
  mkdir -p "$p"
  for i in 1 2 3 4 5 6 7 8 9 10; do new_repo "$p/r$i"; done
  for i in 1 2; do
    new_remote "$p/r$i" "$p/r$i.git"
    git -C "$p/r$i" checkout -q -b side
    prep_commit "$p/r$i" "side$i.txt" "side"
    git -C "$p/r$i" checkout -q main
  done
  for i in 1 2 3 4 5 6 7 8 9 10; do
    printf 'c\n' >"$p/r$i/c.txt"
    git -C "$p/r$i" add c.txt
  done
  printf '%s\n' "$SECRET_LINE" >"$p/r10/c.txt"
  git -C "$p/r10" add c.txt
  pids=""
  for i in 1 2 3 4 5 6 7 8 9 10; do
    (git -C "$p/r$i" commit -qm c >/dev/null 2>&1; echo $? >"$p/commit$i.rc") &
    pids="$pids $!"
  done
  for i in 1 2; do
    (git -C "$p/r$i" push -q origin side >/dev/null 2>&1; echo $? >"$p/push$i.rc") &
    pids="$pids $!"
  done
  # shellcheck disable=SC2086  # プロセスの番号を、1 つずつの引数に分ける
  wait $pids
  bad=""
  for i in 1 2 3 4 5 6 7 8 9; do [ "$(cat "$p/commit$i.rc")" = 0 ] || bad="$bad commit$i"; done
  for i in 1 2; do [ "$(cat "$p/push$i.rc")" = 0 ] || bad="$bad push$i"; done
  [ -z "$bad" ]
  verdict "$n1" $? "0 でないもの:$bad"
fi
if need_real "$n2"; then
  [ "$(cat "$p/commit10.rc")" != 0 ]
  verdict "$n2" $? "止まらなかった"
fi
if need_real "$n3"; then
  [ "$(hook_tmp_n)" = 0 ]
  verdict "$n3" $? "残った数=$(hook_tmp_n)"
fi
r="$TMP/a26i"
new_repo "$r"
new_remote "$r" "$TMP/a26i.git"
prep_commit "$r" f.txt "hello"
printf 'refs/heads/main %s refs/heads/main %s\n' "$(git -C "$r" rev-parse HEAD)" "$(git -C "$r" rev-parse origin/main)" >"$TMP/a26i.line"
(cd "$r" && exec env PATH="$SLOW:$PATH" "$G/pre-push" origin "$TMP/a26i.git" <"$TMP/a26i.line" >/dev/null 2>&1) &
pid=$!
sleep 1
during=$(hook_tmp_n)
kill -TERM "$pid" 2>/dev/null
wait "$pid"
rc=$?
[ "$during" -ge 1 ] && [ "$(hook_tmp_n)" = 0 ] && [ "$rc" -ne 0 ]
verdict "AC-26 実行の途中で中断した push のあとにも、全体のフックが作った一時ファイルは 0 件である" $? "途中=$during あと=$(hook_tmp_n) exit=$rc"

# === AC-27 枝を削除する push ===
r="$TMP/a27"
new_repo "$r"
new_remote "$r" "$TMP/a27.git"
git -C "$r" branch gone
git -C "$r" branch gone2
nohook -C "$r" push -q origin gone gone2
gone_sha=$(git -C "$r" rev-parse gone)
mk_rec "$r/.git/hooks/pre-push"
rec_reset
gl_reset
git -C "$r" push -q origin --delete gone >"$OUT" 2>"$ERR"
rc=$?
[ "$rc" -eq 0 ] && [ "$(gl_n)" = 0 ] && [ -z "$(git -C "$r" ls-remote origin refs/heads/gone)" ]
verdict "AC-27 枝を削除する push は、gitleaks を実行せず、終了コード 0 で終わる" $? "exit=$rc 検査の回数=$(gl_n)"
[ "$(rec_n pre-push)" = 1 ] && grep -q -x -E "\(delete\) 0+ refs/heads/gone $gone_sha" "$REC/pre-push.stdin"
verdict "AC-27 枝を削除する push で、リポジトリ自身の pre-push は、git が渡した行と同じ標準入力を受け取る" $? "行が違う"
prep_commit "$r" f.txt "hello"
remote_sha=$(git -C "$r" rev-parse origin/main)
local_sha=$(git -C "$r" rev-parse HEAD)
gl_reset
git -C "$r" push -q origin :gone2 main >"$OUT" 2>"$ERR"
rc=$?
[ "$rc" -eq 0 ] && [ "$(gl_n)" = 1 ] && gl_has "--log-opts=$remote_sha..$local_sha --not --remotes=origin --redact"
verdict "AC-27 枝の削除とほかの枝の更新を 1 回の push で実行すると、更新の行の範囲だけが検査される" $? "exit=$rc 検査の回数=$(gl_n)"

# === AC-4・AC-6 適用の前の検査の道具(全体の pre-push と同じ考え方の範囲) ===
SCAN="$REPO/scripts/scan-before-global-hooks.sh"
sc="$TMP/sc"
mkdir -p "$sc"
new_repo "$sc/merged"
new_remote "$sc/merged" "$TMP/sc-merged.git"
prep_commit "$sc/merged" onremote.txt "$SECRET_LINE"
nohook -C "$sc/merged" push -q origin main
git -C "$sc/merged" checkout -q -b feat
prep_commit "$sc/merged" f.txt "one"
new_repo "$sc/other"
git init -q --bare "$TMP/sc-up.git"
git init -q --bare "$TMP/sc-upstream.git"
git -C "$sc/other" remote add up "$TMP/sc-up.git"
git -C "$sc/other" remote add upstream "$TMP/sc-upstream.git"
nohook -C "$sc/other" push -q up main
nohook -C "$sc/other" push -q upstream main
git -C "$sc/other" checkout -q -b leak
prep_commit "$sc/other" s.txt "$SECRET_LINE"
nohook -C "$sc/other" push -q upstream leak
git -C "$sc/other" config branch.leak.remote up
git -C "$sc/other" config branch.leak.merge refs/heads/leak
new_repo "$sc/alone"
prep_commit "$sc/alone" old.txt "$SECRET_LINE"
prep_commit "$sc/alone" n1.txt "one"
prep_commit "$sc/alone" n2.txt "two"
new_repo "$sc/pushurl"
new_remote "$sc/pushurl" "$TMP/sc-pushurl.git"
prep_commit "$sc/pushurl" s.txt "$SECRET_LINE"
nohook -C "$sc/pushurl" push -q origin main
git init -q --bare "$TMP/sc-pushurl-other.git"
git -C "$sc/pushurl" config remote.origin.pushurl "$TMP/sc-pushurl-other.git"
scan_field() { # $1 = 作業ツリーの名前, $2 = 範囲の名前の先頭, $3 = 列の番号。その行の列を出力する
  awk -F'\t' -v t="$sc/$1" -v l="$2" -v n="$3" '$1 == t && index($2, l) == 1 { print $n }' "$OUT"
}
SECRET_HOOKS_SCAN_RECENT=2 "$SCAN" "$sc" >"$OUT" 2>"$ERR"
rc=$?
[ "$(scan_field merged unpushed 2)" = "unpushed:origin" ] && [ "$(scan_field merged unpushed 3)" = 0 ]
verdict "AC-4 適用の前の検査の道具は、追跡先のないときは origin を push 先とし、push 先に既にあるコミットを検出しない" $? "行=$(scan_field merged unpushed 2) 終了コード=$(scan_field merged unpushed 3)"
[ "$rc" -eq 1 ] && [ "$(scan_field other unpushed 2)" = "unpushed:up" ] && [ "$(scan_field other unpushed 3)" = 1 ]
verdict "AC-6 適用の前の検査の道具は、追跡先のリモートにないコミットを、ほかのリモートにあっても検出する" $? "exit=$rc 行=$(scan_field other unpushed 2) 終了コード=$(scan_field other unpushed 3)"
[ "$(scan_field alone recent 2)" = "recent:2" ] && [ "$(scan_field alone recent 3)" = 0 ] && [ -z "$(scan_field alone unpushed 2)" ] &&
  cat "$OUT" "$ERR" | grep -F '直近' | grep -q -w 2
[ -z "$(scan_field pushurl unpushed 2)" ] && [ "$(scan_field pushurl recent 2)" = "recent:2" ] && [ "$(scan_field pushurl recent 3)" = 1 ]
verdict "AC-6 適用の前の検査の道具は、pushurl のあるリモートの追跡の枝を除かずに検査し、追跡の枝にあるコミットを検出する" $? "行=$(scan_field pushurl unpushed 2)$(scan_field pushurl recent 2) 終了コード=$(scan_field pushurl recent 3)"
verdict "AC-4 適用の前の検査の道具は、リモートのない作業ツリーでは、直近の上限までのコミットだけを検査し、上限を出力する" $? "行=$(scan_field alone recent 2) 終了コード=$(scan_field alone recent 3)"
no_secret
verdict "AC-6 適用の前の検査の道具の出力に、試験用の秘密の値の文字列がない" $? "値が出力にある"
SECRET_HOOKS_SCAN_RECENT=3 "$SCAN" "$sc/alone" >"$OUT" 2>"$ERR"
rc=$?
[ "$rc" -eq 1 ] && [ "$(scan_field alone recent 2)" = "recent:3" ] && [ "$(scan_field alone recent 3)" = 1 ]
verdict "AC-6 適用の前の検査の道具は、リモートのない作業ツリーの、直近の上限までにあるコミットを検出する" $? "exit=$rc"
# %N を展開しない date(BSD の date)の代わりを、PATH の先頭に置く
real_date=$(command -v date)
mkdir -p "$TMP/bsddate"
cat >"$TMP/bsddate/date" <<EOF
#!/bin/sh
case "\$*" in
  *%N*) printf '%sN\n' "\$("$real_date" +%s)" ;;
  *) exec "$real_date" "\$@" ;;
esac
EOF
chmod +x "$TMP/bsddate/date"
PATH="$TMP/bsddate:$PATH" SECRET_HOOKS_SCAN_RECENT=2 "$SCAN" "$sc/alone" >"$OUT" 2>"$ERR"
# 時刻を数として読めないと、算術の失敗が標準エラーに出て、時間が 0 になる。標準エラーには、上限の知らせの行だけがあること
[ "$(wc -l <"$OUT" | tr -d ' ')" = 3 ] && ! awk -F'\t' '$4 !~ /^[0-9]+$/ { bad = 1 } END { exit !bad }' "$OUT" &&
  [ "$(grep -c -v -F '直近' "$ERR")" = 0 ]
verdict "AC-4 適用の前の検査の道具は、%N を展開しない date のマシンでも、時刻を読む失敗を出さず、範囲ごとに 1 行で、検査の時間を数で出力する" $? "行の数=$(wc -l <"$OUT" | tr -d ' ') 標準エラー=$(grep -c -v -F '直近' "$ERR")"

# === AC-28 回帰テストと CI ===
ci_job() { # main.yml の ja-review-gate の job の部分を出力する
  awk '/^  ja-review-gate:/ { on = 1; print; next } on && /^  [A-Za-z0-9_-]+:/ { on = 0 } on { print }' "$REPO/.github/workflows/main.yml"
}
[ -f "$REPO/config/claude/.claude/hooks/tests/test_secret_guard.sh" ] && [ -f "$HERE/test_global_hooks.sh" ] &&
  ci_job | grep -q -F 'config/claude/.claude/hooks/tests/test_secret_guard.sh' &&
  ci_job | grep -q -F 'scripts/tests/test_global_hooks.sh'
verdict "AC-28 2 つの回帰テストがあり、main.yml の ja-review-gate.py の回帰テストの job に、両方を実行する step がある" $? "ファイルか step がない"
[ "${MODE_LINE_PRINTED:-0}" = 1 ]
verdict "AC-28 全体のフックの回帰テストは、最初に、本物の gitleaks と代わりのスクリプトのどちらを使ったかを出力する" $? "出力していない"
n1="AC-28 2 つの回帰テストと代わりのスクリプトのファイルを、このリポジトリの検査の設定で検査すると、検出は 0 件である"
if need_real "$n1"; then
  bad=""
  for f in "$HERE/test_global_hooks.sh" "$FAKE" "$REPO/config/claude/.claude/hooks/tests/test_secret_guard.sh"; do
    if [ ! -f "$f" ] || ! "$real" dir --redact --no-banner --config "$REPO/.gitleaks.toml" "$f" >/dev/null 2>&1; then
      bad="$bad $(basename "$f")"
    fi
  done
  [ -z "$bad" ]
  verdict "$n1" $? "検出があるか、ファイルがない:$bad"
fi

[ "$(sum "$G/gitleaks.toml")" = "$global_toml_sum" ]
verdict "AC-14 全体の検査の設定のファイルは、実行の前と同じ内容である" $? "内容が変わった"

echo "pass=$pass fail=$fail skip=$skip"
[ "$fail" -eq 0 ]
