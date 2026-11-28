"""Model serving layer — one adapter interface, local runtimes.

Two adapters ship in v1:

- ``stub``   — a built-in deterministic demo model. No network, no deps,
               so the whole platform demo runs anywhere. Its replies are
               clearly labelled as stub output; it is not a real LLM.
- ``ollama`` — talks to a local Ollama-style HTTP API
               (``POST /api/generate``, ``GET /api/tags`` for health)
               using only the standard library.

Adding a runtime = one class with ``generate(prompt)`` and ``health()``.
"""

from __future__ import annotations

import json
import urllib.request
import urllib.error


class ModelError(RuntimeError):
    pass


class StubModel:
    kind = "stub"

    def __init__(self, name="demo-stub"):
        self.name = name

    def health(self) -> bool:
        return True

    def generate(self, prompt: str) -> str:
        words = prompt.split()
        return (f"[stub model '{self.name}'] Received {len(words)} words. "
                f"Prompt begins: \"{' '.join(words[:12])}\" — replace this "
                f"stub with a real local model (e.g. kind=ollama) for real "
                f"answers; the platform around it is unchanged.")


class OllamaModel:
    kind = "ollama"

    def __init__(self, model_name, base_url="http://localhost:11434"):
        self.model_name = model_name
        self.base_url = base_url.rstrip("/")

    def health(self) -> bool:
        try:
            req = urllib.request.Request(self.base_url + "/api/tags")
            with urllib.request.urlopen(req, timeout=2) as resp:
                return resp.status == 200
        except Exception:
            return False

    def generate(self, prompt: str) -> str:
        body = json.dumps({"model": self.model_name, "prompt": prompt,
                           "stream": False}).encode()
        req = urllib.request.Request(
            self.base_url + "/api/generate", data=body,
            headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                data = json.loads(resp.read().decode())
        except Exception as exc:
            raise ModelError(f"Ollama request failed: {exc}") from exc
        return data.get("response", "")


def adapter_for(row: dict):
    """Build a live adapter from a registry row."""
    if row["kind"] == "stub":
        return StubModel(row["name"])
    if row["kind"] == "ollama":
        return OllamaModel(row["model_name"] or "llama3",
                           row["base_url"] or "http://localhost:11434")
    raise ModelError(f"Unknown model kind '{row['kind']}'.")
