#!/usr/bin/env python3
"""Produce one self-contained installer from the explicit application allowlist."""
import base64
import hashlib
import io
from pathlib import Path
import sys
import zipfile

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
import install

out = root / "dist"
out.mkdir(exist_ok=True)
data = io.BytesIO()
with zipfile.ZipFile(data, "w") as archive:
    for name, body in sorted(install.resources().items()):
        if (root / name).is_symlink():
            raise ValueError(name)
        archive.writestr(zipfile.ZipInfo(name), body, zipfile.ZIP_DEFLATED, compresslevel=9)
payload = data.getvalue()
bundle = (hashlib.sha256(payload).hexdigest(), base64.b64encode(payload).decode())
source = (root / "install.py").read_text()
marker = "BUNDLE = None  # filled by tools/build.py"
assert source.count(marker) == 1
target = out / ("Aravind-Cloud-Installer-" + install.VERSION + ".py")
target.write_bytes(source.replace(marker, "BUNDLE = " + repr(bundle)).encode())
(out / "SHA256SUMS").write_text(hashlib.sha256(target.read_bytes()).hexdigest() + "  " + target.name + "\n")
print(target)

