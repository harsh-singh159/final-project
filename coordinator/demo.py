"""Repeatable walkthrough with a disposable database and synthetic inputs."""
from pathlib import Path
from tempfile import TemporaryDirectory
from .workflow import DEMO_DATE, Workflow, seed

def main():
    with TemporaryDirectory() as folder:
        workflow = Workflow(Path(folder)/"walkthrough.sqlite3")
        missing, conflict, unknown = seed(workflow)
        def show(key):
            row = next(i for i in workflow.view("morgan","DEMO-101",DEMO_DATE) if i["id"]==key)
            print(f"  {row['ref']} v{row['version']} | AI={row['suggestion']} | "
                  f"state={row['status']} | staff={row['category'] or '—'} | owner={row['owner'] or '—'} | "
                  f"due={row['due'] or '—'} | {row['timing'] or '—'}")
        print("Synthetic matter DEMO-101 | demo date 2026-12-06")
        print("1. Source registration creates only candidates")
        for key in (missing,conflict,unknown):
            show(key)
        print("2. Staff reviews and assigns the missing report")
        workflow.act("morgan","DEMO-101",missing,"review",category="missing",reason="Fax lacks the imaging report.")
        workflow.act("morgan","DEMO-101",missing,"assign",owner="riley",due="2026-12-05",
                     next_action="Check provider portal for the imaging report.",reason="Existing staff follow-up date.")
        show(missing)
        print("3. Staff routes conflicting dates without picking a date")
        workflow.act("morgan","DEMO-101",conflict,"review",category="conflict",reason="Keep both dates unresolved.")
        workflow.act("morgan","DEMO-101",conflict,"escalate",reason="Which date controls requires attorney review.")
        show(conflict)
        try:
            workflow.act("morgan","DEMO-101",conflict,"acknowledge",reason="Not permitted.")
        except PermissionError:
            print("  Staff acknowledgement: blocked")
        workflow.act("avery","DEMO-101",conflict,"acknowledge",reason="Received for separate review.")
        show(conflict)
        print("4. Staff confirms the new packet, corrects the category and resolves the administrative task")
        latest = workflow.register("morgan","DEMO-101",channel="Provider portal",ref="FAX-14",version=2,
                          received="2026-12-06",body="The clinic delivered the full set of imaging notes.")
        workflow.act("riley","DEMO-101",missing,"review",category="received",reason="Checked FAX-14 v2 in the same matter.")
        source_id = next(i["source_id"] for i in workflow.view("riley","DEMO-101") if i["id"]==latest)
        workflow.act("riley","DEMO-101",missing,"resolve",support=source_id,reason="Logged receipt of the requested imaging report, FAX-14 v2.")
        show(missing)

if __name__ == "__main__":
    main()
