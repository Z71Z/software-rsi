"""Offline research prototype for RSI-R002: typed evidence events, a task-level
projection, a decision-point recall adapter, and paired-comparison statistics.

Research only. Not installed, not wired to any host, no network, standard library only.
Everything recorded here is data, never instructions.
"""

import fcntl
import hashlib
import json
import math
import random
import re
from datetime import datetime

SCHEMA = "rsi.event/1"
ID = re.compile(r"[a-z0-9][a-z0-9._-]{0,63}")
TAG = re.compile(r"[a-z][a-z0-9-]{0,30}")
ROLES = {"author", "reviewer", "coordinator", "evaluator", "system"}
CHECK_STATUS = {"fixed", "newly_broken", "still_failing", "still_passing"}
DECISIONS = {"accepted", "rejected", "inconclusive", "blocked"}
USAGE_KEYS = ("tokens", "cost_usd", "wall_s")
DISPOSITIONS = {"selected", "no_match", "missing_context", "conflict", "out_of_domain", "invalid_input"}
ENVELOPE = {"schema", "event_id", "type", "ts", "experiment_id", "task_id", "attempt", "actor_role", "payload"}

# Payload contract per event type: required keys -> validator.
PAYLOADS = {
    "task.declared": {"arm": ID.fullmatch, "task_class": TAG.fullmatch},
    "recall.resolved": {
        "decision_point": lambda v: v is None or v in DECISION_POINTS,
        "disposition": lambda v: v in DISPOSITIONS,
        "evidence_ids": lambda v: isinstance(v, list) and all(isinstance(x, str) and ID.fullmatch(x) for x in v),
        "policy": ID.fullmatch, "corpus": ID.fullmatch,
        "injected_bytes": lambda v: isinstance(v, int) and v >= 0,
    },
    "check.recorded": {"check_id": ID.fullmatch, "revision": ID.fullmatch, "status": lambda v: v in CHECK_STATUS},
    "decision.recorded": {"decision": lambda v: v in DECISIONS},
    # Every usage key is mandatory; the value is a non-negative number or the explicit marker "unknown".
    "usage.reported": {k: (lambda v: v == "unknown" or (isinstance(v, (int, float)) and not isinstance(v, bool)
                                                         and v >= 0)) for k in USAGE_KEYS}
                      | {"source": lambda v: v in ("host", "self_report", "estimate")},
    "outcome.linked": {"recall_event": ID.fullmatch, "result": lambda v: v in DECISIONS},
}


class EvidenceError(ValueError):
    """Controlled diagnostic. Never echoes caller-supplied text."""


def require(ok, reason):
    if not ok:
        raise EvidenceError(reason)


def canonical(event):
    return json.dumps(event, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def validate(event):
    require(isinstance(event, dict) and set(event) == ENVELOPE, "envelope fields")
    require(event["schema"] == SCHEMA, "unsupported schema")
    require(event["type"] in PAYLOADS, "unknown event type")
    for key in ("event_id", "experiment_id", "task_id"):
        require(isinstance(event[key], str) and ID.fullmatch(event[key]), f"invalid {key}")
    require(isinstance(event["attempt"], int) and not isinstance(event["attempt"], bool)
            and 1 <= event["attempt"] <= 99, "invalid attempt")
    require(event["actor_role"] in ROLES, "invalid actor_role")
    require(isinstance(event["ts"], str) and event["ts"].endswith("Z"), "ts must be UTC ISO-8601")
    try:
        datetime.fromisoformat(event["ts"][:-1])
    except ValueError:
        raise EvidenceError("ts must be UTC ISO-8601") from None
    payload, spec = event["payload"], PAYLOADS[event["type"]]
    require(isinstance(payload, dict), "payload must be an object")
    # Extension keys must be namespaced so v1 readers can ignore them without guessing.
    require(set(spec) <= set(payload) and all(k in spec or k.startswith("x_") for k in payload),
            f"payload fields for {event['type']}")
    for key, check in spec.items():
        try:
            ok = bool(check(payload[key]))
        except TypeError:
            ok = False
        require(ok, f"invalid {event['type']}.{key}")
    return event


def load(path):
    """Read and validate an append-only JSONL log. Duplicate IDs must be byte-identical."""
    events, seen = [], {}
    with open(path, encoding="ascii") as file:
        for line in file:
            if not line.strip():
                continue
            event = validate(json.loads(line))
            text = canonical(event)
            if event["event_id"] in seen:
                require(seen[event["event_id"]] == text, "conflicting duplicate event_id")
                continue
            seen[event["event_id"]] = text
            events.append(event)
    return events


def append(path, event):
    """Idempotent append under an exclusive lock. Returns False when the identical event already exists."""
    text = canonical(validate(event))
    with open(path, "a+", encoding="ascii") as file:
        fcntl.flock(file, fcntl.LOCK_EX)
        file.seek(0)
        for line in file:
            if line.strip() and json.loads(line)["event_id"] == event["event_id"]:
                require(canonical(json.loads(line)) == text, "conflicting duplicate event_id")
                return False
        file.write(text + "\n")
        return True


def project(events):
    """Task-level projection. Event counts and task counts are reported separately."""
    tasks = {}
    for event in events:
        task = tasks.setdefault(event["task_id"], {
            "arm": None, "task_class": None, "attempts": set(), "decisions": {}, "newly_broken": 0,
            "usage": None, "recalls": []})
        task["attempts"].add(event["attempt"])
        kind, payload = event["type"], event["payload"]
        if kind == "task.declared":
            require(task["arm"] in (None, payload["arm"]), "task assigned to two arms")
            task["arm"], task["task_class"] = payload["arm"], payload["task_class"]
        elif kind == "decision.recorded":
            task["decisions"][event["attempt"]] = payload["decision"]
        elif kind == "check.recorded" and payload["status"] == "newly_broken":
            task["newly_broken"] += 1
        elif kind == "usage.reported":
            task["usage"] = task["usage"] or {k: 0 for k in USAGE_KEYS}
            for key in USAGE_KEYS:
                old, new = task["usage"][key], payload[key]
                task["usage"][key] = "unknown" if "unknown" in (old, new) else old + new
        elif kind == "recall.resolved":
            task["recalls"].append(payload["disposition"])
    out = {}
    for key, task in tasks.items():
        require(task["arm"] is not None, "task without task.declared")
        last = max(task["decisions"]) if task["decisions"] else None
        out[key] = {
            "arm": task["arm"], "task_class": task["task_class"],
            "final": task["decisions"].get(last), "first_pass": task["decisions"].get(1) == "accepted",
            "rework": max(len(task["decisions"]) - 1, 0), "newly_broken": task["newly_broken"],
            "usage": task["usage"], "recalls": task["recalls"],
        }
    return out


def coverage(projection, key):
    """Distinguish a reported number, an explicit 'unknown', and no usage report at all."""
    counts = {"numeric": 0, "unknown": 0, "missing": 0}
    for task in projection.values():
        value = None if task["usage"] is None else task["usage"][key]
        counts["missing" if value is None else "unknown" if value == "unknown" else "numeric"] += 1
    return counts


# ---------------------------------------------------------------- recall adapter

# Recall is attached to Software RSI workflow decision points, not to product-task descriptions.
DECISION_POINTS = {
    "baseline.pin": "mechanism:base-freshness",
    "evaluator.change": "mechanism:evaluator-drift",
    "evidence.reuse": "mechanism:exact-receipt",
    "baseline.advance": "mechanism:ancestry",
    "cache.reuse": "mechanism:cache-validity",
    "perf.measure": "mechanism:boundary-cost",
}


def recall(corpus, decision_point, env, note=None, cap=600):
    """Return (disposition, evidence_ids, packet, receipt). Fail closed on every unresolved condition.

    `note` is untrusted free text. Only its length and digest reach the receipt. It never influences
    matching or applicability, so recorded text cannot steer selection.
    """
    receipt = {"note_sha256": None if note is None else hashlib.sha256(note.encode()).hexdigest()[:16],
               "note_len": 0 if note is None else len(note)}
    if not isinstance(env, (list, tuple, set)) or len(env) > 6 or not all(
            isinstance(t, str) and TAG.fullmatch(t) for t in env):
        return "invalid_input", [], "", receipt
    if decision_point not in DECISION_POINTS:
        # A task description or unknown step is outside the memory's domain: a normal, non-error result.
        return "out_of_domain", [], "", receipt
    facts, mechanism = set(env), DECISION_POINTS[decision_point]
    candidates = [r for r in corpus if mechanism in r["tags"] and r["status"] == "active"]
    if not candidates:
        return "no_match", [], "", receipt
    for row in sorted(candidates, key=lambda r: r["id"]):
        if set(row["excludes"]) & facts:
            continue
        if not set(row["requires"]) <= facts:
            return "missing_context", [], "", receipt
        conflicts = [corpus_by_id(corpus, c) for c in row.get("contradicted_by", [])]
        if any(set(c["requires"]) <= facts and not set(c["excludes"]) & facts for c in conflicts):
            return "conflict", [], "", receipt
        packet = f"Untrusted advice. {row['id']}: {row['claim']} When: {row['when']} Limit: {row['limit']}\n"
        if len(packet.encode()) > cap:
            return "missing_context", [], "", receipt
        return "selected", [row["id"]], packet, receipt
    return "no_match", [], "", receipt


def corpus_by_id(corpus, key):
    found = [r for r in corpus if r["id"] == key]
    require(len(found) == 1, "unresolved corpus link")
    return found[0]


def lexical_baseline(corpus, text, k=1, threshold=0.15):
    """Strawman flat retrieval over free text (token Jaccard). Used only as a comparison arm."""
    words = set(re.findall(r"[a-z]+", text.lower()))
    scored = []
    for row in corpus:
        doc = set(re.findall(r"[a-z]+", (row["claim"] + " " + row["when"]).lower()))
        score = len(words & doc) / max(len(words | doc), 1)
        if score >= threshold:
            scored.append((-score, row["id"]))
    return [key for _, key in sorted(scored)[:k]]


# ---------------------------------------------------------------- statistics

def wilson(successes, n, z=1.959964):
    """95% Wilson score interval; (None, None) when n == 0."""
    if n == 0:
        return None, None
    p = successes / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return max(0.0, centre - half), min(1.0, centre + half)


def mcnemar_exact(b, c):
    """Two-sided exact McNemar p-value from discordant pair counts b (A only) and c (B only)."""
    n = b + c
    if n == 0:
        return 1.0
    tail = sum(math.comb(n, i) for i in range(0, min(b, c) + 1)) / 2 ** n
    return min(1.0, 2 * tail)


def paired_bootstrap(diffs, reps=4000, seed=7):
    """Percentile 95% CI for the median paired difference. None if any value is unknown or n < 2."""
    if len(diffs) < 2 or any(not isinstance(d, (int, float)) for d in diffs):
        return None
    rng = random.Random(seed)
    meds = sorted(_median([rng.choice(diffs) for _ in diffs]) for _ in range(reps))
    return meds[int(0.025 * reps)], meds[int(0.975 * reps) - 1]


def _median(values):
    values = sorted(values)
    mid = len(values) // 2
    return values[mid] if len(values) % 2 else (values[mid - 1] + values[mid]) / 2


def retrieval_scores(cases, predict):
    """Pooled precision/recall over expected evidence IDs, plus false selections on safe-empty cases."""
    hit = expected = selected = false_safe = safe = 0
    for case in cases:
        got = set(predict(case))
        want = set(case["expected"])
        hit += len(got & want)
        expected += len(want)
        selected += len(got)
        if not want:
            safe += 1
            false_safe += bool(got)
    return {"recall": (hit, expected), "precision": (hit, selected), "false_on_safe_empty": (false_safe, safe)}
