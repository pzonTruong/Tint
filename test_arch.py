"""Run with ARCH_CONFIG pointing to an Arch-Btw config directory."""
import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
os.environ['GSETTINGS_BACKEND']='memory'
import cairo
import tint
import preview
import arch
import components
from gi.repository import Gtk, Gio, Gdk


@unittest.skipUnless(os.environ.get('ARCH_CONFIG'),'Set ARCH_CONFIG to an Arch-Btw configuration tree')
class Integration(unittest.TestCase):
    def test_customization(self):
        app = Gtk.Application(application_id='io.github.pzonTruong.Tint.Integration',flags=Gio.ApplicationFlags.NON_UNIQUE)
        app.register(None)
        src = Path(os.environ['ARCH_CONFIG'])
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in [*arch.FILES,'hypr/tint-arch.json','hypr/tint-controls.json']:
                if (src/name).is_file():
                    (root/name).parent.mkdir(parents=True,exist_ok=True)
                    shutil.copyfile(src/name,root/name)
            state = root/'hypr/tint-arch.json'
            old = json.loads(state.read_text()) if state.exists() else {}
            originals = {key:old[key][0] if key in old else (root/key).read_text()
                         for key in arch.FILES if (root/key).exists()}
            with patch.object(tint,'CONF',root/'hypr/hyprpaper.conf'),patch.object(arch,'reload_bar',return_value=True),patch.object(tint.Tint,'panel_status',return_value=''):
                win = tint.Tint(app)
                ed = win.editor
                win.position.set_selected(1)
                for k in components.EXTRAS:
                    if k not in ed.chips:
                        ed.add_items['left',k].emit('clicked')
                        self.assertIn(k,ed.chips)
                        self.assertNotIn(('right',k),ed.add_items)
                ed.reset()
                self.assertEqual(ed.ed['layout'],ed.initial)
                ed.chips['battery'].emit('clicked')
                ed.side.set_selected(0)
                ed.shift(-1)
                ed.icon.set_text('BAT')
                ed.sizes.set_value(19)
                ed.padding.set_value(7)
                color = Gdk.RGBA(); color.parse("#ff0000"); ed.tint.set_rgba(color)
                ed.removers['disk'].emit('clicked')
                self.assertNotIn('disk',ed.chips)
                ed.add_items['center','disk'].emit('clicked')
                self.assertIn('disk',ed.ed['layout']['center'])
                ed.undo_button.emit('clicked')
                self.assertNotIn('disk',ed.chips)
                ed.add_items['right','tray'].emit('clicked')
                ed.sizes.set_value(23)
                ed.place('tray','center','custom/media')
                self.assertEqual(ed.ed['layout']['center'].index('tray')+1,ed.ed['layout']['center'].index('custom/media'))
                ed.chips['clock#time'].emit('clicked')
                self.assertTrue(ed.clock_fields['clock#time'].get_parent().get_visible())
                ed.clock('clock#time',3)
                ed.clock('clock#date',5)
                ed.set_field('font','Noto Sans')
                ed.set_field('size',16)
                for i,key in enumerate(ed.switches):
                    color = Gdk.RGBA()
                    color.parse(['#115588','#882299','#445566'][i])
                    ed.swatches[key,'base'].set_rgba(color)
                    self.assertTrue(ed.switches[key].get_active())
                for i in range(5):
                    win.view.set_selected(i)
                    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32,800,450)
                    preview.draw(None,cairo.Context(surface),800,450,win)
                win.run(False,True)
                self.assertEqual(win.status.get_text(),'Arch-Btw applied.')
                config = json.loads((root/arch.BAR).read_text())
                self.assertIn('tray',config['modules-center'])
                self.assertEqual(config['tray']['icon-size'],23)
                self.assertIn('battery',config['modules-left'])
                self.assertNotIn('disk',config['modules-right'])
                self.assertEqual(config['battery']['format'],'BAT {capacity}%')
                self.assertEqual(config['battery']['on-click'],json.loads(originals[arch.BAR])['battery']['on-click'])
                self.assertEqual(config['clock#time']['interval'],1)
                self.assertEqual(config['clock#date']['format'],'{:%Y-%m-%d}')
                self.assertIn('#battery { font-size: 19px; }',(root/arch.STYLE).read_text())
                self.assertIn('#battery { padding: 0 7px; }',(root/arch.STYLE).read_text())
                self.assertIn('Noto Sans',(root/arch.STYLE).read_text())
                if arch.ANCHORS in originals:
                    anchors = json.loads((root/arch.ANCHORS).read_text())
                    for name in ('network','battery','bluetooth'):
                        self.assertEqual(anchors[name]['anchor'],'bottom-right')
                self.assertIn('#115588',(root/arch.L1).read_text())
                self.assertIn('#882299',(root/arch.L1).read_text())
                self.assertIn('#445566',(root/arch.SWAY).read_text())
                for name in (arch.SWAY,arch.L1):
                    errors = []
                    provider = Gtk.CssProvider()
                    provider.connect('parsing-error',lambda p,s,e:errors.append(str(e)) if e.domain=='gtk-css-parser-error-quark' else None)
                    provider.load_from_path(str(root/name))
                    self.assertFalse(errors,errors[:3])
                win.destroy()
                win = tint.Tint(app)
                self.assertIn('battery',win.editor.ed['layout']['left'])
                self.assertIn('tray',win.editor.chips)
                self.assertNotIn('disk',win.editor.chips)
                win.run(False,True)
                self.assertEqual(win.status.get_text(),'Arch-Btw applied.')
                win.run(True)
                for name,data in originals.items():
                    if data is None:
                        self.assertFalse((root/name).exists())
                    else:
                        self.assertTrue((root/name).read_text()==data,name)
                if arch.SWAY not in originals:
                    self.assertFalse((root/arch.SWAY).exists())
                win.destroy()


if __name__ == '__main__':
    unittest.main()
