#!/bin/sh
# Call a retreat: a channel message with the bell character (\a) sounds every
# wearable's buzzer (externalNotification.alertBell in the node configs).
#   base_station_software/retreat.sh ["message"]
exec meshtastic --host localhost --sendtext "$(printf '\a')${1:-RETREAT}"
