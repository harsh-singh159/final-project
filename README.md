# Matter Follow-Up Coordinator

A CEN 4010 prototype for an injury law office. It helps paralegals see what
is missing, which source supports it, and who owns the next administrative
step. An attorney can acknowledge a handoff without recording legal advice
or treating a disputed fact as resolved.

**Synthetic data only.** This demo is not a law-office system. The identity
selector demonstrates simulated permissions. Do not enter client records or
expose the workbench on a network.

[Repository](https://github.com/harsh-singh159/final-project) ·
[Architecture and baseline](docs/design.md) ·
[Validation matrix](docs/validation.md) · [AI notes](docs/ai-notes.md)

## Run locally

Requires Python 3.10+ and a browser. No packages, keys, or cloud accounts.

```sh
git clone https://github.com/harsh-singh159/final-project.git
cd final-project
python -m coordinator.web
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000). On Windows use
`py` if `python` is unavailable. Press Ctrl+C to stop. The workbench
stores changes in the ignored `demo.sqlite3` file. To use a fresh
demo, run `python -m coordinator.web --db fresh.sqlite3` with a new filename.
Use `--port 8001` if port 8000 is in use.

## Demo walkthrough

1. Open matter **DEMO-101** as **Paralegal Morgan**. Open the source on
   **FAX-14 v1** and compare the note with the unreviewed **missing** suggestion.
2. Open **Review or correct**, confirm **missing**, and enter a review reason.
   Then assign the item to Riley, enter **2026-12-05** as the operational due
   date, and use **Check the provider portal for the imaging report** as the next
   action. The fixed demo clock is Dec 6, so the item is visibly **Overdue**.
3. On **PORTAL-9**, review the category as **conflict**. Choose **Escalate to
   attorney** and record why. Morgan cannot acknowledge the handoff. Select
   **Attorney Avery**, reopen DEMO-101, and acknowledge. The conflict stays
   unresolved as a legal issue.
4. **NOTE-5** demonstrates abstention. Morgan cannot open **DEMO-202**.
   For the resolution path on FAX-14, register v2 with a synthetic note
   confirming receipt, correct the reviewed category on v1 to **received**,
   then choose **Resolve operational task** and select v2 as evidence.
5. Open **Audit history** to see each human transition, reason, and before/after state.

Run the same key transitions without a browser:

```sh
python -m coordinator.demo
python -m unittest discover -s tests -v
python -m coordinator.evaluate
```

[CLI output](evidence/demo.txt) · [Test output](evidence/tests.txt) ·
[Model challenge set results](evidence/model-evaluation.txt).

## Architecture

Browser forms call a Python workflow service. It checks the demo identity's
matter access and role, then commits workflow state and its audit event in
one SQLite transaction. The local text classifier sees one registered source
note. It suggests a limited category or abstains. Staff and attorney
decisions are separate from model output. A closure records the supporting
source within the same matter. No data is sent to an LLM or outside service.

| Path | Purpose |
| --- | --- |
| `coordinator/web.py` | Local review workbench |
| `coordinator/workflow.py` | Access, source versions, state changes, deadlines and audit |
| `coordinator/model.py`, `data/` | Training examples, classifier and separate challenge notes |
| `tests/`, `evidence/` | Reproducible checks and actual outputs |

## What it does not do

No real accounts, role provisioning, inbox or portal connections, automated
reminders, PDFs/OCR, cross-source AI reasoning, legal deadline computation,
legal advice, valuation, negotiation, or client communication. This is not
production security. It has no hardened authentication, encryption at rest,
backup plan, or tamper-evident audit trail. Only demo identities, text notes,
and loopback access are intended. The model can be wrong on mixed notes,
new phrasing, or unfamiliar domains. The challenge examples do not establish
real accuracy or usability.

See [CONTRIBUTING.md](CONTRIBUTING.md) for change and test expectations.
