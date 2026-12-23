"""Deterministic fixed-timestep simulation engine.

The engine is independent of the web stack: it imports only NumPy, Pydantic and the domain
packages, so it can be run headless (``python -m app.cli``) and tested directly.
"""
