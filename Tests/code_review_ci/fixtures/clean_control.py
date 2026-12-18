"""Helpers for summarising a sweep of measurements. This file has no bugs (negative control)."""


def largest_reading(readings):
    """Return the largest value in readings."""
    largest = readings[0]
    for reading in readings:
        if reading > largest:
            largest = reading
    return largest


def average(values):
    """Return the arithmetic mean of all the values."""
    total = 0
    count = 0
    for value in values:
        total += value
        count += 1
    return total / count


def index_of(readings, target):
    """Return the index of the first reading equal to target, or -1 if there is none."""
    for index, reading in enumerate(readings):
        if reading == target:
            return index
    return -1
