#!/usr/bin/env bash
# No network, sudo, or interactive setup. Substitute a local release download.
set -euo pipefail
cd "$(dirname "$0")/../releases/1.0.0"
sha256sum -c SHA256SUMS
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
cat >"$work/curl" <<'MOCK'
#!/usr/bin/env bash
set -eu
[[ "$6" == https://github.com/Anubothu-Aravind/aravind-cloud/releases/download/v1.0.0/Aravind-Cloud-Installer-1.0.0.py ]]
[[ "$7" == -o ]]
cp Aravind-Cloud-Installer-1.0.0.py "$8"
if [[ -n "${CORRUPT:-}" ]]; then echo '#' >> "$8"; fi
MOCK
chmod +x "$work/curl"
export PATH="$work:$PATH"
bash install.sh --verify
if CORRUPT=1 bash install.sh --verify >"$work/log" 2>&1; then
  echo "Accepted a damaged download" >&2
  exit 1
fi
grep -q 'FAILED' "$work/log"
echo "Damaged download rejected."
