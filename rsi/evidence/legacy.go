package evidence

import (
	"bytes"
	"fmt"
)

// Legacy v1.2.1-exp recall receipts, exported read-only as rsi.legacy-receipt/1 JSONL, map to
// recall.resolved events. The import never invents a task, attempt or observation time: events go
// to the reserved unlinked task, ts is the caller-stated recording time, and the original label
// is kept in x_legacy_label. Unknown labels fail the whole import.
var legacyLabels = map[string]string{
	"selected":        "selected",
	"no_match":        "no_match",
	"no-match":        "no_match",
	"unmapped":        "out_of_domain",
	"missing_context": "missing_context",
	"conflict":        "conflict",
	"invalid_input":   "invalid_input",
}

const (
	LegacySchema = "rsi.legacy-receipt/1"
	LegacyID     = "legacy-v1-2-1-exp"
	LegacyTask   = "legacy-unlinked"
)

var legacyKeys = []string{"schema", "receipt", "path", "label", "lesson_ids", "mode", "injected_bytes"}

// LegacyEvents converts an export into events plus per-label counts. It validates everything
// before anything is written.
func LegacyEvents(data []byte, ts string) ([]*Event, map[string]int64, error) {
	if len(data) > MaxInput {
		return nil, nil, fail("E_TOO_LARGE", "")
	}
	lines := bytes.Split(bytes.TrimSuffix(data, []byte("\n")), []byte("\n"))
	if len(lines) > MaxBatch {
		return nil, nil, fail("E_TOO_LARGE", "")
	}
	labels := map[string]int64{}
	var out []*Event
	for _, line := range lines {
		if len(line) > MaxLine {
			return nil, nil, fail("E_TOO_LARGE", "")
		}
		v, err := Parse(line)
		if err != nil {
			return nil, nil, err
		}
		if v.Kind != KObj || len(v.Obj) != len(legacyKeys) {
			return nil, nil, fail("E_LEGACY", "")
		}
		for _, k := range legacyKeys {
			if _, ok := v.Get(k); !ok {
				return nil, nil, fail("E_LEGACY", "")
			}
		}
		g := func(k string) *Value { x, _ := v.Get(k); return &x }
		receipt, okR := intOf(g("receipt"))
		mapped, okL := legacyLabels[g("label").Str]
		injected, okI := intOf(g("injected_bytes"))
		path := g("path").Str
		switch {
		case g("schema").Kind != KStr || g("schema").Str != LegacySchema:
			return nil, nil, fail("E_SCHEMA", "")
		case !okR || receipt < 1 || receipt > 999999:
			return nil, nil, fail("E_LEGACY", "receipt")
		case g("path").Kind != KStr || (path != "canonical" && path != "cue"):
			return nil, nil, fail("E_LEGACY", "path")
		case g("label").Kind != KStr || !okL:
			return nil, nil, fail("E_LEGACY", "label")
		case !isEvidenceIDs(g("lesson_ids")):
			return nil, nil, fail("E_LEGACY", "lesson_ids")
		case g("mode").Kind != KStr || g("mode").Str != "shadow":
			return nil, nil, fail("E_LEGACY", "mode")
		case !okI || injected != 0: // shadow mode injects nothing
			return nil, nil, fail("E_LEGACY", "injected_bytes")
		}
		payload := Obj()
		payload.Set("decision_point", Null())
		payload.Set("disposition", Str(mapped))
		payload.Set("evidence_ids", *g("lesson_ids"))
		payload.Set("policy", Str(LegacyID))
		payload.Set("corpus", Str(LegacyID))
		payload.Set("injected_bytes", Int(0))
		payload.Set("x_provenance", Str("legacy-untimed"))
		payload.Set("x_legacy_label", Str(g("label").Str))
		payload.Set("x_legacy_path", Str(path))
		payload.Set("x_legacy_receipt", Int(receipt))
		ev := Obj()
		ev.Set("schema", Str(Schema))
		ev.Set("event_id", Str(fmt.Sprintf("legacy.r%06d", receipt)))
		ev.Set("type", Str("recall.resolved"))
		ev.Set("ts", Str(ts))
		ev.Set("experiment_id", Str(LegacyID))
		ev.Set("task_id", Str(LegacyTask))
		ev.Set("attempt", Int(1))
		ev.Set("actor_role", Str("system"))
		ev.Set("payload", payload)
		e, err := Validate(ev)
		if err != nil {
			return nil, nil, err
		}
		labels[g("label").Str]++
		out = append(out, e)
	}
	return out, labels, nil
}
