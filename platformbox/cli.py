"""CLI — everything the platform can do, from one command.

    platformbox --data ./platform demo
    platformbox --data ./platform model register --name demo --kind stub
    platformbox --data ./platform model list
    platformbox --data ./platform agent create --name writer --model demo
    platformbox --data ./platform run writer "Draft the morning brief"
    platformbox --data ./platform queue
    platformbox --data ./platform approve <action_id>
    platformbox --data ./platform execute <action_id>
    platformbox --data ./platform workflow examples/demo-workflow.json
    platformbox --data ./platform remember --entity X --claim Y --source Z
    platformbox --data ./platform recall "task text"
    platformbox --data ./platform doc put --title T --body B
    platformbox --data ./platform search "query"
    platformbox --data ./platform serve --port 8765
"""

from __future__ import annotations

import argparse
import json
import sys

from .gate import GateError
from .platform import Platform


def _print(obj):
    print(json.dumps(obj, indent=1, default=str))


def main(argv=None):
    p = argparse.ArgumentParser(prog="platformbox")
    p.add_argument("--data", default="./platform-data",
                   help="platform directory (default ./platform-data)")
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("demo", help="run the scripted end-to-end demo")

    pm = sub.add_parser("model")
    pms = pm.add_subparsers(dest="sub", required=True)
    r = pms.add_parser("register")
    r.add_argument("--name", required=True)
    r.add_argument("--kind", default="stub", choices=["stub", "ollama"])
    r.add_argument("--base-url")
    r.add_argument("--model-name")
    pms.add_parser("list")
    h = pms.add_parser("health")
    h.add_argument("--name", required=True)

    pa = sub.add_parser("agent")
    pas = pa.add_subparsers(dest="sub", required=True)
    c = pas.add_parser("create")
    c.add_argument("--name", required=True)
    c.add_argument("--model", required=True)
    c.add_argument("--system", default="")
    pas.add_parser("list")

    rn = sub.add_parser("run", help="propose an agent run to the gate")
    rn.add_argument("agent")
    rn.add_argument("prompt")

    sub.add_parser("queue", help="list gate queue")
    ap = sub.add_parser("approve")
    ap.add_argument("action_id")
    rj = sub.add_parser("reject")
    rj.add_argument("action_id")
    ex = sub.add_parser("execute")
    ex.add_argument("action_id")

    w = sub.add_parser("workflow", help="propose a workflow file's steps to the gate")
    w.add_argument("file")

    rm = sub.add_parser("remember")
    rm.add_argument("--entity", required=True)
    rm.add_argument("--claim", required=True)
    rm.add_argument("--source", required=True)
    rc = sub.add_parser("recall")
    rc.add_argument("task")
    rc.add_argument("--budget", type=int, default=1000)

    dp = sub.add_parser("doc")
    dps = dp.add_subparsers(dest="sub", required=True)
    dpp = dps.add_parser("put")
    dpp.add_argument("--title", required=True)
    dpp.add_argument("--body", required=True)

    s = sub.add_parser("search")
    s.add_argument("query")

    sv = sub.add_parser("serve")
    sv.add_argument("--host", default="127.0.0.1")
    sv.add_argument("--port", type=int, default=8765)

    args = p.parse_args(argv)

    if args.cmd == "demo":
        from .demo import run_demo
        run_demo(args.data)
        return 0

    plat = Platform(args.data)
    try:
        if args.cmd == "model":
            if args.sub == "register":
                _print(plat.register_model(args.name, args.kind,
                                           args.base_url, args.model_name))
            elif args.sub == "list":
                _print(plat.list_models())
            elif args.sub == "health":
                _print(plat.model_health(args.name))
        elif args.cmd == "agent":
            if args.sub == "create":
                _print(plat.create_agent(args.name, args.model, args.system))
            elif args.sub == "list":
                _print(plat.list_agents())
        elif args.cmd == "run":
            act = plat.propose_run(args.agent, args.prompt)
            _print({"proposed": act["id"], "status": act["status"],
                    "next": f"platformbox approve {act['id']} && platformbox execute {act['id']}"})
        elif args.cmd == "queue":
            _print(plat.list_actions())
        elif args.cmd == "approve":
            _print(plat.approve(args.action_id))
        elif args.cmd == "reject":
            _print(plat.reject(args.action_id))
        elif args.cmd == "execute":
            _print(plat.execute(args.action_id))
        elif args.cmd == "workflow":
            _print([{"id": a["id"], "title": a["title"], "status": a["status"]}
                    for a in plat.propose_workflow_file(args.file)])
        elif args.cmd == "remember":
            _print({"fact_id": str(plat.memory.remember(args.entity, args.claim, args.source))})
        elif args.cmd == "recall":
            pack = plat.memory.pack(args.task, budget=args.budget)
            print(pack.context)
            _print(pack.report)
        elif args.cmd == "doc":
            _print(plat.put_document(args.title, args.body))
        elif args.cmd == "search":
            _print(plat.search_documents(args.query))
        elif args.cmd == "serve":
            from .api import serve
            serve(plat, args.host, args.port)
    except GateError as e:
        print(f"GATE: {e}", file=sys.stderr)
        return 2
    finally:
        if args.cmd != "serve":
            plat.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
