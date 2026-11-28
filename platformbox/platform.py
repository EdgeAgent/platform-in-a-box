"""The Platform facade — the one object the CLI, the API and the demo
all drive. Everything the platform can do is reachable from here, which
is what makes "one API surface" true instead of a slogan.
"""

from __future__ import annotations

from . import gate, models, workflows as wf_mod
from .data import search as data_search
from .memory import PlatformMemory
from .state import State


class Platform:
    def __init__(self, path):
        self.state = State(path)
        self.memory = PlatformMemory(path)

    # -- models ---------------------------------------------------------
    def register_model(self, name, kind="stub", base_url=None, model_name=None):
        row = self.state.add_model(name, kind, base_url, model_name)
        return row

    def list_models(self):
        return self.state.list_models()

    def model_health(self, model_id):
        row = self.state.get_model(model_id)
        if row is None:
            raise gate.GateError(f"No model '{model_id}'.")
        return {"model": row["name"], "kind": row["kind"],
                "healthy": models.adapter_for(row).health()}

    # -- agents -----------------------------------------------------------
    def create_agent(self, name, model, system=""):
        row = self.state.get_model(model)
        if row is None:
            raise gate.GateError(f"No model '{model}' — register it first.")
        return self.state.add_agent(name, row["id"], system)

    def list_agents(self):
        return self.state.list_agents()

    def propose_run(self, agent, prompt):
        ag = self.state.get_agent(agent)
        if ag is None:
            raise gate.GateError(f"No agent '{agent}'.")
        return gate.propose(
            self.state, kind="agent_run",
            title=f"{ag['name']}: {prompt[:60]}",
            payload={"agent_id": ag["id"], "prompt": prompt})

    # -- gate ---------------------------------------------------------------
    def propose(self, kind, title, payload):
        return gate.propose(self.state, kind=kind, title=title, payload=payload)

    def approve(self, action_id):
        return gate.approve(self.state, action_id)

    def reject(self, action_id):
        return gate.reject(self.state, action_id)

    def list_actions(self, status=None):
        return self.state.list_actions(status)

    def execute(self, action_id):
        """THE choke point. Dispatches the effect for an approved action."""
        return gate.execute(self.state, action_id, self._dispatch)

    # -- workflows ------------------------------------------------------------
    def propose_workflow(self, workflow: dict):
        actions = []
        for i, step in enumerate(workflow["steps"]):
            actions.append(gate.propose(
                self.state, kind="workflow_step",
                title=f"{workflow['name']} step {i + 1}: {step['kind']}",
                payload={"workflow": workflow["name"], "index": i, "step": step}))
        return actions

    def propose_workflow_file(self, path):
        return self.propose_workflow(wf_mod.load_workflow(path))

    # -- data -------------------------------------------------------------------
    def put_document(self, title, body):
        return self.state.add_document(title, body)

    def search_documents(self, query, limit=10):
        return data_search(self.state, query, limit)

    # -- effect dispatch (only ever called from gate.execute) -------------------
    def _dispatch(self, action):
        kind, payload = action["kind"], action["payload"]
        if kind == "agent_run":
            return self._run_agent(payload)
        if kind == "workflow_step":
            return self._run_step(payload["step"])
        raise gate.GateError(f"No effect registered for kind '{kind}'.")

    def _run_agent(self, payload):
        ag = self.state.get_agent(payload["agent_id"])
        row = self.state.get_model(ag["model_id"])
        adapter = models.adapter_for(row)
        prompt = payload["prompt"]
        if ag.get("system"):
            prompt = ag["system"] + "\n\n" + prompt
        text = adapter.generate(prompt)
        self.memory.log("happened", f"Agent {ag['name']} ran on model {row['name']}",
                        source="platform runtime")
        return {"agent": ag["name"], "model": row["name"], "output": text}

    def _run_step(self, step):
        kind = step["kind"]
        if kind == "model":
            ag = self.state.get_agent(step["agent"])
            if ag is None:
                raise gate.GateError(f"Workflow step names unknown agent '{step['agent']}'.")
            return self._run_agent({"agent_id": ag["id"], "prompt": step["prompt"]})
        if kind == "memory_write":
            fid = self.memory.remember(step["entity"], step["claim"],
                                       source=step.get("source", "workflow"))
            return {"fact_id": str(fid)}
        if kind == "memory_recall":
            pack = self.memory.pack(step["task"], budget=step.get("budget", 800))
            return {"context": pack.context, "report": pack.report}
        if kind == "data_put":
            doc = self.put_document(step["title"], step["body"])
            return {"document_id": doc["id"]}
        if kind == "data_search":
            return {"results": self.search_documents(step["query"])}
        raise gate.GateError(f"Unknown step kind '{kind}'.")

    def close(self):
        self.memory.close()
        self.state.close()
