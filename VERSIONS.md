# Tested images and results

| OPNsense | image | target | result | notes |
|---|---|---|---|---|
| 26.7 | `vga` UFS, amd64 | Proxmox VE 9.2.2 VM (virtio-scsi, 8 GB target) | pass | clone ~50 s; target boots; LAN GUI 200; SSH key login OK after `permitrootlogin` |
| 26.7 | `vga` UFS, amd64 | P6 laptop bare metal (internal `ada0`) | pass (earlier run) | see OPNsense-HANDOFF.md in the parent workspace |

Reproduce:

```sh
sha256sum usb-base.img            # record the stock image hash
python3 build/make_installer.py --base usb-base.img --output usb-installer.img
# boot, then verify: GUI reachable, hostname/LAN from deploy.json, no re-install
```

## Known behaviours

- **VM boot order:** with both the installer disk and the target attached,
  SeaBIOS may fall back to the installer disk and re-run the clone. Detach the
  installer disk (or remove it from the boot order) before booting the target.
  Real hardware does not have this ambiguity.
- **Re-install protection:** the target is cleaned (hooks, `rc.local`,
  `/root/install-to-disk.sh`, EFI payload) and gets `/root/.install-done`, so
  it cannot re-enter the installer.
