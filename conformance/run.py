"""rsi.conformance/1 runner. Drives implementations only through the CLI boundary.

    python3 -I conformance/run.py [--impl go|python|all] [--json OUT]

Builds the Go CLI offline (GOTOOLCHAIN=local GOPROXY=off, standard library only) into a temporary
directory, twice: the default build and a `rsifault` build used only for synthetic fault injection.
Runs the static corpus (v1/cases.json), then dynamic scenarios. Linux/Unix only. Synthetic data only.
"""

import base64
import fcntl
import json
import os
import random
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

sys.dont_write_bytecode = True  # keep imported oracle/runner directories clean

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
CASES = json.loads((HERE / "v1" / "cases.json").read_text(encoding="ascii"))["cases"]
GO_ENV = {"GOTOOLCHAIN": "local", "GOPROXY": "off", "GOFLAGS": "-mod=mod", "CGO_ENABLED": "0"}


def build_go(out):
    env = dict(os.environ, **GO_ENV)
    bins = {}
    for name, tags in (("rsi", []), ("rsi-fault", ["-tags", "rsifault"])):
        path = out / name
        subprocess.run(["go", "build", "-trimpath", *tags, "-o", str(path), "./cmd/rsi"], cwd=REPO / "rsi",
                       env=env, check=True)
        bins[name] = [str(path)]
    return bins


def write(path, data, mode=0o600):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, mode)
    with os.fdopen(fd, "wb") as f:
        f.write(data if isinstance(data, bytes) else data.encode("ascii"))


def call(cmd, argv, stdin=b"", env=None, timeout=120):
    p = subprocess.run(cmd + argv, input=stdin, capture_output=True, timeout=timeout,
                       env=dict(os.environ, **(env or {})))
    return p.returncode, p.stdout, p.stderr


def error_line(stderr):
    lines = stderr.decode("ascii", "replace").strip().splitlines()
    return lines[-1] if lines else ""


# ----------------------------------------------------------------- static corpus

def static(cmd, tmp):
    failures = []
    for case in CASES:
        d = Path(tempfile.mkdtemp(dir=tmp))
        log = d / "log.jsonl"
        if "log" in case:
            write(log, case["log"])
        for name, text in case.get("files", {}).items():
            write(d / name, text)
        for n, step in enumerate(case["steps"]):
            argv = [a.replace("{log}", str(log)).replace("{dir}", str(d)) for a in step["argv"]]
            stdin = base64.b64decode(step["stdin_b64"]) if "stdin_b64" in step else step.get("stdin", "").encode()
            code, out, err = call(cmd, argv, stdin)
            exp, where = step["expect"], f"{case['id']}[{n}]"
            if code != exp["exit"]:
                failures.append(f"{where}: exit {code} != {exp['exit']} ({error_line(err)})")
                break
            if "stdout" in exp and out != exp["stdout"].encode():
                failures.append(f"{where}: stdout differs: {out[:200]!r}")
            if "error" in exp and (error_line(err) != "rsi: " + exp["error"] or out):
                failures.append(f"{where}: error {error_line(err)!r} != {exp['error']!r}")
            if "log" in exp and (not log.exists() or log.read_bytes() != exp["log"].encode()):
                failures.append(f"{where}: log bytes differ")
    return len(CASES), failures


# ----------------------------------------------------------------- dynamic scenarios

def main_events():
    case = next(c for c in CASES if c["id"] == "pr-main")
    return case["log"].splitlines(True), case["steps"][0]["expect"]["stdout"].encode()


def scenario_permutation(cmd, tmp):
    """Projection is a function of the event set, not of line order."""
    lines, expected = main_events()
    fails = []
    for seed in range(5):
        order = lines[:]
        random.Random(seed).shuffle(order)
        log = tmp / f"perm{seed}.jsonl"
        code, _, err = call(cmd, ["append", str(log)], "".join(order).encode())
        out = call(cmd, ["project", str(log)])[1]
        if code != 0 or out != expected:
            fails.append(f"seed {seed}: exit {code} {error_line(err)}; projection equal={out == expected}")
    return fails


def scenario_interop(impls, tmp):
    """Logs written by one implementation are byte-identical and readable by the other."""
    lines, expected = main_events()
    fails, logs = [], {}
    for name, cmd in impls.items():
        log = tmp / f"interop-{name}.jsonl"
        call(cmd, ["append", str(log)], "".join(lines[:7]).encode())
        call(cmd, ["append", str(log)], "".join(lines[7:]).encode())
        logs[name] = log
    blobs = {n: p.read_bytes() for n, p in logs.items()}
    if len(set(blobs.values())) != 1:
        fails.append("log bytes differ between implementations")
    for writer, log in logs.items():
        for reader, cmd in impls.items():
            for sub in ("project", "report"):
                code, out, _ = call(cmd, [sub, str(log)])
                if code != 0 or (sub == "project" and out != expected):
                    fails.append(f"{reader} {sub} of {writer}-written log: exit {code}")
    return fails


def decl(eid, task, cls="own"):
    return ('{"actor_role":"coordinator","attempt":1,"event_id":"%s","experiment_id":"x1","payload":{"arm":"control",'
            '"task_class":"%s"},"schema":"rsi.event/1","task_id":"%s","ts":"2026-11-30T12:00:00Z",'
            '"type":"task.declared"}\n' % (eid, cls, task))


def scenario_concurrency(cmds, tmp, label, workers=8, own=30, shared=10):
    """Many processes append single events at once, including identical shared events."""
    log = tmp / f"conc-{label}.jsonl"
    codes, lock = [], threading.Lock()

    def worker(w):
        cmd = cmds[w % len(cmds)]
        for i in range(own):
            items = [decl(f"w{w}e{i}", f"w{w}t{i}")] + ([decl(f"sh{i}", f"s{i}", "shared")] if i < shared else [])
            for item in items:
                code = call(cmd, ["append", str(log)], item.encode(), env={"RSI_LOCK_TIMEOUT_MS": "30000"})[0]
                with lock:
                    codes.append(code)

    threads = [threading.Thread(target=worker, args=(w,)) for w in range(workers)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    fails = []
    if set(codes) != {0}:
        fails.append(f"non-zero exits: {sorted(set(codes))}")
    expected = workers * own + shared
    lines = log.read_bytes().splitlines()
    if len(lines) != expected:
        fails.append(f"{len(lines)} lines != {expected} unique events")
    for cmd in cmds:  # every implementation independently re-validates every line
        code, out, _ = call(cmd, ["project", str(log)])
        if code != 0 or json.loads(out)["events"] != expected:
            fails.append(f"reader exit {code}")
    return fails


def scenario_lock_timeout(cmd, tmp):
    log = tmp / "locked.jsonl"
    write(log, decl("e0", "t0"))
    before = log.read_bytes()
    fails = []
    with open(log, "rb") as held:
        fcntl.flock(held, fcntl.LOCK_EX)
        for argv, stdin in ((["append", str(log)], decl("e1", "t1").encode()), (["project", str(log)], b"")):
            start = time.monotonic()
            code, out, err = call(cmd, argv, stdin, env={"RSI_LOCK_TIMEOUT_MS": "200"})
            if (code, error_line(err)) != (4, "rsi: E_LOCK") or out or time.monotonic() - start > 5:
                fails.append(f"{argv[0]} under held lock: exit {code} {error_line(err)}")
    if log.read_bytes() != before:
        fails.append("log changed while locked")
    return fails


def scenario_unsafe_log(cmd, tmp):
    fails = []
    real = tmp / "real.jsonl"
    write(real, decl("e0", "t0"))
    link = tmp / "link.jsonl"
    os.symlink(real, link)
    wide = tmp / "wide.jsonl"
    write(wide, decl("e0", "t0"), mode=0o644)
    os.chmod(wide, 0o644)
    for label, path in (("symlink", link), ("mode 0644", wide)):
        for argv, stdin in ((["append", str(path)], decl("e1", "t1").encode()), (["project", str(path)], b"")):
            code, _, err = call(cmd, argv, stdin)
            if (code, error_line(err)) != (74, "rsi: E_UNSAFE_LOG"):
                fails.append(f"{label} {argv[0]}: exit {code} {error_line(err)}")
    if real.read_bytes() != decl("e0", "t0").encode() or wide.read_bytes() != decl("e0", "t0").encode():
        fails.append("unsafe target modified")
    return fails


def scenario_limits(cmd, tmp):
    fails = []
    log = tmp / "limits.jsonl"
    batch = "".join(decl(f"b{i}", f"t{i}") for i in range(1001)).encode()
    for label, stdin in (("1001 events", batch), ("4 MiB + 1", b"x" * (4 * 1024 * 1024 + 1))):
        code, _, err = call(cmd, ["append", str(log)], stdin)
        if (code, error_line(err)) != (2, "rsi: E_TOO_LARGE"):
            fails.append(f"{label}: exit {code} {error_line(err)}")
    if log.exists():
        fails.append("rejected input created a log")
    code, out, _ = call(cmd, ["append", str(log)], batch[: batch.index(b'"b1000"')].rsplit(b"\n", 1)[0] + b"\n")
    if out != b"appended 1000 duplicate 0\n":
        fails.append(f"1000-event batch: exit {code}")
    return fails


def scenario_overflow(cmd, tmp):
    """Exact integer sums; overflow past 2^63-1 is an explicit error, never wraparound or rounding."""
    log = tmp / "overflow.jsonl"
    use = ('{"actor_role":"evaluator","attempt":1,"event_id":"u%d","experiment_id":"x1","payload":{"cost_usd":0,'
           '"source":"host","tokens":9007199254740991,"wall_s":0},"schema":"rsi.event/1","task_id":"t0",'
           '"ts":"2026-11-30T12:00:00Z","type":"usage.reported"}\n')
    first = decl("d0", "t0") + "".join(use % i for i in range(999))
    second = "".join(use % i for i in range(999, 1025))
    fails = []
    if call(cmd, ["append", str(log)], first.encode())[0] != 0:
        fails.append("first batch rejected")
    before = log.read_bytes()
    code, _, err = call(cmd, ["append", str(log)], second.encode())
    if (code, error_line(err)) != (2, "rsi: E_RANGE") or log.read_bytes() != before:
        fails.append(f"overflow batch: exit {code} {error_line(err)}")
    return fails


def scenario_oracle(cmd, tmp):
    """Semantic agreement with the unchanged R002 prototype on events both contracts accept."""
    sys.path.insert(0, str(REPO / "research" / "prototypes" / "evidence"))
    import rsi_evidence as oracle  # noqa: E402
    lines, _ = main_events()
    lines = [x for x in lines if '"task_id":"t9"' not in x]  # R002 rejects recall-only undeclared tasks
    events = [oracle.validate(json.loads(x)) for x in lines]
    want = oracle.project(events)
    log = tmp / "oracle.jsonl"
    call(cmd, ["append", str(log)], "".join(lines).encode())
    got = json.loads(call(cmd, ["project", str(log)])[1])["tasks"]
    fails = []
    if set(got) != set(want):
        fails.append("task sets differ")
    for key, w in want.items():
        g, u = got[key], w["usage"] or {}
        for field in ("arm", "task_class", "final", "first_pass", "rework", "newly_broken"):
            if g[field] != w[field]:
                fails.append(f"{key}.{field}: {g[field]!r} != oracle {w[field]!r}")
        if g["recalls"] != len(w["recalls"]):
            fails.append(f"{key}.recalls")
        for field in ("tokens", "cost_usd", "wall_s"):
            mine, theirs = g[field], u.get(field)
            same = mine == theirs or (isinstance(mine, (int, float)) and isinstance(theirs, (int, float))
                                      and abs(mine - theirs) < 1e-9)
            if not same:
                fails.append(f"{key}.{field}: {mine!r} != oracle {theirs!r}")
    return fails


def scenario_fault(cmd, fault_cmd, tmp):
    """Genuine interrupted writes: the real append path writes N bytes of the batch, then SIGKILLs itself."""
    lines, _ = main_events()
    base, batch = "".join(lines[:2]).encode(), "".join(lines[2:5]).encode()
    ends = [i + 1 for i, b in enumerate(batch) if b == 0x0A]
    fails, info = [], {}
    for n in (0, 7, ends[0], ends[0] + 9, ends[2] - 1):
        log = tmp / f"fault{n}.jsonl"
        write(log, base)
        code = call(fault_cmd, ["append", str(log)], batch, env={"RSI_FAULT": f"partial:{n}"})[0]
        complete = sum(e <= n for e in ends)
        torn = n not in [0] + ends
        if code != -9 or log.read_bytes() != base + batch[:n]:
            fails.append(f"partial:{n}: exit {code}; on-disk prefix mismatch")
            continue
        p = json.loads(call(cmd, ["project", str(log)])[1] or b"{}")
        if (p.get("events"), p.get("torn_tail")) != (2 + complete, torn):
            fails.append(f"partial:{n}: project saw {p.get('events')} events torn={p.get('torn_tail')}")
        out = call(cmd, ["append", str(log)], batch)[1]
        if out != f"appended {3 - complete} duplicate {complete}\n".encode() or log.read_bytes() != base + batch:
            fails.append(f"partial:{n}: retry gave {out!r}")
        info[f"partial:{n}"] = {"complete_lines": complete, "torn_tail": torn}
    for point, expect_log, retry in (("after_lock", base, "appended 3 duplicate 0\n"),
                                     ("after_write", base + batch, "appended 0 duplicate 3\n")):
        log = tmp / f"{point}.jsonl"
        write(log, base)
        code = call(fault_cmd, ["append", str(log)], batch, env={"RSI_FAULT": point})[0]
        if log.read_bytes() != expect_log:
            fails.append(f"{point}: on-disk state before retry is wrong")
        start = time.monotonic()
        out = call(cmd, ["append", str(log)], batch, env={"RSI_LOCK_TIMEOUT_MS": "1000"})[1]
        if code != -9 or out != retry.encode() or log.read_bytes() != base + batch or time.monotonic() - start > 1:
            fails.append(f"{point}: exit {code}, retry {out!r}")
        info[point] = {"killed": code == -9, "log_before_retry": "unchanged" if expect_log == base else "full batch"}
    return fails, info


def scenario_external_kill(cmd, tmp, trials=10):
    """External SIGKILL at random times during a large append, then recover by retrying."""
    base = "".join(decl(f"b{i}", f"bt{i}") for i in range(5000)).encode()
    batch = "".join(decl(f"n{i}", f"nt{i}") for i in range(1000)).encode()
    probe = tmp / "kill-probe.jsonl"
    write(probe, base)
    start = time.monotonic()
    call(cmd, ["append", str(probe)], batch)
    duration = time.monotonic() - start
    rng = random.Random(42)
    states, fails = {}, []
    for t in range(trials):
        log = tmp / f"kill{t}.jsonl"
        write(log, base)
        p = subprocess.Popen(cmd + ["append", str(log)], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL)
        p.stdin.write(batch)
        p.stdin.close()
        time.sleep(rng.uniform(0, duration * 1.2))
        p.kill()
        p.wait()
        data = log.read_bytes()
        state = ("unchanged" if data == base else "complete" if data == base + batch
                 else "prefix-torn" if not data.endswith(b"\n") else "prefix-whole-lines")
        states[state] = states.get(state, 0) + 1
        code = call(cmd, ["append", str(log)], batch)[0]
        if code != 0 or log.read_bytes() != base + batch:
            fails.append(f"trial {t} ({state}): recovery failed, exit {code}")
    return fails, {"append_seconds": round(duration, 3), "states": states}


# ----------------------------------------------------------------- main

def main(argv):
    which = argv[argv.index("--impl") + 1] if "--impl" in argv else "all"
    tmp = Path(tempfile.mkdtemp(prefix="rsi-conf-"))
    try:
        impls, fault = {}, None
        if which in ("go", "all"):
            bins = build_go(tmp)
            impls["go"], fault = bins["rsi"], bins["rsi-fault"]
        if which in ("python", "all"):
            impls["python"] = [sys.executable, "-I", str(HERE / "reference" / "rsi_ref.py")]
        results = {"toolchain": {"python": sys.version.split()[0],
                                 "go": subprocess.run(["go", "version"], capture_output=True, text=True,
                                                      env=dict(os.environ, **GO_ENV)).stdout.strip()},
                   "impls": {}}
        total_fail = 0
        for name, cmd in impls.items():
            r = {}
            n, fails = static(cmd, tmp)
            r["static"] = {"cases": n, "failures": fails}
            work = Path(tempfile.mkdtemp(dir=tmp))
            dyn = {
                "permutation": scenario_permutation(cmd, work),
                "concurrency": scenario_concurrency([cmd], work, name),
                "lock_timeout": scenario_lock_timeout(cmd, work),
                "unsafe_log": scenario_unsafe_log(cmd, work),
                "limits": scenario_limits(cmd, work),
                "overflow": scenario_overflow(cmd, work),
                "r002_oracle": scenario_oracle(cmd, work),
            }
            kill_fails, kill_info = scenario_external_kill(cmd, work)
            dyn["external_sigkill"] = kill_fails
            r["external_sigkill"] = kill_info
            if name == "go":
                dyn["fault_injection"], r["fault_injection"] = scenario_fault(cmd, fault, work)
            r["dynamic"] = dyn
            results["impls"][name] = r
            total_fail += len(fails) + sum(len(v) for v in dyn.values())
        if len(impls) > 1:
            work = Path(tempfile.mkdtemp(dir=tmp))
            results["cross"] = {"interop": scenario_interop(impls, work),
                                "mixed_concurrency": scenario_concurrency(list(impls.values()), work, "mixed")}
            total_fail += sum(len(v) for v in results["cross"].values())
        for name, r in results["impls"].items():
            print(f"{name}: static {r['static']['cases'] - len(r['static']['failures'])}/{r['static']['cases']}")
            for f in r["static"]["failures"]:
                print("   FAIL", f)
            for scen, fails in r["dynamic"].items():
                print(f"{name}: {scen} {'ok' if not fails else 'FAIL'}")
                for f in fails:
                    print("   FAIL", f)
            print(f"{name}: external SIGKILL outcome states {r['external_sigkill']['states']}")
        for scen, fails in results.get("cross", {}).items():
            print(f"cross: {scen} {'ok' if not fails else 'FAIL'}")
            for f in fails:
                print("   FAIL", f)
        print(f"TOTAL failures: {total_fail}")
        if "--json" in argv:
            Path(argv[argv.index("--json") + 1]).write_text(json.dumps(results, indent=1, sort_keys=True) + "\n")
        return 1 if total_fail else 0
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
