rag_dataset:
	python3 -B scripts/rag_dataset_generator.py --commands output/commands.json --data ./data/GivenWhenThen.json --output output/RAG-GWT.jsonl

rebase_snapshots:
	python3 -B scripts/rebase_snapshot_paths.py --input output/GivenWhenThenVerified.jsonl --snapshots-base /home/luciano_alcantara/luciano/snapshots --in-place