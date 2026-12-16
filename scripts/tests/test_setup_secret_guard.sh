#!/usr/bin/env bash
# setup-secret-guard.sh が登録する strip-claude-env フィルタが、
# 新しい worktree の checkout でも動くかを確かめる(dotfiles#157)。
# 作業用の clone を一時ディレクトリに作るので、この repo の設定は変えない。
set -euo pipefail

repo=$(cd "$(dirname "$0")/../.." && pwd)
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT

export HOME="$tmp/home"
mkdir -p "$HOME"
export GIT_AUTHOR_NAME=test GIT_AUTHOR_EMAIL=test@example.invalid
export GIT_COMMITTER_NAME=test GIT_COMMITTER_EMAIL=test@example.invalid
export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1

fail() { echo "FAIL: $*" >&2; exit 1; }
command -v jq >/dev/null 2>&1 || fail "jq がない(フィルタが使う)"

git clone -q "$repo" "$tmp/main"
# 試す対象は、コミット前のものを含む手元の版である。worktree にも届くようにコミットする
cp "$repo/scripts/setup-secret-guard.sh" "$repo/scripts/claude-env-filter.sh" "$tmp/main/scripts/"
git -C "$tmp/main" commit -qam "test: 手元の版" --allow-empty

# 1. 主の作業ツリーで登録し、worktree を作れる
"$tmp/main/scripts/setup-secret-guard.sh" >/dev/null 2>&1 || fail "setup-secret-guard.sh が失敗した"
git -C "$tmp/main" worktree add -q "$tmp/wt1" -b t1 ||
  fail "主の作業ツリーで登録したあと、git worktree add が失敗した"
[ -s "$tmp/wt1/config/claude/.claude/settings.json" ] || fail "wt1 に settings.json がない"

# 2. worktree の中で再登録しても、別の worktree を作れる
"$tmp/wt1/scripts/setup-secret-guard.sh" >/dev/null 2>&1 || fail "worktree での再登録が失敗した"
git -C "$tmp/wt1" worktree add -q "$tmp/wt2" -b t2 ||
  fail "worktree の中で再登録したあと、git worktree add が失敗した"

# 3. worktree の中でも clean フィルタが autoMode.environment を除く
settings="$tmp/wt2/config/claude/.claude/settings.json"
jq '.autoMode.environment = ["secret-place"]' "$settings" >"$tmp/s.json"
cp "$tmp/s.json" "$settings"
git -C "$tmp/wt2" add config/claude/.claude/settings.json
if git -C "$tmp/wt2" show :config/claude/.claude/settings.json | jq -e '.autoMode.environment' >/dev/null; then
  fail "worktree の中で clean フィルタが environment を除かなかった"
fi
jq -e '.autoMode.environment' "$settings" >/dev/null || fail "手元の settings.json から environment が消えた"

echo "ok: setup-secret-guard"
