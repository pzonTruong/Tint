<img src="docs/mint-tea.png" width="96" align="right" alt="Mint Tea icon">



# Tint

**A native GTK 4 appearance editor for Arch Linux and Hyprland.**

Choose a wallpaper, match the desktop colors to it, and arrange Waybar with a live layout preview. Tint integrates with [Arch-Btw](https://github.com/pzonTruong/arch-btw), the companion Hyprland configuration for Waybar, Rofi and desktop panels.

[Download Tint 0.5.1](https://github.com/pzonTruong/Tint/releases/tag/v0.5.1) · [Explore Arch-Btw](https://github.com/pzonTruong/arch-btw#preview) · [Report an issue](https://github.com/pzonTruong/Tint/issues)

## Demo

Use the preview menu to switch between the desktop, panels and login screen. Try these changes before applying them.

### Match your desktop to a wallpaper

In **Desktop**, select **Choose image…** and pick a wallpaper. Turn on **Match wallpaper** to let Tint choose a color scheme. To compare your own colors, turn it off and try **Dark** with a contrasting accent under **Mode and accent**.

### Compare your draft with the running desktop

Turn on **Live desktop** to see your open windows. Toggle **Show edits** to compare the proposed wallpaper and taskbar with your current setup. Live capture can show private windows, so turn it off before sharing your screen.

### Rearrange Waybar on Arch-Btw

1. Open **Desktop → Arch-Btw → Components → Edit layout**.
2. Drag **Battery** just above **Time** in the same column. The preview places the battery indicator to the left of the clock.
3. Select **Battery** to adjust its color and padding, then choose **Done**. To save the layout without changing your wallpaper, choose **Apply Arch-Btw only**.

<p align="center">
  <img src="docs/taskbar-layout.png" width="720" alt="Tint taskbar editor showing Left, Center and Right columns, a preview of the bar, and controls for the selected Battery component">
</p>

### Preview Wi-Fi, battery and notifications

Select **Wi-Fi** or **Battery** to see the panel design with readings from your machine. Switch to **Notifications** to see sample messages. Choose **Open panel** to compare the preview with the installed panel’s current style.

### Customize the Sunrise login screen

With the Sunrise SDDM theme installed, select **Sunrise login**. Try a separate wallpaper, then adjust the clock and typeface in the preview. [Applying login changes](#login-screen) affects all users.

## Install on Arch Linux

Download [the Arch package](https://github.com/pzonTruong/Tint/releases/download/v0.5.1/tint-gtk-0.5.1-1-any.pkg.tar.zst) and [SHA256SUMS](https://github.com/pzonTruong/Tint/releases/download/v0.5.1/SHA256SUMS) into the same directory. Verify the download, then install or upgrade with pacman.

```sh
sha256sum -c SHA256SUMS
sudo pacman -U ./tint-gtk-0.5.1-1-any.pkg.tar.zst
```

Open **Tint** from your application menu or run `tint-gtk` as your desktop user. The package is unsigned. Its checksum lets you verify the downloaded file against the published build.

If you previously installed a local launcher through Arch-Btw, it may take precedence in your application menu. Run `tint-gtk` to launch the packaged version.

## Set up Arch-Btw

Already running [Arch-Btw](https://github.com/pzonTruong/arch-btw)? Open **Desktop → Arch-Btw → Check Arch-Btw dependencies**. Tint detects the installed files under `$XDG_CONFIG_HOME`, which defaults to `~/.config`. You can keep your existing desktop installation.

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

Open **Desktop → Arch-Btw → Components → Edit layout**. The preview above the columns shows the proposed order. Read each column from top to bottom to see how its items appear from left to right on the bar.

1. **Add** a component from the searchable menu in any column. Options include the system tray, brightness, temperature, Bluetooth, network and power profile. Some require compatible hardware or services.
2. **Move** a row to the highlighted insertion line. Hold near the top or bottom to scroll a long column. You can also select a row and use the position menu and arrow buttons.
3. **Style** the selected component with the controls below the columns. Adjust size, padding, color or label. Select Date or Time to change its format.
4. **Remove** an item with **×**. Its settings stay available when you add it back. **Undo** reverses recent moves, additions and removals. **Reset layout** returns to the original arrangement.
5. Select **Done** to return to the desktop preview. Choose **Apply Arch-Btw only** to save the layout without changing your wallpaper, GTK preferences or login screen.

Tint expects the stock Arch-Btw configuration structure. Keep `waybar-custom/config.jsonc` in valid JSON syntax without comments or trailing commas.

## Preview and apply

- **Desktop** lets you choose a wallpaper and match its colors automatically. Turn off **Match wallpaper** to select the appearance and accent yourself. GTK uses the nearest supported accent. Applications with their own styles may ignore these preferences.
- Use the eye button to hide or show the preview when you need more space. Hiding it stops live capture.
- **Live desktop** captures the monitor running Tint through grim. Frames remain in memory and can include private content. Tint masks its own window to prevent a recursive mirror. Hide Tint, turn capture off or switch to **Login Screen** to stop.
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

From the Tint checkout, run `makepkg -s` to build the Arch package. To launch the source version with its dependencies installed, run `./tint.py`.

Run the GTK tests in a graphical session. Set `ARCH_CONFIG` to the [Arch-Btw config directory](https://github.com/pzonTruong/arch-btw/tree/main/config) to include the layout and integration tests.

```sh
ARCH_CONFIG=../arch-btw/config python3 -m unittest test_tint test_live test_arch
```

Tests use temporary configuration files and in-memory GTK settings. The bundled [sunrise wallpaper](https://github.com/pzonTruong/arch-btw/blob/main/assets/sunrise.png) comes from Arch-Btw.

## License

Tint is available under the [MIT License](LICENSE).
