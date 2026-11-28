import io
import json
import tempfile
import threading
import unittest
import urllib.request
from contextlib import redirect_stdout
from pathlib import Path

from platformbox import Platform, GateError
from platformbox import gate, models
from platformbox.cli import main as cli_main
from platformbox.workflows import load_workflow


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.plat = Platform(self.tmp)
        self.plat.register_model("demo", kind="stub")
        self.plat.create_agent("writer", model="demo")

    def tearDown(self):
        self.plat.close()


class TestModels(Base):
    def test_register_and_list(self):
        names = [m["name"] for m in self.plat.list_models()]
        self.assertEqual(names, ["demo"])

    def test_stub_health(self):
        self.assertTrue(self.plat.model_health("demo")["healthy"])

    def test_stub_generate_is_labelled(self):
        out = models.StubModel("x").generate("hello world")
        self.assertIn("[stub model", out)

    def test_ollama_health_false_when_unreachable(self):
        m = models.OllamaModel("llama3", "http://127.0.0.1:59999")
        self.assertFalse(m.health())

    def test_agent_requires_registered_model(self):
        with self.assertRaises(GateError):
            self.plat.create_agent("ghost", model="nope")


class TestGate(Base):
    def test_execute_blocks_pending(self):
        act = self.plat.propose_run("writer", "do a thing")
        with self.assertRaises(GateError):
            self.plat.execute(act["id"])

    def test_approve_then_execute_runs_once(self):
        act = self.plat.propose_run("writer", "draft something")
        self.plat.approve(act["id"])
        done = self.plat.execute(act["id"])
        self.assertEqual(done["status"], "executed")
        self.assertIn("output", done["result"])

    def test_no_double_execution(self):
        act = self.plat.propose_run("writer", "draft something")
        self.plat.approve(act["id"])
        self.plat.execute(act["id"])
        with self.assertRaises(GateError):
            self.plat.execute(act["id"])

    def test_rejected_never_executes(self):
        act = self.plat.propose_run("writer", "draft something")
        self.plat.reject(act["id"])
        with self.assertRaises(GateError):
            self.plat.execute(act["id"])

    def test_approve_non_pending_raises(self):
        act = self.plat.propose_run("writer", "draft something")
        self.plat.approve(act["id"])
        with self.assertRaises(GateError):
            self.plat.approve(act["id"])

    def test_unknown_action_raises(self):
        with self.assertRaises(GateError):
            gate.approve(self.plat.state, "act_nope")


class TestWorkflows(Base):
    def test_workflow_steps_run_in_order_through_gate(self):
        wf = {"name": "t", "steps": [
            {"kind": "data_put", "title": "Doc A", "body": "alpha gate"},
            {"kind": "data_search", "query": "gate"},
        ]}
        acts = self.plat.propose_workflow(wf)
        self.assertEqual(len(acts), 2)
        with self.assertRaises(GateError):
            self.plat.execute(acts[0]["id"])
        results = []
        for a in acts:
            self.plat.approve(a["id"])
            results.append(self.plat.execute(a["id"])["result"])
        self.assertIn("document_id", results[0])
        self.assertEqual(results[1]["results"][0]["title"], "Doc A")

    def test_workflow_file_loads_and_validates(self):
        p = Path(self.tmp) / "wf.json"
        p.write_text(json.dumps({"name": "x", "steps": [{"kind": "bogus"}]}))
        with self.assertRaises(ValueError):
            load_workflow(p)

    def test_model_step_uses_agent(self):
        wf = {"name": "t2", "steps": [
            {"kind": "model", "agent": "writer", "prompt": "hi there"}]}
        acts = self.plat.propose_workflow(wf)
        self.plat.approve(acts[0]["id"])
        out = self.plat.execute(acts[0]["id"])["result"]
        self.assertEqual(out["agent"], "writer")


class TestData(Base):
    def test_put_and_search_ranks_title_hits(self):
        self.plat.put_document("Gate notes", "nothing here")
        self.plat.put_document("Other", "the gate gate gate")
        hits = self.plat.search_documents("gate")
        self.assertEqual(hits[0]["title"], "Gate notes")

    def test_search_no_match(self):
        self.plat.put_document("A", "apples")
        self.assertEqual(self.plat.search_documents("zebras"), [])


class TestMemory(Base):
    def test_backend_is_real_memorybox_in_this_env(self):
        self.assertEqual(self.plat.memory.backend, "memory-in-a-box")

    def test_remember_and_pack(self):
        self.plat.memory.remember("Rule", "Nothing executes without approval",
                                  source="test")
        pack = self.plat.memory.pack("approval rule", budget=800)
        self.assertIn("approval", pack.context.lower())
        self.assertIn("packed_tokens", pack.report)

    def test_remember_requires_source(self):
        with self.assertRaises(Exception):
            self.plat.memory.remember("X", "Y", source="")


class TestAPI(Base):
    def test_http_roundtrip_and_gate_403(self):
        from platformbox.api import make_handler
        from http.server import ThreadingHTTPServer
        server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(self.plat))
        port = server.server_address[1]
        t = threading.Thread(target=server.serve_forever, daemon=True)
        t.start()
        base = f"http://127.0.0.1:{port}"

        def call(method, path, body=None):
            data = json.dumps(body).encode() if body is not None else None
            req = urllib.request.Request(base + path, data=data, method=method,
                                         headers={"Content-Type": "application/json"})
            try:
                with urllib.request.urlopen(req, timeout=5) as r:
                    return r.status, json.loads(r.read())
            except urllib.error.HTTPError as e:
                return e.code, json.loads(e.read())

        code, health = call("GET", "/health")
        self.assertEqual(code, 200)
        self.assertTrue(health["ok"])
        code, act = call("POST", "/actions",
                         {"kind": "agent_run", "title": "t",
                          "payload": {"agent_id": self.plat.state.get_agent("writer")["id"],
                                      "prompt": "hello api"}})
        self.assertEqual(code, 201)
        code, err = call("POST", f"/actions/{act['id']}/execute")
        self.assertEqual(code, 403)
        self.assertIn("BLOCKED", err["error"])
        code, _ = call("POST", f"/actions/{act['id']}/approve")
        self.assertEqual(code, 200)
        code, done = call("POST", f"/actions/{act['id']}/execute")
        self.assertEqual(code, 200)
        self.assertEqual(done["status"], "executed")
        server.shutdown()


class TestCLIAndDemo(Base):
    def test_cli_model_and_agent_flow(self):
        d = tempfile.mkdtemp()
        buf = io.StringIO()
        with redirect_stdout(buf):
            self.assertEqual(cli_main(["--data", d, "model", "register",
                                       "--name", "m1", "--kind", "stub"]), 0)
            self.assertEqual(cli_main(["--data", d, "model", "list"]), 0)
            self.assertEqual(cli_main(["--data", d, "agent", "create",
                                       "--name", "a1", "--model", "m1"]), 0)
        self.assertIn("m1", buf.getvalue())

    def test_demo_runs(self):
        from platformbox.demo import run_demo
        buf = io.StringIO()
        with redirect_stdout(buf):
            run_demo(tempfile.mkdtemp())
        out = buf.getvalue()
        self.assertIn("Gate BLOCKED", out)
        self.assertIn("Demo complete", out)


if __name__ == "__main__":
    unittest.main()
