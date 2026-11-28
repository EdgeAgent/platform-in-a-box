"""Data layer — documents in SQLite, keyword search, no external services.

Search is deterministic token-overlap ranking over title + body. It will
not beat a vector index on paraphrase; it also never needs a server, a
key, or a network — which is the trade v1 makes on purpose.
"""

from __future__ import annotations

import re

_WORD = re.compile(r"[a-z0-9]+")


def _tokens(text: str):
    return _WORD.findall(text.lower())


def search(state, query: str, limit: int = 10):
    q = set(_tokens(query))
    if not q:
        return []
    scored = []
    for doc in state.list_documents():
        title_t = set(_tokens(doc["title"]))
        body_t = set(_tokens(doc["body"]))
        score = 2 * len(q & title_t) + len(q & body_t)
        if score:
            scored.append((score, doc))
    scored.sort(key=lambda x: (-x[0], x[1]["title"]))
    return [{"id": d["id"], "title": d["title"], "score": s}
            for s, d in scored[:limit]]
