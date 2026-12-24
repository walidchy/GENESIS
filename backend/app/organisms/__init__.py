"""Organisms: the population (structure of arrays), physiology, sensing and controllers.

Pure NumPy/Pydantic/stdlib. One ``Population`` holds every live organism as parallel arrays
rather than one object each, so a whole tick is a handful of vectorized operations.
"""
