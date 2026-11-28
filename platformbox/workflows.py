"""Workflow engine — a workflow is a plain JSON file.

    {
      "name": "daily-brief",
      "steps": [
        {"kind": "model", "agent": "writer", "prompt": "Draft the brief"},
        {"kind": "memory_write", "entity": "Brief", "claim": "...", "source": "workflow"},
        {"kind": "memory_recall", "task": "What do we know about pricing?"},
        {"kind": "data_put", "title": "Brief", "body": "..."},
        {"kind": "data_search", "query": "pricing"}
      ]
    }

Every step is proposed to the approval gate as its own action, in file
order. Nothing runs until a human approves that step; execution goes
through the same single choke point as everything else.
"""

from __future__ import annotations

import json
from pathlib import Path

STEP_KINDS = {"model", "memory_write", "memory_recall", "data_put", "data_search"}


def load_workflow(path) -> dict:
    wf = json.loads(Path(path).read_text())
    if "name" not in wf or "steps" not in wf:
        raise ValueError("Workflow file needs 'name' and 'steps'.")
    for i, step in enumerate(wf["steps"]):
        if step.get("kind") not in STEP_KINDS:
            raise ValueError(f"Step {i}: unknown kind '{step.get('kind')}'.")
    return wf
