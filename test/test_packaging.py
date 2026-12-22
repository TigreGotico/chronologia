# -*- coding: utf-8 -*-
"""The built artefact is what users get -- test *that*, not the source tree.

Every other test here imports ``chronologia`` from the working directory (or an
editable install pointing at it), so a package that exists on disk always
imports.  A wheel ships only what packaging was *told* to ship.  When
``civil_holidays`` was split from a module into a package, the hand-written
``packages`` list was not updated; the wheel shipped without it; and since
``chronologia/__init__.py`` imports from it, the whole library became
unimportable once installed -- while every other test stayed green.

Two guards, deliberately different in kind:

* :func:`test_declaration_covers_every_package` reads what ``pyproject.toml``
  actually declares and compares it against what is on disk.  No build, no
  subprocess -- it fails in milliseconds and names the missing package.
* the wheel tests build a real artefact and use it from a clean interpreter,
  which is the only way to catch a break that lives outside the declaration.

The wheel tests remove ``build/`` first, on purpose: ``python -m build
--no-isolation`` *reuses* a stale ``build/lib``, which will happily re-ship a
package the current configuration no longer includes and hide the very bug
these tests exist to catch.
"""
import shutil
import subprocess
import sys
import sysconfig
import zipfile
from pathlib import Path

import pytest

import tomllib

_REPO_ROOT = Path(__file__).resolve().parent.parent
_PKG_ROOT = _REPO_ROOT / "chronologia"


def _packages_on_disk():
    """Every importable subpackage physically present under ``chronologia/``."""
    found = {"chronologia"}
    for init in _PKG_ROOT.rglob("__init__.py"):
        found.add(".".join(init.parent.relative_to(_REPO_ROOT).parts))
    return found


def _packages_declared():
    """What ``pyproject.toml`` tells the backend to ship.

    Handles both spellings: an explicit ``packages`` list, and automatic
    discovery via ``[tool.setuptools.packages.find]``.
    """
    with open(_REPO_ROOT / "pyproject.toml", "rb") as fh:
        cfg = tomllib.load(fh)
    tool = cfg.get("tool", {}).get("setuptools", {})
    packages = tool.get("packages")
    if isinstance(packages, list):          # hand-written list
        return set(packages)
    from setuptools import find_packages
    find_cfg = {}
    if isinstance(packages, dict):          # [tool.setuptools.packages.find]
        find_cfg = packages.get("find", {})
    find_cfg = find_cfg or tool.get("packages", {}).get("find", {}) or {}
    return set(find_packages(
        str(_REPO_ROOT),
        include=find_cfg.get("include", ("*",)),
        exclude=find_cfg.get("exclude", ()),
    ))


def test_declaration_covers_every_package():
    """A subpackage on disk that the declaration misses ships broken.

    This reads ``pyproject.toml`` itself rather than re-running discovery, so
    it fails when someone hand-lists packages and then adds a new one.
    """
    missing = _packages_on_disk() - _packages_declared()
    assert not missing, (
        f"present on disk but not declared in pyproject.toml: {sorted(missing)} "
        f"-- these would be omitted from the wheel, and any of them imported by "
        f"chronologia/__init__.py would make the installed library unimportable"
    )


#: Build leftovers that make a build lie about the current configuration.
_STALE = shutil.ignore_patterns("build", "*.egg-info", "__pycache__", ".git",
                                ".pytest_cache", "dist", "test", "benchmark",
                                ".venv", ".worktrees")


@pytest.fixture(scope="module")
def built_wheel(tmp_path_factory):
    """Build a real wheel from a pristine copy of the source tree.

    The copy is the whole point.  ``python -m build --no-isolation`` reuses
    both ``build/lib`` and ``*.egg-info/SOURCES.txt``, either of which will
    re-ship a package the current configuration no longer includes -- so
    building in place can report success for a wheel that is already broken.
    Copying is cheap next to the build itself, and unlike deleting those
    directories it cannot disturb a developer's editable install.
    """
    src = tmp_path_factory.mktemp("src") / "chronologia-src"
    shutil.copytree(_REPO_ROOT, src, ignore=_STALE, symlinks=True)
    out = tmp_path_factory.mktemp("wheel")
    proc = subprocess.run(
        [sys.executable, "-m", "build", "--wheel", "--no-isolation",
         "--outdir", str(out), str(src)],
        capture_output=True, text=True,
    )
    assert proc.returncode == 0, f"wheel build failed:\n{proc.stdout}\n{proc.stderr}"
    wheels = list(out.glob("*.whl"))
    assert len(wheels) == 1, f"expected exactly one wheel, got {wheels}"
    return wheels[0]


def test_wheel_contains_every_package(built_wheel):
    """Each package on disk contributes at least its ``__init__`` to the wheel."""
    with zipfile.ZipFile(built_wheel) as zf:
        names = set(zf.namelist())
    for pkg in sorted(_packages_on_disk()):
        expected = pkg.replace(".", "/") + "/__init__.py"
        assert expected in names, f"{pkg} is missing from the wheel ({expected})"


def test_wheel_carries_the_locale_and_holiday_data(built_wheel):
    """The data trees *are* the library; a wheel without them parses nothing."""
    with zipfile.ZipFile(built_wheel) as zf:
        names = zf.namelist()
    # Ratios, not exact counts: this must not need editing every time a locale
    # or a jurisdiction is added.
    assert sum(n.endswith(".voc") for n in names) > 1000
    assert sum(n.endswith(".tab") for n in names) > 100
    assert sum(n.endswith("lang.json") for n in names) > 30


def test_installed_wheel_imports_and_parses(built_wheel, tmp_path):
    """Unpack the wheel somewhere clean and use it as a user would.

    Importing is what regressed before, but an import that succeeds while the
    data files are missing would still be useless, so this also resolves a date
    and reaches into the holiday package through the unpacked copy.
    """
    site = tmp_path / "site"
    with zipfile.ZipFile(built_wheel) as zf:
        zf.extractall(site)

    script = (
        f"site = {str(site)!r}\n"
        "import chronologia\n"
        # Prove which copy answered before trusting anything it says.
        "assert chronologia.__file__.startswith(site), (\n"
        "    'loaded %s, not the unpacked wheel at %s' % (chronologia.__file__, site))\n"
        "import chronologia.civil_holidays as ch\n"
        "assert ch.__file__.startswith(site), ch.__file__\n"
        "assert ch.CATEGORIES\n"
        "from chronologia.extract import extract_timespan\n"
        "from datetime import datetime\n"
        "r = extract_timespan('5 March 2024', anchor=datetime(2017, 6, 27))\n"
        "assert r is not None and r.span.start.year == 2024, r\n"
        "print('OK')\n"
    )
    # site-packages must stay reachable -- the real dependencies live there,
    # several of them as editable installs of their own.  That also means this
    # repo's editable hook is live and will inject the working copy into
    # ``chronologia.__path__``, serving submodules from source while the
    # top-level package comes from the wheel.  Hence the provenance assertions
    # in the script above: they are what make this test fail on a wheel that
    # is missing a package, rather than silently borrowing it from disk.
    env = {
        "PATH": "/usr/bin:/bin",
        "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1",
        "PYTHONPATH": f"{site}:{sysconfig.get_paths()['purelib']}",
    }
    proc = subprocess.run(
        [sys.executable, "-c", script],
        capture_output=True, text=True, cwd=str(tmp_path), env=env,
    )
    assert proc.returncode == 0, (
        f"the built wheel is not usable once installed:\n"
        f"--- stdout ---\n{proc.stdout}\n--- stderr ---\n{proc.stderr}"
    )
    assert "OK" in proc.stdout


def test_wheel_carries_every_tracked_data_file(built_wheel):
    """Each non-Python file git tracks under ``chronologia/`` is in the wheel.

    ``package-data`` lists globs, so a data file with a new extension is
    silently left out while the source tree, which tests import, still has it.
    """
    listing = subprocess.run(
        ["git", "-C", str(_REPO_ROOT), "ls-files", "chronologia"],
        capture_output=True, text=True, check=True).stdout.split("\n")
    tracked = {p for p in listing if p and not p.endswith((".py", ".pyc"))}
    with zipfile.ZipFile(built_wheel) as zf:
        names = set(zf.namelist())
    missing = sorted(tracked - names)
    print(f"data files in tree: {len(tracked)}, in wheel: "
          f"{len(tracked & names)}, missing: {len(missing)}")
    assert not missing, f"tracked data files absent from the wheel: {missing}"


#: (sentence, language, expected (start, end) or None) at the anchor below.
#: 2026-06-10 is a Wednesday, so 今度の日曜日 is Sunday 2026-06-14.
_CJK_ANCHOR = (2026, 6, 10, 10, 0)
_CJK_CASES = [
    # zh segment_blocklist.txt: 大后天 and 先天与后天 stay filler.
    ("大后天", "zh", None),
    ("先天与后天", "zh", None),
    # ja past_endings.txt: a past verb makes 今度 mean "recently", not "next".
    ("今度の日曜日に行った", "ja", None),
    # ja segment_blocklist.txt: 明日香村 is a village, not 明日 (tomorrow).
    ("明日香村に行く", "ja", None),
    # control: a future verb keeps the reading, so None above is not a crash.
    ("今度の日曜日に行く", "ja", ((2026, 6, 14), (2026, 6, 15))),
]


def test_installed_wheel_reads_zh_and_ja_like_the_source(built_wheel, tmp_path):
    """The wheel interpreter gives the values worked out from the calendar."""
    site = tmp_path / "site"
    with zipfile.ZipFile(built_wheel) as zf:
        zf.extractall(site)
    script = (
        "import sys, json\n"
        f"sys.path.insert(0, {str(site)!r})\n"
        "from datetime import datetime\n"
        "import chronologia.extract.segment_cjk as seg\n"
        f"assert seg.__file__.startswith({str(site)!r}), seg.__file__\n"
        "from chronologia.extract import extract_timespan\n"
        f"anchor = datetime{_CJK_ANCHOR!r}\n"
        "out = []\n"
        f"for text, lang, _ in {_CJK_CASES!r}:\n"
        "    r = extract_timespan(text, lang, anchor)\n"
        "    out.append(None if r is None else\n"
        "               [[r.span.start.year, r.span.start.month, r.span.start.day],\n"
        "                [r.span.end.year, r.span.end.month, r.span.end.day]])\n"
        "print(json.dumps(out))\n"
    )
    proc = subprocess.run([sys.executable, "-I", "-c", script],
                          capture_output=True, text=True, cwd=str(tmp_path))
    assert proc.returncode == 0, proc.stderr
    import json
    got = json.loads(proc.stdout.strip().splitlines()[-1])
    want = [None if e is None else [list(e[0]), list(e[1])]
            for _, _, e in _CJK_CASES]
    assert got == want, [(c[0], g, w) for c, g, w in zip(_CJK_CASES, got, want)
                         if g != w]
