# Tint

A native GTK 4 wallpaper and appearance picker for Arch Linux with Hyprland,
Hyprpaper and the custom Sunrise SDDM theme.

## Run

Install missing dependencies with `sudo pacman -S --needed python-gobject gtk4 gsettings-desktop-schemas hyprpaper polkit`.
Launch `./tint.py` as your normal desktop user. A running Hyprpaper session
and a graphical polkit agent are needed for live refresh and login changes respectively.

Choose an image to calculate a light or dark preference and accent. Turn off
**Match wallpaper** to pick both manually. Choose an installed GTK theme,
icon set and font, then press **Apply**. The preview shows the wallpaper.
Automatic matching runs when you select an image in Tint. It does not monitor
external wallpaper changes.

GTK preferences use org.gnome.desktop.interface. The desktop accent snaps
to the closest supported preset. Apps may ignore some settings, especially
Qt apps, Waybar and apps with custom styles. Tint leaves Hyprland borders alone.

## Wallpaper and login

Tint supports one path entry in ~/.config/hypr/hyprpaper.conf. It saves a PNG
there alongside the config and keeps the first config and interface preferences
in hyprpaper.conf.tint-original and tint-settings.json. Restore desktop returns
to that first snapshot. Sign in again if the wallpaper does not refresh.

The optional system-wide login update requires administrator authentication.
It makes the selected image publicly readable in /usr/share/sddm/themes/sunrise
and updates the rose accent to the selected hex color. Only use this with the
Sunrise layout referencing ichika_sunrise.png and a rose property in Main.qml.
It neither installs nor activates a new SDDM theme. Login typography and icons
stay unchanged. Review login.py before authorizing it. Restore login puts
Main.qml.tint-original back in place. Changes appear the next time SDDM starts.
Desktop and login writes are separate, so a partial failure may require both
restore buttons.

## Tests

Run `python3 test_tint.py` in a graphical session. Tests use temporary files,
mock Hyprpaper refresh and in-memory GSettings. The demo image is the original
sunrise artwork from [Arch-Btw](https://github.com/pzonTruong/arch-btw).
