"""The generated tables of the docs match the data that writes them."""
import ast
import glob
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, os.path.join(ROOT, "docs", "img"))

import pytest  # noqa: E402

import language_support  # noqa: E402
import plot_benchmarks  # noqa: E402
import plot_time  # noqa: E402
import public_names  # noqa: E402


def test_index_matches_the_generated_table():
    with open(language_support.INDEX, encoding="utf-8") as f:
        current = f.read()
    assert language_support.rendered_index() == current, (
        "docs/languages/index.md differs from the generated table; "
        "run python tools/language_support.py write")


def test_reference_page_lists_the_exported_names():
    with open(public_names.PAGE, encoding="utf-8") as f:
        assert public_names.rendered_page() == f.read(), (
            "docs/reference.md differs from the exports; run python tools/public_names.py write")


@pytest.mark.parametrize("name", plot_time.FIGURES)
def test_time_figure_matches_the_library(name):
    with open(os.path.join(ROOT, "docs", "img", f"{name}.json"), encoding="utf-8") as f:
        assert plot_time.FIGURES[name][0]() == json.load(f), (
            f"docs/img/{name}.json differs from the library; run python docs/img/plot_time.py")


def test_the_guides_import_only_names_of_the_reference_page():
    public = {name for names in public_names.chronologia._EXPORTS.values() for name in names}
    public |= {name for names in public_names.IN_MODULES.values() for name in names}
    public |= {module.removeprefix("chronologia.") for module in public_names.IN_MODULES}
    pages = [os.path.join(ROOT, "README.md"), *glob.glob(os.path.join(ROOT, "docs", "**", "*.md"), recursive=True)]
    missing = set()
    for page in pages:
        with open(page, encoding="utf-8") as f:
            text = f.read()
        doctests = "\n".join(re.findall(r"^ *(?:>>>|\.\.\.) (.*)$", text, re.MULTILINE))
        for code in [*re.findall(r"```python\n(.*?)```", text, re.DOTALL), doctests]:
            missing |= {(os.path.relpath(page, ROOT), node.module, alias.name)
                        for node in ast.walk(ast.parse(code)) if isinstance(node, ast.ImportFrom)
                        and node.module.startswith("chronologia")
                        for alias in node.names if alias.name not in public}
    assert not missing, ("add the name to IN_MODULES in tools/public_names.py and run "
                         "python tools/public_names.py write, or take it out of the page")


def test_each_tested_feature_has_a_row_that_must_pass(request):
    """The table says that a feature has tests.  A file with no row, or with
    xfail rows only, tests nothing that works."""
    config = request.config
    whole = {ROOT, os.path.join(ROOT, "test")} & {os.path.abspath(arg) for arg in config.args}
    if not whole or config.getoption("keyword"):
        if os.environ.get("CI"):
            pytest.fail("the CI command leaves tests out, so no job makes this check")
        pytest.skip("needs the items of the whole suite")
    files = {code: language_support.test_files(code) for code in language_support.locales()}
    live = {str(item.path) for item in request.session.items
            if not item.get_closest_marker("xfail")}
    assert [(code, feature) for code, features in files.items()
            for feature, paths in features.items() if paths and not live.intersection(paths)] == []


def test_a_locale_with_no_name_is_reported_with_its_page(monkeypatch):
    monkeypatch.delitem(language_support.NAMES, "eu")
    with pytest.raises(SystemExit, match="docs/languages/index.md: no language name for eu"):
        language_support.table()


def test_benchmark_table_matches_the_result_file():
    with open(plot_benchmarks.OUT + ".json", encoding="utf-8") as f:
        data = json.load(f)
    with open(plot_benchmarks.PAGE, encoding="utf-8") as f:
        assert plot_benchmarks.rendered_page(data) == f.read(), (
            "docs/benchmarks.md differs from the result file; run tools/plot_benchmarks.py")


def test_benchmark_section_is_outside_html_comments():
    import re
    with open(plot_benchmarks.PAGE, encoding="utf-8") as f:
        visible = re.sub(r"<!--(?!\s*odp-table:).*?-->", "", f.read(), flags=re.S)
    assert "\n## Against ovos-date-parser\n" in visible
    assert visible.count(plot_benchmarks.START) == 1
    assert visible.count(plot_benchmarks.END) == 1
