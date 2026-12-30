"""Local, memory-only Hyprland preview and read-only Arch-Btw device status."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import threading
import time
from gi.repository import GdkPixbuf, Gio, GLib

PACKAGES = {
    'Desktop': 'hyprland hyprland-guiutils hyprlauncher hyprpaper rofi swaync ghostty dolphin',
    'Wi-Fi and Bluetooth': 'networkmanager network-manager-applet nm-connection-editor libnm bluez bluez-utils blueman',
    'Power and panels': 'upower gtk4-layer-shell python-gobject python-pulsectl',
    'Audio': 'pipewire-audio pipewire-pulse wireplumber playerctl pavucontrol',
    'Input': 'fcitx5 fcitx5-configtool fcitx5-gtk fcitx5-qt fcitx5-unikey fcitx5-chinese-addons',
    'Tools': 'grim slurp wl-clipboard libnotify sound-theme-freedesktop jq brightnessctl btop',
    'Fonts': 'noto-fonts noto-fonts-cjk ttf-jetbrains-mono-nerd',
    'Tint': 'gtk4 python-cairo gsettings-desktop-schemas polkit'
}


def command(*args,timeout=2):
    return subprocess.run(args,capture_output=True,timeout=timeout,check=True).stdout


def dependencies(root):
    packages = set(command('pacman','-Qq').decode().splitlines())
    lines = []
    for group, names in PACKAGES.items():
        missing = [p for p in names.split() if p not in packages]
        lines.append(group+'   ·   '+('Missing '+', '.join(missing) if missing else 'Installed'))
    for app in ('waybar','l1p0-menus','powerprofilesctl'):
        lines.append(app+'   ·   '+(shutil.which(app) or ('Missing' if app=='waybar' else 'Optional, unavailable')))
    socket = Path(GLib.get_user_runtime_dir())/'l1p0-menus.sock'
    lines.append('L1p0-Menus socket   ·   '+('Found' if socket.is_socket() else 'Check daemon'))
    for name in ['waybar-custom/config.jsonc','waybar-custom/connectivity.py','waybar-custom/popup.css',
                 'l1p0-menu/style.css','l1p0-menu/config.json','hypr/scripts/desktop-menu.sh']:
        lines.append(name+'   ·   '+('Found' if (root/name).is_file() else 'Absent'))
    return '\n'.join(lines)


def geometry(monitors,clients,pid):
    own = next((c for c in clients if c.get('pid')==pid and c.get('mapped') and not c.get('hidden')),None)
    if not own:
        raise ValueError('Tint window unavailable')
    mon = next((m for m in monitors if m['id']==own['monitor']),None)
    if not mon or own['workspace']['id'] not in (mon['activeWorkspace']['id'],mon.get('specialWorkspace',{}).get('id')):
        raise ValueError('Tint workspace is hidden')
    width,height = mon['width'],mon['height']
    if mon.get('transform',0)%2:
        width,height = height,width
    scale = mon['scale']
    def rect(c):
        return ((c['at'][0]-mon['x'])*scale/width,(c['at'][1]-mon['y'])*scale/height,
                c['size'][0]*scale/width,c['size'][1]*scale/height)
    visible = [c for c in clients if c.get('mapped') and not c.get('hidden')
               and c.get('monitor')==mon['id'] and c['workspace']['id']==own['workspace']['id']]
    return (mon['name'],round(min(1,1280/width)*scale,3),rect(own),
            [rect(c) for c in visible if c.get('pid')!=pid])


def capture():
    name,scale,mask,windows = geometry(json.loads(command('hyprctl','-j','monitors')),
                                      json.loads(command('hyprctl','-j','clients')),os.getpid())
    raw = command('grim','-s',str(scale),'-o',name,'-t','ppm','-')
    loader = GdkPixbuf.PixbufLoader.new_with_type('pnm')
    loader.write(raw)
    loader.close()
    return loader.get_pixbuf(),mask,windows


def properties(bus,service,path,interface):
    return bus.call_sync(service,path,'org.freedesktop.DBus.Properties','GetAll',
                         GLib.Variant('(s)',(interface,)),None,Gio.DBusCallFlags.NO_AUTO_START,
                         900,None).unpack()[0]


def power(bus):
    service = 'org.freedesktop.UPower'
    def device(name):
        return properties(bus,service,'/org/freedesktop/UPower/devices/'+name,service+'.Device')
    info = device('DisplayDevice')
    if not info.get('IsPresent'):
        return ['No battery detected'],None
    pct = round(info['Percentage'])
    state = {1:'Charging',2:'Discharging',3:'Empty',4:'Fully charged',5:'Pending charge',
             6:'Pending discharge'}.get(info['State'],'Unknown')
    lines = [f'{pct}%   ·   {state}']
    seconds = info.get('TimeToFull',0) or info.get('TimeToEmpty',0)
    rate = info.get('EnergyRate',0)
    if seconds or rate:
        lines.append(f'{rate:.1f} W'+(f'   ·   {seconds//3600}h {seconds//60%60}m' if seconds else ''))
    for bat in sorted(Path('/sys/class/power_supply').glob('BAT*')):
        try:
            data = device('battery_'+bat.name)
            if data.get('IsPresent'):
                health = data.get('Capacity',0)
                lines.append(f"{bat.name}   {data['Percentage']:.0f}%"+(f'   ·   health {health:.0f}%' if health else ''))
        except GLib.Error:
            continue
    if shutil.which('powerprofilesctl'):
        try:
            lines.append(command('powerprofilesctl','get',timeout=1).decode().strip())
        except (OSError,subprocess.SubprocessError):
            pass
    return lines,pct


def wifi():
    import gi
    gi.require_version('NM','1.0')
    from gi.repository import NM
    client = NM.Client.new(None)
    if not client.get_nm_running():
        return ['NetworkManager unavailable'],None
    if not client.wireless_get_enabled():
        return ['Wi-Fi disabled'],None
    networks = {}
    current = None
    ethernet = False
    for device in client.get_devices():
        if isinstance(device,NM.DeviceEthernet) and device.get_state()==NM.DeviceState.ACTIVATED:
            ethernet = True
        if not isinstance(device,NM.DeviceWifi):
            continue
        active = device.get_active_access_point()
        for ap in device.get_access_points():
            ssid = ap.get_ssid()
            if not ssid:
                continue
            name = NM.utils_ssid_to_utf8(ssid.get_data()) or 'Hidden network'
            strength = ap.get_strength()
            networks[name] = max(strength,networks.get(name,0))
            if active and ap.get_path()==active.get_path():
                current = (name,strength)
    lines = [f'{current[0]}   ·   {current[1]}%' if current else 'Wi-Fi disconnected']
    if ethernet:
        lines.append('Ethernet connected')
    for name in sorted(networks,key=networks.get,reverse=True):
        if not current or name!=current[0]:
            lines.append(f'{name}   ·   {networks[name]}%')
    return lines[:4],current[1] if current else None


def devices():
    result = {'network':['NetworkManager unavailable'],'battery':['UPower unavailable'],
              'strength':None,'percent':None}
    try:
        result['network'],result['strength'] = wifi()
    except (ImportError,ValueError,GLib.Error,AttributeError):
        pass
    try:
        bus = Gio.bus_get_sync(Gio.BusType.SYSTEM,None)
    except GLib.Error:
        return result
    try:
        result['battery'],result['percent'] = power(bus)
    except (GLib.Error,KeyError):
        pass
    try:
        adapters = bus.call_sync('org.bluez','/','org.freedesktop.DBus.ObjectManager','GetManagedObjects',
                                 None,None,Gio.DBusCallFlags.NO_AUTO_START,900,None).unpack()[0]
        states = [obj['org.bluez.Adapter1']['Powered'] for obj in adapters.values() if 'org.bluez.Adapter1' in obj]
        result['network'].append('Bluetooth   ·   '+('On' if any(states) else 'Off' if states else 'Unavailable'))
    except (GLib.Error,KeyError):
        pass
    try:
        mem = {s.split(':')[0]:int(s.split()[1]) for s in Path('/proc/meminfo').read_text().splitlines()}
        result['memory'] = f"{100*(1-mem['MemAvailable']/mem['MemTotal']):.0f}%"
        usage = shutil.disk_usage('/')
        result['disk'] = f'{100*usage.used/usage.total:.0f}%'
        times = list(map(int,Path('/proc/stat').read_text().splitlines()[0].split()[1:9]))
        result['ticks'] = (sum(times),sum(times[3:5]))
    except (KeyError,OSError,ValueError,ZeroDivisionError):
        pass
    try:
        volume = command('wpctl','get-volume','@DEFAULT_AUDIO_SINK@',timeout=1).decode()
        result['group/volume'] = 'Muted' if 'MUTED' in volume else f'{float(volume.split()[1])*100:.0f}%'
    except (OSError,subprocess.SubprocessError,ValueError,IndexError):
        pass
    return result


class Stream:
    def __init__(self,win):
        self.win = win
        self.frame = None
        self.data = {}
        self.busy = set()
        self.last = 0
        self.generation = 0
        self.timer = None
        win.connect('map',self.start)
        win.connect('unmap',self.stop)

    def start(self,*_):
        if self.timer is None:
            self.timer = GLib.timeout_add(400,self.poll)
            self.poll()

    def stop(self,*_):
        if self.timer is not None:
            GLib.source_remove(self.timer)
            self.timer = None
        self.win.live.set_active(False)
        self.clear()
        self.data = {}

    def clear(self):
        self.generation += 1
        self.last = 0
        self.frame = None
        self.win.picture.queue_draw()

    def poll(self):
        view = self.win.view.get_selected()
        if view != 1 and (('panels' in self.win.features and view in (2,3)) or
                          ('bar' in self.win.features and self.win.bar.get_active())):
            if time.monotonic()-self.last > 4:
                self.last = time.monotonic()
                self.fetch('data',devices)
        if self.win.live.get_active() and view != 1:
            self.fetch('frame',capture)
        return True

    def fetch(self,key,func):
        if key in self.busy:
            return
        self.busy.add(key)
        generation = self.generation
        def complete(value):
            self.busy.discard(key)
            if generation != self.generation or self.timer is None:
                return
            if value is None and key=='frame':
                self.win.live.set_active(False)
                self.win.status.set_text('Capture paused. Check grim, Hyprland and the visible workspace.')
            else:
                if key=='data' and value and 'ticks' in value and 'ticks' in self.data:
                    total,idle = value['ticks']
                    previous,old_idle = self.data['ticks']
                    if total>previous:
                        value['cpu'] = f'{100*(1-(idle-old_idle)/(total-previous)):.0f}%'
                setattr(self,key,value or {})
                self.win.picture.queue_draw()

        def run():
            context = GLib.MainContext.new()
            context.push_thread_default()
            try:
                value = func()
            except Exception:
                value = None
            finally:
                context.pop_thread_default()
            GLib.idle_add(complete,value)
        threading.Thread(target=run,daemon=True).start()
