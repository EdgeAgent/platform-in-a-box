"""Platform state — one SQLite file holds everything.

Models, agents, the approval-gate queue, and the document store all live
in a single SQLite database inside the platform directory. Stock tools
can read it; there is no server to run and nothing to cluster.
"""

from __future__ import annotations

import json
import sqlite3
import threading
import uuid
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS models (
    id TEXT PRIMARY KEY, name TEXT UNIQUE NOT NULL, kind TEXT NOT NULL,
    base_url TEXT, model_name TEXT, created REAL
);
CREATE TABLE IF NOT EXISTS agents (
    id TEXT PRIMARY KEY, name TEXT UNIQUE NOT NULL, model_id TEXT NOT NULL,
    system TEXT, created REAL
);
CREATE TABLE IF NOT EXISTS actions (
    id TEXT PRIMARY KEY, kind TEXT NOT NULL, title TEXT NOT NULL,
    payload TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'pending',
    result TEXT, created REAL
);
CREATE TABLE IF NOT EXISTS documents (
    id TEXT PRIMARY KEY, title TEXT NOT NULL, body TEXT NOT NULL, created REAL
);
"""


def _id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:10]}"


class State:
    def __init__(self, path):
        self.dir = Path(path)
        self.dir.mkdir(parents=True, exist_ok=True)
        self.db_path = self.dir / "platform.db"
        self._lock = threading.Lock()
        self._db = sqlite3.connect(self.db_path, check_same_thread=False)
        self._db.row_factory = sqlite3.Row
        with self._lock:
            self._db.executescript(SCHEMA)
            self._db.commit()

    # -- models ---------------------------------------------------------
    def add_model(self, name, kind, base_url=None, model_name=None):
        import time
        mid = _id("m")
        with self._lock:
            self._db.execute(
                "INSERT INTO models VALUES (?,?,?,?,?,?)",
                (mid, name, kind, base_url, model_name, time.time()))
            self._db.commit()
        return self.get_model(mid)

    def get_model(self, model_id):
        with self._lock:
            row = self._db.execute("SELECT * FROM models WHERE id=?",
                                   (model_id,)).fetchone()
            if row is None:
                row = self._db.execute("SELECT * FROM models WHERE name=?",
                                       (model_id,)).fetchone()
        return dict(row) if row else None

    def list_models(self):
        with self._lock:
            rows = self._db.execute("SELECT * FROM models ORDER BY created").fetchall()
        return [dict(r) for r in rows]

    # -- agents ---------------------------------------------------------
    def add_agent(self, name, model_id, system=""):
        import time
        aid = _id("a")
        with self._lock:
            self._db.execute(
                "INSERT INTO agents VALUES (?,?,?,?,?)",
                (aid, name, model_id, system, time.time()))
            self._db.commit()
        return self.get_agent(aid)

    def get_agent(self, agent_id):
        with self._lock:
            row = self._db.execute("SELECT * FROM agents WHERE id=?",
                                   (agent_id,)).fetchone()
            if row is None:
                row = self._db.execute("SELECT * FROM agents WHERE name=?",
                                       (agent_id,)).fetchone()
        return dict(row) if row else None

    def list_agents(self):
        with self._lock:
            rows = self._db.execute("SELECT * FROM agents ORDER BY created").fetchall()
        return [dict(r) for r in rows]

    # -- gate queue -------------------------------------------------------
    def add_action(self, kind, title, payload):
        import time
        aid = _id("act")
        with self._lock:
            self._db.execute(
                "INSERT INTO actions (id, kind, title, payload, status, created)"
                " VALUES (?,?,?,?, 'pending', ?)",
                (aid, kind, title, json.dumps(payload), time.time()))
            self._db.commit()
        return self.get_action(aid)

    def get_action(self, action_id):
        with self._lock:
            row = self._db.execute("SELECT * FROM actions WHERE id=?",
                                   (action_id,)).fetchone()
        if row is None:
            return None
        d = dict(row)
        d["payload"] = json.loads(d["payload"])
        if d["result"]:
            d["result"] = json.loads(d["result"])
        return d

    def list_actions(self, status=None):
        with self._lock:
            if status:
                rows = self._db.execute(
                    "SELECT * FROM actions WHERE status=? ORDER BY created",
                    (status,)).fetchall()
            else:
                rows = self._db.execute(
                    "SELECT * FROM actions ORDER BY created").fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["payload"] = json.loads(d["payload"])
            if d["result"]:
                d["result"] = json.loads(d["result"])
            out.append(d)
        return out

    def set_action_status(self, action_id, status, result=None):
        with self._lock:
            if result is not None:
                self._db.execute(
                    "UPDATE actions SET status=?, result=? WHERE id=?",
                    (status, json.dumps(result), action_id))
            else:
                self._db.execute(
                    "UPDATE actions SET status=? WHERE id=?", (status, action_id))
            self._db.commit()
        return self.get_action(action_id)

    # -- documents --------------------------------------------------------
    def add_document(self, title, body):
        import time
        did = _id("d")
        with self._lock:
            self._db.execute(
                "INSERT INTO documents VALUES (?,?,?,?)",
                (did, title, body, time.time()))
            self._db.commit()
        return self.get_document(did)

    def get_document(self, doc_id):
        with self._lock:
            row = self._db.execute("SELECT * FROM documents WHERE id=?",
                                   (doc_id,)).fetchone()
        return dict(row) if row else None

    def list_documents(self):
        with self._lock:
            rows = self._db.execute(
                "SELECT * FROM documents ORDER BY created").fetchall()
        return [dict(r) for r in rows]

    def close(self):
        with self._lock:
            self._db.close()
