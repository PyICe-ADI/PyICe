# Rules for reviewing the PyICe repository itself

Only use this file when the code under review is part of PyICe (not a project that merely uses it).
Install it as `pyice_review_rules.md` in the workspace root, or point `REVIEW_RULES_FILE` at it.

- `assert` used for input validation: PyICe raises `ValueError`/`TypeError` for bad arguments.
- A helper added to `lab_utils/` or `data_utils/` that is not registered (re-exported) in that
  package's `__init__.py`.
