#!/usr/bin/env bash
# .githooks/pre-push が検査するコミットの範囲の回帰テストである(dotfiles#238)。
# 一時の HOME と一時のリポジトリだけを使う。AI のレビューは、受け取った差分をファイルに残して PASS を返す代わりのスクリプトにする。
#
# 本物の gitleaks があればそれを使い、なければ代わりのスクリプト(fake-gitleaks.sh)を使う。
# 試験用の秘密の値(検査が検出する形の模擬の値)は、ファイルに書かず、実行のときに組み立てる。
set -u

HERE=$(cd "$(dirname "$0")" && pwd)
REPO=$(cd "$HERE/../.." && pwd)

unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE GIT_CONFIG_COUNT GIT_CONFIG_PARAMETERS SKIP_AI_REVIEW
TMP=$(cd "$(mktemp -d)" && pwd -P)
trap 'rm -rf "$TMP"' EXIT
export HOME="$TMP/home" GIT_CONFIG_GLOBAL="$TMP/home/.gitconfig" GIT_CONFIG_NOSYSTEM=1
export GIT_AUTHOR_NAME=test GIT_AUTHOR_EMAIL=test@example.com
export GIT_COMMITTER_NAME=test GIT_COMMITTER_EMAIL=test@example.com
mkdir -p "$HOME" "$TMP/bin"
: >"$GIT_CONFIG_GLOBAL"

pass=0
fail=0
verdict() { # $1 = 件の名前, $2 = 条件の終了コード
  if [ "$2" -eq 0 ]; then
    pass=$((pass + 1))
    echo "ok   $1"
  else
    fail=$((fail + 1))
    echo "FAIL $1"
    sed 's/^/     /' "$TMP/out"
  fi
}

if command -v gitleaks >/dev/null 2>&1; then
  echo "gitleaks: 本物を使う($(gitleaks version))"
else
  ln -s "$HERE/fake-gitleaks.sh" "$TMP/bin/gitleaks"
  echo "gitleaks: 代わりのスクリプトを使う(scripts/tests/fake-gitleaks.sh)"
fi
SEEN="$TMP/seen" # AI のレビューに渡った差分
cat >"$TMP/bin/claude" <<EOF
#!/usr/bin/env bash
cat >"$SEEN"
echo PASS
EOF
chmod +x "$TMP/bin/claude"
export PATH="$TMP/bin:$PATH"

SECRET="ghp_$(head -c 4000 /dev/urandom | LC_ALL=C tr -dc 'A-Za-z0-9' | head -c 36)"
export SECRET_HOOKS_TEST_MARK="$SECRET"

# --- 道具 ---
nohook() { git -c core.hooksPath=/dev/null "$@"; }
put() { # $1 = ファイル, $2 = 内容。フックを実行せずにコミットする
  printf '%s\n' "$2" >"$1"
  git add -- "$1"
  nohook commit -qm "add $1"
}
setup() { # $1 = 件の名前。公開済みの master と、公開済みの枝 feat を持つリポジトリを作り、feat に移る
  mkdir "$TMP/$1"
  cd "$TMP/$1" || exit 1
  git init -q --bare origin.git
  git init -q -b master work
  cd work || exit 1
  git remote add origin ../origin.git
  cp -R "$REPO/.githooks" "$REPO/.gitleaks.toml" .
  git config core.hooksPath .githooks
  git add -A
  put shared.txt base
  nohook push -q origin master
  git switch -qc feat
  put shared.txt feat-side
  nohook push -q origin feat
}
advance_master() { # 公開済みの master を 1 つ進め、feat に戻る
  git switch -q master
  put shared.txt master-side
  put published.txt PUBLISHED-LINE
  nohook push -q origin master
  git switch -q feat
}
push() {
  rm -f "$SEEN"
  git push "$@" >"$TMP/out" 2>&1
}
saw() { grep -q -F -- "$1" "$SEEN" 2>/dev/null; }

# --- master を取り込んだ枝 ---
setup merge
advance_master
nohook merge -q master >/dev/null 2>&1
printf 'RESOLVED-BY-HAND\n' >shared.txt
git add -A
nohook commit -qm "merge master"
put own.txt OWN-LINE
push origin feat && saw OWN-LINE && ! saw PUBLISHED-LINE
verdict "master を取り込んだ枝の push で、検査の対象は、まだ公開していないコミットだけになる" $?
saw RESOLVED-BY-HAND
verdict "競合の解消で手を加えた内容が、AI のレビューの対象に残る" $?

setup merge-secret
advance_master
nohook merge -q master >/dev/null 2>&1
printf 'token = "%s"\n' "$SECRET" >shared.txt
git add -A
nohook commit -qm "merge master"
! push origin feat && ! grep -q -F -- "$SECRET" "$TMP/out" && [ ! -e "$SEEN" ]
verdict "競合の解消で書いた秘密の値で、gitleaks が push を止める(値は出力しない)" $?

setup merge-published
git switch -q master
put leaked.txt "token = \"$SECRET\""
nohook push -q origin master
git switch -q feat
nohook merge -q --no-edit master
put own.txt OWN-LINE
push origin feat && saw OWN-LINE
verdict "公開済みの master にある検出では、master を取り込んだ枝の push が止まらない" $?

# --- rebase した枝 ---
setup rebase
git switch -q master
put published.txt PUBLISHED-LINE
nohook push -q origin master
git switch -q feat
nohook rebase -q master
put own.txt OWN-LINE
push --force-with-lease origin feat && saw OWN-LINE && ! saw PUBLISHED-LINE
verdict "rebase した枝の強制 push で、検査の対象は、まだ公開していないコミットだけになる" $?

# --- 新しい枝 ---
setup new-branch
git switch -qc feat2
put own.txt OWN-LINE
push origin feat2 && saw OWN-LINE && ! saw feat-side
verdict "新しい枝の push で、検査の対象は、まだ公開していないコミットだけになる" $?

# --- リモートの側のコミットが手元にない ---
setup unknown-remote
git clone -q -b feat ../origin.git ../other
(cd ../other && put elsewhere.txt ELSEWHERE && nohook push -q origin feat)
put own.txt OWN-LINE
push --force origin feat && saw OWN-LINE && ! saw feat-side
verdict "リモートの側のコミットが手元にない強制 push でも、まだ公開していないコミットを検査する" $?

# --- ほかのリモートにだけあるコミット ---
setup other-remote
git init -q --bare ../private.git
git remote add private ../private.git
put private.txt PRIVATE-LINE
nohook push -q private feat
push origin feat && saw PRIVATE-LINE
verdict "ほかのリモートにだけあるコミットは、既にある枝への push で検査の対象に残る" $?
git switch -qc feat3
push origin feat3 && ! saw base # 前の push で公開済みになったため、対象は空である
verdict "公開済みのコミットだけの新しい枝の push は通る" $?
git switch -qc feat4
put private2.txt PRIVATE-LINE-2
nohook push -q private feat4
push origin feat4 && saw PRIVATE-LINE-2
verdict "ほかのリモートにだけあるコミットは、新しい枝の push で検査の対象に残る" $?

# --- push 先にあるコミットを、手元の記録から判定できない場合 ---
setup pushurl
git init -q --bare ../elsewhere.git
git config remote.origin.pushurl ../elsewhere.git
push origin feat && saw feat-side
verdict "pushurl があるリモートへの push では、追跡の枝にあるコミットを除かない" $?
setup push-instead-of
git init -q --bare ../elsewhere.git
git config url.../elsewhere.git.pushInsteadOf ../origin.git
push origin feat && saw feat-side
verdict "pushInsteadOf で push 先が変わるリモートでは、追跡の枝にあるコミットを除かない" $?
setup two-urls
git init -q --bare ../elsewhere.git
git remote set-url --add origin ../elsewhere.git
push origin feat && saw feat-side
verdict "URL が複数あるリモートへの push では、追跡の枝にあるコミットを除かない" $?
setup nested-name
git init -q --bare ../private.git
git remote rename origin a >/dev/null 2>&1
git config remote.a/b.url ../private.git
git config remote.a/b.fetch '+refs/heads/*:refs/remotes/a/b/*'
put private.txt PRIVATE-LINE
nohook push -q a/b feat
push a feat && saw PRIVATE-LINE
verdict "名前の先頭が同じほかのリモート(a と a/b)にあるコミットを除かない" $?
setup url
git init -q --bare ../elsewhere.git
push ../elsewhere.git feat && saw feat-side
verdict "URL を直接指定した push では、追跡の枝にあるコミットを除かない" $?

# --- 検査する範囲を読めない ---
setup unreadable
put own.txt OWN-LINE
missing=$(git rev-parse HEAD)
put own2.txt OWN-LINE-2
rm -f ".git/objects/${missing:0:2}/${missing:2}" # 途中のコミットを読めなくする
# git push はフックの前に失敗するため、フックを直接実行する
! printf 'refs/heads/feat %s refs/heads/feat %s\n' "$(git rev-parse HEAD)" "$(git rev-parse origin/feat)" |
  .githooks/pre-push origin ../origin.git >"$TMP/out" 2>&1 && grep -q -F '検査する範囲を読めない' "$TMP/out"
verdict "検査する範囲を読めないとき、検査しないまま通さずに push を止める" $?

echo "pass=$pass fail=$fail"
[ "$fail" -eq 0 ]
