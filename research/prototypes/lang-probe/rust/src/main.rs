//! Language-probe CLI, Rust implementation. std plus serde_json (offline cache). See ../SPEC.md.
use serde_json::{Map, Value};
use std::collections::{BTreeMap, HashMap};
use std::fs::{File, OpenOptions};
use std::io::{Read, Seek, SeekFrom, Write};
use std::process::exit;

enum Err {
    Invalid,
    Conflict,
}
type R<T> = Result<T, Err>;

const ENVELOPE: [&str; 9] = ["actor_role", "attempt", "event_id", "experiment_id", "payload", "schema", "task_id", "ts", "type"];
const ROLES: [&str; 5] = ["author", "reviewer", "coordinator", "evaluator", "system"];
const DECISIONS: [&str; 4] = ["accepted", "rejected", "inconclusive", "blocked"];
const SOURCES: [&str; 3] = ["host", "self_report", "estimate"];
const USAGE: [&str; 3] = ["cost_usd", "tokens", "wall_s"];

fn id_ok(s: &str) -> bool {
    let b = s.as_bytes();
    !b.is_empty() && b.len() <= 64 && (b[0].is_ascii_lowercase() || b[0].is_ascii_digit())
        && b.iter().all(|c| c.is_ascii_lowercase() || c.is_ascii_digit() || b"._-".contains(c))
}
fn tag_ok(s: &str) -> bool {
    let b = s.as_bytes();
    !b.is_empty() && b.len() <= 31 && b[0].is_ascii_lowercase()
        && b.iter().all(|c| c.is_ascii_lowercase() || c.is_ascii_digit() || *c == b'-')
}
fn ts_ok(s: &str) -> bool {
    let b = s.as_bytes();
    let d = |r: std::ops::Range<usize>| b[r].iter().all(u8::is_ascii_digit);
    if b.len() < 20 || b[b.len() - 1] != b'Z' || !d(0..4) || b[4] != b'-' || !d(5..7) || b[7] != b'-'
        || !d(8..10) || b[10] != b'T' || !d(11..13) || b[13] != b':' || !d(14..16) || b[16] != b':' || !d(17..19)
    {
        return false;
    }
    let frac = &b[19..b.len() - 1];
    frac.is_empty() || (frac[0] == b'.' && (2..=7).contains(&frac.len()) && frac[1..].iter().all(u8::is_ascii_digit))
}
fn s_in(v: Option<&Value>, set: &[&str]) -> bool {
    v.and_then(Value::as_str).is_some_and(|s| set.contains(&s))
}
fn s_ok(v: Option<&Value>, f: fn(&str) -> bool) -> bool {
    v.and_then(Value::as_str).is_some_and(f)
}
fn nonneg(v: Option<&Value>) -> bool {
    match v {
        Some(Value::String(s)) => s == "unknown",
        Some(Value::Number(n)) => n.as_f64().is_some_and(|f| f >= 0.0 && f.is_finite()),
        _ => false,
    }
}

fn validate(v: &Value) -> R<()> {
    let e = v.as_object().ok_or(Err::Invalid)?;
    let ok = e.len() == 9 && ENVELOPE.iter().all(|k| e.contains_key(*k))
        && v["schema"] == "rsi.event/1"
        && ["event_id", "experiment_id", "task_id"].iter().all(|k| s_ok(e.get(*k), id_ok))
        && v["attempt"].as_u64().is_some_and(|a| (1..=99).contains(&a)) // 1.0 parses as f64, not u64
        && s_in(e.get("actor_role"), &ROLES)
        && s_ok(e.get("ts"), ts_ok);
    let p = v["payload"].as_object(); // Value indexing yields Null; Map indexing would panic
    let req: &[&str] = match v["type"].as_str() {
        Some("task.declared") => &["arm", "task_class"],
        Some("decision.recorded") => &["decision"],
        Some("usage.reported") => &["cost_usd", "source", "tokens", "wall_s"],
        _ => return Err(Err::Invalid),
    };
    let p = match (ok, p) {
        (true, Some(p)) => p,
        _ => return Err(Err::Invalid),
    };
    if !req.iter().all(|k| p.contains_key(*k)) || !p.keys().all(|k| req.contains(&k.as_str()) || k.starts_with("x_")) {
        return Err(Err::Invalid);
    }
    let ok = match v["type"].as_str() {
        Some("task.declared") => s_ok(p.get("arm"), id_ok) && s_ok(p.get("task_class"), tag_ok),
        Some("decision.recorded") => s_in(p.get("decision"), &DECISIONS),
        _ => USAGE.iter().all(|k| nonneg(p.get(*k))) && s_in(p.get("source"), &SOURCES),
    };
    if ok { Ok(()) } else { Err(Err::Invalid) }
}

fn jnum(f: f64) -> String {
    if f.fract() == 0.0 && f.abs() < 1e21 { format!("{}", f as i64) } else { format!("{}", f) }
}

fn quote(s: &str, out: &mut String) {
    out.push('"');
    for c in s.chars() {
        match c {
            '"' => out.push_str("\\\""),
            '\\' => out.push_str("\\\\"),
            '\n' => out.push_str("\\n"),
            '\r' => out.push_str("\\r"),
            '\t' => out.push_str("\\t"),
            '\u{8}' => out.push_str("\\b"),
            '\u{c}' => out.push_str("\\f"),
            c if (c as u32) < 0x20 || (c as u32) > 0x7e => {
                let mut buf = [0u16; 2];
                for u in c.encode_utf16(&mut buf) {
                    out.push_str(&format!("\\u{:04x}", u));
                }
            }
            c => out.push(c),
        }
    }
    out.push('"');
}

fn canon(v: &Value, out: &mut String) {
    match v {
        Value::Object(m) => {
            let mut keys: Vec<&String> = m.keys().collect();
            keys.sort();
            out.push('{');
            for (i, k) in keys.iter().enumerate() {
                if i > 0 { out.push(',') }
                quote(k, out);
                out.push(':');
                canon(&m[*k], out);
            }
            out.push('}');
        }
        Value::Array(a) => {
            out.push('[');
            for (i, x) in a.iter().enumerate() {
                if i > 0 { out.push(',') }
                canon(x, out);
            }
            out.push(']');
        }
        Value::Number(n) => match (n.as_i64(), n.as_f64()) {
            (Some(i), _) => out.push_str(&i.to_string()),
            (_, Some(f)) => out.push_str(&jnum(f)),
            _ => out.push_str(&n.to_string()),
        },
        Value::String(s) => quote(s, out),
        Value::Bool(b) => out.push_str(if *b { "true" } else { "false" }),
        Value::Null => out.push_str("null"),
    }
}
fn canonical(v: &Value) -> String {
    let mut s = String::new();
    canon(v, &mut s);
    s
}

fn parse(b: &[u8]) -> R<Value> {
    let v: Value = serde_json::from_slice(b).map_err(|_| Err::Invalid)?;
    validate(&v)?;
    Ok(v)
}

fn read_log(data: &[u8]) -> R<(Vec<Value>, bool)> {
    let lines: Vec<&[u8]> = data.split(|c| *c == b'\n').collect();
    let torn = !lines[lines.len() - 1].is_empty();
    let mut seen: HashMap<String, String> = HashMap::new();
    let mut events = Vec::new();
    for raw in &lines[..lines.len() - 1] {
        let e = parse(raw)?;
        let id = e["event_id"].as_str().unwrap().to_string();
        let c = canonical(&e);
        match seen.get(&id) {
            Some(old) if *old != c => return Err(Err::Conflict),
            Some(_) => continue,
            None => {
                seen.insert(id, c);
                events.push(e);
            }
        }
    }
    Ok((events, torn))
}

fn append(path: &str, e: &Value) -> R<&'static str> {
    let io = |_| Err::Invalid;
    let mut f: File = OpenOptions::new().read(true).write(true).create(true).open(path).map_err(io)?;
    f.lock().map_err(io)?; // std::fs::File::lock, stable since Rust 1.89; released on drop or process death
    let mut data = Vec::new();
    f.read_to_end(&mut data).map_err(io)?;
    let (events, torn) = read_log(&data)?;
    let text = canonical(e);
    for old in &events {
        if old["event_id"] == e["event_id"] {
            return if canonical(old) == text { Ok("duplicate") } else { Err(Err::Conflict) };
        }
    }
    if torn {
        let keep = data.iter().rposition(|c| *c == b'\n').map_or(0, |i| i + 1);
        f.set_len(keep as u64).map_err(io)?;
    }
    f.seek(SeekFrom::End(0)).map_err(io)?;
    f.write_all(format!("{}\n", text).as_bytes()).map_err(io)?;
    f.sync_all().map_err(io)?;
    Ok("appended")
}

fn project(events: &[Value], torn: bool) -> R<Value> {
    struct T { arm: Option<Value>, class: Value, dec: BTreeMap<u64, Value>, usage: Option<Map<String, Value>> }
    let mut tasks: BTreeMap<String, T> = BTreeMap::new();
    for e in events {
        let t = tasks.entry(e["task_id"].as_str().unwrap().to_string())
            .or_insert(T { arm: None, class: Value::Null, dec: BTreeMap::new(), usage: None });
        let p = &e["payload"];
        match e["type"].as_str().unwrap() {
            "task.declared" => {
                if t.arm.as_ref().is_some_and(|a| *a != p["arm"]) { return Err(Err::Invalid) }
                t.arm = Some(p["arm"].clone());
                t.class = p["task_class"].clone();
            }
            "decision.recorded" => { t.dec.insert(e["attempt"].as_u64().unwrap(), p["decision"].clone()); }
            _ => {
                let u = t.usage.get_or_insert_with(|| USAGE.iter().map(|k| (k.to_string(), Value::from(0.0))).collect());
                for k in USAGE {
                    let unknown = u[k] == "unknown" || p[k] == "unknown";
                    u[k] = if unknown { Value::from("unknown") }
                           else { Value::from(u[k].as_f64().unwrap() + p[k].as_f64().unwrap()) };
                }
            }
        }
    }
    let mut cov: Map<String, Value> = Map::new();
    let mut counts: BTreeMap<&str, [i64; 3]> = USAGE.iter().map(|k| (*k, [0; 3])).collect();
    let mut out = Map::new();
    for (id, t) in &tasks {
        let arm = t.arm.clone().ok_or(Err::Invalid)?;
        let n = t.dec.len() as i64;
        let mut row = Map::new();
        row.insert("arm".into(), arm);
        row.insert("task_class".into(), t.class.clone());
        row.insert("attempts_decided".into(), n.into());
        row.insert("final".into(), t.dec.values().next_back().cloned().unwrap_or(Value::Null));
        row.insert("first_pass".into(), (t.dec.get(&1) == Some(&Value::from("accepted"))).into());
        row.insert("rework".into(), (n - 1).max(0).into());
        for k in USAGE {
            let v = t.usage.as_ref().map_or(Value::Null, |u| u[k].clone());
            let slot = if v.is_null() { 0 } else if v == "unknown" { 2 } else { 1 };
            counts.get_mut(k).unwrap()[slot] += 1;
            row.insert(k.into(), v);
        }
        out.insert(id.clone(), row.into());
    }
    for (k, c) in counts {
        cov.insert(k.into(), serde_json::json!({"missing": c[0], "numeric": c[1], "unknown": c[2]}));
    }
    Ok(serde_json::json!({"coverage": cov, "events": events.len(), "tasks": out, "torn_tail": torn}))
}

fn run(a: &[String]) -> R<String> {
    match a.get(1).map(String::as_str) {
        Some("version") => Ok("rust".into()),
        Some("append") if a.len() == 4 => append(&a[2], &parse(a[3].as_bytes())?).map(String::from),
        Some("bulk") if a.len() == 4 => {
            let data = std::fs::read(&a[3]).map_err(|_| Err::Invalid)?;
            let mut n = 0;
            for line in data.split(|c| *c == b'\n').filter(|l| !l.is_empty()) {
                if append(&a[2], &parse(line)?)? == "appended" { n += 1 }
            }
            Ok(n.to_string())
        }
        Some("project") if a.len() == 3 => {
            let data = std::fs::read(&a[2]).map_err(|_| Err::Invalid)?;
            let (events, torn) = read_log(&data)?;
            Ok(canonical(&project(&events, torn)?))
        }
        _ => Err(Err::Invalid),
    }
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    match run(&args) {
        Ok(s) => println!("{}", s),
        Err(Err::Conflict) => { eprintln!("conflict"); exit(3) }
        Err(Err::Invalid) => { eprintln!("invalid"); exit(2) }
    }
}
