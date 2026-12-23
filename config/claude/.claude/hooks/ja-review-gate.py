#!/usr/bin/env python3
"""ja-review を通していない日本語の本文で、Issue・PR・コメント・研究の報告を投稿・公開する操作を止める。

Claude Code の PreToolUse フック(Bash)として動く(~/.claude/settings.json)。

  ja-review-gate.py              フック。標準入力にフックの入力の JSON を受け取る
  ja-review-gate.py stamp F...   ja-review の指摘を反映した本文ファイルを記録する
  ja-review-gate.py check F...   記録があるかを表示する。記録のないファイルがあれば終了コード 1 を返す

F にディレクトリを渡すと、中の .md・.markdown・.yml・.yaml をすべて対象にする。
記録は本文の sha256 で、~/.cache/ja-review/stamps/<sha256> に置く(JA_REVIEW_STAMP_DIR で変えられる)。
記録のあとで本文を変えると、記録と合わなくなり、再び止まる。
本文の URL が GitHub で後ろの文字までリンクになるときも止める(「#16(URL)を」の形。tapoh22334/dotfiles#179)。
フック自身が失敗したときは止めない。終了コード 1 は、Claude Code ではツールの実行を続ける扱いである。
経緯は tapoh22334/dotfiles#158 と value/001-ja-review-gate/ にある。
"""
import fnmatch
import hashlib
import json
import os
import re
import shlex
import sys

NL = chr(10)
BACKTICK = chr(96)
BACKSLASH = chr(92)
STAMP_DIR = os.environ.get("JA_REVIEW_STAMP_DIR") or os.path.expanduser("~/.cache/ja-review/stamps")
SELF = "python3 ~/.claude/hooks/ja-review-gate.py"
BODY_EXTS = (".md", ".markdown", ".yml", ".yaml")

# コマンドの区切り。shlex の punctuation_chars が 1 語に切り出すもの
SEPARATORS = {"&&", "||", ";", "|", "&", "(", ")", ";;", "|&"}
# 書き込みのリダイレクト。次の語が書き込まれるファイルである
WRITE_REDIRECTS = {">", ">>", ">|", "&>", "&>>"}
SHELLS = {"bash", "sh", "zsh"}
# 対象のコマンドの前に置かれても、対象の判定を妨げない語
LEADING = {"env", "command", "time", "exec", "sudo", "nohup", "nice", "xargs", "timeout",
           "if", "elif", "while", "until", "then", "do", "else", "{", "!"} | SHELLS
# 標準入力を指すパス
STDIN_PATHS = {"-", "/dev/stdin", "/dev/fd/0", "/proc/self/fd/0"}
# 本文を出す gh のサブコマンドと、本文を取る選択肢(直接書く選択肢, ファイルで渡す選択肢)
BODY_OPTS = ({"--body", "-b"}, {"--body-file", "-F"})
GH_TARGETS = {
    ("issue", "create"): BODY_OPTS, ("issue", "edit"): BODY_OPTS, ("issue", "comment"): BODY_OPTS,
    ("pr", "create"): BODY_OPTS, ("pr", "edit"): BODY_OPTS, ("pr", "comment"): BODY_OPTS,
    ("pr", "review"): BODY_OPTS, ("pr", "merge"): BODY_OPTS,
    ("issue", "close"): ({"--comment", "-c"}, set()), ("pr", "close"): ({"--comment", "-c"}, set()),
}
GH_TARGETS[("issue", "new")] = GH_TARGETS[("issue", "create")]  # gh の別名
GH_TARGETS[("pr", "new")] = GH_TARGETS[("pr", "create")]
# gh のサブコマンドより前に置ける、値を取る選択肢
GH_GLOBAL = {"-R", "--repo"}
# apply.sh で GitHub に書かないモード。#153 で apply.sh の引数が変わったら、ここだけを直す
APPLY_READONLY = {"--check", "--plan", "--verify", "-h", "--help"}


def has_japanese(text):
    for ch in text:
        o = ord(ch)
        if o in (0x30FB, 0x30FC):  # 中黒と長音だけでは日本語の文と見なさない
            continue
        if 0x3040 <= o <= 0x30FF or 0x3400 <= o <= 0x9FFF or 0xFF66 <= o <= 0xFF9F:
            return True
    return False


CODE_RE = re.compile("(" + BACKTICK * 3 + ".*?" + BACKTICK * 3 + "|" + BACKTICK + "[^" + BACKTICK + NL + "]*" + BACKTICK + ")", re.S)
URL_RE = re.compile(r"https?://[^\s<>]+")


def spread_links(text):
    """GitHub が後ろの文字までリンクにする URL を返す。
    GitHub は文中の URL を空白までリンクにする。「#16(URL)を」と書くと、「)を」から先もリンクになる。
    Markdown のリンク「[#16](URL)」と「<URL>」は範囲が決まるため、対象にしない。コードの中も対象にしない。"""
    text = CODE_RE.sub(" ", text)
    out = []
    for m in URL_RE.finditer(text):
        before = text[max(0, m.start() - 2):m.start()]
        if before.endswith("<") or before == "](":
            continue
        url = m.group(0)
        if any(ord(ch) > 0x7F for ch in url):
            out.append(url if len(url) <= 80 else url[:80] + "…")
    return out


def scan_links(label, text, ctx):
    for url in spread_links(text):
        ctx.found.links.append(label + ": " + url)


def digest(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def is_stamped(path):
    return os.path.exists(os.path.join(STAMP_DIR, digest(path)))


MAX_FILES = 500  # ディレクトリの中で調べる本文のファイルの上限


class TooManyFiles(Exception):
    pass


def files_in(path):
    """本文として調べるファイル。ディレクトリなら中の本文のファイルをすべて返す。"""
    if os.path.isdir(path):
        out = []
        for root, dirs, names in os.walk(path):
            dirs[:] = [d for d in dirs if not d.startswith(".") and d != "node_modules"]
            for n in sorted(names):
                if n.endswith(BODY_EXTS):
                    out.append(os.path.join(root, n))
                    if len(out) > MAX_FILES:
                        raise TooManyFiles(path)
        return out
    if os.path.isfile(path):
        return [path]
    return []  # 存在しない。コマンド自身が失敗し、何も出ないため、止めない


def resolve(path, cwd):
    p = os.path.expandvars(os.path.expanduser(path))
    return p if os.path.isabs(p) else os.path.normpath(os.path.join(cwd, p))


class Found:
    def __init__(self):
        self.files = []   # 記録のない本文ファイル
        self.inline = []  # コマンドに直接書いた日本語の本文
        self.opaque = []  # 中身を調べられない本文
        self.links = []   # 後ろの文字までリンクになる URL
        self.stamp_pending = 0  # 止めた本文のうち、同じコマンドの中で先に stamp しているものの数(dotfiles#196)

    def __bool__(self):
        return bool(self.files or self.inline or self.opaque or self.links)

    def merge(self, other):
        self.files += other.files
        self.inline += other.inline
        self.opaque += other.opaque
        self.links += other.links
        self.stamp_pending += other.stamp_pending


class Ctx:
    """1 つのコマンドの文字列を調べる間の状態。"""

    def __init__(self, raw, cwd, stamped=None):
        self.raw = raw
        self.cwd = cwd
        self.stamped = [] if stamped is None else stamped  # 同じコマンドの中で、ここまでに stamp するパス
        self.heredocs = {}    # 一意の区切りの語 → ヒアドキュメントの中身
        self.written = {}     # 同じコマンドの中で書き込まれるファイル → 中身(読めなければ None)
        self.found = Found()

    def heredoc(self, delim):
        return self.heredocs.get(delim.lstrip("-")) if delim else None


def note_stamp(args, ctx):
    """args が「ja-review-gate.py stamp F...」なら、F を覚える。フックはコマンドの実行前に動くため、この記録はまだない。"""
    names = [os.path.basename(a) for a in args]
    if not (names[0].startswith("python") or names[0] in ("uv", "ja-review-gate.py")) or "ja-review-gate.py" not in names:
        return
    rest = args[names.index("ja-review-gate.py") + 1:]
    if rest[:1] == ["stamp"]:
        try:
            ctx.stamped += [resolve(a, ctx.cwd) for a in positional(rest[1:])]
        except ValueError:  # 案内のためだけの処理なので、読めないパスで判定を止めない
            pass


def note_blocked(path, ctx):
    """止めた本文 path(絶対パス)を、同じコマンドの中で先に stamp していれば数える。
    展開されない変数を含むパスは、どのファイルにも一致しうるものとして扱う。"""
    for s in ctx.stamped:
        in_dir = path.startswith(s.rstrip("/") + "/") and path.endswith(BODY_EXTS)
        if path == s or in_dir or "$" in s or fnmatch.fnmatchcase(path, s):
            ctx.found.stamp_pending += 1
            return


def check_file(path, ctx):
    if path.startswith("<") or path.startswith("$("):
        ctx.found.opaque.append(path + "(プロセス置換かコマンド置換)")
        return
    p = resolve(path, ctx.cwd)
    if "$" in p:
        ctx.found.opaque.append(path + "(展開されない変数)")
        return
    try:
        targets = files_in(p) if p not in ctx.written else []
    except TooManyFiles:
        ctx.found.opaque.append(path + "(本文のファイルが " + str(MAX_FILES) + " を超える)")
        return
    if p in ctx.written:
        content = ctx.written[p]
        if content is not None:
            scan_links(path, content, ctx)
        if content is None:
            ctx.found.opaque.append(path + "(同じコマンドの中で書き込む)")
            note_blocked(p, ctx)
        elif has_japanese(content):
            digest_text = hashlib.sha256((content + NL).encode("utf-8")).hexdigest()
            if not os.path.exists(os.path.join(STAMP_DIR, digest_text)):
                ctx.found.files.append(path + "(同じコマンドの中で書き込む)")
                note_blocked(p, ctx)
        return
    for f in targets:
        try:
            with open(f, encoding="utf-8", errors="replace") as fh:
                text = fh.read()
        except OSError:
            continue
        scan_links(f, text, ctx)
        if has_japanese(text) and not is_stamped(f):
            ctx.found.files.append(f)
            note_blocked(f, ctx)


def heredoc_delim(text):
    """「<<」に続く区切りの語を返す。見つからなければ None。"""
    if "<<" not in text:
        return None
    s = text.split("<<", 1)[1]
    if s.startswith("<"):
        return None  # <<< はヒアストリングである
    s = s.lstrip("-").strip()
    if not s:
        return None
    if s[0] in "'" + '"':
        end = s.find(s[0], 1)
        return s[1:end] if end > 0 else None
    word = s.split()[0]
    for ch in ")\";|&":
        word = word.split(ch)[0]
    return word or None


def check_inline(label, value, ctx):
    """引数に直接書いた本文を調べる。"""
    scan_links(label, value, ctx)
    if has_japanese(value):
        ctx.found.inline.append(label)
        return
    if "$(" not in value and BACKTICK not in value:
        return
    if "'" + value.replace(" ; ", NL) + "'" in ctx.raw:
        return  # 単一引用符の中は置換されない。Markdown のコードの表記である
    inner = value.strip()
    if inner.startswith("$(cat <<"):
        body = ctx.heredoc(heredoc_delim(inner))
        if body is None:
            ctx.found.opaque.append(label + "(ヒアドキュメントを読めない)")
        elif scan_links(label, body, ctx) or has_japanese(body):
            ctx.found.inline.append(label)
        return
    if inner.startswith("$(") and inner.endswith(")"):
        words = inner[2:-1].split()
        if len(words) == 2 and words[0] == "cat":
            check_file(words[1], ctx)
            return
    ctx.found.opaque.append(label + "(コマンド置換)")


def check_stdin(label, seg, prev, ctx):
    """標準入力から渡す本文を調べる。seg は gh の区切り、prev は直前の区切りと語の組。"""
    for j, t in enumerate(seg):
        nxt = seg[j + 1] if j + 1 < len(seg) else ""
        if t == "<" and nxt:
            check_file(nxt, ctx)
            return
        if t == "<<<":
            check_inline(label, nxt, ctx)
            return
        if t in ("<<", "<<-") and nxt:
            body = ctx.heredoc(nxt)
            if body is None:
                ctx.found.opaque.append(label + "(ヒアドキュメントを読めない)")
            elif scan_links(label, body, ctx) or has_japanese(body):
                ctx.found.inline.append(label)
            return
    sep, pseg = prev
    if sep == "|" and pseg:
        if pseg[0] == "cat" and ("<<" in pseg or "<<-" in pseg):
            k = pseg.index("<<") if "<<" in pseg else pseg.index("<<-")
            body = ctx.heredoc(pseg[k + 1] if k + 1 < len(pseg) else "")
            if body is None:
                ctx.found.opaque.append(label + "(ヒアドキュメントを読めない)")
            elif scan_links(label, body, ctx) or has_japanese(body):
                ctx.found.inline.append(label)
            return
        if pseg[0] == "cat":
            paths = [a for a in pseg[1:] if a not in ("<", "--") and not a.startswith("-")]
            for p in paths:
                check_file(p, ctx)
            if not paths:
                ctx.found.opaque.append(label + "(標準入力の出どころを読めない)")
            return
        if pseg[0] in ("echo", "printf"):
            check_inline(label, " ".join(pseg[1:]), ctx)
            return
    ctx.found.opaque.append(label + "(標準入力の出どころを読めない)")


def option_values(args, names):
    """args から、names の選択肢の値を (選択肢, 値) の列で返す。-bVALUE の形も読む。"""
    out = []
    i = 0
    while i < len(args):
        a = args[i]
        name, value = a, None
        if a.startswith("--") and "=" in a:
            name, value = a.split("=", 1)
        elif not a.startswith("--") and len(a) > 2 and a[:2] in names:
            name, value = a[:2], a[2:]
        if name in names:
            if value is None:
                value = args[i + 1] if i + 1 < len(args) else ""
                i += 1
            out.append((name, value))
        i += 1
    return out


def inspect_gh(args, seg, prev, ctx):
    while args and (args[0] in GH_GLOBAL or args[0].startswith("--repo=")
                    or (args[0].startswith("-R") and len(args[0]) > 2)):
        args = args[2:] if args[0] in GH_GLOBAL else args[1:]
    if args and args[0] == "api":
        inspect_gh_api(args[1:], seg, prev, ctx)
        return
    if len(args) < 2 or (args[0], args[1]) not in GH_TARGETS:
        return
    inline_opts, file_opts = GH_TARGETS[(args[0], args[1])]
    rest = args[2:]
    for name, value in option_values(rest, inline_opts):
        check_inline(name, value, ctx)
    for name, value in option_values(rest, file_opts):
        if value in STDIN_PATHS:
            check_stdin(name + " -(標準入力)", seg, prev, ctx)
        else:
            check_file(value, ctx)


def inspect_gh_api(args, seg, prev, ctx):
    for name, value in option_values(args, {"--field", "--raw-field", "-f", "-F"}):
        if not value.startswith("body="):
            continue
        body = value[len("body="):]
        if body[1:] in STDIN_PATHS and body.startswith("@"):
            check_stdin(name + " body=@-(標準入力)", seg, prev, ctx)
        elif body.startswith("@"):
            check_file(body[1:], ctx)
        else:
            check_inline(name + " body=", body, ctx)
    for name, value in option_values(args, {"--input"}):
        if value in STDIN_PATHS:
            check_stdin(name + " -(標準入力)", seg, prev, ctx)
        else:
            check_file(value, ctx)


def positional(args):
    """選択肢とリダイレクト(演算子とその先のファイル)を除いた引数。"""
    out, skip = [], False
    for a in args:
        if skip:
            skip = False
            continue
        if a in WRITE_REDIRECTS or a in ("<", "<<", "<<-", "<<<", ">&", "<&"):
            skip = True
            continue
        if not a.startswith("-"):
            out.append(a)
    return out


def inspect_apply(args, ctx):
    if any(a in APPLY_READONLY for a in args):
        return
    for a in positional(args):  # 値を取る選択肢があっても manifest を見落とさないよう、すべての引数を調べる
        check_file(a, ctx)


def inspect_publish(args, ctx):
    for a in positional(args)[1:]:  # 1 つ目はプロジェクトの名前
        check_file(a, ctx)


def segments(tokens):
    """(直前の区切り, 語の列) の列を返す。"""
    seg, sep = [], None
    for t in tokens:
        if t in SEPARATORS:
            if seg:
                yield sep, seg
            seg, sep = [], t
        else:
            seg.append(t)
    if seg:
        yield sep, seg


def mentions_target(command):
    return any(k in command for k in ("gh ", "apply.sh", "publish-report"))


def split_heredocs(command):
    """ヒアドキュメントの中身の行を除き、区切りの語を一意の語に置き換える。
    中身の引用符や「#」が字句の解析を崩さないようにし、同じ区切りの語のヒアドキュメントが
    いくつあっても、それぞれの中身を引けるようにするためである。(置き換えた文字列, 一意の語 → 中身) を返す。"""
    lines = command.split(NL)
    out, bodies, i = [], {}, 0
    while i < len(lines):
        line = lines[i]
        delim = heredoc_delim(line)
        end = None
        if delim:
            for j in range(i + 1, len(lines)):
                if lines[j].strip() == delim:
                    end = j
                    break
        if end is None:  # 区切りの語の行がない。ヒアドキュメントではない(「a << b」の文字列など)
            out.append(line)
            i += 1
            continue
        uniq = "JAHEREDOC" + str(len(bodies)) + "X"
        head, tail = line.split("<<", 1)
        out.append(head + "<<" + tail.replace(delim, uniq, 1))
        bodies[uniq] = NL.join(lines[i + 1:end])
        out.append(lines[end].replace(delim, uniq, 1))
        i = end + 1
    return NL.join(out), bodies


def tokenize(text):
    # 行の継続をつなぎ、改行をコマンドの区切りとして扱う
    text = text.replace(BACKSLASH + NL, " ").replace(NL, " ; ")
    lex = shlex.shlex(text, posix=True, punctuation_chars=True)
    lex.whitespace_split = True
    lex.commenters = ""  # 「#」で後ろのコマンドを読み捨てない
    return list(lex)


def heredoc_in(seg, ctx):
    """区切りの中のヒアドキュメントの中身。なければ None。"""
    for k, t in enumerate(seg):
        if t in ("<<", "<<-") and k + 1 < len(seg):
            return ctx.heredoc(seg[k + 1])
    return None


def collect_written(segs, ctx):
    """同じコマンドの中でリダイレクトか tee で書き込まれるファイルと、読める限りの中身を集める。
    中身を読めるのは、cat のヒアドキュメントをリダイレクトか tee で書く形だけである。"""
    written, cwd, prev = {}, ctx.cwd, []
    for sep, seg in segs:
        if seg[0] == "cd" and len(seg) > 1:
            cwd = resolve(seg[1], cwd)
            prev = seg
            continue
        body = heredoc_in(seg, ctx) if seg[0] == "cat" else None
        for j, t in enumerate(seg):
            if t in WRITE_REDIRECTS and j + 1 < len(seg):
                written[resolve(seg[j + 1], cwd)] = body if t == ">" else None
        if seg[0] == "tee":
            src = heredoc_in(prev, ctx) if sep == "|" and prev and prev[0] == "cat" else None
            for a in positional(seg[1:]):
                written[resolve(a, cwd)] = src if "-a" not in seg else None
        prev = seg
    return written


def skip_leading(seg, ctx):
    """対象のコマンドの名前の位置を返す。bash -c の中身は、別のコマンドとして調べる。"""
    i = 0
    while i < len(seg) and (seg[i] in LEADING or ("=" in seg[i] and not seg[i].startswith("-"))):
        word = seg[i]
        i += 1
        while i < len(seg) and seg[i].startswith("-"):  # 前置きの語の選択肢を読み飛ばす
            opt = seg[i]
            i += 1
            if word in SHELLS and not opt.startswith("--") and "c" in opt and i < len(seg):
                ctx.found.merge(inspect(seg[i], ctx.cwd, ctx.stamped))
                return len(seg)
        if word == "timeout" and i < len(seg):
            i += 1  # 時間の引数
    return i


def inspect(command, cwd, stamped=None):
    if not mentions_target(command):
        return Found()
    ctx = Ctx(command, cwd, stamped)
    text, ctx.heredocs = split_heredocs(command)
    try:
        tokens = tokenize(text)
    except ValueError:
        if has_japanese(command):
            ctx.found.opaque.append("コマンドを解析できない(引用符の対応など)")
        return ctx.found
    segs = list(segments(tokens))
    ctx.written = collect_written(segs, ctx)
    prev = (None, [])
    for sep, seg in segs:
        if seg[0] == "cd" and len(seg) > 1:
            ctx.cwd = resolve(seg[1], ctx.cwd)
            prev = (sep, seg)
            continue
        i = skip_leading(seg, ctx)
        if i < len(seg):
            name = os.path.basename(seg[i])
            args = seg[i + 1:]
            if name == "gh":
                inspect_gh(args, seg, (sep, prev[1]), ctx)
            elif name == "apply.sh":
                inspect_apply(args, ctx)
            elif name == "publish-report":
                inspect_publish(args, ctx)
            else:
                note_stamp(seg[i:], ctx)
        prev = (sep, seg)
    return ctx.found


def link_message(found):
    lines = ["本文の URL が、GitHub で後ろの文字までリンクになるため、このコマンドを止めた"
             "(~/.claude/hooks/ja-review-gate.py)。"
             "GitHub は文中の URL を空白までリンクにする。「#16(URL)を」と書くと、「)を」から先もリンクになる。"]
    lines += ["- " + u for u in found.links]
    lines += ["番号と URL は [#16](URL) の形の Markdown のリンクにする。直したら、ja-review の記録をやり直す。"]
    return NL.join(lines)


def message(found):
    if not (found.files or found.inline or found.opaque):
        return link_message(found)
    lines = []
    if found.stamp_pending:
        lines += ["同じコマンドの中に記録(stamp)があることが、止めた原因である。"
                  "フックはコマンドを実行する前に全体を検査するため、この記録はまだ行われていない。"
                  "ja-review の指摘を反映した本文なら、記録までを別のコマンドで先に実行し、そのあとで投稿する。"
                  "コマンドの全体を止めたため、同じコマンドに書いたほかの操作も実行されていない。"]
        if len(found.files + found.inline + found.opaque + found.links) > found.stamp_pending:
            lines += ["次の一覧には、ほかの原因で止めた本文もある。"]
        lines += [""]
    lines += ["ja-review を通していない日本語の本文があるため、このコマンドを止めた"
             "(~/.claude/hooks/ja-review-gate.py、tapoh22334/dotfiles#158)。"]
    lines += ["- 記録のない本文ファイル: " + f for f in found.files]
    lines += ["- コマンドに直接書いた日本語の本文: " + o for o in found.inline]
    lines += ["- 中身を調べられない本文: " + o for o in found.opaque]
    lines += [
        "次の順に進める。",
        "1. 本文をファイルに書く。コマンドに直接書いた本文は ~/tmp/ja-review/<日付>-<slug>/text.md などに移し、"
        "--body-file(gh api では -F body=@<ファイル>)で渡す。ファイルに書く操作は、投稿するコマンドとは別に実行する。",
        "2. ja-review スキルで本文をレビューし、指摘を反映する。",
        "3. " + SELF + " stamp <ファイル> で記録する。記録は、投稿とは別のコマンドで先に実行する。"
        "記録が終わってから、投稿するコマンドを再実行する。",
        "記録は本文の sha256 で照合する。記録のあとで本文を変えたら、2 と 3 をやり直す。",
    ]
    if found.links:
        lines += ["", link_message(found)]
    return NL.join(lines)


def cmd_stamp(paths):
    os.makedirs(STAMP_DIR, exist_ok=True)
    code = 0
    for p in paths:
        fs = files_in(os.path.abspath(p))
        if not fs:
            print("見つからない: " + p, file=sys.stderr)
            code = 2
        for f in fs:
            open(os.path.join(STAMP_DIR, digest(f)), "w").close()
            print("記録した: " + f)
    return code


def cmd_check(paths):
    code = 0
    for p in paths:
        for f in files_in(os.path.abspath(p)):
            if is_stamped(f):
                print("記録あり: " + f)
            else:
                print("記録なし: " + f)
                code = 1
    return code


def hook():
    try:
        data = json.load(sys.stdin)
    except ValueError:
        return 0
    if not isinstance(data, dict) or data.get("tool_name") != "Bash":
        return 0
    command = (data.get("tool_input") or {}).get("command") or ""
    cwd = data.get("cwd") or os.getcwd()
    found = inspect(command, cwd)
    if found:
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": message(found),
        }}, ensure_ascii=False))
    return 0


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "stamp":
        return cmd_stamp(sys.argv[2:])
    if len(sys.argv) > 1 and sys.argv[1] == "check":
        return cmd_check(sys.argv[2:])
    try:
        return hook()
    except Exception as e:  # フックの不具合で作業を止めない
        print("ja-review-gate: " + repr(e), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
