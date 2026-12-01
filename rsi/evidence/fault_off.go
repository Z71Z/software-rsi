//go:build !rsifault || !unix

package evidence

func faultAt(string)       {}
func faultPartial(int) int { return -1 }
