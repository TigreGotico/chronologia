"""Write the tables of docs/reference.md from the names that chronologia exports.

    python tools/public_names.py write    # write the tables
    python tools/public_names.py check    # exit with 1 when the page differs
"""
import importlib
import inspect
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import chronologia  # noqa: E402

PAGE = os.path.join(ROOT, "docs", "reference.md")
START, END = "<!-- names:start -->", "<!-- names:end -->"

#: heading -> (guide, modules), in the order of the page
TOPICS = {
    "Read text": ("extraction.md", ["extract", "extract.confidence", "extract.impossible", "events"]),
    "Dates and spans": ("getting-started.md", ["astrodate", "resolution"]),
    "Calendars": ("calendars.md", ["calendars"]),
    "Cycles of days and years": ("calendars.md", ["cycles"]),
    "Eras, reigns and Roman dates": ("eras-and-rulers.md", ["eras", "regnal", "roman"]),
    "Easter and church feasts": ("eras-and-rulers.md", ["computus"]),
    "Calendar reforms": ("timelines.md", ["timelines"]),
    "Civil holidays": ("civil-holidays.md", ["civil_holidays"]),
    "Repeating rules": ("recurrence.md", ["recurrence"]),
    "iCalendar and JSON": ("events.md", ["ical", "serialization"]),
    "EDTF": ("edtf.md", ["edtf"]),
    "Time zones": ("timezones.md", ["zone_timelines"]),
    "Parts of the day": ("sun-moon-and-seasons.md", ["dayparts"]),
    "Sun, moon and seasons": ("sun-moon-and-seasons.md", ["solar", "moon", "equinoxes", "localtime"]),
    "Unequal hours and prayer times": ("sun-moon-and-seasons.md", ["unequal_hours", "prayer_times"]),
    "Leap seconds": ("sun-moon-and-seasons.md", ["leapseconds"]),
    "Named periods": ("deep-time.md", ["periods"]),
    "Mars, the Moon and the universe": ("mars-and-beyond.md", ["axes", "mars", "luna", "cosmology"]),
}


#: module -> public names that the package does not export
IN_MODULES = {
    "chronologia.spoken": ["spoken_date", "spoken_time", "spoken_date_time", "spoken_year", "spoken_duration",
                           "writes", "revision", "UnsupportedForm"],
    "chronologia.written": ["written_date", "written_time", "written_day_period", "written_duration"],
    "chronologia.calendars": ["mayan_long_count_to_jdn", "mayan_long_count_from_jdn"],
    "chronologia.extract": ["DateTimeEngine", "load_lang_spec"],
    "chronologia.extract.numlayer": ["reads"],
    "chronologia.__main__": ["main"],
}


def summary(value):
    """The first paragraph of the docstring as markdown, or the type of a constant."""
    if not (inspect.isclass(value) or inspect.isroutine(value)):
        return f"constant, `{type(value).__name__}`"
    text = " ".join(inspect.getdoc(value).split("\n\n")[0].split())
    text = re.sub(r":\w+:`[~!]?([^`]*)`", r"`\1`", text).replace("``", "`")
    return text.replace("|", "\\|")


def tables():
    documented = {f"chronologia.{m}" for _, modules in TOPICS.values() for m in modules}
    if documented != set(chronologia._EXPORTS):
        raise SystemExit(
            f"docs/reference.md: {sorted(documented ^ set(chronologia._EXPORTS))} is in only one of TOPICS in "
            "tools/public_names.py and _EXPORTS in chronologia/__init__.py; correct TOPICS, "
            "then run python tools/public_names.py write")
    parts = []
    for heading, (guide, modules) in TOPICS.items():
        names = [name for m in modules for name in chronologia._EXPORTS[f"chronologia.{m}"]]
        names.sort(key=lambda name: (name.isupper(), name.lower()))
        rows = [f"| `{name}` | {summary(getattr(chronologia, name))} |" for name in names]
        parts.append("\n".join([f"## {heading}", "", f"Guide: [{guide}]({guide})", "",
                                "| Name | What it is |", "|---|---|", *rows]))
    rows = [f"| `{name}` | `{module}` | {summary(getattr(importlib.import_module(module), name))} |"
            for module, names in IN_MODULES.items() for name in names]
    parts.append("\n".join(["## Names that the guides import from a module", "",
                            "| Name | Module | What it is |", "|---|---|---|", *rows]))
    return "\n\n".join(parts)


def rendered_page():
    with open(PAGE, encoding="utf-8") as f:
        text = f.read()
    before, rest = text.split(START, 1)
    _, after = rest.split(END, 1)
    return f"{before}{START}\n\n{tables()}\n\n{END}{after}"


if __name__ == "__main__":
    page = rendered_page()
    if sys.argv[1:] == ["write"]:
        with open(PAGE, "w", encoding="utf-8") as f:
            f.write(page)
    else:
        with open(PAGE, encoding="utf-8") as f:
            sys.exit(page != f.read())
