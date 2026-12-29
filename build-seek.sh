#!/bin/sh
set -eu
cd "$(dirname "$0")"
# Waybar is a GTK 3 host even though Tint uses GTK 4.
${CC:-cc} ${CPPFLAGS:-} ${CFLAGS:--O2} -Wall -Wextra -fPIC -shared seek.c \
    ${LDFLAGS:-} $(pkg-config --cflags --libs gtk+-3.0) -o "${1:-tint-audio-v4.so}"
