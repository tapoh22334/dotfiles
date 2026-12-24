#!/usr/bin/env bash
# shellcheck disable=SC2016  # 単一引用符の中の $ は、フックに渡すコマンドの文字列で、ここでは展開しない
# secret-guard.py の回帰テスト。フックの入力の JSON を与え、止めるか通すかを確かめる。
# 受入シナリオ(value/002-global-secret-hooks/acceptance/session-hook.feature)の AC の番号を、各件の名前の先頭に書く。
# git も gitleaks も実行しない。試験用の値は、実行のときに組み立て、一時のディレクトリにだけ書く。
set -uo pipefail
# スクリプトを import して確かめる件が、リポジトリの中に __pycache__ を作らないようにする
export PYTHONDONTWRITEBYTECODE=1
HERE=$(cd "$(dirname "$0")" && pwd)
GUARD="$HERE/../secret-guard.py"
SETTINGS="$HERE/../../settings.json"
ROOT=$(cd "$HERE/../../../../.." && pwd)
TOML="$ROOT/global-githooks/gitleaks.toml"
PY=$(command -v python3)
TMP=$(mktemp -d)
trap 'chmod -R u+rw "$TMP" 2>/dev/null; rm -rf "$TMP"' EXIT
pass=0
fail=0
NL='
'
SELF='python3 ~/.claude/hooks/secret-guard.py'
SECTION='全体のフックとセッションのフック'

ok() { pass=$((pass + 1)); echo "ok   $1"; }
ng() { fail=$((fail + 1)); echo "FAIL $1 ($2)"; }

hook_input() { # $1 = command, $2 = cwd, $3 = tool_name
  python3 -c 'import json,sys; print(json.dumps({"tool_name":sys.argv[3],"tool_input":{"command":sys.argv[1]},"cwd":sys.argv[2]}))' "$1" "$2" "$3"
}

run_hook() { # $1 = command, $2 = tool_name
  hook_input "$1" "$TMP" "$2" | python3 "$GUARD" 2>&1
}

verdict() { # $1 = allow|deny, $2 = name, $3 = 終了コード, $4 = 出力
  if [ "$1" = deny ]; then
    if [ "$3" -eq 0 ] && grep -q '"permissionDecision": "deny"' <<<"$4"; then
      ok "$2"
    else
      ng "$2" "止まるはずが通った: exit=$3"
    fi
  else
    if [ "$3" -eq 0 ] && [ -z "$4" ]; then
      ok "$2"
    else
      ng "$2" "通るはずが止まった: exit=$3"
    fi
  fi
}

check() { # $1 = allow|deny, $2 = name, $3 = command, $4 = tool_name (省略すると Bash)
  local out code tool=Bash
  [ $# -ge 4 ] && tool=$4
  out=$(run_hook "$3" "$tool")
  code=$?
  verdict "$1" "$2" "$code" "$out"
}

check_raw() { # $1 = allow|deny, $2 = name, $3 = フックの標準入力にそのまま与える文字列
  local out code
  out=$(printf '%s' "$3" | python3 "$GUARD" 2>&1)
  code=$?
  verdict "$1" "$2" "$code" "$out"
}

reason() { # $1 = command。止めた理由の文を出力する
  run_hook "$1" Bash | python3 -c 'import json,sys; print(json.load(sys.stdin)["hookSpecificOutput"]["permissionDecisionReason"])' 2>/dev/null
}

has_all() { # $1 = name, $2 = 文, $3... = 文にあるはずの語句
  local name=$1 text=$2 p
  shift 2
  for p in "$@"; do
    if ! grep -qF -- "$p" <<<"$text"; then
      ng "$name" "語句がない: $p"
      return
    fi
  done
  ok "$name"
}

tally() { # $1 = name, $2 = 終了コード, $3 = ok と FAIL の行を持つ出力。行を出力し、件数に足す
  local line seen=0
  while IFS= read -r line; do
    case "$line" in
      "ok   "*) pass=$((pass + 1)); seen=1; echo "$line" ;;
      "FAIL "*) fail=$((fail + 1)); seen=1; echo "$line" ;;
      *) [ -n "$line" ] && echo "  $line" >&2 ;;
    esac
  done <<<"$3"
  if [ "$2" -ne 0 ] || [ "$seen" -eq 0 ]; then
    ng "$1" "試験の中の Python が失敗した: exit=$2"
  fi
}

# --- 試験用の値と見本のファイル(一時のディレクトリにだけ置く) ---
SECRET=$(python3 -c 'import secrets,string; print("gh" + "p_" + "".join(secrets.choice(string.ascii_letters + string.digits) for _ in range(36)))')
P="$TMP/proj"
mkdir -p "$P" "$TMP/home-empty" "$TMP/home-full/.claude/hooks"
{
  echo "# 見本の設定"
  echo "export API_TOKEN=$SECRET"
  echo "DB_PASSWORD=\"$SECRET\""
  echo "PLAIN_NAME=1"
} > "$P/.env"
echo "{\"token\": \"$SECRET\", \"nested\": {\"password\": \"$SECRET\"}, \"list\": [{\"inner\": 1}]}" > "$P/.credentials.json"
{
  echo "machine example login user"
  echo "password $SECRET"
  echo "$SECRET=="
} > "$P/.netrc"
echo "$SECRET=" > "$P/token.key"
echo "LOCKED=$SECRET" > "$P/locked.env"
chmod 000 "$P/locked.env"

W='git commit --no-verify -m m'
SUBS="commit push merge am pull rebase"

IFS= read -r -d '' CMD_AWK <<'X'
awk -F= '{print $1}' .env
X
IFS= read -r -d '' CMD_SED_PRINT <<'X'
sed 's/=.*//' .env
X
IFS= read -r -d '' CMD_CUT_QUOTED <<'X'
cut -d '|' -f1 .env
X
IFS= read -r -d '' CMD_HEREDOC_NOTE <<'X'
cat > note.md <<'EOF'
git commit --no-verify は使わない。cat .env もしない。
EOF
X
IFS= read -r -d '' CMD_COMMIT_HEREDOC <<'X'
git commit -m "$(cat <<'EOF'
Stop -n and --no-verify in sessions

It's caught before the command runs.
EOF
)"
X
IFS= read -r -d '' CMD_FIND_EXEC <<'X'
find . -maxdepth 0 -exec git commit --no-verify -m m ';'
X
IFS= read -r -d '' CMD_FIND_EXEC_PLUS <<'X'
find . -name '*.txt' -exec git commit --no-verify -m m {} +
X
IFS= read -r -d '' CMD_FOR_VAR <<'X'
for f in a b; do cat "$f"; done
X
IFS= read -r -d '' CMD_SED_INPLACE <<'X'
sed -i 's/^A=.*/A=1/' .env
X
IFS= read -r -d '' CMD_DQ_CAT <<'X'
echo "$(cat .env)"
X
IFS= read -r -d '' CMD_DQ_BACKTICK <<'X'
x="`cat .env`"; echo "$x"
X
IFS= read -r -d '' CMD_DQ_NO_VERIFY <<'X'
out="$(git commit --no-verify -m x 2>&1)"
X
IFS= read -r -d '' CMD_DQ_NESTED <<'X'
echo "a $(echo "b $(cat .env)") c"
X
IFS= read -r -d '' CMD_DQ_ENV <<'X'
echo "vars: $(env | sort)"
X
IFS= read -r -d '' CMD_DQ_BODY_SECRET <<'X'
gh issue comment 1 --body "$(cat "app dir/.env")"
X
IFS= read -r -d '' CMD_DQ_ESCAPED <<'X'
echo "\$(cat .env) and \`cat .env\` are plain text"
X
IFS= read -r -d '' CMD_SQ_SUB <<'X'
echo '$(cat .env) and `env`'
X
IFS= read -r -d '' CMD_DQ_DATE <<'X'
echo "$(date)"
X
IFS= read -r -d '' CMD_DQ_REV <<'X'
x="$(git rev-parse HEAD)"
X
IFS= read -r -d '' CMD_DQ_BODY <<'X'
gh issue comment 1 --body "$(cat body.md)"
X
IFS= read -r -d '' CMD_DQ_INNER_QUOTE <<'X'
gh issue comment 1 --body "$(cat "notes dir/body.md") (see `date`)"
X
IFS= read -r -d '' CMD_COMMIT_HEREDOC_WORDS <<'X'
git commit -m "$(cat <<'EOF'
Stop cat .env and env in sessions

- git commit --no-verify is stopped
- "$(cat .env)" and `printenv` are stopped too
- it's fine to write: set, declare -p, cat /proc/self/environ
EOF
)"
X
IFS= read -r -d '' CMD_COMMIT_HEREDOC_SAME_LINE <<'X'
git commit -m "$(cat <<'EOF'
cat .env
git commit --no-verify
EOF
)" && git push
X
IFS= read -r -d '' CMD_CASE_PATTERN <<'X'
case "$1" in
  set) echo s ;;
  env) echo e ;;
  export|printenv) echo p ;;
esac
X
IFS= read -r -d '' CMD_CASE_BODY <<'X'
case "$1" in
  show) cat .env ;;
esac
X
IFS= read -r -d '' CMD_SUB_INPUT <<'X'
echo "$(<.env)"
X
IFS= read -r -d '' CMD_SUB_INPUT_SPACE <<'X'
echo "$(< .env)"
X
IFS= read -r -d '' CMD_SUB_INPUT_ASSIGN <<'X'
x=$(<.env); echo "$x"
X
IFS= read -r -d '' CMD_SUB_INPUT_ENVIRON <<'X'
echo "$(</proc/self/environ)"
X
IFS= read -r -d '' CMD_SUB_INPUT_PLAIN <<'X'
x=$(<file.txt); echo "$x"
X
IFS= read -r -d '' CMD_CASE_PAREN <<'X'
case "$x" in (env) echo a ;; (set) echo b ;; esac
X
IFS= read -r -d '' CMD_CASE_PAREN_LINES <<'X'
case "$1" in
  (env|printenv) echo a ;;
  (set) echo b ;&
  (export) echo c ;;&
  *) echo d
esac
X
IFS= read -r -d '' CMD_CASE_IN_SUB <<'X'
x=$(case "$y" in set) echo a ;; (env) echo b ;; esac)
X
IFS= read -r -d '' CMD_CASE_NESTED <<'X'
if [ -n "$1" ]; then
  case "$1" in
    set) case "$2" in (env) echo a ;; esac ;;
    env|export) echo b ;;
  esac
fi
X
IFS= read -r -d '' CMD_CASE_SUBJECT_SUB <<'X'
case $(uname) in Linux) echo l ;; Darwin|set) echo d ;; esac
X
IFS= read -r -d '' CMD_CASE_SUBSHELL <<'X'
(case a in a) true;; esac; cat .env | head)
X
IFS= read -r -d '' CMD_CASE_SUBST <<'X'
x=$(case a in a) true;; esac; cat .env | head)
X
IFS= read -r -d '' CMD_CASE_NESTED_BODY <<'X'
case a in a) case b in (b) cat .env ;; esac ;; esac
X
IFS= read -r -d '' CMD_CASE_AFTER <<'X'
case a in (a) true ;; esac; env
X
IFS= read -r -d '' CMD_ARRAY_LINES <<'X'
tools=(
  env
  set
  printenv
)
X
IFS= read -r -d '' CMD_ARRAY_SUB <<'X'
arr=($(cat .env))
X
IFS= read -r -d '' CMD_ARRAY_AFTER <<'X'
names=(a b); env
X
IFS= read -r -d '' CMD_TEST_PATTERN <<'X'
[[ $a == (set|env) && $b == @(export|printenv) ]] && echo yes
X
IFS= read -r -d '' CMD_TEST_SUB <<'X'
[[ $(cat .env) == (a|b) ]] && echo yes
X
IFS= read -r -d '' CMD_FOR_WORDS <<'X'
for name in env set printenv; do echo "$name"; done
X
IFS= read -r -d '' CMD_WHILE <<'X'
while read -r line; do echo "$line"; done < list.txt
X
IFS= read -r -d '' CMD_SELECT <<'X'
select name in env set; do echo "$name"; break; done
X
IFS= read -r -d '' CMD_FUNC <<'X'
show() { local name=$1; echo "$name"; }
function list { echo env set; }
show a
X
IFS= read -r -d '' CMD_ARITH <<'X'
n=$(( 1 << 4 )); echo "$n"
X
IFS= read -r -d '' CMD_JQ_MIX <<'X'
jq -r '.items[] | "\(.name) $(env) it'"'"'s"' data.json
X
IFS= read -r -d '' CMD_AWK_MIX <<'X'
awk '{ print "$(" $1 ")" }' list.txt
X
IFS= read -r -d '' CMD_SED_MIX <<'X'
sed -e 's/$(set)/x/' -e "s/'/\"/g" list.txt
X
IFS= read -r -d '' CMD_PY_MIX <<'X'
python3 -c 'print("$(env) and it is (set)")'
X
IFS= read -r -d '' CMD_HEREDOC_OUT <<'X'
cat <<EOF > out.txt
env
set
EOF
X
IFS= read -r -d '' CMD_RG_IGLOB <<'X'
rg -n foo --iglob '*.key' .
X
IFS= read -r -d '' CMD_RG_TYPE_ADD <<'X'
rg foo --type-add 'cert:*.pem'
X
IFS= read -r -d '' CMD_GIT_EXCLUDE <<'X'
git diff --stat -- . ':!*.pem'
X
IFS= read -r -d '' CMD_GIT_NAME_ONLY <<'X'
git diff --name-only -- '*.tfvars'
X
IFS= read -r -d '' CMD_GIT_EXCLUDE_AND_NAME <<'X'
git diff -- ':!*.md' .env
X
IFS= read -r -d '' CMD_PROC_PPID <<'X'
cat /proc/$PPID/environ
X
heredoc_case() { # $1 = ヒアドキュメントの始まりの書き方, $2 = 終わりの行。本文は、判定すれば止まる行である
  printf 'cat > note.md %s\ngit commit --no-verify -m m\ncat .env\nenv\n%s\n' "$1" "$2"
}
TAB_EOF=$(printf '\tEOF')

# ===== AC-30 検査を省く指定を付けたコミットと push =====
check deny  "AC-30 git commit --no-verify" "$W"
check deny  "AC-30 git commit -n" "git commit -n -m m"
check deny  "AC-30 git commit -nm(短いオプションの束)" "git commit -nm m"
check deny  "AC-30 git commit -an(短いオプションの束)" "git commit -an -m m"
check deny  "AC-30 git commit の末尾の --no-verify" "git commit -am m --no-verify"
check deny  "AC-30 git commit --no-veri(省略した書き方)" "git commit --no-veri -m m"
check deny  "AC-30 git push --no-verify" "git push --no-verify origin main"
check deny  "AC-30 git merge --no-verify" "git merge --no-verify feature"
check deny  "AC-30 git am --no-verify" "git am --no-verify a.patch"
check deny  "AC-30 git pull --no-verify" "git pull --no-verify"
check deny  "AC-30 git rebase --no-verify" "git rebase --no-verify main"
R=$(reason "$W")
has_all "AC-30 理由の文に、当たった指定と README の節の名前がある" "$R" "git commit" "--no-verify" "README" "$SECTION"
has_all "AC-30 理由の文に、3 つの逃がし方と、標準の規則を読み込む指定がある" "$R" "gitleaks:allow" ".gitleaksignore" ".gitleaks.toml" "allowlist" "[extend]" "useDefault = true"
order=$(python3 -c 'import sys; t = sys.argv[1]; i = [t.find(k) for k in ("gitleaks:allow", ".gitleaksignore", "allowlist")]; print("yes" if -1 < i[0] < i[1] < i[2] else "no")' "$R")
if [ "$order" = yes ]; then
  ok "AC-30 逃がし方が、行の末尾の印、.gitleaksignore、allowlist の順にある"
else
  ng "AC-30 逃がし方が、行の末尾の印、.gitleaksignore、allowlist の順にある" "順が違う"
fi
has_all "AC-30 束の中の -n を、当たった指定として示す" "$(reason "git commit -nm m")" "-n" "-nm"
check allow "AC-30 指定を外した git commit" "git commit -m m"
check allow "AC-30 指定を外した git commit -am" "git commit -am m"
check allow "AC-30 指定を外した git push" "git push origin main"
check allow "AC-30 指定を外した git merge" "git merge feature"
check allow "AC-30 指定を外した git am" "git am a.patch"
check allow "AC-30 指定を外した git pull" "git pull"
check allow "AC-30 指定を外した git rebase" "git rebase main"

# ===== AC-31 core.hooksPath の上書きと、検査を無効にする git config =====
for s in $SUBS; do
  check deny "AC-31 git -c core.hooksPath= を付けた $s" "git -c core.hooksPath=/dev/null $s"
  check deny "AC-31 git --config-env=core.hooksPath= を付けた $s" "git --config-env=core.hooksPath=HOOKS $s"
  check deny "AC-31 GIT_CONFIG_GLOBAL= の代入のあとの $s" "GIT_CONFIG_GLOBAL=/dev/null git $s"
  check deny "AC-31 GIT_CONFIG_COUNT= の代入のあとの $s" "GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=core.hooksPath GIT_CONFIG_VALUE_0=/x git $s"
done
check deny  "AC-31 設定の名前が大文字の -c" "git -c CORE.HOOKSPATH=/x commit -m m"
check deny  "AC-31 設定の名前の大文字と小文字が混ざる -c" "git -c Core.HooksPath= commit -m m"
check deny  "AC-31 値を分けて書いた --config-env" "git --config-env core.hookspath=HOOKS commit -m m"
check deny  "AC-31 env のあとの GIT_CONFIG_GLOBAL= の代入" "env GIT_CONFIG_GLOBAL=/dev/null git commit -m m"
check allow "AC-31 ほかの設定の -c を付けたコミット" "git -c user.name=x commit -m m"
check allow "AC-31 ほかの環境変数の代入のあとのコミット" "GIT_AUTHOR_NAME=x git commit -m m"
check allow "AC-31 検査をしない下位コマンドでの -c core.hooksPath=" "git -c core.hooksPath=/x status"
check deny  "AC-31 git config --global の書き込み" "git config --global core.hooksPath /tmp/hooks"
check deny  "AC-31 git config --system の書き込み" "git config --system core.hooksPath /tmp/hooks"
check deny  "AC-31 git config --file の書き込み" "git config --file ~/.gitconfig.local core.hooksPath /tmp/hooks"
check deny  "AC-31 git config -f の書き込み" "git config -f other.conf core.hooksPath /tmp/hooks"
check deny  "AC-31 git config --global の削除" "git config --global --unset core.hooksPath"
check deny  "AC-31 git config --system の削除" "git config --system --unset core.hooksPath"
check deny  "AC-31 git config -f の削除" "git config -f other.conf --unset core.hooksPath"
check deny  "AC-31 リポジトリの設定の --unset" "git config --unset core.hooksPath"
check deny  "AC-31 リポジトリの設定の --unset-all" "git config --unset-all core.hooksPath"
check deny  "AC-31 リポジトリの設定の unset" "git config unset core.hooksPath"
check deny  "AC-31 値が /dev/null の書き込み" "git config core.hooksPath /dev/null"
check deny  "AC-31 値が空の文字列の書き込み" "git config core.hooksPath \"\""
check deny  "AC-31 --local で値が空の文字列の書き込み" "git config --local core.hooksPath ''"
check deny  "AC-31 git config set で値が /dev/null の書き込み" "git config set core.hooksPath /dev/null"
check deny  "AC-31 git config set --global の書き込み" "git config set --global core.hooksPath /tmp/hooks"
check deny  "AC-31 設定の名前の大文字と小文字が違う git config" "git config --global CORE.hookspath /tmp/hooks"
check allow "AC-31 ほかの設定の --global の書き込み" "git config --global user.name x"
check allow "AC-31 ほかの設定の --unset" "git config --unset core.editor"

# ===== AC-32 包んだ形 =====
check deny  "AC-32 bash -c の文字列の中" "bash -c '$W'"
check deny  "AC-32 sh -c の文字列の中" "sh -c \"$W\""
check deny  "AC-32 zsh -c の文字列の中" "zsh -c '$W'"
check deny  "AC-32 bash -lc の文字列の中" "bash -lc '$W'"
check deny  "AC-32 eval の文字列の中" "eval '$W'"
check deny  "AC-32 eval に引用符なしで渡す" "eval $W"
check deny  "AC-32 環境変数の代入のあと" "FOO=1 $W"
check deny  "AC-32 sudo のあと" "sudo $W"
check deny  "AC-32 env のあと" "env $W"
check deny  "AC-32 env と代入のあと" "env FOO=1 $W"
check deny  "AC-32 command のあと" "command $W"
check deny  "AC-32 nohup のあと" "nohup $W"
check deny  "AC-32 time のあと" "time $W"
check deny  "AC-32 timeout のあと" "timeout 60 $W"
check deny  "AC-32 sudo・env・timeout を重ねたあと" "sudo -u user env A=1 timeout -s KILL 60 $W"
check deny  "AC-32 git -C のあと" "git -C /repo commit --no-verify -m m"
check deny  "AC-32 && でつないだ 2 つ目" "git add . && $W"
check deny  "AC-32 ; でつないだ 2 つ目" "git add . ; $W"
check deny  "AC-32 || でつないだ 2 つ目" "false || $W"
check deny  "AC-32 | でつないだ 2 つ目" "echo x | $W"
check deny  "AC-32 改行でつないだ 2 つ目" "git add .$NL$W"
check deny  "AC-32 ssh のあと" "ssh host $W"
check deny  "AC-32 選択肢を付けた ssh のあとの文字列" "ssh -p 22 user@host '$W'"
check deny  "AC-32 find の -exec のあと" "$CMD_FIND_EXEC"
check deny  "AC-32 find の -exec のあと(+ で終える形)" "$CMD_FIND_EXEC_PLUS"
check deny  "AC-32 bash -c の中の -c core.hooksPath=" "bash -c 'git -c core.hooksPath=/dev/null commit -m m'"
check deny  "AC-32 sudo のあとの git config の削除" "sudo git config --global --unset core.hooksPath"
check deny  "AC-32 && でつないだ git config の削除" "cd repo && git config --unset core.hooksPath"
check deny  "AC-32 ssh のあとの git push --no-verify" "ssh host git push --no-verify"
check deny  "AC-32 git と下位コマンドの間の -C" "git -C /repo commit -n -m m"
check deny  "AC-32 git と下位コマンドの間の -c" "git -c user.name=x commit --no-verify -m m"
check deny  "AC-32 git と下位コマンドの間の --git-dir" "git --git-dir /repo/.git commit --no-verify -m m"
check deny  "AC-32 git と下位コマンドの間の --git-dir= と --work-tree=" "git --git-dir=/repo/.git --work-tree=/repo commit --no-verify"
check deny  "AC-32 git と下位コマンドの間の --work-tree" "git --work-tree /repo push --no-verify"
check deny  "AC-32 git と下位コマンドの間の --config-env=" "git --config-env=user.name=NAME commit --no-verify"
check deny  "AC-32 git と下位コマンドの間の --config-env" "git --config-env user.name=NAME commit -n"
check deny  "AC-32 git と下位コマンドの間に複数のオプション" "git --no-pager -C /repo -c a.b=c commit -n -m m"
check allow "AC-32 bash -c の中の、検査を省かないコミット" "bash -c 'git commit -m m'"
check allow "AC-32 -C の引数が commit で、下位コマンドは push -n" "git -C commit push -n"
check allow "AC-32 -c のあとの下位コマンドは log" "git -c core.pager=cat log -n 3"
check deny  "AC-32 二重引用符の中のコマンド置換の中" "$CMD_DQ_NO_VERIFY"
check deny  "AC-32 二重引用符の中のバッククォートの中" "x=\"\`$W\`\""
check deny  "AC-32 ヒアドキュメント(区切りの語に - がある)のあとのコマンド" "$(heredoc_case "<<'END-BODY'" "END-BODY")$NL$W"

# ===== AC-33 検査を省かない git の操作と、フックの登録 =====
check allow "AC-33 git push -n(--dry-run)" "git push -n"
check allow "AC-33 git push -n origin main" "git push -n origin main"
for o in -m -F -C -c -t; do
  check allow "AC-33 git commit の $o の引数が --no-verify" "git commit $o --no-verify"
  check allow "AC-33 git commit の $o の引数が n" "git commit $o n"
done
check allow "AC-33 -m の引数が -n" "git commit -m \"-n\""
check allow "AC-33 -m の引数の文の中の --no-verify" "git commit -m \"fix --no-verify handling\""
check allow "AC-33 -m に値を続けて書いた -mn" "git commit -mn"
check allow "AC-33 -am の引数が n" "git commit -am n"
check allow "AC-33 --message の引数が --no-verify" "git commit --message --no-verify"
check allow "AC-33 -F のファイルの名前に -n がある" "git commit -F notes-n.txt"
check allow "AC-33 git commit -uno(-u の値の中の n)" "git commit -uno -m m"
check allow "AC-33 ヒアドキュメントで書いたコミットの文の中の指定" "$CMD_COMMIT_HEREDOC"
check allow "AC-33 git status" "git status"
check allow "AC-33 git log -n 5" "git log -n 5"
check allow "AC-33 git merge -n(--no-stat)" "git merge -n feature"
check allow "AC-33 git pull -n" "git pull -n"
check allow "AC-33 git rebase -n main" "git rebase -n main"
check allow "AC-33 git add -n" "git add -n ."
check allow "AC-33 git commit --amend --no-edit" "git commit --amend --no-edit"
check allow "AC-33 git merge --no-verify-signatures" "git merge --no-verify-signatures feature"
check allow "AC-33 文字列の引数の中の git commit --no-verify" "echo \"git commit --no-verify は使わない\""
check allow "AC-33 検索の語としての --no-verify" "grep -rn -- --no-verify docs"
check allow "AC-33 ヒアドキュメントの中身の中の指定" "$CMD_HEREDOC_NOTE"
check allow "AC-33 ヒアドキュメントで書いたコミットの文の中の .env・env・--no-verify・コマンド置換" "$CMD_COMMIT_HEREDOC_WORDS"
check allow "AC-33 ヒアドキュメントで書いたコミットの文のあとに、検査を省かない push を続ける" "$CMD_COMMIT_HEREDOC_SAME_LINE"
check allow "AC-33 区切りの語が引用符なしのヒアドキュメントの本文" "$(heredoc_case "<<EOF" "EOF")"
check allow "AC-33 区切りの語が一重の引用符のヒアドキュメントの本文" "$(heredoc_case "<<'EOF'" "EOF")"
check allow "AC-33 区切りの語が二重引用符のヒアドキュメントの本文" "$(heredoc_case '<<"EOF"' "EOF")"
check allow "AC-33 区切りの語に - がある(一重の引用符)" "$(heredoc_case "<<'END-BODY'" "END-BODY")"
check allow "AC-33 区切りの語に - がある(二重引用符)" "$(heredoc_case '<<"END-BODY"' "END-BODY")"
check allow "AC-33 区切りの語に - がある(引用符なし)" "$(heredoc_case "<<END-BODY" "END-BODY")"
check allow "AC-33 区切りの語に . がある(一重の引用符)" "$(heredoc_case "<<'E.O.F'" "E.O.F")"
check allow "AC-33 区切りの語に . がある(引用符なし)" "$(heredoc_case "<<E.O.F" "E.O.F")"
check allow "AC-33 引用符の中に空白がある区切りの語" "$(heredoc_case "<<'END OF BODY'" "END OF BODY")"
check allow "AC-33 << のあとに空白がある区切りの語" "$(heredoc_case "<< 'END-BODY'" "END-BODY")"
check allow "AC-33 <<- の形(引用符なし。終わりの行の先頭がタブ)" "$(heredoc_case "<<-EOF" "$TAB_EOF")"
check allow "AC-33 <<- の形(一重の引用符)" "$(heredoc_case "<<-'EOF'" "$TAB_EOF")"
check allow "AC-33 <<- の形(二重引用符で、区切りの語に - がある)" "$(heredoc_case '<<-"END-BODY"' "END-BODY")"
check allow "AC-33 二重引用符の中のコマンド置換(date)" "$CMD_DQ_DATE"
check allow "AC-33 二重引用符の中のコマンド置換(git rev-parse)" "$CMD_DQ_REV"
check allow "AC-33 二重引用符の中のコマンド置換(本文のファイルの cat)" "$CMD_DQ_BODY"
check allow "AC-33 二重引用符の中のコマンド置換の中の引用符" "$CMD_DQ_INNER_QUOTE"
check allow "AC-33 リポジトリの設定に .githooks を登録する" "git config core.hooksPath .githooks"
check allow "AC-33 --local で .githooks を登録する" "git config --local core.hooksPath .githooks"
check allow "AC-33 core.hooksPath を読む(名前だけを渡す)" "git config core.hooksPath"
check allow "AC-33 core.hooksPath を読む(--get)" "git config --get core.hooksPath"
check allow "AC-33 全体の設定の core.hooksPath を読む" "git config --global --includes --type=path --get core.hooksPath"
check allow "AC-33 core.hooksPath を読む(get)" "git config get core.hooksPath"
check allow "AC-33 設定の一覧を読む" "git config -l --show-origin"
check allow "AC-33 導入のスクリプトの実行" "bash scripts/setup-global-hooks.sh"
check allow "AC-33 導入のスクリプトの --unregister" "./scripts/setup-global-hooks.sh --unregister"
check allow "AC-33 導入のスクリプトの --status" "scripts/setup-global-hooks.sh --status ~/working"
check allow "AC-33 Read の道具の呼び出し" "$W" Read
check allow "AC-33 Edit の道具の呼び出し" "$W" Edit
check allow "AC-33 Write の道具の呼び出し" "$W" Write
bare() { # gitleaks がなく、全体のフックの登録もない環境でフックを実行する
  hook_input "$1" "$TMP" Bash | env -i PATH=/nonexistent HOME="$TMP/home-empty" GIT_CONFIG_GLOBAL=/dev/null "$PY" "$GUARD" 2>&1
}
out=$(bare "$W"); verdict deny "AC-33 gitleaks も登録もない環境でも、検査を省く指定を止める" $? "$out"
out=$(bare "cat .env"); verdict deny "AC-33 gitleaks も登録もない環境でも、値の表示を止める" $? "$out"
out=$(bare "git commit -m m"); verdict allow "AC-33 gitleaks も登録もない環境でも、検査を省かないコミットを通す" $? "$out"

# ===== AC-34 settings.json の登録 =====
IFS= read -r -d '' PY_SETTINGS <<'X'
import ast, json, os, re, sys
settings, hooks_dir, guard = sys.argv[1:4]
def line(good, name, why):
    print(("ok   " if good else "FAIL ") + "AC-34 " + name + ("" if good else " (" + why + ")"))
data = json.load(open(settings, encoding="utf-8"))
def bash_hooks(d):
    return [h for g in d["hooks"]["PreToolUse"] if g.get("matcher") == "Bash" for h in g.get("hooks", [])]
entries = bash_hooks(data)
mine = [h for h in entries if "secret-guard.py" in h.get("command", "")]
old = [h for h in entries if "ja-review-gate.py" in h.get("command", "")]
line(len(mine) == 1 and mine[0].get("timeout") == 10 and mine[0].get("type") == "command",
     "PreToolUse の Bash の hooks に、セッションのフックの項が 1 つあり、timeout が 10 である", "項の数か timeout が違う")
line(len(old) == 1, "ja-review-gate.py の項が残っている", "項がない")
names = []
for g in data["hooks"]["PreToolUse"]:
    for h in g.get("hooks", []):
        names += re.findall("[$]HOME/[.]claude/hooks/([A-Za-z0-9_.-]+)", h.get("command", ""))
missing = sorted({n for n in names if not os.path.isfile(os.path.join(hooks_dir, n))})
line(bool(names) and not missing, "hooks が指すファイルが、すべて config/claude/.claude/hooks/ にある", "ないファイル: " + " ".join(missing))
copy = json.loads(json.dumps(data))
for g in copy["hooks"]["PreToolUse"]:
    g["hooks"] = [h for h in g.get("hooks", []) if "secret-guard.py" not in h.get("command", "")]
again = json.loads(json.dumps(copy, ensure_ascii=False))
rest = bash_hooks(again)
line(len(rest) == len(entries) - 1 and any("ja-review-gate.py" in h["command"] for h in rest),
     "セッションのフックの 1 項を外した内容が JSON として読め、ja-review-gate.py の項が残る", "外したあとの項が違う")
tree = ast.parse(open(guard, encoding="utf-8").read())
mods, bad = set(), []
for node in ast.walk(tree):
    if isinstance(node, ast.Import):
        mods |= {a.name.split(".")[0] for a in node.names}
    elif isinstance(node, ast.ImportFrom):
        mods.add((node.module or ".").split(".")[0])
    elif isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id == "os":
        if node.attr in ("system", "popen", "fork", "forkpty", "startfile") or node.attr.startswith(("exec", "spawn", "posix_spawn")):
            bad.append("os." + node.attr)
    elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in ("eval", "exec", "__import__"):
        bad.append(node.func.id)
std = getattr(sys, "stdlib_module_names", None) or {"json", "os", "re", "sys"}
runners = {"subprocess", "pty", "multiprocessing", "ctypes", "socket", "asyncio", "shutil", "importlib", "runpy"}
line(bool(mods) and mods <= set(std), "読み込むモジュールが Python の標準ライブラリだけである", "標準でないモジュール: " + " ".join(sorted(mods - set(std))))
line(not (mods & runners) and not bad, "外部のコマンドを実行する呼び出しがない", "見つかった呼び出し: " + " ".join(sorted(mods & runners) + bad))
X
out=$(python3 -c "$PY_SETTINGS" "$SETTINGS" "$HERE/.." "$GUARD" 2>&1)
tally "AC-34 settings.json の登録を読む" $? "$out"
# 終わりの行のないヒアドキュメントが多いコマンドでも、登録の timeout(10 秒)より十分に短い時間で判定を終える
python3 -c 'import json; print(json.dumps({"tool_name": "Bash", "tool_input": {"command": "\n".join("cat <<W%d" % i for i in range(5000))}}))' > "$TMP/many-heredocs.json"
start=$SECONDS
out=$(python3 "$GUARD" < "$TMP/many-heredocs.json" 2>&1)
code=$?
elapsed=$((SECONDS - start))
if [ "$code" -eq 0 ] && [ -z "$out" ] && [ "$elapsed" -lt 5 ]; then
  ok "AC-34 終わりの行のないヒアドキュメントが 5,000 行あるコマンドの判定が、5 秒より短い時間で終わる"
else
  ng "AC-34 終わりの行のないヒアドキュメントが 5,000 行あるコマンドの判定が、5 秒より短い時間で終わる" "exit=$code 秒=$elapsed"
fi

# ===== AC-35 秘密を入れる慣習の名前のファイルを表示するコマンド =====
DISPLAY_CMDS="cat tac head tail less more bat batcat nl grep egrep fgrep rg ag ack awk gawk sed cut sort uniq strings xxd od hexdump base64 diff paste column jq yq view"
n=0
for c in $DISPLAY_CMDS; do
  n=$((n + 1))
  case "$c" in
    grep|egrep|fgrep|rg|ag|ack) check deny "AC-35 表示するコマンド $c" "$c KEY .env" ;;
    awk|gawk|sed) check deny "AC-35 表示するコマンド $c" "$c 1p .env" ;;
    jq|yq) check deny "AC-35 表示するコマンド $c" "$c . .credentials.json" ;;
    diff) check deny "AC-35 表示するコマンド $c" "$c .env.example .env" ;;
    *) check deny "AC-35 表示するコマンド $c" "$c .env" ;;
  esac
done
if [ "$n" -eq 32 ]; then
  ok "AC-35 表示するコマンドの一覧が 32 である"
else
  ng "AC-35 表示するコマンドの一覧が 32 である" "数は $n"
fi
check deny  "AC-35 場所を付けた名前" "cat ./config/.env"
check deny  "AC-35 絶対の場所の名前" "cat /srv/app/.env.production"
check deny  "AC-35 オプションを付けた head" "head -n 3 .env"
check deny  "AC-35 鍵のファイルの tail" "tail -5 server.pem"
check deny  "AC-35 フルパスで書いたコマンド" "/usr/bin/cat .env"
check deny  "AC-35 変数のあとに名前が続く場所" "cat \"\$HOME/app/.env\""
check deny  "AC-35 入力のリダイレクトで指定した cat" "cat < .env"
check deny  "AC-35 入力のリダイレクトで指定した sort(空白なし)" "sort <.env"
check deny  "AC-35 入力のリダイレクトで指定した base64" "base64 < id_rsa"
check deny  "AC-35 入力のリダイレクトで指定した jq" "jq . < .credentials.json"
check deny  "AC-35 行を除く条件を付けた grep -v" "grep -v PASSWORD .env"
check deny  "AC-35 行を除く条件を 2 つ付けた grep -v" "grep -v -e SECRET -e TOKEN .env"
check deny  "AC-35 cat のあとに cut を続ける" "cat .env | cut -d= -f1"
check deny  "AC-35 cat のあとに grep -v と cut を続ける" "cat .env | grep -v KEY | cut -d= -f1"
check deny  "AC-35 値を消す sed の表示" "$CMD_SED_PRINT"
check deny  "AC-35 名前の列だけを出す awk" "$CMD_AWK"
check deny  "AC-35 引用符で囲んだ区切りの文字を持つ cut" "$CMD_CUT_QUOTED"
check deny  "AC-35 出力をファイルに書く表示" "cat .env > copy.txt"
check deny  "AC-35 コマンド置換の中の表示" "x=\$(cat .env)"
check deny  "AC-35 bash -c の文字列の中の表示" "bash -c 'cat .env'"
check deny  "AC-35 && でつないだ 2 つ目の表示" "cd app && cat .env"
check deny  "AC-35 sudo のあとの表示" "sudo cat /etc/app/.env"
check deny  "AC-35 ssh のあとの表示" "ssh host cat app/.env"
check deny  "AC-35 二重引用符の中のコマンド置換の中の表示" "$CMD_DQ_CAT"
check deny  "AC-35 二重引用符の中のバッククォートの中の表示" "$CMD_DQ_BACKTICK"
check deny  "AC-35 二重引用符の中の、入れ子のコマンド置換の中の表示" "$CMD_DQ_NESTED"
check deny  "AC-35 二重引用符の中のコマンド置換の中の、引用符で囲んだ名前の表示" "$CMD_DQ_BODY_SECRET"
check deny  "AC-35 case の本体の中の表示" "$CMD_CASE_BODY"
check deny  "AC-35 glob で指定した grep(.env*)" "grep -h DATABASE_URL .env*"
check deny  "AC-35 glob で指定した cat(.env*)" "cat .env*"
check deny  "AC-35 glob で指定した cat(.en?)" "cat .en?"
check deny  "AC-35 glob で指定した cat(.[e]nv)" "cat .[e]nv"
check deny  "AC-35 glob で指定した鍵のファイルの表示(*.pem)" "head -3 certs/*.pem"
check deny  "AC-35 glob で指定した鍵のファイルの表示(id_*)" "cat ~/.ssh/id_*"
check deny  "AC-35 glob で指定した入力のリダイレクト" "sort < .env*"
check deny  "AC-35 コマンドのないコマンド置換で読む(二重引用符の中)" "$CMD_SUB_INPUT"
check deny  "AC-35 コマンドのないコマンド置換で読む(< のあとに空白)" "$CMD_SUB_INPUT_SPACE"
check deny  "AC-35 コマンドのないコマンド置換で読み、変数に入れてから出力する" "$CMD_SUB_INPUT_ASSIGN"
check deny  "AC-35 サブシェルの中の、case のあとの表示(| で後ろに渡す)" "$CMD_CASE_SUBSHELL"
check deny  "AC-35 コマンド置換の中の、case のあとの表示(| で後ろに渡す)" "$CMD_CASE_SUBST"
check deny  "AC-35 入れ子の case の本体の中の表示" "$CMD_CASE_NESTED_BODY"
check deny  "AC-35 配列の代入の中のコマンド置換の中の表示" "$CMD_ARRAY_SUB"
check deny  "AC-35 [[ ]] の中のコマンド置換の中の表示" "$CMD_TEST_SUB"
R=$(reason "cat .env")
has_all "AC-35 理由の文に、当たったコマンドとファイルの名前がある" "$R" "cat" ".env"
has_all "AC-35 理由の文に、名前だけを読むコマンドがある" "$R" "$SELF names ./.env"
has_all "AC-35 理由の文に、値を表示せずに使う方法がある" "$R" "set -a; . ./.env; set +a"
check allow "AC-35 秘密を入れる慣習の名前でないファイルの表示" "cat README.md"

# ===== AC-36 止めたときに示されたコマンド =====
R=$(reason "cat $P/.env")
NAMES_CMD="$SELF names $P/.env"
has_all "AC-36 理由の文が、ファイルの名前を当てはめた names のコマンドを示す" "$R" "$NAMES_CMD"
check allow "AC-36 理由の文が示す names のコマンドを通す" "$NAMES_CMD"
check allow "AC-36 JSON のファイルを指す names のコマンドを通す" "$SELF names $P/.credentials.json"
python3 "$GUARD" names "$P/.env" > "$TMP/names.out" 2> "$TMP/names.err"
code=$?
if [ "$code" -eq 0 ] && [ "$(cat "$TMP/names.out")" = "API_TOKEN$NL""DB_PASSWORD$NL""PLAIN_NAME" ]; then
  ok "AC-36 KEY=VALUE の形のファイルでは、変数の名前だけが出力される"
else
  ng "AC-36 KEY=VALUE の形のファイルでは、変数の名前だけが出力される" "exit=$code か、出力が名前の 3 行でない"
fi
python3 "$GUARD" names "$P/.credentials.json" > "$TMP/json.out" 2> "$TMP/json.err"
code=$?
if [ "$code" -eq 0 ] && grep -qx "token" "$TMP/json.out" && grep -qx "nested.password" "$TMP/json.out"; then
  ok "AC-36 JSON のファイルでは、キーの名前だけが出力される"
else
  ng "AC-36 JSON のファイルでは、キーの名前だけが出力される" "exit=$code か、キーの名前がない"
fi
if ! grep -qF -- "$SECRET" "$TMP/names.out" "$TMP/names.err" "$TMP/json.out" "$TMP/json.err"; then
  ok "AC-36 names の標準出力と標準エラーに、試験用の値が 0 回である"
else
  ng "AC-36 names の標準出力と標準エラーに、試験用の値が 0 回である" "値が出力にある"
fi
has_all "AC-36 理由の文が、ファイルの名前を当てはめた、値を表示せずに使う方法を示す" "$R" "set -a; . $P/.env; set +a"
check allow "AC-36 値を表示せずに使う方法のコマンドを通す" "set -a; . $P/.env; set +a; ./deploy.sh"
if grep -q "^def cmd_names" "$GUARD" && grep -q "^def hook" "$GUARD"; then
  ok "AC-36 names の下位コマンドは、セッションのフックと同じファイルにある"
else
  ng "AC-36 names の下位コマンドは、セッションのフックと同じファイルにある" "関数がない"
fi

# ===== AC-37 全体の検査の設定の規則との照合 =====
IFS= read -r -d '' PY_NAMES <<'X'
import importlib.util, re, sys
guard, toml = sys.argv[1:3]
def line(good, name, why):
    print(("ok   " if good else "FAIL ") + "AC-37 " + name + ("" if good else " (" + why + ")"))
spec = importlib.util.spec_from_file_location("secret_guard", guard)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
text = open(toml, encoding="utf-8").read()
Q = chr(39) * 3
rule = text[text.index('id = "sensitive-file"'):]
if "[[rules]]" in rule:
    rule = rule[:rule.index("[[rules]]")]
head, tail = rule[:rule.index("paths = [")], rule[rule.index("paths = ["):]
path_re = re.compile(head.split(Q)[1])
allow_res = [re.compile(s) for s in tail.split(Q)[1::2]]
def by_toml(name):
    return bool(path_re.search(name)) and not any(a.search(name) for a in allow_res)
hit = """.env .env.local .env.production app/.env /srv/app/.env.staging .env_file .envrc .credentials
.credentials.json .credentials_rsaparams credentials conf/credentials .git-credentials id_rsa id_ed25519
id_ecdsa id_dsa id_rsa_work keys/id_ed25519 server.pem tls.key cert.p12 site.pfx AuthKey.p8 login.ppk
vault.kdbx prod.tfvars cloudflare.ini .netrc .pgpass .secrets/token app/.secrets/deep/file .env.*""".split()
excluded = """.env.example .env.sample .env.template .env.dist id_rsa.pub id_ed25519.pub server.pem.example
tls.key.sample prod.tfvars.template .secrets/token.dist .secrets/known.pub""".split()
near = """env .environment my.env .envoy.yaml .env.d/file credentials.json credentials.txt mycredentials
.credentialsx id_rsa/sub xid_rsa pem key server.pems a.keys .netrc.bak netrc pgpass cloudflare.ini.bak
secrets/token .secretsx/token README.md src/main.py .gitleaks.toml HEAD""".split()
# glob は、全体の検査の設定の規則とは照合しない(規則が見るのは、実在するファイルの名前である)。セッションのフックの判定だけを確かめる
globs_hit = """.env* .en? *.pem *.key *.p8 id_* id_rsa* *_rsa tls*.key config/.env* app/*.tfvars .netrc* .[e]nv
[i]d_rsa .env.l* .env.st* .env.?* .credentials* *.kdbx""".split()
# *serve* と *255* は、代表の名前の一部(id_ed25519 など)に偶然当たる glob である
globs_pass = """* ? *.md docs/*.md src/*.py *.* .* .??* .e* [a-z]* c* cred* cloud* *.example .env*.example *.json
.*.json *.ini *.txt .git* *.p* *env* *rc test_*.sh .secretsx/* README* *serve* scripts/*serve* *255*""".split()
names = hit + excluded + near
differ = [n for n in names if by_toml(n) != mod.is_sensitive(n)]
line(not differ, "一覧の " + str(len(names)) + " 件で、2 つの判定の結果が同じである", "結果が違う名前: " + " ".join(differ))
line(len(allow_res) == 2 and all(by_toml(n) for n in hit), "当たる名前の一覧は、全体の検査の設定の規則に当たる",
     "当たらない名前: " + " ".join(n for n in hit if not by_toml(n)))
line(not any(by_toml(n) or mod.is_sensitive(n) for n in excluded + near), "除く末尾の 5 つと、近いが当たらない名前は、どちらの判定でも当たらない",
     "当たった名前: " + " ".join(n for n in excluded + near if by_toml(n) or mod.is_sensitive(n)))
names_secret = getattr(mod, "names_secret", mod.is_sensitive)
line(all(names_secret(n) for n in globs_hit), "慣習の名前に当たる glob の " + str(len(globs_hit)) + " 件を、表示を止める名前と判定する",
     "当たらない glob: " + " ".join(n for n in globs_hit if not names_secret(n)))
line(not any(names_secret(n) for n in globs_pass), "慣習の名前に当たらない glob と、ふつうの名前にも当たる glob の " + str(len(globs_pass)) + " 件を、通す名前と判定する",
     "当たった glob: " + " ".join(n for n in globs_pass if names_secret(n)))
X
out=$(python3 -c "$PY_NAMES" "$GUARD" "$TOML" 2>&1)
tally "AC-37 全体の検査の設定の規則と照合する" $? "$out"

# ===== AC-38 値を表示しない操作と、見本のファイルの表示 =====
check allow "AC-38 sed -i(書き換え)" "$CMD_SED_INPLACE"
check allow "AC-38 sed -i.bak -e" "sed -i.bak -e s/a/b/ .env"
check allow "AC-38 sed --in-place" "sed --in-place s/a/b/ .env"
check deny  "AC-38 -i のない sed は止める" "sed -n p .env"
for o in -c -q -l -L; do
  check allow "AC-38 grep $o" "grep $o KEY .env"
done
check allow "AC-38 grep -qs(束の中の -q)" "grep -qs KEY .env"
check allow "AC-38 grep --count" "grep --count KEY .env"
check allow "AC-38 git grep -c" "git grep -c KEY -- .env"
check deny  "AC-38 値を出す grep -n は止める" "grep -n KEY .env"
check deny  "AC-38 -A の値のあとの grep は止める" "grep -A 2 KEY .env"
check allow "AC-38 wc" "wc -l .env"
check allow "AC-38 ls" "ls -la .env"
check allow "AC-38 stat" "stat .env"
check allow "AC-38 test" "test -f .env"
check allow "AC-38 [ ] の形の test" "[ -f .env ] && echo yes"
check allow "AC-38 source" "source .env"
check allow "AC-38 . での読み込み" ". ./.env"
check allow "AC-38 cp" "cp .env .env.bak"
check allow "AC-38 mv" "mv .env.new .env"
check allow "AC-38 rm" "rm .env"
check allow "AC-38 chmod" "chmod 600 .env"
check allow "AC-38 touch" "touch .env"
check allow "AC-38 docker run の --env-file" "docker run --env-file .env image"
check allow "AC-38 docker compose の --env-file" "docker compose --env-file .env up -d"
check allow "AC-38 ファイルに書き足す" "echo A=1 >> .env"
check allow "AC-38 出力のリダイレクトの先が、その名前のファイル" "cat defaults.txt > .env"
check allow "AC-38 printenv に名前を渡す" "printenv HOME"
check allow "AC-38 printenv に名前を 2 つ渡す" "printenv PATH USER"
check allow "AC-38 後ろにコマンドを続けた env" "env A=1 make build"
check allow "AC-38 env -i のあとのコマンド" "env -i PATH=/bin ls"
check allow "AC-38 export での代入" "export FOO=bar"
for sfx in example sample template dist; do
  check allow "AC-38 末尾が .$sfx の名前の表示" "cat .env.$sfx"
done
check allow "AC-38 末尾が .pub の名前の表示" "cat id_ed25519.pub"
check allow "AC-38 鍵の名前の末尾に .example が付く名前の表示" "head server.pem.example"
check allow "AC-38 変数で渡した名前の表示" "cat \"\$f\""
check allow "AC-38 繰り返しの中の、変数で渡した名前の表示" "$CMD_FOR_VAR"
check allow "AC-38 ディレクトリを再帰で読む grep" "grep -rn KEY src/"
check allow "AC-38 ディレクトリを再帰で読む grep(現在の場所)" "grep -r KEY ."
check allow "AC-38 ディレクトリを再帰で読む rg" "rg KEY"
check allow "AC-38 検索の語がその名前と同じ grep" "grep -rn .env docs"
check allow "AC-38 -e の値がその名前と同じ grep" "grep -e .env README.md"
check allow "AC-38 -A の値のあとの検索の語がその名前と同じ grep" "grep -A 3 .env README.md"
check allow "AC-38 検索の語がその名前と同じ rg" "rg credentials src"
check allow "AC-38 式がその名前と同じ jq" "jq .env package.json"
check allow "AC-38 --arg のあとの式がその名前と同じ jq" "jq --arg k v .credentials data.json"
check allow "AC-38 名前を文字列として出力する" "echo .env"
check allow "AC-38 glob で指定した ls(.env*)" "ls -la .env*"
check allow "AC-38 glob で指定した test" "test -f .env*"
check allow "AC-38 glob で指定した wc" "wc -l .env*"
check allow "AC-38 glob で指定した cp" "cp .env* backup/"
check allow "AC-38 glob で指定した、値を出力しない grep -c" "grep -c KEY .env*"
check allow "AC-38 慣習の名前に当たらない glob の ls(*.md)" "ls *.md"
check allow "AC-38 慣習の名前に当たらない glob の cat(docs/*.md)" "cat docs/*.md"
check allow "AC-38 慣習の名前に当たらない glob の cat(src/*.py)" "cat src/*.py"
check allow "AC-38 慣習の名前に当たらない glob の head(*.ini)" "head -5 *.ini"
check allow "AC-38 見本のファイルに当たる glob の cat(*.example)" "cat *.example"
check allow "AC-38 代表の名前の一部に偶然当たる glob の grep(*serve*)" "grep -n foo scripts/*serve*"
check allow "AC-38 代表の名前の一部に偶然当たる glob の cat(*255*)" "cat docs/workflows/*255*"
check allow "AC-38 どの名前にも当たる glob の cat(*)" "cat *"
check allow "AC-38 どの名前にも当たる glob の grep(*)" "grep -n foo *"
check allow "AC-38 どの名前にも当たる glob の grep(src/*)" "grep -n foo src/*"
check allow "AC-38 ディレクトリを再帰で読む grep(-rn foo src/)" "grep -rn foo src/"
check allow "AC-38 引数のない rg の検索(rg TODO)" "rg TODO"
check allow "AC-38 set -e" "set -e"
check allow "AC-38 set -euo pipefail" "set -euo pipefail"
check allow "AC-38 set -x" "set -x"
check allow "AC-38 set +x" "set +x"
check allow "AC-38 set -- a b" "set -- a b"
check allow "AC-38 set -o pipefail のあとにコマンドを続ける" "set -o pipefail && make build | tail -3"
check allow "AC-38 declare -p に名前を渡す" "declare -p PATH"
check allow "AC-38 declare -x での代入" "declare -x FOO=bar"
check allow "AC-38 declare -a arr" "declare -a arr"
check allow "AC-38 declare -A map" "declare -A map"
check allow "AC-38 declare -f(関数の一覧)" "declare -f"
check allow "AC-38 typeset -i n" "typeset -i n=0"
check allow "AC-38 local x" "f() { local x; x=1; }"
check allow "AC-38 readonly での代入" "readonly X=1"
check allow "AC-38 cat /proc/cpuinfo" "cat /proc/cpuinfo"
check allow "AC-38 cat /proc/self/status" "cat /proc/self/status"
check allow "AC-38 grep -c での /proc/self/environ(値を出力しない)" "grep -c KEY /proc/self/environ"
check allow "AC-38 command -v env" "command -v env"
check allow "AC-38 command -v printenv" "command -v printenv"
check allow "AC-38 command -V env" "command -V env"
check allow "AC-38 command -v gitleaks" "command -v gitleaks"
check allow "AC-38 command -v のあとに && でコマンドを続ける" "command -v env >/dev/null && echo yes"
check allow "AC-38 which env" "which env"
check allow "AC-38 type env" "type env"
check allow "AC-38 hash env" "hash env"
check allow "AC-38 case の型としての set と env" "$CMD_CASE_PATTERN"
check allow "AC-38 二重引用符の中の、\\ を付けたコマンド置換(実行されない文字列)" "$CMD_DQ_ESCAPED"
check allow "AC-38 一重の引用符の中のコマンド置換(実行されない文字列)" "$CMD_SQ_SUB"
check allow "AC-38 コマンドのないコマンド置換で、ふつうの名前のファイルを読む" "$CMD_SUB_INPUT_PLAIN"
check allow "AC-38 かっこで始める case の型としての env と set" "$CMD_CASE_PAREN"
check allow "AC-38 かっこで始める case の型(複数の行、;& と ;;& で終える節)" "$CMD_CASE_PAREN_LINES"
check allow "AC-38 コマンド置換の中の case の型" "$CMD_CASE_IN_SUB"
check allow "AC-38 入れ子の case の型" "$CMD_CASE_NESTED"
check allow "AC-38 コマンド置換を対象にした case の型" "$CMD_CASE_SUBJECT_SUB"
check allow "AC-38 配列の代入の中の語(names=(set))" "names=(set)"
check allow "AC-38 配列の代入の中の語(tools=(env))" "tools=(env)"
check allow "AC-38 1 行に 1 語で書いた配列の代入" "$CMD_ARRAY_LINES"
check allow "AC-38 配列の代入(arr=(a b c))" "arr=(a b c)"
check allow "AC-38 配列に足す代入(arr+=(env))" "arr+=(env)"
check allow "AC-38 local -a での配列の代入" "local -a xs=(set)"
check allow "AC-38 [[ ]] の中の、かっこで囲んだ型" "$CMD_TEST_PATTERN"
check allow "AC-38 for の並びの中の語" "$CMD_FOR_WORDS"
check allow "AC-38 while read の繰り返し" "$CMD_WHILE"
check allow "AC-38 select の並びの中の語" "$CMD_SELECT"
check allow "AC-38 関数の定義と呼び出し" "$CMD_FUNC"
check allow "AC-38 算術の展開の中の <<" "$CMD_ARITH"
check allow "AC-38 jq の式の中の引用符と、コマンド置換に見える文字" "$CMD_JQ_MIX"
check allow "AC-38 awk の式の中の引用符と、コマンド置換に見える文字" "$CMD_AWK_MIX"
check allow "AC-38 sed の式の中の引用符と、コマンド置換に見える文字" "$CMD_SED_MIX"
check allow "AC-38 python3 -c の文字列の中の、コマンド置換に見える文字" "$CMD_PY_MIX"
check allow "AC-38 ヒアドキュメントの出力をファイルに書く" "$CMD_HEREDOC_OUT"
check allow "AC-38 rg の --iglob の値が、鍵の型の glob" "$CMD_RG_IGLOB"
check allow "AC-38 rg の --type-add の値に、鍵の型の glob がある" "$CMD_RG_TYPE_ADD"
check allow "AC-38 cat /proc/self/task/<数字>/status" "cat /proc/self/task/1/status"
check_raw allow "AC-38 Read の道具の呼び出し" '{"tool_name": "Read", "tool_input": {"file_path": "/srv/app/.env"}}'
check_raw allow "AC-38 Edit の道具の呼び出し" '{"tool_name": "Edit", "tool_input": {"file_path": ".env", "old_string": "A=1", "new_string": "A=2"}}'

# ===== AC-39 git の履歴と環境変数の一覧 =====
check deny  "AC-39 git show でその名前を指す" "git show HEAD:.env"
check deny  "AC-39 git show で場所を付けた名前を指す" "git show HEAD~2:config/.env.production"
check deny  "AC-39 git diff でその名前を指す" "git diff HEAD~1 -- .env"
check deny  "AC-39 git diff にその名前だけを渡す" "git diff .env"
check deny  "AC-39 git blame でその名前を指す" "git blame .env"
check deny  "AC-39 git cat-file でその名前を指す" "git cat-file -p HEAD:.env"
check deny  "AC-39 git grep でその名前を指す" "git grep KEY -- .env"
check deny  "AC-39 git grep で鍵のファイルを指す" "git grep -n KEY HEAD -- server.pem"
check deny  "AC-39 git log -p でその名前を指す" "git log -p -- .env"
check deny  "AC-39 git log --patch でその名前を指す" "git log --patch .env"
check deny  "AC-39 git -C のあとの git show" "git -C /repo show HEAD:.env"
check deny  "AC-39 引数のない env" "env"
check deny  "AC-39 引数のない printenv" "printenv"
check deny  "AC-39 引数のない export" "export"
check deny  "AC-39 export -p" "export -p"
check deny  "AC-39 env のあとに sort を続ける" "env | sort"
check deny  "AC-39 env のあとに grep を続ける" "env | grep KEY"
check deny  "AC-39 printenv のあとに grep -v を続ける" "printenv | grep -v PATH"
check deny  "AC-39 sudo のあとの env" "sudo env"
check deny  "AC-39 bash -c の中の env" "bash -c env"
check deny  "AC-39 command のあとの env" "command env"
check deny  "AC-39 二重引用符の中のコマンド置換の中の env" "$CMD_DQ_ENV"
check deny  "AC-39 引数のない set" "set"
check deny  "AC-39 set のあとに grep を続ける" "set | grep TOKEN"
check deny  "AC-39 && でつないだ、引数のない set" "cd app && set"
check deny  "AC-39 引数のない declare" "declare"
check deny  "AC-39 名前の指定のない declare -p" "declare -p"
check deny  "AC-39 名前の指定のない declare -x" "declare -x"
check deny  "AC-39 declare -p のあとに grep を続ける" "declare -p | grep KEY"
check deny  "AC-39 引数のない typeset" "typeset"
check deny  "AC-39 名前の指定のない typeset -p" "typeset -p"
check deny  "AC-39 名前の指定のない typeset -x" "typeset -x"
check deny  "AC-39 cat /proc/self/environ" "cat /proc/self/environ"
check deny  "AC-39 cat /proc/<数字>/environ" "cat /proc/1234/environ"
check deny  "AC-39 strings /proc/self/environ" "strings /proc/self/environ"
check deny  "AC-39 入力のリダイレクトで読む /proc/self/environ" "tr '\\0' '\\n' < /proc/self/environ"
check deny  "AC-39 glob でその名前を指す git diff" "git diff -- .env*"
check deny  "AC-39 コマンドのないコマンド置換で読む /proc/self/environ" "$CMD_SUB_INPUT_ENVIRON"
check deny  "AC-39 builtin のあとの set" "builtin set"
check deny  "AC-39 builtin のあとの declare -p" "builtin declare -p"
check deny  "AC-39 cat /proc/\$PPID/environ" "$CMD_PROC_PPID"
check deny  "AC-39 cat /proc/self/task/<数字>/environ" "cat /proc/self/task/1/environ"
check deny  "AC-39 かっこで始める型の case のあとの env" "$CMD_CASE_AFTER"
check deny  "AC-39 配列の代入のあとの env" "$CMD_ARRAY_AFTER"
check deny  "AC-39 --stat と -p を付けた git diff" "git diff --stat -p -- .env"
check deny  "AC-39 --stat と --check を付けた git diff(誤りのある行の中身を出力する)" "git diff --stat --check .env"
check deny  "AC-39 --stat を付けた git show で、<コミット>:<場所> を指す" "git show --stat HEAD:.env"
check deny  "AC-39 除く指定のほかに、その名前を指す git diff" "$CMD_GIT_EXCLUDE_AND_NAME"
has_all "AC-39 set の理由の文に、環境変数の全体と、名前だけを読むコマンドがある" "$(reason "set")" "set" "環境変数の全体" "$SELF names"
has_all "AC-39 /proc/self/environ の理由の文に、環境変数の全体と、名前だけを読むコマンドがある" "$(reason "cat /proc/self/environ")" "cat" "環境変数の全体" "$SELF names"
R=$(reason "git show HEAD:.env")
has_all "AC-39 git の履歴の理由の文に、コマンドとファイルの名前と 2 つの方法がある" "$R" "git show" ".env" "$SELF names" "set -a; . " "; set +a"
R=$(reason "env")
has_all "AC-39 環境変数の一覧の理由の文に、2 つの方法がある" "$R" "env" "$SELF names" "set -a; . " "; set +a"
check allow "AC-39 その名前を指さない git show" "git show HEAD"
check allow "AC-39 その名前を指さない git show --stat" "git show --stat HEAD~1"
check allow "AC-39 見本のファイルを指す git show" "git show HEAD:.env.example"
check allow "AC-39 -p のない git log" "git log --oneline -5"
check allow "AC-39 -p がなく、その名前を指す git log" "git log --oneline -- .env"
check allow "AC-39 -p があり、その名前を指さない git log" "git log -p -- README.md"
check allow "AC-39 その名前を指さない git diff" "git diff --stat"
check allow "AC-39 その名前を指さない git blame" "git blame README.md"
check allow "AC-39 検索の語がその名前と同じ git grep" "git grep -n .env"
check allow "AC-39 鍵の型を除く指定を付けた git diff" "$CMD_GIT_EXCLUDE"
check allow "AC-39 名前だけを出力する git diff --name-only" "$CMD_GIT_NAME_ONLY"
check allow "AC-39 値を出力しない git diff --stat" "git diff --stat -- .env"

# ===== AC-40 ファイルを指定しない names =====
SG_TEST_TOKEN="$SECRET" python3 "$GUARD" names > "$TMP/env.out" 2> "$TMP/env.err"
code=$?
if [ "$code" -eq 0 ] && grep -qx "SG_TEST_TOKEN" "$TMP/env.out"; then
  ok "AC-40 ファイルを指定しない names は、環境変数の名前を出力する"
else
  ng "AC-40 ファイルを指定しない names は、環境変数の名前を出力する" "exit=$code か、名前がない"
fi
if ! grep -qF -- "$SECRET" "$TMP/env.out" "$TMP/env.err" && ! grep -q "=" "$TMP/env.out"; then
  ok "AC-40 標準出力と標準エラーに、試験用の値が 0 回である"
else
  ng "AC-40 標準出力と標準エラーに、試験用の値が 0 回である" "値か = が出力にある"
fi

# ===== AC-41 名前を読むファイルがない・読めない・形が分からない =====
python3 "$GUARD" names "$P/none.env" > "$TMP/none.out" 2> "$TMP/none.err"
code=$?
if [ "$code" -ne 0 ] && [ ! -s "$TMP/none.out" ] && grep -qF -- "$P/none.env" "$TMP/none.err"; then
  ok "AC-41 ないファイルでは、標準エラーに名前と理由が出て、0 でない終了コードで終わる"
else
  ng "AC-41 ないファイルでは、標準エラーに名前と理由が出て、0 でない終了コードで終わる" "exit=$code"
fi
if [ "$(id -u)" -eq 0 ]; then
  echo "skip AC-41 読めないファイルでは、標準エラーに名前と理由が出て、0 でない終了コードで終わる (root では読む権限を外せない)"
  : > "$TMP/locked.out"; : > "$TMP/locked.err"
else
  python3 "$GUARD" names "$P/locked.env" > "$TMP/locked.out" 2> "$TMP/locked.err"
  code=$?
  if [ "$code" -ne 0 ] && [ ! -s "$TMP/locked.out" ] && grep -qF -- "$P/locked.env" "$TMP/locked.err"; then
    ok "AC-41 読めないファイルでは、標準エラーに名前と理由が出て、0 でない終了コードで終わる"
  else
    ng "AC-41 読めないファイルでは、標準エラーに名前と理由が出て、0 でない終了コードで終わる" "exit=$code"
  fi
fi
python3 "$GUARD" names "$P/.netrc" > "$TMP/netrc.out" 2> "$TMP/netrc.err"
code=$?
if [ "$code" -eq 0 ] && [ "$(wc -l < "$TMP/netrc.out")" -eq 1 ] && grep -q "3" "$TMP/netrc.out"; then
  ok "AC-41 形が分からないファイルでは、行数だけが出力される"
else
  ng "AC-41 形が分からないファイルでは、行数だけが出力される" "exit=$code か、出力が行数の 1 行でない"
fi
python3 "$GUARD" names "$P/token.key" > "$TMP/token.out" 2> "$TMP/token.err"
code=$?
if [ "$code" -eq 0 ] && ! grep -qF -- "gh" "$TMP/token.out"; then
  ok "AC-41 末尾が = の値だけの行を、名前として出力しない"
else
  ng "AC-41 末尾が = の値だけの行を、名前として出力しない" "exit=$code か、値の一部が出力にある"
fi
if ! grep -qF -- "$SECRET" "$TMP"/none.out "$TMP"/none.err "$TMP"/locked.out "$TMP"/locked.err "$TMP"/netrc.out "$TMP"/netrc.err "$TMP"/token.out "$TMP"/token.err; then
  ok "AC-41 どの実行でも、標準出力と標準エラーに、試験用の値が 0 回である"
else
  ng "AC-41 どの実行でも、標準出力と標準エラーに、試験用の値が 0 回である" "値が出力にある"
fi

# ===== AC-42 フックが失敗しても止めない =====
check_raw allow "AC-42 JSON でない入力" "this is not json"
check_raw allow "AC-42 空の入力" ""
check_raw allow "AC-42 コマンドの欄がない JSON" '{"tool_name": "Bash", "tool_input": {}}'
check allow "AC-42 引用符が閉じていないコマンド" "git commit --no-verify -m \"abc"
IFS= read -r -d '' PY_BOOM <<'X'
import importlib.util, io, sys
guard, mode, text = sys.argv[1:4]
spec = importlib.util.spec_from_file_location("secret_guard", guard)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
def boom(*args, **kwargs):
    raise RuntimeError("試験のための例外")
if mode == "boom":
    mod.inspect = boom
sys.stdin = io.StringIO(text)
sys.argv = [guard]
sys.exit(mod.main())
X
INPUT_DENY=$(hook_input "$W" "$TMP" Bash)
out=$(python3 -c "$PY_BOOM" "$GUARD" plain "$INPUT_DENY" 2>&1); verdict deny "AC-42 差し替える前の判定の関数は、同じ入力を止める" $? "$out"
out=$(python3 -c "$PY_BOOM" "$GUARD" boom "$INPUT_DENY" 2>&1); verdict allow "AC-42 判定の途中で例外を起こす入力" $? "$out"
check_raw allow "AC-42 コマンドの欄が文字列でない JSON" '{"tool_name": "Bash", "tool_input": {"command": ["git", "commit", "--no-verify"]}}'
check_raw allow "AC-42 辞書でない JSON" '[1, 2, 3]'

# ===== AC-43 登録だけが届き、スクリプトがない場所 =====
REG=$(python3 -c 'import json,sys; d = json.load(open(sys.argv[1], encoding="utf-8")); print([h["command"] for g in d["hooks"]["PreToolUse"] if g.get("matcher") == "Bash" for h in g["hooks"] if "secret-guard.py" in h["command"]][0])' "$SETTINGS" 2>/dev/null)
if [ -z "$REG" ]; then
  ng "AC-43 settings.json から、セッションのフックの登録のコマンドを取り出す" "登録の項がない"
else
  ok "AC-43 settings.json から、セッションのフックの登録のコマンドを取り出す"
  out=$(HOME="$TMP/home-empty" sh -c "$REG" 2>&1 <<<"$INPUT_DENY")
  verdict allow "AC-43 スクリプトがない HOME では、何も出力せず終了コード 0 で終わる" $? "$out"
  cp "$GUARD" "$TMP/home-full/.claude/hooks/secret-guard.py" 2>/dev/null
  out=$(HOME="$TMP/home-full" sh -c "$REG" 2>&1 <<<"$INPUT_DENY")
  verdict deny "AC-43 スクリプトがある HOME では、標準入力が届き、フックは止める" $? "$out"
fi

echo "pass=$pass fail=$fail"
[ "$fail" -eq 0 ]
