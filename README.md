# Aravind Cloud

Run a private file manager on a Linux server. Sign in from your phone or laptop over Tailscale, or send a file to SAM in Telegram and choose where it belongs. Your files live on your server.

**Installer 1.0.0** packages the Files app from Aravind Cloud 0.9.6.7. This is a separate, single-owner installation. Use a fresh server. If your existing planner occupies the ports, the installer stops.

**[Download installer · v1.0.0](https://github.com/Anubothu-Aravind/aravind-cloud/releases/download/v1.0.0/Aravind-Cloud-Installer-1.0.0.py)**  ·  [GitHub Release](https://github.com/Anubothu-Aravind/aravind-cloud/releases/tag/v1.0.0)  ·  [My Oracle server setup with screenshots](docs/server-setup.md)  ·  [Security](SECURITY.md)

## One-command install

Open an interactive SSH session on a **fresh Ubuntu 24.04 server** with curl, Python 3, systemd and sudo. Review the [launcher](releases/1.0.0/install.sh) first. It checks the installer against a pinned SHA-256 digest, verifies the bundle and opens the setup wizard. Keep the terminal open for sign-in and bot pairing.

```bash
curl -fsSL https://github.com/Anubothu-Aravind/aravind-cloud/releases/download/v1.0.0/install.sh | bash
```

[Follow the prompts](#follow-the-prompts) · [Install manually](#install-from-a-single-file) · [Requirements](#requirements) · [Backup and removal](docs/operations.md)

[![Laptop and phone access to the Ubuntu server over Tailscale, with outbound Telegram polling](docs/images/mesh.svg)](docs/server-setup.md#4-connect-the-tailscale-mesh)

## What you get

- A browser dashboard that opens in Files. Browse folders, upload in chunks, search, preview, star, move, rename, download, make ZIPs and restore from Trash.
- Photos, Videos, Audio, PDF, Code and Archives filters include subfolders. Select files from one folder at a time for batch actions.
- SAM pairs to one Telegram account. On upload, SAM saves the file, asks what it is for and offers filing or a reminder. Replies can refer to the original attachment.
- A private HTTPS address and a separate read-only viewer through Tailscale Serve. No public port forwarding, custom domain or Telegram webhook is required.
- A generated login password, automatic start at boot and a health check after each deployment. The system service runs without root privileges.
- Optional planner features. The default starts with an empty schedule, no coding feeds and no Groq key. Times use IST (Asia/Kolkata).

## Requirements

Use a single-purpose Linux machine with sudo, systemd 249 or newer, glibc with renameat2, Python 3.10+ at /usr/bin/python3, trusted CA certificates, timezone data and at least 6 GB free on the data volume. Ubuntu 22.04/24.04 and Debian 12/13 are the primary targets. The Python app uses the standard library. Linux hosts without systemd, bare containers, Windows and macOS are outside this installer’s scope.

Keep loopback ports 8765 and 8766 free. For remote access, use a Tailscale account and sign your phone or PC into the same tailnet. Use a dedicated new bot from [BotFather](https://t.me/BotFather) for each server. Telegram and Tailscale setup are independently optional.

## Install from the repository

On a fresh Ubuntu or Debian server, install the prerequisites and clone the repository. Skip the clone command if you already extracted the source archive.

```bash
sudo apt-get update
sudo apt-get install -y python3 ca-certificates tzdata git curl
git clone https://github.com/Anubothu-Aravind/aravind-cloud.git
cd aravind-cloud
python3 install.py --verify
sudo python3 -I install.py
```

## Install from a single file

Download [Aravind-Cloud-Installer-1.0.0.py](https://github.com/Anubothu-Aravind/aravind-cloud/releases/download/v1.0.0/Aravind-Cloud-Installer-1.0.0.py) and [SHA256SUMS](https://github.com/Anubothu-Aravind/aravind-cloud/releases/download/v1.0.0/SHA256SUMS) to an empty directory on your PC. Replace `user@new-server` with your SSH destination. The final command opens a terminal so you can enter the token privately.

```bash
sha256sum -c --ignore-missing SHA256SUMS
scp Aravind-Cloud-Installer-1.0.0.py user@new-server:~/
ssh -t user@new-server 'sudo python3 -I ~/Aravind-Cloud-Installer-1.0.0.py'
```

All methods use the same wizard. Review software before running it with sudo. If you built the installer yourself, check its digest in the build directory with `sha256sum -c SHA256SUMS`.

### Follow the prompts

1. **Tailscale**. Select yes for private HTTPS. If the client is missing, the installer asks before running the [official Linux installer](https://tailscale.com/download/linux). Open the sign-in URL if shown. Approve HTTPS for your tailnet if requested. The installer checks for conflicting Serve routes and existing Funnel settings.
2. **Telegram**. In BotFather, send `/newbot`, choose a name and a unique username ending in `bot`. Paste its token only into the hidden server prompt. Open the one-time link from the terminal in your own Telegram account, tap Start and confirm the numeric user ID in the terminal. The pairing window lasts three minutes.
3. **Dashboard**. Store the printed password in a password manager. Open the printed Files address from a connected device, use username `cloud` and the generated password. Wait for the certificate if this is the first visit.
4. **Check the connection**. In your private bot chat, send `/start` and `/files`. Upload a small JPEG, follow the questions and keep it in SAM/Photos. Refresh **My files → Photos**. Check the location and download it again.

If HTTPS setup fails after the dashboard starts, keep the password. Resolve the error and rerun with `--tailscale`. Existing credentials are retained. Read [operations and recovery](docs/operations.md) for troubleshooting, backups and removal.

### Try it over SSH first

```bash
sudo python3 -I install.py --local --no-telegram
```

On your PC, leave this command running while you use [the local dashboard](http://127.0.0.1:8765/).

```bash
ssh -N -L 8765:127.0.0.1:8765 user@new-server
```

Keep both backend ports private. Share links require the viewer route and a reachable Tailscale hostname. The SSH-only setup is for the owner's dashboard.

## SAM in Telegram

| Send | Result |
| --- | --- |
| A photo or document without a caption | SAM asks what it is for and what to do with it |
| `/files` or `/files Kubernetes` | List recent files or search filenames and saved descriptions |
| `/photos` | Find photos |
| `/server` | Read current server usage |
| `/debug` | Inspect the most recent request route |
| `/groq` | Check optional AI status and usage |

Telegram transfers in this app are limited to 20 MB per file. The browser supports larger uploads up to 32 GiB per file (34.36 GB). Total logical capacity is 150 GB, subject to real free space and a 5 GiB disk reserve. Trash retains items for up to 30 days. Uploading in Telegram also sends your file through Telegram.

### Optional settings

Run from the repository on the server. For a standalone setup, replace `install.py` with the downloaded name. A setup run restarts the service, so finish transfers first.

| Command | When to use it |
| --- | --- |
| `sudo python3 -I install.py --check` | Check dashboard authentication and both local services |
| `sudo python3 -I install.py --tailscale` | Add or repair private Serve routes |
| `sudo python3 -I install.py --telegram` | Add a new dedicated bot, keeping the same owner on replacement |
| `sudo python3 -I install.py --reset-password` | Generate a new dashboard password |
| `sudo python3 -I install.py --planner` | On first install, add practice examples and coding feeds |
| `sudo python3 -I install.py --groq` | Store or remove an optional Groq key at a hidden prompt |

Groq is optional. Use only an organization with billing disabled if you want free-only use. The installer cannot enforce a provider's billing settings. Enable AI separately under Assistant and review the data-sharing prompt. Local commands and the upload buttons work without an AI account.

## Build and test

```bash
python3 tools/build.py
python3 dist/Aravind-Cloud-Installer-1.0.0.py --verify
bash tools/check.sh
```

Tests require Python, Node.js, systemd-analyze, two free loopback ports and sufficient scratch space. They use temporary storage, a real local HTTP server and simulated Telegram, systemd deployment and Tailscale responses. CI runs the checks and packages the installer and checksum. Local verification cannot sign in to your accounts.

| Directory | Contents |
| --- | --- |
| app | Python backend, web pages, manifest, service worker, icons, font notice and application tests |
| deploy | systemd unit |
| tests | Installer, authentication, pairing, routing and file persistence tests |
| tools | Reproducible builder, check script and private GitHub publishing helper |
| docs | Illustrated setup, Tailscale mesh, release notes and operations |

See [security and data handling](SECURITY.md). The bundled JetBrains Mono font carries its [own license](app/JetBrains-Mono-OFL.txt).
