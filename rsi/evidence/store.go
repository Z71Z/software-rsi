package evidence

import (
	"bytes"
	"io"
	"os"
	"strconv"
)

const (
	MaxLine  = 16 << 10  // bytes per event line, excluding the newline
	MaxInput = 4 << 20   // bytes per append or import input
	MaxBatch = 1000      // events per append or import
	MaxLog   = 256 << 20 // bytes per log file
)

// Log is the validated content of an append-only JSONL log.
type Log struct {
	Events []*Event // unique events in log order
	ByID   map[string]*Event
	Torn   bool  // a final fragment without a newline is present
	Keep   int64 // length of the complete-line prefix
}

// ReadLog validates every complete line. A complete line that does not parse, validate, or equal
// its canonical form is corruption (E_CORRUPT line N); it is never skipped. Byte-identical duplicate
// lines are tolerated; a differing line under the same event_id is E_CONFLICT.
func ReadLog(data []byte) (*Log, error) {
	if len(data) > MaxLog {
		return nil, fail("E_TOO_LARGE", "")
	}
	l := &Log{ByID: map[string]*Event{}}
	keep := bytes.LastIndexByte(data, '\n') + 1
	l.Keep, l.Torn = int64(keep), keep < len(data)
	if keep == 0 {
		return l, nil
	}
	for n, line := range bytes.Split(data[:keep-1], []byte("\n")) {
		e, err := ParseEvent(line)
		if err != nil || !bytes.Equal(line, e.Canon) {
			return nil, fail("E_CORRUPT", "line="+strconv.Itoa(n+1))
		}
		if old := l.ByID[e.ID]; old != nil {
			if !bytes.Equal(old.Canon, e.Canon) {
				return nil, fail("E_CONFLICT", "")
			}
			continue
		}
		l.ByID[e.ID] = e
		l.Events = append(l.Events, e)
	}
	return l, nil
}

// ParseBatch parses caller input: one event per line, an optional final newline, nothing else.
func ParseBatch(data []byte) ([]*Event, error) {
	if len(data) > MaxInput {
		return nil, fail("E_TOO_LARGE", "")
	}
	lines := bytes.Split(bytes.TrimSuffix(data, []byte("\n")), []byte("\n"))
	if len(lines) > MaxBatch {
		return nil, fail("E_TOO_LARGE", "")
	}
	out := make([]*Event, 0, len(lines))
	for _, line := range lines {
		e, err := ParseEvent(line)
		if err != nil {
			return nil, err
		}
		out = append(out, e)
	}
	return out, nil
}

// ReadBounded reads at most limit bytes and fails with E_TOO_LARGE on more.
func ReadBounded(r io.Reader, limit int64) ([]byte, error) {
	data, err := io.ReadAll(io.LimitReader(r, limit+1))
	if err != nil {
		return nil, fail("E_IO", "")
	}
	if int64(len(data)) > limit {
		return nil, fail("E_TOO_LARGE", "")
	}
	return data, nil
}

// Append adds the batch to the log under an exclusive lock. It is idempotent per event_id,
// all-or-nothing on validation, conflicts and replay rules, repairs a torn tail before writing,
// writes all new lines with one write, then fsyncs. A crash can leave a prefix of the batch;
// retrying the same batch is safe because complete lines deduplicate.
func Append(path string, batch []*Event) (appended, duplicate int, err error) {
	f, err := openLog(path, true)
	if err != nil {
		return 0, 0, err
	}
	defer f.Close()
	if err := lock(f, true); err != nil {
		return 0, 0, err
	}
	faultAt("after_lock")
	data, err := ReadBounded(f, MaxLog)
	if err != nil {
		return 0, 0, err
	}
	l, err := ReadLog(data)
	if err != nil {
		return 0, 0, err
	}
	var fresh []*Event
	seen := map[string]*Event{}
	for _, e := range batch {
		old := l.ByID[e.ID]
		if old == nil {
			old = seen[e.ID]
		}
		if old != nil {
			if !bytes.Equal(old.Canon, e.Canon) {
				return 0, 0, fail("E_CONFLICT", "")
			}
			duplicate++
			continue
		}
		seen[e.ID] = e
		fresh = append(fresh, e)
	}
	if len(fresh) == 0 {
		return 0, duplicate, nil
	}
	if _, err := Project(append(append([]*Event{}, l.Events...), fresh...), false); err != nil {
		return 0, 0, err
	}
	var payload []byte
	for _, e := range fresh {
		payload = append(append(payload, e.Canon...), '\n')
	}
	if l.Torn {
		if err := f.Truncate(l.Keep); err != nil {
			return 0, 0, fail("E_IO", "")
		}
	}
	if n := faultPartial(len(payload)); n >= 0 {
		f.WriteAt(payload[:n], l.Keep)
		faultAt("die")
	}
	if _, err := f.WriteAt(payload, l.Keep); err != nil {
		return 0, 0, fail("E_IO", "")
	}
	faultAt("after_write")
	if err := f.Sync(); err != nil {
		return 0, 0, fail("E_IO", "")
	}
	if l.Keep == 0 {
		syncDir(path) // a new log's directory entry must survive a crash too
	}
	return len(fresh), duplicate, nil
}

// Load reads and validates a log under a shared lock. It never modifies the file.
func Load(path string) (*Log, error) {
	f, err := openLog(path, false)
	if err != nil {
		return nil, err
	}
	defer f.Close()
	if err := lock(f, false); err != nil {
		return nil, err
	}
	data, err := ReadBounded(f, MaxLog)
	if err != nil {
		return nil, err
	}
	return ReadLog(data)
}

// ReadSource reads a read-only input file such as a legacy export.
func ReadSource(path string) ([]byte, error) {
	f, err := os.Open(path)
	if err != nil {
		return nil, fail("E_IO", "")
	}
	defer f.Close()
	return ReadBounded(f, MaxInput)
}
