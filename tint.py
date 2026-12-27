#!/usr/bin/python3
import colorsys
import json
import re
import subprocess
import sys
from pathlib import Path

import gi
gi.require_version('Gtk', '4.0')
gi.require_version('GdkPixbuf', '2.0')
from gi.repository import Gtk, Gdk, Gio, GdkPixbuf, GLib

import arch
import preview
import editor

HERE = Path(__file__).resolve().parent
CONF = Path(GLib.get_user_config_dir()) / 'hypr/hyprpaper.conf'
BACKUP = CONF.with_suffix('.conf.tint-original')
KEYS = ['gtk-theme', 'color-scheme', 'accent-color', 'icon-theme', 'font-name']
COLORS = dict(blue='3584e4', teal='219c97', green='3a944a', yellow='c88800',
              orange='ed5b00', red='e62d42', pink='d56199', purple='9141ac', slate='6f8396')


def palette(pix):
    tiny = pix.scale_simple(48, 32, GdkPixbuf.InterpType.BILINEAR)
    buf = tiny.get_pixels()
    pixels = [buf[i:i+3] for i in range(0, len(buf), tiny.get_n_channels())]
    light = sum(.299*r+.587*g+.114*b for r,g,b in pixels)/len(pixels)
    buckets = {}
    for rgb in pixels:
        h,s,v = colorsys.rgb_to_hsv(*(x/255 for x in rgb))
        k = round(h*24)%24
        buckets[k] = buckets.get(k, 0) + s*s*v
    hue = max(buckets, key=buckets.get)/24
    rgb = colorsys.hsv_to_rgb(hue, .58 if sum(buckets.values()) > 8 else .12, .96 if light < 140 else .73)
    return int(light < 140), '#' + bytes(round(x*255) for x in rgb).hex()


def nearest(hexcode):
    def distance(c):
        return sum((a-b)**2 for a,b in zip(bytes.fromhex(hexcode[1:]), bytes.fromhex(COLORS[c])))
    return min(COLORS, key=distance)


def wallpaper_config(old, path):
    if any(c in str(path) for c in '\n#,{}'):
        raise ValueError('Unsupported wallpaper path')
    if not old.strip():
        old = 'wallpaper {\n    monitor =\n    path = default\n    fit_mode = cover\n}\n'
    result, count = re.subn(r'(?m)^([ \t]*path[ \t]*=[ \t]*).*$', lambda m:m[1]+str(path), old)
    if count != 1:
        raise ValueError('Tint supports one Hyprpaper wallpaper block.')
    return result


def refresh(path):
    try:
        return live_refresh(path)
    except (OSError, subprocess.TimeoutExpired):
        return 'Saved. Sign in again to refresh Hyprpaper.'


def live_refresh(path):
    result = subprocess.run(['hyprctl','hyprpaper','wallpaper',','+str(path)+',cover'],
                            capture_output=True, text=True, timeout=5)
    if result.returncode or 'error' in (result.stdout+result.stderr).lower():
        return 'Saved. Sign in again to refresh Hyprpaper.'
    return 'Applied successfully.'


def login(color, data):
    # Pass a fixed program directly so root never imports from the project directory.
    result = subprocess.run(['pkexec','/usr/bin/python3','-I','-c',
                             (HERE/'login.py').read_text(),color], input=data, capture_output=True)
    if result.returncode:
        raise RuntimeError('Login update failed. ' + (result.stderr.decode().strip().split('\n')[-1] or 'Check authorization.'))


def choices(values, current):
    values = list(dict.fromkeys([current, *values]))
    return Gtk.DropDown.new_from_strings(values)


def installed(folder, marker):
    roots = [Path('/usr/share')/folder, Path.home()/('.'+folder), Path(GLib.get_user_data_dir())/folder]
    return sorted({p.name for root in roots for p in root.glob('*') if (p/marker).exists()})


class Tint(Gtk.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title='Tint', default_width=620, default_height=730)
        self.settings = Gio.Settings.new('org.gnome.desktop.interface')
        get = self.settings.get_string
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        for side in ('start','end','top','bottom'):
            getattr(box,'set_margin_'+side)(18)
        scroll = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER)
        scroll.set_child(box)
        self.set_child(scroll)
        page = box

        def row(label, *items):
            line = Gtk.Box(spacing=8)
            line.append(Gtk.Label(label=label, xalign=0, hexpand=True))
            for item in items:
                line.append(item)
            page.append(line)

        def button(label, fn):
            b = Gtk.Button(label=label)
            b.connect('clicked', fn)
            return b

        self.view = Gtk.DropDown.new_from_strings(['Desktop', 'Sunrise login', 'Wi-Fi', 'Battery', 'Notifications'])
        row('Live preview · simulation', self.view, button('Choose image…', self.choose))
        self.picture = Gtk.DrawingArea(content_height=260, vexpand=True)
        self.picture.set_draw_func(preview.draw, self)
        box.append(self.picture)
        tabs = Gtk.Notebook(scrollable=True)
        box.append(tabs)

        def tab(title):
            page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=7)
            for side in ('start','end','top','bottom'):
                getattr(page,'set_margin_'+side)(10)
            tabs.append_page(page,Gtk.Label(label=title))
            return page

        page = tab('Appearance')
        self.auto = Gtk.Switch(active=True, valign=Gtk.Align.CENTER)
        row('Match wallpaper', self.auto)
        self.mode = Gtk.DropDown.new_from_strings(['Light','Dark'])
        self.color = Gtk.ColorDialogButton(dialog=Gtk.ColorDialog(with_alpha=False))
        row('Appearance', self.mode, self.color)
        self.theme = choices(['Adwaita','HighContrast']+installed('themes','gtk-3.0'), get('gtk-theme'))
        self.icons = choices(installed('icons','index.theme'),get('icon-theme'))
        self.font = Gtk.FontDialogButton(dialog=Gtk.FontDialog())
        from gi.repository import Pango
        self.font.set_font_desc(Pango.FontDescription.from_string(get('font-name')))
        row('GTK theme', self.theme)
        row('Icons', self.icons)
        row('Interface font', self.font)
        page = tab('Waybar')
        root = CONF.parent.parent
        self.bar = Gtk.Switch(valign=Gtk.Align.CENTER)
        self.preset = Gtk.DropDown.new_from_strings(arch.PRESETS)
        self.position = Gtk.DropDown.new_from_strings(['Top','Bottom'])
        self.height = Gtk.SpinButton.new_with_range(34,64,1)
        self.radius = Gtk.SpinButton.new_with_range(0,30,1)
        self.height.set_value(44)
        self.radius.set_value(5)
        row('Theme Arch-Btw taskbar', self.bar)
        row('Shared palette',self.preset)
        row('Position',self.position)
        row('Height in pixels',self.height)
        row('Corner radius',self.radius)
        page = tab('Arch-Btw')
        self.windows = Gtk.Switch(valign=Gtk.Align.CENTER)
        self.menus = Gtk.Switch(valign=Gtk.Align.CENTER)
        self.rounding = Gtk.SpinButton.new_with_range(0,30,1)
        self.rounding.set_value(6)
        row('Match Rofi, Alt+Tab and bar popups',self.menus)
        row('Match Hyprland window borders',self.windows)
        row('Window corner radius',self.rounding)
        page.append(Gtk.Label(label='Uses the Waybar palette. Turn off a group and apply to restore it.',wrap=True))
        saved = CONF.with_name('tint-arch.json')
        managed = json.loads(saved.read_text()) if saved.exists() else {}
        for toggle, name in [(self.bar,arch.STYLE),(self.windows,arch.LUA),(self.menus,arch.ROFI)]:
            toggle.set_active(name in managed)
            if not (root/name).is_file():
                toggle.set_sensitive(False)
                toggle.set_tooltip_text('Missing '+name)
        prefs = CONF.with_name('tint-controls.json')
        if prefs.exists():
            opt = json.loads(prefs.read_text())
            self.preset.set_selected(opt['palette'][0])
            self.position.set_selected(int(opt['position']=='bottom'))
            for key in ('height','radius','rounding'):
                getattr(self,key).set_value(opt[key])
        self.editor = editor.Editor(self,root,managed,opt if prefs.exists() else {},tab)
        page = box
        tabs.connect('switch-page',lambda _tabs,_page,index:
                     self.view.set_selected(0) if index in (1,2,3,4) else None)
        self.sync = Gtk.Switch(valign=Gtk.Align.CENTER)
        row('Also update Sunrise login for all users', self.sync)
        self.status = Gtk.Label(wrap=True, max_width_chars=48, xalign=0)
        box.append(self.status)
        apply = button('Apply all', lambda *_:self.run(False))
        apply.add_css_class('suggested-action')
        row('', button('Restore desktop', lambda *_:self.run(True)),
            button('Restore login', lambda *_:self.restore_login()),
            button('Apply Arch-Btw only', lambda *_:self.run(False, True)), apply)
        self.auto.connect('notify::active', self.match)
        for widget, prop in [(self.view,'selected'),(self.mode,'selected'),(self.color,'rgba'),
                             (self.font,'font-desc'),(self.position,'selected'),(self.preset,'selected'),
                             (self.height,'value'),(self.radius,'value'),(self.rounding,'value'),
                             (self.bar,'active'),(self.menus,'active'),(self.windows,'active')]:
            widget.connect('notify::'+prop, lambda *_:self.picture.queue_draw())
        self.load(HERE/'demo.png')
        if CONF.exists():
            match = re.search(r'(?m)^\s*path\s*=\s*(.+)$',CONF.read_text())
            if match:
                current = Path(match[1].strip()).expanduser()
                if current.is_file():
                    try:
                        self.load(current)
                    except GLib.Error:
                        self.status.set_text('Could not read wallpaper. Showing demo image.')
        if prefs.exists() and not opt.get('auto',True):
            self.auto.set_active(False)
            self.mode.set_selected(int(opt['palette'][1]))
            rgba = Gdk.RGBA()
            rgba.parse(opt['palette'][2])
            self.color.set_rgba(rgba)

    def options(self):
        rgba = self.color.get_rgba()
        color = '#' + bytes(round(c*255) for c in (rgba.red,rgba.green,rgba.blue)).hex()
        return dict(editor=self.editor.ed,**{k:b.get_active() for k,b in self.editor.switches.items()},
                    bar=self.bar.get_active(), windows=self.windows.get_active(),
                    menus=self.menus.get_active(), auto=self.auto.get_active(),
                    palette=[self.preset.get_selected(),bool(self.mode.get_selected()),color],
                    position=['top','bottom'][self.position.get_selected()],
                    height=self.height.get_value_as_int(), radius=self.radius.get_value_as_int(),
                    rounding=self.rounding.get_value_as_int())

    def choose(self, *_):
        dialog = Gtk.FileDialog(title='Choose wallpaper')
        def done(d, result):
            try:
                self.load(Path(d.open_finish(result).get_path()))
            except GLib.Error as e:
                if not e.matches(Gtk.dialog_error_quark(), Gtk.DialogError.DISMISSED):
                    self.status.set_text(e.message)
            except Exception as e:
                self.status.set_text(str(e))
        dialog.open(self, None, done)

    def load(self, path):
        pix = GdkPixbuf.Pixbuf.new_from_file(str(path)).apply_embedded_orientation()
        self.pix = pix
        self.picture.queue_draw()
        self.match()
        self.status.set_text(path.name+'  ·  Preview only until you apply')

    def match(self, *_):
        auto = self.auto.get_active()
        self.mode.set_sensitive(not auto)
        self.color.set_sensitive(not auto)
        if auto:
            mode, color = palette(self.pix)
            self.mode.set_selected(mode)
            rgba = Gdk.RGBA()
            rgba.parse(color)
            self.color.set_rgba(rgba)

    def restore_login(self):
        try:
            login('restore', b'')
            self.status.set_text('Original Sunrise login selected.')
        except Exception as e:
            self.status.set_text(str(e))

    def panel_status(self,commit):
        notes = []
        if arch.L1 in commit.panels:
            notes.append('Reopen L1p0 menus or restart them to refresh.')
        if arch.SWAY in commit.panels:
            try:
                subprocess.run(['swaync-client','--reload-css','--skip-wait'],check=True,
                               timeout=2,capture_output=True)
            except (OSError,subprocess.SubprocessError):
                notes.append('Restart SwayNC to load its new style.')
            else:
                notes.append('Restart SwayNC if the stylesheet path changed.')
        return ''.join(' '+note for note in notes)

    def run(self, restore, arch_only=False):
        state = CONF.with_name('tint-settings.json')
        try:
            options = self.options()
            commit = arch.plan(CONF.parent.parent, None if restore else options)
            prefs = CONF.with_name('tint-controls.json')
            if arch_only:
                CONF.parent.mkdir(parents=True, exist_ok=True)
                changed = commit()
                arch.replace(prefs,json.dumps(options))
                self.status.set_text(('Arch-Btw applied.' if not changed or arch.reload_bar()
                                     else 'Arch-Btw saved. Restart Waybar with Super+Shift+B.') + self.panel_status(commit))
                return
            if restore:
                if not state.exists() and CONF.with_name('tint-arch.json').exists():
                    changed = commit()
                    prefs.unlink(missing_ok=True)
                    for toggle in (self.bar,self.windows,self.menus,*self.editor.switches.values()):
                        toggle.set_active(False)
                    if changed:
                        arch.reload_bar()
                    self.status.set_text('Arch-Btw restored.' + self.panel_status(commit))
                    return
                if not state.exists():
                    raise ValueError('No desktop backup yet.')
                values = json.loads(state.read_text())
                if values.pop('existing'):
                    CONF.write_bytes(BACKUP.read_bytes())
                else:
                    CONF.unlink(missing_ok=True)
                message = 'Desktop restored. Sign in again to reload the wallpaper.'
            else:
                color = options['palette'][2]
                data = self.pix.save_to_bufferv('png', [], [])[1]
                path = CONF.parent / 'tint-wallpaper.png'
                old = CONF.read_text() if CONF.exists() else ''
                config = wallpaper_config(old, path)
                CONF.parent.mkdir(parents=True, exist_ok=True)
                if not state.exists():
                    if BACKUP.exists() or path.exists():
                        raise ValueError('Existing Tint files found. Check your Hyprpaper folder.')
                    if CONF.exists():
                        BACKUP.write_text(old)
                    state.write_text(json.dumps(dict(existing=CONF.exists(), **{
                        k:self.settings.get_string(k) for k in KEYS})))
                if self.sync.get_active():
                    login(color, data)
                path.write_bytes(data)
                CONF.write_text(config)
                values = dict(zip(KEYS, [self.theme.get_selected_item().get_string(),
                    ['prefer-light','prefer-dark'][self.mode.get_selected()], nearest(color),
                    self.icons.get_selected_item().get_string(),self.font.get_font_desc().to_string()]))
                message = refresh(path)
            for key, value in values.items():
                if not self.settings.set_string(key,value):
                    raise ValueError('Cannot change '+key)
            Gio.Settings.sync()
            changed = commit()
            if restore:
                prefs.unlink(missing_ok=True)
                for toggle in (self.bar,self.windows,self.menus,*self.editor.switches.values()):
                    toggle.set_active(False)
            else:
                arch.replace(prefs,json.dumps(options))
            if changed and not arch.reload_bar():
                message += ' Restart Waybar with Super+Shift+B.'
            self.status.set_text(message + self.panel_status(commit))
        except Exception as e:
            self.status.set_text(str(e))


def activate(app):
    win = Tint(app)
    if '--smoke' in sys.argv:
        win.auto.set_active(False)
        win.auto.set_active(True)
        app.quit()
    else:
        win.present()


if __name__ == '__main__':
    app = Gtk.Application(application_id='io.github.pzonTruong.Tint')
    app.connect('activate', activate)
    app.run(sys.argv[:1])
