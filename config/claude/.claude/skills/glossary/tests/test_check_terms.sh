#!/bin/bash
# check_terms.py の回帰テスト。一時の HOME を使い、実際の ~/.claude は読まない
set -euo pipefail
script="$(cd "$(dirname "$0")/../scripts" && pwd)/check_terms.py"
shared="$(cd "$(dirname "$0")/../../../guides" && pwd)/glossary.md"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
mkdir -p "$tmp/home/.claude/guides" "$tmp/work"
cp "$shared" "$tmp/home/.claude/guides/glossary.md"
fail=0
check() { # 名前 期待する終了コード 期待する文字列 本文
  printf '%s\n' "$4" > "$tmp/work/a.md"
  local out code=0
  out=$(cd "$tmp" && HOME="$tmp/home" python3 "$script" work) || code=$?
  if [ "$code" = "$2" ] && [[ "$out" == *"$3"* ]]; then
    echo "ok   $1"
  else
    echo "FAIL $1 (exit $code): $out"
    fail=1
  fi
}
check "共通の用語集を既定で読む" 1 '「暫定裁定」→「暫定の判断」' '暫定裁定として記録する。'
check "定義された語だけなら通る" 0 '避ける表現なし' '暫定の判断として記録し、本人に見せる。'
check "使い分ける語は指摘しない" 0 '避ける表現なし' '製品の利用者が開くページである。'
# shellcheck disable=SC2016  # バッククォートは Markdown のコードの印で、展開させない
check "コードの中は見ない" 0 '避ける表現なし' '`暫定裁定` という文字列を探す。'
exit $fail
