"""Validate public aggregate exports with Python 3.11 or later."""

import csv
from datetime import datetime
from decimal import Decimal, InvalidOperation
import json
import math
from pathlib import Path
import re
import sys

LEADERBOARDS = Path(__file__).resolve().parents[1] / "leaderboards"
WILSON_Z = 1.959963984540054
RATE_TOL = Decimal("0.001")
WILSON_TOL = 0.002

# Identifier patterns in the schema also exclude paths, URLs and multiline text.
SECRET = re.compile(
    r"(?:gh[pousr]_|github_pat_|sk[-_]|xox[baprs]-|AKIA[0-9A-Z]{16})",
    re.IGNORECASE,
)


def resolve_property(prop, schema):
    defs = schema.get("$defs", {})
    if "$ref" in prop:
        ref_name = prop["$ref"].rsplit("/", 1)[-1]
        base = dict(defs[ref_name])
        base.update({k: v for k, v in prop.items() if k != "$ref"})
        return base, [base["pattern"]] if "pattern" in base else []
    if "allOf" in prop:
        merged = {}
        patterns = []
        for sub in prop["allOf"]:
            resolved, sub_patterns = resolve_property(sub, schema)
            merged.update(resolved)
            patterns.extend(sub_patterns)
        return merged, patterns
    return prop, [prop["pattern"]] if "pattern" in prop else []


def wilson_95(passed, total):
    p = passed / total
    z2 = WILSON_Z * WILSON_Z
    denom = 1.0 + z2 / total
    center = (p + z2 / (2.0 * total)) / denom
    half = (WILSON_Z * math.sqrt((p * (1.0 - p) + z2 / (4.0 * total)) / total)) / denom
    return max(0.0, center - half), min(1.0, center + half)


def reject_constant(_value):
    raise ValueError("non-finite number")


def unique_object(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate JSON field")
    return result


def validate_row(row, schema):
    if not isinstance(row, dict):
        raise ValueError("expected an aggregate object")
    properties = schema["properties"]
    if schema["additionalProperties"] is False and row.keys() - properties.keys():
        raise ValueError("unknown field")
    if set(schema["required"]) - row.keys():
        raise ValueError("missing required field")

    for field, value in row.items():
        rules, patterns = resolve_property(properties[field], schema)
        if rules["type"] == "string":
            if (
                not isinstance(value, str)
                or "\n" in value
                or "\r" in value
                or not rules.get("minLength", 0) <= len(value) <= min(120, rules["maxLength"])
                or not all(re.fullmatch(pattern, value) for pattern in patterns)
                or SECRET.search(value)
            ):
                raise ValueError(f"{field} contains an invalid or sensitive string")
            if rules.get("format") == "date-time":
                try:
                    datetime.fromisoformat(value)
                except ValueError:
                    raise ValueError(f"{field} is not a valid UTC timestamp") from None
            continue

        if type(value) not in (int, Decimal):
            raise ValueError(f"{field} must be numeric")
        if isinstance(value, Decimal) and not value.is_finite():
            raise ValueError(f"{field} must be finite")
        if (
            rules["type"] == "integer"
            and isinstance(value, Decimal)
            and value != value.to_integral_value()
        ):
            raise ValueError(f"{field} must be an integer")
        if value < rules["minimum"] or ("maximum" in rules and value > rules["maximum"]):
            raise ValueError(f"{field} is outside its allowed range")

    if row["tasks_passed"] > row["tasks_total"]:
        raise ValueError("tasks_passed exceeds tasks_total")
    expected_rate = Decimal(row["tasks_passed"]) / Decimal(row["tasks_total"])
    if abs(Decimal(row["pass_rate"]) - expected_rate) > RATE_TOL:
        raise ValueError("pass_rate does not match tasks_passed / tasks_total")
    if not row["wilson_low"] <= row["pass_rate"] <= row["wilson_high"]:
        raise ValueError("Wilson interval must contain the pass rate")
    expected_low, expected_high = wilson_95(int(row["tasks_passed"]), int(row["tasks_total"]))
    if (
        abs(float(row["wilson_low"]) - expected_low) > WILSON_TOL
        or abs(float(row["wilson_high"]) - expected_high) > WILSON_TOL
    ):
        raise ValueError("Wilson interval does not match the 95% Wilson score bounds")
    false_count = round(float(row["false_success_rate"]) * int(row["tasks_total"]))
    expected_false_rate = Decimal(false_count) / Decimal(row["tasks_total"])
    if abs(Decimal(row["false_success_rate"]) - expected_false_rate) > RATE_TOL:
        raise ValueError("false_success_rate must equal an integer count divided by tasks_total")
    if int(row["tasks_passed"]) + false_count > int(row["tasks_total"]):
        raise ValueError("tasks_passed + false_success_count cannot exceed tasks_total")


def validate_csv(path, schema):
    fields = schema["required"]
    with path.open(encoding="utf-8", newline="") as file:
        reader = csv.reader(file, strict=True)
        header = next(reader, [])
        if len(header) != len(fields) or set(header) != set(fields):
            raise ValueError("CSV header must contain each required field exactly once")
        for values in reader:
            try:
                if len(values) != len(fields):
                    raise ValueError("wrong number of columns")
                row = {}
                for field, value in zip(header, values):
                    rules, _ = resolve_property(schema["properties"][field], schema)
                    if rules["type"] != "string":
                        try:
                            value = json.loads(value, parse_float=Decimal, parse_constant=reject_constant)
                        except (ValueError, InvalidOperation):
                            raise ValueError(f"{field} must be finite and numeric") from None
                    row[field] = value
                validate_row(row, schema)
            except ValueError as error:
                raise ValueError(f"CSV line {reader.line_num}: {error}") from None


def validate_leaderboards(directory):
    schema_path = directory / "schema.json"
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    validate_csv(directory / "results.csv", schema)
    for index, path in enumerate(sorted(directory.rglob("*.json")), start=1):
        if path == schema_path:
            continue
        try:
            data = json.loads(
                path.read_text(encoding="utf-8"), parse_float=Decimal,
                parse_constant=reject_constant, object_pairs_hook=unique_object,
            )
            for row_number, row in enumerate(data if isinstance(data, list) else [data], start=1):
                try:
                    validate_row(row, schema)
                except ValueError as error:
                    raise ValueError(f"row {row_number}: {error}") from None
        except (ValueError, OSError, InvalidOperation) as error:
            # Export filenames and values can themselves contain sensitive text.
            message = "could not read or decode JSON" if isinstance(
                error, (OSError, UnicodeError, InvalidOperation)
            ) else str(error)
            raise ValueError(f"JSON file {index}: {message}") from None


def main():
    try:
        validate_leaderboards(LEADERBOARDS)
    except (OSError, ValueError, csv.Error) as error:
        print(f"Leaderboard validation failed: {error}", file=sys.stderr)
        return 1
    print("Leaderboard validation passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
