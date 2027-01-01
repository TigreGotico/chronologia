"""Ensure the repo root is importable so ``benchmarks`` resolves in tests.

With ``CHRONOLOGIA_CONSTRAINT_CORE=1`` the constraint core composes the readings of
:data:`CORE_LANGUAGES`, and the log has one ``CORE-FAIL`` line of JSON for each failing test,
with each text that the two composers read in another way.
"""
import json
import os
import sys

import pytest

ROOT = os.path.dirname(__file__)
sys.path.insert(0, ROOT)

CORE_LANGUAGES = {"en", "de", "pt", "ru"}
_differences = []
_failures = []


def _span(answer):
    if answer[0] is None:
        return None
    span = answer[0].value
    return f"{span.start.isoformat()}/{span.end.isoformat()}"


def _switch_core_on():
    sys.path.insert(0, os.path.join(ROOT, "scripts"))
    import shadow

    old, core = shadow.ORIGINALS["_compose"], shadow.core_compose

    def compose(resolved, engine, tokens, anchor=None, text=None, *args, **kwargs):
        if engine.spec.lang.replace("_", "-").split("-")[0].lower() not in CORE_LANGUAGES:
            return old(resolved, engine, tokens, anchor, text, *args, **kwargs)
        answer = core(resolved, engine, tokens, anchor, text, *args, **kwargs)
        before = old(resolved, engine, tokens, anchor, text, *args, **kwargs)
        if (_span(before), before[1]) != (_span(answer), answer[1]):
            _differences.append([engine.spec.lang, str(anchor), text or " ".join(
                token.raw for token in tokens), _span(before), _span(answer)])
        return answer

    for module, name in shadow.holders(old):
        setattr(module, name, compose)


if os.environ.get("CHRONOLOGIA_CONSTRAINT_CORE") == "1":
    _switch_core_on()

    @pytest.hookimpl(wrapper=True)
    def pytest_runtest_protocol(item):
        _differences.clear()
        return (yield)

    @pytest.hookimpl(wrapper=True)
    def pytest_runtest_makereport(item, call):
        report = yield
        if report.failed:
            unique = [list(row) for row in dict.fromkeys(map(tuple, _differences))]
            report.user_properties.append(("core", json.dumps(
                {"test": report.nodeid, "differ": unique[:20], "count": len(unique),
                 "error": str(report.longrepr)[-400:]}, ensure_ascii=False)))
        return report

    def pytest_runtest_logreport(report):
        if report.failed:
            _failures.extend(value for name, value in report.user_properties if name == "core")

    def pytest_terminal_summary(terminalreporter):
        for line in _failures:
            terminalreporter.write_line("CORE-FAIL " + line)
