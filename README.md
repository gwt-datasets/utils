# utils

## Rebase de paths de snapshots

Quando o diretório base dos snapshots mudar, ajuste os caminhos absolutos do dataset com:

```bash
python3 -B scripts/rebase_snapshot_paths.py \
  --input output/GivenWhenThenVerified.jsonl \
  --snapshots-base /novo/caminho/para/snapshots \
  --in-place
```

Também existe um `dry-run` para validar antes de gravar:

```bash
python3 -B scripts/rebase_snapshot_paths.py \
  --input output/GivenWhenThenVerified.jsonl \
  --snapshots-base /novo/caminho/para/snapshots \
  --dry-run
```
