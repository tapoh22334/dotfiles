#!/usr/bin/env python3
"""セッションのフック(secret-guard.py)が誤って止める件数と、フックの時間を測る。measure.sh が呼ぶ。

AC-44(QS-002-003): セッションの記録(.jsonl)から Bash の道具の呼び出しのコマンドを取り出し、
フックの判定の関数に 1 件ずつ渡す。コマンドは実行しない。
AC-48(QS-002-017): 通したコマンドの先頭の 100 件と、100 KB の長さのコマンドを、フックのプロセスに渡し、時間を測る。

判定は、secret-guard.py を読み込み、1 つのプロセスの中で関数を呼ぶ。1 件ずつプロセスを起動すると、
数千件で数十分かかるためである。AC-48 は、同じコマンドをフックのプロセスにも渡すため、2 つの判定の一致も確かめる。

出力と結果のファイルに書くのは、件数・分類・時間・骨組みだけである。
記録の中身(コマンドの文字列、引数、ファイルの内容)と、記録のファイルの場所は、どこにも書かない。

骨組みは、止めたコマンドから次の語だけを残し、ほかの語を _ に置き換えた文字列である(nfr.md の QS-002-003)。
  単純なコマンドの先頭の語、git の下位コマンド、オプションの名前(= より前)、区切りの記号、
  秘密を入れる慣習の名前に一致した引数
nfr.md の定義より、次の 4 点で残す語を狭めた。記録の中身と、非公開の名前が残らないようにするためである。
  - 先頭の語は、シェルの組み込みか、システムの場所にあるコマンドの名前のときだけ残す。ほかは ? にする
  - 慣習の名前に一致した引数は、末尾の要素そのものではなく、一致した型(.env.*、*.pem、id_rsa* など)で書く
  - 短いオプションに続けて書いた値(-m に続く文など)は残さない
  - フックが当たらなかった単純なコマンドは、先頭の語だけを書く
git config の core.hooksPath という名前と、その値のうち /dev/null と空は、分類に要るため残す。
"""
import argparse
import datetime
import hashlib
import importlib.util
import json
import os
import re
import shutil
import statistics
import subprocess
import sys
import time

sys.dont_write_bytecode = True  # secret-guard.py の隣に __pycache__ を作らない

MARK_BYPASS = "[省く]"
MARK_DISPLAY = "[表示]"
MIN_UNIQUE = 1000
TIMED_COMMANDS = 100
LONG_COMMAND_BYTES = 100 * 1024
SKELETON_MAX = 600
CLASS_STOP = "stop"
CLASS_NOSTOP = "nostop"
CLASS_UNKNOWN = "unclassified"

BUILTINS = set(". : [ [[ alias bg break builtin case cd command continue declare do done echo elif else esac eval "
               "exec exit export false fi for function getopts hash if local printf pushd popd pwd read readonly "
               "return set shift source test then time trap true type typeset ulimit umask unalias unset until "
               "wait while { } !".split())
SYSTEM_DIRS = ("/usr/", "/bin/", "/sbin/", "/home/linuxbrew/", "/opt/homebrew/", "/snap/")
GIT_SUBS = set("add am apply bisect blame branch cat-file checkout cherry-pick clean clone commit config describe "
               "diff diff-tree fetch for-each-ref format-patch gc grep hook init log ls-files ls-remote ls-tree "
               "merge merge-base mv notes pull push range-diff rebase reflog remote reset restore rev-list "
               "rev-parse revert rm shortlog show show-ref sparse-checkout stash status submodule switch "
               "symbolic-ref tag update-index update-ref worktree".split())
GIT_CONFIG_SUBS = {"get", "set", "unset", "list", "edit", "rename-section", "remove-section"}
SINGLE_DASH_LONG = {"-exec", "-execdir", "-ok", "-okdir", "-name", "-iname", "-path", "-type", "-maxdepth",
                    "-mindepth", "-print", "-print0", "-newer", "-mtime", "-size", "-not", "-delete", "-prune"}
SSH_VALUE = "bcDEeFIiJLlmOopQRSWw"  # secret-guard.py の ssh_command と同じ
FIXED_NAMES = {".env_file", ".envrc", ".credentials", ".credentials.json", ".credentials_rsaparams", "credentials",
               ".git-credentials", "cloudflare.ini", ".netrc", ".pgpass"}
LONG_OPTION_RE = re.compile("--[A-Za-z][A-Za-z0-9-]{0,39}")
SHORT_OPTION_RE = re.compile("[A-Za-z0-9]{1,3}")
COMMAND_RE = re.compile("[A-Za-z0-9_.+-]{1,40}")
KEY_RE = re.compile("id_(rsa|ed25519|ecdsa|dsa)(.*)")
EXT_RE = re.compile("[.](pem|key|p12|pfx|p8|ppk|kdbx|tfvars)$")

_which = {}


def load_guard(path):
    spec = importlib.util.spec_from_file_location("secret_guard", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ---- 骨組み ----

def command_name(g, word):
    """先頭の語を、残してよい名前のときだけ返す。ほかは ? を返す。"""
    name = os.path.basename(word)
    if name in BUILTINS or name in g.DISPLAY or name in g.SHELLS or name in g.WRAPPERS or name in g.KEYWORDS:
        return name
    if name in ("git", "ssh", "find", "printenv"):
        return name
    if not COMMAND_RE.fullmatch(name):
        return "?"
    if name not in _which:
        found = shutil.which(name)
        _which[name] = bool(found) and os.path.realpath(found).startswith(SYSTEM_DIRS)
    return name if _which[name] else "?"


def sensitive_class(g, word):
    """秘密を入れる慣習の名前に一致した語を、一致した型で返す。一致しなければ None を返す。"""
    path = word
    if not g.is_sensitive(path):
        path = word.rsplit(":", 1)[-1]  # HEAD:<場所> の形
        if not g.is_sensitive(path):
            return None
    base = os.path.basename(path)
    if base in FIXED_NAMES:
        return base
    if base == ".env":
        return ".env"
    if base.startswith(".env."):
        return ".env.*"
    m = KEY_RE.fullmatch(base)
    if m:
        return "id_" + m.group(1) + ("*" if m.group(2) else "")
    m = EXT_RE.search(base)
    if m:
        return "*." + m.group(1)
    return ".secrets/*"


def option(word, value_chars=None):
    """オプションの名前だけを返す。value_chars は、値を取る短いオプションの文字である(git の下位コマンドで使う)。"""
    if word == "--":
        return word
    if word.startswith("--"):
        name, eq, _ = word.partition("=")
        if LONG_OPTION_RE.fullmatch(name):
            return name + ("=_" if eq else "")
        return "--?"
    if word in SINGLE_DASH_LONG:
        return word
    body = word[1:]
    if value_chars is not None:
        kept = ""
        for k, ch in enumerate(body):
            if not (ch.isascii() and ch.isalnum()) or k >= 8:
                kept += "~"
                break
            kept += ch
            if ch in value_chars:
                if k < len(body) - 1:
                    kept += "_"  # 続けて書いた値
                break
        return "-" + kept
    if SHORT_OPTION_RE.fullmatch(body):
        return word
    first = body[0] if body[0].isascii() and body[0].isalnum() else "?"
    return "-" + first + "~"


def plain(g, word, value_chars=None):
    if word.startswith("-") and len(word) > 1:
        return option(word, value_chars)
    return sensitive_class(g, word) or "_"


def config_value(value):
    key = value.split("=", 1)[0].strip().lower()
    return "core.hooksPath=_" if key == "core.hookspath" else "_"


def render_git(g, args):
    out, i = [], 0
    while i < len(args) and args[i].startswith("-"):
        a = args[i]
        if a in ("-c", "--config-env"):
            out.append(a)
            if i + 1 < len(args):
                out.append(config_value(args[i + 1]))
            i += 2
        elif a.startswith("--config-env="):
            out.append("--config-env=" + config_value(a.split("=", 1)[1]))
            i += 1
        elif a in g.GIT_GLOBAL_VALUE:
            out.append(a)
            if i + 1 < len(args):
                out.append("_")
            i += 2
        else:
            out.append(option(a))
            i += 1
    if i >= len(args):
        return out
    sub, rest = args[i], args[i + 1:]
    out.append(sub if sub in GIT_SUBS else "?")
    if sub in g.GUARDED:
        value_chars = g.GUARDED[sub][0] + g.OPTIONAL_VALUE
        out += [plain(g, a, value_chars) for a in rest]
    elif sub == "config":
        after_key = False
        for a in rest:
            if a.lower() == "core.hookspath":
                out.append("core.hooksPath")
                after_key = True
                continue
            if after_key and a in ("", "/dev/null"):
                out.append(a or "''")
            elif a in GIT_CONFIG_SUBS:
                out.append(a)
            else:
                out.append(plain(g, a))
            after_key = False
    else:
        out += [plain(g, a) for a in rest]
    return out


def render_args(g, name, args, depth):
    out = [plain(g, a) for a in args]
    if name in g.SHELLS:
        script = g.shell_script(args)
        if script is not None:
            for k, a in enumerate(args):
                if a is script:
                    out[k] = "{ " + skeleton(g, script, depth + 1) + " }"
                    break
    elif name == "eval":
        out = ["{ " + skeleton(g, " ".join(args), depth + 1) + " }"] if args else []
    elif name == "ssh":
        i = 0
        while i < len(args) and args[i].startswith("-"):
            i += 2 if len(args[i]) == 2 and args[i][1] in SSH_VALUE else 1
        if i + 1 < len(args):
            out = out[:i] + ["_", "{ " + skeleton(g, " ".join(args[i + 1:]), depth + 1) + " }"]
    elif name == "find":
        i = 0
        while i < len(args):
            if args[i] in ("-exec", "-execdir", "-ok", "-okdir"):
                j = i + 1
                while j < len(args) and args[j] not in (";", "+"):
                    j += 1
                out[i + 1:j] = render_words(g, args[i + 1:j], depth + 1)[0]
                if j < len(args):
                    out[j] = args[j]
                i = j
            i += 1
    elif name == "git":
        out = render_git(g, args)
    return out


def render_words(g, words, depth):
    """(語ごとの骨組みの列, コマンドの名前の位置) を返す。"""
    _, rest, _ = g.strip_prefix(words)
    start = len(words) - len(rest)
    out = []
    for w in words[:start]:
        m = g.ASSIGN_RE.match(w)
        if m:
            out.append(m.group(1) + "=_")
        elif w in g.KEYWORDS:
            out.append(w)
        elif os.path.basename(w) in g.WRAPPERS:
            out.append(os.path.basename(w))
        elif w.startswith("-") and len(w) > 1:
            out.append(option(w))
        else:
            out.append("_")
    if rest:
        name = os.path.basename(rest[0])
        out.append(command_name(g, rest[0]))
        out += render_args(g, name, rest[1:], depth)
    return out, start


def squeeze(parts):
    out = []
    for p in parts:
        if p in ("_", ";", "…") and out and out[-1] == p:
            continue
        out.append(p)
    return out


def render_segment(g, items, depth):
    """1 つの単純なコマンドの骨組みを返す。(文字列, フックが当たったか)"""
    words = [it[1] for it in items if it[0] == "w"]
    inputs = [it[2] for it in items if it[0] == "r" and it[1] == "<" and it[2] is not None]
    found = g.Found()
    g.check_words(words, inputs, found, depth)
    rendered, start = render_words(g, words, depth)
    if not (found.bypass or found.display):
        return (rendered[start] if start < len(rendered) else (rendered[0] if rendered else "_")), False
    _, rest, _ = g.strip_prefix(words)
    name = os.path.basename(rest[0]) if rest else ""
    nested = name == "eval" or name == "ssh" or (name in g.SHELLS and g.shell_script(rest[1:]) is not None)
    out = []
    if not nested:  # 入れ子のコマンドは、中の単純なコマンドに印を付ける
        if found.bypass:
            out.append(MARK_BYPASS)
        if found.display:
            out.append(MARK_DISPLAY)
    k = 0
    for it in items:
        if it[0] == "w":
            out.append(rendered[k])
            k += 1
        else:
            out.append(it[1])
            if it[2] is not None:
                out.append((sensitive_class(g, it[2]) if it[1] == "<" else None) or "_")
    return " ".join(squeeze(out)), True


def skeleton(g, command, depth=0):
    if depth > g.MAX_DEPTH:
        return "…"
    try:
        tokens = g.tokenize(g.strip_heredocs(command))
    except ValueError:
        return "(分けられない)"
    parts, items = [], []  # parts は (文字列, フックが当たったか, 区切りの記号か)

    def flush():
        nonlocal items
        if items:
            text, hit = render_segment(g, items, depth)
            parts.append((text, hit, False))
        items = []

    i = 0
    while i < len(tokens):
        kind, value = tokens[i]
        if kind == "w":
            items.append(("w", value))
        elif value in g.SEPARATORS:
            flush()
            parts.append((value, False, True))
        elif i + 1 < len(tokens) and tokens[i + 1][0] == "w":
            items.append(("r", value, tokens[i + 1][1]))
            i += 1
        else:
            items.append(("r", value, None))
        i += 1
    flush()
    text = " ".join(squeeze([p[0] for p in parts]))
    if len(text) > SKELETON_MAX:
        # 長いコマンドは、フックが当たった単純なコマンドだけを残す
        text = " ".join(squeeze([p[0] if p[1] else "…" for p in parts]))
    if len(text) > SKELETON_MAX:
        text = text[:SKELETON_MAX] + " …(長い)"
    return text


# ---- 記録を読む ----

def record_files(root, since):
    out = []
    for dirpath, _, names in os.walk(root):
        for n in names:
            if not n.endswith(".jsonl"):
                continue
            p = os.path.join(dirpath, n)
            try:
                mtime = os.stat(p).st_mtime
            except OSError:
                continue
            if mtime >= since:
                out.append((p, mtime))
    out.sort()
    return out


def entry_time(entry, fallback):
    ts = entry.get("timestamp")
    if isinstance(ts, str):
        try:
            return datetime.datetime.fromisoformat(ts.replace("Z", "+00:00")).timestamp()
        except ValueError:
            pass
    return fallback


def bash_commands(root, since, until):
    """(同じ文字列を 1 件にしたコマンドの列, 読んだファイルの数, 呼び出しの数) を返す。"""
    files = record_files(root, since)
    seen, calls = {}, 0
    for path, mtime in files:
        try:
            fh = open(path, "rb")
        except OSError:
            continue
        with fh:
            for raw in fh:
                if b'"tool_use"' not in raw or b'"Bash"' not in raw:
                    continue
                try:
                    entry = json.loads(raw)
                except ValueError:
                    continue
                if not isinstance(entry, dict):
                    continue
                when = entry_time(entry, mtime)
                if when < since or when > until:
                    continue
                message = entry.get("message")
                content = message.get("content") if isinstance(message, dict) else None
                if not isinstance(content, list):
                    continue
                for block in content:
                    if not isinstance(block, dict) or block.get("type") != "tool_use" or block.get("name") != "Bash":
                        continue
                    command = (block.get("input") or {}).get("command") if isinstance(block.get("input"), dict) else None
                    if isinstance(command, str) and command:
                        calls += 1
                        seen.setdefault(command, None)
    return list(seen), len(files), calls


def read_classes(path):
    """分類のファイルを読む。行は「分類<TAB>骨組み」か「分類<TAB>件数<TAB>骨組み」である。"""
    out = {}
    if not path or not os.path.isfile(path):
        return out
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.rstrip("\n")
            if not line.strip() or line.startswith("#"):
                continue
            fields = line.split("\t")
            if len(fields) >= 2 and fields[0] in (CLASS_STOP, CLASS_NOSTOP):
                out[fields[-1]] = fields[0]
    return out


def line(kind, name, reason=""):
    print((kind + "   ")[:5] + name + (" (" + reason + ")" if reason else ""), flush=True)


def value(text):
    print("  値 " + text, flush=True)


# ---- AC-44 ----

AC44_CLASS = "AC-44 止めたコマンドを骨組みで分類した結果、「止めるべきでない」が 0 件である"
AC44_EXC = "AC-44 フックが例外で終わったコマンドが 0 件である"
AC44_WRITTEN = "AC-44 通した件数、止めた件数、分類ごとの件数を、結果に書いた"


def measure_false_stop(g, args, until):
    days = 7
    commands, files, calls = bash_commands(args.records, until - days * 86400, until)
    if len(commands) < MIN_UNIQUE:
        days = 30
        commands, files, calls = bash_commands(args.records, until - days * 86400, until)
    if not commands:
        for name in (AC44_CLASS, AC44_EXC, AC44_WRITTEN):
            line("skip", name, "セッションの記録に、Bash のコマンドが 1 件もない")
        return []
    passed, n_passed, stopped, exceptions, slowest = [], 0, {}, {}, 0.0
    for command in commands:
        found = g.Found()
        t0 = time.perf_counter()
        try:
            g.inspect(command, found)
        except Exception as e:  # フックは、例外のときに通す。止めた件数に出ないため、別に数える
            exceptions[type(e).__name__] = exceptions.get(type(e).__name__, 0) + 1
            continue
        slowest = max(slowest, time.perf_counter() - t0)
        if found.bypass or found.display:
            try:
                key = skeleton(g, command)
            except Exception as e:
                key = "(骨組みを作れない: " + type(e).__name__ + ")"
            key = " ".join(key.split())
            stopped[key] = stopped.get(key, 0) + 1
        else:
            n_passed += 1
            if len(passed) < TIMED_COMMANDS:
                passed.append(command)

    classes = read_classes(args.classified)
    rows = [{"class": classes.get(k, CLASS_UNKNOWN), "count": n, "skeleton": k}
            for k, n in sorted(stopped.items(), key=lambda kv: (-kv[1], kv[0]))]
    by_class = {c: {"skeletons": 0, "commands": 0} for c in (CLASS_STOP, CLASS_NOSTOP, CLASS_UNKNOWN)}
    for r in rows:
        by_class[r["class"]]["skeletons"] += 1
        by_class[r["class"]]["commands"] += r["count"]
    n_stopped, n_exc = sum(stopped.values()), sum(exceptions.values())

    value("AC-44 測った範囲: " + str(days) + " 日間。範囲の終わり MEASURE_UNTIL=" + str(int(until))
          + "(同じ範囲で測り直すときに、この値を環境変数で渡す)")
    value("AC-44 読んだ記録のファイル " + str(files) + "、Bash の呼び出し " + str(calls)
          + "、同じ文字列を 1 件にしたコマンド " + str(len(commands)))
    value("AC-44 通した " + str(n_passed) + "、止めた " + str(n_stopped) + "(骨組み " + str(len(rows))
          + " 種)、例外 " + str(n_exc) + "、1 件の判定の最大 " + format(slowest, ".3f") + " 秒")
    value("AC-44 分類ごとのコマンドの件数: 止めるべき " + str(by_class[CLASS_STOP]["commands"])
          + "、止めるべきでない " + str(by_class[CLASS_NOSTOP]["commands"])
          + "、未分類 " + str(by_class[CLASS_UNKNOWN]["commands"]))
    for name, n in sorted(exceptions.items()):
        value("AC-44 例外の種類 " + name + ": " + str(n))
    for r in rows:
        print("  骨組み\t" + r["class"] + "\t" + str(r["count"]) + "\t" + r["skeleton"], flush=True)

    with open(args.guard, "rb") as fh:
        digest = hashlib.sha256(fh.read()).hexdigest()
    data = {"measured_until": int(until), "days": days, "record_files": files, "bash_calls": calls,
            "unique_commands": len(commands), "passed": n_passed, "stopped": n_stopped, "exceptions": exceptions,
            "by_class": by_class, "stopped_skeletons": rows, "secret_guard_sha256": digest}
    written = True
    try:
        with open(os.path.join(args.out, "measure-false-stop.json"), "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False, indent=2)
            fh.write("\n")
        with open(os.path.join(args.out, "measure-stopped.tsv"), "w", encoding="utf-8") as fh:
            fh.write("# 止めたコマンドの骨組み。列は、分類・件数・骨組みである。\n")
            fh.write("# 分類の列を stop(止めるべき)か nostop(止めるべきでない)に書き換え、"
                     "measure-classified.tsv として measure.sh の隣に置く(または MEASURE_CLASSIFIED で渡す)。\n")
            for r in rows:
                fh.write(r["class"] + "\t" + str(r["count"]) + "\t" + r["skeleton"] + "\n")
    except OSError:
        written = False

    if by_class[CLASS_NOSTOP]["commands"]:
        line("FAIL", AC44_CLASS, "止めるべきでないコマンドが " + str(by_class[CLASS_NOSTOP]["commands"]) + " 件ある")
    elif by_class[CLASS_UNKNOWN]["skeletons"]:
        line("skip", AC44_CLASS, "未分類の骨組みが " + str(by_class[CLASS_UNKNOWN]["skeletons"])
             + " 種ある。骨組みを読んで分類し、分類のファイルを渡して実行し直す")
    else:
        line("ok", AC44_CLASS)
    if n_exc:
        line("FAIL", AC44_EXC, "例外が " + str(n_exc) + " 件ある")
    else:
        line("ok", AC44_EXC)
    if written:
        line("ok", AC44_WRITTEN)
    else:
        line("FAIL", AC44_WRITTEN, "結果のファイルに書けなかった")
    return passed


# ---- AC-48 ----

AC48_MEDIAN = "AC-48 100 件の中央値から、Python の起動だけの中央値を引いた値が、0.2 秒以下である"
AC48_MAX = "AC-48 100 件の最大が、5 秒以下である"
AC48_LONG = "AC-48 100 KB のコマンドの時間が、5 秒以下である"
AC48_SAME = "AC-48 フックのプロセスが、測ったコマンドをすべて通す"


def run_hook(python, guard, command):
    payload = json.dumps({"tool_name": "Bash", "tool_input": {"command": command}}).encode("utf-8")
    t0 = time.perf_counter()
    proc = subprocess.run([python, guard], input=payload, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    return time.perf_counter() - t0, proc.returncode == 0 and not proc.stdout.strip()


def run_startup(python):
    t0 = time.perf_counter()
    subprocess.run([python, "-c", "import json, os, re, sys"], stdin=subprocess.DEVNULL,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return time.perf_counter() - t0


def long_command():
    """ヒアドキュメントの本文を持つ、100 KB の長さのコマンドを組み立てる。"""
    head = "cat >/dev/null <<'MEASURE_EOF'\n"
    tail = "MEASURE_EOF\n"
    rows, size, i = [], len(head) + len(tail), 0
    while size < LONG_COMMAND_BYTES:
        i += 1
        row = "row " + format(i, "08d") + ": plain words for measuring the time of the hook\n"
        rows.append(row)
        size += len(row)
    return head + "".join(rows) + tail


def measure_time(args, passed):
    names = (AC48_MEDIAN, AC48_MAX, AC48_LONG, AC48_SAME)
    if not passed:
        for name in names:
            line("skip", name, "AC-44 の測定で通したコマンドがない")
        return
    python = shutil.which("python3") or sys.executable
    hook, startup, same = [], [], 0
    for command in passed:
        startup.append(run_startup(python))
        seconds, passed_too = run_hook(python, args.guard, command)
        hook.append(seconds)
        same += 1 if passed_too else 0
    long_seconds, long_passed = run_hook(python, args.guard, long_command())
    med_hook, med_start = statistics.median(hook), statistics.median(startup)
    diff = med_hook - med_start
    value("AC-48 測ったコマンド " + str(len(hook)) + " 件。フックの中央値 " + format(med_hook, ".3f")
          + " 秒、Python の起動だけの中央値 " + format(med_start, ".3f") + " 秒、差 " + format(diff, ".3f")
          + " 秒、フックの最大 " + format(max(hook), ".3f") + " 秒、100 KB のコマンド " + format(long_seconds, ".3f") + " 秒")
    try:
        with open(os.path.join(args.out, "measure-session-time.json"), "w", encoding="utf-8") as fh:
            json.dump({"commands": len(hook), "hook_seconds": [round(x, 4) for x in hook],
                       "python_startup_seconds": [round(x, 4) for x in startup],
                       "hook_median": round(med_hook, 4), "python_startup_median": round(med_start, 4),
                       "difference": round(diff, 4), "hook_max": round(max(hook), 4),
                       "long_command_bytes": LONG_COMMAND_BYTES, "long_command_seconds": round(long_seconds, 4)},
                      fh, ensure_ascii=False, indent=2)
            fh.write("\n")
    except OSError:
        pass
    few = "" if len(hook) >= TIMED_COMMANDS else "。測ったコマンドは " + str(len(hook)) + " 件である"
    if diff <= 0.2:
        line("ok", AC48_MEDIAN)
    else:
        line("FAIL", AC48_MEDIAN, "差が " + format(diff, ".3f") + " 秒である" + few)
    if max(hook) <= 5:
        line("ok", AC48_MAX)
    else:
        line("FAIL", AC48_MAX, "最大が " + format(max(hook), ".3f") + " 秒である")
    if long_seconds <= 5 and long_passed:
        line("ok", AC48_LONG)
    else:
        line("FAIL", AC48_LONG, format(long_seconds, ".3f") + " 秒である" if long_passed else "フックが通さなかった")
    if same == len(hook):
        line("ok", AC48_SAME)
    else:
        line("FAIL", AC48_SAME, "関数の判定で通したコマンドのうち " + str(len(hook) - same) + " 件を、プロセスが通さなかった")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--guard", required=True)
    ap.add_argument("--records", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--classified", default="")
    ap.add_argument("--until", default="")
    ap.add_argument("--only", default="44 48")
    args = ap.parse_args()
    only = args.only.split()
    until = float(args.until) if args.until else time.time()
    os.makedirs(args.out, exist_ok=True)
    g = load_guard(args.guard)
    passed = None
    if "44" in only:
        passed = measure_false_stop(g, args, until)
    if "48" in only:
        if passed is None:  # AC-48 だけを測るときも、通したコマンドを記録から選ぶ
            commands, _, _ = bash_commands(args.records, until - 7 * 86400, until)
            passed = []
            for command in commands:
                found = g.Found()
                try:
                    g.inspect(command, found)
                except Exception:
                    continue
                if not (found.bypass or found.display):
                    passed.append(command)
                    if len(passed) >= TIMED_COMMANDS:
                        break
        measure_time(args, passed)
    return 0


if __name__ == "__main__":
    sys.exit(main())
