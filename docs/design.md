# Prototype design baseline

## Problem
Paralegals reconstruct medical-record follow-up from email, provider portals,
case notes and calendars. An unresolved item can look complete, or no one can
tell who owns the next administrative step. The office administrator needs
clear ownership and due dates; the attorney must retain legal authority.
The supplied injury-law-office scenario is the evidence for the workflow.
Stakeholder interviews, measured time savings and production data are not claimed.

## Smallest useful slice
Use synthetic notes for active matters. Explicitly select one authorized matter.
Keep each exact note and version. Offer a local model's candidate category
(missing, conflict, received, or uncertain), never a legal conclusion.
A staff member reviews, assigns or completes administrative work, or routes a
handoff to an attorney. An operational due date is entered by a person.

## Architecture
Primary pattern: Case and Workflow Intelligence. Supporting pattern: Document
Intelligence. A small local application keeps the model on the suggestion side
of the boundary, with a separate workflow service and SQLite transaction.

```mermaid
flowchart TD
  S["Staff selects matter and registers source"] --> G["Workflow and matter-access check"]
  G --> M["Local note classifier"]
  G --> D["SQLite notes, items and history"]
  M --> Q["Source-linked unreviewed candidate"]
  Q --> R["Staff review"]
  R -->|assign or complete| G
  R -->|escalate| A["Attorney acknowledges handoff"]
  A --> G
  D --> V["Matter view with status, due dates and history"]
```

A tracker alone records due dates but does not surface a candidate from an
incoming note. A chatbot could summarize, but does not supply controlled
review transitions or a reliable record. The model returns a category, not a
free-text action. A person sets every owner, due date and consequential route.

## Validation intent
Exercise traceability, uncertain input, model failure, overdue work, correction,
duplicate intake, role denial, cross-matter denial and a successful handoff.
Keep live connectors, identity provisioning, notification and legal decisions
out of scope. Describe observed evidence and limits separately.
