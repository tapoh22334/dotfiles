#!/usr/bin/env bash
# リポジトリのシェルのファイルを、版を固定した ShellCheck で検査する。CI と手元の両方が、このスクリプトを実行する。
# 手元に導入済みの shellcheck は使わない。版が違うと、CI だけが失敗するためである(dotfiles#238)。
# 実行ファイルは、最初の実行で取得し、sha256 を確かめて ~/.cache に置く。
#
# 版を更新するときは、version と 4 つの sha256 を書き換える。値は、次のコマンドが出力する。
#   gh api repos/koalaman/shellcheck/releases/latest --jq '.tag_name, (.assets[] | .name + " " + .digest)'
set -euo pipefail

version=v0.12.0
case "$(uname -s).$(uname -m)" in
  Linux.x86_64)
    platform=linux.x86_64
    sha256=11b3672390576d2dc9d7172d52d51a90f917100b07e0f840a1a96bcc6bc9294e
    ;;
  Linux.aarch64)
    platform=linux.aarch64
    sha256=67c620344c90f87fe229844d537bc45499c9e6bb93efeb136d0ccf05b6f51aed
    ;;
  Darwin.arm64)
    platform=darwin.aarch64
    sha256=c014f7e5f766d68c9ce6f2cd322f8c2b7e531dc7ad7f008b30ec76b6d606a307
    ;;
  Darwin.x86_64)
    platform=darwin.x86_64
    sha256=5d7d970bb3b1f4bbc085bb832931732628969873df9e13678cd0204ab540fc65
    ;;
  *)
    echo "shellcheck.sh: この環境($(uname -s) $(uname -m))の sha256 を登録していない" >&2
    exit 1
    ;;
esac

cd "$(dirname "$0")/.."

cache="${XDG_CACHE_HOME:-$HOME/.cache}/dotfiles-shellcheck"
bin="$cache/shellcheck-$version.$platform"
if [ ! -x "$bin" ]; then
  mkdir -p "$cache"
  tmp=$(mktemp -d "$cache/tmp.XXXXXX")
  trap 'rm -rf "$tmp"' EXIT
  curl -fsSL --retry 3 -o "$tmp/sc.tar.gz" \
    "https://github.com/koalaman/shellcheck/releases/download/$version/shellcheck-$version.$platform.tar.gz"
  if command -v sha256sum >/dev/null 2>&1; then
    echo "$sha256  $tmp/sc.tar.gz" | sha256sum -c - >/dev/null
  else
    echo "$sha256  $tmp/sc.tar.gz" | shasum -a 256 -c - >/dev/null
  fi
  tar -xzf "$tmp/sc.tar.gz" -C "$tmp"
  mv "$tmp/shellcheck-$version/shellcheck" "$bin"
fi

# 検査するのは、シェルのファイルの名前を持つものと、名前に . がなく、実行でき、1 行目がシェルを指すものである。
# 除くもの:
#   *.zsh と .zshrc  ShellCheck は zsh に対応していない(SC1071)
#   fzfbookmark      bash から ruby -x で自身を再実行するファイルで、後半は Ruby である
is_shell() { # $1 = ファイル
  local name=${1##*/} first=""
  if [ ! -f "$1" ] || [ -L "$1" ]; then return 1; fi
  case "$name" in
    *.zsh | .zshrc | fzfbookmark) return 1 ;;
    *.sh | *.bash | *.ksh | *.shlib) return 0 ;;
    .bashrc | bashrc | .bash_* | bash_profile | .profile | profile) return 0 ;;
    *.*) return 1 ;;
  esac
  [ -x "$1" ] || return 1
  IFS= read -r first <"$1" 2>/dev/null || true
  [[ $first =~ ^#!\ */[^\ ]*/(env\ +(-S\ +)?)?(ba|da|k|a)?sh(\ |$) ]]
}

"$bin" --version | sed -n 's/^version: /ShellCheck /p'
rc=0
count=0
while IFS= read -r -d '' f; do
  is_shell "$f" || continue
  count=$((count + 1))
  "$bin" --format=gcc "./$f" || rc=1
done < <(git ls-files -z --cached --others --exclude-standard)

if [ "$count" -eq 0 ]; then
  echo "shellcheck.sh: 検査するファイルが見つからない" >&2
  exit 1
fi
echo "検査したファイル: $count 件"
exit "$rc"
