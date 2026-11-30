# kindling

![Kindling starting a small fire](assets/kindling.jpg)

*Photo: Billy Hathorn, CC BY 3.0, via [Wikimedia Commons](https://commons.wikimedia.org/wiki/File:Kindling_for_starting_a_campfire_IMG_2454.JPG).*

Build a USB stick that installs OPNsense and sets it up by itself.

You put your settings in a small text file, make the stick, boot the target
machine from it, and walk away. The stick copies itself onto the machine's disk,
applies your settings, and switches off.

Unofficial and experimental. It changes a stock OPNsense image, so the finished
stick no longer matches OPNsense's published checksums. Check your download
first.

The result is a normal, unhardened OPNsense box. Read
[Before you plug it in](#before-you-plug-it-in) before putting it on a network.

## What you need

- Python 3.9 or newer. Nothing else. On Windows install it from
  <https://www.python.org/downloads/windows/> and tick "Add python.exe to PATH".
- A stock OPNsense **vga** USB image from <https://opnsense.org/download/>.
  Pick `vga`, `amd64`, then unpack the `.bz2` file to get the `.img`. Nano, ZFS
  and serial images aren't supported.
- Something to write the image to a USB stick: `dd` on Linux or macOS,
  <https://rufus.ie/> or <https://etcher.balena.io/> on Windows.

Windows users don't need WSL or extra packages.

## How to use it

**1. Open the settings file**

Edit `assets/deploy.json`. It's plain text and looks like this:

```json
{
  "target_disk": "auto",
  "wan": {"mode": "dhcp"},
  "lan": {"ip": "192.168.77.1", "subnet": 24,
          "dhcp_start": "192.168.77.100", "dhcp_end": "192.168.77.199"},
  "system": {"hostname": "opnsense", "domain": "internal"}
}
```

You don't have to name the network ports. Most small firewalls are one port on
the motherboard plus one USB network adapter. The installer uses the built-in
port for WAN and the USB adapter for LAN, which is the way round almost everyone
wants it.

**2. Make the installer image**

```sh
python3 build/make_installer.py --base OPNsense-26.7-vga-amd64.img \
    --output installer.img
```

On Windows the command is the same, in Command Prompt (`python` instead of
`python3` if you like).

It leaves your original image alone.

**3. Write it to a USB stick**

On Linux or macOS:

```sh
sudo dd if=installer.img of=/dev/sdX bs=4M conv=fsync status=progress
```

On Windows, use Rufus or balenaEtcher: pick the `installer.img` file, pick the
stick, write. Don't copy the file onto a formatted stick, it has to be written
as an image.

Use a stick of 4 GB or more. `/dev/sdX` is the stick, not your computer's disk.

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
| `interfaces` | Only needed when the automatic choice is wrong. Names WAN and LAN. |
| `wan` | `"dhcp"`, or `"static"` with an `ip`, `subnet` and `gateway`. |
| `lan` | The LAN address, subnet, and the DHCP range to hand out. |
| `system` | Hostname and domain. |
| `ssh_pubkey` | Optional line that lets you log in over SSH instead of the console. |
| `shutdown` | `"halt"` (default) or `"reboot"` when the install finishes. |

If the disk is too small (under about 3 GB) it stops before writing anything.
If it finds more than one empty disk, it stops and asks you to name one.

## Which port is which

With one built-in port and one USB adapter there's nothing to do. The built-in
port becomes WAN, the USB adapter becomes LAN.

If you have a different layout, the installer prints the ports it found when it
runs, for example:

```
apply-deploy: auto interfaces wan=re0 lan=ue0
```

The names are short: `re0`, `igc0`, `em0` for ports on the board, `ue0` or
`axge0` for USB adapters. To override the choice, name the two ports in the
settings file:

```json
"interfaces": {"wan": "igc3", "lan": "igc0"}
```

Only WAN and LAN are set here. Any extra ports are configured later in the web
interface, once the box is running.

If you want to see the names before building the image, boot a stock OPNsense
stick, log in as `installer`, and run `ifconfig -l`. The output is the list of
port names.

Only name ports the machine actually has. If the settings mention a port that
isn't there, OPNsense rewrites WAN and LAN on first boot and you end up with the
wrong assignment.

## Good to know

- When testing in a virtual machine, take the installer disk out of the VM before
  you boot the installed system. Otherwise the VM may start the installer again.
- The settings file sits in the open on the stick, so don't put passwords or
  permanent keys in it.

## Before you plug it in

The installed box is a stock OPNsense with your addresses filled in. It is not
hardened. Out of the box it behaves like a store-bought router:

- everything on the LAN can reach everything, including the internet
- the WAN side is closed, with only OPNsense's default rules
- no IDS, VPN, proxy or other services are set up
- the web interface answers on the LAN address, port 443
- the login is whatever the source image had; on a stock OPNsense image that is
  `root` with the password `opnsense`, and a customised image keeps its own

If your profile turned on SSH, it listens on the LAN only, with root login and
your key. Turn it off once you're done.

None of that is unusual for a fresh OPNsense install, but it isn't a hardened
appliance either. Before you trust it with a real network:

1. Log in, change the root password, and make your own admin user.
2. Read the firewall rules. The default rule lets all LAN traffic out.
3. Update OPNsense.
4. Enable only the services you actually use.
5. Check the WAN side is closed from the outside.
6. Turn SSH off if you don't need it.

Security and operation of the finished firewall are your responsibility. This
tool only writes the addresses and login key from your profile; it doesn't
harden anything for you.

## Tested

OPNsense 26.7 on a small PC and in a Proxmox virtual machine. Notes in
[VERSIONS.md](VERSIONS.md).

## If something goes wrong

See [TROUBLESHOOTING.md](TROUBLESHOOTING.md).

## Alternatives

The official way is to put a `config.xml` on a second USB stick and use
OPNsense's importer. It's interactive, but it's supported:
<https://docs.opnsense.org/manual/install.html>

## Credits

OPNsense is a registered trademark of Deciso B.V. FreeBSD is a registered
trademark of The FreeBSD Foundation. This project isn't affiliated with, endorsed
by, or supported by either of them; the names are used only to say what the tool
works with. It doesn't ship or redistribute any OPNsense or FreeBSD code, only
the small helpers in this repository.

## License

MIT, see [LICENSE](LICENSE).
