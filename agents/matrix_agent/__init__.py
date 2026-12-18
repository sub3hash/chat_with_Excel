import sys
from pathlib import Path

# `adk web agents` only adds the agents folder to the path, so add the project folder too.
_root = str(Path(__file__).resolve().parents[2])
if _root not in sys.path:
    sys.path.insert(0, _root)

from . import agent  # noqa: E402, F401
