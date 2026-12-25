#!/usr/bin/env python3
"""gh pr create の前に、変えたスキルへスキルの決まりの検査を実行し、新しい違反があれば止める。

Claude Code の PreToolUse フック(Bash)として動く(~/.claude/settings.json)。標準入力にフックの入力の JSON を受け取る。

このフックは、対象(作業ツリー・枝・取り込み先)の決定と、結果の出力だけをする。
変えたスキルの決定と違反の判定は、配置先の ~/.claude/skills/skill-rules/scripts/check_skills.py がする。
検査できないときと、フック自身が失敗したときは、止めずに、検査していないことと理由をセッションに渡す。
gh pr create と gh pr new を実行しないコマンドでは、git も検査も起動せず、何も出力しない。
"""
import collections
import itertools
import json
import os
import re
import sys
import time

SCRIPT = "~/.claude/skills/skill-rules/scripts/check_skills.py"
LIMIT = 20  # 検査を待つ秒数。git の実行も含む。settings.json の timeout(30)より短くする
GRACE = 3  # SIGTERM を送ってから SIGKILL を送るまでの秒数
MAX_TEXT = 9500  # セッションに渡せる文は 10,000 文字までである
MAX_NAMES = 20  # 文に並べるスキルの名前の数

UNKNOWN = "\0"  # 実行するまで値が決まらない部分
KEYWORDS = {"if", "then", "elif", "else", "while", "until", "do", "{", "!"}
ENDS = {"fi", "done", "esac"}  # この語のすぐあとには、区切りなしで } を書ける
# 別のコマンドの前に置く語と、その語のオプションのうち値を取るもの
WRAPPERS = {"command": "", "builtin": "", "exec": "a", "nohup": "", "time": "fo", "env": "uCS", "nice": "n",
            "sudo": "ugpChDRT", "timeout": "sk", "xargs": "InPLdsEa"}
SHELLS = {"bash", "sh", "zsh", "dash"}
# HEAD を変えうる git のサブコマンドと、git のオプションのうち値を取るもの
MOVES = {"commit", "checkout", "switch", "merge", "rebase", "reset", "cherry-pick", "revert", "pull", "am"}
GIT_VALUES = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--config-env"}
# gh pr create のオプションのうち、値を取るもの
GH_SHORT = "aBbFHlmpRrTt"
GH_LONG = {"--base": "B", "--head": "H", "--repo": "R", "--assignee": "a", "--body": "b", "--body-file": "F",
           "--label": "l", "--milestone": "m", "--project": "p", "--reviewer": "r", "--template": "T", "--title": "t",
           "--recover": "recover"}

ASSIGN = re.compile(r"([A-Za-z_][A-Za-z0-9_]*)\+?=")
PLAIN = re.compile(r"[^\s;&|<>()'\"\\$`~#]+")
QUOTED = re.compile(r"[^\"\\$`]+")
VARIABLE = re.compile(r"\$(?:([A-Za-z_][A-Za-z0-9_]*)|\{([A-Za-z_][A-Za-z0-9_]*)\})")
OTHER_VALUE = re.compile(r"\$(?:\{[^}]{0,100}\}|[0-9?#$!@*_-])")
ANSI_QUOTE = re.compile(r"\$'((?:\\[\s\S]|[^'\\])*)'")
BACKTICKS = re.compile(r"`((?:\\[\s\S]|[^`\\])*)`")
REDIRECT = re.compile(r"&>>|&>|<<<|<<-|<<|<>|<&|>>|>&|>\||<|>")
DELIMITER = re.compile(r"[ \t]*((?:'[^']*'|\"[^\"]*\"|\\.|[^\s;&|<>()'\"\\])+)")
FUNCTION = re.compile(r"(?:function\s+({0})(?:[ \t]*\(\s*\))?|({0})[ \t]*\(\s*\))\s*(\{{(?=\s)|\()".format(r"[^\s;&|<>(){}'\"\\$`=#]+"))
# 繰り返しの長さを制限する。制限しないと、長い行で、行の長さの 2 乗の時間がかかる
MENTION = re.compile(r"\bgh\s[^\n]{0,100}\bpr\s{1,9}(?:create|new)\b")

# moved は、PR の作成より前に HEAD を変えうる git の、作業ツリーの場所(決まらなければ None)の列である
Target = collections.namedtuple("Target", "cwd base head repo moved")


class NotChecked(Exception):
    """検査できない理由。"""


# ---- コマンドの文字列を、単純なコマンドに分ける ----

class Scope(list):
    """かっこかコマンド置換の中のコマンドの列。中の cd と代入は、外に影響しない。"""


class Body(Scope):
    """関数の定義の本体。呼び出されるまで実行しない。"""
    name = ""


class Scanner:
    """語は、文字列か、変数の名前の 1 要素のタプルか、None(実行するまで値が決まらない部分)の列で表す。"""

    def __init__(self, text):
        self.text = text
        self.at = 0
        self.heredocs = []  # 本文をまだ読み飛ばしていない (区切りの語, 行頭のタブを除くか)

    def commands(self, close=""):
        """close までを読む。単純なコマンド(語の列)と、入れ子の Scope の列を返す。"""
        text, found, words, word, dropped = self.text, Scope(), [], None, False
        start = True  # 次の語が、コマンドの先頭の語か

        def end_word():
            nonlocal word, dropped, start
            if word:
                if not dropped:
                    # 隣り合う文字列は、ここで一度につなぐ。読むたびにつなぐと、長さの 2 乗の時間がかかる
                    words.append([p for text, parts in itertools.groupby(word, lambda p: isinstance(p, str))
                                  for p in (["".join(parts)] if text else parts)])
                    start = start and len(words[-1]) == 1 and words[-1][0] in KEYWORDS | ENDS
                dropped = False
            word = None

        def end_command():
            nonlocal words, dropped, start
            end_word()
            if words:
                found.append(words)
            words, dropped, start = [], False, True

        while self.at < len(text):
            c, two = text[self.at], text[self.at:self.at + 2]
            if start and word is None and not c.isspace():
                function = FUNCTION.match(text, self.at)
                if function:
                    self.at = function.end()
                    body = Body(self.commands("}") if function.group(3) == "{" else [self.commands(")")])
                    body.name = function.group(1) or function.group(2)
                    found.append(body)
                    continue
                if c == "{" and two[1:].isspace():
                    self.at += 1
                    found.extend(self.commands("}"))
                    continue
                if c == close == "}" and two[1:] in " \t\n;&|)<>":
                    self.at += 1
                    end_command()
                    return found
            if c == close == ")":
                self.at += 1
                end_command()
                return found
            if c in " \t":
                self.at += 1
                end_word()
            elif c == "\n":
                self.at += 1
                end_command()
                self.skip_heredocs()
            elif c == "#" and not word:
                end = text.find("\n", self.at)
                self.at = end if end >= 0 else len(text)
            elif two in ("<(", ">("):
                self.at += 2
                found.append(self.commands(")"))
                word = (word or []) + [None]
            elif c in "<>" or two == "&>":
                if word and len(word) == 1 and word[0] and isinstance(word[0], str) and word[0].isdigit():
                    word = None  # ファイル記述子の番号
                end_word()
                dropped = self.redirect()
            elif c in ";&|":
                self.at += 1
                end_command()
            elif c == "(":
                self.at += 1
                inner = self.commands(")")
                if not word and not words:
                    found.append(inner)
                elif not inner:
                    end_command()  # 関数の定義の ()。中身があれば配列の代入で、実行されない
            elif c == ")":  # case の選択肢の終わり
                self.at += 1
                end_command()
            else:
                word = [] if word is None else word
                self.piece(word, found, False)
        if close:
            raise ValueError("かっこが閉じていない")
        end_command()
        return found

    def redirect(self):
        """リダイレクトの演算子を読む。次の語がファイルの名前なら True を返す。"""
        operator = REDIRECT.match(self.text, self.at)
        self.at = operator.end()
        if operator.group() not in ("<<", "<<-"):
            return True
        delimiter = DELIMITER.match(self.text, self.at)
        if not delimiter:
            raise ValueError("ヒアドキュメントの区切りの語がない")
        self.at = delimiter.end()
        self.heredocs.append((re.sub(r"['\"\\]", "", delimiter.group(1)), operator.group() == "<<-"))
        return False

    def skip_heredocs(self):
        for delimiter, tabs in self.heredocs:
            while self.at < len(self.text):
                end = self.text.find("\n", self.at)
                end = end if end >= 0 else len(self.text)
                line = self.text[self.at:end]
                self.at = end + 1
                if (line.lstrip("\t") if tabs else line) == delimiter:
                    break
        self.heredocs = []

    def piece(self, word, found, quoted):
        """語の一部を読み、word に足す。コマンド置換の中のコマンドは found に足す。"""
        text = self.text
        c = text[self.at]

        def put(part, length):
            word.append(part)
            self.at += length

        run = (QUOTED if quoted else PLAIN).match(text, self.at)
        if run:
            put(run.group(), len(run.group()))
        elif c == "\\":
            following = text[self.at + 1:self.at + 2]
            if following == "\n":
                self.at += 2
            else:
                put(("\\" if quoted and following not in '"\\$`' else "") + following, 2)
        elif c == "$":
            variable, other = VARIABLE.match(text, self.at), OTHER_VALUE.match(text, self.at)
            ansi = None if quoted else ANSI_QUOTE.match(text, self.at)
            if variable:
                put((variable.group(1) or variable.group(2),), len(variable.group()))
            elif text.startswith("$((", self.at):
                put(None, text.index("))", self.at) + 2 - self.at)
            elif text.startswith("$(", self.at):
                self.at += 2
                found.append(self.commands(")"))
                put(None, 0)
            elif other:
                put(None, len(other.group()))
            elif ansi:
                put(None if "\\" in ansi.group(1) else ansi.group(1), len(ansi.group()))
            else:
                put("$", 1)
        elif c == "`":
            inner = BACKTICKS.match(text, self.at)
            if not inner:
                raise ValueError("バッククォートが閉じていない")
            found.append(Scanner(re.sub(r"\\([`\\$])", r"\1", inner.group(1))).commands())
            put(None, len(inner.group()))
        elif c == "'":
            end = text.index("'", self.at + 1)
            put(text[self.at + 1:end], end + 1 - self.at)
        elif c == '"' and not quoted:
            put("", 1)
            while text[self.at] != '"':
                self.piece(word, found, True)
            self.at += 1
        elif c == "~" and (not word or str(word[-1])[-1:] == "=") and text[self.at + 1:self.at + 2] in ("", "/", " ", ";", "&", ")", "\n"):
            put(("HOME",), 1)
        else:
            put(c, 1)


# ---- PR を作るコマンドと、その対象を探す ----

class State:
    def __init__(self, cwd, names, previous=None, moved=None, functions=()):
        self.functions = dict(functions)  # 定義した関数の名前と本体
        self.names = names
        self.cwd = previous
        self.go(cwd)
        self.moved = [] if moved is None else moved  # HEAD を変えうる git の場所。かっこの中と外で共有する

    def copy(self):
        return State(self.cwd, dict(self.names), self.previous, self.moved, self.functions)

    def go(self, cwd):
        """場所を移る。決まらなければ None を渡す。"""
        self.previous, self.cwd = self.cwd, cwd
        for name, place in (("OLDPWD", self.previous), ("PWD", cwd)):
            self.names.pop(name, None)
            if place is not None:
                self.names[name] = place


def value(word, names):
    """語の値。決まらない部分は UNKNOWN にする。"""
    return "".join(part if isinstance(part, str) else names.get(part[0], UNKNOWN) if part else UNKNOWN for part in word)


def assignment(word, names):
    match = ASSIGN.match(word[0]) if isinstance(word[0], str) else None
    return (match.group(1), value([word[0][match.end():]] + word[1:], names)) if match else None


def options(args, at, takes_value):
    """at から続くオプションを読み飛ばした位置と、読んだオプションを返す。"""
    seen = []
    while at < len(args) and args[at].startswith("-") and args[at] != "-":
        option = args[at]
        seen.append(option)
        at += 2 if len(option) == 2 and option[1] in takes_value else 1
        if option == "--":
            break
    return at, seen


def walk(scope, state, found):
    """実行される順にコマンドを読み、PR を作るコマンドの Target を found に足す。"""
    for words in scope:
        if isinstance(words, Body):
            state.functions[words.name] = words
        elif isinstance(words, Scope):
            walk(words, state.copy(), found)
        else:
            simple(words, state, found)


def simple(words, state, found):
    names = dict(state.names)
    at, wrapped = 0, False
    while at < len(words):
        pair = assignment(words[at], names)
        word = value(words[at], names)
        if pair:
            names[pair[0]] = pair[1]
            at += 1
        elif word in KEYWORDS:
            at += 1
        elif os.path.basename(word) in WRAPPERS:
            wrapper, wrapped = os.path.basename(word), True
            at, _ = options([value(w, names) for w in words], at + 1, WRAPPERS[wrapper])
            at += wrapper == "timeout"  # 時間の引数
        else:
            break
    if at >= len(words):
        if not wrapped:
            state.names = names  # 代入だけのコマンド
        return
    # 代入を前に置いたコマンドの引数は、その代入の前の値で展開される
    args = [value(w, state.names) for w in words[at:]]
    name = os.path.basename(args.pop(0))
    if name in state.functions:
        body = state.functions.pop(name)  # 自分を呼び出す関数で、読むのが終わらなくなるのを防ぐ
        walk(body, state, found)
        state.functions.setdefault(name, body)
    elif name == "cd":
        change_directory(args, state)
    elif name in ("pushd", "popd"):
        state.go(None)
    elif name in ("export", "declare", "typeset", "local", "readonly"):
        state.names.update(filter(None, (assignment(w, state.names) for w in words[at + 1:])))
    elif name in ("for", "select", "read", "unset"):
        for arg in args[:1] if name in ("for", "select") else args:
            state.names.pop(arg, None)
    elif name in SHELLS:
        rest, seen = options(args, 0, "oO")
        if rest < len(args) and any("c" in o for o in seen if not o.startswith("--")):
            inner = state.copy()
            inner.names = names
            walk(Scanner(args[rest]).commands(), inner, found)
    elif name == "git":
        command, place = git_command(args, state.cwd, names)
        if command in MOVES or UNKNOWN in command:
            state.moved.append(place)
    elif name == "gh" and args[:2] in (["pr", "checkout"], ["pr", "co"]):
        state.moved.append(state.cwd)
    elif name == "gh":
        target = pull_request(args, state, names)
        if target and target not in found:
            found.append(target)


def change_directory(args, state):
    at, _ = options(args, 0, "")
    target = args[at] if at < len(args) else state.names.get("HOME", UNKNOWN)
    state.go(state.previous if target == "-" else resolve(state.cwd, target))


def resolve(cwd, target):
    """cwd から見た target の絶対パス。決まらなければ None を返す。"""
    if UNKNOWN in target or (cwd is None and not os.path.isabs(target)):
        return None
    return os.path.normpath(os.path.join(cwd or "/", target))


def git_command(args, cwd, names):
    """git のサブコマンドと、対象の作業ツリーの中の場所(決まらなければ None)を返す。"""
    known, at = not {"GIT_DIR", "GIT_WORK_TREE"} & set(names), 0
    while at < len(args) and args[at].startswith("-"):
        option, equal, _ = args[at].partition("=")
        if option == "-C":
            cwd = resolve(cwd, args[at + 1])
        known = known and option not in ("--git-dir", "--work-tree")
        at += 2 if option in GIT_VALUES and not equal else 1
    return "".join(args[at:at + 1]), cwd if known else None


def pull_request(args, state, names):
    """gh の引数が PR を作るものなら Target を返す。"""
    given, rest, at = {}, [], 0
    while at < len(args):
        arg = args[at]
        at += 1
        if arg == "--":
            break
        if arg.startswith("--"):
            option, equal, text = arg.partition("=")
            if option in GH_LONG:
                if not equal:
                    text = args[at] if at < len(args) else ""
                    at += 1
                given[GH_LONG[option]] = text
            else:
                given[option] = text
        elif arg.startswith("-") and arg != "-":
            for i, short in enumerate(arg[1:], 2):
                if short not in GH_SHORT:
                    given[short] = ""
                    continue
                text = arg[i:]
                if not text:
                    text = args[at] if at < len(args) else ""
                    at += 1
                given[short] = text[1:] if text.startswith("=") else text
                break
        else:
            rest.append(arg)
    if rest[:1] != ["pr"] or rest[1:2] not in (["create"], ["new"]) or "h" in given or "--help" in given:
        return None
    if given.get("--dry-run", "false") in ("", "1", "t", "T", "true", "TRUE", "True"):  # PR を作らない
        return None
    return Target(state.cwd, given.get("B", ""), given.get("H", ""), given.get("R") or names.get("GH_REPO", ""),
                  tuple(state.moved))


# ---- 対象を検査する ----

class Checker:
    def __init__(self, room):
        self.deadline = time.monotonic() + LIMIT
        self.room = room  # 1 つの対象について出力してよい文字の数

    def left(self):
        return max(0.1, self.deadline - time.monotonic())

    def git(self, where, *args):
        """(終了コード, 標準出力)"""
        import subprocess
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_") or k.startswith("GIT_CONFIG")}
        env.update(LC_ALL="C", GIT_OPTIONAL_LOCKS="0", GIT_NO_LAZY_FETCH="1")
        try:
            done = subprocess.run(["git", "-C", where, *args], env=env, stdin=subprocess.DEVNULL,
                                  stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=self.left())
        except subprocess.TimeoutExpired:
            raise NotChecked("時間切れ(%d 秒以内に git が終わらない)" % LIMIT)
        return done.returncode, os.fsdecode(done.stdout)

    def top(self, where):
        """作業ツリーの最上位。git のリポジトリでなければ None を返す。"""
        code, out = self.git(where, "rev-parse", "--show-toplevel")
        return None if code else out.rstrip("\n")

    def branch(self, top, *names):
        """names のうち、最初に見つかった枝。"""
        for name in names:
            if not self.git(top, "rev-parse", "--verify", "--quiet", "--end-of-options", name + "^{commit}")[0]:
                return name
        return None

    def examine(self, target):
        """(止めるか, セッションに渡す文)"""
        if target.cwd is None:
            raise NotChecked("cd の先に展開できない変数などがあり、対象の作業ツリーが決まらない")
        if UNKNOWN in target.base + target.head:
            raise NotChecked("枝の名前に展開できない変数がある")
        top = self.top(target.cwd)
        if top is None:
            raise NotChecked("対象の作業ツリーが git のリポジトリでない: " + target.cwd)
        # 除くのは、別の作業ツリーの HEAD だと決まる場合だけである。--head の枝は、どの作業ツリーからも変わりうる
        if target.moved and (target.head or any(p is None or self.top(p) in (None, top) for p in target.moved)):
            raise NotChecked("同じコマンドの中で HEAD が変わるため、検査していない。PR の作成を別のコマンドに分けると検査できる")
        if target.repo:
            _, url = self.git(top, "remote", "get-url", "origin")
            if UNKNOWN in target.repo or slug(target.repo) != slug(url):
                raise NotChecked("-R か GH_REPO のリポジトリが、作業ツリーの origin と違う: "
                                 + target.repo.replace(UNKNOWN, "?"))
        base, head = self.range(top, target)
        if not os.path.isfile(os.path.expanduser(SCRIPT)):
            raise NotChecked("検査のスクリプトがない: " + SCRIPT)
        args = ["--repo", top, "--base", base, "--changed"] + (["--head", head] if head != "HEAD" else [])
        out = self.check(args)
        if not out["changed"]:
            return False, "スキルの決まり: スキルの変更がないため、検査しなかった(基点 %s)。" % out["base"]
        return compose(out, args, self.room)

    def range(self, top, target):
        """(取り込み先の枝, 変更後の枝)"""
        name = target.head.rpartition(":")[2]
        head = self.branch(top, *(["refs/heads/" + name, "refs/remotes/origin/" + name] if name else ["HEAD"]))
        if not head:
            raise NotChecked("変更後の枝がないか、コミットがない: " + (target.head or "HEAD"))
        base = "refs/remotes/origin/" + target.base
        if not target.base:
            code, out = self.git(top, "symbolic-ref", "--quiet", "refs/remotes/origin/HEAD")
            if code:
                raise NotChecked("基点を求められない: origin/HEAD がない(git remote set-head origin -a で作れる)")
            base = out.strip()
        short = base[len("refs/remotes/"):]
        if not self.branch(top, base):
            raise NotChecked("基点を求められない: %s がない(git fetch origin で取得できる)" % short)
        return short, head

    def check(self, args):
        """検査を実行し、出力の JSON を返す。どう終わっても、検査のプロセスを残さない。"""
        import subprocess
        process = subprocess.Popen([sys.executable, os.path.expanduser(SCRIPT), *args, "--json"], start_new_session=True,
                                   stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        try:
            out, _ = process.communicate(timeout=self.left())
        except subprocess.TimeoutExpired:
            raise NotChecked("時間切れ(%d 秒以内に検査が終わらない)" % LIMIT)
        finally:
            stop(process)
        try:
            result = json.loads(out.decode("utf-8"))
            error = result["error"]
        except (ValueError, TypeError, KeyError):
            result, error = None, None
        if process.returncode not in (0, 1):
            raise NotChecked("検査が終わらなかった(終了コード %d)%s" % (process.returncode, ": " + error if error else ""))
        if result is None:
            raise NotChecked("検査の出力を読めない(終了コード %d)" % process.returncode)
        return result


def stop(process):
    """検査と、その子のプロセスを終わらせる。検査が一時のディレクトリを片付けられるように、先に SIGTERM を送る。"""
    import signal
    import subprocess
    for number, seconds in ((signal.SIGTERM, GRACE), (signal.SIGKILL, 1)):
        try:
            os.killpg(process.pid, number)
        except (ProcessLookupError, PermissionError):  # 残っているプロセスがない
            break
        try:
            process.wait(seconds)
        except subprocess.TimeoutExpired:
            pass
    process.stdout.close()


def slug(repository):
    """[HOST/]OWNER/REPO か URL から、OWNER/REPO を取り出す。"""
    return re.sub(r"\.git$", "", "/".join(re.split(r"[/:]", repository.strip().rstrip("/"))[-2:])).lower()


# ---- 出力 ----

def compose(out, args, room):
    import shlex
    skills = out["changed"]
    new, known = (sum(count[status] for count in out["counts"].values()) for status in ("new", "known"))
    unknown = out["unknown_items"]
    names = "、".join(skills[:MAX_NAMES]) + ("、ほか %d" % (len(skills) - MAX_NAMES) if len(skills) > MAX_NAMES else "")
    head = ["スキルの決まり: 新しい違反 %d 件、既知の違反 %d 件、確かめられないもの %d 件" % (new, known, len(unknown))
            + ("、正本にない行 %d 件" % out["stale_rows"] if out["stale_rows"] else "") + "。",
            "変えたスキル: %s。基点: %s、変更後: %s" % (names, out["base"], out["head"])]
    head += ["読めないため除いたファイル: %d 件" % len(out["unreadable"])] if out["unreadable"] else []
    tail = ["全体を出力するコマンド:", "python3 %s %s" % (SCRIPT, " ".join(map(shlex.quote, args)))]
    if new:
        head.insert(0, "変えたスキルに、決まりに反する新しい違反があるため、PR の作成を止めた(~/.claude/hooks/skill-rules-gate.py)。")
        items = [violation(v) for v in out["violations"] if v["status"] == "new"]
        tail = ["直してコミットしてから、もう一度実行する。検査は、コミットした内容だけを見る。違反にならない書き方は、次のとおりである。",
                "* 引用する語は、バッククォートで囲む。",
                "* 置き換えて使う部分は、<名前> と書く。",
                "* 正本の文の写しは、1 行の要約と正本の名前にする。",
                "自分の変更でない違反なら、git fetch origin で取り込み先を新しくしてから、やり直す。",
                "決まりは skill-rules スキルにある。"] + tail
    else:
        items = ["- 確かめられない: %s:%d %s(%s)" % (u["path"], u["line"], u["text"], u["reason"]) for u in unknown]
    room -= len("\n".join(head + tail)) + 50
    shown = 0
    while shown < len(items) and room > len(items[shown]):
        room -= len(items[shown]) + 1
        shown += 1
    left = ["出力しなかったもの: %d 件" % (len(items) - shown)] if shown < len(items) else []
    return bool(new), "\n".join(head + items[:shown] + left + tail)


def violation(v):
    more = "(この文字列の違反は、合わせて %d 件増えた)" % v["group_added"] if v["group_added"] else ""
    return "- %s:%d [%s %s] %s%s\n  従う正本か参照先: %s\n  直し方: %s" % (
        v["path"], v["line"], v["kind"], v["rule"], v["text"], more, v["source"], v["fix"])


def not_checked(reason):
    return ("スキルの決まり: 検査をしていない。理由: %s。PR の作成は止めていない。" % " ".join(str(reason).split()))[:MAX_TEXT]


def hook(data):
    """(止めるか, セッションに渡す文)。文が空なら、何も出力しない。"""
    if data.get("tool_name") != "Bash":
        return False, ""
    command = data["tool_input"]["command"]
    if "gh" not in command or "pr" not in command or not ("create" in command or "new" in command):
        return False, ""
    targets = []
    cwd = data.get("cwd") or os.getcwd()
    try:
        walk(Scanner(command).commands(), State(cwd, dict(os.environ)), targets)
    except (ValueError, IndexError, RecursionError):
        return False, not_checked("コマンドを解析できない") if MENTION.search(command) else ""
    if not targets:
        return False, ""
    if not isinstance(cwd, str):
        raise TypeError("入力の cwd が文字列でない")
    import signal
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))  # 外から止められたときも、検査のプロセスを片付ける
    checker = Checker(MAX_TEXT // len(targets))
    results = []
    for target in targets:
        try:
            results.append(checker.examine(target))
        except NotChecked as reason:
            results.append((False, not_checked(reason)))
    return any(stopped for stopped, _ in results), "\n\n".join(text for _, text in results)


def main():
    try:
        stopped, text = hook(json.loads(sys.stdin.buffer.read().decode("utf-8")))
    except Exception as error:  # フックの不具合で、作業を止めない
        stopped, text = False, not_checked("フックの中で例外が起きた: %s: %s" % (type(error).__name__, error))
    if text:
        result = {"permissionDecision": "deny", "permissionDecisionReason": text} if stopped else {"additionalContext": text}
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        print(json.dumps({"hookSpecificOutput": dict(hookEventName="PreToolUse", **result)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
