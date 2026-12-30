import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from integrations import arch_btw as arch
import components
import widgets
import spectrum
import math
import random
from itertools import product


class Widgets(unittest.TestCase):
    def test_username(self):
        with patch.object(widgets,'fetch',side_effect=[{'total_count':3},{'total_count':17}]) as fetch:
            result = widgets.report('github','someone')
            self.assertIn('@someone · 3',result['text'])
            self.assertIn('17',result['tooltip'])
            self.assertIn('search/commits?',fetch.call_args.args[0])
            self.assertIn('author:someone+',fetch.call_args.args[0])
        with self.assertRaises(ValueError):
            widgets.settings('custom/github',{'github':'someone/repo'})

    def test_city(self):
        city = "King's Lynn"
        cmd = widgets.settings('custom/weather',{'weather':city})['exec']
        self.assertEqual(shlex.split(cmd)[-1],city)
        with patch.object(widgets,'fetch',return_value={'current_condition':[
                {'temp_C':'12','weatherDesc':[{'value':'Clear'}]}]}) as fetch:
            self.assertEqual(widgets.report('weather',city)['text'],'12°C')
            self.assertIn('King%27s%20Lynn',fetch.call_args.args[0])

    def test_pack(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'icons.json'
            path.write_text(json.dumps(widgets.PACK))
            self.assertEqual(widgets.read_pack(path),widgets.PACK)
            for invalid in [{'cpu':'{usage}'},{'exec':'sh'},[]]:
                path.write_text(json.dumps(invalid))
                with self.assertRaises(ValueError):
                    widgets.read_pack(path)

    def test_bindings(self):
        src = 'hl.bind(mainMod .. " + Q", action)'
        self.assertEqual(arch.shortcuts(src,{'Terminal':'super+shift+k'}),
                         'hl.bind("SUPER + SHIFT + k", action)')
        for bad in ('SUPER+C','super+Q")','SUPER+SUPER+K'):
            with self.assertRaises(ValueError):
                arch.shortcuts(src,{'Terminal':bad})
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/'hypr').mkdir()
            lua = root/arch.LUA
            lua.write_text(src)
            options = dict(windows=False,bar=False,menus=False,palette=[1,True,'#abcdef'],
                           editor={'shortcuts':{'Terminal':'super+k'}})
            arch.plan(root,options)()
            self.assertIn('SUPER + k',lua.read_text())
            arch.plan(root)()
            self.assertEqual(lua.read_text(),src)

    def test_layout(self):
        original = {'modules-left':[],'modules-center':[],'modules-right':[]}
        layout = components.layout(original)
        for key in widgets.MODULES:
            layout['hidden'].remove(key)
            layout['left'].append(key)
        ed = dict(layout=layout,clocks={},icons=widgets.PACK,spacing=1,picture='demo.png',
                  github='someone',weather='London',opacity=70,app_border=2,app_opacity=60,
                  font='Sans',size=12,tints={},blur=True)
        obj = json.loads(components.config(json.dumps(original),ed))
        self.assertEqual(obj['image#widget']['size'],24)
        self.assertIn('{bandwidthUpBytes}',obj['network#speed']['format'])
        self.assertIn('{bandwidthDownBytes}',obj['network#speed']['format'])
        self.assertIn('{}',obj['custom/github']['format'])
        css = components.styles('',ed)
        for part in ('opacity: 0.6','alpha(@base, 0.7)','border: 2px'):
            self.assertIn(part,css)
        lua = arch.edit(arch.LUA,'',dict(editor=ed,bar=True,windows=False,palette=[1,True,'#abcdef']))
        self.assertIn('namespace = "waybar"',lua)

    @unittest.skipUnless(shutil.which('ffmpeg'),'Requires ffmpeg')
    def test_gif(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ,XDG_CACHE_HOME=tmp):
            path = Path(tmp)/'small.gif'
            subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','testsrc=s=32x32:d=1',str(path)],check=True)
            cfg = widgets.picture(path,20)
            frame = subprocess.check_output(['sh','-c',cfg['exec']],text=True).strip()
            self.assertTrue(Path(frame).exists())
            self.assertEqual(len(list(Path(frame).parent.glob('*.png'))),10)

    @patch.object(Path,'is_file',return_value=True)
    def test_audio_migration(self,_):
        obj = {'modules-left':[],'modules-center':['custom/media'],'modules-right':[],
               'custom/media':{'format':'{}','on-click':'playerctl play-pause'}}
        old = dict(left=[],center=['custom/media'],right=[],hidden=['cava'])
        layout = components.migrate(old,components.layout(obj))
        self.assertEqual(layout['center'],['cava'])
        self.assertNotIn('cava',layout['hidden'])
        ed = dict(layout=layout,spacing=2,clocks={},icons={})
        result = json.loads(components.config(json.dumps(obj),ed))
        self.assertEqual(result['modules-center'],['group/audio'])
        self.assertEqual(result['group/audio']['modules'],['custom/spectrum','cffi/tint-title'])
        self.assertNotIn('cava',result)
        self.assertEqual(shlex.split(result['custom/spectrum']['exec'])[-1],'1')
        ed.update(show_title=False,sensitivity=30)
        result = json.loads(components.config(json.dumps(obj),ed))
        self.assertEqual(result['modules-center'],['custom/spectrum'])
        self.assertEqual(shlex.split(result['custom/spectrum']['exec'])[-1],'30')
        old.update(hidden=[],right=['cava'])
        migrated = components.migrate(old,components.layout(obj))
        self.assertEqual(migrated['right'],['cava'])
        self.assertEqual(migrated['center'],[])

    def test_spacing(self):
        cfg = widgets.settings('network#speed',{})
        self.assertEqual(cfg['min-length'],cfg['max-length'])
        ed = dict(font='Sans',size=14,tints={},padding={'cpu':4},
                  edges={'cpu':{'right':15,'top':3}},separators={'cpu':'left'})
        self.assertEqual(components.padding(ed,'cpu'),[4,15,3,0])
        css = components.styles('',ed)
        self.assertIn('#cpu { padding-right: 15px;',css)
        self.assertIn('#cpu { border-left: 1px solid',css)
        self.assertNotIn('#cpu { border-right:',css)

    def test_battery_hub_layout(self):
        obj = {'modules-left':[], 'modules-center':[], 'modules-right':[]}
        layout = components.layout(obj)
        hub = 'custom/battery-hub'
        ed = dict(layout=layout,spacing=2,icons={},clocks={})
        for old,new in [('hidden','right'),('right','left'),('left','hidden')]:
            layout[old].remove(hub)
            layout[new].append(hub)
            result = json.loads(components.config(json.dumps(obj),ed,Path('/tmp/test runtime')))
            self.assertIn(hub,components.layout(result)[new])
            if new != 'hidden':
                self.assertTrue(result[hub]['hide-empty-text'])
                self.assertEqual(shlex.split(result[hub]['exec'])[1],'/tmp/test runtime/battery-hub.py')

    def test_spectrum_visibility(self):
        config = widgets.settings('cava', {})
        self.assertEqual(config['return-type'], 'json')
        self.assertTrue(config['hide-empty-text'])
        with patch('builtins.print') as output:
            for frame in (spectrum.IDLE, '▅'*12, spectrum.IDLE, '▆'*12):
                spectrum.emit(frame)
        self.assertEqual([json.loads(c.args[0])['text'] for c in output.call_args_list],
                         ['', '▅'*12, '', '▆'*12])

    def test_spectrum(self):
        meter = spectrum.Meter(1)
        rng = random.Random(7)
        frames = [meter.update([rng.randint(-32000,32000) for _ in range(spectrum.SIZE)])
                  for _ in range(60)]
        self.assertGreater(len(set(frames)),10)
        self.assertNotIn('█'*12,frames)
        for frequency,band in [(440,4),(3000,9)]:
            samples = [int(28000*math.sin(math.tau*frequency*i/spectrum.RATE))
                       for i in range(spectrum.SIZE)]
            for _ in range(15):
                frame = meter.update(samples)
            self.assertIn(frame[band],'▇█')
            self.assertEqual(meter.levels.index(max(meter.levels)),band)
            self.assertLess(frame.count('█'),3)
        silent = [0]*spectrum.SIZE
        self.assertNotEqual(meter.update(silent),spectrum.IDLE)
        for _ in range(12):
            frame = meter.update(silent)
        self.assertEqual(frame,spectrum.IDLE)

    def test_sustained_loud_playback(self):
        for sensitivity in (1,150):
            meter = spectrum.Meter(sensitivity)
            with patch.object(spectrum,'spectrum',return_value=[0.8]*12):
                for _ in range(120):
                    loud = meter.update([1])
            self.assertNotIn('█',loud)
            with patch.object(spectrum,'spectrum',return_value=[0.08]*12):
                for _ in range(6):
                    quiet = meter.update([1])
            self.assertLess(spectrum.BLOCKS.index(quiet[0]),spectrum.BLOCKS.index(loud[0]))

    @patch.object(Path,'is_file',return_value=True)
    def test_audio_controls(self,_):
        obj = {'modules-left':['custom/media'],'modules-center':[],'modules-right':[],
               'custom/media':{'format':'{}'}}
        ed = dict(layout=components.layout(obj),spacing=2,clocks={},icons={})
        for mode,actions in components.PLAYBACK_MODES.items():
            for previous,show_next in product((False,True),repeat=2):
                for title in (False,True):
                    ed.update(playback=mode,show_previous=previous,show_next=show_next,show_title=title)
                    result = json.loads(components.config(json.dumps(obj),ed))
                    items = result.get('group/audio',{}).get('modules',result['modules-left'])
                    expected = ['custom/spectrum'] + (['cffi/tint-title'] if title else [])
                    for action in (('previous',) if previous else ()) + actions + (('next',) if show_next else ()):
                        key = 'custom/audio-'+action
                        expected.append(key)
                        self.assertEqual(result[key]['on-click'],'playerctl '+action)
                        self.assertIn(components.TRANSPORT[action][0],components.sample('cava',ed))
                    self.assertEqual(items,expected)

    def test_dynamic_playback_icon(self):
        obj = {'modules-left':['cava'],'modules-center':[],'modules-right':[]}
        ed = dict(layout=components.layout(obj),spacing=2,clocks={},icons={},playback='Play / Pause')
        config = json.loads(components.config(json.dumps(obj),ed))
        cmd = config['custom/audio-play-pause']['exec']
        for status,action in [('Playing','pause'),('Paused','play'),('Stopped',None),('',None)]:
            stub = 'playerctl() { echo "$STATUS"; }\n'
            output = subprocess.check_output(['sh','-c',stub+cmd],env={'STATUS':status},text=True)
            if action is None:
                self.assertEqual(json.loads(output)['text'], '')
                continue
            glyph,title = components.TRANSPORT[action]
            self.assertEqual(json.loads(output),dict(text=glyph,tooltip=title))

    def test_seek_and_audio_order(self):
        obj = {'modules-left':['custom/media'],'modules-center':[],'modules-right':[],
               'custom/media':{'format':'{}'}}
        ed = dict(layout=components.layout(obj),spacing=2,clocks={},icons={},
                  playback='Play / Pause',show_progress=True,
                  audio_order=['playback','title','title','progress','visualizer'])
        with patch.object(Path,'is_file',return_value=True):
            result = json.loads(components.config(json.dumps(obj),ed))
        self.assertEqual(result['group/audio']['modules'],
                         ['custom/audio-play-pause','cffi/tint-title','cffi/tint-seek','custom/spectrum'])
        self.assertTrue(result['cffi/tint-seek']['module_path'].endswith('tint-audio-v4.so'))
        ed.update(seek_width=196,seek_height=8,seek_color='#51e1aa',font='Sans',size=14,tints={})
        with patch.object(Path,'is_file',return_value=True):
            seek = json.loads(components.config(json.dumps(obj),ed))['cffi/tint-seek']
        self.assertEqual((seek['track-width'],seek['track-height']),(196,8))
        self.assertIn('#tint-seek { color: #51e1aa;',components.styles('',ed))
        ed.update(show_title=False,show_progress=False)
        self.assertEqual(components.audio_items(ed),['custom/audio-play-pause','custom/spectrum'])
        self.assertNotIn('cffi/tint-seek',json.loads(components.config(json.dumps(obj),ed)))

    def test_audio_time_labels(self):
        obj = {'modules-left':['cava'],'modules-center':[],'modules-right':[]}
        ed = dict(layout=components.layout(obj),spacing=2,clocks={},icons={},
                  audio_order=['title','progress','visualizer'],show_title=False)
        self.assertEqual(components.audio_order(ed)[:5],
                         ['title','elapsed','progress','duration','visualizer'])
        for elapsed,duration in product((False,True),repeat=2):
            ed.update(show_elapsed=elapsed,show_duration=duration)
            cfg = json.loads(components.config(json.dumps(obj),ed))
            expected = []
            for part,enabled in [('elapsed',elapsed),('duration',duration)]:
                key = 'custom/audio-'+part
                self.assertEqual(key in cfg,enabled)
                if enabled:
                    expected.append(key)
                    self.assertEqual(components.audio_part(key),part)
                    self.assertIn(components.audio_samples()[key],components.sample('cava',ed))
            expected.append('custom/spectrum')
            self.assertEqual(cfg.get('group/audio',{}).get('modules',cfg['modules-left']),expected)
        ed.update(audio_order=['duration','visualizer','elapsed'])
        self.assertEqual(components.audio_items(ed),['custom/audio-duration','custom/spectrum','custom/audio-elapsed'])

    def test_clock_dividers_are_opt_in(self):
        src = '#clock, #custom-language {\n    border-left: 1px solid @border;\n}\n'
        ed = dict(font='Sans',size=14,tints={})
        self.assertNotIn('border-left',components.styles(src,ed))
        ed['separators'] = {'custom/language':'right','clock#time':'left'}
        css = components.styles(src,ed)
        self.assertIn('#custom-language { border-right:',css)
        self.assertIn('#clock.time { border-left:',css)

    @patch.object(Path,'is_file',return_value=True)
    def test_audio_text(self,_):
        obj = {'modules-left':['custom/media'],'modules-center':[],'modules-right':[],
               'custom/media':{'on-click':'playerctl play-pause','max-length':32}}
        ed = dict(layout=components.layout(obj),spacing=2,clocks={},icons={},tints={},
                  size=14,font='Sans',title_width=210,show_elapsed=True,show_duration=True,
                  title_size=18,title_color='#f298cc',elapsed_size=12,elapsed_color='#76e6b9',
                  duration_size=20,duration_color='#ebcb77')
        title = json.loads(components.config(json.dumps(obj),ed))['cffi/tint-title']
        self.assertEqual(title['title-width'],210)
        self.assertEqual((title['scroll-speed'],title['scroll-delay-ms']),(30,1250))
        ed.update(title_speed=60,title_delay=0.45)
        changed = json.loads(components.config(json.dumps(obj),ed))['cffi/tint-title']
        self.assertEqual((changed['scroll-speed'],changed['scroll-delay-ms']),(60,450))
        self.assertNotIn('max-length',title)
        self.assertEqual(title['on-click'],'playerctl play-pause')
        css = components.styles('',ed)
        for part,(selector,_) in components.AUDIO_LABELS.items():
            self.assertIn(f"#{selector} {{ font-size: {ed[part+'_size']}px; color: {ed[part+'_color']};",css)
        ed['title_color'] = 'red; }'
        with self.assertRaises(ValueError):
            components.styles('',ed)
