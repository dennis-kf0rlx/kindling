# Troubleshooting

## Builder

- `no UFS2 superblock` / `no UFS2 filesystem found`
  The image is not a vga UFS image (nano, ZFS or serial images are unsupported)
  or is not a GPT image at all.
- `replacement is N bytes but the on-disk file is only M bytes`
  The stock script is smaller than the stage-2 loader. This happens when a new
  OPNsense release ships a shorter script; report it with the image version.
- `multiple UFS2 partitions`
  Refuse-by-default: the builder will not guess. Use a clean single-root image.
- `EFI partition is full`
  The payload is about 20 KB and the partition normally has 32 MB free, so this
  only happens on a heavily modified image.

## Installer (console output)

- `stage2: no ESP found`
  The EFI partition could not be found via `glabel`/`fstyp`. Check the stick was
  written with the whole image (not a partition) and the GPT is intact.
- `stage2: mount failed`
  The EFI partition is not FAT or is damaged. Rewrite the image.
- `no target disk found` / `multiple candidate disks`
  Set `"target_disk": "ada0"` (or the correct disk) in `deploy.json`; the
  installer refuses to guess between multiple disks.
- `target … is N bytes, need at least M`
  The disk is smaller than the source extent; use ≥ 4 GB (see README).
- `apply-deploy.py failed` / `patched config.xml does not parse`
  The profile is invalid or the cloned config is corrupt. The script stops
  *before* halting so you can read the console.
- `cannot mount the target`
  The clone failed (short disk, read errors). Replace the disk or the stick.

## Interfaces were reassigned at first boot

Symptom: the console shows `Default interfaces not found -- Running interface
assignment option`, LAN/WAN end up on different NICs than `deploy.json`, and WAN
falls back to DHCP.

Cause: OPNsense's `is_interface_mismatch()` triggers the assignment wizard when
any configured interface references a device that is not present (for example a
profile that names `igc3` on a board without that port).

Fix: leave `interfaces` out and let the installer pick (built-in port becomes
WAN, USB adapter becomes LAN), or name only ports that exist. The installer
stops with an error if WAN or LAN is missing.

## After install

- GUI/SSH unreachable: check `var/log/deploy.log` on the target, the interface
  names in the profile, and that the target booted (in VMs, see VERSIONS.md
  about boot fallback).
- SSH key rejected: confirm `<ssh><permitrootlogin>1</permitrootlogin>` is
  present; the profile sets it, but a hand-edited config may not.
