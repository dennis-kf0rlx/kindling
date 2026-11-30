#!/bin/sh
# Compatibility entry point for /etc/rc.local and 30-install-to-disk:
# the installer logic lives in the early syshook now.
HOOK=/usr/local/etc/rc.syshook.d/early/10-install
[ -f "$HOOK" ] || exit 0
exec /bin/sh "$HOOK"
