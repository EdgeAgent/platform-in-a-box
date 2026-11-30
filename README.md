![Platform in a Box — one machine, one gate](assets/banner.png)

# Platform in a Box

<img align="right" src="assets/icon.png" alt="Platform in a Box icon" width="110">

![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![Tests](https://img.shields.io/badge/tests-22%20passing-brightgreen)
![Dependencies](https://img.shields.io/badge/dependencies-0%20(stdlib%20only)-brightgreen)
![Kubernetes](https://img.shields.io/badge/kubernetes-none-brightgreen)
![License](https://img.shields.io/badge/license-MIT-green)

![Platform in a Box — real demo run: the gate blocks an unapproved run, approves, executes exactly once, then refuses a second run](assets/demo.png)

<p align="center">
  <a href="https://github.com/EdgeAgent/memory-in-a-box"><strong>Memory in a Box</strong></a> ·
  <a href="https://github.com/EdgeAgent/agent-company-os"><strong>Company OS</strong></a> ·
  <a href="https://github.com/EdgeAgent"><strong>Edge Agency on GitHub</strong></a>
</p>

**A sovereign AI platform that fits on one machine.** Models, agents,
workflows, memory and data — running locally, started with one command,
with a human approval gate enforced in code. No Kubernetes, no clusters,
no helmfiles, no platform team.

Orama Lake's pitch is "own your AI." The idea is right. The delivery is
an enterprise platform: management clusters that create leaf clusters,
a C++ codebase, a stack meant to replace Palantir, Databricks, Snowflake
and GitHub at once. Most people who want sovereign AI don't need a fleet.
They need one machine that works. This is that.

## Quickstart (verified from a clean directory)

```bash
python3 -m platformbox --data ./platform-data demo
```

That's the whole install story for the demo: no `pip install` needed to
run from the repo, no services to start, no keys. The demo registers a
model, creates an agent, proposes a run — and you watch the gate **block**
it, approve it, execute it exactly once, write and recall memory, store
and search a document, and run a two-step workflow through the same gate.

Real demo output (abridged, from an actual run):

```
[1] Model registered: demo (kind=stub)   Health: healthy=True
[3] Run proposed to the gate: status=pending
    Gate BLOCKED the unapproved run, as designed:
    BLOCKED: ... has status 'pending'. Nothing executes without human approval.
[4] Approved by the human step, then executed exactly once.
    Second execute refused: BLOCKED: ... already executed — no double-execution.
[6] Document stored; search 'approval gate' -> [('Approval gate explainer', 6)]
[7] Workflow 'demo-flow': 2 steps proposed -> both approved -> both executed
Demo complete — every effect above passed through the gate.
```

The demo model is a **stub**: deterministic, clearly labelled, zero
external deps — it exists so the platform around it can be proven
anywhere. Register a real local model with `--kind ollama` and the same
agents, gate and workflows run against it unchanged.

## What you get

| Piece | What it does |
|---|---|
| **Model layer** | One adapter interface (`generate` / `health`). Ships with the built-in stub and an Ollama-style HTTP adapter (`/api/generate`, `/api/tags`). A registry: register, list, health-check. |
| **Approval gate** | The signature piece. Agents and workflows only *propose*. `gate.execute` is the single choke point: unapproved → refused, rejected → refused, already executed → refused (no double-execution). |
| **Agent runtime** | Agents bind a name, a model and a system prompt. A run is a gate action; the model is only ever called from inside an approved execution. |
| **Workflow engine** | A workflow is a plain JSON file (`examples/demo-workflow.json`). Step kinds: `model`, `memory_write`, `memory_recall`, `data_put`, `data_search`. Every step is its own gate action, in file order. |
| **Memory** | [Memory in a Box](https://github.com/EdgeAgent/memory-in-a-box) plugged in through its public API — sourced facts, corrections that supersede, budget-packed recall with a printed token report. (Falls back to a minimal built-in adapter if the package isn't present, and tells you which backend is live.) |
| **Data** | Documents in the same SQLite file as everything else, with deterministic keyword search (title-weighted). No external service. |
| **One API surface** | Everything above is reachable three ways: the Python `Platform` facade, the CLI, and a stdlib HTTP API. If the platform can do it, a person, a script, or another agent can do it. |

## Architecture

```mermaid
flowchart TB
    CLI["CLI — platformbox"] --> FACADE["Platform facade"]
    API["HTTP API — stdlib http.server"] --> FACADE
    DEMO["Demo script"] --> FACADE
    FACADE --> GATE{"APPROVAL GATE<br/>propose → approve → execute<br/>single choke point"}
    GATE -->|approved only| DISPATCH["Effect dispatch"]
    DISPATCH --> AGENTS["Agent runtime"]
    DISPATCH --> WF["Workflow steps"]
    AGENTS --> MODELS["Model adapters<br/>stub · ollama"]
    WF --> MODELS
    WF --> MEM["Memory in a Box"]
    WF --> DATA["Document store + search"]
    FACADE --> STATE[("platform.db — SQLite<br/>models · agents · gate queue · documents")]
    GATE --> STATE
```

One directory is the whole platform:

```
platform-data/
  platform.db     models, agents, gate queue, documents (SQLite)
  memory/         the Memory in a Box directory (facts, episodes, skills)
```

## Everyday use

```bash
P="python3 -m platformbox --data ./platform-data"

$P model register --name local --kind ollama --model-name llama3   # or --kind stub
$P model health --name local
$P agent create --name writer --model local --system "You write briefs."
$P run writer "Draft the morning brief"        # -> proposes to the gate, prints the action id
$P queue                                       # what's waiting for a human
$P approve <action_id>
$P execute <action_id>                         # runs once, result stored on the action
$P workflow examples/demo-workflow.json        # propose every step
$P remember --entity "Pricing" --claim "Flat monthly price" --source "owner decision"
$P recall "What is the pricing rule?"
$P doc put --title "Gate notes" --body "Humans approve; agents propose."
$P search "gate"
$P serve --port 8765                           # HTTP API on 127.0.0.1
```

Or install it (`pip install .`) and use the `platformbox` command.

**Dependencies: zero.** Everything is Python standard library — SQLite,
`http.server`, `urllib`. That is a deliberate choice, not an oversight:
a sovereign platform that needs a package registry to install isn't
sovereign. If a future feature genuinely needs a dependency, it will be
named and justified here.

## Why this over Orama Lake

Factual contrasts, checked against Orama Lake's own README (Nov 2026):

| | Orama Lake | Platform in a Box |
|---|---|---|
| **Runs on** | Kubernetes — a management cluster that creates and manages "leaf" clusters; install is a helmfile or a cluster script | One machine, one process, one SQLite file |
| **Time to first run** | Stand up a cluster, then design/train/ship | One command (`demo`) — seconds, no install |
| **Codebase** | "Almost exclusively modern C++ (C++26)" | Readable Python, stdlib only — audit it in an afternoon |
| **Agent safety** | Agents "trained with verifiable rewards" — a training-time property | An approval gate enforced **in code at run time**: nothing executes unapproved, nothing executes twice |
| **Memory** | Part of a platform ensemble | Memory in a Box: human-readable on disk, every fact carries its source, recall reports packed-vs-naive tokens every time |
| **Scope** | Aims to replace Palantir, Databricks, Snowflake, GitHub… | Deliberately the 20% a one-machine operator actually uses |

## Honest limits — what's NOT in v1

- **No model training.** Orama trains models; v1 serves them. Training
  is roadmap, not a claim.
- **No GPU kernels, no distributed anything.** One machine is the point.
  If you outgrow one machine, you've outgrown v1 — said plainly.
- **The stub model is not an LLM.** It proves the platform; real answers
  need a real local runtime (Ollama adapter included, untested against a
  live Ollama in CI — health-check failure paths are tested).
- **Keyword search, not vector search.** Deterministic token overlap.
  It will miss paraphrases an embedding index would catch.
- **Memory savings start at ~0%.** On the demo's tiny store the recall
  pack measured 83 packed vs 83 naive tokens — everything fit, so
  nothing was saved. The packer's savings grow with the store (Memory in
  a Box's own seeded demo measures 74.3% on a fuller store); day zero
  honesty beats a dressed-up number.
- **No auth on the HTTP API.** It binds to 127.0.0.1 by default; treat
  anything wider as your own network decision.
- **Single-process state.** SQLite with a lock — fine for one operator,
  not a multi-tenant service.

## Tests

```bash
python3 -m unittest discover -s tests   # 22 tests
```

Covering: model registry + adapter health (including the unreachable-
Ollama path), the gate (blocked pending, rejected never runs, no
double-execution, approve/reject state rules), workflow order and
validation, document search ranking, memory source rule and packing,
the HTTP API end-to-end (including the gate's 403), the CLI, and the
demo itself.

## License

MIT.
