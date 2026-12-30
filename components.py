"""Arch-Btw module layout and popup styles."""
import json
import shlex
from pathlib import Path
import widgets
import re
from datetime import datetime

SIDES = ['left','center','right','hidden']
NAMES = dict(zip('custom/launcher hyprland/workspaces wlr/taskbar group/clock-alerts cpu memory disk battery group/volume pulseaudio#microphone custom/connectivity custom/notification custom/language clock#date clock#time'.split(),
                 'Launcher Workspaces Apps Timers CPU Memory Disk Battery Volume Microphone Wi-Fi Notifications Language Date Time'.split()))
EXTRAS = {
    **widgets.MODULES,
    'tray': ('System tray', {'icon-size': 18, 'spacing': 8}),
    'backlight': ('Brightness', {'format': '{percent}%'}),
    'temperature': ('Temperature', {'format': '{temperatureC}°C'}),
    'bluetooth': ('Bluetooth', {'format': 'BT {status}'}),
    'network': ('Network', {'format': '{ifname}', 'format-disconnected': 'Offline'}),
    'power-profiles-daemon': ('Power profile', {'format': '{profile}'}),
}
NAMES.update({k:v[0] for k,v in EXTRAS.items()})
SELECTORS = {'cava':'#custom-spectrum','custom/media':'#custom-media','network#speed':'#network.speed','image#widget':'#image.widget','hyprland/workspaces':'#workspaces button','wlr/taskbar':'#taskbar button',
             'group/clock-alerts':'#custom-clock-status','group/volume':'#pulseaudio',
             'pulseaudio#microphone':'#pulseaudio.microphone','clock#date':'#clock.date',
             'clock#time':'#clock.time'}
for key in NAMES:
    SELECTORS.setdefault(key, '#'+key.replace('/','-'))
PANELS = ['network','battery','notifications']
CLOCKS = {'clock#time':['%H:%M','%I:%M %p','%H:%M:%S','%I:%M:%S %p'],
          'clock#date':['%a %d %b','%A, %B %d','%d/%m/%Y','%m/%d/%Y','%Y-%m-%d']}


def merge_audio(positions):
    # Keep an existing analyzer in place, otherwise reuse the old title slot.
    visible = sum((positions[s] for s in SIDES[:3]),[])
    replace_title = 'custom/media' in visible and 'cava' not in visible
    for side,items in positions.items():
        if replace_title:
            positions[side] = ['cava' if k=='custom/media' else k for k in items if k!='cava']
        else:
            positions[side] = [k for k in items if k!='custom/media']


def layout(config):
    result = {side:[] for side in SIDES}
    for side in SIDES[:3]:
        for key in config['modules-'+side]:
            if key in ('group/audio','custom/spectrum'):
                key = 'cava'
            result[side].extend(config[key]['modules'] if key == 'group/hardware' else [key])
    merge_audio(result)
    visible = sum(result.values(),[])
    result['hidden'] = [k for k in NAMES if k not in visible and (k in EXTRAS or k in config)]
    return result


def migrate(saved,initial):
    # Older Tint layouts only recorded components already present on the bar.
    positions = {s:list(saved[s]) for s in SIDES}
    merge_audio(positions)
    known = sum(positions.values(),[])
    if 'custom/battery-hub' in initial['right'] and 'custom/battery-hub' not in known:
        positions['right'].append('custom/battery-hub')
    positions['hidden'].extend(k for k in initial['hidden'] if k not in known)
    return positions


def color(value):
    if not re.fullmatch('#[0-9a-fA-F]{6}',value):
        raise ValueError('Invalid color')
    return value


def palette(options, key, defaults):
    custom = options.get('editor',{}).get('colors',{}).get(key,{})
    return {**defaults, **{name:color(value) for name,value in custom.items()}}


PLAYBACK_MODES = {
    'Off': (),
    'Play / Pause': ('play-pause',),
    'Play only': ('play',),
    'Pause only': ('pause',),
    'Separate buttons': ('play','pause'),
}
TRANSPORT = {'previous':('','Previous track'), 'play-pause':('','Play / Pause'), 'play':('','Play'),
             'pause':('','Pause'), 'next':('','Next track')}


PLAYBACK_STATUS = 'status=$(playerctl -p playerctld status 2>/dev/null)\n'


def transport_module(action):
    def label(key):
        glyph, title = TRANSPORT[key]
        return shlex.quote(json.dumps(dict(text=glyph, tooltip=title), ensure_ascii=False))

    playing = label('pause' if action == 'play-pause' else action)
    paused = label('play' if action == 'play-pause' else action)
    command = PLAYBACK_STATUS + f"""case "$status" in
    Playing) echo {playing} ;;
    Paused) echo {paused} ;;
    *) echo '{{"text":""}}' ;;
esac"""
    return {'exec':command, 'interval':1, 'return-type':'json', 'format':'{}',
            'hide-empty-text':True, 'on-click':'playerctl '+action, 'exec-on-event':True}


def audio_actions(ed):
    actions = PLAYBACK_MODES.get(ed.get('playback','Off'),())
    if ed.get('show_previous'):
        actions = ('previous',) + actions
    return actions + (('next',) if ed.get('show_next') else ())


AUDIO_PARTS = {'visualizer':'Visualizer', 'title':'Track title',
               'elapsed':'Elapsed time', 'progress':'Progress bar', 'duration':'Total duration',
               'previous':'Previous', 'playback':'Play / Pause', 'next':'Next'}


def audio_order(ed):
    saved = list(ed.get('audio_order',[]))
    # Place new labels around the seek bar in pre-existing custom orders.
    if 'progress' in saved:
        if 'elapsed' not in saved:
            saved.insert(saved.index('progress'),'elapsed')
        if 'duration' not in saved:
            saved.insert(saved.index('progress')+1,'duration')
    return list(dict.fromkeys([k for k in saved if k in AUDIO_PARTS]+list(AUDIO_PARTS)))


SEEK_SIZES = [('seek_width','Width · px',64,320,110),('seek_height','Height · px',2,10,4)]


def audio_part(item):
    return {'custom/spectrum':'visualizer','cffi/tint-title':'title','cffi/tint-seek':'progress',
            'custom/audio-elapsed':'elapsed','custom/audio-duration':'duration',
            'custom/audio-next':'next','custom/audio-previous':'previous'}.get(item,'playback')


def audio_samples():
    samples = {'custom/spectrum':'▂▃▆█▃▅','cffi/tint-title':'Now playing',
               'cffi/tint-seek':'━━━●─────','custom/audio-elapsed':'1:24','custom/audio-duration':'3:20'}
    samples.update({'custom/audio-'+action:v[0] for action,v in TRANSPORT.items()})
    return samples


AUDIO_LABELS = {'title':('tint-title','lavender'), 'elapsed':('custom-audio-elapsed','text'),
                'duration':('custom-audio-duration','text')}


def label_size(ed,part):
    return max(8,min(36,int(ed.get(part+'_size',ed['size']))))


def title_width(ed):
    return max(64,min(400,int(ed.get('title_width',200))))


AUDIO_TIMES = {'elapsed':'position','duration':'mpris:length'}


def audio_items(ed):
    items = {'visualizer':['custom/spectrum']}
    if ed.get('show_title',True):
        items['title'] = ['cffi/tint-title']
    for part in AUDIO_TIMES:
        if ed.get('show_'+part):
            items[part] = ['custom/audio-'+part]
    if ed.get('show_progress'):
        items['progress'] = ['cffi/tint-seek']
    for action in audio_actions(ed):
        part = audio_part('custom/audio-'+action)
        items.setdefault(part,[]).append('custom/audio-'+action)
    return [item for part in audio_order(ed) for item in items.get(part,[])]


def config(src, ed, runtime=None):
    obj = json.loads(src)
    initial = layout(obj)
    positions = migrate(ed['layout'],initial)
    active = sum((positions[s] for s in SIDES[:3]),[])
    if sorted(sum(initial.values(),[])) != sorted(sum((positions[s] for s in SIDES),[])):
        raise ValueError('Waybar modules changed. Reset the component layout first.')
    for key in active:
        if key in widgets.MODULES:
            obj[key] = widgets.settings(key,ed,runtime)
        elif key in EXTRAS and key not in obj:
            obj[key] = EXTRAS[key][1].copy()
    if positions != initial or any(k in obj['modules-'+side] for side in SIDES[:3]
                                   for k in ('custom/media','group/audio','custom/spectrum')):
        for side in SIDES[:3]:
            obj['modules-'+side] = positions[side]
    # Keep the saved editor ID stable across the switch from native CAVA.
    if 'cava' in active:
        obj['custom/spectrum'] = obj.pop('cava')
        module = 'custom/spectrum'
        children = [k for k in audio_items(ed) if k!='cffi/tint-title' or 'custom/media' in obj]
        plugin = Path(__file__).resolve().with_name('tint-audio-v4.so')
        if ('cffi/tint-title' in children or ed.get('show_progress')) and not plugin.is_file():
            raise ValueError('Run ./build-seek.sh in Tint to build the audio widgets.')
        if runtime:
            plugin = runtime/plugin.name
        if 'cffi/tint-title' in children:
            media = obj['custom/media']
            obj['cffi/tint-title'] = {'module_path':str(plugin),'title-width':title_width(ed),
                                      'scroll-speed':max(5,min(150,int(ed.get('title_speed',30)))),
                                      'scroll-delay-ms':max(0,min(10000,round(ed.get('title_delay',1.25)*1000))),
                                      **{k:v for k,v in media.items() if k.startswith('on-')}}
        if ed.get('show_progress'):
            seek = obj['cffi/tint-seek'] = {'module_path':str(plugin)}
            for key,_,low,high,default in SEEK_SIZES:
                seek[key.replace('seek_','track-')] = max(low,min(high,int(ed.get(key,default))))
        for part,field in AUDIO_TIMES.items():
            if ed.get('show_'+part):
                fmt = '{{duration('+field+')}}'
                obj['custom/audio-'+part] = {
                    'exec':PLAYBACK_STATUS + (
                        'case "$status" in Playing|Paused) '
                        f"playerctl -p playerctld metadata -f '{fmt}' 2>/dev/null || echo ;; "
                        "*) echo ;; esac"),
                    'interval':1, 'format':'{}', 'hide-empty-text':True,
                    'tooltip-format':AUDIO_PARTS[part],
                }
        for action in audio_actions(ed):
            key = 'custom/audio-'+action
            obj[key] = transport_module(action)
        if len(children)>1:
            module = 'group/audio'
            obj[module] = {'orientation':'horizontal','modules':children}
        for side in SIDES[:3]:
            obj['modules-'+side] = [module if k=='cava' else k for k in obj['modules-'+side]]
    # Both old and new Waybar default to the root filesystem.
    if obj.get('disk',{}).get('path') == '/':
        del obj['disk']['path']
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


def padding(ed,key):
    base = ed.get('padding',{}).get(key,7 if key in widgets.MODULES else 0)
    sides = ed.get('edges',{}).get(key,{})
    return [sides.get(side,base if side in ('left','right') else 0)
            for side in ('left','right','top','bottom')]


def styles(src, ed):
    # Older managed stylesheets include the original hard-coded dividers.
    src = src.replace('#clock, #custom-language {\n    border-left: 1px solid @border;\n}','')
    family = ed['font']
    if re.search(r'["\\\n\r]',family):
        raise ValueError('Invalid font family')
    src += f'\n* {{ font-family: "{family}", "JetBrainsMono Nerd Font", monospace; font-size: {int(ed["size"])}px; }}\n'
    for key,size in ed.get('sizes',{}).items():
        src += f'window#waybar {SELECTORS[key]} {{ font-size: {int(size)}px; }}\n'
    pad_targets = SELECTORS.copy()
    if len(audio_items(ed))>1:
        pad_targets['cava'] = '#audio'
    for key,pad in ed.get('padding',{}).items():
        src += f'window#waybar {pad_targets[key]} {{ padding: 0 {int(pad)}px; }}\n'
    for key,value in ed['tints'].items():
        src += f'window#waybar {SELECTORS[key]} {{ color: {color(value)}; }}\n'
    for key in widgets.MODULES:
        if key not in ed.get('padding',{}):
            src += f'window#waybar {pad_targets[key]} {{ padding: 0 7px; }}\n'
    for key,edges in ed.get('edges',{}).items():
        for side in ('left','right','top','bottom'):
            if side in edges:
                src += f'window#waybar {pad_targets[key]} {{ padding-{side}: {int(edges[side])}px; }}\n'
    containers = {'wlr/taskbar':'#taskbar','hyprland/workspaces':'#workspaces',
                  'group/volume':'#volume','group/clock-alerts':'#clock-alerts'}
    if len(audio_items(ed))>1:
        containers['cava'] = '#audio'
    for key,mode in ed.get('separators',{}).items():
        selector = containers.get(key,SELECTORS[key])
        for side in ('left','right'):
            if mode in (side,'both'):
                src += f'window#waybar {selector} {{ border-{side}: 1px solid @border; }}\n'
    for part,(selector,default) in AUDIO_LABELS.items():
        if ed.get('show_'+part,part=='title'):
            fill = color(ed[part+'_color']) if part+'_color' in ed else '@'+default
            pad = '' if part=='title' else ' padding: 0 4px;'
            src += f'window#waybar #{selector} {{ font-size: {label_size(ed,part)}px; color: {fill};{pad} }}\n'
    if ed.get('show_title',True):
        src += 'window#waybar #tint-title:hover { background-color: @hover; }\n'
    for action in audio_actions(ed):
        selector = 'window#waybar #custom-audio-'+action
        src += f'{selector} {{ padding: 0 6px; min-width: 16px; border-radius: 5px; }}\n'
        src += f'{selector}:hover {{ background-color: @hover; color: @lavender; }}\n'
    if ed.get('show_progress'):
        fill = color(ed['seek_color']) if 'seek_color' in ed else '@lavender'
        src += f'window#waybar #tint-seek {{ color: {fill}; }}\n'
    opacity = int(ed.get('opacity',100))/100
    apps = int(ed.get('app_opacity',100))/100
    border = int(ed.get('app_border',0))
    radius = int(ed.get('app_radius',4))
    src += f"""
window#waybar {{ background-color: alpha(@base, {opacity}); }}
window#waybar #taskbar button image {{ opacity: {apps}; }}
"""
    if border:
        src += f'window#waybar #taskbar button {{ border: {border}px solid @lavender; }}\n'
    if border or 'app_radius' in ed:
        src += f'window#waybar #taskbar button {{ border-radius: {radius}px; }}\n'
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
        text = {'network#speed':'↓ 2 MB/s ↑ 80 KB/s',
                'custom/weather':'21°C','custom/github':'@'+(ed.get('github') or 'user')+' · 3','image#widget':'▣','cpu':'12%','memory':'40%','disk':'52%','battery':'86%','custom/battery-hub':'󰂯 72%','custom/language':'EN',
                'group/volume':'65%','hyprland/workspaces':'1 2 3'}.get(key,'')
    if key=='cava':
        samples = audio_samples()
        text = '  '.join(samples[k] for k in audio_items(ed))
    if key in ('cpu','memory','disk','group/volume'):
        text = data.get(key,'—')
    if key=='battery':
        text = str(data['percent'])+'%' if data.get('percent') is not None else '—'
    if key=='custom/connectivity' and data.get('strength') is not None:
        text = 'Wi-Fi '+str(data['strength'])+'%'
    return (ed['icons'].get(key,'')+' '+text).strip() or NAMES.get(key,key)
