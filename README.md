# opnsense-json-installer

Build a JSON-driven OPNsense USB installer **without root, without mounting UFS,
and without QEMU**. It works by replacing two small shell scripts *in place*
inside the UFS rootfs (same byte length) and putting the real install logic on
the FAT EFI partition.

## The trick

An OPNsense `vga-amd64.img` boots `/usr/local/etc/rc.syshook.d/early/10-install`,
which execs `/root/install-to-disk.sh`. Both are plain shell scripts in the UFS
rootfs, so they cannot normally be edited on Linux without a UFS driver and root.

But a UFS file can be overwritten in place as long as the replacement is exactly
the same length: the inode size, block pointers and directory entry stay
untouched. This project relies on those two fixed sizes:

| path | size |
|---|---|
| `/root/install-to-disk.sh` | 1190 bytes |
| `/usr/local/etc/rc.syshook.d/early/10-install` | 85 bytes |

The 1190-byte replacement is a *stage-2 loader*: it finds the EFI partition
(`glabel` -> `fstyp`), mounts it, and execs `install.sh` from it. The 85-byte
replacement unconditionally calls the stage-2 loader (the stock hook has an
`/root/.install-done` guard).

The real payload lives on the FAT EFI partition, which is writable from any OS:

- `install.sh` — clones the live disk to the detected target, grows the target
  filesystem, mounts it and applies the deployment profile.
- `apply-deploy.py` — patches `config.xml` from `deploy.json` (interfaces, WAN/LAN,
  DHCP ranges, hostname/domain, LAN-only SSH with root login, base64
  `authorizedkeys`).
- `deploy.json` — the deployment profile (defaults to the 4-port Intel I226-V
  layout `igc0..igc3`).

## Usage

Requirements: `python3`, `mtools`, and a stock OPNsense USB image
(`usb-base.img`). No root is needed to build; root is only needed to write the
image to the physical stick.

```sh
python3 build/make_installer.py --base usb-base.img --output usb-installer.img
sudo dd if=usb-installer.img of=/dev/sdX bs=4M conv=fsync status=progress
```

Boot the stick on the target machine. It clones itself to the first non-root
disk, applies `deploy.json`, removes itself from the target and powers off.
The next boot is the installed system.

## deploy.json

```json
{
  "target_disk": "auto",
  "interfaces": {"wan": "igc0", "lan": "igc1", "opt1": "igc2", "opt2": "igc3"},
  "wan":  {"mode": "dhcp", "ip": "", "subnet": 24, "gateway": ""},
  "lan":  {"ip": "192.168.77.1", "subnet": 24,
           "dhcp_start": "192.168.77.100", "dhcp_end": "192.168.77.199"},
  "system": {"hostname": "opnsense", "domain": "internal",
             "ssh_lan": true, "ssh_pubkey": "ssh-ed25519 AAAA... user@host"}
}
```

`target_disk: auto` picks the first non-root, non-CD disk from `kern.disks`.

## Validated on Proxmox VE 9.2.2

- Imported the image as a VM disk with an 8 GB blank target disk attached.
- Installer wrote 2.65 GB to the target in ~50 s and powered the VM off.
- The target then booted OPNsense with `hostname=opnsense-test`, LAN
  `192.168.10.240`, GUI HTTP 200.
- SSH key login worked once `<ssh><permitrootlogin>1</permitrootlogin>` was set;
  `apply-deploy.py` now writes it along with `<ssh><group>admins</group>`.

Caveat: in that VM test SeaBIOS fell back to the installer disk when both disks
were attached, re-running the clone; detaching the installer disk made the
installed system boot. Real hardware does not have that ambiguity.

## Contents

- `assets/install.sh` — stage-2 installer (clone, growfs, apply, cleanup, halt)
- `assets/apply-deploy.py` — config.xml patcher
- `assets/deploy.json` — default I226-V profile
- `build/make_installer.py` — reproducible image builder
