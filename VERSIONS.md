# Tested

| OPNsense | target | result |
|---|---|---|
| 26.7 vga (UFS) | Proxmox VE 9.2.2, QEMU virtio-scsi, 8 GB blank disk, two virtio NICs | works |
| 26.7 vga (UFS) | mini PC, internal SATA disk | works |

What "works" means here: the installer clones in about 50 seconds, the target
boots, the LAN GUI answers on the address from the profile, the SSH key from the
profile logs in on the first boot, and the installer is gone from the installed
system.

## Reproducing

```sh
sha256sum usb-base.img
python3 build/make_installer.py --base usb-base.img --output usb-installer.img \
    --deploy test/fixtures/deploy-vm-test.json
```

`test/README.md` has the full VM walkthrough.

Automatic port selection was checked on a two-NIC OPNsense VM: with no
`interfaces` in the profile it picked `wan=vtnet0 lan=vtnet1` and the installed
system kept that mapping after reboot.

## Known issues

- **VM boot order.** If the installer disk and the target disk are both attached,
  SeaBIOS can fall back to the installer and run the clone again. Remove the
  installer disk from the VM before booting the target. On real hardware you
  just unplug the stick.
- **Interface names.** The profile has to name devices that exist. See the
  interface section in [TROUBLESHOOTING.md](TROUBLESHOOTING.md).
