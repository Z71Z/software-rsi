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

mkdir -p "$tmp/home" "$tmp/proj"

run claude && ok "claude user install" || no "claude user install"
c=$tmp/home/.claude/skills/software-rsi
check "claude layout" '[ "$(cd "$c" && find . -type f | LC_ALL=C sort | tr "\n" " ")" = "./LICENSE ./SKILL.md ./references/experiment.md " ]'
check "claude adds manual-only flag inside frontmatter" \
  '[ "$(awk "/^---\$/{n++; next} n==1 && /^disable-model-invocation: true\$/{print \"yes\"}" "$c/SKILL.md")" = yes ]'
check "claude body unchanged" '[ "$(grep -v "^disable-model-invocation: true\$" "$c/SKILL.md" | cksum)" = "$(cksum < "$repo/SKILL.md")" ]'
check "license and reference copied exactly" 'cmp -s "$c/LICENSE" "$repo/LICENSE" && cmp -s "$c/references/experiment.md" "$repo/references/experiment.md"'
check "relative reference link resolves" '[ -f "$c/$(sed -n "s/.*(\(references\/[^)]*\)).*/\1/p" "$c/SKILL.md" | head -n 1)" ]'

echo sentinel > "$c/LOCAL-EDIT"
if run claude; then no "existing install refused"; else ok "existing install refused"; fi
check "existing install untouched" '[ -f "$c/LOCAL-EDIT" ] && grep -q "already exists" "$tmp/out"'

run codex && ok "codex user install" || no "codex user install"
x=$tmp/home/.agents/skills/software-rsi
check "codex layout" '[ "$(cd "$x" && find . -type f | LC_ALL=C sort | tr "\n" " ")" = "./LICENSE ./SKILL.md ./agents/openai.yaml ./references/experiment.md " ]'
check "codex SKILL.md is canonical" 'cmp -s "$x/SKILL.md" "$repo/SKILL.md"'
check "codex implicit invocation disabled" 'grep -q "allow_implicit_invocation: false" "$x/agents/openai.yaml"'

run claude --project "$tmp/proj" && ok "claude project install" || no "claude project install"
check "claude project path" '[ -f "$tmp/proj/.claude/skills/software-rsi/SKILL.md" ]'
run codex --project "$tmp/proj" && ok "codex project install" || no "codex project install"
check "codex project path" '[ -f "$tmp/proj/.agents/skills/software-rsi/agents/openai.yaml" ]'

mkdir -p "$tmp/evil/target" "$tmp/proj2"
ln -s "$tmp/evil/target" "$tmp/proj2/.claude"
if run claude --project "$tmp/proj2"; then no "symlinked project path refused"; else ok "symlinked project path refused"; fi
check "nothing written through symlink" '[ -z "$(ls -A "$tmp/evil/target")" ]'

mkdir -p "$tmp/home2/.claude/skills" && ln -s "$tmp/evil/target" "$tmp/home2/.claude/skills/software-rsi"
if HOME="$tmp/home2" sh "$repo/install.sh" claude > "$tmp/out" 2>&1; then no "dangling or symlinked destination refused"; else ok "dangling or symlinked destination refused"; fi

mkdir -p "$tmp/bad/references" "$tmp/bad/agents" "$tmp/home3"
cp "$repo/install.sh" "$repo/LICENSE" "$tmp/bad/" && cp "$repo/references/experiment.md" "$tmp/bad/references/"
cp "$repo/agents/openai.yaml" "$tmp/bad/agents/" && sed 1d "$repo/SKILL.md" > "$tmp/bad/SKILL.md"
if HOME="$tmp/home3" sh "$tmp/bad/install.sh" claude > "$tmp/out" 2>&1; then no "bad frontmatter refused"; else ok "bad frontmatter refused"; fi
check "failed install leaves no partial copy" '[ ! -e "$tmp/home3/.claude/skills/software-rsi" ]'
rm "$tmp/bad/LICENSE"
if HOME="$tmp/home3" sh "$tmp/bad/install.sh" codex > "$tmp/out" 2>&1; then no "missing source file refused"; else ok "missing source file refused"; fi

for args in "" "cursor" "claude --force" "claude --project" "claude --project $tmp/missing"; do
  # shellcheck disable=SC2086
  if run $args; then no "rejects: '$args'"; else ok "rejects: '$args'"; fi
done
check "help exits 0" 'HOME="$tmp/home" sh "$repo/install.sh" --help > /dev/null'

check "no hidden or extra files installed" '[ -z "$(find "$tmp/home" "$tmp/proj" -name ".*" ! -name .claude ! -name .agents)" ]'

v=$(sed -n 's/^  version: "\(.*\)"$/\1/p' "$repo/SKILL.md")
check "skill, changelog, and README versions agree" '[ -n "$v" ] && grep -q "^## $v " "$repo/CHANGELOG.md" && grep -q "\*\*Version $v\*\*" "$repo/README.md"'

[ "$fails" -eq 0 ] && echo "all install checks passed" || { echo "$fails install check(s) failed"; exit 1; }
