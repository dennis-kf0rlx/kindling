#!/bin/sh
# Offline unattended OPNsense UFS installer for the live VGA image.
# Runs from an early syshook on the live media.  On the installed target the
# same hook is cloned but the writable-root guard makes it a no-op.

set -eu

CONF=/etc/opnsense-autoinstall.conf
[ -r "$CONF" ] && . "$CONF"

: "${TARGET_DISK:=auto}"
: "${SWAP_SIZE:=8G}"
: "${FINAL:=halt}"

export TERM="${TERM:-xterm}"
export nonInteractive=YES
export BSDINSTALL_KEYMAP_DONE=1
export WORKAROUND_HYBRID=1
export DISTRIBUTIONS=
: "${BSDINSTALL_TMPETC:=/tmp/bsdinstall_etc}"
: "${BSDINSTALL_TMPBOOT:=/tmp/bsdinstall_boot}"
: "${BSDINSTALL_CHROOT:=/mnt}"
export BSDINSTALL_TMPETC BSDINSTALL_TMPBOOT BSDINSTALL_CHROOT

log()
{
	echo "autoinstall: $*" > /dev/console 2>/dev/null || echo "autoinstall: $*"
	echo "autoinstall: $*" >> /tmp/autoinstall.log 2>/dev/null || true
}

die()
{
	log "FAILED: $*"
	sleep 30
	halt -p
	exit 1
}

#
# Never reinstall from the installed system.  The live VGA root is read-only;
# an installed UFS/ZFS root is writable.
#
_wt="/.autoinstall-write-test.$$"
if ( : > "$_wt" ) 2>/dev/null; then
	rm -f "$_wt"
	log "writable root: installed system, not live media; skipping"
	exit 0
fi

boot_disk()
{
	rootprov=$(mount -p | awk '$2 == "/" { print $1; exit }')
	[ -n "$rootprov" ] || return 0
	rootprov=${rootprov#/dev/}
	real=$(glabel status 2>/dev/null | awk -v l="$rootprov" -v s="${rootprov#*/}" \
	    '$1 == l || $1 == s { print $3; exit }')
	[ -n "$real" ] && rootprov="$real"
	echo "$rootprov" | sed -E 's/(p[0-9]+|s[0-9]+([a-h])?)$//'
}

BOOT_DISK=$(boot_disk)
log "live media boot disk: ${BOOT_DISK:-unknown}"

if [ "$TARGET_DISK" = "auto" ]; then
	TARGET_DISK=
	for d in $(sysctl -n kern.disks); do
		[ "$d" = "$BOOT_DISK" ] && continue
		TARGET_DISK="$d"
		break
	done
fi
[ -n "$TARGET_DISK" ] || die "no target disk other than the live media"
[ "$TARGET_DISK" != "$BOOT_DISK" ] || die "refusing to install onto the live media"
[ -e "/dev/${TARGET_DISK}" ] || die "target /dev/${TARGET_DISK} not found"
log "target disk: $TARGET_DISK"

#
# Clear leftovers from earlier OPNsense/ZFS/FreeBSD attempts.
#
kldload zfs 2>/dev/null || true
zpool destroy -f zroot 2>/dev/null || true
zpool import -f -N zroot 2>/dev/null || true
zpool destroy -f zroot 2>/dev/null || true
for p in /dev/${TARGET_DISK}p*; do
	[ -e "$p" ] || continue
	zpool labelclear -f "$p" 2>/dev/null || true
done
gpart destroy -F "$TARGET_DISK" 2>/dev/null || true

#
# UFS layout, mirroring the stock opnsense-ufs script.
#
log "partitioning and formatting $TARGET_DISK"
SIZE=$(diskinfo -v "$TARGET_DISK" | awk '/mediasize in sectors/ { print $1; exit }')
[ -n "$SIZE" ] || die "cannot determine target size"
SIZE_EFI=$((260 * 2048))
SIZE_BOOT=1024
SIZE_SWAP=$((8 * 1024 * 1024 * 2))
SIZE_ROOT=$((SIZE - SIZE_EFI - SIZE_BOOT - SIZE_SWAP))
[ "$SIZE_ROOT" -gt 1048576 ] || die "target too small"
bsdinstall scriptedpart "$TARGET_DISK" gpt { \
    260M efi, 512k freebsd-boot, ${SIZE_ROOT} freebsd-ufs /, 8G freebsd-swap \
} || die "scriptedpart failed"
gpart bootcode -b /boot/pmbr -p /boot/gptboot -i 2 "$TARGET_DISK" >/dev/null || \
    die "gpart bootcode failed"
gpart modify -i 1 -l efifs "$TARGET_DISK" >/dev/null || die "label efifs failed"
gpart modify -i 2 -l bootfs "$TARGET_DISK" >/dev/null || die "label bootfs failed"
gpart modify -i 3 -l rootfs "$TARGET_DISK" >/dev/null || die "label rootfs failed"
gpart modify -i 4 -l swapfs "$TARGET_DISK" >/dev/null || die "label swapfs failed"

[ -f "$BSDINSTALL_TMPETC/fstab" ] || die "installer did not create fstab"
cp "$BSDINSTALL_TMPETC/fstab" "$BSDINSTALL_TMPETC/fstab.bak"
sed -e "s:/${TARGET_DISK}p3:/gpt/rootfs:" \
    -e "s:/${TARGET_DISK}p1:/gpt/efifs:" \
    -e "s:/${TARGET_DISK}p4:/gpt/swapfs:" \
    "$BSDINSTALL_TMPETC/fstab.bak" > "$BSDINSTALL_TMPETC/fstab"
rm -f "$BSDINSTALL_TMPETC/fstab.bak"

bsdinstall mount || die "bsdinstall mount failed"
log "cloning the live system (this is the long step)"
bsdinstall opnsense-install || die "opnsense-install failed"
bsdinstall bootconfig || die "bootconfig failed"
bsdinstall entropy >/dev/null 2>&1 || true
bsdinstall umount || die "bsdinstall umount failed"

log "install complete; $FINAL"
case "$FINAL" in
halt) halt -p ;;
*) reboot ;;
esac
