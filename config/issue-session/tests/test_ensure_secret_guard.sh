#!/usr/bin/env bash
# issue-session が worktree を作る前に、元の clone で秘密の検出のフックとフィルタを登録するかを確かめる
# (dotfiles#170)。作業用の clone を一時ディレクトリに作るので、この repo の設定は変えない。
set -euo pipefail

repo=$(cd "$(dirname "$0")/../../.." && pwd)
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT

export HOME="$tmp/home"
mkdir -p "$HOME"
export GIT_AUTHOR_NAME=test GIT_AUTHOR_EMAIL=test@example.com
export GIT_COMMITTER_NAME=test GIT_COMMITTER_EMAIL=test@example.com
export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1
export ISSUE_SESSION_STATE_DIR="$tmp/state"

fail() { echo "FAIL: $*" >&2; exit 1; }

# 関数だけを読み込む(source されたときは、引数の処理と実行をしない)
# shellcheck disable=SC1091
. "$repo/config/issue-session/issue-session"
set +e  # 読み込んだスクリプトの set -e を、各検査の判定のために外す

git clone -q "$repo" "$tmp/main"
cp "$repo/scripts/setup-secret-guard.sh" "$repo/scripts/claude-env-filter.sh" "$tmp/main/scripts/"

# 1. 登録のない clone では、setup-secret-guard.sh を実行して登録する
[ -z "$(git -C "$tmp/main" config --get core.hooksPath)" ] || fail "clone の直後に core.hooksPath がある"
(ensure_secret_guard "$tmp/main") 2>/dev/null || fail "登録のない clone で ensure_secret_guard が失敗した"
[ "$(git -C "$tmp/main" config --get core.hooksPath)" = .githooks ] || fail "core.hooksPath が登録されていない"
git -C "$tmp/main" config --get filter.strip-claude-env.clean >/dev/null || fail "フィルタが登録されていない"

# 2. 登録済みの clone では、何も実行せずに通る
printf 'exit 1\n' >"$tmp/main/scripts/setup-secret-guard.sh"
(ensure_secret_guard "$tmp/main") 2>/dev/null || fail "登録済みの clone で setup-secret-guard.sh を実行した"

# 3. 実行しても登録されなければ、失敗で終わる(worktree を作らずに止める)
git -C "$tmp/main" config --unset core.hooksPath
printf '#!/usr/bin/env bash\nexit 0\n' >"$tmp/main/scripts/setup-secret-guard.sh"
if (ensure_secret_guard "$tmp/main") 2>/dev/null; then
  fail "登録されないまま ensure_secret_guard が成功した"
fi

# 4. 全体の設定(~/.gitconfig)にある値では、clone の登録の欠けを見逃さない
git -C "$tmp/main" config --unset-all filter.strip-claude-env.clean || true
printf '[core]\n\thooksPath = .githooks\n[filter "strip-claude-env"]\n\tclean = cat\n' >"$tmp/global.gitconfig"
if (GIT_CONFIG_GLOBAL="$tmp/global.gitconfig" ensure_secret_guard "$tmp/main") 2>/dev/null; then
  fail "全体の設定の値で、clone の登録の欠けを見逃した"
fi

# 5. setup-secret-guard.sh を持たない clone(dotfiles 以外)は、そのまま通る
git init -q "$tmp/other"
(ensure_secret_guard "$tmp/other") 2>/dev/null || fail "仕組みを持たない clone で失敗した"

echo "ok: ensure_secret_guard"
