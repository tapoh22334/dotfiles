#!/usr/bin/env python3
"""レビューの出力の形を確かめる check_review.py の試験。見本のスキルは、一時の git のリポジトリに作る。

実行: python3 config/claude/.claude/skills/skill-rules-review/tests/test_check_review.py
"""
import copy
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "check_review.py"
REVIEWED = ["SR-02", "SR-03"] + ["SR-%02d" % n for n in range(5, 18)]
SKILL = "skills/alpha/SKILL.md"
BODY = """---
name: alpha
description: 箱を開くときに使う。
---
# alpha

箱を開き、中身の一覧を返す。
札を配り、配った数を返す。
"""
OTHER = """# beta

札を配り、配った数を返す。
"""


class CheckReview(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.root = self.tmp / "repo"
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        self.env.update(HOME=str(self.tmp), GIT_CONFIG_GLOBAL="/dev/null", GIT_CONFIG_NOSYSTEM="1")
        for path, text in [(SKILL, BODY), ("skills/beta/SKILL.md", OTHER)]:
            (self.root / path).parent.mkdir(parents=True)
            (self.root / path).write_text(text, encoding="utf-8")
        self.git("init", "-q")
        self.git("add", ".")
        self.git("-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-qm", "base")
        self.review = {
            "skill": "alpha", "root": str(self.root), "commit": self.git("rev-parse", "HEAD"), "round": 1,
            "check": {"exit_code": 0, "counts": {"写し": {"new": 0, "known": 0}}, "violations": []},
            "judgments": [{"rule": rule, "verdict": "沿う", "reason": "7 行目に出力がある"} for rule in REVIEWED],
        }
        self.violate("SR-07", severity=3)
        self.violate("SR-10", severity=3, counterpart={"path": "skills/beta/SKILL.md", "line": 3})

    def git(self, *args):
        return subprocess.run(["git", "-C", str(self.root), *args], env=self.env, check=True,
                              stdout=subprocess.PIPE, universal_newlines=True).stdout.strip()

    def judgment(self, rule):
        return next(j for j in self.review["judgments"] if j["rule"] == rule)

    def finding(self, rule):
        return self.judgment(rule)["findings"][0]

    def violate(self, rule, **extra):
        found = dict(severity=2, path=SKILL, line=8, text="札を配り、配った数を返す。", fix="別のスキルに分ける")
        found.update(extra)
        judgment = self.judgment(rule)
        judgment.clear()
        judgment.update(rule=rule, verdict="反する", findings=[found])

    def drop(self, *rules):
        self.review["judgments"] = [j for j in self.review["judgments"] if j["rule"] not in rules]

    def run_text(self, text, *args):
        path = self.tmp / "review.json"
        path.write_text(text, encoding="utf-8")
        return self.run_path(path, *args)

    def run_path(self, path, *args):
        done = subprocess.run([sys.executable, str(SCRIPT), str(path), *args], env=self.env,
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
        self.assertNotIn("Traceback", done.stdout)
        return done.returncode, done.stdout

    def run_review(self, *args):
        return self.run_text(json.dumps(self.review, ensure_ascii=False), *args)

    def assertRefused(self, *words):
        code, out = self.run_review()
        self.assertEqual(code, 1, out)
        for word in words:
            self.assertIn(word, out)
        return out

    # 形がそろっている出力

    def test_complete_review_passes_and_shows_what_must_be_fixed(self):
        code, out = self.run_review()
        self.assertEqual(code, 0, out)
        self.assertIn("SR-07", out)
        self.assertIn("重大度 3", out)
        self.assertNotIn("終わっていない", out)

    def test_every_verdict_is_accepted(self):
        for rule, verdict in [("SR-12", "当てはまらない"), ("SR-02", "確かめられない")]:
            self.judgment(rule)["verdict"] = verdict
        code, out = self.run_review()
        self.assertEqual(code, 0, out)

    def test_part_of_a_long_line_is_accepted_as_the_original_text(self):
        self.finding("SR-07")["text"] = "札を配り、配った数を"
        code, out = self.run_review()
        self.assertEqual(code, 0, out)

    def test_original_text_is_looked_up_in_the_reviewed_commit(self):
        (self.root / SKILL).write_text("あとで書き換えた。\n", encoding="utf-8")
        code, out = self.run_review()
        self.assertEqual(code, 0, out)

    def test_root_can_be_given_when_the_repository_moved(self):
        self.review["root"] = "/nonexistent"
        self.assertEqual(self.run_review()[0], 1)
        code, out = self.run_review("--root", str(self.root))
        self.assertEqual(code, 0, out)

    def test_counterpart_outside_the_repository_is_read_from_the_absolute_path(self):
        outside = self.tmp / "gamma.md"
        outside.write_text("札を配る。\n", encoding="utf-8")
        self.finding("SR-10")["counterpart"] = {"path": str(outside), "line": 1}
        self.assertEqual(self.run_review()[0], 0)
        self.finding("SR-10")["counterpart"] = {"path": "~/gamma.md", "line": 1}
        self.assertEqual(self.run_review()[0], 0)

    # 判定が欠けた出力

    def test_missing_judgments_are_named(self):
        self.drop("SR-02", "SR-17")
        out = self.assertRefused("レビューが終わっていない", "SR-02", "SR-17")
        self.assertNotIn("SR-12", out)

    def test_failed_reviewer_leaves_all_15_missing(self):
        for text in ["", "失敗した", "[]", "{}"]:
            with self.subTest(text=text):
                code, out = self.run_text(text)
                self.assertEqual(code, 1, out)
                self.assertIn("レビューが終わっていない", out)
                self.assertEqual([r for r in REVIEWED if r not in out], [])

    def test_output_that_was_never_written_leaves_all_15_missing(self):
        code, out = self.run_path(self.tmp / "none.json")
        self.assertEqual(code, 1, out)
        self.assertIn("レビューが終わっていない", out)
        self.assertEqual([r for r in REVIEWED if r not in out], [])

    # 根拠の欠けた指摘

    def test_finding_without_a_required_field_is_refused(self):
        whole = copy.deepcopy(self.review)
        for field in ["severity", "path", "line", "text", "fix"]:
            with self.subTest(field=field):
                self.review = copy.deepcopy(whole)
                del self.finding("SR-07")[field]
                self.assertRefused("SR-07")

    def test_severity_is_an_integer_from_1_to_4(self):
        for value in [0, 5, "3", True, 2.5, None]:
            with self.subTest(value=value):
                self.finding("SR-07")["severity"] = value
                self.assertRefused("SR-07", "重大度")

    def test_original_text_must_be_on_the_line(self):
        for change in [{"text": "その行にない文である。"}, {"line": 7}, {"line": 99}, {"line": 0}, {"text": "札"},
                       {"text": " "}, {"path": "skills/alpha/none.md"}, {"path": "../repo/" + SKILL}]:
            with self.subTest(change=change):
                self.violate("SR-07", **change)
                self.assertRefused("SR-07")

    def test_overlap_rules_need_the_counterpart(self):
        whole = copy.deepcopy(self.review)
        for rule in ["SR-03", "SR-10"]:
            for other in [None, {}, {"path": "skills/beta/SKILL.md"}, {"path": "skills/beta/SKILL.md", "line": 99},
                          {"path": "skills/none/SKILL.md", "line": 1}]:
                with self.subTest(rule=rule, other=other):
                    self.review = copy.deepcopy(whole)
                    self.violate(rule, counterpart=other)
                    self.assertRefused(rule, "重なる相手")

    def test_violation_without_findings_is_refused(self):
        for value in [None, [], "8 行目", ["8 行目"]]:
            with self.subTest(value=value):
                self.judgment("SR-07")["findings"] = value
                self.assertRefused("SR-07")

    # 判定の書き方

    def test_unknown_verdict_is_refused(self):
        for value in ["よい", None, ["沿う"]]:
            with self.subTest(value=value):
                self.judgment("SR-05")["verdict"] = value
                self.assertRefused("SR-05")

    def test_other_verdicts_need_a_reason_and_no_findings(self):
        self.judgment("SR-05")["reason"] = " "
        self.assertRefused("SR-05", "理由")
        self.judgment("SR-05").update(reason="ある", findings=[{"severity": 1}])
        self.assertRefused("SR-05")

    def test_duplicate_and_out_of_scope_rules_are_refused(self):
        self.review["judgments"].append(dict(self.judgment("SR-05")))
        self.assertRefused("SR-05")
        self.review["judgments"][-1] = {"rule": "SR-04", "verdict": "沿う", "reason": "ある"}
        self.assertRefused("SR-04")

    # レビューの前提

    def test_third_round_is_refused(self):
        self.review["round"] = 2
        self.assertEqual(self.run_review()[0], 0)
        for value in [3, 0, None, True]:
            with self.subTest(value=value):
                self.review["round"] = value
                self.assertRefused("回数")

    def test_commit_must_exist(self):
        for value in ["0" * 40, "", None, "--help"]:
            with self.subTest(value=value):
                self.review["commit"] = value
                self.assertRefused("コミット")

    def test_check_result_is_required(self):
        for value in [None, {}, {"exit_code": 0}, {"exit_code": 0, "counts": {}, "violations": None}]:
            with self.subTest(value=value):
                self.review["check"] = value
                self.assertRefused("検査")

    def test_check_that_could_not_finish_needs_only_the_reason(self):
        self.review["check"] = {"exit_code": 2}
        self.assertRefused("検査")
        self.review["check"] = {"exit_code": 2, "error": "用語集がない"}
        code, out = self.run_review()
        self.assertEqual(code, 0, out)
        self.assertIn("用語集がない", out)

    def test_unfinished_check_is_written_on_the_first_line(self):
        self.review["check"] = {"exit_code": 2, "head": None, "error": "用語集がない"}
        code, out = self.run_review()
        self.assertEqual(code, 0, out)
        self.assertEqual(out.splitlines()[0], "検査は終わっていない: 用語集がない")
        self.assertEqual(out.count("検査は終わっていない"), 1)
        self.drop("SR-02")
        self.assertEqual(self.assertRefused("SR-02").splitlines()[0], "検査は終わっていない: 用語集がない")

    def test_check_of_another_commit_is_refused(self):
        self.review["check"]["head"] = self.review["commit"]
        code, out = self.run_review()
        self.assertEqual(code, 0, out)
        for value in ["0" * 40, "", 1]:
            with self.subTest(value=value):
                self.review["check"]["head"] = value
                self.assertRefused("検査したコミット")
        self.review["check"] = {"exit_code": 2, "head": "0" * 40, "error": "用語集がない"}
        self.assertRefused("検査したコミット")

    def test_check_violation_cannot_be_judged_as_followed(self):
        self.review["check"].update(exit_code=1, violations=[
            {"kind": "避ける表現", "rule": "SR-14", "skill": "alpha", "path": SKILL, "line": 7},
            {"kind": "参照先", "rule": "SR-04", "skill": "alpha", "path": SKILL, "line": 7}])
        out = self.assertRefused("SR-14", "検査")
        self.assertNotIn("SR-04", out)
        self.violate("SR-14")
        code, out = self.run_review()
        self.assertEqual(code, 0, out)


if __name__ == "__main__":
    unittest.main()
