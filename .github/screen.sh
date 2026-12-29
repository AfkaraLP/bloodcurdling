#!/bin/bash
# A screen for a Linux computer without one. `start` puts it there, and without that this waits until it is, or was never asked for.
set -e
done="$RUNNER_TEMP/screen"
if [ "$1" = start ]; then
  sudo rm -f /var/lib/man-db/auto-update  # half of the time goes into an index of manuals
  sudo apt-get update -q
  sudo apt-get install -qy --no-install-recommends xvfb x11-xkb-utils libx11-6 libxcomposite1 libxcb1 mesa-vulkan-drivers
  Xvfb :99 -screen 0 1280x1024x24 +extension Composite -noreset &
  for _ in $(seq 100); do [ -e /tmp/.X11-unix/X99 ] && touch "$done" && break; sleep 0.1; done
  wait
fi
[ "$RUNNER_OS" = Linux ] || exit 0
for _ in $(seq 180); do [ -e "$done" ] && exit 0; sleep 1; done
cat "$RUNNER_TEMP/screen.log"; exit 1
