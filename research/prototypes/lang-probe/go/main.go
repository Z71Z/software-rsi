// Language-probe CLI, Go implementation. Standard library only. See ../SPEC.md.
// shortcut: syscall.Flock is Unix-only; Windows needs golang.org/x/sys/windows.LockFileEx.
package main

import (
	"bytes"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"math"
	"os"
	"regexp"
	"sort"
	"strconv"
	"strings"
	"syscall"
)

var (
	idRe  = regexp.MustCompile(`^[a-z0-9][a-z0-9._-]{0,63}$`)
	tagRe = regexp.MustCompile(`^[a-z][a-z0-9-]{0,30}$`)
	tsRe  = regexp.MustCompile(`^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(\.[0-9]{1,6})?Z$`)
	intRe = regexp.MustCompile(`^[1-9][0-9]?$`)

	envelope  = []string{"actor_role", "attempt", "event_id", "experiment_id", "payload", "schema", "task_id", "ts", "type"}
	roles     = set("author", "reviewer", "coordinator", "evaluator", "system")
	decisions = set("accepted", "rejected", "inconclusive", "blocked")
	sources   = set("host", "self_report", "estimate")
	usageKeys = []string{"cost_usd", "tokens", "wall_s"}
	required  = map[string][]string{
		"task.declared":     {"arm", "task_class"},
		"decision.recorded": {"decision"},
		"usage.reported":    {"cost_usd", "source", "tokens", "wall_s"},
	}
	errInvalid  = errors.New("invalid")
	errConflict = errors.New("conflict")
)

func set(xs ...string) map[string]bool {
	m := map[string]bool{}
	for _, x := range xs {
		m[x] = true
	}
	return m
}

type event = map[string]any

func parse(b []byte) (event, error) {
	d := json.NewDecoder(bytes.NewReader(b))
	d.UseNumber() // keep the lexical number so 1.0 can be told apart from 1
	var e event
	if err := d.Decode(&e); err != nil || d.More() {
		return nil, errInvalid
	}
	return e, nil
}

func str(v any, re *regexp.Regexp) bool { s, ok := v.(string); return ok && re.MatchString(s) }
func in(v any, m map[string]bool) bool  { s, ok := v.(string); return ok && m[s] }

func nonneg(v any) bool {
	if s, ok := v.(string); ok {
		return s == "unknown"
	}
	n, ok := v.(json.Number)
	if !ok {
		return false
	}
	f, err := n.Float64()
	return err == nil && f >= 0 && !math.IsInf(f, 0)
}

func validate(e event) error {
	if len(e) != len(envelope) {
		return errInvalid
	}
	for _, k := range envelope {
		if _, ok := e[k]; !ok {
			return errInvalid
		}
	}
	a, ok := e["attempt"].(json.Number)
	if e["schema"] != "rsi.event/1" || !str(e["event_id"], idRe) || !str(e["experiment_id"], idRe) ||
		!str(e["task_id"], idRe) || !ok || !intRe.MatchString(string(a)) || !in(e["actor_role"], roles) ||
		!str(e["ts"], tsRe) {
		return errInvalid
	}
	p, ok := e["payload"].(map[string]any)
	t, _ := e["type"].(string)
	req, known := required[t]
	if !ok || !known {
		return errInvalid
	}
	for _, k := range req {
		if _, ok := p[k]; !ok {
			return errInvalid
		}
	}
	for k := range p {
		if !strings.HasPrefix(k, "x_") && !contains(req, k) {
			return errInvalid
		}
	}
	switch t {
	case "task.declared":
		ok = str(p["arm"], idRe) && str(p["task_class"], tagRe)
	case "decision.recorded":
		ok = in(p["decision"], decisions)
	default:
		ok = nonneg(p["tokens"]) && nonneg(p["cost_usd"]) && nonneg(p["wall_s"]) && in(p["source"], sources)
	}
	if !ok {
		return errInvalid
	}
	return nil
}

func contains(xs []string, x string) bool {
	for _, y := range xs {
		if x == y {
			return true
		}
	}
	return false
}

func jnum(f float64) string {
	if f == math.Trunc(f) && math.Abs(f) < 1e21 {
		return strconv.FormatFloat(f, 'f', -1, 64)
	}
	return strconv.FormatFloat(f, 'g', -1, 64)
}

func canon(v any) string {
	switch x := v.(type) {
	case map[string]any:
		keys := make([]string, 0, len(x))
		for k := range x {
			keys = append(keys, k)
		}
		sort.Strings(keys)
		parts := make([]string, len(keys))
		for i, k := range keys {
			parts[i] = quote(k) + ":" + canon(x[k])
		}
		return "{" + strings.Join(parts, ",") + "}"
	case []any:
		parts := make([]string, len(x))
		for i, y := range x {
			parts[i] = canon(y)
		}
		return "[" + strings.Join(parts, ",") + "]"
	case json.Number:
		f, _ := x.Float64()
		return jnum(f)
	case float64:
		return jnum(x)
	case int:
		return strconv.Itoa(x)
	case string:
		return quote(x)
	case bool:
		return strconv.FormatBool(x)
	case nil:
		return "null"
	}
	panic("unsupported")
}

func quote(s string) string {
	var b strings.Builder
	b.WriteByte('"')
	for _, r := range s {
		switch {
		case r == '"':
			b.WriteString(`\"`)
		case r == '\\':
			b.WriteString(`\\`)
		case r == '\n':
			b.WriteString(`\n`)
		case r == '\r':
			b.WriteString(`\r`)
		case r == '\t':
			b.WriteString(`\t`)
		case r == '\b':
			b.WriteString(`\b`)
		case r == '\f':
			b.WriteString(`\f`)
		case r < 0x20 || r > 0x7e:
			if r > 0xffff {
				r -= 0x10000
				fmt.Fprintf(&b, `\u%04x\u%04x`, 0xd800+(r>>10), 0xdc00+(r&0x3ff))
			} else {
				fmt.Fprintf(&b, `\u%04x`, r)
			}
		default:
			b.WriteRune(r)
		}
	}
	b.WriteByte('"')
	return b.String()
}

func readLog(data []byte) ([]event, bool, error) {
	lines := bytes.Split(data, []byte("\n"))
	torn := len(lines[len(lines)-1]) > 0
	seen := map[string]string{}
	var events []event
	for _, raw := range lines[:len(lines)-1] {
		e, err := parse(raw)
		if err != nil || validate(e) != nil {
			return nil, false, errInvalid
		}
		id, c := e["event_id"].(string), canon(e)
		if old, ok := seen[id]; ok {
			if old != c {
				return nil, false, errConflict
			}
			continue
		}
		seen[id] = c
		events = append(events, e)
	}
	return events, torn, nil
}

func appendEvent(path string, e event) (string, error) {
	f, err := os.OpenFile(path, os.O_RDWR|os.O_CREATE, 0o600)
	if err != nil {
		return "", err
	}
	defer f.Close()
	if err := syscall.Flock(int(f.Fd()), syscall.LOCK_EX); err != nil {
		return "", err
	}
	data, err := io.ReadAll(f)
	if err != nil {
		return "", err
	}
	events, torn, err := readLog(data)
	if err != nil {
		return "", err
	}
	text := canon(e)
	for _, old := range events {
		if old["event_id"] == e["event_id"] {
			if canon(old) != text {
				return "", errConflict
			}
			return "duplicate", nil
		}
	}
	if torn {
		if err := f.Truncate(int64(bytes.LastIndexByte(data, '\n') + 1)); err != nil {
			return "", err
		}
	}
	if _, err := f.Seek(0, io.SeekEnd); err != nil {
		return "", err
	}
	if _, err := f.WriteString(text + "\n"); err != nil {
		return "", err
	}
	return "appended", f.Sync()
}

func num(v any) float64 {
	switch x := v.(type) {
	case json.Number:
		f, _ := x.Float64()
		return f
	case float64:
		return x
	}
	return 0
}

func project(events []event, torn bool) (map[string]any, error) {
	type task struct {
		arm, class any
		dec        map[int]string
		usage      map[string]any
	}
	tasks := map[string]*task{}
	for _, e := range events {
		id := e["task_id"].(string)
		t := tasks[id]
		if t == nil {
			t = &task{dec: map[int]string{}}
			tasks[id] = t
		}
		p := e["payload"].(map[string]any)
		switch e["type"] {
		case "task.declared":
			if t.arm != nil && t.arm != p["arm"] {
				return nil, errInvalid
			}
			t.arm, t.class = p["arm"], p["task_class"]
		case "decision.recorded":
			n, _ := strconv.Atoi(string(e["attempt"].(json.Number)))
			t.dec[n] = p["decision"].(string)
		default:
			if t.usage == nil {
				t.usage = map[string]any{"cost_usd": 0.0, "tokens": 0.0, "wall_s": 0.0}
			}
			for _, k := range usageKeys {
				if t.usage[k] == "unknown" || p[k] == "unknown" {
					t.usage[k] = "unknown"
				} else {
					t.usage[k] = num(t.usage[k]) + num(p[k])
				}
			}
		}
	}
	cov := map[string]any{}
	counts := map[string]map[string]int{}
	for _, k := range usageKeys {
		counts[k] = map[string]int{"missing": 0, "numeric": 0, "unknown": 0}
	}
	out := map[string]any{}
	for id, t := range tasks {
		if t.arm == nil {
			return nil, errInvalid
		}
		maxA := 0
		for a := range t.dec {
			if a > maxA {
				maxA = a
			}
		}
		var final any
		if maxA > 0 {
			final = t.dec[maxA]
		}
		row := map[string]any{"arm": t.arm, "task_class": t.class, "attempts_decided": len(t.dec),
			"final": final, "first_pass": t.dec[1] == "accepted", "rework": max(len(t.dec)-1, 0)}
		for _, k := range usageKeys {
			var v any
			kind := "missing"
			if t.usage != nil {
				v = t.usage[k]
				kind = "numeric"
				if v == "unknown" {
					kind = "unknown"
				}
			}
			row[k] = v
			counts[k][kind]++
		}
		out[id] = row
	}
	for k, m := range counts {
		cov[k] = map[string]any{"missing": m["missing"], "numeric": m["numeric"], "unknown": m["unknown"]}
	}
	return map[string]any{"coverage": cov, "events": len(events), "tasks": out, "torn_tail": torn}, nil
}

func run(args []string) (string, error) {
	if len(args) < 2 {
		return "", errInvalid
	}
	switch args[1] {
	case "version":
		return "go", nil
	case "append":
		if len(args) != 4 {
			return "", errInvalid
		}
		e, err := parse([]byte(args[3]))
		if err != nil || validate(e) != nil {
			return "", errInvalid
		}
		return appendEvent(args[2], e)
	case "bulk":
		data, err := os.ReadFile(args[3])
		if err != nil {
			return "", err
		}
		n := 0
		for _, line := range bytes.Split(bytes.TrimRight(data, "\n"), []byte("\n")) {
			e, err := parse(line)
			if err != nil || validate(e) != nil {
				return "", errInvalid
			}
			r, err := appendEvent(args[2], e)
			if err != nil {
				return "", err
			}
			if r == "appended" {
				n++
			}
		}
		return strconv.Itoa(n), nil
	case "project":
		data, err := os.ReadFile(args[2])
		if err != nil {
			return "", err
		}
		events, torn, err := readLog(data)
		if err != nil {
			return "", err
		}
		p, err := project(events, torn)
		if err != nil {
			return "", err
		}
		return canon(p), nil
	}
	return "", errInvalid
}

func main() {
	out, err := run(os.Args)
	switch {
	case err == nil:
		fmt.Println(out)
	case errors.Is(err, errConflict):
		fmt.Fprintln(os.Stderr, "conflict")
		os.Exit(3)
	default:
		fmt.Fprintln(os.Stderr, "invalid")
		os.Exit(2)
	}
}
