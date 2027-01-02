"""Plot what the library returns for the examples of the guides.

    python docs/img/plot_time.py

Each function of FIGURES asks the library and returns the values that the
matching draw function plots. The script writes <name>.json and <name>.png
for each of them in docs/img/.
"""
import os
import sys
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from chronologia import (NeverExisted, daypart_span, extract_timespan,  # noqa: E402
                         occurrences, parse_rrule, resolve_wall_clock)
from plot_style import save  # noqa: E402


def _spans(phrases, anchor):
    rows = []
    for phrase in phrases:
        span = extract_timespan(phrase, "en", anchor).span
        rows.append({"phrase": phrase, "start": span.start_datetime.isoformat(),
                     "end": span.end_datetime.isoformat()})
    return {"anchor": anchor.isoformat(), "spans": rows}


def seasons():
    return _spans(["last summer", "last winter", "this summer", "next winter", "next summer"],
                  datetime(2017, 7, 15))


def ranges():
    return _spans(["from 15 to 18 june", "until friday", "since june 1", "june"],
                  datetime(2027, 6, 7, 9))


def month_end():
    """The days of 2023 that a monthly rule gives, for the 31st and for the last day."""
    return {rule: [s.start_datetime.date().isoformat()
                   for s in occurrences(parse_rrule(rule), datetime(2023, 1, 1), until=datetime(2024, 1, 1))]
            for rule in ("FREQ=MONTHLY;BYMONTHDAY=31", "FREQ=MONTHLY;BYMONTHDAY=-1")}


def clock_change():
    """For each wall-clock time of two nights: how many hours after midnight it is reached."""
    zone = ZoneInfo("America/New_York")
    nights = {}
    for day in (datetime(2024, 3, 10), datetime(2024, 11, 3)):
        midnight = resolve_wall_clock(day.year, day.month, day.day, 0, 0, zone)
        points = []
        for quarter in range(17):
            hour, minute = divmod(quarter * 15, 60)
            found = resolve_wall_clock(day.year, day.month, day.day, hour, minute, zone)
            instants = [] if isinstance(found, NeverExisted) else found if isinstance(found, tuple) else [found]
            points.append({"clock": f"{hour:02}:{minute:02}",
                           "hours": [(i - midnight).total_seconds() / 3600 for i in instants]})
        nights[day.date().isoformat()] = points
    return nights


def day_parts():
    """The parts of 8 June 2027 in English and in Spanish, in hours after midnight."""
    day = datetime(2027, 6, 8)
    names = {"English": (None, ["morning", "afternoon", "evening", "night"]),
             "Spanish": ("es", ["madrugada", "manana", "tarde", "noche"])}
    out = {}
    for language, (lang, parts) in names.items():
        spans = [daypart_span(day, part, lang) for part in parts]
        out[language] = [{"name": part, "start": (s.start_datetime - day) / timedelta(hours=1),
                          "end": (s.end_datetime - day) / timedelta(hours=1)}
                         for part, s in zip(parts, spans)]
    return out


def _draw_spans(fig, theme, data, title, tick):
    import matplotlib.dates as mdates

    ax = fig.subplots()
    anchor = datetime.fromisoformat(data["anchor"])
    for y, row in enumerate(data["spans"]):
        start, end = datetime.fromisoformat(row["start"]), datetime.fromisoformat(row["end"])
        ax.barh(y, end - start, left=start, height=0.55, color=theme["series"][0])
    ax.axvline(anchor, color=theme["series"][1])
    ax.text(anchor, -0.75, " said here", color=theme["series"][1], fontsize=9, va="center")
    ax.set_ylim(len(data["spans"]) - 0.5, -1.1)
    ax.set_yticks(range(len(data["spans"])), [f"“{row['phrase']}”" for row in data["spans"]])
    ax.margins(x=0.03)
    ax.grid(axis="y", visible=False)
    locator, form = tick
    ax.xaxis.set_major_locator(locator(mdates))
    ax.xaxis.set_major_formatter(mdates.DateFormatter(form))
    ax.set_title(title)


def draw_seasons(fig, theme, data):
    _draw_spans(fig, theme, data, "Seasons, said on 15 July 2017", (lambda m: m.MonthLocator([1, 7]), "%b %Y"))


def draw_ranges(fig, theme, data):
    _draw_spans(fig, theme, data, "Ranges, said on Monday 7 June 2027 at 9:00", (lambda m: m.DayLocator([1, 7, 12, 15, 19, 24]), "%-d %b"))


def draw_month_end(fig, theme, data):
    ax = fig.subplots()
    labels = {"FREQ=MONTHLY;BYMONTHDAY=31": "the 31st\nBYMONTHDAY=31", "FREQ=MONTHLY;BYMONTHDAY=-1": "the last day\nBYMONTHDAY=-1"}
    for y, (rule, days) in enumerate(data.items()):
        found = {int(day[5:7]): int(day[8:]) for day in days}
        for month in range(1, 13):
            if month in found:
                ax.scatter(month, y, s=420, color=theme["series"][0])
                ax.text(month, y, str(found[month]), color="white", ha="center", va="center", fontsize=9)
            else:
                ax.text(month, y, "no date", color=theme["muted"], ha="center", va="center", fontsize=8)
    ax.set_ylim(1.6, -0.6)
    ax.set_yticks([0, 1], [labels[rule] for rule in data])
    ax.set_xticks(range(1, 13), [datetime(2023, m, 1).strftime("%b") for m in range(1, 13)])
    ax.grid(visible=False)
    ax.set_title("Two monthly rules in 2023")


def draw_clock_change(fig, theme, data):
    axes = fig.subplots(1, 2, sharey=True)
    titles = ["10 March 2024: 02:00 to 03:00 is missing", "3 November 2024: 01:00 to 02:00 comes twice"]
    for ax, title, points in zip(axes, titles, data.values()):
        clock = [int(p["clock"][:2]) + int(p["clock"][3:]) / 60 for p in points]
        for turn, colour in enumerate((theme["series"][0], theme["series"][1])):
            dots = [(h[turn], c) for c, h in zip(clock, (p["hours"] for p in points)) if len(h) > turn]
            ax.scatter([x for x, _ in dots], [y for _, y in dots], color=colour, s=22, zorder=3,
                       label=("first time", "second time")[turn] if len(points[4]["hours"]) > 1 else None)
        missing = [c for c, p in zip(clock, points) if not p["hours"]]
        if missing:
            ax.axhspan(missing[0], missing[-1] + 0.25, color=theme["grid"], zorder=0)
        else:
            ax.legend(loc="upper left")
        ax.set_yticks(range(5), [f"{h:02}:00" for h in range(5)])
        ax.set_xticks(range(6))
        ax.set_xlabel("real hours after midnight")
        ax.set_title(title, fontsize=9)
    axes[0].set_ylabel("what the clock shows")
    fig.suptitle("Two nights in New York", fontweight="bold")


#: one colour for the same part of the day in both languages
COLOURS = {"morning": 0, "manana": 0, "afternoon": 1, "tarde": 1, "evening": 2, "night": 3, "noche": 3,
           "madrugada": 4}


def draw_day_parts(fig, theme, data):
    ax = fig.subplots()
    for y, parts in enumerate(data.values()):
        for part in parts:
            ax.barh(y, part["end"] - part["start"], left=part["start"], height=0.6,
                    color=theme["series"][COLOURS[part["name"]]], edgecolor="white")
            ax.text((part["start"] + part["end"]) / 2, y, part["name"].replace("manana", "mañana"), ha="center", va="center",
                    color="black", fontsize=9, fontweight="bold")
    ax.set_yticks(range(len(data)), list(data))
    ax.invert_yaxis()
    ax.set_xticks(range(0, 31, 6), ["0:00", "6:00", "12:00", "18:00", "24:00", "6:00"])
    ax.grid(axis="y", visible=False)
    ax.set_title("The parts of one day")


#: figure -> (data, draw, height)
FIGURES = {
    "seasons": (seasons, draw_seasons, 2.8),
    "ranges": (ranges, draw_ranges, 2.5),
    "month_end": (month_end, draw_month_end, 2.0),
    "clock_change": (clock_change, draw_clock_change, 3.2),
    "day_parts": (day_parts, draw_day_parts, 2.0),
}

if __name__ == "__main__":
    for name, (data, draw, height) in FIGURES.items():
        save(os.path.join(ROOT, "docs", "img", name), draw, data(), width=7.5, height=height)
