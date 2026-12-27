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
        self.initial = {}
        try:
            original = managed[arch.BAR][0] if arch.BAR in managed else (root/arch.BAR).read_text()
            config = json.loads(original)
            self.initial = parts.layout(config)
        except (ValueError,KeyError,OSError,TypeError):
            config = {}
        self.ed.setdefault('layout',{s:list(items) for s,items in self.initial.items()})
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
        page.set_sensitive(bool(self.initial))
        self.keys = sum(self.ed['layout'].values(),[]) if self.initial else []
        self.module = dropdown([parts.NAMES.get(k,k) for k in self.keys],self.select)
        row('Component',self.module,button('Reset layout',self.reset))
        self.side = dropdown(['Left','Center','Right','Hidden'],self.move)
        self.index = Gtk.Label()
        row('Position',self.side,button('←',lambda *_:self.shift(-1)),self.index,
            button('→',lambda *_:self.shift(1)))
        self.order = Gtk.Label(xalign=0,ellipsize=Pango.EllipsizeMode.END,max_width_chars=48)
        page.append(self.order)
        self.icon = Gtk.Entry(max_length=12,placeholder_text='Default icon')
        self.icon.connect('changed',self.icon_changed)
        self.tint = picker()
        self.tint.connect('notify::rgba',self.tint_changed)
        row('Icon or label',self.icon,self.tint,button('Default color',self.clear_color))
        for key,formats in parts.CLOCKS.items():
            labels = ['Original']+[datetime(2026,12,27,18,42,16).strftime(f) for f in formats]
            field = dropdown(labels,lambda b,_,k=key:self.clock(k,b.get_selected()))
            if key in self.ed['clocks']:
                field.set_selected(formats.index(self.ed['clocks'][key])+1)
            row(parts.NAMES[key],field)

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
        self.select()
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
        self.focus()

    def clock(self,key,index):
        if self.loading:
            return
        if index:
            self.ed['clocks'][key] = parts.CLOCKS[key][index-1]
        else:
            self.ed['clocks'].pop(key,None)
        self.focus()

    def select(self,*_):
        if not self.keys or self.loading:
            return
        self.loading = True
        self.key = self.keys[self.module.get_selected()]
        for i,side in enumerate(parts.SIDES):
            items = self.ed['layout'][side]
            if self.key in items:
                self.items = items
                self.side.set_selected(i)
                names = [parts.NAMES.get(k,k) for k in items]
                order = '   ·   '.join(names)
                self.order.set_text(order)
                self.order.set_tooltip_text(order)
                self.index.set_text(f'{items.index(self.key)+1} / {len(items)}')
        self.icon.set_sensitive(self.key in parts.NAMES and self.key not in ('wlr/taskbar','group/clock-alerts'))
        self.icon.set_text(self.ed['icons'].get(self.key,''))
        self.tint.set_sensitive(self.key in parts.SELECTORS)
        self.tint.set_rgba(rgba(self.ed['tints'].get(self.key,hexcode(self.swatches['bar','text']))))
        self.loading = False

    def move(self,*_):
        if not self.loading:
            self.items.remove(self.key)
            self.ed['layout'][parts.SIDES[self.side.get_selected()]].append(self.key)
            self.select()
            self.focus()

    def shift(self,delta):
        i = self.items.index(self.key)
        if 0 <= i+delta < len(self.items):
            self.items.insert(i+delta,self.items.pop(i))
            self.select()
            self.focus()

    def reset(self,*_):
        self.ed['layout'] = {s:list(items) for s,items in self.initial.items()}
        self.keys = sum(self.ed['layout'].values(),[])
        self.loading = True
        self.module.set_model(Gtk.StringList.new([parts.NAMES.get(k,k) for k in self.keys]))
        self.module.set_selected(0)
        self.loading = False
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
