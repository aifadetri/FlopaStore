# /// flipctl
# name = "WiFi Lab NX"
# icon = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAA4AAAAOCAYAAAAfSC3RAAAAMElEQVR4nGNgGGjwnwAmSxNWzXhNJFYdSc4k1rmkO4Ncm4kC6IpJ0kyWBoo10gYAAMR3M83HNPZ8AAAAAElFTkSuQmCC"
# ///
"""WiFi Lab NX. Read-only link diagnostics and local file summaries for flopaNX."""

import datetime
import os
import queue
import re
import shutil
import signal
import stat
import subprocess
import tempfile
import threading
import time
from pathlib import Path

HOME = Path.home()
ROOT = HOME / ".local/share/wifi-lab-nx"
NET = Path("/sys/class/net")
LIMIT = 16 * 1024 * 1024
TOOLS = {"iw": ("sbin/iw", "bin/iw"), "tshark": ("bin/tshark",)}


def read(path):
    try:
        return path.read_text().strip()
    except OSError:
        return ""


def find(name, base=None):
    roots = [base] if base else [Path("/"), ROOT / "current"]
    for folder in roots:
        for rel in TOOLS[name]:
            path = folder / "usr" / rel
            if path.is_file() and os.access(path, os.X_OK):
                return path


def invoke(exe, args, timeout, data=None):
    env = dict(os.environ, LC_ALL="C", TZ="UTC")
    lib = exe.parents[1] / "lib/aarch64-linux-gnu"
    if exe.parent.parent != Path("/usr"):
        env["LD_LIBRARY_PATH"] = str(lib)
    # No shell or live packet source. TShark only receives a bounded file on stdin.
    return subprocess.run(
        [exe, *args],
        env=env,
        input=data,
        timeout=timeout,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        check=True,
    ).stdout.decode(errors="replace")


def channel(mhz):
    if mhz == 2484:
        return 14
    if 2412 <= mhz <= 2472:
        return (mhz - 2407) // 5
    if 5000 < mhz < 5925:
        return (mhz - 5000) // 5
    if mhz == 5935:
        return 2
    if 5955 <= mhz <= 7115:
        return (mhz - 5950) // 5


def parse_link(raw):
    result = {}
    for key, label in (("freq", "freq"), ("signal", "dbm"), ("tx bitrate", "rate")):
        m = re.search(r"^\s*" + key + r":\s*(-?\d+(?:\.\d+)?)", raw, re.MULTILINE)
        if m:
            result[label] = float(m[1]) if label == "rate" else int(float(m[1]))
    return result


def radios(root=NET):
    return sorted(
        p
        for p in root.glob("*")
        if (p / "wireless").exists()
        or (p / "phy80211").exists()
        or "DEVTYPE=wlan" in read(p / "uevent")
    )


def sample(choice):
    devices = radios()
    if not devices:
        return {}
    dev = next((p for p in devices if p.name == choice), None)
    if not dev:
        dev = next((p for p in devices if read(p / "carrier") == "1"), devices[0])
    out = {
        "name": dev.name,
        "devices": [p.name for p in devices],
        "up": read(dev / "carrier") == "1",
        "t": time.monotonic(),
    }
    for key in ("rx", "tx"):
        n = read(dev / "statistics" / (key + "_bytes"))
        if n.isdigit():
            out[key] = int(n)
    if not out["up"]:
        return out
    iw = find("iw")
    if iw:
        try:
            out.update(parse_link(invoke(iw, ["dev", dev.name, "link"], 2)))
        except (OSError, subprocess.SubprocessError):
            pass
    if "dbm" not in out:
        for line in read(Path("/proc/net/wireless")).splitlines():
            fields = line.split()
            if (
                len(fields) > 3
                and fields[0] == dev.name + ":"
                and re.fullmatch(r"-\d+\.?", fields[3])
            ):
                out["dbm"] = int(fields[3].rstrip("."))
    return out


def driver_info(name):
    """Read ETHTOOL_GDRVINFO, including firmware, without an ethtool package."""
    import ctypes
    import fcntl
    import socket
    import struct

    # Linux uapi ethtool_drvinfo, passed through the ifreq pointer on ARM64.
    info = ctypes.create_string_buffer(196)
    struct.pack_into("=I", info, 0, 3)
    request = struct.pack("@16sP16x", os.fsencode(name), ctypes.addressof(info))
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            fcntl.ioctl(sock.fileno(), 0x8946, request)
    except OSError:
        return ("", "", "")
    return tuple(
        s.partition(b"\0")[0].decode("ascii", "replace").strip()
        for s in struct.unpack_from("=32s32s32s", info, 4)
    )


def identity(device):
    # Report the advertised bus ID. A board can reuse another chip's PCI ID.
    for vendor, product, bus in (
        ("vendor", "device", "PCI"),
        ("idVendor", "idProduct", "USB"),
    ):
        for node in (device, device.parent) if bus == "USB" else (device,):
            pair = ":".join(
                read(node / p).lower().removeprefix("0x") for p in (vendor, product)
            )
            if re.fullmatch(r"[a-f0-9]{4}:[a-f0-9]{4}", pair):
                if bus == "PCI" and (node / "subsystem").is_symlink():
                    bus = (node / "subsystem").resolve().name.upper()
                family = {
                    "14e4:43ec": "BCM4356",
                    "14e4:43df": "BCM4354",
                    "14e4:4354": "BCM4354",
                }.get(pair)
                return (
                    family if bus == "PCI" and family else "Unknown",
                    bus + " " + pair,
                )
    return "Unknown", "Unknown"


def capabilities(raw):
    """Read supported interface types and channel counts, never perform a scan."""
    modes = []
    bands = {}
    section = False
    for line in raw.splitlines():
        item = line.strip()
        if item == "Supported interface modes:":
            section = True
            continue
        if section and item:
            if item.startswith("* "):
                modes.append(item[2:].strip())
            else:
                section = False
        freq = re.match(r"^\*\s+(\d+)(?:\.\d+)? MHz\s+\[\d+\]", item)
        if freq:
            mhz = int(freq[1])
            label = next(
                (
                    k
                    for low, high, k in (
                        (2400, 2500, "2.4 GHz"),
                        (4900, 5925, "5 GHz"),
                        (5925, 7125, "6 GHz"),
                        (57000, 71000, "60 GHz"),
                    )
                    if low <= mhz < high
                ),
                None,
            )
            if label:
                bands.setdefault(label, {})[mhz] = "disabled" not in item.lower()
    return sorted(set(modes)), [
        (label, f"{sum(entries.values())} / {len(entries)}")
        for label, entries in bands.items()
    ]


def hardware(choice):
    devices = radios()
    if not devices:
        return "", [
            (
                "Hardware Diagnostics",
                [("Radio", "Not detected"), ("Check", "Wi-Fi settings")],
            )
        ]
    dev = next((d for d in devices if d.name == choice), None)
    if not dev:
        if choice:
            return choice, [
                (
                    "Hardware Diagnostics",
                    [("Radio", "Disconnected"), ("Choose", "Link tab")],
                )
            ]
        dev = next((d for d in devices if read(d / "carrier") == "1"), devices[0])
    device = (dev / "device").resolve()
    driver, version, firmware = driver_info(dev.name)
    if not driver and (device / "driver").is_symlink():
        driver = (device / "driver").resolve().name
    version = version or read(device / "driver/module/version")
    model, bus = identity(device)
    phy = read(dev / "phy80211/name") or (dev / "phy80211").resolve().name
    if not re.fullmatch(r"phy\d+", phy):
        phy = ""
    pages = []

    def add(heading, rows):
        # Slice long kernel strings into readable rows without losing the suffix.
        lines = []
        for label, value in rows:
            text = " ".join(str(value).split()) or "Unknown"
            for pos in range(0, len(text), 22):
                lines.append((label if pos == 0 else "", text[pos : pos + 22]))
        for pos in range(0, len(lines), 3):
            pages.append((heading, lines[pos : pos + 3]))

    add(
        "Hardware Diagnostics",
        [
            ("ID family", model),
            ("Bus ID", bus),
            ("Radio", dev.name + " / " + (phy or "?")),
        ],
    )
    add("Driver", [("Name", driver), ("Version", version), ("Firmware", firmware)])
    add(
        "System",
        [
            ("Kernel", os.uname().release),
            ("Arch", os.uname().machine),
            ("Link", read(dev / "operstate")),
        ],
    )
    iw = find("iw")
    issue = ""
    raw = ""
    if not iw:
        issue = "Install iw in Tools"
    elif not phy:
        issue = "No PHY reported"
    else:
        try:
            raw = invoke(iw, ["phy", phy, "info"], 4)
        except (OSError, subprocess.SubprocessError):
            issue = "iw unavailable"
    modes, bands = capabilities(raw)
    if issue:
        add("Capabilities", [("Status", "Unknown"), ("Details", issue)])
    else:
        add(
            "Reported modes",
            [
                ("Station", "Yes" if "managed" in modes else "Not listed"),
                ("AP", "Yes" if "AP" in modes else "Not listed"),
                ("Monitor", "Yes" if "monitor" in modes else "Not listed"),
            ]
            if modes
            else [("Modes", "Unknown")],
        )
        other = [m for m in modes if m not in ("managed", "AP", "monitor")]
        if other:
            add("Other modes", [("Mode", m) for m in other])
        add("Channels enabled / all", bands or [("Bands", "Unknown")])
    stats = dev / "statistics"
    for direction in ("rx", "tx"):
        add(
            direction.upper() + " counters",
            [
                (label, read(stats / (direction + "_" + key)))
                for label, key in (
                    ("Packets", "packets"),
                    ("Errors", "errors"),
                    ("Dropped", "dropped"),
                )
            ],
        )
    return dev.name, pages


def save_report(report):
    name, pages = report
    folder = HOME / "Documents"
    folder.mkdir(exist_ok=True)
    if folder.resolve() != folder:
        raise OSError("Linked Documents folder")
    text = [
        "WiFi Lab NX 1.1.0 / Hardware Diagnostics",
        time.strftime("%Y-%m-%d %H:%M:%S"),
        name,
        "Reported by Linux. No mode or traffic tests were performed.",
    ]
    previous = None
    for heading, rows in pages:
        if previous != heading:
            previous = heading
            text.extend(["", "[" + heading + "]"])
        for label, value in rows:
            if label:
                text.append(label + ": " + value)
            else:
                text[-1] += value
    with tempfile.NamedTemporaryFile(
        mode="w",
        encoding="utf-8",
        dir=folder,
        prefix="wifi-",
        suffix=".txt",
        delete=False,
    ) as out:
        out.write("\n".join(text) + "\n")
    return Path(out.name).name


def speed(prev, now, key):
    if (
        not prev
        or prev.get("name") != now.get("name")
        or key not in prev
        or key not in now
    ):
        return None
    elapsed = now["t"] - prev["t"]
    if elapsed <= 0 or now[key] < prev[key]:
        return None
    return (now[key] - prev[key]) / elapsed


def human(n):
    if n is None:
        return "--"
    for unit in ["B", "KiB", "MiB", "GiB", "TiB"]:
        if n < 1024:
            break
        n /= 1024
    return f"{n:.1f} {unit}" if unit != "B" else f"{int(n)} B"


def captures():
    files = []
    for parent in (
        "Downloads/flopaDrop",
        "Documents/flopaDrop",
        "Downloads",
        "Documents",
    ):
        folder = HOME / parent
        try:
            if folder.resolve() != folder or not folder.is_dir():
                continue
            for p in folder.iterdir():
                if (
                    p.suffix.lower() in (".pcap", ".pcapng")
                    and not p.is_symlink()
                    and p.is_file()
                ):
                    files.append(p)
                    if len(files) == 100:
                        return sorted(files)
        except OSError:
            continue
    return sorted(files)


def protocols(output):
    counts = [0, 0, 0, 0]
    for line in output.splitlines():
        # frame.number is always populated. Address and payload fields are never requested.
        fields = line.split("\t")
        if len(fields) != 3 or not fields[0].isdigit():
            continue
        proto = fields[1] or fields[2]
        counts[{"6": 0, "17": 1, "1": 2, "58": 2}.get(proto, 3)] += 1
    return counts


def summarize(path):
    exe = find("tshark")
    if not exe:
        raise ValueError("Install TShark in Tools")
    if path not in captures():
        raise ValueError("File moved or missing")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as f:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise ValueError("Choose a regular file")
        data = f.read(LIMIT + 1)
    if len(data) > LIMIT:
        raise ValueError("Limit is 16 MiB per file")
    if data[:4] not in (
        b"\xd4\xc3\xb2\xa1",
        b"\xa1\xb2\xc3\xd4",
        b"\x0a\x0d\x0d\x0a",
        b"\x4d\x3c\xb2\xa1",
        b"\xa1\xb2\x3c\x4d",
    ):
        raise ValueError("Invalid PCAP header")
    args = [
        "-n",
        "-r",
        "-",
        "-c",
        "10000",
        "-T",
        "fields",
        "-E",
        "occurrence=f",
        "-e",
        "frame.number",
        "-e",
        "ip.proto",
        "-e",
        "ipv6.nxt",
    ]
    return protocols(invoke(exe, args, 20, data))


def install(notify, cancel):
    # The FlipCTL root is read-only. Resolve dependencies against a private copy
    # of dpkg status. No system locks, maintainer scripts or privilege changes.
    if (
        "VERSION_CODENAME=trixie" not in read(Path("/etc/os-release"))
        or os.uname().machine != "aarch64"
    ):
        raise ValueError("Needs ARM64 Debian 13")
    ROOT.mkdir(mode=0o700, parents=True, exist_ok=True)
    if shutil.disk_usage(ROOT).free < 300 * 1024 * 1024:
        raise ValueError("Free at least 300 MiB")
    with tempfile.TemporaryDirectory(dir=ROOT) as folder:
        w = Path(folder)
        for sub in ("lists/partial", "archive/partial", "root"):
            (w / sub).mkdir(parents=True)
        (w / "mirror.list").write_text(
            "deb [signed-by=/usr/share/keyrings/debian-archive-keyring.pgp] https://deb.debian.org/debian trixie main\n"
            "deb [signed-by=/usr/share/keyrings/debian-archive-keyring.pgp] https://deb.debian.org/debian-security trixie-security main\n"
        )
        shutil.copyfile("/var/lib/dpkg/status", w / "status")
        opts = {
            "Dir::State::status": w / "status",
            "Dir::Etc::sourcelist": w / "mirror.list",
            "Dir::Etc::sourceparts": "-",
            "Dir::State::lists": w / "lists",
            "Dir::Cache": w,
            "Dir::Cache::archives": w / "archive",
            "Dir::State::extended_states": w / "extended",
            "Acquire::Languages": "none",
            "Acquire::Retries": 1,
            "Acquire::https::Timeout": 15,
            "APT::Update::Error-Mode": "any",
            "Dir::Cache::pkgcache": "",
            "Dir::Cache::srcpkgcache": "",
        }
        apt = ["/usr/bin/apt-get", "-q", *[f"-o{k}={v}" for k, v in opts.items()]]

        def check_cancel():
            if cancel.is_set():
                raise ValueError("Setup cancelled")

        def run(args, timeout):
            check_cancel()
            deadline = time.monotonic() + timeout
            with subprocess.Popen(
                args,
                cwd=w,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                start_new_session=True,
            ) as proc:
                while proc.poll() is None:
                    if cancel.wait(0.15) or time.monotonic() > deadline:
                        # Only the private download or extraction worker and its children.
                        try:
                            os.killpg(proc.pid, signal.SIGKILL)
                        except ProcessLookupError:
                            pass
                        check_cancel()
                        raise subprocess.TimeoutExpired(args, timeout)
                if proc.returncode:
                    raise subprocess.CalledProcessError(proc.returncode, args)
                check_cancel()

        notify("Checking signed indexes")
        run(apt + ["update"], 180)
        notify("Downloading tools")
        run(
            apt
            + [
                "-y",
                "--download-only",
                "--no-install-recommends",
                "--no-remove",
                "install",
                *[k for k in TOOLS if not find(k, Path("/"))],
            ],
            300,
        )
        files = sorted((w / "archive").glob("*.deb"))
        for i, deb in enumerate(files):
            notify(f"Unpacking {i + 1} / {len(files)}")
            run(["/usr/bin/dpkg-deb", "-x", deb, w / "root"], 45)
        notify("Checking both tools")
        for key in TOOLS:
            exe = find(key, Path("/")) or find(key, w / "root")
            if not exe or not invoke(exe, ["--version"], 12):
                raise ValueError("Tool check failed")
        check_cancel()
        dest = ROOT / "current"
        if dest.exists():
            dest.rename(w / "previous")
        try:
            (w / "root").rename(dest)
        except OSError:
            if (w / "previous").exists():
                (w / "previous").rename(dest)
            raise
    return "Ready for use"


PANEL = r"""
import { Shell, AppKeys } from "@app/shell.slint";
export { AppKeys }
component Scope inherits Rectangle {
    in property <[int]> points;
    in property <string> caption;
    in property <string> value;
    background:black;
    Text { x:5px; y:2px; height:17px; width:111px; text:root.caption; color:white; overflow:elide; }
    Text { x:5px; y:18px; height:19px; width:111px; text:root.value; color:white; overflow:elide; }
    for p[i] in root.points: Rectangle {
        x:5px+i*4px; y:root.height - 5px - p*1px; width:3px; height:max(1px,p*1px);
        background:white;
    }
}
export component Lab inherits Shell {
    in property <int> tab;
    in property <int> bars;
    in property <string> status;
    in property <string> foot;
    in property <string> heading;
    in property <string> detail;
    in property <string> note;
    in property <string> action;
    in property <[string]> labels;
    in property <[string]> values;
    in property <[int]> leftgraph;
    in property <[int]> rightgraph;
    in property <[int]> share;
    in property <int> progress;
    Rectangle {
        x:0px; y:0px; width:256px; height:21px; background:black;
        for v[i] in [3,6,9,12]: Rectangle {
            x:5px+i*4px; y:16px - v*1px; width:3px; height:v*1px;
            background: i < root.bars ? white : black;
            border-width:1px; border-color:white;
        }
        Text { x:27px; width:101px; text:"WiFi Lab NX"; color:white; }
        Text { x:128px; width:123px; text:root.status; horizontal-alignment:right; color:white; overflow:elide; }
    }
    for label[i] in ["Link","Traffic","Files","Hardware","Tools"]: Rectangle {
        x:[2,44,96,138,209][i]*1px; y:23px; width:[41,51,41,70,45][i]*1px; height:18px;
        background:root.tab==i ? black : white;
        Text { text:label; color:root.tab==i ? white : black; horizontal-alignment:center; }
    }
    if root.tab < 2: Scope {
        x:4px; y:45px; width:122px; height:76px;
        points:root.leftgraph; caption:root.heading; value:root.detail;
    }
    if root.tab == 0: Rectangle {
        x:131px; y:45px; height:76px; width:121px;
        for label[i] in root.labels: Rectangle {
            y:i*19px; height:19px; width:121px;
            Text { x:2px; width:43px; text:label; }
            Text { x:44px; width:76px; horizontal-alignment:right; text:root.values[i]; overflow:elide; }
        }
    }
    if root.tab == 1: Scope {
        x:130px; y:45px; width:122px; height:76px;
        points:root.rightgraph; caption:root.note; value:root.action;
    }
    if root.tab == 2 && root.share.length > 0: Rectangle {
        x:4px; y:44px; width:248px; height:80px;
        Text { y:0px; width:247px; height:16px; text:root.heading; overflow:elide; }
        for label[i] in root.labels: Rectangle {
            x:0px; width:248px; y:16px+i*16px; height:16px;
            Text { x:0px; width:48px; text:label; }
            Rectangle { x:49px; y:4px; width:138px; height:9px; border-width:1px; border-color:black;
                Rectangle { x:0px; y:0px; width:root.share[i]*1px; height:9px; background:black; }
            }
            Text { x:188px; width:58px; horizontal-alignment:right; text:root.values[i]; }
        }
    }
    if root.tab == 3: Rectangle {
        x:4px; y:45px; width:248px; height:78px;
        Rectangle { x:0px; y:0px; width:248px; height:19px; background:black;
            Rectangle { x:6px; y:4px; width:11px; height:11px; border-width:2px; border-color:white; }
            for n in [0,1,2]: Rectangle {
                x:7px+n*4px; y:2px; width:1px; height:2px; background:white;
                Rectangle { x:0px; y:13px; width:1px; height:2px; background:white; }
            }
            Text { x:23px; width:180px; text:root.heading; color:white; overflow:elide; }
            Text { x:203px; width:40px; text:root.detail; horizontal-alignment:right; color:white; }
        }
        for label[i] in root.labels: Rectangle {
            x:0px; y:20px+i*19px; width:248px; height:19px;
            Text { x:4px; width:75px; text:label; overflow:elide; }
            Text { x:80px; width:164px; horizontal-alignment:right; text:root.values[i]; overflow:elide; }
        }
    }
    if root.tab==4 || (root.tab==2 && root.share.length==0): Rectangle {
        x:4px; y:45px; width:248px; height:77px;
        Rectangle { x:0px; y:0px; width:248px; height:19px; background:black;
            Text { x:5px; width:238px; text:root.heading; color:white; overflow:elide; }
        }
        Text { x:4px; y:21px; height:18px; width:240px; text:root.detail; overflow:elide; }
        Text { x:4px; y:39px; height:18px; width:240px; text:root.note; overflow:elide; }
        if root.progress < 0: Text { x:4px; y:57px; width:240px; height:18px; text:root.action; overflow:elide; }
        if root.progress >= 0: Rectangle { x:4px; y:62px; width:240px; height:10px; border-width:1px; border-color:black;
            Rectangle { x:root.progress*1px; width:40px; height:10px; background:black; }
        }
    }
    Rectangle { y:125px; width:256px; height:1px; background:black; }
    Text { y:126px; width:256px; height:18px; text:root.foot; horizontal-alignment:center; overflow:elide; }
}
"""


class Lab:
    def __init__(self, render, quit):
        self.render = render
        self.quit = quit
        self.tab = 0
        self.held = set()
        self.latest = {}
        self.choice = None
        self.history = []
        self.paused = False
        self.pending = ""
        self.inbox = queue.Queue()
        self.next_sample = 0
        self.confirm = False
        self.files = []
        self.index = 0
        self.counts = None
        self.notice = ""
        self.step = ""
        self.cancel = threading.Event()
        self.report = None
        self.saved = ""
        self.hardware_page = 0

    def start(self, kind, fn, *args):
        if self.pending:
            return
        self.pending = kind

        def background():
            try:
                result = fn(*args)
            except ValueError as exc:
                result = str(exc)
            except subprocess.TimeoutExpired:
                result = "Timed out. Try again."
            except (OSError, subprocess.SubprocessError):
                result = {
                    "setup": "Check Wi-Fi, space and time",
                    "file": "File could not be read",
                    "sample": {},
                    "hardware": "Radio unavailable",
                }[kind]
            self.inbox.put((kind, result))

        threading.Thread(target=background, daemon=True).start()

    def update(self, now):
        last = self.latest
        if last.get("name") != now.get("name") or now.get("up") != last.get("up"):
            self.history = []
            last = {}
        self.latest = now
        self.history.append(
            (now.get("dbm"), speed(last, now, "rx"), speed(last, now, "tx"))
        )
        self.history = self.history[-28:]

    def poll(self):
        changed = False
        while not self.inbox.empty():
            kind, value = self.inbox.get()
            if kind == "progress":
                self.step = value
                continue
            self.pending = ""
            if kind == "sample":
                if not self.paused:
                    self.update(value if isinstance(value, dict) else {})
            elif kind == "hardware":
                if self.tab == 3:
                    self.report = (
                        value
                        if isinstance(value, tuple)
                        else (
                            "",
                            [("Hardware Diagnostics", [("Radio", "Unavailable")])],
                        )
                    )
                    self.hardware_page = 0
            elif kind == "file" and isinstance(value, list):
                self.counts = value
                self.notice = ""
            else:
                self.notice = value
            changed = True
        if (
            self.tab < 2
            and not self.paused
            and not self.pending
            and time.monotonic() >= self.next_sample
        ):
            self.next_sample = time.monotonic() + 1
            self.start("sample", sample, self.choice)
        if self.tab == 3 and self.report is None and not self.pending:
            self.start("hardware", hardware, self.choice or self.latest.get("name"))
        if changed or self.pending in ("setup", "file"):
            self.draw()

    def press(self, text, down):
        if not down:
            self.held.discard(text)
            return
        if text in self.held:
            return
        self.held.add(text)
        key = {
            "\uf700": "up",
            "\uf701": "down",
            "\uf702": "left",
            "\uf703": "right",
            "\n": "ok",
            "b": "ok",
            "\b": "back",
            "z": "back",
        }.get(text)
        if self.pending == "setup":
            if key == "back":
                self.cancel.set()
                self.step = "Cancelling..."
            return
        if key == "back":
            if self.tab == 3 and self.saved:
                self.saved = ""
                self.draw()
            elif self.confirm or self.counts is not None:
                self.confirm = False
                self.counts = None
                self.draw()
            else:
                self.quit()
            return
        if self.pending == "file":
            return
        if key in ("left", "right"):
            self.tab = (self.tab + (1 if key == "right" else -1)) % 5
            self.confirm = False
            self.counts = None
            self.notice = ""
            self.next_sample = 0
            if self.tab == 3:
                self.report = None
                self.saved = ""
                self.hardware_page = 0
            if self.tab == 2:
                self.files = captures()
                self.index = 0
        elif key in ("up", "down"):
            delta = 1 if key == "down" else -1
            if self.tab == 3 and self.report:
                self.saved = ""
                self.hardware_page = (self.hardware_page + delta) % len(self.report[1])
            elif self.tab == 2 and self.files:
                self.index = (self.index + delta) % len(self.files)
                self.counts = None
                self.notice = ""
            elif self.tab < 2 and not self.pending:
                devices = self.latest.get("devices", [])
                if len(devices) > 1:
                    self.choice = devices[
                        (devices.index(self.latest["name"]) + delta) % len(devices)
                    ]
                    self.next_sample = 0
                    self.paused = False
        elif key == "ok":
            if self.tab == 2:
                if self.files:
                    self.notice = ""
                    self.counts = None
                    self.start("file", summarize, self.files[self.index])
                else:
                    self.files = captures()
            elif self.tab == 3:
                if self.saved:
                    self.saved = ""
                elif self.report:
                    try:
                        self.saved = save_report(self.report)
                    except OSError:
                        self.saved = "Error"
            elif self.tab == 4:
                if self.pending:
                    return
                if self.confirm:
                    self.confirm = False
                    self.notice = ""
                    self.step = "Starting"
                    self.cancel.clear()
                    self.start(
                        "setup",
                        install,
                        lambda s: self.inbox.put(("progress", s)),
                        self.cancel,
                    )
                elif not all(find(k, Path("/")) for k in TOOLS):
                    self.confirm = True
            else:
                self.paused = not self.paused
                if not self.paused:
                    self.latest = {}
                    self.next_sample = 0
        self.draw()

    def graph(self, k):
        vals = [row[k] for row in self.history]
        scale = max([1] + [x for x in vals if x is not None])

        def height(v):
            if v is None:
                return 0
            ratio = (v + 100) / 70 if k == 0 else v / scale
            return max(0, min(33, round(33 * ratio)))

        return [0] * (28 - len(vals)) + [height(v) for v in vals]

    def draw(self):
        s = self.latest
        level = s.get("dbm")
        strength = (
            sum(level >= bound for bound in [-100, -80, -68, -55])
            if level is not None
            else 0
        )
        status = s.get("name", "No radio" if self.history else "Reading...")
        if s:
            status += " / " + ("Hold" if self.paused else "Up" if s["up"] else "Down")
        foot = "L/R Tabs   A " + ("Live" if self.paused else "Hold") + "   B Exit"
        title = detail = note = action = ""
        labels = []
        values = []
        share = []
        busy = self.pending in ("setup", "file")
        if self.tab == 0:
            title = "Signal / 28 pts"
            detail = (
                f"{level} dBm"
                if level is not None
                else ("No signal data" if s.get("up") else "Offline")
            )
            freq = s.get("freq")
            rate = s.get("rate")
            labels = ["Band", "Ch", "MHz", "TX"]
            band = "2.4" if (freq or 0) < 3000 else "5" if freq < 5925 else "6"
            values = [
                band + " GHz" if freq else "--",
                str(channel(freq) or "--") if freq else "--",
                str(freq or "--"),
                f"{rate:g} Mb/s" if rate is not None else "--",
            ]
            if not s.get("up") and not self.paused:
                foot = "L/R Tabs   HOME WiFi   B Exit"
            elif not find("iw") and not self.paused:
                foot = "Tools for iw   A Hold   B Exit"
            elif len(s.get("devices", [])) > 1:
                foot = (
                    "U/D Radio   A " + ("Live" if self.paused else "Hold") + "   B Exit"
                )
        elif self.tab == 1:
            _, rx, tx = self.history[-1] if self.history else (None, None, None)
            title, detail = "RX / Down", human(rx) + "/s"
            note, action = "TX / Up", human(tx) + "/s"
        elif self.tab == 2:
            status = "TShark / Files"
            if self.files:
                name = self.files[self.index].name
                title = f"{self.index + 1}/{len(self.files)}  " + "".join(
                    c if c.isprintable() else " " for c in name
                )
                detail = self.notice or (
                    "Reading locally..." if busy else "Summary only / 10k frames max"
                )
                note = "TCP   UDP   ICMP   Other"
                action = "16 MiB limit / PCAP or PCAPNG"
                foot = "U/D File   A Read   B Exit"
                if self.counts is not None:
                    labels = ["TCP", "UDP", "ICMP", "Other"]
                    total = sum(self.counts)
                    status = f"{total} frames"
                    values = list(map(str, self.counts))
                    share = [round(138 * n / max(total, 1)) for n in self.counts]
                    foot = "U/D File   A Reread   B Back"
            else:
                title = "No local PCAP files"
                detail = "Send a file to flopaDrop Inbox"
                note = "or use Downloads / Documents"
                action = "PCAP, PCAPNG up to 16 MiB"
                foot = "L/R Tabs   A Refresh   B Exit"
        elif self.tab == 3:
            status = "Hardware"
            title = "Hardware Diagnostics"
            foot = "L/R Tabs   B Exit"
            if self.saved:
                title = "Report saved" if self.saved != "Error" else "Save failed"
                labels = ["Folder", "File"] if self.saved != "Error" else ["Check"]
                values = (
                    ["Documents", self.saved]
                    if self.saved != "Error"
                    else ["Storage access"]
                )
                foot = "A or B   Return"
            elif self.report:
                name, pages = self.report
                status = name or "Hardware"
                title, rows = pages[self.hardware_page]
                detail = f"{self.hardware_page + 1}/{len(pages)}"
                labels = [pair[0] for pair in rows]
                values = [pair[1] for pair in rows]
                foot = "U/D Page   A Save   B Exit"
            else:
                labels = ["Radio"]
                values = ["Reading..."]
        else:
            status = "Local tools"
            if self.pending == "setup":
                title = "Setting up / Debian 13"
                detail = self.step
                note = "Keep this app open"
                foot = "B Cancel setup"
            elif self.confirm:
                title = "Get tools from Debian?"
                detail = "About 34 MB over HTTPS"
                note = "Allow 300 MiB of free space"
                action = "App folder only / no root"
                foot = "A Confirm   B Cancel"
            else:
                title = (
                    "Tools / " + str(sum(bool(find(k)) for k in TOOLS)) + " of 2 ready"
                )
                detail = "iw      /  " + ("Ready" if find("iw") else "Missing")
                note = "TShark  /  " + ("Ready" if find("tshark") else "Missing")
                action = self.notice or "Debian 13 / ARM64"
                foot = (
                    "L/R Tabs   A Setup   B Exit"
                    if not all(find(k, Path("/")) for k in TOOLS)
                    else "L/R Tabs   B Exit"
                )
        self.render(
            tab=self.tab,
            status=status,
            bars=strength,
            foot=foot,
            heading=title,
            detail=detail,
            note=note,
            action=action,
            labels=labels,
            values=values,
            share=share,
            leftgraph=self.graph(0 if self.tab == 0 else 1),
            rightgraph=self.graph(2),
            progress=int(abs((time.monotonic() * 125) % 400 - 200)) if busy else -1,
        )


def main():
    import flipctl

    if not all(
        (HOME / p).is_socket()
        for p in (".flopa-24/flipctl.sock", ".flopa-run/wifi.sock")
    ):
        flipctl.Detail(
            rows=lambda: [
                flipctl.heading("WiFi Lab NX"),
                flipctl.text("Requires flopaNX / FlipCTL 24"),
            ],
            buttons=["Close", "", "", "", ""],
        ).run()
        return
    import slint

    ui = Path(os.environ.get("FLIPCTL_UI", "/usr/share/flipctl/ui"))
    compiler = slint.native.Compiler()
    compiler.library_paths = {
        "flipctl": ui / "crates/flipper-ui/ui",
        "app": ui / "crates/flipctl-app/ui",
        "theme": ui / "theme.slint",
    }
    with tempfile.TemporaryDirectory() as work:
        script = Path(work) / "lab.slint"
        script.write_text(PANEL)
        built = compiler.build_from_path(script)
        for msg in built.diagnostics:
            print(msg, flush=True)
        page = built.component("Lab").create()
        models = {}

        def render(**props):
            for name, value in props.items():
                if isinstance(value, list):
                    value = slint.ListModel(value)
                    models[name] = value
                page.set_property(name, value)

        lab = Lab(render, slint.quit_event_loop)
        page.set_global_callback("AppKeys", "key", lab.press)
        lab.draw()
        timer = slint.Timer()
        timer.start(
            slint.TimerMode.Repeated, datetime.timedelta(milliseconds=150), lab.poll
        )
        page.show()
        try:
            slint.run_event_loop()
        finally:
            page.hide()


if __name__ == "__main__":
    main()
