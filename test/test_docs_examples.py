"""The examples of ``README.md`` and ``docs/`` run and print what the page shows.

A page shows an output in one of three places: in a comment at the end of the
line of an expression, in the comment lines directly under the statement, or in
a ``text`` block under the code block.  Each shown output matches one real
output, and each real output is shown.  A comment beside an assignment or an
``assert`` is a remark.  The ``python`` blocks of one page share a namespace and
run in order.  A block with ``# doctest: skip`` does not run.  The ``>>>``
examples of a page run as a doctest.
"""
import ast
import contextlib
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


def _words(text):
    return [" ".join(line.split()) for line in text.strip().splitlines()]


class _Output(io.TextIOBase):
    """Standard output that keeps each text with the expression that wrote it."""

    def __init__(self, filename, expression_at):
        self.filename = filename
        self.expression_at = expression_at
        self.texts = {}

    def write(self, text):
        frame = sys._getframe(1)
        while frame.f_code.co_filename != self.filename:
            frame = frame.f_back
        expression = self.expression_at.get(frame.f_lineno)
        self.texts[expression] = self.texts.get(expression, "") + text
        return len(text)


def _wrong_outputs(code, text_block, namespace, filename):
    """Run ``code`` and yield ``(line, shown, printed)`` for each output that differs."""
    tree = ast.parse(code)
    expression_at = {line: node for node in ast.walk(tree) if isinstance(node, ast.Expr)
                     for line in range(node.lineno, node.end_lineno + 1)}
    beside, own_line = {}, {}
    for token in tokenize.generate_tokens(io.StringIO(code).readline):
        if token.type == tokenize.COMMENT:
            line, text = token.start[0], " ".join(token.string[1:].split())
            if token.line.lstrip().startswith("#"):
                own_line[line] = text
            elif line in expression_at:
                beside.setdefault(expression_at[line], []).append(text)

    left = []
    for statement in tree.body:
        output = _Output(filename, expression_at)
        with contextlib.redirect_stdout(output):
            exec(compile(ast.Module([statement], []), filename, "exec"), namespace)
        must_print = False
        for node in ast.walk(statement):
            if node in beside:
                printed = _words(output.texts.pop(node, ""))
                if printed != beside[node]:
                    yield node.end_lineno, beside[node], printed
            elif isinstance(node, ast.Expr) and not isinstance(node.value, ast.Constant):
                must_print = True
        printed = [line for text in output.texts.values() for line in _words(text)]
        under, line = [], statement.end_lineno + 1
        while line in own_line:
            under.append(own_line[line])
            line += 1
        if under and (must_print or printed):
            if printed != under:
                yield statement.end_lineno, under, printed
        else:
            left += printed
    if left != _words(text_block or ""):
        yield "after the block", _words(text_block or ""), left


@pytest.mark.parametrize("page", _pages_with("```python\n"))
def test_python_blocks_print_what_the_page_shows(page):
    namespace = {"__name__": "example"}
    wrong = []
    for number, match in enumerate(_BLOCK.finditer(page.read_text(encoding="utf-8"))):
        code, text_block = match.groups()
        if "# doctest: skip" not in code:
            wrong += [f"block {number}, line {line}: the page shows {shown}, the code prints {printed}"
                      for line, shown, printed in _wrong_outputs(code, text_block, namespace, f"<block {number}>")]
    assert not wrong, "\n".join(wrong)


@pytest.mark.parametrize("code, text_block", [
    ("print(1)   # 2", None),
    ("1 + 1   # 2", None),
    ("1 + 1\n# 3", None),
    ("if False:\n    print(1)   # 1", None),
    ("if False:\n    print(1)\n# 1", None),
    ("for n in 1, 2:\n    print(n)\n# 1\n# 2\n# 3", None),
    ("for n in 1, 2:\n    print(n)\n# 1", None),
    ("for n in 1, 1:\n    print(n)   # 1", None),
    ("import sys\nsys.stdout.write('1')   # 2", None),
    ("print(1)", None),
    ("print(1)", "1\n2"),
    ("print(1)   # 1", "1"),
])
def test_a_shown_output_that_differs_is_found(code, text_block):
    assert list(_wrong_outputs(code, text_block, {}, "<example>"))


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

