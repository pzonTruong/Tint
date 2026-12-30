"""Native controls for Waybar and popup styling."""
import json
from datetime import datetime
from gi.repository import Gtk, Gdk, Pango, GLib, GObject
from integrations import arch_btw as arch
import widgets
import preview
import components as parts


def rgba(value):
    result = Gdk.RGBA()
    result.parse(value)
    return result


def hexcode(btn):
    c = btn.get_rgba()
    return '#' + bytes(round(x*255) for x in (c.red,c.green,c.blue)).hex()


def picker():
    return Gtk.ColorDialogButton(dialog=Gtk.ColorDialog(with_alpha=False))


def spin(lo,hi,value):
    field = Gtk.SpinButton.new_with_range(lo,hi,1)
    field.set_value(value)
    return field


class Editor:
    def __init__(self, win, root, managed, prefs, tab):
        self.win = win
        self.switches = {}
        self.loading = True
        self.ed = prefs.get('editor',{})
        self.ed.setdefault('colors',{})
        self.ed.setdefault('icons',{})
        self.ed.setdefault('clocks',{})
        self.ed.setdefault('tints',{})
        self.ed.setdefault('sizes',{})
        self.ed.setdefault('padding',{})
        self.ed.setdefault('edges',{})
        self.ed.setdefault('separators',{})
        self.initial = {}
        try:
            if 'bar' not in win.features:
                raise ValueError('Waybar unavailable')
            original = managed[arch.BAR][0] if arch.BAR in managed else (root/arch.BAR).read_text()
            config = json.loads(original)
            self.initial = parts.layout(config)
        except (ValueError,KeyError,OSError,TypeError):
            config = {}
        saved_layout = self.ed.get('layout',{})
        if not saved_layout:
            audio = config.get('group/audio',{}).get('modules',[])
            for part in ('previous','next','elapsed','duration'):
                if 'custom/audio-'+part in audio:
                    self.ed.setdefault('show_'+part,True)
            if 'cffi/tint-seek' in audio:
                self.ed.setdefault('show_progress',True)
            if 'custom/audio-play-pause' in audio:
                self.ed.setdefault('playback','Play / Pause')
        if saved_layout:
            self.ed.setdefault('show_title','custom/media' not in saved_layout.get('hidden',[]))
        self.ed['layout'] = parts.migrate(self.ed.get('layout',self.initial),self.initial) if self.initial else {}
        self.ed.setdefault('font','JetBrainsMono Nerd Font')
        self.ed.setdefault('size',14)
        self.ed.setdefault('spacing',config.get('spacing',2))
        self.ed.setdefault('icon_size',config.get('wlr/taskbar',{}).get('icon-size',20))

        def row(title,*fields,label_group=None):
            line = Gtk.Box(spacing=7)
            label = Gtk.Label(label=title,xalign=0,hexpand=label_group is None,wrap=True)
            if label_group is not None:
                label_group.add_widget(label)
            line.append(label)
            for field in fields:
                line.append(field)
            page.append(line)

        def button(title,fn):
            b = Gtk.Button(label=title)
            b.connect('clicked',fn)
            return b

        def dropdown(items,fn):
            b = Gtk.DropDown.new_from_strings(items)
            b.connect('notify::selected',fn)
            return b

        page = tab('Style')
        page.set_sensitive(bool(self.initial))
        font = Gtk.FontDialogButton(dialog=Gtk.FontDialog(),level=Gtk.FontLevel.FAMILY)
        font.set_font_desc(Pango.FontDescription.from_string(self.ed['font']))
        font.connect('notify::font-desc',lambda b,*_:self.set_field('font',b.get_font_desc().get_family()))
        row('Waybar font',font)
        for name,title,lo,hi in [('size','Font size · px',9,30),('icon_size','App icon size · px',10,48),('spacing','Module spacing · px',0,24)]:
            b = spin(lo,hi,self.ed[name])
            b.connect('value-changed',lambda b,k=name:self.set_field(k,b.get_value_as_int()))
            row(title,b)
        self.swatches = {}
        self.color_row(row,'bar','Taskbar')
        for key,title,lo,hi,default in [
                ('opacity','Bar opacity · %',0,100,100),
                ('app_opacity','App icon opacity · %',0,100,100),
                ('app_border','App border · px',0,8,0),
                ('app_radius','App corner radius · px',0,32,4)]:
            field = spin(lo,hi,self.ed.get(key,default))
            field.connect('value-changed',lambda b,k=key:self.set_field(k,b.get_value_as_int()))
            row(title,field)
        if 'windows' not in win.features:
            self.ed['blur'] = False
            self.ed['shortcuts'] = {}
        blur = Gtk.Switch(active=self.ed.get('blur',False))
        blur.connect('notify::active',lambda b,*_:self.set_field('blur',b.get_active()))
        row('Blur behind translucent bar',blur)
        blur.get_parent().set_visible('windows' in win.features)

        page = tab('Widgets')
        page.append(Gtk.Label(label='Add widgets in Edit layout. Weather sends your city to wttr.in. GitHub shows public commits today (UTC).',wrap=True,xalign=0))
        for key,title,hint in [('github','GitHub','Username'),('weather','Weather','City'),
                               ('picture','Picture or GIF','Local file path')]:
            field = Gtk.Entry(text=self.ed.get(key,''),placeholder_text=hint,width_chars=12,hexpand=True)
            field.connect('changed',lambda b,k=key:self.set_field(k,b.get_text()))
            if key=='picture':
                row(title,field,button('Browse…',lambda _,f=field:self.choose_file(f.set_text)))
            else:
                row(title,field)

        page = tab('Component icons')
        def pack(icons):
            updated = self.ed['icons'].copy()
            for key in widgets.PACK:
                updated.pop(key,None)
            updated.update(icons)
            self.set_field('icons',updated)
            self.select()
            pack_status.set_text(f'{len(icons)} icons selected' if icons else 'Original icons selected')
        row('Nerd Font',button('Use pack',lambda _:pack(widgets.PACK)),
            button('Original',lambda _:pack({})))
        row('External pack',button('Import JSON…',lambda _:self.choose_file(lambda path:pack(widgets.read_pack(path)))))
        pack_status = Gtk.Label(wrap=True,xalign=0)
        page.append(pack_status)

        page = tab('Arch-Btw shortcuts')
        page.get_parent().set_visible('windows' in win.features)
        page.append(Gtk.Label(label='Leave blank for the original binding. Check other Hyprland bindings for conflicts.',wrap=True,xalign=0))
        bindings = self.ed.setdefault('shortcuts',{})
        for title,default in arch.SHORTCUTS.items():
            field = Gtk.Entry(text=bindings.get(title,''),placeholder_text='SUPER + '+default,width_chars=16)
            field.connect('changed',lambda b,k=title:bindings.update({k:b.get_text().strip()}))
            row(title,field)
        page = tab('Layout')
        self.open_button = button('Edit layout…',self.open_layout)
        self.open_button.set_sensitive(bool(self.initial))
        row('Customize taskbar',win.bar,self.open_button)
        self.summary = Gtk.Label(xalign=0,wrap=True,css_classes=['dim-label'])
        self.summary.set_text('Install the Arch-Btw Waybar configuration to edit components.')
        page.append(self.summary)
        self.key = None
        self.history = []
        self.lanes = {}
        self.columns = {}
        self.counts = {}
        self.chips = {}
        self.rows = {}
        self.available = None
        self.removers = {}
        self.adders = {}
        self.marker = None
        self.dragging = None
        self.scroll_timer = None
        self.board = page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=10,
                                    margin_top=14,margin_bottom=14,margin_start=18,margin_end=18)
        win.pages.add_named(page,'layout')
        css = Gtk.CssProvider()
        load_css = getattr(css, "load_from_string", lambda text:css.load_from_data(text.encode()))
        load_css("""
        .tint-audio-tabs button { min-width: 0; padding: 5px 10px; }
        .tint-lane { background: alpha(currentColor,0.045); border-radius: 12px; padding: 8px; }
        .tint-item { border-top: 3px solid transparent; border-bottom: 3px solid transparent; }
        .tint-before { border-top-color: @theme_selected_bg_color; }
        .tint-after { border-bottom-color: @theme_selected_bg_color; }
        .tint-inner { background: alpha(currentColor,0.065); border-radius: 8px; }
        .tint-selected { background: alpha(@theme_selected_bg_color,0.26); }
        .tint-source { opacity: 0.38; }
        .tint-lane:drop(active) { background: alpha(@theme_selected_bg_color,0.10); }
        .tint-inner button { padding: 3px 6px; min-width: 22px; min-height: 26px; }
        """)
        Gtk.StyleContext.add_provider_for_display(win.get_display(),css,Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        self.undo_button = button('Undo',self.undo)
        self.undo_button.set_sensitive(False)
        self.done = button('Done',self.close_layout)
        self.done.add_css_class('suggested-action')
        title = Gtk.Box(spacing=8)
        self.layout_title = Gtk.Label(label='Taskbar layout',xalign=0,hexpand=True,css_classes=['title-2'])
        title.append(self.layout_title)
        for b in (self.undo_button,button('Reset layout',self.reset),self.done):
            title.append(b)
        page.append(title)
        self.instructions = Gtk.Label(label='Drag rows to reorder. Each column runs from top to bottom and appears left to right on the bar.',
                                      xalign=0,wrap=True,css_classes=['dim-label'])
        page.append(self.instructions)
        self.strip = Gtk.DrawingArea(content_height=56)
        self.strip.set_draw_func(preview.taskbar,win)
        page.append(self.strip)
        self.column_box = columns = Gtk.Box(spacing=10,homogeneous=True,vexpand=True)
        page.append(columns)
        for side in parts.SIDES[:3]:
            group = Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=5,css_classes=['tint-lane'])
            columns.append(group)
            self.counts[side] = Gtk.Label(xalign=0,css_classes=['heading'],hexpand=True)
            add = Gtk.MenuButton(label='+ Add',tooltip_text='Add to '+side)
            self.adders[side] = add
            head = Gtk.Box(spacing=4)
            head.append(self.counts[side])
            head.append(add)
            group.append(head)
            lane = Gtk.Box(orientation=Gtk.Orientation.VERTICAL,vexpand=True)
            scroll = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER,
                                        vexpand=True,min_content_height=76)
            scroll.set_child(lane)
            self.columns[side] = scroll
            self.lanes[side] = lane
            self.drop_target(scroll,side)
            group.append(scroll)

        page.append(Gtk.Separator())
        inspector = Gtk.Stack(vhomogeneous=True,hhomogeneous=True)
        page.append(inspector)
        inspector.add_named(Gtk.Label(label='Select a component to edit its appearance or position.',
                                      css_classes=['dim-label']),'hint')
        self.inspector = inspector
        self.detail = page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=6,
                                     halign=Gtk.Align.CENTER,css_classes=['tint-lane'])
        detail_labels = Gtk.SizeGroup(mode=Gtk.SizeGroupMode.HORIZONTAL)
        inspector.add_named(page,'settings')
        self.heading = Gtk.Label(xalign=0,css_classes=['heading'],hexpand=True,ellipsize=Pango.EllipsizeMode.END)
        top = Gtk.Box(spacing=6)
        top.append(self.heading)
        self.side = dropdown(['Left','Center','Right'],self.move)
        top.append(self.side)
        self.prev = button('↑',lambda *_:self.shift(-1))
        self.next = button('↓',lambda *_:self.shift(1))
        self.prev.set_tooltip_text('Move earlier')
        self.next.set_tooltip_text('Move later')
        top.append(self.prev)
        top.append(self.next)
        page.append(top)
        self.icon = Gtk.Entry(max_length=12,width_chars=9,placeholder_text='Default icon')
        self.icon.connect('changed',self.icon_changed)
        self.tint = picker()
        self.tint.connect('notify::rgba',self.tint_changed)
        self.default_color = button('Default color',self.clear_color)
        self.icon.set_hexpand(True)
        row('Icon or label',self.icon,self.tint,self.default_color,label_group=detail_labels)
        self.sizes = spin(8,44,14)
        self.padding = spin(0,40,10)
        for name in ('sizes','padding'):
            getattr(self,name).connect('value-changed',self.resize,name)
        self.pad_label = Gtk.Label(label='Padding (px)')
        row('Size (px)',self.sizes,self.pad_label,self.padding,
            button('Reset',self.reset_size),label_group=detail_labels)
        self.edge = dropdown(['Horizontal','Left','Right','Top','Bottom'],self.change_edge)
        self.separator = dropdown(['None','Left','Right','Both'],self.change_separator)
        row('Side',self.edge,Gtk.Label(label='Divider'),self.separator,label_group=detail_labels)
        self.clock_fields = {}
        for key,formats in parts.CLOCKS.items():
            labels = ['Original']+[datetime(2026,12,27,18,42,16).strftime(f) for f in formats]
            field = dropdown(labels,lambda b,_,k=key:self.clock(k,b.get_selected()))
            if key in self.ed['clocks']:
                field.set_selected(formats.index(self.ed['clocks'][key])+1)
            self.clock_fields[key] = field
            top.insert_child_after(field,self.heading)

        self.audio_settings = button('Audio…',lambda _:self.audio_window.present())
        top.insert_child_after(self.audio_settings,self.heading)
        self.audio_window = Gtk.Window(title='Audio visualizer',transient_for=win,
            modal=True,hide_on_close=True,destroy_with_parent=True,default_width=540,default_height=620)
        header = Gtk.HeaderBar(show_title_buttons=False)
        done = button('Done',lambda _:self.audio_window.close())
        done.add_css_class('suggested-action')
        header.pack_end(done)
        self.audio_window.set_titlebar(header)
        keys = Gtk.EventControllerKey()
        keys.connect('key-pressed',lambda _,key,*args:
                     (self.audio_window.close() or True) if key==Gdk.KEY_Escape else False)
        self.audio_window.add_controller(keys)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=14,
                      margin_top=16,margin_bottom=16,margin_start=18,margin_end=18)
        self.audio_window.set_child(box)
        self.audio_preview = Gtk.DrawingArea(content_height=58)
        self.audio_preview.set_draw_func(self.draw_audio)
        box.append(self.audio_preview)
        tabs = Gtk.Stack(vhomogeneous=False,transition_type=Gtk.StackTransitionType.CROSSFADE)
        box.append(Gtk.StackSwitcher(stack=tabs,halign=Gtk.Align.CENTER,css_classes=['tint-audio-tabs','linked']))
        scroll = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER,vexpand=True)
        scroll.set_child(tabs)
        box.append(scroll)
        box.append(Gtk.Label(label='Apply your taskbar layout to save changes.',wrap=True,
                             css_classes=['dim-label','caption']))

        def section(name):
            content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=12,
                              margin_start=6,margin_end=6,margin_top=6,margin_bottom=6)
            tabs.add_titled(content,name,name)
            return content

        def toggle(key,label,default=False):
            control = Gtk.Switch(active=self.ed.get(key,default),valign=Gtk.Align.CENTER)
            control.connect('notify::active',lambda b,*_:self.set_field(key,b.get_active()))
            row(label,control)
            return control

        page = section('Playback')
        toggle('show_title','Track title',True)
        modes = list(parts.PLAYBACK_MODES)
        self.playback = Gtk.DropDown.new_from_strings(modes)
        mode = self.ed.get('playback','Off')
        self.playback.set_selected(modes.index(mode) if mode in modes else 0)
        self.playback.connect('notify::selected',lambda b,*_:self.set_field('playback',modes[b.get_selected()]))
        row('Playback buttons',self.playback)
        self.show_previous = toggle('show_previous','Previous track')
        self.show_next = toggle('show_next','Next track')
        page.append(Gtk.Separator())
        sensitivity = spin(1,150,self.ed.get('sensitivity',1))
        sensitivity.connect('value-changed',lambda b:self.set_field('sensitivity',b.get_value_as_int()))
        row('Visualizer sensitivity · %',sensitivity)

        page = section('Text')
        self.title_width = spin(64,400,parts.title_width(self.ed))
        self.title_width.connect('value-changed',lambda b:self.set_field('title_width',b.get_value_as_int()))
        row('Track title width · px',self.title_width)
        self.title_speed = spin(5,150,self.ed.get('title_speed',30))
        self.title_speed.connect('value-changed',lambda b:self.set_field('title_speed',b.get_value_as_int()))
        row('Scroll speed · px/s',self.title_speed)
        self.title_delay = Gtk.SpinButton.new_with_range(0,10,0.05)
        self.title_delay.set_digits(2)
        self.title_delay.set_value(self.ed.get('title_delay',1.25))
        self.title_delay.connect('value-changed',lambda b:self.set_field('title_delay',round(b.get_value(),2)))
        row('Delay at each end · seconds',self.title_delay)
        page.append(Gtk.Label(label='Hover over a long title to pause scrolling. Move away to resume.',
                              wrap=True,xalign=0,css_classes=['dim-label']))
        page.append(Gtk.Separator())
        page.append(Gtk.Label(label='Font size in pixels and text color',xalign=0,css_classes=['heading']))
        self.label_fields = {}
        self.syncing_labels = False
        for part in parts.AUDIO_LABELS:
            size = spin(8,36,parts.label_size(self.ed,part))
            fill = picker()
            fill.set_tooltip_text(parts.AUDIO_PARTS[part]+' color')
            size.set_tooltip_text(parts.AUDIO_PARTS[part]+' font size')
            size.connect('value-changed',self.label_changed,part,'size')
            fill.connect('notify::rgba',lambda b,_,k=part:self.label_changed(b,k,'color'))
            self.label_fields[part] = (size,fill)
            row(parts.AUDIO_PARTS[part],size,fill,button('Reset',lambda _,k=part:self.reset_label(k)))

        page = section('Progress')
        self.show_elapsed = toggle('show_elapsed','Elapsed time')
        self.show_duration = toggle('show_duration','Total track duration')
        page.append(Gtk.Separator())
        self.show_progress = toggle('show_progress','Show progress bar')
        page.append(Gtk.Label(label='Click to jump or drag to preview a time. Release to seek.',
                              wrap=True,xalign=0,css_classes=['dim-label']))
        controls = Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=12)
        page.append(controls)
        self.show_progress.bind_property('active',controls,'sensitive',GObject.BindingFlags.SYNC_CREATE)
        page = controls
        self.seek_sizes = {}
        for key,label,low,high,default in parts.SEEK_SIZES:
            field = spin(low,high,self.ed.get(key,default))
            scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL,low,high,1)
            scale.set_hexpand(True)
            scale.set_adjustment(field.get_adjustment())
            field.connect('value-changed',lambda b,k=key:self.set_field(k,b.get_value_as_int()))
            self.seek_sizes[key] = field
            line = Gtk.Box(spacing=10)
            line.append(Gtk.Label(label=label,xalign=0,width_chars=11))
            line.append(scale)
            line.append(field)
            page.append(line)
        self.seek_color = picker()
        self.seek_color.connect('notify::rgba',self.seek_color_changed)
        row('Fill color',button('Use accent',self.reset_seek_color),self.seek_color)
        page.append(button('Reset progress style',self.reset_seek))

        page = section('Order')
        row('First item appears leftmost',button('Reset order',
            lambda _:self.set_field('audio_order',list(parts.AUDIO_PARTS))))
        self.audio_list = Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=2)
        page.append(self.audio_list)
        self.audio_rows = {}
        for key,title in parts.AUDIO_PARTS.items():
            line = Gtk.Box(spacing=6)
            name = Gtk.Label(label=title,xalign=0,hexpand=True)
            line.append(name)
            arrows = []
            for delta,icon,desc in [(-1,'go-up-symbolic','Move left'),(1,'go-down-symbolic','Move right')]:
                arrow = Gtk.Button(icon_name=icon,tooltip_text=desc+' · '+title)
                arrow.connect('clicked',lambda _,k=key,d=delta:self.move_audio(k,d))
                arrows.append(arrow)
                line.append(arrow)
            self.audio_rows[key] = (line,name,*arrows)
            self.audio_list.append(line)
        self.update_audio()

        page = tab('Panels')
        self.color_groups = [Gtk.SizeGroup(mode=Gtk.SizeGroupMode.HORIZONTAL) for _ in range(3)]
        headings = Gtk.Box(spacing=7,halign=Gtk.Align.END)
        for group,text in zip(self.color_groups,['Base','Text','Accent']):
            label = Gtk.Label(label=text,css_classes=['dim-label'])
            group.add_widget(label)
            headings.append(label)
        page.append(headings)
        for key,title in zip(parts.PANELS,['Wi-Fi','Battery','Notifications']):
            toggle = Gtk.Switch(valign=Gtk.Align.CENTER)
            path = arch.SWAY if key=='notifications' else arch.L1
            toggle.set_active(path in managed and prefs.get(key,False))
            if ('notifications' if path == arch.SWAY else 'panels') not in win.features:
                toggle.set_active(False)
                toggle.set_sensitive(False)
                toggle.set_tooltip_text('Requires the Arch-Btw L1p0-Menus stylesheet')
            self.switches[key] = toggle
            toggle.connect('notify::active',lambda b,_,k=key:self.focus(k) if b.get_active() else win.picture.queue_draw())
            self.color_row(row,key,title,toggle)
            toggle.get_parent().set_visible(key in win.panel_keys)
        page.append(Gtk.Label(label='Palette resets all three colors for a panel.',xalign=0))
        self.loading = False
        self.refresh()
        self.rebuild()
        for b,prop in [(win.mode,'selected'),(win.preset,'selected'),(win.color,'rgba')]:
            b.connect('notify::'+prop,self.refresh)
        self.refresh()

    def color_row(self,row,key,title,*extra):
        fields = []
        for name,desc in [('base','Background'),('text','Text'),('lavender','Accent')]:
            b = picker()
            b.set_tooltip_text(desc)
            b.connect('notify::rgba',self.custom,key,name)
            self.swatches[key,name] = b
            if key != 'bar':
                self.color_groups[len(fields)].add_widget(b)
            fields.append(b)
        reset = Gtk.Button(label='Palette')
        reset.connect('clicked',lambda *_:self.clear_palette(key))
        row(title,*extra,reset,*fields)

    def focus(self,key='bar'):
        if self.loading or (key != "bar" and key not in self.win.panel_keys):
            return
        if key=='bar':
            if self.win.live.get_active():
                self.win.draft.set_active(True)
            self.win.bar.set_active(True)
            self.win.view.set_selected(0)
        else:
            self.switches[key].set_active(True)
            self.win.view.set_selected(2+self.win.panel_keys.index(key))
        self.win.picture.queue_draw()
        self.strip.queue_draw()

    def refresh(self,*_):
        self.loading = True
        c = arch.colors(self.win.preset.get_selected(),self.win.mode.get_selected(),hexcode(self.win.color))
        for (key,name),b in self.swatches.items():
            b.set_rgba(rgba(self.ed['colors'].get(key,{}).get(name,c[name])))
        self.sync_seek_color()
        self.loading = False

    def custom(self,b,_,key,name):
        if not self.loading:
            self.ed['colors'].setdefault(key,{})[name] = hexcode(b)
            self.sync_seek_color()
            self.focus(key)

    def clear_palette(self,key):
        self.ed['colors'].pop(key,None)
        self.refresh()
        self.focus(key)

    def choose_file(self,callback):
        def selected(dialog,result):
            try:
                path = dialog.open_finish(result).get_path()
                if path:
                    callback(path)
            except GLib.Error:
                return
            except (OSError,ValueError) as exc:
                self.win.status.set_text(str(exc))
        Gtk.FileDialog().open(self.win,None,selected)

    def move_audio(self,key,delta):
        order = parts.audio_order(self.ed)
        index = order.index(key)
        if 0 <= index+delta < len(order):
            order.insert(index+delta,order.pop(index))
            self.set_field('audio_order',order)

    def update_audio(self):
        previous = None
        items = parts.audio_items(self.ed)
        for i,key in enumerate(parts.audio_order(self.ed)):
            line,name,up,down = self.audio_rows[key]
            self.audio_list.reorder_child_after(line,previous)
            previous = line
            active = any(parts.audio_part(item)==key for item in items)
            name.set_text(parts.AUDIO_PARTS[key]+('' if active else ' · hidden'))
            name.set_sensitive(active)
            up.set_sensitive(i>0)
            down.set_sensitive(i<len(self.audio_rows)-1)
        self.audio_preview.queue_draw()

    def seek_color_changed(self,field,*_):
        if not self.loading and not self.syncing_color:
            self.set_field('seek_color',hexcode(field))

    def reset_seek_color(self,*_):
        self.ed.pop('seek_color',None)
        self.sync_seek_color()
        self.audio_preview.queue_draw()
        self.focus()

    def label_changed(self,field,part,prop):
        if not self.syncing_labels:
            value = hexcode(field) if prop=='color' else field.get_value_as_int()
            self.set_field(part+'_'+prop,value)

    def reset_label(self,part):
        for prop in ('size','color'):
            self.ed.pop(part+'_'+prop,None)
        self.sync_labels()
        self.update_audio()
        self.focus()

    def sync_labels(self):
        self.syncing_labels = True
        for part,(size,fill) in self.label_fields.items():
            default = parts.AUDIO_LABELS[part][1]
            size.set_value(parts.label_size(self.ed,part))
            fill.set_rgba(rgba(self.ed.get(part+'_color',hexcode(self.swatches['bar',default]))))
        self.syncing_labels = False

    def sync_seek_color(self):
        self.sync_labels()
        self.syncing_color = True
        self.seek_color.set_rgba(rgba(self.ed.get('seek_color',hexcode(self.swatches['bar','lavender']))))
        self.syncing_color = False

    def reset_seek(self,*_):
        for key,_,_,_,default in parts.SEEK_SIZES:
            self.seek_sizes[key].set_value(default)
        self.reset_seek_color()

    def draw_audio(self,area,ctx,width,height):
        def ink(value,alpha=1):
            ctx.set_source_rgba(*(v/255 for v in bytes.fromhex(value[1:])),alpha)
        def color(key):
            return hexcode(self.swatches['bar',key])
        ink(color('base'))
        ctx.paint()
        ctx.select_font_face('JetBrainsMono Nerd Font')
        ctx.set_font_size(14)
        items = parts.audio_items(self.ed)
        labels = parts.audio_samples()
        sizes = []
        for key in items:
            part = parts.audio_part(key)
            ctx.set_font_size(parts.label_size(self.ed,part))
            if part=='title':
                sizes.append(parts.title_width(self.ed)-12)
            elif part=='progress':
                sizes.append(self.ed.get('seek_width',110))
            else:
                sizes.append(ctx.text_extents(labels[key]).x_advance)
        total = sum(sizes)+12*(len(items)-1)
        zoom = min(1,(width-20)/max(1,total))
        ctx.translate((width-total*zoom)/2,height/2)
        ctx.scale(zoom,zoom)
        for key,w in zip(items,sizes):
            if key=='cffi/tint-seek':
                fill = self.ed.get('seek_color',color('lavender'))
                thickness = self.ed.get('seek_height',4)
                ctx.set_line_width(thickness)
                ctx.set_line_cap(1)
                x = 8+(w-16)*0.42
                for end,opacity in ((w-8,0.24),(x,1)):
                    ink(fill,opacity)
                    ctx.move_to(8,0)
                    ctx.line_to(end,0)
                    ctx.stroke()
                ctx.arc(x,0,thickness/2+2,0,6.284)
                ctx.fill()
            else:
                part = parts.audio_part(key)
                default = parts.AUDIO_LABELS.get(part,(None,'text'))[1]
                ink(self.ed.get(part+'_color',color(default)))
                ctx.set_font_size(parts.label_size(self.ed,part))
                ctx.save()
                if part=='title':
                    ctx.rectangle(0,-height/2,w,height)
                    ctx.clip()
                ctx.move_to(0,parts.label_size(self.ed,part)*0.35)
                ctx.show_text(labels[key])
                ctx.restore()
            ctx.translate(w+12,0)

    def set_field(self,key,value):
        self.ed[key] = value
        self.update_audio()
        if key=='icon_size':
            self.ed['sizes'].pop('wlr/taskbar',None)
        if key in ('size','icon_size'):
            self.sync_labels()
            self.select()
        self.focus()

    def clock(self,key,index):
        if self.loading:
            return
        if index:
            self.ed['clocks'][key] = parts.CLOCKS[key][index-1]
        else:
            self.ed['clocks'].pop(key,None)
        self.focus()

    def adapt(self,width,height):
        narrow = width<660
        short = height<590
        self.instructions.set_visible(not short)
        self.board.set_spacing(5 if short else 10)
        self.strip.set_content_height(36 if short else 56)
        self.column_box.set_spacing(5 if narrow else 10)
        self.icon.set_width_chars(6 if narrow else 12)
        self.layout_title.set_text('Layout' if narrow else 'Taskbar layout')
        self.pad_label.set_text('Padding' if narrow else 'Padding (px)')
        self.default_color.set_label('Default' if narrow else 'Default color')
        for side in ('start','end','top','bottom'):
            getattr(self.board,'set_margin_'+side)(8 if narrow or short else 14)
        for add in self.adders.values():
            add.set_label('+' if narrow else '+ Add')

    def open_layout(self,*_):
        self.win.live.set_active(False)
        self.win.view.set_selected(0)
        self.win.switcher.set_visible(False)
        self.win.get_titlebar().set_title_widget(Gtk.Label(label='Tint',css_classes=['heading']))
        self.win.pages.set_visible_child_name('layout')
        self.done.grab_focus()
        if self.key not in self.chips:
            self.choose_key(next(iter(self.chips),None))
        self.strip.queue_draw()

    def close_layout(self,*_):
        self.clear_marker()
        self.win.pages.set_visible_child_name('main')
        self.win.status.set_text('Preview only · Choose Apply Arch-Btw only to save your layout.')
        self.win.get_titlebar().set_title_widget(self.win.switcher)
        self.win.switcher.set_visible(True)
        self.open_button.grab_focus()

    def clear_marker(self):
        if self.marker:
            widget,style = self.marker
            widget.remove_css_class(style)
            self.marker = None
        if self.scroll_timer is not None:
            GLib.source_remove(self.scroll_timer)
            self.scroll_timer = None

    def insertion(self,side,y):
        # Measure actual allocations, including the viewport's vertical offset.
        items = self.ed['layout'][side]
        offset = self.columns[side].get_vadjustment().get_value()
        for key in items:
            allocation = self.rows[key].get_allocation()
            if y+offset < allocation.y+allocation.height/2:
                return key
        return None

    def mark(self,side,y):
        items = self.ed['layout'][side]
        before = self.insertion(side,y)
        if before:
            marker = (self.rows[before],'tint-before')
        elif items:
            marker = (self.rows[items[-1]],'tint-after')
        else:
            marker = (self.lanes[side].get_first_child(),'tint-before')
        if self.marker != marker:
            if self.marker:
                self.marker[0].remove_css_class(self.marker[1])
            self.marker = marker
            marker[0].add_css_class(marker[1])

    def drop_target(self,scroll,side):
        target = Gtk.DropTarget.new(str,Gdk.DragAction.MOVE)
        def motion(_,x,y):
            if not self.dragging:
                return Gdk.DragAction(0)
            self.pointer = (side,y)
            self.mark(side,y)
            if self.scroll_timer is None:
                self.scroll_timer = GLib.timeout_add(35,self.auto_scroll)
            return Gdk.DragAction.MOVE
        def drop(_,value,x,y):
            self.clear_marker()
            if value != self.dragging or value not in self.chips:
                return False
            self.place(value,side,self.insertion(side,y))
            return True
        target.connect('motion',motion)
        target.connect('enter',motion)
        target.connect('leave',lambda *_:self.clear_marker())
        target.connect('drop',drop)
        scroll.add_controller(target)

    def auto_scroll(self):
        side,y = self.pointer
        scroll = self.columns[side]
        delta = -9 if y<24 else 9 if y>scroll.get_height()-24 else 0
        if delta:
            adj = scroll.get_vadjustment()
            adj.set_value(adj.get_value()+delta)
            self.mark(side,y)
        return True

    def drag_begin(self,source,drag,key):
        self.dragging = key
        badge = Gtk.Button(label=parts.NAMES.get(key,key),css_classes=['suggested-action'])
        Gtk.DragIcon.get_for_drag(drag).set_child(badge)
        self.rows[key].add_css_class('tint-source')

    def drag_end(self,*_):
        self.clear_marker()
        if self.dragging in self.rows:
            self.rows[self.dragging].remove_css_class('tint-source')
        self.dragging = None

    def build_row(self,key):
        name = parts.NAMES.get(key,key)
        item = Gtk.Box(orientation=Gtk.Orientation.VERTICAL,css_classes=['tint-item'])
        inner = Gtk.Box(css_classes=['tint-inner'])
        item.append(inner)
        handle = Gtk.Label(label='⠿',margin_start=7,css_classes=['dim-label'])
        handle.set_cursor_from_name('grab')
        inner.append(handle)
        edit = Gtk.Button(hexpand=True,tooltip_text='Edit '+name,css_classes=['flat'])
        edit.set_child(Gtk.Label(label=name,xalign=0,ellipsize=Pango.EllipsizeMode.END))
        edit.connect('clicked',lambda *_:self.choose_key(key))
        drag = Gtk.DragSource(actions=Gdk.DragAction.MOVE)
        drag.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
        drag.connect('prepare',lambda *_:Gdk.ContentProvider.new_for_value(key))
        drag.connect('drag-begin',self.drag_begin,key)
        drag.connect('drag-end',self.drag_end)
        inner.add_controller(drag)
        remove = Gtk.Button(icon_name='window-close-symbolic',tooltip_text='Remove '+name,css_classes=['flat'])
        remove.connect('clicked',lambda *_:self.place(key,'hidden'))
        inner.append(edit)
        inner.append(remove)
        self.rows[key] = item
        self.chips[key] = edit
        self.removers[key] = remove

    def rebuild(self):
        if not self.initial:
            return
        refresh_menu = self.available != tuple(self.ed['layout']['hidden'])
        if refresh_menu:
            self.available = tuple(self.ed['layout']['hidden'])
            self.add_items = {}
        positions = self.ed['layout']
        owners = {key:self.lanes[s] for s in self.lanes for key in positions[s]}
        self.summary.set_text('    ·    '.join(f'{s.title()}  {len(positions[s])}' for s in self.lanes))
        for key in list(self.rows):
            item = self.rows[key]
            parent = item.get_parent()
            if parent and parent is not owners.get(key):
                parent.remove(item)
            if key not in owners:
                del self.rows[key],self.chips[key],self.removers[key]
        for side,lane in self.lanes.items():
            self.counts[side].set_text(f'{side.title()}   {len(positions[side])}')
            if isinstance(lane.get_first_child(),Gtk.Label):
                lane.remove(lane.get_first_child())
            if not positions[side]:
                lane.append(Gtk.Label(label='Drop here',height_request=40,css_classes=['dim-label','tint-item']))
            previous = None
            for key in positions[side]:
                if key not in self.rows:
                    self.build_row(key)
                item = self.rows[key]
                if item.get_parent() is None:
                    lane.insert_child_after(item,previous)
                elif item.get_prev_sibling()!=previous:
                    lane.reorder_child_after(item,previous)
                previous = item
            if not refresh_menu:
                continue
            pop = Gtk.Popover()
            choices = Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=2)
            scroll = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER,
                                        min_content_width=196,max_content_height=270,
                                        propagate_natural_height=True)
            scroll.set_child(choices)
            menu = Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=6)
            search = Gtk.SearchEntry(placeholder_text='Find a component')
            menu.append(search)
            menu.append(scroll)
            pop.set_child(menu)
            add = self.adders[side]
            add.set_popover(pop)
            add.set_sensitive(bool(positions['hidden']))
            entries = []
            def filter_items(field,buttons=entries):
                query = field.get_text().strip().casefold()
                for item in buttons:
                    item.set_visible(query in item.get_label().casefold())
            search.connect('search-changed',filter_items)
            for key in sorted(positions['hidden'],key=lambda k:parts.NAMES.get(k,k)):
                item = Gtk.Button(label=parts.NAMES.get(key,key),css_classes=['flat'])
                item.connect('clicked',self.add_item,key,side)
                self.add_items[side,key] = item
                choices.append(item)
                entries.append(item)
        self.undo_button.set_sensitive(bool(self.history))
        self.select()

    def add_item(self,button,key,side):
        self.adders[side].popdown()
        self.place(key,side)
        self.reveal_selected()

    def reveal_selected(self):
        # Wait for GTK to allocate the moved row before scrolling its column.
        key = self.key
        if key not in self.chips:
            return
        def reveal(*_):
            if self.key==key and key in self.rows:
                allocation = self.rows[key].get_allocation()
                adj = self.columns[parts.SIDES[self.side.get_selected()]].get_vadjustment()
                adj.clamp_page(allocation.y,allocation.y+allocation.height)
            return False
        GLib.timeout_add(45,reveal)

    def choose_key(self,key):
        self.key = key
        self.select()

    def select(self,*_):
        if self.loading:
            return
        for key,chip in self.chips.items():
            if key==self.key:
                chip.get_parent().add_css_class('tint-selected')
            else:
                chip.get_parent().remove_css_class('tint-selected')
        self.inspector.set_visible_child_name('settings' if self.key in self.chips else 'hint')
        if self.key not in self.chips:
            return
        self.loading = True
        self.heading.set_text(parts.NAMES.get(self.key,self.key))
        self.audio_settings.set_visible(self.key=='cava')
        for i,side in enumerate(parts.SIDES[:3]):
            items = self.ed['layout'][side]
            if self.key in items:
                self.items = items
                self.side.set_selected(i)
                self.prev.set_sensitive(items[0]!=self.key)
                self.next.set_sensitive(items[-1]!=self.key)
        for key,field in self.clock_fields.items():
            field.set_visible(key==self.key)
        inherited = 24 if self.key=='image#widget' else self.ed['icon_size'] if self.key in ('wlr/taskbar','tray') else self.ed['size']
        for name,default in [('sizes',inherited),('padding',7 if self.key in widgets.MODULES else 10)]:
            field = getattr(self,name)
            field.set_sensitive(self.key in parts.SELECTORS)
            field.set_value(self.ed[name].get(self.key,default))
        self.edge.set_selected(0)
        self.separator.set_selected(['none','left','right','both'].index(self.ed['separators'].get(self.key,'none')))
        self.icon.set_sensitive(self.key in parts.NAMES and self.key not in ('wlr/taskbar','group/clock-alerts','tray','cava','image#widget'))
        self.icon.set_text(self.ed['icons'].get(self.key,''))
        self.tint.set_sensitive(self.key in parts.SELECTORS)
        self.tint.set_rgba(rgba(self.ed['tints'].get(self.key,hexcode(self.swatches['bar','text']))))
        self.loading = False

    def change_layout(self,positions,key):
        if positions == self.ed['layout']:
            return
        self.history.append((self.ed['layout'],self.key))
        self.history = self.history[-40:]
        self.ed['layout'] = positions
        self.key = key
        self.rebuild()
        self.focus()

    def place(self,key,side,before=None):
        if before==key:
            return
        positions = {s:list(items) for s,items in self.ed['layout'].items()}
        for items in positions.values():
            if key in items:
                items.remove(key)
                break
        else:
            return
        dest = positions[side]
        dest.insert(dest.index(before) if before else len(dest),key)
        self.change_layout(positions,None if side=='hidden' else key)

    def move(self,*_):
        if not self.loading:
            self.place(self.key,parts.SIDES[self.side.get_selected()])
            self.reveal_selected()

    def shift(self,delta):
        i = self.items.index(self.key)
        if 0 <= i+delta < len(self.items):
            pos = i-1 if delta<0 else i+2
            before = self.items[pos] if pos<len(self.items) else None
            self.place(self.key,parts.SIDES[self.side.get_selected()],before)
            self.reveal_selected()

    def undo(self,*_):
        if self.history:
            self.ed['layout'],self.key = self.history.pop()
            self.rebuild()
            self.focus()

    def reset(self,*_):
        self.change_layout({s:list(items) for s,items in self.initial.items()},None)

    def change_edge(self,b,*_):
        if self.loading or self.key is None:
            return
        self.loading = True
        index = b.get_selected()
        value = parts.padding(self.ed,self.key)[index-1] if index else self.ed['padding'].get(
            self.key,7 if self.key in widgets.MODULES else 10)
        self.padding.set_value(value)
        self.loading = False

    def change_separator(self,b,*_):
        if not self.loading:
            self.ed['separators'][self.key] = ['none','left','right','both'][b.get_selected()]
            self.focus()

    def resize(self,b,name):
        if self.loading:
            return
        value = b.get_value_as_int()
        if name == 'padding':
            edges = self.ed['edges'].setdefault(self.key,{})
            index = self.edge.get_selected()
            if index:
                edges[['left','right','top','bottom'][index-1]] = value
            else:
                for side in ('left','right'):
                    edges.pop(side,None)
                self.ed[name][self.key] = value
        else:
            self.ed[name][self.key] = value
        self.focus()

    def reset_size(self,*_):
        for name in ('sizes','padding','edges','separators'):
            self.ed[name].pop(self.key,None)
        self.select()
        self.focus()

    def icon_changed(self,b):
        if not self.loading:
            self.ed['icons'][self.key] = b.get_text()
            self.focus()

    def tint_changed(self,b,*_):
        if not self.loading:
            self.ed['tints'][self.key] = hexcode(b)
            self.focus()

    def clear_color(self,*_):
        self.ed['tints'].pop(self.key,None)
        self.select()
        self.focus()


class Greeter:
    """Login settings are persisted separately from desktop preferences."""

    def __init__(self, win, path, group):
        import login
        self.path = path
        self.win = win
        self.controls = {}
        self.defaults = login.DEFAULTS
        self.image = None
        self.source = None
        try:
            prefs = json.loads(path.read_text())
            values = login.validated(prefs.get('style',{}))
            if prefs.get('image'):
                from gi.repository import GdkPixbuf, GLib
                try:
                    self.image = GdkPixbuf.Pixbuf.new_from_file(prefs['image']).apply_embedded_orientation()
                    self.source = prefs['image']
                except GLib.Error:
                    pass
        except (ValueError,OSError):
            values = login.DEFAULTS

        def row(label,*fields):
            line = Gtk.Box(spacing=7)
            line.append(Gtk.Label(label=label,xalign=0,hexpand=True,wrap=True))
            for field in fields:
                line.append(field)
            page.append(line)

        def field(key,label,choices=None):
            value = values[key]
            if choices:
                b = Gtk.DropDown.new_from_strings(choices)
                b.set_selected(value)
                signal = 'selected'
            elif type(value) is bool:
                b = Gtk.Switch(active=value,valign=Gtk.Align.CENTER)
                signal = 'active'
            elif type(value) is int:
                b = spin(*login.LIMITS[key],value)
                signal = 'value'
            else:
                b = picker()
                b.set_rgba(rgba(value))
                signal = 'rgba'
            b.connect('notify::'+signal,self.changed)
            self.controls[key] = b
            row(label,b)

        page = group('Wallpaper')
        self.caption = Gtk.Label(xalign=0,ellipsize=Pango.EllipsizeMode.MIDDLE,max_width_chars=36)
        page.append(self.caption)
        choose = Gtk.Button(label='Choose image…')
        choose.connect('clicked',lambda *_:win.choose(login_only=True))
        link = Gtk.Button(label='Use desktop image')
        link.connect('clicked',lambda *_:self.set_image(None,None))
        row('',link,choose)
        field('dim','Wallpaper dimming (%)')
        page = group('Sign-in panel')
        field('position','Position',['Left','Center','Right'])
        field('scale','Panel size (%)')
        field('radius','Corner radius (px)')
        field('opacity','Panel opacity (%)')
        field('panel','Background')
        page = group('Typography and colors')
        field('font','Typeface',['VT323','Monospace','Sans serif'])
        field('field_size','Input text (px)')
        field('text','Input color')
        field('ice','Date and session')
        field('follow','Use desktop accent')
        field('accent','Custom accent')
        page = group('Clock and details')
        field('clock','Show clock')
        field('clock_size','Clock size (%)')
        field('digits','Clock digits')
        field('date','Show date')
        field('stripes','Color strip')
        field('scanlines','Scanlines')
        field('power','Restart and shutdown buttons')
        reset = Gtk.Button(label='Reset preview to Sunrise defaults')
        reset.connect('clicked',lambda *_:self.reset())
        page.append(reset)
        self.changed()

    def changed(self,*_):
        self.controls['accent'].set_sensitive(not self.controls['follow'].get_active())
        for key in ('digits','clock_size'):
            self.controls[key].set_sensitive(self.controls['clock'].get_active())
        self.caption.set_text(self.source or 'Following desktop wallpaper')
        self.caption.set_tooltip_text(self.source)
        self.win.picture.queue_draw()

    def set_image(self,path,pix):
        self.source = str(path) if path else None
        self.image = pix
        self.changed()

    def reset(self):
        for k,b in self.controls.items():
            v = self.defaults[k]
            if isinstance(b,Gtk.Switch):
                b.set_active(v)
            elif isinstance(b,Gtk.DropDown):
                b.set_selected(v)
            elif isinstance(b,Gtk.SpinButton):
                b.set_value(v)
            else:
                b.set_rgba(rgba(v))
        self.set_image(None,None)

    def values(self):
        result = {}
        for k,b in self.controls.items():
            if isinstance(b,Gtk.Switch):
                result[k] = b.get_active()
            elif isinstance(b,Gtk.DropDown):
                result[k] = b.get_selected()
            elif isinstance(b,Gtk.SpinButton):
                result[k] = b.get_value_as_int()
            else:
                result[k] = hexcode(b)
        return result
