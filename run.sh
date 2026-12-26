#!/bin/sh
set -eu
cd "$(dirname "$0")"
python3 study.py data/source.zip results
python3 audit.py data/source.zip results
python3 study.py data/source.zip replay
for f in results/*; do cmp "$f" "replay/$(basename "$f")"; done
sha256sum -c REPLAY_HASHES.txt
