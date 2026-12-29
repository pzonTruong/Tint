"""Reversible edits for the Arch-Btw configuration layout."""
import json
import components as parts
import os
import re
import subprocess
import tempfile

STYLE = 'waybar-custom/style.css'
BAR = 'waybar-custom/config.jsonc'
POPUP = 'waybar-custom/popup.css'
ROFI = 'rofi/super-r.rasi'
ALT = 'rofi/alt-tab.rasi'
LUA = 'hypr/hyprland.lua'
L1 = 'l1p0-menu/style.css'
SWAY = 'swaync/style.css'
ANCHORS = 'l1p0-menu/config.json'
FILES = [STYLE, BAR, POPUP, ROFI, ALT, LUA, L1, SWAY, ANCHORS]
PRESETS = ['Match appearance', 'Midnight', 'Porcelain', 'Arch pastel']


def mix(a, b, ratio):
    return '#' + bytes(round(x*(1-ratio)+y*ratio) for x,y in
                       zip(bytes.fromhex(a[1:]), bytes.fromhex(b[1:]))).hex()


def colors(preset, dark, accent):
    dark = [dark, True, False, True][preset]
    base = ['#202331' if dark else '#f6f5fc', '#111827', '#fffaf3', '#494457'][preset]
    text = '#f7f5ff' if dark else '#222334'
    focus = mix(accent, text, .36)
    hover = mix(base, text, .14)
    border = mix(base, text, .38)
    if preset == 3:
        text, focus, hover, border = '#eee6d6', '#d1c8db', '#5e566b', '#756d80'
    return dict(base=base, text=text, lavender=focus, hover=hover, border=border,
                blue='#b9d5df' if dark else '#14627a', green='#c4d8c0' if dark else '#236037',
                amber='#e3cb9d' if dark else '#894900', rose='#ddb8bf' if dark else '#9b2743')


SHORTCUTS = {'Terminal':'Q','Close window':'C','Files':'E','Launcher':'R',
             'Show desktop':'D','Notifications':'N','Restart Waybar':'SHIFT + B',
             'Calendar':'ALT + C','Alarm':'ALT + T','Network':'ALT + W'}


def shortcuts(src,values):
    replacements = {}
    used = set()
    for title,default in SHORTCUTS.items():
        value = values.get(title,'').strip() or 'SUPER + '+default
        keys = [k.strip() for k in value.split('+')]
        mods = [k.upper() for k in keys[:-1]]
        if (not mods or len(set(mods)) != len(mods)
                or set(mods)-{'SUPER','SHIFT','CTRL','ALT'}
                or not re.fullmatch('[a-zA-Z0-9_]+',keys[-1])):
            raise ValueError(f'{title} needs a shortcut like SUPER + SHIFT + K')
        chord = (*sorted(mods),keys[-1].upper())
        if chord in used:
            raise ValueError('Duplicate shortcut for '+title)
        used.add(chord)
        if values.get(title,'').strip():
            old = 'hl.bind(mainMod .. " + '+default+'",'
            if src.count(old) != 1:
                raise ValueError('Cannot find original shortcut for '+title)
            replacements[old] = 'hl.bind("'+ ' + '.join(mods+[keys[-1]])+'",'
    for old,new in replacements.items():
        src = src.replace(old,new)
    return src


def edit(name, src, options):
    c = colors(*options['palette'])
    if name == ANCHORS:
        config = json.loads(src)
        for key in ('network','bluetooth','battery'):
            if options.get('network' if key=='bluetooth' else key):
                entry = config.setdefault(key,{})
                anchor = entry.get('anchor','top-right')
                entry['anchor'] = re.sub('^(top|bottom)',options['position'],anchor)
                if entry.get('margin','10, 10') in ('10, 10','0, 10, 10, 0'):
                    entry['margin'] = '10, 10' if options['position']=='top' else '0, 10, 10, 0'
        return json.dumps(config,indent=4)+'\n'
    if name == L1:
        return parts.panels(src,options,c)
    if name == SWAY:
        return parts.notifications(src,parts.palette(options,'notifications',c))
    ed = options.get('editor')
    if name == STYLE:
        c = parts.palette(options,'bar',c)
    def change(pattern, replacement):
        nonlocal src
        src, n = re.subn(pattern, lambda m:m[1]+str(replacement), src, flags=re.M)
        if n != 1:
            raise ValueError(f'Unrecognized Arch-Btw layout in {name}')
    if name == STYLE:
        for key, value in c.items():
            change(r'^(@define-color '+key+r'\s+)[^;]+', value)
        change(r'(window#waybar\s*\{[^}]*?border-radius:\s*)\d+', options['radius'])
    elif name == BAR:
        change(r'^(\s*"position":\s*)"[^"]+"', json.dumps(options['position']))
        change(r'^(\s*"height":\s*)\d+', options['height'])
        change(r'^(\s*)"margin-(?:top|bottom)"', '"margin-'+options['position']+'"')
    elif name == LUA:
        if ed and ed.get('shortcuts'):
            src = shortcuts(src,ed['shortcuts'])
        if ed and options['bar'] and ed.get('blur'):
            src += '\nhl.layer_rule({ match = { namespace = "waybar" }, blur = true, ignore_alpha = 0 })\n'
        if not options['windows']:
            return src
        change(r'^(\s*active_border\s*=\s*\{ colors = \{)[^}]+',
               f'"rgba({c["lavender"][1:]}ff)", "rgba({c["blue"][1:]}ff)"')
        change(r'^(\s*inactive_border\s*=\s*)"[^"]+"', f'"rgba({c["border"][1:]}ff)"')
        change(r'^(\s*rounding\s*=\s*)\d+', options['rounding'])
    else:
        mapping = {'#eee6d6':'text','#3e394b':'base','#494457':'base','#534d61':'hover',
                   '#655d75':'hover','#756d80':'border','#a89ab7':'border','#afa4bc':'text',
                   '#b9d5df':'blue','#d1c8db':'lavender','#ffc2cd':'rose'}
        if '#eee6d6' not in src:
            raise ValueError('Unrecognized Arch-Btw colors in '+name)
        src = re.sub('|'.join(mapping), lambda m:c[mapping[m[0]]], src)
        for rgb, key in [('60, 55, 73','base'),('73, 68, 87','base'),
                         ('62, 57, 75','hover'),('238, 230, 214','text')]:
            src = src.replace('rgba('+rgb+',', 'rgba('+', '.join(map(str,bytes.fromhex(c[key][1:])))+',')
    if ed and name == BAR:
        return parts.config(src,ed)
    if ed and name == STYLE:
        return parts.styles(src,ed)
    return src


def replace(path, data):
    if data is None:
        path.unlink(missing_ok=True)
        return
    path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        f.write(data.encode())
        os.fchmod(f.fileno(), path.stat().st_mode & 0o777 if path.exists() else 0o600)
    os.replace(f.name, path)


def plan(root, options=None):
    state = root/'hypr/tint-arch.json'
    saved = json.loads(state.read_text()) if state.exists() else {}
    updates = {}
    for name in FILES:
        enabled = options and options['bar' if name in (STYLE,BAR) else 'windows' if name == LUA else 'menus']
        if name == LUA and options:
            ed = options.get('editor',{})
            enabled = enabled or (options['bar'] and ed.get('blur')) or any(ed.get('shortcuts',{}).values())
        if name == L1:
            enabled = options and (options.get('network') or options.get('battery'))
        elif name == ANCHORS:
            enabled = options and options.get('bar') and (options.get('network') or options.get('battery')) and (root/name).exists()
        elif name == SWAY:
            enabled = options and options.get('notifications')
        if not enabled and name not in saved:
            continue
        path = root/name
        if path.is_symlink() or (not path.is_file() and (name != SWAY or path.exists())):
            raise ValueError(f'Expected a regular Arch-Btw file at {path}')
        current = path.read_text() if path.exists() else None
        original, previous = saved.get(name, [current,current])
        if previous != current:
            raise ValueError(f'{name} changed outside Tint. Back up your edits and check {state}.')
        new = edit(name,original,options) if enabled else original
        if enabled:
            saved[name] = [original,new]
        else:
            del saved[name]
        if new != current:
            updates[path] = (current,new)

    def commit():
        done = []
        try:
            for path,(old,new) in updates.items():
                if path.is_symlink() or (path.read_text() if path.exists() else None) != old:
                    raise ValueError(f'{path} changed during Apply')
                replace(path,new)
                done.append(path)
            if saved:
                replace(state,json.dumps(saved))
            else:
                state.unlink(missing_ok=True)
        except Exception:
            for path in reversed(done):
                replace(path,updates[path][0])
            raise
        return any(root/name in updates for name in (STYLE,BAR))
    commit.panels = {name for name in (L1,SWAY,ANCHORS) if root/name in updates}
    return commit


def reload_bar():
    return subprocess.run(['pkill','-USR2','-u',str(os.getuid()),'-x','waybar']).returncode == 0
