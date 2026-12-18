# Project-specific review rules (example)

Copy this file to `pyice_review_rules.md` in the project workspace root (or set `REVIEW_RULES_FILE`).
It is appended to the standard review prompt. Keep rules concrete and about *functional* mistakes;
style belongs in the linters. Delete these examples and add your own.

- Tests under `tests/<name>/test.py` must call `self.get_channels().log()` at least once per
  combination of the swept adverse conditions (temperature is handled by P.I.E.).
- Never write to `vin_force` above 5.5 V; flag any literal or sweep value above that.
- Every `declare_test()` name must start with the block prefix (`CH0_`, `CH1_`, ...).
- Use `project.infrastructure.utils.safe_write()` for DUT register writes, not `channels.write()`.
