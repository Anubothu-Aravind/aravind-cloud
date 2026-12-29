#!/usr/bin/env python3
"""Fresh install and maintenance for Aravind Cloud on Linux with systemd."""
import argparse
import base64
import contextlib
import fcntl
import getpass
import hashlib
import http.client
import io
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
import zipfile

VERSION = "1.0.0"
NAME = "aravind-cloud"
HERE = Path(__file__).resolve().parent
HOME = Path("/opt") / NAME
ETC = Path("/etc") / NAME
CONF = ETC / "cloud.json"
UNIT = Path("/etc/systemd/system/aravind-cloud.service")
LIVE = HOME / "current"
FILES = ("app.py", "desk.html", "index.html", "viewer.html", "app.webmanifest",
         "sw.js", "192.png", "512.png", "JetBrains-Mono-OFL.txt")
MANIFEST = ["app/" + f for f in FILES] + ["deploy/" + UNIT.name]
BUNDLE = None  # filled by tools/build.py


def resources():
    if BUNDLE is None:
        return {f: (HERE / f).read_bytes() for f in MANIFEST}
    checksum, encoded = BUNDLE
    archive = base64.b64decode(encoded, validate=True)
    require(hashlib.sha256(archive).hexdigest() == checksum, "Damaged installer.")
    with zipfile.ZipFile(io.BytesIO(archive)) as z:
        return {f: z.read(f) for f in MANIFEST}


def require(test, reason):
    if not test:
        raise RuntimeError(reason)


def ask(question, default=False):
    answer = input(question + (" [Y/n] " if default else " [y/N] ")).strip().lower()
    return default if not answer else answer in ("y", "yes")


def run(*argv, capture=False):
    result = subprocess.run(argv, check=True, text=True,
                            stdout=subprocess.PIPE if capture else None)
    return result.stdout


def telegram(token, method, **fields):
    url = "https://api.telegram.org/bot" + token + "/" + method
    req = urllib.request.Request(url, json.dumps(fields).encode(), {"Content-Type": "application/json"})
    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req, timeout=20) as stream:
            response = json.load(stream)
        if response.get("ok"):
            return response["result"]
    except (OSError, ValueError, KeyError, http.client.HTTPException):
        pass
    raise RuntimeError("Telegram " + method + " failed. Check the new bot token, network and other pollers.") from None


def pair():
    require(sys.stdin.isatty(), "Pairing needs an interactive SSH terminal.")
    print("Create a dedicated bot at https://t.me/BotFather with /newbot. Use a new token for this server.")
    token = getpass.getpass("Bot token (hidden): ").strip()
    require(re.fullmatch(r"\d{5,20}:[\w-]{25,100}", token, re.ASCII), "Invalid token format.")
    bot = telegram(token, "getMe")
    require(bot["is_bot"] and re.fullmatch(r"\w+", bot["username"], re.ASCII), "Invalid bot account.")
    require(not telegram(token, "getWebhookInfo").get("url"), "This bot already uses a webhook. Create a new bot.")
    nonce = secrets.token_urlsafe(18)
    print("Open this private link yourself and tap Start. It expires in three minutes.")
    print("https://t.me/" + bot["username"] + "?start=" + nonce)
    deadline = time.monotonic() + 180
    offset = 0
    while time.monotonic() < deadline:
        updates = telegram(token, "getUpdates", offset=offset, timeout=8, allowed_updates=["message", "callback_query"])
        for update in updates:
            offset = update["update_id"] + 1
            msg = update.get("message", {})
            sender, room = msg.get("from", {}), msg.get("chat", {})
            if (room.get("type") == "private" and sender.get("id") == room.get("id")
                    and not sender.get("is_bot") and isinstance(sender.get("id"), int)
                    and msg.get("text") == "/start " + nonce):
                owner = str(sender["id"])
                require(ask("Pair Telegram user " + owner + " as owner?"), "Pairing cancelled.")
                return dict(bot=token, owner=owner, offset=offset, pairing=secrets.token_hex(12))
    raise RuntimeError("No matching Start received. Re-run Telegram setup.")


def tailscale():
    if not shutil.which("tailscale"):
        require(ask("Install Tailscale using its official https://tailscale.com/install.sh as root?"),
                "Install Tailscale locally first or use --local.")
        with urllib.request.urlopen("https://tailscale.com/install.sh", timeout=30) as response:
            require(response.geturl().startswith("https://"), "Insecure download blocked.")
            script = response.read()
        subprocess.run(["/bin/sh", "-s"], input=script, check=True)
    run("systemctl", "enable", "--now", "tailscaled.service")

    def status():
        r = subprocess.run(["tailscale", "status", "--json"], stdout=subprocess.PIPE, text=True)
        return json.loads(r.stdout or "{}")

    st = status()
    if st.get("BackendState") != "Running":
        print("Follow Tailscale's sign-in prompt. Use your own tailnet.")
        run("tailscale", "up")
        st = status()
    host = st.get("Self", {}).get("DNSName", "").rstrip(".")
    require(st.get("BackendState") == "Running" and re.fullmatch(r"[a-z0-9.-]+\.ts\.net", host),
            "Enable MagicDNS and HTTPS for your tailnet, then retry.")
    return host


def serve_config():
    value = json.loads(run("tailscale", "serve", "status", "--json", capture=True))
    require(isinstance(value, dict) or value is None, "Unrecognized Serve status.")
    return value or {}


def check_routes(config, host):
    require(not any((config.get("AllowFunnel") or {}).values()), "Funnel is enabled. Use a separate private node.")
    missing = []
    for port, backend in (("443", 8765), ("8443", 8766)):
        target = "http://127.0.0.1:" + str(backend)
        web = {k: v for k, v in (config.get("Web") or {}).items() if k.endswith(":" + port)}
        tcp = (config.get("TCP") or {}).get(port)
        if not web and not tcp:
            missing.append((port, target))
            continue
        handlers = web.get(host + ":" + port, {}).get("Handlers", {})
        require(len(web) == 1 and (tcp or {}).get("HTTPS") is True and set(handlers) == {"/"}
                and handlers["/"].get("Proxy", "").rstrip("/") == target,
                "Existing Serve route on " + port + " conflicts. No routes replaced.")
    return missing


def serve(host):
    pending = check_routes(serve_config(), host)
    for port, target in pending:
        print("Setting up private HTTPS on", port, "— follow any HTTPS approval link.")
        run("tailscale", "serve", "--bg", "--https=" + port, target)
    require(not check_routes(serve_config(), host), "Unable to verify private routes. Check tailscale serve status.")
    print("Files   https://" + host + "/desk/#files")
    print("Viewer  https://" + host + ":8443/  (tailnet access to shared links and public agenda)")


def atomic(path, data, mode=0o600):
    fd, name = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
            os.fchmod(fd, mode)
            os.fsync(fd)
        os.replace(name, path)
    finally:
        Path(name).unlink(missing_ok=True)


def link(target):
    tmp = HOME / (".link-" + secrets.token_hex(6))
    tmp.symlink_to(target.name)
    os.replace(tmp, LIVE)


def health(password):
    auth = "Basic " + base64.b64encode(("cloud:" + password).encode()).decode()
    for _ in range(20):
        try:
            for port, path, headers, code in [(8765, "/health", {}, 401),
                    (8765, "/health", {"Authorization": auth}, 200),
                    (8765, "/desk/", {"Authorization": auth}, 200), (8766, "/share", {}, 200)]:
                with contextlib.closing(http.client.HTTPConnection("127.0.0.1", port, timeout=2)) as c:
                    c.request("GET", path, headers=headers)
                    response = c.getresponse()
                    body = response.read()
                    if response.status != code or (path == "/health" and code == 200 and
                                                   json.loads(body).get("planner") != "ready"):
                        raise OSError("Health check failed")
            return
        except (OSError, ValueError, http.client.HTTPException):
            time.sleep(0.5)
    raise RuntimeError("Service check failed. Inspect sudo journalctl -u aravind-cloud -n 40.")


def deploy(data, config):
    old = LIVE.resolve(strict=True) if LIVE.is_symlink() else None
    previous = {p: p.read_bytes() if p.exists() else None for p in (UNIT, CONF)}
    dest = Path(tempfile.mkdtemp(prefix=VERSION+"-", dir=HOME))
    dest.chmod(0o755)
    if not old:
        atomic(ETC / "bootstrap", b"aravind-cloud")
    try:
        for f in FILES:
            atomic(dest / f, data["app/" + f], 0o644)
        atomic(UNIT, data["deploy/" + UNIT.name], 0o644)
        atomic(CONF, json.dumps(config).encode())
        link(dest)
        run("systemctl", "daemon-reload")
        run("systemctl", "enable", NAME)
        run("systemctl", "restart", NAME)
        health(config["password"])
    except BaseException:
        if old:
            link(old)
        else:
            run("systemctl", "disable", "--now", NAME)
            LIVE.unlink(missing_ok=True)
        for path, content in previous.items():
            if content is None:
                path.unlink(missing_ok=True)
            else:
                atomic(path, content, 0o600 if path == CONF else 0o644)
        run("systemctl", "daemon-reload")
        if old:
            run("systemctl", "restart", NAME)
        shutil.rmtree(dest)
        raise
    (ETC / "bootstrap").unlink(missing_ok=True)
    if old:
        print("Previous program retained at", old)


def preflight():
    require(sys.platform == "linux" and sys.version_info >= (3, 10), "Requires Linux and Python 3.10+.")
    require(os.geteuid() == 0 and Path("/run/systemd/system").exists(), "Run under sudo on a systemd server.")
    require(int(run("systemctl", "--version", capture=True).split()[1]) >= 249, "Requires systemd 249+.")
    run("/usr/bin/python3", "-I", "-c", "import sys,ssl,ctypes,zoneinfo;assert sys.version_info >= (3,10);zoneinfo.ZoneInfo('Asia/Kolkata');ctypes.CDLL(None).renameat2")
    for path, mode in ((ETC, 0o700), (HOME, 0o755)):
        path.mkdir(parents=True, exist_ok=True, mode=mode)
        require(not path.is_symlink() and path.is_dir() and path.stat().st_uid == 0
                and not path.stat().st_mode & 0o022, "Unexpected ownership or mode at " + str(path))
        path.chmod(mode)
    require(not CONF.is_symlink() and not UNIT.is_symlink(), "Unexpected configuration symlink.")


def check_install():
    if CONF.exists():
        require(LIVE.is_symlink() and LIVE.resolve().parent == HOME and UNIT.is_file()
                and json.loads(CONF.read_text()).get("installer") == NAME, "Unrecognized installation. Inspect it first.")
    else:
        require(not UNIT.exists() and not os.path.lexists(LIVE) and (not os.path.lexists("/var/lib/aravind-cloud") or (ETC / "bootstrap").is_file()),
                "Found existing files. Back them up and verify ownership before continuing.")
    # Never accidentally adopt another app or stop an existing planner.
    if not (CONF.exists() and subprocess.run(["systemctl", "is-active", "--quiet", NAME]).returncode == 0):
        for port in (8765, 8766):
            with socket.socket() as s:
                s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                try:
                    s.bind(("127.0.0.1", port))
                except OSError:
                    raise RuntimeError(f"Port {port} in use. Install on a fresh server.") from None


def main():
    parser = argparse.ArgumentParser(description="Aravind Cloud " + VERSION + " | private Files and SAM")
    parser.add_argument("--version", action="version", version=VERSION)
    options = parser.add_mutually_exclusive_group()
    options.add_argument("--check", action="store_true", help="check installed local endpoints")
    options.add_argument("--reset-password", action="store_true", help="rotate the dashboard password")
    options.add_argument("--verify", action="store_true", help="check the package without installing")
    vpn = parser.add_mutually_exclusive_group()
    vpn.add_argument("--local", action="store_true", help="skip Tailscale setup and keep existing routes")
    vpn.add_argument("--tailscale", action="store_true", help="configure Tailscale Serve")
    bot = parser.add_mutually_exclusive_group()
    bot.add_argument("--telegram", action="store_true", help="pair a fresh bot")
    bot.add_argument("--no-telegram", action="store_true", help="skip pairing, preserving existing settings")
    parser.add_argument("--groq", action="store_true", help="optionally save or remove a Groq key")
    parser.add_argument("--planner", action="store_true", help="enable coding feeds and initial schedule on first install")
    args = parser.parse_args()
    data = resources()
    compile(data["app/app.py"], "app.py", "exec")
    require(all(data.values()), "Missing file.")
    if args.verify:
        print("Verified package resources and Python syntax. No installation performed.")
        return
    os.umask(0o077)
    os.environ["PATH"] = "/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
    preflight()
    with (ETC / "installer.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        fresh = not CONF.exists()
        if args.check or args.reset_password:
            require(not fresh, "Install the application first.")
        check_install()
        config = (dict(installer=NAME, password=secrets.token_urlsafe(24), planner=args.planner)
                  if fresh else json.loads(CONF.read_text()))
        if args.check:
            health(config["password"])
            print("Local web authentication, dashboard and viewer passed. Telegram paired:", bool(config.get("owner")))
            return
        require(fresh or not args.planner, "--planner only applies on first installation.")
        if args.reset_password:
            config["password"] = secrets.token_urlsafe(24)
        print("Installing Aravind Cloud", VERSION, "with 150 GB logical storage and IST scheduling.")
        private = args.tailscale or (fresh and not args.local and ask("Set up private Tailscale HTTPS?", True))
        with_bot = args.telegram or (fresh and not args.no_telegram and ask("Pair a new Telegram bot with SAM?", True))
        host = None
        if private:
            host = tailscale()
            check_routes(serve_config(), host)
        if args.groq:
            require(sys.stdin.isatty(), "Use an interactive terminal to set a Groq key.")
            value = getpass.getpass("Optional Groq key, only for a free organization with billing off (blank removes): ").strip()
            require(not value or re.fullmatch(r"gsk_[A-Za-z0-9_-]{16,200}", value), "Invalid key format.")
            config["groq"] = value
        if with_bot:
            pairing = pair()
            require(not config.get("owner") or config["owner"] == pairing["owner"],
                    "Owner mismatch. Existing private data must stay with its original owner.")
            config.update(pairing)
        deploy(data, config)
        print("Local checks passed. Sign in as cloud.")
        if fresh or args.reset_password:
            print("Dashboard password (store privately):", config["password"])
        if with_bot:
            print("Open your bot and send /start, then /files.")
        if host:
            serve(host)
        elif fresh:
            print("From your PC: ssh -L 8765:127.0.0.1:8765 USER@SERVER")
            print("Then open http://127.0.0.1:8765/ in your browser.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, RuntimeError, EOFError, subprocess.CalledProcessError) as exc:
        sys.exit("Setup stopped. " + str(exc))
    except KeyboardInterrupt:
        sys.exit("Setup interrupted.")

