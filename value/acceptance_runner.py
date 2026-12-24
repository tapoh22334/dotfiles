#!/usr/bin/env python3
"""機能ごとの受入の runner を実行する。.value-forge.yml の acceptance_runner が、これを呼ぶ。

acceptance_runner には、コマンドを 1 つしか書けない。機能ごとに runner が違うため、ここで振り分ける。

  VF_FEATURE がある(run-acceptance.sh が設定する)  その機能の runner だけを実行する
  VF_FEATURE がない(手で実行した)                  すべての機能の runner を、順に実行する

終了コード: 0=実行した runner がすべて 0 で終えた 1=0 でない runner がある 2=runner のない機能を指定した
"""
import os
import subprocess
import sys
from pathlib import Path

VALUE = Path(__file__).resolve().parent
RUNNERS = {
    "001-ja-review-gate": VALUE / "001-ja-review-gate" / "acceptance" / "run.py",
    "002-global-secret-hooks": VALUE / "002-global-secret-hooks" / "acceptance" / "run.py",
}


def run(feature, env):
    print("== " + feature, flush=True)
    return subprocess.run([sys.executable, str(RUNNERS[feature])], env=env, cwd=VALUE.parent).returncode


def main():
    feature = os.environ.get("VF_FEATURE", "")
    if feature:
        if feature not in RUNNERS:
            print("受入の runner がない機能である: " + feature, file=sys.stderr)
            return 2
        return run(feature, dict(os.environ))
    base = os.environ.get("VF_RESULT_DIR", "")
    codes = {}
    for name in RUNNERS:
        env = dict(os.environ)
        if base:
            # 結果の置き場を 1 つだけ指定されたときは、機能ごとに分ける(results.json を上書きしないため)
            env["VF_RESULT_DIR"] = str(Path(base) / name)
        codes[name] = run(name, env)
    for name, code in codes.items():
        print(name + ": 終了コード " + str(code))
    return 0 if all(code == 0 for code in codes.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
