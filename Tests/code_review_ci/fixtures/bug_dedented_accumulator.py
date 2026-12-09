"""Helpers for summarising a sweep of measurements."""


def average(values):
    """Return the arithmetic mean of all the values."""
    total = 0
    count = 0
    for value in values:
        count += 1
    total += value
    return total / count
