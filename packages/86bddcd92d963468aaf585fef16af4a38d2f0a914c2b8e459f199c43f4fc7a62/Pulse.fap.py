# /// flipctl
# name = "Pulse"
# icon = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAA4AAAAOCAYAAAAfSC3RAAAAOElEQVR4nGNgGCjwn0SMopEUS/BqxGUYXo3/cYjj1UjIEAyNWD2PRY56gUNWdOAymRSXkGcL7QEAX6Q4yGO5tFkAAAAASUVORK5CYII="
# ///
"""A small Linux resource monitor."""

from pathlib import Path
import shutil
import flipctl

last = None


def rows():
    global last
    memory = {}
    for line in Path("/proc/meminfo").read_text().splitlines():
        bits = line.split()
        memory[bits[0]] = int(bits[1])
    ram = memory["MemTotal:"]
    used = ram - memory.get("MemAvailable:", memory["MemFree:"])
    cpu = list(map(int, Path("/proc/stat").read_text().splitlines()[0].split()[1:9]))
    total, idle = sum(cpu), sum(cpu[3:5])
    pct = (
        0 if last is None else 100 - (100 * (idle - last[1]) // max(1, total - last[0]))
    )
    last = total, idle
    fs = shutil.disk_usage(Path.home())
    up = int(float(Path("/proc/uptime").read_text().split()[0]))
    return [
        flipctl.heading("Pulse   /   System"),
        flipctl.rule(),
        flipctl.gauge(f"CPU  {pct}%", "", pct),
        flipctl.gauge(f"RAM  {used * 100 // ram}%", "", used * 100 // ram),
        flipctl.gauge(
            f"Disk  {fs.used * 100 // fs.total}%", "", fs.used * 100 // fs.total
        ),
        flipctl.pair("Free space", f"{fs.free / 2**30:.1f} GiB"),
        flipctl.pair("Uptime", f"{up // 3600}h {up // 60 % 60}m"),
    ]


flipctl.Detail(rows=rows, buttons=["Close", "", "", "", ""], fit_gauges=True).run(
    every=1.0
)
