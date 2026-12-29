#!/usr/bin/env python3
"""skill-usage.py の試験である。標準ライブラリの unittest だけで動く。

実行: python3 config/claude/.claude/hooks/tests/test_skill_usage.py

入力はすべて合成した値である。子のプロセスの環境は、試験が自分で作る。HOME と SKILL_USAGE_DIR は
一時ディレクトリを指し、CLAUDE_TOWER_SESSION_ID と CLAUDE_CODE_SESSION_ID は、試験ごとに設定するか消す。
TZ は Asia/Tokyo を明示する。保管庫は、試験の中で zstd のコマンドで作る。
"""
import contextlib
import hashlib
import importlib.util
import io
import json
import os
import re
import shutil
import signal
import statistics
import subprocess
import sys
import tarfile
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
HOOKS = HERE.parent
TOOL = HOOKS / "skill-usage.py"
CLAUDE_DIR = HOOKS.parent
SETTINGS = CLAUDE_DIR / "settings.json"
REPO_ROOT = HERE.parents[4]
WORKFLOW = REPO_ROOT / ".github" / "workflows" / "main.yml"
SAFE_CLOSE = CLAUDE_DIR / "skills" / "safe-close" / "SKILL.md"

CONV1 = "aaaaaaaa-0000-4000-8000-000000000001"
CONV2 = "aaaaaaaa-0000-4000-8000-000000000002"
CONV3 = "aaaaaaaa-0000-4000-8000-000000000003"
TOWER1 = "tower_00000000-0000-4000-8000-0000000000f1"
FIELDS = {"v", "ts", "skill", "via", "source", "conv", "call", "tower", "cwd", "repo", "agent_id", "agent_type", "ok"}
TS_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
IS_ROOT = hasattr(os, "geteuid") and os.geteuid() == 0

_MOD = None


def load_mod():
    """道具を、関数の単位の試験のために読み込む(ファイルの名前にハイフンがあるため、パスで読む)。"""
    global _MOD
    if _MOD is None:
        sys.dont_write_bytecode = True  # 道具の隣に __pycache__ を作らない
        spec = importlib.util.spec_from_file_location("skill_usage", str(TOOL))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _MOD = mod
    return _MOD


class Base(unittest.TestCase):
    maxDiff = None

    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="skill-usage-test-"))
        self.addCleanup(self._cleanup)
        self.home = os.path.join(self.tmp, "home")
        self.work = os.path.join(self.tmp, "work")
        self.usage = os.path.join(self.work, "usage")
        self.proj_a = os.path.join(self.work, "proj-a")
        self.proj_wt = os.path.join(self.work, "proj-a-wt", "feat")
        self.bin = os.path.join(self.tmp, "bin")
        for d in (self.home, self.work, self.bin):
            os.makedirs(d)

    def _cleanup(self):
        for root, dirs, files in os.walk(self.tmp):
            for n in dirs + files:
                p = os.path.join(root, n)
                if not os.path.islink(p):
                    try:
                        os.chmod(p, 0o700)
                    except OSError:
                        pass
        shutil.rmtree(self.tmp, ignore_errors=True)

    # --- 環境 ---
    def env(self, **over):
        e = {
            "PATH": self.bin + os.pathsep + os.environ.get("PATH", ""),
            "HOME": self.home,
            "SKILL_USAGE_DIR": self.usage,
            "TZ": "Asia/Tokyo",
            "LANG": "C.UTF-8",
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_GLOBAL": os.devnull,
            "FAKE_GH_LOG": os.path.join(self.tmp, "gh.log"),
        }
        for k, v in over.items():
            if v is None:
                e.pop(k, None)
            else:
                e[k] = v
        return e

    def tool(self, *args, stdin=b"", env=None, cwd=None):
        if isinstance(stdin, str):
            stdin = stdin.encode()
        return subprocess.run([sys.executable, str(TOOL), *args], input=stdin, capture_output=True,
                              env=env if env is not None else self.env(), cwd=cwd or self.work, timeout=120)

    def hook(self, obj, env=None):
        data = obj if isinstance(obj, (bytes, str)) else json.dumps(obj, ensure_ascii=False)
        return self.tool("hook", stdin=data, env=env)

    def git(self, *args, cwd=None):
        e = self.env()
        e.update({"GIT_AUTHOR_NAME": "synth", "GIT_AUTHOR_EMAIL": "synth@example.com",
                  "GIT_COMMITTER_NAME": "synth", "GIT_COMMITTER_EMAIL": "synth@example.com"})
        subprocess.run(["git", *args], cwd=cwd, env=e, check=True, capture_output=True)

    def make_repo(self, path, origin=None):
        os.makedirs(path, exist_ok=True)
        self.git("init", "-q", "-b", "main", path)
        if origin:
            self.git("remote", "add", "origin", origin, cwd=path)
        return path

    def make_proj(self):
        """主の作業ツリー proj-a と、追加の作業ツリー proj-a-wt/feat を作る。"""
        self.make_repo(self.proj_a)
        self.git("commit", "-q", "--allow-empty", "-m", "init", cwd=self.proj_a)
        os.makedirs(os.path.dirname(self.proj_wt))
        self.git("worktree", "add", "-q", "-b", "feat", self.proj_wt, cwd=self.proj_a)

    def install_skills(self, plugin_enabled=True):
        """導入されているスキルの一覧を HOME に作る: alpha-skill・gamma-skill・plug:beta-skill。"""
        for n in ("alpha-skill", "gamma-skill"):
            d = os.path.join(self.home, ".claude", "skills", n)
            os.makedirs(d, exist_ok=True)
            Path(d, "SKILL.md").write_text("---\nname: %s\n---\n" % n)
        root = os.path.join(self.home, ".claude", "plugins", "cache", "synth-market", "plug", "1.0.0")
        os.makedirs(os.path.join(root, "skills", "beta-skill"), exist_ok=True)
        Path(root, "skills", "beta-skill", "SKILL.md").write_text("---\nname: beta-skill\n---\n")
        Path(self.home, ".claude", "plugins", "installed_plugins.json").write_text(json.dumps(
            {"version": 2, "plugins": {"plug@synth-market": [{"scope": "user", "installPath": root, "version": "1.0.0"}]}}))
        Path(self.home, ".claude", "settings.json").write_text(json.dumps(
            {"enabledPlugins": {"plug@synth-market": plugin_enabled}}))
        # スキルでないコマンド(.claude/commands/ のコマンド)
        os.makedirs(os.path.join(self.proj_a, ".claude", "commands"), exist_ok=True)
        Path(self.proj_a, ".claude", "commands", "local-command.md").write_text("合成したコマンド\n")

    # --- 記録 ---
    def event_files(self):
        if not os.path.isdir(self.usage):
            return []
        return sorted(n for n in os.listdir(self.usage) if n.startswith("events-") and n.endswith(".jsonl"))

    def rows(self, usage=None):
        usage = usage or self.usage
        out = []
        if not os.path.isdir(usage):
            return out
        for n in sorted(os.listdir(usage)):
            if n.startswith("events-") and n.endswith(".jsonl"):
                for line in Path(usage, n).read_bytes().splitlines():
                    out.append(json.loads(line))
        return out

    def raw_record(self, usage=None):
        usage = usage or self.usage
        out = b""
        if os.path.isdir(usage):
            for n in sorted(os.listdir(usage)):
                out += n.encode() + b"\n" + Path(usage, n).read_bytes()
        return out

    def write_rows(self, rows, usage=None, extra_lines=()):
        usage = usage or self.usage
        os.makedirs(usage, exist_ok=True)
        for r in rows:
            r = dict(r)
            r.setdefault("v", 1)
            with open(os.path.join(usage, "events-%s.jsonl" % r["ts"][:7]), "a", encoding="utf-8") as f:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        for month, line in extra_lines:
            with open(os.path.join(usage, "events-%s.jsonl" % month), "a", encoding="utf-8") as f:
                f.write(line + "\n")

    # --- フックの入力(合成) ---
    def post(self, skill="alpha-skill", call="toolu_01SYNTHdirect0000000000001", cwd=None, conv=CONV1, **extra):
        d = {
            "session_id": conv,
            "transcript_path": "%s/.claude/projects/-synth-proj-a/%s.jsonl" % (self.home, conv),
            "cwd": cwd or self.proj_a,
            "prompt_id": "bbbbbbbb-0000-4000-8000-000000000001",
            "permission_mode": "auto",
            "hook_event_name": "PostToolUse",
            "tool_name": "Skill",
            "tool_input": {"skill": skill, "args": "MARKER-ARGS-7f3a 引数の目印"},
            "tool_response": {"success": True, "commandName": skill},
            "tool_use_id": call,
            "duration_ms": 1200,
        }
        d.update(extra)
        return d

    def expansion(self, name, prompt_id, source="userSettings", cwd=None, **extra):
        d = {
            "session_id": CONV1,
            "transcript_path": "%s/.claude/projects/-synth-proj-a/%s.jsonl" % (self.home, CONV1),
            "cwd": cwd or self.proj_a,
            "prompt_id": prompt_id,
            "hook_event_name": "UserPromptExpansion",
            "expansion_type": "slash_command",
            "command_name": name,
            "command_args": "MARKER-SLASH-ARGS-91c2",
            "prompt": "MARKER-PROMPT-55e0 指示文の目印",
        }
        if source is not None:
            d["command_source"] = source
        d.update(extra)
        return d

    def assert_silent_ok(self, r):
        self.assertEqual(r.returncode, 0)
        self.assertEqual(r.stdout, b"")
        self.assertEqual(r.stderr, b"")


# --- トランスクリプトの行(合成) ---
def _line(ts, cwd, conv, typ, message, **extra):
    d = {"parentUuid": "cccccccc-0000-4000-8000-000000000000", "isSidechain": False,
         "uuid": "cccccccc-0000-4000-8000-000000000001", "timestamp": ts, "userType": "external",
         "cwd": cwd, "sessionId": conv, "version": "0.0.0-synthetic", "gitBranch": "main", "type": typ,
         "message": message}
    d.update(extra)
    return d


def t_tool(ts, cwd, conv, skill, call, args="MARKER-TRANSCRIPT-ARGS-3d1b"):
    inp = {"skill": skill}
    if args:
        inp["args"] = args
    return _line(ts, cwd, conv, "assistant", {"role": "assistant", "content": [
        {"type": "text", "text": "スキルを呼ぶ。"},
        {"type": "tool_use", "id": call, "name": "Skill", "input": inp}]})


def t_repl(ts, cwd, conv, skill, call):
    return _line(ts, cwd, conv, "assistant", {"role": "assistant", "model": "<synthetic>", "content": [
        {"type": "tool_use", "id": call, "name": "Skill", "input": {"skill": skill}}]},
        isVirtual=True, ranByToolUseId="toolu_01SYNTHreplparent0000000009")


def t_sub(ts, cwd, conv, skill, call):
    return _line(ts, cwd, conv, "assistant", {"role": "assistant", "content": [
        {"type": "tool_use", "id": call, "name": "Skill", "input": {"skill": skill}}]},
        isSidechain=True, agentId="agent-synth-0001")


def t_slash(ts, cwd, conv, name, prompt_id):
    content = ("<command-name>/%s</command-name>\n<command-message>%s</command-message>\n"
               "<command-args>MARKER-TRANSCRIPT-SLASH-ARGS-8a44</command-args>" % (name, name))
    extra = {"promptId": prompt_id} if prompt_id else {}
    return _line(ts, cwd, conv, "user", {"role": "user", "content": content}, **extra)


def t_read(ts, cwd, conv, path, call):
    return _line(ts, cwd, conv, "assistant", {"role": "assistant", "content": [
        {"type": "tool_use", "id": call, "name": "Read", "input": {"file_path": path}}]})


def t_user(ts, cwd, conv, text, prompt_id="bbbbbbbb-0000-4000-8000-000000000014"):
    return _line(ts, cwd, conv, "user", {"role": "user", "content": text}, promptId=prompt_id)


def t_failed(ts, cwd, conv, call):
    return _line(ts, cwd, conv, "user", {"role": "user", "content": [
        {"type": "tool_result", "tool_use_id": call, "content": "Unknown skill", "is_error": True}]},
        toolUseResult={"success": False})


MENTION_USER = ('この行は、本文に {"type":"tool_use","name":"Skill","input":{"skill":"ghost-skill"}} と '
                '<command-name> の説明を含むだけである。')
TRUNCATED = ('{"type":"assistant","timestamp":"2026-12-12T00:00:00.000Z","message":{"content":'
             '[{"type":"tool_use","name":"Skill","id":"toolu_01SYNTHtruncated')


def write_jsonl(path, lines, raw_tail=None):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        for ln in lines:
            f.write((ln if isinstance(ln, str) else json.dumps(ln, ensure_ascii=False)) + "\n")
        if raw_tail is not None:
            f.write(raw_tail)


def make_archive(path, members):
    """members: {tar の中の名前: 行の列}。.tar を作り、zstd のコマンドで .tar.zst にする。"""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    plain = path[:-len(".zst")]
    with tarfile.open(plain, "w") as tf:
        for name, lines in members.items():
            data = "".join(json.dumps(ln, ensure_ascii=False) + "\n" for ln in lines).encode()
            info = tarfile.TarInfo(name)
            info.size = len(data)
            info.mtime = 1790000000
            tf.addfile(info, io.BytesIO(data))
    subprocess.run(["zstd", "-q", "-f", "--rm", plain, "-o", path], check=True)


def scan_stats(stdout):
    out = {}
    for line in stdout.decode().splitlines():
        m = re.match(r"^(.+?): (\d+)$", line)
        if m:
            out[m.group(1)] = int(m.group(2))
    return out


def keyset(rows):
    out = []
    for r in rows:
        if r["via"] == "slash":
            out.append((r["conv"], "slash", r["call"], r["skill"]))
        else:
            out.append((r["conv"], r["via"], r["call"]))
    return out


# ======================================================================
# 受け口
# ======================================================================
class HookTest(Base):
    def setUp(self):
        super().setUp()
        self.make_proj()
        self.install_skills()

    def test_tool_calls_direct_repl_plugin_subagent(self):
        """REQ-002-001・002・003・006・008・009・010"""
        env = self.env(CLAUDE_TOWER_SESSION_ID=TOWER1)
        inputs = [
            self.post(),
            self.post(call="repl_00000000-0000-4000-8000-0000000000a1"),
            self.post(skill="plug:beta-skill", call="toolu_01SYNTHplugin0000000000002"),
            self.post(call="toolu_01SYNTHsubagent00000000003", cwd=self.proj_wt,
                      agent_id="agent-synth-0001", agent_type="general-purpose"),
        ]
        for i in inputs:
            self.assert_silent_ok(self.hook(i, env=env))
        rows = self.rows()
        self.assertEqual(len(rows), 4)
        # 月は行の ts から読む(試験の途中で月が変わっても落ちない)
        self.assertEqual(self.event_files(), sorted({"events-%s.jsonl" % r["ts"][:7] for r in rows}))
        for r in rows:
            self.assertEqual((r["via"], r["source"], r["v"], r["conv"], r["tower"]),
                             ("tool", "hook", 1, CONV1, TOWER1))
            self.assertLessEqual(set(r), FIELDS)
            self.assertRegex(r["ts"], TS_RE)
        self.assertEqual([(r["skill"], r["call"]) for r in rows], [
            ("alpha-skill", "toolu_01SYNTHdirect0000000000001"),
            ("alpha-skill", "repl_00000000-0000-4000-8000-0000000000a1"),
            ("plug:beta-skill", "toolu_01SYNTHplugin0000000000002"),
            ("alpha-skill", "toolu_01SYNTHsubagent00000000003"),
        ])
        for r in rows[:3]:
            self.assertNotIn("agent_id", r)
            self.assertNotIn("agent_type", r)
            self.assertEqual((r["cwd"], r["repo"]), (self.proj_a, "proj-a"))
        self.assertEqual((rows[3]["agent_id"], rows[3]["agent_type"]), ("agent-synth-0001", "general-purpose"))
        self.assertEqual((rows[3]["cwd"], rows[3]["repo"]), (self.proj_wt, "proj-a"))
        before = self.raw_record()
        self.assert_silent_ok(self.hook(self.post(), env=self.env(CLAUDE_TOWER_SESSION_ID=None)))
        after = self.raw_record()
        self.assertTrue(after.startswith(before))
        rows = self.rows()
        self.assertEqual(len(rows), 5)
        self.assertNotIn("tower", rows[4])

    def test_empty_tower_id_is_omitted(self):
        self.hook(self.post(), env=self.env(CLAUDE_TOWER_SESSION_ID=""))
        self.assertNotIn("tower", self.rows()[0])

    def test_slash_records_only_skills(self):
        """REQ-002-004・005・030"""
        P = "bbbbbbbb-0000-4000-8000-00000000000%d"
        inputs = [
            self.expansion("alpha-skill", P % 2),
            self.expansion("/alpha-skill", P % 3),
            self.expansion("plug:beta-skill", P % 4, source="synthetic-unknown-value"),
            self.expansion("alpha-skill", P % 5, source=None),
            self.expansion("model", P % 6, source="builtin"),
            self.expansion("model", P % 7, source="synthetic-unknown-value"),
            self.expansion("local-command", P % 8, source=None),
            self.expansion("local-command", P % 9),  # スキルと同じ command_source でも、一覧になければ書かない
        ]
        for i in inputs:
            self.assert_silent_ok(self.hook(i))
        rows = self.rows()
        self.assertEqual(len(rows), 4)
        for r in rows:
            self.assertEqual((r["via"], r["source"]), ("slash", "hook"))
            self.assertFalse(r["skill"].startswith("/"))
        self.assertEqual([r["skill"] for r in rows], ["alpha-skill", "alpha-skill", "plug:beta-skill", "alpha-skill"])
        self.assertEqual([r["call"] for r in rows], [P % 2, P % 3, P % 4, P % 5])

    def test_slash_ignores_other_expansion_types(self):
        self.assert_silent_ok(self.hook(self.expansion("alpha-skill", "p-x", expansion_type="file_reference")))
        self.assertEqual(self.rows(), [])

    def test_slash_project_skill_from_subdirectory(self):
        d = os.path.join(self.proj_a, ".claude", "skills", "proj-skill")
        os.makedirs(d)
        Path(d, "SKILL.md").write_text("x\n")
        sub = os.path.join(self.proj_a, "src", "deep")
        os.makedirs(sub)
        self.hook(self.expansion("proj-skill", "p-1", cwd=sub))
        self.hook(self.expansion("proj-skill", "p-2", cwd=self.work))  # 作業ディレクトリの外からは、スキルでない
        self.assertEqual([(r["skill"], r["call"]) for r in self.rows()], [("proj-skill", "p-1")])

    def test_slash_synced_plugin_skill(self):
        root = os.path.join(self.home, ".claude", "plugins", "synced", "synth-a", "synth-b")
        os.makedirs(os.path.join(root, ".claude-plugin"))
        os.makedirs(os.path.join(root, "skills", "sync-skill"))
        Path(root, ".claude-plugin", "plugin.json").write_text(json.dumps({"name": "synced-plug"}))
        Path(root, "skills", "sync-skill", "SKILL.md").write_text("x\n")
        self.hook(self.expansion("synced-plug:sync-skill", "p-1"))
        self.hook(self.expansion("other-plug:sync-skill", "p-2"))
        self.assertEqual([r["call"] for r in self.rows()], ["p-1"])

    def test_slash_disabled_plugin_is_not_a_skill(self):
        self.install_skills(plugin_enabled=False)
        self.hook(self.expansion("plug:beta-skill", "p-1"))
        self.assertEqual(self.rows(), [])

    def test_slash_rejects_names_that_escape_the_skills_directory(self):
        os.makedirs(os.path.join(self.home, ".claude", "outside"))
        Path(self.home, ".claude", "outside", "SKILL.md").write_text("x\n")
        for name in ("../outside", "alpha-skill/../alpha-skill", "..", "", "plug:../beta-skill", "a:b:c"):
            self.assert_silent_ok(self.hook(self.expansion(name, "p-1")))
        self.assertEqual(self.rows(), [])

    def test_no_args_and_no_prompt_in_record(self):
        """REQ-002-007。目印が入力にあることを先に確かめる。"""
        a = json.dumps(self.post(), ensure_ascii=False)
        b = json.dumps(self.expansion("alpha-skill", "p-1"), ensure_ascii=False)
        self.assertIn("MARKER-ARGS-7f3a", a)
        self.assertIn("MARKER-SLASH-ARGS-91c2", b)
        self.assertIn("MARKER-PROMPT-55e0", b)
        self.hook(a)
        self.hook(b)
        self.assertEqual(len(self.rows()), 2)
        for n in os.listdir(self.usage):
            self.assertNotIn(b"MARKER-", Path(self.usage, n).read_bytes())

    def test_ok_follows_tool_response(self):
        self.hook(self.post(call="t-1"))
        self.hook(self.post(call="t-2", skill="no-such-skill", tool_response={"success": False}))
        self.hook(self.post(call="t-3", tool_response="文字列の応答"))
        rows = self.rows()
        self.assertIs(rows[0]["ok"], True)
        self.assertIs(rows[1]["ok"], False)
        self.assertNotIn("ok", rows[2])

    def test_bad_input_writes_nothing_and_stays_silent(self):
        """REQ-002-031"""
        no_skill = self.post()
        no_skill["tool_input"] = {}
        other_tool = self.post()
        other_tool["tool_name"] = "Bash"
        cases = [b"", b"{broken", json.dumps(no_skill), b"[]", b'"text"', b"null", b"\xff\xfe\x00",
                 json.dumps(self.post(skill=123)), json.dumps(self.post(skill="")),
                 json.dumps(self.post(skill=["a"])), json.dumps(other_tool),
                 json.dumps(self.post(skill="x" * 5000)), json.dumps({"tool_name": "Skill", "tool_input": "x"}),
                 # 名前の書式(REQ-002-082 の正規表現)に合わない値は、記録に書かない
                 json.dumps(self.post(skill="Bad Name!")), json.dumps(self.post(skill="Alpha-Skill")),
                 json.dumps(self.post(skill="これは名前でない文である")), json.dumps(self.post(skill="alpha-skill\n")),
                 json.dumps(self.post(skill="a:b:c")), json.dumps(self.post(skill="alpha skill"))]
        for c in cases:
            self.assert_silent_ok(self.hook(c))
        self.assertEqual(self.rows(), [])

    def test_unknown_subcommand_free_hook_never_fails_on_odd_fields(self):
        odd = self.post(session_id=["x"], cwd=123, tool_use_id={"a": 1}, agent_id=5, agent_type=None)
        self.assert_silent_ok(self.hook(odd))
        rows = self.rows()
        self.assertEqual(len(rows), 1)
        self.assertEqual(set(rows[0]) - {"ok"}, {"v", "ts", "skill", "via", "source"})

    def test_unwritable_record_stays_silent(self):
        """REQ-002-032"""
        blocker = os.path.join(self.work, "plain-file")
        Path(blocker).write_text("x")
        r = self.hook(self.post(), env=self.env(SKILL_USAGE_DIR=os.path.join(blocker, "usage")))
        self.assert_silent_ok(r)
        if IS_ROOT:
            self.skipTest("root では権限の試験ができない")
        self.hook(self.post())
        f = os.path.join(self.usage, self.event_files()[0])
        size = os.path.getsize(f)
        os.chmod(f, 0o400)
        self.assert_silent_ok(self.hook(self.post()))
        self.assertEqual(os.path.getsize(f), size)
        os.chmod(f, 0o600)
        os.chmod(self.usage, 0o500)
        self.assert_silent_ok(self.hook(self.post(), env=self.env(SKILL_USAGE_DIR=os.path.join(self.usage, "sub"))))

    @unittest.skipIf(IS_ROOT, "root では権限の試験ができない")
    def test_hook_does_not_read_existing_lines(self):
        """REQ-002-033。月のファイルを、追記はできるが読めない権限にする。"""
        self.hook(self.post())
        f = os.path.join(self.usage, self.event_files()[0])
        one = os.path.getsize(f)
        os.chmod(f, 0o200)
        self.assert_silent_ok(self.hook(self.post()))
        self.assertEqual(os.path.getsize(f), one * 2)

    def _big_month_file(self, month=None):
        os.makedirs(self.usage, exist_ok=True)
        f = os.path.join(self.usage, "events-%s.jsonl" % (month or time.strftime("%Y-%m", time.gmtime())))
        line = json.dumps({"v": 1, "ts": "2026-01-01T00:00:00Z", "skill": "filler-skill", "via": "tool",
                           "source": "scan", "conv": "c-fill", "call": "toolu_fill", "cwd": "/srv/synth/" + "x" * 80})
        n = (4 * 1024 * 1024) // (len(line) + 1) + 1
        with open(f, "w") as fh:
            fh.write((line + "\n") * n)
        return f

    def test_eight_concurrent_hooks_keep_lines_whole(self):
        """REQ-002-008・034"""
        # 試験の途中で月が変わっても落ちないように、今の月と 10 分後の月のファイルを作り、行がどちらに入ったかは行から読む
        months = sorted({time.strftime("%Y-%m", time.gmtime(time.time() + d)) for d in (0, 600)})
        before = {}
        for month in months:
            f = self._big_month_file(month)
            size = os.path.getsize(f)
            self.assertGreaterEqual(size, 4 * 1024 * 1024)
            before[f] = (size, hashlib.sha256(Path(f).read_bytes()).hexdigest())
        procs = []
        for i in range(8):
            p = subprocess.Popen([sys.executable, str(TOOL), "hook"], stdin=subprocess.PIPE,
                                 stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=self.env(), cwd=self.work)
            procs.append(p)
        # 8 個の標準入力に全部書いてから、続けて閉じる。8 個は入力の終わりを待っていて、同時に追記へ進む
        for i, p in enumerate(procs):
            p.stdin.write(json.dumps(self.post(call="toolu_01SYNTHconc%02d" % i)).encode())
            p.stdin.flush()
        for p in procs:
            p.stdin.close()
        for p in procs:
            self.assertEqual(p.wait(timeout=60), 0)
            self.assertEqual((p.stdout.read(), p.stderr.read()), (b"", b""))
            p.stdout.close()
            p.stderr.close()
        added = []
        for f, (size, digest) in before.items():
            data = Path(f).read_bytes()
            self.assertEqual(hashlib.sha256(data[:size]).hexdigest(), digest)
            tail = data[size:].split(b"\n")
            self.assertEqual(tail[-1], b"")
            for ln in tail[:-1]:
                self.assertEqual(json.loads(ln)["ts"][:7], os.path.basename(f)[len("events-"):-len(".jsonl")])
            added += tail[:-1]
        self.assertEqual(self.event_files(), sorted(os.path.basename(f) for f in before))
        self.assertEqual(len(added), 8)
        for ln in added:
            self.assertLessEqual(len(ln) + 1, 4096)
        self.assertEqual(sorted(json.loads(ln)["call"] for ln in added), ["toolu_01SYNTHconc%02d" % i for i in range(8)])

    def test_time_with_four_megabyte_file_is_reported(self):
        """REQ-002-033 の時間。値を出力するだけで、合否にしない(合否は、導入するマシンでの計測で決める)。"""
        self._big_month_file()
        times = []
        for i in range(5):
            t = time.monotonic()
            self.assert_silent_ok(self.hook(self.post(call="toolu_time%d" % i)))
            times.append((time.monotonic() - t) * 1000)
        sys.stderr.write("\n[計測] 受け口の実行の時間(4 MB の月のファイル、5 回の中央値): %.0f ms\n" % statistics.median(times))

    def test_line_is_capped(self):
        """REQ-002-010(cwd は 1,024 バイトまで)・REQ-002-034(1 行は 4,096 バイト以下)"""
        long_cwd = "/srv/synth/" + "あ" * 2000
        self.hook(self.post(cwd=long_cwd, call="toolu_" + "c" * 3000, conv="s" * 3000,
                            agent_id="a" * 3000, agent_type="t" * 3000),
                  env=self.env(CLAUDE_TOWER_SESSION_ID="tower_" + "w" * 3000))
        f = os.path.join(self.usage, self.event_files()[0])
        lines = Path(f).read_bytes().split(b"\n")[:-1]
        self.assertEqual(len(lines), 1)
        self.assertLessEqual(len(lines[0]) + 1, 4096)
        row = json.loads(lines[0])
        self.assertLessEqual(len(row["cwd"].encode()), 1024)
        self.assertTrue(long_cwd.startswith(row["cwd"]))

    def test_line_is_capped_when_cwd_grows_in_json(self):
        """REQ-002-034。JSON で 2 倍(二重引用符・バックスラッシュ)と 6 倍(制御文字)に膨らむ文字を 1,024 個入れる。"""
        chars = ('"', "\\", "\x01")
        for n, ch in enumerate(chars):
            self.assert_silent_ok(self.hook(
                self.post(cwd="/srv/synth/" + ch * 1024, call="toolu_%d" % n + "c" * 3000, conv="s" * 3000,
                          agent_id="a" * 3000, agent_type="t" * 3000),
                env=self.env(CLAUDE_TOWER_SESSION_ID="tower_" + "w" * 3000)))
        lines = b"".join(Path(self.usage, f).read_bytes() for f in self.event_files()).split(b"\n")[:-1]
        self.assertEqual(len(lines), 3)
        for n, ln in enumerate(lines):
            self.assertLessEqual(len(ln) + 1, 4096)
            row = json.loads(ln)
            self.assertTrue(row["call"].startswith("toolu_%d" % n))
            self.assertEqual((row["skill"], row["via"], row["source"], row["conv"]), ("alpha-skill", "tool", "hook", "s" * 200))
            if n < 2:  # 2 倍に膨らんでも収まるため、cwd は 1,024 バイトに切って残る
                self.assertEqual(row["cwd"], ("/srv/synth/" + chars[n] * 1024)[:1024])
                self.assertEqual(set(row), FIELDS - {"repo"})
            else:      # 6 倍に膨らむと収まらないため、場所の項目を省く。残りの項目は残る
                self.assertEqual(set(row), FIELDS - {"repo", "cwd"})

    def test_record_directory_is_private_to_the_owner(self):
        self.hook(self.post())
        self.assertEqual(os.stat(self.usage).st_mode & 0o777, 0o700)
        f = os.path.join(self.usage, self.event_files()[0])
        self.assertEqual(os.stat(f).st_mode & 0o077, 0)

    def test_default_directory_is_under_home(self):
        self.hook(self.post(), env=self.env(SKILL_USAGE_DIR=None))
        self.assertFalse(os.path.exists(self.usage))
        self.assertEqual(len(self.rows(os.path.join(self.home, ".claude", "skill-usage"))), 1)

    def test_repo_is_omitted_outside_a_work_tree(self):
        plain = os.path.join(self.work, "plain")
        os.makedirs(plain)
        self.hook(self.post(cwd=plain, call="t-1"))
        self.hook(self.post(cwd=os.path.join(self.work, "gone"), call="t-2"))
        rows = self.rows()
        self.assertEqual([r["cwd"] for r in rows], [plain, os.path.join(self.work, "gone")])
        for r in rows:
            self.assertNotIn("repo", r)


class UnitTest(Base):
    def test_repo_name(self):
        m = load_mod()
        self.make_proj()
        sub = os.path.join(self.proj_wt, "a", "b")
        os.makedirs(sub)
        self.assertEqual(m.repo_name(self.proj_a), "proj-a")
        self.assertEqual(m.repo_name(self.proj_wt), "proj-a")
        self.assertEqual(m.repo_name(sub), "proj-a")
        self.assertIsNone(m.repo_name(os.path.join(self.work, "gone")))
        self.assertIsNone(m.repo_name("relative/path"))
        self.assertIsNone(m.repo_name(None))
        broken = os.path.join(self.work, "broken")
        os.makedirs(broken)
        Path(broken, ".git").write_text("これは gitdir の行でない\n")
        self.assertIsNone(m.repo_name(broken))

    def test_row_key(self):
        m = load_mod()
        k = m.row_key
        self.assertEqual(k({"via": "tool", "conv": "c", "call": "x", "skill": "a"}),
                         k({"via": "tool", "conv": "c", "call": "x", "skill": "b"}))
        self.assertNotEqual(k({"via": "tool", "conv": "c", "call": "x"}), k({"via": "read", "conv": "c", "call": "x"}))
        self.assertNotEqual(k({"via": "tool", "conv": "c", "call": "x"}), k({"via": "tool", "conv": "d", "call": "x"}))
        self.assertNotEqual(k({"via": "slash", "conv": "c", "call": "p", "skill": "a"}),
                            k({"via": "slash", "conv": "c", "call": "p", "skill": "b"}))
        self.assertEqual(k({"via": "slash", "conv": "c", "call": "p", "skill": "a"}),
                         k({"via": "slash", "conv": "c", "call": "p", "skill": "a", "source": "scan"}))
        self.assertIsNone(k({"via": "tool", "conv": "c"}))

    def test_dedupe_prefers_hook(self):
        m = load_mod()
        rows = [
            {"via": "tool", "conv": "c", "call": "1", "source": "scan", "skill": "a"},
            {"via": "tool", "conv": "c", "call": "1", "source": "hook", "skill": "a", "ok": False},
            {"via": "tool", "conv": "c", "call": "1", "source": "scan", "skill": "a"},
            {"via": "tool", "conv": "c", "skill": "a", "source": "hook"},
            {"via": "tool", "conv": "c", "skill": "a", "source": "hook"},
        ]
        out = m.dedupe(rows)
        self.assertEqual(len(out), 3)
        self.assertEqual(out[0]["source"], "hook")
        self.assertIs(out[0]["ok"], False)

    def test_dedupe_carries_failure_to_the_adopted_row(self):
        """同じキーのどれかの行が ok: false なら、採用する行も ok: false になる。渡した行は変えない。"""
        m = load_mod()
        hook_ok = {"via": "tool", "conv": "c", "call": "1", "source": "hook", "skill": "a", "ok": True}
        hook_none = {"via": "tool", "conv": "c", "call": "1", "source": "hook", "skill": "a"}
        scan_bad = {"via": "tool", "conv": "c", "call": "1", "source": "scan", "skill": "a", "ok": False}
        other = {"via": "tool", "conv": "c", "call": "2", "source": "hook", "skill": "a", "ok": True}
        for rows in ([hook_ok, scan_bad, other], [scan_bad, hook_ok, other], [hook_none, scan_bad, other],
                     [scan_bad, other, hook_none]):
            copies = [dict(r) for r in rows]
            out = m.dedupe(copies)
            self.assertEqual(copies, rows)
            by = {r["call"]: r for r in out}
            self.assertEqual(len(out), 2)
            self.assertEqual((by["1"]["source"], by["1"]["ok"]), ("hook", False))
            self.assertIs(by["2"]["ok"], True)

    def test_make_row_rejects_values_that_are_not_names(self):
        m = load_mod()
        ts = "2026-12-01T00:00:00Z"
        for good in ("alpha-skill", "plug:beta-skill", "a.b_c-1"):
            self.assertEqual(m.make_row(ts, good, "tool", "scan")["skill"], good)
        for bad in ("Bad Name!", "Alpha", "これは名前でない文である", "a b", "a\n", "", None, 5, "a:b:c", "a" * 201,
                    "スキルを呼ぶ前に、次のことを確かめる。"):
            self.assertIsNone(m.make_row(ts, bad, "tool", "scan"), repr(bad))

    def test_name_pattern(self):
        m = load_mod()
        for good in ("alpha-skill", "plug:beta-skill", "a", "a.b_c-1", "0x:1y"):
            self.assertTrue(m.NAME_RE.match(good), good)
        for bad in ("Bad Name!", "", "-a", "a:b:c", "a:", ":a", "A", "a/b", "a b", "あ", "a\n"):
            self.assertFalse(m.NAME_RE.match(bad), repr(bad))

    def test_norm_ts(self):
        m = load_mod()
        self.assertEqual(m.norm_ts("2026-12-12T00:00:00.000Z"), "2026-12-12T00:00:00Z")
        self.assertEqual(m.norm_ts("2026-12-12T00:00:00Z"), "2026-12-12T00:00:00Z")
        self.assertEqual(m.norm_ts("2026-12-12T09:00:00+09:00"), "2026-12-12T00:00:00Z")
        for bad in (None, 5, "", "2026-12-12", "きのう", ["2026-12-12T00:00:00Z"]):
            self.assertIsNone(m.norm_ts(bad))

    def test_line_shapes_never_raise(self):
        """DEF-008。行の形ごとの固定の入力。"""
        m = load_mod()
        shapes = [
            None, 1, "text", [], [1, 2], {}, {"type": "assistant"}, {"type": "assistant", "message": "文字列の message"},
            {"type": "assistant", "message": {"content": "文字列の content"}},
            {"type": "assistant", "message": {"content": [1, "x", None, {"type": "tool_use"}]}},
            {"type": "assistant", "message": {"content": [{"type": "tool_use", "name": "Skill", "id": "t", "input": "x"}]}},
            {"type": "assistant", "message": {"content": [{"type": "tool_use", "name": "Skill", "id": "t", "input": {"skill": 5}}]}},
            {"type": "assistant", "message": {"content": [{"type": "tool_use", "name": "Skill", "input": {"skill": "a"}}]}},
            {"type": "assistant", "message": {"content": [{"type": "tool_use", "name": "Read", "id": "t", "input": {"file_path": 5}}]}},
            {"type": "assistant", "message": {"content": [{"type": "text", "text": 'Skill の例は {"name":"Skill"} である。'}]}},
            {"type": "user", "message": {"content": MENTION_USER}},
            {"type": "user", "message": {"content": [{"type": "tool_result"}, {"type": "text", "text": 5}]}},
            {"type": "user", "message": None},
            {"type": "summary", "summary": "<command-name>/alpha-skill</command-name>"},
        ]
        for s in shapes:
            calls, failed = m.calls_in_line(s)
            self.assertEqual((calls, failed), ([], set()), repr(s))

    def test_calls_in_line_finds_each_kind(self):
        m = load_mod()
        self.assertEqual(m.calls_in_line(t_tool("t", "/c", "v", "alpha-skill", "toolu_1"))[0], [("tool", "alpha-skill", "toolu_1")])
        self.assertEqual(m.calls_in_line(t_repl("t", "/c", "v", "alpha-skill", "repl_1"))[0], [("tool", "alpha-skill", "repl_1")])
        self.assertEqual(m.calls_in_line(t_slash("t", "/c", "v", "plug:beta-skill", "p-1"))[0], [("slash", "plug:beta-skill", "p-1")])
        self.assertEqual(m.calls_in_line(t_read("t", "/c", "v", "/srv/synth/.claude/skills/gamma-skill/SKILL.md", "toolu_2"))[0],
                         [("read", "gamma-skill", "toolu_2")])
        self.assertEqual(m.calls_in_line(t_read("t", "/c", "v", "skills/gamma-skill/SKILL.md", "toolu_2"))[0],
                         [("read", "gamma-skill", "toolu_2")])
        for p in ("/srv/synth/proj-a/docs/SKILL.md", "/srv/synth/skills/a/b/SKILL.md", "/srv/synth/skills/a/SKILL.md.bak",
                  "/srv/synth/myskills/a/SKILL.md"):
            self.assertEqual(m.calls_in_line(t_read("t", "/c", "v", p, "toolu_2"))[0], [], p)
        self.assertEqual(m.calls_in_line(t_failed("t", "/c", "v", "toolu_9")), ([], {"toolu_9"}))
        two = t_tool("t", "/c", "v", "alpha-skill", "toolu_1")
        two["message"]["content"].append({"type": "tool_use", "id": "toolu_2", "name": "Skill", "input": {"skill": "gamma-skill"}})
        self.assertEqual(len(m.calls_in_line(two)[0]), 2)

    def test_sources_contain_no_real_paths(self):
        """DEF-012。道具と試験に、実際のホームのパスを書かない。"""
        needle = "/" + "home" + "/"
        for p in (TOOL, Path(__file__)):
            self.assertNotIn(needle, p.read_text(encoding="utf-8"), str(p))


# ======================================================================
# 設定・CI・文書
# ======================================================================
def our_hooks(event):
    cfg = json.loads(SETTINGS.read_text(encoding="utf-8"))
    out = []
    for entry in cfg["hooks"].get(event, []):
        for h in entry.get("hooks", []):
            if "skill-usage.py" in h.get("command", ""):
                out.append((entry, h))
    return out


class SettingsTest(Base):
    def test_matcher_and_timeout(self):
        """REQ-002-011"""
        post = our_hooks("PostToolUse")
        self.assertEqual(len(post), 1)
        self.assertEqual(post[0][0].get("matcher"), "Skill")
        exp = our_hooks("UserPromptExpansion")
        self.assertEqual(len(exp), 1)
        for _, h in post + exp:
            self.assertEqual(h["type"], "command")
            self.assertEqual(h["timeout"], 5)
        self.assertEqual(post[0][1]["command"], exp[0][1]["command"])
        cfg = json.loads(SETTINGS.read_text(encoding="utf-8"))
        for ev in cfg["hooks"]:
            if ev not in ("PostToolUse", "UserPromptExpansion"):
                self.assertEqual(our_hooks(ev), [], ev)

    def test_existing_hooks_are_kept(self):
        cfg = json.loads(SETTINGS.read_text(encoding="utf-8"))["hooks"]
        self.assertEqual(cfg["PreToolUse"], [{"matcher": "Bash", "hooks": [
            {"type": "command", "command": "python3 $HOME/.claude/hooks/ja-review-gate.py", "timeout": 10},
            {"type": "command", "timeout": 10, "command":
             'if [ -f "$HOME/.claude/hooks/secret-guard.py" ]; then python3 "$HOME/.claude/hooks/secret-guard.py"; fi'},
            {"type": "command", "timeout": 30, "command":
             'if [ -f "$HOME/.claude/hooks/skill-rules-gate.py" ]; then python3 "$HOME/.claude/hooks/skill-rules-gate.py"; fi'}]},
            {"matcher": "Agent|Task", "hooks": [{"type": "command", "timeout": 10, "command":
             'if [ -f "$HOME/.claude/hooks/subagent-model-gate.py" ]; then python3 "$HOME/.claude/hooks/subagent-model-gate.py"; fi'}]}])
        self.assertEqual(cfg["SessionEnd"], [{"matcher": "", "hooks": [
            {"type": "command", "command": "$HOME/.claude/hooks/archive-transcripts.sh", "timeout": 10}]}])
        self.assertEqual(len(cfg["Notification"]), 1)
        self.assertEqual(len(cfg["Stop"]), 1)
        self.assertNotIn("environment", json.loads(SETTINGS.read_text(encoding="utf-8")).get("autoMode", {}))

    def _run_configured(self, shell="sh"):
        command = our_hooks("PostToolUse")[0][1]["command"]
        return subprocess.run([shell, "-c", command], input=json.dumps(self.post()).encode(),
                              capture_output=True, env=self.env(), cwd=self.work, timeout=60)

    def test_configured_command_records_one_line(self):
        """設定に書いたコマンドの文字列そのものを実行する(DEF-014)。"""
        dest = os.path.join(self.home, ".claude", "hooks")
        os.makedirs(dest)
        shutil.copy(str(TOOL), os.path.join(dest, "skill-usage.py"))
        for shell in ("sh", "bash"):
            r = self._run_configured(shell)
            self.assertEqual((r.returncode, r.stdout, r.stderr), (0, b"", b""))
        self.assertEqual(len(self.rows()), 2)

    def test_configured_command_is_silent_without_the_tool(self):
        r = self._run_configured()
        self.assertEqual((r.returncode, r.stdout, r.stderr), (0, b"", b""))
        self.assertEqual(self.rows(), [])

    def test_configured_command_is_silent_with_a_syntax_error(self):
        dest = os.path.join(self.home, ".claude", "hooks")
        os.makedirs(dest)
        Path(dest, "skill-usage.py").write_text("def broken(:\n")
        r = self._run_configured()
        self.assertEqual((r.returncode, r.stdout, r.stderr), (0, b"", b""))
        self.assertEqual(self.rows(), [])

    def test_ci_job(self):
        text = WORKFLOW.read_text(encoding="utf-8")
        m = re.search(r"^  skill-usage:\n((?:    .*\n|\n)+)", text, re.M)
        self.assertIsNotNone(m, "ジョブ skill-usage がない")
        job = m.group(1)
        self.assertIn("runs-on: ubuntu-latest", job)
        self.assertNotIn("self-hosted", job)
        self.assertIn("python3 --version", job)
        self.assertIn("command -v zstd", job)
        self.assertIn("python3 config/claude/.claude/hooks/tests/test_skill_usage.py", job)
        for name in ("build", "gitleaks", "secret-guard", "issue-session", "github-tickets", "ja-review-gate"):
            self.assertRegex(text, r"(?m)^  %s:$" % re.escape(name))

    def test_safe_close_delegates_to_research_history(self):
        """REQ-002-069 のうち dotfiles の分。safe-close は、値を入れる手順を自分の文書に書かない。"""
        text = SAFE_CLOSE.read_text(encoding="utf-8")
        self.assertNotIn("skill-usage", text)
        s5 = text.split("### S5.", 1)[1].split("\n## ", 1)[0]
        self.assertIn("research-history スキルの「セッションの終わりに記録する」", s5)

    def test_docstring_has_removal_and_deploy_steps(self):
        doc = load_mod().__doc__
        for word in ("フックを外す", "PostToolUse", "UserPromptExpansion", "導入の確認", "SKILL_USAGE_DIR",
                     "hook", "scan", "report", "session", "fill"):
            self.assertIn(word, doc)


# ======================================================================
# さかのぼり
# ======================================================================
class ScanTest(Base):
    def setUp(self):
        super().setUp()
        self.make_proj()
        self.install_skills()
        self.projects = os.path.join(self.work, "projects")
        self.archive = os.path.join(self.work, "archive")
        self.gone = os.path.join(self.work, "gone")
        os.makedirs(self.projects)

    def scan(self, *args, env=None):
        if not args:
            args = ("--projects", self.projects)
        return self.tool("scan", *args, env=env)

    def conv_file(self, conv, proj="-synth-proj-a"):
        return os.path.join(self.projects, proj, conv + ".jsonl")

    def run_in_process(self, argv, **patches):
        """道具を、試験のプロセスの中で実行する(関数を差し替えるため)。(終了コード, 標準出力) を返す。"""
        m = load_mod()
        out = io.StringIO()
        old_handler = signal.getsignal(signal.SIGTERM)
        try:
            with contextlib.ExitStack() as stack:
                for name, value in dict(patches, lower_priority=lambda: None).items():
                    stack.enter_context(mock.patch.object(m, name, value))
                stack.enter_context(mock.patch.dict(os.environ, self.env(), clear=True))
                stack.enter_context(contextlib.redirect_stdout(out))
                stack.enter_context(contextlib.redirect_stderr(io.StringIO()))
                code = m.main(argv)
        finally:
            signal.signal(signal.SIGTERM, old_handler)
        return code, out.getvalue().encode()

    def build_main_fixture(self):
        write_jsonl(self.conv_file(CONV1), [
            t_tool("2026-11-30T23:59:59.900Z", self.proj_a, CONV1, "alpha-skill", "toolu_01SYNTHscan00000000000011"),
            t_user("2026-11-30T23:59:59Z", self.proj_a, CONV1, MENTION_USER),
            _line("2026-11-30T23:59:59Z", self.proj_a, CONV1, "assistant", {"role": "assistant", "content": [
                {"type": "text", "text": 'Skill の道具で ghost-skill を呼ぶ例は {"name":"Skill"} である。'}]}),
            t_repl("2026-12-01T00:00:00Z", self.proj_a, CONV1, "alpha-skill", "repl_00000000-0000-4000-8000-0000000000b1"),
            t_tool("2026-12-31T15:30:00Z", self.proj_wt, CONV1, "plug:beta-skill", "toolu_01SYNTHscan00000000000012"),
        ])
        write_jsonl(os.path.join(self.projects, "-synth-proj-a", CONV1, "subagents", "agent-synth-0001.jsonl"), [
            t_sub("2026-12-10T03:00:00Z", self.proj_a, CONV1, "alpha-skill", "toolu_01SYNTHscan00000000000013"),
        ])
        make_archive(os.path.join(self.archive, "-synth-proj-b", "2026-10", CONV2 + ".tar.zst"), {
            CONV2 + ".jsonl": [t_tool("2026-10-05T01:00:00Z", self.gone, CONV2, "gamma-skill", "toolu_01SYNTHscan00000000000014")],
            CONV2 + "/subagents/agent-synth-0001.jsonl": [
                t_sub("2026-10-05T02:00:00Z", self.gone, CONV2, "plug:beta-skill", "toolu_01SYNTHscan00000000000015")],
        })
        # 読む場所を渡したときに読まれてはならない、HOME の下のトランスクリプト
        write_jsonl(os.path.join(self.home, ".claude", "projects", "-synth-decoy", CONV3 + ".jsonl"), [
            t_tool("2026-12-01T00:00:00Z", self.proj_a, CONV3, "decoy-skill", "toolu_01SYNTHdecoy0000000000001")])

    def test_scan_projects_and_archive(self):
        """REQ-002-006・008・010・012・017・054"""
        self.build_main_fixture()
        listing = sorted(str(p) for p in Path(self.archive).rglob("*"))
        r = self.scan("--projects", self.projects, "--archive", self.archive)
        self.assertEqual(r.returncode, 0, r.stderr.decode())
        rows = self.rows()
        self.assertEqual(len(rows), 6)
        for row in rows:
            self.assertEqual((row["via"], row["source"], row["v"]), ("tool", "scan", 1))
            self.assertLessEqual(set(row), FIELDS)
        got = sorted((r_["ts"], r_["skill"], r_["call"], r_["cwd"], r_["conv"], r_.get("repo")) for r_ in rows)
        self.assertEqual(got, sorted([
            ("2026-11-30T23:59:59Z", "alpha-skill", "toolu_01SYNTHscan00000000000011", self.proj_a, CONV1, "proj-a"),
            ("2026-12-01T00:00:00Z", "alpha-skill", "repl_00000000-0000-4000-8000-0000000000b1", self.proj_a, CONV1, "proj-a"),
            ("2026-12-31T15:30:00Z", "plug:beta-skill", "toolu_01SYNTHscan00000000000012", self.proj_wt, CONV1, "proj-a"),
            ("2026-12-10T03:00:00Z", "alpha-skill", "toolu_01SYNTHscan00000000000013", self.proj_a, CONV1, "proj-a"),
            ("2026-10-05T01:00:00Z", "gamma-skill", "toolu_01SYNTHscan00000000000014", self.gone, CONV2, None),
            ("2026-10-05T02:00:00Z", "plug:beta-skill", "toolu_01SYNTHscan00000000000015", self.gone, CONV2, None),
        ]))
        for row in rows:
            if row["cwd"] == self.gone:
                self.assertNotIn("repo", row)
        self.assertEqual(self.event_files(), ["events-2026-10.jsonl", "events-2026-11.jsonl", "events-2026-12.jsonl"])
        counts = {n: len(Path(self.usage, n).read_bytes().splitlines()) for n in self.event_files()}
        self.assertEqual(counts, {"events-2026-10.jsonl": 2, "events-2026-11.jsonl": 1, "events-2026-12.jsonl": 3})
        sub = [r_ for r_ in rows if r_["call"].endswith("13") or r_["call"].endswith("15")]
        self.assertEqual([r_.get("agent_id") for r_ in sub], ["agent-synth-0001"] * 2)
        raw = self.raw_record()
        self.assertNotIn(b"ghost-skill", raw)
        self.assertNotIn(b"decoy-skill", raw)
        self.assertNotIn(b"MARKER-", raw)
        out = r.stdout.decode()
        for label in ("読んだファイルの数", "読めなかったファイルの数", "解釈できなかった行の数", "見つけた呼び出しの数",
                      "追記した行の数", "既に記録にあった呼び出しの数",
                      "フックの行が記録にあるのにトランスクリプトで見つからなかった呼び出しの数"):
            self.assertEqual(len(re.findall(r"(?m)^%s: \d+$" % re.escape(label), out)), 1, label)
        st = scan_stats(r.stdout)
        self.assertEqual((st["見つけた呼び出しの数"], st["追記した行の数"], st["読めなかったファイルの数"],
                          st["解釈できなかった行の数"], st["読んだファイルの数"]), (6, 6, 0, 0, 3))
        self.assertEqual(sorted(str(p) for p in Path(self.archive).rglob("*")), listing)

    def test_scan_reads_default_locations_under_home(self):
        self.build_main_fixture()
        r = self.tool("scan")
        self.assertEqual(r.returncode, 0, r.stderr.decode())
        self.assertEqual([x["skill"] for x in self.rows()], ["decoy-skill"])

    def test_scan_only_reads_the_given_location(self):
        self.build_main_fixture()
        r = self.scan("--archive", self.archive)
        self.assertEqual(r.returncode, 0, r.stderr.decode())
        self.assertEqual(sorted(x["conv"] for x in self.rows()), [CONV2, CONV2])

    def test_scan_slash_and_read_only_for_skills_without_bodies(self):
        """REQ-002-007・013・014・030"""
        P = "bbbbbbbb-0000-4000-8000-0000000000%d"
        lines = [
            t_slash("2026-12-02T00:00:00Z", self.proj_a, CONV1, "alpha-skill", P % 11),
            t_slash("2026-12-02T00:00:01Z", self.proj_a, CONV1, "model", P % 12),
            t_slash("2026-12-02T00:00:02Z", self.proj_a, CONV1, "local-command", P % 13),
            t_read("2026-12-02T00:00:03Z", self.proj_a, CONV1, self.home + "/.claude/skills/gamma-skill/SKILL.md",
                   "toolu_01SYNTHscan00000000000021"),
            t_read("2026-12-02T00:00:04Z", self.proj_a, CONV1, self.proj_a + "/docs/SKILL.md", "toolu_01SYNTHscan00000000000022"),
            t_tool("2026-12-02T00:00:05Z", self.proj_a, CONV1, "alpha-skill", "toolu_01SYNTHscan00000000000023"),
            t_user("2026-12-02T00:00:06Z", self.proj_a, CONV1, "MARKER-TRANSCRIPT-PROMPT-c09e 指示文の目印"),
        ]
        write_jsonl(self.conv_file(CONV1), lines)
        src = Path(self.conv_file(CONV1)).read_text(encoding="utf-8")
        for marker in ("MARKER-TRANSCRIPT-ARGS-3d1b", "MARKER-TRANSCRIPT-PROMPT-c09e", "MARKER-TRANSCRIPT-SLASH-ARGS-8a44", "SKILL.md"):
            self.assertIn(marker, src)
        r = self.scan()
        self.assertEqual(r.returncode, 0, r.stderr.decode())
        rows = self.rows()
        self.assertEqual(sorted((x["skill"], x["via"], x["source"], x["call"]) for x in rows), sorted([
            ("alpha-skill", "slash", "scan", P % 11),
            ("gamma-skill", "read", "scan", "toolu_01SYNTHscan00000000000021"),
            ("alpha-skill", "tool", "scan", "toolu_01SYNTHscan00000000000023"),
        ]))
        for n in os.listdir(self.usage):
            if n.startswith("events-"):
                data = Path(self.usage, n).read_bytes()
                self.assertNotIn(b"MARKER-", data)
                self.assertNotIn(b"SKILL.md", data)

    def test_scan_slash_without_prompt_id_uses_line_uuid(self):
        ln = t_slash("2026-12-02T00:00:00Z", self.proj_a, CONV1, "alpha-skill", None)
        ln["uuid"] = "cccccccc-0000-4000-8000-0000000000aa"
        write_jsonl(self.conv_file(CONV1), [ln])
        self.scan()
        self.assertEqual([(x["via"], x["call"]) for x in self.rows()], [("slash", "cccccccc-0000-4000-8000-0000000000aa")])

    def test_scan_skips_existing_and_adds_different_calls(self):
        """REQ-002-015・016"""
        existing = [
            {"ts": "2026-12-03T00:00:00Z", "skill": "alpha-skill", "via": "tool", "source": "hook", "conv": CONV1,
             "call": "toolu_01SYNTHscan00000000000031"},
            {"ts": "2026-12-03T00:00:01Z", "skill": "alpha-skill", "via": "tool", "source": "scan", "conv": CONV1,
             "call": "toolu_01SYNTHscan00000000000032"},
            {"ts": "2026-12-03T00:00:02Z", "skill": "alpha-skill", "via": "slash", "source": "hook", "conv": CONV1,
             "call": "bbbbbbbb-0000-4000-8000-000000000031"},
        ]
        self.write_rows(existing)
        before = self.raw_record()
        write_jsonl(self.conv_file(CONV1), [
            t_tool("2026-12-03T00:00:00Z", self.proj_a, CONV1, "alpha-skill", "toolu_01SYNTHscan00000000000031"),
            t_tool("2026-12-03T00:00:01Z", self.proj_a, CONV1, "alpha-skill", "toolu_01SYNTHscan00000000000032"),
            t_slash("2026-12-03T00:00:02Z", self.proj_a, CONV1, "alpha-skill", "bbbbbbbb-0000-4000-8000-000000000031"),
            t_read("2026-12-03T00:00:03Z", self.proj_a, CONV1, "/srv/synth/skills/gamma-skill/SKILL.md", "toolu_01SYNTHscan00000000000033"),
            t_slash("2026-12-03T00:00:04Z", self.proj_a, CONV1, "gamma-skill", "bbbbbbbb-0000-4000-8000-000000000031"),
        ])
        write_jsonl(self.conv_file(CONV3), [
            t_tool("2026-12-03T00:00:05Z", self.proj_a, CONV3, "alpha-skill", "toolu_01SYNTHscan00000000000031"),
        ])
        r = self.scan()
        self.assertEqual(r.returncode, 0, r.stderr.decode())
        self.assertTrue(self.raw_record().startswith(before))
        rows = self.rows()
        self.assertEqual(len(rows), 6)
        self.assertEqual(sorted((x["conv"], x["via"], x["call"], x["skill"]) for x in rows[3:]), sorted([
            (CONV3, "tool", "toolu_01SYNTHscan00000000000031", "alpha-skill"),
            (CONV1, "read", "toolu_01SYNTHscan00000000000033", "gamma-skill"),
            (CONV1, "slash", "bbbbbbbb-0000-4000-8000-000000000031", "gamma-skill"),
        ]))
        st = scan_stats(r.stdout)
        self.assertEqual((st["見つけた呼び出しの数"], st["追記した行の数"], st["既に記録にあった呼び出しの数"]), (6, 3, 3))
        self.assertEqual(st["フックの行が記録にあるのにトランスクリプトで見つからなかった呼び出しの数"], 0)

    def test_scan_counts_hook_rows_missing_from_transcripts(self):
        self.write_rows([
            {"ts": "2026-12-03T00:00:00Z", "skill": "alpha-skill", "via": "tool", "source": "hook", "conv": CONV1, "call": "toolu_lost"},
            {"ts": "2026-12-03T00:00:00Z", "skill": "alpha-skill", "via": "tool", "source": "hook", "conv": CONV1, "call": "toolu_here"},
        ])
        write_jsonl(self.conv_file(CONV1), [t_tool("2026-12-03T00:00:00Z", self.proj_a, CONV1, "alpha-skill", "toolu_here")])
        st = scan_stats(self.scan().stdout)
        self.assertEqual(st["フックの行が記録にあるのにトランスクリプトで見つからなかった呼び出しの数"], 1)
        self.assertEqual(st["追記した行の数"], 0)

    def test_scan_fills_what_the_hook_could_not_write(self):
        """REQ-002-016・017。受け口が書けなかった呼び出しを、さかのぼりが足す。"""
        blocker = os.path.join(self.work, "plain-file")
        Path(blocker).write_text("x")
        self.assert_silent_ok(self.hook(self.post(), env=self.env(SKILL_USAGE_DIR=os.path.join(blocker, "u"))))
        self.assert_silent_ok(self.hook(self.post(skill="plug:beta-skill", call="toolu_01SYNTHplugin0000000000002")))
        self.assertEqual(len(self.rows()), 1)
        now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        write_jsonl(self.conv_file(CONV1), [
            t_tool(now, self.proj_a, CONV1, "alpha-skill", "toolu_01SYNTHdirect0000000000001"),
            t_tool(now, self.proj_a, CONV1, "plug:beta-skill", "toolu_01SYNTHplugin0000000000002"),
        ])
        r = self.scan()
        rows = self.rows()
        self.assertEqual(sorted((x["call"], x["source"]) for x in rows), [
            ("toolu_01SYNTHdirect0000000000001", "scan"), ("toolu_01SYNTHplugin0000000000002", "hook")])
        st = scan_stats(r.stdout)
        self.assertEqual((st["追記した行の数"], st["既に記録にあった呼び出しの数"]), (1, 1))

    def test_scan_marks_failed_calls(self):
        write_jsonl(self.conv_file(CONV1), [
            t_tool("2026-12-03T00:00:00Z", self.proj_a, CONV1, "no-such-skill", "toolu_bad"),
            t_failed("2026-12-03T00:00:01Z", self.proj_a, CONV1, "toolu_bad"),
            t_tool("2026-12-03T00:00:02Z", self.proj_a, CONV1, "alpha-skill", "toolu_good"),
        ])
        self.scan()
        rows = {x["call"]: x for x in self.rows()}
        self.assertIs(rows["toolu_bad"]["ok"], False)
        self.assertNotIn("ok", rows["toolu_good"])

    def test_scan_survives_unreadable_files_and_partial_lines(self):
        """REQ-002-036・037"""
        if IS_ROOT:
            self.skipTest("root では権限の試験ができない")
        ok_file = self.conv_file(CONV1)
        write_jsonl(ok_file, [t_tool("2026-12-03T00:00:00Z", self.proj_a, CONV1, "alpha-skill", "toolu_a1")])
        locked = self.conv_file("aaaaaaaa-0000-4000-8000-00000000000a")
        write_jsonl(locked, [t_tool("2026-12-03T00:00:00Z", self.proj_a, "aaaaaaaa-0000-4000-8000-00000000000a", "alpha-skill", "toolu_a2")])
        os.chmod(locked, 0)
        partial = self.conv_file("aaaaaaaa-0000-4000-8000-00000000000b")
        write_jsonl(partial, [
            "{これは JSON でない",  # 呼び出しを含みうる文字列がないため、読み飛ばされ、解釈できなかった行に数えない
            '{"name":"Skill",これは JSON でない',
            t_tool("2026-12-03T00:00:00Z", self.proj_a, "aaaaaaaa-0000-4000-8000-00000000000b", "alpha-skill", "toolu_a3"),
            "",
        ], raw_tail=TRUNCATED)
        write_jsonl(self.conv_file("aaaaaaaa-0000-4000-8000-00000000000c"), [])
        self.assertEqual(os.path.getsize(self.conv_file("aaaaaaaa-0000-4000-8000-00000000000c")), 0)
        bad_archive = os.path.join(self.archive, "-synth", "2026-10", "aaaaaaaa-0000-4000-8000-00000000000d.tar.zst")
        os.makedirs(os.path.dirname(bad_archive))
        Path(bad_archive).write_bytes("これは zstd でない".encode() * 10)
        make_archive(os.path.join(self.archive, "-synth", "2026-10", CONV2 + ".tar.zst"), {
            CONV2 + ".jsonl": [t_tool("2026-10-05T01:00:00Z", self.gone, CONV2, "gamma-skill", "toolu_a4")]})
        r = self.scan("--projects", self.projects, "--archive", self.archive)
        self.assertEqual(r.returncode, 1)
        err = r.stderr.decode()
        self.assertIn(locked, err)
        self.assertIn(bad_archive, err)
        self.assertEqual(sorted(x["call"] for x in self.rows()), ["toolu_a1", "toolu_a3", "toolu_a4"])
        st = scan_stats(r.stdout)
        self.assertEqual((st["読めなかったファイルの数"], st["解釈できなかった行の数"], st["追記した行の数"]), (2, 2, 3))

    def test_scan_truncated_archive_is_unreadable_and_adds_nothing_from_it(self):
        good = os.path.join(self.archive, "-synth", "2026-10", CONV2 + ".tar.zst")
        make_archive(good, {CONV2 + ".jsonl": [
            t_tool("2026-10-05T01:00:%02dZ" % (i % 60), self.gone, CONV2, "gamma-skill", "toolu_t%04d" % i, args="x" * 997 + str(i))
            for i in range(400)]})
        data = Path(good).read_bytes()
        Path(good).write_bytes(data[:len(data) // 2])
        r = self.scan("--archive", self.archive)
        self.assertEqual(r.returncode, 1)
        self.assertIn(good, r.stderr.decode())
        self.assertEqual(self.rows(), [])

    def _twenty_files(self):
        for i in range(20):
            conv = "aaaaaaaa-0000-4000-8000-0000000001%02d" % i
            write_jsonl(self.conv_file(conv), [
                t_tool("2026-12-03T00:00:00Z", self.proj_a, conv, "alpha-skill", "toolu_x%02da" % i),
                t_tool("2026-12-03T00:00:01Z", self.proj_a, conv, "gamma-skill", "toolu_x%02db" % i),
            ])

    def test_interrupted_scan_can_be_rerun_without_doubles(self):
        """REQ-002-016・017・036・038(DEF-007)"""
        self._twenty_files()
        ref = os.path.join(self.work, "usage-ref")
        r = self.scan(env=self.env(SKILL_USAGE_DIR=ref))
        self.assertEqual(r.returncode, 0, r.stderr.decode())
        want = sorted(keyset(self.rows(ref)))
        self.assertEqual(len(want), 40)

        m = load_mod()
        real = m.append_rows
        seen = {"n": 0}

        def flaky(rows):
            seen["n"] += 1
            if seen["n"] > 5:
                raise KeyboardInterrupt
            return real(rows)

        old_handler = signal.getsignal(signal.SIGTERM)
        try:
            with mock.patch.object(m, "append_rows", flaky), mock.patch.object(m, "lower_priority", lambda: None), \
                    mock.patch.dict(os.environ, self.env(), clear=True), \
                    contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises((KeyboardInterrupt, SystemExit)):
                    m.main(["scan", "--projects", self.projects])
        finally:
            signal.signal(signal.SIGTERM, old_handler)
        partial = self.rows()
        self.assertGreaterEqual(len(partial), 1)
        self.assertLess(len(partial), 40)

        r2 = self.scan()
        self.assertEqual(r2.returncode, 0, r2.stderr.decode())
        got = sorted(keyset(self.rows()))
        self.assertEqual(got, want)
        self.assertEqual(len(got), len(set(got)))
        self.assertEqual(scan_stats(r2.stdout)["追記した行の数"], 40 - len(partial))

        before = self.raw_record()
        r3 = self.scan()
        self.assertEqual(scan_stats(r3.stdout)["追記した行の数"], 0)
        self.assertEqual(self.raw_record(), before)

        # 状態のファイルを失っても、同じキーの行は 2 行にならない
        os.remove(os.path.join(self.usage, "scan-state.json"))
        r4 = self.scan()
        st = scan_stats(r4.stdout)
        self.assertEqual((st["追記した行の数"], st["既に記録にあった呼び出しの数"], st["読んだファイルの数"]), (0, 40, 20))
        events = lambda: b"".join(Path(self.usage, n).read_bytes() for n in self.event_files())
        before_events = events()

        if IS_ROOT:
            return
        late = self.conv_file("aaaaaaaa-0000-4000-8000-000000000199")
        write_jsonl(late, [t_tool("2026-12-04T00:00:00Z", self.proj_a, "aaaaaaaa-0000-4000-8000-000000000199", "alpha-skill", "toolu_late")])
        os.chmod(late, 0)
        r5 = self.scan()
        self.assertEqual(r5.returncode, 1)
        self.assertIn(late, r5.stderr.decode())
        self.assertEqual(events(), before_events)
        os.chmod(late, 0o600)
        r6 = self.scan()
        self.assertEqual(r6.returncode, 0, r6.stderr.decode())
        self.assertEqual(scan_stats(r6.stdout)["追記した行の数"], 1)
        self.assertEqual(sorted(keyset(self.rows())), sorted(want + [("aaaaaaaa-0000-4000-8000-000000000199", "tool", "toolu_late")]))

    def test_second_scan_reads_only_changed_files(self):
        """harness.md の非機能要求(2 回目からは差分だけを読む)。"""
        self._twenty_files()
        st1 = scan_stats(self.scan().stdout)
        self.assertEqual(st1["読んだファイルの数"], 20)
        self.assertTrue(os.path.isfile(os.path.join(self.usage, "scan-state.json")))
        r2 = self.scan()
        st2 = scan_stats(r2.stdout)
        self.assertEqual((st2["読んだファイルの数"], st2["追記した行の数"]), (0, 0))
        self.assertEqual(st2["変わっていないため読まなかったファイルの数"], 20)
        conv = "aaaaaaaa-0000-4000-8000-000000000100"
        with open(self.conv_file(conv), "a", encoding="utf-8") as f:
            f.write(json.dumps(t_tool("2026-12-05T00:00:00Z", self.proj_a, conv, "alpha-skill", "toolu_new")) + "\n")
        st3 = scan_stats(self.scan().stdout)
        self.assertEqual((st3["読んだファイルの数"], st3["見つけた呼び出しの数"], st3["追記した行の数"], st3["既に記録にあった呼び出しの数"]), (1, 3, 1, 2))
        st4 = scan_stats(self.scan("--projects", self.projects, "--full").stdout)
        self.assertEqual((st4["読んだファイルの数"], st4["追記した行の数"], st4["既に記録にあった呼び出しの数"]), (20, 0, 41))
        self.assertNotIn("変わっていないため読まなかったファイルの数", st4)

    def test_incremental_scan_limits_the_missing_hook_count_to_conversations_read(self):
        self._twenty_files()
        self.scan()
        self.write_rows([{"ts": "2026-12-03T00:00:00Z", "skill": "alpha-skill", "via": "tool", "source": "hook",
                          "conv": "aaaaaaaa-0000-4000-8000-000000000105", "call": "toolu_lost"}])
        label = "フックの行が記録にあるのにトランスクリプトで見つからなかった呼び出しの数"
        r = self.scan()
        self.assertEqual(scan_stats(r.stdout)[label], 0)
        self.assertIn("読んだ会話の分だけ", r.stdout.decode())
        self.assertEqual(scan_stats(self.scan("--projects", self.projects, "--full").stdout)[label], 1)

    def test_missing_explicit_location_is_an_error(self):
        r = self.scan("--projects", os.path.join(self.work, "no-such-dir"))
        self.assertEqual(r.returncode, 1)
        self.assertIn(os.path.join(self.work, "no-such-dir"), r.stderr.decode())

    def test_scan_does_not_count_a_quoted_command_tag(self):
        """完全なタグを本文の途中に引用しただけの行は数えない。content が配列の行のスラッシュの入力は数える。"""
        P = "bbbbbbbb-0000-4000-8000-0000000000%d"
        quoted = "説明の文である。<command-name>/alpha-skill</command-name> と書くと、スラッシュの入力の行になる。"
        typed = "<command-name>/gamma-skill</command-name>\n<command-message>gamma-skill</command-message>"
        write_jsonl(self.conv_file(CONV1), [
            t_user("2026-12-02T00:00:00Z", self.proj_a, CONV1, quoted, prompt_id=P % 41),
            _line("2026-12-02T00:00:01Z", self.proj_a, CONV1, "user",
                  {"role": "user", "content": [{"type": "text", "text": quoted}]}, promptId=P % 42),
            _line("2026-12-02T00:00:02Z", self.proj_a, CONV1, "user",
                  {"role": "user", "content": [{"type": "text", "text": typed}]}, promptId=P % 43),
            _line("2026-12-02T00:00:03Z", self.proj_a, CONV1, "assistant",
                  {"role": "assistant", "content": [{"type": "text", "text": typed}]}),
        ])
        r = self.scan()
        self.assertEqual(r.returncode, 0, r.stderr.decode())
        self.assertEqual([(x["skill"], x["via"], x["call"]) for x in self.rows()], [("gamma-skill", "slash", P % 43)])
        self.assertEqual(scan_stats(r.stdout)["見つけた呼び出しの数"], 1)

    def _result(self, ts, call, block=None, **extra):
        b = {"type": "tool_result", "tool_use_id": call, "content": "合成した結果"}
        b.update(block or {})
        return _line(ts, self.proj_a, CONV1, "user", {"role": "user", "content": [b]}, **extra)

    def test_scan_marks_failed_calls_by_either_sign(self):
        """失敗の印は 2 つある(is_error と toolUseResult.success: false)。片方だけでも、失敗とする。"""
        write_jsonl(self.conv_file(CONV1), [
            t_tool("2026-12-03T00:00:00Z", self.proj_a, CONV1, "alpha-skill", "toolu_err"),
            self._result("2026-12-03T00:00:01Z", "toolu_err", block={"is_error": True}),
            t_tool("2026-12-03T00:00:02Z", self.proj_a, CONV1, "alpha-skill", "toolu_unsuccessful"),
            self._result("2026-12-03T00:00:03Z", "toolu_unsuccessful", toolUseResult={"success": False}),
            t_tool("2026-12-03T00:00:04Z", self.proj_a, CONV1, "alpha-skill", "toolu_fine"),
            self._result("2026-12-03T00:00:05Z", "toolu_fine", block={"is_error": False}, toolUseResult={"success": True}),
        ])
        self.scan()
        rows = {x["call"]: x for x in self.rows()}
        self.assertIs(rows["toolu_err"]["ok"], False)
        self.assertIs(rows["toolu_unsuccessful"]["ok"], False)
        self.assertNotIn("ok", rows["toolu_fine"])

    def test_scan_fills_missing_timestamp_and_conversation_from_the_file(self):
        """timestamp のない行の ts は、ファイルの更新の時刻で補う。sessionId のない行の会話の id は、ファイルの置き場で補う。"""
        no_ts = t_tool("2026-12-03T00:00:00Z", self.proj_a, CONV2, "alpha-skill", "toolu_no_ts")
        del no_ts["timestamp"]
        bad_ts = t_tool("きのう", self.proj_a, CONV2, "alpha-skill", "toolu_bad_ts")
        no_conv = t_tool("2026-12-03T00:00:02Z", self.proj_a, CONV2, "alpha-skill", "toolu_no_conv")
        del no_conv["sessionId"]
        empty_conv = t_tool("2026-12-03T00:00:03Z", self.proj_a, "", "alpha-skill", "toolu_empty_conv")
        path = self.conv_file(CONV2)
        write_jsonl(path, [t_tool("2026-12-03T00:00:00Z", self.proj_a, CONV2, "gamma-skill", "toolu_first"),
                           no_ts, bad_ts, no_conv, empty_conv])
        os.utime(path, (1790000000, 1790000000))
        mtime = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(1790000000))
        sub_line = t_sub("2026-12-10T03:00:00Z", self.proj_a, CONV3, "alpha-skill", "toolu_sub_no_conv")
        del sub_line["sessionId"]
        write_jsonl(os.path.join(self.projects, "-synth-proj-a", CONV3, "subagents", "agent-synth-0002.jsonl"), [sub_line])
        r = self.scan()
        self.assertEqual(r.returncode, 0, r.stderr.decode())
        self.assertEqual({x["call"]: (x["ts"], x["conv"]) for x in self.rows()}, {
            "toolu_first": ("2026-12-03T00:00:00Z", CONV2),
            "toolu_no_ts": (mtime, CONV2),
            "toolu_bad_ts": (mtime, CONV2),
            "toolu_no_conv": ("2026-12-03T00:00:02Z", CONV2),
            "toolu_empty_conv": ("2026-12-03T00:00:03Z", CONV2),
            "toolu_sub_no_conv": ("2026-12-10T03:00:00Z", CONV3),
        })

    def test_scan_drops_values_that_are_not_names(self):
        """名前の書式(REQ-002-082 の正規表現)に合わない値は、記録に書かず、数だけを出力する。"""
        write_jsonl(self.conv_file(CONV1), [
            t_tool("2026-12-03T00:00:00Z", self.proj_a, CONV1, "Bad Name!", "toolu_n1"),
            t_tool("2026-12-03T00:00:01Z", self.proj_a, CONV1, "スキルを呼ぶ前に、次のことを確かめる。", "toolu_n2"),
            t_read("2026-12-03T00:00:02Z", self.proj_a, CONV1, self.home + "/.claude/skills/My Skill/SKILL.md", "toolu_n3"),
            t_tool("2026-12-03T00:00:03Z", self.proj_a, CONV1, "alpha-skill", "toolu_n4"),
        ])
        r = self.scan()
        self.assertEqual(r.returncode, 0, r.stderr.decode())
        self.assertEqual([x["call"] for x in self.rows()], ["toolu_n4"])
        st = scan_stats(r.stdout)
        self.assertEqual((st["名前の書式に合わないため書かなかった呼び出しの数"], st["見つけた呼び出しの数"], st["追記した行の数"]), (3, 1, 1))
        self.assertNotIn(b"Bad Name", r.stdout + r.stderr)

    def _state_files(self):
        p = os.path.join(self.usage, "scan-state.json")
        return sorted(json.loads(Path(p).read_text(encoding="utf-8"))["files"]) if os.path.exists(p) else []

    def test_scan_marks_files_whose_slash_lines_were_dropped(self):
        """スラッシュの入力を「今の一覧にない」ために書かなかったファイルにも、読んだ印を付ける(組み込みのコマンドは
        ほとんどの会話にあるため)。あとから入れたスキルの過去の呼び出しは、--full で拾う。"""
        label = "スキルの一覧にないため書かなかったスラッシュの入力の数"
        P = "bbbbbbbb-0000-4000-8000-0000000000%d"
        with_slash, without = self.conv_file(CONV1), self.conv_file(CONV2)
        write_jsonl(with_slash, [t_slash("2026-12-02T00:00:00Z", self.proj_a, CONV1, "late-skill", P % 51),
                                 t_tool("2026-12-02T00:00:01Z", self.proj_a, CONV1, "alpha-skill", "toolu_s1")])
        write_jsonl(without, [t_tool("2026-12-02T00:00:02Z", self.proj_a, CONV2, "gamma-skill", "toolu_s2")])
        st1 = scan_stats(self.scan().stdout)
        self.assertEqual((st1["読んだファイルの数"], st1["追記した行の数"], st1[label]), (2, 2, 1))
        self.assertEqual(st1["次の回にも読み直すファイルの数"], 0)
        self.assertEqual(self._state_files(), sorted([with_slash, without]))
        st2 = scan_stats(self.scan().stdout)
        self.assertEqual((st2["読んだファイルの数"], st2["追記した行の数"], st2[label], st2["変わっていないため読まなかったファイルの数"]),
                         (0, 0, 0, 2))
        d = os.path.join(self.home, ".claude", "skills", "late-skill")
        os.makedirs(d)
        Path(d, "SKILL.md").write_text("x\n")
        st3 = scan_stats(self.scan().stdout)
        self.assertEqual((st3["読んだファイルの数"], st3["追記した行の数"]), (0, 0))
        slashes = lambda: [(x["skill"], x["via"], x["call"]) for x in self.rows() if x["via"] == "slash"]
        self.assertEqual(slashes(), [])
        st4 = scan_stats(self.scan("--projects", self.projects, "--full").stdout)
        self.assertEqual((st4["読んだファイルの数"], st4["追記した行の数"], st4[label], st4["既に記録にあった呼び出しの数"]), (2, 1, 0, 2))
        self.assertEqual(slashes(), [("late-skill", "slash", P % 51)])
        self.assertEqual(self._state_files(), sorted([with_slash, without]))

    def test_scan_rereads_files_whose_rows_could_not_be_written(self):
        """行を書けなかったファイルは、読んだ印を付けない。"""
        path = self.conv_file(CONV1)
        write_jsonl(path, [t_tool("2026-12-02T00:00:01Z", self.proj_a, CONV1, "alpha-skill", "toolu_w1")])
        code, out = self.run_in_process(["scan", "--projects", self.projects], encode_row=lambda row: None)
        st = scan_stats(out)
        self.assertEqual((code, st["追記した行の数"], st["書けなかった行の数"]), (0, 0, 1))
        self.assertEqual(self.rows(), [])
        self.assertEqual(self._state_files(), [])
        st2 = scan_stats(self.scan().stdout)
        self.assertEqual((st2["読んだファイルの数"], st2["追記した行の数"], st2["書けなかった行の数"]), (1, 1, 0))
        self.assertEqual(self._state_files(), [path])

    def _mixed_lines(self, dumps):
        """呼び出しのある行・ない行・壊れた行を混ぜた、トランスクリプトの行(バイト列)の列。"""
        P = "bbbbbbbb-0000-4000-8000-0000000000%d"
        a, big = self.proj_a, "x" * 20000
        typed = "<command-name>/gamma-skill</command-name>\n<command-message>gamma-skill</command-message>"
        no_ts = t_tool("2026-12-04T00:00:20Z", a, CONV1, "alpha-skill", "toolu_fnots")
        del no_ts["timestamp"]
        no_conv = t_tool("2026-12-04T00:00:21Z", a, CONV1, "alpha-skill", "toolu_fnoconv")
        del no_conv["sessionId"]
        objs = [
            t_user("2026-12-04T00:00:00Z", a, CONV1, "ふつうの指示文である。"),
            _line("2026-12-04T00:00:01Z", a, CONV1, "assistant", {"role": "assistant", "content": [{"type": "text", "text": big}]}),
            t_tool("2026-12-04T00:00:02Z", a, CONV1, "alpha-skill", "toolu_f1"),
            self._result("2026-12-04T00:00:03Z", "toolu_f1", block={"content": big}),
            self._result("2026-12-04T00:00:03Z", "toolu_other", block={"content": big}, toolUseResult={"stdout": big}),
            t_repl("2026-12-04T00:00:04Z", a, CONV1, "alpha-skill", "repl_f"),
            t_sub("2026-12-04T00:00:05Z", a, CONV1, "alpha-skill", "toolu_fsub"),
            t_slash("2026-12-04T00:00:06Z", a, CONV1, "alpha-skill", P % 61),
            t_slash("2026-12-04T00:00:07Z", a, CONV1, "model", P % 62),
            _line("2026-12-04T00:00:08Z", a, CONV1, "user", {"role": "user", "content": [{"type": "text", "text": typed}]},
                  promptId=P % 63),
            t_read("2026-12-04T00:00:09Z", a, CONV1, self.home + "/.claude/skills/gamma-skill/SKILL.md", "toolu_fr"),
            t_read("2026-12-04T00:00:10Z", a, CONV1, a + "/docs/SKILL.md", "toolu_fr2"),
            t_read("2026-12-04T00:00:10Z", a, CONV1, a + "/README.md", "toolu_fr3"),
            t_tool("2026-12-04T00:00:11Z", a, CONV1, "no-such-skill", "toolu_f2"),
            t_failed("2026-12-04T00:00:12Z", a, CONV1, "toolu_f2"),
            t_tool("2026-12-04T00:00:13Z", a, CONV1, "alpha-skill", "toolu_f3"),
            self._result("2026-12-04T00:00:14Z", "toolu_f3", block={"is_error": True}),
            t_tool("2026-12-04T00:00:15Z", a, CONV1, "alpha-skill", "toolu_f4"),
            self._result("2026-12-04T00:00:16Z", "toolu_f4", toolUseResult={"success": False}),
            t_user("2026-12-04T00:00:17Z", a, CONV1, MENTION_USER),
            no_ts, no_conv,
            {"type": "summary", "summary": "要約である。"},
            {"type": "file-history-snapshot", "snapshot": {"text": big}},
            t_tool("2026-12-04T00:00:22Z", a, CONV1, "Bad Name!", "toolu_fbad"),
        ]
        lines = [dumps(o).encode() + b"\n" for o in objs]
        return lines + [b"\n", "{これは JSON でない\n".encode(), '{"name":"Skill",これは JSON でない\n'.encode(), TRUNCATED.encode()]

    def test_prefilter_does_not_change_what_scan_finds(self):
        """REQ-002-037。呼び出しを含みうる文字列のない行を読み飛ばしても、見つける呼び出しは変わらない。"""
        m = load_mod()
        P = "bbbbbbbb-0000-4000-8000-0000000000%d"
        want = sorted([
            ("tool", "alpha-skill", "toolu_f1", None), ("tool", "alpha-skill", "repl_f", None),
            ("tool", "alpha-skill", "toolu_fsub", None), ("slash", "alpha-skill", P % 61, None),
            ("slash", "gamma-skill", P % 63, None), ("read", "gamma-skill", "toolu_fr", None),
            ("tool", "no-such-skill", "toolu_f2", False), ("tool", "alpha-skill", "toolu_f3", False),
            ("tool", "alpha-skill", "toolu_f4", False), ("tool", "alpha-skill", "toolu_fnots", None),
            ("tool", "alpha-skill", "toolu_fnoconv", None),
        ], key=repr)
        forms = (lambda o: json.dumps(o, ensure_ascii=False, separators=(",", ":")),  # 実物のトランスクリプトの形
                 lambda o: json.dumps(o))                                             # 区切りに空白があり、ASCII だけの形
        for dumps in forms:
            lines = self._mixed_lines(dumps)
            with mock.patch.dict(os.environ, self.env(), clear=True):
                on_rows, on = m.scan_lines(lines, "conv-f", "2026-12-01T00:00:00Z", m.Lookup(), prefilter=True)
                off_rows, off = m.scan_lines(lines, "conv-f", "2026-12-01T00:00:00Z", m.Lookup(), prefilter=False)
            self.assertEqual(on_rows, off_rows)
            self.assertEqual(sorted(((r["via"], r["skill"], r["call"], r.get("ok")) for r in on_rows), key=repr), want)
            by = {r["call"]: r for r in on_rows}
            self.assertEqual((by["toolu_fnots"]["ts"], by["toolu_fnoconv"]["conv"]), ("2026-12-01T00:00:00Z", "conv-f"))
            # 読み飛ばすのは、呼び出しのない 7 行・空の行・印のない壊れた行。読み飛ばした行は、解釈できなかった行に数えない
            self.assertEqual((on["skipped"], off["skipped"]), (9, 0))
            self.assertEqual((on["bad"], off["bad"]), (2, 3))
            self.assertEqual((on["bad_name"], on["not_skill"]), (1, 1))
            self.assertEqual((off["bad_name"], off["not_skill"]), (1, 1))

    def test_scan_lowers_priority_and_runs_zstd_single_threaded(self):
        """harness.md の負荷の制約。偽の zstd と ionice を PATH の先頭に置き、渡された引数と nice の値を記録する。"""
        log = os.path.join(self.tmp, "cmd.log")
        Path(self.bin, "zstd").write_text('#!/bin/sh\necho "zstd nice=$(nice) $*" >> "$CMD_LOG"\nexec "$REAL_ZSTD" "$@"\n')
        Path(self.bin, "ionice").write_text('#!/bin/sh\necho "ionice $*" >> "$CMD_LOG"\n')
        for n in ("zstd", "ionice"):
            os.chmod(os.path.join(self.bin, n), 0o755)
        packed = os.path.join(self.archive, "-synth-proj-b", "2026-10", CONV2 + ".tar.zst")
        make_archive(packed, {CONV2 + ".jsonl": [t_tool("2026-10-05T01:00:00Z", self.gone, CONV2, "gamma-skill", "toolu_z1")]})
        r = self.scan("--archive", self.archive, env=self.env(CMD_LOG=log, REAL_ZSTD=shutil.which("zstd")))
        self.assertEqual(r.returncode, 0, r.stderr.decode())
        self.assertEqual([x["call"] for x in self.rows()], ["toolu_z1"])
        logged = Path(log).read_text().splitlines()
        self.assertEqual(len(logged), 2)
        self.assertRegex(logged[0], r"^ionice -c 3 -p \d+$")
        self.assertTrue(logged[1].startswith("zstd nice=19 "), logged[1])
        self.assertIn("-T1", logged[1].split())
        self.assertEqual(logged[1].split()[-1], packed)

    def test_zstd_runs_single_threaded(self):
        self.assertIn("-T1", load_mod().ZSTD_CMD)


# ======================================================================
# 集計
# ======================================================================
class ReportTest(Base):
    def background(self):
        rows = [
            ("2026-12-01T01:00:00Z", "alpha-skill", "tool", "hook", "c-01", "toolu_1", "/srv/synth/proj-a", "proj-a", None),
            ("2026-12-02T01:00:00Z", "alpha-skill", "tool", "scan", "c-01", "toolu_2", "/srv/synth/proj-a", "proj-a", None),
            ("2026-12-20T15:30:00Z", "alpha-skill", "slash", "hook", "c-02", "p-1", "/srv/synth/proj-b", "proj-b", None),
            ("2026-12-03T01:00:00Z", "plug:beta-skill", "tool", "scan", "c-02", "repl_1", "/srv/synth/gone", None, None),
            ("2026-12-04T01:00:00Z", "gamma-skill", "read", "scan", "c-01", "toolu_3", "/srv/synth/proj-a", "proj-a", None),
            ("2026-12-05T01:00:00Z", "gamma-skill", "read", "scan", "c-02", "toolu_4", "/srv/synth/proj-b", "proj-b", None),
            ("2026-12-06T01:00:00Z", "delta-skill", "tool", "hook", "c-03", "toolu_5", "/srv/synth/trial/run1", None, True),
            ("2026-12-07T01:00:00Z", "alpha-skill", "tool", "hook", "c-03", "toolu_6", self.home + "/tmp/spike-skill-hook/run1", None, True),
            ("2026-12-02T02:00:00Z", "plug:beta-skill", "tool", "scan", "c-01", "toolu_7", "/srv/synth/proj-a", "proj-a", False),
            ("2026-12-09T01:00:00Z", "zeta-skill", "tool", "hook", "c-01", "toolu_8", "/srv/synth/proj-a", "proj-a", True),
        ]
        out = []
        for ts, skill, via, source, conv, call, cwd, repo, ok in rows:
            r = {"ts": ts, "skill": skill, "via": via, "source": source, "conv": conv, "call": call, "cwd": cwd}
            if repo:
                r["repo"] = repo
            if ok is not None:
                r["ok"] = ok
            out.append(r)
        self.write_rows(out)
        self.names = os.path.join(self.work, "names.txt")
        Path(self.names).write_text("alpha-skill\nplug:beta-skill\ngamma-skill\n\ndelta-skill\nepsilon-skill\n")

    def setUp(self):
        super().setUp()
        self.background()
        self.args = ("--names", self.names, "--trial-prefix", "/srv/synth/trial")

    def report_json(self, *args, env=None):
        r = self.tool("report", "--json", *args, env=env)
        self.assertEqual(r.returncode, 0, r.stderr.decode())
        data = json.loads(r.stdout.decode())
        return data, {s["skill"]: s for s in data["skills"]}, r

    def test_table_with_names(self):
        """REQ-002-018・019・020・021・022・051"""
        r = self.tool("report", *self.args)
        self.assertEqual(r.returncode, 0, r.stderr.decode())
        self.assertEqual(r.stderr, b"")
        lines = r.stdout.decode().splitlines()
        self.assertEqual(lines[0].split("\t"), ["スキル", "回数", "うち hook", "うち scan", "最後に使われた日",
                                                "使われた場所と回数", "文書を読んだ回数", "試験での回数"])
        self.assertEqual(lines[1:7], [
            "alpha-skill\t3\t2\t1\t2026-12-21\tproj-a 2、proj-b 1\t0\t1",
            "plug:beta-skill\t1\t0\t1\t2026-12-03\t/srv/synth/gone 1\t0\t0",
            "zeta-skill\t1\t1\t0\t2026-12-09\tproj-a 1\t0\t0",
            "delta-skill\t0\t0\t0\t-\t-\t0\t1",
            "epsilon-skill\t0\t0\t0\t-\t-\t0\t0",
            "gamma-skill\t0\t0\t0\t-\t-\t2\t0",
        ])
        rest = "\n".join(lines[7:])
        self.assertIn("合計: 回数 5(うち hook 3、うち scan 2)、失敗した呼び出し 1", rest)
        self.assertIn("実績のないスキル: 3\n  delta-skill\n  epsilon-skill\n  gamma-skill", rest)
        self.assertIn("記録にあるが一覧にない名前: 1\n  zeta-skill", rest)

    def test_json_has_the_same_values(self):
        data, by, _ = self.report_json(*self.args)
        self.assertEqual([s["skill"] for s in data["skills"]],
                         ["alpha-skill", "plug:beta-skill", "zeta-skill", "delta-skill", "epsilon-skill", "gamma-skill"])
        self.assertEqual(by["alpha-skill"], {"skill": "alpha-skill", "count": 3, "hook": 2, "scan": 1, "last_used": "2026-12-21",
                                             "places": [{"place": "proj-a", "count": 2}, {"place": "proj-b", "count": 1}],
                                             "read": 0, "trial": 1})
        self.assertEqual(by["gamma-skill"]["read"], 2)
        self.assertIsNone(by["gamma-skill"]["last_used"])
        self.assertEqual(by["delta-skill"]["trial"], 1)
        self.assertEqual(data["total"], {"count": 5, "hook": 3, "scan": 2, "failed": 1})
        self.assertEqual(data["unused"], ["delta-skill", "epsilon-skill", "gamma-skill"])
        self.assertEqual(data["unlisted"], ["zeta-skill"])

    def test_without_names_lists_only_recorded_skills(self):
        r = self.tool("report", "--trial-prefix", "/srv/synth/trial")
        out = r.stdout.decode()
        self.assertNotIn("epsilon-skill", out)
        self.assertNotIn("実績のないスキル", out)
        self.assertNotIn("記録にあるが一覧にない名前", out)
        self.assertIn("gamma-skill\t0\t0\t0\t-\t-\t2\t0", out)

    def test_duplicates_and_broken_lines_do_not_change_counts(self):
        """REQ-002-015・035・039"""
        self.write_rows([
            {"ts": "2026-12-02T01:00:01Z", "skill": "alpha-skill", "via": "tool", "source": "hook", "conv": "c-01", "call": "toolu_2", "cwd": "/srv/synth/proj-a", "repo": "proj-a"},
            {"ts": "2026-12-20T15:30:00Z", "skill": "alpha-skill", "via": "slash", "source": "scan", "conv": "c-02", "call": "p-1", "cwd": "/srv/synth/proj-b", "repo": "proj-b"},
            {"ts": "2026-12-20T15:31:00Z", "skill": "plug:beta-skill", "via": "slash", "source": "scan", "conv": "c-02", "call": "p-1", "cwd": "/srv/synth/proj-b", "repo": "proj-b"},
            {"ts": "2026-12-10T01:00:00Z", "skill": "alpha-skill", "via": "tool", "source": "scan", "conv": "c-02", "call": "toolu_1", "cwd": "/srv/synth/proj-b", "repo": "proj-b"},
        ], extra_lines=[("2026-12", '{"v":1,"ts":'),
                        ("2026-12", json.dumps({"v": 2, "ts": "2026-12-11T00:00:00Z", "skill": "alpha-skill", "via": "tool",
                                                "source": "hook", "conv": "c-09", "call": "toolu_v2"}))])
        data, by, r = self.report_json(*self.args)
        self.assertEqual((by["alpha-skill"]["count"], by["alpha-skill"]["hook"], by["alpha-skill"]["scan"]), (4, 3, 1))
        self.assertEqual(by["plug:beta-skill"]["count"], 2)
        self.assertEqual(data["total"]["count"], 7)
        self.assertIn("飛ばした行の数: 2", r.stderr.decode())
        r2 = self.tool("report", *self.args)
        self.assertEqual(r2.returncode, 0)
        self.assertIn("飛ばした行の数: 2", r2.stderr.decode())
        self.assertIn("alpha-skill\t4\t3\t1\t", r2.stdout.decode())

    def test_other_odd_lines_are_skipped(self):
        self.write_rows([], extra_lines=[("2026-12", "[]"), ("2026-12", "5"), ("2026-12", '{"v":1}'),
                                         ("2026-12", '{"v":1,"ts":"きのう","skill":"alpha-skill","via":"tool"}'),
                                         ("2026-12", '{"v":1,"ts":"2026-12-01T00:00:00Z","skill":7,"via":"tool"}'),
                                         ("2026-12", '{"v":1,"ts":"2026-12-01T00:00:00Z","skill":"alpha-skill","via":"拡張"}'),
                                         ("2026-12", "")])
        data, by, r = self.report_json(*self.args)
        self.assertEqual(data["total"]["count"], 5)
        self.assertIn("飛ばした行の数: 6", r.stderr.decode())

    def test_period_and_json(self):
        """REQ-002-052・053"""
        args = self.args + ("--since", "2026-12-02", "--until", "2026-12-04")
        data, by, _ = self.report_json(*args)
        self.assertEqual((by["alpha-skill"]["count"], by["plug:beta-skill"]["count"], data["total"]["count"]), (1, 1, 2))
        self.assertEqual(by["gamma-skill"]["read"], 1)
        self.assertNotIn("zeta-skill", by)
        self.assertEqual(data["unused"], ["delta-skill", "epsilon-skill", "gamma-skill"])
        self.assertEqual(data["unlisted"], [])
        table = self.tool("report", *args).stdout.decode()
        self.assertIn("alpha-skill\t1\t0\t1\t2026-12-02\tproj-a 1\t0\t0", table)
        self.assertNotIn("zeta-skill", table)
        self.assertIn("合計: 回数 2(うち hook 0、うち scan 2)、失敗した呼び出し 1", table)

    def test_period_uses_the_date_in_the_time_zone(self):
        """REQ-002-052。2026-12-20T15:30:00Z の行は、Asia/Tokyo では 12 月 21 日、UTC では 12 月 20 日である。"""
        got = {}
        for zone in ("Asia/Tokyo", "UTC"):
            for day in ("2026-12-20", "2026-12-21"):
                _, by, _ = self.report_json(*self.args, "--since", day, "--until", day, env=self.env(TZ=zone))
                got[(zone, day)] = (by["alpha-skill"]["count"], by["alpha-skill"]["last_used"])
        self.assertEqual(got, {("Asia/Tokyo", "2026-12-20"): (0, None), ("Asia/Tokyo", "2026-12-21"): (1, "2026-12-21"),
                               ("UTC", "2026-12-20"): (1, "2026-12-20"), ("UTC", "2026-12-21"): (0, None)})

    def test_bad_period_is_rejected(self):
        r = self.tool("report", "--since", "12/02")
        self.assertEqual(r.returncode, 2)
        self.assertEqual(r.stdout, b"")

    def test_no_records_and_unreadable_names(self):
        """REQ-002-040・041・051"""
        empty = os.path.join(self.work, "empty-usage")
        os.makedirs(empty)
        for env in (self.env(SKILL_USAGE_DIR=empty), self.env(SKILL_USAGE_DIR=os.path.join(self.work, "no-usage"))):
            r = self.tool("report", "--names", self.names, env=env)
            self.assertEqual(r.returncode, 0)
            out = r.stdout.decode()
            self.assertIn("記録が 0 件である", out)
            self.assertNotIn("alpha-skill", out)
            self.assertNotIn("実績のないスキル", out)
        missing = os.path.join(self.work, "no-such-names.txt")
        r = self.tool("report", "--names", missing)
        self.assertEqual(r.returncode, 2)
        self.assertIn(missing, r.stderr.decode())
        self.assertEqual(r.stdout, b"")
        data, _, _ = self.report_json("--names", self.names, "--trial-prefix", "/srv/synth/trial")
        self.assertEqual(data["unused"], ["delta-skill", "epsilon-skill", "gamma-skill"])

    def test_default_trial_locations(self):
        """REQ-002-021。接頭辞を渡さなくても、既定の試験の場所の行は回数に入らない。"""
        _, by, _ = self.report_json()
        self.assertEqual((by["alpha-skill"]["count"], by["alpha-skill"]["trial"]), (3, 1))
        self.assertEqual((by["delta-skill"]["count"], by["delta-skill"]["trial"]), (1, 0))

    def test_trial_prefix_matches_whole_path_components(self):
        self.write_rows([{"ts": "2026-12-08T01:00:00Z", "skill": "delta-skill", "via": "tool", "source": "hook",
                          "conv": "c-04", "call": "toolu_9", "cwd": "/srv/synth/trial-not"}])
        _, by, _ = self.report_json(*self.args)
        self.assertEqual((by["delta-skill"]["count"], by["delta-skill"]["trial"]), (1, 1))

    def test_last_used_follows_the_time_zone(self):
        _, by, _ = self.report_json(*self.args, env=self.env(TZ="UTC"))
        self.assertEqual(by["alpha-skill"]["last_used"], "2026-12-20")

    def test_report_after_scan(self):
        """さかのぼった直後に集計する(REQ-002-018・019)。"""
        usage = os.path.join(self.work, "usage-scan")
        env = self.env(SKILL_USAGE_DIR=usage)
        projects = os.path.join(self.work, "projects")
        cwd = "/srv/synth/gone-a"
        write_jsonl(os.path.join(projects, "-synth", CONV1 + ".jsonl"), [
            t_tool("2026-11-30T23:59:59Z", cwd, CONV1, "alpha-skill", "toolu_11"),
            t_repl("2026-12-01T00:00:00Z", cwd, CONV1, "alpha-skill", "repl_b1"),
            t_tool("2026-12-31T15:30:00Z", cwd, CONV1, "plug:beta-skill", "toolu_12"),
            t_sub("2026-12-10T03:00:00Z", cwd, CONV1, "alpha-skill", "toolu_13"),
            t_tool("2026-10-05T01:00:00Z", cwd, CONV1, "gamma-skill", "toolu_14"),
            t_sub("2026-10-05T02:00:00Z", cwd, CONV1, "plug:beta-skill", "toolu_15"),
        ])
        self.assertEqual(self.tool("scan", "--projects", projects, env=env).returncode, 0)
        _, by, _ = self.report_json(env=env)
        for name, n in (("alpha-skill", 3), ("plug:beta-skill", 2), ("gamma-skill", 1)):
            self.assertEqual((by[name]["count"], by[name]["scan"], by[name]["hook"]), (n, n, 0))
        self.assertEqual(by["plug:beta-skill"]["last_used"], "2027-01-01")
        self.assertEqual(by["alpha-skill"]["places"], [{"place": cwd, "count": 3}])


# ======================================================================
# セッションの分の取り出しと、値を入れる
# ======================================================================
ART_ONE = ("---\nid: art-one\nkind: artifact\nartifact: tool\ntitle: 合成した成果物 1\nstatus: active\n"
           "date: 2026-12-21\nsources: [docs/one.md]\n---\n\n本文 1。\nskills: [ここは本文] と書いてあっても変えない。\n")
ART_TWO = ("---\nid: art-two\nkind: artifact\nartifact: report\nskills: [omega-skill]\ntitle: 合成した成果物 2\n"
           "status: active\ndate: 2026-12-21\n---\n\n本文 2。\n")
DEC_ONE = "---\nid: dec-one\nkind: decision\ntitle: 合成した判断\nstatus: active\ndate: 2026-12-21\n---\n\n本文。\n"

FAKE_GH = """#!/bin/sh
echo "$@" >> "$FAKE_GH_LOG"
[ "$1" = api ] || exit 1
case "$2" in
  repos/synth-owner/synth-public) echo '{"visibility":"public","private":false}' ;;
  repos/synth-org/synth-private) echo '{"visibility":"private","private":true}' ;;
  *) echo 'synthetic failure' >&2; exit 1 ;;
esac
"""


class LinkBase(Base):
    def setUp(self):
        super().setUp()
        rows = [
            ("2026-12-20T01:00:00Z", "alpha-skill", "tool", "hook", "conv-a", "toolu_1", "tower_1", None, True),
            ("2026-12-20T01:00:00Z", "alpha-skill", "tool", "scan", "conv-a", "toolu_1", None, None, None),
            ("2026-12-20T02:00:00Z", "plug:beta-skill", "tool", "scan", "conv-a", "repl_1", None, None, None),
            ("2026-12-21T01:00:00Z", "gamma-skill", "slash", "hook", "conv-b", "p-1", "tower_1", None, None),
            ("2026-12-21T02:00:00Z", "delta-skill", "tool", "hook", "conv-b", "toolu_2", "tower_1", "agent-1", True),
            ("2026-12-21T03:00:00Z", "theta-skill", "tool", "scan", "conv-b", "toolu_3", None, None, None),
            ("2026-12-21T04:00:00Z", "epsilon-skill", "read", "scan", "conv-b", "toolu_4", None, None, None),
            ("2026-12-21T05:00:00Z", "zeta-skill", "tool", "scan", "conv-b", "toolu_5", None, None, False),
            ("2026-12-21T06:00:00Z", "eta-skill", "tool", "hook", "conv-c", "toolu_6", "tower_2", None, True),
            ("2026-12-21T07:00:00Z", "alpha-skill", "tool", "hook", "conv-d", "toolu_7", None, None, True),
        ]
        out = []
        for ts, skill, via, source, conv, call, tower, agent, ok in rows:
            r = {"ts": ts, "skill": skill, "via": via, "source": source, "conv": conv, "call": call}
            if tower:
                r["tower"] = tower
            if agent:
                r["agent_id"] = agent
            if ok is not None:
                r["ok"] = ok
            out.append(r)
        self.write_rows(out, extra_lines=[("2026-12", "{これは JSON でない")])
        Path(self.bin, "gh").write_text(FAKE_GH)
        os.chmod(os.path.join(self.bin, "gh"), 0o755)
        self.hist = {}
        for kind, origin in (("private", "git@github.com:synth-org/synth-private.git"),
                             ("public", "https://github.com/synth-owner/synth-public.git"),
                             ("unknown", "https://github.com/synth-org/synth-unknown"),
                             ("nogit", None)):
            d = os.path.join(self.work, "hist-" + kind)
            if origin:
                self.make_repo(d, origin)
            h = os.path.join(d, "research", "history")
            os.makedirs(h)
            Path(h, "art-one.md").write_text(ART_ONE, encoding="utf-8")
            Path(h, "art-two.md").write_text(ART_TWO, encoding="utf-8")
            Path(h, "dec-one.md").write_text(DEC_ONE, encoding="utf-8")
            self.hist[kind] = h
        self.tenv = self.env(CLAUDE_TOWER_SESSION_ID="tower_1", CLAUDE_CODE_SESSION_ID="conv-b")

    def node(self, kind, name):
        return os.path.join(self.hist[kind], name + ".md")

    def text(self, kind, name):
        return Path(self.node(kind, name)).read_text(encoding="utf-8")

    def snapshot(self, kind):
        return {p.name: p.read_bytes() for p in Path(self.hist[kind]).iterdir()}

    def gh_log(self):
        p = os.path.join(self.tmp, "gh.log")
        return Path(p).read_text() if os.path.exists(p) else ""

    def install_public_and_private_skills(self):
        """alpha・gamma は公開のリポジトリの作業ツリーに、delta と plug:beta は非公開のリポジトリに置く。theta は置かない。"""
        pub = self.make_repo(os.path.join(self.work, "skills-public"), "https://github.com/synth-owner/synth-public.git")
        prv = self.make_repo(os.path.join(self.work, "skills-private"), "ssh://git@github.com/synth-org/synth-private.git")
        os.makedirs(os.path.join(self.home, ".claude", "skills"))
        for repo, names in ((pub, ("alpha-skill", "gamma-skill", "iota-skill")), (prv, ("delta-skill",))):
            for n in names:
                os.makedirs(os.path.join(repo, n))
                Path(repo, n, "SKILL.md").write_text("x\n")
                if n != "iota-skill":  # iota は git に入れていない(公開と確かめられない)
                    self.git("add", n + "/SKILL.md", cwd=repo)
                os.symlink(os.path.join(repo, n), os.path.join(self.home, ".claude", "skills", n))
        plug = os.path.join(prv, "plug")
        os.makedirs(os.path.join(plug, "skills", "beta-skill"))
        Path(plug, "skills", "beta-skill", "SKILL.md").write_text("x\n")
        self.git("add", "plug/skills/beta-skill/SKILL.md", cwd=prv)
        os.makedirs(os.path.join(self.home, ".claude", "plugins"))
        Path(self.home, ".claude", "plugins", "installed_plugins.json").write_text(json.dumps(
            {"version": 2, "plugins": {"plug@synth-market": [{"scope": "user", "installPath": plug}]}}))


class SessionTest(LinkBase):
    def session(self, *args, env=None):
        return self.tool("session", *args, env=env if env is not None else self.tenv)

    def test_tower_session_spans_conversations_and_subagents(self):
        """REQ-002-035・039・063・064・066"""
        r = self.session()
        self.assertEqual(r.returncode, 0)
        self.assertEqual(r.stdout.decode(), "alpha-skill\ndelta-skill\ngamma-skill\nplug:beta-skill\ntheta-skill\n")
        self.assertIn("飛ばした行の数: 1", r.stderr.decode())

    def test_since(self):
        """REQ-002-090"""
        r = self.session("--since", "2026-12-21T02:00:00Z")
        self.assertEqual(r.stdout.decode(), "delta-skill\ntheta-skill\n")
        r = self.session("--since", "2026-12-21T11:00:01+09:00")
        self.assertEqual(r.stdout.decode(), "theta-skill\n")
        r = self.session("--since", "きのう")
        self.assertEqual((r.returncode, r.stdout), (2, b""))

    def test_outside_tower_only_own_conversation(self):
        """REQ-002-065"""
        for tower in (None, ""):
            r = self.session(env=self.env(CLAUDE_TOWER_SESSION_ID=tower, CLAUDE_CODE_SESSION_ID="conv-a"))
            self.assertEqual(r.stdout.decode(), "alpha-skill\nplug:beta-skill\n")

    def test_tower_without_conversation_id(self):
        r = self.session(env=self.env(CLAUDE_TOWER_SESSION_ID="tower_2"))
        self.assertEqual(r.stdout.decode(), "eta-skill\n")

    def test_ids_from_arguments_replace_the_environment(self):
        """REQ-002-055"""
        env = self.env(CLAUDE_CODE_SESSION_ID="conv-d", CLAUDE_TOWER_SESSION_ID="tower_2")
        self.assertEqual(self.session("--conv", "conv-a", env=env).stdout.decode(), "alpha-skill\nplug:beta-skill\n")
        self.assertEqual(self.session("--tower", "tower_1", env=env).stdout.decode(),
                         "alpha-skill\ndelta-skill\ngamma-skill\nplug:beta-skill\ntheta-skill\n")

    def test_failed_hook_row_wins_over_scan_row(self):
        self.write_rows([
            {"ts": "2026-12-22T00:00:00Z", "skill": "kappa-skill", "via": "tool", "source": "scan", "conv": "conv-b", "call": "toolu_k"},
            {"ts": "2026-12-22T00:00:00Z", "skill": "kappa-skill", "via": "tool", "source": "hook", "conv": "conv-b", "call": "toolu_k", "ok": False},
        ])
        self.assertNotIn("kappa-skill", self.session().stdout.decode())

    def test_unidentified_session(self):
        """REQ-002-087"""
        for env in (self.env(), self.env(CLAUDE_TOWER_SESSION_ID="", CLAUDE_CODE_SESSION_ID="")):
            r = self.session(env=env)
            self.assertEqual((r.returncode, r.stdout), (2, b""))
            self.assertIn("セッションを特定できない", r.stderr.decode())

    def test_no_external_commands_for_reading(self):
        """受け口・さかのぼり・集計・セッションの分の取り出しは、外部と通信しない(gh を呼ばない)。"""
        for r in (self.session(), self.tool("report"), self.hook(self.post()),
                  self.tool("scan", "--projects", os.path.join(self.work, "hist-nogit"))):
            self.assertEqual(r.returncode, 0, r.stderr.decode())
        self.assertEqual(self.gh_log(), "")


class FillTest(LinkBase):
    def fill(self, *args, env=None):
        return self.tool("fill", *args, env=env if env is not None else self.tenv)

    FIVE = "skills: [alpha-skill, delta-skill, gamma-skill, plug:beta-skill, theta-skill]\n"

    def test_fill_two_nodes_in_a_private_repository(self):
        """REQ-002-067。書いた値は session の出力と一致し、2 回実行しても変わらない。"""
        names = self.tool("session", env=self.tenv).stdout.decode().split()
        dec = Path(self.node("private", "dec-one")).read_bytes()
        r = self.fill(self.node("private", "art-one"), self.node("private", "art-two"))
        self.assertEqual(r.returncode, 0, r.stderr.decode())
        one = self.text("private", "art-one")
        self.assertEqual(one, ART_ONE.replace("sources: [docs/one.md]\n---\n", "sources: [docs/one.md]\n" + self.FIVE + "---\n"))
        self.assertIn("skills: [%s]\n" % ", ".join(names), one)
        self.assertEqual(self.text("private", "art-two"), ART_TWO.replace(
            "skills: [omega-skill]\n",
            "skills: [alpha-skill, delta-skill, gamma-skill, omega-skill, plug:beta-skill, theta-skill]\n"))
        self.assertEqual(Path(self.node("private", "dec-one")).read_bytes(), dec)
        self.assertIn("repos/synth-org/synth-private", self.gh_log())
        snap = self.snapshot("private")
        mtimes = {n: os.stat(self.node("private", n[:-3])).st_mtime_ns for n in snap}
        r2 = self.fill(self.node("private", "art-one"), self.node("private", "art-two"))
        self.assertEqual(r2.returncode, 0)
        self.assertEqual(self.snapshot("private"), snap)
        self.assertEqual({n: os.stat(self.node("private", n[:-3])).st_mtime_ns for n in snap}, mtimes)

    def test_fill_since(self):
        """REQ-002-090"""
        r = self.fill("--since", "2026-12-21T02:00:00Z", self.node("private", "art-one"))
        self.assertEqual(r.returncode, 0, r.stderr.decode())
        self.assertIn("\nskills: [delta-skill, theta-skill]\n---\n", self.text("private", "art-one"))

    def test_fill_ids_from_arguments(self):
        env = self.env(CLAUDE_CODE_SESSION_ID="conv-d")
        r = self.fill("--conv", "conv-a", self.node("private", "art-one"), env=env)
        self.assertEqual(r.returncode, 0, r.stderr.decode())
        self.assertIn("\nskills: [alpha-skill, plug:beta-skill]\n---\n", self.text("private", "art-one"))

    def test_fill_empty_list_when_no_skill_was_used(self):
        """REQ-002-068"""
        env = self.env(CLAUDE_CODE_SESSION_ID="conv-none")
        r = self.fill(self.node("private", "art-one"), self.node("private", "art-two"), env=env)
        self.assertEqual(r.returncode, 0, r.stderr.decode())
        self.assertIn("\nskills: []\n---\n", self.text("private", "art-one"))
        self.assertEqual(self.text("private", "art-two"), ART_TWO)

    def test_fill_without_record_directory_keeps_going(self):
        """REQ-002-084"""
        snap = self.snapshot("private")
        r = self.fill(self.node("private", "art-one"),
                      env=self.env(CLAUDE_CODE_SESSION_ID="conv-b", SKILL_USAGE_DIR=os.path.join(self.work, "no-usage")))
        self.assertEqual(r.returncode, 0)
        self.assertEqual(r.stderr, b"")
        out = r.stdout.decode()
        self.assertEqual(out.count("\n"), 1)
        self.assertIn("記録がない", out)
        self.assertEqual(self.snapshot("private"), snap)
        self.assertFalse(os.path.exists(os.path.join(self.work, "no-usage")))

    def test_fill_unidentified_session(self):
        """REQ-002-087"""
        snap = self.snapshot("private")
        r = self.fill(self.node("private", "art-one"), env=self.env())
        self.assertEqual((r.returncode, r.stdout), (2, b""))
        self.assertIn("セッションを特定できない", r.stderr.decode())
        self.assertEqual(self.snapshot("private"), snap)

    def _public_case(self, kind):
        self.install_public_and_private_skills()
        record = self.raw_record().decode()
        for hidden in ("delta-skill", "plug:beta-skill", "theta-skill"):
            self.assertIn(hidden, record)
        r = self.fill(self.node(kind, "art-one"))
        self.assertEqual(r.returncode, 0, r.stderr.decode())
        text = self.text(kind, "art-one")
        self.assertIn("\nskills: [alpha-skill, gamma-skill]\n---\n", text)
        self.assertIn("除いた名前の数: 3", r.stderr.decode())
        for hidden in ("delta-skill", "plug:beta-skill", "theta-skill", "beta-skill"):
            for where in (text, r.stdout.decode(), r.stderr.decode()):
                self.assertNotIn(hidden, where)

    def test_fill_public_repository_gets_only_public_skills(self):
        """REQ-002-083(公開範囲の問い合わせは、偽の gh に差し替えている)"""
        self._public_case("public")

    def test_fill_unknown_visibility_is_treated_as_public(self):
        self._public_case("unknown")
        self.assertIn("repos/synth-org/synth-unknown", self.gh_log())

    def test_fill_node_outside_git_is_treated_as_public(self):
        self._public_case("nogit")

    def test_fill_without_gh_is_treated_as_public(self):
        self.install_public_and_private_skills()
        os.remove(os.path.join(self.bin, "gh"))
        only_git = os.path.join(self.tmp, "only-git")
        os.makedirs(only_git)
        os.symlink(shutil.which("git"), os.path.join(only_git, "git"))
        env = dict(self.tenv)
        env["PATH"] = self.bin + os.pathsep + only_git
        self.assertIsNone(shutil.which("gh", path=env["PATH"]))
        r = self.fill(self.node("private", "art-one"), env=env)
        self.assertEqual(r.returncode, 0, r.stderr.decode())
        self.assertIn("\nskills: []\n---\n", self.text("private", "art-one"))
        self.assertIn("除いた名前の数: 5", r.stderr.decode())

    def test_fill_untracked_skill_is_not_public(self):
        self.install_public_and_private_skills()
        self.write_rows([{"ts": "2026-12-22T00:00:00Z", "skill": "iota-skill", "via": "tool", "source": "hook",
                          "conv": "conv-b", "call": "toolu_i", "tower": "tower_1"}])
        r = self.fill(self.node("public", "art-one"))
        self.assertIn("\nskills: [alpha-skill, gamma-skill]\n---\n", self.text("public", "art-one"))
        self.assertIn("除いた名前の数: 4", r.stderr.decode())
        self.assertNotIn("iota-skill", r.stderr.decode())

    def test_fill_skips_badly_formed_names(self):
        """REQ-002-085"""
        self.write_rows([{"ts": "2026-12-22T00:00:00Z", "skill": "Bad Name!", "via": "tool", "source": "hook",
                          "conv": "conv-b", "call": "toolu_b", "tower": "tower_1"}])
        r = self.fill(self.node("private", "art-one"))
        self.assertEqual(r.returncode, 0)
        self.assertIn("\n" + self.FIVE + "---\n", self.text("private", "art-one"))
        self.assertIn("Bad Name!", r.stderr.decode())

    def test_fill_rejects_non_artifacts_and_writes_nothing(self):
        """REQ-002-086"""
        broken = os.path.join(self.hist["private"], "broken.md")
        Path(broken).write_text("frontmatter がない本文\n", encoding="utf-8")
        odd = os.path.join(self.hist["private"], "odd.md")
        Path(odd).write_text("---\nkind: artifact\nこの行は読めない\n---\n", encoding="utf-8")
        binary = os.path.join(self.hist["private"], "binary.md")
        Path(binary).write_bytes(b"---\nkind: artifact\n---\n\xff\xfe")
        missing = os.path.join(self.hist["private"], "no-such.md")
        snap = self.snapshot("private")
        for bad in (self.node("private", "dec-one"), missing, broken, odd, binary, self.hist["private"]):
            r = self.fill(self.node("private", "art-one"), bad)
            self.assertEqual(r.returncode, 2, bad)
            self.assertIn(bad, r.stderr.decode())
            self.assertEqual(self.snapshot("private"), snap)
        r = self.fill(self.node("private", "art-one"))
        self.assertEqual(r.returncode, 0)
        self.assertIn("\n" + self.FIVE + "---\n", self.text("private", "art-one"))

    def test_fill_without_nodes_is_a_usage_error(self):
        snap = self.snapshot("private")
        for args in ((), ("--since", "2026-12-21T02:00:00Z")):
            r = self.fill(*args)
            self.assertEqual((r.returncode, r.stdout), (2, b""))
            self.assertEqual(r.stderr.decode(), "エラー: 節点のファイルを 1 つ以上指定する\n")
        self.assertEqual(self.snapshot("private"), snap)

    def assert_lines_start_with(self, r, prefix):
        lines = r.stderr.decode().splitlines()
        self.assertTrue(lines)
        for line in lines:
            self.assertTrue(line.startswith(prefix), line)

    def test_fill_stderr_lines_say_whether_they_are_errors(self):
        """終了コード 2 の行は「エラー: 」で、終了コード 0 の行は「注意: 」で始まる。"""
        r = self.fill("--since", "きのう", self.node("private", "art-one"))
        self.assertEqual(r.returncode, 2)
        self.assert_lines_start_with(r, "エラー: ")
        r = self.fill(self.node("private", "art-one"), env=self.env())
        self.assertEqual(r.returncode, 2)
        self.assert_lines_start_with(r, "エラー: ")
        r = self.fill(self.node("private", "art-one"), self.node("private", "dec-one"))
        self.assertEqual(r.returncode, 2)
        self.assert_lines_start_with(r, "エラー: ")
        self.write_rows([{"ts": "2026-12-22T00:00:00Z", "skill": "Bad Name!", "via": "tool", "source": "hook",
                          "conv": "conv-b", "call": "toolu_b", "tower": "tower_1"}])
        r = self.fill(self.node("private", "art-one"))  # 記録に壊れた行が 1 行あり、書式に合わない名前が 1 つある
        self.assertEqual(r.returncode, 0)
        self.assert_lines_start_with(r, "注意: ")
        self.assertEqual(len(r.stderr.decode().splitlines()), 2)
        self.install_public_and_private_skills()
        r = self.fill(self.node("public", "art-one"))
        self.assertEqual(r.returncode, 0)
        self.assert_lines_start_with(r, "注意: ")
        self.assertIn("除いた名前の数: 4", r.stderr.decode())

    def test_fill_follows_a_symbolic_link_to_the_node(self):
        """節点がシンボリックリンクなら、リンクを残し、実体を書き換える。公開範囲は、実体のあるリポジトリで判定する。"""
        target = self.node("private", "art-one")
        link = os.path.join(self.hist["nogit"], "linked.md")
        os.symlink(target, link)
        r = self.fill(link, target)
        self.assertEqual(r.returncode, 0, r.stderr.decode())
        self.assertTrue(os.path.islink(link))
        self.assertEqual(os.readlink(link), target)
        self.assertFalse(os.path.islink(target))
        self.assertIn("\n" + self.FIVE + "---\n", self.text("private", "art-one"))
        self.assertNotIn("除いた", r.stderr.decode())
        self.assertEqual(r.stdout.decode().count("skills に"), 1)  # 同じ実体は 1 回だけ書く
        self.assertEqual(sorted(os.listdir(self.hist["nogit"])), ["art-one.md", "art-two.md", "dec-one.md", "linked.md"])

    def test_fill_accepts_a_v2_feature_node(self):
        """v2 の書き方の実装の節点(kind: feature)にも値を入れる。"""
        feat = os.path.join(self.hist["private"], "feat-one.md")
        text = "---\nid: feat-one\nkind: feature\ntitle: 合成した実装\nstatus: active\ndate: 2026-12-21\n---\n\n本文。\n"
        Path(feat).write_text(text, encoding="utf-8")
        r = self.fill(feat)
        self.assertEqual(r.returncode, 0, r.stderr.decode())
        self.assertEqual(Path(feat).read_text(encoding="utf-8"), text.replace("date: 2026-12-21\n", "date: 2026-12-21\n" + self.FIVE))

    def test_fill_rejects_ambiguous_skills_and_writes_nothing(self):
        twice = os.path.join(self.hist["private"], "twice.md")
        Path(twice).write_text("---\nkind: artifact\nskills: [a]\ntitle: 題\nskills: [b]\n---\n", encoding="utf-8")
        quoted = os.path.join(self.hist["private"], "quoted.md")
        Path(quoted).write_text("---\nkind: artifact\nskills: [\"a,b\", c]\n---\n", encoding="utf-8")
        snap = self.snapshot("private")
        for bad in (twice, quoted):
            r = self.fill(self.node("private", "art-one"), bad)
            self.assertEqual((r.returncode, r.stdout), (2, b""))
            self.assertIn(bad, r.stderr.decode())
            self.assert_lines_start_with(r, "エラー: ")
            self.assertEqual(self.snapshot("private"), snap)


class FrontmatterTest(Base):
    def test_rewrite_forms(self):
        m = load_mod()
        w = m.rewrite_skills
        self.assertEqual(w("---\nkind: artifact\n---\n本文\n", ["b", "a"]), "---\nkind: artifact\nskills: [a, b]\n---\n本文\n")
        self.assertEqual(w("---\nkind: artifact\n---", []), "---\nkind: artifact\nskills: []\n---")
        block = "---\nkind: artifact\nskills:\n  - zeta\n  - alpha   # 注\ntitle: 題\n---\n本文\nskills: [x]\n"
        self.assertEqual(w(block, ["m"]), "---\nkind: artifact\nskills: [alpha, m, zeta]\ntitle: 題\n---\n本文\nskills: [x]\n")
        flow = "---\nskills: [b, a]   # 注\nkind: artifact\n---\n"
        self.assertEqual(w(flow, []), "---\nskills: [a, b]\nkind: artifact\n---\n")
        same = "---\nkind: artifact\nskills: [a, b]\n---\n"
        self.assertIs(w(same, ["a"]), same)
        crlf = "---\r\nkind: artifact\r\n---\r\n本文\r\n"
        self.assertEqual(w(crlf, ["a"]), "---\r\nkind: artifact\r\nskills: [a]\r\n---\r\n本文\r\n")
        kept = "---\nkind: artifact\nskills: [Old Name, a]\n---\n"
        self.assertEqual(w(kept, ["b"]), "---\nkind: artifact\nskills: [Old Name, a, b]\n---\n")
        self.assertEqual(w(w(kept, ["b"]), ["b"]), w(kept, ["b"]))
        scalar = "---\nkind: artifact\nskills: solo\n---\n"
        self.assertEqual(w(scalar, []), "---\nkind: artifact\nskills: [solo]\n---\n")

    def test_block_list_with_comments_and_blank_lines_is_replaced_whole(self):
        """列が続いている間のコメント行と空行も、置き換えの範囲に入る。後ろの項目が孤立して残らない。"""
        m = load_mod()
        gap = ("---\nkind: artifact\nskills:\n  - zeta\n  # 途中の注\n\n  - alpha\n  - beta\n  # 後ろの注\n"
               "title: 題\n---\n本文\n  - 本文の項目\n")
        self.assertEqual(m.read_node(gap), ("artifact", ["zeta", "alpha", "beta"]))
        self.assertEqual(m.rewrite_skills(gap, ["m"]),
                         "---\nkind: artifact\nskills: [alpha, beta, m, zeta]\n  # 後ろの注\ntitle: 題\n---\n本文\n  - 本文の項目\n")
        last = "---\nkind: artifact\nskills:\n\n  - zeta\n\n  - alpha\n---\n"
        self.assertEqual(m.rewrite_skills(last, []), "---\nkind: artifact\nskills: [alpha, zeta]\n---\n")
        other = "---\nkind: artifact\nskills:\n  - zeta\nsources:\n  - docs/a.md\n  # 注\n  - docs/b.md\n---\n"
        self.assertEqual(m.rewrite_skills(other, ["a"]),
                         "---\nkind: artifact\nskills: [a, zeta]\nsources:\n  - docs/a.md\n  # 注\n  - docs/b.md\n---\n")

    def test_ambiguous_skills_are_rejected(self):
        """skills のキーが 2 回ある節点と、引用符つきの値は、書き換えない。"""
        m = load_mod()
        for bad in ("---\nkind: artifact\nskills: [a]\ntitle: 題\nskills: [b]\n---\n",
                    "---\nkind: artifact\nskills:\n  - a\nskills:\n  - b\n---\n",
                    "---\nkind: artifact\nskills: [\"a,b\", c]\n---\n",
                    "---\nkind: artifact\nskills: ['a', c]\n---\n",
                    "---\nkind: artifact\nskills: \"solo\"\n---\n",
                    "---\nkind: artifact\nskills:\n  - \"a,b\"\n  - c\n---\n",
                    "---\nkind: artifact\nskills:\n  - a,b\n---\n"):
            with self.assertRaises(ValueError, msg=bad):
                m.rewrite_skills(bad, ["m"])
        for bad in ("---\nkind: artifact\nskills: [a]\nskills: [b]\n---\n", "---\nkind: artifact\nskills: [\"a,b\", c]\n---\n"):
            with self.assertRaises(ValueError, msg=bad):
                m.read_node(bad)

    def test_read_node(self):
        m = load_mod()
        self.assertEqual(m.read_node(ART_ONE), ("artifact", None))
        self.assertEqual(m.read_node(ART_TWO), ("artifact", ["omega-skill"]))
        self.assertEqual(m.read_node(DEC_ONE)[0], "decision")
        self.assertEqual(m.read_node("---\nkind: 'artifact'  \nskills:\n---\n"), ("artifact", []))
        for bad in ("本文だけ\n", "---\nkind: artifact\n", "---\nkind: artifact\n読めない行\n---\n",
                    "---\n  - 項目だけ\n---\n", "---\nskills: [a\nkind: artifact\n---\n", ""):
            with self.assertRaises(ValueError):
                m.read_node(bad)

    def test_github_slug(self):
        m = load_mod()
        for url in ("git@github.com:synth-owner/synth-repo.git", "https://github.com/synth-owner/synth-repo",
                    "https://github.com/synth-owner/synth-repo.git", "ssh://git@github.com/synth-owner/synth-repo.git",
                    "https://token" + "@" + "github.com/synth-owner/synth-repo.git/"):
            self.assertEqual(m.github_slug(url), "synth-owner/synth-repo", url)
        for url in ("", None, "https://example.invalid/a/b.git", "git@github.com:only-owner", "/srv/synth/local.git",
                    "https://github.com/a/b/c", "https://github.com/a/..", "https://github.com/a b/c"):
            self.assertIsNone(m.github_slug(url), url)


class IsolationTest(Base):
    def test_everything_stays_out_of_the_real_record(self):
        """REQ-002-050・054(UF-002-013)"""
        self.make_proj()
        self.install_skills()
        real = os.path.join(self.home, ".claude", "skill-usage")
        self.write_rows([{"ts": "2026-12-01T00:00:00Z", "skill": "home-only-skill", "via": "tool", "source": "hook",
                          "conv": "c-h", "call": "toolu_h", "cwd": "/srv/synth/proj-h"}], usage=real)
        for sub in ("projects", "transcript-archive"):
            write_jsonl(os.path.join(self.home, ".claude", sub, "-synth-decoy", CONV3 + ".jsonl"), [
                t_tool("2026-12-01T00:00:00Z", self.proj_a, CONV3, "decoy-skill", "toolu_decoy")])
        make_archive(os.path.join(self.home, ".claude", "transcript-archive", "-synth-decoy", "2026-12", CONV3 + ".tar.zst"),
                     {CONV3 + ".jsonl": [t_tool("2026-12-01T00:00:00Z", self.proj_a, CONV3, "decoy-skill", "toolu_decoy2")]})

        def snap():
            return {str(p): (p.read_bytes() if p.is_file() else None) for p in sorted(Path(real).rglob("*"))}

        before = snap()
        projects = os.path.join(self.work, "projects")
        write_jsonl(os.path.join(projects, "-synth", CONV1 + ".jsonl"), [
            t_tool("2026-12-02T00:00:00Z", self.proj_a, CONV1, "alpha-skill", "toolu_1")])
        env = self.env(CLAUDE_CODE_SESSION_ID=CONV1)
        outs = [self.hook(self.post(), env=env), self.tool("scan", "--projects", projects, env=env),
                self.tool("report", env=env), self.tool("report", "--json", env=env), self.tool("session", env=env)]
        for r in outs:
            self.assertEqual(r.returncode, 0, r.stderr.decode())
        self.assertEqual(snap(), before)
        everything = self.raw_record() + b"".join(r.stdout + r.stderr for r in outs)
        self.assertNotIn(b"decoy-skill", everything)
        self.assertNotIn(b"home-only-skill", everything)
        self.assertIn(b"alpha-skill", outs[2].stdout)


if __name__ == "__main__":
    unittest.main(verbosity=1)
