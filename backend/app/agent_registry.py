from typing import Dict
from .agents import Cara, Penny, Eva, Stan, Sonny, BaseAgent

_registry: Dict[str, BaseAgent] = {}


def get_registry() -> Dict[str, BaseAgent]:
    """Lazy singleton — agents initialise on first request, not at import time."""
    global _registry
    if not _registry:
        try:
            _registry = {
                "cara": Cara(),
                "penny": Penny(),
                "eva": Eva(),
                "stan": Stan(),
                "sonny": Sonny(),
            }
        except Exception as e:
            raise RuntimeError(f"Agent registry failed to initialise: {e}") from e
    return _registry


# Convenience alias used by routers
registry = property(lambda _: get_registry())
