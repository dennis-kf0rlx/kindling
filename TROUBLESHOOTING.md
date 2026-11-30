# Troubleshooting

Start with the obvious, because it is the usual cause: did the last command
finish with a line that starts with `[installer] output:`? Did the USB stick
really get written by Rufus/balenaEtcher/dd, and not just copied? Did the PC
actually boot from the stick (the OPNsense installer screen, not your normal
system)?

The installer keeps a log on the installed box at `/var/log/deploy.log`. It has
the same lines that scrolled past on the screen.

## Building the stick

**`python` is not recognized**
Python is not on the PATH. Reinstall it from
<https://www.python.org/downloads/windows/> and tick **Add python.exe to PATH**
during setup. On Linux or macOS, try `python3` instead of `python`.

**Windows says it cannot open the `.bz2` file**
Windows has no built-in support for that format. Install 7-Zip from
<https://7-zip.org/>, right-click the file and choose **7-Zip → Extract Here**.
You should end up with a file ending in `.img`.

**`missing base image: …`**
The name in `--base` does not match the file in the folder. Either the file is
still the `.bz2` download, or the path is wrong. Check with `dir` (Windows) or
`ls` (Linux, macOS).

**`no UFS2 superblock` or `no UFS2 filesystem found`**
The file is not the right kind of OPNsense image. Use the **vga**, **amd64**
download. Nano, ZFS and serial images don't work with this tool. Also make sure
the file was really unpacked, not just renamed.

**`multiple UFS2 partitions`**
The image is unusual and the tool refuses to guess. Use a fresh, unmodified
**vga** image from the OPNsense download page.

**`replacement is N bytes but the on-disk file is only M bytes`**
A new OPNsense release changed one of the small scripts the tool patches. This
is not something you can fix locally; report it with the OPNsense version in the
project's issue tracker.

**`EFI partition is full`**
The image was already modified by something else. Use a fresh download.

## Installing

**The PC starts its normal system instead of the installer**
The boot menu is usually **F12**, **F11**, **F10** or **Esc**, pressed right
after switching on. If that does not work, look for a "boot from USB" setting in
the PC's setup screen, try another USB port, or disable "fast boot". In a virtual
machine, make sure the CD/USB order puts the stick first.

**`stage2: no ESP found`**
The stick is not the image that was built. Write `installer.img` to the stick
with Rufus/balenaEtcher/`dd` again — not by copying the file onto a formatted
stick.

**`stage2: mount failed`**
The stick is damaged or was written incompletely. Write it again, ideally a
different stick.

**`no target disk found` or `multiple candidate disks`**
The PC has no obvious empty disk, or it has more than one. Open `deploy.json`
and set `"target_disk"` to the disk shown on the screen, for example `"ada0"`.

**`target … is … bytes, need at least …`**
The disk is too small. Use 4 GB or more.

**`apply-deploy.py failed` or `patched config.xml does not parse`**
A setting in `deploy.json` is wrong (a typo, a bad address, a port name that
does not exist). Fix the file, rebuild the stick, and try again. The console
line above the error names the setting.

**`cannot mount the target`**
The copy onto the disk failed. The disk may be faulty or too small. Try another
disk.

## After install

**The box switches itself off when it is done — is that right?**
Yes, that is the normal finish. Unplug the stick and switch the PC on again.

**No web page at `https://<LAN address>`**
Wait a couple of minutes on the first boot; then check the network cable is in
the LAN port (not WAN), and that the computer you browse from is in the same
address range as the LAN setting. The console screen on the firewall shows its
current address.

**The console says `Default interfaces not found -- Running interface
assignment`**
`deploy.json` names a port that this machine does not have, so OPNsense is
re-picking WAN and LAN itself. Remove the `"interfaces"` line (the tool then
picks built-in port for WAN and USB adapter for LAN), or name only ports that
exist, and rebuild the stick.

**SSH key does not work**
Confirm the profile had `ssh_pubkey`, and that you are connecting to the LAN
address, not WAN. SSH is only enabled on the LAN side by design.

**In a virtual machine, the installer runs again on the installed disk**
The installer disk is still attached and first in the boot order. Detach it (or
remove it from the VM) and start the VM again.
