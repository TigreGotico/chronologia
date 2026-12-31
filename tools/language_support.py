"""Build the language support table in docs/languages/index.md.

The table comes from the locale data in chronologia/locale/, the names of the
test files, and the benchmark result.

    python tools/language_support.py write     # write the table
    python tools/language_support.py check     # exit 1 when the index differs
"""
import glob
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOCALE = os.path.join(ROOT, "chronologia", "locale")
INDEX = os.path.join(ROOT, "docs", "languages", "index.md")
BENCH = os.path.join(ROOT, "docs", "benchmarks", "odp_vs_chronologia.json")
sys.path.insert(0, ROOT)
START = "<!-- support-table:start -->"
END = "<!-- support-table:end -->"

#: feature -> pattern on the test file name in test/nl_corpus_<code>/
FEATURES = {
    "dates": r"calendar|date|month_day|day_of_month",
    "clock": r"clock|meridiem",
    "durations": r"duration",
    "relative days": r"relative|named_?day|day_word",
    "ranges": r"range",
    "recurrence": r"recurr",
    "holidays": r"holiday|feast",
}
SPOKEN = "spoken"
COLUMNS = list(FEATURES) + [SPOKEN]

#: the language-leader tags, in leader order
LEADERS = [
    ("pt-PT", "Portuguese (Portugal)"), ("pt-BR", "Portuguese (Brazil)"),
    ("es-CO", "Spanish (Colombia)"), ("fr-FR", "French (France)"),
    ("it-IT", "Italian (Italy)"), ("de-DE", "German (Germany)"),
    ("nl-NL", "Dutch (Netherlands)"), ("da-DK", "Danish (Denmark)"),
    ("kab", "Kabyle"), ("hi-IN", "Hindi (India)"),
    ("bn-IN", "Bengali (India)"), ("mwr", "Marwari"),
]
#: leader tag -> the bench locale that measures it
BENCH_TAG = {"fr-FR": "fr", "it-IT": "it", "de-DE": "de", "nl-NL": "nl",
             "da-DK": "da", "hi-IN": "hi"}
NO_LOCALE_ISSUE = "https://github.com/TigreGotico/chronologia/issues/1484"

NAMES = {
    "sq": "Albanian", "ar": "Arabic", "an": "Aragonese", "hy": "Armenian",
    "ast": "Asturian", "az": "Azerbaijani", "eu": "Basque",
    "be": "Belarusian", "bg": "Bulgarian", "ca": "Catalan", "hr": "Croatian",
    "cs": "Czech", "da": "Danish", "nl": "Dutch", "en": "English",
    "eo": "Esperanto", "et": "Estonian", "fil": "Filipino", "fi": "Finnish",
    "fr": "French", "gl": "Galician", "ka": "Georgian", "de": "German",
    "el": "Greek", "ha": "Hausa", "he": "Hebrew", "hi": "Hindi",
    "hu": "Hungarian", "is": "Icelandic", "id": "Indonesian", "ga": "Irish",
    "it": "Italian", "kab": "Kabyle", "ko": "Korean", "lv": "Latvian",
    "lt": "Lithuanian", "mk": "Macedonian", "ms": "Malay", "mt": "Maltese",
    "mwl": "Mirandese", "nb": "Norwegian Bokmål", "nn": "Norwegian Nynorsk",
    "oc": "Occitan", "fa": "Persian", "pl": "Polish", "pt": "Portuguese",
    "ro": "Romanian", "ru": "Russian", "sr": "Serbian", "sk": "Slovak",
    "sl": "Slovenian", "es": "Spanish", "sw": "Swahili", "sv": "Swedish",
    "ta": "Tamil", "th": "Thai", "tr": "Turkish", "uk": "Ukrainian",
    "vi": "Vietnamese", "cy": "Welsh", "fy": "West Frisian", "zh": "Chinese", "ja": "Japanese",
}


def locales():
    return sorted(os.path.basename(os.path.dirname(f))
                  for f in glob.glob(os.path.join(LOCALE, "*", "lang.json")))


def test_files(code):
    """{feature: [test file paths]} for one locale."""
    out = {}
    corpus = os.path.join(ROOT, "test", f"nl_corpus_{code}")
    names = sorted(os.listdir(corpus)) if os.path.isdir(corpus) else []
    for feature, pattern in FEATURES.items():
        out[feature] = [os.path.join(corpus, n) for n in names
                        if n.startswith("test_") and n.endswith(".py")
                        and re.search(pattern, n)]
    out[SPOKEN] = sorted(glob.glob(os.path.join(ROOT, "test", f"test_spoken*_{code}.py")))
    return out


def has_data(code, feature, tag):
    """Whether the locale ships the data that the feature reads."""
    folder = os.path.join(LOCALE, code)
    spec = json.load(open(os.path.join(folder, "lang.json"), encoding="utf-8"))
    constructions = spec.get("constructions", {})
    voc = {os.path.basename(f)[:-4] for f in glob.glob(os.path.join(folder, "*.voc"))}
    if feature == "dates":
        return "calendar_date" in constructions and all(
            f"month_{m}" in voc for m in range(1, 13))
    if feature == "clock":
        return "clock_time" in constructions
    if feature == "durations":
        return any(v.startswith("unit_") for v in voc)
    if feature == "relative days":
        return any(v.startswith("named_day_") for v in voc)
    if feature == "ranges":
        return bool(voc & {"marker_from", "marker_to", "marker_between", "marker_until"})
    if feature == "recurrence":
        # "closed" makes no rule: "closed every day except friday"
        return "marker_every" in voc or any(
            v.startswith("marker_freq_") for v in voc - {"marker_freq_closed"})
    if feature == "holidays":
        return "holiday_ref" in constructions
    from chronologia.spoken import writes
    return writes(tag)


def number_reader(code, tag):
    from chronologia.extract.numlayer import NUMTAG_LANGS
    from chronologia.extract.timespan import _REGION_NUMBER_LANG
    if code not in NUMTAG_LANGS:
        hook = json.load(open(os.path.join(LOCALE, code, "lang.json"))).get("hook", "")
        module = hook.split(":")[0].rsplit(".", 1)[-1] or "none"
        # the CJK hook folds the numerals that numtag reads
        return "numtag" if module == "segment_cjk" else module
    lexicon = _REGION_NUMBER_LANG.get(tag.lower())
    return f"numtag ({lexicon} lexicon)" if lexicon else "numtag"


def ready_flags(code):
    """{bench tag: ready} for the bench locales of one data code.

    A tag is ready when chronologia is correct at least as often as
    ovos-date-parser 0.29 on every bench class."""
    bench = json.load(open(BENCH, encoding="utf-8"))["locales"]
    return {tag: v["ready"] for tag, v in bench.items()
            if tag == code or tag.startswith(code + "-")}


def cell(code, feature, tag, files):
    """The status of one feature: whether the locale has the data, and whether
    it has test files of its own for the feature."""
    data = has_data(code, feature, tag)
    tested = bool(files[feature])
    return "yes" if data and tested else "partial" if data or tested else "no"


def row(name, tag, code):
    link = f"[{name}]({code}.md)"
    files = test_files(code)
    cells = [cell(code, f, tag, files) for f in COLUMNS]
    ready = ready_flags(code).get(BENCH_TAG.get(tag, tag))
    ready = "not measured" if ready is None else "yes" if ready else "no"
    return (f"| {link} | {tag} | {code} | {number_reader(code, tag)} | "
            + " | ".join(cells) + f" | {ready} |")


def table():
    codes = locales()
    leader_codes = {t.split("-")[0] for t, _ in LEADERS}
    others = [code for code in codes if code not in leader_codes]
    unnamed = [code for code in others if code not in NAMES]
    if unnamed:
        raise SystemExit(f"docs/languages/index.md: no language name for {', '.join(unnamed)}; "
                         "add it to NAMES in tools/language_support.py")
    head = ("| Language | Tag | Data | Numbers | "
            + " | ".join(c.capitalize() for c in COLUMNS) + " | Ready |")
    lines = [head, "|" + ":---|" * (5 + len(COLUMNS))]
    for tag, name in LEADERS:
        code = tag.split("-")[0]
        if code in codes:
            lines.append(row(name, tag, code))
        else:
            gap = " | ".join(["no"] * len(COLUMNS) + ["no"])
            lines.append(f"| {name} | {tag} | none | not supported, see "
                         f"[#1484]({NO_LOCALE_ISSUE}) | {gap} |")
    for code in sorted(others, key=NAMES.__getitem__):
        lines.append(row(NAMES[code], code, code))
    return "\n".join(lines)


def rendered_index():
    text = open(INDEX, encoding="utf-8").read()
    before, rest = text.split(START, 1)
    _, after = rest.split(END, 1)
    return f"{before}{START}\n{table()}\n{END}{after}"


if __name__ == "__main__":
    command = sys.argv[1] if len(sys.argv) > 1 else "check"
    if command == "write":
        text = rendered_index()
        with open(INDEX, "w", encoding="utf-8") as f:
            f.write(text)
    else:
        sys.exit(0 if rendered_index() == open(INDEX, encoding="utf-8").read() else 1)
