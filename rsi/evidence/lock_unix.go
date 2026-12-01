//go:build unix

package evidence

import (
	"errors"
	"os"
	"path/filepath"
	"strconv"
	"syscall"
	"time"
)

// openLog opens a log without following a symlink and requires an owner-only regular file.
func openLog(path string, write bool) (*os.File, error) {
	flags := os.O_RDONLY | syscall.O_NOFOLLOW
	if write {
		flags = os.O_RDWR | os.O_CREATE | syscall.O_NOFOLLOW
	}
	f, err := os.OpenFile(path, flags, 0o600)
	if errors.Is(err, syscall.ELOOP) {
		return nil, fail("E_UNSAFE_LOG", "")
	}
	if err != nil {
		return nil, fail("E_IO", "")
	}
	fi, err := f.Stat()
	if err != nil || !fi.Mode().IsRegular() || fi.Mode().Perm()&0o077 != 0 {
		f.Close()
		return nil, fail("E_UNSAFE_LOG", "")
	}
	return f, nil
}

// lock takes a flock on the log itself. The kernel releases it when the process dies, so a crash
// never leaves a stale lock. Waits up to RSI_LOCK_TIMEOUT_MS (default 5000) and then fails E_LOCK.
func lock(f *os.File, exclusive bool) error {
	how := syscall.LOCK_SH
	if exclusive {
		how = syscall.LOCK_EX
	}
	wait := 5000
	if s := os.Getenv("RSI_LOCK_TIMEOUT_MS"); s != "" {
		if n, err := strconv.Atoi(s); err == nil && n >= 0 && n <= 60000 {
			wait = n
		}
	}
	deadline := time.Now().Add(time.Duration(wait) * time.Millisecond)
	for {
		err := syscall.Flock(int(f.Fd()), how|syscall.LOCK_NB)
		if err == nil {
			return nil
		}
		if !errors.Is(err, syscall.EWOULDBLOCK) && !errors.Is(err, syscall.EINTR) {
			return fail("E_IO", "")
		}
		if time.Now().After(deadline) {
			return fail("E_LOCK", "")
		}
		time.Sleep(10 * time.Millisecond)
	}
}

func syncDir(path string) {
	if d, err := os.Open(filepath.Dir(path)); err == nil {
		d.Sync()
		d.Close()
	}
}
