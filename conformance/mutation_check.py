"""Test of the tests: each deliberately broken copy of an implementation must fail the static corpus.

    python3 -I conformance/mutation_check.py      # exit 1 if any mutant survives

Mutants are built in a temporary directory; the real sources are never modified.
"""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True  # keep imported oracle/runner directories clean
REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "conformance"))
import run  # noqa: E402

survivors = []
ref = (REPO / "conformance/reference/rsi_ref.py").read_text()
py_mutants = {
    "accept-dup-keys": ("            dup.append(True)", "            pass"),
    "no-decimal-canon": ("            p[key] = dec_canon(p[key])", "            pass"),
    "skip-corrupt-lines": ('            raise Fail("E_CORRUPT", f"line={n}") from None', "            continue"),
    "no-torn-repair": ("            os.ftruncate(fd, keep)", "            pass"),
    "allow-decision-overwrite": ('                raise Fail("E_DECISION_DUP")', "                pass"),
    "no-ts-calendar": ("    return y >= 1970 and", "    return True or y >= 1970 and"),
    "unknown-not-sticky": ('                    u[k] = "unknown"\n', '                    u[k] = 0\n'),
    "legacy-ambiguous-ok": ('"unmapped": "out_of_domain",', '"unmapped": "out_of_domain", "ambiguous": "no_match",'),
}
tmp = Path(tempfile.mkdtemp(prefix="rsi-mut-"))
for name, (old, new) in py_mutants.items():
    assert old in ref, name
    p = tmp / f"{name}.py"; p.write_text(ref.replace(old, new, 1))
    n, fails = run.static([sys.executable, "-I", str(p)], tmp)
    print(f"py mutant {name}: {len(fails)} static failures detected")
    survivors += [] if fails else [name]
# Go mutants: copy module, patch, build
go_mutants = {
    "accept-dup-keys": ("evidence/json.go", "p.dup = p.dup || seen[k]", "_ = seen[k]"),
    "accept-lone-surrogate": ("evidence/json.go", "if r >= 0xDC00 || !p.lit(`\\u`) {", "if false {"),
    "no-canonical-check": ("evidence/store.go", "if err != nil || !bytes.Equal(line, e.Canon) {", "if err != nil {"),
    "batch-not-atomic-replay": ("evidence/store.go", "if _, err := Project(append(append([]*Event{}, l.Events...), fresh...), false); err != nil {", "if false {"),
}
for name, (f, old, new) in go_mutants.items():
    d = tmp / f"go-{name}"; shutil.copytree(REPO / "rsi", d)
    src = (d / f).read_text(); assert old in src, name
    (d / f).write_text(src.replace(old, new, 1))
    env = dict(os.environ, **run.GO_ENV)
    subprocess.run(["go", "build", "-o", str(d / "bin"), "./cmd/rsi"], cwd=d, env=env, check=True)
    n, fails = run.static([str(d / "bin")], tmp)
    print(f"go mutant {name}: {len(fails)} static failures detected")
    survivors += [] if fails else ["go " + name]
shutil.rmtree(tmp)
print("surviving mutants:", survivors or "none")
sys.exit(1 if survivors else 0)
