// Language-probe CLI, TypeScript on Node (type stripping). Node stdlib only. See ../SPEC.md.
// shortcut: Node has no file-lock API; this uses an O_EXCL lockfile with no stale-lock recovery.
import * as fs from "node:fs";

type Json = null | boolean | number | string | Json[] | { [k: string]: Json };
type Ev = { [k: string]: any };
class Invalid extends Error {}
class Conflict extends Error {}

const ID = /^[a-z0-9][a-z0-9._-]{0,63}$/;
const TAG = /^[a-z][a-z0-9-]{0,30}$/;
const TS = /^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(\.[0-9]{1,6})?Z$/;
const ENVELOPE = ["actor_role", "attempt", "event_id", "experiment_id", "payload", "schema", "task_id", "ts", "type"];
const ROLES = ["author", "reviewer", "coordinator", "evaluator", "system"];
const DECISIONS = ["accepted", "rejected", "inconclusive", "blocked"];
const SOURCES = ["host", "self_report", "estimate"];
const USAGE = ["cost_usd", "tokens", "wall_s"] as const;
const REQUIRED: Record<string, string[]> = {
  "task.declared": ["arm", "task_class"],
  "decision.recorded": ["decision"],
  "usage.reported": ["cost_usd", "source", "tokens", "wall_s"],
};

function parse(text: string): Ev {
  let attemptLiteral: string | undefined;
  // JSON.parse cannot tell 1 from 1.0; the reviver's source text (V8 JSON.parse source access) can.
  const v = JSON.parse(text, function (this: any, k, val, ctx?: { source?: string }) {
    if (k === "attempt" && this && typeof this === "object" && "schema" in this) attemptLiteral = ctx?.source;
    return val;
  });
  if (!v || typeof v !== "object" || Array.isArray(v)) throw new Invalid();
  if (!(attemptLiteral && /^[1-9][0-9]?$/.test(attemptLiteral))) throw new Invalid();
  return validate(v);
}

const str = (v: unknown, re: RegExp) => typeof v === "string" && re.test(v);
const nonneg = (v: unknown) => v === "unknown" || (typeof v === "number" && Number.isFinite(v) && v >= 0);

function validate(e: Ev): Ev {
  const keys = Object.keys(e);
  const p = e.payload;
  const req = REQUIRED[e.type];
  const ok = keys.length === 9 && ENVELOPE.every((k) => k in e) && e.schema === "rsi.event/1"
    && ["event_id", "experiment_id", "task_id"].every((k) => str(e[k], ID))
    && Number.isInteger(e.attempt) && e.attempt >= 1 && e.attempt <= 99
    && ROLES.includes(e.actor_role) && str(e.ts, TS)
    && p && typeof p === "object" && !Array.isArray(p) && req !== undefined
    && req.every((k) => k in p) && Object.keys(p).every((k) => req.includes(k) || k.startsWith("x_"));
  if (!ok) throw new Invalid();
  const fine = e.type === "task.declared" ? str(p.arm, ID) && str(p.task_class, TAG)
    : e.type === "decision.recorded" ? DECISIONS.includes(p.decision)
    : USAGE.every((k) => nonneg(p[k])) && SOURCES.includes(p.source);
  if (!fine) throw new Invalid();
  return e;
}

function quote(s: string): string {
  let out = '"';
  for (let i = 0; i < s.length; i++) {
    const c = s.charCodeAt(i), ch = s[i];
    if (ch === '"') out += '\\"';
    else if (ch === "\\") out += "\\\\";
    else if (ch === "\n") out += "\\n";
    else if (ch === "\r") out += "\\r";
    else if (ch === "\t") out += "\\t";
    else if (ch === "\b") out += "\\b";
    else if (ch === "\f") out += "\\f";
    else if (c < 0x20 || c > 0x7e) out += "\\u" + c.toString(16).padStart(4, "0");
    else out += ch;
  }
  return out + '"';
}

function canon(v: Json): string {
  if (v === null) return "null";
  if (Array.isArray(v)) return "[" + v.map(canon).join(",") + "]";
  if (typeof v === "object") return "{" + Object.keys(v).sort().map((k) => quote(k) + ":" + canon(v[k])).join(",") + "}";
  if (typeof v === "string") return quote(v);
  return String(v); // ECMAScript Number formatting is the canonical rule
}

function readLog(data: Buffer): [Ev[], boolean] {
  const lines = data.toString("utf8").split("\n");
  const torn = lines[lines.length - 1] !== "";
  const seen = new Map<string, string>();
  const events: Ev[] = [];
  for (const raw of lines.slice(0, -1)) {
    const e = parse(raw);
    const c = canon(e);
    const old = seen.get(e.event_id);
    if (old !== undefined) {
      if (old !== c) throw new Conflict();
      continue;
    }
    seen.set(e.event_id, c);
    events.push(e);
  }
  return [events, torn];
}

function sleep(ms: number) {
  Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, ms);
}

function withLock<T>(path: string, fn: () => T): T {
  const lock = path + ".lock";
  const deadline = Date.now() + 10_000;
  for (;;) {
    try {
      fs.closeSync(fs.openSync(lock, "wx", 0o600));
      break;
    } catch (err: any) {
      if (err.code !== "EEXIST") throw err;
      if (Date.now() > deadline) throw Object.assign(new Error("lock timeout"), { lockTimeout: true });
      sleep(2);
    }
  }
  try {
    return fn();
  } finally {
    fs.unlinkSync(lock);
  }
}

function append(path: string, e: Ev): string {
  return withLock(path, () => {
    const fd = fs.openSync(path, fs.constants.O_RDWR | fs.constants.O_CREAT, 0o600);
    try {
      const data = fs.readFileSync(fd);
      const [events, torn] = readLog(data);
      const text = canon(e);
      for (const old of events) {
        if (old.event_id === e.event_id) {
          if (canon(old) !== text) throw new Conflict();
          return "duplicate";
        }
      }
      let end = data.length;
      if (torn) {
        end = data.lastIndexOf(0x0a) + 1;
        fs.ftruncateSync(fd, end);
      }
      fs.writeSync(fd, text + "\n", end);
      fs.fsyncSync(fd);
      return "appended";
    } finally {
      fs.closeSync(fd);
    }
  });
}

function project(events: Ev[], torn: boolean): Json {
  const tasks = new Map<string, { arm: any; cls: any; dec: Map<number, string>; usage: any }>();
  for (const e of events) {
    let t = tasks.get(e.task_id);
    if (!t) tasks.set(e.task_id, (t = { arm: null, cls: null, dec: new Map(), usage: null }));
    const p = e.payload;
    if (e.type === "task.declared") {
      if (t.arm !== null && t.arm !== p.arm) throw new Invalid();
      t.arm = p.arm;
      t.cls = p.task_class;
    } else if (e.type === "decision.recorded") t.dec.set(e.attempt, p.decision);
    else {
      t.usage ??= { cost_usd: 0, tokens: 0, wall_s: 0 };
      for (const k of USAGE) t.usage[k] = t.usage[k] === "unknown" || p[k] === "unknown" ? "unknown" : t.usage[k] + p[k];
    }
  }
  const cov: any = {};
  for (const k of USAGE) cov[k] = { missing: 0, numeric: 0, unknown: 0 };
  const out: any = {};
  for (const [id, t] of tasks) {
    if (t.arm === null) throw new Invalid();
    const n = t.dec.size;
    const row: any = { arm: t.arm, task_class: t.cls, attempts_decided: n,
      final: n ? t.dec.get(Math.max(...t.dec.keys())) : null, first_pass: t.dec.get(1) === "accepted",
      rework: Math.max(n - 1, 0) };
    for (const k of USAGE) {
      const v = t.usage === null ? null : t.usage[k];
      row[k] = v;
      cov[k][v === null ? "missing" : v === "unknown" ? "unknown" : "numeric"]++;
    }
    out[id] = row;
  }
  return { coverage: cov, events: events.length, tasks: out, torn_tail: torn };
}

function main(a: string[]): number {
  try {
    if (a[2] === "version") console.log("ts-node");
    else if (a[2] === "append") console.log(append(a[3], parse(a[4])));
    else if (a[2] === "bulk") {
      let n = 0;
      for (const line of fs.readFileSync(a[4], "utf8").split("\n")) if (line) n += +(append(a[3], parse(line)) === "appended");
      console.log(n);
    } else if (a[2] === "project") console.log(canon(project(...readLog(fs.readFileSync(a[3])))));
    else return 2;
    return 0;
  } catch (err: any) {
    if (err instanceof Conflict) { console.error("conflict"); return 3; }
    if (err?.lockTimeout) { console.error("lock timeout"); return 4; }
    console.error("invalid");
    return 2;
  }
}

process.exitCode = main(process.argv);
