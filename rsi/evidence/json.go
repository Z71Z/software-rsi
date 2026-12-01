package evidence

// Strict RFC 8259 parser and canonical encoder for the rsi.event/1 contract.
// Written against the standard library only so that no permissive or experimental
// decoder behaviour (encoding/json v1 duplicate keys, invalid UTF-8 replacement,
// float64 numbers; json/v2 behind GOEXPERIMENT) is relied on. See conformance/CONTRACT.md.

import (
	"bytes"
	"sort"
	"strings"
	"unicode/utf16"
	"unicode/utf8"
)

type Kind uint8

const (
	KNull Kind = iota
	KBool
	KNum
	KStr
	KArr
	KObj
)

// Value is a parsed JSON value. Numbers keep their literal text in Str.
type Value struct {
	Kind Kind
	Bool bool
	Str  string
	Arr  []Value
	Obj  []Member
}

type Member struct {
	Key string
	Val Value
}

// MaxDepth bounds nesting; deeper documents are a parse error.
const MaxDepth = 16

func (v Value) Get(key string) (Value, bool) {
	for _, m := range v.Obj {
		if m.Key == key {
			return m.Val, true
		}
	}
	return Value{}, false
}

type parser struct {
	b     []byte
	i     int
	depth int
	dup   bool
}

// Parse decodes exactly one JSON value. Grammar, encoding and depth faults are E_PARSE and
// take precedence over duplicate object keys (E_DUP_KEY), which are compared after unescaping.
func Parse(b []byte) (Value, error) {
	p := &parser{b: b}
	p.ws()
	v, ok := p.value()
	p.ws()
	if !ok || p.i != len(p.b) {
		return Value{}, fail("E_PARSE", "")
	}
	if p.dup {
		return Value{}, fail("E_DUP_KEY", "")
	}
	return v, nil
}

func (p *parser) ws() {
	for p.i < len(p.b) && (p.b[p.i] == ' ' || p.b[p.i] == '\t' || p.b[p.i] == '\n' || p.b[p.i] == '\r') {
		p.i++
	}
}

func (p *parser) peek(c byte) bool { return p.i < len(p.b) && p.b[p.i] == c }

func (p *parser) lit(s string) bool {
	if bytes.HasPrefix(p.b[p.i:], []byte(s)) {
		p.i += len(s)
		return true
	}
	return false
}

func (p *parser) value() (Value, bool) {
	if p.i >= len(p.b) {
		return Value{}, false
	}
	switch c := p.b[p.i]; {
	case c == '{':
		return p.container(true)
	case c == '[':
		return p.container(false)
	case c == '"':
		s, ok := p.str()
		return Value{Kind: KStr, Str: s}, ok
	case c == '-' || (c >= '0' && c <= '9'):
		return p.number()
	case p.lit("true"):
		return Value{Kind: KBool, Bool: true}, true
	case p.lit("false"):
		return Value{Kind: KBool}, true
	case p.lit("null"):
		return Value{Kind: KNull}, true
	}
	return Value{}, false
}

func (p *parser) container(object bool) (Value, bool) {
	p.depth++
	defer func() { p.depth-- }()
	if p.depth > MaxDepth {
		return Value{}, false
	}
	closer := byte(']')
	v := Value{Kind: KArr}
	if object {
		closer, v.Kind = '}', KObj
	}
	p.i++
	p.ws()
	if p.peek(closer) {
		p.i++
		return v, true
	}
	seen := map[string]bool{}
	for {
		p.ws()
		if object {
			if !p.peek('"') {
				return v, false
			}
			k, ok := p.str()
			if !ok {
				return v, false
			}
			p.dup = p.dup || seen[k]
			seen[k] = true
			p.ws()
			if !p.lit(":") {
				return v, false
			}
			p.ws()
			item, ok := p.value()
			if !ok {
				return v, false
			}
			v.Obj = append(v.Obj, Member{k, item})
		} else {
			item, ok := p.value()
			if !ok {
				return v, false
			}
			v.Arr = append(v.Arr, item)
		}
		p.ws()
		if p.lit(",") {
			continue
		}
		if p.peek(closer) {
			p.i++
			return v, true
		}
		return v, false
	}
}

func (p *parser) digits() int {
	n := 0
	for p.i < len(p.b) && p.b[p.i] >= '0' && p.b[p.i] <= '9' {
		p.i++
		n++
	}
	return n
}

func (p *parser) number() (Value, bool) {
	start := p.i
	p.lit("-")
	if !p.lit("0") && p.digits() == 0 {
		return Value{}, false
	}
	if p.lit(".") && p.digits() == 0 {
		return Value{}, false
	}
	if p.lit("e") || p.lit("E") {
		if !p.lit("+") {
			p.lit("-")
		}
		if p.digits() == 0 {
			return Value{}, false
		}
	}
	return Value{Kind: KNum, Str: string(p.b[start:p.i])}, true
}

func (p *parser) hex4() (rune, bool) {
	if p.i+4 > len(p.b) {
		return 0, false
	}
	var r rune
	for _, c := range p.b[p.i : p.i+4] {
		switch {
		case c >= '0' && c <= '9':
			r = r<<4 | rune(c-'0')
		case c >= 'a' && c <= 'f':
			r = r<<4 | rune(c-'a'+10)
		case c >= 'A' && c <= 'F':
			r = r<<4 | rune(c-'A'+10)
		default:
			return 0, false
		}
	}
	p.i += 4
	return r, true
}

func (p *parser) str() (string, bool) {
	p.i++
	var sb strings.Builder
	for p.i < len(p.b) {
		c := p.b[p.i]
		switch {
		case c == '"':
			p.i++
			return sb.String(), true
		case c == '\\':
			p.i++
			if p.i >= len(p.b) {
				return "", false
			}
			e := p.b[p.i]
			p.i++
			switch e {
			case '"', '\\', '/':
				sb.WriteByte(e)
			case 'b':
				sb.WriteByte('\b')
			case 'f':
				sb.WriteByte('\f')
			case 'n':
				sb.WriteByte('\n')
			case 'r':
				sb.WriteByte('\r')
			case 't':
				sb.WriteByte('\t')
			case 'u':
				r, ok := p.hex4()
				if !ok {
					return "", false
				}
				if utf16.IsSurrogate(r) {
					// Only a high surrogate immediately followed by a low surrogate is valid.
					if r >= 0xDC00 || !p.lit(`\u`) {
						return "", false
					}
					lo, ok := p.hex4()
					if !ok || lo < 0xDC00 || lo > 0xDFFF {
						return "", false
					}
					r = utf16.DecodeRune(r, lo)
				}
				sb.WriteRune(r)
			default:
				return "", false
			}
		case c < 0x20:
			return "", false
		case c < 0x80:
			sb.WriteByte(c)
			p.i++
		default:
			r, n := utf8.DecodeRune(p.b[p.i:])
			if r == utf8.RuneError && n == 1 {
				return "", false // invalid, overlong or surrogate-encoded UTF-8
			}
			sb.WriteString(string(p.b[p.i : p.i+n]))
			p.i += n
		}
	}
	return "", false
}

// Canonical encodes v with members sorted bytewise by key and no whitespace. Every string that
// reaches it has passed a printable-ASCII contract pattern, so no escaping is ever needed;
// anything else is an internal invariant violation.
func Canonical(v Value) []byte {
	var b bytes.Buffer
	encode(&b, v)
	return b.Bytes()
}

func encode(b *bytes.Buffer, v Value) {
	switch v.Kind {
	case KNull:
		b.WriteString("null")
	case KBool:
		if v.Bool {
			b.WriteString("true")
		} else {
			b.WriteString("false")
		}
	case KNum:
		b.WriteString(v.Str)
	case KStr:
		quote(b, v.Str)
	case KArr:
		b.WriteByte('[')
		for i, item := range v.Arr {
			if i > 0 {
				b.WriteByte(',')
			}
			encode(b, item)
		}
		b.WriteByte(']')
	case KObj:
		members := append([]Member(nil), v.Obj...)
		sort.Slice(members, func(i, j int) bool { return members[i].Key < members[j].Key })
		b.WriteByte('{')
		for i, m := range members {
			if i > 0 {
				b.WriteByte(',')
			}
			quote(b, m.Key)
			b.WriteByte(':')
			encode(b, m.Val)
		}
		b.WriteByte('}')
	}
}

func quote(b *bytes.Buffer, s string) {
	for i := 0; i < len(s); i++ {
		if s[i] < 0x20 || s[i] > 0x7e || s[i] == '"' || s[i] == '\\' {
			panic("canonical: unvalidated string reached the encoder")
		}
	}
	b.WriteByte('"')
	b.WriteString(s)
	b.WriteByte('"')
}

// Builders for projection and report output.
func Str(s string) Value    { return Value{Kind: KStr, Str: s} }
func Bool(x bool) Value     { return Value{Kind: KBool, Bool: x} }
func Null() Value           { return Value{Kind: KNull} }
func Arr(xs ...Value) Value { return Value{Kind: KArr, Arr: append([]Value{}, xs...)} }
func Obj() Value            { return Value{Kind: KObj, Obj: []Member{}} }

func (v *Value) Set(key string, val Value) {
	for i := range v.Obj {
		if v.Obj[i].Key == key {
			v.Obj[i].Val = val
			return
		}
	}
	v.Obj = append(v.Obj, Member{key, val})
}
