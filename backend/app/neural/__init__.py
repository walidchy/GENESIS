"""Per-organism neural controllers: a batched NumPy MLP and its neuroevolution.

Pure NumPy/Pydantic/stdlib. Every organism owns its own weights (stored on the population and
inherited with mutation), so one forward pass evaluates a different network for each column.
"""
