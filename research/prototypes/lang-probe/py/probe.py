"""Language-probe CLI, Python implementation. Standard library only. See ../SPEC.md."""

import fcntl
import json
import math
import os
import re
import sys

ID = re.compile(r"[a-z0-9][a-z0-9._-]{0,63}")
TAG = re.compile(r"[a-z][a-z0-9-]{0,30}")
TS = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(\.[0-9]{1,6})?Z")
ENVELOPE = {"schema", "event_id", "type", "ts", "experiment_id", "task_id", "attempt", "actor_role", "payload"}
ROLES = {"author", "reviewer", "coordinator", "evaluator", "system"}
DECISIONS = {"accepted", "rejected", "inconclusive", "blocked"}
USAGE = ("cost_usd", "tokens", "wall_s")


class Invalid(Exception):
    pass


class Conflict(Exception):
    pass


def num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and v >= 0


def validate(e):
    ok = (isinstance(e, dict) and set(e) == ENVELOPE and e["schema"] == "rsi.event/1"
          and all(isinstance(e[k], str) and ID.fullmatch(e[k]) for k in ("event_id", "experiment_id", "task_id"))
          and type(e["attempt"]) is int and 1 <= e["attempt"] <= 99
          and e["actor_role"] in ROLES and isinstance(e["ts"], str) and TS.fullmatch(e["ts"])
          and isinstance(e["payload"], dict))
    if not ok:
        raise Invalid("envelope")
    p, t = e["payload"], e["type"]
    req = {"task.declared": ("arm", "task_class"), "decision.recorded": ("decision",),
           "usage.reported": ("cost_usd", "source", "tokens", "wall_s")}.get(t)
    if req is None or not set(req) <= set(p) or any(k not in req and not k.startswith("x_") for k in p):
        raise Invalid("payload")
    if t == "task.declared":
        ok = isinstance(p["arm"], str) and ID.fullmatch(p["arm"]) and isinstance(p["task_class"], str) \
            and TAG.fullmatch(p["task_class"])
    elif t == "decision.recorded":
        ok = p["decision"] in DECISIONS
    else:
        ok = all(p[k] == "unknown" or num(p[k]) for k in USAGE) and p["source"] in ("host", "self_report", "estimate")
    if not ok:
        raise Invalid("payload")
    return e


def jnum(v):
    # ECMAScript-style: integer-valued numbers print without a fraction.
    if isinstance(v, float) and v.is_integer() and abs(v) < 1e21:
        return str(int(v))
    return json.dumps(v)


def canon(v):
    if isinstance(v, dict):
        return "{" + ",".join(json.dumps(k) + ":" + canon(v[k]) for k in sorted(v)) + "}"
    if isinstance(v, list):
        return "[" + ",".join(canon(x) for x in v) + "]"
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return jnum(v)
    return json.dumps(v, ensure_ascii=True)


def parse(text):
    return json.loads(text, parse_constant=lambda c: (_ for _ in ()).throw(Invalid("constant")))


def read_log(data):
    """Return (events in order, torn_tail). Raises on corrupt complete lines or conflicting duplicates."""
    lines = data.split(b"\n")
    torn = lines[-1] != b""
    seen, events = {}, []
    for raw in lines[:-1]:
        try:
            e = validate(parse(raw.decode("utf-8")))
        except (ValueError, UnicodeDecodeError):
            raise Invalid("corrupt line") from None
        c = canon(e)
        if e["event_id"] in seen:
            if seen[e["event_id"]] != c:
                raise Conflict("conflicting duplicate")
            continue
        seen[e["event_id"]] = c
        events.append(e)
    return events, torn


def append(path, e, text):
    fd = os.open(path, os.O_RDWR | os.O_CREAT, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        size = os.lseek(fd, 0, os.SEEK_END)
        os.lseek(fd, 0, os.SEEK_SET)
        data = b""
        while len(data) < size:
            data += os.read(fd, size - len(data))
        events, torn = read_log(data)
        for old in events:
            if old["event_id"] == e["event_id"]:
                if canon(old) != text:
                    raise Conflict("conflict")
                return "duplicate"
        if torn:
            os.ftruncate(fd, data.rfind(b"\n") + 1)
        os.lseek(fd, 0, os.SEEK_END)
        os.write(fd, (text + "\n").encode("ascii"))
        os.fsync(fd)
        return "appended"
    finally:
        os.close(fd)


def project(events, torn):
    tasks = {}
    for e in events:
        t = tasks.setdefault(e["task_id"], {"arm": None, "task_class": None, "dec": {}, "usage": None})
        p = e["payload"]
        if e["type"] == "task.declared":
            if t["arm"] not in (None, p["arm"]):
                raise Invalid("arm switch")
            t["arm"], t["task_class"] = p["arm"], p["task_class"]
        elif e["type"] == "decision.recorded":
            t["dec"][e["attempt"]] = p["decision"]
        else:
            u = t["usage"] = t["usage"] or {k: 0 for k in USAGE}
            for k in USAGE:
                u[k] = "unknown" if "unknown" in (u[k], p[k]) else u[k] + p[k]
    out, cov = {}, {k: {"missing": 0, "numeric": 0, "unknown": 0} for k in USAGE}
    for key, t in tasks.items():
        if t["arm"] is None:
            raise Invalid("undeclared task")
        row = {"arm": t["arm"], "task_class": t["task_class"], "attempts_decided": len(t["dec"]),
               "final": t["dec"][max(t["dec"])] if t["dec"] else None,
               "first_pass": t["dec"].get(1) == "accepted", "rework": max(len(t["dec"]) - 1, 0)}
        for k in USAGE:
            v = None if t["usage"] is None else t["usage"][k]
            row[k] = v
            cov[k]["missing" if v is None else "unknown" if v == "unknown" else "numeric"] += 1
        out[key] = row
    return {"coverage": cov, "events": len(events), "tasks": out, "torn_tail": torn}


def main(argv):
    try:
        if argv[1] == "version":
            print("python")
        elif argv[1] == "append":
            e = validate(parse(argv[3]))
            print(append(argv[2], e, canon(e)))
        elif argv[1] == "bulk":
            n = 0
            with open(argv[3], encoding="utf-8") as f:
                for line in f:
                    e = validate(parse(line))
                    n += append(argv[2], e, canon(e)) == "appended"
            print(n)
        elif argv[1] == "project":
            with open(argv[2], "rb") as f:
                print(canon(project(*read_log(f.read()))))
        else:
            return 2
        return 0
    except Conflict:
        print("conflict", file=sys.stderr)
        return 3
    except (Invalid, ValueError, UnicodeDecodeError, IndexError):
        print("invalid", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
