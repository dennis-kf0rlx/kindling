#!/usr/bin/env python3
"""Turn an OPNsense USB disk image into a JSON-driven installer.

The trick: the UFS rootfs cannot be written without root/FreeBSD, but the two
small shell scripts that drive the install can be replaced in place when the
replacement is exactly the same byte length:

  /root/install-to-disk.sh                    1190 bytes
  /usr/local/etc/rc.syshook.d/early/10-install 85 bytes

Install-time payload (apply-deploy.py, install.sh, deploy.json) is placed on the
image's FAT EFI partition, which is writable from any OS, and the 1190-byte
stub mounts that partition and execs install.sh.  No root, no UFS driver.
"""
from __future__ import annotations
import argparse, hashlib, os, shutil, subprocess, sys
from pathlib import Path

BASE = Path(__file__).resolve().parent
PROJECT = BASE.parent
ASSETS = PROJECT / "assets"

SCRIPT_LEN = 1190
HOOK_LEN = 85
ESP_OFFSET = 34 * 512  # GPT partition 1 (EFI) start

SCRIPT_SIG = b"#!/bin/sh\n# Direct-write only the active GPT extent"
HOOK_SIG = (b"#!/bin/sh\n[ -f /root/.install-done ] && exit 0\n"
            b"exec /bin/sh /root/install-to-disk.sh\n")

STUB = """#!/bin/sh
# Stage-2 loader: exec the JSON installer from this stick's EFI payload.
echo "stage2: begin" > /dev/console
ESP=""
d=$(glabel status 2>/dev/null | awk '$1 ~ /^ufs\\// {print $3; exit}')
d=$(printf '%s\\n' "$d" | sed -e 's|^/dev/||' -e 's|p[0-9][0-9]*$||')
[ -n "$d" ] && [ -c "/dev/${d}p1" ] && fstyp -s "/dev/${d}p1" >/dev/null 2>&1 && ESP="/dev/${d}p1"
if [ -z "$ESP" ]; then
  for x in $(sysctl -n kern.disks); do
    [ -c "/dev/${x}p1" ] || continue
    fstyp -s "/dev/${x}p1" >/dev/null 2>&1 && ESP="/dev/${x}p1" && break
  done
fi
[ -n "$ESP" ] || { echo "stage2: no ESP found" > /dev/console; exit 1; }
echo "stage2: esp=$ESP" > /dev/console
mkdir -p /mnt/esp
mount -t msdosfs "$ESP" /mnt/esp || mount -t msdosfs -o ro "$ESP" /mnt/esp || { echo "stage2: mount failed" > /dev/console; exit 1; }
for f in /mnt/esp/install.sh /mnt/esp/INSTALL.SH; do
  [ -f "$f" ] && exec /bin/sh "$f"
done
echo "stage2: install.sh missing" > /dev/console
exit 1
"""

HOOK = b"#!/bin/sh\nexec /bin/sh /root/install-to-disk.sh\n"


def pad(text: str | bytes, size: int) -> bytes:
    raw = text.encode() if isinstance(text, str) else text
    if len(raw) > size:
        raise SystemExit(f"payload is {len(raw)} bytes, budget is {size}")
    return raw + b"#" * (size - len(raw))


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(8 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def patch_at(img: Path, offset: int, data: bytes, what: str) -> None:
    with img.open("r+b") as fh:
        fh.seek(offset)
        fh.write(data)
    with img.open("rb") as fh:
        fh.seek(offset)
        if fh.read(len(data)) != data:
            raise SystemExit(f"{what}: write did not stick")
    print(f"[installer] {what}: {len(data)} bytes at {offset}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", type=Path, default=BASE / "usb-base.img")
    ap.add_argument("--output", type=Path, default=BASE / "usb-installer.img")
    ap.add_argument("--deploy", type=Path, default=ASSETS / "deploy.json")
    args = ap.parse_args()

    if not args.base.is_file():
        raise SystemExit(f"missing base image: {args.base}")
    for name in ("apply-deploy.py", "install.sh", "deploy.json"):
        if not (ASSETS / name).is_file():
            raise SystemExit(f"missing asset: {ASSETS / name}")

    print(f"[installer] copying {args.base.name} -> {args.output.name}")
    shutil.copyfile(args.base, args.output)

    data = args.base.read_bytes()
    script_off = data.find(SCRIPT_SIG)
    hook_off = data.find(HOOK_SIG)
    if script_off < 0:
        raise SystemExit("install-to-disk.sh signature not found")
    if hook_off < 0:
        raise SystemExit("10-install signature not found")
    if data.find(SCRIPT_SIG, script_off + 1) >= 0:
        raise SystemExit("more than one install-to-disk.sh copy; refusing")

    patch_at(args.output, script_off, pad(STUB, SCRIPT_LEN), "install-to-disk.sh")
    patch_at(args.output, hook_off, pad(HOOK, HOOK_LEN), "10-install")

    env = os.environ.copy()
    env["MTOOLS_SKIP_CHECK"] = "1"
    for name, src in (("install.sh", ASSETS / "install.sh"),
                      ("apply-deploy.py", ASSETS / "apply-deploy.py"),
                      ("deploy.json", args.deploy)):
        subprocess.run(["mcopy", "-o", "-i", f"{args.output}@@{ESP_OFFSET}",
                        str(src), f"::/{name}"], check=True, env=env)
        print(f"[installer] ESP: {name} ({src.stat().st_size} bytes)")

    print(f"[installer] output: {args.output}")
    print(f"[installer] sha256: {sha256(args.output)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
