#!/usr/bin/env bash
# Finds recently added Python files and has Claude review them with the
# python-functional-review skill. Run from the repo root (the Jenkins workspace).
#
# Env:
#   BASE_REF        commit to diff against. Default: $GIT_PREVIOUS_SUCCESSFUL_COMMIT, else HEAD~1
#   DIFF_FILTER     git --diff-filter letters. Default: A (added). Use AM to include modified.
#   MAX_FILES       cap on files per run (cost control). Default: 25
#   FILES_LIST      path to a text file of files to review, one per line. If set, git is not used
#                   (for Perforce or any non-git workspace).
#   REVIEW_RULES_FILE  optional project-specific extra review rules (markdown). Default:
#                   ./pyice_review_rules.md if it exists. See review_rules.example.md.
#   CLAUDE_CODE_OAUTH_TOKEN or ANTHROPIC_API_KEY  (optional locally if logged in; required in CI)
# Exit: 0 = pass / nothing to review, 1 = review found likely bugs, 2 = setup error
set -euo pipefail

SKILL_SRC="${SKILL_SRC:-$(cd "$(dirname "$0")" && pwd)/SKILL.md}"
BASE_REF="${BASE_REF:-${GIT_PREVIOUS_SUCCESSFUL_COMMIT:-HEAD~1}}"
DIFF_FILTER="${DIFF_FILTER:-A}"
MAX_FILES="${MAX_FILES:-25}"

[[ -n "${CLAUDE_CODE_OAUTH_TOKEN:-}${ANTHROPIC_API_KEY:-}" ]] || echo "Note: no CLAUDE_CODE_OAUTH_TOKEN or ANTHROPIC_API_KEY set; relying on existing claude login." >&2
[[ -f "$SKILL_SRC" ]] || { echo "Missing $SKILL_SRC" >&2; exit 2; }

# Install the skill at user level (keeps the workspace, which may be Perforce, clean).
mkdir -p "$HOME/.claude/skills/python-functional-review"
cp "$SKILL_SRC" "$HOME/.claude/skills/python-functional-review/SKILL.md"

if [[ -n "${FILES_LIST:-}" ]]; then
  mapfile -t FILES < <(grep -E '\.py$' "$FILES_LIST" | head -n "$MAX_FILES" || true)
  BASE_REF="$FILES_LIST"
else
  mapfile -t FILES < <(git diff --name-only --diff-filter="$DIFF_FILTER" "$BASE_REF" HEAD -- '*.py' | head -n "$MAX_FILES")
fi
if [[ ${#FILES[@]} -eq 0 ]]; then
  echo "No $DIFF_FILTER Python files since $BASE_REF. Nothing to review."
  exit 0
fi
printf 'Reviewing %d file(s) since %s:\n' "${#FILES[@]}" "$BASE_REF"
printf '  %s\n' "${FILES[@]}"

PROMPT="/python-functional-review ${FILES[*]}"
RULES_FILE="${REVIEW_RULES_FILE:-pyice_review_rules.md}"
if [[ -f "$RULES_FILE" ]]; then
  echo "Applying project-specific rules from $RULES_FILE"
  PROMPT="$PROMPT

Additional project-specific review rules (apply these in addition to the standard checks,
and report violations in the same output format):

$(cat "$RULES_FILE")"
elif [[ -n "${REVIEW_RULES_FILE:-}" ]]; then
  echo "REVIEW_RULES_FILE=$REVIEW_RULES_FILE not found" >&2; exit 2
fi

# Read-only tools only: the model never executes the code under review.
claude -p "$PROMPT" \
  --allowedTools "Read,Grep,Glob" \
  --max-turns 40 \
  --output-format text | tee review.txt

tail -n 1 review.txt | grep -q '^VERDICT: PASS' && exit 0
echo "Review reported likely functional errors (see review.txt)." >&2
exit 1
