"""Atomic text updates for Tint preferences and desktop files."""
import os
import tempfile


def replace(path, data):
    if data is None:
        path.unlink(missing_ok=True)
        return
    path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        f.write(data.encode())
        os.fchmod(f.fileno(), path.stat().st_mode & 0o777 if path.exists() else 0o600)
    os.replace(f.name, path)
