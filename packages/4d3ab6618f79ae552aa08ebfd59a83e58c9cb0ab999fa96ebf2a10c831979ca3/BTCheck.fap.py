# /// flipctl
# name = "BT Check"
# icon = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAA4AAAAOCAYAAAAfSC3RAAAAO0lEQVR4nGNgoAH4D8VkaUSmSdZIUDO6JCE+UbYQ5Vx0v5Hkx/8MZIQqWTaS5UeKQpUY24nSSHaywwkAlSAf4e0+ZFAAAAAASUVORK5CYII="
# ///
"""Local Bluetooth diagnostics on flopaNX."""

from pathlib import Path


def available():
    home = Path.home()
    return (home / ".flopa-24/flipctl.sock").is_socket() and (
        home / ".flopa-run/wifi.sock"
    ).is_socket()


def read(path):
    try:
        return path.read_text().strip()
    except OSError:
        return ""


def snapshot(base=Path("/sys/class")):
    devices = sorted(
        p for p in (base / "bluetooth").glob("hci*") if p.name[3:].isdigit()
    )
    radios = [
        p for p in (base / "rfkill").glob("rfkill*") if read(p / "type") == "bluetooth"
    ]

    def blocked(field):
        values = [read(p / field) for p in radios]
        if "1" in values:
            return "Blocked"
        return "Clear" if values and all(v == "0" for v in values) else "Unknown"

    links = sum(len(list(p.glob(p.name + ":*"))) for p in devices)
    return [
        ("Controller", ", ".join(p.name for p in devices) or "Not detected"),
        ("Software block", blocked("soft")),
        ("Hardware block", blocked("hard")),
        ("Visible links", str(links) if devices else "-"),
    ]


def main():
    import flipctl

    def rows():
        if not available():
            return [
                flipctl.heading("BT Check"),
                flipctl.text("Requires flopaNX / FlipCTL 24"),
            ]
        return [
            flipctl.heading("BT Check   /   flopaNX"),
            flipctl.rule(),
            *(flipctl.pair(k, v) for k, v in snapshot()),
            flipctl.rule(),
            flipctl.text("HOME   Bluetooth settings"),
        ]

    flipctl.Detail(rows=rows, buttons=["Close", "", "", "", ""]).run(every=1.0)


if __name__ == "__main__":
    main()
