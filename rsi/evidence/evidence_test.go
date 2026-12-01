package evidence

import (
	"bytes"
	"encoding/base64"
	"encoding/json" // test-only comparator; the implementation never uses it
	"os"
	"testing"
)

// seeds loads every input of the shared corpus as fuzz seeds.
func seeds(f *testing.F) {
	data, err := os.ReadFile("../../conformance/v1/cases.json")
	if err != nil {
		f.Fatal(err)
	}
	var corpus struct {
		Cases []struct {
			Log   string `json:"log"`
			Steps []struct {
				Stdin    string `json:"stdin"`
				StdinB64 string `json:"stdin_b64"`
			} `json:"steps"`
		} `json:"cases"`
	}
	if err := json.Unmarshal(data, &corpus); err != nil {
		f.Fatal(err)
	}
	for _, c := range corpus.Cases {
		for _, line := range bytes.Split([]byte(c.Log), []byte("\n")) {
			f.Add(line)
		}
		for _, s := range c.Steps {
			raw := []byte(s.Stdin)
			if s.StdinB64 != "" {
				raw, _ = base64.StdEncoding.DecodeString(s.StdinB64)
			}
			for _, line := range bytes.Split(raw, []byte("\n")) {
				f.Add(line)
			}
		}
	}
}

// FuzzEvent checks two properties: the strict parser accepts only documents that
// encoding/json also considers syntactically valid, and a valid event's canonical bytes
// are a fixed point (canonical(parse(canonical)) == canonical).
func FuzzEvent(f *testing.F) {
	seeds(f)
	f.Fuzz(func(t *testing.T, b []byte) {
		if _, err := Parse(b); err == nil && !json.Valid(b) {
			t.Fatalf("strict parser accepted input encoding/json rejects: %q", b)
		}
		e, err := ParseEvent(b)
		if err != nil {
			return
		}
		again, err := ParseEvent(e.Canon)
		if err != nil || !bytes.Equal(again.Canon, e.Canon) || !json.Valid(e.Canon) {
			t.Fatalf("canonical form is not a fixed point: %q -> %q", b, e.Canon)
		}
	})
}

func TestMicroRoundTrip(t *testing.T) {
	for _, lit := range []string{"0", "0.000001", "0.3", "15", "999999999.999999", "12.5"} {
		if got := FormatMicro(Micro(lit)); got != lit {
			t.Errorf("%s -> %s", lit, got)
		}
	}
	if Micro("0.1")+Micro("0.2") != Micro("0.3") {
		t.Error("decimal sums must be exact")
	}
}
