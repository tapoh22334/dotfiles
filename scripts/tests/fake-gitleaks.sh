#!/usr/bin/env bash
# 回帰テスト(scripts/tests/test_global_hooks.sh)が、本物の gitleaks がない環境で、
# gitleaks の代わりに PATH に置くスクリプトである。全体のフックの分岐を確かめるために使う。
# 規則による検出、3 つの逃がし方、検査の時間は再現しない。
#
# 受け付ける呼び出しは、全体のフックが使う形だけである。
#   version
#   git --pre-commit --staged --redact --no-banner --config <ファイル> .
#   git --log-opts=<範囲> --redact --no-banner --config <ファイル> .
# 適用の前の検査の道具(scripts/scan-before-global-hooks.sh)が使う、上の 2 つの形に
# --report-format json --report-path <ファイル> を足した形も受け付ける。報告には、規則の名前だけを書く。
# 知らない引数と、--redact のない呼び出しは、終了コード 126 で拒否する(本物より厳しい)。
# 終了コードは、gitleaks 8.30.1 で確かめた値に合わせた(検出なしは 0、検出ありは 1、設定を読めないときは 1、
# git が失敗したか標準エラーに出力したときは 0)。
#
# 試験が渡す環境変数:
#   SECRET_HOOKS_TEST_MARK      検出として扱う文字列(印)。差分の足した行にあれば、終了コード 1 で終える。印は出力しない
#   SECRET_HOOKS_TEST_ARGS_LOG  受け取った引数を 1 行で記録するファイル
set -u

if [ -n "${SECRET_HOOKS_TEST_ARGS_LOG:-}" ]; then
  printf '%s\n' "$*" >>"$SECRET_HOOKS_TEST_ARGS_LOG"
fi

all=$*
reject() {
  echo "fake-gitleaks: 知らない呼び出しである: $all" >&2
  exit 126
}

[ $# -ge 1 ] || reject
if [ "$1" = version ] && [ $# -eq 1 ]; then
  echo "fake-gitleaks"
  exit 0
fi
[ "$1" = git ] || reject
shift

pre_commit=0
staged=0
redact=0
no_banner=0
has_range=0
range=""
config=""
report_format=""
report_path=""
source_dir=""
while [ $# -gt 0 ]; do
  case "$1" in
    --pre-commit) pre_commit=1 ;;
    --staged) staged=1 ;;
    --redact) redact=1 ;;
    --no-banner) no_banner=1 ;;
    --log-opts=*)
      has_range=1
      range=${1#--log-opts=}
      ;;
    --config)
      [ $# -ge 2 ] || reject
      config=$2
      shift
      ;;
    --report-format)
      [ $# -ge 2 ] || reject
      report_format=$2
      shift
      ;;
    --report-path)
      [ $# -ge 2 ] || reject
      report_path=$2
      shift
      ;;
    .)
      [ $# -eq 1 ] || reject
      source_dir=.
      ;;
    *) reject ;;
  esac
  shift
done

[ "$redact" -eq 1 ] || reject
[ "$no_banner" -eq 1 ] || reject
[ "$source_dir" = . ] || reject
[ -n "$config" ] || reject
if [ -n "$report_format$report_path" ]; then
  if [ "$report_format" != json ] || [ -z "$report_path" ]; then reject; fi
fi
if [ "$has_range" -eq 1 ]; then
  if [ "$pre_commit" -ne 0 ] || [ "$staged" -ne 0 ]; then reject; fi
else
  if [ "$pre_commit" -ne 1 ] || [ "$staged" -ne 1 ]; then reject; fi
fi

if [ ! -f "$config" ] || [ ! -r "$config" ]; then
  echo "fake-gitleaks: 設定のファイルを読めない: $config" >&2
  exit 1
fi

# git の呼び出しは、本物と同じ形にする。git が標準エラーに出力すると、本物は検査をやめ、検出なし(終了コード 0)で終える。
# git の終了コードは、本物も見ない。この動作を、全体のフックが補うことを確かめるために、同じにする。
giterr=$(mktemp) || exit 1
trap 'rm -f "$giterr"' EXIT
if [ "$has_range" -eq 1 ]; then
  # shellcheck disable=SC2086  # 範囲は、複数の引数に分ける
  diff=$(git -C . log -p -U0 $range 2>"$giterr")
else
  diff=$(git -C . diff -U0 --no-ext-diff --staged . 2>"$giterr")
fi
if [ -s "$giterr" ]; then
  echo "fake-gitleaks: git が標準エラーに出力したため、検査をやめた(stderr is not empty)" >&2
  exit 0
fi

mark=${SECRET_HOOKS_TEST_MARK:-}
if [ -n "$mark" ] && printf '%s\n' "$diff" | grep '^+' | grep -F -- "$mark" >/dev/null; then
  echo "fake-gitleaks: 印のある行を検出した(印は出力しない)" >&2
  if [ -n "$report_path" ]; then printf '[{"RuleID": "fake-mark"}]\n' >"$report_path"; fi
  exit 1
fi
if [ -n "$report_path" ]; then printf '[]\n' >"$report_path"; fi
exit 0
