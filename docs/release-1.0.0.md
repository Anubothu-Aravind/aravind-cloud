A private Files dashboard on your own Linux server, with optional Tailscale HTTPS and a Telegram bot paired to one owner.

**[Download the standalone Python installer](https://github.com/Anubothu-Aravind/aravind-cloud/releases/download/v1.0.0/Aravind-Cloud-Installer-1.0.0.py)** · [Illustrated Oracle Cloud setup](https://github.com/Anubothu-Aravind/aravind-cloud/blob/v1.0.0/docs/server-setup.md)

### Start the wizard

On a **fresh** Ubuntu 24.04 server with systemd, Python 3.10+, curl and sudo, review the [launcher](https://github.com/Anubothu-Aravind/aravind-cloud/blob/v1.0.0/releases/1.0.0/install.sh) and run this in an interactive SSH terminal.

```bash
curl -fsSL https://github.com/Anubothu-Aravind/aravind-cloud/releases/download/v1.0.0/install.sh | bash
```

The launcher verifies the Python file against a pinned SHA-256 digest. You approve Tailscale sign-in and pair your own bot. No Groq key is required.

### Manual install

Download the Python installer and SHA256SUMS into an empty directory on the server. The two files are enough for the manual method.

```bash
sha256sum -c --ignore-missing SHA256SUMS
python3 -I Aravind-Cloud-Installer-1.0.0.py --verify
sudo python3 -I Aravind-Cloud-Installer-1.0.0.py
```

Use the named installer asset for a single file. GitHub's source archives contain the full project. This release packages Files 0.9.6.7 for a separate server. It does not migrate an existing Planner deployment or provision cloud infrastructure.

[Requirements and commands](https://github.com/Anubothu-Aravind/aravind-cloud/tree/v1.0.0#requirements) · [Backup and removal](https://github.com/Anubothu-Aravind/aravind-cloud/blob/v1.0.0/docs/operations.md)
