import hashlib
import json
import tempfile
import unittest
from unittest.mock import patch

import gi
gi.require_version('Gtk', '4.0')
import app_pages as pages


class Updates(unittest.TestCase):
    @patch.object(pages,'fetch')
    def test_release(self,fetch):
        name = 'tint-gtk-0.10.0-1-any.pkg.tar.zst'
        release = dict(tag_name='v0.10.0',assets=[dict(name=name),dict(name='SHA256SUMS')])
        fetch.return_value = json.dumps(release)
        self.assertEqual(pages.latest(),('v0.10.0',name))
        native = name.replace('-any.', '-'+pages.platform.machine()+'.')
        release['assets'].append(dict(name=native))
        fetch.return_value = json.dumps(release)
        self.assertEqual(pages.latest(),('v0.10.0',native))
        release['assets'].pop()
        release['assets'].pop()
        fetch.return_value = json.dumps(release)
        self.assertEqual(pages.latest(),('v0.10.0',None))
        for tag in ['v0.1.0','v'+pages.VERSION]:
            fetch.return_value = json.dumps(dict(tag_name=tag))
            self.assertIsNone(pages.latest())

    @patch.object(pages,'fetch')
    def test_checksum(self,fetch):
        data = b'package bytes'
        name = 'tint-gtk-0.10.0-1-any.pkg.tar.zst'
        sums = (hashlib.sha256(data).hexdigest()+'  '+name).encode()
        fetch.side_effect = [sums,data,sums,b'corrupt']
        with tempfile.TemporaryDirectory() as tmp, patch.object(pages.GLib,'get_user_cache_dir',return_value=tmp):
            path = pages.download('v0.10.0',name)
            with self.assertRaisesRegex(ValueError,'Checksum mismatch'):
                pages.download('v0.10.0',name)
            self.assertEqual(path.read_bytes(),data)
