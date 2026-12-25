"""A pytest plugin for consumers.yml: a line in the file $FAILED_TESTS for each failed report.

A line is the test id, the phase when it is not the call, and the subtest.
The other outputs of pytest lose the subtest (junit) or cut the line (-rfE).
"repaired" stands before the line of a strict xfail that passes: pytest reports
it as a failure with "[XPASS(strict)]" and the reason, or "Unexpected success"
for unittest, and with no traceback.
"""
import os


def pytest_runtest_logreport(report):
    if not report.failed:
        return
    text = str(report.longrepr)
    repaired = text.startswith("[XPASS(strict)]") or text == "Unexpected success"
    parts = ["repaired", report.nodeid] if repaired else [report.nodeid]
    if report.when != "call":
        parts.append(report.when)
    subtest = getattr(report, "context", None)  # pytest 9, and only on the report of a subtest
    if subtest is not None:
        parts.append(f"[{subtest.msg}] {dict(subtest.kwargs)}")
    with open(os.environ["FAILED_TESTS"], "a", encoding="utf-8") as lines:
        print(" ".join(" ".join(parts).split()), file=lines)
