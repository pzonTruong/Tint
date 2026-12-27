# Tint

A native GTK 4 wallpaper and appearance picker for Arch Linux with Hyprland,
Hyprpaper and the custom Sunrise SDDM theme.

## Install on Arch Linux

Download the package and SHA256SUMS from [Releases](https://github.com/pzonTruong/Tint/releases). In the download directory run

```sh
sha256sum -c SHA256SUMS
sudo pacman -U ./tint-gtk-0.2.0-1-any.pkg.tar.zst
```

Open **Tint** from the app launcher or run `tint-gtk`. If you installed a local launcher via Arch-Btw, it may take precedence. Use `tint-gtk` to run the packaged version. Run `sudo pacman -R tint-gtk` to uninstall. Restore your settings first if desired.

To build from this checkout, run `makepkg -s` from the repository root.

## Run

Install missing dependencies with `sudo pacman -S --needed python-gobject python-cairo gtk4 gsettings-desktop-schemas hyprpaper polkit`.
Launch `./tint.py` as your normal desktop user. A running Hyprpaper session
and a graphical polkit agent are needed for live refresh and login changes respectively.

Choose an image to calculate a light or dark preference and accent. Turn off
**Match wallpaper** to pick both manually. Choose an installed GTK theme,
icon set and font, then press **Apply all**.
Automatic matching runs when you select an image in Tint. It does not monitor
external wallpaper changes.

GTK preferences use org.gnome.desktop.interface. The desktop accent snaps
to the closest supported preset. Apps with their own styles may ignore GTK settings.

## Arch-Btw

Tint detects the [Arch-Btw](https://github.com/pzonTruong/arch-btw) layout in
your XDG configuration directory. Start with the **Waybar** tab. Enable the
taskbar switch, choose a palette and adjust the height, corners and position.
The **Arch-Btw** tab optionally applies the same palette to Rofi, Alt+Tab,
Waybar popups and Hyprland window borders. Window rounding is adjustable too.
Use **Apply Arch-Btw only** to leave wallpaper, GTK and SDDM alone.
**Apply all** includes every enabled group. Turning off a previously applied
group and applying again restores that group.

**Style** sets the bar font, text size, app icon size, spacing, background,
text and accent. **Layout** selects an existing component. Choose Left,
Center, Right or Hidden, then use the arrows to reorder it. Paste a glyph or
short label into the icon field. Clear it to restore dynamic icons. The Apps
and Timers groups keep their original icons. Time and date have separate
format menus. Layout editing uses the stock Arch-Btw JSON configuration.
Keep the .jsonc file free of comments and trailing commas.

**Panels** controls Wi-Fi and battery in L1p0-Menus and notifications in
SwayNC. Each switch is independent. Choose custom background, text and
accent colors or use Palette to follow the selected theme. Reopen L1p0
menus after applying. Restart SwayNC when switching between the system
stylesheet and a new user stylesheet. Signing out and back in refreshes both.
The NetworkManager fallback dialog does not use L1p0 styles.

Switch the live preview between Desktop, Sunrise login and the three panels. These are scaled
illustrations with sample labels. They show proposed changes even when login
sync is off. They do not render actual Qt, GTK themes or icon packs.

Tint stores original and last applied text in `hypr/tint-arch.json` and
preferences in `hypr/tint-controls.json`. It stops if a managed file changed
externally. Back up manual edits and restore the last applied text before
retrying. Restore groups before reinstalling Arch-Btw. Waybar reload uses
SIGUSR2 for your Waybar processes. Reopen menus to refresh them. Older
Arch-Btw popup scripts always open at the top until updated.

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
