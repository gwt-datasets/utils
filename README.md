# GWT Dataset Utilities

Tools for generating a RAG corpus from GivenWhenThen (GWT) data and updating snapshot paths when relocating a dataset.

## Setup

Requires **Python 3.10+**, with no external Python dependencies. Make is optional.

```bash
git clone https://github.com/gwt-datasets/utils.git
cd utils
mkdir -p data output
```

Run commands from the repository root. Input datasets and snapshot files are not included; supply the artifacts used in your experiment. For replication, use the same inputs, repository revision, and command arguments.

## 1. Generate the RAG dataset

The generator **excludes repositories marked `valid: true`** in the command manifest. Entries from other repositories are retained. Repository identifiers must match exactly between the two inputs.

### Inputs

| File | Contents |
| --- | --- |
| `data/GivenWhenThen.json` | Original GWT records with a `repository` field. |
| `output/commands.json` | Repository records with `repository` and boolean `valid` fields. |

Both files accept a JSON array of objects or a single object. Additional fields are preserved in retained GWT records. The command manifest can be reused from the [GWT-Verified pipeline](https://github.com/gwt-datasets/gwt-verified).

### Run

```bash
python3 -B scripts/rag_dataset_generator.py \
  --commands output/commands.json \
  --data data/GivenWhenThen.json \
  --output output/RAG-GWT.jsonl
```

Or use `make rag_dataset` with the same paths.

### Output

`output/RAG-GWT.jsonl` contains one retained record per line, preserving the original fields and order. The console reports input, written, and skipped counts. Existing output files are overwritten.

For example, if `owner/project-a` is marked valid and `owner/project-b` is not, only records from `owner/project-b` are retained from those two repositories.

## 2. Update snapshot paths

The rebasing utility updates stored paths after snapshot directories are moved to another location or machine.

**Input:** a `.json` dataset (object or array) or `.jsonl` dataset (one object per line), plus the new snapshot base directory.

It updates these fields when their paths contain `/snapshots/` or start with `snapshots/`:

- `snapshot_path`
- `step_definitions_files[].abs_path`
- `snapshot_step_definition_file.abs_path`
- `system_code_files[].abs_path`

### Run

```bash
python3 -B scripts/rebase_snapshot_paths.py \
  --input output/GivenWhenThenVerified.jsonl \
  --snapshots-base /new/location/snapshots \
  --output output/GivenWhenThenVerified.rebased.jsonl
```

Replace the example paths with your own. To preview changes, replace `--output output/GivenWhenThenVerified.rebased.jsonl` with `--dry-run`. To overwrite the input instead, replace it with `--in-place`.

### Output

The output keeps the input format and records, with matching paths updated. For example:

```text
/old/location/snapshots/project/scenario_001
→ /new/location/snapshots/project/scenario_001
```

The console reports processed entries and updated paths. Existing output files are overwritten.

Move the actual snapshot files separately, preserving the directory layout below `snapshots/`. The script only updates dataset metadata; it does not check file existence or update other fields such as `repo_path` and commands.

## License

[MIT](LICENSE). Dataset contents and source-project files retain their respective licenses.
