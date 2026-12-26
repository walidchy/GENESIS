"""Version information recorded with every experiment for reproducibility.

``ENGINE_VERSION`` changes whenever simulation rules change in a way that alters results for
the same seed and configuration. ``ALGORITHM_VERSIONS`` tracks individual algorithms so an
experiment record states exactly which implementation produced it.
"""

__version__ = "0.1.0"

ENGINE_VERSION = "0.3.0"

ALGORITHM_VERSIONS: dict[str, str] = {}
