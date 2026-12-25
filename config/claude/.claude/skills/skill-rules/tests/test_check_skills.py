#!/usr/bin/env python3
"""check_skills.py の試験である。標準ライブラリの unittest と git だけで動く。

実行: python3 config/claude/.claude/skills/skill-rules/tests/test_check_skills.py

見本のリポジトリ・用語集・正本の表は、試験が一時のディレクトリに作る合成のものである。
子のプロセスの環境も試験が作り、HOME は一時のディレクトリを指す。
"""
import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
CLAUDE = SKILL.parents[1]
CHECK = SKILL / "scripts" / "check_skills.py"
TERMS = SKILL.parent / "glossary" / "scripts" / "check_terms.py"
ROOT = "config/claude/.claude"

ALPHA = """---
name: alpha
description: >-
  箱を開く。「窓口役を呼んで」と言われたときに使う。
---
# alpha

## 手順

窓口役に声をかける。
`references/gone.md` を読む。
`references/box.md` の「箱の色」を読む。
"""
BETA = """---
name: beta
description: 札を配るときに使う。
---
# beta

## 渡し先

受付係に渡す。

## 札の扱い

赤い札は二枚まで。
"""
BOX = "# 箱\n\n## 箱の色\n\n青と赤がある。\n"
DELTA = "---\nname: delta\ndescription: 外部の見本。\n---\n窓口役。\n`references/none.md` を読む。\n"
GLOSSARY = """# 用語集

| 用語 | 定義 | 避ける表現 |
|---|---|---|
| 受付係 | 札を受け取る人 | 窓口役 |
"""
GUIDE = """# 箱の説明

## 開け方

**太字の題** を持つ段落。

| 項目 | 値 |
|---|---|
| 表の題 | 1 |

## `記号` *入り*の題
"""
CLAUDE_MD = "# 決まり\n\n## 箱と札\n\n青い箱は毎朝ひらく。\n赤い札は二枚まで。\n"
TABLE = (
    "# 見本の表\n"
    "T-01\t青い箱は毎朝ひらく\t~/.claude/CLAUDE.md\t-\n"
    "T-02\t赤い札は二枚まで\t~/.claude/CLAUDE.md\tbeta:札の扱い\n"
)
PRIVATE = "P-01\t銀の鍵は棚の三段目\t~/CLAUDE.md\t-\n"
EXTERNAL = "# 見本の一覧\ndelta\t外部の見本\n"
TABLE_PATH = "skills/skill-rules/references/copies.tsv"
EXTERNAL_PATH = "skills/skill-rules/references/external-skills.tsv"

BASE_FILES = {
    "skills/alpha/SKILL.md": ALPHA,
    "skills/alpha/references/box.md": BOX,
    "skills/beta/SKILL.md": BETA,
    "skills/delta/SKILL.md": DELTA,
    TABLE_PATH: TABLE,
    EXTERNAL_PATH: EXTERNAL,
    "guides/glossary.md": GLOSSARY,
    "guides/box.md": GUIDE,
    "CLAUDE.md": CLAUDE_MD,
    "/README.md": "# 見本\n",
}

ENV = {
    "PATH": os.environ["PATH"],
    "LC_ALL": "C",
    "GIT_CONFIG_GLOBAL": "/dev/null",
    "GIT_CONFIG_NOSYSTEM": "1",
    "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.com",
    "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.com",
}


def git(cwd, *args):
    done = subprocess.run(["git", "-C", str(cwd), *args], env=ENV, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, check=True)
    return done.stdout.decode("utf-8").strip()


def write(repo, files):
    """files の名前は .claude からの相対で、/ で始まればリポジトリの直下からの相対である。None は削除。"""
    for name, content in files.items():
        path = Path(repo) / (name[1:] if name.startswith("/") else ROOT + "/" + name)
        if content is None:
            shutil.rmtree(path) if path.is_dir() else path.unlink()
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content if isinstance(content, bytes) else content.encode("utf-8"))


def commit(repo, message="変更"):
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", message)


class Sample(unittest.TestCase):
    """見本の origin・clone・2 種類の HOME・検査の写しを、試験ごとに新しく用意する。"""

    @classmethod
    def setUpClass(cls):
        cls.template = tempfile.mkdtemp(prefix="skill-rules-template-")
        cls.addClassCleanup(shutil.rmtree, cls.template)
        top = Path(cls.template)
        seed = top / "seed"
        seed.mkdir()
        git(seed, "init", "-q", "-b", "master")
        write(seed, BASE_FILES)
        commit(seed, "基点")
        git(top, "clone", "-q", "--bare", "seed", "cards.git")
        git(top, "clone", "-q", "cards.git", "repo")
        git(top, "clone", "-q", "cards.git", "placed")
        shutil.rmtree(seed)

    def setUp(self):
        self.work = Path(tempfile.mkdtemp(prefix="skill-rules-work-"))
        self.addCleanup(shutil.rmtree, self.work)
        for name in ("repo", "placed", "cards.git"):
            shutil.copytree(os.path.join(self.template, name), self.work / name, symlinks=True)
        self.repo = self.work / "repo"
        git(self.repo, "remote", "set-url", "origin", str(self.work / "cards.git"))
        self.tool = self.work / "tool" / "skills"
        for source, target in ((CHECK, "skill-rules/scripts"), (TERMS, "glossary/scripts")):
            (self.tool / target).mkdir(parents=True)
            shutil.copy(source, self.tool / target)
        self.references = self.tool / "skill-rules" / "references"
        self.references.mkdir()
        (self.references / "copies.tsv").write_text(TABLE, encoding="utf-8")
        (self.references / "external-skills.tsv").write_text(EXTERNAL, encoding="utf-8")
        self.tmp = self.work / "tmp"
        self.tmp.mkdir()
        self.home_a = self.work / "home-a"
        self.home_a.mkdir()
        self.home_b = self.work / "home-b"
        self.placed = self.home_b / ".claude" / "skills"
        self.placed.mkdir(parents=True)
        source = self.work / "placed" / ROOT
        for name in ("guides", "CLAUDE.md"):
            (self.home_b / ".claude" / name).symlink_to(source / name)
        for name in ("alpha", "beta", "delta"):
            (self.placed / name).symlink_to(source / "skills" / name)
        (self.home_b / "CLAUDE.md").write_text("# 手元\n\n## 棚\n\n銀の鍵は棚の三段目。\n", encoding="utf-8")

    def branch(self, files, name="feat/x", start="origin/master"):
        git(self.repo, "checkout", "-q", "-B", name, start)
        write(self.repo, files)
        commit(self.repo)

    def rebase_sample(self, files):
        """基点の側に files を足す。origin/master だけを進める。"""
        git(self.repo, "checkout", "-q", "-B", "master", "origin/master")
        write(self.repo, files)
        commit(self.repo, "基点の変更")
        git(self.repo, "push", "-q", "origin", "master")

    def run_raw(self, *args, home=None, env=None):
        environment = dict(ENV, HOME=str(home or self.home_b), TMPDIR=str(self.tmp), **(env or {}))
        return subprocess.run(
            [sys.executable, str(self.tool / "skill-rules/scripts/check_skills.py"), *map(str, args)],
            env=environment, stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=str(self.work))

    def run_json(self, args, code, home):
        done = self.run_raw(*args, "--json", home=home)
        self.assertEqual(done.returncode, code, (done.stdout + done.stderr).decode("utf-8"))
        return json.loads(done.stdout.decode("utf-8"))

    def check(self, code, *args, home=None, base="origin/master"):
        return self.run_json(["--repo", self.repo, "--base", base, *args], code, home)

    def installed(self, home=None):
        return self.run_json(["--installed"], 0, home)

    def places(self, out, kind, status="new"):
        self.assertEqual({"new", "known"} >= {v["status"] for v in out["violations"]}, True)
        return ["%s:%d" % (v["path"].split("skills/", 1)[-1], v["line"])
                for v in out["violations"] if v["kind"] == kind and v["status"] == status]

    def assert_new(self, out, kind, expected):
        """kind の新しい違反が expected だけで、ほかの種類の新しい違反がないことを確かめる。"""
        self.assertEqual(self.places(out, kind), expected)
        self.assertEqual({k: c["new"] for k, c in out["counts"].items() if c["new"]},
                         {kind: len(expected)} if expected else {})

    def both_homes(self):
        return self.home_a, self.home_b


class ReferenceTest(Sample):
    def test_missing(self):
        cases = [
            ("ref-link-file", "[箱](../alpha/references/none.md) を読む。", {}),
            ("ref-link-heading", "[箱](../alpha/references/box.md#ない題) を読む。", {}),
            ("ref-claude-path", "`~/.claude/guides/none.md` を読む。", {}),
            ("ref-own-dir", "`references/none.md` を読む。", {"skills/beta/references/card.md": "# 札\n"}),
            ("ref-section", "`~/.claude/guides/box.md` の「ない題」を読む。", {}),
            ("ref-section-skill", "alpha の「ない題」に渡す。", {}),
            ("ref-section-skill-word", "`alpha` スキルの「ない題」に渡す。", {}),
            ("ref-section-link", "[箱](../alpha/references/box.md) の「ない題」を読む。", {}),
            ("ref-skill-file", "`~/.claude/skills/alpha/references/none.md` を読む。", {}),
        ]
        # 1 件ずつ検査を実行すると時間がかかるため、空行で区切って 1 つの文書に並べ、行の番号で見分ける
        files, places = {"skills/beta/SKILL.md": BETA}, []
        for name, line, extra in cases:
            places.append("beta/SKILL.md:%d" % (files["skills/beta/SKILL.md"].count("\n") + 1))
            files["skills/beta/SKILL.md"] += line + "\n\n"
            files.update(extra)
        self.branch(files)
        for home in self.both_homes():
            with self.subTest(home=home.name):
                out = self.check(1, home=home)
                self.assert_new(out, "参照先", places)
                self.assertEqual(out["unknown"], {})

    def test_correct(self):
        code = "```text\n`references/none.md` を読む。\n[箱](none.md)\n```"
        cases = [
            ("ref-ok-forms", "[箱](../alpha/references/box.md#箱の色) を読む。"),
            ("ref-ok-forms", "`~/.claude/guides/box.md` の「開け方」を読む。"),
            ("ref-ok-forms", "alpha の「手順」に渡す。"),
            ("ref-ok-forms", "`alpha` スキルを使う。"),
            ("ref-ok-forms", "`alpha` スキルの「手順」に渡す。"),
            ("ref-ok-neighbor", "alpha の `references/box.md` を読む。"),
            ("ref-ok-neighbor", "alpha を使う。\n先に `references/box.md` を読む。"),
            ("ref-ok-title", "`~/.claude/guides/box.md` の「太字の題」を読む。"),
            ("ref-ok-title", "`~/.claude/guides/box.md` の「表の題」を読む。"),
            ("ref-ok-title", "`~/.claude/guides/box.md` の「記号 入りの題」を読む。"),
            ("ref-ok-added", "`~/.claude/guides/new.md` を読む。"),
            ("ref-ok-skip", "`references/<名前>.md` と `scripts/{名前}.py` を書く。"),
            ("ref-ok-skip", "`docs/none.md` を書く。"),
            ("ref-ok-skip", "[外](https://example.com/none.md) と [中](#ない題) を読む。"),
            ("ref-ok-skip", "`[箱](none.md)` と `alpha の「ない題」` は書き方の例である。"),
            ("ref-ok-skip", code),
        ]
        # 1 件ずつ検査を実行すると時間がかかるため、空行で区切って 1 つの文書に並べる。違反があれば、行の番号が出る
        body = "".join(line + "\n\n" for _, line in cases)
        self.branch({"skills/beta/SKILL.md": BETA + body, "guides/new.md": "# 新しい文書\n"})
        for home in self.both_homes():
            with self.subTest(home=home.name):
                out = self.check(0, home=home)
                self.assert_new(out, "参照先", [])
                self.assertEqual(out["unknown_items"], [])

    def test_deleted(self):
        gamma = {"skills/gamma/SKILL.md": "---\nname: gamma\n---\n# gamma\n\n紙を折る。\n"}
        path = "`~/.claude/guides/box.md` を読む。"
        title = "`~/.claude/guides/box.md` の「開け方」を読む。"
        renamed = {"skills/gamma": None, "skills/gamma2/SKILL.md": gamma["skills/gamma/SKILL.md"]}
        cases = [
            ("文書の削除", path, {"guides/box.md": None}),
            ("節の改名", title, {"guides/box.md": GUIDE.replace("開け方", "開く")}),
            ("スキルの削除", "`gamma` スキルを使う。", {"skills/gamma": None}),
            ("スキルの改名", "`gamma` スキルを使う。", renamed),
        ]
        start = git(self.repo, "rev-parse", "origin/master")
        for name, line, change in cases:
            git(self.repo, "push", "-q", "-f", "origin", start + ":master")
            self.rebase_sample(dict(gamma, **{"skills/beta/SKILL.md": BETA + line + "\n"}))
            git(self.work / "placed", "pull", "-q", "--no-rebase", "-X", "theirs", "origin", "master")
            if not (self.placed / "gamma").is_symlink():
                (self.placed / "gamma").symlink_to(self.work / "placed" / ROOT / "skills/gamma")
            self.branch(change)
            for home in self.both_homes():
                with self.subTest("ref-deleted " + name, home=home.name):
                    self.assert_new(self.check(1, home=home), "参照先", ["beta/SKILL.md:14"])

    def test_unknown(self):
        (self.home_b / ".claude/local-state.json").write_text("{}", encoding="utf-8")
        os.unlink(self.home_b / ".claude/local-state.json")
        cases = [
            ("`omega` スキルを使う。", self.home_a, "配置先のない環境での、ほかのリポジトリのスキル"),
            ("`omega` スキルを使う。", self.home_b, "リポジトリにも配置先にもないスキル"),
            ("`~/CLAUDE.md` の「棚」に従う。", self.home_a, "配置先のない環境での ~/CLAUDE.md"),
            ("`~/.claude/local-state.json` を読む。", self.home_b, "どのリポジトリも実体を持たないファイル"),
            ("`templates/none.md` を書く。", self.home_b, "自分のスキルに同じ名前のディレクトリがない"),
        ]
        for line, home, reason in cases:
            with self.subTest("ref-unknown", line=line):
                self.branch({"skills/beta/SKILL.md": BETA + line + "\n"})
                out = self.check(0, home=home)
                self.assert_new(out, "参照先", [])
                self.assertEqual(out["unknown"], {reason: 1})
                self.assertEqual(out["unknown_items"], [
                    {"skill": "beta", "path": ROOT + "/skills/beta/SKILL.md", "line": 14,
                     "text": re.search(r"`(.+?)`", line).group(1), "reason": reason}])

    def test_path_of_an_owner_out_of_sight(self):
        # 持ち主の名前がパスの直前にあり、それが見えないスキルかほかの道具なら、自分のディレクトリでは判定しない
        card = {"skills/beta/references/card.md": "# 札\n"}
        for line in ("omega の `references/none.md` を読む。", "`omega` の `references/none.md` を読む。"):
            self.branch(dict(card, **{"skills/beta/SKILL.md": BETA + line + "\n"}))
            for home, reason in ((self.home_a, "配置先のない環境での、ほかのリポジトリのスキル"),
                                 (self.home_b, "リポジトリにも配置先にもないスキル")):
                with self.subTest(line, home=home.name):
                    self.assertEqual(self.check(0, home=home)["unknown"], {reason: 1})
        for line in ("alpha の `references/none.md` を読む。", "omega と `references/none.md` を読む。"):
            with self.subTest(line):
                self.branch(dict(card, **{"skills/beta/SKILL.md": BETA + line + "\n"}))
                self.assert_new(self.check(1), "参照先", ["beta/SKILL.md:14"])

    def test_home_document(self):
        self.branch({"skills/beta/SKILL.md": BETA + "`~/CLAUDE.md` の「ない題」に従う。\n"})
        out = self.check(1)
        self.assert_new(out, "参照先", ["beta/SKILL.md:14"])
        self.assertEqual(out["unknown"], {})

    def test_removed_directory_is_a_violation(self):
        # 自分のディレクトリが基点にあれば、変更がその全部を削除しても違反である
        self.rebase_sample({"skills/beta/SKILL.md": BETA + "`references/card.md` を読む。\n",
                            "skills/beta/references/card.md": "# 札\n"})
        self.branch({"skills/beta/references": None})
        self.assert_new(self.check(1), "参照先", ["beta/SKILL.md:14"])


class CopyTest(Sample):
    def beta(self, *lines):
        self.branch({"skills/beta/SKILL.md": BETA + "\n".join(lines) + "\n"})

    def test_found(self):
        for name, lines in (("copy-plain", ["青い箱は毎朝ひらく。"]),
                            ("copy-wrapped", ["青い箱は毎", "朝 ひらく。"])):
            with self.subTest(name):
                self.beta(*lines)
                out = self.check(1)
                self.assert_new(out, "写し", ["beta/SKILL.md:14"])
                found = [v for v in out["violations"] if v["kind"] == "写し"][0]
                self.assertEqual((found["rule"], found["text"], found["source"], found["private"]),
                                 ("SR-03", "青い箱は毎朝ひらく", "~/.claude/CLAUDE.md", False))
                self.assertTrue(found["fix"])

    def test_allowed(self):
        cases = [
            ("copy-ok-cited", BETA + "青い箱は毎朝ひらく(`~/.claude/CLAUDE.md`)。\n"),
            ("copy-ok-cited", BETA + "正本は CLAUDE.md である。\n青い箱は毎朝ひらく。\n"),
            ("copy-ok-excluded", BETA + "赤い札は二枚まで。\n"),
        ]
        for name, content in cases:
            with self.subTest(name):
                self.branch({"skills/beta/SKILL.md": content})
                self.assert_new(self.check(0), "写し", [])

    def test_excluded_only_in_the_section(self):
        self.beta("", "## 別の節", "", "赤い札は二枚まで。")
        self.assert_new(self.check(1), "写し", ["beta/SKILL.md:17"])

    def test_stale_row(self):
        changed = CLAUDE_MD.replace("毎朝", "毎晩")
        self.branch({"CLAUDE.md": changed})
        out = self.check(1)
        self.assertEqual(self.places(out, "正本にない行"), ["skill-rules/references/copies.tsv:2"])
        self.assertEqual(out["counts"]["写し"], {"new": 0, "known": 0})
        self.assertEqual(out["stale_rows"], 0)  # 違反に数えたものは、ここに入れない
        out = self.check(0, "--skill", "beta")
        self.assertEqual(out["counts"]["正本にない行"], {"new": 0, "known": 0})
        self.assertEqual(out["stale_rows"], 1)
        self.assertIn("1 件", [s["reason"] for s in out["skipped"] if s["check"] == "正本にない行"][0])
        self.branch({"CLAUDE.md": changed, TABLE_PATH: TABLE.replace("毎朝", "毎晩")})
        self.assert_new(self.check(0), "正本にない行", [])

    def test_stale_row_is_not_matched(self):
        self.branch({"CLAUDE.md": CLAUDE_MD.replace("毎朝", "毎晩"),
                     "skills/beta/SKILL.md": BETA + "青い箱は毎朝ひらく。\n"})
        self.assertEqual(self.check(1)["counts"]["写し"], {"new": 0, "known": 0})

    def test_stale_row_outside_the_repository(self):
        # 表が検査するリポジトリになければ、件数だけを出力する
        self.rebase_sample({"skills/skill-rules": None, "CLAUDE.md": CLAUDE_MD.replace("毎朝", "毎晩")})
        self.branch({"/README.md": "# 直した\n"})
        out = self.check(0)
        self.assertEqual(out["counts"]["正本にない行"], {"new": 0, "known": 0})
        self.assertIn("1 件", [s["reason"] for s in out["skipped"] if s["check"] == "正本にない行"][0])

    def private_table(self, home):
        path = home / ".config/skill-rules/copies-private.tsv"
        path.parent.mkdir(parents=True)
        path.write_text(PRIVATE, encoding="utf-8")
        return path

    def test_private(self):
        self.private_table(self.home_b)
        self.beta("銀の鍵は棚の三段目。")
        out = self.check(1)
        self.assert_new(out, "写し", ["beta/SKILL.md:14"])
        self.assertEqual(out["tables"], ["public", "private"])
        found = [v for v in out["violations"] if v["kind"] == "写し"][0]
        self.assertTrue(found["private"])
        self.assertIn("非公開の文書の文である。公開の場所に写さない", found["fix"])
        text = self.run_raw("--repo", self.repo, "--base", "origin/master").stdout.decode("utf-8")
        self.assertIn("非公開の表を含む", text)

    def test_no_source(self):
        self.private_table(self.home_a)
        self.beta("銀の鍵は棚の三段目。")
        out = self.check(1, home=self.home_a)
        self.assert_new(out, "写し", ["beta/SKILL.md:14"])
        self.assertEqual(out["source_unverified_rows"], 1)

    def test_private_table_is_missing_or_broken(self):
        self.beta("青い箱は毎朝ひらく。", "銀の鍵は棚の三段目。")
        path = self.private_table(self.home_b)
        for name in ("切れたリンク", "書式の誤り", "ない"):
            with self.subTest("copy-ok-no-private", state=name):
                path.unlink()
                if name == "切れたリンク":
                    path.symlink_to(self.work / "nowhere.tsv")
                if name == "書式の誤り":
                    path.write_text("P-01\t列が足りない\n", encoding="utf-8")
                out = self.check(1)
                self.assert_new(out, "写し", ["beta/SKILL.md:14"])
                self.assertEqual(out["tables"], ["public"])
                self.assertTrue([s for s in out["skipped"] if s["check"] == "写し(非公開の表)"])
                text = self.run_raw("--repo", self.repo, "--base", "origin/master").stdout.decode("utf-8")
                self.assertIn("公開の表だけ", text)


class TermTest(Sample):
    def test_body_and_references(self):
        described = BETA.replace("description: 札を配るときに使う。",
                                 "description: >-\n  札を配る。\n  「窓口役を呼んで」で使う。")
        self.branch({
            "skills/beta/SKILL.md": described + "窓口役が札を配る。\n",
            "skills/beta/references/card.md": "# 札\n\n窓口役の札。\n\n`窓口役` とは書かない。\n",
            "skills/beta/evals/run-1.md": "窓口役を呼んだ。\n",
            "skills/beta/improvement-log.md": "窓口役を呼んだ。\n",
        })
        out = self.check(1)
        self.assertEqual(sorted(self.places(out, "避ける表現")),
                         ["beta/SKILL.md:16", "beta/references/card.md:3"])
        self.assertEqual({(v["rule"], v["text"]) for v in out["violations"] if v["skill"] == "beta"},
                         {("SR-14", "窓口役")})
        for violation in out["violations"]:
            if violation["skill"] == "beta":
                self.assertIn("受付係", violation["source"])
                self.assertIn("用語集の語と別の対象を指すなら、別の語にする", violation["fix"])

    def test_not_a_violation(self):
        described = BETA.replace("札を配るときに使う。", "「窓口役を呼んで」で使う。")
        cases = [
            ("term-ok-description", {"skills/beta/SKILL.md": described}),
            ("term-ok-code", {"skills/beta/SKILL.md": BETA + "`窓口役` とは書かない。\n"}),
            ("term-ok-records", {"skills/beta/evals/run-1.md": "窓口役を呼んだ。\n",
                                 "skills/beta/improvement-log.md": "窓口役を呼んだ。\n"}),
        ]
        for name, files in cases:
            with self.subTest(name):
                self.branch(files)
                self.assert_new(self.check(0), "避ける表現", [])

    def test_uses_check_terms_with_the_glossary_of_the_repository(self):
        script = self.tool / "glossary/scripts/check_terms.py"
        real = script.with_name("real.py")
        script.rename(real)
        log = self.work / "terms-args"
        script.write_text(
            "import os, sys\n"
            "g = sys.argv[sys.argv.index('--glossary') + 1]\n"
            "open(%r, 'a', encoding='utf-8').write(open(g, encoding='utf-8').read())\n"
            "os.execv(sys.executable, [sys.executable, %r] + sys.argv[1:])\n" % (str(log), str(real)),
            encoding="utf-8")
        self.branch({"skills/beta/SKILL.md": BETA + "窓口役が札を配る。\n"})
        self.assert_new(self.check(1), "避ける表現", ["beta/SKILL.md:14"])
        self.assertIn(GLOSSARY, log.read_text(encoding="utf-8"))


class GitOutsideTest(Sample):
    def place(self, name):
        text = "---\nname: theta\n---\n# theta\n"
        link = self.placed / "theta"
        if name == "git-not-link":
            link.mkdir()
            (link / "SKILL.md").write_text(text, encoding="utf-8")
            return
        target = self.work / ("plain" if name == "git-outside" else "placed/more") / "theta"
        target.mkdir(parents=True)
        (target / "SKILL.md").write_text(text, encoding="utf-8")
        if name == "git-ok-tracked":
            commit(self.work / "placed")
        link.symlink_to(target)

    def outside(self, name, count):
        self.place(name)
        out = self.installed()
        found = [v for v in out["violations"] if v["kind"] == "git の外"]
        self.assertEqual([(v["skill"], v["text"], v["rule"]) for v in found], [("theta", "theta", "SR-01")] * count)
        self.assertEqual(out["counts"]["git の外"]["known"], count)

    def test_git_outside(self):
        self.outside("git-outside", 1)

    def test_git_not_link(self):
        self.outside("git-not-link", 1)

    def test_git_untracked(self):
        self.outside("git-untracked", 1)

    def test_git_ok_tracked(self):
        self.outside("git-ok-tracked", 0)

    def test_not_run_against_a_base(self):
        self.place("git-outside")
        self.branch({"/README.md": "# 直した\n"})
        out = self.check(0)
        self.assertEqual(out["counts"]["git の外"], {"new": 0, "known": 0})
        self.assertIn("git の外", [s["check"] for s in out["skipped"]])


class ScopeTest(Sample):
    def test_non_utf8(self):
        self.branch({"skills/beta/references/bad.md": b"\x82\xa0\x82\xa2",
                     "skills/beta/SKILL.md": BETA + "窓口役が札を配る。\n"})
        out = self.check(1)
        self.assert_new(out, "避ける表現", ["beta/SKILL.md:14"])
        self.assertEqual(out["unreadable"], [ROOT + "/skills/beta/references/bad.md"])

    def test_external_nested_and_records(self):
        line = "窓口役を呼ぶ。\n"
        self.branch({
            "skills/delta/SKILL.md": DELTA + line,
            "skills/alpha/tests/sample/SKILL.md": line,
            "/vendor/tool/skills/epsilon/SKILL.md": line,
            "skills/alpha/vendor/tool/SKILL.md": line,
            "skills/alpha/evals/run-1.md": line,
            "skills/alpha/improvement-log.md": line,
            "skills/alpha/fixtures/case.md": line,
        })
        out = self.check(0)
        self.assertEqual((out["skills"], out["files"], out["excluded_external"]), (2, 3, 1))
        self.assertEqual(sum(c["new"] for c in out["counts"].values()), 0)
        self.branch({"skills/alpha/references/box.md": BOX + line})
        self.assertIn("alpha/references/box.md:6", self.places(self.check(1), "避ける表現"))

    def test_no_skills(self):
        shutil.rmtree(self.placed)
        self.placed.mkdir()
        out = self.installed()
        self.assertEqual((out["skills"], out["files"], out["violations"]), (0, 0, []))

    def test_selected_skill(self):
        self.branch({"skills/beta/SKILL.md": BETA + "窓口役が札を配る。\n"})
        out = self.check(0, "--skill", "alpha")
        self.assertEqual((out["skills"], {v["skill"] for v in out["violations"]}), (1, {"alpha"}))
        self.assertEqual(self.check(1, "--skill", "alpha", "--skill", "beta")["skills"], 2)
        self.assertIn("nobody", self.check(2, "--skill", "nobody")["error"])

    def test_changed_skills(self):
        bad = BETA + "窓口役が札を配る。\n"
        cases = [
            ("変更", {"skills/beta/SKILL.md": bad}, 1, ["beta"], 1),
            ("道具だけの変更", {"skills/beta/scripts/a.py": "pass\n"}, 0, ["beta"], 1),
            ("削除", {"skills/beta": None}, 0, ["beta"], 0),
            ("改名", {"skills/beta": None, "skills/beta2/SKILL.md": BETA.replace("赤い札", "青い札")}, 0, ["beta", "beta2"], 1),
            ("外部のスキル", {"skills/delta/SKILL.md": DELTA + "箱。\n"}, 0, ["delta"], 0),
            ("見本のスキル", {"skills/alpha/tests/sample/SKILL.md": bad}, 0, ["alpha"], 1),
        ]
        for name, files, code, changed, count in cases:
            with self.subTest(name):
                self.branch(files)
                out = self.check(code, "--changed")
                self.assertEqual((out["changed"], out["skills"]), (changed, count))
                self.assertLessEqual({v["skill"] for v in out["violations"]}, set(changed))
        self.assertIsNone(self.check(0)["changed"])

    def test_no_skill_was_changed(self):
        # 用語集が壊れていても 0 で終わるのは、内容を取り出す前に終わるためである
        self.branch({"guides/glossary.md": "# 用語集\n", "/tests/sample/SKILL.md": BETA})
        out = self.check(0, "--changed")
        self.assertEqual((out["changed"], out["skills"], out["files"], out["violations"]), ([], 0, 0, []))
        self.assertEqual(out["base"], git(self.repo, "rev-parse", "origin/master"))
        self.assertIn("変えたスキルがない", [s["reason"] for s in out["skipped"]])
        text = self.run_raw("--repo", self.repo, "--base", "origin/master", "--changed").stdout.decode("utf-8")
        self.assertIn("調べたスキル: 0", text)
        self.assertIn("変えたスキルがない", text)

    def test_changed_with_other_arguments(self):
        for args in (["--repo", self.repo, "--base", "origin/master", "--changed", "--skill", "beta"],
                     ["--installed", "--changed"]):
            with self.subTest(args=args[-2:]):
                done = self.run_raw(*args)
                self.assertEqual((done.returncode, done.stdout), (2, b""))
                self.assertIn(b"--changed", done.stderr)

    def test_installed(self):
        other = self.work / "other"
        write(other, {"/zeta/SKILL.md": "---\nname: zeta\n---\n青い箱は毎朝ひらく。\n"})
        git(other, "init", "-q")
        commit(other)
        (self.placed / "zeta").symlink_to(other / "zeta")
        (self.placed / "theta").mkdir()
        (self.placed / "theta/SKILL.md").write_text("# theta\n", encoding="utf-8")
        out = self.installed()
        self.assertEqual((out["mode"], out["base"], out["head"]), ("installed", None, None))
        self.assertEqual((out["skills"], out["excluded_external"]), (4, 1))
        self.assertEqual({(v["kind"], v["rule"], v["skill"], v["text"], v["status"]) for v in out["violations"]}, {
            ("避ける表現", "SR-14", "alpha", "窓口役", "known"),
            ("参照先", "SR-04", "alpha", "references/gone.md", "known"),
            ("写し", "SR-03", "zeta", "青い箱は毎朝ひらく", "known"),
            ("git の外", "SR-01", "theta", "theta", "known")})
        self.assertEqual(len(out["violations"]), 4)
        self.assertTrue(all(os.path.isabs(v["path"]) for v in out["violations"]))
        text = self.run_raw("--installed").stdout.decode("utf-8")
        self.assertIn("基点なし", text)
        self.assertNotIn("新しい違反", text)


class BaseTest(Sample):
    def known_only(self, out, known=2):
        self.assertEqual(sum(c["new"] for c in out["counts"].values()), 0)
        self.assertEqual(sum(c["known"] for c in out["counts"].values()), known)

    def test_moved_text_is_known(self):
        head, steps = ALPHA.split("## 手順\n", 1)
        renamed = ALPHA.replace("name: alpha", "name: alpha2")
        cases = [
            ("行を足す", {"skills/alpha/SKILL.md": ALPHA.replace("# alpha\n", "# alpha\n" + "箱を閉じる。\n" * 20)}),
            ("節を移す", {"skills/alpha/SKILL.md": head + "`references/steps.md` を読む。\n",
                       "skills/alpha/references/steps.md": "## 手順\n" + steps}),
            ("改名", {"skills/alpha": None, "skills/alpha2/SKILL.md": renamed, "skills/alpha2/references/box.md": BOX}),
            ("移動", {"skills/alpha": None, "/config/claude/.claude/skills2/alpha/SKILL.md": ALPHA,
                    "/config/claude/.claude/skills2/alpha/references/box.md": BOX}),
        ]
        for name, files in cases:
            with self.subTest(name):
                self.branch(files)
                self.known_only(self.check(0))

    def test_introduction(self):
        for missing in ([TABLE_PATH], [EXTERNAL_PATH], ["guides/glossary.md"],
                        [TABLE_PATH, EXTERNAL_PATH, "guides/glossary.md"]):
            with self.subTest(missing=missing):
                self.rebase_sample({name: None for name in missing})
                self.branch({name: BASE_FILES[name] for name in missing})
                self.known_only(self.check(0, home=self.home_a))
                self.rebase_sample({name: BASE_FILES[name] for name in missing})

    def test_uncommitted(self):
        self.branch({"/README.md": "# 直した\n"})
        write(self.repo, {"skills/beta/SKILL.md": BETA + "窓口役が札を配る。\n"})
        self.known_only(self.check(0))

    def test_same_text_again(self):
        self.branch({"skills/alpha/references/box.md": BOX + "窓口役の箱。\n"})
        out = self.check(1)
        self.assertEqual(sorted(self.places(out, "避ける表現")), ["alpha/SKILL.md:10", "alpha/references/box.md:6"])
        self.assertEqual({v["group_added"] for v in out["violations"] if v["kind"] == "避ける表現"}, {1})
        self.assertEqual(out["counts"]["避ける表現"], {"new": 1, "known": 1})
        self.assertEqual(self.places(out, "参照先", "known"), ["alpha/SKILL.md:11"])

    def test_added_rule_makes_old_text_new(self):
        line = "札配りが札を配る。\n緑の紙は箱に入れる。\n"
        self.rebase_sample({"skills/beta/SKILL.md": BETA + line})
        cases = [
            ("避ける表現", 14, {"guides/glossary.md": GLOSSARY.replace("窓口役", "窓口役、札配り")}),
            ("写し", 15, {"CLAUDE.md": CLAUDE_MD + "緑の紙は箱に入れる。\n",
                        TABLE_PATH: TABLE + "T-03\t緑の紙は箱に入れる\t~/.claude/CLAUDE.md\t-\n"}),
        ]
        for kind, number, files in cases:
            with self.subTest(kind):
                self.branch(files)
                self.assert_new(self.check(1), kind, ["beta/SKILL.md:%d" % number])

    def test_default_branch_is_main_and_head(self):
        git(self.repo, "push", "-q", "origin", "origin/master:refs/heads/main")
        git(self.work / "cards.git", "symbolic-ref", "HEAD", "refs/heads/main")
        git(self.repo, "push", "-q", "origin", ":master")
        self.assertNotIn("origin/master", git(self.repo, "branch", "-r"))
        self.branch({"skills/beta/SKILL.md": BETA + "窓口役が札を配る。\n"}, start="origin/main")
        out = self.check(1, base="origin/main")
        self.assertEqual(out["base"], git(self.repo, "merge-base", "origin/main", "HEAD"))
        self.assertEqual(out["head"], git(self.repo, "rev-parse", "HEAD"))
        git(self.repo, "checkout", "-q", "--detach", "origin/main")
        self.check(0, base="origin/main")
        self.check(1, "--head", "feat/x", base="origin/main")

    def state(self):
        index = hashlib.sha256((self.repo / ".git/index").read_bytes()).hexdigest()
        return (index, git(self.repo, "status", "--porcelain"), git(self.repo, "rev-parse", "HEAD"),
                git(self.repo, "branch", "-a"), git(self.repo, "config", "--list", "--local"))

    def test_nothing_is_changed_or_left(self):
        self.branch({"skills/beta/SKILL.md": BETA + "窓口役が札を配る。\n"})
        write(self.repo, {"/staged.md": "a\n"})
        git(self.repo, "add", "-A")
        write(self.repo, {"/README.md": "# 途中\n", "/untracked.md": "b\n"})
        before = self.state()
        self.check(1)
        self.assertEqual(self.state(), before)
        self.assertEqual(os.listdir(self.tmp), [])

    def test_two_at_once(self):
        self.branch({"skills/beta/SKILL.md": BETA + "窓口役が札を配る。\n"})
        command = [sys.executable, str(self.tool / "skill-rules/scripts/check_skills.py"),
                   "--repo", str(self.repo), "--base", "origin/master"]
        env = dict(ENV, HOME=str(self.home_b), TMPDIR=str(self.tmp))
        alone = subprocess.run(command, env=env, stdout=subprocess.PIPE)
        pair = [subprocess.Popen(command, env=env, stdout=subprocess.PIPE) for _ in range(2)]
        outputs = [p.communicate()[0] for p in pair]
        self.assertEqual([p.returncode for p in pair] + [alone.returncode], [1, 1, 1])
        self.assertEqual(outputs, [alone.stdout] * 2)


class OutputTest(Sample):
    def test_text(self):
        self.branch({"skills/alpha/SKILL.md": ALPHA.replace("窓口役に声", "`omega` スキルを使う。\n窓口役に声")})
        done = self.run_raw("--repo", self.repo, "--base", "origin/master")
        text = done.stdout.decode("utf-8")
        self.assertEqual(done.returncode, 0, text)
        for part in (git(self.repo, "merge-base", "origin/master", "HEAD"), "調べたスキル: 2", "ファイル: 3",
                     "新しい違反 0 件", "既知の違反 2 件", "確かめられないもの 1 件", "git の外", "公開の表だけ",
                     "リポジトリにも配置先にもないスキル: 1", "alpha/SKILL.md:12", "references/gone.md", "SR-04"):
            self.assertIn(part, text)

    def test_json_keys(self):
        self.branch({"/README.md": "# 直した\n"})
        out = self.check(0)
        self.assertEqual(set(out), {"mode", "base", "head", "changed", "skills", "files", "excluded_external", "tables",
                                    "skipped", "unreadable", "unknown", "unknown_items", "source_unverified_rows",
                                    "stale_rows", "counts", "violations", "error"})
        self.assertEqual(set(out["counts"]), {"写し", "参照先", "避ける表現", "git の外", "正本にない行"})
        self.assertEqual(set(out["violations"][0]), {"kind", "rule", "skill", "path", "line", "text", "source",
                                                     "fix", "status", "group_added", "private"})


class IncompleteTest(Sample):
    def incomplete(self, reason, *args):
        """終了コード 2 と理由があり、違反がないとは出力しないことを、2 つの形の出力で確かめる。"""
        args = args or ("--repo", self.repo, "--base", "origin/master")
        self.assertIn(reason, self.run_json(args, 2, self.home_a)["error"])
        done = self.run_raw(*args, home=self.home_a)
        text = (done.stdout + done.stderr).decode("utf-8")
        self.assertEqual(done.returncode, 2, text)
        self.assertIn(reason, text)
        for word in ("違反なし", "避ける表現なし", "新しい違反 0 件"):
            self.assertNotIn(word, text)
        self.assertEqual(os.listdir(self.tmp), [])

    def test_no_glossary(self):
        self.rebase_sample({"guides/glossary.md": None})
        self.incomplete("用語集を読めない")

    def test_glossary_without_terms(self):
        self.branch({"guides/glossary.md": "# 用語集\n\n用語はまだない。\n"})
        self.incomplete("用語を 1 件も読めない")
        # 配置先に読める用語集があっても、壊れた用語集の代わりに使わない
        self.assertIn("用語を 1 件も読めない", self.check(2, home=self.home_b)["error"])

    def test_no_public_table(self):
        self.rebase_sample({TABLE_PATH: None})
        (self.references / "copies.tsv").unlink()
        self.incomplete("公開の表を読めない")

    def test_broken_public_table(self):
        self.branch({TABLE_PATH: "T-01\t列が足りない\n"})
        self.incomplete("公開の表を読めない")

    def test_not_a_repository(self):
        plain = self.work / "plain"
        plain.mkdir()
        self.incomplete("git のリポジトリでない", "--repo", plain, "--base", "origin/master")

    def test_check_terms_fails(self):
        script = self.tool / "glossary/scripts/check_terms.py"
        for body in ("raise RuntimeError('x')\n", "print('形の違う出力')\n", ""):
            with self.subTest(body=body):
                script.write_text(body, encoding="utf-8")
                self.incomplete("避ける表現の検査が終わらない")

    def test_repairing_broken_inputs(self):
        # 基点の側だけが壊れているときは、変更後の内容を基点にも使う。壊れた入力を直す PR を止めないためである
        self.rebase_sample({TABLE_PATH: "T-01\t列が足りない\n", "guides/glossary.md": "# 用語集\n"})
        self.branch({TABLE_PATH: TABLE, "guides/glossary.md": GLOSSARY})
        self.assertEqual(self.check(0)["counts"]["避ける表現"], {"new": 0, "known": 1})

    def test_stopped_from_outside(self):
        script = self.tool / "glossary/scripts/check_terms.py"
        started = self.work / "started"
        script.write_text("import os, time\nopen(%r, 'w').write(str(os.getpid()))\ntime.sleep(60)\n" % str(started),
                          encoding="utf-8")
        for number in (signal.SIGTERM, signal.SIGHUP):
            with self.subTest(number):
                process = subprocess.Popen(
                    [sys.executable, str(self.tool / "skill-rules/scripts/check_skills.py"),
                     "--repo", str(self.repo), "--base", "origin/master"],
                    env=dict(ENV, HOME=str(self.home_a), TMPDIR=str(self.tmp)), stdout=subprocess.PIPE)
                while not (started.is_file() and started.read_text()) and process.poll() is None:
                    time.sleep(0.05)
                process.send_signal(number)
                out = process.communicate(timeout=30)[0].decode("utf-8")
                child = int(started.read_text())
                started.unlink()
                self.assertEqual(process.returncode, 2)
                self.assertIn("検査を終えられない", out)
                self.assertEqual(os.listdir(self.tmp), [])
                with self.assertRaises(ProcessLookupError):
                    os.kill(child, 0)

    def test_no_base(self):
        self.incomplete("基点のコミットがない", "--repo", self.repo, "--base", "origin/none")

    def test_shallow(self):
        base = git(self.repo, "rev-parse", "origin/master")
        self.branch({"skills/beta/SKILL.md": BETA + "箱を閉じる。\n"})
        git(self.repo, "push", "-q", "origin", "feat/x")
        git(self.work, "clone", "-q", "--depth", "1", "-b", "feat/x",
            "file://" + str(self.work / "cards.git"), "shallow")
        shallow = self.work / "shallow"
        self.assertEqual(git(shallow, "rev-parse", "--is-shallow-repository"), "true")
        self.incomplete("基点のコミットがない", "--repo", shallow, "--base", base)
        git(shallow, "fetch", "-q", "--depth", "1", "origin", "master")
        self.incomplete("merge-base を求められない", "--repo", shallow, "--base", base)


class TableTest(Sample):
    def table(self, content):
        path = self.work / "table.tsv"
        path.write_text(content, encoding="utf-8")
        done = self.run_raw("--table", path)
        return done.returncode, done.stdout.decode("utf-8")

    def test_good(self):
        code, out = self.table(TABLE)
        self.assertEqual(code, 0, out)
        self.assertRegex(out, r"\b2\b")

    def test_bad(self):
        cases = {
            "列が足りない": "T-01\t文\t~/CLAUDE.md\n",
            "空の列": "T-01\t\t~/CLAUDE.md\t-\n",
            "ID の重複": "T-01\ta\t~/CLAUDE.md\t-\nT-01\tb\t~/CLAUDE.md\t-\n",
            "除く箇所の形": "T-01\ta\t~/CLAUDE.md\t節の題だけ\n",
        }
        for name, content in cases.items():
            with self.subTest(name):
                self.assertEqual(self.table(content)[0], 2)
        self.assertEqual(self.run_raw("--table", self.work / "none.tsv").returncode, 2)


class RealFilesTest(unittest.TestCase):
    """このリポジトリの本物の表・一覧・用語集を読む。"""

    def rows(self, name):
        lines = (SKILL / "references" / name).read_text(encoding="utf-8").splitlines()
        return [line.split("\t") for line in lines if line and not line.startswith("#")]

    def test_public_table(self):
        rows = self.rows("copies.tsv")
        self.assertGreaterEqual(len(rows), 1)
        done = subprocess.run([sys.executable, str(CHECK), "--table", str(SKILL / "references/copies.tsv")],
                              stdout=subprocess.PIPE, env=dict(ENV, HOME="/nonexistent"))
        self.assertEqual(done.returncode, 0)
        for _, text, source, _ in rows:
            with self.subTest(text):
                self.assertTrue(source.startswith("~/.claude/"))
                body = (CLAUDE / source[len("~/.claude/"):]).read_text(encoding="utf-8")
                self.assertIn(re.sub(r"\s", "", text), re.sub(r"\s", "", body))

    def test_external_list(self):
        rows = self.rows("external-skills.tsv")
        self.assertTrue(all(len(row) == 2 and all(row) for row in rows))
        self.assertEqual(len({row[0] for row in rows}), len(rows))

    def test_glossary_has_terms(self):
        # 用語集の写しを調べると、「避ける表現」の欄の語が必ず見つかる
        with tempfile.TemporaryDirectory() as tmp:
            probe = os.path.join(tmp, "probe.md")
            shutil.copy(CLAUDE / "guides/glossary.md", probe)
            done = subprocess.run([sys.executable, str(TERMS), "--glossary", str(CLAUDE / "guides/glossary.md"), probe],
                                  stdout=subprocess.PIPE, env=dict(ENV, PYTHONUTF8="1"))
        self.assertEqual(done.returncode, 1)
        self.assertIn("→「", done.stdout.decode("utf-8"))


if __name__ == "__main__":
    unittest.main()
