# Claude functional review for new Python files

A Jenkins job that has Claude read newly added Python files and report **functional errors**:
code that is valid Python (so `flake8` and `pyright` stay quiet) but does not do what the author
evidently meant. Example: a `return` indented into a `for` loop so it exits after the first item.

It also knows the PyICe P.I.E. test lifecycle (`customize` / `reconfigure` / `collect` / `plot` /
`evaluate_results`) and flags tests that break it, such as a misspelled hook that is silently never
called, or a `collect()` whose `channels.log()` sits outside the loop.

Findings are advisory. The build is marked **UNSTABLE** (not failed), and commit authors are emailed
the findings for the files they added. Expect occasional false positives.

## What is in this folder

| File | Purpose |
|------|---------|
| `SKILL.md` | The Claude "skill": the review instructions and output format. Project-agnostic. |
| `run_review.sh` | Picks the files, runs `claude -p`, writes `review.txt`, sets the exit code. |
| `split_review.py` | Splits `review.txt` into one report per commit author, and writes a JUnit XML report (`--junit`). |
| `selftest/selftest_fixture.py` | A file with one blatant planted bug. The job reviews it first as a self-test. Do not fix it. |
| `Dockerfile` | Image with Python, Node, the Claude Code CLI and the `p4` client. Optionally pip-installs PyICe. |
| `Jenkinsfile_Perforce` | Pipeline template for Perforce projects. Copy this into your project. |
| `Jenkinsfile` | Pipeline for git projects (such as the PyICe repo itself). |
| `review_rules.example.md` | Example of project-specific extra rules. |
| `pyice_internal_rules.md` | Rules that apply only when reviewing the PyICe repository itself (not used by default). |

## How it works

1. Jenkins gets the list of new `.py` files. Perforce: from the build's change sets (added files
   only by default). Git: `git diff --diff-filter=A` since the last successful build.
2. `run_review.sh` copies `SKILL.md` into `~/.claude/skills/` and runs
   `claude -p "/python-functional-review <files>"`. Claude may only use **Read, Grep and Glob**, so
   it never executes the code under review.
3. Claude writes a findings list ending in `VERDICT: PASS` or `VERDICT: FAIL`.
   Exit codes: `0` pass or nothing to review, `1` likely bugs found, `2` setup error, failed
   self-test, or a review that could not finish, `3` reviewed with no findings but the `MAX_FILES`
   cap left files unreviewed (the git Jenkinsfile marks that UNSTABLE).
4. On exit `1` the build goes UNSTABLE. The job owner gets the full report, and each commit author
   gets only the findings for the files they added.
5. Jenkins also gets a JUnit report (`review_junit.xml`): one test case per reviewed file, failed
   if it has findings. The build page then shows counts, per-file results and a trend.

### Self-test

Before the real files, `run_review.sh` has Claude review `selftest/selftest_fixture.py`, which
contains one blatant bug (a `return` inside a loop). If the bug is not reported (retried once), the
run stops with exit `2`, nothing is recorded as reviewed, and the job owner gets a distinct
"SELF-TEST FAILED" email. This catches a silently weakened review (a Claude CLI update, a broken
skill, a bad token, a CA problem) that would otherwise report PASS on every run. It costs one
small extra `claude` call per run; set `SELFTEST=0` to skip it. It is a detective check: it does
not protect against malicious code in the installed package.

## Setting up a Perforce project

Because the shared files ship inside the PyICe package, a project needs only:

1. **`Jenkinsfile_Perforce`**, copied into the project's depot (for example under `Jenkins/`).
2. **`Dockerfile`**, copied alongside it and saved as **`Dockerfile_Review`**. This avoids clashing
   with any existing `Dockerfile`. The Jenkinsfile's `agent` block names the file (`filename`) and
   folder (`dir 'Jenkins'`), so change those two lines if your layout differs.
3. *(Optional)* **`pyice_review_rules.md`** in the workspace root, for project-specific checks
   (see below).

Both files must be **submitted** to the depot, because Jenkins builds from what it checks out.

Then in Jenkins:

1. Create a Pipeline job (copying an existing Perforce job is easiest) with the new depot path and
   workspace view, and **Script Path** set to your Jenkinsfile.
2. Make sure these exist:
   - Jenkins credential **`CLAUDE_CODE_OAUTH_TOKEN`** (Secret text). Create the token with
     `claude setup-token`. Never paste it into chat, a commit, or a log.
   - Job environment `P4_PORT`, `P4_USER`, `P4_CLIENT`, `P4_TICKET`.
   - An agent labelled `docker`.
3. Run it once. Jenkins registers the job parameters from the Jenkinsfile only after a first run, so
   expect the first build to do nothing. Afterwards use **Build with Parameters**.

### Job parameters

| Parameter | Meaning |
|-----------|---------|
| `OWNER_EMAIL` | Gets the full report on findings, and a notice if the job itself fails. Blank means only the commit authors are emailed. |
| `DEFAULT_EMAIL_DOMAIN` | Blank by default. Mail domain used to build `<p4 user>@<domain>` for authors whose p4 user spec has no `Email:`. With it blank those authors are not emailed (their files are still reviewed and reported to the owner). |
| `FILES_OVERRIDE` | Manual run: comma-separated workspace paths to review, for example `tests/foo/test.py`. Skips the Perforce lookup, so only the owner is emailed. The file must be in the job's workspace. |
| `ADDED_ONLY` | On by default: review only newly added files. Off also reviews edited files. |
| `START_CHANGELIST` | Review changelists *after* this one, instead of continuing from the last completed review. Use it on the first run if you want older changes reviewed. Ignored once a build has already reviewed past that changelist, so a leftover value can't cause repeat reviews (use `FILES_OVERRIDE` to re-review specific files). |
| `MAX_FILES_PER_RUN` | Default 60. Most files reviewed in one run. Anything beyond that is picked up by the next run, so nothing is dropped. |

### Which files a scheduled run reviews (Perforce)

Each run reviews the files added in the changelists **after the last build that completed a review**,
up to the newest changelist synced into the workspace. The position is recorded in the build
description as `Reviewed through CL <n>`.

- If a build fails or the review cannot finish (token problem, network error, Claude returns no
  verdict), the position is **not** recorded, so the next run covers those changelists again.
- If more than `MAX_FILES_PER_RUN` files are waiting, the run stops at a changelist boundary and
  says so in the build description. The next run continues from there. A single changelist is never
  split, and the first one is always taken, so every run makes progress.
- The **very first run** only records a starting point (NOT_BUILT, nothing reviewed). Set
  `START_CHANGELIST` to review older changes.
- `FILES_OVERRIDE` runs never move the position.
- Concurrent runs are disabled so two overlapping runs cannot review the same changelists.
- Files that were added and then deleted before the run are skipped, since they are not in the workspace.
- It uses the position stored in earlier builds' descriptions, so deleting old builds or editing their
  descriptions changes where it resumes. If no earlier build has one, it behaves like a first run.

### Controlling which PyICe version the job uses

The Jenkinsfile builds the image with
`--build-arg PYICE_SPEC=git+https://github.com/PyICe-ADI/PyICe`, which installs PyICe from the default
branch, so a fix to the shared skill reaches every project on its next build. To pin a version, append
a tag or branch: `...PyICe@<tag>`. Changes to the skill take effect only once they are on that branch.

## Project-specific checks

Put extra rules, in plain English, in `pyice_review_rules.md` in the workspace root, or point the
`REVIEW_RULES_FILE` environment variable at another file. The text is appended to the review prompt and
applies in addition to the standard checks. Where it conflicts with the shared rules, the project
rule wins. See `review_rules.example.md`. Keep rules concrete and about *functional* mistakes; style
belongs in the linters.

## Git projects

`Jenkinsfile` is the git version. It builds the image from this folder, gets files from
`git diff`, installs the skill from the repo, and marks the build UNSTABLE on findings. It does not
send per-author emails. It uses the same `CLAUDE_CODE_OAUTH_TOKEN` credential. Its agent `args` mount the
ADI trust store and set `NODE_EXTRA_CA_CERTS` next to it (the same pair as the Perforce version); change or
drop them for a site without a TLS-intercepting proxy. `BASE_REF`, `DIFF_FILTER` and `MAX_FILES` are
build parameters.

Like the Perforce version, it records the reviewed commit in the build description
(`Reviewed through commit <sha>`) and continues from there, rather than relying on
`GIT_PREVIOUS_SUCCESSFUL_COMMIT` (whose behaviour for UNSTABLE builds depends on the Git plugin).
A build that fails or cannot finish its review does not record it. `BASE_REF` overrides it.

## Running it locally

From the repo root, in a git checkout, with the `claude` CLI installed and signed in:

```
BASE_REF=main bash PyICe/plugins/code_review_ci/run_review.sh
```

Environment variables for `run_review.sh`:

| Variable | Default | Meaning |
|----------|---------|---------|
| `BASE_REF` | last successful build, else `HEAD~1` | Commit to diff against. |
| `DIFF_FILTER` | `A` | `git diff --diff-filter` letters. `AM` includes modified files. |
| `BATCH_SIZE` | `20` | Files per Claude run. All files are reviewed, in batches, and combined into one `review.txt`. |
| `MAX_FILES` | `200` | Safety cap per script run (`0` = unlimited). Files beyond it are **not** reviewed: they are listed under `### Not reviewed (MAX_FILES=N cap)` in `review.txt` (never under Clean, never emailed to authors as findings, shown as *skipped* in the JUnit report) and the run exits `3` (or `1` if there were also findings). The git variant does **not** carry skipped files over to the next run: raise `MAX_FILES`, or run with `BASE_REF`/`DIFF_FILTER` set to cover them. The Perforce Jenkinsfile limits the list itself, carries the rest over, and sets this to `0`. |
| `FILES_LIST` | unset | Text file of paths, one per line. Skips git (for Perforce). |
| `SELFTEST` | `1` | Review the planted-bug fixture first and abort (exit 2) if it is not reported. `0` skips it. |
| `REVIEW_RULES_FILE` | `pyice_review_rules.md` if present | Project-specific rules file. |
| `CLAUDE_CODE_OAUTH_TOKEN` / `ANTHROPIC_API_KEY` | unset | Credentials. If neither is set, an existing `claude` login is used. |

The review text is saved to `review.txt` in the current directory, the files actually reviewed to
`reviewed_files.txt`, and (only if the self-test fails) `selftest_failed.txt`.

## Troubleshooting

| Symptom | Likely cause |
|---------|--------------|
| `Your organization requires remote managed settings...` | The token or login is invalid. Re-run `claude auth login`, or check the token was pasted whole (a real one is ~100+ characters). |
| Groovy compile error before any stage runs | Syntax error in the Jenkinsfile, such as a missing closing quote. |
| Checkout stage takes many minutes | The Perforce plugin's "clean workspace" step. Use a lighter populate option or a narrower workspace view. |
| "No new Python files" and the build is NOT_BUILT | Expected when the change set has no added `.py` files. |
| Build fails with "...will be reviewed again next run" | The review could not complete. The position was not moved, so nothing is lost. Check the console for the `claude` error. |
| `REVIEW_DIR` is empty, or `split_review.py` not found | PyICe was not installed into the image (missing `PYICE_SPEC`, or the branch does not contain these files yet). |
| Image build fails at `npm install` | TLS interception on the build network. It may need the site CA bundle at build time. |
| Per-author emails are empty but the owner's is not | Claude changed the `### path` section headers, so paths no longer match. |
| "SELF-TEST FAILED" | Claude did not report the planted bug. Check the token, the CLI version in the image, the CA bundle and the console output of the self-test. Nothing was marked as reviewed. |

## Known limits

- It reviews only what you give it. It does not run the code or the tests.
- It cannot see a project's own `Test_Template`, so the skill is told not to report things that depend
  on it, such as missing test limits.
- Only the Read, Grep and Glob tools are allowed. Do not widen that casually: the files under review
  are untrusted input.
- **Secrets can still be read.** `Read` can open `/proc/self/environ`, which holds the token, and
  findings are emailed. Two defences: `claude` is started with every environment variable whose
  name matches `TOKEN|TICKET|PASSWORD|PASSWD|SECRET|KEY` removed (except its own
  `CLAUDE_CODE_OAUTH_TOKEN` / `ANTHROPIC_API_KEY`), so the P4 ticket and password are never in its
  environment; and `run_review.sh` replaces the exact value (8+ characters) of every such variable
  with `[REDACTED]` in the console output and in `review.txt` (so also in the per-author reports).
  Encoded, split or otherwise altered copies are not caught. Use a
  token that is dedicated to this job, so it can be revoked without affecting anyone else.
- File names and Perforce user names are treated as data: they reach the shell only through
  environment variables, and reach Claude only through a list file, never in prompt text.
- Each run costs tokens, and runs count against the token owner's usage limits.

## Intentional findings in the fixtures

`selftest/selftest_fixture.py` and everything under `Tests/code_review_ci/fixtures/` contain deliberately planted bugs
(that is what the self-test and the golden test look for). They are excluded from flake8 (`.flake8`), pylint
(`--ignore-paths` in `lint.yml`) and pyright (`[tool.pyright] exclude`). Static-analysis alerts on them, such as
"explicit returns mixed with implicit returns" or "possibly unbound", are expected and must not be "fixed": doing so
would make the self-test fail. If your repository runs CodeQL with default setup, add these two paths to its
`paths-ignore` (Settings > Code security > CodeQL > configuration), or dismiss those alerts as "used in tests".

## Tests

`Tests/test_code_review_ci.py` runs in the normal pytest job with no network and no model. It covers
`split_review.py` (parsing, author matching, JUnit output) and `run_review.sh` driven by a stub
`claude` (batching, combined verdict, missing verdict, non-zero exit, `MAX_FILES`, `FILES_LIST`,
self-test, secret scrubbing), and it fails if the `--allowedTools` list ever differs from
`Read,Grep,Glob`. The shell tests run on Linux and macOS; on Windows set `PYICE_TEST_REVIEW_SH=1`
to run them with Git Bash. If `shellcheck` is installed it is run on `run_review.sh` too.

### Golden fixtures (needs a real token)

`Tests/code_review_ci/fixtures/` holds files with known planted bugs plus a clean control, and
`Tests/code_review_ci/run_golden.py` runs the real review over them and checks that each bug is
reported near the planted line, the clean file is not flagged, and the exit code and `VERDICT` are
right (it retries once, since model output varies). The `Code review golden fixtures` GitHub workflow
runs it for pull requests that touch this folder. The workflow, fixtures and checker are taken from the
base branch while the PR's code is the code under test, so a PR cannot weaken the skill and its own
test together. It only runs the PR's code for branches in this repository; fork PRs are refused and a
maintainer runs the workflow manually (`workflow_dispatch`) after reviewing the change. The token
lives in the `code-review-fixtures` environment, which should require reviewer approval. Do not "fix"
the `bug_*` fixtures.
