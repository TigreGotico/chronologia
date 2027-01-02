# Command line

<!-- agent-hint
covers: the chronologia command, its subcommands and the in-process entry point
source: chronologia/__main__.py
generated: no
verify: .venv/bin/python -m chronologia easter 2024 | grep -qx 'Easter 2024 (gregorian): 2024-03-31'
see: README.md, docs/index.md
-->

This page answers: how do I use chronologia from a shell or from a test?

The package installs a `chronologia` command. You can also run `python -m chronologia`. Each subcommand prints one line:

```bash
chronologia convert 2024-06-01 --to hebrew        # gregorian 2024-06-01 = hebrew 5784-02-24
chronologia extract "last summer"                 # -> [..., ...) (year)
chronologia holidays US 2024                       # one date + name per line
chronologia easter 2024                            # Easter 2024 (gregorian): 2024-03-31
chronologia when 1984-06?                          # -> [1984-06-01..., 1984-07-01...) [?]
```

A script or test can call the same entry point in-process. Give `main` an argument list. It prints to stdout and returns an exit code:

```python
from chronologia.__main__ import main

main(["easter", "2024"])                            # Easter 2024 (gregorian): 2024-03-31
main(["convert", "2024-06-01", "--to", "coptic"])   # gregorian 2024-06-01 = coptic 1740-09-24
main(["when", "1984-06?"])                          # 1984-06? -> [1984-06-01T00:00:00, 1984-07-01T00:00:00) [?]
```

Years before the common era need argparse's `--` separator, so the leading `-` is not read as a flag: `chronologia convert --from julian --to gregorian -- -0043-03-15`.

---
[← Civil holidays](civil-holidays.md) · [Home](index.md) · [Design: the developer's tour →](design.md)
