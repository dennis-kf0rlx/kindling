# opnsense-json-installer

Build a USB stick that installs OPNsense and sets it up by itself.

You put your settings in a small text file, make the stick, boot the target
machine from it, and walk away. The stick copies itself onto the machine's disk,
applies your settings, and switches off.

Unofficial and experimental. It changes a stock OPNsense image, so the finished
stick no longer matches OPNsense's published checksums. Check your download
first.

## How to use it

**1. Open the settings file**

Edit `assets/deploy.json`. It's plain text and looks like this:

```json
{
  "target_disk": "auto",
  "interfaces": {"wan": "igc0", "lan": "igc1"},
  "wan": {"mode": "dhcp"},
  "lan": {"ip": "192.168.77.1", "subnet": 24,
          "dhcp_start": "192.168.77.100", "dhcp_end": "192.168.77.199"},
  "system": {"hostname": "opnsense", "domain": "internal"}
}
```

The `interfaces` names need to be the ones your hardware uses. If you don't know
them yet, boot a stock OPNsense stick once and look at the console output.

**2. Make the installer image**

```sh
python3 build/make_installer.py --base OPNsense-26.7-vga-amd64.img \
    --output installer.img
```

This needs Python 3 and `mtools`. It leaves your original image alone.

**3. Write it to a USB stick**

```sh
sudo dd if=installer.img of=/dev/sdX bs=4M conv=fsync status=progress
```

Use 4 GB or more. `/dev/sdX` is the stick, not your computer's disk.

**4. Boot the target machine from the stick**

It prints progress to the screen, then switches itself off. That's it.

**5. Unplug the stick and start the machine normally**

OPNsense comes up with the settings you wrote. The web interface is at the LAN
address on port 443.

## The settings file

Everything is optional except the LAN address.

| setting | what it means |
|---|---|
| `target_disk` | Which disk to install onto, like `"ada0"`. Leave `"auto"` if there's only one. |
| `interfaces` | Which network port is WAN, LAN, and any optional ports. |
| `wan` | `"dhcp"`, or `"static"` with an `ip`, `subnet` and `gateway`. |
| `lan` | The LAN address, subnet, and the DHCP range to hand out. |
| `system` | Hostname and domain. |
| `ssh_pubkey` | Optional line that lets you log in over SSH instead of the console. |
| `shutdown` | `"halt"` (default) or `"reboot"` when the install finishes. |

If the disk is too small (under about 3 GB) it stops before writing anything.
If it finds more than one empty disk, it stops and asks you to name one.

## Good to know

- If the settings mention a network port the machine doesn't have, OPNsense will
  shuffle WAN and LAN on first boot. Keep the names honest.
- When testing in a virtual machine, take the installer disk out of the VM before
  you boot the installed system. Otherwise the VM may start the installer again.
- The settings file sits in the open on the stick, so don't put passwords or
  permanent keys in it.

## Tested

OPNsense 26.7 on a small PC and in a Proxmox virtual machine. Notes in
[VERSIONS.md](VERSIONS.md).

## If something goes wrong

See [TROUBLESHOOTING.md](TROUBLESHOOTING.md).

## Alternatives

The official way is to put a `config.xml` on a second USB stick and use
OPNsense's importer. It's interactive, but it's supported:
<https://docs.opnsense.org/manual/install.html>

OPNsense is a trademark of Deciso B.V. This project isn't affiliated with or
supported by them.

## License

BSD-2-Clause, see [LICENSE](LICENSE).
