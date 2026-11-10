# GWT Dataset Utilities

Utilities for preparing and relocating artifacts used in GivenWhenThen (GWT) dataset experiments. This repository supports two operations:

| Utility | Purpose | Inputs | Output |
| --- | --- | --- | --- |
| `rag_dataset_generator.py` | Build a corpus for retrieval-augmented generation (RAG) by excluding repositories marked valid in a command manifest. | Original GWT entries and a repository command manifest, both in JSON format. | Retained GWT entries in JSONL format. |
| `rebase_snapshot_paths.py` | Update stored snapshot paths after relocating snapshot directories. | A JSON or JSONL dataset and a new snapshot base directory. | A dataset with updated paths, or a dry-run summary. |

The tools perform local data transformations. They do not download datasets, create or execute snapshots, verify test results, generate embeddings, or build a retrieval index. The command manifest is read as metadata; its commands are never executed.

## Requirements and setup

- **Python 3.10 or later** to run both scripts.
- **Git** to clone the repository.
- **Make**, optionally, to use the provided shortcuts.

Both scripts use only the Python standard library. No package installation, API key, Docker daemon, or network access is required to run them once the input files are available.

```bash
git clone https://github.com/gwt-datasets/utils.git
cd utils
mkdir -p data output
python3 --version
```

Run the commands below from the repository root. Relative paths are resolved from the current working directory. The `-B` flag prevents Python from writing bytecode cache files.

## Input artifacts for replication

The source datasets, command manifests, snapshot directories, and generated outputs are **not included in this repository**. Supply them before running the relevant utility.

| Artifact | Suggested local path | Required for | Contents |
| --- | --- | --- | --- |
| Original GWT corpus | `data/GivenWhenThen.json` | RAG generation | A JSON array of GWT records, each identified by `repository`. |
| Curated command manifest | `output/commands.json` | RAG generation | A JSON array of repository records with `repository` and `valid` fields. Other fields may be present. |
| Snapshot dataset | `output/GivenWhenThenVerified.jsonl` | Path rebasing | Records containing snapshot paths and, optionally, linked step-definition and system-code paths. |
| Relocated snapshot directories | `/absolute/path/to/snapshots` | Using snapshots after rebasing | The actual snapshot files, preserving the directory structure below the original `snapshots/` directory. The rebasing utility itself does not read these files. |

When using artifacts from the [GWT-Verified pipeline](https://github.com/gwt-datasets/gwt-verified), reuse its original GWT corpus and curated `commands.json` for RAG generation. Supply its snapshot dataset separately for path rebasing. `GivenWhenThenVerified.jsonl` is the filename used by this repository's Makefile; a final `GWT-Verified.jsonl` or another compatible dataset can also be passed explicitly.

The two utilities are independent. Generating a RAG corpus does not require a snapshot dataset, and rebasing paths does not require a command manifest.

## 1. Generate the RAG dataset

### What the generator does

The generator loads the command manifest and GWT corpus, builds a set of repository identifiers marked valid, and writes only GWT entries whose repository is **absent from that set**:

```text
excluded_repositories = repositories with a truthy valid value in commands.json
RAG-GWT = GWT entries whose repository is not in excluded_repositories
```

For example, if `owner/project-a` is marked `valid: true`, every GWT entry with that exact repository identifier is excluded. Entries from repositories marked `false`, or absent from the manifest, are retained.

**Implementation note:** the script's current module docstring and `--help` description say it keeps valid repositories. The filtering condition does the opposite. This README describes the implemented behavior: **valid repositories are excluded**.

### Input format

Both inputs must contain a complete UTF-8 JSON document: an array of objects or a single object. JSONL input is not supported by this generator.

Example `output/commands.json`:

```json
[
  {"repository": "owner/project-a", "valid": true},
  {"repository": "owner/project-b", "valid": false}
]
```

Example `data/GivenWhenThen.json`:

```json
[
  {"repository": "owner/project-a", "feature_file": "features/login.feature"},
  {"repository": "owner/project-b", "feature_file": "features/search.feature"},
  {"repository": "owner/project-c", "feature_file": "features/cart.feature"}
]
```

The feature paths above are illustrative. The generator only reads `repository` from each GWT entry; every other field is carried into the output without interpretation.

Matching rules:

- Repository identifiers must match exactly, including case and any owner prefix. The script does not normalize URLs, names, or paths.
- Use JSON booleans for `valid`. The implementation uses Python truth-value testing, so a nonempty string such as `"false"` also causes exclusion.
- A manifest entry without `valid` is treated as false; an entry without `repository` does not contribute to the exclusion set.
- If multiple manifest entries name the same repository, any truthy `valid` value puts that repository in the exclusion set.
- A GWT entry without `repository` is normally retained because its lookup value is `None`. Supply string identifiers in both files for meaningful repository filtering.

### Run

```bash
python3 -B scripts/rag_dataset_generator.py \
  --commands output/commands.json \
  --data data/GivenWhenThen.json \
  --output output/RAG-GWT.jsonl
```

The equivalent Makefile shortcut is:

```bash
make rag_dataset
```

### Output

For the example inputs above, `output/RAG-GWT.jsonl` contains exactly two records:

```jsonl
{"repository": "owner/project-b", "feature_file": "features/search.feature"}
{"repository": "owner/project-c", "feature_file": "features/cart.feature"}
```

The output is UTF-8 JSONL: one JSON object per line, with a trailing newline for each record. Retained records preserve their original order and field values, including non-ASCII text. Records are not deduplicated, and JSON whitespace may change. An empty selection produces an empty file.

The console summary reports the number of unique valid repositories, input entries, written entries, and skipped entries. In this example, those counts are **1, 3, 2, and 1**, respectively. The existing label `Written (excluded)` refers to records written outside the valid-repository set; `Skipped (in valid)` counts records omitted from the output.

The output file is overwritten if it already exists. Its parent directory must exist. Use an output path distinct from both input paths to preserve the replication inputs. No separate summary file is generated.

### Command-line options

| Option | Required | Description |
| --- | --- | --- |
| `--commands PATH` | Yes | Repository command manifest in JSON format. |
| `--data PATH` | Yes | Original GWT corpus in JSON format. |
| `--output PATH` | No | Output JSONL file; defaults to `RAG-GWT.jsonl` in the current working directory. The Makefile uses `output/RAG-GWT.jsonl`. |
| `-h`, `--help` | No | Show usage information. See the filtering clarification above. |

## 2. Rebase snapshot paths

### What the rebasing utility does

Use this utility when snapshot directories have moved to a different location or machine. It replaces the old prefix through `snapshots/` with the supplied base directory, preserving the remaining relative path.

For example, with `--snapshots-base /new/location/snapshots`:

```text
/old/location/snapshots/owner_project/scenario_001/features/login.feature
                              ↓
/new/location/snapshots/owner_project/scenario_001/features/login.feature
```

Only these fields are inspected:

| Field | Expected value | Update |
| --- | --- | --- |
| `snapshot_path` | String | Rebase the snapshot directory path. |
| `step_definitions_files[].abs_path` | String in each object in the array | Rebase matching step-definition paths. |
| `snapshot_step_definition_file.abs_path` | String in an object | Rebase the prepared snapshot step-definition path. |
| `system_code_files[].abs_path` | String in each object in the array | Rebase matching system-code paths. |

Paths must contain the exact marker `/snapshots/` or start with `snapshots/`. Matching uses the first `/snapshots/` occurrence and is case-sensitive. Paths without the marker remain unchanged. The matcher expects forward slashes; Windows paths using backslashes do not match.

Missing fields, non-string path values, and unsupported nested value types are left unchanged. The script does not recursively rewrite arbitrary paths. In particular, `repo_path`, `normalized_repo_path`, relative file paths, commands, embedded file contents, and container configuration files are not updated. An `abs_path` pointing into an `original/` cache rather than `snapshots/` also remains unchanged.

### Input format

- **`.jsonl`:** one JSON object per nonblank line. Blank lines are ignored.
- **`.json`:** a single object or an array. Object entries are processed; non-object array elements remain unchanged.

The input filename extension selects the parser. Output content uses the same format as the input, regardless of the output filename, so keep the output extension consistent.

Example input record:

```json
{
  "repository": "owner_project",
  "snapshot_path": "/old/location/snapshots/owner_project/scenario_001",
  "snapshot_step_definition_file": {
    "abs_path": "/old/location/snapshots/owner_project/scenario_001/features/step_definitions/login_steps.rb"
  }
}
```

After rebasing to `/new/location/snapshots`:

```json
{
  "repository": "owner_project",
  "snapshot_path": "/new/location/snapshots/owner_project/scenario_001",
  "snapshot_step_definition_file": {
    "abs_path": "/new/location/snapshots/owner_project/scenario_001/features/step_definitions/login_steps.rb"
  }
}
```

### Run

First, copy or move the actual snapshot directories to their intended location, preserving the layout below `snapshots/`. Then preview the dataset changes:

```bash
python3 -B scripts/rebase_snapshot_paths.py \
  --input output/GivenWhenThenVerified.jsonl \
  --snapshots-base /new/location/snapshots \
  --dry-run
```

Write a separate dataset file:

```bash
python3 -B scripts/rebase_snapshot_paths.py \
  --input output/GivenWhenThenVerified.jsonl \
  --snapshots-base /new/location/snapshots \
  --output output/GivenWhenThenVerified.rebased.jsonl
```

Or overwrite the input file explicitly:

```bash
python3 -B scripts/rebase_snapshot_paths.py \
  --input output/GivenWhenThenVerified.jsonl \
  --snapshots-base /new/location/snapshots \
  --in-place
```

Replace the example base directory with the absolute path on your machine. The script does not enforce an absolute path or check that the destination exists. A base ending in `/snapshots` is recommended so the resulting paths retain the marker for future relocations.

### Output and counters

The utility prints the number of processed entries and a separate update count for each supported field. Counts represent individual path values whose strings changed, so one record can contribute multiple updates. A dry run prints these counts without writing a file or checking whether the referenced files exist.

When writing, the utility creates missing output parent directories and replaces the destination atomically using a temporary file in the same directory. Existing destinations are overwritten; no backup is created. JSON output is indented with two spaces, while JSONL output contains one object per line and omits blank input lines. Other field values and record order are preserved.

The utility changes dataset metadata only. It does not copy files, move directories, validate file existence, rewrite commands, or execute snapshots. Check any remaining environment-specific paths before using the relocated dataset.

### Command-line options

| Option | Required | Description |
| --- | --- | --- |
| `--input PATH` | Yes | Input dataset with a `.json` or `.jsonl` extension. |
| `--snapshots-base PATH` | Yes | New snapshot base directory. Trailing `/` characters are stripped; an empty result is rejected. |
| `--output PATH` | For a separate output file | Destination dataset path. |
| `--in-place` | For overwriting the input | Replace the input dataset. Takes precedence if `--output` is also supplied. |
| `--dry-run` | No | Print counts without writing. Takes precedence over both output options. |
| `-h`, `--help` | No | Show usage information. |

Unless using `--dry-run`, provide `--output` or `--in-place`.

The Makefile also provides `make rebase_snapshots`, but its recipe currently hard-codes a machine-specific snapshot base and uses `--in-place`. Update the recipe before using that target, or use the explicit commands above. The Makefile does not expose a variable for overriding the snapshot base.

## Reproducibility and validation

To replicate a transformation, keep the input artifacts, repository revision, Python version, exact command, and console summary with the resulting dataset. Results depend on the supplied artifacts; this repository does not bundle a reference dataset or define expected production record counts.

Both transformations are deterministic for the same input content, input order, and arguments. The RAG generator preserves the order of retained entries. Rebasing preserves the number and order of entries; only the supported matching path values change. Both utilities load their datasets into memory, so available memory limits the input size.

Check a generated RAG corpus against the exact filtering rule:

```bash
python3 -B - <<'PY'
import json
from pathlib import Path

def load_records(path):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return data if isinstance(data, list) else [data]

commands = load_records("output/commands.json")
source = load_records("data/GivenWhenThen.json")
excluded = {
    item["repository"]
    for item in commands
    if item.get("valid", False) and "repository" in item
}
expected = [item for item in source if item.get("repository") not in excluded]
with Path("output/RAG-GWT.jsonl").open(encoding="utf-8") as stream:
    actual = [json.loads(line) for line in stream if line.strip()]

assert actual == expected, "Output differs from the expected ordered records"
print(f"Validated {len(actual)} retained entries out of {len(source)} input entries.")
PY
```

For rebasing, review the dry-run counts, inspect the resulting paths, and check the referenced files on the destination machine. Rerunning with the same base should report zero changed paths. These checks confirm the metadata transformation; executing snapshots and reproducing their test results belongs to the upstream dataset workflow.

## Troubleshooting

| Symptom | Explanation or action |
| --- | --- |
| Missing input file | Supply the required artifact and check the path relative to the repository root. |
| `JSONDecodeError` or `Extra data` | Check JSON syntax. The RAG generator requires complete JSON documents, not JSONL. For rebasing, make the input extension match the content. |
| RAG output is empty | Every input repository may be marked valid. Check the manifest and remember that valid repositories are excluded. |
| RAG output contains unexpected repositories | Compare identifiers exactly and use boolean `valid` values. Repositories missing from the exclusion set are retained. |
| RAG output cannot be opened | Create the destination parent directory and check write permissions. |
| Rebasing reports zero updates | The paths may already use the requested base, lack the exact `snapshots/` marker, or occur outside the supported fields. |
| `Provide --output or use --in-place` | Choose an output mode, or use `--dry-run` to inspect changes without writing. |
| `Unsupported input extension` | Use `.json` or `.jsonl` for the rebasing input. |
| Rebasing succeeds but snapshots do not run | Check that files were relocated, unsupported absolute paths were updated separately, and the project execution environment is available. |
| `make rebase_snapshots` uses another machine's path | Adjust its hard-coded recipe or use the Python CLI with your own `--snapshots-base`. |

## Repository structure

```text
utils/
├── scripts/
│   ├── rag_dataset_generator.py     # Exclude valid repositories; write JSONL
│   └── rebase_snapshot_paths.py     # Rewrite supported snapshot paths
├── data/                            # Create locally; supply the original corpus
├── output/                          # Create locally; manifests and generated files
├── Makefile                         # Convenience commands with fixed paths
├── LICENSE
└── README.md
```

The `data/` and `output/` directories shown above are working directories, not bundled artifacts. Neither directory is tracked in the current repository contents, and this repository does not provide a `.gitignore` for local datasets.

## License

The utility code is distributed under the [MIT License](LICENSE). Dataset contents and source-project files remain subject to their respective licenses.
