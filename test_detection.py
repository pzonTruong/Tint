import tempfile
import unittest
from pathlib import Path

from integrations import arch_btw as arch


class Detection(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def put(self, name, text):
        path = self.root/name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)

    def test_manifest_and_removal(self):
        self.put('arch-btw/manifest.json', '{"id":"arch-btw","schema":1}')
        self.assertFalse(arch.detect(self.root))
        self.put(arch.LUA, '/waybar-custom/launch.sh hl.bind')
        self.assertEqual(arch.detect(self.root), {'windows','notifications'})
        (self.root/arch.LUA).unlink()
        self.assertFalse(arch.detect(self.root))

    def test_legacy_requires_multiple_signatures(self):
        self.put(arch.STYLE, 'window#waybar @define-color lavender #custom-clock-status')
        self.put(arch.BAR, '{"modules-left":[],"modules-center":[],"modules-right":[],"position":"top","height":44}')
        self.put(arch.ROFI, 'textbox-keys')
        self.assertFalse(arch.detect(self.root))
        self.put(arch.LUA, '/waybar-custom/launch.sh hl.bind')
        self.assertIn('bar', arch.detect(self.root))
        self.put('arch-btw/manifest.json', 'invalid')
        self.assertFalse(arch.detect(self.root))
        self.put('arch-btw/manifest.json', '{"id":"arch-btw","schema":2}')
        self.assertFalse(arch.detect(self.root))

    def test_partial_restore_preserves_unavailable_files(self):
        self.put('hypr/tint-arch.json','{"waybar-custom/style.css":["before","after"]}')
        self.put(arch.STYLE,'after')
        arch.plan(self.root, features={'windows'})()
        self.assertEqual((self.root/arch.STYLE).read_text(),'after')
        self.assertIn('before',(self.root/'hypr/tint-arch.json').read_text())
