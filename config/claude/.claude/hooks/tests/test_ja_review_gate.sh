#!/usr/bin/env bash
# ja-review-gate.py の回帰テスト。フックの入力の JSON を与え、止めるか通すかを確かめる。
# 受入シナリオ(value/001-ja-review-gate/acceptance/*.feature)の AC の番号を、各件の名前の先頭に書く。
set -uo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
GATE="$HERE/../ja-review-gate.py"
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT
export JA_REVIEW_STAMP_DIR="$TMP/stamps"
pass=0
fail=0

hook_input() { # $1 = command, $2 = cwd, $3 = tool_name
  python3 -c 'import json,sys; print(json.dumps({"tool_name":sys.argv[3],"tool_input":{"command":sys.argv[1]},"cwd":sys.argv[2]}))' "$1" "$2" "$3"
}

check() { # $1 = allow|deny, $2 = name, $3 = command, $4 = tool_name (省略すると Bash)
  local out code tool=Bash
  [ $# -ge 4 ] && tool=$4
  out=$(hook_input "$3" "$TMP" "$tool" | python3 "$GATE" 2>&1)
  code=$?
  if [ "$1" = deny ]; then
    if [ "$code" -eq 0 ] && grep -q '"permissionDecision": "deny"' <<<"$out"; then
      pass=$((pass + 1)); echo "ok   $2"
    else
      fail=$((fail + 1)); echo "FAIL $2 (止まるはずが通った: exit=$code out=$out)"
    fi
  else
    if [ "$code" -eq 0 ] && [ -z "$out" ]; then
      pass=$((pass + 1)); echo "ok   $2"
    else
      fail=$((fail + 1)); echo "FAIL $2 (通るはずが止まった: exit=$code out=$out)"
    fi
  fi
}

stamp() { python3 "$GATE" stamp "$@" >/dev/null; }

printf '日本語の本文である。\n' > "$TMP/ja.md"
printf 'English body.\n' > "$TMP/en.md"
printf 'repo: o/r\ntasks:\n  - title: 日本語の題\n' > "$TMP/tickets.yml"
mkdir -p "$TMP/sub" "$TMP/report" "$TMP/many"
for n in $(seq 1 501); do printf 'x\n' > "$TMP/many/$n.md"; done
printf '別の本文である。\n' > "$TMP/sub/ja.md"
printf '報告の本文である。\n' > "$TMP/report/README.md"

IFS= read -r -d '' CMD_STDIN_HEREDOC <<'X'
gh pr create --title t --body-file - <<'EOF'
日本語の本文
EOF
X
IFS= read -r -d '' CMD_SUBST_HEREDOC <<'X'
gh pr create --title t --body "$(cat <<'EOF'
日本語の本文
EOF
)"
X
IFS= read -r -d '' CMD_SUBST_HEREDOC_EN <<'X'
gh pr create --title t --body "$(cat <<'EOF'
English body.
EOF
)"
X
# shellcheck disable=SC2016  # $(cat ...) はフックが読む文字列で、ここでは展開しない
CMD_SUBST_CAT='gh issue create --title t --body "$(cat ja.md)"'
IFS= read -r -d '' CMD_WRITE_THEN_POST <<'X'
cat > new.md <<'EOF'
日本語の本文
EOF
gh issue create --title t --body-file new.md
X
# shellcheck disable=SC2016  # $D はフックが読む文字列で、ここでは展開しない
CMD_VAR_PATH='D=ja.md; gh issue create --title t --body-file "$D"'
IFS= read -r -d '' CMD_OTHER_JA_EN_HEREDOC <<'X'
git commit -m "日本語の題" && gh issue create --title t --body-file - <<'EOF'
English body.
EOF
X

IFS= read -r -d '' CMD_CONT_FILE <<'X'
gh issue create --title x \
  --body-file ja.md
X
IFS= read -r -d '' CMD_CONT_INLINE <<'X'
gh issue create \
  --body "日本語"
X
IFS= read -r -d '' CMD_COMMENT_LINE <<'X'
# make issue
gh issue create --title t --body "日本語"
X
IFS= read -r -d '' CMD_DEV_STDIN <<'X'
gh issue create -t t -F /dev/stdin <<'EOF'
日本語の本文
EOF
X
IFS= read -r -d '' CMD_MD_HEADING <<'X'
gh pr create --title t --body-file - <<'EOF'
## 何を
本文の段落である。
EOF
X
IFS= read -r -d '' CMD_BACKTICK_EN <<'X'
gh issue create --title t --body 'Use `foo` here'
X
IFS= read -r -d '' CMD_API_BACKTICK_EN <<'X'
gh api repos/o/r/issues/1/comments -f body='see `x` and $(y)'
X
IFS= read -r -d '' CMD_JA_TITLE_APOSTROPHE <<'X'
gh issue create --title '日本語の題' -F - <<'EOF'
It's english.
EOF
X

IFS= read -r -d '' CMD_TWO_HEREDOCS_JA_PR <<'X'
git commit -m "$(cat <<'EOF'
fix: add thing
EOF
)" && git push -u origin HEAD && gh pr create --title t --body "$(cat <<'EOF'
## 概要
日本語の本文
EOF
)"
X
IFS= read -r -d '' CMD_TWO_HEREDOCS_EN_PR <<'X'
git commit -m "$(cat <<'EOF'
修正: 日本語のコミットメッセージ
EOF
)" && gh pr create --title t --body "$(cat <<'EOF'
English body.
EOF
)"
X
IFS= read -r -d '' CMD_WRITE_EN_THEN_POST <<'X'
cat > new-en.md <<'EOF'
English only
EOF
gh issue create --title t --body-file new-en.md
X
IFS= read -r -d '' CMD_TEE_EN_THEN_POST <<'X'
cat <<'EOF' | tee new-en2.md >/dev/null
English only
EOF
gh issue create --title t --body-file new-en2.md
X
IFS= read -r -d '' CMD_CAT_HEREDOC_PIPE_EN <<'X'
cat <<'EOF' | gh issue create --title t -F -
English only
EOF
X
IFS= read -r -d '' CMD_CAT_HEREDOC_PIPE_JA <<'X'
cat <<'EOF' | gh issue create --title t -F -
日本語の本文
EOF
X
IFS= read -r -d '' CMD_MULTILINE_SQ_EN <<'X'
gh issue create --title t --body 'Use `foo` here
and $(bar) there'
X
printf 'repo: o/r\ntasks:\n  - title: English title\n' > "$TMP/en.yml"

# --- 止める: 記録のない日本語の本文 ---
check deny  "AC-3 同じ区切りの語のヒアドキュメントが 2 つあり、2 つ目が日本語の PR の本文" "$CMD_TWO_HEREDOCS_JA_PR"
check deny  "AC-3 cat のヒアドキュメントをパイプで渡す日本語の本文" "$CMD_CAT_HEREDOC_PIPE_JA"
check deny  "AC-5 本文のファイルが多すぎるディレクトリ" "publish-report proj many"
check deny  "AC-1 行の継続のあとの本文ファイル" "$CMD_CONT_FILE"
check deny  "AC-1 timeout のあとの gh" "timeout 60 gh issue create --title t --body-file ja.md"
check deny  "AC-1 if の中の gh" "if gh issue create --title t --body-file ja.md; then echo ok; fi"
check deny  "AC-1 gh issue new(create の別名)" "gh issue new --title t --body-file ja.md"
check deny  "AC-1 gh の前に値を付けた -R" "gh -Ro/r issue create --title t --body-file ja.md"
check deny  "AC-3 行の継続のあとの直接の本文" "$CMD_CONT_INLINE"
check deny  "AC-3 コメントの行のあとのコマンド" "$CMD_COMMENT_LINE"
check deny  "AC-3 /dev/stdin にヒアドキュメントで渡す" "$CMD_DEV_STDIN"
check deny  "AC-3 Markdown の見出しを含むヒアドキュメント" "$CMD_MD_HEADING"
check deny  "AC-3 bash -lc の中に直接書いた本文" "bash -lc 'gh issue create --title t --body 日本語'"
check deny  "AC-3 env -i bash -c の中に直接書いた本文" "env -i bash -c 'gh issue create --title t --body 日本語'"
check deny  "AC-1 gh pr create の本文ファイルが未記録" "gh pr create --title t --body-file ja.md"
check deny  "AC-1 gh issue create の -F が未記録" "gh issue create -R o/r -t t -F ja.md"
check deny  "AC-1 gh pr edit の本文ファイルが未記録" "git push -u origin x && gh pr edit 3 --body-file ja.md"
check deny  "AC-1 gh api の body=@ファイルが未記録" "gh api repos/o/r/issues -F title=t -F body=@ja.md"
check deny  "AC-1 本文をコマンド置換の cat で渡し、未記録" "$CMD_SUBST_CAT"
check deny  "AC-1 cd のあとの相対パスを cd 先で解く" "cd sub && gh issue create --title t --body-file ja.md"
check deny  "AC-2 gh issue comment の本文ファイルが未記録" "gh issue comment 158 -R o/r --body-file ja.md"
check deny  "AC-2 gh pr comment の本文ファイルが未記録" "gh pr comment 3 --body-file=ja.md"
check deny  "AC-2 gh pr review の本文ファイルが未記録" "gh pr review 3 --comment -F ja.md"

# --- 止める: コマンドに直接書いた日本語の本文 ---
check deny  "AC-3 --body に日本語" "gh pr create --title t --body '日本語の本文'"
check deny  "AC-3 -b に日本語" "gh issue comment 1 -b 日本語"
check deny  "AC-3 --body= に日本語" "gh issue create --title t --body=日本語"
check deny  "AC-3 ヒアドキュメントで標準入力から渡す" "$CMD_STDIN_HEREDOC"
check deny  "AC-3 コマンド置換のヒアドキュメント" "$CMD_SUBST_HEREDOC"
check deny  "AC-3 gh api の body に日本語" "gh api repos/o/r/issues/1/comments -f body=日本語"

check deny  "AC-1 gh の前に -R を置いたサブコマンド" "gh -R o/r issue create --title t --body-file ja.md"
check deny  "AC-1 gh の前に --repo を置いたサブコマンド" "gh --repo o/r pr create --title t --body 日本語"
check deny  "AC-1 値を付けた短い選択肢 -F" "gh issue create --title t -Fja.md"
check deny  "AC-2 値を付けた短い選択肢 -b" "gh issue comment 1 -b日本語"
check deny  "AC-2 gh issue close のコメント" "gh issue close 1 --comment 日本語のコメント"
check deny  "AC-2 gh pr close のコメント" "gh pr close 3 -c 日本語"
check deny  "AC-2 gh pr merge の本文ファイルが未記録" "gh pr merge 3 --squash --body-file ja.md"
check deny  "AC-3 パイプで標準入力に渡す本文ファイルが未記録" "cat ja.md | gh issue create --title t --body-file -"
check deny  "AC-3 < で標準入力に渡す本文ファイルが未記録" "gh issue create --title t --body-file - < ja.md"
check deny  "AC-3 echo をパイプで標準入力に渡す" "echo 日本語 | gh issue create --title t --body-file -"
check deny  "AC-3 標準入力の出どころを読めない" "some-generator | gh issue create --title t --body-file -"
check deny  "AC-3 bash -c の中に直接書いた本文" "bash -c 'gh issue create --title t --body 日本語'"
check deny  "AC-3 同じコマンドで本文ファイルを書いてから渡す" "$CMD_WRITE_THEN_POST"
check deny  "AC-3 未展開の変数を含むパス" "$CMD_VAR_PATH"
check deny  "AC-3 プロセス置換で渡す" "gh issue create --title t --body-file <(cat ja.md)"

# --- 止める: manifest と研究の報告 ---
check deny  "AC-4 apply.sh の manifest が未記録" "bash ~/.claude/skills/github-tickets/scripts/apply.sh tickets.yml"
# shellcheck disable=SC2088  # ~ はフックが展開する文字列である
check deny  "AC-5 publish-report の報告が未記録" "~/research-reports/bin/publish-report proj report"

# --- 通す: 記録した本文 ---
stamp "$TMP/ja.md" "$TMP/tickets.yml" "$TMP/report/README.md" "$TMP/sub/ja.md"
check allow "AC-6 記録した本文ファイル" "gh pr create --title t --body-file ja.md"
check allow "AC-6 記録した本文を gh api の body=@ で渡す" "gh api repos/o/r/issues -F title=t -F body=@ja.md"
check allow "AC-6 記録した本文をコマンド置換の cat で渡す" "$CMD_SUBST_CAT"
check allow "AC-6 記録した manifest" "apply.sh tickets.yml"
check allow "AC-6 記録した報告" "publish-report proj report"
check allow "AC-6 cd 先の記録した本文" "cd sub && gh issue create --title t --body-file ja.md"
check allow "AC-6 記録した本文をパイプで標準入力に渡す" "cat ja.md | gh issue create --title t --body-file -"
check allow "AC-6 記録した本文を < で標準入力に渡す" "gh issue create --title t --body-file - < ja.md"
check allow "AC-6 gh -R のあとの記録した本文" "gh -R o/r issue create --title t --body-file ja.md"

# --- 止める: 記録のあとで本文を変えた ---
printf '書き足した。\n' >> "$TMP/ja.md"
check deny  "AC-7 記録のあとで本文を変えた" "gh pr create --title t --body-file ja.md"

# --- 通す: 対象でない操作 ---
check allow "AC-8 英語の本文ファイル" "gh pr create --title t --body-file en.md"
check allow "AC-8 英語の本文を直接書く" "gh issue comment 1 --body 'LGTM'"
check allow "AC-8 英語の本文をコマンド置換のヒアドキュメントで渡す" "$CMD_SUBST_HEREDOC_EN"
check allow "AC-8 別のコマンドの日本語があっても英語のヒアドキュメントは通る" "$CMD_OTHER_JA_EN_HEREDOC"
check allow "AC-8 中黒と長音だけの英語の本文" "gh issue comment 1 --body 'A・B ー C'"
check allow "AC-8 英語のコメントで閉じる" "gh issue close 1 --comment 'Fixed in #2'"
check allow "AC-8 単一引用符の中のバッククォート" "$CMD_BACKTICK_EN"
check allow "AC-8 gh api の単一引用符の中のバッククォート" "$CMD_API_BACKTICK_EN"
check allow "AC-8 日本語の題と、アポストロフィを含む英語のヒアドキュメント" "$CMD_JA_TITLE_APOSTROPHE"
check allow "AC-8 cat < 英語のファイル をパイプで渡す" "cat < en.md | gh issue create --title t --body-file -"
check allow "AC-8 日本語のコミットメッセージと英語の PR の本文のヒアドキュメント" "$CMD_TWO_HEREDOCS_EN_PR"
check allow "AC-8 同じコマンドで英語の本文ファイルを書いてから渡す" "$CMD_WRITE_EN_THEN_POST"
check allow "AC-8 同じコマンドで英語の本文を tee で書いてから渡す" "$CMD_TEE_EN_THEN_POST"
check allow "AC-8 cat のヒアドキュメントをパイプで渡す英語の本文" "$CMD_CAT_HEREDOC_PIPE_EN"
check allow "AC-8 複数行の単一引用符の中のバッククォート" "$CMD_MULTILINE_SQ_EN"
check allow "AC-8 apply.sh の出力をリダイレクトする" "apply.sh en.yml > apply.log 2>&1"
check allow "AC-8 publish-report の出力をリダイレクトする" "publish-report proj en.md > pub.log 2>&1"
check allow "AC-8 日本語の題だけで本文がない" "gh issue create --title 日本語の題 --label x"
check allow "AC-8 ラベルだけの edit" "gh issue edit 158 -R o/r --remove-label auto-run --remove-label auto-running"
check allow "AC-8 apply.sh --verify" "apply.sh --verify tickets-unknown.yml"
check allow "AC-8 apply.sh --plan" "apply.sh tickets-unknown.yml --plan"
check allow "AC-8 読むだけの gh" "gh issue view 158 --comments"
check allow "AC-8 文字列の中の gh" "echo 'gh pr create --body 日本語'"
check allow "AC-8 関係のないコマンド" "ls -la"
check allow "AC-8 本文ファイルが存在しない" "gh pr create --title t --body-file missing.md"
check allow "AC-8 Bash 以外のツール" "gh pr create --body 日本語" Read

# --- 通す: フック自身の失敗では止めない ---
out=$(printf 'not json' | python3 "$GATE" 2>&1); code=$?
if [ "$code" -ne 2 ] && ! grep -q deny <<<"$out"; then
  pass=$((pass + 1)); echo "ok   AC-9 入力が壊れていても止めない"
else
  fail=$((fail + 1)); echo "FAIL AC-9 入力が壊れていても止めない (exit=$code out=$out)"
fi

# --- 拒否の理由に、場所と次の手順が書かれる ---
printf '理由を見るための本文である。\n' > "$TMP/reason.md"
out=$(hook_input "gh pr create --title t --body-file reason.md" "$TMP" Bash | python3 "$GATE")
if grep -q "$TMP/reason.md" <<<"$out" && grep -q 'ja-review スキル' <<<"$out" \
   && grep -q 'stamp' <<<"$out" && grep -q '再実行' <<<"$out"; then
  pass=$((pass + 1)); echo "ok   AC-11 拒否の理由に、場所と次の手順が書かれる"
else
  fail=$((fail + 1)); echo "FAIL AC-11 拒否の理由に、場所と次の手順が書かれる (out=$out)"
fi

# --- 記録と投稿を 1 つのコマンドにしたとき、それが原因であることを案内の先頭に出す(dotfiles#196) ---
LEAD='同じコマンドの中に記録(stamp)があることが、止めた原因である'
lead() { # $1 = yes|no(先頭の案内が出るか), $2 = name, $3 = command。どちらの場合も止まることを確かめる
  local out reason got=no
  out=$(hook_input "$3" "$TMP" Bash | python3 "$GATE")
  reason=$(python3 -c 'import json,sys; print(json.load(sys.stdin)["hookSpecificOutput"]["permissionDecisionReason"])' <<<"$out" 2>/dev/null)
  [[ "$reason" == "$LEAD"* ]] && got=yes
  if [ -n "$reason" ] && [ "$got" = "$1" ]; then
    pass=$((pass + 1)); echo "ok   $2"
  else
    fail=$((fail + 1)); echo "FAIL $2 (先頭の案内: 期待=$1 実際=$got out=$out)"
  fi
}
G='python3 ~/.claude/hooks/ja-review-gate.py'
mkdir -p "$TMP/draft"
printf '下書きの報告である。\n' > "$TMP/draft/README.md"
IFS= read -r -d '' CMD_WRITE_STAMP_POST <<'X'
cat > fresh.md <<'EOF'
日本語の本文
EOF
python3 ~/.claude/hooks/ja-review-gate.py stamp fresh.md && gh issue create --title t --body-file fresh.md
X
IFS= read -r -d '' CMD_LOOP_STAMP_POST <<'X'
for f in reason.md en.md; do python3 ~/.claude/hooks/ja-review-gate.py stamp "$f"; done && gh issue comment 1 --body-file reason.md
X
lead yes "AC-11 stamp と投稿を && でつなぐ" "$G stamp reason.md && gh pr create --title t --body-file reason.md"
lead yes "AC-11 stamp と投稿を改行で分けた 1 つのコマンド" "$G stamp reason.md"$'\n'"gh issue comment 1 --body-file reason.md"
lead yes "AC-11 絶対パスで stamp し、相対パスで渡す" "$G stamp $TMP/reason.md && gh pr create --title t --body-file reason.md"
lead yes "AC-11 cd のあとの stamp と投稿" "cd draft && $G stamp README.md && gh pr create --title t --body-file README.md"
lead yes "AC-11 複数のファイルを 1 回で stamp する" "$G stamp en.md reason.md && gh issue comment 1 --body-file reason.md"
lead yes "AC-11 stamp と apply.sh をつなぐ" "$G stamp reason.md && apply.sh reason.md"
lead yes "AC-11 ディレクトリを stamp し、publish-report に渡す" "$G stamp draft && publish-report proj draft"
lead yes "AC-11 書き込んだ本文を stamp し、投稿する" "$CMD_WRITE_STAMP_POST"
lead yes "AC-11 繰り返しの中で変数を stamp する" "$CMD_LOOP_STAMP_POST"
lead yes "AC-11 bash -c の中の stamp と投稿" "bash -c '$G stamp reason.md && gh pr create --title t --body-file reason.md'"
lead yes "AC-11 stamp のあとの bash -c の中の投稿" "$G stamp reason.md && bash -c 'gh pr create --title t --body-file reason.md'"
lead yes "AC-11 中身を読めない書き込みのあとの stamp と投稿" "printf '日本語' > made.md && $G stamp made.md && gh pr create --title t --body-file made.md"
lead yes "AC-11 python3 に選択肢を付けた stamp" "python3 -W ignore ~/.claude/hooks/ja-review-gate.py stamp reason.md && gh pr create --title t --body-file reason.md"
lead yes "AC-11 ワイルドカードで stamp する" "$G stamp rea*.md && gh pr create --title t --body-file reason.md"
lead no  "AC-11 一致しないワイルドカードの stamp" "$G stamp draft/*.md && gh pr create --title t --body-file reason.md"
lead no  "AC-11 標準入力のリダイレクト元は stamp の対象ではない" "$G stamp en.md < reason.md && gh pr create --title t --body-file reason.md"
OTHER='次の一覧には、ほかの原因で止めた本文もある'
mixed=$(hook_input "$G stamp reason.md && gh pr create --title t --body-file reason.md && gh issue comment 1 --body-file draft/README.md" "$TMP" Bash | python3 "$GATE")
single=$(hook_input "$G stamp reason.md && gh pr create --title t --body-file reason.md" "$TMP" Bash | python3 "$GATE")
if grep -q "$OTHER" <<<"$mixed" && ! grep -q "$OTHER" <<<"$single"; then
  pass=$((pass + 1)); echo "ok   AC-11 stamp していない本文も止めたときだけ、ほかの原因があると書かれる"
else
  fail=$((fail + 1)); echo "FAIL AC-11 stamp していない本文も止めたときだけ、ほかの原因があると書かれる (mixed=$mixed single=$single)"
fi
lead no  "AC-11 stamp がないコマンド" "gh pr create --title t --body-file reason.md"
lead no  "AC-11 別のファイルだけを stamp する" "$G stamp en.md && gh pr create --title t --body-file reason.md"
lead no  "AC-11 check は stamp ではない" "$G check reason.md && gh pr create --title t --body-file reason.md"
lead no  "AC-11 直接書いた本文は stamp と関係がない" "$G stamp reason.md && gh pr create --title t --body '日本語'"
out=$(hook_input "gh pr create --title t --body-file reason.md" "$TMP" Bash | python3 "$GATE")
if grep -q '記録は、投稿とは別のコマンドで先に実行する' <<<"$out"; then
  pass=$((pass + 1)); echo "ok   AC-11 手順に、記録を別のコマンドで先に実行すると書かれる"
else
  fail=$((fail + 1)); echo "FAIL AC-11 手順に、記録を別のコマンドで先に実行すると書かれる (out=$out)"
fi
stamp "$TMP/reason.md"
check allow "AC-6 別のコマンドで記録したあとの投稿" "gh pr create --title t --body-file reason.md"
check allow "AC-6 記録済みの本文を、もう一度 stamp し、投稿する" "$G stamp reason.md && gh pr create --title t --body-file reason.md"

# --- 止める: GitHub で後ろの文字までリンクになる URL(dotfiles#179)。記録があっても止める ---
printf '#16(https://github.com/o/r/issues/16)を直す。\n' > "$TMP/spread.md"
stamp "$TMP/spread.md"
check deny "#179 括弧の URL の直後に日本語が続く" "gh issue create --title t --body-file spread.md"
check deny "#179 直接書いた本文の URL の直後に英数字でない文字が続く" "gh issue comment 1 --body 'see https://example.com/a→next'"
# shellcheck disable=SC2016  # バッククォートは本文の Markdown のコードで、ここでは展開しない
printf '[#16](https://github.com/o/r/issues/16)を直す。<https://example.com/x>を見る。`#16(https://x.example/1)を`\n' > "$TMP/linked.md"
stamp "$TMP/linked.md"
check allow "#179 Markdown のリンク・山括弧・コードの中の URL" "gh issue create --title t --body-file linked.md"
printf 'See #16 (https://github.com/o/r/issues/16) for details.\n' > "$TMP/spaced.md"
check allow "#179 URL の後ろが空白" "gh issue create --title t --body-file spaced.md"

# --- 記録の確認 ---
if python3 "$GATE" check "$TMP/report/README.md" >/dev/null && ! python3 "$GATE" check "$TMP/ja.md" >/dev/null; then
  pass=$((pass + 1)); echo "ok   AC-10 check が記録の有無を終了コードで返す"
else
  fail=$((fail + 1)); echo "FAIL AC-10 check が記録の有無を終了コードで返す"
fi

echo "pass=$pass fail=$fail"
[ "$fail" -eq 0 ]
