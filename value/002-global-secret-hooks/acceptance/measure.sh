#!/usr/bin/env bash
# 受入シナリオ(measure.feature の AC-44〜49)を、作業用のサーバーで測る。
# 測るのは、セッションのフックが誤って止める件数(QS-002-003)と、フックで待つ時間(QS-002-011・014〜017)である。
# 本物の gitleaks がある作業用のサーバーで実行する。CI では実行しない。負荷の高いときは、全体で 40 分ほどかかる(記録を読む AC-44 と、10 MB を測る AC-45 が長い)。
#
#   bash value/002-global-secret-hooks/acceptance/measure.sh
#
# 出力の行は、次の 3 つの形である(acceptance/run.py が読む)。ほかの行は、測った値である。
#   ok   AC-n <名前>
#   FAIL AC-n <名前> (理由)
#   skip AC-n <名前> (理由)
#
# 環境変数:
#   VF_RESULT_DIR         結果の置き場(既定は acceptance/results/manual)。証拠は、その下の evidence/ に置く
#   MEASURE_ONLY          測る AC の番号を、空白で区切って書く(既定は「44 45 46 47 48 49」)。外した AC は skip になる
#   MEASURE_RECORDS_DIR   セッションの記録の置き場(既定は ~/.claude/projects)
#   MEASURE_UNTIL         AC-44 の範囲の終わり(UNIX 時間の秒)。同じ範囲で測り直すときに渡す(既定は実行の時刻)
#   MEASURE_CLASSIFIED    止めたコマンドの骨組みの分類のファイル(既定は、このスクリプトの隣の measure-classified.tsv)
#
# AC-44 の分類の手順:
#   1. 実行すると、止めたコマンドの骨組みが、evidence/measure-stopped.tsv に「分類・件数・骨組み」の列で書かれる。
#   2. 実行したセッションが骨組みを読み、分類の列を stop(止めるべき)か nostop(止めるべきでない)に書き換える。
#      骨組みから分類できないものは、nostop にする。
#   3. そのファイルを measure-classified.tsv として置き、MEASURE_UNTIL に 1 回目の値を渡して、実行し直す。
#   未分類の骨組みが残る間、AC-44 の分類の件は skip になる。
#
# 出力に書くのは、件数・分類・時間だけである。骨組みは、evidence/measure-stopped.tsv にだけ書く(.gitignore で、コミットの対象から外してある)。
# セッションの記録の中身、作業ツリーの場所、リポジトリの名前は書かない(nfr.md の QS-002-002)。
# 一時の HOME、一時の全体の設定、一時のリポジトリだけを使う。利用者の設定と、ほかのリポジトリは変えない。
# 試験用の秘密の値(検査が検出する形の作り物の値)は、ファイルに書かず、実行のときに組み立てる。
# 時間は、どれも実時間である。push の時間は、git push の全体(フックと転送)を測る。
set -uo pipefail

HERE=$(cd "$(dirname "$0")" && pwd)
REPO=$(cd "$HERE/../../.." && pwd)
G="$REPO/global-githooks"
SETUP="$REPO/scripts/setup-global-hooks.sh"
GUARD="$REPO/config/claude/.claude/hooks/secret-guard.py"
RESULT=${VF_RESULT_DIR:-$HERE/results/manual}
EV="$RESULT/evidence"
ONLY=${MEASURE_ONLY:-44 45 46 47 48 49}
RECORDS=${MEASURE_RECORDS_DIR:-${HOME:-}/.claude/projects}
CLASSIFIED=${MEASURE_CLASSIFIED:-$HERE/measure-classified.tsv}
RUNS=5
PASS_RUNS=20

if [ -z "${EPOCHREALTIME:-}" ]; then
  echo "bash 5 以上が要る(EPOCHREALTIME で時間を測る)" >&2
  exit 1
fi
mkdir -p "$EV" || exit 1
TIMES="$EV/measure-times.tsv"
printf 'AC\t条件\t回\t秒\t終了コード\n' >"$TIMES"

unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE GIT_CONFIG_COUNT GIT_CONFIG_PARAMETERS SECRET_GUARD_NO_CHAIN SECRET_GUARD_CHAINED

TMP=$(cd "$(mktemp -d)" && pwd -P) || exit 1
trap 'cd /; rm -rf "$TMP"' EXIT

export HOME="$TMP/home"
export TMPDIR="$TMP/hooktmp"
mkdir -p "$HOME" "$TMPDIR" "$TMP/samples"
export GIT_CONFIG_GLOBAL="$HOME/.gitconfig" GIT_CONFIG_NOSYSTEM=1
export GIT_AUTHOR_NAME=test GIT_AUTHOR_EMAIL=test@example.com
export GIT_COMMITTER_NAME=test GIT_COMMITTER_EMAIL=test@example.com
LOCALCFG="$HOME/.gitconfig.local"
printf '[include]\n\tpath = ~/.gitconfig.local\n[init]\n\tdefaultBranch = main\n' >"$GIT_CONFIG_GLOBAL"
: >"$LOCALCFG"

fail=0
ok() { echo "ok   $1"; }
ng() {
  fail=$((fail + 1))
  echo "FAIL $1 ($2)"
}
sk() { echo "skip $1 ($2)"; }
val() { echo "  値 $*"; }
want() {
  case " $ONLY " in *" $1 "*) return 0 ;; esac
  return 1
}

# --- 時間を測る道具 ---
T_US=0
T_RC=0
timed() { # 引数のコマンドを実行する。実時間(マイクロ秒)を T_US に、終了コードを T_RC に置く。コマンドの出力は捨てる
  local s e
  s=${EPOCHREALTIME/[.,]/}
  "$@" >"$TMP/last.out" 2>&1 </dev/null
  T_RC=$?
  e=${EPOCHREALTIME/[.,]/}
  T_US=$((e - s))
}
sec() { awk -v u="$1" 'BEGIN { printf "%.3f", u / 1000000 }'; }
sample() { # $1 = AC, $2 = 条件, $3 = 回。直前の timed の結果を記録する
  printf '%s\n' "$T_US" >>"$TMP/samples/$1.$2"
  printf '%s\t%s\t%s\t%s\t%s\n' "$1" "$2" "$3" "$(sec "$T_US")" "$T_RC" >>"$TIMES"
}
median() { # $1 = AC, $2 = 条件。マイクロ秒の中央値を出力する
  sort -n "$TMP/samples/$1.$2" | awk '{ a[NR] = $1 } END { if (NR % 2) print a[(NR + 1) / 2]; else printf "%d\n", (a[NR / 2] + a[NR / 2 + 1]) / 2 }'
}
largest() { sort -n "$TMP/samples/$1.$2" | tail -n 1; }
at_most() { # $1 = 件の名前, $2 = 測った値(マイクロ秒), $3 = 基準(マイクロ秒)
  if [ "$2" -le "$3" ]; then ok "$1"; else ng "$1" "$(sec "$2") 秒である。基準は $(sec "$3") 秒以下である"; fi
}
load() { cut -d ' ' -f 1-3 /proc/loadavg 2>/dev/null || echo "不明"; }

# --- 一時のリポジトリを作る道具 ---
nohook() { git -c core.hooksPath=/dev/null "$@"; } # 準備で、フックを実行せずに git を実行する
new_repo() { # $1 = 場所。最初のコミットを 1 つ持つリポジトリを作る
  git init -q "$1" && printf 'base\n' >"$1/base.txt" && git -C "$1" add base.txt && nohook -C "$1" commit -qm base
}
reg() { git config --file "$LOCALCFG" core.hooksPath "$G"; }
plain_text() { # $1 = バイト数, $2 = 印。秘密の値を含まない文章を、その大きさで出力する(1 行は 64 バイト)
  awk -v n="$(($1 / 64))" -v s="$2" 'BEGIN { for (i = 1; i <= n; i++) printf "%-63s\n", sprintf("row %08d %s: plain words for measuring the scan", i, s) }'
}
commits() { # $1 = リポジトリ, $2 = コミットの数, $3 = 1 コミットのバイト数, $4 = 印。フックを実行せずにコミットを作る
  local k
  for ((k = 1; k <= $2; k++)); do
    plain_text "$3" "$4-$k" >"$1/data.txt" || return 1
    git -C "$1" add data.txt || return 1
    nohook -C "$1" commit -qm "$4 $k" || return 1
  done
}

find_gitleaks() { # 全体のフックと同じ探し方である
  local found dir
  if found=$(command -v gitleaks 2>/dev/null) && [ -n "$found" ]; then
    printf '%s\n' "$found"
    return 0
  fi
  for dir in /home/linuxbrew/.linuxbrew/bin /opt/homebrew/bin /usr/local/bin; do
    if [ -f "$dir/gitleaks" ] && [ -x "$dir/gitleaks" ]; then
      printf '%s\n' "$dir/gitleaks"
      return 0
    fi
  done
  return 1
}
GITLEAKS=$(find_gitleaks || true)

# 試験用の秘密の値を、実行のときに組み立てる
prefix=ghp
SECRET="${prefix}_$(head -c 4000 /dev/urandom | LC_ALL=C tr -dc 'A-Za-z0-9' | head -c 36)"

val "測定の始まりの負荷(1 分・5 分・15 分の平均): $(load)。CPU の数: $(nproc 2>/dev/null || echo 不明)"
if [ -n "$GITLEAKS" ]; then val "gitleaks: $("$GITLEAKS" version 2>&1 | head -n 1)"; fi

# --- AC-47: 検査の対象でないフックの時間(QS-002-016)---
N47="AC-47 検査の対象でないフックの 20 回の中央値が、0.3 秒以下である"
ac47() {
  local repo="$TMP/pass" name i bad m head
  if ! new_repo "$repo" || ! cd "$repo"; then
    ng "$N47" "一時のリポジトリを作れなかった"
    return
  fi
  head=$(git rev-parse HEAD)
  for name in commit-msg post-checkout; do
    bad=0
    for ((i = 1; i <= PASS_RUNS; i++)); do
      if [ "$name" = commit-msg ]; then
        timed "$G/$name" "$repo/.git/COMMIT_EDITMSG"
      else
        timed "$G/$name" 0000000000000000000000000000000000000000 "$head" 1
      fi
      sample 47 "$name" "$i"
      [ "$T_RC" -eq 0 ] || bad=$((bad + 1))
    done
    m=$(median 47 "$name")
    val "AC-47 $name: 中央値 $(sec "$m") 秒、最大 $(sec "$(largest 47 "$name")") 秒"
    if [ "$bad" -ne 0 ]; then
      ng "$N47($name)" "0 でない終了コードで終えた実行が $bad 回ある"
    else
      at_most "$N47($name)" "$m" 300000
    fi
  done
}

# --- AC-49: 登録を外す操作の時間(QS-002-011 の (c))---
N49="AC-49 登録を外す操作が、5 秒以内に、終了コード 0 で終わる"
ac49() {
  if ! reg; then
    ng "$N49" "一時の HOME に登録できなかった"
    return
  fi
  timed bash "$SETUP" --unregister
  sample 49 unregister 1
  val "AC-49 --unregister: $(sec "$T_US") 秒、終了コード $T_RC"
  if [ "$T_RC" -ne 0 ]; then
    ng "$N49" "終了コードが $T_RC である"
  elif git config --global --includes --get core.hooksPath >/dev/null 2>&1; then
    ng "$N49" "登録が消えていない"
  else
    at_most "$N49" "$T_US" 5000000
  fi
}

# --- AC-45: コミットごとの検査の時間(QS-002-014)---
N45="AC-45 全体の pre-commit の 5 回の中央値が、基準以下である"
N45_OVER="AC-45 全体のフックが gitleaks のほかに使う時間の中央値が、0.5 秒以下である"
N45_BIG="AC-45 10 MB の時間を、結果に書いた"
N45_LIVE="AC-45 測った経路で、検査が実行されている"
ac45_names() { # 件の名前を、1 行に 1 つ出力する
  printf '%s\n' "$N45(1KB)" "$N45(100KB)" "$N45(1MB)" "$N45_OVER(1KB)" "$N45_OVER(100KB)" "$N45_OVER(1MB)" \
    "$N45_BIG" "$N45_LIVE"
}
H_US=0
L_US=0
H_BAD=0
L_BAD=0
hook_run() { # $1 = 大きさの名前, $2 = 回
  timed git hook run pre-commit
  sample 45 "hook-$1" "$2"
  H_US=$T_US
  [ "$T_RC" -eq 0 ] || H_BAD=$((H_BAD + 1))
}
gitleaks_run() {
  timed "$GITLEAKS" git --pre-commit --staged --redact --no-banner --config "$G/gitleaks.toml" .
  sample 45 "gitleaks-$1" "$2"
  L_US=$T_US
  [ "$T_RC" -eq 0 ] || L_BAD=$((L_BAD + 1))
}
ac45() {
  local repo="$TMP/commit" label bytes limit i mh ml md name
  if ! new_repo "$repo" || ! reg || ! cd "$repo"; then
    while IFS= read -r name; do ng "$name" "一時のリポジトリを作れなかった"; done < <(ac45_names)
    return
  fi
  while read -r label bytes limit; do
    H_BAD=0
    L_BAD=0
    if ! plain_text "$bytes" "$label" >data.txt || ! git add data.txt; then
      ng "$N45_OVER($label)" "差分をステージできなかった"
      continue
    fi
    for ((i = 1; i <= RUNS; i++)); do
      # 先に実行したほうが不利にならないよう、順を 1 回ごとに入れ替える
      if [ $((i % 2)) -eq 1 ]; then
        hook_run "$label" "$i"
        gitleaks_run "$label" "$i"
      else
        gitleaks_run "$label" "$i"
        hook_run "$label" "$i"
      fi
      printf '%s\n' "$((H_US - L_US))" >>"$TMP/samples/45.over-$label"
    done
    mh=$(median 45 "hook-$label")
    ml=$(median 45 "gitleaks-$label")
    md=$(median 45 "over-$label")
    val "AC-45 $label: 全体の pre-commit の中央値 $(sec "$mh") 秒(最大 $(sec "$(largest 45 "hook-$label")") 秒)、gitleaks だけの中央値 $(sec "$ml") 秒、回ごとの差の中央値 $(sec "$md") 秒、中央値どうしの差 $(sec "$((mh - ml))") 秒"
    if [ "$H_BAD" -ne 0 ] || [ "$L_BAD" -ne 0 ]; then
      # 秘密の値を含まない差分で止まった。時間は判定しない
      if [ "$limit" -ne 0 ]; then
        ng "$N45($label)" "0 でない終了コードで終えた実行がある(全体のフック $H_BAD 回、gitleaks だけ $L_BAD 回)"
      else
        ng "$N45_BIG" "0 でない終了コードで終えた実行がある(全体のフック $H_BAD 回、gitleaks だけ $L_BAD 回)"
      fi
      [ "$limit" -eq 0 ] || ng "$N45_OVER($label)" "0 でない終了コードで終えた実行がある(全体のフック $H_BAD 回、gitleaks だけ $L_BAD 回)"
      continue
    fi
    if [ "$limit" -eq 0 ]; then
      ok "$N45_BIG"
    elif [ "$mh" -le "$limit" ]; then
      ok "$N45($label)"
    else
      ng "$N45($label)" "$(sec "$mh") 秒である。基準は $(sec "$limit") 秒以下である。gitleaks だけの中央値は $(sec "$ml") 秒である"
    fi
    # 判定は、回ごとの差(全体のフックの時間から、同じ回の gitleaks だけの時間を引いた値)の中央値で行う。
    # 10 MB では判定しない。1 回の検査が数十秒かかり、回ごとの揺れが基準(0.5 秒)より大きいためである(値は上の行に出力する)
    [ "$limit" -eq 0 ] || at_most "$N45_OVER($label)" "$md" 500000
  done <<'EOF'
1KB 1024 3000000
100KB 102400 3000000
1MB 1048576 15000000
10MB 10485760 0
EOF
  # 測った経路が検査を実行していることを、試験用の値で確かめる
  printf 'token = "%s"\n' "$SECRET" >leak.txt
  if git rm -q --cached data.txt && git add leak.txt; then
    timed git hook run pre-commit
    if [ "$T_RC" -ne 0 ]; then ok "$N45_LIVE"; else ng "$N45_LIVE" "試験用の値を含む差分を、全体の pre-commit が止めなかった"; fi
  else
    ng "$N45_LIVE" "試験用の値をステージできなかった"
  fi
  git rm -q --cached leak.txt >/dev/null 2>&1
  rm -f leak.txt "$TMP/last.out"
}

# --- AC-46: push の検査の時間(QS-002-015)---
N46_ONE="AC-46 既にある枝への 1 コミットの push の 5 回の中央値が、3 秒以下である"
N46_TEN="AC-46 既にある枝への 10 コミットの push の 5 回の中央値が、5 秒以下である"
N46_NEW="AC-46 新しい枝の最初の push の時間を、結果に書いた"
N46_LIVE="AC-46 測った経路で、検査が実行されている"
ac46_names() { printf '%s\n' "$N46_ONE" "$N46_TEN" "$N46_NEW" "$N46_LIVE"; }
P_BAD=0
push_case() { # $1 = 条件の名前, $2 = コミットの数, $3 = 1 コミットのバイト数, $4 = 新しい枝か(1 か 0)。失敗の回数を P_BAD に置く
  local repo="$TMP/push" i branch
  P_BAD=0
  for ((i = 1; i <= RUNS; i++)); do
    branch=main
    if [ "$4" -eq 1 ]; then
      branch="new-$i"
      if ! nohook -C "$repo" checkout -q -b "$branch" main; then
        P_BAD=$((P_BAD + 1))
        continue
      fi
    fi
    if ! commits "$repo" "$2" "$3" "$1-$i"; then
      P_BAD=$((P_BAD + 1))
      continue
    fi
    timed git -C "$repo" push -q origin "$branch"
    sample 46 "$1" "$i"
    [ "$T_RC" -eq 0 ] || P_BAD=$((P_BAD + 1))
  done
  if [ "$4" -eq 1 ]; then nohook -C "$repo" checkout -q main || P_BAD=$((P_BAD + 1)); fi
}
ac46() {
  local repo="$TMP/push" remote="$TMP/remote.git" m name
  if ! new_repo "$repo" || ! reg || ! git init -q --bare "$remote" || ! git -C "$repo" remote add origin "$remote" ||
    ! nohook -C "$repo" push -q origin main; then
    while IFS= read -r name; do ng "$name" "一時のリポジトリとリモートを作れなかった"; done < <(ac46_names)
    return
  fi
  push_case one 1 1024 0
  if [ "$P_BAD" -ne 0 ]; then
    ng "$N46_ONE" "準備か push が失敗した実行が $P_BAD 回ある"
  else
    m=$(median 46 one)
    val "AC-46 1 コミット(1 KB)の push: 中央値 $(sec "$m") 秒、最大 $(sec "$(largest 46 one)") 秒"
    at_most "$N46_ONE" "$m" 3000000
  fi
  push_case ten 10 10240 0
  if [ "$P_BAD" -ne 0 ]; then
    ng "$N46_TEN" "準備か push が失敗した実行が $P_BAD 回ある"
  else
    m=$(median 46 ten)
    val "AC-46 10 コミット(合計 100 KB)の push: 中央値 $(sec "$m") 秒、最大 $(sec "$(largest 46 ten)") 秒"
    at_most "$N46_TEN" "$m" 5000000
  fi
  push_case new 100 10240 1
  if [ "$P_BAD" -ne 0 ]; then
    ng "$N46_NEW" "準備か push が失敗した実行が $P_BAD 回ある"
  else
    m=$(median 46 new)
    val "AC-46 新しい枝(100 コミット、合計 1 MB)の最初の push: 中央値 $(sec "$m") 秒、最大 $(sec "$(largest 46 new)") 秒"
    ok "$N46_NEW"
  fi
  # 測った経路が検査を実行していることを、試験用の値で確かめる
  printf 'token = "%s"\n' "$SECRET" >"$repo/leak.txt"
  if git -C "$repo" add leak.txt && nohook -C "$repo" commit -qm leak; then
    timed git -C "$repo" push -q origin main
    if [ "$T_RC" -ne 0 ]; then ok "$N46_LIVE"; else ng "$N46_LIVE" "試験用の値を含むコミットの push を、全体の pre-push が止めなかった"; fi
  else
    ng "$N46_LIVE" "試験用の値をコミットできなかった"
  fi
  rm -f "$TMP/last.out"
}

skip_all() { # $1 = 理由。標準入力の件の名前を、すべて skip にする
  local name
  while IFS= read -r name; do sk "$name" "$1"; done
}

if want 47; then ac47; else sk "$N47" "MEASURE_ONLY で外した"; fi
cd "$TMP" || exit 1
if want 49; then ac49; else sk "$N49" "MEASURE_ONLY で外した"; fi
if ! want 45; then
  ac45_names | skip_all "MEASURE_ONLY で外した"
elif [ -z "$GITLEAKS" ]; then
  ac45_names | skip_all "本物の gitleaks が要る"
else
  ac45
fi
cd "$TMP" || exit 1
if ! want 46; then
  ac46_names | skip_all "MEASURE_ONLY で外した"
elif [ -z "$GITLEAKS" ]; then
  ac46_names | skip_all "本物の gitleaks が要る"
else
  ac46
fi
cd "$TMP" || exit 1

# --- AC-44 と AC-48: セッションのフック(QS-002-003・017)。件の名前は measure_session.py が出力する ---
N44="AC-44 止めたコマンドを骨組みで分類した結果、「止めるべきでない」が 0 件である"
N48="AC-48 100 件の中央値から、Python の起動だけの中央値を引いた値が、0.2 秒以下である"
session_only=""
for n in 44 48; do
  if want "$n"; then session_only="$session_only $n"; fi
done
if ! want 44; then sk "$N44" "MEASURE_ONLY で外した"; fi
if ! want 48; then sk "$N48" "MEASURE_ONLY で外した"; fi
if [ -n "$session_only" ] && [ ! -d "$RECORDS" ]; then
  if want 44; then sk "$N44" "セッションの記録の置き場がない"; fi
  if want 48; then sk "$N48" "セッションの記録の置き場がない"; fi
elif [ -n "$session_only" ]; then
  python3 "$HERE/measure_session.py" --guard "$GUARD" --records "$RECORDS" --out "$EV" \
    --classified "$CLASSIFIED" --until "${MEASURE_UNTIL:-}" --only "$session_only" 2>"$TMP/session.err" | tee "$TMP/session.out"
  rc=${PIPESTATUS[0]}
  fail=$((fail + $(grep -c '^FAIL ' "$TMP/session.out" || true)))
  if [ "$rc" -ne 0 ]; then
    # 例外の文には記録の中身が入りうるため、標準エラーは出力しない。最後の行の、例外の種類だけを出力する
    kind=$(tail -n 1 "$TMP/session.err" | cut -d: -f1 | tr -cd 'A-Za-z0-9_.')
    if want 44; then ng "$N44" "測定の道具が終了コード $rc で終えた: ${kind:-不明}"; fi
    if want 48; then ng "$N48" "測定の道具が終了コード $rc で終えた: ${kind:-不明}"; fi
  fi
fi

val "測定の終わりの負荷(1 分・5 分・15 分の平均): $(load)"
val "時間の記録: evidence/measure-times.tsv。AC-44 の骨組み: evidence/measure-stopped.tsv"
[ "$fail" -eq 0 ]
