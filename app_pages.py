"""Tint preferences, project information and Arch package updates."""
import hashlib
import json
import re
import platform
import shutil
import subprocess
import tempfile
import threading
from pathlib import Path
from urllib.request import Request, urlopen

from gi.repository import Gtk, GLib

VERSION = '0.6.1'
PROJECT = 'https://github.com/pzonTruong/Tint'
ARCH = 'https://github.com/pzonTruong/arch-btw'
LATEST = 'https://api.github.com/repos/pzonTruong/Tint/releases/latest'
PACKAGED = Path(__file__).resolve().parent == Path('/usr/lib/tint-gtk')


def fetch(url, limit):
    with urlopen(Request(url, headers={'User-Agent':'Tint/'+VERSION}), timeout=20) as response:
        data = response.read(limit+1)
    if len(data)>limit:
        raise ValueError('Release file exceeds the download limit.')
    return data


def latest():
    release = json.loads(fetch(LATEST, 1024*1024))
    tag = release['tag_name']
    if not re.fullmatch(r'v\d+\.\d+\.\d+',tag):
        raise ValueError('Unexpected release version.')
    if tuple(map(int,tag[1:].split('.'))) <= tuple(map(int,VERSION.split('.'))):
        return None
    names = {asset['name'] for asset in release['assets']}
    for arch in (platform.machine(),'any'):
        pattern = r'tint-gtk-'+re.escape(tag[1:])+r'-\d+-'+re.escape(arch)+r'\.pkg\.tar\.zst'
        files = [name for name in names if re.fullmatch(pattern,name)]
        if files:
            break
    return tag, files[0] if len(files)==1 and 'SHA256SUMS' in names else None


def download(tag,name):
    base = PROJECT+'/releases/download/'+tag+'/'
    sums = fetch(base+'SHA256SUMS',65536).decode().splitlines()
    data = fetch(base+name,64*1024*1024)
    digest = hashlib.sha256(data).hexdigest()
    if not any(line.split()==[digest,name] for line in sums):
        raise ValueError('Checksum mismatch. Download discarded.')
    folder = Path(GLib.get_user_cache_dir())/'tint'/'updates'
    folder.mkdir(parents=True,exist_ok=True,mode=0o700)
    with tempfile.NamedTemporaryFile(dir=folder,delete=False) as f:
        f.write(data)
    return Path(f.name).replace(folder/name)


def install(path):
    result = subprocess.run(['/usr/bin/pkexec','/usr/bin/pacman','-U','--noconfirm',str(path)],
                            capture_output=True,text=True)
    if result.returncode:
        raise ValueError('Installation cancelled or failed. '+result.stderr.strip()[-240:])


def label(text,style=''):
    return Gtk.Label(label=text,wrap=True,xalign=0,css_classes=[style] if style else [])


def column(spacing=8):
    return Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=spacing)


def row(parent,title,detail,control):
    line = Gtk.Box(spacing=14,margin_start=16,margin_end=16,margin_top=12,margin_bottom=12)
    texts = column(3)
    texts.set_hexpand(True)
    texts.append(label(title,'heading'))
    if detail:
        texts.append(label(detail,'dim-label'))
    line.append(texts)
    control.set_valign(Gtk.Align.CENTER)
    line.append(control)
    parent.append(line)


class AppPages:
    def __init__(self,win,header,path):
        self.win,self.path = win,path
        self.prefs = {}
        try:
            saved = json.loads(path.read_text())
            if isinstance(saved,dict):
                self.prefs = {k:v for k,v in saved.items() if isinstance(v,bool)}
        except (OSError,ValueError):
            pass
        self.dialog = Gtk.Window(title='Tint',transient_for=win,modal=True,hide_on_close=True,
                                 destroy_with_parent=True,default_width=560,default_height=500)
        self.stack = Gtk.Stack(hhomogeneous=False,vhomogeneous=False)
        body = column(0)
        self.stack.set_vexpand(True)
        body.append(self.stack)
        self.error = label('','error')
        self.error.set_visible(False)
        body.append(self.error)
        self.dialog.set_child(body)
        bar = Gtk.HeaderBar()
        bar.set_title_widget(Gtk.StackSwitcher(stack=self.stack))
        self.dialog.set_titlebar(bar)
        menu = Gtk.MenuButton(icon_name='open-menu-symbolic',tooltip_text='Tint menu')
        header.pack_end(menu)
        pop = Gtk.Popover()
        menu.set_popover(pop)
        items = column(2)
        pop.set_child(items)
        for title,icon in [('Settings','preferences-system-symbolic'),('Updates','software-update-available-symbolic'),
                           ('About','help-about-symbolic'),('Credits','system-users-symbolic')]:
            btn = Gtk.Button(css_classes=['flat'])
            line = Gtk.Box(spacing=12)
            line.append(Gtk.Image.new_from_icon_name(icon))
            line.append(label(title))
            btn.set_child(line)
            btn.connect('clicked',lambda _,t=title:(pop.popdown(),self.show(t)))
            items.append(btn)
            scroll = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER)
            page = column(12)
            for side in ('top','bottom','start','end'):
                getattr(page,'set_margin_'+side)(22)
            scroll.set_child(page)
            self.stack.add_titled(scroll,title,title)
            if title=='About':
                svg = Path(__file__).parent/'packaging/io.github.pzonTruong.Tint.svg'
                image = Gtk.Image.new_from_file(str(svg)) if svg.exists() else Gtk.Image.new_from_icon_name('io.github.pzonTruong.Tint')
                image.set_pixel_size(84)
                page.append(image)
                page.append(Gtk.Label(label='Tint',css_classes=['title-1']))
                page.append(Gtk.Label(label='Version '+VERSION,css_classes=['dim-label']))
                page.append(Gtk.Label(label='Customize your Hyprland desktop, Waybar and Sunrise login screen.',
                                      wrap=True,justify=Gtk.Justification.CENTER))
            else:
                page.append(label(title,'title-1'))
            group = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE,show_separators=True,
                                css_classes=['boxed-list'])
            frame = Gtk.Frame()
            frame.set_child(group)
            page.append(frame)
            getattr(self,title.lower())(group,page)
        self.apply_preferences()
        if self.prefs.get('check',False):
            self.check()

    def show(self,title):
        self.stack.set_visible_child_name(title)
        self.dialog.present()

    def switch(self,group,key,title,detail,default=False):
        switch = Gtk.Switch(active=self.prefs.get(key,default))
        switch.connect('notify::active',self.changed,key)
        row(group,title,detail,switch)
        return switch

    def settings(self,group,page):
        self.switch(group,'preview','Show preview at startup','Open Tint with the desktop preview visible.',True)
        if 'bar' in self.win.features:
            self.switch(group,'expand','Start on Taskbar','Open the layout and Waybar controls at launch.',True)
        elif not self.win.features:
            row(group,'Arch-Btw','Install the optional desktop configuration and restart Tint to edit its taskbar and panels.',Gtk.LinkButton.new_with_label(ARCH,'Learn more'))
        self.switch(group,'motion','Page transitions','Fade between editor tabs and app pages.',True)
        page.append(label('App preferences save automatically. Desktop changes still require Apply.','dim-label'))

    def apply_preferences(self):
        self.win.preview_toggle.set_active(self.prefs.get('preview',True))
        if 'bar' in self.win.features and self.prefs.get('expand',True):
            self.win.stack.set_visible_child_name('taskbar')
        self.motion()

    def motion(self):
        for stack in (self.stack,self.win.stack):
            stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE if self.prefs.get('motion',True)
                                      else Gtk.StackTransitionType.NONE)

    def changed(self,switch,_,key):
        self.prefs[key] = switch.get_active()
        if key=='automatic' and switch.get_active():
            self.startup.set_active(True)
        if key=='check' and not switch.get_active():
            self.automatic.set_active(False)
        self.motion()
        try:
            self.path.parent.mkdir(parents=True,exist_ok=True)
            GLib.file_set_contents(str(self.path),json.dumps(self.prefs).encode())
            self.error.set_text('')
        except (GLib.Error,OSError) as exc:
            self.error.set_text('Could not save preferences: '+str(exc))
        self.error.set_visible(bool(self.error.get_text()))

    def about(self,group,page):
        row(group,'Project','Source code and documentation',Gtk.LinkButton(uri=PROJECT,label='GitHub ↗'))
        row(group,'Feedback','Report a bug or request a feature',Gtk.LinkButton(uri=PROJECT+'/issues',label='Issues ↗'))

    def credits(self,group,page):
        for title,detail,url in [
            ('pzonTruong','Tint and Arch-Btw',PROJECT),
            ('Arch-Btw','Desktop configuration and Sunrise wallpaper',ARCH),
            ('GTK and PyGObject','Interface toolkit and Python bindings','https://pygobject.gnome.org/'),
            ('Hyprland','Compositor and wallpaper tools','https://hypr.land/'),
            ('Waybar','Taskbar and modules','https://github.com/Alexays/Waybar')]:
            row(group,title,detail,Gtk.LinkButton(uri=url,label='Visit ↗'))

    def updates(self,group,page):
        self.release = None
        self.check_btn = Gtk.Button(label='Check now')
        self.check_btn.connect('clicked',lambda *_:self.check())
        row(group,'Tint '+VERSION,'Stable releases on GitHub',self.check_btn)
        self.startup = self.switch(group,'check','Check at startup','Contact GitHub when Tint opens.')
        self.automatic = self.switch(group,'automatic','Auto-update' if PACKAGED else 'Download updates automatically',
            'Download and request authorization to install new releases.' if PACKAGED else
            'Save verified Arch packages to the cache. This copy runs outside the system package.')
        self.status = label('Ready to check for updates.','heading')
        self.status.set_selectable(True)
        page.append(self.status)
        actions = Gtk.Box(spacing=8)
        page.append(actions)
        self.action = Gtk.Button(label='Download',visible=False,css_classes=['suggested-action'])
        self.action.connect('clicked',lambda *_:self.prepare())
        actions.append(self.action)
        actions.append(Gtk.LinkButton(uri=PROJECT+'/releases',label='Release notes ↗'))
        page.append(label('Packages are unsigned. Tint checks the SHA-256 checksum published with each release.','dim-label'))

    def run(self,message,work,done):
        self.status.set_text(message)
        self.check_btn.set_sensitive(False)
        self.action.set_visible(False)
        def finish(value,error):
            self.check_btn.set_sensitive(True)
            if error:
                self.status.set_text(error)
                if not self.dialog.get_visible():
                    self.win.status.set_text('Update failed. Open the Tint menu → Updates for details.')
            else:
                done(value)
            return False
        def worker():
            try:
                value = work()
            except Exception as exc:
                GLib.idle_add(finish,None,'Update failed. '+str(exc))
            else:
                GLib.idle_add(finish,value,None)
        threading.Thread(target=worker,daemon=True).start()

    def check(self):
        self.run('Checking GitHub…',latest,self.checked)

    def checked(self,release):
        self.release = release
        if not release:
            self.status.set_text('Tint is up to date.')
            return
        tag,name = release
        self.status.set_text('Tint '+tag+' is available.'+('' if name else ' See release notes for installation options.'))
        self.action.set_visible(bool(name))
        self.action.set_label('Download and install…' if PACKAGED else 'Download package')
        if name and self.prefs.get('automatic'):
            self.prepare()
        elif not self.dialog.get_visible():
            self.win.status.set_text('Tint '+tag+' is available. Open the Tint menu → Updates.')

    def prepare(self):
        self.run('Downloading and checking the package…',lambda:download(*self.release),self.ready)

    def ready(self,path):
        if not PACKAGED or not shutil.which('pkexec'):
            self.status.set_text('Verified package saved to '+str(path))
            if not self.dialog.get_visible():
                self.win.status.set_text('Tint update downloaded. Open the Tint menu → Updates for details.')
            return
        self.status.set_text('Checksum verified. Waiting for authorization…')
        self.show('Updates')
        dialog = Gtk.AlertDialog(message='Install Tint '+self.release[0]+'?',
            detail='The published checksum matches. This unsigned package will run with administrator privileges through pacman.',
            buttons=['Cancel','Install'],cancel_button=0,default_button=0)
        def confirm(d,result):
            if d.choose_finish(result)==1:
                self.run('Installing…',lambda:install(path),
                         lambda _:self.status.set_text('Update installed. Restart Tint to use it.'))
            else:
                self.status.set_text('Installation cancelled. Package saved to '+str(path))
        dialog.choose(self.dialog,None,confirm)
