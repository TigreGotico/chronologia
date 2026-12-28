"""Each sentence of test/probes/readings reads as its row says."""
import importlib.util
import os
import subprocess
import sys
from pathlib import Path

import pytest

import chronologia

ROOT = Path(__file__).resolve().parent.parent
PROBES = ROOT / "test" / "probes" / "readings"
HEADER = "text\tstart\tend\tremainder\tnote\n"


def probe_gaps(probes, locales):
    """Each locale without a probe file of 40 rows, and each file without a locale."""
    rows = {p.stem: len(p.read_text(encoding="utf-8").splitlines()) - 1
            for p in probes.glob("*.tsv")}
    return sorted(lang for lang in set(rows) | set(locales)
                  if lang not in locales or rows.get(lang, 0) < 40)


def load_gate(monkeypatch):
    spec = importlib.util.spec_from_file_location("gate", ROOT / "scripts" / "gate.py")
    gate = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gate)
    monkeypatch.setattr(sys, "path", list(sys.path))
    return gate


def run_gate(*options):
    return subprocess.run([sys.executable, "scripts/gate.py", "readings", *options], cwd=ROOT,
                          capture_output=True, encoding="utf-8",
                          env=dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONPATH=str(ROOT)))


def test_each_locale_has_a_probe_file():
    locales = {p.name for p in (ROOT / "chronologia" / "locale").iterdir()
               if (p / "lang.json").exists()}
    assert probe_gaps(PROBES, locales) == []


@pytest.mark.parametrize("lang", sorted(p.stem for p in PROBES.glob("*.tsv")))
def test_no_reading_differs_from_the_record(lang, monkeypatch, capsys):
    gate = load_gate(monkeypatch)
    assert gate.readings(False, [lang]) == 0, capsys.readouterr().out


def test_the_command_ends_with_zero_when_no_reading_differs():
    done = run_gate("--lang", "kab")
    assert done.returncode == 0, done.stdout + done.stderr
    assert "reading with" in done.stdout


def test_a_missing_or_short_probe_file_is_a_gap(tmp_path):
    (tmp_path / "en.tsv").write_text(HEADER + "today\t\t\t\t\n" * 40, encoding="utf-8")
    assert probe_gaps(tmp_path, {"en", "da"}) == ["da"]
    for content in ("", HEADER, HEADER + "i dag\t\t\t\t\n" * 39):
        (tmp_path / "da.tsv").write_text(content, encoding="utf-8")
        assert probe_gaps(tmp_path, {"en", "da"}) == ["da"]


def test_a_tree_without_the_code_is_an_error(tmp_path):
    done = run_gate("--tree", str(tmp_path))
    assert done.returncode == 1
    assert "is not under the tree" in done.stderr


def test_a_row_that_raises_fails_and_is_not_written(tmp_path, monkeypatch, capsys):
    gate = load_gate(monkeypatch)
    recorded = {"en": HEADER + "today\tnone\t\t\t\n", "da": HEADER + "i dag\tnone\t\t\twrong?\n"}
    for lang, content in recorded.items():
        (tmp_path / f"{lang}.tsv").write_text(content, encoding="utf-8")

    def broken(text, lang, anchor):
        raise KeyError("boom")

    monkeypatch.setattr(gate, "PROBES", tmp_path)
    monkeypatch.setattr(chronologia, "extract_timespan", broken)
    for write in (False, True):
        assert gate.readings(write) == 1
        assert "2 rows raised" in capsys.readouterr().out
    assert {p.stem: p.read_text(encoding="utf-8") for p in tmp_path.glob("*.tsv")} == recorded
