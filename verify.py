"""Replay every implementation in an independent temporary copy of the same CLI."""
import argparse
import csv
from hashlib import sha256
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

sys.dont_write_bytecode = True
BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))
from tests.cases import generate
from tests.faults import CHANGES, faulty
from tests.journal import predict

START = BASE / "starter"
OUT = BASE / "runs"
MUTABLE = {"engine.py", "test_regression.py"}


def require(condition, message):
    if not condition:
        raise SystemExit("BLOCK: " + message)


def frozen():
    lines = (BASE / "FROZEN").read_text().splitlines()
    for row in lines:
        digest, path = row.split("  ", 1)
        require(sha256((BASE / path).read_bytes()).hexdigest() == digest, path)
    return len(lines)


def scope(source):
    require(source.is_dir() and not source.is_symlink(), "invalid directory")
    for path in source.rglob("*"):
        require(not path.is_symlink(), "links not allowed")
        if "__pycache__" in path.parts:
            continue
        name = path.relative_to(source).as_posix()
        require(path.is_file() and (name in MUTABLE or (START/name).is_file()), "file " + name)
    for path in START.iterdir():
        if path.is_file() and path.name not in MUTABLE:
            other = source/path.name
            require(other.is_file() and path.read_bytes() == other.read_bytes(), path.name)
    require((source/"engine.py").is_file(), "engine.py")


def prepare(folder, version, candidate):
    shutil.copytree(START, folder, ignore=shutil.ignore_patterns("__pycache__"))
    if version == "starter":
        return
    if version == "candidate":
        src = candidate
    elif version == "trial":
        src = BASE / "trial" / "submission"
    else:
        src = BASE / "solution"
    for name in MUTABLE:
        if (src/name).is_file() and not (version in CHANGES and name.startswith("test_")):
            shutil.copyfile(src/name, folder/name)
    if version in CHANGES:
        path = folder / "engine.py"
        path.write_text(faulty(path.read_text(), version))


def invoke(folder, args, stdin=""):
    try:
        p = subprocess.run([sys.executable, "-B", *args], cwd=folder, input=stdin,
                           text=True, capture_output=True, timeout=6, check=False)
        return p.returncode, p.stdout, p.stderr
    except subprocess.TimeoutExpired:
        return 124, "", "timeout"


def same(a, b):
    return json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)


def difference(a, b, path="$"):
    if type(a) is not type(b):
        return path
    if isinstance(a, (list, dict)):
        keys = range(len(a)) if type(a) is list else sorted(a)
        for key in keys:
            if type(a) is list and key >= len(b) or type(a) is dict and key not in b:
                return f"{path}/{key}"
            if not same(a[key], b[key]):
                return difference(a[key], b[key], f"{path}/{key}")
        if len(a) != len(b):
            return path + "/length"
    return None if same(a, b) else path


def replay(folder, case):
    data = {key: case[key] for key in ("parents", "events")}
    rc, out, err = invoke(folder, ["drive.py"], json.dumps(data))
    try:
        actual = json.loads(out)
    except (ValueError, RecursionError):
        actual = None
    expected = predict(data)
    diff = difference(expected, actual)
    return {"input": data, "group": case["group"], "command": "python3 -B drive.py",
            "exit": rc, "expected": expected, "actual": actual,
            "first_difference": diff, "ok": rc == 0 and diff is None,
            "diagnostic": err[:256] if rc else ""}


def unit(folder, module):
    rc, _, stderr = invoke(folder, ["-m", "unittest", "-v", module])
    summary = re.search(r"^Ran (\d+) tests? in ", stderr, re.MULTILINE)
    count = int(summary.group(1)) if summary else 0
    skipped = re.search(r"\bskipped=(\d+)", stderr)
    ran = count > (int(skipped.group(1)) if skipped else 0)
    failures = re.findall(r"^(FAIL|ERROR): ([\w.]+)", stderr, re.MULTILINE)
    return dict(command="python3 -B -m unittest -v " + module, exit=rc,
                ok=rc == 0 and ran, ran=ran, count=count,
                failures=[{"kind": kind, "test": name} for kind, name in failures])


def cross(test_file):
    matrix = {}
    with TemporaryDirectory() as tmp:
        for tag in ("starter", "reference", "no_fence", "inclusive"):
            folder = Path(tmp)/tag
            prepare(folder, tag, None)
            shutil.copyfile(test_file, folder/"test_regression.py")
            matrix[tag] = unit(folder, "test_regression")
    return matrix


def assess(version, cases, candidate):
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)/"work"
        prepare(folder, version, candidate)
        rows = {k: replay(folder, x) for k, x in cases.items()}
        legacy = unit(folder, "test_existing")
        shutil.copyfile(BASE/"tests"/"probe.py", folder/"probe.py")
        probe = unit(folder, "probe")
        extra = folder/"test_regression.py"
        tests = unit(folder, "test_regression") if extra.is_file() else None
        passed = sum(int(r["ok"]) for r in rows.values())
        core = sum(r["ok"] for r in rows.values() if r["group"] == "core")
        clean = passed == len(rows) and legacy["ok"] and probe["ok"] and (
            tests is None or tests["ok"])
        item = {"cases": rows, "passed": passed, "legacy": legacy, "snapshot": probe,
                "submitted_tests": tests, "behavior_ok": clean}
        if len(rows) == 51:
            item["behavior_points"] = 4*core + round((passed-core)*15/41, 2) + (
                3*legacy["ok"] + 2*probe["ok"])
        if tests:
            item["cross_run"] = cross(extra)
        print(f"{version:12} {passed:2}/{len(rows)} legacy={legacy['ok']} "
              f"snapshot={probe['ok']} behavior={'PASS' if clean else 'BLOCK'}")
        return item


def write_tables(report):
    OUT.mkdir(exist_ok=True)
    (OUT/"report.json").write_text(json.dumps(report, ensure_ascii=False, sort_keys=True)+"\n")
    with (OUT/"leases.csv").open("w", encoding="utf-8", newline="") as f:
        tab = csv.writer(f, lineterminator="\n")
        tab.writerow(["variant", "case", "step", "at", "event", "job", "state",
                      "attempt", "worker", "until_exclusive", "decision", "rejection"])
        for version, result in report["results"].items():
            for cid, row in result["cases"].items():
                trace = row["actual"]
                if not isinstance(trace, list):
                    continue
                for i, (ev, snap) in enumerate(zip(row["input"]["events"], trace)):
                    if not isinstance(snap, dict) or not isinstance(snap.get("jobs"), dict):
                        continue
                    for name, fields in sorted(snap["jobs"].items()):
                        decision = snap.get("code", "") if len(ev) > 2 and ev[2] == name else ""
                        reason = decision if decision in ("busy", "terminal", "inactive",
                                                          "stale", "wrong_worker") else ""
                        if isinstance(fields, list) and len(fields) == 4:
                            tab.writerow([version, cid, i, ev[0], ev[1], name, *fields,
                                          decision, reason])


def main():
    ap = argparse.ArgumentParser()
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--all", action="store_true")
    mode.add_argument("--candidate", type=Path)
    ap.add_argument("--case")
    args = ap.parse_args()
    print("Frozen files:", frozen())
    seed = json.loads((START/"seed.json").read_text())["generator_seed"]
    cases = generate(seed)
    require(len(cases) == 51, "unexpected case inventory")
    if args.case:
        require(args.case in cases, "unknown case")
        cases = {args.case: cases[args.case]}
    if args.all:
        versions = ["starter", "reference", *CHANGES, "trial"]
    else:
        scope(args.candidate)
        versions = ["candidate"]
    results = {v: assess(v, cases, args.candidate) for v in versions}
    report = {"seed": seed, "results": results}
    if args.all:
        report["replay"] = {key: "python3 verify.py --all --case " + key
                            for key in cases}
    write_tables(report)
    if args.all:
        require(results["reference"]["behavior_ok"], "reference")
        if not args.case:
            for tag in ["starter", *CHANGES]:
                require(not results[tag]["behavior_ok"], "control escaped: "+tag)
            alias = results["shallow_dump"]
            require(alias["passed"] == 51 and alias["legacy"]["ok"]
                    and alias["snapshot"]["exit"] == 1 and any(
                        item == {"kind": "FAIL", "test": "test_json_clone"}
                        for item in alias["snapshot"]["failures"]),
                    "shallow dump must fail the raw snapshot assertion")
            require(results["starter"]["legacy"]["ok"], "baseline regression")
            require(not results["starter"]["cases"]["L01"]["ok"], "missing reproduction")
    else:
        require(results["candidate"]["behavior_ok"], "candidate")
    print("Replay complete: runs/report.json runs/leases.csv")


if __name__ == "__main__":
    main()
