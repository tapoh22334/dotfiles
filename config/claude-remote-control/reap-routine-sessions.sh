#!/usr/bin/env bash
# claude remote-control (bridge) が routine の実行ごとに起動する子プロセスを片付ける。
#
#   reap-routine-sessions.sh [--dry-run]
#
# 子プロセスは実行が終わっても終了せずに残る(2.1.323〜2.1.335 で確認)。routine の
# 実行がサーバー上で「動作中」のまま終わらず、bridge に終了が伝わらないためである。
# bridge は同時に 32 セッションまでしか持てないので、毎時の routine が 31 回走ると
# 新しい実行が割り当てられなくなり、「Allocating sandbox」のまま止まる。
#
# routine の子プロセスは、bridge が書き出すシステムプロンプト
# (--append-system-prompt-file)に MARKER の一文を含むことで見分ける。
# claude.ai/code から開いた対話用のセッションには、この一文がないので残す。
# 実行中の routine を止めないように、起動から MAX_AGE 秒以上たったものだけを終了させる。
#
# 環境変数 CLAUDE_CODE_BRIDGE_PROMPT_SHA256 は、このシステムプロンプトのハッシュである。
# サーバー側で文面が変わるたびに値が変わるため、見分けるのには使わない(ops#41)。
#
# 片付けが効かなくなったとき(一文の文面が変わったときなど)に気づけるよう、
# 子プロセスが WARN_AT 個以上残っていたら notify-human で 1 日 1 回知らせる。
set -euo pipefail

dry_run=0
[ "${1:-}" = --dry-run ] && dry_run=1

# 「'」を ${...:-...} の中に書くと引用符として解釈されるので、既定値は別の変数に置く。
default_marker="You're running as a scheduled routine."
marker="${REAP_MARKER:-$default_marker}"
max_age="${REAP_MAX_AGE:-7200}"
warn_at="${REAP_WARN_AT:-24}"
notify_url="${REAP_NOTIFY_URL:-https://github.com/teasimulation/ops/issues/41}"
stamp="${XDG_STATE_HOME:-$HOME/.local/state}/reap-routine-sessions/notified"

# プロセス $1 の引数から、オプション $2 の値を返す(「--opt value」と「--opt=value」の両方)。
arg_value() {
  tr '\0' '\n' < "/proc/$1/cmdline" 2>/dev/null |
    awk -v n="$2" 'p { print; exit } $0 == n { p = 1 } index($0, n "=") == 1 { print substr($0, length(n) + 2); exit }'
}

total=0
reaped=0
for pid in $(pgrep -f -- '--sdk-url https://api.anthropic.com/v1/code/sessions/' || true); do
  env_file="/proc/$pid/environ"
  [ -r "$env_file" ] || continue
  grep -qx 'CLAUDE_CODE_ENVIRONMENT_KIND=bridge' < <(tr '\0' '\n' < "$env_file" 2>/dev/null) || continue
  total=$((total + 1))

  # pgrep のあとに終了した子もあるので、取れなかった値は空のまま進める
  # (set -e で全体が止まり、後ろの子が片付かなくなるのを防ぐ)。
  age="$(ps -o etimes= -p "$pid" | tr -d ' ')" || continue
  session="$(arg_value "$pid" --session-id)" || true
  prompt_file="$(arg_value "$pid" --append-system-prompt-file)" || true

  if [ -z "$prompt_file" ] || ! grep -qF -- "$marker" "$prompt_file" 2>/dev/null; then
    [ "$dry_run" = 1 ] && echo "keep  pid=$pid age=${age}s $session"
    continue
  fi
  if [ "${age:-0}" -lt "$max_age" ]; then
    [ "$dry_run" = 1 ] && echo "young pid=$pid age=${age}s $session"
    continue
  fi

  if [ "$dry_run" = 1 ]; then
    echo "reap  pid=$pid age=${age}s $session"
    reaped=$((reaped + 1))
  elif kill -TERM "$pid" 2>/dev/null; then
    echo "reaped pid=$pid age=${age}s $session"
    reaped=$((reaped + 1))
  fi
done

left=$((total - reaped))
echo "bridge children: total=$total reaped=$reaped left=$left"

if [ "$dry_run" = 0 ] && [ "$left" -ge "$warn_at" ]; then
  today="$(date +%F)"
  if [ "$(cat "$stamp" 2>/dev/null || true)" != "$today" ]; then
    mkdir -p "$(dirname "$stamp")"
    if notify-human "$notify_url" "nuc11 の bridge に子プロセスが ${left} 個残っている(上限 32)。routine のシステムプロンプトに「${marker}」がまだあるか確かめる"; then
      echo "$today" > "$stamp"
    fi
  fi
fi
