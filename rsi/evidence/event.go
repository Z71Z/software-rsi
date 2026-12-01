package evidence

import (
	"regexp"
	"sort"
	"strconv"
	"strings"
)

const (
	Schema   = "rsi.event/1"
	MaxInt   = 9007199254740991 // 2^53-1, exact in every JSON implementation
	MaxExt   = 8
	MaxEvIDs = 16
)

// Error is a controlled diagnostic. Code and Detail never contain caller-supplied text.
type Error struct{ Code, Detail string }

func (e *Error) Error() string {
	if e.Detail == "" {
		return e.Code
	}
	return e.Code + " " + e.Detail
}

func fail(code, detail string) *Error { return &Error{code, detail} }

// ExitCode maps an error code to the CLI exit status defined in CONTRACT.md.
func ExitCode(err error) int {
	e, ok := err.(*Error)
	if !ok {
		return 74
	}
	switch e.Code {
	case "E_CONFLICT":
		return 3
	case "E_LOCK":
		return 4
	case "E_CORRUPT":
		return 5
	case "E_USAGE":
		return 64
	case "E_IO", "E_UNSAFE_LOG", "E_PLATFORM":
		return 74
	}
	return 2
}

var (
	reID   = regexp.MustCompile(`^[a-z0-9][a-z0-9._-]{0,63}$`)
	reTag  = regexp.MustCompile(`^[a-z][a-z0-9-]{0,30}$`)
	reExtK = regexp.MustCompile(`^x_[a-z0-9_]{1,30}$`)
	reTok  = regexp.MustCompile(`^[a-z0-9][a-z0-9_.:-]{0,127}$`)
	reInt  = regexp.MustCompile(`^(0|[1-9][0-9]{0,15})$`)
	reDec  = regexp.MustCompile(`^(0|[1-9][0-9]{0,8})(\.[0-9]{1,6})?$`)
	reTS   = regexp.MustCompile(`^([0-9]{4})-([0-9]{2})-([0-9]{2})T([0-9]{2}):([0-9]{2}):([0-9]{2})(\.[0-9]{0,5}[1-9])?Z$`)
)

var (
	envelope       = []string{"schema", "event_id", "type", "ts", "experiment_id", "task_id", "attempt", "actor_role", "payload"}
	roles          = set("author", "reviewer", "coordinator", "evaluator", "system")
	decisions      = set("accepted", "rejected", "inconclusive", "blocked")
	checkStatus    = set("fixed", "newly_broken", "still_failing", "still_passing")
	dispositions   = set("selected", "no_match", "missing_context", "conflict", "out_of_domain", "invalid_input")
	decisionPoints = set("baseline.pin", "evaluator.change", "evidence.reuse", "baseline.advance", "cache.reuse", "perf.measure")
	sources        = set("host", "self_report", "estimate")
)

// EventTypes in contract order.
var EventTypes = []string{"task.declared", "recall.resolved", "check.recorded", "decision.recorded", "usage.reported", "outcome.linked"}
var Decisions = []string{"accepted", "rejected", "inconclusive", "blocked"}
var UsageKeys = []string{"cost_usd", "tokens", "wall_s"}

type field struct {
	name  string
	check func(*Value) bool
}

// Payload fields per type, in the order they are validated.
var payloads = map[string][]field{
	"task.declared": {{"arm", isID}, {"task_class", is(reTag)}},
	"recall.resolved": {
		{"decision_point", func(v *Value) bool { return v.Kind == KNull || inSet(v, decisionPoints) }},
		{"disposition", enum(dispositions)},
		{"evidence_ids", isEvidenceIDs},
		{"policy", isID}, {"corpus", isID},
		{"injected_bytes", isInt},
	},
	"check.recorded":    {{"check_id", isID}, {"revision", isID}, {"status", enum(checkStatus)}},
	"decision.recorded": {{"decision", enum(decisions)}},
	"usage.reported": {
		{"tokens", func(v *Value) bool { return isUnknown(v) || isInt(v) }},
		{"cost_usd", isDecOrUnknown}, {"wall_s", isDecOrUnknown},
		{"source", enum(sources)},
	},
	"outcome.linked": {{"recall_event", isID}, {"result", enum(decisions)}},
}

// Event is a validated event. Canon is its canonical line without the trailing newline.
type Event struct {
	ID, Type, TS, Experiment, Task string
	Attempt                        int
	Payload                        Value
	Canon                          []byte
}

func (e *Event) P(key string) Value { v, _ := e.Payload.Get(key); return v }

// Validate checks v against rsi.event/1 in the fixed order of CONTRACT.md and normalizes
// decimal literals. The first failing rule is reported.
func Validate(v Value) (*Event, error) {
	if v.Kind != KObj {
		return nil, fail("E_ENVELOPE", "")
	}
	schema, ok := v.Get("schema")
	if !ok {
		return nil, fail("E_ENVELOPE", "")
	}
	if schema.Kind != KStr || schema.Str != Schema {
		return nil, fail("E_SCHEMA", "")
	}
	if len(v.Obj) != len(envelope) {
		return nil, fail("E_ENVELOPE", "")
	}
	for _, k := range envelope {
		if _, ok := v.Get(k); !ok {
			return nil, fail("E_ENVELOPE", "")
		}
	}
	get := func(k string) *Value {
		for i := range v.Obj {
			if v.Obj[i].Key == k {
				return &v.Obj[i].Val
			}
		}
		return nil
	}
	typ := get("type")
	checks := []field{
		{"event_id", isID},
		{"type", func(x *Value) bool { _, ok := payloads[x.Str]; return x.Kind == KStr && ok }},
		{"ts", isTS},
		{"experiment_id", isID}, {"task_id", isID},
		{"attempt", func(x *Value) bool { n, ok := intOf(x); return ok && n >= 1 && n <= 99 }},
		{"actor_role", enum(roles)},
		{"payload", func(x *Value) bool { return x.Kind == KObj }},
	}
	for _, c := range checks {
		if !c.check(get(c.name)) {
			return nil, fail("E_FIELD", c.name)
		}
	}
	payload := get("payload")
	spec := payloads[typ.Str]
	required := map[string]bool{}
	for _, f := range spec {
		required[f.name] = true
		if _, ok := payload.Get(f.name); !ok {
			return nil, fail("E_PAYLOAD", "")
		}
	}
	var ext []string
	for _, m := range payload.Obj {
		if !required[m.Key] {
			if !reExtK.MatchString(m.Key) {
				return nil, fail("E_PAYLOAD", "")
			}
			ext = append(ext, m.Key)
		}
	}
	if len(ext) > MaxExt {
		return nil, fail("E_PAYLOAD", "")
	}
	sort.Strings(ext)
	pget := func(k string) *Value {
		for i := range payload.Obj {
			if payload.Obj[i].Key == k {
				return &payload.Obj[i].Val
			}
		}
		return nil
	}
	for _, f := range spec {
		if !f.check(pget(f.name)) {
			return nil, fail("E_FIELD", "payload."+f.name)
		}
	}
	for _, k := range ext {
		if !isExtValue(pget(k)) {
			return nil, fail("E_FIELD", "payload."+k)
		}
	}
	if typ.Str == "recall.resolved" && (pget("disposition").Str == "selected") != (len(pget("evidence_ids").Arr) > 0) {
		return nil, fail("E_FIELD", "payload.evidence_ids")
	}
	attempt, _ := intOf(get("attempt"))
	return &Event{
		ID: get("event_id").Str, Type: typ.Str, TS: get("ts").Str,
		Experiment: get("experiment_id").Str, Task: get("task_id").Str, Attempt: int(attempt),
		Payload: *payload, Canon: Canonical(v),
	}, nil
}

// ParseEvent parses and validates one line (without its newline).
func ParseEvent(line []byte) (*Event, error) {
	if len(line) > MaxLine {
		return nil, fail("E_TOO_LARGE", "")
	}
	v, err := Parse(line)
	if err != nil {
		return nil, err
	}
	return Validate(v)
}

func set(xs ...string) map[string]bool {
	m := map[string]bool{}
	for _, x := range xs {
		m[x] = true
	}
	return m
}

func inSet(v *Value, s map[string]bool) bool { return v.Kind == KStr && s[v.Str] }
func enum(s map[string]bool) func(*Value) bool {
	return func(v *Value) bool { return inSet(v, s) }
}
func is(re *regexp.Regexp) func(*Value) bool {
	return func(v *Value) bool { return v.Kind == KStr && re.MatchString(v.Str) }
}

var isID = is(reID)

func isUnknown(v *Value) bool { return v.Kind == KStr && v.Str == "unknown" }

func intOf(v *Value) (int64, bool) {
	if v.Kind != KNum || !reInt.MatchString(v.Str) {
		return 0, false
	}
	n, err := strconv.ParseInt(v.Str, 10, 64)
	return n, err == nil && n <= MaxInt
}

func isInt(v *Value) bool { _, ok := intOf(v); return ok }

// isDecOrUnknown accepts "unknown" or a plain decimal and rewrites it to canonical form
// (trailing fractional zeros and a bare point removed: 15.0 -> 15, 0.250 -> 0.25).
func isDecOrUnknown(v *Value) bool {
	if isUnknown(v) {
		return true
	}
	if v.Kind != KNum || !reDec.MatchString(v.Str) {
		return false
	}
	if strings.Contains(v.Str, ".") {
		v.Str = strings.TrimSuffix(strings.TrimRight(v.Str, "0"), ".")
	}
	return true
}

// Micro returns a canonical decimal literal as an exact count of millionths.
func Micro(lit string) int64 {
	whole, frac, _ := strings.Cut(lit, ".")
	w, _ := strconv.ParseInt(whole, 10, 64)
	f, _ := strconv.ParseInt((frac + "000000")[:6], 10, 64)
	return w*1_000_000 + f
}

// FormatMicro is the inverse of Micro, producing the canonical decimal literal.
func FormatMicro(m int64) string {
	s := strconv.FormatInt(m/1_000_000, 10)
	if frac := strings.TrimRight(strconv.FormatInt(1_000_000+m%1_000_000, 10)[1:], "0"); frac != "" {
		s += "." + frac
	}
	return s
}

func isEvidenceIDs(v *Value) bool {
	if v.Kind != KArr || len(v.Arr) > MaxEvIDs {
		return false
	}
	for i := range v.Arr {
		if !isID(&v.Arr[i]) || (i > 0 && v.Arr[i-1].Str >= v.Arr[i].Str) {
			return false // strictly ascending: one canonical form, no duplicates
		}
	}
	return true
}

func isExtValue(v *Value) bool {
	return v.Kind == KBool || isInt(v) || (v.Kind == KStr && reTok.MatchString(v.Str))
}

func isTS(v *Value) bool {
	if v.Kind != KStr {
		return false
	}
	m := reTS.FindStringSubmatch(v.Str)
	if m == nil {
		return false
	}
	n := make([]int, 7)
	for i := 1; i <= 6; i++ {
		n[i], _ = strconv.Atoi(m[i])
	}
	y, mo, d := n[1], n[2], n[3]
	days := []int{31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31}
	if y%4 == 0 && (y%100 != 0 || y%400 == 0) {
		days[1] = 29
	}
	return y >= 1970 && mo >= 1 && mo <= 12 && d >= 1 && d <= days[mo-1] && n[4] <= 23 && n[5] <= 59 && n[6] <= 59
}
