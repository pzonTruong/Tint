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
from gi.repository import Gtk, Gdk, Gio, GdkPixbuf, GLib, Pango

from integrations import arch_btw as arch
import preview
import editor
import tint_storage
import live
import app_pages

HERE = Path(__file__).resolve().parent
def bar_sources():
    return tuple((HERE/name).read_bytes() for name in ('components.py','widgets.py','integrations/arch_btw.py'))


LOADED_BAR_SOURCES = bar_sources()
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


def login(color, data, style=None):
    # Pass a fixed program directly so root never imports from the project directory.
    result = subprocess.run(['pkexec','/usr/bin/python3','-I','-c',
                             (HERE/'login.py').read_text(),color,json.dumps(style)], input=data, capture_output=True)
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
        super().__init__(application=app, title='Tint', default_width=1160, default_height=740)
        if not getattr(app,'tint_style',False):
            install_style()
            app.tint_style = True
        self.set_size_request(480,420)
        self.settings = Gio.Settings.new('org.gnome.desktop.interface')
        get = self.settings.get_string
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        for side in ('start','end','top','bottom'):
            getattr(box,'set_margin_'+side)(18)
        self.pages = Gtk.Stack(hhomogeneous=False,vhomogeneous=False)
        self.pages.add_named(box,'main')
        self.set_child(self.pages)
        page = box

        def row(label, *items):
            line = Gtk.Box(spacing=8)
            line.append(Gtk.Label(label=label, xalign=0, hexpand=True,wrap=True))
            for item in items:
                line.append(item)
            page.append(line)

        def button(label, fn):
            b = Gtk.Button(label=label)
            b.connect('clicked', fn)
            return b

        self.stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE)
        root = CONF.parent.parent
        self.features = arch.detect(root)
        self.add_css_class('workspace' if self.features else 'studio')
        header = Gtk.HeaderBar()
        self.nav = Gtk.StackSwitcher(stack=self.stack)
        self.switcher = self.nav
        if self.features:
            self.switcher = Gtk.Label(label='Tint   /   Arch-Btw',css_classes=['heading'])
            self.nav.add_css_class('sections')
            self.nav.set_visible(False)
            box.append(self.nav)
        else:
            header.pack_start(Gtk.Label(label='Tint',css_classes=['heading'],margin_start=10))
        header.set_title_widget(self.switcher)
        self.set_titlebar(header)
        content = Gtk.Box(spacing=18,vexpand=True)
        # Let the window shrink below the combined minimum width of both panes.
        split = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.EXTERNAL,
                                   vscrollbar_policy=Gtk.PolicyType.AUTOMATIC,vexpand=True)
        split.set_child(content)
        box.append(split)
        left = Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=10,hexpand=True)
        content.append(left)
        content.append(self.stack)
        self.stack.set_hexpand(False)
        self.stack.set_size_request(430,-1)
        self.stack.set_vexpand(True)
        toolbar = Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=6)
        left.append(toolbar)
        page = toolbar
        views = ['Desktop', 'Sunrise login']
        self.panel_keys = []
        if 'panels' in self.features:
            self.panel_keys.extend(['network','battery'])
            views.extend(['Wi-Fi','Battery'])
        if 'notifications' in self.features:
            self.panel_keys.append('notifications')
            views.append('Notifications')
        self.view = Gtk.DropDown.new_from_strings(views)
        self.choose_button = button('Choose image…',self.choose)
        preview_controls = Gtk.Box(spacing=8,hexpand=True)
        self.preview_toggle = Gtk.ToggleButton(icon_name='view-reveal-symbolic',active=True,
                                               tooltip_text='Show or hide the preview')
        def toggle_preview(b):
            self.picture.set_visible(b.get_active())
            if not b.get_active():
                self.live.set_active(False)
        self.preview_toggle.connect('toggled',toggle_preview)
        preview_controls.append(self.preview_toggle)
        preview_controls.append(self.view)
        preview_controls.append(self.choose_button)
        toolbar.append(preview_controls)
        self.live = Gtk.ToggleButton(label='Live desktop')
        self.live.set_tooltip_text('Capture the monitor running Tint in memory until switched off')
        self.draft = Gtk.CheckButton(label='Show edits',sensitive=False)
        self.draft.set_tooltip_text('Composite live windows over the draft wallpaper and taskbar' if self.features else 'Show live windows over the draft wallpaper')
        self.panel_button = button('Open panel',self.open_panel)
        self.panel_button.set_visible(False)
        self.capture_row = Gtk.Box(spacing=8)
        for child in (self.live,self.draft,self.panel_button):
            self.capture_row.append(child)
        toolbar.append(self.capture_row)
        self.picture = Gtk.DrawingArea(content_height=200,vexpand=True)
        self.picture.set_draw_func(preview.draw,self)
        left.append(self.picture)
        self.status = Gtk.Label(wrap=True,wrap_mode=Pango.WrapMode.WORD_CHAR,lines=2,
                                ellipsize=Pango.EllipsizeMode.END,max_width_chars=48,xalign=0,
                                css_classes=['dim-label'])
        self.status.connect('notify::label',lambda b,_:b.set_tooltip_text(b.get_text()))
        left.append(self.status)

        def section(name,title):
            panel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=12,margin_end=8)
            viewport = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.AUTOMATIC,min_content_height=100)
            viewport.set_child(panel)
            self.stack.add_titled(viewport,name,title)
            return panel

        desktop = section('desktop','Appearance')
        destinations = {}
        if self.features:
            for key,title,available in [
                ('taskbar','Taskbar','bar' in self.features),
                ('widgets','Widgets','bar' in self.features),
                ('windows','Windows & menus',{'windows','menus'} & self.features),
                ('keys','Shortcuts','windows' in self.features),
                ('panels','Panels',self.panel_keys)]:
                destinations[key] = section(key,title) if available else None
        greeter = section('login','Login')
        if self.features:
            pages = list(self.stack.get_pages())
            names = [item.get_name() for item in pages]
            self.compact_nav = Gtk.DropDown.new_from_strings([item.get_title() for item in pages])
            self.compact_nav.set_visible(True)
            box.prepend(self.compact_nav)
            self.compact_nav.connect('notify::selected',lambda b,_:self.stack.set_visible_child_name(names[b.get_selected()]))
            self.stack.connect('notify::visible-child-name',lambda b,_:self.compact_nav.set_selected(names.index(b.get_visible_child_name())))
        def card(parent,title):
            fields = Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=9)
            for side in ('start','end','top','bottom'):
                getattr(fields,'set_margin_'+side)(12)
            label = Gtk.Label(label=title,xalign=0)
            label.add_css_class('heading')
            fields.append(label)
            frame = Gtk.Frame(css_classes=['sheet'])
            frame.set_child(fields)
            parent.append(frame)
            return fields

        page = card(desktop,'Color scheme')
        self.auto = Gtk.Switch(active=True, valign=Gtk.Align.CENTER)
        row('Match wallpaper', self.auto)
        self.mode = Gtk.DropDown.new_from_strings(['Light','Dark'])
        self.color = Gtk.ColorDialogButton(dialog=Gtk.ColorDialog(with_alpha=False))
        if self.features:
            row('Mode and accent', self.mode, self.color)
        else:
            self.appearance_controls(page)
        page = card(desktop,'Interface')
        self.theme = choices(['Adwaita','HighContrast']+installed('themes','gtk-3.0'), get('gtk-theme'))
        self.icons = choices(installed('icons','index.theme'),get('icon-theme'))
        self.font = Gtk.FontDialogButton(dialog=Gtk.FontDialog())
        self.font.set_font_desc(Pango.FontDescription.from_string(get('font-name')))
        row('GTK theme', self.theme)
        row('Icons', self.icons)
        row('Interface font', self.font)
        self.editor = None
        prefs = self.preferences_path()
        opt = {}
        if self.features:
            def tab(title):
                target = {'Arch-Btw':'windows','Arch-Btw shortcuts':'keys','Panels':'panels',
                          'Widgets':'widgets','Component icons':'widgets'}.get(title,'taskbar')
                parent = destinations[target]
                if title == 'Waybar' and parent is None:
                    parent = desktop
                titles = {'Waybar':'Waybar' if destinations['taskbar'] else 'Shared palette',
                          'Arch-Btw':'Windows and menus','Style':'Taskbar style',
                          'Layout':'Components','Panels':'Popups and notifications'}
                fields = card(parent if parent is not None else Gtk.Box(),titles.get(title,title))
                if title=='Layout' and parent is not None:
                    parent.reorder_child_after(fields.get_parent(),None)
                return fields
            page = tab('Waybar')
            self.bar = Gtk.Switch(valign=Gtk.Align.CENTER)
            self.preset = Gtk.DropDown.new_from_strings(arch.PRESETS)
            self.position = Gtk.DropDown.new_from_strings(['Top','Bottom'])
            self.height = Gtk.SpinButton.new_with_range(34,64,1)
            self.radius = Gtk.SpinButton.new_with_range(0,30,1)
            self.height.set_value(44)
            self.radius.set_value(5)
            row('Shared palette',self.preset)
            row('Position',self.position)
            row('Height in pixels',self.height)
            row('Corner radius',self.radius)
            if 'bar' not in self.features:
                for control in (self.position,self.height,self.radius):
                    control.get_parent().set_visible(False)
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
            if prefs.exists():
                opt = json.loads(prefs.read_text())
                self.preset.set_selected(opt['palette'][0])
                self.position.set_selected(int(opt['position']=='bottom'))
                for key in ('height','radius','rounding'):
                    getattr(self,key).set_value(opt[key])
                self.windows.set_active(arch.LUA in managed and opt.get('windows',True))
            for toggle,feature in [(self.bar,'bar'),(self.windows,'windows'),(self.menus,'menus')]:
                if feature not in self.features:
                    toggle.set_active(False)
                    toggle.set_sensitive(False)
                    if toggle.get_parent():
                        toggle.get_parent().set_visible(False)
            self.rounding.get_parent().set_visible('windows' in self.features)
            self.editor = editor.Editor(self,root,managed,opt if prefs.exists() else {},tab)
            desktop.append(button("Check Arch-Btw dependencies",self.check_packages))
        elif prefs.exists():
            opt = json.loads(prefs.read_text())
        self.greeter = editor.Greeter(self,CONF.with_name('tint-login.json'),
                                     lambda title:card(greeter,title))
        self.sync = Gtk.Switch(valign=Gtk.Align.CENTER)
        page = desktop
        row('Also apply login settings for all users',self.sync)
        greeter.append(Gtk.Label(label='Sunrise changes affect all users. The login image becomes publicly readable.',wrap=True,xalign=0))
        box.append(Gtk.Separator())
        page = box
        self.restore = button('Restore desktop',lambda *_:self.restore_login() if self.on_login() else self.run(True))
        self.apply_arch = button('Apply Arch-Btw only',lambda *_:self.run(False,True))
        self.apply = button('Apply desktop',lambda *_:self.apply_login() if self.on_login() else self.run(False))
        self.apply.add_css_class('suggested-action')
        actions = Gtk.Box(spacing=8)
        actions.append(self.restore)
        actions.append(Gtk.Box(hexpand=True))
        self.apply_arch.set_visible(bool(self.features))
        actions.append(self.apply_arch)
        actions.append(self.apply)
        box.append(actions)
        self.stream = live.Stream(self)
        self.live.connect('toggled',self.live_changed)
        self.draft.connect('toggled',lambda *_:self.picture.queue_draw())
        self.stack.connect('notify::visible-child-name',self.section_changed)
        self.view.connect('notify::selected',self.preview_changed)

        self.content = content
        self.toolbar = toolbar
        self.preview_box = left
        self.main_box = box
        self.connect('realize',lambda w:w.get_surface().connect('layout',self.responsive))
        self.auto.connect('notify::active', self.match)
        controls = [(self.view,'selected'),(self.mode,'selected'),(self.color,'rgba'),
                    (self.font,'font-desc')]
        if self.features:
            controls.extend([(self.position,'selected'),(self.preset,'selected'),
                             (self.height,'value'),(self.radius,'value'),(self.rounding,'value'),
                             (self.bar,'active'),(self.menus,'active'),(self.windows,'active')])
        for widget, prop in controls:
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

        self.app_pages = app_pages.AppPages(self,header,root/"tint"/"preferences.json")

    def appearance_controls(self,page):
        modes = Gtk.Box(spacing=10,homogeneous=True)
        page.append(modes)
        self.mode_buttons = []
        for i,(name,icon) in enumerate([('Light','weather-clear-symbolic'),('Dark','weather-clear-night-symbolic')]):
            choice = Gtk.Button(css_classes=['scheme'])
            content = Gtk.Box(spacing=9,halign=Gtk.Align.CENTER)
            content.append(Gtk.Image(icon_name=icon,pixel_size=20))
            content.append(Gtk.Label(label=name))
            choice.set_child(content)
            def select_mode(_,index=i):
                self.auto.set_active(False)
                self.mode.set_selected(index)
            choice.connect('clicked',select_mode)
            self.mode_buttons.append(choice)
            modes.append(choice)
        def sync_mode(*_):
            for i,choice in enumerate(self.mode_buttons):
                if self.mode.get_selected()==i:
                    choice.add_css_class('selected')
                else:
                    choice.remove_css_class('selected')
        self.mode.connect('notify::selected',sync_mode)
        sync_mode()
        heading = Gtk.Box(spacing=10,margin_top=6)
        heading.append(Gtk.Label(label='Accent color',xalign=0,hexpand=True))
        self.hex_label = Gtk.Label(css_classes=['dim-label'])
        heading.append(self.hex_label)
        heading.append(self.color)
        page.append(heading)
        self.swatches = {}
        colors = Gtk.Box(spacing=6,homogeneous=True)
        page.append(colors)
        for name,value in COLORS.items():
            swatch = Gtk.Button(tooltip_text=name.title(),css_classes=['swatch',name])
            def pick(_,code=value):
                self.auto.set_active(False)
                self.color.set_rgba(editor.rgba('#'+code))
            swatch.connect('clicked',pick)
            self.swatches[value] = swatch
            colors.append(swatch)
        def sync_color(*_):
            code = editor.hexcode(self.color)
            self.hex_label.set_text(code.upper())
            for value,swatch in self.swatches.items():
                swatch.set_label('✓' if code=='#'+value else '')
        self.color.connect('notify::rgba',sync_color)
        sync_color()

    def responsive(self,surface,width,height):
        # Keep the split stable when the active panel or status text changes.
        if getattr(self,'_layout_size',None)==(width,height):
            return
        self._layout_size = (width,height)
        if self.features:
            compact = width < max(850,self.nav.measure(Gtk.Orientation.HORIZONTAL,-1).minimum+40)
            self.nav.set_visible(not compact)
            self.compact_nav.set_visible(compact)
        short = height < 620
        margin = 10 if width < 650 or short else 18
        for side in ('start','end','top','bottom'):
            getattr(self.main_box,'set_margin_'+side)(margin)
        available = width - 2*margin
        controls = max(452, min(490, int(available*.40)))
        stacked = available < controls+394 or height > width*.90
        horizontal = Gtk.Orientation.HORIZONTAL
        vertical = Gtk.Orientation.VERTICAL
        self.content.set_orientation(vertical if stacked else horizontal)
        self.content.set_spacing(10 if stacked else 18)
        self.stack.set_size_request(-1 if stacked else controls,-1)
        self.toolbar.set_orientation(horizontal if stacked and available>=720 else vertical)
        self.preview_box.set_valign(Gtk.Align.START if stacked else Gtk.Align.CENTER)
        self.preview_box.set_vexpand(False)
        self.preview_box.set_spacing(6 if short else 10)
        self.picture.set_vexpand(False)
        if stacked:
            preview_height = min(available*9/16,height*.4,max(80,height-395-(50 if self.features else 0)))
        else:
            preview_height = min((available-controls-18)*9/16,max(88,height-(320 if self.features else 275)))
        self.picture.set_content_height(int(preview_height))
        self.apply_arch.set_label('Arch-Btw only' if width<590 else 'Apply Arch-Btw only')
        if not self.on_login():
            self.apply.set_label('Apply' if width<540 else 'Apply desktop')
            self.restore.set_label('Restore' if width<540 else 'Restore desktop')
        self.apply_arch.set_tooltip_text('Apply Arch-Btw settings only')
        if self.editor:
            self.editor.adapt(width,height)

    def preferences_path(self):
        return (CONF.with_name('tint-controls.json') if self.features
                else CONF.parent.parent/'tint/appearance.json')

    def options(self):
        rgba = self.color.get_rgba()
        color = '#' + bytes(round(c*255) for c in (rgba.red,rgba.green,rgba.blue)).hex()
        if not self.editor:
            return dict(auto=self.auto.get_active(),palette=[0,bool(self.mode.get_selected()),color])
        return dict(editor=self.editor.ed,**{k:b.get_active() for k,b in self.editor.switches.items()},
                    bar=self.bar.get_active(), windows=self.windows.get_active(),
                    menus=self.menus.get_active(), auto=self.auto.get_active(),
                    palette=[self.preset.get_selected(),bool(self.mode.get_selected()),color],
                    position=['top','bottom'][self.position.get_selected()],
                    height=self.height.get_value_as_int(), radius=self.radius.get_value_as_int(),
                    rounding=self.rounding.get_value_as_int())

    def live_changed(self,*_):
        enabled = self.live.get_active()
        self.draft.set_sensitive(enabled)
        self.stream.clear()
        if enabled:
            self.preview_toggle.set_active(True)
            self.status.set_text('Live monitor · Tint is masked. Frames stay in memory.')
            self.stream.poll()
        else:
            self.status.set_text('Screen capture off · Design preview')

    def check_packages(self,*_):
        try:
            report = live.dependencies(CONF.parent.parent)
        except (OSError,subprocess.SubprocessError):
            report = 'Could not query pacman.'
        dialog = Gtk.Window(transient_for=self,modal=True,title='Arch-Btw dependencies',
                            default_width=530,default_height=480)
        scroll = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER)
        label = Gtk.Label(label=report,wrap=True,wrap_mode=Pango.WrapMode.WORD_CHAR,selectable=True,xalign=0,yalign=0,
                          margin_top=18,margin_bottom=18,margin_start=18,margin_end=18)
        scroll.set_child(label)
        dialog.set_child(scroll)
        dialog.present()

    def open_panel(self,*_):
        import shutil
        index = self.view.get_selected()-2
        if not 0 <= index < len(self.panel_keys):
            return
        key = self.panel_keys[index]
        if self.live.get_active():
            self.draft.set_active(False)
        try:
            if key=='notifications':
                live.command('swaync-client','--toggle-panel','--skip-wait')
            elif shutil.which('l1p0-menus'):
                live.command('l1p0-menus','--toggle',key)
            elif key=='network':
                subprocess.Popen(['nm-connection-editor'])
            else:
                self.status.set_text(' · '.join(self.stream.data.get('battery',['UPower unavailable'])))
        except (OSError,subprocess.SubprocessError):
            self.status.set_text('Check that '+('SwayNC' if key=='notifications' else 'L1p0-Menus')+' is running.')

    def on_login(self):
        return self.stack.get_visible_child_name() == 'login'

    def section_changed(self,*_):
        active = self.on_login()
        if active:
            self.live.set_active(False)
        self.capture_row.set_visible(not active)
        panel_page = self.stack.get_visible_child_name() == 'panels'
        self.view.set_selected(1 if active else 2 if panel_page else 0)
        narrow = 0 < self.get_width() < 540
        self.apply.set_label('Apply login screen' if active else 'Apply' if narrow else 'Apply desktop')
        self.restore.set_label('Restore login' if active else 'Restore' if narrow else 'Restore desktop')
        self.apply_arch.set_visible(bool(self.features) and not active)
        self.choose_button.set_visible(not active)
        self.status.set_text('Sunrise preview · Changes require authorization' if active else 'Preview only until you apply')

    def preview_changed(self,*_):
        view = self.view.get_selected()
        self.panel_button.set_visible(view in (2,3,4))
        if view >= 2 and self.live.get_active():
            self.draft.set_active(True)
        self.stream.last = 0
        if (view==1) != self.on_login():
            self.stack.set_visible_child_name('login' if view==1 else 'panels' if view>=2 else 'desktop')
            self.view.set_selected(view)

    def choose(self, *_, login_only=False):
        dialog = Gtk.FileDialog(title='Choose wallpaper')
        def done(d, result):
            try:
                path = Path(d.open_finish(result).get_path())
                if login_only:
                    pix = GdkPixbuf.Pixbuf.new_from_file(str(path)).apply_embedded_orientation()
                    self.greeter.set_image(path,pix)
                else:
                    self.load(path)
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
        self.status.set_text(('Sample wallpaper' if path == HERE/'demo.png' else path.name)+'  ·  Preview only until you apply')

    def match(self, *_):
        auto = self.auto.get_active()
        self.mode.set_sensitive(not auto)
        self.color.set_sensitive(not auto)
        if not self.features:
            self.color.set_tooltip_text('Turn off Match wallpaper to pick a custom color' if auto else 'Custom accent color')
        if auto:
            mode, color = palette(self.pix)
            self.mode.set_selected(mode)
            rgba = Gdk.RGBA()
            rgba.parse(color)
            self.color.set_rgba(rgba)

    def save_login(self):
        style = self.greeter.values()
        accent = editor.hexcode(self.color) if style['follow'] else style['accent']
        pix = self.greeter.image or self.pix
        login(accent,pix.save_to_bufferv('png',[],[])[1],style)
        tint_storage.replace(self.greeter.path,json.dumps(dict(style=style,image=self.greeter.source)))

    def apply_login(self):
        try:
            self.save_login()
            self.status.set_text('Sunrise updated for the next login.')
        except Exception as e:
            self.status.set_text(str(e))

    def restore_login(self):
        try:
            login('restore', b'')
            self.greeter.path.unlink(missing_ok=True)
            self.greeter.reset()
            self.status.set_text('Original Sunrise login selected.')
        except Exception as e:
            self.status.set_text(str(e))

    def panel_status(self,commit):
        notes = []
        if arch.L1 in commit.panels:
            try:
                live.command('l1p0-menus','--reload-css')
            except (OSError,subprocess.SubprocessError):
                notes.append('Start L1p0-Menus to load the saved colors.')
        if arch.ANCHORS in commit.panels:
            try:
                live.command('l1p0-menus','--reload-config')
            except (OSError,subprocess.SubprocessError):
                notes.append('Reopen L1p0-Menus to refresh its position.')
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
            if self.features and not restore and bar_sources() != LOADED_BAR_SOURCES:
                raise ValueError('Tint was updated. Restart Tint before applying your changes.')
            options = self.options()
            if arch_only and not self.features:
                raise ValueError('Arch-Btw is unavailable.')
            commit = None
            if self.features:
                if arch.detect(CONF.parent.parent) != self.features:
                    raise ValueError('Desktop configuration changed. Restart Tint.')
                commit = arch.plan(CONF.parent.parent, None if restore else options, self.features)
            prefs = self.preferences_path()
            if arch_only:
                CONF.parent.mkdir(parents=True, exist_ok=True)
                changed = commit()
                tint_storage.replace(prefs,json.dumps(options))
                self.status.set_text(('Arch-Btw applied.' if not changed or arch.reload_bar()
                                     else 'Arch-Btw saved. Restart Waybar with Super+Shift+B.') + self.panel_status(commit))
                return
            if restore:
                if commit and not state.exists() and CONF.with_name('tint-arch.json').exists():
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
                    self.save_login()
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
            changed = commit() if commit else False
            if restore:
                prefs.unlink(missing_ok=True)
                if self.editor:
                    for toggle in (self.bar,self.windows,self.menus,*self.editor.switches.values()):
                        toggle.set_active(False)
            else:
                tint_storage.replace(prefs,json.dumps(options))
            if changed and not arch.reload_bar():
                message += ' Restart Waybar with Super+Shift+B.'
            self.status.set_text(message + (self.panel_status(commit) if commit else ""))
        except Exception as e:
            self.status.set_text(str(e))


def install_style():
    provider = Gtk.CssProvider()
    css = '''
    .sheet { border-radius: 14px; background: alpha(currentColor,0.035); border: 1px solid alpha(currentColor,0.11); }
    .sheet .heading { font-size: 1.12em; font-weight: 700; }
    .studio .scheme { padding: 12px; border-radius: 12px; background: alpha(currentColor,0.045); }
    .studio .scheme.selected { background: alpha(#49b8a3,0.19); box-shadow: inset 0 0 0 2px #49b8a3; }
    .studio .swatch { min-width: 26px; min-height: 30px; padding: 0; border-radius: 20px; color: white; font-weight: bold; }
    .studio .swatch:hover { box-shadow: inset 0 0 0 2px white; }
    .studio .suggested-action { background: #187766; color: white; }
    .sections { background: alpha(currentColor,0.055); padding: 5px; border-radius: 13px; }
    .sections button { border: none; box-shadow: none; border-radius: 9px; padding: 8px 10px; background: transparent; }
    .sections button:hover { background: alpha(currentColor,0.085); }
    .sections button:checked, .workspace .suggested-action { background: #6553aa; color: white; }
    '''
    css += ''.join('.studio .swatch.'+name+' { background: #'+value+'; }' for name,value in COLORS.items())
    provider.load_from_data(css.encode())
    Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(),provider,Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)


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
