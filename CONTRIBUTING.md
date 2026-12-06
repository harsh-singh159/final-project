# Contributing

Use synthetic examples only. Never commit client data, personal details, keys,
real records, database files or production exports. Run from the repository root.

1. Describe the requirement ID and expected behavior in the change.
2. For rules, status labels, dates, permissions or training edits, update the
   design or validation note and explain the rationale.
3. Run `python -m unittest discover -s tests -v`, `python -m coordinator.demo`,
   and `python -m coordinator.evaluate`. Add a test for a changed failure path.
4. Get human review before changing policy, promoting model output to a new use,
   or publishing changes. This prototype documents review, it does not enforce approvals.
