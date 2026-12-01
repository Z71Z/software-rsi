//go:build !unix

package evidence

import "os"

// shortcut: no file locking off Unix, so every log operation refuses with E_PLATFORM. Upgrade
// with a reviewed LockFileEx implementation and Windows conformance runs before claiming support.
func openLog(string, bool) (*os.File, error) { return nil, fail("E_PLATFORM", "") }
func lock(*os.File, bool) error              { return fail("E_PLATFORM", "") }
func syncDir(string)                         {}
