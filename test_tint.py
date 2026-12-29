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
                with patch.object(tint,"bar_sources",return_value=()), patch.object(arch,"plan") as plan:
                    win.run(False,True)
                    plan.assert_not_called()
                    self.assertIn("Restart Tint",win.status.get_text())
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
                self.assertEqual(win.stack.get_pages().get_n_items(),2)
                win.stack.set_visible_child_name('login')
                self.assertEqual(win.view.get_selected(),1)
                win.greeter.controls['scale'].set_value(121)
                win.greeter.controls['position'].set_selected(2)
                win.greeter.controls['clock'].set_active(False)
                with patch.object(tint,'login') as apply:
                    win.apply_login()
                    style = apply.call_args.args[2]
                    self.assertEqual(style['scale'],121)
                    self.assertFalse(style['clock'])
                self.assertEqual(conf.read_text(),old)
                win.stack.set_visible_child_name('desktop')
                self.assertEqual(win.view.get_selected(),0)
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

    @unittest.skipUnless(login.ROOT.is_dir(),'Sunrise theme unavailable')
    def test_sunrise(self):
        import shutil
        import subprocess
        source = login.ROOT/'Main.qml.tint-original'
        if not source.exists():
            source = login.ROOT/'Main.qml'
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            main = root/'Main.qml'
            original = source.read_bytes()
            main.write_bytes(original)
            for pos in range(3):
                style = dict(position=pos,font=pos,scale=[65,100,145][pos],field_size=18,
                             clock=False,scanlines=False,power=False,stripes=False,radius=32)
                login.update(root,'#abcdef',(tint.HERE/'demo.png').read_bytes(),style)
                self.assertIn('radius: 32',main.read_text())
                self.assertIn('sddm.login(account.text.trim(), password.text, session.currentIndex)',main.read_text())
                if shutil.which('qmlformat'):
                    subprocess.run(['qmlformat',main],stdout=subprocess.DEVNULL,check=True)
            login.update(root,'restore',b'')
            self.assertEqual(main.read_bytes(),original)

    def test_login_constraints(self):
        for bad in [dict(scale=200),dict(panel='red'),dict(position=-1),dict(font=True),
                    dict(clock='yes'),dict(unknown=True)]:
            with self.assertRaises(ValueError):
                login.validated(bad)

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
