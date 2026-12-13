"""Check a CSV before importing it. Only locations and counts leave the parser."""
import argparse
import csv
import io
import json
import sqlite3
import sys
from collections import Counter
from contextlib import ExitStack, closing
from pathlib import Path


class Report:
    def __init__(self, limit):
        self.limit = limit
        self.counts = Counter()
        self.issues = []
        self.rows = self.bad = self.columns = 0
        self.complete = False

    def add(self, code, line, **details):
        self.counts[code] += 1
        if len(self.issues) < self.limit:
            self.issues.append(dict(code=code, line=line, **details))

    def result(self):
        return dict(complete=self.complete, columns=self.columns, rows=self.rows,
                    invalid_rows=self.bad, counts=dict(self.counts),
                    issues=self.issues, omitted=sum(self.counts.values()) - len(self.issues))


def header_errors(names, report, source):
    seen = {}
    for pos, name in enumerate(names, 1):
        if not name:
            report.add("empty_header", 1, source=source, column=pos)
        elif name in seen:
            report.add("duplicate_header", 1, source=source, column=pos,
                       first_column=seen[name])
        else:
            seen[name] = pos
    if not names:
        report.add("missing_header", 1, source=source)


def scan(reader, reference, args, report, stack):
    names = [s.strip() for s in next(reader, [])]
    report.columns = len(names)
    header_errors(names, report, "input")
    if reference is not None:
        header_errors(reference, report, "reference")
    if report.counts:
        return

    positions = {name: i for i, name in enumerate(names)}
    if reference is not None:
        expected = set(reference)
        for i, name in enumerate(reference, 1):
            if name not in positions:
                report.add("missing_column", 1, reference_column=i)
            elif positions[name] != i - 1:
                report.add("moved_column", 1, reference_column=i, column=positions[name]+1)
        for name, i in positions.items():
            if name not in expected:
                report.add("extra_column", 1, column=i+1)

    for i, name in enumerate(args.key + args.require, 1):
        if name not in positions:
            report.add("unknown_rule_column", 1, rule_index=i)
    if report.counts["unknown_rule_column"]:
        return

    key = [positions[n] for n in args.key]
    required = sorted({positions[n] for n in args.require} | set(key))
    if key:
        # Empty SQLite filename creates a private temporary database, deleted on close.
        db = stack.enter_context(closing(sqlite3.connect("")))
        db.execute("CREATE TABLE seen (k TEXT PRIMARY KEY, line INTEGER) WITHOUT ROWID")

    while True:
        line = reader.line_num + 1
        try:
            row = next(reader)
        except StopIteration:
            report.complete = True
            return
        except csv.Error:
            report.add("parse_error", line, end_line=reader.line_num)
            return
        report.rows += 1
        if len(row) != len(names):
            report.add("wrong_width", line, expected=len(names), actual=len(row))
            report.bad += 1
            continue
        missing = [i for i in required if not row[i].strip()]
        for i in missing:
            report.add("blank_value", line, column=i+1)
        duplicate = False
        if key and not any(i in missing for i in key):
            value = json.dumps([row[i].strip() for i in key], ensure_ascii=False)
            if not db.execute("INSERT OR IGNORE INTO seen VALUES (?, ?)", (value, line)).rowcount:
                first, = db.execute("SELECT line FROM seen WHERE k=?", (value,)).fetchone()
                report.add("duplicate_key", line, first_line=first)
                duplicate = True
        if missing or duplicate:
            report.bad += 1


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", help="UTF-8 CSV path or - for stdin")
    parser.add_argument("--against", type=Path, help="compare with this file's header")
    parser.add_argument("--key", action="append", default=[], help="repeat for a composite key")
    parser.add_argument("--require", action="append", default=[], help="nonblank column, repeatable")
    parser.add_argument("--delimiter", default=",", help="one character or tab")
    parser.add_argument("--limit", type=int, default=20, help="maximum issue examples")
    parser.add_argument("--json", action="store_true", help="emit one JSON report")
    args = parser.parse_args(argv)
    delimiter = "\t" if args.delimiter == "tab" else args.delimiter
    if len(delimiter) != 1 or delimiter in '\r\n"\0' or args.limit < 0:
        parser.error("invalid delimiter or negative limit")
    report = Report(args.limit)
    with ExitStack() as stack:
        def open_csv(path):
            stream = (io.TextIOWrapper(sys.stdin.buffer, encoding="utf-8-sig", newline="")
                      if path == "-" else Path(path).open(encoding="utf-8-sig", newline=""))
            if path == "-":
                stack.callback(stream.detach)
            else:
                stack.enter_context(stream)
            return csv.reader(stream, delimiter=delimiter, strict=True)

        source = "reference" if args.against else "input"
        try:
            reference = None
            if args.against:
                reference = [s.strip() for s in next(open_csv(args.against), [])]
            source = "input"
            scan(open_csv(args.file), reference, args, report, stack)
        except (UnicodeError, OSError, csv.Error, sqlite3.Error, ValueError) as exc:
            report.add("read_error", None, source=source, reason=type(exc).__name__)
    result = report.result()
    status = 2 if not report.complete else int(bool(report.counts))
    if args.json:
        print(json.dumps(result))
    else:
        print(f"{['PASS', 'FAIL', 'INCOMPLETE'][status]}  {report.rows} rows, "
              f"{report.bad} invalid, {report.columns} columns")
        for issue in report.issues:
            details = " ".join(f"{k}={v}" for k, v in issue.items() if k not in ('code', 'line'))
            print(f"  line {issue['line'] or '?'}  {issue['code']}  {details}".rstrip())
        if result["omitted"]:
            print(f"  {result['omitted']} more issues omitted")
    return status


if __name__ == "__main__":
    sys.exit(main())
