#!/usr/bin/env bash
# 全体の git のフック(global-githooks/)を、このマシンに登録する。何度実行してもよい。
#
#   引数なし                  マシンごとの設定(~/.gitconfig.local)に core.hooksPath を書く
#   --status <ディレクトリ>...  配下の作業ツリーごとに、全体のフックを呼んでいるかを 1 行で出力する
#   --install-shim <リポジトリ> core.hooksPath が自身の .git/hooks を指すリポジトリに、全体のフックを呼ぶファイルを置く
#   --unregister              マシンごとの設定から core.hooksPath を消す(戻し方)
#
# 管理している config/git/.gitconfig には書かない(取り込んだ全マシンで有効になるためである)。
# --install-shim で指定されたリポジトリの .git/hooks のほかに、リポジトリの設定とフックを変えない。
# macOS の標準の bash(3.2)でも読める書き方にする。
set -u

script_dir=$(cd "$(dirname "$0")" && pwd)
local_config="${HOME:-}/.gitconfig.local"
# 呼び出すファイルの印である。global-githooks/secret-guard-hook の SHIM_MARK と同じにする(全体のフックは、この印のあるファイルを実行しない)。
SHIM_MARK="secret-guard-shim"

# gitleaks を探す、PATH のほかの場所である。global-githooks/secret-guard-hook の一覧と同じにする。
GITLEAKS_FALLBACK_DIRS="/home/linuxbrew/.linuxbrew/bin:/opt/homebrew/bin:/usr/local/bin:${HOME:-}/.local/bin:${HOME:-}/go/bin"

find_gitleaks() {
  local found dir old_ifs
  if found=$(command -v gitleaks 2>/dev/null) && [ -n "$found" ]; then
    printf '%s\n' "$found"
    return 0
  fi
  old_ifs=$IFS
  IFS=:
  for dir in $GITLEAKS_FALLBACK_DIRS; do
    if [ -f "$dir/gitleaks" ] && [ -x "$dir/gitleaks" ]; then
      IFS=$old_ifs
      printf '%s\n' "$dir/gitleaks"
      return 0
    fi
  done
  IFS=$old_ifs
  return 1
}

usage() {
  cat <<'EOF'
使い方:
  setup-global-hooks.sh                         全体のフックを、このマシンに登録する
  setup-global-hooks.sh --status <ディレクトリ>...  配下の作業ツリーが、全体のフックを呼んでいるかを出力する
  setup-global-hooks.sh --install-shim <リポジトリ> 自身の .git/hooks を core.hooksPath にしているリポジトリに、全体のフックを呼ぶファイルを置く
  setup-global-hooks.sh --unregister            登録を消す
EOF
}

global_hooks_path() { git config --global --includes --type=path --get core.hooksPath 2>/dev/null; }
local_hooks_path() { [ -f "$local_config" ] && git config --file "$local_config" --type=path --get core.hooksPath 2>/dev/null; }
is_exec() { [ -f "$1" ] && [ -x "$1" ]; }

register() {
  local gitleaks main_tree target current written
  if ! gitleaks=$(find_gitleaks); then
    echo "gitleaks が見つからないため、全体のフックを登録しなかった。" >&2
    echo "  gitleaks を導入する: brew install gitleaks(このリポジトリの Brewfile にある)" >&2
    echo "  ほかの導入の方法: https://github.com/gitleaks/gitleaks#installing" >&2
    echo "  探した場所: PATH、$GITLEAKS_FALLBACK_DIRS" >&2
    return 1
  fi
  # git worktree で作った作業ツリーから実行しても、git worktree list の先頭は主の作業ツリーを指す。
  main_tree=$(git -C "$script_dir" worktree list --porcelain 2>/dev/null | sed -n '1s/^worktree //p')
  if [ -z "$main_tree" ]; then
    echo "このスクリプトがある場所が git のリポジトリでないため、登録しなかった: $script_dir" >&2
    return 1
  fi
  target="$main_tree/global-githooks"
  if ! is_exec "$target/pre-commit" || ! is_exec "$target/pre-push"; then
    echo "主の作業ツリーに全体のフックがないため、登録しなかった: $target" >&2
    echo "  主の作業ツリーに、全体のフックを含む版を取り込んでから実行する。" >&2
    return 1
  fi

  current=$(global_hooks_path || true)
  written=$(local_hooks_path || true)
  if [ -n "$current" ] && [ "$current" != "$target" ]; then
    echo "全体の設定に、別の core.hooksPath が既にあるため、書き換えなかった: $current" >&2
    echo "  その値を使わないなら、消してから実行する。" >&2
    echo "    $0 --unregister   (マシンごとの設定 $local_config にある値を消す)" >&2
    echo "    $0" >&2
    echo "  ほかのファイルにある値は、git config --global --show-origin --get core.hooksPath で場所を確かめる。" >&2
    return 1
  fi
  if [ -n "$written" ] && [ "$written" != "$target" ]; then
    echo "マシンごとの設定に、別の core.hooksPath が既にあるため、書き換えなかった: $written" >&2
    echo "  その値を使わないなら、$0 --unregister で消してから、$0 を実行する。" >&2
    return 1
  fi
  if [ "$current" = "$target" ]; then
    echo "全体のフックは登録してある: core.hooksPath = $target(gitleaks: $gitleaks)"
    return 0
  fi

  if ! git config --file "$local_config" core.hooksPath "$target"; then
    echo "マシンごとの設定に書けなかった: $local_config" >&2
    return 1
  fi
  current=$(global_hooks_path || true)
  if [ "$current" != "$target" ]; then
    echo "登録が有効になっていない。$local_config に core.hooksPath を書いたが、全体の設定から読めない。" >&2
    echo "  理由: 全体の設定(~/.gitconfig)が、$local_config を include していない。" >&2
    echo "  全体の設定に次の 2 行を足すか、このリポジトリの config/git を stow で配置してから、もう一度実行する。" >&2
    echo "    [include]" >&2
    echo "    	path = ~/.gitconfig.local" >&2
    return 1
  fi
  echo "全体のフックを登録した: core.hooksPath = $target(gitleaks: $gitleaks)"
  echo "  独自の core.hooksPath を持つ作業ツリーは、$0 --status <ディレクトリ> で確かめる。"
  echo "  戻し方: $0 --unregister"
}

unregister() {
  local rest
  if [ -n "$(local_hooks_path || true)" ]; then
    if ! git config --file "$local_config" --unset-all core.hooksPath; then
      echo "マシンごとの設定から消せなかった: $local_config" >&2
      return 1
    fi
    echo "マシンごとの設定から core.hooksPath を消した: $local_config"
  else
    echo "マシンごとの設定に core.hooksPath はない: $local_config"
  fi
  rest=$(global_hooks_path || true)
  if [ -n "$rest" ]; then
    echo "全体の設定には、ほかのファイルに core.hooksPath が残っている: $rest" >&2
    echo "  git config --global --show-origin --get core.hooksPath で場所を確かめる。" >&2
  fi
  return 0
}

# 作業ツリーの、全体の設定でない core.hooksPath の値を出力する。なければ、何も出力しない。
own_hooks_path() { # $1 = 作業ツリー
  local line scope
  line=$(git -C "$1" config --show-scope --type=path --get core.hooksPath 2>/dev/null) || return 0
  scope=${line%%	*}
  case "$scope" in
    local | worktree) printf '%s\n' "${line#*	}" ;;
  esac
}

# フックのファイルに、SECRET_GUARD_NO_CHAIN を付けて全体のフックを呼ぶ記述があるかを確かめる。
calls_global() { # $1 = フックのファイル
  [ -f "$1" ] && grep -q -F 'SECRET_GUARD_NO_CHAIN=1' "$1" && grep -q -F 'core.hooksPath' "$1"
}

status() {
  local global broken dir gitpath tree top own hooks verdict
  global=$(global_hooks_path || true)
  broken=0
  if [ -z "$global" ]; then
    echo "全体の設定に core.hooksPath がない。どの作業ツリーも、全体のフックを呼んでいない。" >&2
  elif ! is_exec "$global/pre-commit" || ! is_exec "$global/pre-push"; then
    broken=1
    echo "検査が実行されない状態である。全体の設定の core.hooksPath が指す場所に、全体のフックの pre-commit か pre-push がない: $global" >&2
  fi
  for dir in "$@"; do
    if [ ! -d "$dir" ]; then
      echo "ディレクトリでない: $dir" >&2
      continue
    fi
    find "$dir" -name .git -prune -print 2>/dev/null | sort | while IFS= read -r gitpath; do
      tree=${gitpath%/.git}
      top=$(git -C "$tree" rev-parse --show-toplevel 2>/dev/null) || continue
      [ -n "$top" ] || continue
      own=$(own_hooks_path "$top")
      verdict="呼んでいない"
      if [ -z "$own" ]; then
        if [ -n "$global" ] && [ "$broken" -eq 0 ]; then verdict="呼んでいる"; fi
        printf '%s\tcore.hooksPath=なし\t%s\n' "$top" "$verdict"
      else
        case "$own" in
          /*) hooks=$own ;;
          *) hooks="$top/$own" ;;
        esac
        if [ -n "$global" ] && [ "$broken" -eq 0 ] && calls_global "$hooks/pre-commit" && calls_global "$hooks/pre-push"; then
          verdict="呼んでいる"
        fi
        printf '%s\tcore.hooksPath=あり(%s)\t%s\n' "$top" "$own" "$verdict"
      fi
    done
  done
  return "$broken"
}

shim_body() {
  cat <<EOF
#!/bin/sh
# $SHIM_MARK: 全体の git のフックを呼ぶ。dotfiles の scripts/setup-global-hooks.sh --install-shim が置いた。
# このリポジトリは、core.hooksPath が自身の .git/hooks を指すため、全体の core.hooksPath が使われない。
# 環境変数で検査を省く指定はない。全体のフックは、この印のあるファイルを、リポジトリ自身のフックとして実行しない。
dir=\$(git config --global --includes --type=path --get core.hooksPath 2>/dev/null) || exit 0
hook="\$dir/\${0##*/}"
[ -f "\$hook" ] && [ -x "\$hook" ] || exit 0
[ "\$hook" -ef "\$0" ] && exit 0
SECRET_GUARD_NO_CHAIN=1 exec "\$hook" "\$@"
EOF
}

install_shim() { # $1 = リポジトリ
  local repo top own hooks common want name conflict
  repo=$1
  if ! top=$(git -C "$repo" rev-parse --show-toplevel 2>/dev/null) || [ -z "$top" ]; then
    echo "git の作業ツリーでないため、何も置かなかった: $repo" >&2
    return 1
  fi
  own=$(own_hooks_path "$top")
  if [ -z "$own" ]; then
    echo "リポジトリの設定に core.hooksPath がないため、何も置かなかった: $top" >&2
    echo "  このリポジトリは、全体の core.hooksPath がそのまま使われる。" >&2
    return 1
  fi
  case "$own" in
    /*) hooks=$own ;;
    *) hooks="$top/$own" ;;
  esac
  common=$(cd "$top" && cd "$(git rev-parse --git-common-dir)" && pwd -P) || return 1
  want="$common/hooks"
  if [ ! -d "$hooks" ] || [ ! -d "$want" ] || [ "$(cd "$hooks" && pwd -P)" != "$(cd "$want" && pwd -P)" ]; then
    echo "リポジトリの設定の core.hooksPath が、自身の .git/hooks を指していないため、何も置かなかった: $top" >&2
    echo "  core.hooksPath = $own" >&2
    echo "  その場所の pre-commit と pre-push から全体のフックを呼ぶ記述は、リポジトリの側で足す。" >&2
    return 1
  fi
  conflict=0
  for name in pre-commit pre-push; do
    if [ -e "$want/$name" ] || [ -L "$want/$name" ]; then
      if ! grep -q -F "$SHIM_MARK" "$want/$name" 2>/dev/null; then
        echo "別のフックが既にあるため、上書きしなかった: $want/$name" >&2
        conflict=1
      fi
    fi
  done
  if [ "$conflict" -ne 0 ]; then
    echo "  何も置かなかった。既にあるフックから全体のフックを呼ぶには、そのフックに記述を足す。" >&2
    return 1
  fi
  for name in pre-commit pre-push; do
    if [ -e "$want/$name" ]; then
      echo "呼び出すファイルは既に置いてある: $want/$name"
      continue
    fi
    if ! shim_body >"$want/$name" || ! chmod +x "$want/$name"; then
      echo "呼び出すファイルを置けなかった: $want/$name" >&2
      return 1
    fi
    echo "呼び出すファイルを置いた: $want/$name"
  done
}

case "${1:-}" in
  "")
    register
    ;;
  --status)
    shift
    if [ $# -eq 0 ]; then
      usage >&2
      exit 2
    fi
    status "$@"
    ;;
  --install-shim)
    if [ $# -ne 2 ]; then
      usage >&2
      exit 2
    fi
    install_shim "$2"
    ;;
  --unregister)
    if [ $# -ne 1 ]; then
      usage >&2
      exit 2
    fi
    unregister
    ;;
  -h | --help)
    usage
    ;;
  *)
    echo "定義していない引数である: $1" >&2
    usage >&2
    exit 2
    ;;
esac
