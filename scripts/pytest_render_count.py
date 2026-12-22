"""Counts the render tests the quick level left out (scripts/run_tests.py --changed loads this plugin
with -p): the final message says how many, so «ok» is never read as a full validation."""
import os


def pytest_deselected(items):
    path = os.environ.get("CLIPFORGE_TEST_DESELECTED")
    if path:
        with open(path, "a", encoding="utf-8") as stream:
            stream.write(f"{sum(1 for item in items if item.get_closest_marker('render'))}\n")
