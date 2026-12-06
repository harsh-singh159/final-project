# Requirements and validation

The Assignment 2 IDs are retained. Requirements below are assessed only for the
prototype slice, not for production. Test details are in
[the suite](../tests/test_coordinator.py), [CLI walkthrough](../evidence/demo.txt)
and [model evidence](../evidence/model-evaluation.txt).

| Baseline | Implemented behavior and evidence | Deferred |
| --- | --- | --- |
| FR-01–02 | Staff chooses an authorized matter, submits a note with channel/ref/date/version. Exact duplicate is idempotent. Different content cannot reuse a version. View exposes the note and SHA-256. | Unassigned inbox and automated ingestion. |
| FR-03–04, FR-09–10 | Category suggestion is distinct from human review. Before/after and reasons remain visible. Unknown or unavailable model becomes uncertain. Tests cover blocked assignment before review, correction and fallback. | Automated source comparison and broad extraction. |
| FR-05–07, FR-11 | Workbench shows source, review state, owner, due and next action. Assign/reassign/resolve is audited. Due status is deterministic. Same-matter evidence is required for resolution. | Generated work products, exports and reminders. |
| FR-08, FR-12 | Staff invokes attorney handoff explicitly. Only authorized attorney can acknowledge; conflict remains marked. Unsupported actions are rejected. | Configurable routing/notification or recording legal decisions. |
| NFR-01–03 | per-matter lookups plus role checks; loopback, synthetic data, no outbound model calls; source reference on each candidate. | Production authentication, document security and redaction. |
| NFR-04–07 | Status display, SQL audit, attorney role gate and matter summary. Local HTTP smoke verifies summary and escaped output; no formal user study. | Usability study and tamper-evident audit. |
| NFR-08–09 | One local GET is asserted under 3 s; candidate timing measured separately. Abstention and conflict remain explicit. Not a load benchmark. | Load tests and varied hardware. |
| NFR-10–12 | Narrow class list, versioned model data, no prompts or network, manual continuation on failure. Local tests and documented code review checklist. | Enforced organizational approval and monitoring. |

## Operating rules

- Source identity is (matter, channel, reference, version). Data is not updated in
  place via the app. The hash identifies the text stored, not the original email
  or an externally authenticated document. Identical re-submission is safe.
- Items move from candidate to reviewed to assigned. Only staff can perform those
  transitions. A rejected candidate cannot advance. Assignment requires a
  reachable staff owner and valid date. Conflict/uncertainty cannot be assigned
  as established administrative facts. They can be escalated.
- An assigned item can be closed after a person changes or confirms its reviewed
  category as received and selects a same-matter version as supporting evidence.
- An attorney can acknowledge escalation only. That acknowledgement does not
  decide which source is right.
- Event timestamps are UTC. The browser demo uses a fixed operational date for
  reproducibility. Status is overdue before today, due today, due soon within
  two days, otherwise on track. None is a legal deadline.

## Prototype defaults requiring stakeholder validation

Confirm which roles may close an item, how operational dates are picked,
and whether reviewers need both conflicting source documents on one screen.
Measure time to identify the owner, deadline and supporting evidence compared
with current practice. Track missed items and explicit escalations. No real
office results or interview evidence are claimed.
