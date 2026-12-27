#!/bin/sh
# Use the same safe takeover launcher. Launching from the stock payload menu
# is recommended; alternate bootloaders have not been tested.
for DIR in /root/payloads/user/games/P4G3RNET /mmc/root/payloads/user/games/P4G3RNET /root/payloads/user/games/PagerBBS /mmc/root/payloads/user/games/PagerBBS; do
    [ -f "$DIR/payload.sh" ] && exec bash "$DIR/payload.sh"
done
exit 1
