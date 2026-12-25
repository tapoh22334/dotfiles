#!/usr/bin/env python3
"""決まりの文書(skill-rules)、レビューのスキル(skill-rules-review)、2 つへの参照を読む試験。

実行: python3 config/claude/.claude/skills/skill-rules/tests/test_rules_doc.py
"""
import re
import unittest
from pathlib import Path

CLAUDE = Path(__file__).resolve().parents[3]
SKILLS = CLAUDE / "skills"
RULES = SKILLS / "skill-rules" / "SKILL.md"
REVIEW = SKILLS / "skill-rules-review" / "SKILL.md"
IMPROVER = SKILLS / "skill-improver" / "SKILL.md"
CLAUDE_MD = CLAUDE / "CLAUDE.md"

FIELDS = ["決まり", "判定の問い", "沿う例", "反する例", "受け持ち"]
RULE_IDS = ["SR-%02d" % n for n in range(1, 18)]
OWNERS = {rule: "レビュー" for rule in RULE_IDS}
OWNERS.update({
    "SR-01": "機械",
    "SR-03": "機械(正本の表にある文字列)、レビュー(言い換え)",
    "SR-04": "機械",
    "SR-14": "機械(避ける表現)、レビュー(新しい呼び名)",
    "SR-17": "レビュー(手順)、機械(残った参照)",
})


def read(path):
    return path.read_text(encoding="utf-8")


def flat(text):
    """折り返しの位置に左右されずに文を照合するため、空白と改行を除く。"""
    return re.sub(r"\s+", "", text)


def rule_sections(text):
    """[(ID, 節の本文)] を、書かれた順に返す。"""
    parts = re.split(r"^### (SR-\d+)\b", text, flags=re.M)
    return [(parts[i], re.split(r"^#{1,3} ", parts[i + 1], flags=re.M)[0])
            for i in range(1, len(parts), 2)]


def fields(section):
    return dict(re.findall(r"^- ([^::\n]+): *(.*)$", section, flags=re.M))


def description(text):
    front = text.split("---\n")[1]
    return flat(front.split("description:", 1)[1])


class RulesDocument(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = read(RULES)
        cls.sections = rule_sections(cls.text)

    def test_has_the_17_rules_in_order_without_gap_or_duplicate(self):
        self.assertEqual([rule for rule, _ in self.sections], RULE_IDS)

    def test_every_rule_has_the_five_fields_filled(self):
        self.assertTrue(self.sections)
        for rule, section in self.sections:
            with self.subTest(rule=rule):
                found = fields(section)
                self.assertEqual(list(found), FIELDS)
                self.assertEqual([k for k, v in found.items() if not v.strip()], [])

    def test_owner_of_every_rule_matches_the_requirements(self):
        self.assertEqual({r: fields(s).get("受け持ち") for r, s in self.sections}, OWNERS)

    def test_is_at_most_250_lines_and_20_rules(self):
        self.assertLessEqual(len(self.text.splitlines()), 250)
        self.assertLessEqual(len(self.sections), 20)

    def test_says_how_to_read_the_usage_record_and_its_limits(self):
        for words in ["skill-usage.py report", "2026-12-24",
                      "Read の道具を使わずに文書を読んだ回数", "記録のないマシンでの呼び出し"]:
            with self.subTest(words=words):
                self.assertIn(flat(words), flat(self.text))

    def test_retirement_steps_are_in_order(self):
        section = re.search(r"^## 廃止と統合.*?(?=^## |\Z)", self.text, flags=re.M | re.S)
        self.assertIsNotNone(section)
        steps = re.findall(r"^\d+\. (.*)$", section.group(), flags=re.M)
        wanted = ["実績を読む", "参照している側を検索する", "本人に渡す", "参照を直す", "削除する"]
        found = [next((i for i, s in enumerate(steps) if w in s), None) for w in wanted]
        self.assertNotIn(None, found, dict(zip(wanted, found)))
        self.assertEqual(found, sorted(set(found)))

    def test_has_the_two_check_commands_and_says_only_commits_are_checked(self):
        blocks = "\n".join(re.findall(r"^```bash\n(.*?)^```", self.text, flags=re.M | re.S))
        script = r"^python3 ~/\.claude/skills/skill-rules/scripts/check_skills\.py "
        self.assertRegex(blocks, re.compile(script + r"--repo <[^>]+> --base <[^>]+>$", re.M))
        self.assertRegex(blocks, re.compile(script + r"--installed$", re.M))
        self.assertIn(flat("検査は、コミットした内容だけを見る"), flat(self.text))

    def test_names_when_to_read_the_neighbouring_documents(self):
        for name in ["用語集", "skill-creator", "writing-skills", "skill-improver"]:
            with self.subTest(name=name):
                rows = [l for l in self.text.splitlines() if l.startswith("|") and name in l]
                self.assertTrue(any("とき" in l for l in rows), rows)


class ReviewDocument(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = flat(read(REVIEW))

    def assertSays(self, *sentences):
        for sentence in sentences:
            with self.subTest(sentence=sentence):
                self.assertIn(flat(sentence), self.text)

    def test_says_when_to_use_and_when_not(self):
        self.assertSays("新しく作ったとき", "働き・description・ほかのスキルとの関係を変えたとき",
                        "分割か統合をしたとき", "誤字や値だけの直しでは使わない")

    def test_says_the_limit_of_two_rounds_and_what_to_do_with_the_rest(self):
        self.assertSays("1 つの PR でのレビューの回数の上限は 2 回で、延ばさない",
                        "重大度 3 と 4 は、直してからもう一度レビューする",
                        "直さない理由か Issue の URL を PR の本文に書く")

    def test_says_to_report_an_incomplete_review(self):
        self.assertSays("「レビューが終わっていない」と報告する")


class References(unittest.TestCase):
    def test_skill_improver_and_claude_md_send_the_reader_to_the_rules_first(self):
        for path in [IMPROVER, CLAUDE_MD]:
            with self.subTest(path=path.name):
                found = re.search(r"スキルを作る・直す[^。]*前に、`?skill-rules`?スキルを読む", flat(read(path)))
                self.assertIsNotNone(found, path)

    def test_claude_md_spends_at_most_three_lines(self):
        lines = [l for l in read(CLAUDE_MD).splitlines() if "skill-rules" in l]
        self.assertTrue(1 <= len(lines) <= 3, lines)


class Descriptions(unittest.TestCase):
    def test_descriptions_say_when_to_use(self):
        for path in [RULES, REVIEW]:
            with self.subTest(path=path.parent.name):
                self.assertIn("使う", description(read(path)))


if __name__ == "__main__":
    unittest.main()
