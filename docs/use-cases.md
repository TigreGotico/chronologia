# Tasks

<!-- agent-hint
covers: one short recipe page for each common task, with the call and the printed value
source: docs/task-*.md
generated: no
verify: diff <(grep -o '(task-[a-z-]*\.md)' docs/use-cases.md | tr -d "()" | sort -u) <(cd docs && ls task-*.md | sort)
see: docs/audiences.md, docs/getting-started.md
-->

Each page below gives one task: what you want, the call, and the value that it prints. Every example runs as shown.

| Task | What you want |
|---|---|
| [Read one date from a sentence](task-read-one-date.md) | You have a sentence that holds one date, and you want the date and the words that are left. |
| [Read every date in a text](task-read-every-date.md) | You have a text with more than one date, and you want each date and the place where it occurs. |
| [Read a range](task-ranges.md) | You have a phrase with two ends, or one end and the present, and you want one span. |
| [Read a length of time](task-durations.md) | You have a phrase that gives a length of time, not a date, and you want a `timedelta`. |
| [Read a repeating rule](task-recurrence.md) | You have a phrase such as "every other monday at 9", and you want a rule and its next dates. |
| [Count working days in a jurisdiction](task-holidays.md) | You want "in 2 business days" to skip the public holidays of one country, and you want to see those holidays. |
| [Rank the possible readings](task-candidates.md) | A phrase has more than one reading, and you want to see each reading and its score. |
| [Refuse a weak reading](task-refuse.md) | A date in the text can also be a place name or a holiday name, and you want to know this or drop the reading. |
| [Find out why a date is refused](task-impossible-dates.md) | A phrase names a date that does not exist, and you want the reason, not only `None`. |
| [Write a date as words](task-spoken.md) | You have a date or a clock time, and you want the words that a person says aloud. |

[Who is this for?](audiences.md) gives longer programs for seven kinds of reader.

---
[Home](index.md) · [Read one date from a sentence →](task-read-one-date.md)
