"""Population analytics: metrics sampled from live state. Pure NumPy/Pydantic/stdlib.

Nothing here feeds back into the simulation; the ``analytics`` random stream is used only for
sub-sampling, so measuring a run never changes it.
"""
