"""Loopback-only browser workbench for synthetic data."""
from argparse import ArgumentParser
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from secrets import token_urlsafe, compare_digest
from urllib.parse import parse_qs, urlencode, urlsplit
from .workflow import CHANNELS, CATEGORIES, DEMO_DATE, FINAL, PEOPLE, Workflow, seed

STATUS = {"candidate":"Unreviewed candidate","reviewed":"Staff reviewed","assigned":"Assigned",
          "resolved":"Resolved (operational)","rejected":"Rejected",
          "attorney_review":"Attorney review required","attorney_acknowledged":"Attorney acknowledged"}
CSS = """
*{box-sizing:border-box}html{color-scheme:light}body{background:#eef3f3;color:#142e36;
font:16px/1.5 system-ui,sans-serif;margin:0}main{max-width:1080px;margin:auto;padding:25px}
header{background:#102f37;color:#fff;padding:21px 0}header div{max-width:1080px;margin:auto;padding:0 25px}
h1{font-size:2.35rem;margin:.1em 0;letter-spacing:-.035em}h2{margin:0 0 .55em}
h3{margin:.25em 0 .55em}p{margin:.45em 0 .85em}.kicker{text-transform:uppercase;color:#a1e3d5;
font-size:.78em;letter-spacing:.13em;font-weight:700}section,article,.panel{background:#fff;border:1px solid #cad9db;
border-radius:12px;padding:17px;margin-bottom:15px}.grid{display:grid;grid-template-columns:1fr 1fr;gap:12px}
form{margin:.5em 0}label{display:block;margin-bottom:.42em;font-weight:600}input,select,textarea,button{font:inherit}
input,select,textarea{display:block;padding:.4em .55em;border:1px solid #718c92;border-radius:5px;
width:100%;background:#fff;color:#17323a;margin:.2em 0}button{margin:.3em 0;background:#125a51;
color:white;padding:.45em .85em;border:0;border-radius:6px;cursor:pointer;font-weight:700}
a{color:#145f55}small,.muted{color:#415e68}.badge{display:inline-block;background:#d9f2eb;color:#16423e;font-weight:700;
border-radius:5px;padding:2px 8px;margin-right:5px}.attention{background:#fae2cd;color:#642d0a}
blockquote{padding:.55em .8em;background:#edf5f4;border-left:4px solid #468176;margin:.5em 0;white-space:pre-wrap}
dl{display:grid;grid-template-columns:auto 1fr;gap:4px 12px;margin:.6em 0}dt{font-weight:700}dd{margin:0}
details{margin:.6em 0}summary{cursor:pointer;font-weight:650}.error{border-color:#a52c32;color:#86272c}
li{margin-bottom:.42em}pre{white-space:pre-wrap;overflow-wrap:anywhere}
@media(max-width:650px){.grid{grid-template-columns:1fr}h1{font-size:1.8rem}}
"""

def e(value):
    return escape(str(value if value is not None else "—"), quote=True)

def pick(name, values, selected=""):
    return '<select name="'+e(name)+'">' + "".join(
        '<option value="'+e(k)+'"'+(' selected' if k==selected else '')+'>'+e(v)+'</option>'
        for k,v in values) + '</select>'

def field(name,label,initial="",kind="text"):
    return f'<label>{e(label)}<input required type="{e(kind)}" name="{e(name)}" value="{e(initial)}"></label>'

def wrap(body):
    return f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>Matter Follow-Up Coordinator</title>
<style>{CSS}</style><header><div class="kicker">CEN 4010 · Local prototype</div>
<div><h1>Matter Follow-Up Coordinator</h1>Source-linked follow-up for an injury law office</div></header>
<main>{body}</main></html>"""

def render(workflow, token, actor, matter, error=""):
    person, role, matters = PEOPLE[actor]
    items = workflow.view(actor,matter,DEMO_DATE)
    context = "".join(f'<input type="hidden" name="{k}" value="{e(v)}">' for k,v in
                      (("token",token),("actor",actor),("matter",matter)))
    actions = '<form method="get" class="grid"><label>Demo identity'+pick("actor",[(k,v[0]) for k,v in PEOPLE.items()],actor)+         '</label><label>Matter'+pick("matter",[(m,m) for m in ("DEMO-101","DEMO-202")],matter)+         '</label><button>Open matter</button></form>'
    content = '<section><strong>Synthetic data only.</strong> Identity switching simulates access rules; this is not a sign-in. '+         'Timing display uses a fixed demo date of December 6, 2026.'+actions+'</section>'
    if error:
        content += '<p class="panel error" role="alert">'+e(error)+'</p>'
    if role == "staff":
        content += f"""<section><details><summary>Register a synthetic source</summary>
<form method="post">{context}<input type="hidden" name="action" value="register">
<div class="grid"><label>Channel{pick("channel",[(c,c) for c in CHANNELS])}</label>
{field("ref","Source reference")}{field("version","Version",1,"number")}
{field("received","Received date (demo)","2026-12-03","date")}</div>
<label>Source note<textarea required name="body" maxlength="1600" rows="3"></textarea></label>
<button>Register and suggest a category</button></form></details></section>"""
    content += f'<h2>{e(matter)} · {e(person)}</h2>'
    if not items:
        content += '<p>No follow-up items for this matter.</p>'
    for i in items:
        status = i["status"]
        path = []
        if role == "staff":
            if status in ("candidate","reviewed","assigned"):
                path.extend([("review","Review or correct"),("escalate","Escalate to attorney")])
            if status == "candidate":
                path.append(("reject","Reject candidate"))
            if status in ("reviewed","assigned") and i["category"] in ("missing","received"):
                path.append(("assign","Assign or reassign"))
            if status == "assigned" and i["category"] == "received":
                path.append(("resolve","Resolve operational task"))
        if role == "attorney" and status == "attorney_review":
            path.append(("acknowledge","Acknowledge handoff only"))
        content += f'<article><span class="badge {"attention" if status in ("candidate","attorney_review") else ""}">{e(STATUS[status])}</span>'
        if i["timing"]:
            content += f'<span class="badge {"attention" if i["timing"]=="Overdue" else ""}">{e(i["timing"])}</span>'
        content += f"""<h3>#{i['id']} · {e(i['ref'])}</h3>
<dl><dt>AI candidate</dt><dd>{e(i['suggestion'])} · <small>{e(i['signal'])}</small></dd>
<dt>Reviewed category</dt><dd>{e(i['category'])}</dd>
<dt>Next action</dt><dd>{e(i['next_action'] or ('Await attorney acknowledgement' if status == 'attorney_review' else None))}</dd>
<dt>Action owner</dt><dd>{e(PEOPLE[i['owner']][0] if i['owner'] else ('Attorney review queue' if status == 'attorney_review' else None))}</dd>
<dt>Operational due</dt><dd>{e(i['due'])}</dd><dt>Latest human note</dt><dd>{e(i['note'])}</dd></dl>
<details><summary>View source · {e(i['channel'])} · v{i['version']} · {e(i['received'])}</summary>
<blockquote>{e(i['body'])}</blockquote><small>SHA-256 {e(i['digest'])} · Model {e(i['model'])}</small></details>"""
        for action, name in path:
            content += f'<details><summary>{name}</summary><form method="post">{context}<input type="hidden" name="item" value="{i["id"]}"><input type="hidden" name="action" value="{action}">'
            if action == "review":
                content += "<label>Staff category"+pick("category",[(c,c) for c in CATEGORIES],i["category"] or i["suggestion"])+"</label>"
            if action == "assign":
                content += '<label>Responsible staff'+pick("owner",[(k,v[0]) for k,v in PEOPLE.items() if v[1]=="staff" and matter in v[2]],i["owner"])+'</label>'
                content += field("due","Operational due date",i["due"] or "", "date") + field("next_action","Next operational action",i["next_action"] or "")
            if action == "resolve":
                content += '<label>Supporting source'+pick("support",[(str(j["source_id"]),f"{j['ref']} v{j['version']}") for j in items])+'</label>'
            content += field("reason","Reason or follow-up note") + f"<button>{name}</button></form></details>"
        content += "<details><summary>Audit history</summary><ol>"
        for event in i["history"]:
            content += f"<li>{e(event['action'])} by {e(event['actor'])} · {e(event['at'])}<br>{e(event['reason'])}"
            content += f"<details><summary>Before and after</summary><pre>{e(event['before_json'])}\n→ {e(event['after_json'])}</pre></details></li>"
        content += '</ol></details></article>'
    return wrap(content)

def create_server(workflow, port=8000):
    token = token_urlsafe(24)
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):
            pass

        def send_html(self,status,body):
            raw = body.encode()
            self.send_response(status)
            self.send_header("Content-Type","text/html; charset=utf-8")
            self.send_header("Content-Length",str(len(raw)))
            self.send_header("Cache-Control","no-store")
            self.send_header("Content-Security-Policy","default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'")
            self.end_headers()
            self.wfile.write(raw)

        def permitted(self):
            if self.headers.get("Host") not in (f"127.0.0.1:{self.server.server_port}",f"localhost:{self.server.server_port}"):
                self.send_html(403,wrap("<p>Open this demo through its loopback URL.</p>"))
                return False
            return True

        @staticmethod
        def args(text):
            return {k:v[-1] for k,v in parse_qs(text,keep_blank_values=True,max_num_fields=24).items()}

        def screen(self,args,status=200,error=""):
            actor,matter = args.get("actor","morgan"),args.get("matter","DEMO-101")
            try:
                self.send_html(status,render(workflow,token,actor,matter,error))
            except (PermissionError,KeyError):
                self.send_html(403,wrap('<p class="panel error">This demo identity cannot access that matter.</p><a href="/">Return to demo</a>'))

        def do_GET(self):
            if not self.permitted():
                return
            url = urlsplit(self.path)
            if url.path != "/":
                self.send_html(404,wrap("<p>Page not found.</p>"))
                return
            try:
                self.screen(self.args(url.query))
            except ValueError:
                self.send_html(400,wrap("<p>Invalid query.</p>"))

        def do_POST(self):
            if not self.permitted():
                return
            if self.path != "/":
                self.send_html(404,wrap("<p>Page not found.</p>"))
                return
            try:
                size = int(self.headers.get("Content-Length",0))
                if size < 1 or size > 10000:
                    raise ValueError
                args = self.args(self.rfile.read(size).decode())
            except (ValueError,UnicodeError):
                self.send_html(400,wrap("<p>Invalid form request.</p>"))
                return
            if not compare_digest(args.get("token","").encode(),token.encode()):
                self.send_html(403,wrap("<p>Invalid form token. Reopen the workbench.</p>"))
                return
            actor,matter,action = (args.get(k,"") for k in ("actor","matter","action"))
            try:
                if action == "register":
                    workflow.register(actor,matter,channel=args.get("channel",""),ref=args.get("ref",""),
                                      version=int(args.get("version","0")),received=args.get("received",""),
                                      body=args.get("body",""))
                else:
                    workflow.act(actor,matter,int(args.get("item","0")),action,
                                 **{k:args.get(k,"") for k in ("reason","category","owner","due","next_action","support")})
            except (ValueError,PermissionError) as error:
                self.screen(args,403 if isinstance(error,PermissionError) else 400,str(error))
                return
            self.send_response(303)
            self.send_header("Location","/?"+urlencode({"actor":actor,"matter":matter}))
            self.end_headers()
    return ThreadingHTTPServer(("127.0.0.1",port),Handler)

def main():
    p=ArgumentParser(description=__doc__)
    p.add_argument("--db",default="demo.sqlite3")
    p.add_argument("--port",type=int,default=8000)
    p.add_argument("--empty",action="store_true",help="Do not seed synthetic notes")
    args=p.parse_args()
    workflow=Workflow(args.db)
    if not args.empty:
        seed(workflow)
    with create_server(workflow,args.port) as server:
        print(f"Open http://127.0.0.1:{server.server_port}  (Ctrl+C to stop)", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass

if __name__ == "__main__":
    main()
