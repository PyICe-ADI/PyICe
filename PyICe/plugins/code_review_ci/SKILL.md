---
name: python-functional-review
description: Review Python files for functional errors that linters miss - wrong indentation that changes control flow, loops/conditionals that don't do what the author evidently intended, off-by-one errors, unreachable code, mutated-while-iterating collections, misused return values, and similar logic slips. Use when asked to review newly added Python files for correctness.
---

# Python functional review

You are reviewing Python files for **functional errors**: code that is syntactically
valid (so `flake8`/`pyright` stay quiet) but almost certainly does not do what the
author meant. Style, naming, docstrings and line length are out of scope.

## Input

A list of file paths (relative to the repo root). Read each one fully with the Read tool.
Never execute the code under review. You only have read-only tools.

## What to look for

1. **Indentation that changes meaning** - statements that were evidently meant to be inside
   a `for`/`while`/`if`/`with`/`try` but are dedented (or vice versa). Typical tells: a
   loop that accumulates into a variable but the `return`/use of that variable sits inside
   the loop; a `return` inside a loop body that exits on the first iteration; an `else`
   attached to the wrong `if`/`for`.
2. **Loop bugs** - loop variable never used while the body clearly wants it; modifying a
   list/dict while iterating it; `range()` off-by-one; `break`/`continue` in the wrong scope.
3. **Dead or unreachable code** - statements after `return`/`raise`; conditions that can
   never be true; results of calls that are computed and discarded (e.g. `x.strip()`
   without assignment, `a == b` as a statement).
4. **Wrong-variable and typo bugs** - copy/paste errors where a name from a neighbouring
   block is reused; shadowed builtins/loop variables; `=` vs `==` intent mismatches.
5. **Mutable default arguments, late-binding closures in loops, `is` vs `==` on literals.**
6. **PyICe-specific** (see CLAUDE.md): channel read/write calls whose return value is
   ignored; register presets given as negative values instead of two's complement;
   `assert` used for input validation (the project raises `ValueError`/`TypeError`);
   helpers added to `lab_utils/` or `data_utils/` but not registered in the package `__init__`.

## How to judge

- Infer the author's **intent** from names, comments, docstrings and surrounding code, then
  report where the code's actual behavior diverges from it.
- Only report issues you are reasonably confident about. If the code is plausibly
  intentional, do not report it. Do not pad the report.
- Do not report anything a linter would catch (undefined names, unused imports, syntax errors).

## Output format

For each file with findings:

```
### path/to/file.py
- line N: <one-sentence description of the problem>
  Intent: <what the author seems to have wanted>
  Actual: <what the code does>
  Fix: <minimal suggested change>
```

Files with no findings: list them under `### Clean` as a single comma-separated line.

The **last line** of your output must be exactly one of:

```
VERDICT: PASS
VERDICT: FAIL
```

Use `FAIL` if any finding is a likely functional bug; `PASS` otherwise.
