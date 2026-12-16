# csvshape

Check a CSV before an import. Find the original line behind a duplicate, detect
columns that moved since yesterday, and get a count of rejected rows without
printing your customers' data. Runs locally with Python 3.10+ and SQLite.

## Try it in a checkout

[Download the tagged source](https://github.com/yossieh/csvshape/releases/latest), extract it and open a terminal in the extracted folder. No installation is required. On Windows, use `py -3` in place of `python3`.

The [sample orders](examples/orders.csv) contain three intentional errors.

```sh
python3 csvshape.py examples/orders.csv --key store --key id --require item
```

```text
FAIL  5 rows, 3 invalid, 3 columns
  line 5  duplicate_key  first_line=2
  line 6  blank_value  column=3
  line 7  wrong_width  expected=3 actual=4
```

East and West can both have order 001. The second 001 in East is a duplicate.
The first item spans two physical lines. Open the file in a text editor and
jump straight to line 5 to find the repeat.

Run the same command with [clean.csv](examples/clean.csv) to see a passing check.

```sh
python3 csvshape.py examples/clean.csv --key store --key id --require item
```

```text
PASS  2 rows, 0 invalid, 3 columns
```

For [semicolon.csv](examples/semicolon.csv), quote the delimiter so the shell
passes `;` to csvshape.

```sh
python3 csvshape.py examples/semicolon.csv --delimiter ";" --key id
```

```text
FAIL  3 rows, 1 invalid, 2 columns
  line 4  duplicate_key  first_line=2
```

The quotes in `"Paper; blue"` keep the semicolon inside one field. Line 4
repeats the ID from line 2, so the command exits with status `1`.

## Install

In a virtual environment, run `python -m pip install .` from the checkout.
Or install a tagged version directly from GitHub:

```sh
python -m pip install git+https://github.com/yossieh/csvshape.git@v0.1.0
csvshape examples/clean.csv --key store --key id --require item
```

## Use it before a load

```sh
# Keep the first known-good export as a header contract.
csvshape today.csv --against yesterday.csv --key customer_id --require email

# Get machine-readable diagnostics with a maximum of five examples.
csvshape - --delimiter tab --key id --json --limit 5 < incoming.tsv
```

Exit **0** means all requested checks passed. **1** means the whole input was
scanned and issues were found. **2** means the scan could not finish or the
invocation was invalid. Never load on a nonzero exit.

The JSON report includes `complete`, `columns`, `rows`, `invalid_rows`, issue
`counts`, a bounded `issues` list and the number of issues `omitted`. Bad CLI
arguments instead print usage to stderr. Row counts exclude the header and
any record whose parsing failed. A record with three issues counts once as
invalid. Header drift fails the file independently of row errors.

## Rules and tradeoffs

- Input is UTF-8 with optional BOM. Use a single delimiter character or
  `tab` for both files. Standard CSV double quoting applies. Python's
  strict CSV parser and its field size limit apply. A parse failure stops
  the scan because the next record boundary may be ambiguous.
- The first record must contain nonempty, unique names. Names and keys
  are trimmed and case sensitive. Leading zeroes matter. Positions start at 1.
- `--against` compares header names and order. Only the reference header
  is parsed. Reported positions refer to the input unless marked as reference.
- Repeat `--require` for nonblank fields. Repeated `--key` flags form one
  composite key. Its fields must be nonblank. First occurrences reserve a
  key even if another required field is blank. Wrong-width rows, including
  empty lines, are counted and skipped. Unknown rule indices enumerate
  key arguments first, then required columns.
- No network calls or edits to the inputs. Reports omit column names and
  cell values. Key checks use a temporary SQLite database that may write
  key values to local disk until closed. Use a trusted machine with room
  for the key index. The default report retains 20 examples.
- This checks structure and the rules you supply. It does not validate
  dates, email syntax, spreadsheet formulas or business-specific content.

## Contributing

Found a CSV that behaves unexpectedly? [Report it with a synthetic example](https://github.com/yossieh/csvshape/issues/new?template=bug.md). Please keep real exports private.

See the [contributor guide](CONTRIBUTING.md) for starter issues and tests, or [report a security issue privately](SECURITY.md). Licensed under [MIT](LICENSE).
