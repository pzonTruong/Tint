import os
os.environ['GSETTINGS_BACKEND'] = 'memory'
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import tint
import login


class Tests(unittest.TestCase):
    def test_gui(self):
        app = tint.Gtk.Application(flags=tint.Gio.ApplicationFlags.NON_UNIQUE)
        app.register(None)
        with tempfile.TemporaryDirectory() as tmp, patch.object(tint, 'refresh', return_value='Applied'):
            root = Path(tmp)
            conf = root/'hyprpaper.conf'
            old = 'wallpaper {\n    path = /old.png\n}\n'
            conf.write_text(old)
            with patch.object(tint, 'CONF', conf), patch.object(tint, 'BACKUP', root/'backup'):
                win = tint.Tint(app)
                win.auto.set_active(False)
                self.assertTrue(win.color.get_sensitive())
                win.auto.set_active(True)
                self.assertFalse(win.color.get_sensitive())
                win.run(False)
                self.assertEqual(win.status.get_text(), 'Applied')
                self.assertIn('tint-wallpaper.png', conf.read_text())
                main = root/'Main.qml'
                original = 'source: "ichika_sunrise.png"\nproperty color rose: "#abcdef"'
                main.write_text(original)
                data = (root/'tint-wallpaper.png').read_bytes()
                login.update(root, '#abc123', data)
                self.assertIn('#abc123', main.read_text())
                login.update(root, 'restore', b'')
                self.assertEqual(main.read_text(), original)
                win.run(True)
                self.assertEqual(conf.read_text(), old)
                win.destroy()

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
