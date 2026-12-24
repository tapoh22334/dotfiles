#!/usr/bin/env python3
"""受入シナリオを、回帰テストと測定の結果に対応させて results.json を書く。

run-acceptance.sh が、acceptance_runner(.value-forge.yml)の value/acceptance_runner.py を通して呼ぶ。
.feature のシナリオの名前の先頭の AC-n と、スクリプトが出力する件の名前の先頭の AC-n を対応させる。
シナリオのタグが、結果を読む先を決める。

  @session  config/claude/.claude/hooks/tests/test_secret_guard.sh
  @global   scripts/tests/test_global_hooks.sh(本物の gitleaks が要る指定で実行する)
  @measure  value/002-global-secret-hooks/acceptance/measure.sh(作業用のサーバーでの測定)
  @runner   この runner が判定する(代わりのスクリプトと本物の gitleaks の照合)
  @deploy   適用の段で確かめる。環境変数 SECRET_HOOKS_DEPLOY_LOG のファイルがなければ判定待ちである

スクリプトが出力する行の形は、次の 3 つである。ほかの行は読まない。

  ok   AC-n <名前>
  FAIL AC-n <名前> (理由)
  skip AC-n <名前> (理由)

シナリオの判定は、次のとおりである。
  pass     その AC-n の件が 1 件以上あり、すべて ok である
  fail     FAIL の件がある。件が 1 件もない。スクリプトがない
  not-run  FAIL の件がなく、skip の件がある
  pending  @deploy のシナリオで、適用の段の結果のファイルが指定されていない
"""
import datetime
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
ACC = Path(__file__).resolve().parent
OUT = Path(os.environ.get("VF_RESULT_DIR") or ACC / "results" / "manual")
DEPLOY_LOG = os.environ.get("SECRET_HOOKS_DEPLOY_LOG", "")

REQUIRE_REAL = "SECRET_HOOKS_TEST_REQUIRE_REAL"
FORCE_FAKE = "SECRET_HOOKS_TEST_FORCE_FAKE"
SOURCES = {
    "session": (ROOT / "config/claude/.claude/hooks/tests/test_secret_guard.sh", {}),
    "global": (ROOT / "scripts/tests/test_global_hooks.sh", {REQUIRE_REAL: "1"}),
    "measure": (ACC / "measure.sh", {}),
}
KINDS = (*SOURCES, "runner", "deploy")

LINE = re.compile(r"^(ok|FAIL|skip)\s+((AC-\d+)\b.*)$")
REASON = re.compile(r"\s*[((][^()()]*[))]\s*$")
TAGS = re.compile(r"@([^\s@#]+)")
SCEN = re.compile(r"^\s*シナリオ\s*[::]\s*(AC-\d+)\s*(.*)$")


def scenarios():
    out, tags = [], []
    for f in sorted(ACC.glob("*.feature")):
        for line in f.read_text(encoding="utf-8").splitlines():
            if line.strip().startswith("@"):
                tags += TAGS.findall(line)
                continue
            m = SCEN.match(line)
            if m:
                kinds = [t for t in tags if t in KINDS]
                out.append({"ac": m.group(1), "name": m.group(1) + " " + m.group(2),
                            "requirements": [t for t in tags if t.startswith("REQ-")],
                            "userflow": next((t for t in tags if t.startswith("UF-")), ""),
                            "quality": [t for t in tags if t.startswith("QS-")],
                            "kind": kinds[0] if len(kinds) == 1 else ""})
                tags = []
    return out


def parse(text):
    """出力から、件の一覧 [(AC-n, 件の名前, ok|FAIL|skip)] を作る。"""
    cases = []
    for line in text.splitlines():
        m = LINE.match(line)
        if m:
            name = m.group(2).strip()
            if m.group(1) != "ok":
                name = REASON.sub("", name)
            cases.append((m.group(3), name, m.group(1)))
    return cases


def run_script(key, extra, log_name):
    """スクリプトを実行し、(件の一覧, スクリプトがないときの理由) を返す。"""
    path = SOURCES[key][0]
    if not path.is_file():
        return [], "スクリプトがない: " + str(path.relative_to(ROOT))
    env = {k: v for k, v in os.environ.items() if k not in (REQUIRE_REAL, FORCE_FAKE)}
    env.update(extra)
    proc = subprocess.run(["bash", str(path)], capture_output=True, text=True, env=env, cwd=ROOT)
    (OUT / "evidence" / log_name).write_text(
        proc.stdout + proc.stderr + "\nexit=" + str(proc.returncode) + "\n", encoding="utf-8")
    return parse(proc.stdout), ""


def judge(cases, ac):
    got = [c[2] for c in cases if c[0] == ac]
    if "FAIL" in got:
        return "fail", len(got), "FAIL の件がある"
    if "skip" in got:
        return "not-run", len(got), "飛ばした件がある"
    if not got:
        return "fail", 0, "この AC の件が、出力に 1 件もない"
    return "pass", len(got), ""


def standin_match(real_cases, missing):
    """本物の gitleaks での実行と、代わりのスクリプトでの実行を、件の名前ごとに比べる。"""
    if missing:
        return "fail", 0, missing
    fake_cases, _ = run_script("global", {FORCE_FAKE: "1"}, "test_global_hooks.standin.log")
    real = {c[1]: c[2] for c in real_cases if c[2] != "skip"}
    fake = {c[1]: c[2] for c in fake_cases if c[2] != "skip"}
    both = sorted(set(real) & set(fake))
    differ = [n for n in both if real[n] != fake[n]]
    lines = ["両方の実行に出る件: " + str(len(both)), "結果が違う件: " + str(len(differ))]
    lines += ["  " + n + " (本物 " + real[n] + " / 代わり " + fake[n] + ")" for n in differ]
    (OUT / "evidence" / "standin-match.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    if not both:
        return "fail", 0, "両方の実行に出る件が 1 件もない"
    if differ:
        return "fail", len(both), "結果が違う件が " + str(len(differ)) + " 件ある"
    return "pass", len(both), ""


def gitleaks_version():
    exe = shutil.which("gitleaks")
    if not exe:
        return "PATH に gitleaks がない"
    proc = subprocess.run([exe, "version"], capture_output=True, text=True)
    return (proc.stdout + proc.stderr).strip()


def main():
    (OUT / "evidence").mkdir(parents=True, exist_ok=True)
    (OUT / "evidence" / "gitleaks-version.txt").write_text(gitleaks_version() + "\n", encoding="utf-8")
    cases, missing = {}, {}
    for key, (path, extra) in SOURCES.items():
        cases[key], missing[key] = run_script(key, extra, path.stem + ".log")
    deploy = None
    if DEPLOY_LOG:
        deploy = parse(Path(DEPLOY_LOG).read_text(encoding="utf-8")) if Path(DEPLOY_LOG).is_file() else []
    rows = []
    for s in scenarios():
        kind = s.pop("kind")
        if kind in SOURCES:
            status, n, note = ("fail", 0, missing[kind]) if missing[kind] else judge(cases[kind], s["ac"])
        elif kind == "runner":
            status, n, note = standin_match(cases["global"], missing["global"])
        elif kind == "deploy":
            status, n, note = ("pending", 0, "適用の段で確かめる") if deploy is None else judge(deploy, s["ac"])
        else:
            status, n, note = "fail", 0, "結果を読む先のタグが、ちょうど 1 つでない"
        rows.append({"name": s["name"], "status": status, "requirements": s["requirements"],
                     "userflow": s["userflow"], "quality": s["quality"], "source": kind,
                     "cases": n, "note": note})
    known = {s["name"].split()[0] for s in rows}
    stray = sorted({c[0] for key in cases for c in cases[key]} - known)
    data = {"run": datetime.datetime.now().isoformat(timespec="seconds"),
            "runner": "002-global-secret-hooks/acceptance/run.py", "scenarios": rows,
            "cases_without_scenario": stray}
    (OUT / "results.json").write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    count = {}
    for r in rows:
        count[r["status"]] = count.get(r["status"], 0) + 1
    print("002-global-secret-hooks: " + " ".join(k + "=" + str(v) for k, v in sorted(count.items())))
    for r in rows:
        if r["status"] in ("fail", "not-run"):
            print("  " + r["status"] + " " + r["name"] + " (" + r["note"] + ")")
    bad = any(r["status"] in ("fail", "not-run") for r in rows)
    return 0 if rows and not bad and not stray else 1


if __name__ == "__main__":
    sys.exit(main())
