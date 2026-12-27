"""Run with pkexec and isolated Python. Validate styling before modifying Sunrise."""
import json
import os
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path('/usr/share/sddm/themes/sunrise')


def write(path, data):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        f.write(data)
        os.fchmod(f.fileno(), 0o644)
    os.replace(f.name, path)


DEFAULTS = dict(position=0, scale=100, opacity=72, dim=14, radius=0, font=0,
                field_size=24, clock_size=100, panel='#13102b', text='#ffffff',
                ice='#8ce9ee', digits='#ffe6c1', accent='#ff9cb8', follow=True,
                clock=True, date=True, stripes=True, scanlines=True, power=True)
LIMITS = dict(position=(0,2), scale=(65,145), opacity=(10,100), dim=(0,90),
              radius=(0,48), font=(0,2), field_size=(14,28), clock_size=(60,115))


def validated(values):
    if not isinstance(values,dict) or values.keys()-DEFAULTS.keys():
        raise ValueError('Unknown Sunrise setting')
    values = {**DEFAULTS,**values}
    for name,value in values.items():
        if type(value) is not type(DEFAULTS[name]):
            raise ValueError('Invalid '+name)
        if name in LIMITS:
            lo,hi = LIMITS[name]
            if not lo <= value <= hi:
                raise ValueError('Out of range '+name)
        elif isinstance(value,str) and not re.fullmatch('#[0-9a-f]{6}',value):
            raise ValueError('Invalid '+name)
    return values


def customize(source,values):
    v = validated(values)

    def change(before,after):
        nonlocal source
        if source.count(before) != 1:
            raise ValueError('Unsupported Sunrise layout near '+before[:30])
        source = source.replace(before,after)

    def visible(key):
        return 'true' if v[key] else 'false'

    def alpha(name):
        return f'{round(255*v[name]/100):02x}'

    change('color: "#b813102b"', 'color: "#'+alpha('opacity')+v['panel'][1:]+'"\n        radius: '+str(v['radius']))
    change('#24101938','#'+alpha('dim')+'101938')
    change('property color ice: "#8ce9ee"', 'property color ice: "'+v['ice']+'"')
    change('color: "white"', 'color: "'+v['text']+'"')
    change('color: digit.dots ? root.rose : "#ffe6c1"', 'color: digit.dots ? root.rose : "'+v['digits']+'"')
    change('scale: Math.min(1.4, Math.max(0.82, root.width / 1400),',
           f'scale: Math.min({v["scale"]/100} * Math.min(1.4, Math.max(0.82, root.width / 1400)),')
    pos = [0.2,0.5,0.8][v['position']]
    change('x: Math.max(16, root.width * 0.20 - width * scale / 2)',
           f'x: Math.max(16, Math.min(root.width - 16 - width * scale, root.width * {pos} - width * scale / 2))')
    change('model: 75','model: '+('75' if v['scanlines'] else '0'))
    change('model: [root.ice,', 'model: '+visible('stripes')+' ? [root.ice,')
    change('"#ffe1a8"]','"#ffe1a8"] : []')
    change('id: clock',f'id: clock\n            visible: {visible("clock")}\n            transformOrigin: Item.Left\n            scale: {v["clock_size"]/100}')
    change('y: 27\n            text: Qt.formatDate', 'y: 27\n            visible: '+visible('date')+'\n            text: Qt.formatDate')
    change('x: 232; y: 240;', 'visible: '+visible('power')+'\n            x: 232; y: 240;')
    change('leftPadding: 32\n            font.family: root.mono\n            font.pixelSize: 24',
           'leftPadding: 32\n            font.family: root.mono\n            font.pixelSize: '+str(v['field_size']))
    if v['font']:
        change('terminalFont.status === FontLoader.Ready ? terminalFont.name : "monospace"',
               ['','"monospace"','"sans-serif"'][v['font']])
    return source


def update(root, accent, data, settings=None):
    main = root / 'Main.qml'
    original = root / 'Main.qml.tint-original'
    image = root / 'tint.png'
    if accent == 'restore':
        if original.exists():
            os.replace(original, main)
            image.unlink(missing_ok=True)
        return
    if not re.fullmatch('#[0-9a-f]{6}', accent) or not data.startswith(b'\x89PNG\r\n\x1a\n'):
        raise ValueError('Invalid color or image')
    if len(data) > 64000000:
        raise ValueError('Image too large')
    current = main.read_text()
    if original.exists() and 'source: "tint.png"' not in current:
        raise ValueError('Sunrise changed externally. Check the backup first.')
    source = original.read_text() if original.exists() else current
    key = 'source: "ichika_sunrise.png"'
    result, n = re.subn(r'property color rose: "#[0-9a-fA-F]{6}"',
                        f'property color rose: "{accent}"', source)
    if n != 1 or key not in source or (image.exists() and not original.exists()):
        raise ValueError('Unsupported Sunrise layout or existing tint.png')
    if settings is not None:
        result = customize(result,settings)
    if not original.exists():
        write(original, source.encode())
    write(image, data)
    write(main, result.replace(key, 'source: "tint.png"').encode())


if __name__ == '__main__':
    update(ROOT, sys.argv[1], sys.stdin.buffer.read(64000001),
           json.loads(sys.argv[2]) if len(sys.argv)>2 else None)
