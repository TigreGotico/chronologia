"""Every ``python`` code block in the docs and the README must run.

This is the executable guarantee behind the guides: each fenced ``` ```python ```
block in ``README.md`` and ``docs/*.md`` is extracted and executed, so no
example can silently rot.  Blocks of one document share a namespace and run in
document order, exactly as a reader meets them (a later block may use a name an
earlier block imported or defined).  A block whose text contains the marker
``# doctest: skip`` is illustrative-only and is not executed.
"""
import ast
import io
import re
from contextlib import redirect_stdout
from pathlib import Path

import pytest

_REPO_ROOT = Path(__file__).resolve().parent.parent
_FENCE = re.compile(r"```python\n(.*?)```", re.DOTALL)
_SKIP_MARKER = "# doctest: skip"


def _markdown_files():
    files = [_REPO_ROOT / "README.md"]
    files += sorted((_REPO_ROOT / "docs").glob("*.md"))
    return [f for f in files if f.exists()]


def _blocks(path):
    """Yield ``(index, code)`` for each runnable python block in ``path``."""
    text = path.read_text(encoding="utf-8")
    for i, match in enumerate(_FENCE.finditer(text)):
        code = match.group(1)
        if _SKIP_MARKER in code:
            continue
        yield i, code


def _doc_ids():
    ids = []
    for path in _markdown_files():
        if any(True for _ in _blocks(path)):
            ids.append(path)
    return ids


@pytest.mark.parametrize("path", _doc_ids(), ids=lambda p: p.name)
def test_doc_examples_execute(path):
    """Run every python block in ``path`` in one shared namespace, in order."""
    namespace = {}
    ran = 0
    for index, code in _blocks(path):
        try:
            with redirect_stdout(io.StringIO()):
                exec(compile(code, f"{path.name}#block{index}", "exec"),
                     namespace)
        except Exception as exc:  # pragma: no cover - failure path
            pytest.fail(
                f"{path.name} block #{index} raised "
                f"{type(exc).__name__}: {exc}\n---\n{code}")
        ran += 1
    assert ran > 0, f"{path.name} declared runnable blocks but ran none"


_PRINT_COMMENT = re.compile(r"^\s*print\(.*\)\s+# (.+)$")
_COMPARED_PAGES = ["troubleshooting.md", "locale-data.md", "written.md"]


def _printed_pairs(path):
    """Yield ``(expected, printed)`` for each one-line ``print(...)  # value`` in ``path``."""
    namespace = {}
    for _, code in _blocks(path):
        lines = code.split("\n")
        for stmt in ast.parse(code).body:
            out = io.StringIO()
            with redirect_stdout(out):
                exec(compile(ast.Module([stmt], []), path.name, "exec"), namespace)
            if isinstance(stmt, ast.Expr) and stmt.lineno == stmt.end_lineno:
                match = _PRINT_COMMENT.match(lines[stmt.end_lineno - 1])
                if match:
                    yield match.group(1).strip(), out.getvalue().strip()


@pytest.mark.parametrize("name", _COMPARED_PAGES)
def test_printed_values_match_the_comments(name):
    pairs = list(_printed_pairs(_REPO_ROOT / "docs" / name))
    assert pairs, f"{name} has no print comparison"
    for expected, printed in pairs:
        assert printed == expected, f"{name}: printed {printed!r}, comment says {expected!r}"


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

