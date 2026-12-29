#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export TMPDIR="$PWD"
python3 tests/test_setup.py -v
(cd app && python3 test.py)
systemd-analyze verify deploy/aravind-cloud.service
python3 - <<'PY'
from pathlib import Path
import subprocess, re
for p in Path("app").glob("*.html"):
    for s in re.findall(r"<script[^>]*>(.*?)</script>", p.read_text(), re.S):
        if s.strip():
            subprocess.run(["node", "--check"], input=s.replace("/*DATA*/","{}"), text=True, check=True)
PY
node --check app/sw.js
python3 tools/build.py
(cd dist && sha256sum -c SHA256SUMS)
python3 -I dist/Aravind-Cloud-Installer-1.0.0.py --verify
bash tests/launcher.sh
