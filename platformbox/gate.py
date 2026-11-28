"""THE APPROVAL GATE — enforced in code, one choke point.

Agents and workflows can only *propose* actions. A proposal sits in the
queue as ``pending`` until a human approves or rejects it. :func:`execute`
is the single place any real effect runs, and it refuses anything that is
not ``approved`` — and anything already ``executed`` (no double-execution).
There is no other execution path in the platform.
"""

from __future__ import annotations


class GateError(RuntimeError):
    """Raised when something tries to bypass the approval gate."""


def propose(state, *, kind: str, title: str, payload: dict) -> dict:
    """Queue a new action for human review. Never executes anything."""
    return state.add_action(kind, title, payload)


def approve(state, action_id: str) -> dict:
    action = _must_find(state, action_id)
    if action["status"] != "pending":
        raise GateError(
            f"{action_id} is '{action['status']}', not pending — cannot approve.")
    return state.set_action_status(action_id, "approved")


def reject(state, action_id: str) -> dict:
    action = _must_find(state, action_id)
    if action["status"] != "pending":
        raise GateError(
            f"{action_id} is '{action['status']}', not pending — cannot reject.")
    return state.set_action_status(action_id, "rejected")


def execute(state, action_id: str, effect) -> dict:
    """Run ``effect(action)`` — ONLY if a human approved the action.

    The effect runs exactly once: the action is marked executed with its
    result, and a second call raises instead of re-running.
    """
    action = _must_find(state, action_id)
    if action["status"] == "executed":
        raise GateError(f"BLOCKED: {action_id} already executed — no double-execution.")
    if action["status"] != "approved":
        raise GateError(
            f"BLOCKED: {action_id} ('{action['title']}') has status "
            f"'{action['status']}'. Nothing executes without human approval.")
    result = effect(action)
    return state.set_action_status(action_id, "executed", result=result)


def _must_find(state, action_id: str) -> dict:
    action = state.get_action(action_id)
    if action is None:
        raise GateError(f"No action with id '{action_id}'.")
    return action
