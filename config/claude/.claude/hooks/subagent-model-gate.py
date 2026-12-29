#!/usr/bin/env python3
"""モデルの指定がなく、親のモデルを継ぐサブエージェントの起動を、理由を返して差し戻す。

Claude Code の PreToolUse フック(Agent)として動く(~/.claude/settings.json)。標準入力にフックの入力の JSON を受け取る。

  subagent-model-gate.py                                          フック
  subagent-model-gate.py report --since 日付 [--until 日付] [--json]   起動の件数を、モデルの決まり方ごとに出力する

差し戻すのは、model の引数がなく、親のモデルを継ぐと分かる起動だけである。次の起動は通す。
- 定義のファイルか組み込みの既定で、モデルが決まっている種類
- 定義が見つからない種類(--agents で渡した定義など)。モデルが決まっているかを確かめられないためである
フック自身が失敗したときは止めない。終了コード 1 は、Claude Code ではツールの実行を続ける扱いである。
守らせる決まりは ~/.claude/CLAUDE.md の「サブエージェントのモデルは毎回指定する」、経緯は tapoh22334/dotfiles#250 にある。

report は、サブエージェントの記録(~/.claude/projects/ の下の *.meta.json)を、ファイルの更新日で選んで数える。
記録は Claude Code が古いものから削除するため、比べる期間の値は早めに取る。
種類ごとのモデルの決まり方は、今の定義で判定する。リポジトリの .claude/agents の定義は、実行した場所から探す。
"""
import argparse
import glob
import json
import os
import re
import sys
import time

# 親のモデルを継ぐ組み込みの種類。Claude Code 2.1.358 までの記録で確かめた。
# 既定のモデルを持つ組み込みの種類(web-fetch など)は、ここに書かない。書いていない種類は通る
# 名前は小文字で書く。Claude Code は、種類の大文字と小文字を区別しない
INHERITING = {"general-purpose", "claude", "explore", "plan"}
DEFAULT_TYPE = "general-purpose"  # 種類を省いたときに使われる
FIELD = re.compile(r"[\"']?(name|model)[\"']?\s*:\s*(.*)")

REASON = """サブエージェントの起動に model の指定がないため、差し戻した(~/.claude/hooks/subagent-model-gate.py)。
種類 %s は、指定しないと親のモデルを継ぐ。model を足して、同じ内容で起動し直す。
- sonnet: 撮影・収集・検索・転記などの単純作業と、基準のファイルに沿った検査
- opus: 実装、判断を伴うレビュー、統合と定型の手順
- fable: 間違えると全体がやり直しになる判断
決まりは ~/.claude/CLAUDE.md の「サブエージェントのモデルは毎回指定する」にある。"""


def config_dir():
    return os.environ.get("CLAUDE_CONFIG_DIR") or os.path.expanduser("~/.claude")


def frontmatter(path):
    """定義のファイルの先頭にある name と model。読めないファイルは空にする。"""
    found = {}
    try:
        with open(path, encoding="utf-8") as f:
            if f.readline().strip() != "---":
                return found
            for line in f:
                if line.strip() == "---":
                    break
                m = FIELD.match(line)
                if m:
                    found.setdefault(m.group(1), re.sub(r"\s+#.*", "", m.group(2)).strip().strip("\"'"))
    except (OSError, UnicodeDecodeError):
        return {}
    return found


def definitions(cwd, kind):
    """kind の定義を置きうるディレクトリと、定義の中での名前を、優先する順に返す。"""
    here = os.path.abspath(cwd)
    while True:
        yield os.path.join(here, ".claude", "agents"), kind
        parent = os.path.dirname(here)
        if parent == here:
            break
        here = parent
    yield os.path.join(config_dir(), "agents"), kind
    plugin, colon, name = kind.partition(":")
    if not colon:
        return
    try:
        with open(os.path.join(config_dir(), "plugins", "installed_plugins.json"), encoding="utf-8") as f:
            plugins = json.load(f)["plugins"]
    except FileNotFoundError:
        return
    for key, installs in plugins.items():
        if key.split("@")[0].lower() == plugin:
            for install in installs:
                yield os.path.join(install["installPath"], "agents"), name


def inherits(cwd, kind):
    """model を指定しない起動が親のモデルを継ぐか。分からなければ None を返す。"""
    kind = kind.lower()
    for directory, name in definitions(cwd, kind):
        # 同じディレクトリに同名の定義があれば、名前順で後のファイルが有効になる
        for path in sorted(glob.glob(os.path.join(glob.escape(directory), "**", "*.md"), recursive=True), reverse=True):
            found = frontmatter(path)
            if found.get("name", "").lower() == name:
                return found.get("model", "").lower() in ("", "inherit")
    return True if kind in INHERITING else None


def hook():
    data = json.load(sys.stdin)
    if data["tool_name"] not in ("Agent", "Task"):
        return
    given = data["tool_input"]
    kind = given.get("subagent_type") or DEFAULT_TYPE
    if given.get("model") or not inherits(data.get("cwd") or os.getcwd(), kind):
        return
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": "deny",
        "permissionDecisionReason": REASON % kind,
    }}, ensure_ascii=False))


# ---- 導入の前後の比較 ----

LABELS = (("inherited", "指定なし。親のモデルを継ぐ(フックが差し戻す対象)"),
          ("named", "指定あり"),
          ("defined", "指定なし。定義か組み込みでモデルが決まる"),
          ("unknown", "指定なし。種類の定義が見つからない"),
          ("fork", "親の会話を引き継ぐ fork(割合に含めない)"),
          ("workflow", "Workflow の中の起動(割合に含めない)"))


def classify(meta, known):
    if meta.get("inWorkflowRun") or "workflowPhase" in meta:
        return "workflow"
    if meta.get("isFork"):
        return "fork"
    # 2026-12-10 までの記録には、指定がなくても modelNotNamed がなく、launchedWithDefaults だけがあるものがある
    if not (meta.get("modelNotNamed") or meta.get("launchedWithDefaults")):
        return "named"
    kind = meta.get("agentType") or DEFAULT_TYPE
    if kind not in known:
        known[kind] = inherits(os.getcwd(), kind)
    # 組み込みの種類は、既定のモデルを持つと分かる
    return {True: "inherited", False: "defined", None: "defined" if meta.get("isBuiltIn") else "unknown"}[known[kind]]


def report(args):
    until = args.until or time.strftime("%Y-%m-%d")
    counts = {key: 0 for key, _ in LABELS}
    known = {}
    for path in glob.iglob(os.path.join(glob.escape(config_dir()), "projects", "**", "*.meta.json"), recursive=True):
        try:
            if not args.since <= time.strftime("%Y-%m-%d", time.localtime(os.path.getmtime(path))) <= until:
                continue
            with open(path, encoding="utf-8") as f:
                meta = json.load(f)
        except (OSError, ValueError):  # 書いている途中か、削除された記録
            continue
        if isinstance(meta, dict) and "agentType" in meta:
            counts[classify(meta, known)] += 1
    total = sum(counts.values()) - counts["workflow"] - counts["fork"]
    rate = counts["inherited"] / total if total else None
    if args.json:
        print(json.dumps(dict(counts, since=args.since, until=until, total=total, inherited_rate=rate)))
        return
    print("%s から %s までの起動: %d 件" % (args.since, until, total))
    for key, label in LABELS:
        print("%6d  %s" % (counts[key], label))
    print("親のモデルを継いだ起動の割合: " + ("記録なし" if rate is None else "%.1f%%" % (rate * 100)))


def day(text):
    time.strptime(text, "%Y-%m-%d")
    if len(text) != 10:
        raise ValueError(text)
    return text


def main():
    if len(sys.argv) > 1:
        parser = argparse.ArgumentParser(prog="subagent-model-gate.py")
        command = parser.add_subparsers(required=True).add_parser("report")
        command.add_argument("--since", required=True, type=day)
        command.add_argument("--until", type=day)
        command.add_argument("--json", action="store_true")
        report(parser.parse_args())
        return 0
    try:
        hook()
    except Exception as e:  # フックの不具合で、起動を止めない
        print("subagent-model-gate: " + repr(e), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
