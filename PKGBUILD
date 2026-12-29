pkgname=tint-gtk
pkgver=0.5.1
pkgrel=1
pkgdesc="Native GTK 4 appearance editor for Hyprland, Arch-Btw and Sunrise SDDM"
arch=('any')
license=('MIT')
url="https://github.com/pzonTruong/Tint"
depends=('python' 'python-gobject' 'python-cairo' 'gtk4>=4.10' 'gsettings-desktop-schemas>=47' 'hyprland' 'hyprpaper>=0.8' 'procps-ng' 'grim' 'libnm' 'upower')
optdepends=('l1p0-menus: Wi-Fi and battery panels' 'gtk4-layer-shell: Arch-Btw popups'
            'networkmanager: Wi-Fi signal and networks' 'bluez: Bluetooth status'
            'nm-connection-editor: Wi-Fi fallback' 'power-profiles-daemon: power mode'
            'wireplumber: current volume' 'ttf-jetbrains-mono-nerd: Waybar symbols'
            'swaync: notification styling' 'polkit: authorize Sunrise login changes' 'sddm: login customization with the Sunrise theme' 'waybar: Arch-Btw taskbar customization' 'rofi: Arch-Btw launcher styling')
makedepends=('desktop-file-utils')
options=('!debug')

check() {
    cd "$startdir"
    desktop-file-validate packaging/tint.desktop
    python -B -m unittest test_live test_tint.Tests.test_login_constraints test_tint.Tests.test_viewport test_tint.Tests.test_bar test_tint.Tests.test_palette test_tint.Tests.test_multi
}

package() {
    cd "$startdir"
    install -Dm644 -t "$pkgdir/usr/lib/$pkgname" tint.py live.py arch.py editor.py components.py preview.py login.py demo.png
    install -Dm755 packaging/tint-gtk "$pkgdir/usr/bin/tint-gtk"
    install -Dm644 packaging/tint.desktop "$pkgdir/usr/share/applications/tint.desktop"
    install -Dm644 -t "$pkgdir/usr/share/icons/hicolor/scalable/apps" packaging/*.svg
    install -Dm644 README.md "$pkgdir/usr/share/doc/$pkgname/README.md"
    install -Dm644 LICENSE "$pkgdir/usr/share/licenses/$pkgname/LICENSE"
    install -Dm644 LICENSE "$pkgdir/usr/share/doc/$pkgname/LICENSE"
    install -Dm644 docs/mint-tea.png "$pkgdir/usr/share/doc/$pkgname/docs/mint-tea.png"
    install -Dm644 docs/taskbar-layout.png "$pkgdir/usr/share/doc/$pkgname/docs/taskbar-layout.png"
}
