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
from integrations import arch_btw as arch
import components
from gi.repository import Gtk, Gio, Gdk, GLib


@unittest.skipUnless(os.environ.get('ARCH_CONFIG'),'Set ARCH_CONFIG to an Arch-Btw configuration tree')
class Integration(unittest.TestCase):
    def test_responsive_views(self):
        app = Gtk.Application(application_id='io.github.pzonTruong.Tint.SizeTest',
                              flags=Gio.ApplicationFlags.NON_UNIQUE)
        app.register(None)
        root = Path(os.environ['ARCH_CONFIG'])
        with patch.object(tint,'CONF',root/'hypr/hyprpaper.conf'),patch.object(tint.live.Stream,'start'):
            win = tint.Tint(app)
            self.addCleanup(win.destroy)
            win.stack.set_transition_type(Gtk.StackTransitionType.NONE)
            win.present()
            loop = GLib.MainLoop()
            GLib.timeout_add(150,lambda:loop.quit())
            loop.run()
            for width,height in [(500,600),(620,520),(790,780),(947,502),(947,1014),
                                 (1160,740),(1920,1080)]:
                with self.subTest(size=(width,height)):
                    win.responsive(None,width,height)
                    win.status.set_text('test' * 100)
                    sizes = []
                    for view in (0,2,3,4,1):
                        win.view.set_selected(view)
                        win.pages.allocate(width,height-47,-1,None)
                        panel = win.stack.get_visible_child()
                        adj = panel.get_hadjustment()
                        self.assertLessEqual(adj.get_upper(),adj.get_page_size()+1)
                        self.assertGreaterEqual(win.stack.get_height(),100)
                        self.assertGreater(win.picture.get_height(),70)
                        self.assertLessEqual(win.main_box.measure(Gtk.Orientation.HORIZONTAL,-1).minimum,width)
                        sizes.append(win.stack.get_width())
                    self.assertEqual(len(set(sizes)),1)
                    win.editor.open_layout()
                    win.editor.choose_key('clock#date')
                    win.pages.allocate(width,height-47,-1,None)
                    self.assertLessEqual(win.editor.board.measure(Gtk.Orientation.HORIZONTAL,-1).minimum,width)
                    self.assertLessEqual(win.editor.board.measure(Gtk.Orientation.VERTICAL,width).minimum,height-47)
                    win.editor.close_layout()
            win.preview_toggle.set_active(False)
            self.assertFalse(win.picture.get_visible())
            self.assertFalse(win.live.get_active())

    def test_drop_geometry(self):
        app = Gtk.Application(application_id='io.github.pzonTruong.Tint.LayoutTest',flags=Gio.ApplicationFlags.NON_UNIQUE)
        app.register(None)
        root = Path(os.environ['ARCH_CONFIG'])
        with patch.object(tint,'CONF',root/'hypr/hyprpaper.conf'),patch.object(tint.live.Stream,'start'):
            win = tint.Tint(app)
            self.addCleanup(win.destroy)
            ed = win.editor
            ed.open_layout()
            win.present()
            def settle():
                loop = GLib.MainLoop()
                GLib.timeout_add(100,lambda:loop.quit())
                loop.run()
            settle()
            def drop(key,side,y):
                ed.dragging = key
                target = next(c for c in ed.columns[side].observe_controllers() if isinstance(c,Gtk.DropTarget))
                target.emit('motion',10.,float(y))
                self.assertIsNotNone(ed.marker)
                self.assertTrue(target.emit('drop',key,10.,float(y)))
                ed.drag_end()
                self.assertIsNone(ed.marker)
                settle()
            ed.reset()
            settle()
            first,second = ed.ed['layout']['left'][:2]
            origin = ed.rows[first]
            height = origin.get_height()
            self.assertGreater(height,0)
            ed.mark('left',0)
            settle()
            self.assertEqual(origin.get_height(),height)
            ed.clear_marker()
            drop(second,'left',1)
            self.assertEqual(ed.ed['layout']['left'][0],second)
            self.assertIs(ed.rows[first],origin)
            for key in ed.ed['layout']['center'][:]:
                ed.place(key,'hidden')
            settle()
            drop(first,'center',15)
            self.assertEqual(ed.ed['layout']['center'],[first])
            self.assertIs(ed.rows[first],origin)
            adj = ed.columns['right'].get_vadjustment()
            adj.set_value(adj.get_upper()-adj.get_page_size())
            settle()
            drop(first,'right',ed.columns['right'].get_height()-1)
            self.assertEqual(ed.ed['layout']['right'][-1],first)
            ed.undo()
            self.assertEqual(ed.ed['layout']['center'],[first])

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
                self.assertEqual(win.stack.get_visible_child_name(),"taskbar")
                win.stack.set_visible_child_name("panels")
                self.assertEqual(win.view.get_selected(),2)
                win.compact_nav.set_selected(2)
                self.assertEqual(win.stack.get_visible_child_name(),"widgets")
                win.stack.set_visible_child_name("taskbar")
                ed = win.editor
                ed.open_button.emit('clicked')
                self.assertEqual(win.pages.get_visible_child_name(),'layout')
                win.position.set_selected(1)
                for k in components.EXTRAS:
                    if k not in ed.chips:
                        ed.add_items['left',k].emit('clicked')
                        self.assertIn(k,ed.chips)
                        self.assertNotIn(('right',k),ed.add_items)
                ed.reset()
                self.assertEqual(ed.ed['layout'],ed.initial)
                ed.chips['cava'].emit('clicked')
                self.assertTrue(ed.audio_settings.get_visible())
                ed.title_speed.set_value(56)
                ed.title_delay.set_value(0.75)
                self.assertEqual((ed.ed['title_speed'],ed.ed['title_delay']),(56,0.75))
                ed.title_width.set_value(174)
                self.assertEqual(ed.ed['title_width'],174)
                for i,part in enumerate(components.AUDIO_LABELS):
                    size,fill = ed.label_fields[part]
                    size.set_value(16+i)
                    fill.set_rgba(tint.editor.rgba('#52efac'))
                    self.assertEqual(ed.ed[part+'_color'],'#52efac')
                ed.reset_label('duration')
                self.assertNotIn('duration_size',ed.ed)
                self.assertEqual(ed.ed['elapsed_size'],17)
                ed.show_elapsed.set_active(True)
                ed.show_duration.set_active(True)
                self.assertIn('custom/audio-elapsed',components.audio_items(ed.ed))
                self.assertIn('custom/audio-duration',components.audio_items(ed.ed))
                ed.show_progress.set_active(True)
                ed.audio_settings.emit('clicked')
                self.assertTrue(ed.audio_window.get_visible())
                self.assertLessEqual(ed.audio_window.get_child().measure(Gtk.Orientation.HORIZONTAL,-1).minimum,460)
                ed.seek_sizes['seek_width'].set_value(180)
                ed.seek_sizes['seek_height'].set_value(8)
                ed.seek_color.set_rgba(tint.editor.rgba('#23acbf'))
                self.assertEqual(ed.ed['seek_color'],'#23acbf')
                ed.reset_seek()
                self.assertNotIn('seek_color',ed.ed)
                self.assertEqual(ed.ed['seek_width'],110)
                ed.audio_rows['visualizer'][3].emit('clicked')
                ed.audio_window.close()
                self.assertEqual(components.audio_order(ed.ed)[:2],['title','visualizer'])
                ed.show_progress.set_active(False)
                ed.playback.set_selected(1)
                ed.show_previous.set_active(True)
                self.assertEqual(components.audio_actions(ed.ed),("previous","play-pause"))
                ed.show_previous.set_active(False)
                ed.show_next.set_active(True)
                self.assertEqual(components.audio_actions(ed.ed),("play-pause","next"))
                ed.edge.set_selected(1)
                ed.padding.set_value(19)
                ed.separator.set_selected(2)
                self.assertEqual(ed.ed['edges']['cava'],{'left':19})
                self.assertEqual(ed.ed['separators']['cava'],'right')
                ed.chips['battery'].emit('clicked')
                self.assertFalse(ed.audio_settings.get_visible())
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
                ed.place('tray','center','cava')
                self.assertEqual(ed.ed['layout']['center'].index('tray')+1,ed.ed['layout']['center'].index('cava'))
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
                ed.done.emit('clicked')
                self.assertEqual(win.pages.get_visible_child_name(),'main')
                for i in range(5):
                    win.view.set_selected(i)
                    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32,800,450)
                    preview.draw(None,cairo.Context(surface),800,450,win)
                win.run(False,True)
                self.assertEqual(win.status.get_text(),'Arch-Btw applied.')
                config = json.loads((root/arch.BAR).read_text())
                runtime = root/"waybar-custom/tint-runtime"
                self.assertTrue(list(runtime.glob("*/spectrum.py")))
                self.assertIn(str(runtime),config["custom/spectrum"]["exec"])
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
