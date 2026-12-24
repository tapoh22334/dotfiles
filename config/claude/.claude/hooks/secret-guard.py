#!/usr/bin/env python3
"""検査を省くコマンドと、秘密を含みうるファイルの値を表示するコマンドを、セッションが実行する前に止める。

Claude Code の PreToolUse フック(Bash)として動く(~/.claude/settings.json)。

  secret-guard.py              フック。標準入力にフックの入力の JSON を受け取る
  secret-guard.py names        環境変数の名前だけを出力する
  secret-guard.py names F...   ファイルの変数の名前(JSON ならキーの名前)だけを出力する。値は出力しない

止めるのは、次の 2 種類である。
  1. 検査を省く指定。git commit の --no-verify と -n、git push・merge・am・pull・rebase の --no-verify、
     これらの下位コマンドでの core.hooksPath の上書き、検査を無効にする git config
  2. 秘密を入れる慣習の名前のファイルの値を表示するコマンドと、環境変数の全体を表示するコマンド
     (引数のない env・printenv・export・set・declare・typeset と、/proc/<プロセス>/environ の表示)

判定は、コマンドの文字列の解析だけで行う。外部のコマンドを実行せず、判定のためにファイルを読まない。
二重引用符の中のコマンド置換($(…) とバッククォート)は、取り出して判定する。ヒアドキュメントの本文は判定しない。
判定できない形(引用符が閉じていない、名前を変数で渡す、ディレクトリを再帰で読む、ふつうの名前にも当たる glob)は通す。
フック自身が失敗したときも止めない(何も出力せず、終了コード 0 で終える)。
誤りを防ぐための層であり、安全の境界ではない。経緯は tapoh22334/dotfiles#221 と value/002-global-secret-hooks/ にある。
"""
import bisect
import fnmatch
import json
import os
import re
import sys

NL = chr(10)
TAB = chr(9)
BACKSLASH = chr(92)
BACKTICK = chr(96)
SQ = chr(39)
DQ = chr(34)
SELF = "python3 ~/.claude/hooks/secret-guard.py"
README_SECTION = "全体のフックとセッションのフック"
MAX_DEPTH = 5  # bash -c などの入れ子を調べる深さの上限

# 秘密を入れる慣習の名前。global-githooks/gitleaks.toml の規則 sensitive-file と同じ結果にする(回帰テストが照合する)
SENSITIVE_RE = re.compile(
    "(^|/)([.]env([.][^/]+)?|[.]env_file|[.]envrc|[.]credentials([.]json)?|[.]credentials_rsaparams|credentials"
    "|[.]git-credentials|id_(rsa|ed25519|ecdsa|dsa)[^/]*|[^/]+[.](pem|key|p12|pfx|p8|ppk|kdbx|tfvars)"
    "|cloudflare[.]ini|[.]netrc|[.]pgpass)$|(^|/)[.]secrets/")
EXCLUDED_RE = re.compile("[.](example|sample|template|dist|pub)$")
# glob(*・?・[ を含む名前)と照合する、秘密を入れる慣習の名前の代表。末尾で決まる型(*.pem など)は GLOB_EXT_RE で判定する
GLOB_SAMPLES = (".env", ".env.local", ".env.production", ".env_file", ".envrc", ".credentials", ".credentials.json",
                ".credentials_rsaparams", "credentials", ".git-credentials", "id_rsa", "id_ed25519", "id_ecdsa",
                "id_dsa", "cloudflare.ini", ".netrc", ".pgpass")
GLOB_EXT_RE = re.compile("[.](pem|key|p12|pfx|p8|ppk|kdbx|tfvars)$")
# 慣習の名前でない、ふつうの名前。これにも当たる glob(*・.*・*.* など)は、名前を判定できない形として通す
GLOB_ORDINARY = ("README.md", "main.py", "index.js", "notes.txt", "data.json", "config.yaml", "Makefile",
                 ".gitignore", ".editorconfig", ".eslintrc.json", "pytest.ini")
GLOB_SYMBOL_RE = re.compile(BACKSLASH + "[[^" + BACKSLASH + "]]*" + BACKSLASH + "]|[*?]")  # [...]・*・?
GLOB_MIN_LITERAL = 2  # glob の記号のほかの文字が、これより少ない glob(c* など)は通す
# プロセスの環境変数の全体を持つファイル。プロセスの指定は問わない(self、数字、$PPID など)。スレッドごとの場所(task/<数字>)も含む
PROC_ENVIRON_RE = re.compile("^/proc/[^/]+(/task/[^/]+)?/environ$")

# 演算子。長いものから照合する
OPERATORS = ("<<<", "<<-", "&>>", "<<", ">>", "&&", "||", ";;", "|&", "&>", ">&", "<&", ">|", "<>",
             "<", ">", "|", "&", ";", "(", ")")
SEPARATORS = {"&&", "||", ";;", "|&", "|", "&", ";", "(", ")", BACKTICK}
SHELLS = {"bash", "sh", "zsh"}
KEYWORDS = {"if", "then", "elif", "else", "while", "until", "do", "{", "!"}
# コマンドの前に置かれる語と、その語のオプションのうち値を取るもの
WRAPPERS = {
    "sudo": {"-u", "-g", "-h", "-p", "-C", "-D", "-r", "-t", "-U", "-T", "-R"},
    "env": {"-u", "-C", "-S"},
    "command": set(),
    "builtin": set(),
    "nohup": set(),
    "time": {"-f", "-o"},
    "timeout": {"-s", "-k"},
}
ASSIGN_RE = re.compile("^([A-Za-z_][A-Za-z0-9_]*)[+]?=")
ARRAY_ASSIGN_RE = re.compile("^[A-Za-z_][A-Za-z0-9_]*[+]?=$")  # 配列の代入の、( の前の語(名前= か 名前+=)
# ヒアドキュメントの区切りの語。引用符の中の全体か、空白と演算子と引用符のほかの文字の並びである(END-BODY、E.O.F など)
HEREDOC_RE = re.compile(
    "(?<!<)<<-?[ " + TAB + "]*(?:" + SQ + "([^" + SQ + "]*)" + SQ + "|" + DQ + "([^" + DQ + "]*)" + DQ
    + "|[" + BACKSLASH + BACKSLASH + "]?([^ " + TAB + "<>|&;()" + SQ + DQ + BACKTICK + "]+))")

# 検査(全体のフック)を実行する git の下位コマンドと、値を取るオプション(短いもの, 長いもの)
GUARDED = {
    "commit": ("mFCct", {"--message", "--file", "--reuse-message", "--reedit-message", "--template", "--author",
                         "--date", "--fixup", "--squash", "--cleanup", "--pathspec-from-file", "--trailer"}),
    "push": ("o", {"--repo", "--push-option", "--receive-pack", "--exec"}),
    "merge": ("mFsX", {"--message", "--file", "--strategy", "--strategy-option", "--into-name", "--cleanup"}),
    "am": ("Cp", {"--directory", "--exclude", "--include", "--patch-format"}),
    "pull": ("sX", {"--strategy", "--strategy-option"}),
    "rebase": ("sXxC", {"--strategy", "--strategy-option", "--exec", "--onto"}),
}
OPTIONAL_VALUE = "uS"  # 値を続けて書ける短いオプション(-uno、-S<鍵>)。後ろの文字はオプションではない
GIT_GLOBAL_VALUE = {"-C", "--git-dir", "--work-tree", "--namespace", "--super-prefix", "--attr-source"}
GIT_CONFIG_ENV = {"GIT_CONFIG_GLOBAL", "GIT_CONFIG_COUNT"}
GIT_CONFIG_READ = {"--get", "--get-all", "--get-regexp", "--get-urlmatch", "--get-color", "--get-colorbool",
                   "--list", "-l"}
GIT_CONFIG_VALUE = {"--type", "--default", "--blob", "--comment", "--value"}
GIT_DISPLAY = {"show", "diff", "blame", "cat-file", "grep", "log"}
# git diff と git show が、差分の本文を出力しなくなるオプションと、本文を出力させるオプションの先頭の部分
GIT_NO_VALUE = {"--name-only", "--name-status", "--stat", "--numstat", "--shortstat", "--quiet", "--no-patch", "-s"}
GIT_PATCH_PREFIX = ("-p", "-u", "-U", "-W", "--patch", "--unified", "--function-context", "--binary", "--word-diff",
                    "--color-words", "--cc", "--check")

# 表示するコマンド(requirements.md の用語の 32)
DISPLAY = {"cat", "tac", "head", "tail", "less", "more", "bat", "batcat", "nl", "grep", "egrep", "fgrep", "rg",
           "ag", "ack", "awk", "gawk", "sed", "cut", "sort", "uniq", "strings", "xxd", "od", "hexdump", "base64",
           "diff", "paste", "column", "jq", "yq", "view"}
GREP_LIKE = {"grep", "egrep", "fgrep", "rg", "ag", "ack"}
GREP_QUIET = {"grep", "egrep", "fgrep", "git grep"}  # -c・-q・-l・-L で値を出力しなくなるもの
GREP_QUIET_LONG = {"--count", "--quiet", "--silent", "--files-with-matches", "--files-without-match"}
GREP_VALUE_SHORT = {"grep": "efmABCdD", "egrep": "efmABCdD", "fgrep": "efmABCdD", "rg": "efmABCgtTjMEr",
                    "ag": "GgmABC", "ack": "GgmABC", "git grep": "efmABCO"}
GREP_VALUE_LONG = {"--max-count", "--after-context", "--before-context", "--context", "--include", "--exclude",
                   "--exclude-dir", "--exclude-from", "--glob", "--iglob", "--type", "--type-not", "--type-add",
                   "--type-clear", "--max-depth", "--maxdepth", "--color", "--colour", "--colors", "--sort", "--sortr",
                   "--threads", "--max-columns", "--max-filesize", "--encoding", "--engine", "--replace",
                   "--ignore-file", "--pre-glob", "--context-separator", "--field-match-separator",
                   "--field-context-separator", "--path-separator", "--label", "--binary-files", "--devices",
                   "--directories", "--group-separator"}
SED_INPLACE_RE = re.compile("^-[nErsuz]*i")
JQ_VALUE = {"--arg": 2, "--argjson": 2, "--slurpfile": 2, "--rawfile": 2, "--indent": 1, "-L": 1}
YQ_SUBCOMMANDS = {"e", "eval", "ea", "eval-all"}


def is_sensitive(path):
    """path が、秘密を入れる慣習の名前のファイルを指すか。"""
    return bool(SENSITIVE_RE.search(path)) and not EXCLUDED_RE.search(path)


def glob_match(name, pattern):
    if name.startswith(".") and not pattern.startswith("."):
        return False  # シェルの glob の記号は、名前の先頭の . に当たらない
    return fnmatch.fnmatchcase(name, pattern)


def is_sensitive_glob(path):
    """path の末尾の要素が glob で、秘密を入れる慣習の名前に当たるか。ファイルの一覧は読まず、名前の代表と照合する。
    ふつうの名前にも当たる glob と、記号のほかの文字が少ない glob は、名前を判定できない形として False を返す。
    代表の名前の一部に偶然当たる glob(*255* が id_ed25519 に当たる、など)を止めないためである。"""
    base = path.rsplit("/", 1)[-1]
    if not GLOB_SYMBOL_RE.search(base):
        return False
    literal = GLOB_SYMBOL_RE.sub("", base)  # glob の記号のほかの文字
    if len(literal) < GLOB_MIN_LITERAL:
        return False
    if any(glob_match(name, base) for name in GLOB_ORDINARY):
        return False
    if GLOB_EXT_RE.search(base):
        return True  # 末尾が、鍵などの型である(*.pem、tls*.key)
    # 代表の名前に当たり、記号のほかの文字が、その名前の半分以上である(.env*、.en?、id_*)
    if any(glob_match(name, base) and 2 * len(literal) >= len(name) for name in GLOB_SAMPLES):
        return True
    # 記号を除いた名前が、慣習の名前である(.env.st* など)
    return glob_match(literal, base) and is_sensitive(literal)


def names_secret(path):
    """表示するコマンドの引数 path が、秘密を入れる慣習の名前のファイルを指すか。glob も判定する。"""
    return is_sensitive(path) or is_sensitive_glob(path)


# ---- コマンドの文字列を、単純なコマンドに分ける ----

def strip_heredocs(command):
    """ヒアドキュメントの中身の行を除く。中身は、コマンドではなく、書き込む文章であることが多いためである。"""
    if "<<" not in command:
        return command
    lines = command.split(NL)
    # 終わりの行の候補を、行の文字列から行の番号の列(小さい順)に引けるようにする。
    # 終わりの行のない <<語 が多いコマンドでも、行ごとに後ろの全部の行を探さずに済ませるためである
    where = {}
    for j, line in enumerate(lines):
        where.setdefault(line.strip(), []).append(j)
    out, i = [], 0
    while i < len(lines):
        out.append(lines[i])
        for m in HEREDOC_RE.finditer(lines[i]):
            word = next(g for g in m.groups() if g is not None)
            ends = where.get(word, ())
            k = bisect.bisect_right(ends, i)
            if k < len(ends):
                i = ends[k]
        i += 1
    return NL.join(out)


def close_paren(text, i):
    """$( のあとの位置 i から読み、対応する ) の位置を返す。なければ -1 を返す。引用符の中のかっこは数えない。"""
    depth, n = 1, len(text)
    while i < n:
        c = text[i]
        if c == BACKSLASH:
            i += 2
            continue
        if c == SQ:
            i = text.find(SQ, i + 1)
        elif c == DQ:
            i = close_dquote(text, i + 1)
        elif c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
            if depth == 0:
                return i
        if i < 0:
            return -1
        i += 1
    return -1


def close_dquote(text, i):
    """二重引用符のあとの位置 i から読み、閉じる二重引用符の位置を返す。なければ -1 を返す。"""
    n = len(text)
    while i < n:
        c = text[i]
        if c == BACKSLASH:
            i += 2
            continue
        if c == DQ:
            return i
        if text.startswith("$(", i):
            i = close_paren(text, i + 2)
            if i < 0:
                return -1
        i += 1
    return -1


def close_backtick(text, i):
    """バッククォートのあとの位置 i から読み、閉じるバッククォートの位置を返す。なければ -1 を返す。"""
    n = len(text)
    while i < n:
        if text[i] == BACKSLASH:
            i += 2
            continue
        if text[i] == BACKTICK:
            return i
        i += 1
    return -1


def tokenize(text, subs=None):
    """(種類, 値) の列を返す。種類は、語が "w"、演算子が "o" である。
    引用符で囲んだ記号(';' など)は語になり、演算子と区別される。引用符が閉じていなければ ValueError を送出する。
    subs に列を渡すと、二重引用符の中のコマンド置換($(…) とバッククォート)の中の文字列を、その列に足す。"""
    out, buf, has = [], [], False
    i, n = 0, len(text)

    def flush():
        nonlocal buf, has
        if has:
            out.append(("w", "".join(buf)))
        buf, has = [], False

    while i < n:
        c = text[i]
        if c == BACKSLASH:
            if i + 1 < n and text[i + 1] != NL:
                buf.append(text[i + 1])
                has = True
            i += 2
        elif c == SQ:
            j = text.find(SQ, i + 1)
            if j < 0:
                raise ValueError("引用符が閉じていない")
            buf.append(text[i + 1:j])
            has = True
            i = j + 1
        elif c == DQ:
            i += 1
            while True:
                if i >= n:
                    raise ValueError("引用符が閉じていない")
                c = text[i]
                if c == DQ:
                    break
                if c == BACKSLASH and i + 1 < n and text[i + 1] in (DQ, BACKSLASH, "$", BACKTICK, NL):
                    if text[i + 1] != NL:
                        buf.append(text[i + 1])
                    i += 2
                    continue
                # 二重引用符の中でも、$(…) とバッククォートの中は実行される。中の文字列を取り出し、呼び出した側が判定する
                j, inner = -1, ""
                if text.startswith("$(", i):
                    j = close_paren(text, i + 2)
                    inner = text[i + 2:j]
                elif c == BACKTICK:
                    j = close_backtick(text, i + 1)
                    inner = text[i + 1:j].replace(BACKSLASH + BACKTICK, BACKTICK)
                if j > i:
                    if subs is not None:
                        subs.append(inner)
                    buf.append(text[i:j + 1])
                    i = j + 1
                    continue
                buf.append(c)
                i += 1
            has = True
            i += 1
        elif c == NL:
            flush()
            out.append(("o", ";"))
            i += 1
        elif c in (" ", TAB):
            flush()
            i += 1
        elif c == "#" and not has:
            while i < n and text[i] != NL:  # コメント。行の終わりまで読み飛ばす
                i += 1
        elif c == BACKTICK:
            flush()
            out.append(("o", BACKTICK))
            i += 1
        elif c in "();|&<>":
            op = next(o for o in OPERATORS if text.startswith(o, i))
            if has and op[0] in "<>" and "".join(buf).isdigit():
                buf, has = [], False  # 2> などの、ファイル記述子の番号
            flush()
            out.append(("o", op))
            i += len(op)
        else:
            buf.append(c)
            has = True
            i += 1
    flush()
    return out


def segments(tokens):
    """単純なコマンドごとに、(語の列, 入力のリダイレクトの元のファイルの列) を返す。
    case の型の語と、配列の代入(名前=( … ))の中の語は、コマンドではないため、返さない。
    case と esac を数え、case の中でだけ、) を型の終わりとして読む。"""
    out, words, inputs = [], [], []
    # 開いているかっこと case を積む。"(" はかっこ、"a" は配列の代入である。
    # case は [状態, 型の中のかっこの数, 型の語か先頭の ( を読んだか] で、状態は head(in の前)・pattern(型)・body(本体)である
    stack = []
    grouped = False  # かっこか case を閉じた直後である。直後の入力のリダイレクトは、閉じたものの入力で、コマンドのない形ではない
    testing = False  # [[ と ]] の間である。この間のかっこは、型か条件のまとまりで、コマンドではない
    i = 0

    def flush():
        nonlocal words, inputs, grouped
        if words or (inputs and not grouped):
            out.append((words, inputs))
        words, inputs, grouped = [], [], False

    while i < len(tokens):
        kind, value = tokens[i]
        top = stack[-1] if stack else None
        case = top if isinstance(top, list) else None
        if top == "a":
            # 配列の代入の中である。語は判定しない。コマンド置換の中は、かっことして積み、判定する
            if kind == "o" and value == "(":
                stack.append("(")
            elif kind == "o" and value == ")":
                stack.pop()
        elif case is not None and case[0] == "pattern":
            # 型である。in・;;・;& の直後の ( は、型の始まりである。型を閉じる ) まで、語を判定しない
            if kind == "w":
                if value == "esac" and not case[2]:
                    stack.pop()
                    grouped = True
                case[2] = True
            elif value == "(":
                if case[2]:
                    case[1] += 1
                case[2] = True
            elif value == ")":
                if case[1]:
                    case[1] -= 1
                else:
                    case[0] = "body"
        elif kind == "w":
            if case is not None and case[0] == "head" and value == "in":
                words, inputs = [], []
                case[0], case[1], case[2] = "pattern", 0, False
            elif case is not None and case[0] == "body" and value == "esac" and not words:
                stack.pop()
                grouped = True
            else:
                if value == "case" and all(w in KEYWORDS for w in words):
                    stack.append(["head", 0, False])
                elif value == "[[" and all(w in KEYWORDS for w in words):
                    testing = True
                elif value == "]]":
                    testing = False
                words.append(value)
        elif value in SEPARATORS:
            if value == "(":
                before = tokens[i - 1] if i else ("o", "")
                array = before[0] == "w" and bool(ARRAY_ASSIGN_RE.match(before[1])) and words[-1:] == [before[1]]
                # [[ ]] の中のかっこも、配列の代入と同じく、中の語を判定しない。$( で始まるコマンド置換は、判定する
                inert = array or (testing and not (before[0] == "w" and before[1].endswith("$")))
                flush()
                stack.append("a" if inert else "(")
            elif value == ")":
                flush()
                if top == "(":
                    stack.pop()
                    grouped = True
            elif case is not None and case[0] == "body" and (
                    value == ";;" or (value == ";" and tokens[i + 1:i + 2] == [("o", "&")])):
                flush()  # ;; と ;& は、節の終わりである。次は型である
                case[0], case[1], case[2] = "pattern", 0, False
            else:
                flush()
        elif i + 1 < len(tokens) and tokens[i + 1][0] == "w":
            # リダイレクト。次の語は、その先のファイルか、ヒアドキュメントの区切りの語で、引数ではない
            if value == "<":
                inputs.append(tokens[i + 1][1])
            i += 1
        i += 1
    flush()
    return out


def strip_prefix(words):
    """先頭の環境変数の代入と、sudo・env・command・builtin・nohup・time・timeout を外す。
    (代入した名前の列, 残りの語の列, 後ろにコマンドのない env か) を返す。"""
    assigns, i, last, options = [], 0, None, []
    while i < len(words):
        word = words[i]
        m = ASSIGN_RE.match(word)
        if m:
            assigns.append(m.group(1))
            i += 1
            continue
        if word in KEYWORDS:
            i += 1
            continue
        name = os.path.basename(word)
        if name not in WRAPPERS:
            break
        last, options = name, []
        i += 1
        while i < len(words) and words[i].startswith("-"):
            option = words[i]
            options.append(option)
            i += 1
            if option == "--":
                break
            if option in WRAPPERS[name]:
                i += 1
        if name == "command" and any(not o.startswith("--") and ("v" in o or "V" in o) for o in options):
            return assigns, [], False  # command -v と -V は、あとの語を実行せず、その語の場所を出力するだけである
        if name == "timeout":
            i += 1  # 時間の引数
    rest = words[i:]
    quiet = {"-", "-i", "--ignore-environment", "--help", "--version"}
    bare_env = last == "env" and not rest and not any(o in quiet for o in options)
    return assigns, rest, bare_env


def shell_script(args):
    """bash・sh・zsh の -c に渡した文字列を返す。なければ None。"""
    i = 0
    while i < len(args):
        a = args[i]
        if a.startswith("--"):
            i += 2 if a in ("--rcfile", "--init-file") else 1
        elif len(a) > 1 and a[0] in "-+":
            if a[0] == "-" and "c" in a:
                return args[i + 1] if i + 1 < len(args) else None
            i += 2 if a[-1] in "oO" else 1
        else:
            return None
    return None


def ssh_command(args):
    """ssh の接続先のあとのコマンドを、1 つの文字列で返す。"""
    i = 0
    while i < len(args) and args[i].startswith("-"):
        i += 2 if len(args[i]) == 2 and args[i][1] in "bcDEeFIiJLlmOopQRSWw" else 1
    return " ".join(args[i + 1:])


def find_commands(args):
    """find の -exec のあとのコマンドを、語の列で返す。"""
    out, i = [], 0
    while i < len(args):
        if args[i] in ("-exec", "-execdir", "-ok", "-okdir"):
            j = i + 1
            while j < len(args) and args[j] not in (";", "+"):
                j += 1
            out.append(args[i + 1:j])
            i = j
        i += 1
    return out


# ---- 判定 ----

class Found:
    def __init__(self):
        self.bypass = []   # 検査を省く指定
        self.display = []  # 値を表示するコマンド。(コマンドの名前, ファイルの名前か None)


def no_verify(sub, args):
    """検査を省く指定を返す。なければ None。値を取るオプションの引数は、指定として読まない。"""
    short_values, long_values = GUARDED[sub]
    i = 0
    while i < len(args):
        a = args[i]
        i += 1
        if a == "--":
            break
        if a.startswith("--"):
            if len(a) >= len("--no-veri") and "--no-verify".startswith(a):
                return a
            if a in long_values:
                i += 1
        elif len(a) > 1 and a[0] == "-":
            for k in range(1, len(a)):
                if a[k] in short_values:
                    if k == len(a) - 1:
                        i += 1  # 値は次の語である
                    break
                if a[k] in OPTIONAL_VALUE:
                    break
                if a[k] == "n" and sub == "commit":
                    return "-n" if a == "-n" else "-n(" + a + " の中)"
    return None


def check_git_config(args, found):
    wide, action, positional = None, None, []
    i = 0
    while i < len(args):
        a = args[i]
        i += 1
        if a in ("--global", "--system"):
            wide = a
        elif a in ("--file", "-f"):
            wide = a
            i += 1
        elif a.startswith("--file="):
            wide = "--file"
        elif a in ("--unset", "--unset-all"):
            action = "unset"
        elif a in GIT_CONFIG_READ:
            action = action or "read"
        elif a in GIT_CONFIG_VALUE:
            i += 1
        elif not a.startswith("-"):
            positional.append(a)
    if positional and "." not in positional[0]:
        sub = positional.pop(0)  # git config の下位コマンド(get・set・unset など)
        if sub == "unset":
            action = "unset"
        elif sub == "set":
            action = action or "write"
        else:
            return
    if not positional or positional[0].lower() != "core.hookspath" or action == "read":
        return
    if action is None:
        if len(positional) < 2:
            return  # 名前だけを渡す形は、読むだけである
        action = "write"
    if action == "unset":
        found.bypass.append("git config での core.hooksPath の削除(" + (wide or "リポジトリの設定") + ")")
    elif wide:
        found.bypass.append("git config での core.hooksPath の書き込み(" + wide + ")")
    elif len(positional) >= 2 and positional[1] in ("", "/dev/null"):
        found.bypass.append("git config での core.hooksPath の書き込み(値が /dev/null か空)")


def grep_files(name, args):
    """(値を出力しない形か, ファイルの候補の列) を返す。検索の語は、ファイルの候補にしない。"""
    value_short = GREP_VALUE_SHORT[name]
    quiet, pattern_given, positional = False, False, []
    i = 0
    while i < len(args):
        a = args[i]
        i += 1
        if a == "--":
            positional += args[i:]
            break
        if a.startswith("--"):
            option = a.split("=", 1)[0]
            if option in GREP_QUIET_LONG:
                quiet = True
            if option in ("--regexp", "--file"):
                pattern_given = True
            if "=" not in a and (option in ("--regexp", "--file") or option in GREP_VALUE_LONG):
                i += 1
        elif len(a) > 1 and a[0] == "-":
            for k in range(1, len(a)):
                if a[k] in "ef":
                    pattern_given = True
                if a[k] in value_short:
                    if k == len(a) - 1:
                        i += 1
                    break
                if a[k] in "cqlL":
                    quiet = True
        else:
            positional.append(a)
    if not pattern_given:
        positional = positional[1:]
    return quiet and name in GREP_QUIET, positional


def plain_args(args):
    return [a for a in args if not a.startswith("-")]


def display_files(name, args):
    """表示するコマンドが読むファイルの候補を返す。値を出力しない形なら None を返す。"""
    if name in GREP_LIKE:
        quiet, files = grep_files(name, args)
        return None if quiet else files
    if name == "sed":
        if any(SED_INPLACE_RE.match(a) or a.startswith("--in-place") for a in args):
            return None  # 書き換えであり、値を表示しない
        return plain_args(args)[1:]  # 1 つ目は sed の式である
    if name in ("awk", "gawk"):
        return plain_args(args)[1:]
    if name == "jq":
        out, i = [], 0
        while i < len(args):
            if args[i] in JQ_VALUE:
                i += JQ_VALUE[args[i]]
            elif not args[i].startswith("-"):
                out.append(args[i])
            i += 1
        return out[1:]  # 1 つ目は jq の式である
    if name == "yq":
        out = plain_args(args)
        while out and out[0] in YQ_SUBCOMMANDS:
            out = out[1:]
        return out[1:]
    return plain_args(args)


def git_no_value(args):
    """git diff・git show のオプションが、差分の本文を出力しない形か(--stat・--name-only など。-p などがあれば出力する)。"""
    options = []
    for a in args:
        if a == "--":
            break
        if a.startswith("-"):
            options.append(a)
    if any(o.startswith(GIT_PATCH_PREFIX) for o in options):
        return False
    return any(o.split("=", 1)[0] in GIT_NO_VALUE for o in options)


def check_git_display(sub, args, found):
    if sub == "log" and not any(a in ("-p", "-u", "--patch") or a.startswith("--patch-with") for a in args):
        return
    if sub == "grep":
        quiet, files = grep_files("git grep", args)
        if quiet:
            return
    else:
        files = plain_args(args)
        if sub in ("diff", "show") and git_no_value(args):
            # 差分の本文を出力しない形である。git show の <コミット>:<場所> の形は、この形でも中身を出力するため、判定する
            files = [f for f in files if sub == "show" and ":" in f]
    for f in files:
        if f.startswith((":!", ":^")) or (f.startswith(":(") and "exclude" in f.split(")", 1)[0]):
            continue  # 除く指定(:!<場所>・:^<場所>・:(exclude)<場所>)は、その場所を表示しない
        path = f.rsplit(":", 1)[-1]  # HEAD:<場所> の形は、場所だけを見る
        if names_secret(path):
            found.display.append(("git " + sub, path))


def check_git(args, assigns, found):
    overrides = []
    i = 0
    while i < len(args) and args[i].startswith("-"):
        a = args[i]
        value = None
        if a in ("-c", "--config-env"):
            value = args[i + 1] if i + 1 < len(args) else ""
            i += 2
        elif a.startswith("--config-env="):
            a, value = a.split("=", 1)
            i += 1
        elif a in GIT_GLOBAL_VALUE:
            i += 2
        else:
            i += 1
        if value is not None and value.split("=", 1)[0].strip().lower() == "core.hookspath":
            overrides.append(a + " core.hooksPath=…")
    if i >= len(args):
        return
    sub, rest = args[i], args[i + 1:]
    if sub in GUARDED:
        for o in overrides:
            found.bypass.append("git " + sub + " の " + o + "(フックの場所の上書き)")
        for name in assigns:
            if name in GIT_CONFIG_ENV:
                found.bypass.append("git " + sub + " の前の " + name + "= の代入(git の設定の差し替え)")
        hit = no_verify(sub, rest)
        if hit:
            found.bypass.append("git " + sub + " の " + hit)
    elif sub == "config":
        check_git_config(rest, found)
    elif sub in GIT_DISPLAY:
        check_git_display(sub, rest, found)


def lists_variables(args):
    """declare・typeset が、名前の指定なしで、変数の全体を出力する形か(引数なし、-p、-x)。"""
    letters = ""
    for a in args:
        if len(a) < 2 or a[0] != "-":
            return False  # 名前の指定がある
        letters += a[1:]
    return all(c in "pxg" for c in letters)


def check_words(words, inputs, found, depth):
    """1 つの単純なコマンドを判定する。"""
    assigns, rest, bare_env = strip_prefix(words)
    if bare_env:
        found.display.append(("env", None))
        return
    if not rest:
        # コマンドの語がなく、入力のリダイレクトだけがある形($(< 名前) など)は、そのファイルの中身を読む
        for f in inputs:
            if PROC_ENVIRON_RE.match(f):
                found.display.append(("入力のリダイレクト", None))
            elif names_secret(f):
                found.display.append(("入力のリダイレクト", f))
        return
    name, args = os.path.basename(rest[0]), rest[1:]
    if name in SHELLS:
        script = shell_script(args)
        if script is not None:
            inspect(script, found, depth + 1)
    elif name == "eval":
        inspect(" ".join(args), found, depth + 1)
    elif name == "ssh":
        inspect(ssh_command(args), found, depth + 1)
    elif name == "find":
        if depth < MAX_DEPTH:
            for sub in find_commands(args):
                check_words(sub, [], found, depth + 1)
    elif name == "git":
        check_git(args, assigns, found)
    elif name == "printenv":
        if not plain_args(args) and "--help" not in args and "--version" not in args:
            found.display.append(("printenv", None))
    elif name == "export":
        if all(a == "-p" for a in args):
            found.display.append(("export", None))
    elif name == "set":
        if not args:  # 引数のない set は、変数の全体を出力する。set -e・set -- a b などは通す
            found.display.append(("set", None))
    elif name in ("declare", "typeset"):
        if lists_variables(args):
            found.display.append((name, None))
    elif name in DISPLAY:
        files = display_files(name, args)
        if files is not None:
            for f in files + inputs:
                if PROC_ENVIRON_RE.match(f):
                    found.display.append((name, None))
                elif names_secret(f):
                    found.display.append((name, f))
    elif any(PROC_ENVIRON_RE.match(f) for f in inputs):
        found.display.append((name, None))


def inspect(command, found, depth=0):
    """コマンドの文字列を単純なコマンドに分け、1 つずつ判定する。結果は found に足す。"""
    if depth > MAX_DEPTH or not command:
        return
    subs = []
    try:
        tokens = tokenize(strip_heredocs(command), subs)
    except ValueError:
        return  # 引用符が閉じていない。単純なコマンドに分けられないため、通す
    for words, inputs in segments(tokens):
        check_words(words, inputs, found, depth)
    for sub in subs:  # 二重引用符の中のコマンド置換
        inspect(sub, found, depth + 1)


# ---- 止めたときの文面 ----

def unique(items):
    out = []
    for item in items:
        if item not in out:
            out.append(item)
    return out


def bypass_message(found):
    lines = ["検査を省く指定があるため、このコマンドを止めた(~/.claude/hooks/secret-guard.py)。"]
    lines += ["- " + b for b in unique(found.bypass)]
    lines += [
        "検査を省かずに、コミットか push を実行する。検査が止めた内容が誤検出であれば、次のどれかで逃がす。",
        "1. 該当する行の末尾に、印の gitleaks:allow を書く。",
        "2. リポジトリの直下の .gitleaksignore に、検出の fingerprint を書く。",
        "3. リポジトリの .gitleaks.toml の allowlist に書く。.gitleaks.toml を新しく作るときは、"
        "標準の規則を読み込む指定([extend] の useDefault = true)も書く。この指定がないと、標準の規則が使われない。",
        "検出が実際の値であったときの手順と、フックの戻し方は、dotfiles の README の「" + README_SECTION + "」の節にある。",
    ]
    return NL.join(lines)


def display_message(found):
    hits = unique(found.display)
    files = unique([f for _, f in hits if f])
    lines = ["秘密を含みうるファイルの値か、環境変数の値を表示するコマンドであるため、このコマンドを止めた"
             "(~/.claude/hooks/secret-guard.py)。表示した値は、会話の記録に残る。"
             "行を除く条件を付けても、出力を後ろのコマンドに渡しても、止める。"]
    for name, f in hits:
        lines.append("- " + name + ": " + (f if f else "環境変数の全体"))
    lines.append("値を表示せずに、次の方法で進める。")
    for f in files:
        lines.append("- 名前だけを読む: " + SELF + " names " + local_path(f))
    if len(files) < len(hits):
        lines.append("- 環境変数の名前だけを読む: " + SELF + " names")
    for f in files:
        lines.append("- 値を表示せずに使う: set -a; . " + local_path(f) + "; set +a のあとに、同じシェルでコマンドを実行する。")
    if not files:
        lines.append("- 値を表示せずに使う: 環境変数は、コマンドの中で名前で参照する。"
                     "ファイルの値は、set -a; . <ファイル>; set +a のあとに、同じシェルでコマンドを実行する。")
    return NL.join(lines)


def local_path(path):
    """場所のない名前に ./ を付ける。「. <名前>」が PATH を探さないようにするためである。"""
    return path if "/" in path else "./" + path


def message(found):
    parts = []
    if found.bypass:
        parts.append(bypass_message(found))
    if found.display:
        parts.append(display_message(found))
    return (NL + NL).join(parts)


# ---- names: 名前だけを出力する ----

NAME_RE = re.compile("^[ " + TAB + "]*(?:export[ " + TAB + "]+)?([A-Za-z_][A-Za-z0-9_.-]*)[ " + TAB + "]*=(.*)$")
TOKEN_NAME_LENGTH = 16  # これ以上の長さで、値が空か = だけの行は、名前として出力しない


def json_keys(data, prefix, out):
    if isinstance(data, dict):
        for key, value in data.items():
            path = prefix + "." + str(key) if prefix else str(key)
            out.append(path)
            json_keys(value, path, out)
    elif isinstance(data, list):
        for value in data:
            json_keys(value, prefix + "[]", out)


def names_of(text):
    """(名前の列, 名前として出力しなかった行の数) を返す。形が分からなければ (None, 0) を返す。"""
    if text.lstrip()[:1] in ("{", "["):
        try:
            data = json.loads(text)
        except ValueError:
            data = None
        keys = []
        json_keys(data, "", keys)
        if keys:
            return unique(keys), 0
    names, skipped = [], 0
    for line in text.splitlines():
        s = line.strip()
        if not s or s[0] in "#;" or (s[0] == "[" and s[-1] == "]"):
            continue
        m = NAME_RE.match(line)
        if not m:
            return None, 0
        # 符号化した値は、末尾が = で終わることがある。その行の全体を、名前と読まないようにする
        if len(m.group(1)) >= TOKEN_NAME_LENGTH and not m.group(2).strip().strip("="):
            skipped += 1
            continue
        names.append(m.group(1))
    if not names:
        return None, 0
    return unique(names), skipped


def cmd_names(paths):
    if not paths:
        for name in sorted(os.environ):
            print(name)
        return 0
    code = 0
    for path in paths:
        try:
            with open(path, encoding="utf-8", errors="replace") as fh:
                text = fh.read()
        except OSError as e:
            print("secret-guard: 読めない: " + path + "(" + (e.strerror or type(e).__name__) + ")", file=sys.stderr)
            code = 1
            continue
        if len(paths) > 1:
            print("# " + path)
        names, skipped = names_of(text)
        if names is None:
            print("名前を読める形ではない。行数: " + str(len(text.splitlines())))
            continue
        for name in names:
            print(name)
        if skipped:
            print("# 名前として出力しなかった行: " + str(skipped))
    return code


# ---- 入口 ----

def hook():
    data = json.load(sys.stdin)
    if not isinstance(data, dict) or data.get("tool_name") != "Bash":
        return
    command = (data.get("tool_input") or {}).get("command")
    if not isinstance(command, str):
        return
    found = Found()
    inspect(command, found)
    text = message(found)
    if text:
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": text,
        }}, ensure_ascii=False))


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "names":
        try:
            return cmd_names(sys.argv[2:])
        except Exception as e:  # 例外の文に値が入らないよう、種類だけを出力する
            print("secret-guard: names に失敗した(" + type(e).__name__ + ")", file=sys.stderr)
            return 1
    try:
        hook()
    except Exception:  # フックの不具合で作業を止めない。何も出力せず、終了コード 0 で終える
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
