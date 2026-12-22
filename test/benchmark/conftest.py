import pytest


def pytest_configure(config):
    config.addinivalue_line("markers", "benchmark: full chronologia-benchmark floor check (run with -m benchmark)")


def pytest_collection_modifyitems(config, items):
    """Keep the benchmark-marked tests only when the -m expression names "benchmark"."""
    if "benchmark" in config.getoption("markexpr"):
        return
    keep = [i for i in items if not i.get_closest_marker("benchmark")]
    if len(keep) < len(items):
        config.hook.pytest_deselected(items=[i for i in items if i.get_closest_marker("benchmark")])
        items[:] = keep
