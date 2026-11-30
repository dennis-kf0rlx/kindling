# opnsense-json-installer

A bootable OPNsense installer that configures itself. Drop in a small JSON
profile, boot it on the target machine, and it copies itself onto the disk,
applies the profile and powers off. No second USB stick, no key presses, no
clicking through the installer menu.

It's experimental and unofficial. The tool modifies a stock OPNsense image, so
the result no longer matches the published checksums. Verify your download
before building anything.

## Why

OPNsense's supported way to preload a config is the
[importer](https://docs.opnsense.org/manual/install.html#opnsense-importer): put
an unencrypted `config.xml` on a second FAT32 stick, boot the installer, press a
key and type the device name. That's fine for one box. It gets tedious when
you're rolling out a batch of firewalls or rebuilding lab VMs, and you still
have to assign interfaces by hand afterwards.

This does the same job with one stick and no interaction.

## Requirements

- Python 3.9+ and `mtools` on the machine that builds the image
- a stock OPNsense **vga** image (nano, ZFS and serial images aren't supported)
- root only at the end, when you write the finished image to the USB drive

## Build and flash

```sh
python3 build/make_installer.py --base usb-base.img --output usb-installer.img
sudo dd if=usb-installer.img of=/dev/sdX bs=4M conv=fsync status=progress
```

`--dry-run` reports what would be changed without writing anything.
`--verify-only` checks that an image already carries the current assets.
`--deploy profile.json` builds with a different profile. The builder also
writes a `.json` manifest next to the output with the checksums.

## The profile

`assets/deploy.schema.json` describes every field. The default profile is set up
for a 4-port Intel I226-V board:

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

`target_disk: auto` takes the only non-root, non-CD disk it finds. If there's
more than one candidate it stops and tells you to name the disk, rather than
guessing and wiping the wrong thing.

Interface names have to match hardware that's actually there. `wan` and `lan`
are required and the installer fails if they're missing. Optional interfaces
that aren't plugged in are skipped, because OPNsense runs its interface
assignment wizard on first boot if the config mentions hardware it can't find,
and that quietly renames WAN and LAN.

The installer won't write to a disk smaller than the source image. For 26.7
that's about 2.65 GB, so use 4 GB or more; 8–16 GB is comfortable.

The SSH key ends up base64-encoded in `config.xml` and root login is enabled so
the key works on the very first boot. Remember that `deploy.json` sits in clear
text on the FAT partition of the stick, so use a throwaway key and replace it
after the install.

## What's been tested

Proxmox VE 9.2.2 with OPNsense 26.7, two virtio NICs, an 8 GB blank target.
Install takes about 50 seconds, the target boots, the GUI answers on the LAN
address from the profile, and SSH key login works. Details and the exact
profiles are in [VERSIONS.md](VERSIONS.md) and `test/`.

## Security and legal

Patching an image invalidates its signature. Check the stock image before you
build and keep the checksums the builder prints. The payload is readable by
anyone with the stick.

OPNsense is a registered trademark of Deciso B.V. This project isn't affiliated
with or supported by Deciso or the OPNsense project.

## Alternatives

- The official interactive importer:
  <https://docs.opnsense.org/manual/install.html>
- The official image build system (needs root and a FreeBSD host):
  <https://github.com/opnsense/tools>
- Configuring after the fact with Ansible or the OPNsense REST API

## License

BSD-2-Clause, see [LICENSE](LICENSE).
