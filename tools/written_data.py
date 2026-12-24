"""Build chronologia/locale/<lang>/written.json from Unicode CLDR.

    python tools/written_data.py write     # write the files
    python tools/written_data.py check     # exit 1 when a file differs

The source is three npm packages of cldr-json, fixed by version and SHA-256.
They are downloaded once into ~/.cache/chronologia.

CLDR holds a pattern for each combination of fields. The builder selects one
pattern for each form that chronologia.written writes, and turns it into a
str.format template. Three rules change what CLDR has:

- The year has four digits, and each space is U+0020 (CLDR has U+202F and
  U+00A0 in some patterns).
- A language that does not fill a pattern gets the one of the CLDR root, which
  puts the month before the day. Where the full date of the language has
  the day first, the template comes from the full date.
- The time pattern of the locale's own clock is its short time format. The
  other clock takes the "available format" of that clock.
"""
import hashlib
import io
import json
import os
import re
import sys
import tarfile
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOCALE = os.path.join(ROOT, "chronologia", "locale")
VERSION = "47.0.0"
CACHE = os.path.join(os.path.expanduser("~"), ".cache", "chronologia",
                     f"cldr-{VERSION}")
PACKAGES = {
    "cldr-dates-full":
        "b2be3ed93e4f80fad3ab2f3a461d6c995620a9bf63a5791b6c19bef7c0be0d47",
    "cldr-units-full":
        "c88a975c7de039b1549456c71e52cae3cabf91e498569e62cfaa654afe15443f",
    "cldr-core":
        "8b3d2bbb904668097370e63d0e673cbed4724400b645f085a9bfdc8cd7efab94",
}
DAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
WIDTHS = {3: "abbreviated", 4: "long"}
#: form -> the CLDR skeletons, for the widths "short" and "abbreviated"
SKELETONS = {
    "short": {"d": "d", "m": "M", "y": "y", "wd": "Ed", "dm": "Md",
              "my": "yM", "wdm": "MEd", "wdmy": "yMEd"},
    "abbreviated": {"d": "d", "y": "y", "wd": "Ed", "dm": "MMMd",
                    "my": "yMMM", "dmy": "yMMMd", "wdm": "MMMEd",
                    "wdmy": "yMMMEd"},
    "long": {"d": "d", "y": "y", "wd": "Ed", "dm": "MMMMd", "my": "yMMMM"},
}


def package(name: str) -> tarfile.TarFile:
    """The npm package from the cache, downloaded when it is not there."""
    path = os.path.join(CACHE, f"{name}-{VERSION}.tgz")
    if not os.path.exists(path):
        url = f"https://registry.npmjs.org/{name}/-/{name}-{VERSION}.tgz"
        with urllib.request.urlopen(url, timeout=60) as response:
            data = response.read()
        os.makedirs(CACHE, exist_ok=True)
        with open(f"{path}.{os.getpid()}", "wb") as fh:
            fh.write(data)
        os.replace(f"{path}.{os.getpid()}", path)
    with open(path, "rb") as fh:
        data = fh.read()
    if hashlib.sha256(data).hexdigest() != PACKAGES[name]:
        raise ValueError(f"{path} is not the file that this script reads")
    return tarfile.open(fileobj=io.BytesIO(data))


def tokens(pattern: str) -> list:
    """The pattern as [letter, text] pairs: ["M", "MMMM"] for a field and
    [None, ", "] for the text between two fields. The letters L and c, for a
    name that stands alone, count as M and E."""
    parts = []
    for quoted, field, _, other in re.findall(
            r"'([^']+)'|(([A-Za-z])\3*)|([^A-Za-z'])", pattern):
        if field:
            parts.append([{"L": "M", "c": "E"}.get(field[0], field[0]), field])
        elif parts and parts[-1][0] is None:
            parts[-1][1] += quoted or other
        else:
            parts.append([None, quoted or other])
    return parts


def order(parts: list, letters: str = "dMy") -> str:
    return "".join(p[0] for p in parts if p[0] and p[0] in letters)


def without_year(parts: list) -> list:
    """The pattern with no year and with no text that belongs to the year:
    "d. MMMM y 'г'." gives "d. MMMM"."""
    at = [p[0] for p in parts].index("y")
    before, after = parts[:at], parts[at + 1:]
    if order(parts)[0] == "y":
        return before + after[1:]
    if after and after[0][0] is None and len(after) == 1:
        after = []
    return before[:-1] + after


def with_width(parts: list, letter: str, width: int) -> list:
    """The pattern with each name of the letter in the width; digits stay."""
    return [[p[0], p[1][0] * width]
            if p[0] == letter and (letter == "E" or len(p[1]) > 2) else p
            for p in parts]


def weekday_beside(full: list, date: list) -> list:
    """The date with the weekday on the side, and with the punctuation, that
    the full date has."""
    at = [p[0] for p in full].index("E")
    day = ["E", "EEE"]
    if at == 0:
        return [day, [None, re.sub(r"\w", "", full[1][1])]] + date
    return date + [[None, re.sub(r"\w", "", full[at - 1][1])], day]


def date_patterns(calendar: dict) -> dict:
    """(width, form) -> pattern. The form is the letters of its fields."""
    formats = calendar["dateFormats"]
    # th: the era before the year is the fixed text of the common era
    full, long_, short = (tokens(formats[w].replace(
        "G", f"'{calendar['eras']['eraAbbr']['1']}'"))
        for w in ("full", "long", "short"))
    short = [["y", "y"] if p[0] == "y" else p for p in short]
    available = calendar["dateTimeFormats"]["availableFormats"]
    found = {("short", "dmy"): short, ("long", "dmy"): long_,
             ("long", "wdmy"): full}
    for width, forms in SKELETONS.items():
        for form, skeleton in forms.items():
            found[width, form] = tokens(available[skeleton])
    found["long", "wdm"] = tokens(available["MMMMEEEEd"]) \
        if "MMMMEEEEd" in available else without_year(full)
    found["long", "wd"] = with_width(found["long", "wd"], "E", 4)
    for (width, form), pattern in found.items():
        whole = short if width == "short" else long_
        if order(whole)[0] == "y" or \
                order(pattern, "dM") in ("", "d", "M", order(whole, "dM")):
            continue
        parts = whole if "w" not in form else \
            weekday_beside(full, short) if width == "short" else full
        if "y" not in form:
            parts = without_year(parts)
        if width == "abbreviated":
            parts = with_width(with_width(parts, "M", 3), "E", 3)
        found[width, form] = parts
    return found


def date_template(parts: list, names: dict) -> str:
    text = ""
    for letter, raw in parts:
        if letter is None:
            text += raw
        elif letter == "E" or len(raw) > 2:
            name = f"{WIDTHS[max(3, len(raw))]}_" \
                + ("weekday" if letter == "E" else "month")
            alone = raw[0] in "Lc" and f"{name}_alone" in names
            text += "{" + name + ("_alone}" if alone else "}")
        else:
            field = {"d": "day", "M": "month", "y": "year"}[letter]
            text += "{" + field + (":02}" if len(raw) == 2 else "}")
    return text


def time_template(pattern: str) -> str:
    text = ""
    for letter, raw in tokens(pattern):
        if letter is None:
            text += raw
        elif letter in "aB":
            text += "{period}"
        else:
            field = {"H": "hour", "h": "hour12", "K": "hour11",
                     "m": "minute", "s": "second"}[letter]
            text += "{" + field + (":02}" if len(raw) == 2 else "}")
    return text


def name_lists(calendar: dict) -> dict:
    """The month and weekday names, Monday first. A list of names that stand
    alone is there only when it differs."""
    names = {}
    for width, cldr in (("long", "wide"), ("abbreviated", "abbreviated")):
        for kind, group, keys in (
                ("month", calendar["months"], [str(m) for m in range(1, 13)]),
                ("weekday", calendar["days"], DAYS)):
            beside, alone = ([group[context][cldr][k] for k in keys]
                             for context in ("format", "stand-alone"))
            names[f"{width}_{kind}"] = beside
            if alone != beside:
                names[f"{width}_{kind}_alone"] = alone
    return names


def periods(calendar: dict, flexible: bool, rules: dict) -> list:
    """[first hour, text] pairs: AM and PM, or the parts of the day of a
    locale whose time pattern names them (zh-Hant)."""
    texts = calendar["dayPeriods"]["format"]["abbreviated"]
    if not flexible:
        return [[0, texts["am"]], [12, texts["pm"]]]
    return sorted([int(rule["_from"][:2]), texts[name]]
                  for name, rule in rules.items() if "_from" in rule)


def plain_spaces(value):
    if isinstance(value, str):
        return value.replace("\u202f", " ").replace("\xa0", " ")
    if isinstance(value, list):
        return [plain_spaces(v) for v in value]
    return value


def locale_data(calendar: dict, day: dict, day_period_rules: dict) -> dict:
    """The flat data of one CLDR locale."""
    names = name_lists(calendar)
    # In each language whose two patterns differ, "one" is the count 1 only,
    # with the exception of fil, and "few" and "many" are as "other".
    other = day["unitPattern-count-other"]
    data = {"days": [day.get("unitPattern-count-one", other), other]}
    times = calendar["timeFormats"]
    available = calendar["dateTimeFormats"]["availableFormats"]
    data["clock"] = "24h" if "H" in times["short"] else "12h"
    patterns = {"24h": [available[k] for k in ("H", "Hm", "Hms")],
                "12h": [available[k] for k in ("h", "hm", "hms")]}
    patterns[data["clock"]][1:] = times["short"], times["medium"]
    for clock, three in patterns.items():
        data[clock] = [time_template(p) for p in three]
    data["periods"] = periods(calendar, "B" in patterns["12h"][1],
                              day_period_rules)
    for (width, form), parts in date_patterns(calendar).items():
        data[f"{width}_{form}"] = date_template(parts, names)
    for width in ("long", "abbreviated"):
        for form, kind in (("m", "month"), ("w", "weekday")):
            alone = f"{width}_{kind}_alone"
            data[f"{width}_{form}"] = \
                "{" + (alone if alone in names else f"{width}_{kind}") + "}"
    data["short_w"] = data["abbreviated_w"]
    data.update(names)
    return {key: plain_spaces(value) for key, value in data.items()}


def build() -> dict:
    """language -> the content of its written.json."""
    dates, units, core = (package(f"cldr-{name}") for name in
                          ("dates-full", "units-full", "core"))

    def supplemental(name: str) -> dict:
        path = f"package/supplemental/{name}.json"
        return json.load(core.extractfile(path))["supplemental"]

    likely = supplemental("likelySubtags")["likelySubtags"]
    rules = supplemental("dayPeriods")["dayPeriodRuleSet"]
    found = {language: {} for language in sorted(os.listdir(LOCALE))}
    for member in dates.getmembers():
        match = re.fullmatch(
            r"package/main/(([a-z]+)(?:-([A-Z][a-z]{3}))?"
            r"(?:-([A-Z]{2}|\d{3}))?)/ca-gregorian\.json", member.name)
        if match is None or match[2] not in found:
            continue
        tag, language, script, region = match.groups()
        calendar = json.load(dates.extractfile(member))["main"][tag][
            "dates"]["calendars"]["gregorian"]
        # The CLDR root has "M12" for December: the locale has no data.
        if calendar["months"]["format"]["wide"]["12"] != "M12":
            day = json.load(units.extractfile(
                f"package/main/{tag}/units.json"))["main"][tag]["units"][
                "narrow"]["duration-day"]
            found[language][script, region] = locale_data(
                calendar, day, rules.get(language, {}))
    # CLDR plurals of fil: "other" is a whole number that ends in 4, 6 or 9.
    found["fil"][None, None]["days_other_endings"] = [4, 6, 9]
    return {language: written(language, locales, likely)
            for language, locales in found.items() if locales}


def written(language: str, locales: dict, likely: dict) -> dict:
    """The data of the language, with a block per region of what differs. A
    region of another script has the key "Hant-HK", the script the key
    "Hant"."""
    base = locales[None, None]
    default = likely[language].split("-")[1]
    region_scripts = {}
    for tag, full in likely.items():
        match = re.fullmatch(rf"{language}-([A-Z]{{2}}|\d{{3}})", tag)
        if match and full.split("-")[1] != default:
            region_scripts[match[1]] = full.split("-")[1]
    regions, keys = {}, {}
    for script, region in sorted(locales, key=lambda k: (k[0] or "", k[1] or "")):
        block = {key: value for key, value in locales[script, region].items()
                 if base.get(key) != value}
        if script in (None, default):
            if not block:
                continue
            key = region
        else:
            key = f"{script}-{region}" if region else script
        # A region with the block of an earlier one has the name of that one.
        text = json.dumps(block, sort_keys=True)
        regions[key] = keys.get(text, block)
        keys.setdefault(text, key)
    return {"source": f"Unicode CLDR {VERSION}, cldr-json. "
                      "Unicode License V3, see LICENSE-CLDR. "
                      "Written by tools/written_data.py.",
            "script": default, "region_scripts": region_scripts,
            **base, "regions": regions}


def texts() -> dict:
    """path -> the text of each file."""
    return {os.path.join(LOCALE, language, "written.json"):
            json.dumps(data, ensure_ascii=False, indent=1) + "\n"
            for language, data in build().items()}


def differences() -> list:
    """The files that differ from a fresh build, in either direction."""
    fresh = texts()
    present = {os.path.join(LOCALE, language, "written.json")
               for language in os.listdir(LOCALE)}
    stored = {}
    for path in filter(os.path.exists, present):
        with open(path, encoding="utf-8") as fh:
            stored[path] = fh.read()
    return sorted(os.path.relpath(path, ROOT)
                  for path in fresh.keys() | stored.keys()
                  if fresh.get(path) != stored.get(path))


def main(command: str) -> int:
    if command == "write":
        for path, text in texts().items():
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(text)
        return 0
    if command == "check":
        differs = differences()
        print("\n".join(differs) or "written.json files match CLDR")
        return bool(differs)
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else ""))
