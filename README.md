# kindling

<table align="right"><tr><td>
<img src="assets/kindling.jpg" width="380" alt="Kindling starting a small fire">
<br><sub>Photo: Billy Hathorn, CC BY 3.0, via
<a href="https://commons.wikimedia.org/wiki/File:Kindling_for_starting_a_campfire_IMG_2454.JPG">Wikimedia Commons</a>.</sub>
</td></tr></table>

Build a USB stick that installs OPNsense and sets it up by itself.

## What it does

OPNsense is a free firewall and router system. You install it on a small PC and
it becomes the box your network goes through. The normal installer asks a lot of
questions on a monitor and keyboard; this tool answers them for you.

1. You write your settings in a small text file.
2. You build a USB stick that carries those settings.
3. You boot the firewall PC from the stick. It copies itself onto the PC's disk,
   applies the settings, and switches off.
4. You unplug the stick and start the PC normally. OPNsense is ready.

No Linux skills are needed, and the only command you type is the one that builds
the stick.

Unofficial and experimental: it changes a downloaded OPNsense image, so the
finished stick is not byte-identical to OPNsense's official download. That is
expected.

The result is a normal, unhardened OPNsense box. Read
[Before you plug it in](#before-you-plug-it-in) before putting it on a network.

## What you need

- A normal PC or laptop to build the stick (Windows, Linux or macOS)
- Python 3.9 or newer, nothing else
- The OPNsense installer image, from <https://opnsense.org/download/> — choose
  **vga** and **amd64**. The other kinds (nano, ZFS, serial) don't work with
  this tool.
- A USB stick of 4 GB or more. Everything on it will be erased.
- A program to write the image: Rufus or balenaEtcher on Windows, or the `dd`
  command on Linux and macOS

## Step 1: get the files

On GitHub, click **Code → Download ZIP**, then unzip the download (right-click →
Extract All). If you use git, `git clone` works too.

Download the OPNsense image too. It arrives as a `.bz2` file. That is one big
compressed file, not something you open by double-clicking.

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

Usually you only change the `lan` line: pick the address your firewall should
have on your own network. `192.168.77.1` is a safe default if you don't care.
Save the file when you're done.

Leave `"wan": {"mode": "dhcp"}` alone unless your internet provider gave you a
fixed address. Leave `"target_disk": "auto"` alone unless the PC has more than
one disk. Every setting is explained in
[Settings reference](#settings-reference).

## Step 3: build the installer image

This is the only command you type. It does not change anything outside the
folder you unzipped.

### On Windows

1. Install Python from <https://www.python.org/downloads/windows/>. In the
   installer, tick **Add python.exe to PATH** before clicking Install.
2. Press the Windows key, type `cmd`, press Enter. A black Command Prompt window
   opens. Type `python --version` and press Enter. You should see something like
   `Python 3.12.4`. If you see an error instead, Python did not install properly
   — reinstall it and make sure the PATH box was ticked.
3. Windows cannot open the `.bz2` file by itself. Install 7-Zip from
   <https://7-zip.org/>, then right-click the OPNsense file and choose
   **7-Zip → Extract Here**. You get a `.img` file.
4. Move that `.img` file into the folder you unzipped in step 1.
5. In that folder, click the address bar at the top of the window, type `cmd`
   and press Enter. A Command Prompt opens already in the right folder.
6. Type this, using the real image filename:

    ```
    python build\make_installer.py --base OPNsense-26.7-vga-amd64.img --output installer.img
    ```

   It takes a few seconds. The last line starts with `[installer] output:` and
   names the new file, `installer.img`.

### On Linux or macOS

1. Unpack the image: `bunzip2 OPNsense-26.7-vga-amd64.img.bz2`
2. Build the installer:

    ```sh
    python3 build/make_installer.py --base OPNsense-26.7-vga-amd64.img --output installer.img
    ```

Neither platform touches the original image; the tool writes a new file.

## Step 4: write the stick

This step erases the stick and turns it into a copy of `installer.img`. Copying
the file onto a normal stick does not work — it has to be written as a disk
image.

### On Windows

Install <https://rufus.ie/> (easy) or <https://etcher.balena.io/>. Plug in the
stick, pick `installer.img`, pick the stick, click Start or Flash, and confirm
the warning.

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

Plug the stick into the firewall PC and switch it on. Right at the start, the
screen shows a key to press for a **boot menu** — usually F12, F11, F10 or Esc.
Press it and choose the USB stick. (If the PC starts its usual system instead,
switch it off and try again; see [Troubleshooting](TROUBLESHOOTING.md).)

The installer prints progress, then the PC switches itself off. Unplug the stick
and switch the PC on normally. OPNsense starts with your settings.

Open a web browser on a computer connected to the LAN side and go to
`https://` plus the LAN address you chose, for example `https://192.168.77.1`.
The login is on the screen in front of you.

## Settings reference

Everything is optional except the LAN address.

| setting | what it means |
|---|---|
| `target_disk` | Which disk to install onto, like `"ada0"`. Leave `"auto"` unless the PC has more than one disk. |
| `interfaces` | Only needed when the automatic port choice is wrong. Names the WAN and LAN ports. |
| `wan` | The internet side. `"dhcp"` means "ask the provider"; `"static"` means a fixed address with `ip`, `subnet` and `gateway`. |
| `lan` | The network side: the firewall's own address, the subnet size, and the range of addresses it hands out. |
| `system` | Hostname (the box's name) and domain. |
| `ssh_pubkey` | Optional. Lets you log in over SSH instead of the console. |
| `root_password_hash` | Optional bcrypt hash (`$2y$` or `$2b$`) for the root password, so the box isn't left on the stock `opnsense` login. `tools/hash-password.py` prints one. |
| `shutdown` | `"halt"` (switch off, the default) or `"reboot"` when the install finishes. |

If the disk is too small (under about 3 GB) it stops before writing anything. If
it finds more than one empty disk, it stops and asks you to name one.

To make a `root_password_hash`, run the helper on the machine that builds the
stick (it asks for the password twice and prints the hash):

```sh
python -m pip install bcrypt
python tools/hash-password.py
```

On Linux or macOS you can use `htpasswd` instead, if it is installed:

```sh
htpasswd -bnBC 10 "" 'your password' | tr -d ':\n'
```

## Which port is which

**WAN** is the port that goes to the internet — usually the built-in network
socket on the motherboard. **LAN** is the port your own devices plug into — on a
mini PC that is normally the USB network adapter.

With one built-in port and one USB adapter there's nothing to do; the tool
picks that way round automatically. With two or more ports on the board and no
USB adapter, the first port (lowest number) becomes WAN and the next one becomes
LAN — `igc0` and `igc1`, for example. If you have a different layout, the
installer prints the ports it found:

```
apply-deploy: auto interfaces wan=re0 lan=ue0
```

The names are short: `re0`, `igc0`, `em0` are ports on the board, `ue0` or
`axge0` are USB adapters. To override the choice, name the two ports in the
settings file:

```json
"interfaces": {"wan": "igc3", "lan": "igc0"}
```

Only WAN and LAN are set here. Any extra ports are configured later in the web
interface, once the box is running.

To see the names before building the image, boot a stock OPNsense stick, log in
as `installer`, and run `ifconfig -l`. That lists the port names.

Only name ports the machine actually has. If the settings mention a port that
isn't there, OPNsense forgets WAN and LAN on first boot and you end up with the
wrong assignment.

## Words you will see

- **image** — a single file that contains a whole disk, stick included.
- **flash / write** — copying an image onto a USB stick so the stick behaves
  like a disk.
- **boot menu** — the screen at power-on where you pick what to start from.
- **WAN** — the internet side of the firewall.
- **LAN** — your own network side.
- **DHCP** — how devices get addresses automatically.
- **subnet** — how many addresses are in your network. `24` is the usual home
  choice.
- **EFI partition** — a small hidden partition the installer uses to carry its
  scripts. You never touch it by hand.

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

## AI disclosure

AI note: I didn't write a line of code—I was too busy engineering the workflow
and arguing with the LLM. Tested on a mini-PC and Proxmox.

## Credits

OPNsense is a registered trademark of Deciso B.V. FreeBSD is a registered
trademark of The FreeBSD Foundation. This project isn't affiliated with, endorsed
by, or supported by either of them; the names are used only to say what the tool
works with. It doesn't ship or redistribute any OPNsense or FreeBSD code, only
the small helpers in this repository.

## License

MIT, see [LICENSE](LICENSE).
