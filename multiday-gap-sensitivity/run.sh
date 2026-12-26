#!/bin/sh
set -eu
cd "$(dirname "$0")"
source_zip="${1:-data/source.zip}"
python study.py "$source_zip" metrics.replay.json
python audit.py "$source_zip" metrics.replay.json
cmp metrics.json metrics.replay.json
python -c 'import hashlib,pathlib; want,name=pathlib.Path("REPLAY_HASHES.txt").read_text().split(); assert hashlib.sha256(pathlib.Path(name).read_bytes()).hexdigest()==want; print(f"{name}: OK")'
