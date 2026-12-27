"""Run with pkexec and isolated Python. Accept only a PNG and a hex color."""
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


def update(root, accent, data):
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
    if not original.exists():
        write(original, source.encode())
    write(image, data)
    write(main, result.replace(key, 'source: "tint.png"').encode())


if __name__ == '__main__':
    update(ROOT, sys.argv[1], sys.stdin.buffer.read(64000001))
