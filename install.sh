#!/bin/sh
# Install Software RSI from this local checkout as a Claude Code or Codex skill.
# Local file copy only: no downloads, no settings or permission changes, never overwrites.
set -eu

usage() {
  cat <<'EOF'
Usage: ./install.sh claude [--project DIR]
       ./install.sh codex  [--project DIR]

  claude   ~/.claude/skills/software-rsi, or DIR/.claude/skills/software-rsi
           Adds disable-model-invocation: true, so only /software-rsi starts it.
  codex    ~/.agents/skills/software-rsi, or DIR/.agents/skills/software-rsi
           Includes agents/openai.yaml, which disables implicit invocation.

Refuses to touch an existing destination. To upgrade, move the old copy out of the
skills directory yourself, then rerun.
EOF
}

die() { printf 'install.sh: %s\n' "$1" >&2; exit 1; }

host=${1:-}
[ $# -gt 0 ] && shift
case $host in
  claude) rel=.claude/skills ;;
  codex) rel=.agents/skills ;;
  -h|--help) usage; exit 0 ;;
  *) usage >&2; exit 2 ;;
esac

project=
while [ $# -gt 0 ]; do
  case $1 in
    --project) [ $# -ge 2 ] || die "--project needs a directory"; project=$2; shift 2 ;;
    -h|--help) usage; exit 0 ;;
    *) die "unknown argument: $1" ;;
  esac
done

src=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd -P)
for f in SKILL.md LICENSE references/experiment.md references/continuity.md scripts/preflight.py agents/openai.yaml; do
  [ -f "$src/$f" ] && [ ! -L "$src/$f" ] || die "missing or symlinked source file: $src/$f"
done

if [ -n "$project" ]; then
  [ -d "$project" ] || die "project directory not found: $project"
  base=$(CDPATH= cd -- "$project" && pwd -P)
  # A project's own .claude or .agents entry must not redirect the install elsewhere.
  for p in "$base/${rel%%/*}" "$base/$rel"; do
    [ ! -L "$p" ] || die "refusing symlinked project path: $p"
  done
else
  [ -n "${HOME:-}" ] && [ -d "$HOME" ] || die "HOME is not set to a directory"
  base=$HOME
fi

parent=$base/$rel
dest=$parent/software-rsi
if [ -e "$dest" ] || [ -L "$dest" ]; then
  die "$dest already exists; nothing changed. Move it out of $parent yourself, then rerun."
fi

mkdir -p "$parent"
mkdir "$dest" || die "could not create $dest"
# Only the directory created above is ever removed, and only if this run fails.
trap 'rm -rf "$dest"' EXIT
trap 'exit 1' HUP INT TERM

mkdir "$dest/references" "$dest/scripts"
cp "$src/LICENSE" "$dest/LICENSE"
cp "$src/references/experiment.md" "$src/references/continuity.md" "$dest/references/"
cp "$src/scripts/preflight.py" "$dest/scripts/preflight.py"

if [ "$host" = claude ]; then
  # Claude Code-only frontmatter stays out of the canonical SKILL.md, whose keys Codex validates.
  awk '
    NR == 1 && $0 != "---" { exit 1 }
    NR > 1 && !done && $0 == "---" { print "disable-model-invocation: true"; done = 1 }
    { print }
    END { if (!done) exit 1 }
  ' "$src/SKILL.md" > "$dest/SKILL.md" || die "SKILL.md has no frontmatter block"
  invoke="/software-rsi"
else
  cp "$src/SKILL.md" "$dest/SKILL.md"
  mkdir "$dest/agents"
  cp "$src/agents/openai.yaml" "$dest/agents/openai.yaml"
  invoke="\$software-rsi"
fi

trap - EXIT HUP INT TERM
printf 'Installed Software RSI for %s at %s\n' "$host" "$dest"
printf 'Start a new %s session in your project and invoke it with %s.\n' "$host" "$invoke"
