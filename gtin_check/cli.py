"""Command line interface, using only the Python standard library."""
import argparse
import csv
from dataclasses import asdict
import json
from pathlib import Path
import sys
from typing import TextIO

from .core import check_digit, inspect_code

REPORT_FIELDS = ("line", "status", "issue", "gtin14", "expected_digit",
                 "first_line")


class CSVInputError(ValueError):
    """The CSV structure is ambiguous or malformed."""


def audit_csv(source: TextIO, column: str = "gtin") -> list[dict]:
    """Return one report row per input record; never report invalid raw data."""
    reader = csv.reader(source, strict=True)
    try:
        header = next(reader, None)
        if not header:
            raise CSVInputError("missing CSV header")
        if len(set(header)) != len(header) or any(not name for name in header):
            raise CSVInputError("duplicate or empty header names")
        if column not in header:
            raise CSVInputError("required GTIN column not found")
        index = header.index(column)
        seen: dict[str, int] = {}
        report: list[dict] = []
        while True:
            start_line = reader.line_num + 1
            fields = next(reader, None)
            if fields is None:
                break
            if len(fields) != len(header):
                raise CSVInputError(
                    f"record beginning at line {start_line} has wrong column count")
            result = inspect_code(fields[index])
            item = {"line": start_line, **asdict(result), "first_line": ""}
            if result.status == "valid":
                prior = seen.get(result.gtin14)
                if prior is not None:
                    item.update(status="duplicate", issue="repeated_gtin14",
                                first_line=prior)
                else:
                    seen[result.gtin14] = start_line
            report.append(item)
        return report
    except csv.Error as error:
        raise CSVInputError(f"malformed CSV near line {reader.line_num}") from error


def write_report(rows: list[dict], target: TextIO) -> None:
    writer = csv.DictWriter(target, fieldnames=REPORT_FIELDS,
                            lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)


def save_report(path: Path, rows: list[dict]) -> None:
    """Create a new report exclusively. Never replace the source or existing file."""
    created = False
    try:
        with path.open("x", encoding="utf-8", newline="") as target:
            created = True
            write_report(rows, target)
    except BaseException:
        if created:
            try:
                path.unlink()
            except OSError:
                # Preserve the original exception; caller is told write failed.
                pass
        raise


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m gtin_check",
        description="Check GTIN syntax, check digits and canonical duplicates offline.")
    parser.add_argument("--version", action="version", version="%(prog)s 0.1.0")
    sub = parser.add_subparsers(dest="command", required=True)
    check = sub.add_parser("check", help="check one or more complete GTINs")
    check.add_argument("codes", nargs="+")
    digit = sub.add_parser("digit", help="append a check digit to a GTIN body")
    digit.add_argument("body")
    audit = sub.add_parser("audit", help="audit a UTF-8 CSV and report duplicates")
    audit.add_argument("path", type=Path)
    audit.add_argument("--column", default="gtin", help="exact input header name")
    audit.add_argument("-o", "--output", type=Path, help="new CSV report path")
    args = parser.parse_args(argv)
    try:
        if args.command == "digit":
            try:
                print(args.body + check_digit(args.body))
            except ValueError as exc:
                print(str(exc), file=sys.stderr)
                return 2
            return 0
        if args.command == "check":
            valid = True
            for position, code in enumerate(args.codes, 1):
                result = inspect_code(code)
                print(json.dumps({"position": position, **asdict(result)}))
                valid = valid and result.status == "valid"
            return 0 if valid else 1
        with args.path.open("r", encoding="utf-8-sig", newline="") as source:
            rows = audit_csv(source, args.column)
        if args.output is None:
            write_report(rows, sys.stdout)
        else:
            save_report(args.output, rows)
        return 1 if any(row["status"] != "valid" for row in rows) else 0
    except (OSError, UnicodeError) as error:
        # Deliberately avoid echoing filesystem paths or raw input cells.
        print(f"I/O or encoding error: {type(error).__name__}", file=sys.stderr)
        return 2
    except CSVInputError as error:
        print(str(error), file=sys.stderr)
        return 2
