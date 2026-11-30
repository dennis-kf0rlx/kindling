# opnsense-json-installer

Turn a stock OPNsense **vga** USB image into a **zero-touch, JSON-driven**
installer — built without root, without mounting UFS, and without a FreeBSD or
QEMU build host.

> **Experimental.** This is not an official OPNsense tool. It patches a vendor
> image in place, so the result no longer matches OPNsense's published
> signatures. Verify the stock image before patching.

## Why

OPNsense's supported unattended path is the [OPNsense
Importer](https://docs.opnsense.org/manual/install.html#opnsense-importer): put an
unencrypted `config.xml` under `/conf` on a second FAT32 stick, boot the
installer, press a key and type the device name. That works, but it is
interactive and needs two sticks.

This tool removes the key press and the second stick: boot it, and it clones
itself to the target disk, applies a JSON profile and powers off.

Use the official importer if you only deploy occasionally. Use this if you are
refreshing a fleet, rebuilding lab VMs, or provisioning appliances remotely.

## How it works

An OPNsense vga image contains two small shell scripts that drive the install:

| path | 26.7 size |
|---|---|
| `/root/install-to-disk.sh` | 1190 bytes |
| `/usr/local/etc/rc.syshook.d/early/10-install` | 85 bytes |

`build/ufs2.py` reads the UFS2 filesystem directly, so the builder knows the
exact size of each file without mounting anything. A UFS file can be overwritten
in place when the replacement fits the existing size — the inode, block
pointers and directory entry stay untouched. The builder:

1. replaces `install-to-disk.sh` with a *stage-2 loader* that finds the FAT EFI
   partition (`glabel` → `fstyp`), mounts it and execs `install.sh` from it;
2. replaces `10-install` with an unconditional one-liner that calls the loader
   (the stock hook exits when `/root/.install-done` exists);
3. copies the payload to the EFI partition, which any OS can write.

At boot the payload clones the boot disk to the target, grows the target
filesystem, applies `deploy.json` to the cloned `config.xml`, removes every
installer entry point from the target, and halts.

```
stock .img ──ufs2.py──► patch 2 scripts ──mtools──► EFI payload ──► installer .img
```

## Requirements

- Python 3.9+ and `mtools` (`mcopy`) on the build host
- A stock OPNsense **vga** image (`OPNsense-*.img`); nano/ZFS/serial images are
  not supported
- Root only to write the finished image to the physical stick

## Build and flash

```sh
python3 build/make_installer.py --base usb-base.img --output usb-installer.img
sudo dd if=usb-installer.img of=/dev/sdX bs=4M conv=fsync status=progress
```

Useful flags: `--dry-run` (report, write nothing), `--verify-only` (check that an
image already carries the current assets), `--deploy profile.json`.

The builder writes a `<output>.json` manifest with the source/output SHA-256 and
the patched offsets/sizes.

## deploy.json

See `assets/deploy.schema.json`. Default profile targets the 4-port Intel
I226-V (`igc0..igc3`):

```json
{
  "target_disk": "auto",
  "shutdown": "halt",
  "interfaces": {"wan": "igc0", "lan": "igc1", "opt1": "igc2", "opt2": "igc3"},
  "wan": {"mode": "dhcp", "ip": "", "subnet": 24, "gateway": ""},
  "lan": {"ip": "192.168.77.1", "subnet": 24,
          "dhcp_start": "192.168.77.100", "dhcp_end": "192.168.77.199"},
  "system": {"hostname": "opnsense", "domain": "internal",
             "ssh_lan": true, "ssh_pubkey": "ssh-ed25519 AAAA... user@host"}
}
```

- `target_disk: auto` picks the only non-root, non-CD disk; with several
  candidates the installer **stops** and asks for an explicit disk.
- Only devices present on the machine are assigned. `wan`/`lan` must exist
  (the installer fails otherwise); absent `opt*` devices are skipped, because
  OPNsense's `is_interface_mismatch()` would otherwise run the interface
  assignment wizard on first boot and silently rewrite WAN/LAN.
- The installer refuses a target smaller than the source extent (~2.65 GB for
  26.7). Use 4 GB or more; 8–16 GB is comfortable.
- `ssh_pubkey` is stored base64-encoded in `config.xml` (OPNsense decodes it);
  root login is enabled deliberately so the key works on first boot.
- Secrets in `deploy.json` end up readable on the FAT partition: use a
  temporary key and rotate it after install.

## Minimum disk

| item | value |
|---|---|
| hard floor (cloned extent) | 2,642,503,168 bytes ≈ 2.65 GB |
| practical minimum | 4 GB |
| comfortable | 8–16 GB |

## Validated

See [VERSIONS.md](VERSIONS.md). The current line was tested end-to-end on
Proxmox VE 9.2.2 with OPNsense 26.7: clone in ~50 s, target boots, LAN GUI HTTP
200, SSH key login works.

## Security / legal

- Patching invalidates the OPNsense image signature; verify the stock image
  before patching and keep the manifest hashes.
- The build is unsigned and the payload is world-readable on the stick.
- OPNsense is a registered trademark of Deciso B.V. This project is not
  affiliated with or supported by Deciso or the OPNsense project.

## Alternatives

- Official interactive importer: <https://docs.opnsense.org/manual/install.html>
- Official image build system (root + FreeBSD): <https://github.com/opnsense/tools>
- Configuration automation after install: Ansible collections / OPNsense REST API

## License

BSD-2-Clause. See [LICENSE](LICENSE).
