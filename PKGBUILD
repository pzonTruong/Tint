pkgname=tint-gtk
pkgver=0.6.1
pkgrel=9
pkgdesc="Native GTK 4 appearance editor for Hyprland, Arch-Btw and Sunrise SDDM"
arch=('x86_64')
license=('MIT')
url="https://github.com/pzonTruong/Tint"
depends=('python' 'python-gobject' 'python-cairo' 'gtk4>=4.10' 'gsettings-desktop-schemas>=47' 'hyprland' 'hyprpaper>=0.8' 'procps-ng' 'grim')
optdepends=('gtk3: Waybar audio widget' 'libnm: Wi-Fi preview' 'upower: device battery hub and battery preview' 'libpulse: audio visualizer' 'playerctl: media controls'
            'ffmpeg: animated GIF widgets' 'l1p0-menus: Wi-Fi and battery panels' 'gtk4-layer-shell: Arch-Btw popups'
            'networkmanager: Wi-Fi signal and networks' 'bluez: Bluetooth status'
            'nm-connection-editor: Wi-Fi fallback' 'power-profiles-daemon: power mode'
            'wireplumber: current volume' 'ttf-jetbrains-mono-nerd: Waybar symbols'
            'swaync: notification styling' 'polkit: authorize updates and Sunrise login changes' 'sddm: login customization with the Sunrise theme' 'waybar: Arch-Btw taskbar customization' 'rofi: Arch-Btw launcher styling')
makedepends=('gtk3' 'desktop-file-utils')
options=('!debug')

build() {
    "$startdir/build-seek.sh" "$srcdir/tint-audio-v4.so"
}

check() {
    cd "$startdir"
    cc -Wall -Wextra test_scroll.c $(pkg-config --cflags --libs gtk+-3.0) -o "$srcdir/test-scroll"
    "$srcdir/test-scroll"
    desktop-file-validate packaging/tint.desktop
    python -B -m unittest test_detection test_widgets test_app_pages test_live test_tint.Tests.test_login_constraints test_tint.Tests.test_viewport test_tint.Tests.test_bar test_tint.Tests.test_palette test_tint.Tests.test_multi
}

package() {
    cd "$startdir"
    install -Dm644 -t "$pkgdir/usr/lib/$pkgname" tint.py tint_storage.py battery-hub.py spectrum.py widgets.py app_pages.py live.py editor.py components.py preview.py login.py demo.png
    install -Dm644 -t "$pkgdir/usr/lib/$pkgname/integrations" integrations/__init__.py integrations/arch_btw.py
    install -Dm755 "$srcdir/tint-audio-v4.so" "$pkgdir/usr/lib/$pkgname/tint-audio-v4.so"
    install -Dm755 packaging/tint-gtk "$pkgdir/usr/bin/tint-gtk"
    install -Dm644 packaging/tint.desktop "$pkgdir/usr/share/applications/tint.desktop"
    install -Dm644 -t "$pkgdir/usr/share/icons/hicolor/scalable/apps" packaging/*.svg
    install -Dm644 README.md "$pkgdir/usr/share/doc/$pkgname/README.md"
    install -Dm644 LICENSE "$pkgdir/usr/share/licenses/$pkgname/LICENSE"
    install -Dm644 LICENSE "$pkgdir/usr/share/doc/$pkgname/LICENSE"
    install -Dm644 docs/mint-tea.png "$pkgdir/usr/share/doc/$pkgname/docs/mint-tea.png"
    install -Dm644 docs/taskbar-layout.png "$pkgdir/usr/share/doc/$pkgname/docs/taskbar-layout.png"
}
