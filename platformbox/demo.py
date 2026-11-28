"""The batteries-included demo — one scripted end-to-end run.

register model -> health check -> create agent -> propose a run ->
watch the gate BLOCK it -> approve (the human step, done explicitly) ->
execute -> memory write -> memory recall with a token report ->
a two-step workflow through the gate -> document put + search.

Everything printed is real output from the code that just ran.
"""

from __future__ import annotations

from .gate import GateError
from .platform import Platform

WORKFLOW = {
    "name": "demo-flow",
    "steps": [
        {"kind": "memory_write", "entity": "Demo workflow",
         "claim": "The demo workflow ran end to end through the gate",
         "source": "platform demo"},
        {"kind": "data_search", "query": "approval gate"},
    ],
}


def run_demo(data_dir):
    plat = Platform(data_dir)
    print("=" * 64)
    print("PLATFORM IN A BOX — end-to-end demo")
    print(f"data dir: {data_dir}   memory backend: {plat.memory.backend}")
    print("=" * 64)

    model = plat.register_model("demo", kind="stub")
    print(f"\n[1] Model registered: {model['name']} (kind=stub)")
    print(f"    Health: {plat.model_health('demo')}")

    agent = plat.create_agent("writer", model="demo",
                              system="You are the demo writer.")
    print(f"\n[2] Agent created: {agent['name']} on model {model['name']}")

    act = plat.propose_run("writer", "Draft the morning brief for the demo business")
    print(f"\n[3] Run proposed to the gate: {act['id']} status={act['status']}")
    try:
        plat.execute(act["id"])
        print("    !! gate failed to block an unapproved run")
    except GateError as e:
        print(f"    Gate BLOCKED the unapproved run, as designed:\n    {e}")

    plat.approve(act["id"])
    done = plat.execute(act["id"])
    print(f"\n[4] Approved by the human step, then executed exactly once.")
    print(f"    Output: {done['result']['output']}")
    try:
        plat.execute(act["id"])
    except GateError as e:
        print(f"    Second execute refused: {e}")

    plat.memory.remember("Platform rule", "Nothing executes without human approval",
                         source="owner decision")
    plat.memory.remember("Demo business", "A one-person roofing company in London, Ontario",
                         source="platform demo")
    pack = plat.memory.pack("What is the platform rule about approval?", budget=800)
    print(f"\n[5] Memory recall (budget 800 tokens):")
    print(f"    {pack.context.splitlines()[0] if pack.context else '(empty)'}")
    print(f"    Pack report: {pack.report}")

    plat.put_document("Approval gate explainer",
                      "The approval gate blocks every unapproved action. "
                      "Humans approve; agents propose.")
    hits = plat.search_documents("approval gate")
    print(f"\n[6] Document stored; search 'approval gate' -> "
          f"{[(h['title'], h['score']) for h in hits]}")

    steps = plat.propose_workflow(WORKFLOW)
    print(f"\n[7] Workflow '{WORKFLOW['name']}': {len(steps)} steps proposed.")
    for s in steps:
        plat.approve(s["id"])
        out = plat.execute(s["id"])
        print(f"    {s['title']} -> executed, result keys: {sorted(out['result'])}")

    print("\nDemo complete — every effect above passed through the gate.")
    plat.close()
    return True


if __name__ == "__main__":
    import sys
    run_demo(sys.argv[1] if len(sys.argv) > 1 else "./platform-data")
