#!/usr/bin/env python3
"""受入シナリオを、フックの回帰テストの結果に対応させて results.json を書く。

run-acceptance.sh が acceptance_runner(.value-forge.yml)から呼ぶ。
テストの件の名前の先頭の AC-n と、.feature のシナリオの名前の先頭の AC-n を対応させる。
シナリオは、その AC-n の件がすべて ok で、1 件以上あるときに pass である。
"""
import datetime
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
TEST = ROOT / "config/claude/.claude/hooks/tests/test_ja_review_gate.sh"
ACC = Path(__file__).resolve().parent
OUT = Path(os.environ.get("VF_RESULT_DIR") or ACC / "results" / "manual")

AC = re.compile(r"^(ok|FAIL)\s+(AC-\d+)\b")
TAGS = re.compile(r"@(UF-\d{3}-\d{3}|REQ-\d{3}-\d{3})")
SCEN = re.compile(r"^\s*シナリオ\s*[:：]\s*(AC-\d+)\s*(.*)$")


def scenarios():
    out, tags = [], []
    for f in sorted(ACC.glob("*.feature")):
        for line in f.read_text(encoding="utf-8").splitlines():
            if line.strip().startswith("@"):
                tags = TAGS.findall(line)
                continue
            m = SCEN.match(line)
            if m:
                out.append({"ac": m.group(1), "name": m.group(1) + " " + m.group(2),
                            "requirements": [t for t in tags if t.startswith("REQ")],
                            "userflow": next((t for t in tags if t.startswith("UF")), "")})
                tags = []
    return out


def main():
    proc = subprocess.run(["bash", str(TEST)], capture_output=True, text=True)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "evidence").mkdir(exist_ok=True)
    (OUT / "evidence" / "test_ja_review_gate.log").write_text(proc.stdout + proc.stderr, encoding="utf-8")
    results = {}
    for line in proc.stdout.splitlines():
        m = AC.match(line)
        if m:
            results.setdefault(m.group(2), []).append(m.group(1) == "ok")
    rows = []
    for s in scenarios():
        got = results.get(s["ac"], [])
        rows.append({"name": s["name"], "status": "pass" if got and all(got) else "fail",
                     "requirements": s["requirements"], "userflow": s["userflow"],
                     "cases": len(got)})
    data = {"run": datetime.datetime.now().isoformat(timespec="seconds"),
            "runner": "test_ja_review_gate.sh", "scenarios": rows}
    (OUT / "results.json").write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 0 if all(r["status"] == "pass" for r in rows) and rows else 1


if __name__ == "__main__":
    sys.exit(main())
