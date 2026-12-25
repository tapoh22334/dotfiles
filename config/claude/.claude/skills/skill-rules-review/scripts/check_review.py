#!/usr/bin/env python3
"""レビューの出力(スキル 1 本につき 1 つの JSON)の形を確かめる。

使い方: check_review.py <出力の JSON> [--root <リポジトリの作業ツリー>]

確かめるのは、形と、引用した原文が示された行にあることである。判定が正しいかは確かめない。
出力の形は、このスキルの references/reviewer-prompt.md の「出力」にある。
--root は、レビューのあとでリポジトリの場所が変わったときに、出力の root の代わりに使う。
終了コードは、形がそろっていれば 0、判定が欠けているか形が誤っていれば 1、引数が誤っていれば 2 である。
"""
import argparse
import json
import os
import subprocess
import sys

REVIEWED = ["SR-02", "SR-03"] + ["SR-%02d" % n for n in range(5, 18)]
VERDICTS = ("沿う", "反する", "当てはまらない", "確かめられない")
NEED_COUNTERPART = ("SR-03", "SR-10")
MAX_ROUND = 2
MIN_QUOTE = 10  # 行の一部を引用するときの、最小の文字数


def filled(value):
    return isinstance(value, str) and bool(value.strip())


def integer(value):
    return isinstance(value, int) and not isinstance(value, bool)


def items(value):
    return value if isinstance(value, list) else []


class Tree:
    """レビューしたコミットの内容を読む。"""

    def __init__(self, root, commit):
        self.root, self.commit, self.cache = root, commit, {}
        self.usable = (filled(root) and filled(commit) and not commit.startswith("-")
                       and self.git("cat-file", "-e", commit + "^{commit}") is not None)

    def git(self, *args):
        env = {k: v for k, v in os.environ.items() if k not in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE")}
        try:
            done = subprocess.run(["git", "-C", self.root, *args], env=env,
                                  stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        except OSError:
            return None
        return done.stdout if done.returncode == 0 else None

    def lines(self, path):
        """ファイルの行を返す。読めなければ None を返す。"""
        if path not in self.cache:
            self.cache[path] = self.read(path)
        return self.cache[path]

    def read(self, path):
        full = os.path.expanduser(path)
        if os.path.isabs(full):
            try:
                with open(full, "rb") as f:
                    data = f.read()
            except OSError:
                return None
        else:
            if not self.usable or ".." in path.split("/"):
                return None
            data = self.git("show", "%s:%s" % (self.commit, path))
        return None if data is None else data.decode("utf-8", "replace").splitlines()


def place_problem(tree, place, relative):
    """ファイルと行が実在しなければ、その理由を返す。"""
    if not isinstance(place, dict) or not filled(place.get("path")):
        return "ファイル(path)がない"
    path, line = place["path"], place.get("line")
    if not integer(line):
        return "行の番号(line)がない"
    if relative and os.path.isabs(os.path.expanduser(path)):
        return "ファイル %s は、root からの相対パスで書く" % path
    lines = tree.lines(path)
    if lines is None:
        return "ファイル %s を読めない" % path
    if not 1 <= line <= len(lines):
        return "%s に %d 行目がない" % (path, line)
    return None


def finding_problems(tree, rule, finding):
    if not isinstance(finding, dict):
        return ["指摘(findings の要素)がオブジェクトでない"]
    problems = []
    severity = finding.get("severity")
    if not integer(severity) or not 1 <= severity <= 4:
        problems.append("重大度(severity)が 1〜4 の整数でない: %r" % (severity,))
    if not filled(finding.get("fix")):
        problems.append("直す方向(fix)がない")
    problem = place_problem(tree, finding, relative=True)
    text = finding.get("text")
    if problem:
        problems.append(problem)
    if not filled(text):
        problems.append("原文(text)がない")
    elif not problem:
        line, quote = tree.lines(finding["path"])[finding["line"] - 1].strip(), text.strip()
        if quote != line and (len(quote) < MIN_QUOTE or quote not in line):
            problems.append("原文が %s の %d 行目にない(一部を引用するなら %d 文字以上にする): %s"
                            % (finding["path"], finding["line"], MIN_QUOTE, quote))
    other = finding.get("counterpart")
    if rule in NEED_COUNTERPART or other is not None:
        problem = place_problem(tree, other, relative=False)
        if problem:
            problems.append("重なる相手(counterpart)の%s" % problem)
    return problems


def judgment_problems(tree, judgment):
    rule, verdict = judgment["rule"], judgment.get("verdict")
    if verdict not in VERDICTS:
        return ["判定(verdict)が「%s」のどれでもない: %r" % ("」「".join(VERDICTS), verdict)]
    findings = judgment.get("findings")
    if verdict != "反する":
        problems = [] if filled(judgment.get("reason")) else ["判定の理由(reason)がない"]
        return problems + (["「%s」なのに指摘(findings)がある" % verdict] if findings else [])
    if not isinstance(findings, list) or not findings:
        return ["「反する」なのに指摘(findings)がない"]
    return [p for finding in findings for p in finding_problems(tree, rule, finding)]


def unfinished(review):
    """検査を終えられなかった理由。終わっていれば None を返す。"""
    check = review.get("check")
    if isinstance(check, dict) and check.get("exit_code") not in (0, 1) and filled(check.get("error")):
        return check["error"]
    return None


def check_problems(check, verdicts, commit):
    """検査の結果の欄と、検査の違反に反する判定を調べる。"""
    if not isinstance(check, dict) or not integer(check.get("exit_code")):
        return ["検査の結果(check)に終了コード(exit_code)がない"]
    head = check.get("head")
    if head is not None and not (filled(head) and filled(commit) and head.startswith(commit)):
        return ["検査したコミット(check.head)が、レビューしたコミット(commit)と違う: %r、%r" % (head, commit)]
    if check["exit_code"] not in (0, 1):
        return [] if filled(check.get("error")) else ["検査を終えられなかった理由(check.error)がない"]
    violations = check.get("violations")
    if not isinstance(check.get("counts"), dict) or not isinstance(violations, list):
        return ["検査の結果(check)に件数(counts)か違反の一覧(violations)がない"]
    found = {v.get("rule") for v in violations if isinstance(v, dict) and filled(v.get("rule"))}
    return ["%s: 検査に違反があるのに「%s」と判定した" % (rule, verdicts[rule])
            for rule in REVIEWED if rule in found and verdicts.get(rule) not in (None, "反する")]


def inspect(review, root=None):
    """(欠けた決まりの ID, 形の誤り) を返す。"""
    judgments = [j for j in items(review.get("judgments")) if isinstance(j, dict) and filled(j.get("rule"))]
    rules = [j["rule"] for j in judgments]
    missing = [rule for rule in REVIEWED if rule not in rules]
    if not judgments:
        return missing, []
    problems = []
    if not filled(review.get("skill")):
        problems.append("スキルの名前(skill)がない")
    if not integer(review.get("round")) or not 1 <= review["round"] <= MAX_ROUND:
        problems.append("レビューの回数(round)が 1〜%d の整数でない: %r" % (MAX_ROUND, review.get("round")))
    tree = Tree(root or review.get("root"), review.get("commit"))
    if not tree.usable:
        problems.append("コミット(commit)が、リポジトリ(root)にない: %r、%r" % (review.get("commit"), tree.root))
    for rule in sorted(set(rules)):
        if rule not in REVIEWED:
            problems.append("%s: レビューが受け持つ決まりではない" % rule)
        elif rules.count(rule) > 1:
            problems.append("%s: 判定が %d つある" % (rule, rules.count(rule)))
    for judgment in judgments:
        problems += ["%s: %s" % (judgment["rule"], p) for p in judgment_problems(tree, judgment)]
    problems += check_problems(review.get("check"), {j["rule"]: j.get("verdict") for j in judgments},
                               review.get("commit"))
    return missing, problems


def summary(review):
    judgments = review["judgments"]
    counts = ["%s %d" % (v, sum(j["verdict"] == v for j in judgments)) for v in VERDICTS]
    out = ["形はそろっている: %s(%d 回目): %s" % (review["skill"], review["round"], " / ".join(counts))]
    found = [(f, j["rule"]) for j in judgments if j["verdict"] == "反する" for f in j["findings"]]
    for finding, rule in sorted(found, key=lambda x: (-x[0]["severity"], x[1])):
        out.append("重大度 %d %s %s:%d %s" % (finding["severity"], rule, finding["path"], finding["line"], finding["fix"]))
    return out


def main():
    parser = argparse.ArgumentParser(description="レビューの出力の形を確かめる")
    parser.add_argument("review", help="レビューの出力の JSON")
    parser.add_argument("--root", help="出力の root の代わりに使う、リポジトリの作業ツリー")
    args = parser.parse_args()
    note = None
    try:
        with open(args.review, encoding="utf-8") as f:
            review = json.load(f)
    except (OSError, ValueError) as e:
        review, note = {}, "出力を JSON として読めない: %s" % e
    if not isinstance(review, dict):
        review, note = {}, "出力がオブジェクトでない"
    if unfinished(review):
        print("検査は終わっていない: %s" % unfinished(review))
    missing, problems = inspect(review, args.root)
    if missing:
        print("レビューが終わっていない。判定が欠けた決まり: %s" % "・".join(missing))
    if note:
        print(note)
    if problems:
        print("形の誤り: %d 件" % len(problems))
        print("\n".join("- " + p for p in problems))
    if missing or problems:
        return 1
    print("\n".join(summary(review)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
