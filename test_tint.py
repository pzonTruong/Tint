import os
os.environ['GSETTINGS_BACKEND'] = 'memory'
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import tint
import login
import cairo
import arch
import preview


class Tests(unittest.TestCase):
    def test_viewport(self):
        for width,height in [(1868,260),(1868,580),(600,280),(420,740)]:
            x,y,zoom = preview.viewport(width,height)
            self.assertAlmostEqual((width-2*x)/(height-2*y),16/9)
            self.assertAlmostEqual(min(x,y),0)
            self.assertGreater(zoom,0)

    def test_gui(self):
        app = tint.Gtk.Application(flags=tint.Gio.ApplicationFlags.NON_UNIQUE)
        app.register(None)
        with tempfile.TemporaryDirectory() as tmp, patch.object(tint, 'refresh', return_value='Applied'):
            root = Path(tmp)
            (root/'hypr').mkdir()
            conf = root/'hypr/hyprpaper.conf'
            old = 'wallpaper {\n    path = /old.png\n}\n'
            conf.write_text(old)
            with patch.object(tint, 'CONF', conf), patch.object(tint, 'BACKUP', root/'backup'):
                win = tint.Tint(app)
                win.auto.set_active(False)
                self.assertTrue(win.color.get_sensitive())
                win.auto.set_active(True)
                self.assertFalse(win.color.get_sensitive())
                images = []
                for view in (0, 1):
                    win.view.set_selected(view)
                    image = cairo.ImageSurface(cairo.FORMAT_ARGB32,600,280)
                    preview.draw(None,cairo.Context(image),600,280,win)
                    images.append(bytes(image.get_data()))
                    wide = cairo.ImageSurface(cairo.FORMAT_ARGB32,1868,280)
                    preview.draw(None,cairo.Context(wide),1868,280,win)
                    crop = cairo.ImageSurface(cairo.FORMAT_ARGB32,600,280)
                    ctx = cairo.Context(crop)
                    ctx.set_source_surface(wide,-634,0)
                    ctx.paint()
                    # Cairo antialiasing may vary slightly with surface origin.
                    error = sum(abs(a-b) for a,b in zip(bytes(crop.get_data()),images[-1]))
                    self.assertLess(error / len(images[-1]), 0.15)
                self.assertNotEqual(*images)
                win.run(False,True)
                self.assertEqual(conf.read_text(),old)
                self.assertFalse((root/'hypr/tint-wallpaper.png').exists())
                win.run(False)
                self.assertEqual(win.status.get_text(), 'Applied')
                self.assertIn('tint-wallpaper.png', conf.read_text())
                main = root/'Main.qml'
                original = 'source: "ichika_sunrise.png"\nproperty color rose: "#abcdef"'
                main.write_text(original)
                data = (root/'hypr/tint-wallpaper.png').read_bytes()
                login.update(root, '#abc123', data)
                self.assertIn('#abc123', main.read_text())
                login.update(root, 'restore', b'')
                self.assertEqual(main.read_text(), original)
                win.run(True)
                self.assertEqual(conf.read_text(), old)
                win.destroy()

    def test_bar(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/'hypr').mkdir()
            (root/'waybar-custom').mkdir()
            style = ''.join(f'@define-color {k} #123456;\n' for k in arch.colors(1,True,'#ffee00'))
            style += 'window#waybar {border-radius: 5px;}'
            (root/arch.STYLE).write_text(style)
            (root/arch.BAR).write_text('{\n"position":"top",\n"height":44,\n"margin-top":6\n}')
            options = dict(bar=True,windows=False,menus=False,palette=[1,True,'#ffee00'],
                           height=50,radius=12,position='bottom')
            self.assertTrue(arch.plan(root,options)())
            self.assertIn('12px',(root/arch.STYLE).read_text())
            self.assertIn('margin-bottom',(root/arch.BAR).read_text())
            self.assertFalse(arch.plan(root,options)())
            arch.plan(root)()
            self.assertEqual((root/arch.STYLE).read_text(),style)
            arch.plan(root,options)()
            (root/arch.STYLE).write_text('user edit')
            with self.assertRaises(ValueError):
                arch.plan(root)

    def test_multi(self):
        with self.assertRaises(ValueError):
            tint.wallpaper_config('path = a\npath = b', '/tmp/demo')

    def test_palette(self):
        pix = tint.GdkPixbuf.Pixbuf.new(tint.GdkPixbuf.Colorspace.RGB, False, 8, 48, 32)
        pix.fill(0x000000ff)
        self.assertEqual(tint.palette(pix)[0], 1)
        pix.fill(0xffffffff)
        self.assertEqual(tint.palette(pix)[0], 0)


if __name__ == '__main__':
    unittest.main()
