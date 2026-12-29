# How I set up my Oracle Cloud server

I started with a small Ubuntu VM, expanded its boot volume and connected my laptop and phone through Tailscale. I use the dashboard for large transfers and SAM for a quick upload from Telegram.

The screenshots are cropped from my setup. I removed identifying fields before export. The network drawing shows the routes used by the **1.0.0 fresh-server installer**. It uses a dedicated system service and an empty data directory. My original development server has its own deployment. I would use a second VM to try this release.

[Compute](#1-create-the-vm) · [SSH](#2-keep-a-working-ssh-session) · [Storage](#3-expand-storage-and-check-backups) · [Mesh](#4-connect-the-tailscale-mesh) · [Install](#5-install-files-and-pair-sam) · [Verify](#6-test-from-a-phone-and-a-laptop)

## 1. Create the VM

In Oracle Cloud, go to **Compute → Instances → Create instance**. Choose your own compartment and a neutral machine name. Select **Canonical Ubuntu 24.04**. My VM used the **VM.Standard.E2.1.Micro** shape with one OCPU and 1 GB of RAM. Check the estimate for your region, shape, public address, volumes and backups before launching.

![Oracle Compute panels showing the 1 OCPU micro shape, 1 GB RAM and Ubuntu 24.04](images/compute.webp)

Choose a VCN and subnet with outbound internet access. For initial access via a public IPv4 address, allow TCP 22 only from your current public IP with a /32 source. Check both security lists and network security groups for broader rules. Leave the dashboard and viewer ports closed to the public internet. A private subnet with a bastion and outbound access also works.

Under **Add SSH keys**, the console offers a generated pair or an existing public key. The image shows the creation screen. If you generate a pair there, download and protect the private key before leaving the page.

![Oracle Add SSH keys panel with the generation and public key choices](images/keys.webp)

For an Ed25519 key on a Linux laptop, use a new filename and a passphrase. Upload only the file ending in `.pub`. Keep the other file on your laptop.

```bash
ssh-keygen -t ed25519 -f ~/.ssh/cloud_vm
ssh -i ~/.ssh/cloud_vm ubuntu@SERVER_ADDRESS
```

Use your actual address and key path. Verify the host fingerprint through a trusted console before accepting it. If you use Oracle's downloaded key, apply `chmod 600` to that key and substitute its path. See [Oracle's VM launch guide](https://docs.oracle.com/en-us/iaas/Content/Compute/tutorials/first-linux-instance/overview.htm) and [SSH instructions](https://docs.oracle.com/en-us/iaas/Content/Compute/Tasks/connect-to-linux-instance.htm).

## 2. Keep a working SSH session

I tested key login and sudo, enabled automatic security updates and disabled password and root SSH logins. On Ubuntu, start with the following checks.

```bash
sudo whoami
sudo apt-get update
sudo apt-get install -y curl ca-certificates python3 tzdata unattended-upgrades
sudo dpkg-reconfigure -plow unattended-upgrades
systemctl status apt-daily-upgrade.timer --no-pager
```

**Keep this session open.** Verify a second key-based connection and make sure you have console recovery access. Inspect existing snippets under `/etc/ssh/sshd_config.d/`. My settings translate to the following drop-in on a fresh Ubuntu VM. Use `sudoedit /etc/ssh/sshd_config.d/00-cloud.conf` to review before saving.

```text
PubkeyAuthentication yes
PasswordAuthentication no
KbdInteractiveAuthentication no
PermitRootLogin no
MaxAuthTries 3
ClientAliveInterval 60
ClientAliveCountMax 3
X11Forwarding no
AllowAgentForwarding no
```

The keyboard-interactive line is for a key-only setup. Preserve it as enabled if you depend on keyboard-interactive MFA. Ubuntu can use the first value it sees. Verify the effective values and reload only after validation succeeds.

```bash
sudo sshd -T | grep -E '^(pubkeyauthentication|passwordauthentication|kbdinteractiveauthentication|permitrootlogin|maxauthtries|clientalive|x11forwarding|allowagentforwarding)'
sudo sshd -t && sudo systemctl reload ssh.service
```

Reconnect in a new terminal before leaving the original session. I also disabled unused rpcbind on this single-purpose VM. Leave RPC services alone if NFS or other software depends on them. [Ubuntu OpenSSH guide](https://ubuntu.com/server/docs/how-to/security/openssh-server/)

### Memory on a 1 GB VM

I used a 2 GB disk swap file and a 512 MB compressed zram device with LZ4 and priority 100. These help with temporary memory pressure. The installer leaves memory settings alone. Check existing swap before changing anything.

```bash
free -h
swapon --show
zramctl
df -h /
```

On a fresh ext4 root filesystem **only if there is no existing swap file or matching fstab entry**, the following creates a 2 GiB file. Check free space first. Never overwrite an active swap file.

```bash
sudo bash -eu <<'SWAP'
test "$(findmnt -no FSTYPE /)" = ext4
test ! -e /swapfile && test ! -L /swapfile || exit 1
if grep -qE '^[[:space:]]*/swapfile[[:space:]]' /etc/fstab; then exit 1; fi
umask 077
dd if=/dev/zero of=/swapfile bs=1M count=2048 conv=excl status=progress
mkswap /swapfile
swapon /swapfile
echo '/swapfile none swap sw 0 0' >> /etc/fstab
SWAP
```

If zram is absent, install `systemd-zram-generator` and review `/etc/systemd/zram-generator.conf`. Here is the configuration for that size in MiB.

```ini
[zram0]
zram-size = 512
compression-algorithm = lz4
swap-priority = 100
```

After a planned reboot, check `swapon --show` and `zramctl` again. [Ubuntu zram configuration](https://manpages.ubuntu.com/manpages/noble/man5/zram-generator.conf.5.html)

## 3. Expand storage and check backups

My boot volume started at 50 GB. Before resizing, open **Storage → Block Storage → Boot Volumes**, select the attached volume and create a backup. Check that the backup reaches **Available**. Choose a retention period you can maintain. The screenshot shows the choice offered by OCI. Keeping every backup indefinitely can increase costs.

![Oracle backup retention choices, including manual deletion and a fixed period](images/retention.webp)

I edited the volume to **200 GB**. The identifying name in the row below has been removed.

![Redacted Oracle boot volume showing Available and 200 GB](images/volume.webp)

Follow the [Oracle rescan procedure](https://docs.oracle.com/en-us/iaas/Content/Block/Tasks/update-online-resize-block-boot-volume.htm) for the attached device, then [extend the partition and filesystem](https://docs.oracle.com/en-us/iaas/Content/Block/Tasks/extendingbootpartition.htm). Check the disk, root partition and mounted filesystem separately. On supported Oracle images the documented utility is `oci-growfs`. Use the procedure for your actual layout and image.

```bash
lsblk -o NAME,SIZE,TYPE,FSTYPE,MOUNTPOINTS
findmnt /
df -h /
```

A larger disk in `lsblk` with the old root size in `df` means the resize is incomplete. Files has a **150 GB** logical limit (150,000,000,000 bytes) plus a free-space reserve. The dashboard quota does not allocate a new disk. Keep a separate [encrypted application backup](operations.md#state-and-updates) and test restoration.

## 4. Connect the Tailscale mesh

![Private mesh from phone and laptop to Ubuntu, Serve routes, SSH and the separate Telegram Bot API](images/mesh.svg)

I joined the server, laptop and phone to one private Tailscale network. Each device has its own identity. A phone on mobile data can reach the server while the laptop is off. The diagram shows logical connections. Some connections may use an encrypted relay.

1. Install [Tailscale](https://tailscale.com/download) on the laptop and phone. Sign in to the same tailnet. Enable MagicDNS and HTTPS certificates for Serve. Choose a neutral machine name because certificate transparency logs can include DNS names.
2. On the VM, follow the [Linux install steps](https://tailscale.com/download/linux) and run `sudo tailscale up`. Open the login link yourself. Alternatively, let the wizard in step 5 do this part. Never post that link.
3. In the Tailscale admin console, check **Machines** for the three devices. On the server, `tailscale status` and `tailscale ip -4` show the device list and private address. Keep that output private.
4. Check tailnet access policy. Allow your devices to reach the VM on TCP 22, 443 and 8443. Other users should receive only the minimum access they need. Test a second SSH session over Tailscale before removing temporary public SSH access at Oracle. Retain console recovery.

Example laptop configuration in `~/.ssh/config`. Replace the host and key path with yours. This uses normal OpenSSH over the mesh.

```sshconfig
Host cloud-vm
    HostName YOUR_MAGICDNS_NAME
    User ubuntu
    IdentityFile ~/.ssh/cloud_vm
    IdentitiesOnly yes
```

```bash
tailscale ping YOUR_MAGICDNS_NAME
ssh cloud-vm
```

### Example access policy

For a personal tailnet, this **illustrative fragment** uses a host alias and one owner. Replace the example address with the VM's Tailscale IPv4 address and the example email with the owner's actual sign-in. Merge into the existing policy. Do not overwrite unrelated policy or remove your recovery path. Check the policy preview and test from an unapproved account.

```json
{
  "hosts": { "files-vm": "100.64.0.10" },
  "grants": [
    {
      "src": ["owner@example.com"],
      "dst": ["files-vm"],
      "ip": ["tcp:22", "tcp:443", "tcp:8443"]
    }
  ]
}
```

Rules are additive. An existing allow-all rule can still grant other users access. Review existing ACLs and grants before inviting anyone. For a viewer, limit their grant to TCP 8443 and check what the agenda marks public. Do not grant access to the owner dashboard or SSH. [Tailscale grant syntax](https://tailscale.com/docs/reference/syntax/grants)

## 5. Install Files and pair SAM

On the **new VM**, review the [launcher](../releases/1.0.0/install.sh) and run it in an interactive terminal. The installer requires systemd, sudo and free loopback ports 8765 and 8766. It leaves existing Oracle networking, SSH, swap and volumes alone.

```bash
curl -fsSL https://github.com/Anubothu-Aravind/aravind-cloud/releases/download/v1.0.0/install.sh | bash
```

Prefer a manual download? Use the [v1.0.0 release](https://github.com/Anubothu-Aravind/aravind-cloud/releases/tag/v1.0.0) and its checksum instructions.

1. Choose **yes** for private Tailscale HTTPS. Follow the sign-in or HTTPS approval link if shown. The wizard reuses a connected node and checks for route conflicts.
2. Choose **yes** for SAM if you want Telegram. In [BotFather](https://t.me/BotFather), use `/newbot`, set a display name and choose an available username ending in `bot`. Use a dedicated token for this installation.
3. Paste the token at the hidden terminal prompt. Open the one-time link from the terminal in your personal Telegram account, tap **Start**, then verify your numeric user ID in the terminal within three minutes. Keep the token and pairing link private.
4. Save the printed password in a password manager. Open the printed Files URL from a connected device. Use `cloud` and the generated password. No Groq account is required.

| Connection | Purpose | Local destination |
| --- | --- | --- |
| Tailnet HTTPS 443 | Owner dashboard with login | 127.0.0.1:8765 |
| Tailnet HTTPS 8443 | Viewer for share links and agenda items marked public | 127.0.0.1:8766 |
| Tailnet TCP 22 | Key-based server administration | OpenSSH |
| Outbound HTTPS 443 | SAM polls the Telegram Bot API | No inbound webhook |

[Tailscale Serve](https://tailscale.com/docs/features/tailscale-serve) publishes the two web routes inside the tailnet. Keep Funnel disabled. Telegram processes files sent through its service. Use the browser directly for files you want to keep off Telegram.

## 6. Test from a phone and a laptop

Run these checks on the VM. Keep the output private because it may contain your DNS name and device details.

```bash
systemctl is-active aravind-cloud
sudo tailscale serve status
sudo ss -ltnp | grep -E ':(8765|8766)\b'
```

Expect an active service, two Serve routes and both backends listening only on loopback. Stop and check [security settings](../SECURITY.md) if you see a backend listening on all interfaces.

1. Send `/files` to your paired bot. Send a harmless photo without a caption. Tell SAM what the photo is for and keep it in **SAM → Photos**.
2. Open **My files → SAM → Photos** on the laptop. Refresh and download the file. The cropped screenshot shows the destination without exposing the photo.
3. On the phone, try the dashboard over mobile data with Tailscale connected. Then disconnect Tailscale and try a fresh private browser session with no other VPN route. The server should be unreachable. Reconnect after the test.
4. Save a backup. Review [service maintenance, restore and removal](operations.md) before making changes.

![Files dashboard breadcrumb showing My files, SAM and Photos](images/files.webp)

### If something goes wrong

| Symptom | First check |
| --- | --- |
| SSH works but the site does not | Confirm MagicDNS, HTTPS approval, access to port 443 and both Serve routes. |
| The dashboard works but a share link fails | The recipient needs an unexpired link, tailnet connectivity and viewer access on 8443. |
| SAM never responds | Check bot ownership, outbound HTTPS, pairing and whether another process is polling the same token. |
| A photo appears inside a folder only | Check the installed version and refresh My files → Photos. The packaged version searches subfolders. |
| A port is already in use | Check for an existing Planner or Serve deployment. Use a separate host and leave the working service intact. |

When sharing screenshots, remove machine names, public and private addresses, OCIDs, account details, QR codes, browser tabs, share links and credentials. A solid mask or complete crop is safer than applying a blur to readable text.
