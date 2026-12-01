// Command rsi is the development CLI for the Software RSI evidence core (contract rsi.event/1).
// See ../../README.md and ../../../conformance/CONTRACT.md. Not a release.
package main

import (
	"bufio"
	"fmt"
	"io"
	"os"

	ev "github.com/zznorthstar/software-rsi/rsi/evidence"
)

const version = "rsi 0.1.0-dev (go) rsi.event/1"

const usage = `usage:
  rsi version
  rsi validate < events.jsonl
  rsi append LOG < events.jsonl
  rsi project LOG
  rsi report LOG
  rsi import-legacy LOG SOURCE --ts TIMESTAMP`

func main() {
	out := bufio.NewWriter(os.Stdout)
	code := run(os.Args[1:], os.Stdin, out, os.Stderr)
	out.Flush()
	os.Exit(code)
}

func run(args []string, stdin io.Reader, stdout, stderr io.Writer) int {
	err := dispatch(args, stdin, stdout)
	if err == nil {
		return 0
	}
	if e, ok := err.(*ev.Error); ok && e.Code == "E_USAGE" {
		fmt.Fprintln(stderr, usage)
	}
	fmt.Fprintf(stderr, "rsi: %s\n", err)
	return ev.ExitCode(err)
}

func dispatch(args []string, stdin io.Reader, stdout io.Writer) error {
	bad := &ev.Error{Code: "E_USAGE"}
	if len(args) == 0 {
		return bad
	}
	switch cmd, rest := args[0], args[1:]; {
	case cmd == "version" && len(rest) == 0:
		fmt.Fprintln(stdout, version)
	case cmd == "validate" && len(rest) == 0:
		batch, err := readBatch(stdin)
		if err != nil {
			return err
		}
		for _, e := range batch {
			fmt.Fprintf(stdout, "%s\n", e.Canon)
		}
	case cmd == "append" && len(rest) == 1:
		batch, err := readBatch(stdin)
		if err != nil {
			return err
		}
		n, dup, err := ev.Append(rest[0], batch)
		if err != nil {
			return err
		}
		fmt.Fprintf(stdout, "appended %d duplicate %d\n", n, dup)
	case (cmd == "project" || cmd == "report") && len(rest) == 1:
		l, err := ev.Load(rest[0])
		if err != nil {
			return err
		}
		var v ev.Value
		if cmd == "project" {
			var p *ev.Projection
			if p, err = ev.Project(l.Events, l.Torn); err == nil {
				v = p.Value
			}
		} else {
			v, err = ev.Report(l.Events, l.Torn)
		}
		if err != nil {
			return err
		}
		fmt.Fprintf(stdout, "%s\n", ev.Canonical(v))
	case cmd == "import-legacy" && len(rest) == 4 && rest[2] == "--ts":
		data, err := ev.ReadSource(rest[1])
		if err != nil {
			return err
		}
		batch, labels, err := ev.LegacyEvents(data, rest[3])
		if err != nil {
			return err
		}
		n, dup, err := ev.Append(rest[0], batch)
		if err != nil {
			return err
		}
		summary, counts := ev.Obj(), ev.Obj()
		for k, c := range labels {
			counts.Set(k, ev.Int(c))
		}
		summary.Set("appended", ev.Int(int64(n)))
		summary.Set("duplicate", ev.Int(int64(dup)))
		summary.Set("labels", counts)
		fmt.Fprintf(stdout, "%s\n", ev.Canonical(summary))
	default:
		return bad
	}
	return nil
}

func readBatch(stdin io.Reader) ([]*ev.Event, error) {
	data, err := ev.ReadBounded(stdin, ev.MaxInput)
	if err != nil {
		return nil, err
	}
	return ev.ParseBatch(data)
}
