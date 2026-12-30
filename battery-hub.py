"""Report accessory batteries independently of the computer's battery."""
import json
import sys
from html import escape
from subprocess import run

from gi.repository import Gio, GLib

SERVICE = "org.freedesktop.UPower"


def devices():
    bus = Gio.bus_get_sync(Gio.BusType.SYSTEM, None)
    paths, = bus.call_sync(
        SERVICE, "/org/freedesktop/UPower", SERVICE, "EnumerateDevices",
        None, None, Gio.DBusCallFlags.NONE, 1500, None,
    ).unpack()
    for path in paths:
        try:
            info, = bus.call_sync(
                SERVICE, path, "org.freedesktop.DBus.Properties", "GetAll",
                GLib.Variant("(s)", (SERVICE + ".Device",)), None,
                Gio.DBusCallFlags.NONE, 900, None,
            ).unpack()
        except GLib.Error:  # Disconnected during enumeration
            continue
        yield info


def status(items):
    rows = []
    for item in items:
        if not item.get("IsPresent") or item.get("PowerSupply") or item.get("Type") == 1:
            continue
        percent = item.get("Percentage")
        if percent is None or not 0 <= percent <= 100 or item.get("BatteryLevel") == 0:
            continue
        name = item.get("Model") or item.get("NativePath") or "Device"
        charging = " · Charging" if item.get("State") == 1 else ""
        rows.append((round(percent), escape(name) + charging))
    if not rows:
        return {"text": "", "tooltip": ""}
    rows.sort()
    lowest = rows[0][0]
    return {
        "text": f"󰂯 {lowest}%",
        "tooltip": "\n".join(f"{name}   {level}%" for level, name in rows),
        "class": "critical" if lowest <= 15 else "warning" if lowest <= 30 else "normal",
    }


if __name__ == "__main__":
    try:
        result = status(devices())
    except GLib.Error:
        result = status([])
    if "--show" in sys.argv:
        run(["notify-send", "Battery hub", result["tooltip"] or "No device batteries reported"])
    else:
        print(json.dumps(result))
