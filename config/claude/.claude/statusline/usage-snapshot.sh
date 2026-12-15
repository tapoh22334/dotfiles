#!/usr/bin/env bash
# Claude Code statusline: record subscription rate-limit usage for ~/monitoring/claude-usage-loop.sh.
# rate_limits reaches only the interactive statusline, never `claude -p`, so this is
# the sole source of the usage numbers. Prints "<model> 5h:<n>% 7d:<n>%".
#
# Every open session runs this, and each one passes the rate_limits from its own last API
# response. An idle session therefore carries an old, lower value (or, after a mid-week
# reset that keeps resets_at, an old higher one), and the last writer used to win, so the
# recorded usage jumped up and down (private-monitoring#49). The value is dated by the
# session's last assistant entry in its transcript (as_of), and latest.json is replaced only
# by a value at least as new as the one it holds.
set -u
dir="${CLAUDE_USAGE_DIR:-$HOME/.local/state/claude-usage}"
input=$(cat)

model=$(jq -r '.model.display_name // "?"' <<<"$input" 2>/dev/null)

# When this session last got an API response: the timestamp of the last assistant entry
# (a rate-limit error is written as one too). Only the tail is read; transcripts grow to MBs.
as_of=0
transcript=$(jq -r '.transcript_path // empty' <<<"$input" 2>/dev/null)
if [ -n "$transcript" ] && [ -r "$transcript" ]; then
  as_of=$(tail -c 2000000 "$transcript" | grep '"type":"assistant"' | tail -n 1 |
    jq -r '.timestamp // empty | sub("\\.[0-9]+Z$"; "Z") | fromdateiso8601' 2>/dev/null)
  as_of=${as_of:-0}
fi

limits=$(jq -c --argjson ts "$(date +%s)" --argjson as_of "$as_of" \
  'select(.rate_limits.seven_day != null)
   | {ts: $ts, as_of: $as_of, five_hour: .rate_limits.five_hour, seven_day: .rate_limits.seven_day}' \
  <<<"$input" 2>/dev/null)

if [ -n "$limits" ]; then
  mkdir -p "$dir"
  # An undatable value (no transcript yet, as_of 0) never replaces a dated one.
  held=$(jq -r '.as_of // 0' "$dir/latest.json" 2>/dev/null)
  if [ "$as_of" -gt 0 ] && [ "$as_of" -ge "${held:-0}" ]; then
    printf '%s\n' "$limits" >"$dir/latest.json.$$" && mv "$dir/latest.json.$$" "$dir/latest.json"
    last=$(tail -n 1 "$dir/snapshots.jsonl" 2>/dev/null | jq -r '.ts // 0' 2>/dev/null)
    now=$(date +%s)
    if [ $((now - ${last:-0})) -ge 300 ]; then
      printf '%s\n' "$limits" >>"$dir/snapshots.jsonl"
      # keep 14 days (at most one line per 5 min)
      if [ "$(wc -l <"$dir/snapshots.jsonl")" -gt "${CLAUDE_USAGE_KEEP_LINES:-4032}" ]; then
        tail -n "${CLAUDE_USAGE_KEEP_LINES:-4032}" "$dir/snapshots.jsonl" >"$dir/snapshots.jsonl.tmp" &&
          mv "$dir/snapshots.jsonl.tmp" "$dir/snapshots.jsonl"
      fi
    fi
  fi
  # The status line shows this session's own numbers, as before
  printf '%s %s\n' "$model" "$(jq -r '"5h:\(.five_hour.used_percentage // "-" | tostring | .[0:4])% 7d:\(.seven_day.used_percentage | tostring | .[0:4])%"' <<<"$limits")"
else
  printf '%s\n' "$model"
fi
