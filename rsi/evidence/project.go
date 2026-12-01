package evidence

import (
	"math"
	"sort"
	"strconv"
)

type usage struct {
	unknown bool
	sum     int64 // tokens, or millionths for decimals
}

type task struct {
	declared, other     bool
	arm, class, exp     string
	dec                 map[int]string
	broken, recalls, oc int
	usage               map[string]*usage // nil until a usage event is seen
}

// Projection is the rebuildable task-level state of a log.
type Projection struct {
	Value    Value // rsi.projection/1
	tasks    map[string]*task
	unlinked int
}

func add(a, b int64) (int64, bool) {
	if b > math.MaxInt64-a {
		return 0, false
	}
	return a + b, true
}

// Project rebuilds task-level state. It is independent of event order: every rule that could
// depend on order (two decisions for one attempt, a task redeclared differently, two outcomes for
// one recall) is an error instead. Errors are reported in this order: per-event rules in log order,
// undeclared tasks by ascending task_id, outcome links by ascending event_id.
func Project(events []*Event, torn bool) (*Projection, error) {
	tasks := map[string]*task{}
	recalls := map[string]*Event{}
	var outcomes []*Event
	for _, e := range events {
		t := tasks[e.Task]
		if t == nil {
			t = &task{exp: e.Experiment, dec: map[int]string{}}
			tasks[e.Task] = t
		}
		if t.exp != e.Experiment {
			return nil, fail("E_TASK_EXPERIMENT", "")
		}
		t.other = t.other || e.Type != "recall.resolved"
		switch e.Type {
		case "task.declared":
			arm, class := e.P("arm").Str, e.P("task_class").Str
			if t.declared && (t.arm != arm || t.class != class) {
				return nil, fail("E_TASK_REDECLARED", "")
			}
			t.declared, t.arm, t.class = true, arm, class
		case "decision.recorded":
			if _, ok := t.dec[e.Attempt]; ok {
				return nil, fail("E_DECISION_DUP", "")
			}
			t.dec[e.Attempt] = e.P("decision").Str
		case "check.recorded":
			if e.P("status").Str == "newly_broken" {
				t.broken++
			}
		case "usage.reported":
			if t.usage == nil {
				t.usage = map[string]*usage{}
				for _, k := range UsageKeys {
					t.usage[k] = &usage{}
				}
			}
			for _, k := range UsageKeys {
				v, u := e.P(k), t.usage[k]
				if isUnknown(&v) {
					u.unknown = true
					continue
				}
				n := Micro(v.Str)
				if k == "tokens" {
					n, _ = intOf(&v)
				}
				var ok bool
				if u.sum, ok = add(u.sum, n); !ok {
					return nil, fail("E_RANGE", "")
				}
			}
		case "recall.resolved":
			t.recalls++
			recalls[e.ID] = e
		case "outcome.linked":
			t.oc++
			outcomes = append(outcomes, e)
		}
	}
	p := &Projection{tasks: tasks}
	for _, id := range sortedKeys(tasks) {
		t := tasks[id]
		if !t.declared {
			if t.other {
				return nil, fail("E_UNDECLARED_TASK", "")
			}
			p.unlinked += t.recalls // recall-only tasks are unlinked context, not tasks
			delete(tasks, id)
		}
	}
	sort.Slice(outcomes, func(i, j int) bool { return outcomes[i].ID < outcomes[j].ID })
	linked := map[string]bool{}
	for _, o := range outcomes {
		ref := o.P("recall_event").Str
		r := recalls[ref]
		if r == nil || r.Task != o.Task || linked[ref] {
			return nil, fail("E_LINK", "")
		}
		linked[ref] = true
	}

	rows := Obj()
	coverage := Obj()
	cov := map[string]map[string]int64{}
	for _, k := range UsageKeys {
		cov[k] = map[string]int64{"missing": 0, "numeric": 0, "unknown": 0}
	}
	for _, id := range sortedKeys(tasks) {
		t := tasks[id]
		row := Obj()
		last := 0
		for a := range t.dec {
			last = max(last, a)
		}
		final := Null()
		if last > 0 {
			final = Str(t.dec[last])
		}
		row.Set("arm", Str(t.arm))
		row.Set("task_class", Str(t.class))
		row.Set("experiment_id", Str(t.exp))
		row.Set("attempts_decided", Int(int64(len(t.dec))))
		row.Set("final", final)
		row.Set("first_pass", Bool(t.dec[1] == "accepted"))
		row.Set("rework", Int(int64(max(len(t.dec)-1, 0))))
		row.Set("newly_broken", Int(int64(t.broken)))
		row.Set("recalls", Int(int64(t.recalls)))
		row.Set("outcomes", Int(int64(t.oc)))
		for _, k := range UsageKeys {
			switch {
			case t.usage == nil:
				row.Set(k, Null())
				cov[k]["missing"]++
			case t.usage[k].unknown:
				row.Set(k, Str("unknown"))
				cov[k]["unknown"]++
			case k == "tokens":
				row.Set(k, Int(t.usage[k].sum))
				cov[k]["numeric"]++
			default:
				row.Set(k, Value{Kind: KNum, Str: FormatMicro(t.usage[k].sum)})
				cov[k]["numeric"]++
			}
		}
		rows.Set(id, row)
	}
	for _, k := range UsageKeys {
		c := Obj()
		for _, s := range []string{"missing", "numeric", "unknown"} {
			c.Set(s, Int(cov[k][s]))
		}
		coverage.Set(k, c)
	}
	p.Value = Obj()
	p.Value.Set("schema", Str("rsi.projection/1"))
	p.Value.Set("events", Int(int64(len(events))))
	p.Value.Set("torn_tail", Bool(torn))
	p.Value.Set("unlinked_recalls", Int(int64(p.unlinked)))
	p.Value.Set("coverage", coverage)
	p.Value.Set("tasks", rows)
	return p, nil
}

// Report summarizes a log. Task-level and event-level counts are kept in separate, labelled
// sections; nothing in it is an estimate or a causal claim.
func Report(events []*Event, torn bool) (Value, error) {
	p, err := Project(events, torn)
	if err != nil {
		return Value{}, err
	}
	byType := map[string]int64{}
	decEvents := map[string]int64{}
	byDP := map[string]map[string]int64{}
	var linked, injected int64
	for _, e := range events {
		byType[e.Type]++
		switch e.Type {
		case "decision.recorded":
			decEvents[e.P("decision").Str]++
		case "recall.resolved":
			dp := e.P("decision_point")
			key := "none"
			if dp.Kind == KStr {
				key = dp.Str
			}
			if byDP[key] == nil {
				byDP[key] = map[string]int64{}
			}
			byDP[key][e.P("disposition").Str]++
			if _, ok := p.tasks[e.Task]; ok {
				linked++
			}
			n, _ := intOf(ptr(e.P("injected_bytes")))
			var ok bool
			if injected, ok = add(injected, n); !ok {
				return Value{}, fail("E_RANGE", "")
			}
		}
	}
	types, decs := Obj(), Obj()
	for _, t := range EventTypes {
		types.Set(t, Int(byType[t]))
	}
	for _, d := range Decisions {
		decs.Set(d, Int(decEvents[d]))
	}
	evs := Obj()
	evs.Set("total", Int(int64(len(events))))
	evs.Set("by_type", types)
	evs.Set("decisions", decs)

	arms := map[string]map[string]int64{}
	for _, t := range p.tasks {
		a := arms[t.arm]
		if a == nil {
			a = map[string]int64{}
			arms[t.arm] = a
		}
		a["tasks"]++
		final := ""
		last := 0
		for at, d := range t.dec {
			if at > last {
				last, final = at, d
			}
		}
		if len(t.dec) > 0 {
			a["decided"]++
		}
		if final == "accepted" {
			a["accepted"]++
		}
		if t.dec[1] == "accepted" {
			a["first_pass"]++
		}
		a["rework"] += int64(max(len(t.dec)-1, 0))
		if t.broken > 0 {
			a["newly_broken_tasks"]++
		}
	}
	byArm := Obj()
	for _, arm := range sortedKeys(arms) {
		row := Obj()
		for _, k := range []string{"accepted", "decided", "first_pass", "newly_broken_tasks", "rework", "tasks"} {
			row.Set(k, Int(arms[arm][k]))
		}
		byArm.Set(arm, row)
	}
	tasks := Obj()
	tasks.Set("total", Int(int64(len(p.tasks))))
	tasks.Set("by_arm", byArm)

	dps := Obj()
	for _, dp := range sortedKeys(byDP) {
		row := Obj()
		for _, d := range sortedKeys(byDP[dp]) {
			row.Set(d, Int(byDP[dp][d]))
		}
		dps.Set(dp, row)
	}
	recall := Obj()
	recall.Set("events", Int(byType["recall.resolved"]))
	recall.Set("linked", Int(linked))
	recall.Set("unlinked", Int(int64(p.unlinked)))
	recall.Set("outcomes", Int(byType["outcome.linked"]))
	recall.Set("injected_bytes", Int(injected))
	recall.Set("by_decision_point", dps)

	cov, _ := p.Value.Get("coverage")
	r := Obj()
	r.Set("schema", Str("rsi.report/1"))
	r.Set("claims", Str("descriptive-only"))
	r.Set("torn_tail", Bool(torn))
	r.Set("events_level", evs)
	r.Set("task_level", tasks)
	r.Set("usage_coverage", cov)
	r.Set("recall", recall)
	return r, nil
}

func Int(n int64) Value { return Value{Kind: KNum, Str: strconv.FormatInt(n, 10)} }

func ptr(v Value) *Value { return &v }

func sortedKeys[V any](m map[string]V) []string {
	keys := make([]string, 0, len(m))
	for k := range m {
		keys = append(keys, k)
	}
	sort.Strings(keys)
	return keys
}
