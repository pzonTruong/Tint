# Tint

A native GTK 4 wallpaper and appearance picker for Arch Linux with Hyprland,
Hyprpaper and the custom Sunrise SDDM theme.

## Install on Arch Linux

Download the package and SHA256SUMS from [Releases](https://github.com/pzonTruong/Tint/releases). In the download directory run

```sh
sha256sum -c SHA256SUMS
sudo pacman -U ./tint-gtk-0.5.0-1-any.pkg.tar.zst
```

Open **Tint** from the app launcher or run `tint-gtk`. If you installed a local launcher via Arch-Btw, it may take precedence. Use `tint-gtk` to run the packaged version. Run `sudo pacman -R tint-gtk` to uninstall. Restore your settings first if desired.

To build from this checkout, run `makepkg -s` from the repository root.

## Run

Install missing dependencies with `sudo pacman -S --needed python-gobject python-cairo gtk4 gsettings-desktop-schemas hyprpaper polkit grim libnm upower`.
Launch `./tint.py` as your normal desktop user. A running Hyprpaper session
and a graphical polkit agent are needed for live refresh and login changes respectively.

Choose an image to calculate a light or dark preference and accent. Turn off
**Match wallpaper** to pick both manually. Choose an installed GTK theme,
icon set and font, then press **Apply desktop**.
Automatic matching runs when you select an image in Tint. It does not monitor
external wallpaper changes.

GTK preferences use org.gnome.desktop.interface. The desktop accent snaps
to the closest supported preset. Apps with their own styles may ignore GTK settings.

## Live desktop

On Hyprland, turn on **Live desktop** to capture the monitor showing Tint
with grim approximately every 400 ms. The screen may contain private information.
Frames stay in memory. Tint covers its own window with wallpaper to avoid a
recursive mirror. Switch off capture, hide Tint or open Login Screen to stop.

**Show edits** uses visible window rectangles from the real screen over the
draft wallpaper with a rendered taskbar. It cannot reveal content covered by
Tint. Turn this off to see the running desktop, including the actual Waybar.
Use **Open panel** from Wi-Fi, Battery or Notifications to open the installed
panel with its current styling. Draft styles are applied only on Apply.

## Arch-Btw

Tint detects the [Arch-Btw](https://github.com/pzonTruong/arch-btw) layout in
your XDG configuration directory. Open **Desktop → Arch-Btw → Components**. Each section has its own **+ Add**
menu. Search for a removed module or add System tray, Bluetooth, Brightness,
Network, Temperature or Power profile. Some modules require corresponding
hardware or services. Drag items between Left, Center and Right or within a
section. Select an item to change its position using the keyboard or arrows.
Use **×** to remove it while keeping its settings. **Undo** reverses recent
layout changes. **Reset layout** restores the original arrangement.
Changes stay in preview until you apply them.

**Waybar** controls the palette, height, corners and position.
The **Windows and menus** group optionally applies the same palette to Rofi, Alt+Tab,
Waybar popups and Hyprland window borders. Window rounding is adjustable too.
Use **Apply Arch-Btw only** to leave wallpaper, GTK and SDDM alone.
**Apply desktop** includes every enabled group. Turning off a previously applied
group and applying again restores that group.

**Taskbar style** sets the bar font, text size, app icon size, spacing, background,
text and accent. **Components** lets you choose an individual module and set its size and horizontal padding in pixels. Reset returns both to their inherited values. Paste a glyph or
short label into the icon field. Clear it to restore dynamic icons. The Apps
and Timers groups keep their original icons. Time and date have separate
format menus. Layout editing uses the stock Arch-Btw JSON configuration.
Keep the .jsonc file free of comments and trailing commas.

**Popups and notifications** controls Wi-Fi and battery in L1p0-Menus and notifications in
SwayNC. Each switch is independent. Choose custom background, text and
accent colors or use Palette to follow the selected theme. Reopen L1p0
menus after applying. Restart SwayNC when switching between the system
stylesheet and a new user stylesheet. Signing out and back in refreshes both.
The NetworkManager fallback dialog does not use L1p0 styles.

**Check Arch-Btw dependencies** reports package and config availability.
Tint reads NetworkManager's cached access points via libnm, BlueZ adapter
state, UPower charge, rate, time and battery health, and the optional power
profile. Wi-Fi and battery design previews use local readings. Login and
notification previews are illustrative. No Wi-Fi scan or connection change
is requested. Arch-Btw uses the optional L1p0-Menus daemon for its native
network and battery panels. Enabled panels follow the bar edge when
l1p0-menu/config.json exists. Tint requests CSS and config reloads on changes.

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

In **Login Screen**, follow the desktop wallpaper or select a separate image.
Customize position, panel scale, corners, opacity, dimming, font, input size,
colors, clock size, date, power controls, scanlines and the decorative strip.
**Apply login screen** updates only Sunrise. Desktop can also sync these settings
when the optional login switch is enabled. Tint remembers the image path and
settings in `hypr/tint-login.json`.

This requires the Arch-Btw Sunrise SDDM layout with ichika_sunrise.png and
administrator authorization. Tint writes a publicly readable image under
`/usr/share/sddm/themes/sunrise`. It keeps the original QML for **Restore login**.
Changes take effect when SDDM next starts. The preview is a simulation.
Desktop and login writes are separate, so a partial failure may require both
restore buttons.

## Tests

Run `python3 test_tint.py` in a graphical session. Tests use temporary files,
mock Hyprpaper refresh and in-memory GSettings. The demo image is the original
sunrise artwork from [Arch-Btw](https://github.com/pzonTruong/arch-btw).
