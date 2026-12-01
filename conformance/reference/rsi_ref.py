"""Python reference implementation of conformance/CONTRACT.md (rsi.event/1, rsi.conformance/1).

Reference oracle for N-version comparison only, not a production core: the Go CLI in rsi/ is the
selected implementation. Standard library only, Linux/Unix (fcntl). Implements the same CLI so the
language-neutral runner can drive both. Never echoes input text in diagnostics.
"""

import fcntl
import json
import os
import re
import sys
import time

SCHEMA = "rsi.event/1"
MAX_INT = 2**53 - 1
MAX_SUM = 2**63 - 1
MAX_LINE, MAX_INPUT, MAX_BATCH, MAX_LOG = 16 << 10, 4 << 20, 1000, 256 << 20

ID = re.compile(r"[a-z0-9][a-z0-9._-]{0,63}")
CLASS = re.compile(r"[a-z][a-z0-9-]{0,30}")
EXT_KEY = re.compile(r"x_[a-z0-9_]{1,30}")
TOKEN = re.compile(r"[a-z0-9][a-z0-9_.:-]{0,127}")
INT = re.compile(r"0|[1-9][0-9]{0,15}")
DEC = re.compile(r"(0|[1-9][0-9]{0,8})(\.[0-9]{1,6})?")
TS = re.compile(r"([0-9]{4})-([0-9]{2})-([0-9]{2})T([0-9]{2}):([0-9]{2}):([0-9]{2})(\.[0-9]{0,5}[1-9])?Z")

ENVELOPE = ("schema", "event_id", "type", "ts", "experiment_id", "task_id", "attempt", "actor_role", "payload")
ROLES = {"author", "reviewer", "coordinator", "evaluator", "system"}
DECISIONS = ("accepted", "rejected", "inconclusive", "blocked")
TYPES = ("task.declared", "recall.resolved", "check.recorded", "decision.recorded", "usage.reported",
         "outcome.linked")
DECISION_POINTS = {"baseline.pin", "evaluator.change", "evidence.reuse", "baseline.advance", "cache.reuse",
                   "perf.measure"}
DISPOSITIONS = {"selected", "no_match", "missing_context", "conflict", "out_of_domain", "invalid_input"}
USAGE = ("cost_usd", "tokens", "wall_s")
EXIT = {"E_CONFLICT": 3, "E_LOCK": 4, "E_CORRUPT": 5, "E_USAGE": 64, "E_IO": 74, "E_UNSAFE_LOG": 74,
        "E_PLATFORM": 74}


class Fail(Exception):
    def __init__(self, code, detail=""):
        super().__init__(code)
        self.code, self.detail = code, detail


class Num(str):
    """A JSON number kept as its literal text."""


# ------------------------------------------------------------------ JSON

def parse(raw):
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        raise Fail("E_PARSE") from None
    dup = []

    def pairs(items):
        keys = [k for k, _ in items]
        if len(set(keys)) != len(keys):
            dup.append(True)
        return dict(items)

    def constant(_):
        raise ValueError("constant")

    try:
        value = json.loads(text, object_pairs_hook=pairs, parse_int=Num, parse_float=Num,
                           parse_constant=constant)
    except (ValueError, RecursionError):
        raise Fail("E_PARSE") from None
    if not well_formed(value, 1):
        raise Fail("E_PARSE")
    if dup:
        raise Fail("E_DUP_KEY")
    return value


def well_formed(value, depth):
    """Depth limit and no lone surrogates anywhere (keys included)."""
    if isinstance(value, (dict, list)) and depth > 16:
        return False
    strings = list(value) if isinstance(value, dict) else [value] if isinstance(value, str) else []
    for s in strings:
        if not isinstance(s, Num):
            try:
                s.encode("utf-8")
            except UnicodeEncodeError:
                return False
    children = value.values() if isinstance(value, dict) else value if isinstance(value, list) else []
    return all(well_formed(child, depth + 1) for child in children)


def canon(value):
    if value is None:
        return "null"
    if value is True:
        return "true"
    if value is False:
        return "false"
    if isinstance(value, Num):
        return str(value)
    if isinstance(value, int):
        return str(value)
    if isinstance(value, str):
        assert all(0x20 <= ord(c) <= 0x7E and c not in '"\\' for c in value), "unvalidated string"
        return '"' + value + '"'
    if isinstance(value, list):
        return "[" + ",".join(canon(v) for v in value) + "]"
    return "{" + ",".join(canon(k) + ":" + canon(value[k]) for k in sorted(value)) + "}"


# ------------------------------------------------------------------ validation

def is_str(v, pattern=None):
    return isinstance(v, str) and not isinstance(v, Num) and (pattern is None or pattern.fullmatch(v))


def int_of(v):
    if isinstance(v, Num) and INT.fullmatch(v) and int(v) <= MAX_INT:
        return int(v)
    return None


def dec_ok(v):
    return v == "unknown" if not isinstance(v, Num) else bool(DEC.fullmatch(v))


def dec_canon(v):
    if isinstance(v, Num) and "." in v:
        return Num(v.rstrip("0").rstrip("."))
    return v


def micro(lit):
    whole, _, frac = lit.partition(".")
    return int(whole) * 1_000_000 + int((frac + "000000")[:6])


def fmt_micro(m):
    whole, frac = divmod(m, 1_000_000)
    frac = f"{frac:06d}".rstrip("0")
    return Num(f"{whole}.{frac}" if frac else str(whole))


def ts_ok(v):
    m = is_str(v) and TS.fullmatch(v)
    if not m:
        return False
    y, mo, d, h, mi, s = (int(m.group(i)) for i in range(1, 7))
    leap = y % 4 == 0 and (y % 100 != 0 or y % 400 == 0)
    days = [31, 29 if leap else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
    return y >= 1970 and 1 <= mo <= 12 and 1 <= d <= days[mo - 1] and h <= 23 and mi <= 59 and s <= 59


def evidence_ok(v):
    return (isinstance(v, list) and len(v) <= 16 and all(is_str(x, ID) for x in v)
            and all(a < b for a, b in zip(v, v[1:])))


def enum(values):
    return lambda v: is_str(v) and v in values


PAYLOADS = {
    "task.declared": [("arm", lambda v: is_str(v, ID)), ("task_class", lambda v: is_str(v, CLASS))],
    "recall.resolved": [
        ("decision_point", lambda v: v is None or (is_str(v) and v in DECISION_POINTS)),
        ("disposition", enum(DISPOSITIONS)),
        ("evidence_ids", evidence_ok),
        ("policy", lambda v: is_str(v, ID)), ("corpus", lambda v: is_str(v, ID)),
        ("injected_bytes", lambda v: int_of(v) is not None),
    ],
    "check.recorded": [("check_id", lambda v: is_str(v, ID)), ("revision", lambda v: is_str(v, ID)),
                       ("status", enum({"fixed", "newly_broken", "still_failing", "still_passing"}))],
    "decision.recorded": [("decision", enum(set(DECISIONS)))],
    "usage.reported": [
        ("tokens", lambda v: v == "unknown" if not isinstance(v, Num) else int_of(v) is not None),
        ("cost_usd", dec_ok), ("wall_s", dec_ok),
        ("source", enum({"host", "self_report", "estimate"})),
    ],
    "outcome.linked": [("recall_event", lambda v: is_str(v, ID)), ("result", enum(set(DECISIONS)))],
}


def validate(e):
    """Return (event, canonical text). Checks run in CONTRACT.md §2 order."""
    if not isinstance(e, dict) or "schema" not in e:
        raise Fail("E_ENVELOPE")
    if not is_str(e["schema"]) or e["schema"] != SCHEMA:
        raise Fail("E_SCHEMA")
    if set(e) != set(ENVELOPE):
        raise Fail("E_ENVELOPE")
    attempt = int_of(e["attempt"])
    for key, ok in (("event_id", is_str(e["event_id"], ID)),
                    ("type", is_str(e["type"]) and e["type"] in PAYLOADS),
                    ("ts", ts_ok(e["ts"])),
                    ("experiment_id", is_str(e["experiment_id"], ID)),
                    ("task_id", is_str(e["task_id"], ID)),
                    ("attempt", attempt is not None and 1 <= attempt <= 99),
                    ("actor_role", is_str(e["actor_role"]) and e["actor_role"] in ROLES),
                    ("payload", isinstance(e["payload"], dict))):
        if not ok:
            raise Fail("E_FIELD", key)
    p, spec = e["payload"], PAYLOADS[e["type"]]
    required = [k for k, _ in spec]
    ext = sorted(k for k in p if k not in required)
    if any(k not in p for k in required) or not all(EXT_KEY.fullmatch(k) for k in ext) or len(ext) > 8:
        raise Fail("E_PAYLOAD")
    for key, check in spec:
        if not check(p[key]):
            raise Fail("E_FIELD", "payload." + key)
    for key in ext:
        v = p[key]
        if not (isinstance(v, bool) or int_of(v) is not None or is_str(v, TOKEN)):
            raise Fail("E_FIELD", "payload." + key)
    if e["type"] == "recall.resolved" and (p["disposition"] == "selected") != bool(p["evidence_ids"]):
        raise Fail("E_FIELD", "payload.evidence_ids")
    for key in ("cost_usd", "wall_s"):
        if key in required:
            p[key] = dec_canon(p[key])
    return e, canon(e)


def parse_event(raw):
    if len(raw) > MAX_LINE:
        raise Fail("E_TOO_LARGE")
    return validate(parse(raw))


def parse_batch(data):
    if len(data) > MAX_INPUT:
        raise Fail("E_TOO_LARGE")
    lines = (data[:-1] if data.endswith(b"\n") else data).split(b"\n")
    if len(lines) > MAX_BATCH:
        raise Fail("E_TOO_LARGE")
    return [parse_event(line) for line in lines]


# ------------------------------------------------------------------ log

def read_log(data):
    """Return (unique [(event, canon)], torn, keep)."""
    if len(data) > MAX_LOG:
        raise Fail("E_TOO_LARGE")
    keep = data.rfind(b"\n") + 1
    events, seen = [], {}
    for n, line in enumerate(data[:keep].split(b"\n")[:-1], 1):
        try:
            e, text = parse_event(line)
        except Fail:
            raise Fail("E_CORRUPT", f"line={n}") from None
        if text.encode() != line:
            raise Fail("E_CORRUPT", f"line={n}")
        if e["event_id"] in seen:
            if seen[e["event_id"]] != text:
                raise Fail("E_CONFLICT")
            continue
        seen[e["event_id"]] = text
        events.append((e, text))
    return events, keep < len(data), keep


def open_log(path, write):
    flags = (os.O_RDWR | os.O_CREAT if write else os.O_RDONLY) | os.O_NOFOLLOW
    try:
        fd = os.open(path, flags, 0o600)
    except OSError as err:
        raise Fail("E_UNSAFE_LOG" if err.errno == 40 else "E_IO") from None
    st = os.fstat(fd)
    if not (st.st_mode & 0o170000 == 0o100000) or st.st_mode & 0o077:
        os.close(fd)
        raise Fail("E_UNSAFE_LOG")
    return fd


def lock(fd, exclusive):
    try:
        wait = int(os.environ.get("RSI_LOCK_TIMEOUT_MS", "5000"))
        wait = wait if 0 <= wait <= 60000 else 5000
    except ValueError:
        wait = 5000
    deadline = time.monotonic() + wait / 1000
    while True:
        try:
            fcntl.flock(fd, (fcntl.LOCK_EX if exclusive else fcntl.LOCK_SH) | fcntl.LOCK_NB)
            return
        except BlockingIOError:
            if time.monotonic() > deadline:
                raise Fail("E_LOCK") from None
            time.sleep(0.01)


def read_fd(fd):
    size = os.fstat(fd).st_size
    if size > MAX_LOG:
        raise Fail("E_TOO_LARGE")
    os.lseek(fd, 0, os.SEEK_SET)
    chunks = []
    while chunk := os.read(fd, 1 << 20):
        chunks.append(chunk)
    return b"".join(chunks)


def append(path, batch):
    fd = open_log(path, True)
    try:
        lock(fd, True)
        events, torn, keep = read_log(read_fd(fd))
        known = {e["event_id"]: text for e, text in events}
        fresh, dup = [], 0
        for e, text in batch:
            if e["event_id"] in known:
                if known[e["event_id"]] != text:
                    raise Fail("E_CONFLICT")
                dup += 1
                continue
            known[e["event_id"]] = text
            fresh.append((e, text))
        if not fresh:
            return 0, dup
        project([e for e, _ in events + fresh], False)
        if torn:
            os.ftruncate(fd, keep)
        payload = "".join(text + "\n" for _, text in fresh).encode("ascii")
        written = 0
        while written < len(payload):
            written += os.pwrite(fd, payload[written:], keep + written)
        os.fsync(fd)
        if keep == 0:
            dfd = os.open(os.path.dirname(os.path.abspath(path)), os.O_RDONLY)
            os.fsync(dfd)
            os.close(dfd)
        return len(fresh), dup
    finally:
        os.close(fd)


def load(path):
    fd = open_log(path, False)
    try:
        lock(fd, False)
        events, torn, _ = read_log(read_fd(fd))
        return [e for e, _ in events], torn
    finally:
        os.close(fd)


# ------------------------------------------------------------------ projection and report

def project(events, torn):
    tasks, recalls, outcomes = {}, {}, []
    for e in events:
        t = tasks.setdefault(e["task_id"], {"declared": False, "other": False, "arm": None, "class": None,
                                            "exp": e["experiment_id"], "dec": {}, "broken": 0,
                                            "recalls": 0, "outcomes": 0, "usage": None})
        if t["exp"] != e["experiment_id"]:
            raise Fail("E_TASK_EXPERIMENT")
        p, kind = e["payload"], e["type"]
        t["other"] = t["other"] or kind != "recall.resolved"
        if kind == "task.declared":
            if t["declared"] and (t["arm"], t["class"]) != (p["arm"], p["task_class"]):
                raise Fail("E_TASK_REDECLARED")
            t["declared"], t["arm"], t["class"] = True, p["arm"], p["task_class"]
        elif kind == "decision.recorded":
            if int(e["attempt"]) in t["dec"]:
                raise Fail("E_DECISION_DUP")
            t["dec"][int(e["attempt"])] = p["decision"]
        elif kind == "check.recorded":
            t["broken"] += p["status"] == "newly_broken"
        elif kind == "usage.reported":
            u = t["usage"] = t["usage"] or {k: 0 for k in USAGE}
            for k in USAGE:
                if p[k] == "unknown" or u[k] == "unknown":
                    u[k] = "unknown"
                    continue
                u[k] += int(p[k]) if k == "tokens" else micro(p[k])
                if u[k] > MAX_SUM:
                    raise Fail("E_RANGE")
        elif kind == "recall.resolved":
            t["recalls"] += 1
            recalls[e["event_id"]] = e
        else:
            t["outcomes"] += 1
            outcomes.append(e)
    unlinked = 0
    for key in sorted(tasks):
        if not tasks[key]["declared"]:
            if tasks[key]["other"]:
                raise Fail("E_UNDECLARED_TASK")
            unlinked += tasks.pop(key)["recalls"]
    linked = set()
    for o in sorted(outcomes, key=lambda o: o["event_id"]):
        ref = o["payload"]["recall_event"]
        if ref not in recalls or recalls[ref]["task_id"] != o["task_id"] or ref in linked:
            raise Fail("E_LINK")
        linked.add(ref)
    coverage = {k: {"missing": 0, "numeric": 0, "unknown": 0} for k in USAGE}
    rows = {}
    for key, t in tasks.items():
        dec = t["dec"]
        row = {"arm": t["arm"], "task_class": t["class"], "experiment_id": t["exp"],
               "attempts_decided": len(dec), "final": dec[max(dec)] if dec else None,
               "first_pass": dec.get(1) == "accepted", "rework": max(len(dec) - 1, 0),
               "newly_broken": t["broken"], "recalls": t["recalls"], "outcomes": t["outcomes"]}
        for k in USAGE:
            v = None if t["usage"] is None else t["usage"][k]
            coverage[k]["missing" if v is None else "unknown" if v == "unknown" else "numeric"] += 1
            row[k] = v if v in (None, "unknown") or k == "tokens" else fmt_micro(v)
        rows[key] = row
    return {"schema": "rsi.projection/1", "events": len(events), "torn_tail": torn, "unlinked_recalls": unlinked,
            "coverage": coverage, "tasks": rows}, tasks


def report(events, torn):
    proj, tasks = project(events, torn)
    by_type = {t: 0 for t in TYPES}
    decisions = {d: 0 for d in DECISIONS}
    by_dp, linked, injected = {}, 0, 0
    for e in events:
        by_type[e["type"]] += 1
        p = e["payload"]
        if e["type"] == "decision.recorded":
            decisions[p["decision"]] += 1
        elif e["type"] == "recall.resolved":
            row = by_dp.setdefault(p["decision_point"] or "none", {})
            row[p["disposition"]] = row.get(p["disposition"], 0) + 1
            linked += e["task_id"] in tasks
            injected += int(p["injected_bytes"])
            if injected > MAX_SUM:
                raise Fail("E_RANGE")
    arms = {}
    for t in tasks.values():
        a = arms.setdefault(t["arm"], {k: 0 for k in ("accepted", "decided", "first_pass", "newly_broken_tasks",
                                                      "rework", "tasks")})
        dec = t["dec"]
        a["tasks"] += 1
        a["decided"] += bool(dec)
        a["accepted"] += bool(dec) and dec[max(dec)] == "accepted"
        a["first_pass"] += dec.get(1) == "accepted"
        a["rework"] += max(len(dec) - 1, 0)
        a["newly_broken_tasks"] += t["broken"] > 0
    return {"schema": "rsi.report/1", "claims": "descriptive-only", "torn_tail": torn,
            "events_level": {"total": len(events), "by_type": by_type, "decisions": decisions},
            "task_level": {"total": len(tasks), "by_arm": arms},
            "usage_coverage": proj["coverage"],
            "recall": {"events": by_type["recall.resolved"], "linked": linked,
                       "unlinked": proj["unlinked_recalls"], "outcomes": by_type["outcome.linked"],
                       "injected_bytes": injected, "by_decision_point": by_dp}}


# ------------------------------------------------------------------ legacy import

LEGACY_LABELS = {"selected": "selected", "no_match": "no_match", "no-match": "no_match",
                 "unmapped": "out_of_domain", "missing_context": "missing_context", "conflict": "conflict",
                 "invalid_input": "invalid_input"}
LEGACY_KEYS = {"schema", "receipt", "path", "label", "lesson_ids", "mode", "injected_bytes"}


def legacy_events(data, ts):
    if len(data) > MAX_INPUT:
        raise Fail("E_TOO_LARGE")
    lines = (data[:-1] if data.endswith(b"\n") else data).split(b"\n")
    if len(lines) > MAX_BATCH:
        raise Fail("E_TOO_LARGE")
    out, labels = [], {}
    for line in lines:
        if len(line) > MAX_LINE:
            raise Fail("E_TOO_LARGE")
        r = parse(line)
        if not isinstance(r, dict) or set(r) != LEGACY_KEYS:
            raise Fail("E_LEGACY")
        receipt, injected = int_of(r["receipt"]), int_of(r["injected_bytes"])
        if not is_str(r["schema"]) or r["schema"] != "rsi.legacy-receipt/1":
            raise Fail("E_SCHEMA")
        for key, ok in (("receipt", receipt is not None and 1 <= receipt <= 999999),
                        ("path", is_str(r["path"]) and r["path"] in ("canonical", "cue")),
                        ("label", is_str(r["label"]) and r["label"] in LEGACY_LABELS),
                        ("lesson_ids", evidence_ok(r["lesson_ids"])),
                        ("mode", is_str(r["mode"]) and r["mode"] == "shadow"),
                        ("injected_bytes", injected == 0)):
            if not ok:
                raise Fail("E_LEGACY", key)
        event = {"schema": SCHEMA, "event_id": f"legacy.r{receipt:06d}", "type": "recall.resolved", "ts": ts,
                 "experiment_id": "legacy-v1-2-1-exp", "task_id": "legacy-unlinked", "attempt": Num("1"),
                 "actor_role": "system",
                 "payload": {"decision_point": None, "disposition": LEGACY_LABELS[r["label"]],
                             "evidence_ids": r["lesson_ids"], "policy": "legacy-v1-2-1-exp",
                             "corpus": "legacy-v1-2-1-exp", "injected_bytes": Num("0"),
                             "x_provenance": "legacy-untimed", "x_legacy_label": r["label"],
                             "x_legacy_path": r["path"], "x_legacy_receipt": Num(str(receipt))}}
        out.append(validate(event))
        labels[r["label"]] = labels.get(r["label"], 0) + 1
    return out, labels


# ------------------------------------------------------------------ CLI

def read_stdin():
    data = sys.stdin.buffer.read(MAX_INPUT + 1)
    if len(data) > MAX_INPUT:
        raise Fail("E_TOO_LARGE")
    return data


def main(argv):
    cmd, rest = (argv[0], argv[1:]) if argv else (None, [])
    out = []
    try:
        if cmd == "version" and not rest:
            out.append("rsi 0.1.0-dev (python-reference) rsi.event/1")
        elif cmd == "validate" and not rest:
            out += [text for _, text in parse_batch(read_stdin())]
        elif cmd == "append" and len(rest) == 1:
            n, dup = append(rest[0], parse_batch(read_stdin()))
            out.append(f"appended {n} duplicate {dup}")
        elif cmd in ("project", "report") and len(rest) == 1:
            events, torn = load(rest[0])
            out.append(canon(project(events, torn)[0] if cmd == "project" else report(events, torn)))
        elif cmd == "import-legacy" and len(rest) == 4 and rest[2] == "--ts":
            try:
                with open(rest[1], "rb") as f:
                    data = f.read(MAX_INPUT + 1)
            except OSError:
                raise Fail("E_IO") from None
            batch, labels = legacy_events(data, rest[3])
            n, dup = append(rest[0], batch)
            out.append(canon({"appended": n, "duplicate": dup, "labels": labels}))
        else:
            raise Fail("E_USAGE")
    except Fail as err:
        print(f"rsi: {err.code}" + (f" {err.detail}" if err.detail else ""), file=sys.stderr)
        return EXIT.get(err.code, 2)
    sys.stdout.write("".join(line + "\n" for line in out))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
