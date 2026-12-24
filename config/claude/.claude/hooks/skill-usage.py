#!/usr/bin/env python3
"""スキルの利用の記録。どのスキルが、いつ、どこで呼ばれたかを 1 行 1 件で残し、集計する。

標準ライブラリだけで動く。副コマンドは 5 つである。

  hook     フックの受け口。フックの入力を標準入力で受け取り、記録に 1 行を追記する。
           何が起きても、何も出力せず、終了コード 0 で終わる。既にある行は読まない。
  scan     さかのぼり。トランスクリプトと保管庫を読み、記録にない呼び出しを足す。
           --projects DIR / --archive DIR で読む場所を渡すと、その場所だけを読む。
           2 回目からは、変わったファイルだけを読む(--full で全部を読み直す)。スラッシュの入力がスキルか
           どうかは、読んだ時点のスキルの一覧で判定する。スキルをあとから導入したときは、過去のスラッシュの
           呼び出しを数えるために scan --full を実行する。
           呼び出しを含みうる文字列のない行は、JSON として解釈せずに読み飛ばす。
           名前の書式(英小文字・数字・「._-」と、プラグインの名前を区切る「:」1 つ)に合わない値は書かない。
  report   集計。スキルごとの回数・最後に使われた日・使われた場所を出力する。
           --names FILE(1 行に 1 つの名前)で、実績のないスキルの一覧も出力する。
           --since / --until YYYY-MM-DD、--trial-prefix DIR、--json を指定できる。
  session  セッションの分の取り出し。そのセッションが呼んだスキルの名前を 1 行に 1 つ出力する。
           --conv ID / --tower ID を渡すと、環境変数の代わりにその id を使う。--since で開始の時刻を渡せる。
  fill     値を入れる。成果物の節点(kind が artifact か、v2 の書き方の feature)のファイルを 1 つ以上指定すると、
           frontmatter の skills に、既にある値とセッションのスキルの名前の和集合を書く。本文とほかの欄は変えない。
           節点がシンボリックリンクなら、リンクを残し、実体を書き換える。
           標準エラーの行は、終了コード 2 で終わるときは「エラー: 」で、0 で終わるときは「注意: 」で始まる。
           skills のキーが 2 回ある節点と、引用符つきの値がある節点は、書き換えずに終了コード 2 で終わる。

記録の置き場は ~/.claude/skill-usage/events-YYYY-MM.jsonl である(月は ts の UTC の年と月)。
環境変数 SKILL_USAGE_DIR を設定すると、そのディレクトリだけを読み書きする。試験と試行では必ず設定する。
1 行は、v・ts・skill・via・source・conv・call・tower・cwd・repo・agent_id・agent_type・ok のうち、
値が分かる項目だけを持つ JSON である。指示文・応答・スキルの本文・引数は書かない。

スラッシュコマンドがスキルかどうかは、導入されているスキルの一覧で判定する。
~/.claude/skills/<名前>/SKILL.md、作業ディレクトリとその上位の .claude/skills/<名前>/SKILL.md、
プラグイン(~/.claude/plugins/installed_plugins.json と ~/.claude/plugins/synced/)の skills/<名前>/SKILL.md を見る。
フックの入力の command_source は判定に使わない。確かめた値(userSettings)は、スキルと
~/.claude/commands/ のコマンドを区別しないためである。

fill は、節点のリポジトリが非公開であると確かめられたときだけ、全部の名前を書く。公開か、確かめられないときは、
SKILL.md の実体が公開のリポジトリの作業ツリーにあり、git に入っていると確かめられた名前だけを書く。
公開範囲は「gh api repos/<owner>/<name>」で問い合わせる。外部と通信するのは、この問い合わせだけである。

フックを外す手順:
  ~/.claude/settings.json(実体は dotfiles の config/claude/.claude/settings.json)の hooks から、
  PostToolUse の matcher が Skill の項目と、UserPromptExpansion の項目(どちらもコマンドに
  skill-usage.py を含む)の 2 つを消す。外したあとも、scan・report・session・fill は動く。
  フックがない間の呼び出しは、scan がトランスクリプトから足す。

導入の確認(導入するマシンで実行する。フックの設定は、取り込んだあとに起動したセッションで有効になる):
  1. 欄の検査が新しいこと(値を節点に書く前に確かめる):
       d=$(mktemp -d) && python3 ~/.claude/skills/research-history/scripts/rh.py init "$d/history"
       成果物の節点を 1 つ書き、SKILL_USAGE_DIR=$(mktemp -d) CLAUDE_CODE_SESSION_ID=x \
         python3 ~/.claude/hooks/skill-usage.py fill "$d/history/<節点>.md" を実行してから、
       python3 ~/.claude/skills/research-history/scripts/rh.py check "$d/history" が違反を出さないことを見る。
  2. 受け口: Tower で起動した新しいセッションで Skill を 1 回呼び、次の行に呼び出しがあることを見る。
       tail -n 3 ~/.claude/skill-usage/events-$(date -u +%Y-%m).jsonl
  3. さかのぼり(所要時間・読めなかったファイルの数・追記した行の数を控える):
       time python3 ~/.claude/hooks/skill-usage.py scan
  4. 集計:
       python3 ~/.claude/hooks/skill-usage.py report --names <スキルの名前の一覧>
  5. セッションの分:
       python3 ~/.claude/hooks/skill-usage.py session
"""
import json
import os
import re
import sys
import time

VERSION = 1
FIELDS = ("v", "ts", "skill", "via", "source", "conv", "call", "tower", "cwd", "repo", "agent_id", "agent_type", "ok")
VIAS = ("tool", "slash", "read")
MAX_LINE = 4096      # 1 行の上限(改行を含む)。追記が 1 回の write で済み、同時の追記でも行が混ざらない
MAX_CWD = 1024       # cwd の上限(バイト)
MAX_FIELD = 200      # そのほかの文字列の項目の上限(バイト)
NAME_RE = re.compile(r"^[a-z0-9][a-z0-9._-]*(:[a-z0-9][a-z0-9._-]*)?\Z")
TS_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z\Z")
TS_IN_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2}):(\d{2})(?:\.\d+)?(Z|[+-]\d{2}:?\d{2})\Z")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}\Z")
READ_RE = re.compile(r"(?:^|/)skills/([^/]+)/SKILL\.md\Z")
SLASH_RE = re.compile(r"<command-name>/?([^<>\s]+)</command-name>")
STATE_FILE = "scan-state.json"
ZSTD_CMD = ("zstd", "-dc", "-q", "-T1", "--")
# 試験の場所(集計で回数から分ける)。3 つ目は、受入の試験が実物の claude を動かす作業ディレクトリである
TRIAL_DEFAULTS = ("~/tmp/spike-skill-hook", "~/working/spike-skill-hook-repl", "~/tmp/skill-usage-acceptance")


# ----------------------------------------------------------------------
# 共通
# ----------------------------------------------------------------------
def home_dir():
    return os.path.expanduser("~")


def usage_dir():
    d = os.environ.get("SKILL_USAGE_DIR")
    return d if d else os.path.join(home_dir(), ".claude", "skill-usage")


def now_ts():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def norm_ts(value):
    """ISO 8601 の時刻を、UTC の秒までの形にする。読めなければ None。"""
    if not isinstance(value, str):
        return None
    m = TS_IN_RE.match(value)
    if not m:
        return None
    try:
        import calendar
        y, mo, d, h, mi, s = (int(x) for x in m.groups()[:6])
        epoch = calendar.timegm((y, mo, d, h, mi, s, 0, 0, 0))
        zone = m.group(7)
        if zone != "Z":
            sign = 1 if zone[0] == "+" else -1
            digits = zone[1:].replace(":", "")
            epoch -= sign * (int(digits[:2]) * 3600 + int(digits[2:]) * 60)
        return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(epoch))
    except (ValueError, OverflowError, OSError):
        return None


def cut(value, limit):
    """文字列を、UTF-8 で limit バイト以下に切る。文字列でなければ None。"""
    if not isinstance(value, str) or not value:
        return None
    data = value.encode("utf-8", "replace")
    if len(data) <= limit:
        return value
    return data[:limit].decode("utf-8", "ignore") or None


def make_row(ts, skill, via, source, conv=None, call=None, tower=None, cwd=None, repo=None,
             agent_id=None, agent_type=None, ok=None):
    """記録の 1 行を作る。値が分からない項目は入れない。スキルの名前が、名前の書式に合わなければ None。
    名前でない文(道具の入力に入った指示文など)を、記録に入れないためである。"""
    if not isinstance(skill, str) or not NAME_RE.match(skill) or len(skill) > MAX_FIELD:
        return None
    if not isinstance(ts, str) or not TS_RE.match(ts):
        return None
    row = {"v": VERSION, "ts": ts, "skill": skill, "via": via, "source": source}
    for key, value, limit in (("conv", conv, MAX_FIELD), ("call", call, MAX_FIELD), ("tower", tower, MAX_FIELD),
                              ("cwd", cwd, MAX_CWD), ("repo", repo, MAX_FIELD), ("agent_id", agent_id, MAX_FIELD),
                              ("agent_type", agent_type, MAX_FIELD)):
        value = cut(value, limit)
        if value is not None:
            row[key] = value
    if isinstance(ok, bool):
        row["ok"] = ok
    return row


def encode_row(row):
    """1 行のバイト列(改行を含めて MAX_LINE 以下)。収まらなければ、場所の項目から省く。"""
    row = dict(row)
    for drop in (None, "repo", "cwd", "agent_type", "agent_id", "tower"):
        if drop:
            row.pop(drop, None)
        line = (json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8", "replace")
        if len(line) <= MAX_LINE:
            return line
    return None


def append_rows(rows):
    """行を、ts の UTC の年と月のファイルの末尾に追記する。既にある行は読まない。追記した行の数を返す。"""
    directory = usage_dir()
    os.makedirs(directory, mode=0o700, exist_ok=True)
    fds = {}
    count = 0
    try:
        for row in rows:
            line = encode_row(row)
            if line is None:
                continue
            path = os.path.join(directory, "events-%s.jsonl" % row["ts"][:7])
            fd = fds.get(path)
            if fd is None:
                fd = fds[path] = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
            os.write(fd, line)
            count += 1
    finally:
        for fd in fds.values():
            try:
                os.close(fd)
            except OSError:
                pass
    return count


def repo_name(cwd):
    """作業ディレクトリが git の作業ツリーなら、主の作業ツリーのディレクトリの名前。git は実行しない。"""
    try:
        if not isinstance(cwd, str) or not os.path.isabs(cwd) or not os.path.isdir(cwd):
            return None
        d = cwd
        for _ in range(64):
            g = os.path.join(d, ".git")
            if os.path.isdir(g):
                return os.path.basename(d) or None
            if os.path.isfile(g):
                return _repo_from_gitfile(d, g)
            parent = os.path.dirname(d)
            if parent == d:
                return None
            d = parent
    except (OSError, ValueError):
        pass
    return None


def _repo_from_gitfile(worktree, gitfile):
    with open(gitfile, "rb") as f:
        head = f.read(4096).decode("utf-8", "replace")
    m = re.match(r"gitdir:\s*(.+)", head)
    if not m:
        return None
    gitdir = m.group(1).strip()
    if not os.path.isabs(gitdir):
        gitdir = os.path.join(worktree, gitdir)
    gitdir = os.path.normpath(gitdir)
    common_file = os.path.join(gitdir, "commondir")
    if not os.path.isfile(common_file):
        return os.path.basename(worktree) or None  # サブモジュールなど
    with open(common_file, "rb") as f:
        common = f.read(4096).decode("utf-8", "replace").strip()
    if not os.path.isabs(common):
        common = os.path.join(gitdir, common)
    common = os.path.normpath(common)
    base = os.path.basename(common)
    if base == ".git":
        return os.path.basename(os.path.dirname(common)) or None
    return (base[:-4] if base.endswith(".git") else base) or None


# ----------------------------------------------------------------------
# 導入されているスキルの一覧
# ----------------------------------------------------------------------
def _safe_part(s):
    return bool(s) and s not in (".", "..") and not any(c in s for c in "/\\\0\n")


def _read_json(path):
    try:
        with open(path, "rb") as f:
            return json.loads(f.read().decode("utf-8", "replace"))
    except (OSError, ValueError):
        return None


def plugin_roots(plugin):
    """名前が plugin である、無効にされていないプラグインの置き場の列。"""
    roots = []
    base = os.path.join(home_dir(), ".claude", "plugins")
    settings = _read_json(os.path.join(home_dir(), ".claude", "settings.json"))
    enabled = settings.get("enabledPlugins") if isinstance(settings, dict) else None
    enabled = enabled if isinstance(enabled, dict) else {}
    installed = _read_json(os.path.join(base, "installed_plugins.json"))
    plugins = installed.get("plugins") if isinstance(installed, dict) else None
    if isinstance(plugins, dict):
        for key, entries in plugins.items():
            if not isinstance(key, str) or key.split("@", 1)[0] != plugin or enabled.get(key) is False:
                continue
            for entry in entries if isinstance(entries, list) else []:
                path = entry.get("installPath") if isinstance(entry, dict) else None
                if isinstance(path, str) and os.path.isabs(path):
                    roots.append(path)
    synced = os.path.join(base, "synced")
    try:
        for a in sorted(os.listdir(synced)):
            sub = os.path.join(synced, a)
            if not os.path.isdir(sub):
                continue
            for b in sorted(os.listdir(sub)):
                meta = _read_json(os.path.join(sub, b, ".claude-plugin", "plugin.json"))
                if isinstance(meta, dict) and meta.get("name") == plugin:
                    roots.append(os.path.join(sub, b))
    except OSError:
        pass
    return roots


def skill_doc_path(name, cwd=None):
    """導入されているスキルの SKILL.md のパス。一覧になければ None。"""
    try:
        if not isinstance(name, str):
            return None
        if ":" in name:
            plugin, _, skill = name.partition(":")
            if not _safe_part(plugin) or not _safe_part(skill) or ":" in skill:
                return None
            for root in plugin_roots(plugin):
                p = os.path.join(root, "skills", skill, "SKILL.md")
                if os.path.isfile(p):
                    return p
            return None
        if not _safe_part(name):
            return None
        p = os.path.join(home_dir(), ".claude", "skills", name, "SKILL.md")
        if os.path.isfile(p):
            return p
        if isinstance(cwd, str) and os.path.isabs(cwd):
            d = cwd
            for _ in range(64):
                p = os.path.join(d, ".claude", "skills", name, "SKILL.md")
                if os.path.isfile(p):
                    return p
                parent = os.path.dirname(d)
                if parent == d:
                    break
                d = parent
    except (OSError, ValueError):
        pass
    return None


# ----------------------------------------------------------------------
# hook: 受け口
# ----------------------------------------------------------------------
def hook_row(obj, env):
    """フックの入力から、記録の 1 行を作る。記録しない入力なら None。"""
    if not isinstance(obj, dict):
        return None
    cwd = obj.get("cwd") if isinstance(obj.get("cwd"), str) else None
    ok = None
    if obj.get("hook_event_name") == "UserPromptExpansion" or "expansion_type" in obj:
        if obj.get("expansion_type") != "slash_command":
            return None
        name = obj.get("command_name")
        if not isinstance(name, str):
            return None
        if name.startswith("/"):
            name = name[1:]
        if not skill_doc_path(name, cwd):
            return None
        via, call = "slash", obj.get("prompt_id")
    else:
        if obj.get("tool_name") != "Skill":
            return None
        tool_input = obj.get("tool_input")
        name = tool_input.get("skill") if isinstance(tool_input, dict) else None
        via, call = "tool", obj.get("tool_use_id")
        response = obj.get("tool_response")
        if isinstance(response, dict) and isinstance(response.get("success"), bool):
            ok = response["success"]
    return make_row(now_ts(), name, via, "hook", conv=obj.get("session_id"), call=call,
                    tower=env.get("CLAUDE_TOWER_SESSION_ID") or None, cwd=cwd, repo=repo_name(cwd),
                    agent_id=obj.get("agent_id"), agent_type=obj.get("agent_type"), ok=ok)


def run_hook():
    """何が起きても、何も出力せず、0 で終わる。道具の呼び出しと指示の展開を妨げないためである。"""
    try:
        null = os.open(os.devnull, os.O_WRONLY)
        os.dup2(null, 1)
        os.dup2(null, 2)
    except BaseException:
        pass
    try:
        obj = json.loads(sys.stdin.buffer.read().decode("utf-8", "replace"))
        row = hook_row(obj, os.environ)
        if row is not None:
            append_rows([row])
    except BaseException:
        pass
    return 0


# ----------------------------------------------------------------------
# 記録を読む
# ----------------------------------------------------------------------
def event_files(directory):
    try:
        names = sorted(n for n in os.listdir(directory) if n.startswith("events-") and n.endswith(".jsonl"))
    except OSError:
        return []
    return [os.path.join(directory, n) for n in names]


def load_rows(directory):
    """記録の行と、飛ばした行(解釈できない・v が 1 でない・必須の項目がない)の数。"""
    rows, skipped = [], 0
    for path in event_files(directory):
        with open(path, "rb") as f:
            for raw in f:
                if not raw.strip():
                    continue
                try:
                    obj = json.loads(raw)
                except (ValueError, RecursionError):
                    skipped += 1
                    continue
                if (not isinstance(obj, dict) or obj.get("v") != VERSION or isinstance(obj.get("v"), bool)
                        or not isinstance(obj.get("skill"), str) or not obj["skill"]
                        or obj.get("via") not in VIAS
                        or not isinstance(obj.get("ts"), str) or not TS_RE.match(obj["ts"])):
                    skipped += 1
                    continue
                rows.append(obj)
    return rows, skipped


def row_key(row):
    """同じ呼び出しを見分けるキー。会話の id か呼び出しの id がない行は、見分けられないため None。"""
    conv, call, via = row.get("conv"), row.get("call"), row.get("via")
    if not isinstance(conv, str) or not conv or not isinstance(call, str) or not call:
        return None
    if via == "slash":
        return (conv, "slash", call, row.get("skill"))
    return (conv, via, call)


def dedupe(rows):
    """同じキーの行を 1 件にする。source が hook の行を採用する。同じキーのどれかの行が ok: false なら、
    採用する行も ok: false にする(渡された行は変えない)。"""
    out, index, failed = [], {}, set()
    for row in rows:
        key = row_key(row)
        if key is None:
            out.append(row)
            continue
        if row.get("ok") is False:
            failed.add(key)
        if key not in index:
            index[key] = len(out)
            out.append(row)
        elif row.get("source") == "hook" and out[index[key]].get("source") != "hook":
            out[index[key]] = row
    for key in failed:
        if out[index[key]].get("ok") is not False:
            out[index[key]] = dict(out[index[key]], ok=False)
    return out


def report_skipped(skipped, prefix=""):
    if skipped:
        sys.stderr.write("%s飛ばした行の数: %d\n" % (prefix, skipped))


# ----------------------------------------------------------------------
# scan: さかのぼり
# ----------------------------------------------------------------------
class Unreadable(Exception):
    pass


def calls_in_line(obj):
    """トランスクリプトの 1 行から、(呼び出しの列, 失敗した道具の呼び出しの id の集合) を取り出す。
    呼び出しは (via, スキルの名前, 呼び出しの id)。スラッシュがスキルかどうかは、呼ぶ側が判定する。"""
    calls, failed = [], set()
    if not isinstance(obj, dict):
        return calls, failed
    message = obj.get("message")
    content = message.get("content") if isinstance(message, dict) else None
    kind = obj.get("type")
    if kind == "assistant" and isinstance(content, list):
        for block in content:
            if not isinstance(block, dict) or block.get("type") != "tool_use":
                continue
            call, args = block.get("id"), block.get("input")
            if not isinstance(call, str) or not call or not isinstance(args, dict):
                continue
            if block.get("name") == "Skill":
                skill = args.get("skill")
                if isinstance(skill, str) and skill:
                    calls.append(("tool", skill, call))
            elif block.get("name") == "Read":
                path = args.get("file_path")
                m = READ_RE.search(path) if isinstance(path, str) else None
                if m:
                    calls.append(("read", m.group(1), call))
    elif kind == "user":
        texts = []
        if isinstance(content, str):
            texts.append(content)
        elif isinstance(content, list):
            result = obj.get("toolUseResult")
            all_failed = isinstance(result, dict) and result.get("success") is False
            for block in content:
                if not isinstance(block, dict):
                    continue
                if block.get("type") == "text" and isinstance(block.get("text"), str):
                    texts.append(block["text"])
                elif block.get("type") == "tool_result" and isinstance(block.get("tool_use_id"), str):
                    if block.get("is_error") is True or all_failed:
                        failed.add(block["tool_use_id"])
        for text in texts:
            head = text.lstrip()[:2000]
            if not head.startswith("<command-"):
                continue
            m = SLASH_RE.search(head)
            call = obj.get("promptId") or obj.get("uuid")
            if m and isinstance(call, str) and call:
                calls.append(("slash", m.group(1), call))
    return calls, failed


class Lookup:
    """スキルの一覧との照合と、リポジトリの名前を、同じ値について 1 回だけ調べる。"""

    def __init__(self):
        self._skill, self._repo = {}, {}

    def is_skill(self, name, cwd):
        key = (name, cwd if ":" not in name else None)
        if key not in self._skill:
            self._skill[key] = skill_doc_path(name, cwd) is not None
        return self._skill[key]

    def repo(self, cwd):
        if cwd not in self._repo:
            self._repo[cwd] = repo_name(cwd)
        return self._repo[cwd]


# さかのぼりは、これらのどれも含まない行を、JSON として解釈せずに読み飛ばす(REQ-002-037)。順に、Skill の道具の名前・
# スキルの文書の読み取り・スラッシュの入力・失敗の印(is_error と、toolUseResult の success)である。
# 失敗の印の 2 つ目は、「"success":false」と「"success": false」を 1 回の検索で見るために、キーだけにしている。
# 行を 1 回調べるたびに行の全体を読むため、調べる文字列を増やすと、JSON として解釈するより遅くなる
NEEDLES = (b'"Skill"', b"SKILL.md", b"<command-name>", b"is_error", b'"success"')


def scan_lines(lines, fallback_conv, fallback_ts, lookup, prefilter=True):
    """行(バイト列)の列を読み、(記録の行の列, 数) を返す。数は、bad(解釈できなかった行)・skipped(読み飛ばした行)・
    bad_name(名前の書式に合わない呼び出し)・not_skill(今のスキルの一覧にないスラッシュの入力)である。
    timestamp を読めない行の ts は fallback_ts で、sessionId のない行の会話の id は fallback_conv で補う。
    前の行の値では補わない。読み飛ばす行によって、結果が変わらないようにするためである。"""
    rows, failed = [], set()
    counts = {"bad": 0, "skipped": 0, "bad_name": 0, "not_skill": 0}
    for raw in lines:
        if prefilter:
            for needle in NEEDLES:
                if needle in raw:
                    break
            else:
                counts["skipped"] += 1
                continue
        elif not raw.strip():
            continue
        try:
            obj = json.loads(raw)
        except (ValueError, RecursionError):
            counts["bad"] += 1
            continue
        if not isinstance(obj, dict):
            continue
        calls, fails = calls_in_line(obj)
        failed |= fails
        if not calls:
            continue
        ts = norm_ts(obj.get("timestamp")) or fallback_ts
        cwd = obj.get("cwd") if isinstance(obj.get("cwd"), str) else None
        conv = obj.get("sessionId") if isinstance(obj.get("sessionId"), str) and obj.get("sessionId") else fallback_conv
        for via, skill, call in calls:
            if via == "slash" and skill.startswith("/"):
                skill = skill[1:]
            if not NAME_RE.match(skill) or len(skill) > MAX_FIELD:
                counts["bad_name"] += 1
                continue
            if via == "slash" and not lookup.is_skill(skill, cwd):
                counts["not_skill"] += 1
                continue
            row = make_row(ts, skill, via, "scan", conv=conv, call=call, cwd=cwd, repo=lookup.repo(cwd),
                           agent_id=obj.get("agentId"))
            if row is not None and row_key(row) is not None:
                rows.append(row)
    for row in rows:
        if row["via"] == "tool" and row.get("call") in failed:
            row["ok"] = False
    return rows, counts


def _epoch_ts(epoch):
    try:
        return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(epoch))
    except (ValueError, OverflowError, OSError):
        return None


def path_conv(rel):
    """ファイルの置き場から決まる会話の id(<会話の id>.jsonl、<会話の id>/subagents/…、<会話の id>.tar.zst)。"""
    parts = rel.replace(os.sep, "/").split("/")
    if "subagents" in parts and parts.index("subagents") > 0:
        return parts[parts.index("subagents") - 1]
    name = parts[-1]
    for suffix in (".tar.zst", ".jsonl"):
        if name.endswith(suffix):
            return name[:-len(suffix)]
    return name


def scan_plain(path, lookup):
    try:
        with open(path, "rb") as f:
            mtime = _epoch_ts(os.fstat(f.fileno()).st_mtime)
            return scan_lines(f, path_conv(path), mtime, lookup)
    except OSError as e:
        raise Unreadable(str(e))


def scan_archive(path, lookup):
    """保管庫(.tar.zst)を、ディスクに展開せずに、zstd の出力を tar の流れとして読む。"""
    import subprocess
    import tarfile
    rows, counts = [], {}
    try:
        proc = subprocess.Popen(list(ZSTD_CMD) + [path], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=subprocess.DEVNULL)
    except OSError as e:
        raise Unreadable(str(e))
    try:
        try:
            with tarfile.open(fileobj=proc.stdout, mode="r|") as tar:
                for member in tar:
                    if not member.isfile() or not member.name.endswith(".jsonl"):
                        continue
                    f = tar.extractfile(member)
                    if f is None:
                        continue
                    part, part_counts = scan_lines(f, path_conv(member.name), _epoch_ts(member.mtime), lookup)
                    rows.extend(part)
                    for name, n in part_counts.items():
                        counts[name] = counts.get(name, 0) + n
        except (tarfile.TarError, OSError, EOFError, ValueError) as e:
            raise Unreadable(str(e))
        if proc.wait() != 0:
            raise Unreadable("zstd が失敗した")
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait()
        proc.stdout.close()
    return rows, counts


def lower_priority():
    """最も低い CPU の優先度と入出力の優先度にする。変えられない環境では、そのまま続ける。"""
    try:
        os.nice(19)
    except (OSError, AttributeError):
        pass
    try:
        import subprocess
        subprocess.run(["ionice", "-c", "3", "-p", str(os.getpid())], stdin=subprocess.DEVNULL,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5)
    except (OSError, ValueError, subprocess.SubprocessError):
        pass


def list_targets(root, suffix, explicit, problems):
    """root の下の、名前が suffix で終わるファイルの列。読めないディレクトリは problems に足す。"""
    if not os.path.isdir(root):
        if explicit:
            problems.append(root)
        return []
    found = []
    for base, dirs, files in os.walk(root, onerror=lambda e: problems.append(getattr(e, "filename", None) or root)):
        dirs.sort()
        for name in sorted(files):
            if name.endswith(suffix):
                found.append(os.path.join(base, name))
    return found


def load_state(directory):
    data = _read_json(os.path.join(directory, STATE_FILE))
    files = data.get("files") if isinstance(data, dict) and data.get("v") == 1 else None
    return files if isinstance(files, dict) else {}


def save_state(directory, files):
    os.makedirs(directory, mode=0o700, exist_ok=True)
    tmp = os.path.join(directory, "%s.%d.tmp" % (STATE_FILE, os.getpid()))
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump({"v": 1, "files": files}, f, ensure_ascii=False)
    os.replace(tmp, os.path.join(directory, STATE_FILE))


def _raise_exit(signum, frame):
    raise SystemExit(128 + signum)


def cmd_scan(args):
    import signal
    lower_priority()
    try:
        signal.signal(signal.SIGTERM, _raise_exit)
    except (ValueError, OSError):
        pass
    directory = usage_dir()
    explicit = args.projects is not None or args.archive is not None
    if explicit:
        projects, archive = args.projects, args.archive
    else:
        projects = os.path.join(home_dir(), ".claude", "projects")
        archive = os.path.join(home_dir(), ".claude", "transcript-archive")
    problems = []
    targets = []
    if projects is not None:
        root = os.path.abspath(projects)
        targets += [("plain", p, path_conv(os.path.relpath(p, root))) for p in list_targets(root, ".jsonl", explicit, problems)]
    if archive is not None:
        root = os.path.abspath(archive)
        targets += [("archive", p, path_conv(os.path.relpath(p, root))) for p in list_targets(root, ".tar.zst", explicit, problems)]
    for p in problems:
        sys.stderr.write("読めなかった: %s\n" % p)
    unreadable = len(problems)

    existing, _ = load_rows(directory)
    known = set()
    hook_keys = set()
    for row in existing:
        key = row_key(row)
        if key is not None:
            known.add(key)
            if row.get("source") == "hook":
                hook_keys.add(key)
    del existing

    state = {} if args.full else load_state(directory)
    saved = dict(state) if not args.full else load_state(directory)
    lookup = Lookup()
    found = set()
    read_files = unchanged = appended = already = unwritten = reread = 0
    totals = {"bad": 0, "bad_name": 0, "not_skill": 0}
    conv_total, conv_read = {}, {}
    dirty = 0
    last_save = time.monotonic()
    try:
        for kind, path, conv in targets:
            conv_total[conv] = conv_total.get(conv, 0) + 1
            try:
                st = os.stat(path)
                signature = [st.st_size, st.st_mtime_ns]
                if state.get(path) == signature:
                    unchanged += 1
                    continue
                rows, counts = scan_archive(path, lookup) if kind == "archive" else scan_plain(path, lookup)
            except (Unreadable, OSError):
                unreadable += 1
                sys.stderr.write("読めなかった: %s\n" % path)
                continue
            read_files += 1
            for name in totals:
                totals[name] += counts.get(name, 0)
            conv_read[conv] = conv_read.get(conv, 0) + 1
            new = []
            for row in rows:
                key = row_key(row)
                if key in found:
                    continue
                found.add(key)
                if key in known:
                    already += 1
                else:
                    known.add(key)
                    new.append(row)
            wrote = append_rows(new) if new else 0
            appended += wrote
            unwritten += len(new) - wrote
            # 状態は、そのファイルの行を追記し終えたあとに書く。途中で止まったファイルは、次に全部読まれる。
            # 行を書けなかったファイルには、読んだ印を付けない。次の回に読み直すためである。
            # スラッシュの入力を「今の一覧にない」ために書かなかったファイルには、印を付ける。組み込みのコマンド
            # (/model など)はほとんどの会話にあり、印を付けないと、毎回ほぼ全部のファイルを読み直すためである
            if wrote < len(new):
                reread += 1
                if saved.pop(path, None) is not None:
                    dirty += 1
            else:
                saved[path] = signature
                dirty += 1
            if dirty >= 200 or time.monotonic() - last_save > 30:
                save_state(directory, saved)
                dirty, last_save = 0, time.monotonic()
    finally:
        if dirty:
            save_state(directory, saved)

    if unchanged:
        whole = set(c for c, n in conv_total.items() if conv_read.get(c, 0) == n)
        missing = sum(1 for k in hook_keys if k not in found and k[0] in whole)
    else:
        missing = sum(1 for k in hook_keys if k not in found)
    out = [
        "読んだファイルの数: %d" % read_files,
        "読めなかったファイルの数: %d" % unreadable,
        "解釈できなかった行の数: %d" % totals["bad"],
        "見つけた呼び出しの数: %d" % len(found),
        "追記した行の数: %d" % appended,
        "既に記録にあった呼び出しの数: %d" % already,
        "名前の書式に合わないため書かなかった呼び出しの数: %d" % totals["bad_name"],
        "スキルの一覧にないため書かなかったスラッシュの入力の数: %d" % totals["not_skill"],
        "書けなかった行の数: %d" % unwritten,
        "次の回にも読み直すファイルの数: %d" % reread,
        "フックの行が記録にあるのにトランスクリプトで見つからなかった呼び出しの数: %d" % missing,
    ]
    if unchanged:
        out.append("変わっていないため読まなかったファイルの数: %d" % unchanged)
        out.append("注: 差分だけを読んだため、見つからなかった呼び出しの数は、全部のファイルをこの回に読んだ会話の分だけである(全部を数えるには --full)")
    sys.stdout.write("\n".join(out) + "\n")
    return 1 if unreadable else 0


# ----------------------------------------------------------------------
# report: 集計
# ----------------------------------------------------------------------
def local_date(ts):
    """UTC の ts を、このマシンの時刻帯(TZ)の日付にする。"""
    import calendar
    return time.strftime("%Y-%m-%d", time.localtime(calendar.timegm(time.strptime(ts, "%Y-%m-%dT%H:%M:%SZ"))))


def under(path, prefixes):
    return isinstance(path, str) and any(path == p or path.startswith(p + "/") for p in prefixes)


def read_names(path):
    with open(path, "r", encoding="utf-8") as f:
        names = []
        for line in f:
            name = line.strip()
            if name and not name.startswith("#") and name not in names:
                names.append(name)
        return names


def summarize(rows, names, prefixes, since, until):
    stats = {}

    def entry(skill):
        if skill not in stats:
            stats[skill] = {"skill": skill, "count": 0, "hook": 0, "scan": 0, "last_ts": None, "places": {},
                            "read": 0, "trial": 0}
        return stats[skill]

    total = {"count": 0, "hook": 0, "scan": 0, "failed": 0}
    for row in dedupe(rows):
        if since or until:
            day = local_date(row["ts"])
            if (since and day < since) or (until and day > until):
                continue
        trial = under(row.get("cwd"), prefixes)
        if row["via"] == "read":
            if not trial:
                entry(row["skill"])["read"] += 1
            continue
        if row.get("ok") is False:
            if not trial:
                total["failed"] += 1
            continue
        e = entry(row["skill"])
        if trial:
            e["trial"] += 1
            continue
        source = "hook" if row.get("source") == "hook" else "scan"
        e["count"] += 1
        e[source] += 1
        total["count"] += 1
        total[source] += 1
        if e["last_ts"] is None or row["ts"] > e["last_ts"]:
            e["last_ts"] = row["ts"]
        place = row.get("repo") or row.get("cwd") or "(場所の記録なし)"
        e["places"][place] = e["places"].get(place, 0) + 1
    for name in names or []:
        entry(name)
    skills = []
    for e in sorted(stats.values(), key=lambda e: (-e["count"], e["skill"])):
        places = sorted(e["places"].items(), key=lambda kv: (-kv[1], kv[0]))
        skills.append({"skill": e["skill"], "count": e["count"], "hook": e["hook"], "scan": e["scan"],
                       "last_used": local_date(e["last_ts"]) if e["last_ts"] else None,
                       "places": [{"place": p, "count": n} for p, n in places],
                       "read": e["read"], "trial": e["trial"]})
    result = {"skills": skills, "total": total, "unused": None, "unlisted": None}
    if names is not None:
        listed = set(names)
        result["unused"] = sorted(s["skill"] for s in skills if s["count"] == 0 and s["skill"] in listed)
        result["unlisted"] = sorted(s["skill"] for s in skills if s["skill"] not in listed)
    return result


def cmd_report(args):
    for value in (args.since, args.until):
        if value is not None and not DATE_RE.match(value):
            sys.stderr.write("日付は YYYY-MM-DD で渡す: %s\n" % value)
            return 2
    names = None
    if args.names is not None:
        try:
            names = read_names(args.names)
        except (OSError, UnicodeDecodeError):
            sys.stderr.write("スキルの名前の一覧を読めなかった: %s\n" % args.names)
            return 2
    directory = usage_dir()
    if not event_files(directory):
        if args.json:
            json.dump({"skills": [], "total": {"count": 0, "hook": 0, "scan": 0, "failed": 0}, "unused": None,
                       "unlisted": None, "records": 0, "message": "記録が 0 件である"}, sys.stdout, ensure_ascii=False)
            sys.stdout.write("\n")
        else:
            sys.stdout.write("記録が 0 件である(%s)\n" % directory)
        return 0
    rows, skipped = load_rows(directory)
    prefixes = [os.path.expanduser(p).rstrip("/") for p in list(TRIAL_DEFAULTS) + list(args.trial_prefix or [])]
    result = summarize(rows, names, [p for p in prefixes if p], args.since, args.until)
    report_skipped(skipped)
    if args.json:
        result["skipped_lines"] = skipped
        result["period"] = {"since": args.since, "until": args.until}
        json.dump(result, sys.stdout, ensure_ascii=False, indent=1)
        sys.stdout.write("\n")
        return 0
    out = ["\t".join(("スキル", "回数", "うち hook", "うち scan", "最後に使われた日", "使われた場所と回数",
                      "文書を読んだ回数", "試験での回数"))]
    for s in result["skills"]:
        places = "、".join("%s %d" % (p["place"], p["count"]) for p in s["places"]) or "-"
        out.append("\t".join((s["skill"], str(s["count"]), str(s["hook"]), str(s["scan"]), s["last_used"] or "-",
                              places, str(s["read"]), str(s["trial"]))))
    t = result["total"]
    out.append("合計: 回数 %d(うち hook %d、うち scan %d)、失敗した呼び出し %d" % (t["count"], t["hook"], t["scan"], t["failed"]))
    if names is not None:
        out.append("実績のないスキル: %d" % len(result["unused"]))
        out.extend("  " + n for n in result["unused"])
        out.append("記録にあるが一覧にない名前: %d" % len(result["unlisted"]))
        out.extend("  " + n for n in result["unlisted"])
    sys.stdout.write("\n".join(out) + "\n")
    return 0


# ----------------------------------------------------------------------
# session: セッションの分の取り出し
# ----------------------------------------------------------------------
class NoSession(Exception):
    pass


def session_ids(args):
    """(Tower のセッションの id, 会話の id)。引数で渡されたら、環境変数の代わりにそれを使う。"""
    if args.conv or args.tower:
        tower, conv = args.tower or None, args.conv or None
    else:
        tower = os.environ.get("CLAUDE_TOWER_SESSION_ID") or None
        conv = os.environ.get("CLAUDE_CODE_SESSION_ID") or None
    if not tower and not conv:
        raise NoSession()
    return tower, conv


def session_skills(rows, tower, conv, since=None):
    """そのセッションが呼んだスキルの名前(重複なし、文字コードの順)。文書の読み取りと、失敗した呼び出しは除く。"""
    convs = set()
    if conv:
        convs.add(conv)
    if tower:
        for row in rows:
            if row.get("tower") == tower and isinstance(row.get("conv"), str):
                convs.add(row["conv"])
    names = set()
    for row in dedupe(rows):
        mine = row.get("conv") in convs or (tower and row.get("tower") == tower)
        if not mine or row["via"] == "read" or row.get("ok") is False:
            continue
        if since and row["ts"] < since:
            continue
        names.add(row["skill"])
    return sorted(names)


def parse_since(value):
    if value is None:
        return None
    ts = norm_ts(value)
    if ts is None:
        raise ValueError(value)
    return ts


def _err(text):
    sys.stderr.write("エラー: %s\n" % text)


def cmd_session(args):
    try:
        since = parse_since(args.since)
    except ValueError:
        _err("開始の時刻は ISO 8601 で渡す(例: 2026-12-21T02:00:00Z): %s" % args.since)
        return 2
    try:
        tower, conv = session_ids(args)
    except NoSession:
        _err(NO_SESSION_TEXT)
        return 2
    rows, skipped = load_rows(usage_dir())
    report_skipped(skipped)
    names = session_skills(rows, tower, conv, since)
    if names:
        sys.stdout.write("\n".join(names) + "\n")
    return 0


# ----------------------------------------------------------------------
# fill: 成果物の節点に値を入れる
# ----------------------------------------------------------------------
NODE_KINDS = ("artifact", "feature")  # feature は、v2 の書き方の実装の節点である
UNSAFE_VALUE_RE = re.compile(r"[,\[\]{}#\"'\\]")
NO_SESSION_TEXT = "セッションを特定できない(CLAUDE_TOWER_SESSION_ID と CLAUDE_CODE_SESSION_ID が空で、--conv も --tower もない)"
FM_RE = re.compile(r"\A---\r?\n(.*?\r?\n)?---[ \t]*(?:\r?\n|\Z)", re.S)


def _scalar(value):
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        return value[1:-1]
    return value


def _uncomment(value):
    """値の後ろのコメントを除く。引用符で始まる値は、そのままにする。"""
    if not value.strip().startswith(("\"", "'")):
        value = re.sub(r"\s+#.*$", "", value)
    return value.strip()


def _skill_value(value):
    """skills の 1 つの値。引用符つきの値は、区切りの位置を取り違えうるため、受け付けない。"""
    if "\"" in value or "'" in value:
        raise ValueError("skills に引用符つきの値がある")
    return value.strip()


def _parse_node(text):
    """(kind, skills の値か None, frontmatter の行の列, skills の行の範囲か None, frontmatter の前後)。
    frontmatter の書き方は、議論のグラフの道具と同じ部分集合(スカラー・[a, b] の列・"- " の列)である。"""
    m = FM_RE.match(text)
    if not m:
        raise ValueError("frontmatter(--- で囲んだ部分)がない")
    head = m.group(1) or ""
    lines = head.splitlines(True)
    kind, skills, span, key = None, None, None, None
    for i, line in enumerate(lines):
        bare = line.rstrip("\r\n")
        if not bare.strip() or bare.lstrip().startswith("#"):
            continue
        item = re.match(r"\s+-\s+(.*)$", bare)
        if item:
            if key is None:
                raise ValueError("列の項目の前にキーがない")
            if key == "skills":
                # 列が続いている間のコメント行と空行も、置き換えの範囲に含める。後ろの項目を、孤立させて残さない
                skills.append(_skill_value(_uncomment(item.group(1))))
                span = (span[0], i + 1)
            continue
        kv = re.match(r"([A-Za-z_]+):\s*(.*)$", bare)
        if not kv:
            raise ValueError("読めない行: %s" % bare)
        key, value = kv.group(1), _uncomment(kv.group(2))
        if value.startswith("[") and not value.endswith("]"):
            raise ValueError("[ ] が閉じていない")
        if key == "kind" and kind is None:
            kind = _scalar(value)
        elif key == "skills":
            if span is not None:
                raise ValueError("skills のキーが 2 回ある")
            span = (i, i + 1)
            if value == "":
                skills = []
            elif value.startswith("["):
                skills = [_skill_value(x) for x in value[1:-1].split(",") if x.strip()]
            else:
                skills = [_skill_value(value)]
    start = text.index("\n") + 1
    return kind, skills, lines, span, (text[:start], text[start + len(head):])


def read_node(text):
    """節点の (kind, skills の値か None)。frontmatter を解釈できなければ ValueError。"""
    kind, skills, _, _, _ = _parse_node(text)
    return kind, skills


def _format_name(name):
    """列に書く形。名前の書式に合わない、既にある値は、そのまま書けるときだけ残す。引用符では囲まない。"""
    if NAME_RE.match(name):
        return name
    if not name or name != name.strip() or UNSAFE_VALUE_RE.search(name):
        raise ValueError("skills に、そのまま書けない値がある")
    return name


def rewrite_skills(text, names):
    """frontmatter の skills を、既にある値と names の和集合(重複なし、文字コードの順)にした文書を返す。
    変える必要がなければ、渡された文書そのものを返す。skills の行のほかは 1 文字も変えない。"""
    _, existing, lines, span, (before, after) = _parse_node(text)
    merged = sorted(set(existing or []) | set(names))
    newline = "\r\n" if before.endswith("\r\n") else "\n"
    line = "skills: [%s]" % ", ".join(_format_name(n) for n in merged) + newline
    if span is None:
        if lines and not lines[-1].endswith(("\n", "\r")):
            lines[-1] += newline
        lines = lines + [line]
    else:
        if lines[span[0]:span[1]] == [line]:
            return text
        lines = lines[:span[0]] + [line] + lines[span[1]:]
    return before + "".join(lines) + after


def github_slug(url):
    """origin の URL から、GitHub の owner/name を取り出す。GitHub でなければ None。"""
    if not isinstance(url, str):
        return None
    m = re.match(r"^(?:git@github\.com:|ssh://git@github\.com/|https://(?:[^@/\s]+@)?github\.com/)"
                 r"([A-Za-z0-9][A-Za-z0-9-]*)/([A-Za-z0-9._-]+?)(?:\.git)?/?\Z", url.strip())
    if not m or m.group(2) in (".", ".."):
        return None
    return "%s/%s" % (m.group(1), m.group(2))


class Visibility:
    """リポジトリの公開範囲を調べる。確かめられないものは None(公開として扱う)。"""

    def __init__(self):
        self._slug = {}

    @staticmethod
    def _run(argv, timeout):
        import subprocess
        try:
            r = subprocess.run(argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                               timeout=timeout)
        except (OSError, subprocess.SubprocessError):
            return None
        return r.stdout.decode("utf-8", "replace") if r.returncode == 0 else None

    def of_slug(self, slug):
        if slug not in self._slug:
            result = None
            out = self._run(["gh", "api", "repos/" + slug], 20)
            try:
                data = json.loads(out) if out else None
            except ValueError:
                data = None
            if isinstance(data, dict):
                if data.get("private") is False and data.get("visibility") == "public":
                    result = "public"
                elif data.get("private") is True and data.get("visibility") in ("private", "internal"):
                    result = "private"
            self._slug[slug] = result
        return self._slug[slug]

    def of_dir(self, directory):
        """directory を含む作業ツリーの origin のリポジトリの公開範囲。"""
        url = self._run(["git", "-C", directory, "config", "--get", "remote.origin.url"], 10)
        slug = github_slug(url) if url else None
        return self.of_slug(slug) if slug else None

    def skill_is_public(self, name):
        """SKILL.md の実体が、公開のリポジトリの作業ツリーにあり、git に入っていると確かめられたか。"""
        doc = skill_doc_path(name, os.getcwd())
        if not doc:
            return False
        real = os.path.realpath(doc)
        directory = os.path.dirname(real)
        if self._run(["git", "-C", directory, "ls-files", "--error-unmatch", "--", os.path.basename(real)], 10) is None:
            return False
        return self.of_dir(directory) == "public"


def cmd_fill(args):
    """標準エラーの行は、終了コード 2 で終わるときは「エラー: 」で、0 で終わるときは「注意: 」で始める。"""
    if not args.nodes:
        _err("節点のファイルを 1 つ以上指定する")
        return 2
    try:
        since = parse_since(args.since)
    except ValueError:
        _err("開始の時刻は ISO 8601 で渡す(例: 2026-12-21T02:00:00Z): %s" % args.since)
        return 2
    directory = usage_dir()
    if not os.path.isdir(directory):
        # 記録がないことと、0 件であることを区別する。欄を書かずに、終了処理を続けさせる
        sys.stdout.write("記録がない(%s がない)ため、skills の欄を書かない\n" % directory)
        return 0
    try:
        tower, conv = session_ids(args)
    except NoSession:
        _err(NO_SESSION_TEXT)
        return 2
    nodes, wrong, seen = [], [], set()
    for path in args.nodes:
        try:
            # 節点がシンボリックリンクなら、実体を読み書きする。リンクは残す。同じ実体は 1 回だけ書く
            real = os.path.realpath(path)
            if real in seen:
                continue
            with open(real, "rb") as f:
                text = f.read().decode("utf-8")
            if "\r" in text.replace("\r\n", ""):
                raise ValueError("改行の形を読めない")
            kind, _ = read_node(text)
            if kind not in NODE_KINDS:
                raise ValueError("kind が artifact でも feature でもない")
            rewrite_skills(text, [])  # 書き換えられない値は、どの節点も書く前に見つける
            seen.add(real)
            nodes.append((path, real, text))
        except (OSError, ValueError) as e:
            wrong.append((path, "読めない" if isinstance(e, (OSError, UnicodeDecodeError)) else str(e)))
    if wrong:
        for path, reason in wrong:
            _err("節点の指定の誤り: %s(%s)" % (path, reason))
        return 2
    rows, skipped = load_rows(directory)
    report_skipped(skipped, "注意: ")
    names = session_skills(rows, tower, conv, since)
    visibility = Visibility()
    public_names = None
    for path, real, text in nodes:
        candidates = names
        # 公開範囲は、実体のあるリポジトリで判定する
        if visibility.of_dir(os.path.dirname(real)) != "private":
            if public_names is None:
                public_names = [n for n in names if visibility.skill_is_public(n)]
            candidates = public_names
            removed = len(names) - len(candidates)
            if removed:
                sys.stderr.write("注意: %s: 公開のスキルと確かめられなかった名前を除いた。除いた名前の数: %d\n" % (path, removed))
        good = []
        for name in candidates:
            if NAME_RE.match(name):
                good.append(name)
            else:
                sys.stderr.write("注意: %s: 名前の書式に合わないため書かない: %s\n" % (path, name))
        new_text = rewrite_skills(text, good)
        if new_text is text:
            sys.stdout.write("%s: 変更なし\n" % path)
            continue
        tmp = "%s.%d.tmp" % (real, os.getpid())
        mode = os.stat(real).st_mode & 0o777
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, mode)
        try:
            with os.fdopen(fd, "wb") as f:
                f.write(new_text.encode("utf-8"))
            os.replace(tmp, real)
        except BaseException:
            try:
                os.remove(tmp)
            except OSError:
                pass
            raise
        sys.stdout.write("%s: skills にこのセッションの %d 件を入れた\n" % (path, len(good)))
    return 0


# ----------------------------------------------------------------------
def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["hook"]:
        return run_hook()
    import argparse
    parser = argparse.ArgumentParser(prog="skill-usage.py", description="スキルの利用の記録")
    sub = parser.add_subparsers(dest="command")
    sub.add_parser("hook", help="フックの受け口(標準入力にフックの入力)")
    p = sub.add_parser("scan", help="トランスクリプトと保管庫から、記録にない呼び出しを足す")
    p.add_argument("--projects", metavar="DIR", help="トランスクリプトのディレクトリ(渡すと、渡した場所だけを読む)")
    p.add_argument("--archive", metavar="DIR", help="保管庫のディレクトリ(渡すと、渡した場所だけを読む)")
    p.add_argument("--full", action="store_true", help="前に読んだファイルも、全部読み直す")
    p = sub.add_parser("report", help="スキルごとに集計する")
    p.add_argument("--names", metavar="FILE", help="スキルの名前の一覧(1 行に 1 つ)")
    p.add_argument("--trial-prefix", metavar="DIR", action="append", help="試験の場所の接頭辞(何度でも)")
    p.add_argument("--since", metavar="YYYY-MM-DD", help="開始の日(このマシンの時刻帯)")
    p.add_argument("--until", metavar="YYYY-MM-DD", help="終了の日(この日を含む)")
    p.add_argument("--json", action="store_true", help="JSON で出力する")
    for name, text in (("session", "セッションが呼んだスキルの名前を出力する"), ("fill", "成果物の節点の skills に値を入れる")):
        p = sub.add_parser(name, help=text)
        p.add_argument("--conv", metavar="ID", help="会話の id(環境変数の代わりに使う)")
        p.add_argument("--tower", metavar="ID", help="Tower のセッションの id(環境変数の代わりに使う)")
        p.add_argument("--since", metavar="TIME", help="開始の時刻(ISO 8601。これ以後の行だけを対象にする)")
        if name == "fill":
            p.add_argument("nodes", metavar="NODE", nargs="*", help="成果物の節点のファイル(1 つ以上)")
    args = parser.parse_args(argv)
    if args.command is None:
        parser.print_usage(sys.stderr)
        return 2
    return {"scan": cmd_scan, "report": cmd_report, "session": cmd_session, "fill": cmd_fill}[args.command](args)


if __name__ == "__main__":
    if sys.argv[1:2] == ["hook"]:
        try:
            run_hook()
        except BaseException:
            pass
        os._exit(0)
    sys.exit(main())
