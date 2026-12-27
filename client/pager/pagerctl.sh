#!/bin/sh
# Use the same safe takeover launcher. Launching from the stock payload menu
# is recommended; alternate bootloaders have not been tested.
DIR=/root/payloads/user/games/PagerBBS
[ -f "$DIR/payload.sh" ] || DIR=/mmc/root/payloads/user/games/PagerBBS
exec bash "$DIR/payload.sh"
