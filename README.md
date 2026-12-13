# schema-drift

![tests](https://github.com/rcortez056-spec/schema-drift/actions/workflows/tests.yml/badge.svg)

**The problem:** an API or data feed quietly changes shape. A field disappears, an `id` turns from a number into a string, a field that was always there starts going missing. Your code breaks later, far from the cause.

**What this does:** give it two JSON samples, an older one and a newer one. It works out the structure of each, compares them, and tells you exactly what drifted and which changes are likely to break code that read the old data. It can also write an interactive HTML report.

No dependencies. Plain Python 3.9+.

## Run it

```
python -m schemadrift old.json new.json
python -m schemadrift old.json new.json --html report.html
python -m schemadrift old.json new.json --fail-on-breaking   # exit 1 if anything breaking (for CI)
python -m schemadrift old.json new.json --format json
```

Files can be `.json` (one document) or `.jsonl` / `.ndjson` (one document per line). With JSON Lines, every line is a sample, which is how the tool learns that a field is sometimes missing.

## Example

`examples/orders_v1.json` and `examples/orders_v2.json` are two versions of an order payload. This is the real output:

```
schema-drift: orders_v1.json -> orders_v2.json
9 changes, 3 breaking

ok        $.currency          added (string)
ok        $.customer.loyalty  added (object)
BREAKING  $.customer.phone    removed (string)
ok        $.items[].discount  added (number)
ok        $.items[].gift      removed (boolean, it was already optional)
ok        $.items[].price     integer -> integer | number
BREAKING  $.order_id          type integer -> string
BREAKING  $.shipping.days     type integer -> null
ok        $.total             integer -> number

added 3 | removed 2 | type changed 2 | widened 2 | became optional 0 | became required 0
```

**Live demo:** https://schema-drift-examples.vercel.app

`examples/report.html` is the interactive report for the same pair, and the live demo above is that file. Open it in a browser: a strip along the top shows every field in order (colored when changed, tall when breaking), the tree below collapses and filters, and clicking a field shows what changed about it. It is one self-contained file with no network calls.

## What counts as breaking

This is a rule of thumb from the point of view of code that reads the new data but was written for the old data.

| Change | Breaking? |
|---|---|
| Field removed | Yes, unless the old data already left it out sometimes |
| Type changed (for example number to string) | Yes |
| Field became optional (now missing from some objects) | Yes |
| Field added | No |
| Field became required (now in every object) | No |
| integer widened to number | No, but reported |

## In CI

```
- run: python -m schemadrift samples/last_release.json samples/current.json --fail-on-breaking
```

Exit codes: `0` no breaking change (or the flag is off), `1` breaking change found, `2` a file could not be read.

## Tests

```
python -m unittest discover -s tests -t .
```

41 tests cover inference, every kind of drift, the file loaders, the CLI exit codes, and the HTML report, including that field names containing markup cannot break out of the page.

## Honest limits

- **It compares structure, not values.** Field names, types, and whether a field is always present. A field whose meaning changed but whose type stayed the same will not show up.
- **The schema comes from your samples, not from a contract.** If a field never appears in the samples you give it, the tool cannot know it exists. "Always present" only means present in every sample you provided, so more samples give a more trustworthy answer.
- **"Breaking" is a heuristic.** Your consumers may care about things this does not model, such as new allowed values for a string field or the order of items in an array.
- **Types are coarse.** Strings are all `string` (no formats or enums), and numbers are only `integer` or `number`. Python reads `1.0` and `1e2` as numbers, not integers.
- **Arrays are merged into one item shape.** Arrays where each position means something different (like `[lat, lng]`) are not told apart.
- **Whole files are read into memory.** It is not built for multi-gigabyte inputs.
- **Only JSON and JSON Lines.** No YAML, CSV, or XML.
- **Paths use dots.** A key that itself contains a dot makes the printed path ambiguous (the data is still compared correctly).
- **The HTML report needs a browser with JavaScript.** The terminal output does not.

## License

MIT. Copyright (c) 2026 Ramon Cortez.
