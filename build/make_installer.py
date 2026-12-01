#!/usr/bin/env python3
"""Turn a stock OPNsense USB image into a JSON-driven installer.

The trick: the UFS rootfs cannot be written without root or a UFS driver, but
the two shell scripts that drive the install can be replaced in place when the
replacement fits the file's existing on-disk size.  build/ufs2.py resolves the
files and their exact sizes, so nothing here is hardcoded per image version.

    /root/install-to-disk.sh                       <- stage-2 loader
    /usr/local/etc/rc.syshook.d/early/10-install   <- calls it unconditionally

The payload (install.sh, apply-deploy.py, deploy.json) is written to the FAT EFI
partition with a small built-in FAT32 writer, so the build needs nothing but
Python: no root, no UFS mount, no mtools, no WSL.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fat32  # noqa: E402
import ufs2  # noqa: E402

BASE = Path(__file__).resolve().parent
PROJECT = BASE.parent
ASSETS = PROJECT / "assets"

# /etc/rc exists in every stock image and execs the real OPNsense rc; the
# loader replaces it for one boot.  The old hook paths are patched too when a
# previously prepared image (one that already carries them) is used.
RC_PATH = "/etc/rc"
SCRIPT_PATH = "/root/install-to-disk.sh"
HOOK_PATH = "/usr/local/etc/rc.syshook.d/early/10-install"
RC_BACKUP = "RCORIG.BIN"

STAGE2 = """#!/bin/sh
# kindling-loader: runs the JSON installer from this stick's EFI payload.
# It replaces /etc/rc for one boot; the installer puts the original back.
echo "stage2: begin" > /dev/console
ESP=""
d=$(glabel status 2>/dev/null | awk '$1 ~ /^ufs\\// {print $3; exit}')
d=$(printf '%s\\n' "$d" | sed -e 's|^/dev/||' -e 's|p[0-9][0-9]*$||')
[ -n "$d" ] && [ -c "/dev/${d}p1" ] && fstyp -s "/dev/${d}p1" >/dev/null 2>&1 && ESP="/dev/${d}p1"
if [ -z "$ESP" ]; then
  for x in $(sysctl -n kern.disks); do
    [ -c "/dev/${x}p1" ] || continue
    mkdir -p /mnt/esp
    mount -t msdosfs -o ro "/dev/${x}p1" /mnt/esp 2>/dev/null || continue
    if [ -f /mnt/esp/INSTALL.SH ] || [ -f /mnt/esp/install.sh ]; then
      umount /mnt/esp; ESP="/dev/${x}p1"; break
    fi
    umount /mnt/esp
  done
fi
[ -n "$ESP" ] || { echo "stage2: no ESP found" > /dev/console; exit 1; }
echo "stage2: esp=$ESP" > /dev/console
mount -u -w / 2>/dev/null || true
mkdir -p /mnt/esp
mount -t msdosfs "$ESP" /mnt/esp || mount -t msdosfs -o ro "$ESP" /mnt/esp || { echo "stage2: mount failed" > /dev/console; exit 1; }
for f in /mnt/esp/install.sh /mnt/esp/INSTALL.SH; do
  [ -f "$f" ] && exec /bin/sh "$f"
done
echo "stage2: install.sh missing" > /dev/console
exit 1
"""

HOOK = b"#!/bin/sh\nexec /bin/sh /root/install-to-disk.sh\n"


def pad(data: bytes, size: int, what: str) -> bytes:
    if len(data) > size:
        raise SystemExit(
            f"{what}: replacement is {len(data)} bytes but the on-disk file is "
            f"only {size} bytes; growing a UFS file needs a UFS writer and is "
            f"not supported")
    return data + b"#" * (size - len(data))


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(8 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def patch(image: Path, entry: ufs2.Entry, payload: bytes, what: str) -> None:
    with image.open("r+b") as fh:
        fh.seek(entry.offset)
        fh.write(payload)
    with image.open("rb") as fh:
        fh.seek(entry.offset)
        if fh.read(len(payload)) != payload:
            raise SystemExit(f"{what}: write did not stick at {entry.offset}")
    print(f"[installer] {what}: {len(payload)} bytes at {entry.offset}")


# 8.3 names keep the FAT writer and the stage-2 lookups simple.
def esp_files(deploy: Path) -> list[tuple[str, Path]]:
    return [("INSTALL.SH", ASSETS / "install.sh"),
            ("APPLY.PY", ASSETS / "apply-deploy.py"),
            ("DEPLOY.JSN", deploy)]


def validate_profile(deploy: Path) -> None:
    """Refuse to build an image around a deploy.json the target would reject."""
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "apply_deploy", ASSETS / "apply-deploy.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    try:
        profile = json.loads(deploy.read_text(encoding="utf-8"))
        module.validate(profile)
    except ValueError as exc:
        raise SystemExit(f"{deploy.name}: {exc}") from exc
    except module.ProfileError as exc:
        raise SystemExit(f"{deploy.name}: {exc}") from exc


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--base", type=Path, default=BASE / "usb-base.img",
                    help="stock OPNsense vga image")
    ap.add_argument("--output", type=Path, default=BASE / "usb-installer.img")
    ap.add_argument("--deploy", type=Path, default=ASSETS / "deploy.json",
                    help="deployment profile written to the EFI partition")
    ap.add_argument("--dry-run", action="store_true",
                    help="report what would be changed, write nothing")
    ap.add_argument("--verify-only", action="store_true",
                    help="check that the patches already match the assets")
    args = ap.parse_args()

    if not args.base.is_file():
        raise SystemExit(f"missing base image: {args.base}")
    for name, src in esp_files(args.deploy):
        if not src.is_file():
            raise SystemExit(f"missing payload {name}: {src}")
    validate_profile(args.deploy)

    with ufs2.open_image(args.base) as fs:
        rc = fs.lookup(RC_PATH)
        if not rc.is_file:
            raise SystemExit(f"{RC_PATH} is not a regular file")
        rc_orig = fs.read(rc)
        script = hook = None
        try:
            script = fs.lookup(SCRIPT_PATH)
            hook = fs.lookup(HOOK_PATH)
        except ufs2.UFS2Error:
            pass
        esp = ufs2.esp_partition(args.base)
        entries = [(RC_PATH, rc)]
        if script is not None:
            entries.append((SCRIPT_PATH, script))
        if hook is not None:
            entries.append((HOOK_PATH, hook))
        for name, entry in entries:
            if entry.size > fs.bsize:
                raise SystemExit(
                    f"{name} spans {entry.size} bytes, more than one UFS2 block "
                    f"({fs.bsize}); in-place patching would corrupt the image")
        loader = pad(STAGE2.encode(), rc.size, "rc loader")
        hookpayload = pad(HOOK, hook.size, "10-install hook") if hook else b""

        print(f"[installer] base     : {args.base.name} "
              f"(UFS2 at {fs.part_offset:#x})")
        print(f"[installer] rc       : {RC_PATH} ({rc.size} bytes, "
              f"original saved as {RC_BACKUP})")
        if script is not None:
            print(f"[installer] stage-2  : {SCRIPT_PATH} "
                  f"({script.size} bytes)")
        if hook is not None:
            print(f"[installer] hook     : {HOOK_PATH} ({hook.size} bytes)")
        print(f"[installer] ESP      : p{esp.index} at {esp.start:#x}")

        if args.verify_only:
            ok = fs.read(rc) == loader
            if script is not None:
                ok = ok and fs.read(script) == pad(STAGE2.encode(), script.size,
                                                   "stage-2 loader")
            if hook is not None:
                ok = ok and fs.read(hook) == hookpayload
            with fat32.FAT32(args.base, esp.start) as volume:
                for name, src in esp_files(args.deploy):
                    if volume.read_file(name) != src.read_bytes():
                        ok = False
                backup = volume.read_file(RC_BACKUP) or b""
                if (b"kindling-loader" in backup
                        or not backup.startswith(b"#!/bin/sh")):
                    ok = False
            print(f"[installer] verify   : {'OK' if ok else 'MISMATCH'}")
            return 0 if ok else 1

        if args.dry_run:
            for name, src in esp_files(args.deploy):
                print(f"[installer] would copy {name} ({src.stat().st_size} bytes)")
            print("[installer] dry run; nothing written")
            return 0

    print(f"[installer] creating {args.output.name}")
    if args.output.exists() and args.output.resolve() == args.base.resolve():
        raise SystemExit("refusing to overwrite the base image")
    shutil.copyfile(args.base, args.output)

    with ufs2.open_image(args.output) as fs:
        patch(args.output, fs.lookup(RC_PATH), loader, "rc loader")
        if script is not None:
            patch(args.output, fs.lookup(SCRIPT_PATH),
                  pad(STAGE2.encode(), script.size, "stage-2 loader"),
                  "stage-2 loader")
        if hook is not None:
            patch(args.output, fs.lookup(HOOK_PATH), hookpayload,
                  "10-install hook")

    with fat32.FAT32(args.output, esp.start) as volume:
        volume.write_file(RC_BACKUP, rc_orig)
        for name, src in esp_files(args.deploy):
            volume.write_file(name, src.read_bytes())
        volume.flush()
        for name, src in esp_files(args.deploy):
            written = volume.read_file(name)
            if written != src.read_bytes():
                raise SystemExit(f"ESP verify failed for {name}")
            print(f"[installer] ESP      : {name} ({src.stat().st_size} bytes)")

    manifest = {
        "base": args.base.name,
        "base_sha256": sha256(args.base),
        "output": args.output.name,
        "output_sha256": sha256(args.output),
        "rc_offset": rc.offset,
        "rc_size": rc.size,
        "stage2_offset": script.offset if script else None,
        "stage2_size": script.size if script else None,
        "hook_offset": hook.offset if hook else None,
        "hook_size": hook.size if hook else None,
        "esp_offset": esp.start,
        "payload": [name for name, _ in esp_files(args.deploy)],
    }
    manifest_path = args.output.with_suffix(".json")
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")
    print(f"[installer] output   : {args.output} ({sha256(args.output)})")
    print(f"[installer] manifest : {manifest_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
