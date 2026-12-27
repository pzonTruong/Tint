"""Native controls for Waybar and popup styling."""
import json
from datetime import datetime
from gi.repository import Gtk, Gdk, Pango
import arch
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
        self.initial = {}
        try:
            original = managed[arch.BAR][0] if arch.BAR in managed else (root/arch.BAR).read_text()
            config = json.loads(original)
            self.initial = parts.layout(config)
        except (ValueError,KeyError,OSError,TypeError):
            config = {}
        self.ed['layout'] = parts.migrate(self.ed.get('layout',self.initial),self.initial) if self.initial else {}
        self.ed.setdefault('font','JetBrainsMono Nerd Font')
        self.ed.setdefault('size',14)
        self.ed.setdefault('spacing',config.get('spacing',2))
        self.ed.setdefault('icon_size',config.get('wlr/taskbar',{}).get('icon-size',20))

        def row(title,*fields):
            line = Gtk.Box(spacing=7)
            line.append(Gtk.Label(label=title,xalign=0,hexpand=True))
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
        page = tab('Layout')
        if not self.initial:
            page.append(Gtk.Label(label='Install the Arch-Btw Waybar configuration to edit components.',wrap=True))
        self.key = None
        self.history = []
        self.lanes = {}
        self.chips = {}
        self.removers = {}
        self.adders = {}
        self.undo_button = button('Undo',self.undo)
        self.undo_button.set_sensitive(False)
        row('Customize taskbar',win.bar,self.undo_button,button('Reset layout',self.reset))
        page.append(Gtk.Label(label='Drag to reorder or move. Select an item to edit it. Removed items stay available under Add.',wrap=True,xalign=0,css_classes=['dim-label']))
        for side in parts.SIDES[:3]:
            page.append(Gtk.Separator())
            heading = Gtk.Label(label=side.title(),xalign=0,css_classes=['heading'],hexpand=True)
            add = Gtk.MenuButton(label='+ Add',tooltip_text='Add to '+side)
            if not self.initial:
                add.set_sensitive(False)
            self.adders[side] = add
            head = Gtk.Box(spacing=8)
            head.append(heading)
            head.append(add)
            page.append(head)
            lane = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE,homogeneous=False,
                               column_spacing=4,row_spacing=4,min_children_per_line=1,
                               max_children_per_line=8,halign=Gtk.Align.FILL)
            lane.set_size_request(-1,38)
            self.drop_target(lane,side)
            self.lanes[side] = lane
            page.append(lane)
        self.detail = Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=8,visible=False)
        page.append(self.detail)
        page = self.detail
        page.append(Gtk.Separator())
        self.heading = Gtk.Label(xalign=0,css_classes=['heading'],hexpand=True)
        top = Gtk.Box(spacing=6)
        top.append(self.heading)
        self.side = dropdown(['Left','Center','Right'],self.move)
        top.append(self.side)
        self.prev = button('←',lambda *_:self.shift(-1))
        self.next = button('→',lambda *_:self.shift(1))
        self.prev.set_tooltip_text('Move earlier')
        self.next.set_tooltip_text('Move later')
        top.append(self.prev)
        top.append(self.next)
        top.append(button('Done',lambda *_:self.choose_key(None)))
        page.append(top)
        self.icon = Gtk.Entry(max_length=12,placeholder_text='Default icon')
        self.icon.connect('changed',self.icon_changed)
        self.tint = picker()
        self.tint.connect('notify::rgba',self.tint_changed)
        row('Icon or label',self.icon,self.tint,button('Default color',self.clear_color))
        self.sizes = spin(8,44,14)
        self.padding = spin(0,40,10)
        for name in ('sizes','padding'):
            getattr(self,name).connect('value-changed',self.resize,name)
        row('Size (px)',self.sizes,Gtk.Label(label='Padding (px)'),self.padding,
            button('Reset',self.reset_size))
        self.clock_fields = {}
        for key,formats in parts.CLOCKS.items():
            labels = ['Original']+[datetime(2026,12,27,18,42,16).strftime(f) for f in formats]
            field = dropdown(labels,lambda b,_,k=key:self.clock(k,b.get_selected()))
            if key in self.ed['clocks']:
                field.set_selected(formats.index(self.ed['clocks'][key])+1)
            self.clock_fields[key] = field
            row("Format",field)

        page = tab('Panels')
        page.append(Gtk.Label(label='Background      Text      Accent',xalign=1))
        for key,title in zip(parts.PANELS,['Wi-Fi','Battery','Notifications']):
            toggle = Gtk.Switch(valign=Gtk.Align.CENTER)
            path = arch.SWAY if key=='notifications' else arch.L1
            toggle.set_active(path in managed and prefs.get(key,False))
            if path == arch.L1 and not (root/path).is_file():
                toggle.set_sensitive(False)
                toggle.set_tooltip_text('Requires the Arch-Btw L1p0-Menus stylesheet')
            self.switches[key] = toggle
            toggle.connect('notify::active',lambda b,_,k=key:self.focus(k) if b.get_active() else win.picture.queue_draw())
            self.color_row(row,key,title,toggle)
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
            fields.append(b)
        reset = Gtk.Button(label='Palette')
        reset.connect('clicked',lambda *_:self.clear_palette(key))
        row(title,*extra,reset,*fields)

    def focus(self,key='bar'):
        if self.loading:
            return
        if key=='bar':
            if self.win.live.get_active():
                self.win.draft.set_active(True)
            self.win.bar.set_active(True)
            self.win.view.set_selected(0)
        else:
            self.switches[key].set_active(True)
            self.win.view.set_selected(2+parts.PANELS.index(key))
        self.win.picture.queue_draw()

    def refresh(self,*_):
        self.loading = True
        c = arch.colors(self.win.preset.get_selected(),self.win.mode.get_selected(),hexcode(self.win.color))
        for (key,name),b in self.swatches.items():
            b.set_rgba(rgba(self.ed['colors'].get(key,{}).get(name,c[name])))
        self.loading = False

    def custom(self,b,_,key,name):
        if not self.loading:
            self.ed['colors'].setdefault(key,{})[name] = hexcode(b)
            self.focus(key)

    def clear_palette(self,key):
        self.ed['colors'].pop(key,None)
        self.refresh()
        self.focus(key)

    def set_field(self,key,value):
        self.ed[key] = value
        if key in ('size','icon_size'):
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

    def drop_target(self,widget,side,before=None):
        target = Gtk.DropTarget.new(str,Gdk.DragAction.MOVE)
        def drop(_,value,x,y):
            if value not in self.chips:
                return False
            insert = before
            if before and x > widget.get_width()/2:
                items = self.ed['layout'][side]
                i = items.index(before)+1
                insert = items[i] if i<len(items) else None
            self.place(value,side,insert)
            return True
        target.connect('drop',drop)
        widget.add_controller(target)

    def rebuild(self):
        if not self.initial:
            return
        self.chips.clear()
        self.removers.clear()
        self.add_items = {}
        positions = self.ed['layout']
        for side,lane in self.lanes.items():
            while lane.get_first_child():
                lane.remove(lane.get_first_child())
            if not positions[side]:
                lane.append(Gtk.Label(label='Drop a component here',css_classes=['dim-label']))
            for key in positions[side]:
                name = parts.NAMES.get(key,key)
                chip = Gtk.Box(css_classes=['linked'])
                edit = Gtk.Button(label=name,tooltip_text='Edit '+name)
                edit.connect('clicked',lambda _,k=key:self.choose_key(k))
                drag = Gtk.DragSource(actions=Gdk.DragAction.MOVE)
                drag.connect('prepare',lambda _,x,y,k=key:Gdk.ContentProvider.new_for_value(k))
                drag.connect('drag-begin',lambda d,_:d.set_icon(Gtk.WidgetPaintable.new(d.get_widget()),10,12))
                edit.add_controller(drag)
                self.drop_target(chip,side,key)
                remove = Gtk.Button(icon_name='window-close-symbolic',tooltip_text='Remove '+name)
                remove.connect('clicked',lambda _,k=key:self.place(k,'hidden'))
                chip.append(edit)
                chip.append(remove)
                self.chips[key] = edit
                self.removers[key] = remove
                lane.append(chip)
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
        self.choose_key(key)

    def choose_key(self,key):
        self.key = key
        self.select()
        if key:
            self.side.grab_focus()
        elif self.undo_button.get_sensitive():
            self.undo_button.grab_focus()

    def select(self,*_):
        if self.loading:
            return
        for key,chip in self.chips.items():
            if key==self.key:
                chip.add_css_class('suggested-action')
            else:
                chip.remove_css_class('suggested-action')
        self.detail.set_visible(self.key in self.chips)
        if self.key not in self.chips:
            return
        self.loading = True
        self.heading.set_text(parts.NAMES.get(self.key,self.key))
        for i,side in enumerate(parts.SIDES[:3]):
            items = self.ed['layout'][side]
            if self.key in items:
                self.items = items
                self.side.set_selected(i)
                self.prev.set_sensitive(items[0]!=self.key)
                self.next.set_sensitive(items[-1]!=self.key)
        for key,field in self.clock_fields.items():
            field.get_parent().set_visible(key==self.key)
        inherited = self.ed['icon_size'] if self.key in ('wlr/taskbar','tray') else self.ed['size']
        for name,default in [('sizes',inherited),('padding',10)]:
            field = getattr(self,name)
            field.set_sensitive(self.key in parts.SELECTORS)
            field.set_value(self.ed[name].get(self.key,default))
        self.icon.set_sensitive(self.key in parts.NAMES and self.key not in ('wlr/taskbar','group/clock-alerts','tray'))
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

    def shift(self,delta):
        i = self.items.index(self.key)
        if 0 <= i+delta < len(self.items):
            pos = i-1 if delta<0 else i+2
            before = self.items[pos] if pos<len(self.items) else None
            self.place(self.key,parts.SIDES[self.side.get_selected()],before)

    def undo(self,*_):
        if self.history:
            self.ed['layout'],self.key = self.history.pop()
            self.rebuild()
            self.focus()

    def reset(self,*_):
        self.change_layout({s:list(items) for s,items in self.initial.items()},None)

    def resize(self,b,name):
        if not self.loading:
            self.ed[name][self.key] = b.get_value_as_int()
            self.focus()

    def reset_size(self,*_):
        for name in ('sizes','padding'):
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
            line.append(Gtk.Label(label=label,xalign=0,hexpand=True))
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
