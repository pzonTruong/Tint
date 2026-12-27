"""Arch-Btw module layout and popup styles."""
import json
import re
from datetime import datetime

SIDES = ['left','center','right','hidden']
NAMES = dict(zip('custom/launcher hyprland/workspaces wlr/taskbar group/clock-alerts custom/media cpu memory disk battery group/volume pulseaudio#microphone custom/connectivity custom/notification custom/language clock#date clock#time'.split(),
                 'Launcher Workspaces Apps Timers Media CPU Memory Disk Battery Volume Microphone Wi-Fi Notifications Language Date Time'.split()))
EXTRAS = {
    'tray': ('System tray', {'icon-size': 18, 'spacing': 8}),
    'backlight': ('Brightness', {'format': '{percent}%'}),
    'temperature': ('Temperature', {'format': '{temperatureC}°C'}),
    'bluetooth': ('Bluetooth', {'format': 'BT {status}'}),
    'network': ('Network', {'format': '{ifname}', 'format-disconnected': 'Offline'}),
    'power-profiles-daemon': ('Power profile', {'format': '{profile}'}),
}
NAMES.update({k:v[0] for k,v in EXTRAS.items()})
SELECTORS = {'hyprland/workspaces':'#workspaces button','wlr/taskbar':'#taskbar button',
             'group/clock-alerts':'#custom-clock-status','group/volume':'#pulseaudio',
             'pulseaudio#microphone':'#pulseaudio.microphone','clock#date':'#clock.date',
             'clock#time':'#clock.time'}
for key in NAMES:
    SELECTORS.setdefault(key, '#'+key.replace('/','-'))
PANELS = ['network','battery','notifications']
CLOCKS = {'clock#time':['%H:%M','%I:%M %p','%H:%M:%S','%I:%M:%S %p'],
          'clock#date':['%a %d %b','%A, %B %d','%d/%m/%Y','%m/%d/%Y','%Y-%m-%d']}


def layout(config):
    result = {side:[] for side in SIDES}
    for side in SIDES[:3]:
        for key in config['modules-'+side]:
            result[side].extend(config[key]['modules'] if key == 'group/hardware' else [key])
    visible = sum(result.values(),[])
    result['hidden'] = [k for k in NAMES if k not in visible and (k in EXTRAS or k in config)]
    return result


def migrate(saved,initial):
    # Older Tint layouts only recorded components already present on the bar.
    positions = {s:list(saved[s]) for s in SIDES}
    known = sum(positions.values(),[])
    positions['hidden'].extend(k for k in initial['hidden'] if k not in known)
    return positions


def color(value):
    if not re.fullmatch('#[0-9a-fA-F]{6}',value):
        raise ValueError('Invalid color')
    return value


def palette(options, key, defaults):
    custom = options.get('editor',{}).get('colors',{}).get(key,{})
    return {**defaults, **{name:color(value) for name,value in custom.items()}}


def config(src, ed):
    obj = json.loads(src)
    initial = layout(obj)
    positions = migrate(ed['layout'],initial)
    active = sum((positions[s] for s in SIDES[:3]),[])
    if sorted(sum(initial.values(),[])) != sorted(sum((positions[s] for s in SIDES),[])):
        raise ValueError('Waybar modules changed. Reset the component layout first.')
    for key in active:
        if key in EXTRAS and key not in obj:
            obj[key] = EXTRAS[key][1].copy()
    if positions != initial:
        for side in SIDES[:3]:
            obj['modules-'+side] = positions[side]
    obj['spacing'] = int(ed['spacing'])
    for key, fmt in ed['clocks'].items():
        if key not in active:
            continue
        if fmt not in CLOCKS[key]:
            raise ValueError('Unsupported clock format')
        obj[key]['format'] = '{:'+fmt+'}'
        obj[key]['interval'] = 1 if '%S' in fmt else 60
    for key, icon in ed['icons'].items():
        if not icon or key not in active:
            continue
        if key not in NAMES or re.search(r'[{}<>\n&]',icon):
            raise ValueError('Use plain text or a symbol for the icon.')
        target = obj['pulseaudio' if key=='group/volume' else key]
        fields = {'battery':['format','format-charging','format-plugged','format-full'],
                  'group/volume':['format','format-muted'],
                  'pulseaudio#microphone':['format-source','format-source-muted']}.get(key,['format'])
        for field in fields:
            fmt = target.get(field,'')
            if key in ('custom/notification','custom/launcher','custom/connectivity'):
                fmt = ''
            elif key in ('battery','group/volume','pulseaudio#microphone','memory','disk','cpu'):
                fmt = fmt.replace('{icon}','')
                fmt = fmt[fmt.find('{'):] if '{' in fmt else ''
                if field == 'format-muted':
                    fmt = '0%'
            target[field] = (icon+' '+fmt).strip()
    for key in ('wlr/taskbar','tray'):
        if key in active:
            obj.setdefault(key,{})['icon-size'] = int(ed.get('sizes',{}).get(key,ed['icon_size']))
    return json.dumps(obj,ensure_ascii=False,indent=2)+'\n'


def styles(src, ed):
    family = ed['font']
    if re.search(r'["\\\n\r]',family):
        raise ValueError('Invalid font family')
    src += f'\n* {{ font-family: "{family}", "JetBrainsMono Nerd Font", monospace; font-size: {int(ed["size"])}px; }}\n'
    for key,size in ed.get('sizes',{}).items():
        src += f'window#waybar {SELECTORS[key]} {{ font-size: {int(size)}px; }}\n'
    for key,pad in ed.get('padding',{}).items():
        src += f'window#waybar {SELECTORS[key]} {{ padding: 0 {int(pad)}px; }}\n'
    for key,value in ed['tints'].items():
        src += f'window#waybar {SELECTORS[key]} {{ color: {color(value)}; }}\n'
    return src


def panels(src, options, defaults):
    for name in PANELS[:2]:
        if not options.get(name):
            continue
        c = palette(options,name,defaults)
        base,text,accent = c['base'],c['text'],c['lavender']
        layer = '.'+name+'-layer'
        if layer not in src:
            raise ValueError('Missing '+layer+' in L1p0 stylesheet')
        src += f"""
{layer} {{ background-color: {base}; }}
{layer} label, {layer} image {{ color: {text}; }}
{layer} .header, {layer} .network-card, {layer} .battery-menu-button {{
    background-color: alpha({text}, 0.10);
}}
{layer} .network-card.active, {layer} .network-switch:checked,
{layer} .battery-level-bar > trough > block.filled, {layer} button:hover {{
    background-color: {accent};
}}
{layer} .network-card.active label, {layer} button:hover label {{ color: {base}; }}
{layer} .half-circle-bar, {layer} .combined-battery-icon, {layer} .battery-icon,
{layer} .battery-level, {layer} .combined-battery-level {{ color: {accent}; }}
"""
    return src


def notifications(src,c):
    if src is None:
        src = '@import url("file:///etc/xdg/swaync/style.css");\n'
    rgb = ', '.join(map(str,bytes.fromhex(c['base'][1:])))
    return src + f"""
:root {{
  --cc-bg: {c['base']};
  --noti-bg: {rgb};
  --noti-bg-alpha: 1;
  --noti-bg-darker: {c['base']};
  --noti-bg-hover: {c['hover']};
  --noti-bg-focus: {c['lavender']};
  --noti-border-color: {c['lavender']};
  --text-color: {c['text']};
  --bg-selected: {c['lavender']};
}}
.control-center, .notification-row .notification-background .notification {{
  background-color: {c['base']};
  color: {c['text']};
}}
.control-center label, .notification-row .notification-background .notification label {{
  color: {c['text']};
}}
.control-center switch:checked, .control-center button:hover {{
  background-color: {c['lavender']};
}}
"""


def sample(key,ed,data=None):
    data = data or {}
    if key in CLOCKS:
        text = datetime.now().strftime(ed['clocks'].get(key,CLOCKS[key][0]))
    else:
        text = {'cpu':'12%','memory':'40%','disk':'52%','battery':'86%','custom/language':'EN',
                'group/volume':'65%','hyprland/workspaces':'1 2 3'}.get(key,'')
    if key in ('cpu','memory','disk','group/volume'):
        text = data.get(key,'—')
    if key=='battery':
        text = str(data['percent'])+'%' if data.get('percent') is not None else '—'
    if key=='custom/connectivity' and data.get('strength') is not None:
        text = 'Wi-Fi '+str(data['strength'])+'%'
    return (ed['icons'].get(key,'')+' '+text).strip() or NAMES.get(key,key)
