"""Waybar widget configuration and periodic public data lookups."""
from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import sys
from urllib.parse import quote
from urllib.request import Request, urlopen

PACK = {'cpu':'','disk':'','memory':'','custom/connectivity':'',
        'network':'','network#speed':'󰓅','custom/github':'','custom/weather':'',
        'battery':'','bluetooth':'','temperature':'','backlight':''}
MODULES = {
    'cava': ('Audio visualizer', {}),
    'custom/battery-hub': ('Battery hub', {}),
    'network#speed': ('Network speed', {'min-length':26,'max-length':26,'align':0.5,'interval':1,'format':'↓ {bandwidthDownBytes} ↑ {bandwidthUpBytes}',
                                        'format-disconnected':'Offline'}),
    'image#widget': ('Picture or GIF', {}),
    'custom/github': ('GitHub commits', {}),
    'custom/weather': ('Weather', {}),
}


def read_pack(path):
    icons = json.loads(Path(path).expanduser().read_text())
    if not isinstance(icons,dict) or not icons or any(
        k not in PACK or not isinstance(v,str) or not re.fullmatch(r'[^{}<>&\x00-\x1f]{1,12}',v)
        for k,v in icons.items()
    ):
        raise ValueError('Expected component IDs and plain symbols. See the icon pack example.')
    return icons


def picture(value,size):
    path = Path(value).expanduser().resolve()
    if not path.is_file() or path.suffix.lower() not in ('.png','.jpg','.jpeg','.gif'):
        raise ValueError('Choose a local PNG, JPEG or GIF for the picture widget.')
    if path.suffix.lower() != '.gif':
        return {'path':str(path),'size':size}
    # Waybar loads static pixbufs. Decode once and select a frame by wall clock.
    cache = Path(os.getenv('XDG_CACHE_HOME') or Path.home()/'.cache')/'tint'
    folder = cache/hashlib.sha256(f'{path}:{path.stat().st_mtime_ns}:{size}'.encode()).hexdigest()
    folder.mkdir(parents=True,exist_ok=True)
    marker = folder/'count'
    if not marker.exists():
        try:
            subprocess.run(['ffmpeg','-nostdin','-v','error','-y','-i',str(path),
                            '-vf',f'fps=10,scale={size}:{size}:force_original_aspect_ratio=decrease',
                            '-frames:v','300',str(folder/'%d.png')],check=True,timeout=10)
        except (OSError,subprocess.SubprocessError) as exc:
            raise ValueError('GIF conversion failed. Check the file and install ffmpeg.') from exc
        count = len(list(folder.glob('*.png')))
        if not count:
            raise ValueError('GIF contains no usable frames.')
        marker.write_text(str(count))
    count = int(marker.read_text())
    return {'size':size,'interval':0.1,
            'exec':f'echo {shlex.quote(str(folder))}/$(( $(date +%s%1N) % {count} + 1 )).png'}


def settings(key,ed,runtime=None):
    runtime = runtime or Path(__file__).resolve().parent
    if key == 'custom/battery-hub':
        command = shlex.join(['python3',str(runtime/'battery-hub.py')])
        return {'exec':command,'interval':10,'return-type':'json','hide-empty-text':True,
                'on-click':command+' --show'}
    if key == 'cava':
        script = runtime/'spectrum.py'
        command = shlex.join(['python3',str(script),str(int(ed.get('sensitivity',1)))])
        return {'exec':command,'restart-interval':3,'format':'{}','tooltip':False,
                'return-type':'json','hide-empty-text':True}
    if key == 'image#widget':
        return picture(ed.get('picture',''),int(ed.get('sizes',{}).get(key,24)))
    if key not in ('custom/github','custom/weather'):
        return MODULES[key][1].copy()
    mode = key.split('/')[1]
    value = ed.get(mode,'').strip()
    if mode == 'github' and not re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9-]{0,38}',value,re.ASCII):
        raise ValueError('Enter a GitHub username.')
    if not value or not value.isprintable():
        raise ValueError('Enter a city for Weather.')
    return {'exec':shlex.join(['python3',str(runtime/'widgets.py'),mode,value]),
            'interval':900,'format':'{}','return-type':'json','escape':True}


def fetch(url):
    with urlopen(Request(url,headers={'User-Agent':'Tint/0.6.1'}),timeout=8) as response:
        return json.load(response)


def report(mode,value):
    if mode == 'weather':
        current = fetch('https://wttr.in/'+quote(value,safe='')+'?format=j1')['current_condition'][0]
        return dict(text=f"{current['temp_C']}°C",tooltip=value+' · '+current['weatherDesc'][0]['value'].strip())
    today = datetime.now(timezone.utc).date()
    def commits(start):
        url = f'https://api.github.com/search/commits?per_page=1&q=author:{value}+author-date:{start}..{today}'
        result = fetch(url)
        if result.get('incomplete_results'):
            raise ValueError('Incomplete search')
        return result['total_count']
    count = commits(today)
    week = commits(today-timedelta(days=6))
    return dict(text=f'@{value} · {count} commit{"s" if count != 1 else ""}',tooltip=f'Public commits (UTC) · today {count} · last 7 days {week}')


if __name__ == '__main__':
    try:
        result = report(*sys.argv[1:])
    except (OSError,ValueError,KeyError,IndexError,TypeError):
        result = dict(text='—',tooltip=sys.argv[1].title()+' unavailable. Check the setting or connection.')
    print(json.dumps(result))
