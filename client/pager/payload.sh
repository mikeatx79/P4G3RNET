#!/bin/bash
# Title: P4G3RNET
# Description: Connect to a self-hosted BBS and play door games
# Author: Mike
# Category: Games
# Firmware 2.x: community pagerctl.py and firmware UI takeover commands.

PAYLOAD_DIR=/root/payloads/user/games/PagerBBS
[ -f "$PAYLOAD_DIR/pagerbbs_client.py" ] || PAYLOAD_DIR=/mmc/root/payloads/user/games/PagerBBS
export PATH="/mmc/usr/bin:/usr/bin:/bin:$PATH"
export PYTHONPATH="$PAYLOAD_DIR:${PYTHONPATH:-}"
export LD_LIBRARY_PATH="/mmc/usr/lib:${LD_LIBRARY_PATH:-}"

if ! command -v python3 >/dev/null || ! python3 -c 'import socket,select,struct,threading,subprocess' 2>/dev/null; then
    LOG "Python missing; see P4G3RNET install guide."
    exit 1
fi
if [ ! -f "$PAYLOAD_DIR/pagerctl.py" ] || ! command -v UI_TAKEOVER >/dev/null || ! command -v UI_RELEASE >/dev/null; then
    LOG "Missing pagerctl.py or UI takeover commands. See install guide."
    exit 1
fi

# Parse the configuration as data, never execute it as root shell code.
CONF="$PAYLOAD_DIR/server.conf"
PAGERBBS_HOST="$(sed -n 's/^PAGERBBS_HOST=\([[:alnum:].:_-]*\)$/\1/p' "$CONF" 2>/dev/null | head -n 1)"
PAGERBBS_PORT="$(sed -n 's/^PAGERBBS_PORT=\([0-9]*\)$/\1/p' "$CONF" 2>/dev/null | head -n 1)"
if [ -z "$PAGERBBS_HOST" ]; then
    PAGERBBS_HOST="$(TEXT_PICKER 'BBS host / IP' '')" || exit 0
    PAGERBBS_PORT="$(NUMBER_PICKER 'BBS telnet port' '2323')" || exit 0
fi
case "$PAGERBBS_HOST" in ''|*[!a-zA-Z0-9.:_-]*) LOG "Invalid BBS host"; exit 1;; esac
case "$PAGERBBS_PORT" in ''|*[!0-9]*) LOG "Invalid BBS port"; exit 1;; esac
if [ "${#PAGERBBS_PORT}" -gt 5 ] || [ "$PAGERBBS_PORT" -lt 1 ] || [ "$PAGERBBS_PORT" -gt 65535 ]; then
    LOG "Invalid BBS port"
    exit 1
fi
printf 'PAGERBBS_HOST=%s\nPAGERBBS_PORT=%s\n' "$PAGERBBS_HOST" "$PAGERBBS_PORT" > "$CONF"
export PAGERBBS_HOST PAGERBBS_PORT
LOG "Connecting to $PAGERBBS_HOST:$PAGERBBS_PORT"
UI_TAKEOVER || exit 1
trap 'UI_RELEASE 2>/dev/null' EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
export PAGERCTL_EXTERNAL_TAKEOVER=1
cd "$PAYLOAD_DIR" || exit 1
python3 pagerbbs_client.py
