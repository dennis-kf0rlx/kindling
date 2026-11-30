#!/bin/sh
# JSON-driven installer payload, executed from the stick's EFI partition by
# /root/install-to-disk.sh. Clones the boot disk to the target, then applies
# /conf/deploy.json to the cloned config before the target's first boot.
set -eu

HERE=$(dirname "$0")
DEPLOY=$(ls "$HERE"/deploy.json "$HERE"/DEPLOY.JSON 2>/dev/null | head -1)
APPLY=$(ls "$HERE"/apply-deploy.py "$HERE"/APPLY-DEPLOY.PY 2>/dev/null | head -1)

fail() {
    echo "install.sh: $*" > /dev/console
    exit 1
}

# Source disk: the device backing /, minus /dev/ and the pN suffix.
real=$(glabel status 2>/dev/null | awk '$1 ~ /^ufs\// {print $3; exit}')
[ -n "$real" ] || real=$(df -P / | awk 'NR==2 { print $1 }')
SRC=$(printf '%s\n' "$real" | sed -e 's|^/dev/||' -e 's|p[0-9][0-9]*$||')
[ -c "/dev/$SRC" ] || fail "no /dev/$SRC (root $rootdev)"

read_target() {
    python3 - "$DEPLOY" <<'PY' 2>/dev/null || echo auto
import json, sys
try:
    with open(sys.argv[1], encoding="utf-8") as handle:
        print(json.load(handle).get("target_disk", "auto"))
except Exception:
    print("auto")
PY
}

TARGET=$(read_target)
[ -n "$TARGET" ] || TARGET=auto
if [ "$TARGET" = "auto" ]; then
    TARGET=""
    for disk in $(sysctl -n kern.disks | tr ' ' '\n' | sort); do
        case "$disk" in
            cd*|md*|sr*) continue ;;
        esac
        [ "$disk" = "$SRC" ] && continue
        TARGET=$disk
        break
    done
fi
[ -n "$TARGET" ] || fail "no target disk (disks: $(sysctl -n kern.disks))"
[ "$TARGET" != "$SRC" ] || fail "refusing to write the source disk $SRC"
DST=/dev/$TARGET
[ -c "$DST" ] || fail "no $DST"

# Clone the active GPT extent.
END_SEC=$(gpart show "$SRC" | awk '/^[[:space:]]+[0-9]/ { end = $1 + $2 } END { print end }')
[ -n "$END_SEC" ] || fail "cannot read extent of $SRC"
COUNT=$(( (END_SEC * 512 + 4194303) / 4194304 ))
echo "install.sh: $SRC -> $TARGET (${COUNT} x 4M)" > /dev/console
dd if="/dev/$SRC" of="$DST" bs=4M count="$COUNT" status=progress
sync

# Grow the cloned filesystem.
gpart recover "$DST" || true
PART_IDX=$(gpart show -p "$DST" | awk '/freebsd-ufs/ { sub(/.*p/, "", $3); print $3; exit }')
[ -n "$PART_IDX" ] || fail "no UFS partition on $DST"
gpart resize -i "$PART_IDX" "$DST" || true
growfs -y "${DST}p${PART_IDX}" || true

# Apply the deployment profile to the cloned config.
mkdir -p /mnt/target
mount -t ufs "${DST}p${PART_IDX}" /mnt/target
mkdir -p /mnt/target/usr/local/sbin
cp "$APPLY" /mnt/target/usr/local/sbin/apply-deploy.py
chmod 755 /mnt/target/usr/local/sbin/apply-deploy.py
cp "$DEPLOY" /mnt/target/conf/deploy.json
python3 /mnt/target/usr/local/sbin/apply-deploy.py \
    /mnt/target/conf/deploy.json /mnt/target/conf/config.xml
rm -f /mnt/target/conf/deploy.json
rm -f /mnt/target/usr/local/etc/rc.syshook.d/early/10-install
rm -f /mnt/target/etc/rc.local
rm -f /mnt/target/root/install-to-disk.sh
mkdir -p /mnt/esp
if mount -t msdosfs "${DST}p1" /mnt/esp 2>/dev/null; then
    rm -f /mnt/esp/install.sh /mnt/esp/INSTALL.SH
    rm -f /mnt/esp/deploy.json /mnt/esp/apply-deploy.py
    umount /mnt/esp
fi
touch /mnt/target/root/.install-done
sync
umount /mnt/target

echo "install.sh: deploy complete on $TARGET; powering off" > /dev/console
halt -p
