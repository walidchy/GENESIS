"""GENESIS — artificial life, intelligence and evolution simulator.

The package is a modular monolith. Engine packages (``simulation``, ``environment``,
``organisms``, ``genetics``, ``neural``, ``evolution``, ``learning``, ``analytics``) never import
infrastructure packages (``api``, ``persistence``, ``realtime``); see
``docs/architecture/module-boundaries.md``.
"""

from app.version import __version__

__all__ = ["__version__"]
