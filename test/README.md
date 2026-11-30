# Test harness

## Unit tests

```sh
python3 -m venv .venv && .venv/bin/pip install pytest
.venv/bin/python -m pytest -q test
```

`test_ufs2.py` covers the GPT/UFS2 reader with a synthetic GPT and, when
`build/usb-base.img` exists, the real image lookup and builder dry-run.

## VM smoke test (Proxmox VE or QEMU)

Profile: `fixtures/deploy-vm-test.json` — two virtio NICs (`vtnet0` WAN static,
`vtnet1` LAN 192.168.10.242), hostname `opnsense-test`, key-only root SSH.

1. Build the installer from a stock image:
   `python3 build/make_installer.py --base build/usb-base.img --output build/usb-test.img --deploy test/fixtures/deploy-vm-test.json`
2. Import it as the VM's first disk, add a blank 8 GB disk as the second.
3. Boot: the installer clones the first disk to the second and powers off
   (~50 s). Console log ends with `install: done on …; powering off`.
4. Detach the installer disk, boot the target (do not leave both attached —
   SeaBIOS can fall back to the installer and re-run the clone).
5. Verify:
   - `https://192.168.10.242` returns 200 (`root` / `opnsense`)
   - `ssh -i <key> root@192.168.10.242` works
   - `cat /var/log/deploy.log` shows the clone plus the applied wan/lan/hostname
   - `ls /usr/local/etc/rc.syshook.d/early/` has no `10-install`
   - `/conf/config.xml` keeps the profile mapping after a reboot

Expected quirk: OPNsense runs its interface assignment wizard if the profile
references a device that is absent, which rewrites WAN/LAN. The installer skips
absent `opt*` devices and fails on a missing `wan`/`lan`.
