#!/usr/bin/env python3
"""
Data Converter - Unified format translation for geometric cryptanalysis
========================================================================

Standardizes signature data across Python/JavaScript/Rust tools.

Standard schema:
  {
    "r": "0x...",          # Signature component r (hex or decimal)
    "s": "0x...",          # Signature component s (hex or decimal)
    "h": "0x...",          # Message hash (hex or decimal)
    "origin": "...",       # Optional: data source label
    "timestamp": "..."     # Optional: ISO 8601 timestamp
  }

Supported formats:
  - CSV:   r,s,h[,origin[,timestamp]]
  - JSON:  Single object or array of objects
  - JSONL: Newline-delimited JSON objects

Usage:
  python3 data_converter.py --in data.csv --out data.jsonl
  python3 data_converter.py --in data.jsonl --out data.csv --format csv
"""

import argparse
import csv
import json
import sys
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional


class SignatureRecord:
    """Normalized signature record with validation."""

    def __init__(
        self,
        r: str,
        s: str,
        h: str,
        origin: Optional[str] = None,
        timestamp: Optional[str] = None,
    ):
        self.r = self._normalize_value(r)
        self.s = self._normalize_value(s)
        self.h = self._normalize_value(h)
        self.origin = origin
        self.timestamp = timestamp

    @staticmethod
    def _normalize_value(val: Any) -> str:
        """Normalize numeric value to hex string."""
        if val is None:
            raise ValueError("r, s, h cannot be None")
        if isinstance(val, int):
            return f"0x{val:064x}"
        val_str = str(val).strip()
        if not val_str:
            raise ValueError("Empty value")
        # Ensure hex prefix
        if val_str.startswith("0x") or val_str.startswith("0X"):
            return val_str
        # Try parsing as decimal
        try:
            return f"0x{int(val_str):064x}"
        except ValueError:
            # Assume it's already hex without prefix
            return f"0x{val_str}"

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        d = {"r": self.r, "s": self.s, "h": self.h}
        if self.origin:
            d["origin"] = self.origin
        if self.timestamp:
            d["timestamp"] = self.timestamp
        return d

    def to_csv_row(self) -> List[str]:
        """Convert to CSV row."""
        row = [self.r, self.s, self.h]
        if self.origin:
            row.append(self.origin)
        if self.timestamp:
            row.append(self.timestamp)
        return row

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "SignatureRecord":
        """Parse from dictionary with flexible key names."""
        r = d.get("r") or d.get("R")
        s = d.get("s") or d.get("S")
        h = d.get("h") or d.get("z") or d.get("hash") or d.get("message_hash")
        origin = d.get("origin") or d.get("source")
        timestamp = d.get("timestamp") or d.get("time")

        if not all([r, s, h]):
            raise ValueError(f"Missing required fields in: {d}")

        return cls(r=r, s=s, h=h, origin=origin, timestamp=timestamp)


def detect_format(path: Path, for_writing: bool = False) -> str:
    """Auto-detect file format from extension and content.

    Args:
        path: File path
        for_writing: If True, only use extension (don't try to read file)
    """
    suffix = path.suffix.lower()
    if suffix == ".csv":
        return "csv"
    elif suffix in [".json", ".jsonl"]:
        if for_writing or not path.exists():
            # Can't peek content, use suffix
            return "json" if suffix == ".json" else "jsonl"
        # Peek at first line to distinguish JSON from JSONL
        with open(path, "r") as f:
            first_line = f.readline().strip()
            if first_line.startswith("{"):
                return "jsonl"
            elif first_line.startswith("["):
                return "json"
            else:
                return "jsonl"  # Default assumption
    else:
        raise ValueError(f"Unknown format for {path}")


def read_csv(path: Path) -> Iterator[SignatureRecord]:
    """Read signatures from CSV file."""
    with open(path, "r") as f:
        reader = csv.DictReader(f)
        for row in reader:
            try:
                yield SignatureRecord.from_dict(row)
            except (ValueError, KeyError) as e:
                print(f"Warning: Skipping invalid row: {e}", file=sys.stderr)


def read_json(path: Path) -> Iterator[SignatureRecord]:
    """Read signatures from JSON file (array of objects)."""
    with open(path, "r") as f:
        data = json.load(f)
        if isinstance(data, dict):
            # Single object
            yield SignatureRecord.from_dict(data)
        elif isinstance(data, list):
            # Array of objects
            for obj in data:
                try:
                    yield SignatureRecord.from_dict(obj)
                except (ValueError, KeyError) as e:
                    print(f"Warning: Skipping invalid record: {e}", file=sys.stderr)
        else:
            raise ValueError("JSON must be object or array")


def read_jsonl(path: Path) -> Iterator[SignatureRecord]:
    """Read signatures from JSONL file (newline-delimited)."""
    with open(path, "r") as f:
        for line_no, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
                yield SignatureRecord.from_dict(obj)
            except (json.JSONDecodeError, ValueError, KeyError) as e:
                print(
                    f"Warning: Skipping invalid line {line_no}: {e}", file=sys.stderr
                )


def write_csv(records: List[SignatureRecord], path: Path):
    """Write signatures to CSV file."""
    with open(path, "w", newline="") as f:
        if not records:
            return
        # Determine header from first record
        fieldnames = ["r", "s", "h"]
        if records[0].origin:
            fieldnames.append("origin")
        if records[0].timestamp:
            fieldnames.append("timestamp")
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for rec in records:
            writer.writerow(rec.to_dict())


def write_json(records: List[SignatureRecord], path: Path):
    """Write signatures to JSON file (array format)."""
    data = [rec.to_dict() for rec in records]
    with open(path, "w") as f:
        json.dump(data, f, indent=2)


def write_jsonl(records: List[SignatureRecord], path: Path):
    """Write signatures to JSONL file (newline-delimited)."""
    with open(path, "w") as f:
        for rec in records:
            json.dump(rec.to_dict(), f)
            f.write("\n")


def convert(input_path: Path, output_path: Path, output_format: Optional[str] = None):
    """Convert between formats."""
    # Detect input format
    input_format = detect_format(input_path)
    print(f"Input format: {input_format}", file=sys.stderr)

    # Read records
    if input_format == "csv":
        records = list(read_csv(input_path))
    elif input_format == "json":
        records = list(read_json(input_path))
    elif input_format == "jsonl":
        records = list(read_jsonl(input_path))
    else:
        raise ValueError(f"Unsupported input format: {input_format}")

    print(f"Read {len(records)} signatures", file=sys.stderr)

    # Determine output format
    if output_format is None:
        output_format = detect_format(output_path, for_writing=True)
    print(f"Output format: {output_format}", file=sys.stderr)

    # Write records
    if output_format == "csv":
        write_csv(records, output_path)
    elif output_format == "json":
        write_json(records, output_path)
    elif output_format == "jsonl":
        write_jsonl(records, output_path)
    else:
        raise ValueError(f"Unsupported output format: {output_format}")

    print(f"Wrote {len(records)} signatures to {output_path}", file=sys.stderr)


def validate(path: Path):
    """Validate format and schema compliance."""
    fmt = detect_format(path)
    print(f"Validating {path} (format: {fmt})")

    count = 0
    errors = 0

    if fmt == "csv":
        reader = read_csv(path)
    elif fmt == "json":
        reader = read_json(path)
    elif fmt == "jsonl":
        reader = read_jsonl(path)
    else:
        print(f"❌ Unknown format: {fmt}")
        return False

    for rec in reader:
        count += 1
        # Basic validation: all fields present and hex-formatted
        try:
            assert rec.r.startswith("0x"), f"r not hex: {rec.r}"
            assert rec.s.startswith("0x"), f"s not hex: {rec.s}"
            assert rec.h.startswith("0x"), f"h not hex: {rec.h}"
        except AssertionError as e:
            print(f"  ❌ Record {count}: {e}")
            errors += 1

    print(f"\n{'✓' if errors == 0 else '✗'} Validated {count} records ({errors} errors)")
    return errors == 0


def main():
    parser = argparse.ArgumentParser(
        description="Convert signature data between CSV/JSON/JSONL formats"
    )
    parser.add_argument("--in", dest="input", required=True, help="Input file path")
    parser.add_argument("--out", dest="output", help="Output file path")
    parser.add_argument(
        "--format",
        choices=["csv", "json", "jsonl"],
        help="Output format (auto-detected if not specified)",
    )
    parser.add_argument(
        "--validate", action="store_true", help="Validate file without converting"
    )

    args = parser.parse_args()

    input_path = Path(args.input)
    if not input_path.exists():
        print(f"Error: Input file not found: {input_path}", file=sys.stderr)
        sys.exit(1)

    if args.validate:
        success = validate(input_path)
        sys.exit(0 if success else 1)

    if not args.output:
        print("Error: --out required (or use --validate)", file=sys.stderr)
        sys.exit(1)

    output_path = Path(args.output)

    try:
        convert(input_path, output_path, args.format)
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
