"""Memory layer — Memory in a Box, plugged in, not reinvented.

Platform in a Box uses Kevin's own Memory in a Box
(``~/workspace/memory-in-a-box``) as its memory layer through its public
API only (``from memorybox import MemoryBox``). If that package is not
importable and no sibling checkout exists, a minimal built-in adapter
with the same call surface (remember / log / pack) takes over so the
platform still runs standalone — it keeps facts in a JSON file and packs
by keyword overlap. ``memory.backend`` tells you which one you got;
nothing degrades silently.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path


def _load_memorybox():
    try:
        import memorybox
        return memorybox
    except ImportError:
        sibling = Path(__file__).resolve().parent.parent.parent / "memory-in-a-box"
        if (sibling / "memorybox").exists():
            sys.path.insert(0, str(sibling))
            import memorybox
            return memorybox
    return None


class _Pack:
    def __init__(self, context, report):
        self.context = context
        self.report = report


class _MinimalMemory:
    """Fallback adapter: same surface, deliberately simple."""

    backend = "minimal-builtin"

    def __init__(self, path):
        self.dir = Path(path)
        self.dir.mkdir(parents=True, exist_ok=True)
        self.file = self.dir / "facts.json"
        if not self.file.exists():
            self.file.write_text("[]")

    def _facts(self):
        return json.loads(self.file.read_text())

    def remember(self, entity, claim, source, **kw):
        if not source:
            raise ValueError("Nothing is stored without a source.")
        facts = self._facts()
        facts.append({"entity": entity, "claim": claim, "source": source,
                      "status": "active"})
        self.file.write_text(json.dumps(facts, indent=1))
        return len(facts)

    def log(self, kind, text, source, **kw):
        return self.remember("episode:" + kind, text, source)

    def facts(self, status="active"):
        return [f for f in self._facts() if f["status"] == status]

    def pack(self, task, budget=1000):
        words = set(task.lower().split())
        scored = []
        for f in self.facts():
            text = f"{f['entity']}: {f['claim']}"
            overlap = len(words & set(text.lower().split()))
            scored.append((overlap, text))
        scored.sort(key=lambda x: -x[0])
        naive = sum(len(t) for _, t in scored) // 4 + len(scored)
        lines, used = [], 0
        for _, text in scored:
            cost = len(text) // 4 + 1
            if used + cost > budget:
                continue
            lines.append(text)
            used += cost
        report = {"packed_tokens": used, "naive_tokens": naive,
                  "savings_pct": round(100 * (1 - used / naive), 1) if naive else 0.0}
        return _Pack("\n".join(lines), report)

    def stats(self):
        return {"backend": self.backend, "facts_active": len(self.facts())}

    def close(self):
        pass


class PlatformMemory:
    """One memory surface for the whole platform."""

    def __init__(self, platform_dir):
        self.dir = Path(platform_dir) / "memory"
        mb = _load_memorybox()
        if mb is not None:
            self._mem = mb.MemoryBox.open(str(self.dir))
            self.backend = "memory-in-a-box"
        else:
            self._mem = _MinimalMemory(self.dir)
            self.backend = "minimal-builtin"

    def remember(self, entity, claim, source):
        return self._mem.remember(entity, claim, source=source)

    def log(self, kind, text, source):
        return self._mem.log(kind, text, source=source)

    def facts(self):
        return self._mem.facts()

    def pack(self, task, budget=1000):
        return self._mem.pack(task, budget=budget)

    def stats(self):
        s = self._mem.stats()
        s = dict(s)
        s["backend"] = self.backend
        return s

    def close(self):
        self._mem.close()
