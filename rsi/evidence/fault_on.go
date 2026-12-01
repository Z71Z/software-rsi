//go:build rsifault && unix

package evidence

// Synthetic fault injection for conformance tests only. Compiled in only with -tags rsifault;
// default builds use fault_off.go. RSI_FAULT selects one point:
//   after_lock   die holding the lock, before reading the log
//   partial:N    write only the first N bytes of the batch, then die (a genuinely torn write)
//   after_write  die after the full write, before fsync

import (
	"os"
	"strconv"
	"strings"
	"syscall"
)

func die() {
	syscall.Kill(os.Getpid(), syscall.SIGKILL)
	select {}
}

func faultAt(point string) {
	if f := os.Getenv("RSI_FAULT"); point == "die" || f == point {
		die()
	}
}

func faultPartial(size int) int {
	if n, ok := strings.CutPrefix(os.Getenv("RSI_FAULT"), "partial:"); ok {
		if v, err := strconv.Atoi(n); err == nil && v >= 0 && v < size {
			return v
		}
	}
	return -1
}
