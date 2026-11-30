"""Conformance, crash and measurement harness for the language probe. Standard library only.

Run from anywhere: python3 -I harness.py [--quick]. Writes results JSON to stdout.
Uses the existing ../evidence/rsi_evidence.py as the semantic oracle for projections.
"""

import json
import os
import shutil
import signal
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "evidence"))
import rsi_evidence as oracle  # noqa: E402

RUN = HERE / "build" / "run"
IMPLS = {
    "python": [sys.executable, "-I", str(HERE / "py" / "probe.py")],
    "go": [str(HERE / "build" / "probe-go")],
    "rust": [str(HERE / "build" / "probe-rust")],
    "ts-node": ["node", "--no-warnings", str(HERE / "ts" / "probe.ts")],
}
QUICK = "--quick" in sys.argv


def ev(eid, kind, payload, task="t1", attempt=1, **over):
    e = {"schema": "rsi.event/1", "event_id": eid, "type": kind, "ts": "2026-11-30T12:00:00Z",
         "experiment_id": "x1", "task_id": task, "attempt": attempt, "actor_role": "coordinator",
         "payload": payload}
    e.update(over)
    return e


def usage(tokens, cost, wall, task, eid, attempt=1):
    return ev(eid, "usage.reported", {"tokens": tokens, "cost_usd": cost, "wall_s": wall, "source": "host"},
              task=task, attempt=attempt)


SEQUENCE = [
    ev("a0", "task.declared", {"arm": "control", "task_class": "bugfix"}, task="t1"),
    ev("a1", "decision.recorded", {"decision": "rejected"}, task="t1", attempt=1),
    ev("a2", "decision.recorded", {"decision": "accepted"}, task="t1", attempt=2),
    usage(1000.0, "unknown", 12.5, "t1", "a3"),
    usage(500, "unknown", 2.5, "t1", "a4", attempt=2),
    ev("b0", "task.declared", {"arm": "control", "task_class": "feature", "x_note": "café <&> \U0001F600"},
       task="t2"),
    ev("b1", "decision.recorded", {"decision": "accepted"}, task="t2"),
    usage("unknown", 0.25, 30, "t2", "b2"),
    ev("c0", "task.declared", {"arm": "treatment", "task_class": "feature"}, task="t3"),
    ev("c1", "decision.recorded", {"decision": "blocked"}, task="t3"),
]

RAW_INVALID = {
    "attempt_float": json.dumps(ev("z1", "decision.recorded", {"decision": "accepted"})).replace(
        '"attempt": 1', '"attempt": 1.0'),
    "attempt_bool": json.dumps(ev("z1", "decision.recorded", {"decision": "accepted"}, attempt=True)),
    "attempt_zero": json.dumps(ev("z1", "decision.recorded", {"decision": "accepted"}, attempt=0)),
    "missing_task_id": json.dumps({k: v for k, v in ev("z1", "decision.recorded", {"decision": "accepted"}).items()
                                   if k != "task_id"}),
    "extra_field": json.dumps(dict(ev("z1", "decision.recorded", {"decision": "accepted"}), firstPass=True)),
    "unprefixed_payload": json.dumps(ev("z1", "decision.recorded", {"decision": "accepted", "note": "x"})),
    "bad_ts": json.dumps(ev("z1", "decision.recorded", {"decision": "accepted"}, ts="2026-11-30 12:00")),
    "usage_null": json.dumps(usage(None, 1, 1, "t1", "z1")),
    "usage_negative": json.dumps(usage(-1, 1, 1, "t1", "z1")),
    "usage_bool": json.dumps(usage(True, 1, 1, "t1", "z1")),
    "usage_nan": json.dumps(usage(1, 1, 1, "t1", "z1")).replace('"tokens": 1', '"tokens": NaN'),
    "usage_overflow": json.dumps(usage(1, 1, 1, "t1", "z1")).replace('"tokens": 1', '"tokens": 1e400'),
    "decision_ok": json.dumps(ev("z1", "decision.recorded", {"decision": "ok"})),
    "unknown_type": json.dumps(ev("z1", "benchmark", {})),
    "bad_id": json.dumps(ev("Z!", "decision.recorded", {"decision": "accepted"})),
    "not_json": "{not json",
}
INFORMATIVE = {  # behaviour the subset spec does not pin; recorded, not scored
    "duplicate_json_key": json.dumps(ev("z2", "decision.recorded", {"decision": "accepted"}))[:-1]
    + ', "task_id": "t9"}',
}


def run(impl, *args, timeout=60):
    p = subprocess.run(IMPLS[impl] + list(args), capture_output=True, text=True, timeout=timeout)
    return p.returncode, p.stdout.strip()


def fresh(name):
    path = RUN / name
    path.parent.mkdir(parents=True, exist_ok=True)
    for suffix in ("", ".lock"):
        try:
            os.unlink(str(path) + suffix)
        except FileNotFoundError:
            pass
    return str(path)


def canon_line(e):
    return subprocess.run(IMPLS["python"] + ["append", fresh("canon.jsonl"), json.dumps(e)],
                          capture_output=True, check=True) and Path(RUN / "canon.jsonl").read_text().strip()


def conformance():
    out = {}
    logs, projections = {}, {}
    for impl in IMPLS:
        r = {"failures": []}
        log = fresh(f"conf-{impl}.jsonl")
        for e in SEQUENCE:
            code, msg = run(impl, "append", log, json.dumps(e))
            if (code, msg) != (0, "appended"):
                r["failures"].append(f"append {e['event_id']}: {code} {msg}")
        if run(impl, "append", log, json.dumps(SEQUENCE[1])) != (0, "duplicate"):
            r["failures"].append("identical duplicate not idempotent")
        conflicting = dict(SEQUENCE[1], payload={"decision": "accepted"})
        if run(impl, "append", log, json.dumps(conflicting))[0] != 3:
            r["failures"].append("conflicting duplicate not rejected")
        for name, raw in RAW_INVALID.items():
            code, _ = run(impl, "append", log, raw)
            if code != 2:
                r["failures"].append(f"invalid accepted or wrong exit: {name} -> {code}")
        r["informative"] = {name: run(impl, "append", fresh(f"info-{impl}.jsonl"), raw)[0]
                            for name, raw in INFORMATIVE.items()}
        code, proj = run(impl, "project", log)
        if code != 0:
            r["failures"].append(f"project exit {code}")
        logs[impl], projections[impl] = Path(log).read_bytes(), proj
        # torn tail: fragment without newline, then project and append
        with open(log, "ab") as f:
            f.write(b'{"schema":"rsi.ev')
        code, torn_proj = run(impl, "project", log)
        if code != 0 or not json.loads(torn_proj)["torn_tail"] or json.loads(torn_proj)["events"] != len(SEQUENCE):
            r["failures"].append("torn tail not tolerated by project")
        code, msg = run(impl, "append", log, json.dumps(ev("d0", "task.declared",
                                                          {"arm": "control", "task_class": "docs"}, task="t4")))
        data = Path(log).read_bytes()
        if (code, msg) != (0, "appended") or b'{"schema":"rsi.ev{' in data or not data.endswith(b"\n"):
            r["failures"].append("torn tail not repaired on append")
        # corrupt complete line, undeclared task, arm switch
        for label, lines in {
            "corrupt_line": [b'{"schema":"rsi.event/1"}\n'],
            "undeclared_task": [(canon_line(ev("u1", "decision.recorded", {"decision": "accepted"}, task="t9"))
                                 + "\n").encode()],
            "arm_switch": [(canon_line(SEQUENCE[0]) + "\n").encode(),
                           (canon_line(ev("s1", "task.declared", {"arm": "treatment", "task_class": "bugfix"}))
                            + "\n").encode()],
        }.items():
            bad = fresh(f"bad-{impl}.jsonl")
            Path(bad).write_bytes(b"".join(lines))
            if run(impl, "project", bad)[0] != 2:
                r["failures"].append(f"{label} not rejected")
        out[impl] = r
    ref_log, ref_proj = logs["python"], projections["python"]
    for impl in IMPLS:
        out[impl]["log_bytes_identical_to_python"] = logs[impl] == ref_log
        out[impl]["projection_bytes_identical_to_python"] = projections[impl] == ref_proj
    # semantic oracle: the R002 prototype projection on the same events
    oracle_tasks = oracle.project([dict(e) for e in SEQUENCE])
    mine = json.loads(ref_proj)["tasks"]
    agree = all(oracle_tasks[k]["arm"] == v["arm"] and oracle_tasks[k]["final"] == v["final"]
                and oracle_tasks[k]["first_pass"] == v["first_pass"] and oracle_tasks[k]["rework"] == v["rework"]
                and (oracle_tasks[k]["usage"] or {}).get("tokens") == v["tokens"] for k, v in mine.items())
    out["oracle_semantic_agreement"] = agree and set(oracle_tasks) == set(mine)
    out["canonical_example_line"] = ref_log.decode().splitlines()[5]
    return out


def gen_events(n, prefix, task_count=200):
    rows = []
    for t in range(task_count):
        rows.append(ev(f"{prefix}d{t}", "task.declared", {"arm": "control" if t % 2 else "treatment",
                                                         "task_class": "bugfix"}, task=f"t{t}"))
    i = 0
    while len(rows) < n:
        t = i % task_count
        if i % 3:
            rows.append(ev(f"{prefix}e{i}", "decision.recorded", {"decision": "accepted" if i % 5 else "rejected"},
                           task=f"t{t}", attempt=1 + (i // task_count) % 9))
        else:
            rows.append(usage(i % 977, 0.5, 1.25, f"t{t}", f"{prefix}u{i}"))
        i += 1
    return rows


def timed(cmd, reps):
    times = []
    for _ in range(reps):
        start = time.perf_counter()
        subprocess.run(cmd, capture_output=True, check=False)
        times.append((time.perf_counter() - start) * 1000)
    times.sort()
    return {"median_ms": round(statistics.median(times), 2), "p95_ms": round(times[max(0, int(0.95 * len(times)) - 1)], 2),
            "min_ms": round(times[0], 2), "n": reps}


def peak_rss_kb(cmd, reps=5):
    vals = []
    for _ in range(reps):
        p = subprocess.run(["/usr/bin/time", "-f", "%M"] + cmd, capture_output=True, text=True)
        vals.append(int(p.stderr.strip().splitlines()[-1]))
    return statistics.median(vals)


def measurements():
    reps = 10 if QUICK else 40
    big = gen_events(5000 if QUICK else 20000, "p")
    big_path = fresh("big.jsonl")
    # build the big log once with canonical lines produced by the Python probe's canonicaliser
    sys.path.insert(0, str(HERE / "py"))
    import probe as pyprobe  # noqa: E402
    Path(big_path).write_text("".join(pyprobe.canon(e) + "\n" for e in big), encoding="ascii")
    bulk_src = RUN / "bulk-src.jsonl"
    bulk_n = 300 if QUICK else 1000
    bulk_src.write_text("".join(json.dumps(e) + "\n" for e in gen_events(bulk_n, "k", task_count=50)))
    res = {}
    for impl, cmd in IMPLS.items():
        r = {}
        r["startup_version"] = timed(cmd + ["version"], reps)
        r["startup_peak_rss_kb"] = peak_rss_kb(cmd + ["version"])
        one = json.dumps(SEQUENCE[0])
        times = []
        for i in range(reps):
            log = fresh(f"cold-{impl}.jsonl")
            start = time.perf_counter()
            subprocess.run(cmd + ["append", log, one], capture_output=True, check=True)
            times.append((time.perf_counter() - start) * 1000)
        r["append_cold_empty_log_ms_median"] = round(statistics.median(times), 2)
        r["project_big"] = timed(cmd + ["project", big_path], 3 if QUICK else 7)
        r["project_big_peak_rss_kb"] = peak_rss_kb(cmd + ["project", big_path], 3)
        log = fresh(f"bulk-{impl}.jsonl")
        start = time.perf_counter()
        code = subprocess.run(cmd + ["bulk", log, str(bulk_src)], capture_output=True).returncode
        r["bulk_append_fsync"] = {"events": bulk_n, "seconds": round(time.perf_counter() - start, 3), "exit": code}
        res[impl] = r
    res["big_log"] = {"events": len(big), "bytes": Path(big_path).stat().st_size}
    return res


def concurrency(procs=8, own=80, shared=20):
    out = {}
    shared_events = [ev(f"sh{i}", "task.declared", {"arm": "control", "task_class": "shared"}, task=f"s{i}")
                     for i in range(shared)]
    for impl in IMPLS:
        log = fresh(f"conc-{impl}.jsonl")
        srcs = []
        for p in range(procs):
            rows = [ev(f"p{p}e{i}", "task.declared", {"arm": "control", "task_class": "own"}, task=f"p{p}t{i}")
                    for i in range(own)]
            mixed = []
            for i, row in enumerate(rows):  # interleave shared identical events
                mixed.append(row)
                if i < shared:
                    mixed.append(shared_events[(i + p) % shared])
            src = RUN / f"conc-src-{impl}-{p}.jsonl"
            src.write_text("".join(json.dumps(e) + "\n" for e in mixed))
            srcs.append(src)
        start = time.perf_counter()
        ps = [subprocess.Popen(IMPLS[impl] + ["bulk", log, str(s)], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
              for s in srcs]
        codes = [p.wait(timeout=600) for p in ps]
        elapsed = time.perf_counter() - start
        appended = sum(int(p.stdout.read() or b"0") for p in ps)
        code, proj = run("python", "project", log)  # independent reader validates every line
        out[impl] = {"exit_codes": codes, "appended_reported": appended, "expected_unique": procs * own + shared,
                     "reader_exit": code, "events_in_log": json.loads(proj)["events"] if code == 0 else None,
                     "lines": len(Path(log).read_bytes().splitlines()), "seconds": round(elapsed, 2)}
    return out


def crash(trials=5):
    out = {}
    src = RUN / "crash-src.jsonl"
    src.write_text("".join(json.dumps(e) + "\n" for e in gen_events(4000, "c", task_count=100)))
    for impl in IMPLS:
        results = []
        for t in range(trials):
            log = fresh(f"crash-{impl}.jsonl")
            p = subprocess.Popen(IMPLS[impl] + ["bulk", log, str(src)], stdout=subprocess.DEVNULL,
                                 stderr=subprocess.DEVNULL)
            time.sleep(0.4 + 0.15 * t)
            p.send_signal(signal.SIGKILL)
            p.wait()
            code, proj = run(impl, "project", log)
            info = json.loads(proj) if code == 0 else {}
            start = time.perf_counter()
            acode, msg = run(impl, "append", log, json.dumps(ev("after", "task.declared",
                                                                 {"arm": "control", "task_class": "after"},
                                                                 task="zz")), timeout=30)
            results.append({"project_exit": code, "events": info.get("events"), "torn_tail": info.get("torn_tail"),
                            "append_after_exit": acode, "append_after_s": round(time.perf_counter() - start, 2),
                            "stale_lockfile": os.path.exists(log + ".lock")})
        out[impl] = results
    return out


def toolchains():
    def v(cmd):
        try:
            return subprocess.run(cmd, capture_output=True, text=True).stdout.strip().splitlines()[0]
        except (OSError, IndexError):
            return None
    return {"python": sys.version.split()[0], "go": v(["go", "version"]),
            "rustc": v([os.path.expanduser("~/.cargo/bin/rustc"), "--version"]), "node": v(["node", "--version"]),
            "fs": subprocess.run(["stat", "-f", "-c", "%T", str(HERE)], capture_output=True, text=True).stdout.strip(),
            "cpus": os.cpu_count(),
            "artifact_bytes": {k: (HERE / "build" / f"probe-{k}").stat().st_size
                               for k in ("go", "rust") if (HERE / "build" / f"probe-{k}").exists()}}


if __name__ == "__main__":
    if RUN.exists():
        shutil.rmtree(RUN)
    RUN.mkdir(parents=True)
    report = {"toolchains": toolchains(), "conformance": conformance()}
    if "--conformance-only" not in sys.argv:
        report["concurrency"] = concurrency()
        report["crash"] = crash()
        report["measurements"] = measurements()
    print(json.dumps(report, indent=1, sort_keys=True))
