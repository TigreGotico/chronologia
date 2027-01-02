# Public names

<!-- agent-hint
covers: every public name, by topic, with one sentence on each: the exports of the package, and the names that the guides import from a module
source: chronologia/__init__.py:_EXPORTS, tools/public_names.py:IN_MODULES
generated: the tables, by tools/public_names.py write
verify: .venv/bin/python tools/public_names.py check
see: docs/getting-started.md, docs/design.md
-->

This page answers: which names can I import?

Import a name from the package itself, unless the last table gives its module:

```python
from chronologia import AstroDate, extract_timespan, holidays_for
from chronologia.spoken import spoken_date
```

`chronologia.spoken` says a date, a time or a length as words ([Saying a date](spoken.md)), and `chronologia.written` writes one for a screen ([Dates and times for a screen](written.md)).

`tools/public_names.py` writes these tables from the code. A name that is in none of them is not public, and it can change without notice.

<!-- names:start -->

## Read text

Guide: [extraction.md](extraction.md)

| Name | What it is |
|---|---|
| `Candidate` | One plausible reading the matcher considered, with its confidence. |
| `DateSpanResult` | Return of `extract_timespan`: a span and the leftover text. |
| `DurationMention` | One length of time inside a longer text. |
| `DurationResult` | Return of `extract_duration`: a length of time and the leftover text. |
| `Event` | A calendar event: what, when, how long, how often. |
| `explain` | Trace of the parse of `text`, which must be a `str` as it is for every public extractor; anything else raises `TypeError`. An `anchor` with a time zone counts as its wall clock. |
| `extract_candidates` | Every plausible parse the matcher considered, ranked by confidence. |
| `extract_duration` | Extract a `datetime.timedelta` length from `text`. |
| `extract_durations` | Every length of time in `text`, in reading order. |
| `extract_event` | Extract a single `Event` from one natural-language utterance. |
| `extract_recurrence` | Map a recurring phrase onto an RFC 5545 `chronologia.recurrence.Recurrence`. |
| `extract_timespan` | Extract a `chronologia.DateSpan` from natural-language `text`. |
| `extract_timespans` | Every non-overlapping temporal mention in `text`, in reading order. |
| `ImpossibleDateError` | A phrase names a date that cannot exist. |
| `Reason` | Why a reading has a low confidence. |
| `RecurrenceResult` | Return of `extract_recurrence`: a rule and the leftover text. |
| `TimeMention` | One temporal mention inside a longer text. |
| `REASON_CONFIDENCE` | constant, `dict` |

## Dates and spans

Guide: [getting-started.md](getting-started.md)

| Name | What it is |
|---|---|
| `AstroDate` | A frozen, tz-naive point in time with an unbounded (astronomical) year. |
| `civil_add` | Calendar-aware **civil** arithmetic, the counterpart to `+ timedelta`. |
| `combine_basis` | Worst-of over the basis lattice `exact < tabulated < {reconstructed, predicted}`. |
| `DateSpan` | A frozen half-open interval `[start, end)` of `AstroDate`. |
| `DateTimeResolution` | Granularity of a temporal reference. |
| `is_leap_year` | Proleptic Gregorian leap rule, valid for any year including <= 0. |
| `resolve_wall_clock` | Resolve a civil wall-clock reading against a DST-bearing `zone`. |
| `WideDuration` | A signed duration too large for `datetime.timedelta`. |

## Calendars

Guide: [calendars.md](calendars.md)

| Name | What it is |
|---|---|
| `Calendar` | A registered arithmetic calendar. |
| `CalendarDate` | A civil date under a named calendar — the object a calendar hands back. |
| `CalendarRangeError` | Raised when a tabulated/reconstructed calendar is queried outside its table. `fallback` names a rule-based calendar key the caller may degrade to (or `None` if none is appropriate). |
| `gregorian_to_jdn` | Proleptic Gregorian (year, month, day) -> Julian Day Number. |
| `jdn_to_gregorian` | Julian Day Number -> proleptic Gregorian (year, month, day). |
| `jdn_to_julian` | Julian Day Number -> proleptic Julian (year, month, day). |
| `julian_to_jdn` | Proleptic Julian (year, month, day) -> Julian Day Number. |
| `register_event_provider` | Register an ephemeris `provider` extending the tabulated calendar `calendar_key` beyond its shipped table. |
| `TabulatedCalendar` | A calendar whose month starts come from a bounded published table. |
| `CALENDARS` | constant, `dict` |

## Cycles of days and years

Guide: [calendars.md](calendars.md)

| Name | What it is |
|---|---|
| `DayCycle` | A repeating labelled sequence of days. |
| `DaySubdivision` | A division of one civil day into fixed units, each an exact fraction of the day. |
| `resolve_cycle_day` | JDN of the day at `position` in `cycle` relative to `anchor_jdn`. |
| `year_cycle_label` | The cycle name labelling `moment` (an `AstroDate`/`date`/ `datetime`), e.g. `year_cycle_label(AstroDate(2024, 6, 1), "chinese_zodiac") == "dragon"`. |
| `YearCycle` | A repeating labelled sequence of *years* (the year-axis counterpart of `DayCycle`). |
| `years_of` | The half-open `[start, next-start)` spans of every year named `name` in this cycle whose native year falls in `start..end` inclusive (plain Gregorian-year integers), e.g. `years_of( "chinese_zodiac", "dragon", 1990, 2025)` lists 2000, 2012 and 2024. |
| `DAY_CYCLES` | constant, `dict` |
| `DAY_SUBDIVISIONS` | constant, `dict` |
| `YEAR_CYCLES` | constant, `dict` |

## Eras, reigns and Roman dates

Guide: [eras-and-rulers.md](eras-and-rulers.md)

| Name | What it is |
|---|---|
| `astro_year_range` | Decade/century/millennium containing `year`, for any year. |
| `Era` | A year-numbering convention, optionally *attached to a calendar*. |
| `EraCounting` | How a numeric value counts within an era (plain constants, not Enum, so per-language tables can be trivially serialized later). |
| `RegnalSequence` | An ordered succession of named reign segments. |
| `resolve_bp` | Resolve a scaled Before-Present expression into a `DateSpan`. |
| `resolve_era` | Resolve "value in era" into a concrete date. |
| `resolve_era_year_span` | Half-open `[start, next-start)` span of a calendar-backed era year. |
| `roman_to_julian` | Julian `(year, month, day)` named "a.d. `count` `anchor` of `month`", or `None` when `count` overshoots the previous anchor. |
| `ERA_ALIASES` | constant, `dict` |
| `ERAS` | constant, `dict` |
| `HEAT_DEATH_YEAR` | constant, `int` |
| `REGNAL_SEQUENCES` | constant, `dict` |

## Easter and church feasts

Guide: [eras-and-rulers.md](eras-and-rulers.md)

| Name | What it is |
|---|---|
| `advent_sunday` | Advent Sunday (the first Sunday of Advent) in `year`. |
| `easter` | The date of Easter Sunday in `year`, as an `AstroDate`. |
| `fixed_feast` | A fixed (solar) feast in `year` as a proleptic-Gregorian instant. |
| `movable_feast` | A movable feast in `year` as a civil (proleptic-Gregorian) instant. |
| `EASTER_METHODS` | constant, `tuple` |
| `FIXED_FEASTS` | constant, `dict` |
| `MOVABLE_FEAST_OFFSETS` | constant, `dict` |

## Calendar reforms

Guide: [timelines.md](timelines.md)

| Name | What it is |
|---|---|
| `CivilLabel` | A civil date label `(year, month, day)` under the calendar in force. |
| `Discontinuity` | A one-time civil-label event at `jdn` (see `DiscontinuityKind`). |
| `DiscontinuityKind` | What a calendar reform does to the dates: they never existed, one comes twice, no calendar gives one, or the year changes its start or number. |
| `NeverExisted` | Typed result: a label that no JDN ever bore, and why. |
| `proleptic` | A zero-discontinuity timeline over one calendar — the default behaviour. |
| `Timeline` | A jurisdiction's ordered segments and one-time discontinuities. |
| `TimelineSegment` | A stretch of a timeline: from `start_jdn` (inclusive) until the next segment's start, the calendar `calendar_key` was in force. |
| `TIMELINES` | constant, `dict` |

## Civil holidays

Guide: [civil-holidays.md](civil-holidays.md)

| Name | What it is |
|---|---|
| `CalendarDateRule` | A fixed `(month, day)` in another registered calendar (`calendar_key`). |
| `CivilHoliday` | A resolved holiday: a day-wide span with its civil metadata (objects out). |
| `coverage` | How well `jurisdiction` is covered for `year` — the horizon detector. |
| `DecreeTableRule` | Explicit per-year dates for a holiday with no computable rule. |
| `EasterOffsetRule` | A whole-day `offset_days` from Easter Sunday (see `chronologia.computus`). |
| `ExcludeRule` | A subtractive rule: it *removes* an inherited holiday, never adds a date. |
| `FixedRule` | A constant Gregorian `(month, day)` — the same date every year. |
| `HolidayCalendar` | The set of holiday rules for one jurisdiction, loaded from a data file. |
| `HolidayRule` | A named holiday rule: a date *kind* plus its civil metadata. |
| `holidays_for` | Every civil holiday in `jurisdiction` for `year` (objects out). |
| `is_civil_holiday` | True when `date` (AstroDate/date/datetime) is a civil holiday. |
| `load_calendar` | Parse a `holiday_data/*.tab` file into a `HolidayCalendar`. |
| `load_translations` | Parse `holiday_data/translations.tab` into `(JURIS, name) -> {lang: text}`. |
| `NearestWeekdayRule` | The nearest `weekday` on or before/after a fixed `(month, day)`. |
| `NthWeekdayRule` | The `n`-th (`-1` = last) `weekday` of `month`, plus `post_offset`. |
| `ObservedShift` | A parameterized weekend-shift policy. |
| `OneOffRule` | A single dated occurrence in exactly `year` — a decreed one-time event. |
| `parse_name_cell` | Split a `.tab` `name` cell into `(primary_name, names_by_lang)`. |
| `SolarEventRule` | A solar-instant holiday of `year`, taken on its date in a civil timezone. |
| `CATEGORIES` | constant, `frozenset` |
| `IL_INDEPENDENCE_SHIFT` | constant, `ObservedShift` |
| `NL_KINGSDAY_SHIFT` | constant, `ObservedShift` |
| `SATURDAY_SUNDAY_TO_MONDAY` | constant, `ObservedShift` |
| `SUNDAY_TO_MONDAY` | constant, `ObservedShift` |
| `US_OBSERVED_SHIFT` | constant, `ObservedShift` |

## Repeating rules

Guide: [recurrence.md](recurrence.md)

| Name | What it is |
|---|---|
| `every` | Pythonic `Recurrence` builder; `freq` is case-insensitive. |
| `HolidayRecurrence` | The yearly recurrence of a **movable** holiday (Easter, Eid, Passover). |
| `JurisdictionHolidays` | Every holiday a jurisdiction observes, as one chronological stream. |
| `last_weekday_of_month` | The last `weekday` of the month: `nth_weekday_of_month(-1, ...)`. |
| `nth_weekday_of_month` | The `n`-th `weekday` of the month (`n` may be negative). |
| `occurrences` | Expand `rec` from `dtstart` in chronological order. |
| `parse_rrule` | Parse an RFC 5545 `RRULE` string (optional `RRULE:` prefix). |
| `Recurrence` | A frozen, hashable RFC 5545 recurrence rule. |

## iCalendar and JSON

Guide: [events.md](events.md)

| Name | What it is |
|---|---|
| `from_ical` | Parse a `VEVENT` (the subset `to_ical` writes) into an `chronologia.events.Event`. |
| `from_json` | Rebuild a value from a `to_json` envelope by its `"type"` tag. |
| `to_ical` | Serialize `obj` to a `VCALENDAR`/`VEVENT` text block. |
| `to_json` | Return `obj.to_json()` — the `json.dumps`-ready envelope dict. |

## EDTF

Guide: [edtf.md](edtf.md)

| Name | What it is |
|---|---|
| `EdtfDate` | An EDTF value: a `DateSpan` plus the EDTF qualifier flags. |
| `EdtfParseError` | Raised for an EDTF string that is malformed or otherwise unparseable. |
| `format_edtf` | Emit the tightest EDTF string for a span, point, or `EdtfDate`. |
| `parse_edtf` | Parse an EDTF string into an `EdtfDate`. |

## Time zones

Guide: [timezones.md](timezones.md)

| Name | What it is |
|---|---|
| `ClockSegment` | A stretch of constant UTC offset: from `start` (aware UTC) onward. |
| `ClockTimeline` | A zone's `[start, end)` history as an ordered clock-granular view. |
| `zone_history_start` | The zone's first transition out of Local Mean Time. |
| `zone_timeline` | Materialize a zone's transitions over `[start, end)` as a view. |
| `ZoneDiscontinuity` | One UTC transition, in the day-level `DiscontinuityKind` vocabulary. |
| `ZoneNeverExisted` | Typed result: a wall-clock reading a spring-forward gap deleted. |

## Parts of the day

Guide: [sun-moon-and-seasons.md](sun-moon-and-seasons.md)

| Name | What it is |
|---|---|
| `DayPart` | A named portion of the civil day, bound to a start/end time-of-day. |
| `daypart_span` | The span a day-part occupies on a concrete date. |
| `moment` | The one instant that `span` stands for, for a program that needs an instant and not a stretch: an alarm, a forecast, a calendar entry. |
| `UnknownDayPartError` | Neither a language entry nor the global default carries the name. |
| `CLDR_VERSION` | constant, `str` |
| `DAY_PARTS` | constant, `dict` |

## Sun, moon and seasons

Guide: [sun-moon-and-seasons.md](sun-moon-and-seasons.md)

| Name | What it is |
|---|---|
| `apparent_solar_time` | Apparent (sundial) solar time for a UTC instant at a longitude. |
| `astronomical_season_span` | The astronomical (equinox-to-solstice) span of `season` in `year`. |
| `equation_of_time` | Equation of time on a given date, as a `datetime.timedelta`. |
| `equinox` | The equinox or solstice of `year` named by `which`. |
| `LMTZone` | A fixed-offset zone: local **mean** solar time at a meridian. |
| `local_mean_time` | Build the local-mean-time zone for a meridian. |
| `lunation_number` | The Brown Lunation Number (BLN) of the lunation containing `instant`. |
| `moon_phase` | The Moon's mean phase at `instant`, as a fraction of a lunation. |
| `next_phase` | The next occurrence of `phase` strictly after `instant`. |
| `NoSunEvent` | A solar boundary that does not occur on a given date/latitude. |
| `previous_phase` | The most recent occurrence of `phase` strictly before `instant`. |
| `solar_term` | The instant of one of the 24 solar terms (jieqi) in `year`. |
| `sun_events` | Solar boundaries of `date` at (`latitude`, `longitude`). |
| `SunEvents` | The solar boundaries of one calendar day at one location, all in UTC. |
| `sunset_day_start` | The sunset that opens the sunset-anchored civil day of `date`. |
| `EOT_ACCURACY` | constant, `timedelta` |
| `EPOCH_NEW_MOON` | constant, `AstroDate` |
| `EQUINOX_ACCURACY` | constant, `timedelta` |
| `MEAN_SYNODIC_MONTH_DAYS` | constant, `float` |
| `MOON_PHASE_ACCURACY` | constant, `timedelta` |
| `SOLAR_ACCURACY` | constant, `timedelta` |
| `SOLAR_TERM_ACCURACY` | constant, `timedelta` |
| `SOLAR_TERM_NAMES` | constant, `tuple` |
| `VALID_YEAR_RANGE` | constant, `tuple` |

## Unequal hours and prayer times

Guide: [sun-moon-and-seasons.md](sun-moon-and-seasons.md)

| Name | What it is |
|---|---|
| `AsrMethod` | An Asr shadow-factor school (majority vs Hanafi), with its citation. |
| `ClockConvention` | An *equal*-hour clock count re-anchored to a solar event. |
| `convention_time` | The instant of clock-count `hour` under `convention` on `date`. |
| `prayer_times` | Islamic prayer times for `date` at (`latitude`, `longitude`), UTC. |
| `PrayerConvention` | A named calculation school: the Fajr/Isha parameters plus a citation. |
| `PrayerTimes` | The day's prayer instants at one location, all in UTC. |
| `temporal_hour_span` | The `hour_number`-th unequal hour of `date` under `system`. |
| `UnequalHourSystem` | A proportional-hour system: `day_hours` of daylight, `night_hours` of night, each an equal fraction of its (date/latitude-varying) span. |
| `ASR_METHODS` | constant, `dict` |
| `BABYLONIAN_HOURS` | constant, `ClockConvention` |
| `CLOCK_CONVENTIONS` | constant, `dict` |
| `CONVENTIONS` | constant, `dict` |
| `EDO_JAPANESE` | constant, `UnequalHourSystem` |
| `ITALIAN_HOURS` | constant, `ClockConvention` |
| `ROMAN_HOURS` | constant, `UnequalHourSystem` |
| `UNEQUAL_HOUR_SYSTEMS` | constant, `dict` |
| `ZMANIM_GRA` | constant, `UnequalHourSystem` |

## Leap seconds

Guide: [sun-moon-and-seasons.md](sun-moon-and-seasons.md)

| Name | What it is |
|---|---|
| `gps_to_utc` | Convert a GPS-time `datetime` to the equivalent UTC `datetime`. |
| `is_leap_second_day` | True if *day* is a UTC calendar date on which a leap second (23:59:60) was inserted, i.e. the day immediately before one of `LEAP_SECONDS`' dates (excluding the initial 1972-01-01 baseline row, which is not itself a leap-second insertion). |
| `table_valid_until` | Return `TABLE_VALID_UNTIL` (the table's confirmed-complete date). |
| `tai_to_utc` | Convert a TAI `datetime` to the equivalent UTC `datetime`. |
| `tt_to_utc` | Convert a Terrestrial Time instant to the equivalent UTC instant. |
| `utc_tai_offset` | Cumulative UTC-TAI offset (whole seconds, TAI ahead of UTC) at *instant*. |
| `utc_to_gps` | Convert a UTC `datetime` to the equivalent GPS-time `datetime`. |
| `utc_to_tai` | Convert a UTC `datetime` to the equivalent TAI `datetime`. |
| `utc_to_tt` | Convert a UTC instant to Terrestrial Time (`TT = TAI + 32.184 s`). |
| `GPS_EPOCH` | constant, `date` |
| `LEAP_SECONDS` | constant, `tuple` |
| `TABLE_VALID_UNTIL` | constant, `date` |
| `TAI_MINUS_GPS` | constant, `int` |
| `TT_MINUS_TAI` | constant, `float` |

## Named periods

Guide: [deep-time.md](deep-time.md)

| Name | What it is |
|---|---|
| `AmbiguousPeriodError` | A bare period name matches several region-tagged entries. |
| `calibrate_c14` | Coarsely calibrate a conventional radiocarbon age to a cal-BP span. |
| `candidates` | Every registry entry whose name matches `name` (any region). |
| `children` | The registry entries whose `NamedPeriod.parent` is `key`. |
| `lookup` | Resolve a period name to its `NamedPeriod`. |
| `NamedPeriod` | A named stretch of time bound to a `DateSpan`. |
| `subdivide` | Return the early/mid/late (or first-/second-half) part of `target`. |
| `ICS_CHART_VERSION` | constant, `str` |
| `INTCAL20_COARSE` | constant, `list` |
| `PERIODS` | constant, `dict` |

## Mars, the Moon and the universe

Guide: [mars-and-beyond.md](mars-and-beyond.md)

| Name | What it is |
|---|---|
| `age_of_universe_gyr` | Closed-form flat-ΛCDM age of the universe, in Gyr. |
| `astro_from_jd` | The `AstroDate` instant of a Julian Date (inverse of `jd_of`). |
| `CosmologyParams` | A named flat-ΛCDM parameter set. |
| `darian` | constant, `DarianCalendar` |
| `DarianCalendar` | The Darian calendar as a Calendar-style object on the sol axis. |
| `DarianDate` | A civil Darian calendar date (year, month 1..24, sol 1..28). |
| `jd_of` | The Julian Date of an `AstroDate` instant (astronomical JD). |
| `lookback_gyr` | Lookback time to redshift `z`, in gigayears (flat ΛCDM). |
| `lookback_time` | Lookback time to redshift `z` as a Before-Present `DateSpan`. |
| `ltc_offset` | The Coordinated Lunar Time offset from Earth time at `instant`. |
| `LunarTimeStandardStatus` | The publication status of a lunar civil time standard, as citable data. |
| `MarsDate` | A civil instant on Mars: an MSD sol number plus a Coordinated Mars Time. |
| `Mission` | A landed Mars mission's sol-count era. |
| `mission_sol` | The one-sol-wide Earth (UTC) `DateSpan` of a mission sol. |
| `msd_from_tt` | Mars Sol Date of a Terrestrial-Time instant. |
| `resolve_cosmic` | Resolve "N years since the Big Bang" into a Before-Present `DateSpan`. |
| `TimeAxis` | A periodic unit counted from an epoch on the TT scale. |
| `to_mars` | Module-level converter: an Earth UTC instant to a `MarsDate`. |
| `tt_from_msd` | The Terrestrial-Time instant of a Mars Sol Date (inverse of `msd_from_tt`). |
| `UncertainEra` | An era whose **epoch is a span**, not a fixed instant. |
| `AGE_OF_UNIVERSE_ERA` | constant, `UncertainEra` |
| `AXES` | constant, `dict` |
| `COSMIC_PERIODS` | constant, `dict` |
| `COSMOLOGIES` | constant, `dict` |
| `DARIAN_EPOCH_MSD` | constant, `int` |
| `DARIAN_MONTHS` | constant, `tuple` |
| `DARIAN_WEEKDAYS` | constant, `tuple` |
| `EARTH_DAY_SECONDS` | constant, `float` |
| `HUBBLE_TIME_GYR` | constant, `float` |
| `LTC_DRIFT_MICROSECONDS_PER_DAY` | constant, `float` |
| `LTC_STATUS` | constant, `LunarTimeStandardStatus` |
| `LUNAR_DAY_SECONDS` | constant, `float` |
| `MARS_SOL_RATIO` | constant, `float` |
| `MARS_SOL_SECONDS` | constant, `float` |
| `MISSION_ERAS` | constant, `dict` |
| `UNIVERSE_AGE_GYR` | constant, `Decimal` |
| `UNIVERSE_AGE_UNCERTAINTY_GYR` | constant, `Decimal` |

## Names that the guides import from a module

| Name | Module | What it is |
|---|---|---|
| `spoken_date` | `chronologia.spoken` | The spoken form of a full or partial date. |
| `spoken_time` | `chronologia.spoken` | The spoken form of a clock time. |
| `spoken_date_time` | `chronologia.spoken` | The spoken form of a date with a clock time: "Friday at nine o'clock". |
| `spoken_year` | `chronologia.spoken` | The spoken form of a year from 1 to 9999. |
| `spoken_duration` | `chronologia.spoken` | A length of time: "two minutes forty-three seconds", or "2:43" with `speech=False`. |
| `writes` | `chronologia.spoken` | True when chronologia has a date, a time and a year writer for the tag. |
| `revision` | `chronologia.spoken` | The version string of the writer data. |
| `UnsupportedForm` | `chronologia.spoken` | The language has no reading for this form, field, style or case. |
| `written_date` | `chronologia.written` | The full or partial date. `weekday` is 0 for Monday. |
| `written_time` | `chronologia.written` | The clock time in digits: "6:30 PM", "18:30". With no minute, the hour alone: "6 PM", "18 Uhr". |
| `written_day_period` | `chronologia.written` | The text that a 12-hour time has for the part of the day: "PM", "abends". |
| `written_duration` | `chronologia.written` | A length of time as a clock: "1:30", "1:00:00", "1d 2:00:00". |
| `mayan_long_count_to_jdn` | `chronologia.calendars` | Five-place Maya Long Count -> JDN (mixed radix 20/20/18/20/1). |
| `mayan_long_count_from_jdn` | `chronologia.calendars` | JDN -> five-place Maya Long Count `(baktun, katun, tun, uinal, kin)`. |
| `DateTimeEngine` | `chronologia.extract` | The stages of the extractor for one language, for work on the library itself; a program calls `extract_timespan`. |
| `load_lang_spec` | `chronologia.extract` | The locale data of `lang`, from the folder `locale_dir`. |
| `reads` | `chronologia.extract.numlayer` | Whether numtag reads the numbers of `lang`, a locale or a region tag. |
| `main` | `chronologia.__main__` | Parse `argv` and run the chosen subcommand; return an exit code. |

<!-- names:end -->

---
[← Command line](command-line.md) · [Home](index.md) · [Design: the developer's tour →](design.md)
