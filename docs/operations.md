# Operations and recovery

## Inspect the installation

```bash
sudo systemctl status aravind-cloud --no-pager
sudo journalctl -u aravind-cloud -n 50 --no-pager
sudo tailscale status
sudo tailscale serve status
sudo python3 -I install.py --check
```

The dashboard listens on 127.0.0.1 port 8765. The viewer listens on 127.0.0.1 port 8766. Private Serve routes map ports 443 and 8443 respectively. Never open the two backend ports to the internet. Check DNS, HTTPS approval, tailnet access rules and whether the device is connected. Correct a conflict manually or use a fresh node. The installer leaves unrelated routes alone. If the first Serve command succeeds and the second fails, retry with `--tailscale` after correcting the problem.

If the bot is silent, send /start again, check the journal, confirm there is only one process polling that token and verify outbound HTTPS. Use a new bot for another server. Setup never deletes a webhook. If the password was lost, run the installer with `--reset-password`. Skip flags preserve existing routes and pairing.

## State and updates

| Path | Purpose |
| --- | --- |
| /opt/aravind-cloud/current | Symlink to root-owned application files |
| /var/lib/aravind-cloud/files | Uploads, including SAM/Photos and SAM/Documents |
| /var/lib/aravind-cloud/planner.json | Tasks, message state and assistant preferences |
| /etc/aravind-cloud/cloud.json | Private dashboard password, optional Telegram pairing and Groq key |
| /etc/systemd/system/aravind-cloud.service | Service configuration |

The data directory may be a systemd-managed symlink under /var/lib/private. Follow the root directory when making a backup. Do not put secrets or backups in Files. For an offline backup, stop transfers first and run the following on the server. Ensure the backup volume has space.

```bash
sudo bash -eu <<'BACKUP'
umask 077
dest="/root/aravind-cloud-$(date +%Y%m%d-%H%M%S).tar.gz"
systemctl stop aravind-cloud
trap 'systemctl start aravind-cloud' EXIT
tar -czf "$dest" -C /etc/aravind-cloud cloud.json -C /var/lib/aravind-cloud ./planner.json ./files
tar -tzf "$dest" >/dev/null
echo "$dest"
BACKUP
```

Copy the archive to protected, encrypted storage. It includes the bot token and password. For a restoration, stop the old instance first. Install the same release locally on an empty target with `--local --no-telegram`. Stop the new service. Inspect and unpack your trusted backup to a private staging directory. Restore cloud.json as root with mode 0600. Copy files and planner.json into the existing state directory, preserving the target state directory's dynamic ownership and private modes. Start the service and verify the dashboard, a sample download and SAM before removing your old backup. Re-enable Serve on the new machine separately.

Update by running the new installer with sudo. It keeps credentials and data, enables the unit and restarts it. A failed application health check attempts to restore the previous program, service and configuration. No user file migration or data rollback is performed. External sign-in and Serve actions are separate. Old application folders remain under /opt/aravind-cloud. For a deliberate code rollback, run the previous standalone installer from this project after backing up.

## Disable or remove the service

Check the current Serve configuration first. Only remove routes that still point to this app. Disable them before stopping the app so a future listener cannot inherit an unwanted proxy.

```bash
sudo tailscale serve status
sudo tailscale serve --https=443 http://127.0.0.1:8765 off
sudo tailscale serve --https=8443 http://127.0.0.1:8766 off
sudo systemctl disable --now aravind-cloud
```

Skip the Serve commands on a local-only machine. To remove the unit after disabling it, remove /etc/systemd/system/aravind-cloud.service and run `sudo systemctl daemon-reload`. These steps preserve files, application versions and credentials. Revoke unused tokens. Keep Tailscale installed if it provides SSH access or serves other applications.
