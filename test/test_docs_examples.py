"""The examples of ``README.md`` and ``docs/`` run and print what the page shows.

A page shows the output of a ``print`` in one of three places: in a comment at
the end of the line, in comment lines under the statement, or in a ``text``
block under the code block.  The ``python`` blocks of one page share a namespace
and run in order.  A block with ``# doctest: skip`` does not run.  The ``>>>``
examples of a page run as a doctest.
"""
import ast
import doctest
import io
import re
import sys
import tokenize
from pathlib import Path

import pytest

_REPO_ROOT = Path(__file__).resolve().parent.parent
_BLOCK = re.compile(r"```python\n(.*?)```(?:\n\n[^\n]*:\n\n```text\n(.*?)```)?", re.DOTALL)
_PAGES = [_REPO_ROOT / "README.md", *sorted((_REPO_ROOT / "docs").rglob("*.md"))]


def _pages_with(mark):
    return [pytest.param(page, id=str(page.relative_to(_REPO_ROOT)))
            for page in _PAGES if mark in page.read_text(encoding="utf-8")]


def _wrong_prints(code, text_block, namespace):
    """Run ``code`` and yield ``(line, shown, printed)`` for each print that differs."""
    comments = {token.start[0]: token.string[1:]
                for token in tokenize.generate_tokens(io.StringIO(code).readline)
                if token.type == tokenize.COMMENT}
    tree = ast.parse(code)
    last_line = {node.lineno: node.end_lineno for node in ast.walk(tree)
                 if isinstance(node, ast.Call) and ast.unparse(node.func) == "print"}
    printed = []

    def record(*values, **options):
        out = io.StringIO()
        print(*values, **options, file=out)
        line = sys._getframe(1).f_lineno
        printed.append((last_line[line], out.getvalue()))

    def words(text):
        return [" ".join(line.split()) for line in text.strip().splitlines()]

    namespace["print"] = record
    exec(compile(tree, "<example>", "exec"), namespace)

    unshown = []
    for statement in tree.body:
        under = []
        for line, text in printed:
            if not statement.lineno <= line <= statement.end_lineno:
                continue
            if line in comments:
                if words(text) != words(comments[line]):
                    yield line, comments[line], text
            else:
                under += words(text)
        if not under:
            continue
        after = range(statement.end_lineno + 1, statement.end_lineno + 1 + len(under))
        if text_block is None:
            shown = [" ".join(comments.get(line, "").split()) for line in after]
            if shown != under:
                yield statement.end_lineno, shown, under
        unshown += under
    if text_block is not None and words(text_block) != unshown:
        yield 0, words(text_block), unshown


@pytest.mark.parametrize("page", _pages_with("```python\n"))
def test_python_blocks_print_what_the_page_shows(page):
    namespace = {"__name__": "example"}
    wrong = []
    for number, match in enumerate(_BLOCK.finditer(page.read_text(encoding="utf-8"))):
        code, text_block = match.groups()
        if "# doctest: skip" not in code:
            wrong += [f"block {number}, line {line}: the page shows {shown!r}, the code prints {printed!r}"
                      for line, shown, printed in _wrong_prints(code, text_block, namespace)]
    assert not wrong, "\n".join(wrong)


@pytest.mark.parametrize("page", _pages_with(">>> "))
def test_doctests_give_what_the_page_shows(page):
    assert doctest.testfile(str(page), module_relative=False, encoding="utf-8").failed == 0


def test_outcome_figure_data_matches_the_floors():
    import json
    import sys

    sys.path.insert(0, str(_REPO_ROOT / "docs" / "img"))
    import plot_outcomes

    stored = json.loads((_REPO_ROOT / "docs" / "img" / "outcomes.json").read_text(encoding="utf-8"))
    assert stored == plot_outcomes.rows()
    alt = re.search(r'!\[Share of benchmark rows[^\]]*\]',
                    (_REPO_ROOT / "docs" / "benchmark-tests.md").read_text(encoding="utf-8")).group(0)
    by_locale = {row["locale"]: row["correct_percent"] for row in stored}
    for locale in ("pt-PT", "pt-BR", "it", "kab", "mwr"):
        assert f"{by_locale[locale]}" in alt, locale


def test_false_dates_figure_data_matches_the_floors():
    import json
    import sys

    sys.path.insert(0, str(_REPO_ROOT / "docs" / "img"))
    import plot_outcomes

    stored = json.loads((_REPO_ROOT / "docs" / "img" / "false_dates.json").read_text(encoding="utf-8"))
    assert stored == plot_outcomes.false_date_rows()
    alt = re.search(r'!\[False dates on no-date rows[^\]]*\]',
                    (_REPO_ROOT / "docs" / "benchmark-tests.md").read_text(encoding="utf-8")).group(0)
    by_locale = {row["locale"]: row["false_dates"] for row in stored}
    # the alt text gives each number after its locale
    for locale in ("fr", "es-CO", "da", "bn", "mwr"):
        assert re.search(rf"\b{locale}\b[^,.\d]*\b{by_locale[locale]}\b", alt), locale
    top = max(by_locale.values())
    assert all(re.search(rf"\b{loc}\b", alt) for loc, n in by_locale.items() if n == top)

