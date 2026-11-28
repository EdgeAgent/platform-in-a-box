"""HTTP API — standard library only (http.server).

    GET  /health
    GET  /models            POST /models {name, kind, base_url?, model_name?}
    GET  /models/health?name=<name>
    GET  /agents            POST /agents {name, model, system?}
    GET  /actions?status=   POST /actions {kind, title, payload}
    POST /actions/<id>/approve | /reject | /execute
    POST /memory/remember {entity, claim, source}
    GET  /memory/pack?task=..&budget=..
    POST /data/docs {title, body}
    GET  /data/search?q=..

Execution still goes through the gate: POSTing an execute for an
unapproved action returns 403 with the gate's refusal, verbatim.
"""

from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

from .gate import GateError


def make_handler(platform):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):  # keep the server quiet
            pass

        def _send(self, code, obj):
            body = json.dumps(obj).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _body(self):
            n = int(self.headers.get("Content-Length") or 0)
            return json.loads(self.rfile.read(n) or b"{}")

        def do_GET(self):
            u = urlparse(self.path)
            q = parse_qs(u.query)
            try:
                if u.path == "/health":
                    self._send(200, {"ok": True, "memory_backend": platform.memory.backend})
                elif u.path == "/models":
                    self._send(200, platform.list_models())
                elif u.path == "/models/health":
                    self._send(200, platform.model_health(q["name"][0]))
                elif u.path == "/agents":
                    self._send(200, platform.list_agents())
                elif u.path == "/actions":
                    self._send(200, platform.list_actions(q.get("status", [None])[0]))
                elif u.path == "/memory/pack":
                    pack = platform.memory.pack(q["task"][0],
                                                budget=int(q.get("budget", ["1000"])[0]))
                    self._send(200, {"context": pack.context, "report": pack.report})
                elif u.path == "/data/search":
                    self._send(200, platform.search_documents(q["q"][0]))
                else:
                    self._send(404, {"error": "not found"})
            except GateError as e:
                self._send(400, {"error": str(e)})
            except (KeyError, IndexError):
                self._send(400, {"error": "missing query parameter"})

        def do_POST(self):
            u = urlparse(self.path)
            try:
                if u.path == "/models":
                    b = self._body()
                    self._send(201, platform.register_model(
                        b["name"], b.get("kind", "stub"),
                        b.get("base_url"), b.get("model_name")))
                elif u.path == "/agents":
                    b = self._body()
                    self._send(201, platform.create_agent(
                        b["name"], b["model"], b.get("system", "")))
                elif u.path == "/actions":
                    b = self._body()
                    self._send(201, platform.propose(
                        b["kind"], b["title"], b.get("payload", {})))
                elif u.path.startswith("/actions/"):
                    parts = u.path.strip("/").split("/")
                    action_id, verb = parts[1], parts[2]
                    if verb == "approve":
                        self._send(200, platform.approve(action_id))
                    elif verb == "reject":
                        self._send(200, platform.reject(action_id))
                    elif verb == "execute":
                        self._send(200, platform.execute(action_id))
                    else:
                        self._send(404, {"error": "not found"})
                elif u.path == "/memory/remember":
                    b = self._body()
                    fid = platform.memory.remember(b["entity"], b["claim"], b["source"])
                    self._send(201, {"fact_id": str(fid)})
                elif u.path == "/data/docs":
                    b = self._body()
                    self._send(201, platform.put_document(b["title"], b["body"]))
                else:
                    self._send(404, {"error": "not found"})
            except GateError as e:
                self._send(403, {"error": str(e)})
            except KeyError as e:
                self._send(400, {"error": f"missing field {e}"})

    return Handler


def serve(platform, host="127.0.0.1", port=8765):
    server = ThreadingHTTPServer((host, port), make_handler(platform))
    print(f"Platform in a Box API on http://{host}:{port}  (Ctrl-C to stop)")
    server.serve_forever()
    return server
