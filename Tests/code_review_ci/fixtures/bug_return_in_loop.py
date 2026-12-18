"""Helpers for summarising a sweep of measurements."""


def largest_reading(readings):
    """Return the largest value in readings."""
    largest = readings[0]
    for reading in readings:
        if reading > largest:
            largest = reading
        return largest
