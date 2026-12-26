"""The generated tables of the docs match the data that writes them."""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))

import language_support  # noqa: E402
import plot_benchmarks  # noqa: E402


def test_index_matches_the_generated_table():
    with open(language_support.INDEX, encoding="utf-8") as f:
        current = f.read()
    assert language_support.rendered_index() == current, (
        "docs/languages/index.md differs from the generated table; "
        "run python tools/language_support.py write")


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
