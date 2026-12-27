#!/bin/sh
# Title: Pager BBS
# Requires: /mmc/root/payloads/user/games/PagerBBS
# Category: Games
# Direct launcher so the bootloader / Pagerctl Home menus list this app
# alongside Tetris, Doom, etc. (they discover apps that ship a pagerctl.sh).

PAYLOAD_DIR="/mmc/root/payloads/user/games/PagerBBS"
PAGERCTL_DIR="/mmc/root/payloads/user/utilities/PAGERCTL"

export PATH="/mmc/usr/bin:$PATH"
export PYTHONPATH="$PAYLOAD_DIR:$PAGERCTL_DIR:$PYTHONPATH"
export LD_LIBRARY_PATH="/mmc/usr/lib:$PAGERCTL_DIR:$LD_LIBRARY_PATH"

[ -f "$PAYLOAD_DIR/server.conf" ] && . "$PAYLOAD_DIR/server.conf"
export PAGERBBS_HOST PAGERBBS_PORT

/etc/init.d/pineapplepager stop 2>/dev/null
sleep 0.3
cd "$PAYLOAD_DIR" && python3 pagerbbs_client.py
/etc/init.d/pineapplepager start 2>/dev/null
