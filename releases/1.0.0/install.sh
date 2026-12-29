#!/usr/bin/env bash
# Download the exact v1.0.0 installer. The Python wizard handles privileged work.
set -euo pipefail

main() {
  local base file
  base=https://github.com/Anubothu-Aravind/aravind-cloud/releases/download/v1.0.0
  file=Aravind-Cloud-Installer-1.0.0.py
  umask 077
  work=$(mktemp -d)
  trap 'rm -rf -- "$work"' EXIT
  curl --proto '=https' --proto-redir '=https' -fsSL "$base/$file" -o "$work/$file"
  (cd "$work" && printf '%s  %s\n' '2c69d28bc9feb2bd84c86abd38a0e2faba6c99816db4b6a041d664d19d9e914c' "$file" | sha256sum -c -)
  /usr/bin/python3 -I "$work/$file" --verify
  if [[ $# == 1 && $1 == --verify ]]; then return 0; fi
  if [[ $# != 0 ]]; then echo "Usage: install.sh [--verify]" >&2; return 2; fi
  if ! (: </dev/tty) 2>/dev/null; then
    echo "Interactive terminal required. Connect with ssh -t and try again." >&2
    return 1
  fi
  if (( EUID == 0 )); then
    /usr/bin/python3 -I "$work/$file" </dev/tty
  else
    sudo /usr/bin/python3 -I "$work/$file" </dev/tty
  fi
}

main "$@"
