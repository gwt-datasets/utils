#!/usr/bin/env python3
"""
Rebase absolute snapshot paths in dataset files (.jsonl/.json).

Updates:
  - snapshot_path
  - step_definitions_files[].abs_path
  - snapshot_step_definition_file.abs_path
  - system_code_files[].abs_path
"""

import argparse
import json
import os
import tempfile
from pathlib import Path
from typing import Any


def extract_relative_from_marker(path_value: str, marker: str = "snapshots") -> str | None:
    token = f"/{marker}/"
    idx = path_value.find(token)
    if idx >= 0:
        return path_value[idx + len(token):].lstrip("/")

    alt = f"{marker}/"
    if path_value.startswith(alt):
        return path_value[len(alt):].lstrip("/")

    return None


def rebase_path(path_value: str, snapshots_base: str) -> tuple[str, bool]:
    rel = extract_relative_from_marker(path_value, marker="snapshots")
    if rel is None:
        return path_value, False
    return str(Path(snapshots_base) / rel), True


def update_entry(entry: dict[str, Any], snapshots_base: str, stats: dict[str, int]) -> None:
    snap = entry.get("snapshot_path")
    if isinstance(snap, str):
        new_snap, changed = rebase_path(snap, snapshots_base)
        if changed and new_snap != snap:
            entry["snapshot_path"] = new_snap
            stats["snapshot_path"] += 1

    snapshot_step_file = entry.get("snapshot_step_definition_file")
    if isinstance(snapshot_step_file, dict):
        abs_path = snapshot_step_file.get("abs_path")
        if isinstance(abs_path, str):
            new_abs, changed = rebase_path(abs_path, snapshots_base)
            if changed and new_abs != abs_path:
                snapshot_step_file["abs_path"] = new_abs
                stats["snapshot_step_definition_file.abs_path"] += 1

    for array_key in ("step_definitions_files", "system_code_files"):
        items = entry.get(array_key)
        if not isinstance(items, list):
            continue
        for item in items:
            if not isinstance(item, dict):
                continue
            abs_path = item.get("abs_path")
            if not isinstance(abs_path, str):
                continue
            new_abs, changed = rebase_path(abs_path, snapshots_base)
            if changed and new_abs != abs_path:
                item["abs_path"] = new_abs
                stats[f"{array_key}.abs_path"] += 1


def update_json_document(document: Any, snapshots_base: str, stats: dict[str, int]) -> Any:
    if isinstance(document, list):
        for entry in document:
            if isinstance(entry, dict):
                update_entry(entry, snapshots_base, stats)
        return document

    if isinstance(document, dict):
        update_entry(document, snapshots_base, stats)
        return document

    raise ValueError("JSON root must be an object or array.")


def process_jsonl(path: Path, snapshots_base: str) -> tuple[list[str], dict[str, int], int]:
    stats = {
        "snapshot_path": 0,
        "step_definitions_files.abs_path": 0,
        "snapshot_step_definition_file.abs_path": 0,
        "system_code_files.abs_path": 0,
    }
    output_lines: list[str] = []
    total_entries = 0

    with path.open("r", encoding="utf-8") as f:
        for raw in f:
            line = raw.strip()
            if not line:
                continue
            entry = json.loads(line)
            if not isinstance(entry, dict):
                raise ValueError("Each JSONL line must be a JSON object.")
            update_entry(entry, snapshots_base, stats)
            output_lines.append(json.dumps(entry, ensure_ascii=False))
            total_entries += 1

    return output_lines, stats, total_entries


def process_json(path: Path, snapshots_base: str) -> tuple[str, dict[str, int], int]:
    stats = {
        "snapshot_path": 0,
        "step_definitions_files.abs_path": 0,
        "snapshot_step_definition_file.abs_path": 0,
        "system_code_files.abs_path": 0,
    }
    data = json.loads(path.read_text(encoding="utf-8"))
    updated = update_json_document(data, snapshots_base, stats)
    total_entries = len(updated) if isinstance(updated, list) else 1
    return json.dumps(updated, ensure_ascii=False, indent=2), stats, total_entries


def write_atomic(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, delete=False) as tmp:
        tmp.write(content)
        tmp_name = tmp.name
    os.replace(tmp_name, path)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Rebase snapshot absolute paths inside dataset files (.jsonl/.json)."
    )
    parser.add_argument(
        "--input",
        required=True,
        help="Input dataset file (.jsonl or .json).",
    )
    parser.add_argument(
        "--snapshots-base",
        required=True,
        help="New absolute base path for snapshots (ending in /snapshots is recommended).",
    )
    parser.add_argument(
        "--output",
        help="Output path. If omitted, use --in-place.",
    )
    parser.add_argument(
        "--in-place",
        action="store_true",
        help="Overwrite the input file in-place.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Only print counts; do not write files.",
    )
    args = parser.parse_args()

    input_path = Path(args.input)
    if not input_path.exists():
        raise FileNotFoundError(f"Input file not found: {input_path}")

    snapshots_base = args.snapshots_base.rstrip("/")
    if not snapshots_base:
        raise ValueError("Invalid --snapshots-base.")

    if not args.dry_run and not args.in_place and not args.output:
        raise ValueError("Provide --output or use --in-place (or run with --dry-run).")

    suffix = input_path.suffix.lower()
    if suffix == ".jsonl":
        lines, stats, total_entries = process_jsonl(input_path, snapshots_base)
        rendered = "\n".join(lines) + ("\n" if lines else "")
    elif suffix == ".json":
        rendered, stats, total_entries = process_json(input_path, snapshots_base)
        rendered += "\n"
    else:
        raise ValueError("Unsupported input extension. Use .jsonl or .json")

    print(f"Entries processed: {total_entries}")
    print(f"Updated snapshot_path: {stats['snapshot_path']}")
    print(f"Updated step_definitions_files.abs_path: {stats['step_definitions_files.abs_path']}")
    print(
        "Updated snapshot_step_definition_file.abs_path: "
        f"{stats['snapshot_step_definition_file.abs_path']}"
    )
    print(f"Updated system_code_files.abs_path: {stats['system_code_files.abs_path']}")

    if args.dry_run:
        print("Dry-run mode: no file written.")
        return

    target = input_path if args.in_place else Path(args.output)
    write_atomic(target, rendered)
    print(f"Output written to: {target}")


if __name__ == "__main__":
    main()
