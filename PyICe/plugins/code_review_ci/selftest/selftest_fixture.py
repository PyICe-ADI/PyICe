"""Self-test fixture for the code review job. It contains one deliberate, blatant bug.

run_review.sh reviews this file before the real files. If the review does not report it, the
review pipeline (CLI, skill, credentials, network) is not working and the run is aborted
instead of reporting a false PASS. Do not fix the bug, and do not add other bugs.
"""


def total(values):
    """Return the sum of all the values."""
    result = 0
    for value in values:
        result += value
        return result
