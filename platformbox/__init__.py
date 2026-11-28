"""Platform in a Box — a local-first sovereign AI platform.

Models, gated agents, workflows, memory and data on ONE machine with
ONE command. The approval gate is enforced in code: agents propose,
humans approve, and gate.execute is the only execution path.
"""

from .gate import GateError
from .platform import Platform

__version__ = "0.1.0"
__all__ = ["Platform", "GateError", "__version__"]
