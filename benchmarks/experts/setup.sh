#!/usr/bin/env bash
# Prepare a fresh fixture in WSL. Install clients in the parent directory.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
dest=${1:?Provide a new absolute path to a WSL directory}
[[ "$dest" = /* && ! -e "$dest" ]]
mkdir -p "$dest/pi-agent"
cp ../pi-coding/{bridge.py,run.py,setup.sh,check-invariant.py} oc.py prompt.txt "$dest/"
python3 - ../pi-coding/pi-agent/models.json "$dest/pi-agent/models.json" <<'PY'
import json
import sys
from pathlib import Path
src, dst = map(Path, sys.argv[1:])
cfg = json.loads(src.read_text())
model = cfg['providers']['qwen4-windows']['models'][0]
model.update(contextWindow=278528, name='Qwen 4 35B A3B (Windows DFlash2 272K)')
dst.write_text(json.dumps(cfg, indent=2)+'\n')
PY
bash "$dest/setup.sh" "${2:-https://github.com/ebelo/local-agent-bench.git}"
