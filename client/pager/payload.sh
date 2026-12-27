#!/bin/bash
# Title: Pager BBS
# Description: Connect to the Pager BBS and play door games (L.O.R.P. & more)
# Author: Mike (BigBirbI-10)
# Version: 0.1
# Category: Games
#
# Install to: /mmc/root/payloads/user/games/PagerBBS/
# Requires:   python3 (auto-installed) + pagerctl (libpagerctl.so + pagerctl.py)
#             deployed at /mmc/root/payloads/user/utilities/PAGERCTL/

PAYLOAD_DIR="/mmc/root/payloads/user/games/PagerBBS"
PAGERCTL_DIR="/mmc/root/payloads/user/utilities/PAGERCTL"

export PATH="/mmc/usr/bin:$PATH"
export PYTHONPATH="$PAYLOAD_DIR:$PAGERCTL_DIR:$PYTHONPATH"
export LD_LIBRARY_PATH="/mmc/usr/lib:$PAGERCTL_DIR:$LD_LIBRARY_PATH"

# Always bring the stock UI back, even on crash.
cleanup() { pgrep -x pineapple >/dev/null || /etc/init.d/pineapplepager start 2>/dev/null; }
trap cleanup EXIT

# Ensure python3 is present (installed to persistent mmc).
if ! command -v python3 >/dev/null 2>&1; then
    LOG "Installing python3..."
    opkg update && opkg -d mmc install python3 python3-ctypes
fi

# Load or prompt for the server address (uses the stock on-screen keyboard).
CONF="$PAYLOAD_DIR/server.conf"
[ -f "$CONF" ] && . "$CONF"
if [ -z "$PAGERBBS_HOST" ]; then
    PAGERBBS_HOST=$(TEXT_PICKER "BBS host / IP" "10.10.3.235") || exit 0
    PAGERBBS_PORT=$(NUMBER_PICKER "BBS telnet port" "2323") || exit 0
    printf 'PAGERBBS_HOST=%s\nPAGERBBS_PORT=%s\n' "$PAGERBBS_HOST" "$PAGERBBS_PORT" > "$CONF"
fi
export PAGERBBS_HOST PAGERBBS_PORT

LOG "Connecting to $PAGERBBS_HOST:$PAGERBBS_PORT ..."
/etc/init.d/pineapplepager stop 2>/dev/null
sleep 0.3
cd "$PAYLOAD_DIR" && python3 pagerbbs_client.py
# trap restores the stock UI
