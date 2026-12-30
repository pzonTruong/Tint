<img src="docs/mint-tea.png" width="84" align="right" alt="Tint">

# Tint 0.6.1

Tint is a GTK 4 editor for Hyprland on Arch Linux. Pick a wallpaper, match your desktop colors and preview the result alongside your open windows. With [Arch-Btw](https://github.com/pzonTruong/arch-btw), you can also arrange Waybar, change shortcuts and style the launcher and panels. Apply just the desktop settings you want and restore the originals later.

[Install](#install-on-arch-linux) · [Build](#build-and-test) · [Widgets](#widgets-and-shortcuts) · [Restore](#restore-and-troubleshoot)

<p align="center">
  <img src="docs/taskbar-layout.png" width="800" alt="Waybar editor with three columns and controls for the battery component">
  <br><em>Drag components between the left, center and right sections of Waybar.</em>
</p>

## Install on Arch Linux

Build the adaptive interface from this checkout. Arch-Btw is optional. Older release packages may still show all controls.

```sh
sudo pacman -S --needed base-devel
makepkg -si
tint-gtk
```

### Which controls will I see?

**Standalone** previews your accent, font and light or dark scheme in a sample Files window. Select a swatch or scheme to turn off automatic matching. Tint includes wallpaper, GTK appearance, fonts, icons, live preview and Sunrise login customization. Settings links to the optional Arch-Btw project. Tint keeps standalone appearance choices in `tint/appearance.json` under your configuration directory.

**Arch-Btw** opens on **Taskbar** by default. Use the navigation bar or the section picker in narrow windows. Disable **Start on Taskbar** in Settings to start on Appearance. This mode adds the desktop editor, panel previews and **Apply Arch-Btw only**. Tint checks `arch-btw/manifest.json` and the installed files at startup. Older setups are recognized by matching Hyprland and Waybar or menu configuration signatures. A manifest alone cannot enable the editor. Missing groups stay unavailable. Restart Tint after changing your installation.

### Migrating from the old installer

Launch the package with `tint-gtk`. Move the old `~/.local/share/applications/tint.desktop` aside if its Exec line points to `~/.local/lib/tint/tint.py`. Substitute your XDG data directory if customized. Tint reuses existing settings and backups under `hypr/`.

If you customized Waybar, reapply your layout from the package before retiring a checkout or local installation. Verify the widgets work and check for old paths in `waybar-custom/config.jsonc`. Applied widgets keep versioned helper files in `waybar-custom/tint-runtime/` so they survive Tint removal. Keep the versions referenced by your active configuration and backups.

## Widgets and shortcuts

Set the fields under **Widgets**, then open **Taskbar → Components → Edit layout → + Add**. Choose a section, add your widgets and select **Done → Apply Arch-Btw only**. The preview uses sample readings.

| Component | What appears on the bar |
| --- | --- |
| Battery hub | Hover or click to see all accessory batteries reported by UPower. The hub hides when none are available. Add it in Edit layout on older installations. |
| Audio visualizer | Select the component and open **Audio** to show or hide the playing track and tune sensitivity (default 1%). Existing Media slots migrate to this component. Uses the default output monitor through `parec` from `libpulse`. The bars hide during silence and return when audio resumes. Automatic gain and smoothing run locally without saving samples. |
| Picture or GIF | A local PNG, JPEG or animated GIF. Select the component to resize it. GIFs require FFmpeg and loop up to 30 seconds at 10 fps from the Tint cache. |
| Network speed | A fixed 26-character display of download and upload rates, updated every second. |
| GitHub commits | Enter a username. See today’s public commits by author and hover for the last seven days, both in UTC. GitHub’s commit search indexes default branches and may lag behind pushes. |
| Weather | Enter a city for the temperature in °C. Hover for conditions. |

Only active online widgets send requests. Every 15 minutes, GitHub receives the username and wttr.in receives the city. An unavailable reading appears as a dash.

For playback controls, select **Audio visualizer → Audio** in the layout editor. Choose **Play / Pause**, **Play only**, **Pause only**, **Separate buttons** or **Off**. Toggle **Previous track** and **Next track** independently. The combined button shows Pause during playback and Play when paused. Controls, times, title and progress stay available while paused and disappear when playback stops or the player closes. They use the same active player as the title through Arch-Btw’s `playerctld` daemon.

In **Audio → Text**, choose a fixed track title width (64–400 px, default 200). Long titles scroll while playing. Adjust **Scroll speed** (5–150 px/s) and **Delay at each end** (0–10 seconds). The defaults are 30 px/s and 1.25 seconds. Hover to pause the title and see the full title and artist. Move away to resume from the same position. Set the font size and color of the title, elapsed time and total duration independently. **Reset** returns one label to the taskbar font size and palette.

In **Audio → Progress**, toggle **Elapsed time** and **Total track duration** independently. Both work with the progress bar hidden. Use **Audio → Order** to move either time label.

Enable **Show progress bar** to seek. Set the width (64–320 px), height (2–10 px) and fill color in the preview. **Use accent** follows the taskbar palette. Click to jump, or drag to preview a timestamp and release to seek. Hover for elapsed and total time. The bar is read-only when the player cannot seek. It requires Waybar with CFFI support and the Arch-Btw `playerctld` service.

Under **Audio → Order**, move rows with the arrows. The first row appears leftmost. The visualizer, track title, elapsed time, seek bar, total duration, Previous, Play/Pause and Next each have a position. Hidden parts keep their position for when you enable them again.

In **Taskbar style**, lower bar opacity to see the wallpaper and enable blur if Hyprland blur is active. Set app icon size, opacity, border width and corner radius independently. In **Shortcuts**, enter combinations like `SUPER + SHIFT + K`. Clear a field to restore its original binding. Check other Hyprland bindings for conflicts.

### Component icons

Use the bundled Nerd Font pack with `ttf-jetbrains-mono-nerd`, or choose **Component icons → Import JSON**. Save an object like this as `icons.json`. Each value is a glyph or plain label of up to 12 characters. Use a font containing your chosen symbols.

```json
{
  "cpu": "CPU",
  "disk": "💾",
  "custom/connectivity": "Wi-Fi",
  "network": "🌐",
  "custom/github": "Git"
}
```

Other supported keys are `memory`, `network#speed`, `custom/weather`, `battery`, `bluetooth`, `temperature` and `backlight`. Import replaces pack overrides. Select **Original** to reset them.

## Tint menu

Open the header menu for **Settings**, **Updates**, **About** and **Credits**. Settings controls the initial preview, Arch-Btw expansion and page transitions. Tint saves preferences in `$XDG_CONFIG_HOME/tint/preferences.json`.

**Check now** looks up the latest stable GitHub release. Startup checks and automatic updates are off by default. Auto-update downloads the Arch package and verifies its published checksum. Both files come from the same release, so the checksum only detects corruption. Review the release before approving installation through polkit and pacman. Restart Tint after installation.

Source and local launcher installations only download packages to `$XDG_CACHE_HOME/tint/updates` (normally `~/.cache/tint/updates`). Follow the installation instructions above to switch to the system package.

## Set up Arch-Btw

Already running [Arch-Btw](https://github.com/pzonTruong/arch-btw)? Open **Appearance → Check Arch-Btw dependencies**. Tint detects the installed files under `$XDG_CONFIG_HOME`, which defaults to `~/.config`. You can keep your existing desktop installation.

For a new setup, follow the [Arch-Btw installation guide](https://github.com/pzonTruong/arch-btw#install-on-arch-linux). The installer replaces desktop configuration files and backs them up. Review its dry run first. Tint's wallpaper and GTK preferences also work independently of the Arch-Btw layout.

| Feature | Integration |
| --- | --- |
| Wallpaper and appearance | Hyprpaper, GTK themes, icons, fonts and accent preferences |
| Taskbar | [Arch-Btw Waybar configuration](https://github.com/pzonTruong/arch-btw/tree/main/config/waybar-custom) |
| Launcher and windows | [Rofi and Alt+Tab](https://github.com/pzonTruong/arch-btw/tree/main/config/rofi), Hyprland borders and rounding |
| Wi-Fi and battery | [Arch-Btw panel styles](https://github.com/pzonTruong/arch-btw/tree/main/config/l1p0-menu), [L1p0-Menus](https://github.com/L1p0-M/l1p0-menus), NetworkManager, BlueZ and UPower |
| Notifications | SwayNC |
| Login screen | The separate Sunrise SDDM theme and a graphical polkit agent |

## Arrange your taskbar

Open **Taskbar → Components → Edit layout**. The preview above the columns shows the proposed order. Read each column from top to bottom to see how its items appear from left to right on the bar.

1. **Add** a component from the searchable menu in any column. Options include the system tray, brightness, temperature, Bluetooth, network and power profile. Some require compatible hardware or services.
2. **Move** a row to the highlighted insertion line. Hold near the top or bottom to scroll a long column. You can also select a row and use the position menu and arrow buttons.
3. **Style** the selected component with the controls below the columns. Choose a **Side** before changing padding. Horizontal sets left and right together. **Divider** adds a thin border on the left, right or both sides. Select Date or Time to change its format.
4. **Remove** an item with **×**. Its settings stay available when you add it back. **Undo** reverses recent moves, additions and removals. **Reset layout** returns to the original arrangement.
5. Select **Done** to return to the desktop preview. Choose **Apply Arch-Btw only** to save the layout without changing your wallpaper, GTK preferences or login screen.

The taskbar editor expects the stock Arch-Btw configuration structure. Keep `waybar-custom/config.jsonc` in valid JSON syntax without comments or trailing commas.

## Preview and apply

- **Appearance** lets you choose a wallpaper and match its colors automatically. Turn off **Match wallpaper** to select the appearance and accent yourself. GTK uses the nearest supported accent. Applications with their own styles may ignore these preferences.
- Use the eye button to hide or show the preview when you need more space. Hiding it stops live capture.
- **Live desktop** captures the monitor running Tint through grim. Frames remain in memory and can include private content. Tint masks its own window to prevent a recursive mirror. Hide Tint, turn capture off or switch to **Login** to stop.
- **Show edits** combines visible window regions with the draft wallpaper and a rendered bar. Turn it off to see the running Waybar. Tint cannot reveal windows behind the editor.
- **Open panel** opens the installed Wi-Fi, battery or notification panel with its current style. The design previews use local network and battery readings. The notification preview uses sample content.
- **Apply desktop** updates enabled groups. It changes the login screen only when you enable the separate login option. Turning off a previously applied Arch-Btw group and applying again restores that group.

### Login Screen

Tint supports the custom Sunrise layout with `ichika_sunrise.png` and `Main.qml` under `/usr/share/sddm/themes/sunrise`. Neither Tint nor the Arch-Btw installer installs or activates Sunrise.

Choose an independent wallpaper or follow the desktop image. Adjust the panel, typeface, clock, colors and power controls. The preview is illustrative. **Apply login screen** requires administrator authorization and makes the selected wallpaper publicly readable for all users. Changes appear the next time SDDM starts.

## Restore and troubleshoot

| Problem | What to do |
| --- | --- |
| Waybar has not refreshed | Use **Super+Shift+B** on Arch-Btw. Reopen panels after changing their colors. |
| Wi-Fi or battery panel is missing | Check that the optional L1p0-Menus daemon is running. NetworkManager's fallback dialog uses its own style. |
| SwayNC still has the previous style | Restart SwayNC after switching between the system and user stylesheet paths. |
| Wallpaper has not refreshed | Check that Hyprpaper is running and its configuration contains one wallpaper path. Sign in again if needed. |
| Tint reports an external edit | Back up your manual changes and compare the file with the saved version in `hypr/tint-arch.json`. Tint stops before overwriting a conflicting file. |

Use **Restore desktop** and **Restore login** separately before reinstalling your configuration or removing Tint. The desktop backup lives under `$XDG_CONFIG_HOME/hypr` in `hyprpaper.conf.tint-original`, `tint-settings.json` and `tint-arch.json`. Sunrise keeps `Main.qml.tint-original` in its theme directory. To remove the package, run `sudo pacman -R tint-gtk`.

## Build and test

From a checkout of Tint 0.6.1, run these commands as your regular user. The build runs the package checks and creates a local package archive.

```sh
sudo pacman -S --needed base-devel
makepkg -s
```

For audio controls, build the GTK 3 Waybar widget with `./build-seek.sh` first. Run the app directly with `python3 tint.py`. For the full GTK suite in a graphical session, point `ARCH_CONFIG` at the Arch-Btw config directory.

```sh
ARCH_CONFIG=../Arch-Btw/config python3 -m unittest
```

Tests use temporary configuration files and in-memory GTK settings. The bundled [sunrise wallpaper](https://github.com/pzonTruong/arch-btw/blob/main/assets/sunrise.png) comes from Arch-Btw.

## License

Tint is available under the [MIT License](LICENSE).
