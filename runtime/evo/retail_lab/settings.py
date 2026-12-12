import hashlib
import sys
from importlib.metadata import version
from pathlib import Path

MINI = "gpt-5.4-mini-2026-03-17"
FULL = "gpt-5.4-2026-03-05"
CAPS = {
    "solver": 2048,
    "customer": 256,
    "reflection": 2048,
    "selector": 256,
    "topic": 2048,
    "general": 4096,
}
DEFAULT_MODELS = {role: MINI if role in ("customer", "selector") else FULL for role in CAPS}


def dependencies():
    import tau_bench

    root = Path(tau_bench.__file__).parent
    h = hashlib.sha256()
    for p in sorted(root.rglob("*.py")):
        h.update(
            p.relative_to(root).as_posix().encode()
            + b"\0"
            + hashlib.sha256(p.read_bytes()).digest()
        )
    return {
        "tau_python_tree": h.hexdigest(),
        "python": sys.version,
        "pydantic": version("pydantic"),
        "pydantic_core": version("pydantic-core"),
    }
