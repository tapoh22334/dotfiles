#!/usr/bin/env python3
"""skill-rules-gate.py と、その登録と、CI の job の試験である。標準ライブラリの unittest と git だけで動く。

実行: python3 config/claude/.claude/hooks/tests/test_skill_rules_gate.py

フックは別のプロセスとして実行し、入力の JSON を標準入力に渡す。見本のリポジトリ・HOME・正本の表は合成のもので、
check_skills.py の試験と同じものを使う。gh は実行しない。
"""
import importlib.util
import json
import os
import re
import resource
import shutil
import signal
import subprocess
import sys
import time
import unittest
from pathlib import Path

HOOKS = Path(__file__).resolve().parents[1]
CLAUDE = HOOKS.parent
GATE = HOOKS / "skill-rules-gate.py"
SETTINGS = CLAUDE / "settings.json"
WORKFLOW = CLAUDE.parents[2] / ".github/workflows/main.yml"
sys.dont_write_bytecode = True  # 読み込むファイルの隣に __pycache__ を作らない
sys.path.insert(0, str(CLAUDE / "skills/skill-rules/tests"))
from test_check_skills import ALPHA, BETA, CHECK, CLAUDE_MD, ENV, ROOT, TABLE, TERMS, TABLE_PATH, Sample, commit, git, write  # noqa: E402

BAD = BETA + "窓口役が札を配る。\n"
GOOD = BETA + "箱を閉じる。\n"
CHECK_PATH = ".claude/skills/skill-rules/scripts/check_skills.py"
NOT_CHECKED = "検査をしていない"
# 本物のフックの時間の上限だけを短くして実行する
SHORT = ("import importlib.util, sys\n"
         "sys.dont_write_bytecode = True\n"
         "spec = importlib.util.spec_from_file_location('gate', sys.argv[1])\n"
         "gate = importlib.util.module_from_spec(spec)\n"
         "spec.loader.exec_module(gate)\n"
         "gate.LIMIT, gate.GRACE = float(sys.argv[2]), 1\n"
         "sys.exit(gate.main())\n")


def load(path):
    spec = importlib.util.spec_from_file_location(path.stem.replace("-", "_"), str(path))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def alive(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    try:  # 親に回収されていないだけのプロセスは、終わったものとして扱う
        return Path("/proc/%d/stat" % pid).read_text().rsplit(")", 1)[1].split()[0] != "Z"
    except OSError:
        return Path("/proc/self").exists() is False


class Gate(Sample):
    def setUp(self):
        super().setUp()
        (self.placed / "skill-rules").symlink_to(self.tool / "skill-rules")

    def environment(self, home=None, env=None):
        return dict(ENV, HOME=str(home or self.home_b), TMPDIR=str(self.tmp), **(env or {}))

    def run_hook(self, command, cwd=None, env=None, argv=None, tool="Bash"):
        data = {"tool_name": tool, "tool_input": {"command": command}, "cwd": str(cwd or self.repo)}
        if isinstance(cwd, int):
            data["cwd"] = cwd
        return subprocess.run([sys.executable, *(argv or [str(GATE)])], input=json.dumps(data).encode("utf-8"),
                              env=self.environment(env=env), cwd=str(self.work),
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE)

    def hook(self, command, cwd=None, env=None, argv=None):
        """(止めたか, セッションに渡す文)。何も出力しないときは失敗にする。"""
        done = self.run_hook(command, cwd, env, argv)
        self.assertEqual((done.returncode, done.stderr), (0, b""), done.stderr.decode("utf-8"))
        out = json.loads(done.stdout.decode("utf-8"))["hookSpecificOutput"]
        self.assertEqual(out["hookEventName"], "PreToolUse")
        if "permissionDecision" in out:
            self.assertEqual(out["permissionDecision"], "deny")
            return True, out["permissionDecisionReason"]
        return False, out["additionalContext"]

    def stopped(self, command="gh pr create", **more):
        stopped, text = self.hook(command, **more)
        self.assertTrue(stopped, text)
        return text

    def passed(self, command="gh pr create", **more):
        stopped, text = self.hook(command, **more)
        self.assertFalse(stopped, text)
        return text

    def not_checked(self, reason, command="gh pr create", **more):
        text = self.passed(command, **more)
        self.assertIn(NOT_CHECKED, text)
        self.assertIn(reason, text)
        self.assertNotIn("違反なし", text)
        self.assertNotIn("新しい違反 0 件", text)

    def fake_check(self, body):
        """配置先の検査を、偽のものに替える。"""
        (self.home_b / CHECK_PATH).write_text(body, encoding="utf-8")


class DecisionTest(Gate):
    def test_new_violations_stop(self):
        self.branch({"skills/beta/SKILL.md": BETA + "青い箱は毎朝ひらく。\n`~/.claude/guides/none.md` を読む。\n窓口役が札を配る。\n"})
        text = self.stopped("gh pr create --title t --body-file b.md")
        found = [("写し SR-03", 14, "青い箱は毎朝ひらく", "~/.claude/CLAUDE.md"),
                 ("参照先 SR-04", 15, "~/.claude/guides/none.md", "~/.claude/guides/none.md"),
                 ("避ける表現 SR-14", 16, "窓口役", "用語集の「受付係」")]
        blocks = text.split("\n- ")[1:]
        for (kind, line, words, source), block in zip(found, blocks):
            with self.subTest(kind):
                for part in (kind, "beta/SKILL.md:%d" % line, words, source, "直し方: "):
                    self.assertIn(part, block)
        for part in ("新しい違反 3 件", "バッククォートで囲む", "<名前>", "1 行の要約と正本の名前",
                     "自分の変更でない違反なら、git fetch origin で取り込み先を新しくしてから、やり直す",
                     git(self.repo, "merge-base", "origin/master", "HEAD")):
            self.assertIn(part, text)
        self.assertNotIn("alpha", text)
        self.stopped("gh pr new")

    def test_fixed_violations_pass(self):
        self.branch({"skills/beta/SKILL.md": BETA + "箱は毎朝ひらく(`~/.claude/CLAUDE.md` の「箱と札」)。\n"
                                                    "`~/.claude/guides/box.md` を読む。\n`窓口役` とは書かない。\n"})
        self.assertIn("新しい違反 0 件", self.passed())

    def test_known_and_unknown_pass(self):
        self.branch({"skills/alpha/SKILL.md": ALPHA.replace("窓口役に声", "はじめに箱を見る。\n`omega` スキルを使う。\n窓口役に声")})
        text = self.passed("gh pr create --title t --body-file b.md")
        for part in ("新しい違反 0 件", "既知の違反 2 件", "確かめられないもの 1 件", "alpha/SKILL.md:11", "omega"):
            self.assertIn(part, text)
        self.assertNotIn("beta", text)

    def test_no_skill_was_changed(self):
        self.branch({"/README.md": "# 直した\n"})
        text = self.passed()
        self.assertEqual(len(text.splitlines()), 1)
        self.assertIn("スキルの変更がないため", text)

    def test_other_changes_of_a_skill(self):
        # スキルの改名・削除と、スキルの中の .md でないファイルの変更でも、検査は終わる
        renamed = ALPHA.replace("name: alpha", "name: alpha2")
        cases = [
            ("改名", {"skills/alpha": None, "skills/alpha2/SKILL.md": renamed, "skills/alpha2/references/box.md": "# 箱\n\n## 箱の色\n"}),
            ("削除", {"skills/beta": None}),
            ("道具", {"skills/beta/scripts/a.py": "pass\n"}),
        ]
        for name, files in cases:
            with self.subTest(name):
                self.branch(files)
                self.assertIn("新しい違反 0 件", self.passed())

    def test_stale_row_does_not_stop(self):
        self.branch({"CLAUDE.md": CLAUDE_MD.replace("毎朝", "毎晩"), "skills/beta/SKILL.md": GOOD})
        self.assertIn("正本にない行 1 件", self.passed())

    def test_private_table(self):
        path = self.home_b / ".config/skill-rules/copies-private.tsv"
        path.parent.mkdir(parents=True)
        path.write_text("P-01\t銀の鍵は棚の三段目\t~/CLAUDE.md\t-\n", encoding="utf-8")
        self.branch({"skills/beta/SKILL.md": BETA + "銀の鍵は棚の三段目。\n"})
        text = self.stopped()
        self.assertIn("beta/SKILL.md:14", text)
        self.assertIn("非公開の文書の文である。公開の場所に写さない", text)

    def test_long_output(self):
        lines = "".join("`~/.claude/guides/none-%03d.md` を読む。\n" % i for i in range(1, 401))
        self.branch({"skills/beta/SKILL.md": BETA + lines})
        text = self.stopped()
        self.assertLessEqual(len(text), 10000)
        self.assertIn("新しい違反 400 件", text)
        shown = text.count("\n- ")
        self.assertIn("出力しなかったもの: %d 件" % (400 - shown), text)
        command = re.search(r"^python3 .*check_skills.*$", text, re.M).group()
        done = subprocess.run(["sh", "-c", command], env=self.environment(), cwd=str(self.repo), stdout=subprocess.PIPE)
        self.assertEqual(done.returncode, 1)
        for name in (b"none-001.md", b"none-400.md"):
            self.assertIn(name, done.stdout)


class CommandTest(Gate):
    def test_commands_without_a_pr(self):
        """REQ-004-074。git と検査を起動せず、何も出力しない。"""
        called = self.work / "called"
        fake = self.work / "bin"
        fake.mkdir()
        (fake / "git").write_text("#!/bin/sh\necho git >> '%s'\n" % called, encoding="utf-8")
        (fake / "git").chmod(0o755)
        self.fake_check("open(%r, 'a').write('check')\n" % str(called))
        commands = [
            "ls -la", "gh pr view 12", "gh issue create --title t", 'git commit -m "gh の PR を作る準備"',
            'echo "gh pr create"', "echo 'x; gh pr create'", "echo gh pr create", "ls # gh pr create",
            "cat > a.md <<'EOF'\nIt's a note.\ngh pr create\nEOF\ngh pr view 1",
            "cat <<-EOF | tee a.md\n\tgh pr create\n\tEOF\nls", 'git commit -m "$(cat <<EOF\ngh pr create\nEOF\n)"',
            "gh pr create --help", "gh pr list --search 'pr create'", "grep -rn 'gh pr new' .", "words=(gh pr create)",
            "gh pr create --dry-run --title t", "f() { gh pr create; }; ls", "f () (gh pr create)",
            "function f {\n  gh pr create\n}", "function f\n{\n  gh pr create\n}\nls",
            "f() { if true; then { ls; }; fi; gh pr create; }; ls",
        ]
        times = []
        for command in commands:
            with self.subTest(command):
                start = time.monotonic()
                done = self.run_hook(command, env={"PATH": "%s:%s" % (fake, os.environ["PATH"])})
                times.append(time.monotonic() - start)
                self.assertEqual((done.returncode, done.stdout, done.stderr), (0, b"", b""))
                self.assertFalse(called.exists())
        self.assertEqual(self.run_hook("gh pr create", tool="Read").stdout, b"")
        self.assertFalse(called.exists())
        print("\n対象でないコマンドの時間の中央値: %d ミリ秒" % (sorted(times)[len(times) // 2] * 1000))

    def worktrees(self):
        self.branch({"skills/beta/SKILL.md": BAD}, name="feat/ng")
        git(self.repo, "push", "-q", "origin", "feat/ng:release")
        self.branch({"skills/beta/SKILL.md": GOOD}, name="feat/ok")
        git(self.repo, "checkout", "-q", "--detach", "origin/master")
        ng, ok = self.work / "wt-ng", self.work / "wt-ok"
        git(self.repo, "worktree", "add", "-q", str(ng), "feat/ng")
        git(self.repo, "worktree", "add", "-q", str(ok), "feat/ok")
        git(self.repo, "remote", "set-url", "origin", "git@github.com:synth/cards.git")
        return ng, ok

    def test_the_command_decides_the_target(self):
        ng, ok = self.worktrees()
        body = "--body \"$(cat <<'EOF'\nIt's a \"note\" (1) `x`\nEOF\n)\""
        cases = [
            (ok, "cd %s && gh pr create" % ng, True),
            (ng, "cd %s && gh pr create" % ok, False),
            (self.work, "cd wt-ng && git status && gh pr create", True),
            (ok, "cd '%s'\ngh pr create" % ng, True),
            (ok, "(cd %s && ls); gh pr create" % ng, False),
            (ok, "(cd %s && gh pr create)" % ng, True),
            (ok, "cd %s; cd -; gh pr create" % ng, False),
            (ok, "D=%s; cd \"$D\" && gh pr create" % ng, True),
            (ok, "cd $WT && gh pr create", True),
            (ok, "gh pr create --head feat/ng", True),
            (ok, "gh pr create --head=feat/ng", True),
            (ok, "gh pr create --head synth:feat/ng", True),
            (ng, "gh pr create -H feat/ok", False),
            (ng, "gh pr create", True),
            (ng, "gh pr create -R synth/cards", True),
            (ng, "gh pr create -R https://github.com/Synth/Cards", True),
            (ng, "GH_REPO=synth/cards gh pr create", True),
            (ng, "gh pr create --base release", False),
            (ng, "gh pr create -B release", False),
            (ng, "gh pr create -dBrelease", False),
            (ng, "gh pr create --title '--base release'", True),
            (ng, "gh pr create --title --base --body x", True),
            (ng, "gh pr create --title t " + body, True),
            (ng, "gh pr create " + body + " --base release", False),
            (ng, "gh pr create \\\n  --title t \\\n  --base release", False),
            (ng, "url=$(gh pr create --title t) && echo \"$url\"", True),
            (ng, "echo \"`gh pr create`\"", True),
            (ng, "bash -lc 'gh pr create'", True),
            (ng, "git push 2>&1 | tail -1 && timeout 60 gh pr create > out.txt 2>&1", True),
            (ng, "if true; then gh pr create; fi", True),
            (ng, "gh pr create --base release; gh pr create", True),
            (ng, "gh pr create --dry-run; gh pr create", True),
            (ng, "gh pr create --title --dry-run", True),
            (ng, "gh pr create --dry-run=false", True),
            (ng, "gh pr create --dry-run=0", True),
            (ng, "f() { ls; }; gh pr create", True),
            (ng, 'mk() { gh pr create --title "$1"; }; mk x', True),
            (ng, "function mk { cd %s && gh pr create; }; mk" % ok, False),
            (ok, "go() { cd %s; }; go; gh pr create" % ng, True),
            (ng, "f() { f; gh pr create; }; f", True),
            (ng, "{ for i in 1; do ls; done }; gh pr create", True),
            (ng, "{ if true; then ls; fi }; gh pr create", True),
            (ng, "{ ls; gh pr create; } 2>&1 | tail -1", True),
            (ng, "if true; then { cd %s; }; fi; gh pr create" % ok, False),
            (self.work, 'cd wt-ng && cd "$PWD" && gh pr create', True),
            (ok, 'cd "${PWD}/../wt-ng" && gh pr create', True),
        ]
        for cwd, command, expected in cases:
            with self.subTest(command):
                stopped, text = self.hook(command, cwd=cwd, env={"WT": str(ng), "PWD": "/"})
                self.assertEqual(stopped, expected, text)
                self.assertNotIn(NOT_CHECKED, text)

    def test_head_changes_in_the_same_command(self):
        """HEAD が PR の作成より前に変わりうるなら、変わる前の HEAD を検査しない。"""
        ng, ok = self.worktrees()
        reason = "同じコマンドの中で HEAD が変わるため、検査していない。PR の作成を別のコマンドに分けると検査できる"
        names = ("commit", "checkout", "switch", "merge", "rebase", "reset", "cherry-pick", "revert", "pull", "am")
        for command in ["git %s x && gh pr create" % name for name in names] + [
                "git add -A && git commit -m x && git push && url=$(gh pr create)",
                "(git commit -m x); gh pr create", "bash -c 'git commit -m x' && gh pr create",
                "if ! git commit -m x; then ls; fi; gh pr create", 'gh pr create --title "$(git commit -m x)"',
                "gh pr checkout 3 && gh pr create", "gh pr co 3; gh pr create",
                "f() { git commit -m x; gh pr create; }; f",
                "f() { git commit -m x; }; f; gh pr create", "git -c a.b=c commit -m x; gh pr create",
                "git -C . commit -m x; gh pr create", "cd %s; git -C %s commit -m x; cd -; gh pr create" % (ng, ng),
                'git -C "$UNKNOWN_DIR" commit -m x; gh pr create', "git -C none commit -m x; gh pr create",
                "git --git-dir=%s/.git -C %s commit -m x; gh pr create" % (ng, ok),
                "GIT_DIR=x git -C %s commit -m x; gh pr create" % ok,
                "git -C %s commit -m x; gh pr create --head feat/ok" % ok]:
            with self.subTest(command):
                self.not_checked(reason, command, cwd=ng)
        for command in ("git -C %s commit -m x; gh pr create" % ok, "(cd %s && git commit -m x); gh pr create" % ok,
                        "gh pr create && git commit -m x", "git status && git push && gh pr create",
                        "git log --grep commit; gh pr create", "echo git commit; gh pr create",
                        "f() { git commit -m x; }; gh pr create"):
            with self.subTest(command):
                self.stopped(command, cwd=ng)

    def test_long_line(self):
        """解析できない長い 1 行でも、1 秒以内に終わる。ほかの処理の負荷に左右されないように、CPU の時間で測る。"""
        def used():
            usage = resource.getrusage(resource.RUSAGE_CHILDREN)
            return usage.ru_utime + usage.ru_stime
        for name, command in (("引用符が閉じていない", "echo 'renew " + "gh pr " * 30000),
                              ("波かっこが閉じていない", 'echo "gh pr renew ' + "${" * 90000),
                              ("記号の並び", 'echo "gh pr renew ' + "\\a" * 90000)):
            with self.subTest(name):
                self.assertGreaterEqual(len(command), 90000)
                start = used()
                self.assertEqual(self.run_hook(command).stdout, b"")
                self.assertLess(used() - start, 1)
        self.not_checked("コマンドを解析できない", "gh -R synth/cards pr create --title 'x " + "gh pr " * 30000)

    def test_the_default_branch_is_main(self):
        git(self.repo, "push", "-q", "origin", "origin/master:refs/heads/main")
        git(self.work / "cards.git", "symbolic-ref", "HEAD", "refs/heads/main")
        git(self.repo, "push", "-q", "origin", ":master")
        git(self.repo, "remote", "set-head", "origin", "-a")
        self.branch({"skills/beta/SKILL.md": BAD}, start="origin/main")
        self.assertIn(git(self.repo, "merge-base", "origin/main", "HEAD"), self.stopped())


class NotCheckedTest(Gate):
    """REQ-004-076。どの件も、検査できていれば止まる枝で確かめる。"""

    def setUp(self):
        super().setUp()
        self.branch({"skills/beta/SKILL.md": BAD})
        git(self.repo, "remote", "set-url", "origin", "https://github.com/synth/cards.git")

    def test_the_branch_would_stop(self):
        self.stopped()

    def test_script_is_missing(self):
        (self.home_b / CHECK_PATH).unlink()
        self.not_checked("検査のスクリプトがない")

    def test_check_does_not_finish(self):
        for code in (2, 137):
            with self.subTest(code):
                self.fake_check("import sys\nsys.exit(%d)\n" % code)
                self.not_checked("検査が終わらなかった(終了コード %d)" % code)
        for code in (0, 1):  # 検査の外の例外でも 1 で終わるため、出力を読めなければ止めない
            with self.subTest(code):
                self.fake_check("import sys\nprint('形の違う出力')\nsys.exit(%d)\n" % code)
                self.not_checked("検査の出力を読めない")

    def test_reason_of_the_check_is_shown(self):
        (self.tool / "glossary/scripts/check_terms.py").write_text("raise RuntimeError('x')\n", encoding="utf-8")
        self.not_checked("避ける表現の検査が終わらない")

    def test_exception_in_the_hook(self):
        self.not_checked("フックの中で例外が起きた", cwd=7)

    def test_no_base(self):
        self.not_checked("基点を求められない", "gh pr create --base none")
        git(self.repo, "update-ref", "-d", "refs/remotes/origin/master")
        self.not_checked("基点を求められない")
        git(self.repo, "symbolic-ref", "-d", "refs/remotes/origin/HEAD")
        self.not_checked("基点を求められない")

    def test_unrelated_history(self):
        git(self.repo, "checkout", "-q", "--orphan", "alone")
        commit(self.repo)
        self.not_checked("merge-base を求められない")

    def test_no_head(self):
        self.not_checked("枝がない", "gh pr create --head none")

    def test_not_a_repository(self):
        plain = self.work / "plain"
        plain.mkdir()
        self.not_checked("git のリポジトリでない", "cd %s && gh pr create" % plain)
        self.not_checked("git のリポジトリでない", "cd %s/none && gh pr create" % plain)

    def test_unknown_variable(self):
        for command in ('cd "$UNKNOWN_DIR" && gh pr create', "cd $(mktemp -d) && gh pr create",
                        "for d in a b; do cd $d && gh pr create; done",
                        "HOME=$(pwd); cd ~ && gh pr create", "pushd x && gh pr create"):
            with self.subTest(command):
                self.not_checked("cd の先", command)
        for option in ("--head", "--base", "-H", "--head="):
            with self.subTest(option):
                self.not_checked("枝の名前に展開できない変数がある",
                                 'gh pr create %s"$UNKNOWN_BRANCH"' % (option if option[-1] == "=" else option + " "))

    def test_another_repository(self):
        for command, env in (("gh pr create -R other/repo", {}), ("gh pr create --repo other/repo", {}),
                             ("gh -R other/repo pr create", {}), ("gh pr create", {"GH_REPO": "other/repo"}),
                             ("GH_REPO=other/repo gh pr create", {}), ("export GH_REPO=other/repo; gh pr create", {})):
            with self.subTest(command, env=env):
                self.not_checked("作業ツリーの origin と違う", command, env=env)
        self.stopped("gh pr create -R synth/cards", env={"GH_REPO": "other/repo"})

    def test_command_that_cannot_be_read(self):
        self.not_checked("コマンドを解析できない", "gh pr create --title 'x")
        self.assertEqual(self.run_hook("echo 'pr create gh").stdout, b"")

    def slow_check(self):
        pids = self.work / "pids"
        self.fake_check(
            "import os, signal, subprocess, sys, time\n"
            "signal.signal(signal.SIGTERM, signal.SIG_IGN)\n"
            "child = subprocess.Popen([sys.executable, '-c', 'import signal, time; '\n"
            "                          'signal.signal(signal.SIGTERM, signal.SIG_IGN); time.sleep(60)'])\n"
            "with open(%r, 'w') as f:\n"
            "    f.write('%%d %%d\\n' %% (os.getpid(), child.pid))\n"
            "time.sleep(60)\n" % str(pids))
        return pids

    def assert_gone(self, pids):
        found = [int(pid) for pid in pids.read_text().split()]
        self.assertEqual(len(found), 2)
        self.assertEqual([pid for pid in found if alive(pid)], [])

    def test_time_is_up(self):
        pids = self.slow_check()
        start = time.monotonic()
        self.not_checked("時間切れ", argv=["-c", SHORT, str(GATE), "4"])
        self.assertLess(time.monotonic() - start, 30)
        self.assert_gone(pids)

    def test_real_check_cleans_up_when_time_is_up(self):
        started = self.work / "started"
        (self.tool / "glossary/scripts/check_terms.py").write_text(
            "import os, time\nopen(%r, 'w').write(str(os.getpid()))\ntime.sleep(60)\n" % str(started), encoding="utf-8")
        self.not_checked("時間切れ", argv=["-c", SHORT, str(GATE), "8"])
        self.assertFalse(alive(int(started.read_text())))
        self.assertEqual(os.listdir(self.tmp), [])

    def test_the_hook_is_stopped_from_outside(self):
        pids = self.slow_check()
        data = json.dumps({"tool_name": "Bash", "tool_input": {"command": "gh pr create"}, "cwd": str(self.repo)})
        process = subprocess.Popen([sys.executable, "-c", SHORT, str(GATE), "50"], env=self.environment(),
                                   stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        process.stdin.write(data.encode("utf-8"))
        process.stdin.close()
        while not (pids.is_file() and pids.read_text().endswith("\n")) and process.poll() is None:
            time.sleep(0.05)
        process.send_signal(signal.SIGTERM)
        process.wait(timeout=30)
        process.stdout.close()
        self.assert_gone(pids)


class RegistrationTest(Gate):
    def test_limits(self):
        gate = load(GATE)
        self.assertEqual(gate.LIMIT, 20)
        self.assertLess(gate.LIMIT + gate.GRACE, 30)

    def test_settings(self):
        config = json.loads(SETTINGS.read_text(encoding="utf-8"))
        entries = [h for g in config["hooks"]["PreToolUse"] if g["matcher"] == "Bash" for h in g["hooks"]
                   if GATE.name in h["command"]]
        self.assertEqual([(h["type"], h["timeout"]) for h in entries], [("command", 30)])
        self.branch({"skills/beta/SKILL.md": BAD})

        def run(command, home):
            data = json.dumps({"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(self.repo)})
            return subprocess.run(["sh", "-c", entries[0]["command"]], input=data.encode("utf-8"),
                                  env=self.environment(home=home), stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        for command in ("ls", "gh pr create"):
            done = run(command, self.home_a)
            self.assertEqual((done.returncode, done.stdout, done.stderr), (0, b"", b""))
        (self.home_b / ".claude/hooks").mkdir()
        shutil.copy(GATE, self.home_b / ".claude/hooks")
        done = run("gh pr create", self.home_b)
        self.assertEqual(json.loads(done.stdout.decode("utf-8"))["hookSpecificOutput"]["permissionDecision"], "deny")


class WorkflowTest(Sample):
    """job skill-rules の定義と、検査の step のコマンドを確かめる。"""

    def job(self):
        text = WORKFLOW.read_text(encoding="utf-8")
        return re.search(r"^  skill-rules:\n((?:    .*\n|\n)+)", text, re.M).group(1)

    def command(self):
        found = re.findall(r"^        run: (.*check_skills\.py .*)$", self.job(), re.M)
        self.assertEqual(len(found), 1)
        return found[0]

    def test_definition(self):
        job = self.job()
        for part in ("runs-on: ubuntu-latest", "timeout-minutes: 5", "fetch-depth: 0", "persist-credentials: false",
                     "ref: $" + "{{ github.event.pull_request.head.sha }}",
                     "BASE_SHA: $" + "{{ github.event.pull_request.base.sha }}",
                     "if: github.event_name == 'pull_request'"):
            self.assertEqual(job.count(part), 1, part)
        self.assertNotIn("secrets", job)
        self.assertNotIn("run: |", job)
        for line in re.findall(r"run: (.*)", job):
            self.assertNotIn("{{", line)
        root = CLAUDE.parents[2]
        for path in ("skills/skill-rules/tests/test_check_skills.py", "skills/skill-rules/tests/test_rules_doc.py",
                     "skills/skill-rules-review/tests/test_check_review.py", "hooks/tests/test_skill_rules_gate.py"):
            self.assertIn("run: python3 %s/%s\n" % (ROOT, path), job)
            self.assertTrue((root / ROOT / path).is_file(), path)

    def test_command(self):
        self.rebase_sample({"skills/skill-rules/scripts/check_skills.py": CHECK.read_bytes(),
                            "skills/glossary/scripts/check_terms.py": TERMS.read_bytes()})
        base = git(self.repo, "rev-parse", "origin/master")

        def run(repo):
            return subprocess.run(["bash", "-e", "-c", self.command()], cwd=str(repo),
                                  env=dict(ENV, HOME=str(self.home_a), TMPDIR=str(self.tmp), BASE_SHA=base),
                                  stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        cases = [
            ("写し", {"skills/beta/SKILL.md": BETA + "青い箱は毎朝ひらく。\n"}, 1),
            ("参照先", {"skills/beta/SKILL.md": BETA + "`~/.claude/guides/none.md` を読む。\n"}, 1),
            ("避ける表現", {"skills/beta/SKILL.md": BAD}, 1),
            ("正本だけの変更", {"CLAUDE.md": CLAUDE_MD.replace("毎朝", "毎晩")}, 1),
            ("正本と表の変更", {"CLAUDE.md": CLAUDE_MD.replace("毎朝", "毎晩"), TABLE_PATH: TABLE.replace("毎朝", "毎晩")}, 0),
            ("壊れた用語集", {"guides/glossary.md": "# 用語集\n"}, 2),
            ("README だけ", {"/README.md": "# 直した\n"}, 0),
            ("違反なし", {"skills/beta/SKILL.md": GOOD}, 0),
        ]
        for name, files, code in cases:
            with self.subTest(name):
                self.branch(files)
                done = run(self.repo)
                self.assertEqual(done.returncode, code, done.stdout.decode("utf-8"))
        git(self.repo, "push", "-q", "origin", "HEAD:refs/heads/feat/ci")
        git(self.work, "clone", "-q", "--depth", "1", "-b", "feat/ci", "file://" + str(self.work / "cards.git"), "shallow")
        shallow = self.work / "shallow"
        self.assertEqual(git(shallow, "rev-parse", "--is-shallow-repository"), "true")
        for reason in ("基点のコミットがない", "merge-base を求められない"):
            with self.subTest(reason):
                done = run(shallow)
                self.assertNotEqual(done.returncode, 0)
                self.assertIn(reason, done.stdout.decode("utf-8"))
            git(shallow, "fetch", "-q", "--depth", "1", "origin", "master")


if __name__ == "__main__":
    unittest.main()
