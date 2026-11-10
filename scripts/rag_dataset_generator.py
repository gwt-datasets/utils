#!/usr/bin/env python3
"""
RAG Dataset Generator

Filters a GivenWhenThen dataset keeping only entries whose repository
is marked as valid=true in the commands dataset.

Usage:
    python3 -B scripts/rag_dataset_generator.py \
        --commands output/commands.json \
        --data ./data/GivenWhenThen.json \
        --output output/RAG-GWT.jsonl
"""

import argparse
import json
import sys
from pathlib import Path


def load_json(path: str) -> list[dict]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return data if isinstance(data, list) else [data]


def build_valid_repos(commands: list[dict]) -> set[str]:
    """Return the set of repository names marked valid=true."""
    return {
        entry["repository"]
        for entry in commands
        if entry.get("valid", False) and "repository" in entry
    }


def generate_rag_dataset(
    commands_path: str,
    data_path: str,
    output_path: str,
) -> None:
    commands = load_json(commands_path)
    gwt_data = load_json(data_path)

    valid_repos = build_valid_repos(commands)
    print(f"Valid repositories  : {len(valid_repos)}")
    print(f"Total GWT entries   : {len(gwt_data)}")

    written = 0
    skipped = 0

    with open(output_path, "w", encoding="utf-8") as out:
        for entry in gwt_data:
            repo = entry.get("repository")
            if repo not in valid_repos:
                out.write(json.dumps(entry, ensure_ascii=False) + "\n")
                written += 1
            else:
                skipped += 1

    # ── Summary ──────────────────────────────────────────────────────────────
    sep = "─" * 48
    print(f"\n{'═' * 48}")
    print(f"  RAG DATASET SUMMARY")
    print(f"{'═' * 48}")
    print(f"  Output             : {output_path}")
    print(f"  Valid repos (excl) : {len(valid_repos)}")
    print(f"  Total GWT entries  : {len(gwt_data)}")
    print(f"  Written (excluded) : {written}")
    print(f"  Skipped (in valid) : {skipped}")
    print(f"{'═' * 48}\n")


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Filter a GivenWhenThen dataset to only valid repositories.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
            Example:
            python3 -B scripts/rag_dataset_generator.py \\
                --commands output/commands.json \\
                --data ./data/GivenWhenThen.json \\
                --output output/RAG-GWT.jsonl
                    """,
    )
    parser.add_argument(
        "--commands", required=True,
        help="JSON file with list of {repository, valid, ...}",
    )
    parser.add_argument(
        "--data", required=True,
        help="JSON file with GivenWhenThen entries {repository, ...}",
    )
    parser.add_argument(
        "--output", default="RAG-GWT.jsonl",
        help="Output JSONL file path (default: RAG-GWT.jsonl)",
    )
    args = parser.parse_args()

    for path in (args.commands, args.data):
        if not Path(path).exists():
            print(f"Error: file not found: {path}", file=sys.stderr)
            sys.exit(1)

    generate_rag_dataset(
        commands_path=args.commands,
        data_path=args.data,
        output_path=args.output,
    )