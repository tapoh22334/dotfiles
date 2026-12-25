#!/usr/bin/env python3
"""スキルが決まりに沿っているかを、機械で判定できる範囲で調べる。

  check_skills.py --repo <作業ツリー> --base <枝かコミット> [--head <枝かコミット>] [--skill <名前> … | --changed] [--json]
      コミットした内容を基点と比べ、新しい違反と既知の違反に分けて出力する。
      --changed を付けると、基点と変更後の間で、中のファイルが変わったスキルだけを調べる。
  check_skills.py --installed [--json]
      ~/.claude/skills の全部を調べる。基点とは比べない。
  check_skills.py --table <表のファイル>
      正本の表の書式だけを確かめ、行の数を出力する。

調べるのは、正本の文の写し・実在しない参照先・避ける表現・git の外にあるスキルの 4 種類である。
終了コードは、新しい違反がなければ 0、あれば 1、検査を終えられなければ 2 である。
作業ツリー・索引・枝は変えず、通信もしない。Python の標準ライブラリと git だけで動く。
"""
import argparse
import bisect
import collections
import json
import os
import re
import signal
import subprocess
import sys
import tempfile
import urllib.parse
from pathlib import Path, PurePosixPath

ROOT = "config/claude/.claude"  # リポジトリの中で、~/.claude の実体を置く場所
GLOSSARY = "guides/glossary.md"
TABLE = "skills/skill-rules/references/copies.tsv"
EXTERNAL = "skills/skill-rules/references/external-skills.tsv"
PRIVATE_TABLE = ".config/skill-rules/copies-private.tsv"
SCRIPT = Path(__file__).resolve()

RULES = {"写し": "SR-03", "参照先": "SR-04", "避ける表現": "SR-14", "git の外": "SR-01", "正本にない行": "SR-03"}
RECORDS = {"evals", "tests", "experiments", "trials", "fixtures"}
NOT_SKILLS = RECORDS | {"vendor"}
TOOL_DIRS = {".git", "node_modules", ".venv", "venv", "__pycache__"}

# 参照先を確かめた結果。OK と MISSING のほかは、確かめられない理由である
OK = "ok"
MISSING = "missing"
NO_SKILL = "リポジトリにも配置先にもないスキル"
NO_PLACE_SKILL = "配置先のない環境での、ほかのリポジトリのスキル"
NO_PLACE_HOME = "配置先のない環境での ~/CLAUDE.md"
NO_OWNER = "どのリポジトリも実体を持たないファイル"
NO_OWN_DIR = "自分のスキルに同じ名前のディレクトリがない"

FENCE = re.compile(r"\s*(?:>\s*)*(`{3,}|~{3,})(.*)")
CODE = re.compile(r"(?<!`)(`+)(?!`)(.+?)(?<!`)\1(?!`)")
LINK = re.compile(r"\]\(([^()\s]+(?:\([^()\s]*\)[^()\s]*)?)(?:\s+[\"'][^\"'\n]*[\"'])?\)")
HEADING = re.compile(r" {0,3}(#{1,6})\s+(.*)")
BOLD = re.compile(r"\*\*(.+?)\*\*")
NAME = r"[a-z0-9][a-z0-9_-]*(?::[a-z0-9_-]+)?"
WHOLE_NAME = re.compile(NAME + r"|~/CLAUDE\.md")
MENTION = re.compile(r"(?<![A-Za-z0-9_/.:~`-])(`?)(~/CLAUDE\.md|" + NAME + r")\1(?![A-Za-z0-9_/.:`-])")
OWNER = re.compile(r"(?<![A-Za-z0-9_/.:~`-])(`?)(" + NAME + r")\1[ \t]*の[ \t]*\Z")  # パスの直前の「<名前> の」
SKILL_WORD = re.compile(r"[ \t]*\n?[ \t]*スキル")
TITLE_OPEN = re.compile(r"[ \t]*\n?[ \t]*の[ \t]*\n?[ \t]*「")
PLACEHOLDER = re.compile(r"[<>{}*$…]|NNN|YYYY")
OWN_PATH = re.compile(r"(?:references|scripts|templates|assets)/")
TERM_LINE = re.compile(r".*[/\\](\w+)\.md:(\d+) 「(.+)」→「(.+)」")

Row = collections.namedtuple("Row", "id text source excluded line private")


class CheckError(Exception):
    """検査を終えられない理由。"""


def squeeze(text):
    return re.sub(r"\s", "", text)


def normalize(title):
    return re.sub(r"[\s`*]", "", title)


def git(where, *args, data=None):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_") or k.startswith("GIT_CONFIG")}
    env.update(LC_ALL="C", GIT_OPTIONAL_LOCKS="0", GIT_NO_LAZY_FETCH="1")
    given = {"input": data} if data is not None else {"stdin": subprocess.DEVNULL}
    return subprocess.run(["git", "-C", str(where)] + list(args), env=env,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, **given)


def git_output(where, *args, data=None):
    done = git(where, *args, data=data)
    if done.returncode:
        raise CheckError("git %s が失敗した: %s" % (args[0], done.stderr.decode("utf-8", "replace").strip()))
    return done.stdout


class Document:
    """Markdown の文書。コードブロックの中を、行の数を変えずに空にした文も持つ。"""

    def __init__(self, text):
        self.text = text
        self.lines = text.split("\n")
        prose, fence = [], None
        for line in self.lines:
            mark = FENCE.match(line)
            if fence is None and mark and not (mark.group(1)[0] == "`" and "`" in mark.group(2)):
                fence = mark.group(1)
                line = ""
            elif fence is not None:
                if mark and mark.group(1).startswith(fence) and not mark.group(2).strip():
                    fence = None
                line = ""
            prose.append(line)
        self.prose_lines = prose
        self.prose = "\n".join(prose)
        self.starts = [0]
        for line in prose:
            self.starts.append(self.starts[-1] + len(line) + 1)
        self._titles = None

    def line_at(self, position):
        return bisect.bisect_right(self.starts, position)

    def headings(self):
        for number, line in enumerate(self.prose_lines, 1):
            match = HEADING.match(line)
            if match:
                yield number, len(match.group(1)), match.group(2)

    def has_title(self, title):
        """見出し・太字の語・表の 1 列目のどれかが、題を含むか。"""
        if self._titles is None:
            found = [text for _, _, text in self.headings()] + BOLD.findall(self.prose)
            found += [line.strip().strip("|").split("|")[0] for line in self.prose_lines
                      if line.lstrip().startswith("|")]
            self._titles = [normalize(text) for text in found]
        return any(normalize(title) in text for text in self._titles)

    def has_anchor(self, anchor):
        def slug(text):
            return re.sub(r"\s", "-", re.sub(r"[^\w\s-]", "", text.strip().lower()))
        if re.search(r"<a\s+(?:id|name)=[\"']%s[\"']" % re.escape(anchor), self.prose):
            return True
        plain = re.sub(r"-\d+$", "", anchor)  # 同じ見出しの 2 つ目からは、末尾に番号が付く
        return any(slug(text) in (slug(anchor), slug(plain)) or normalize(anchor) in normalize(text)
                   for _, _, text in self.headings())

    def sections(self, number):
        """行を含む節の題を、上の階層のものまで返す。"""
        stack = []
        for line, level, text in self.headings():
            if line > number:
                break
            stack = [s for s in stack if s[0] < level] + [(level, text)]
        return [normalize(text) for _, text in stack]

    def without_description(self):
        """frontmatter の description を、行の数を変えずに空にした文。"""
        lines = list(self.lines)
        if lines[0].strip() != "---":
            return self.text
        inside = False
        for i, line in enumerate(lines[1:], 1):
            if line.strip() == "---":
                break
            if line[:1].strip():
                inside = line.startswith("description:")
            if inside:
                lines[i] = ""
        return "\n".join(lines)


class Side:
    """検査するリポジトリの 1 つのコミットの内容。一時のディレクトリに取り出す。

    中身を書くのは、読む種類のファイルだけである。ほかは、実在を確かめるための空のファイルにする。
    """

    def __init__(self, repo, commit, root):
        self.root = Path(root)
        self.root.mkdir()
        self.skills = []  # (名前, ディレクトリ)
        wanted, made = [], set()
        for entry in git_output(repo, "ls-tree", "-r", "-z", commit).split(b"\0"):
            if not entry:
                continue
            meta, name = entry.split(b"\t", 1)
            mode, kind, sha = meta.split()
            path = self.root / os.fsdecode(name)
            if path.parent not in made:
                path.parent.mkdir(parents=True, exist_ok=True)
                made.add(path.parent)
            if kind == b"commit":
                path.mkdir()
                continue
            path.touch()
            if mode == b"120000" or path.suffix in (".md", ".tsv"):
                wanted.append((sha, mode == b"120000", path))
            folders = path.relative_to(self.root).parts[:-1]
            if path.name == "SKILL.md" and not NOT_SKILLS & set(folders):
                self.skills.append((folders[-1] if folders else Path(repo).name, path.parent))
        content = git_output(repo, "cat-file", "--batch", data=b"".join(sha + b"\n" for sha, _, _ in wanted))
        at = 0
        for sha, is_link, path in wanted:
            end = content.index(b"\n", at)
            header = content[at:end].split()
            if len(header) != 3:
                raise CheckError("git のオブジェクトを読めない: " + self.show(path))
            body = content[end + 1:end + 1 + int(header[2])]
            at = end + 2 + int(header[2])
            if not is_link:
                path.write_bytes(body)
                continue
            target = os.fsdecode(body)
            inside = os.path.normpath(str(path.parent / target))
            if not os.path.isabs(target) and inside.startswith(str(self.root) + os.sep):
                path.unlink()
                path.symlink_to(target)

    def show(self, path):
        return path.relative_to(self.root).as_posix()


class World:
    """参照先を探す場所。side は調べる側、other は基点と変更後のもう一方の側である。"""

    def __init__(self, home, side=None, other=None):
        self.home = Path(home)
        self.claude_dir = self.home / ".claude"
        self.side = side
        self.sides = [s for s in (side, other) if s]
        self.placed = {}
        if (self.claude_dir / "skills").is_dir():
            self.placed = {d.name: d for d in sorted((self.claude_dir / "skills").iterdir())
                           if (d / "SKILL.md").is_file() and d.name not in NOT_SKILLS}
        self.own = {name: path for name, path in reversed(side.skills)} if side else {}
        self.names = set(self.placed).union(*[{n for n, _ in s.skills} for s in self.sides])
        self._documents = {}
        self._in_git = {}

    def read(self, path):
        """(文書, UTF-8 として読めたか)。読めないファイルは OSError になる。"""
        if path not in self._documents:
            data = path.read_bytes()
            try:
                text, good = data.decode("utf-8-sig"), True
            except UnicodeDecodeError:
                text, good = data.decode("utf-8", "replace"), False
            self._documents[path] = Document(re.sub(r"\r\n?", "\n", text)), good
        return self._documents[path]

    def skill(self, name):
        """スキルの (結果, ディレクトリ)。リポジトリが持つ、または持っていた名前は、配置先では探さない。"""
        if name in self.own:
            return OK, self.own[name]
        if any(name == n for s in self.sides for n, _ in s.skills):
            return MISSING, None
        if name in self.placed:
            return OK, self.placed[name]
        return (NO_SKILL if (self.claude_dir / "skills").is_dir() else NO_PLACE_SKILL), None

    def in_git(self, path):
        if path not in self._in_git:
            real = os.path.realpath(path)
            done = git(real if os.path.isdir(real) else os.path.dirname(real), "rev-parse", "--is-inside-work-tree")
            self._in_git[path] = done.stdout.strip() == b"true"
        return self._in_git[path]

    def claude(self, written):
        """~/.claude/ で始まるパスの (結果, 実体のパス)。"""
        rel = os.path.normpath(written[len("~/.claude/"):])
        parts = rel.split(os.sep)
        of_skill = parts[0] == "skills" and len(parts) > 1
        owner = os.path.join(*parts[:2 if of_skill else 1])
        if any((s.root / ROOT / owner).exists() for s in self.sides):
            path = self.side.root / ROOT / rel
            return (OK, path) if path.exists() else (MISSING, None)
        if of_skill:
            status, found = self.skill(parts[1])
            if status in (OK, MISSING):
                path = found.joinpath(*parts[2:]) if found else None
                return (OK, path) if path and path.exists() else (MISSING, None)
        path = self.claude_dir / rel
        if path.exists():
            return OK, path
        if of_skill:
            return status, None
        owner = self.claude_dir / owner
        return (MISSING if owner.exists() and self.in_git(owner) else NO_OWNER), None

    def home_document(self):
        path = self.home / "CLAUDE.md"
        return (OK, path) if path.is_file() else (NO_PLACE_HOME, None)

    def source(self, written):
        """正本の (結果, 空白を除いた文)。"""
        if written.startswith("~/.claude/"):
            status, path = self.claude(written)
        else:
            path = self.home / written[2:] if written.startswith("~/") else Path(written)
            status = OK if path.is_file() else NO_OWNER
        return status, squeeze(self.read(path)[0].text) if status == OK else ""


def documents(directory, skill_dirs):
    """スキルの .md を返す。過去の記録と、別のスキルか外から持ち込まれたスキルのディレクトリを除く。"""
    for top, folders, names in os.walk(str(directory)):
        def wanted(name):
            path = Path(top, name)
            nested = (path / "SKILL.md").is_file() and (
                path in skill_dirs or "vendor" in path.relative_to(directory).parts)
            return name not in RECORDS | TOOL_DIRS and not nested
        folders[:] = sorted(filter(wanted, folders))
        for name in sorted(names):
            if name.endswith(".md") and not name.endswith("-log.md"):
                yield Path(top, name)


class Inspection:
    """1 つの側のスキルを調べた結果。"""

    def __init__(self, world, skills, rows, show):
        self.world = world
        self.show = show
        self.violations = []
        self.unknown = []  # (理由, パス, 行, 文字列, スキルの名前)
        self.unreadable = []
        self.files = []  # (スキルの名前, スキルのディレクトリ, パス, 文書)
        self.unverified = 0
        self.stale = []
        skill_dirs = {path for _, path in world.side.skills} if world.side else set()
        for name, directory in skills:
            for path in documents(directory, skill_dirs):
                try:
                    document, good = world.read(path)
                except OSError:
                    good = False
                if good:
                    self.files.append((name, directory, path, document))
                else:
                    self.unreadable.append(show(path))
        rows = self.current_rows(rows)
        for name, directory, path, document in self.files:
            self.copies(name, path, document, rows)
            self.references(name, directory, path, document)

    def add(self, kind, skill, path, line, text, source, fix, key=None, private=False):
        self.violations.append({
            "kind": kind, "rule": RULES[kind], "skill": skill, "path": path, "line": line, "text": text,
            "source": source, "fix": fix, "status": "known", "group_added": 0, "private": private,
            "key": key or text})

    # 正本の文の写し

    def current_rows(self, rows):
        """正本に文字列がある行と、正本を確かめられない行を返す。正本にない行は照合に使わない。"""
        current = []
        for row in rows:
            status, text = self.world.source(row.source)
            if status not in (OK, MISSING):
                self.unverified += 1
            elif squeeze(row.text) not in text:
                self.stale.append(row)
                continue
            current.append(row)
        return current

    def copies(self, skill, path, document, rows):
        flat = squeeze(document.text)
        ends = None
        for row in rows:
            needle = squeeze(row.text)
            at = flat.find(needle)
            while at >= 0:
                if ends is None:
                    ends, total = [], 0
                    for line in document.lines:
                        total += len(squeeze(line))
                        ends.append(total)
                number = bisect.bisect_right(ends, at) + 1
                near = "\n".join(document.lines[max(0, number - 2):number])
                sections = document.sections(number)
                excluded = any(name == skill and any(normalize(title) in s for s in sections)
                               for name, title in row.excluded)
                if os.path.basename(row.source) not in near and not excluded:
                    note = "非公開の文書の文である。公開の場所に写さない。" if row.private else ""
                    self.add("写し", skill, self.show(path), number, row.text, row.source,
                             note + "写しを消し、1 行の要約と正本の名前にする。", (row.private, row.id), row.private)
                at = flat.find(needle, at + 1)

    # 参照先

    def references(self, skill, directory, path, document):
        prose = document.prose
        # バッククォートの中は、スキルの名前だけのものを残して潰す。書き方の例を参照と数えないためである
        plain = CODE.sub(lambda m: m.group() if WHOLE_NAME.fullmatch(m.group(2)) else "\0" * len(m.group()), prose)

        def title_after(position):
            opened = TITLE_OPEN.match(prose, position)
            if not opened:
                return None
            depth = 1
            for i in range(opened.end(), min(len(prose), opened.end() + 200)):
                depth += {"「": 1, "」": -1}.get(prose[i], 0)
                if not depth:
                    title = prose[opened.end():i]
                    return title if normalize(title) and not PLACEHOLDER.search(title) else None
            return None

        def judge(position, text, status, paths, title):
            number = document.line_at(position)
            if status not in (OK, MISSING):
                self.unknown.append((status, self.show(path), number, text, skill))
                return
            if status == OK:
                targets = [p / "SKILL.md" if p.is_dir() else p for p in paths]
                targets = [p for p in targets if p.suffix == ".md" and p.is_file()]
                if not title or not targets or any(self.world.read(p)[0].has_title(title) for p in targets):
                    return
                text = "%s の「%s」" % (text, title)
            self.add("参照先", skill, self.show(path), number, text, text,
                     "実在するファイル・節・スキルを指すように直す。置き換えて使う部分は <名前> と書く。")

        for match in LINK.finditer(plain):
            target = match.group(1)
            if PLACEHOLDER.search(target) or re.match(r"[A-Za-z][A-Za-z0-9+.-]*:|[#/]", target):
                continue
            name, _, anchor = urllib.parse.unquote(target).partition("#")
            status, paths = self.find_link(path, name)
            if status == OK and anchor and paths[0].suffix == ".md":
                if not any(self.world.read(p)[0].has_anchor(anchor) for p in paths):
                    status = MISSING
            judge(match.start(), target, status, paths, title_after(match.end()))

        for match in CODE.finditer(prose):
            written = match.group(2).split()[0] if match.group(2).strip() else ""
            if PLACEHOLDER.search(written):
                continue
            if written.startswith("~/.claude/"):
                status, found = self.world.claude(written.partition("#")[0])
                judge(match.start(), written, status, [found], title_after(match.end()))
            elif OWN_PATH.match(written):
                number = document.line_at(match.start())
                near = "\n".join(document.lines[max(0, number - 2):number])
                status, paths = self.find_own(directory, path, written.partition("#")[0], near)
                owner = OWNER.search(prose, document.starts[number - 1], match.start())
                if status == MISSING and owner and owner.group(2) not in self.world.names:
                    status = self.world.skill(owner.group(2))[0]  # 見えないスキルか、ほかの道具のパスである
                judge(match.start(), written, status, paths, title_after(match.end()))

        for match in MENTION.finditer(plain):
            name = match.group(2)
            word = SKILL_WORD.match(plain, match.end())
            title = title_after(word.end() if word else match.end())
            if name == "~/CLAUDE.md":
                if title:
                    status, found = self.world.home_document()
                    judge(match.start(), name, status, [found], title)
            elif (word or title) and (name in self.world.names or (word and match.group(1))):
                status, found = self.world.skill(name)
                judge(match.start(), name, status, [found], title)

    def find_link(self, path, name):
        if name.startswith("~/.claude/"):
            status, found = self.world.claude(name)
            return status, [found]
        places = [path.parent]
        if not self.world.side:
            places.append(Path(os.path.realpath(str(path))).parent)
        paths = [Path(os.path.normpath(str(place / name))) for place in places]
        if self.world.side:  # リポジトリの外は、このマシンにあっても、リポジトリを読む人には開けない
            root = self.world.side.root
            paths = [p for p in paths if p == root or root in p.parents]
        paths = [p for p in paths if p.exists()]
        return (OK, paths) if paths else (MISSING, [])

    def find_own(self, directory, path, written, near):
        places = [path.parent, directory]
        for name in sorted(set(re.findall(NAME, near)) & self.world.names):
            status, found = self.world.skill(name)
            if status == OK:
                places.append(found)
        paths = [place / written for place in places if (place / written).exists()]
        if paths:
            return OK, paths
        top = written.split("/")[0]
        own = [directory]
        if self.world.side:
            relative = directory.relative_to(self.world.side.root)
            own += [s.root / relative for s in self.world.sides]
        return (MISSING if any((d / top).is_dir() for d in own) else NO_OWN_DIR), []

    # 避ける表現

    def terms(self, glossaries, tmp):
        """check_terms.py を別のプロセスで呼ぶ。glossaries は、前から順に、用語を読めたものを使う。

        用語集そのものの写しも一緒に調べる。用語を読めていれば「避ける表現」の欄の語が必ず見つかるため、
        用語が 0 件のまま「避ける表現なし」になる場合を区別できる。
        """
        script = SCRIPT.parents[2] / "glossary/scripts/check_terms.py"
        if not script.is_file():
            script = self.world.claude_dir / "skills/glossary/scripts/check_terms.py"
        if not script.is_file():
            raise CheckError("避ける表現の検査が終わらない: check_terms.py がない")
        for glossary in glossaries:
            with tempfile.TemporaryDirectory(dir=tmp) as work:
                Path(work, "probe.md").write_bytes(glossary.read_bytes())
                for i, (_, _, _, document) in enumerate(self.files):
                    Path(work, "%d.md" % i).write_text(document.without_description(), encoding="utf-8")
                done = subprocess.run([sys.executable, str(script), "--glossary", str(glossary), work],
                                      env=dict(os.environ, PYTHONUTF8="1", PYTHONIOENCODING="utf-8"),
                                      stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            lines = done.stdout.decode("utf-8", "replace").splitlines()
            hits = [TERM_LINE.fullmatch(line) for line in lines]
            if done.returncode == 0 and lines == ["避ける表現なし"]:
                continue
            if done.returncode != 1 or not hits or not all(hits):
                raise CheckError("避ける表現の検査が終わらない(check_terms.py の終了コード %d)" % done.returncode)
            if not any(hit.group(1) == "probe" for hit in hits):
                continue
            for hit in hits:
                if hit.group(1) != "probe":
                    skill, _, path, _ = self.files[int(hit.group(1))]
                    self.add("避ける表現", skill, self.show(path), int(hit.group(2)), hit.group(3),
                             "用語集の「%s」" % hit.group(4),
                             "「%s」と書く。用語集の語と別の対象を指すなら、別の語にする。"
                             "語そのものを引用するときは、バッククォートで囲む。" % hit.group(4))
            return
        raise CheckError("用語集から用語を 1 件も読めない")


def table_rows(path, private=False):
    """正本の表を読む。書式が誤っていれば ValueError になる。"""
    rows, seen = [], set()
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip() or line.startswith("#"):
            continue
        cells = [cell.strip() for cell in line.split("\t")]
        if len(cells) != 4 or not all(cells):
            raise ValueError("%d 行目が、空でない 4 つの列でない" % number)
        if cells[0] in seen:
            raise ValueError("%d 行目の ID が重複している" % number)
        seen.add(cells[0])
        excluded = [] if cells[3] == "-" else [e.strip().partition(":") for e in cells[3].split(";")]
        if not all(name and title for name, _, title in excluded):
            raise ValueError("%d 行目の除く箇所が「スキルの名前:節の題」でない" % number)
        rows.append(Row(cells[0], cells[1], cells[2], [(n, t) for n, _, t in excluded], number, private))
    return rows


def external_names(path):
    lines = path.read_text(encoding="utf-8").splitlines()
    return {line.split("\t")[0].strip() for line in lines if line.strip() and not line.startswith("#")}


class Inputs:
    """用語集・正本の表・外部のスキルの一覧。

    検査するリポジトリの内容を使い、なければ配置先かスクリプトの隣のものを使う。
    基点の側(sides が 2 つ)では、基点のものがないか壊れていれば、変更後のものを使う。
    変更後のものが壊れているときは、ほかのもので代えずに、検査を止める。
    """

    def __init__(self, sides, home):
        self.limit = None if len(sides) > 1 else 1
        near = SCRIPT.parent.parent / "references"
        roots = [s.root / ROOT for s in sides]
        self.glossaries = self.existing([r / GLOSSARY for r in roots] + [home / ".claude" / GLOSSARY], "用語集を読めない")
        self.table, self.public = self.load(
            self.existing([r / TABLE for r in roots] + [near / "copies.tsv"], "公開の表を読めない"),
            table_rows, "公開の表を読めない")
        _, self.external = self.load(
            self.existing([r / EXTERNAL for r in roots] + [near / "external-skills.tsv"], "外部のスキルの一覧を読めない"),
            external_names, "外部のスキルの一覧を読めない")

    def existing(self, paths, message):
        found = [p for p in paths if p.is_file()]
        if not found:
            raise CheckError(message + ": ファイルがない")
        return found[:self.limit]

    @staticmethod
    def load(paths, read, message):
        """前から順に、最初に読めたものを使う。"""
        for path in paths:
            try:
                content = read(path)
                if content:
                    return path, content
                reason = "1 行もない"
            except (OSError, ValueError) as error:
                reason = str(error)
        raise CheckError("%s: %s" % (message, reason))


def private_rows(home, out):
    path = home / PRIVATE_TABLE
    try:
        rows = table_rows(path, private=True)
    except OSError:
        reason = "リンクが切れている" if path.is_symlink() else "ファイルがないか、読めない"
    except ValueError as error:
        reason = "書式が誤っている: %s" % error
    else:
        out["tables"].append("private")
        return rows
    out["skipped"].append({"check": "写し(非公開の表)", "reason": reason})
    return []


def stale_rows(inspection, inputs, shown, private):
    """正本にない行を違反にする。private は、非公開の表の行も違反に数えるかである。"""
    for row in inspection.stale:
        if row.private and not private:
            continue
        place = str(inspection.world.home / PRIVATE_TABLE) if row.private else shown(inputs.table)
        inspection.add("正本にない行", "skill-rules", place, row.line, row.text, row.source,
                       "正本の文に合わせて表の文字列を直すか、行を消す。", (row.private, row.id), row.private)


def not_counted(out, count):
    out["stale_rows"] = count
    if count:
        out["skipped"].append({"check": "正本にない行",
                               "reason": "この実行では違反に数えず、件数だけを出力する(%d 件)" % count})


def report(out, inspection, checked, excluded):
    out.update(skills=len(checked), files=len(inspection.files), excluded_external=excluded,
               unreadable=inspection.unreadable, source_unverified_rows=inspection.unverified,
               unknown=dict(sorted(collections.Counter(u[0] for u in inspection.unknown).items())),
               unknown_items=[{"skill": skill, "path": path, "line": line, "text": text, "reason": reason}
                              for reason, path, line, text, skill in inspection.unknown])
    order = sorted(inspection.violations, key=lambda v: (v["status"] != "new", v["path"], v["line"], v["kind"], v["text"]))
    out["violations"] = [{k: v for k, v in violation.items() if k != "key"} for violation in order]


def split_external(skills, external):
    checked = [(name, path) for name, path in skills if name not in external]
    return checked, len(skills) - len(checked)


def check_installed(home, out):
    world = World(home)
    inputs = Inputs([], home)
    checked, excluded = split_external(list(world.placed.items()), inputs.external)
    inspection = Inspection(world, checked, inputs.public + private_rows(home, out), str)
    inspection.terms(inputs.glossaries, None)
    for name, path in checked:
        real = os.path.realpath(str(path / "SKILL.md"))
        if git(os.path.dirname(real), "ls-files", "--error-unmatch", "--", os.path.basename(real)).returncode:
            inspection.add("git の外", name, str(path / "SKILL.md"), 1, name, real,
                           "git のリポジトリで管理し、~/.claude/skills にはリンクで置く。")
    stale_rows(inspection, inputs, str, True)
    for violation in inspection.violations:
        out["counts"][violation["kind"]]["known"] += 1
    report(out, inspection, checked, excluded)
    return inspection, 0


def commit_of(repo, name, message):
    done = git(repo, "rev-parse", "--verify", "--quiet", "--end-of-options", name + "^{commit}")
    if done.returncode:
        raise CheckError("%s: %s" % (message, name))
    return done.stdout.decode().strip()


def changed_skills(repo, base, head):
    """基点と変更後の間で、ディレクトリの中のファイルが変わったスキルの名前。削除したスキルも含む。"""
    def paths(*args):
        return [PurePosixPath(os.fsdecode(p)) for p in git_output(repo, *args).split(b"\0") if p]
    touched = {folder for path in paths("diff-tree", "-r", "-z", "--name-only", "--no-renames", base, head)
               for folder in path.parents}
    return sorted({path.parent.name or repo.name for commit in (base, head)
                   for path in paths("ls-tree", "-r", "-z", "--name-only", commit)
                   if path.name == "SKILL.md" and path.parent in touched and not NOT_SKILLS & set(path.parts)})


def renamed_skills(repo, base, head, base_side, head_side):
    """改名か移動をしたスキルの、基点のディレクトリから変更後の名前への対応。"""
    fields = git_output(repo, "diff", "--name-status", "-M", "-z", "--diff-filter=R", base, head,
                        "--", "*SKILL.md").split(b"\0")
    after = {path: name for name, path in head_side.skills}
    renamed = {}
    for old, new in zip(fields[1::3], fields[2::3]):
        name = after.get((head_side.root / os.fsdecode(new)).parent)
        if name:
            renamed[(base_side.root / os.fsdecode(old)).parent] = name
    return renamed


def check_against_base(args, home, out, tmp):
    top = git(args.repo, "rev-parse", "--show-toplevel")
    if top.returncode:
        raise CheckError("git のリポジトリでない: %s" % args.repo)
    repo = Path(os.fsdecode(top.stdout.rstrip(b"\n")))
    head = commit_of(repo, args.head, "変更後のコミットがない")
    wanted = commit_of(repo, args.base, "基点のコミットがない")
    merge = git(repo, "merge-base", wanted, head)
    if merge.returncode:
        raise CheckError("merge-base を求められない: %s と %s の履歴がつながらない" % (args.base, args.head))
    base = merge.stdout.decode().strip()
    out.update(base=base, head=head)
    out["skipped"].append({"check": "git の外", "reason": "基点と比べる実行では調べない"})
    selected = args.skill
    if args.changed:
        selected = out["changed"] = changed_skills(repo, base, head)
        if not selected:
            out["skipped"].append({"check": "すべての検査", "reason": "変えたスキルがない"})
            return None, 0

    head_side = Side(repo, head, os.path.join(tmp, "head"))
    base_side = Side(repo, base, os.path.join(tmp, "base"))
    renamed = renamed_skills(repo, base, head, base_side, head_side)
    absent = set(selected) - {name for side in (head_side, base_side) for name, _ in side.skills}
    if absent:
        raise CheckError("リポジトリにないスキルが指定された: " + "、".join(sorted(absent)))

    private = private_rows(home, out)
    results = []
    for side, other in ((head_side, base_side), (base_side, head_side)):
        inputs = Inputs([side] if side is head_side else [side, other], home)
        names = {} if side is head_side else renamed
        skills = [(n, p) for n, p in side.skills if not selected or names.get(p, n) in selected]
        checked, excluded = split_external(skills, inputs.external)
        inspection = Inspection(World(home, side, other), checked, inputs.public + private, side.show)
        inspection.terms(inputs.glossaries, tmp)
        in_repo = (head_side.root / ROOT / TABLE).is_file()
        counted = in_repo and not selected
        if counted:
            stale_rows(inspection, inputs, lambda p: p.relative_to(tmp).as_posix().split("/", 1)[-1], False)
        after = {n: names[p] for n, p in side.skills if p in names}
        for violation in inspection.violations:
            violation["group"] = (after.get(violation["skill"], violation["skill"]), violation["kind"], violation["key"])
        results.append((inspection, checked, excluded, counted))

    (inspection, checked, excluded, counted), (before, _, _, _) = results
    not_counted(out, len([r for r in inspection.stale if r.private or not counted]))
    known = collections.Counter(v["group"] for v in before.violations)
    now = collections.Counter(v["group"] for v in inspection.violations)
    for group, count in now.items():
        added = max(0, count - known[group])
        out["counts"][group[1]]["new"] += added
        out["counts"][group[1]]["known"] += count - added
    for violation in inspection.violations:
        group = violation.pop("group")
        if now[group] > known[group]:
            violation.update(status="new", group_added=now[group] - known[group])
    report(out, inspection, checked, excluded)
    return inspection, 1 if any(c["new"] for c in out["counts"].values()) else 0


def as_text(out, inspection):
    if out["error"]:
        return "検査を終えられない: " + out["error"]
    installed = out["mode"] == "installed"
    total = {s: sum(c[s] for c in out["counts"].values()) for s in ("new", "known")}
    unknown = sum(out["unknown"].values())
    lines = [
        "スキルの決まりの検査",
        "基点なし(配置先の全部を調べた)" if installed else "基点: %s\n変更後: %s" % (out["base"], out["head"]),
        "調べたスキル: %d、ファイル: %d、除いた外部のスキル: %d" % (out["skills"], out["files"], out["excluded_external"]),
        "正本の表: " + ("非公開の表を含む" if "private" in out["tables"] else "公開の表だけ(非公開の表は使っていない)"),
        "正本を確かめられない行: %d" % out["source_unverified_rows"],
    ]
    if installed:
        lines.append("違反 %d 件、確かめられないもの %d 件" % (total["known"], unknown))
    else:
        lines.append("新しい違反 %d 件、既知の違反 %d 件、確かめられないもの %d 件" % (total["new"], total["known"], unknown))
    for kind, count in out["counts"].items():
        shown = "違反 %d" % count["known"] if installed else "新しい違反 %d、既知の違反 %d" % (count["new"], count["known"])
        lines.append("  %s: %s、確かめられないもの %d" % (kind, shown, unknown if kind == "参照先" else 0))
    lines += ["実行しなかった検査: %s(%s)" % (s["check"], s["reason"]) for s in out["skipped"]]
    lines += ["読めないため除いたファイル: " + path for path in out["unreadable"]]
    for status, title in (("new", "新しい違反"), ("known", "違反" if installed else "既知の違反")):
        found = [v for v in out["violations"] if v["status"] == status]
        if found:
            lines += ["", "## " + title]
        for v in found:
            more = "(この組で増えた件数: %d)" % v["group_added"] if v["group_added"] else ""
            lines += ["- %s:%d [%s %s] %s%s" % (v["path"], v["line"], v["kind"], v["rule"], v["text"], more),
                      "    従う正本か参照先: %s" % v["source"], "    直し方: %s" % v["fix"]]
    if out["unknown"]:
        lines += ["", "## 確かめられないもの(違反ではない)"]
        for reason, count in out["unknown"].items():
            lines.append("- %s: %d" % (reason, count))
            lines += ["    %s:%d %s" % u[1:4] for u in inspection.unknown if u[0] == reason]
    return "\n".join(lines)


def stopped(*_):
    raise CheckError("外から止められた")


def main():
    parser = argparse.ArgumentParser(description="スキルが決まりに沿っているかを調べる")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--repo", help="調べる作業ツリー。コミットした内容だけを調べる")
    mode.add_argument("--installed", action="store_true", help="~/.claude/skills の全部を調べる")
    mode.add_argument("--table", help="書式を確かめる、正本の表")
    parser.add_argument("--base", help="取り込み先の枝かコミット")
    parser.add_argument("--head", default="HEAD", help="調べる枝かコミット(既定は HEAD)")
    parser.add_argument("--skill", action="append", default=[], help="調べるスキルの名前。繰り返せる")
    parser.add_argument("--changed", action="store_true", help="基点から変えたスキルだけを調べる")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    if args.repo and not args.base:
        parser.error("--repo には --base が要る")
    if args.changed and (args.skill or not args.repo):
        parser.error("--changed は --repo と使う。--skill とは一緒に使えない")
    sys.stdout.reconfigure(encoding="utf-8")
    if args.table:
        try:
            print("表を読めた: %d 行" % len(table_rows(Path(args.table))))
            return 0
        except (OSError, ValueError) as error:
            print("表を読めない: %s" % error)
            return 2

    # 時間切れか端末の切断で止められたときも、例外にして、一時のディレクトリと子のプロセスを片付ける
    for number in (signal.SIGTERM, signal.SIGHUP):
        signal.signal(number, stopped)
    out = {"mode": "installed" if args.installed else "base", "base": None, "head": None, "changed": None, "skills": 0, "files": 0,
           "excluded_external": 0, "tables": ["public"], "skipped": [], "unreadable": [], "unknown": {},
           "unknown_items": [], "source_unverified_rows": 0, "stale_rows": 0, "counts": {kind: {"new": 0, "known": 0} for kind in RULES},
           "violations": [], "error": None}
    home = Path(os.path.expanduser("~"))
    inspection = None
    try:
        if args.installed:
            inspection, code = check_installed(home, out)
        else:
            with tempfile.TemporaryDirectory(prefix="check-skills-") as tmp:
                inspection, code = check_against_base(args, home, out, os.path.realpath(tmp))
    except CheckError as error:
        out["error"], code = str(error), 2
    except Exception as error:  # どの例外でも、違反がないとは出力しない
        out["error"], code = "検査の中で例外が起きた: %s: %s" % (type(error).__name__, error), 2
    print(json.dumps(out, ensure_ascii=False, indent=1) if args.json else as_text(out, inspection))
    return code


if __name__ == "__main__":
    sys.exit(main())
