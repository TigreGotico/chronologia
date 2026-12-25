"""A pytest plugin for consumers.yml: a line in the file $FAILED_TESTS for each failed report.

A line is the test id, the phase when it is not the call, and the subtest.
The other outputs of pytest lose the subtest (junit) or cut the line (-rfE).
"repaired" stands before the line of a strict xfail that passes: pytest reports
it as a failure with "[XPASS(strict)]" and the reason, or "Unexpected success"
for unittest, and with no traceback.

The last line is "finished" when every test ran. The exit code does not show
that: a hang that pytest-timeout ends with its thread method, --maxfail and,
with pytest-xdist, a collection error all give 1, as a failed test does.
"""
import os

not_collected = []
in_part = set()  # the tests with a subtest that is still an expected failure


def pytest_collectreport(report):
    if report.failed:
        not_collected.append(report.nodeid)


def pytest_runtest_logreport(report):
    subtest = getattr(report, "context", None)  # pytest 9, and only on the report of a subtest
    if subtest is not None and hasattr(report, "wasxfail"):
        in_part.add(report.nodeid)
    if not report.failed:
        return
    text = str(report.longrepr)
    repaired = text.startswith("[XPASS(strict)]") or text == "Unexpected success"
    parts = ["repaired", report.nodeid] if repaired else [report.nodeid]
    if report.when != "call":
        parts.append(report.when)
    if subtest is not None:
        parts.append(f"[{subtest.msg}] {dict(subtest.kwargs)}")
    elif repaired and report.nodeid in in_part:
        parts.append("(in part: a subtest still fails)")
    write(" ".join(" ".join(parts).split()))


def pytest_sessionfinish(session):
    if not (not_collected or session.shouldstop or session.shouldfail):
        write("finished")


def write(line):
    if "PYTEST_XDIST_WORKER" not in os.environ:  # the main process gets the reports of the workers
        with open(os.environ["FAILED_TESTS"], "a", encoding="utf-8") as lines:
            print(line, file=lines)
