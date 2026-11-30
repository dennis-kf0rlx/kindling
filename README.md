# kindling

<table align="right"><tr><td>
<img src="assets/kindling.jpg" width="380" alt="Kindling starting a small fire">
<br><sub>Photo: Billy Hathorn, CC BY 3.0, via
<a href="https://commons.wikimedia.org/wiki/File:Kindling_for_starting_a_campfire_IMG_2454.JPG">Wikimedia Commons</a>.</sub>
</td></tr></table>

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

- Python 3.9 or newer, nothing else
- A stock OPNsense **vga** USB image from <https://opnsense.org/download/>: pick
  `vga` and `amd64`. Nano, ZFS and serial images aren't supported.
- A USB stick of 4 GB or more
- Something to write the image with: Rufus or balenaEtcher on Windows, `dd` on
  Linux or macOS

## Step 1: get the files

Download this repository from GitHub with **Code → Download ZIP**, then unzip it
(right-click → Extract All). If you have git, `git clone` works too.

Download the OPNsense image as well. It arrives as a `.bz2` file, which is a
compressed disk image.

## Step 2: write your settings

Open `assets/deploy.json` in Notepad (Windows) or any text editor. It looks like
this:

```json
{
  "target_disk": "auto",
  "wan": {"mode": "dhcp"},
  "lan": {"ip": "192.168.77.1", "subnet": 24,
          "dhcp_start": "192.168.77.100", "dhcp_end": "192.168.77.199"},
  "system": {"hostname": "opnsense", "domain": "internal"}
}
```

Change the LAN address and range to suit your network, then save the file. You
don't need to name the network ports: with one built-in port and one USB
adapter, the built-in port is used for WAN and the USB adapter for LAN. Every
setting is explained in [Settings reference](#settings-reference).

## Step 3: build the installer image

### On Windows

1. Install Python from <https://www.python.org/downloads/windows/>. In the
   installer, tick **Add python.exe to PATH** before clicking Install.
2. Press the Windows key, type `cmd` and open **Command Prompt**. Type
   `python --version` and press Enter. You should see something like
   `Python 3.12.4`.
3. Windows can't open a `.bz2` file by itself. Install 7-Zip from
   <https://7-zip.org/>, then right-click the OPNsense `.bz2` file and choose
   **7-Zip → Extract Here**. You get a `.img` file.
4. Move that `.img` into the folder where you unzipped this repository.
5. Open File Explorer in that folder, click the address bar at the top, type
   `cmd` and press Enter. The Command Prompt opens in the right folder.
6. Run this, using the real image filename:

    ```
    python build\make_installer.py --base OPNsense-26.7-vga-amd64.img --output installer.img
    ```

   It takes a few seconds. The last line starts with `[installer] output:` and
   names your new `installer.img`.

### On Linux or macOS

1. Unpack the image: `bunzip2 OPNsense-26.7-vga-amd64.img.bz2`
2. Build the installer:

    ```sh
    python3 build/make_installer.py --base OPNsense-26.7-vga-amd64.img --output installer.img
    ```

Neither platform touches the original image; the tool writes a new file.

## Step 4: write the stick

Copying the file onto a formatted stick doesn't work. It has to be written as a
disk image.

### On Windows

Install <https://rufus.ie/> or <https://etcher.balena.io/>. Plug in the stick,
pick `installer.img`, pick the stick, click Start/Flash and confirm. Everything
already on the stick is erased.

### On Linux

```sh
lsblk                     # find the stick, e.g. /dev/sdb
sudo dd if=installer.img of=/dev/sdb bs=4M conv=fsync status=progress
```

Check the device name twice: `/dev/sdb` is the stick, not your computer's disk.

### On macOS

```sh
diskutil list             # find the stick, e.g. disk4
sudo dd if=installer.img of=/dev/rdisk4 bs=4m
```

## Step 5: install

Boot the target machine from the stick. The boot menu is usually F12, F11 or Esc
during power-on. The installer prints progress and then switches the machine
off.

Unplug the stick and start the machine normally. OPNsense comes up with your
settings; the web interface is at the LAN address on port 443.

## Settings reference

Everything is optional except the LAN address.

| setting | what it means |
|---|---|
| `target_disk` | Which disk to install onto, like `"ada0"`. Leave `"auto"` if there's only one. |
| `interfaces` | Only needed when the automatic choice is wrong. Names WAN and LAN. |
| `wan` | `"dhcp"`, or `"static"` with an `ip`, `subnet` and `gateway`. |
| `lan` | The LAN address, subnet, and the DHCP range to hand out. |
| `system` | Hostname and domain. |
| `ssh_pubkey` | Optional line that lets you log in over SSH instead of the console. |
| `root_password_hash` | Optional bcrypt hash (`$2y$10$...`) for the root password, so the box isn't left on the stock `opnsense` login. |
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
