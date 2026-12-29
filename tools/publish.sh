#!/usr/bin/env bash
# Run by the project owner on a development PC. Never publish server runtime state.
set -euo pipefail
cd "$(dirname "$0")/.."
command -v gh >/dev/null || { echo "Install GitHub CLI (gh) first."; exit 1; }
gh auth status --hostname github.com >/dev/null 2>&1 || gh auth login --hostname github.com --git-protocol https --web
owner=$(gh api user --jq .login)
repo="$owner/aravind-cloud"
if [[ ! -d .git ]]; then
  git init -b main
  git add README.md SECURITY.md .gitignore .github/workflows/check.yml deploy/aravind-cloud.service docs/{operations,server-setup,release-1.0.0}.md docs/images/{compute,files,keys,retention,volume}.webp docs/images/mesh.svg releases/1.0.0/{Aravind-Cloud-Installer-1.0.0.py,SHA256SUMS,install.sh} tests/launcher.sh install.py tools/{check.sh,publish.sh,build.py} tests/test_setup.py app/{app.py,test.py,app.webmanifest,desk.html,index.html,viewer.html,sw.js,192.png,512.png,JetBrains-Mono-OFL.txt}
  git -c user.name="$owner" -c user.email="$owner@users.noreply.github.com" commit -m "Package Aravind Cloud installer and files dashboard"
fi
git diff --quiet && git diff --cached --quiet || { echo "Review local changes before publishing."; exit 1; }
if git remote get-url origin >/dev/null 2>&1; then
  echo "An origin already exists. Inspect git remote -v before pushing."
  exit 1
fi
git ls-tree -r --name-only HEAD
read -rp "Create private GitHub repository $repo and push the listed project? [y/N] " answer
[[ "$answer" =~ ^[Yy]([Ee][Ss])?$ ]] || exit 1
gh repo create "$repo" --private --source=. --remote=origin --push --description "Self-hosted personal files with SAM on Telegram and private Tailscale HTTPS"
