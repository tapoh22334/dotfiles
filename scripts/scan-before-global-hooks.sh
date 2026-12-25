#!/usr/bin/env bash
# 全体のフック(global-githooks/)を有効にする前に、既存の作業ツリーが止まらないかを確かめる。
# 指定したディレクトリと、その直下の作業ツリーごとに、全体のフックが実際に検査する範囲を、同じ設定で検査する。
#   staged              ステージした差分(pre-commit と同じ指定)
#   unpushed:<リモート>  まだ push 先にないコミット(HEAD から到達でき、push 先のリモートの枝から到達できないコミット。
#                       全体の pre-push と同じ考え方の範囲である。ただし、マージコミットで追加した内容は検査しない。
#                       検出できなかった値は、push のときに全体のフックが止める)
#   recent:<上限>        push 先にするリモートがない作業ツリーの、直近のコミット(上限まで。HEAD の全部は検査しない)
#   head                現在の HEAD のコミット
# push 先は、現在の枝の push 先か追跡先のリモートとし、どちらもなければ origin とする。全体の pre-push と同じく、
# 名前のあるリモートだけを push 先として扱う(判定は、global-githooks/secret-guard-hook の push_remote() と同じにする)。
# remote.<名前>.pushurl があるリモートは、push 先として扱わない。追跡の枝が、push 先にあるコミットを表さないためである。
# この作業ツリーでは、push 先のリモートの枝を除かずに、直近のコミットを検査する。
# 直近のコミットの上限は 50 である。環境変数 SECRET_HOOKS_SCAN_RECENT で変えられる。
# 出力は 1 行ずつ「場所<TAB>範囲<TAB>終了コード<TAB>ミリ秒<TAB>規則の名前=件数,...」である。
# 値は出力しない(--redact を付け、報告からは規則の名前だけを取り出す)。リポジトリは変えない。
# 使い方: scripts/scan-before-global-hooks.sh <ディレクトリ>...
# 終了コード: 検出か検査の失敗が 1 件でもあれば 1、なければ 0。
# macOS の標準の bash(3.2)と date でも動く書き方にする。
set -u

here=$(cd "$(dirname "$0")/.." && pwd)
global_config="$here/global-githooks/gitleaks.toml"

if [ $# -eq 0 ]; then
  echo "使い方: $0 <ディレクトリ>..." >&2
  exit 2
fi

recent=${SECRET_HOOKS_SCAN_RECENT:-50}
case "$recent" in
  '' | 0* | *[!0-9]*)
    echo "SECRET_HOOKS_SCAN_RECENT は、1 以上の整数で指定する: $recent" >&2
    exit 2
    ;;
esac

gitleaks=$(command -v gitleaks 2>/dev/null) || {
  echo "gitleaks が見つからない(brew install gitleaks)" >&2
  exit 2
}

# 今の時刻を、ミリ秒で出力する。GNU の date は %N をナノ秒に展開する。BSD の date(macOS)は展開しないため、
# 数だけの出力でなければ perl を使い、perl もなければ秒の精度にする。
now_ms() {
  local t
  t=$(date +%s%N 2>/dev/null)
  case "$t" in
    '' | *[!0-9]*) ;;
    *)
      echo "$((t / 1000000))"
      return 0
      ;;
  esac
  if t=$(perl -MTime::HiRes=time -e 'printf "%d\n", time() * 1000' 2>/dev/null) && [ -n "$t" ]; then
    echo "$t"
    return 0
  fi
  echo "$(($(date +%s) * 1000))"
}

report=$(mktemp)
trap 'rm -f "$report"' EXIT
any=0
used_recent=0

scan() { # $1 = 作業ツリー, $2 = 範囲の名前, $3... = gitleaks git に渡す範囲の指定
  local tree=$1 label=$2 config start rc rules
  shift 2
  config="$global_config"
  [ -f "$tree/.gitleaks.toml" ] && config="$tree/.gitleaks.toml"
  : >"$report"
  start=$(now_ms)
  (cd "$tree" && "$gitleaks" git "$@" --redact --no-banner --config "$config" \
    --report-format json --report-path "$report" . >/dev/null 2>&1)
  rc=$?
  # 報告からは、規則の名前と件数だけを取り出す
  rules=$(grep -o '"RuleID": *"[^"]*"' "$report" 2>/dev/null | sed 's/.*: *"//; s/"$//' | sort | uniq -c |
    awk '{printf "%s%s=%s", (NR > 1 ? "," : ""), $2, $1}')
  printf '%s\t%s\t%s\t%s\t%s\n' "$tree" "$label" "$rc" "$(($(now_ms) - start))" "$rules"
  [ "$rc" -eq 0 ] || any=1
}

# 作業ツリーの push 先のリモートの名前を出力する。push 先として扱えるリモートがなければ、何も出力しない。
push_remote() { # $1 = 作業ツリー
  local tree=$1 branch name other found
  branch=$(git -C "$tree" symbolic-ref -q --short HEAD 2>/dev/null) || branch=""
  name=""
  if [ -n "$branch" ]; then
    name=$(git -C "$tree" config --get "branch.$branch.pushRemote" 2>/dev/null) || name=""
  fi
  if [ -z "$name" ]; then
    name=$(git -C "$tree" config --get remote.pushDefault 2>/dev/null) || name=""
  fi
  if [ -z "$name" ] && [ -n "$branch" ]; then
    name=$(git -C "$tree" config --get "branch.$branch.remote" 2>/dev/null) || name=""
    [ "$name" = . ] && name=""
  fi
  [ -n "$name" ] || name=origin
  case "$name" in
    -* | *'*'* | *'?'* | *'['* | *\\* | *[[:space:]]*) return 0 ;;
  esac
  found=0
  while IFS= read -r other; do
    [ "$other" = "$name" ] && found=1
    case "$other" in
      "$name"/*) return 0 ;;
    esac
  done <<EOF
$(git -C "$tree" remote 2>/dev/null)
EOF
  [ "$found" -eq 1 ] || return 0
  if [ -n "$(git -C "$tree" config --get-all "remote.$name.pushurl" 2>/dev/null)" ]; then
    return 0
  fi
  printf '%s\n' "$name"
}

for root in "$@"; do
  for tree in "$root" "$root"/* "$root"/.[!.]*; do
    [ -e "$tree/.git" ] || continue
    top=$(git -C "$tree" rev-parse --show-toplevel 2>/dev/null) || continue
    [ "$top" -ef "$tree" ] || continue
    git -C "$tree" rev-parse -q --verify HEAD >/dev/null 2>&1 || continue
    scan "$tree" staged --pre-commit --staged
    remote=$(push_remote "$tree")
    if [ -n "$remote" ]; then
      scan "$tree" "unpushed:$remote" --log-opts="HEAD --not --remotes=$remote"
    else
      used_recent=1
      scan "$tree" "recent:$recent" --log-opts="--max-count=$recent HEAD"
    fi
    scan "$tree" head --log-opts="-1 HEAD"
  done
done

if [ "$used_recent" -eq 1 ]; then
  echo "push 先にするリモートがない作業ツリーと、push 先のリモートに pushurl がある作業ツリーは、直近 $recent コミットだけを検査した(範囲が recent:$recent の行)。上限は SECRET_HOOKS_SCAN_RECENT で変える。" >&2
fi

exit "$any"
