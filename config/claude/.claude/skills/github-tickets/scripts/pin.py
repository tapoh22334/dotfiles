#!/usr/bin/env python3
"""Write an issue number into the manifest node that has this title.

  pin.py MANIFEST TITLE NUMBER

Why: apply.sh used to keep the numbers it created only for one run. A manifest
committed after the run carried no numbers, so a later --verify reported every
node as "no issue", and a rerun would file the tree twice (dotfiles#69).

The file is edited as text, not re-dumped, so comments, quoting and block
bodies stay as the author wrote them. Exits 1 without writing when the title
does not match exactly one line; the caller then asks for a hand edit.
"""
import re
import sys

NL = chr(10)
TITLE = re.compile(r"^(\s*)(- )?title:\s*(.*?)\s*$")


def unquote(v):
    if len(v) >= 2 and v[0] == v[-1] and v[0] in "'" + '"':
        inner = v[1:-1]
        return inner.replace("''", "'") if v[0] == "'" else inner.replace(chr(92) + '"', '"')
    return v


def main(path, title, num):
    lines = open(path, encoding="utf-8").read().split(NL)
    hits = []
    for i, line in enumerate(lines):
        m = TITLE.match(line)
        if m and unquote(m.group(3)) == title:
            hits.append((i, m))
    if len(hits) != 1:
        return 1
    i, m = hits[0]
    indent, dash, value = m.group(1), m.group(2), m.group(3)
    if dash:
        lines[i:i + 1] = [f"{indent}- issue: {num}", f"{indent}  title: {value}"]
    else:
        lines.insert(i, f"{indent}issue: {num}")
    with open(path, "w", encoding="utf-8") as f:
        f.write(NL.join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:4]))
