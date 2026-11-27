#!/bin/sh
# Offline checks for install.sh in a disposable HOME and project. Run: sh tests/test-install.sh
set -eu

repo=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd -P)
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
fails=0
ok() { printf 'ok   %s\n' "$1"; }
no() { printf 'FAIL %s\n' "$1"; fails=$((fails + 1)); }
check() { if eval "$2"; then ok "$1"; else no "$1"; fi; }
run() { HOME="$tmp/home" sh "$repo/install.sh" "$@" > "$tmp/out" 2>&1; }
layout() { (cd "$1" && find . -type f | LC_ALL=C sort | tr "\n" " "); }
common_files_match() {
  for f in LICENSE references/experiment.md references/continuity.md scripts/preflight.py; do
    cmp -s "$1/$f" "$repo/$f" || return 1
  done
}

mkdir -p "$tmp/home" "$tmp/proj"

run claude && ok "claude user install" || no "claude user install"
c=$tmp/home/.claude/skills/software-rsi
check "claude layout" '[ "$(layout "$c")" = "./LICENSE ./SKILL.md ./references/continuity.md ./references/experiment.md ./scripts/preflight.py " ]'
check "claude adds manual-only flag inside frontmatter" \
  '[ "$(awk "/^---\$/{n++; next} n==1 && /^disable-model-invocation: true\$/{print \"yes\"}" "$c/SKILL.md")" = yes ]'
check "claude body unchanged" '[ "$(grep -v "^disable-model-invocation: true\$" "$c/SKILL.md" | cksum)" = "$(cksum < "$repo/SKILL.md")" ]'
check "claude license, references, and checker copied exactly" 'common_files_match "$c"'

echo sentinel > "$c/LOCAL-EDIT"
if run claude; then no "existing install refused"; else ok "existing install refused"; fi
check "existing install untouched" '[ -f "$c/LOCAL-EDIT" ] && grep -q "already exists" "$tmp/out"'

run codex && ok "codex user install" || no "codex user install"
x=$tmp/home/.agents/skills/software-rsi
check "codex layout" '[ "$(layout "$x")" = "./LICENSE ./SKILL.md ./agents/openai.yaml ./references/continuity.md ./references/experiment.md ./scripts/preflight.py " ]'
check "codex license, references, and checker copied exactly" 'common_files_match "$x"'
check "codex SKILL.md is canonical" 'cmp -s "$x/SKILL.md" "$repo/SKILL.md"'
check "codex implicit invocation disabled" 'grep -q "allow_implicit_invocation: false" "$x/agents/openai.yaml"'
echo sentinel > "$x/LOCAL-EDIT"
if run codex; then no "existing codex install refused"; else ok "existing codex install refused"; fi
check "existing codex install untouched" '[ -f "$x/LOCAL-EDIT" ] && grep -q "already exists" "$tmp/out"'

run claude --project "$tmp/proj" && ok "claude project install" || no "claude project install"
check "claude project path" '[ -f "$tmp/proj/.claude/skills/software-rsi/SKILL.md" ]'
check "claude project references and checker" 'common_files_match "$tmp/proj/.claude/skills/software-rsi"'
run codex --project "$tmp/proj" && ok "codex project install" || no "codex project install"
check "codex project path" '[ -f "$tmp/proj/.agents/skills/software-rsi/agents/openai.yaml" ]'
check "codex project references and checker" 'common_files_match "$tmp/proj/.agents/skills/software-rsi"'

mkdir -p "$tmp/evil/target" "$tmp/proj2"
ln -s "$tmp/evil/target" "$tmp/proj2/.claude"
if run claude --project "$tmp/proj2"; then no "symlinked project path refused"; else ok "symlinked project path refused"; fi
check "nothing written through symlink" '[ -z "$(ls -A "$tmp/evil/target")" ]'

mkdir -p "$tmp/home2/.claude/skills" && ln -s "$tmp/evil/target" "$tmp/home2/.claude/skills/software-rsi"
if HOME="$tmp/home2" sh "$repo/install.sh" claude > "$tmp/out" 2>&1; then no "dangling or symlinked destination refused"; else ok "dangling or symlinked destination refused"; fi

mkdir -p "$tmp/bad/references" "$tmp/bad/agents" "$tmp/bad/scripts" "$tmp/home3"
cp "$repo/install.sh" "$repo/LICENSE" "$tmp/bad/"
cp "$repo/references/experiment.md" "$repo/references/continuity.md" "$tmp/bad/references/"
cp "$repo/scripts/preflight.py" "$tmp/bad/scripts/"
cp "$repo/agents/openai.yaml" "$tmp/bad/agents/" && sed 1d "$repo/SKILL.md" > "$tmp/bad/SKILL.md"
if HOME="$tmp/home3" sh "$tmp/bad/install.sh" claude > "$tmp/out" 2>&1; then no "bad frontmatter refused"; else ok "bad frontmatter refused"; fi
check "failed install leaves no partial copy" '[ ! -e "$tmp/home3/.claude/skills/software-rsi" ]'
rm "$tmp/bad/references/continuity.md"
if HOME="$tmp/home3" sh "$tmp/bad/install.sh" codex > "$tmp/out" 2>&1; then no "missing source reference refused"; else ok "missing source reference refused"; fi
check "missing reference reported before install" 'grep -q "references/continuity.md" "$tmp/out" && [ ! -e "$tmp/home3/.agents" ]'

for args in "" "cursor" "claude --force" "claude --project" "claude --project $tmp/missing"; do
  # shellcheck disable=SC2086
  if run $args; then no "rejects: '$args'"; else ok "rejects: '$args'"; fi
done
check "help exits 0" 'HOME="$tmp/home" sh "$repo/install.sh" --help > /dev/null'

check "no hidden or extra files installed" '[ -z "$(find "$tmp/home" "$tmp/proj" -name ".*" ! -name .claude ! -name .agents)" ]'

v=$(sed -n 's/^  version: "\(.*\)"$/\1/p' "$repo/SKILL.md")
tag_ref=$(printf '`v%s` tag' "$v")
check "skill, changelog, and README versions agree" '[ -n "$v" ] && grep -Fq "## $v (" "$repo/CHANGELOG.md" && grep -Fq "**Version $v**" "$repo/README.md" && grep -Fq "$tag_ref" "$repo/README.md"'

[ "$fails" -eq 0 ] && echo "all install checks passed" || { echo "$fails install check(s) failed"; exit 1; }
