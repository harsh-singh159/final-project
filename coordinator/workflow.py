"""Transactional workflow. UI identities are demo fixtures, not authentication."""
from datetime import date, datetime, timezone
from contextlib import contextmanager
from hashlib import sha256
import json
import sqlite3
from .model import NoteModel

PEOPLE = {
    "morgan": ("Paralegal Morgan", "staff", ("DEMO-101",)),
    "riley": ("Paralegal Riley", "staff", ("DEMO-101", "DEMO-202")),
    "avery": ("Attorney Avery", "attorney", ("DEMO-101",)),
}
CHANNELS = ("Provider portal", "Email", "Internal note")
CATEGORIES = ("missing", "conflict", "received", "uncertain")
FINAL = ("resolved", "rejected", "attorney_acknowledged")
DEMO_DATE = date(2026, 12, 6)

SCHEMA = """
PRAGMA foreign_keys=ON;
CREATE TABLE IF NOT EXISTS source(
 id INTEGER PRIMARY KEY, matter TEXT NOT NULL, channel TEXT NOT NULL,
 ref TEXT NOT NULL, version INTEGER NOT NULL, received TEXT NOT NULL,
 body TEXT NOT NULL, digest TEXT NOT NULL, UNIQUE(matter,channel,ref,version));
CREATE TABLE IF NOT EXISTS item(
 id INTEGER PRIMARY KEY, source_id INTEGER NOT NULL UNIQUE REFERENCES source(id),
 suggestion TEXT NOT NULL, model TEXT NOT NULL, signal TEXT NOT NULL,
 category TEXT, status TEXT NOT NULL, owner TEXT, due TEXT, next_action TEXT,
 note TEXT, created_by TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS event(
 id INTEGER PRIMARY KEY, item_id INTEGER NOT NULL REFERENCES item(id),
 actor TEXT NOT NULL, action TEXT NOT NULL, at TEXT NOT NULL,
 before_json TEXT NOT NULL, after_json TEXT NOT NULL, reason TEXT NOT NULL);
"""

class Workflow:
    def __init__(self, path, model_factory=NoteModel):
        self.path = path
        try:
            self.model = model_factory()
        except Exception:
            self.model = None
        with self._db() as db:
            db.executescript(SCHEMA)

    @contextmanager
    def _db(self, write=False):
        db = sqlite3.connect(self.path)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        try:
            if write:
                db.execute("BEGIN IMMEDIATE")
            yield db
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    @staticmethod
    def _access(actor, matter, role=None):
        person = PEOPLE.get(actor)
        if person is None or matter not in person[2] or (role and role != person[1]):
            raise PermissionError("This demo identity is not authorized for that matter or action.")

    @staticmethod
    def _text(value, name, limit):
        value = str(value).strip()
        if not value or len(value) > limit:
            raise ValueError(f"{name} must contain 1–{limit} characters.")
        return value

    @staticmethod
    def _date(value):
        d = date.fromisoformat(value)
        if d.isoformat() != value:
            raise ValueError("Use YYYY-MM-DD for dates.")
        return value

    @staticmethod
    def _record(db, item_id, actor, action, before, after, reason):
        db.execute("INSERT INTO event(item_id,actor,action,at,before_json,after_json,reason) VALUES (?,?,?,?,?,?,?)",
                   (item_id, actor, action, datetime.now(timezone.utc).isoformat(timespec="seconds"),
                    json.dumps(before, sort_keys=True), json.dumps(after, sort_keys=True), reason))

    def register(self, actor, matter, *, channel, ref, version, received, body):
        self._access(actor, matter, "staff")
        if channel not in CHANNELS:
            raise ValueError("Select a supported source channel.")
        ref, body = self._text(ref, "Source reference", 80), self._text(body, "Source note", 1600)
        if type(version) is not int or not 1 <= version <= 999:
            raise ValueError("Source version must be between 1 and 999.")
        self._date(received)
        digest = sha256(body.encode()).hexdigest()
        with self._db(write=True) as db:
            prior = db.execute("SELECT s.digest,s.received,i.id FROM source s JOIN item i ON i.source_id=s.id "
                               "WHERE s.matter=? AND s.channel=? AND s.ref=? AND s.version=?",
                               (matter,channel,ref,version)).fetchone()
            if prior:
                if prior["digest"] != digest or prior["received"] != received:
                    raise ValueError("Source version already exists with different content or received date. Pick a new version.")
                return prior["id"]
            try:
                label, signal = self.model.suggest(body)
                if label not in CATEGORIES:
                    raise ValueError("Invalid model output.")
                model = self.model.version
            except Exception:
                label, signal, model = "uncertain", "Model unavailable. Review this note manually.", "unavailable"
            source_id = db.execute("INSERT INTO source(matter,channel,ref,version,received,body,digest) VALUES (?,?,?,?,?,?,?)",
                                   (matter,channel,ref,version,received,body,digest)).lastrowid
            key = db.execute("INSERT INTO item(source_id,suggestion,model,signal,status,created_by) VALUES (?,?,?,?,?,?)",
                             (source_id,label,model,signal,"candidate",actor)).lastrowid
            self._record(db,key,actor,"register",None,{"status":"candidate","source_id":source_id,"suggestion":label},
                         "Source registered. No decision made.")
            return key

    @staticmethod
    def _lookup(db, matter, key):
        row = db.execute("SELECT i.* FROM item i JOIN source s ON s.id=i.source_id WHERE s.matter=? AND i.id=?",
                         (matter,key)).fetchone()
        if not row:
            raise ValueError("Item not found in this matter.")
        return dict(row)

    def act(self, actor, matter, key, action, *, reason="", category="", owner="", due="", next_action="", support=""):
        roles = {"review":"staff","reject":"staff","assign":"staff","resolve":"staff",
                 "escalate":"staff","acknowledge":"attorney"}
        if action not in roles:
            raise ValueError("That action is not supported.")
        self._access(actor,matter,roles[action])
        reason = self._text(reason,"Review or action note",500)
        with self._db(write=True) as db:
            old = self._lookup(db,matter,key)
            before = {k:old[k] for k in ("category","status","owner","due","next_action","note")}
            state = before["status"]
            new = dict(before, note=reason)
            if action == "review" and state in ("candidate","reviewed","assigned"):
                if category not in CATEGORIES:
                    raise ValueError("Choose a category.")
                if state == "assigned" and category == "uncertain":
                    new.update(status="reviewed",owner=None,due=None,next_action=None)
                new.update(status="reviewed" if state == "candidate" else new["status"],category=category)
            elif action == "reject" and state == "candidate":
                new.update(status="rejected")
            elif action == "assign" and state in ("reviewed","assigned") and before["category"] in ("missing","received"):
                self._access(owner,matter,"staff")
                new.update(status="assigned",owner=owner,due=self._date(due),
                           next_action=self._text(next_action,"Next operational action",160))
            elif action == "resolve" and state == "assigned" and before["category"] == "received":
                link = db.execute("SELECT id, ref, version FROM source WHERE id=? AND matter=?",
                                  (support,matter)).fetchone()
                if not link:
                    raise ValueError("Select supporting evidence from this matter.")
                new.update(status="resolved", evidence_source=dict(link))
            elif action == "escalate" and state in ("candidate","reviewed","assigned"):
                new.update(status="attorney_review",owner=None,due=None,next_action=None)
            elif action == "acknowledge" and state == "attorney_review":
                new.update(status="attorney_acknowledged")
            else:
                raise ValueError("That action is not allowed in the current status or category.")
            if action == "review" and state == "assigned" and category == "conflict":
                new.update(status="reviewed",owner=None,due=None,next_action=None)
            db.execute("UPDATE item SET category=?,status=?,owner=?,due=?,next_action=?,note=? WHERE id=?",
                       (*(new[k] for k in ("category","status","owner","due","next_action","note")),key))
            self._record(db,key,actor,action,before,new,reason)

    def view(self, actor, matter, today=None):
        self._access(actor,matter)
        today = today or date.today()
        with self._db() as db:
            rows = db.execute("SELECT i.*,s.channel,s.ref,s.version,s.received,s.body,s.digest FROM item i "
                              "JOIN source s ON s.id=i.source_id WHERE s.matter=? ORDER BY i.id DESC",(matter,))
            items = [dict(r) for r in rows]
            for item in items:
                item["timing"] = None
                if item["due"] and item["status"] == "assigned":
                    days = (date.fromisoformat(item["due"]) - today).days
                    item["timing"] = "Overdue" if days < 0 else ("Due today" if days == 0 else ("Due soon" if days <= 2 else "On track"))
                item["history"] = [dict(e) for e in db.execute(
                    "SELECT actor,action,at,before_json,after_json,reason FROM event WHERE item_id=? ORDER BY id",
                    (item["id"],))]
        return items

def seed(workflow):
    def source(ref, body):
        return workflow.register("morgan","DEMO-101",channel="Provider portal",ref=ref,version=1,
                                 received="2026-12-03",body=body)
    return (
        source("FAX-14", "The clinic fax omitted the imaging report. The requested records packet is incomplete."),
        source("PORTAL-9", "The portal and provider chart show different visit dates. The dates disagree."),
        source("NOTE-5", "The front desk moved the scanner to a different shelf."),
    )
