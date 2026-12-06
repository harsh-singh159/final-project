from datetime import date
from hashlib import sha256
from http.client import HTTPConnection
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from time import perf_counter
import re
import unittest
from urllib.parse import urlencode
from coordinator.model import NoteModel, TRAIN
from coordinator.web import create_server
from coordinator.workflow import Workflow, seed

class WorkflowTests(unittest.TestCase):
    def setUp(self):
        t=TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.path=Path(t.name)/"test.sqlite3"
        self.w=Workflow(self.path)
        self.missing,self.conflict,self.unknown=seed(self.w)

    def item(self,key,w=None):
        return next(i for i in (w or self.w).view("morgan","DEMO-101",date(2026,12,6)) if i["id"]==key)

    def act(self,key,action,actor="morgan",**kw):
        self.w.act(actor,"DEMO-101",key,action,reason="Synthetic review",**kw)

    def other(self):
        return self.w.register("riley","DEMO-202",channel="Internal note",ref="OTHER",
                               version=1,received="2026-12-06",body="Private synthetic evidence")

    def test_candidate_and_provenance(self):
        item=self.item(self.missing)
        self.assertEqual((item["status"],item["suggestion"],item["category"]),("candidate","missing",None))
        self.assertEqual((item["ref"], item["version"], item["received"]),("FAX-14",1,"2026-12-03"))
        self.assertEqual(item["digest"],sha256(item["body"].encode()).hexdigest())
        self.assertIsNone(item["due"])
        self.assertEqual(item["history"][0]["actor"],"morgan")

    def test_duplicate_and_version_immutability(self):
        item=self.item(self.missing)
        args=dict(channel=item["channel"],ref=item["ref"],version=1,received=item["received"],body=item["body"])
        self.assertEqual(self.w.register("morgan","DEMO-101",**args),self.missing)
        args["body"]="Changed note."
        with self.assertRaises(ValueError):
            self.w.register("morgan","DEMO-101",**args)
        args["version"]=2
        self.assertNotEqual(self.w.register("morgan","DEMO-101",**args),self.missing)
        self.assertEqual(self.item(self.missing)["body"],item["body"])

    def test_cannot_resolve_unreviewed(self):
        for action in ("assign","resolve"):
            with self.subTest(action=action), self.assertRaises(ValueError):
                self.act(self.missing,action)
        self.assertEqual(len(self.item(self.missing)["history"]),1)

    def test_review_assign_reassign_timing_and_provenance_of_resolution(self):
        self.act(self.missing,"review",category="missing")
        for owner,due,timing in (("morgan","2026-12-06","Due today"),("riley","2026-12-08","Due soon"),
                                 ("riley","2026-12-09","On track"),("riley","2026-12-05","Overdue")):
            self.act(self.missing,"assign",owner=owner,due=due,next_action="Check portal")
            self.assertEqual(self.item(self.missing)["timing"],timing)
        self.act(self.missing,"review",category="received")
        reviewed=self.item(self.missing)
        event=reviewed["history"][-1]
        self.assertEqual((json.loads(event["before_json"])["category"],json.loads(event["after_json"])["category"]),
                         ("missing","received"))
        with self.assertRaises(ValueError):
            self.act(self.missing,"resolve")
        self.act(self.missing,"resolve",support=reviewed["source_id"])
        row=self.item(self.missing,Workflow(self.path))
        self.assertEqual(row["status"],"resolved")
        self.assertEqual(json.loads(row["history"][-1]["after_json"])["evidence_source"]["ref"],"FAX-14")

    def test_cross_matter_permissions_and_foreign_id(self):
        other=self.other()
        with self.assertRaises(PermissionError):
            self.w.view("morgan","DEMO-202")
        with self.assertRaises(PermissionError):
            self.w.act("morgan","DEMO-202",other,"review",reason="No",category="received")
        with self.assertRaises(ValueError):
            self.act(other,"review",category="received")
        self.act(self.missing,"review",category="received")
        self.act(self.missing,"assign",owner="riley",due="2026-12-08",next_action="Check")
        cross=self.w.view("riley","DEMO-202")[0]["source_id"]
        with self.assertRaises(ValueError):
            self.act(self.missing,"resolve",support=cross)

    def test_reject_and_legal_handoff_roles(self):
        self.act(self.unknown,"reject")
        self.assertEqual(self.item(self.unknown)["status"],"rejected")
        self.act(self.conflict,"review",category="conflict")
        with self.assertRaises(ValueError):
            self.act(self.conflict,"assign",owner="riley",due="2026-12-08",next_action="Cannot pick a date")
        self.act(self.conflict,"escalate")
        with self.assertRaises(PermissionError):
            self.act(self.conflict,"acknowledge")
        with self.assertRaises(ValueError):
            self.act(self.conflict,"resolve")
        self.act(self.conflict,"acknowledge",actor="avery")
        row=self.item(self.conflict)
        self.assertEqual((row["status"],row["category"]),("attorney_acknowledged","conflict"))
        self.assertEqual(row["history"][-1]["actor"],"avery")
        with self.assertRaises(ValueError):
            self.act(self.conflict,"value_case",actor="avery")

    def test_model_outage_preserves_record_and_review(self):
        def broken():
            raise OSError("Synthetic model outage")
        w=Workflow(self.path,broken)
        key=w.register("morgan","DEMO-101",channel="Email",ref="FALLBACK",version=1,
                       received="2026-12-06",body="Synthetic model outage input")
        row=self.item(key)
        self.assertEqual((row["suggestion"],row["model"],row["status"]),("uncertain","unavailable","candidate"))
        self.act(key,"review",category="received")
        self.assertEqual(self.item(key)["category"],"received")

    def test_unsupported_and_mixed_language(self):
        model=NoteModel()
        for text in ("The printer jammed.", "The two dates disagree but the chart is incomplete."):
            self.assertEqual(model.suggest(text)[0],"uncertain")
        train=json.loads(TRAIN.read_text())
        holdout=json.loads(TRAIN.with_name("holdout.json").read_text())
        self.assertTrue({note.casefold() for note,_ in holdout}.isdisjoint(n.casefold() for v in train.values() for n in v))

    def test_invalid_due_has_no_side_effect(self):
        self.act(self.missing,"review",category="missing")
        with self.assertRaises(ValueError):
            self.act(self.missing,"assign",owner="riley",due="2026-13-01",next_action="Check")
        self.assertEqual(self.item(self.missing)["status"],"reviewed")
        self.assertEqual(len(self.item(self.missing)["history"]),2)

    def test_local_web_post_and_view(self):
        server=create_server(self.w,0)
        runner=Thread(target=server.serve_forever,kwargs={"poll_interval":.01},daemon=True)
        runner.start()
        self.addCleanup(server.server_close)
        self.addCleanup(runner.join,2)
        self.addCleanup(server.shutdown)
        with_http=HTTPConnection("127.0.0.1",server.server_port,timeout=3)
        self.addCleanup(with_http.close)
        def req(method,path="/",body=None):
            with_http.request(method,path,body)
            response=with_http.getresponse()
            return response.status, response.read().decode()
        start=perf_counter()
        status,html=req("GET")
        self.assertLess(perf_counter()-start,3)
        self.assertEqual(status,200)
        self.assertIn("Unreviewed candidate",html)
        token=re.search(r'name="token" value="([^"]+)"',html)[1]
        args={"actor":"morgan","matter":"DEMO-101","action":"review","item":self.missing,
              "category":"missing","reason":"<script>not markup</script>","token":token}
        self.assertEqual(req("POST",body=urlencode(dict(args,token="bad")))[0],403)
        self.assertEqual(req("POST",body=urlencode(args))[0],303)
        html=req("GET")[1]
        self.assertIn("Staff reviewed",html)
        self.assertIn("&lt;script&gt;",html)
        self.assertNotIn("<script>",html)
        self.assertEqual(req("GET","/?actor=morgan&matter=DEMO-202")[0],403)

if __name__ == "__main__":
    unittest.main()
