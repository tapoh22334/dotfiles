#!/usr/bin/env python3
"""subagent-model-gate.py の回帰テスト。フックの入力の JSON と、合成した定義・記録で検査する。"""
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
HOOK = os.path.join(HERE, "..", "subagent-model-gate.py")
SETTINGS = os.path.join(HERE, "..", "..", "settings.json")


def put(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def agent(name, model=None):
    lines = ["---", "name: " + name, "description: 試験の定義"]
    if model:
        lines.append("model: " + model)
    return "\n".join(lines + ["---", "本文", "model: opus", ""])


class Case(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = os.path.join(tmp.name, "home")
        self.repo = os.path.join(tmp.name, "repo")
        self.cwd = os.path.join(self.repo, "a", "b")
        os.makedirs(self.cwd)
        os.makedirs(self.home)
        self.user = os.path.join(self.home, ".claude")
        self.env = {k: v for k, v in os.environ.items() if k != "CLAUDE_CONFIG_DIR"}
        self.env["HOME"] = self.home

    def run_hook(self, text, *args):
        return subprocess.run([sys.executable, HOOK, *args], input=text, env=self.env, capture_output=True,
                              encoding="utf-8", timeout=30)

    def start(self, tool="Agent", **tool_input):
        """起動の入力を渡し、差し戻しの理由を返す。通したら None を返す。"""
        done = self.run_hook(json.dumps({"hook_event_name": "PreToolUse", "tool_name": tool, "cwd": self.cwd,
                                         "tool_input": dict({"description": "d", "prompt": "p"}, **tool_input)}))
        self.assertEqual((done.returncode, done.stderr), (0, ""))
        if not done.stdout:
            return None
        out = json.loads(done.stdout)["hookSpecificOutput"]
        self.assertEqual((out["hookEventName"], out["permissionDecision"]), ("PreToolUse", "deny"))
        return out["permissionDecisionReason"]


class Gate(Case):
    def test_builtin_that_inherits_is_sent_back(self):
        for kind in ("general-purpose", "claude", "Explore", "Plan"):
            with self.subTest(kind):
                self.assertIn(kind, self.start(subagent_type=kind))

    def test_omitted_type_is_sent_back(self):
        self.assertIsNotNone(self.start())

    def test_reason_tells_how_to_retry(self):
        reason = self.start(subagent_type="general-purpose")
        for word in ("model", "sonnet", "opus", "CLAUDE.md", "サブエージェントのモデルは毎回指定する"):
            self.assertIn(word, reason)

    def test_empty_model_is_sent_back(self):
        self.assertIsNotNone(self.start(subagent_type="general-purpose", model=""))

    def test_named_model_passes(self):
        for model in ("sonnet", "opus", "haiku", "fable"):
            with self.subTest(model):
                self.assertIsNone(self.start(subagent_type="general-purpose", model=model))

    def test_builtin_with_its_own_model_and_unknown_type_pass(self):
        for kind in ("web-fetch", "claude-code-guide", "statusline-setup", "no-such-agent", "../x", "a:b"):
            with self.subTest(kind):
                self.assertIsNone(self.start(subagent_type=kind))

    def test_other_tool_passes(self):
        self.assertIsNone(self.start(tool="Bash"))

    def test_user_definition(self):
        put(self.user + "/agents/x.md", agent("fixed", "haiku"))
        put(self.user + "/agents/sub/y.md", agent("free"))
        put(self.user + "/agents/z.md", agent("inheriting", "inherit"))
        self.assertIsNone(self.start(subagent_type="fixed"))
        self.assertIn("free", self.start(subagent_type="free"))
        self.assertIsNotNone(self.start(subagent_type="inheriting"))

    def test_quoted_values_and_comment(self):
        put(self.user + "/agents/x.md", '---\nname: "fixed"\nmodel: \'inherit\' # 親を継ぐ\n---\n')
        self.assertIsNotNone(self.start(subagent_type="fixed"))

    def test_project_definition_wins_over_user_definition(self):
        put(self.user + "/agents/x.md", agent("both"))
        put(self.repo + "/.claude/agents/x.md", agent("both", "sonnet"))
        self.assertIsNone(self.start(subagent_type="both"))

    def test_definition_overrides_builtin(self):
        put(self.user + "/agents/x.md", agent("general-purpose", "sonnet"))
        self.assertIsNone(self.start(subagent_type="general-purpose"))

    def test_plugin_definition(self):
        root = os.path.join(self.home, "plug")
        put(root + "/agents/r.md", agent("reviewer"))
        put(root + "/agents/f.md", agent("fixed", "sonnet"))
        put(self.user + "/plugins/installed_plugins.json",
            json.dumps({"version": 2, "plugins": {"tool@market": [{"installPath": root}]}}))
        self.assertIsNotNone(self.start(subagent_type="tool:reviewer"))
        self.assertIsNone(self.start(subagent_type="tool:fixed"))

    def test_plugin_name_must_match(self):
        root = os.path.join(self.home, "plug")
        put(root + "/agents/r.md", agent("reviewer"))
        put(self.user + "/plugins/installed_plugins.json",
            json.dumps({"version": 2, "plugins": {"tool@market": [{"installPath": root}]}}))
        self.assertIsNone(self.start(subagent_type="other:reviewer"))

    def test_letter_case_is_ignored(self):
        put(self.user + "/agents/x.md", agent("Free", "INHERIT"))
        for kind in ("explore", "GENERAL-PURPOSE", "free"):
            with self.subTest(kind):
                self.assertIsNotNone(self.start(subagent_type=kind))

    def test_quoted_key_and_space_before_colon(self):
        for line in ('"model": haiku', "model : haiku"):
            with self.subTest(line):
                put(self.user + "/agents/x.md", "---\nname: fixed\n" + line + "\n---\n")
                self.assertIsNone(self.start(subagent_type="fixed"))

    def test_last_of_same_name_in_a_directory_wins(self):
        put(self.user + "/agents/a.md", agent("twice"))
        put(self.user + "/agents/z.md", agent("twice", "haiku"))
        self.assertIsNone(self.start(subagent_type="twice"))

    def test_config_dir_variable(self):
        self.env["CLAUDE_CONFIG_DIR"] = os.path.join(self.home, "other")
        put(self.home + "/other/agents/x.md", agent("free"))
        self.assertIsNotNone(self.start(subagent_type="free"))

    def test_unreadable_definition_is_skipped(self):
        os.makedirs(self.user + "/agents")
        with open(self.user + "/agents/bad.md", "wb") as f:
            f.write(b"\xff\xfe---")
        os.symlink("/no/such/file", self.user + "/agents/gone.md")
        put(self.user + "/agents/x.md", agent("fixed", "haiku"))
        self.assertIsNone(self.start(subagent_type="fixed"))


class Failure(Case):
    """フックが失敗しても、起動を止めない。Claude Code が止めるのは、終了コード 2 か deny の出力のときである。"""

    def test_broken_input_does_not_block(self):
        for text in ("", "{", "[]", "null", '{"tool_name": "Agent"}', '{"tool_name": "Agent", "tool_input": 1}'):
            with self.subTest(text):
                done = self.run_hook(text)
                self.assertEqual((done.returncode, done.stdout), (1, ""))
                self.assertIn("subagent-model-gate", done.stderr)

    def registered(self):
        with open(SETTINGS, encoding="utf-8") as f:
            groups = json.load(f)["hooks"]["PreToolUse"]
        return [(g["matcher"], h) for g in groups for h in g["hooks"] if "subagent-model-gate" in h["command"]]

    def test_registered_once_for_agent(self):
        [(matcher, hook)] = self.registered()
        self.assertIn("Agent", matcher.split("|"))
        self.assertLessEqual(hook["timeout"], 10)

    def test_registered_command_does_not_block_without_the_script(self):
        [(_, hook)] = self.registered()
        done = subprocess.run(["sh", "-c", hook["command"]], input="{}", env=self.env, capture_output=True,
                              encoding="utf-8", timeout=30)
        self.assertEqual((done.returncode, done.stdout), (0, ""))


class Report(Case):
    def record(self, name, day, **meta):
        path = os.path.join(self.user, "projects", "p", "s", "subagents", name + ".meta.json")
        put(path, json.dumps(meta))
        at = time.mktime(time.strptime(day + " 12:00", "%Y-%m-%d %H:%M"))
        os.utime(path, (at, at))

    def report(self, *args):
        done = self.run_hook("", "report", *args)
        self.assertEqual((done.returncode, done.stderr), (0, ""))
        return json.loads(done.stdout)

    def test_counts_by_day_range(self):
        put(self.user + "/agents/x.md", agent("fixed", "haiku"))
        self.record("a", "2026-12-20", agentType="general-purpose", modelNotNamed=True)
        self.record("b", "2026-12-20", agentType="general-purpose", launchedOnNamedModel=True)
        self.record("c", "2026-12-20", agentType="fixed", modelNotNamed=True)
        self.record("d", "2026-12-20", agentType="gone", modelNotNamed=True)
        self.record("e", "2026-12-20", agentType="general-purpose", modelNotNamed=True, inWorkflowRun=True)
        self.record("f", "2026-12-21", agentType="general-purpose")
        put(self.user + "/projects/p/s/subagents/bad.meta.json", "{")
        os.utime(self.user + "/projects/p/s/subagents/bad.meta.json", (1797735600, 1797735600))
        both = self.report("--since", "2026-12-20", "--until", "2026-12-21", "--json")
        self.assertEqual({k: both[k] for k in ("named", "inherited", "defined", "unknown", "workflow")},
                         {"named": 2, "inherited": 1, "defined": 1, "unknown": 1, "workflow": 1})
        self.assertAlmostEqual(both["inherited_rate"], 1 / 5)
        self.assertEqual(self.report("--since", "2026-12-21", "--until", "2026-12-21", "--json")["named"], 1)

    def test_old_records_without_model_not_named(self):
        self.record("a", "2026-11-20", agentType="general-purpose", launchedWithDefaults=True)
        self.record("b", "2026-11-20", agentType="fork", isFork=True)
        self.record("c", "2026-11-20", agentType="general-purpose", workflowPhase="x")
        out = self.report("--since", "2026-11-20", "--until", "2026-11-20", "--json")
        self.assertEqual((out["inherited"], out["named"], out["fork"], out["workflow"], out["total"]), (1, 0, 1, 1, 1))

    def test_builtin_with_its_own_model_counts_as_defined(self):
        self.record("a", "2026-12-20", agentType="web-fetch", isBuiltIn=True, modelNotNamed=True)
        self.assertEqual(self.report("--since", "2026-12-20", "--json")["defined"], 1)

    def test_no_record(self):
        self.assertIsNone(self.report("--since", "2026-12-20", "--json")["inherited_rate"])

    def test_text_output(self):
        self.record("a", "2026-12-20", agentType="general-purpose", modelNotNamed=True)
        done = self.run_hook("", "report", "--since", "2026-12-20", "--until", "2026-12-20")
        self.assertIn("100.0%", done.stdout)


if __name__ == "__main__":
    unittest.main()
