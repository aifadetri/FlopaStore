#!/usr/bin/env python3
# /// flipctl
# name = "FlopaStore"
# icon = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAA4AAAAOCAYAAAAfSC3RAAAAOUlEQVR4nGNgoBL4TwDj1ESMwdTR+B+NTYhPHY2kYAznkmIzdifgAAQ14nIWURqxKaS+RpJDlGQAAEdXQr6vArRuAAAAAElFTkSuQmCC"
# ///
# https://github.com/aifadetri/FlopaStore · 0.3.0
"""Catalog and installation logic for FlipCTL Python apps."""

import ast
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import tempfile
import time
import tomllib
import urllib.parse
import urllib.request

DEFAULT = "https://raw.githubusercontent.com/aifadetri/FlopaStore/refs/heads/main/catalog.json"
NX_CATALOG = DEFAULT.rsplit("/", 1)[0] + "/flopanx.json"
NX_FORMAT = "flopastore-nx-v1"
BUNDLED = {}
VERSION = "0.3.0"
RELEASE_NOTES = "Find Switch-only apps on flopaNX. Shared apps and their updates stay available on both platforms."
STORE_URL = DEFAULT.rsplit("/", 1)[0] + "/store.json"
FOLDERS = ("Games", "Network", "System", "Media", "Test Tools", "USB", "SDR")
MAX_APP = 1024 * 1024
MAX_INDEX = 256 * 1024
ICON_NAMES = (
    "flopadrop",
    "pulse",
    "bluetooth",
    "switch",
    "focus",
    "dice",
    "lights",
    "box",
    "shop",
    "sync",
    "plus",
    "link",
)


class Problem(Exception):
    pass


def require(ok, message):
    if not ok:
        raise Problem(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def source_url(value):
    require(
        isinstance(value, str)
        and 9 <= len(value) <= 300
        and value.isascii()
        and value.isprintable()
        and not any(c in value for c in " \\?#@%"),
        "Use a public HTTPS URL",
    )
    try:
        u = urllib.parse.urlsplit(value)
        require(
            u.scheme == "https"
            and u.hostname
            and re.fullmatch(r"[a-zA-Z0-9.-]+", u.hostname)
            and u.port in (None, 443)
            and u.username is None,
            "Use HTTPS on port 443",
        )
    except ValueError:
        raise Problem("Invalid URL") from None
    require(
        re.fullmatch(r"/[A-Za-z0-9_./-]*", u.path or "/")
        and all(p not in (".", "..") for p in u.path.split("/")),
        "Check the catalog path",
    )
    path = u.path if u.path.endswith(".json") else u.path.rstrip("/") + "/catalog.json"
    return "https://" + u.hostname + path


class Direct(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def fetch(url, limit):
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "FlopaStore/" + VERSION, "Cache-Control": "no-cache"},
    )
    with urllib.request.build_opener(Direct()).open(req, timeout=10) as res:
        require(res.status == 200 and res.geturl() == url, "Need a direct HTTPS link")
        block = bytearray()
        until = time.monotonic() + 35
        while True:
            require(time.monotonic() < until, "Connection timed out")
            chunk = res.read(16384)
            if not chunk:
                break
            block.extend(chunk)
            require(len(block) <= limit, "Download too large")
        return bytes(block)


def text_field(s, length):
    require(
        isinstance(s, str)
        and s.isascii()
        and s.isprintable()
        and 0 < len(s) <= length
        and s == s.strip(),
        "Invalid catalog text",
    )
    return s


def folder(entry):
    category = entry.get("category")
    if category in FOLDERS:
        return category
    return {"Play": "Games", "Tools": "System", "Files": "Network"}.get(
        category, "Local"
    )


def version(value):
    require(
        isinstance(value, str)
        and re.fullmatch(r"[0-9]{1,6}\.[0-9]{1,6}\.[0-9]{1,6}", value),
        "Invalid version",
    )
    return tuple(map(int, value.split(".")))


def store_release(raw):
    require(len(raw) <= 8192, "Update index too large")
    item = json.loads(raw)
    require(
        item["format"] == "flopastore-client-v1" and item["name"] == "FlopaStore",
        "Unknown client",
    )
    version(item["version"])
    text_field(item["notes"], 512)
    require(
        type(item["size"]) is int
        and 0 < item["size"] <= MAX_APP
        and re.fullmatch("[a-f0-9]{64}", item["sha256"]),
        "Bad client details",
    )
    require(
        item["file"] == "packages/" + item["sha256"] + "/FlopaStore.fap.py",
        "Bad client path",
    )
    return item


def on_flopanx(home):
    # Both sockets live in the guest home exported by the Switch panel.
    return (home / ".flopa-24/flipctl.sock").is_socket() and (
        home / ".flopa-run/wifi.sock"
    ).is_socket()


def compatible(entry, is_nx):
    platform = entry.get("platform", "all")
    return platform == "all" or (platform == "flopaNX" and is_nx)


def catalog(raw, *, is_nx=False):
    require(len(raw) <= MAX_INDEX, "Catalog too large")
    obj = json.loads(raw)
    require(
        isinstance(obj, dict)
        and obj.get("format") == (NX_FORMAT if is_nx else "flopastore-v1"),
        "Unknown catalog",
    )
    text_field(obj["name"], 32)
    rows = obj["apps"]
    require(isinstance(rows, list) and len(rows) <= 256, "Invalid app count")
    names = set()
    ids = set()
    for a in rows:
        require(compatible(a, is_nx), "Incompatible app platform")
        for field, n in (
            ("id", 36),
            ("name", 26),
            ("version", 20),
            ("author", 32),
            ("category", 12),
            ("description", 160),
            ("file", 160),
            ("sha256", 64),
        ):
            text_field(a[field], n)
        require(
            re.fullmatch(r"[a-z][a-z0-9-]*", a["id"]) and a["id"] not in ids,
            "Invalid app ID",
        )
        ids.add(a["id"])
        require(
            re.fullmatch(r"[0-9]{1,6}\.[0-9]{1,6}\.[0-9]{1,6}", a["version"]),
            "Invalid version",
        )
        require(
            re.fullmatch(r"(?:[a-zA-Z0-9_-]+/)*[a-zA-Z0-9_-]+\.fap\.py", a["file"]),
            "Invalid package path",
        )
        key = a["file"].split("/")[-1].lower()
        require(
            key not in names and key != "flopastore.fap.py",
            "Reserved or duplicate file",
        )
        names.add(key)
        require(
            re.fullmatch(r"[a-f0-9]{64}", a["sha256"])
            and type(a["size"]) is int
            and 0 < a["size"] <= MAX_APP,
            "Invalid package details",
        )
        if "notes" in a:
            text_field(a["notes"], 512)
        require(a.get("icon", "box") in ICON_NAMES, "Unknown icon")
    return obj


def check_script(data, entry):
    require(
        len(data) == entry["size"] and digest(data) == entry["sha256"],
        "Checksum mismatch",
    )
    source = data.decode("utf-8-sig")
    lines = source[:8192].splitlines()
    start = lines.index("# /// flipctl")
    stop = lines.index("# ///", start + 1)
    headers = lines[start + 1 : stop]
    require(all(line.startswith("#") for line in headers), "Missing FlipCTL metadata")
    meta = tomllib.loads("\n".join(line[1:].removeprefix(" ") for line in headers))
    require(meta.get("name") == entry["name"], "App name mismatch")
    ast.parse(source)


def atomic(path, data, *, replace=True):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        dir=path.parent, prefix=".store-", delete=False
    ) as out:
        tmp = Path(out.name)
        try:
            out.write(data)
            out.flush()
            os.fsync(out.fileno())
            out.close()
            if replace:
                os.replace(tmp, path)
            else:
                os.link(tmp, path)
        finally:
            tmp.unlink(missing_ok=True)


class Store:
    def __init__(self, home):
        self.home = Path(home).resolve()
        self.is_nx = on_flopanx(self.home)
        self.base = self.home / ".config/flopastore"
        self.folder = self.home / "Apps/Local"
        self.client = self.folder / "FlopaStore.fap.py"
        self.running_sha = None
        self.config = self.base / "sources.json"
        self.ledger = self.base / "installed.json"
        self.urls = [DEFAULT]
        self.url = DEFAULT
        self.records = {}
        if self.config.is_file():
            conf = json.loads(self.config.read_text())
            for value in conf["sources"]:
                url = source_url(value)
                if url not in self.urls:
                    self.urls.append(url)
            if conf.get("active") in self.urls:
                self.url = conf["active"]
        if self.ledger.is_file():
            self.records = json.loads(self.ledger.read_text())
            require(isinstance(self.records, dict), "Invalid app records")

    def select(self, url, remove=None):
        url = source_url(url)
        urls = [v for v in self.urls if v != remove or v == DEFAULT]
        if url not in urls:
            urls.append(url)
        require(len(urls) <= 12, "Source limit reached")
        atomic(
            self.config, json.dumps(dict(active=url, sources=urls), indent=2).encode()
        )
        self.urls, self.url = urls, url

    def cache(self, url):
        return self.base / (digest(url.encode()) + ".json")

    def endpoint(self, url):
        return NX_CATALOG if self.is_nx and url == DEFAULT else url

    def decode(self, raw, url):
        return catalog(raw, is_nx=self.is_nx and url == DEFAULT)

    def refresh(self, url):
        url = source_url(url)
        endpoint = self.endpoint(url)
        raw = fetch(endpoint, MAX_INDEX)
        obj = self.decode(raw, url)
        atomic(self.cache(endpoint), raw)
        return obj

    def safe_path(self, group, name):
        path = self.folder.parent / group / name
        for parent in (self.folder.parent, path.parent):
            require(not parent.is_symlink(), "Linked app folder")
        return path

    def path(self, entry):
        name = entry["file"].split("/")[-1]
        return self.safe_path(folder(entry), name)

    def locate(self, entry):
        dest = self.path(entry)
        record = self.records.get(dest.name, {})
        group = record.get("folder", "Local")
        require(group in (*FOLDERS, "Local"), "Unknown folder")
        old = self.safe_path(group, dest.name)
        if os.path.lexists(old):
            return old
        return dest

    def status(self, entry):
        require(compatible(entry, self.is_nx), "Requires flopaNX")
        p = self.locate(entry)
        if not os.path.lexists(p):
            return "Get"
        st = p.lstat()
        if not stat.S_ISREG(st.st_mode) or st.st_size > MAX_APP:
            return "Local"
        sha = digest(p.read_bytes())
        record = self.records.get(p.name, {})
        managed = (
            record.get("sha256") == sha
            and record.get("url") == self.url
            and record.get("id") == entry["id"]
        )
        if p != self.path(entry) and os.path.lexists(self.path(entry)):
            return "Local"
        if sha == entry["sha256"]:
            if managed and p != self.path(entry):
                return "Move"
            return "Ready"
        if managed and version(record["version"]) < version(entry["version"]):
            return "Update"
        return "Local"

    def install(self, entry, action):
        require(compatible(entry, self.is_nx), "Requires flopaNX")
        require(action in ("Get", "Update", "Move"), "Protected file")
        require(self.status(entry) == action, "File changed. Refresh first")
        old = self.locate(entry)
        path = self.path(entry)
        if action == "Move":
            data = old.read_bytes()
        elif self.url == DEFAULT and self.is_nx and entry["sha256"] in BUNDLED:
            data = BUNDLED[entry["sha256"]]
        else:
            data = fetch(urllib.parse.urljoin(self.url, entry["file"]), entry["size"])
        check_script(data, entry)
        require(
            self.status(entry) == action and old == self.locate(entry),
            "File changed. Refresh first",
        )
        records = dict(self.records)
        records[path.name] = dict(
            id=entry["id"],
            url=self.url,
            folder=path.parent.name,
            sha256=entry["sha256"],
            version=entry["version"],
        )
        previous = old.read_bytes() if action != "Get" else None
        if previous is not None:
            require(
                digest(previous) == self.records[path.name]["sha256"], "App changed"
            )
        atomic(path, data, replace=action == "Update" and old == path)
        try:
            atomic(self.ledger, json.dumps(records, indent=2).encode())
        except OSError:
            if old == path and previous is not None:
                atomic(path, previous)
            else:
                path.unlink()
            raise
        self.records = records
        if old != path and previous is not None:
            require(
                not old.is_symlink() and old.read_bytes() == previous,
                "Old copy changed. Kept both",
            )
            old.unlink()
        return path.parent.name

    def bind_client(self, filename):
        p = Path(filename).absolute()
        if (
            p.name == "FlopaStore.fap.py"
            and p.parent.parent == self.folder.parent
            and not p.is_symlink()
            and not p.parent.is_symlink()
            and not self.folder.parent.is_symlink()
            and p.is_file()
        ):
            self.client = p
            self.running_sha = digest(p.read_bytes())

    def check_client(self):
        raw = fetch(STORE_URL, 8192)
        release = store_release(raw)
        atomic(self.cache(STORE_URL), raw)
        return release

    def update_client(self, entry):
        # The selected marketplace never supplies the client URL or its metadata.
        item = store_release(self.cache(STORE_URL).read_bytes())
        require(
            all(entry.get(k) == v for k, v in item.items())
            and version(item["version"]) > version(VERSION),
            "Check for updates first",
        )
        require(self.running_sha, "Run from Apps/Local")
        data = fetch(urllib.parse.urljoin(STORE_URL, item["file"]), item["size"])
        check_script(data, item)
        constants = {
            n.targets[0].id: n.value.value
            for n in ast.parse(data).body
            if isinstance(n, ast.Assign)
            and isinstance(n.targets[0], ast.Name)
            and isinstance(n.value, ast.Constant)
        }
        require(constants.get("VERSION") == item["version"], "Client version mismatch")
        path = self.client
        require(
            not path.parent.parent.is_symlink()
            and not path.parent.is_symlink()
            and not path.is_symlink()
            and path.is_file(),
            "Client file changed",
        )
        previous = path.read_bytes()
        require(digest(previous) == self.running_sha, "Reopen FlopaStore first")
        atomic(self.base / "previous-client.py", previous)
        atomic(path, data)

"""Each number draws a 12-pixel row of the storefront artwork."""

import struct
import zlib

GLYPHS = {
    "switch": [0, 0x7FE, 0x801, 0x9F9, 0xDF9, 0x9F9, 0x9FB, 0x9F9, 0x801, 0x7FE, 0, 0],
    "bluetooth": [
        0x060,
        0x050,
        0x048,
        0x444,
        0x248,
        0x150,
        0x0E0,
        0x150,
        0x248,
        0x444,
        0x048,
        0x070,
    ],
    "shop": [
        0x3FC,
        0x402,
        0x402,
        0x999,
        0x999,
        0xFFF,
        0x666,
        0x402,
        0x4E2,
        0x4A2,
        0x4A2,
        0x7FE,
    ],
    "flopadrop": [
        0,
        0x01F,
        0x011,
        0x7FF,
        0x413,
        0xE26,
        0x542,
        0x492,
        0xF02,
        0x402,
        0x7FE,
        0,
    ],
    "pulse": [
        0,
        0xFFF,
        0x801,
        0x841,
        0x8A1,
        0x915,
        0xF1F,
        0x801,
        0xFFF,
        0x060,
        0x1F8,
        0,
    ],
    "focus": [
        0x1F8,
        0x060,
        0x1FB,
        0x204,
        0x462,
        0x462,
        0x47A,
        0x402,
        0x402,
        0x204,
        0x1F8,
        0,
    ],
    "dice": [
        0,
        0x3FC,
        0x402,
        0x58A,
        0x58A,
        0x462,
        0x462,
        0x51A,
        0x51A,
        0x402,
        0x3FC,
        0,
    ],
    "lights": [0, 0x736, 0x726, 0x736, 0, 0x777, 0x252, 0x777, 0, 0x737, 0x572, 0x737],
    "box": [
        0x060,
        0x198,
        0x606,
        0x999,
        0x867,
        0x861,
        0x861,
        0x861,
        0x861,
        0x666,
        0x198,
        0x060,
    ],
    "plus": [0, 0, 0x060, 0x060, 0x060, 0x7FE, 0x7FE, 0x060, 0x060, 0x060, 0, 0],
    "sync": [
        0,
        0x1F2,
        0x306,
        0x60E,
        0x41E,
        0x400,
        0x002,
        0x782,
        0x706,
        0x60C,
        0x4F8,
        0,
    ],
    "link": [
        0x01E,
        0x033,
        0x061,
        0x0C3,
        0x196,
        0x33C,
        0x780,
        0xCA0,
        0x830,
        0xC60,
        0x7C0,
        0,
    ],
}


def png(name, inverse=False, menu=False):
    def chunk(tag, raw):
        return (
            struct.pack(">I", len(raw))
            + tag
            + raw
            + struct.pack(">I", zlib.crc32(tag + raw))
        )

    raw = b"".join(
        b"\0"
        + bytes(
            255 if bool(row & (1 << bit)) == inverse else 0 for bit in range(11, -1, -1)
        )
        for row in GLYPHS[name]
    )
    if menu:
        raw = b"".join(
            b"\0"
            + b"".join(
                b"\0\0\0\xff" if bit >= 0 and row & (1 << bit) else b"\0\0\0\0"
                for bit in range(12, -2, -1)
            )
            for row in [0, *GLYPHS[name], 0]
        )
    n = 14 if menu else 12
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">2I5B", n, n, 8, 6 if menu else 0, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(raw))
        + chunk(b"IEND", b"")
    )

SEED=b'{\n  "format": "flopastore-v1",\n  "name": "FlopaStore",\n  "apps": [\n    {\n      "name": "flopaDrop",\n      "version": "0.1.0",\n      "category": "Network",\n      "description": "Transfer files and Python apps from a phone or PC over Wi-Fi.",\n      "author": "aifadetri",\n      "icon": "flopadrop",\n      "order": 1,\n      "notes": "Pair by QR code, send files and install Python apps over Wi-Fi.",\n      "id": "flopadrop",\n      "file": "packages/ddb235b787fc0b21a6fb64a1129a10008839e8d8e2134328d3ec1bd5fc7fbc83/flopaDrop.fap.py",\n      "size": 76602,\n      "sha256": "ddb235b787fc0b21a6fb64a1129a10008839e8d8e2134328d3ec1bd5fc7fbc83"\n    },\n    {\n      "name": "Pulse",\n      "version": "1.0.1",\n      "category": "System",\n      "description": "Check CPU, RAM, free disk space and uptime in real time.",\n      "author": "aifadetri",\n      "icon": "pulse",\n      "order": 2,\n      "notes": "Read uptime, RAM, CPU load and disk usage on one live panel.",\n      "id": "pulse",\n      "file": "packages/86bddcd92d963468aaf585fef16af4a38d2f0a914c2b8e459f199c43f4fc7a62/Pulse.fap.py",\n      "size": 1527,\n      "sha256": "86bddcd92d963468aaf585fef16af4a38d2f0a914c2b8e459f199c43f4fc7a62"\n    },\n    {\n      "name": "Focus",\n      "version": "1.0.1",\n      "category": "System",\n      "description": "A distraction-free countdown. Set a session, pause and resume.",\n      "author": "aifadetri",\n      "icon": "focus",\n      "order": 3,\n      "notes": "Set a countdown with the D-pad. Pause and resume with OK.",\n      "id": "focus",\n      "file": "packages/adc19062a67edfa2e1a2cc1120668ed18921d44c89640a4dfb5f28c4ee0ddcbe/Focus.fap.py",\n      "size": 1670,\n      "sha256": "adc19062a67edfa2e1a2cc1120668ed18921d44c89640a4dfb5f28c4ee0ddcbe"\n    },\n    {\n      "name": "Dice Deck",\n      "version": "1.0.1",\n      "category": "Games",\n      "description": "Roll up to six dice, from D4 to D100, for your tabletop games.",\n      "author": "aifadetri",\n      "icon": "dice",\n      "order": 4,\n      "notes": "Choose D4 through D100 and roll up to six dice together.",\n      "id": "dice",\n      "file": "packages/412e5ff6456f836a432bf7c46ae8e1dd913ecccdb4c27709989fff663d00ede7/DiceDeck.fap.py",\n      "size": 1214,\n      "sha256": "412e5ff6456f836a432bf7c46ae8e1dd913ecccdb4c27709989fff663d00ede7"\n    },\n    {\n      "name": "Blackout",\n      "version": "1.0.1",\n      "category": "Games",\n      "description": "Switch off all 16 lamps. Each press flips a cross of lights.",\n      "author": "aifadetri",\n      "icon": "lights",\n      "order": 5,\n      "notes": "Play a 4 x 4 puzzle with a move counter and a fresh board on restart.",\n      "id": "lights",\n      "file": "packages/9dbdde16c385333b61526a5f73a86add5fa76f13851512c6ce9d035ee3818fba/Blackout.fap.py",\n      "size": 1675,\n      "sha256": "9dbdde16c385333b61526a5f73a86add5fa76f13851512c6ce9d035ee3818fba"\n    }\n  ]\n}\n'
NX_SEED=b'{\n  "format": "flopastore-nx-v1",\n  "name": "FlopaStore",\n  "apps": [\n    {\n      "name": "flopaDrop",\n      "version": "0.1.0",\n      "category": "Network",\n      "description": "Transfer files and Python apps from a phone or PC over Wi-Fi.",\n      "author": "aifadetri",\n      "icon": "flopadrop",\n      "order": 1,\n      "notes": "Pair by QR code, send files and install Python apps over Wi-Fi.",\n      "id": "flopadrop",\n      "file": "packages/ddb235b787fc0b21a6fb64a1129a10008839e8d8e2134328d3ec1bd5fc7fbc83/flopaDrop.fap.py",\n      "size": 76602,\n      "sha256": "ddb235b787fc0b21a6fb64a1129a10008839e8d8e2134328d3ec1bd5fc7fbc83"\n    },\n    {\n      "name": "Pulse",\n      "version": "1.0.1",\n      "category": "System",\n      "description": "Check CPU, RAM, free disk space and uptime in real time.",\n      "author": "aifadetri",\n      "icon": "pulse",\n      "order": 2,\n      "notes": "Read uptime, RAM, CPU load and disk usage on one live panel.",\n      "id": "pulse",\n      "file": "packages/86bddcd92d963468aaf585fef16af4a38d2f0a914c2b8e459f199c43f4fc7a62/Pulse.fap.py",\n      "size": 1527,\n      "sha256": "86bddcd92d963468aaf585fef16af4a38d2f0a914c2b8e459f199c43f4fc7a62"\n    },\n    {\n      "name": "Focus",\n      "version": "1.0.1",\n      "category": "System",\n      "description": "A distraction-free countdown. Set a session, pause and resume.",\n      "author": "aifadetri",\n      "icon": "focus",\n      "order": 3,\n      "notes": "Set a countdown with the D-pad. Pause and resume with OK.",\n      "id": "focus",\n      "file": "packages/adc19062a67edfa2e1a2cc1120668ed18921d44c89640a4dfb5f28c4ee0ddcbe/Focus.fap.py",\n      "size": 1670,\n      "sha256": "adc19062a67edfa2e1a2cc1120668ed18921d44c89640a4dfb5f28c4ee0ddcbe"\n    },\n    {\n      "name": "Dice Deck",\n      "version": "1.0.1",\n      "category": "Games",\n      "description": "Roll up to six dice, from D4 to D100, for your tabletop games.",\n      "author": "aifadetri",\n      "icon": "dice",\n      "order": 4,\n      "notes": "Choose D4 through D100 and roll up to six dice together.",\n      "id": "dice",\n      "file": "packages/412e5ff6456f836a432bf7c46ae8e1dd913ecccdb4c27709989fff663d00ede7/DiceDeck.fap.py",\n      "size": 1214,\n      "sha256": "412e5ff6456f836a432bf7c46ae8e1dd913ecccdb4c27709989fff663d00ede7"\n    },\n    {\n      "name": "Blackout",\n      "version": "1.0.1",\n      "category": "Games",\n      "description": "Switch off all 16 lamps. Each press flips a cross of lights.",\n      "author": "aifadetri",\n      "icon": "lights",\n      "order": 5,\n      "notes": "Play a 4 x 4 puzzle with a move counter and a fresh board on restart.",\n      "id": "lights",\n      "file": "packages/9dbdde16c385333b61526a5f73a86add5fa76f13851512c6ce9d035ee3818fba/Blackout.fap.py",\n      "size": 1675,\n      "sha256": "9dbdde16c385333b61526a5f73a86add5fa76f13851512c6ce9d035ee3818fba"\n    },\n    {\n      "name": "BT Check",\n      "version": "1.0.0",\n      "platform": "flopaNX",\n      "category": "Test Tools",\n      "description": "Check the Bluetooth adapter, radio blocks and active links on your Switch.",\n      "author": "aifadetri",\n      "icon": "bluetooth",\n      "order": 10,\n      "notes": "Live adapter diagnostics on flopaNX. Check soft and hardware blocks separately. No pairing or scanning.",\n      "id": "bt-check",\n      "file": "packages/4d3ab6618f79ae552aa08ebfd59a83e58c9cb0ab999fa96ebf2a10c831979ca3/BTCheck.fap.py",\n      "size": 1943,\n      "sha256": "4d3ab6618f79ae552aa08ebfd59a83e58c9cb0ab999fa96ebf2a10c831979ca3"\n    }\n  ]\n}\n'
BUNDLED.update({'4d3ab6618f79ae552aa08ebfd59a83e58c9cb0ab999fa96ebf2a10c831979ca3': b'# /// flipctl\n# name = "BT Check"\n# icon = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAA4AAAAOCAYAAAAfSC3RAAAAO0lEQVR4nGNgoAH4D8VkaUSmSdZIUDO6JCE+UbYQ5Vx0v5Hkx/8MZIQqWTaS5UeKQpUY24nSSHaywwkAlSAf4e0+ZFAAAAAASUVORK5CYII="\n# ///\n"""Local Bluetooth diagnostics on flopaNX."""\n\nfrom pathlib import Path\n\n\ndef available():\n    home = Path.home()\n    return (home / ".flopa-24/flipctl.sock").is_socket() and (\n        home / ".flopa-run/wifi.sock"\n    ).is_socket()\n\n\ndef read(path):\n    try:\n        return path.read_text().strip()\n    except OSError:\n        return ""\n\n\ndef snapshot(base=Path("/sys/class")):\n    devices = sorted(\n        p for p in (base / "bluetooth").glob("hci*") if p.name[3:].isdigit()\n    )\n    radios = [\n        p for p in (base / "rfkill").glob("rfkill*") if read(p / "type") == "bluetooth"\n    ]\n\n    def blocked(field):\n        values = [read(p / field) for p in radios]\n        if "1" in values:\n            return "Blocked"\n        return "Clear" if values and all(v == "0" for v in values) else "Unknown"\n\n    links = sum(len(list(p.glob(p.name + ":*"))) for p in devices)\n    return [\n        ("Controller", ", ".join(p.name for p in devices) or "Not detected"),\n        ("Software block", blocked("soft")),\n        ("Hardware block", blocked("hard")),\n        ("Visible links", str(links) if devices else "-"),\n    ]\n\n\ndef main():\n    import flipctl\n\n    def rows():\n        if not available():\n            return [\n                flipctl.heading("BT Check"),\n                flipctl.text("Requires flopaNX / FlipCTL 24"),\n            ]\n        return [\n            flipctl.heading("BT Check   /   flopaNX"),\n            flipctl.rule(),\n            *(flipctl.pair(k, v) for k, v in snapshot()),\n            flipctl.rule(),\n            flipctl.text("HOME   Bluetooth settings"),\n        ]\n\n    flipctl.Detail(rows=rows, buttons=["Close", "", "", "", ""]).run(every=1.0)\n\n\nif __name__ == "__main__":\n    main()\n'})
PANEL='import { Shell, AppKeys } from "@app/shell.slint";\nexport { AppKeys }\nexport struct Line { title:string, badge:string, art:image, active:bool }\nexport component Storefront inherits Shell {\n    in property <string> heading;\n    in property <string> status;\n    in property <string> footer;\n    in property <image> logo;\n    in property <int> tab;\n    in property <int> mode;\n    in property <[Line]> rows;\n    in property <int> count;\n    in property <int> cursor;\n    in property <string> caption;\n    in property <string> sub;\n    in property <string> body;\n    in property <string> action;\n    in property <image> art;\n    in property <[string]> letters;\n    in property <int> selected;\n    in property <string> empty;\n    Rectangle {\n        x:0px; y:0px; width:256px; height:21px; background:black;\n        Image { x:5px; y:4px; width:12px; height:12px; source:root.logo; image-rendering:pixelated; }\n        Text { x:22px; width:138px; text:root.heading; color:white; overflow:elide; }\n        Text { x:159px; width:91px; text:root.status; horizontal-alignment:right; color:white; overflow:elide; }\n    }\n    if root.mode==0: Rectangle {\n        y:23px; width:256px; height:101px;\n        for label[i] in ["Browse", "Library", "Updates", "Sources"]: Rectangle {\n            x:2px+i*63px; y:0px; width:61px; height:18px;\n            background:root.tab==i ? black : white;\n            Text { text:label; color:root.tab==i ? white : black; horizontal-alignment:center; }\n        }\n        if root.empty!="": Text { y:29px; width:256px; height:48px; text:root.empty; horizontal-alignment:center; wrap:word-wrap; }\n        for item[i] in root.rows: Rectangle {\n            x:3px; y:21px+i*27px; height:25px; width:244px;\n            background:item.active ? black : white;\n            Image { x:4px; y:3px; width:18px; height:18px; image-rendering:pixelated; source:item.art; }\n            Text { x:29px; width:146px; text:item.title; overflow:elide; color:item.active ? white : black; }\n            Rectangle {\n                x:177px; y:3px; width:64px; height:19px;\n                border-width:1px; border-color:black; background:white;\n                Text { text:item.badge; horizontal-alignment:center; overflow:elide; }\n            }\n        }\n        if root.count>3: Rectangle {\n            x:251px; y:21px; height:79px; width:1px; background:black;\n            Rectangle { x:-1px; width:3px; y:root.cursor * 66px / max(1,root.count - 1); height:13px; background:black; }\n        }\n    }\n    if root.mode==1: Rectangle {\n        y:23px; width:256px; height:100px;\n        Rectangle {\n            x:5px; y:2px; width:40px; height:40px; background:black;\n            Image { x:5px; y:5px; width:30px; height:30px; source:root.art; image-rendering:pixelated; }\n        }\n        Text { x:52px; y:1px; height:19px; width:201px; text:root.caption; overflow:elide; }\n        Text { x:52px; y:21px; height:18px; width:201px; text:root.sub; overflow:elide; }\n        Text { x:6px; y:43px; width:244px; height:36px; text:root.body; wrap:char-wrap; overflow:elide; }\n        Rectangle { x:5px; y:81px; width:246px; height:19px; background:black;\n            Text { text:root.action; color:white; horizontal-alignment:center; overflow:elide; }\n        }\n    }\n    if root.mode==2: Rectangle {\n        y:23px; width:256px; height:100px;\n        Text { x:4px; y:0px; width:247px; height:18px; text:root.caption; horizontal-alignment:right; }\n        for key[i] in root.letters: Rectangle {\n            x:i>=40 ? 3px+(i - 40)*63px : 3px+mod(i, 10)*25px; y:20px+floor(i/10)*16px; height:16px; width:i>=40 ? 62px : 24px;\n            background: root.selected==i ? black : white;\n            Text { text:key; color:root.selected==i ? white : black; horizontal-alignment:center; }\n        }\n    }\n    Rectangle { y:125px; width:256px; height:1px; background:black; }\n    Text { y:126px; width:256px; height:18px; text:root.footer; horizontal-alignment:center; overflow:elide; }\n}\n'
"""256 x 144 storefront. All interaction runs on the Slint event thread."""

import datetime
import textwrap
import os, tempfile
from pathlib import Path
import queue
import threading
import urllib.error

if "PANEL" not in globals():
    from client.core import (
        DEFAULT,
        Store,
        Problem,
        compatible,
        source_url,
        VERSION,
        RELEASE_NOTES,
        FOLDERS,
        folder,
        version,
        STORE_URL,
        store_release,
    )
    from client.icons import png, GLYPHS

    here = Path(__file__).parent
    PANEL = (here / "store.slint").read_text()
    SEED = (here.parent / "catalog.json").read_bytes()
    NX_SEED = (here.parent / "flopanx.json").read_bytes()


def main():
    import flipctl  # noqa: F401
    import slint

    ui = Path(os.environ.get("FLIPCTL_UI", "/usr/share/flipctl/ui"))
    compiler = slint.native.Compiler()
    compiler.library_paths = {
        "flipctl": ui / "crates/flipper-ui/ui",
        "app": ui / "crates/flipctl-app/ui",
        "theme": ui / "theme.slint",
    }
    with tempfile.TemporaryDirectory() as work:
        script = Path(work) / "store.slint"
        script.write_text(PANEL)
        built = compiler.build_from_path(script)
        for msg in built.diagnostics:
            print(msg, flush=True)
        page = built.component("Storefront").create()
        icons = {}
        for name in GLYPHS:
            for inv in (True, False):
                file = Path(work) / (name + str(int(inv)) + ".png")
                file.write_bytes(png(name, inv))
                icons[name, inv] = slint.Image.load_from_path(file)
        models = {}

        def render(**properties):
            for name, value in properties.items():
                if isinstance(value, list):
                    model = slint.ListModel(value)
                    page.set_property(name, model)
                    models[name] = model
                else:
                    page.set_property(name, value)

        render(logo=icons["shop", True])
        try:
            controller = Shop(Store(Path.home()), render, icons, slint.quit_event_loop)
            controller.store.bind_client(__file__)
            controller.load()
        except (OSError, ValueError, Problem, TypeError, KeyError):
            render(
                heading="FlopaStore",
                empty="Check ~/.config/flopastore\nsources.json and installed.json",
                footer="Back   Close",
            )
            page.set_global_callback(
                "AppKeys",
                "key",
                lambda text, down: slint.quit_event_loop() if down else None,
            )
        else:
            page.set_global_callback("AppKeys", "key", controller.press)
            timer = slint.Timer()
            timer.start(
                slint.TimerMode.Repeated,
                datetime.timedelta(milliseconds=150),
                controller.poll,
            )
        page.show()
        try:
            slint.run_event_loop()
        finally:
            page.hide()


class Shop:
    def __init__(self, store, render, icons, quit):
        self.store, self.render, self.icons, self.quit = store, render, icons, quit
        self.tab = self.index = 0
        self.view = "list"
        self.held = set()
        self.pending = ""
        self.incoming = queue.Queue()
        self.step = 0
        self.feed = {"name": "FlopaStore", "apps": []}
        self.label = "Cached"
        self.address = ""
        self.letter = 0
        self.upper = False
        self.group = "All apps"
        self.client_state = "Check"
        self.reopen = False
        self.release = dict(
            name="FlopaStore",
            version=VERSION,
            notes=RELEASE_NOTES,
            category="Local",
            author="aifadetri",
            icon="shop",
            description="Check for new versions of the FlopaStore client.",
            size=0,
        )
        try:
            self.set_release(store_release(store.cache(STORE_URL).read_bytes()))
        except Exception:
            pass

    def set_release(self, item):
        if version(item["version"]) > version(VERSION):
            self.release = dict(self.release, **item)
            self.client_state = "Update"
        else:
            self.client_state = "Current"

    def seed(self):
        return self.store.decode(NX_SEED if self.store.is_nx else SEED, DEFAULT)

    def load(self):
        try:
            endpoint = self.store.endpoint(self.store.url)
            self.feed = self.store.decode(
                self.store.cache(endpoint).read_bytes(), self.store.url
            )
        except Exception:
            self.feed = (
                self.seed()
                if self.store.url == DEFAULT
                else {"name": "External", "apps": []}
            )
        self.show_entries()
        self.job("sync", self.store.url)

    def job(self, kind, value):
        self.pending = kind
        self.step = 0

        def run():
            try:
                if kind == "install":
                    result = self.store.install(*value)
                elif kind == "upgrade":
                    result = self.store.update_client(value)
                elif kind == "check":
                    result = self.store.check_client()
                else:
                    result = self.store.refresh(value)
                self.incoming.put((result, None))
            except Exception as exc:
                message = "Invalid catalog or app"
                if isinstance(exc, Problem):
                    message = str(exc)
                elif isinstance(exc, urllib.error.HTTPError):
                    message = "HTTP " + str(exc.code)
                elif isinstance(exc, (urllib.error.URLError, TimeoutError)):
                    message = "Check Wi-Fi and URL"
                elif isinstance(exc, OSError):
                    message = "Check storage and network"
                self.incoming.put((None, message))

        threading.Thread(target=run, daemon=True).start()
        self.draw()

    def poll(self):
        if not self.pending:
            return
        try:
            result, error = self.incoming.get_nowait()
        except queue.Empty:
            self.step = (self.step + 1) % 12
            if self.step % 3 == 0:
                self.draw()
            return
        kind = self.pending
        self.pending = ""
        if error:
            if kind == "check":
                self.client_state = (
                    "Check" if self.client_state != "Update" else "Update"
                )
                self.message(
                    "Update check",
                    error,
                    "No client info. Check Wi-Fi or try again after publication.",
                )
            elif kind == "sync":
                self.label = "Offline"
                self.draw()
            else:
                self.message(
                    "Could not finish", error, "Check the source and try again."
                )
            return
        try:
            if kind == "check":
                self.set_release(result)
                self.index = 0
                self.show_client()
            elif kind == "upgrade":
                self.reopen = True
                self.message(
                    "Store updated",
                    "v" + self.item["version"],
                    "Close and reopen FlopaStore to run the new version.",
                )
            elif kind == "install":
                self.show_entries()
                self.message(
                    "Saved to " + result,
                    self.item["name"],
                    "Close the store. Open Apps and select your new app.",
                )
            else:
                if kind == "source":
                    self.store.select(self.new_url)
                    self.index = self.tab = 0
                    self.group = "All apps"
                self.feed = result
                self.label = "Online"
                self.show_entries()
                self.view = "list"
                if kind == "recheck":
                    self.job("check", None)
                else:
                    self.draw()
        except (OSError, ValueError, Problem):
            self.message(
                "Storage error",
                "Check the config folder",
                "Could not save your settings.",
            )

    def show_entries(self):
        self.entries = []
        seed = (
            {a["sha256"]: a for a in self.seed()["apps"]}
            if self.store.url == DEFAULT
            else {}
        )
        for a in self.feed["apps"]:
            if not compatible(a, self.store.is_nx):
                continue
            if a["sha256"] in seed and "notes" not in a:
                a = dict(a, notes=seed[a["sha256"]]["notes"])
            try:
                badge = self.store.status(a)
            except (OSError, Problem, ValueError):
                badge = "Local"
            self.entries.append((a["name"], badge, a.get("icon", "box"), a))
        if self.group == "Switch only" and not any(
            row[3].get("platform") == "flopaNX" for row in self.entries
        ):
            self.group = "All apps"

    def rows(self):
        if self.tab == 0:
            switch = [r for r in self.entries if r[3].get("platform") == "flopaNX"]
            shared = [r for r in self.entries if r[3].get("platform") != "flopaNX"]
            if self.view == "folders":
                rows = [("All apps", str(len(shared)), "box", "All apps")]
                if switch:
                    rows.append(
                        ("Switch only", str(len(switch)), "switch", "Switch only")
                    )
                for name in (*FOLDERS, "Local"):
                    count = sum(folder(r[3]) == name for r in shared)
                    if count:
                        rows.append((name, str(count), "box", name))
                return rows
            if self.group == "Switch only" and switch:
                return [("Switch only", "Filter", "switch", "filter"), *switch]
            rows = [(self.group, "Filter", "box", "filter")]
            if switch and self.group == "All apps":
                rows.append(("Switch only", str(len(switch)), "switch", "nx"))
            return rows + [
                r
                for r in shared
                if self.group == "All apps" or folder(r[3]) == self.group
            ]
        if self.tab == 2:
            return [
                ("FlopaStore", self.client_state, "shop", "client"),
                ("Check updates", "Sync", "sync", "recheck"),
            ] + [r for r in self.entries if r[1] == "Update"]
        if self.tab == 3:
            return [
                ("Refresh catalog", "Sync", "sync", "sync"),
                ("Add store URL", "New", "plus", "new"),
                ("Import from Inbox", "TXT", "flopadrop", "import"),
            ] + [
                (
                    "FlopaStore"
                    if url == DEFAULT
                    else urllib.parse.urlsplit(url).hostname,
                    "Active" if url == self.store.url else "Use",
                    "shop" if url == DEFAULT else "link",
                    url,
                )
                for url in self.store.urls
            ]
        return [r for r in self.entries if r[1] in ("Ready", "Update", "Move")]

    def card(self, title, sub, body, action, icon="shop", footer="Back   Return"):
        self.info = dict(
            mode=1,
            caption=title,
            sub=sub,
            body=body,
            action=action,
            art=self.icons[icon, True],
            footer=footer,
        )
        self.draw()

    def message(self, title, sub, body):
        self.view = "message"
        self.card(title, sub, body, "OK   Return")

    def draw(self):
        rows = self.rows()
        self.index = max(0, min(self.index, len(rows) - 1))
        count = len(rows)
        caption = "FlopaStore" if self.store.url == DEFAULT else self.feed["name"]
        state = self.label
        if self.view == "folders":
            caption = "Categories"
        elif self.tab == 0 and self.group == "Switch only":
            caption = "flopaNX"
        elif self.tab == 2 and self.view == "list":
            caption = "Updates / " + self.feed["name"]
        if self.pending:
            state = (
                "Saving" if self.pending in ("install", "upgrade") else "Loading"
            ) + "." * (self.step // 3)
        elif self.view == "list" and count and self.label == "Online":
            state = f"{self.index + 1} / {count}"
        self.render(heading=caption, status=state)
        if self.view in ("list", "folders"):
            start = min(max(0, self.index - 1), max(0, count - 3))
            self.render(
                mode=0,
                tab=self.tab,
                cursor=self.index,
                count=count,
                empty=""
                if rows
                else (
                    "No installed apps\nfrom this source"
                    if self.tab == 1
                    else "Catalog empty"
                ),
                rows=[
                    dict(
                        title=name,
                        badge=badge,
                        active=i == self.index,
                        art=self.icons[icon, i == self.index],
                    )
                    for i, (name, badge, icon, _) in enumerate(
                        rows[start : start + 3], start
                    )
                ],
                footer="OK   Filter       Back   Cancel"
                if self.view == "folders"
                else "L/R   Tabs     OK   Select     Back   Exit",
            )
        elif self.view == "keys":
            keys = "1234567890abcdefghijklmnopqrstuvwxyz./-_"
            self.keys = list(keys.upper() if self.upper else keys) + [
                "Aa",
                "Delete",
                "Add",
                "Cancel",
            ]
            self.render(
                mode=2,
                caption=("https://" + self.address + "_")[-32:],
                selected=self.letter,
                letters=self.keys,
                footer="D-pad   Move     OK   Type    Back   Cancel",
            )
        else:
            self.render(**self.info)

    def show_client(self):
        self.item, self.badge = self.release, self.client_state
        self.client = True
        self.detail()

    def detail(self):
        a = self.item
        self.view = "detail"
        self.dest = self.store.client.parent.name if self.client else folder(a)
        if self.badge == "Ready":
            self.dest = self.store.locate(a).parent.name
        current = (
            VERSION
            if self.client
            else self.store.records.get(self.store.path(a).name, {}).get("version")
        )
        info = (
            "Apps/"
            + self.dest
            + "  /  "
            + str(max(1, (a["size"] + 1023) // 1024))
            + " KB"
            if a["size"]
            else "Installed v" + VERSION
        )
        if a.get("platform") == "flopaNX":
            info = "Switch only  /  " + self.dest
        notes = a.get("notes", "No release notes supplied.")
        changes = "v" + a["version"] + "   What's new"
        if self.badge == "Update":
            changes = "v" + current + "  ->  v" + a["version"]
        self.pages = []
        for sub, body in ((info, a["description"]), (changes, notes)):
            lines = textwrap.wrap(body, 34)
            self.pages.extend(
                (sub, "\n".join(lines[i : i + 2])) for i in range(0, len(lines), 2)
            )
            if sub == info:
                self.first_note = len(self.pages)
        self.part = (
            self.first_note if self.badge in ("Update", "Current", "Check") else 0
        )
        self.detail_page()

    def detail_page(self):
        a = self.item
        action = {
            "Ready": "Installed  /  Open from Apps",
            "Move": "OK   Move to " + self.dest,
            "Update": "OK   Review update",
            "Local": "Local file protected",
            "Get": "OK   Review install",
            "Check": "OK   Check store version",
            "Current": "Up to date   /   OK   Recheck",
        }[self.badge]
        self.card(
            a["name"] + "   v" + a["version"],
            *self.pages[self.part],
            action,
            a.get("icon", "box"),
            f"L/R   Info + notes   {self.part + 1}/{len(self.pages)}     Back",
        )

    def confirm(self):
        self.view = "confirm"
        title = {"Get": "Install ", "Update": "Update ", "Move": "Move "}[self.badge]
        src = DEFAULT if self.client else self.store.url
        body = "Save in Apps/" + self.dest + ". Only install code you trust."
        if self.badge == "Move":
            body = "Move the managed file to Apps/" + self.dest + "?"
        if self.client:
            body = "Replace FlopaStore. Reopen the app to finish."
        self.card(
            title + self.item["name"] + "?",
            urllib.parse.urlsplit(src).hostname,
            body,
            "OK   Confirm",
            "box",
            "Back   Cancel",
        )

    def prompt_source(self, url):
        try:
            self.new_url = source_url(url)
        except Problem as e:
            self.message("Invalid address", str(e), "Use a direct HTTPS catalog URL.")
            return
        self.view = "source"
        self.part = 0
        self.source_details()

    def source_details(self):
        url = self.new_url
        can_remove = url != DEFAULT and url in self.store.urls
        chunks = [url[p : p + 44] for p in range(0, len(url), 44)]
        actions = ["OK   Trust and load"] + (
            ["OK   Remove source"] if can_remove else []
        )
        self.card(
            "Source   " + str(self.part % len(chunks) + 1) + "/" + str(len(chunks)),
            "Only trust known stores",
            chunks[self.part % len(chunks)],
            actions[self.part // len(chunks)],
            "link",
            "L/R   Pages    Up/Down   Action   Back"
            if can_remove
            else "L/R   Pages      Back   Cancel",
        )

    def choose(self):
        rows = self.rows()
        if not rows:
            return
        _, badge, _, value = rows[self.index]
        if self.view == "folders":
            self.group = value
            self.view = "list"
            self.index = 1
            self.draw()
        elif value == "nx":
            self.group = "Switch only"
            self.index = 1
            self.draw()
        elif value == "filter":
            self.view = "folders"
            self.index = next(
                (i for i, r in enumerate(self.rows()) if r[3] == self.group), 0
            )
            self.draw()
        elif value == "client":
            self.show_client()
        elif value == "recheck":
            self.job("recheck", self.store.url)
        elif self.tab != 3:
            self.client = False
            self.item, self.badge = value, badge
            self.detail()
        elif value == "sync":
            self.job("refresh", self.store.url)
        elif value == "new":
            self.view = "keys"
            self.letter = 0
            self.upper = False
            self.draw()
        elif value == "import":
            p = self.store.home / "Downloads/flopaDrop/flopastore.txt"
            try:
                if p.is_symlink() or not p.is_file() or p.stat().st_size > 512:
                    raise ValueError()
                self.prompt_source(p.read_text().strip())
            except (ValueError, OSError):
                self.message(
                    "Import a source",
                    "flopastore.txt",
                    "Send a catalog URL as this file to the flopaDrop Inbox.",
                )
        else:
            self.prompt_source(value)

    def type_key(self, key):
        row, col = divmod(self.letter, 10)
        if key in ("left", "right"):
            col = (col + (1 if key == "right" else -1)) % (4 if row == 4 else 10)
        elif key in ("up", "down"):
            row = (row + (1 if key == "down" else -1)) % 5
            if row == 4:
                col = min(3, col // 3)
        elif key == "ok":
            c = self.keys[self.letter]
            if c == "Aa":
                self.upper = not self.upper
            elif c == "Delete":
                self.address = self.address[:-1]
            elif c == "Add":
                self.prompt_source("https://" + self.address)
                return
            elif c == "Cancel":
                self.view = "list"
            elif len(self.address) < 285:
                self.address += c
        self.letter = row * 10 + col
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
            "\b": "back",
            "z": "back",
            "b": "ok",
        }.get(text)
        if not key:
            return
        if self.pending:
            if key == "back" and self.pending not in ("install", "upgrade"):
                self.quit()
            return
        if key == "back" or self.view == "message" and key == "ok":
            if self.view == "folders":
                self.index = 0
            if self.view == "list" and self.tab == 0 and self.group == "Switch only":
                self.group = "All apps"
                self.index = 1
                self.draw()
                return
            if self.view == "list" or self.reopen:
                self.quit()
                return
            self.view = "list"
            self.draw()
        elif self.view == "keys":
            self.type_key(key)
        elif self.view == "source":
            url = self.new_url
            n = (len(url) + 43) // 44
            if key in ("left", "right"):
                self.part = (
                    self.part // n * n + (self.part + (1 if key == "right" else -1)) % n
                )
            elif key in ("up", "down") and url != DEFAULT and url in self.store.urls:
                self.part = (self.part + n) % (2 * n)
            elif key == "ok":
                if self.part >= n:
                    try:
                        self.store.select(
                            DEFAULT if self.store.url == url else self.store.url,
                            remove=url,
                        )
                    except OSError:
                        self.message(
                            "Storage error",
                            "Source retained",
                            "Check the settings folder.",
                        )
                        return
                    self.tab = self.index = 0
                    self.group = "All apps"
                    self.view = "list"
                    self.load()
                else:
                    self.job("source", url)
                return
            self.source_details()
        elif self.view in ("list", "folders"):
            if key in ("left", "right") and self.view == "list":
                self.tab = (self.tab + (1 if key == "right" else -1)) % 4
                self.index = 0
            elif key in ("up", "down"):
                self.index = (self.index + (1 if key == "down" else -1)) % max(
                    1, len(self.rows())
                )
            elif key == "ok":
                self.choose()
                return
            self.draw()
        elif self.view == "detail":
            if key in ("left", "right"):
                self.part = (self.part + (1 if key == "right" else -1)) % len(
                    self.pages
                )
                self.detail_page()
            elif key == "ok":
                if self.badge in ("Check", "Current"):
                    self.job("check", None)
                elif self.badge in ("Update", "Get", "Move"):
                    self.confirm()
        elif self.view == "confirm" and key == "ok":
            self.view = "sending"
            self.card(
                self.item["name"],
                "Downloading",
                "Checking the file size, SHA-256 and FlipCTL header.",
                "Please wait",
                "sync",
                "",
            )
            if self.client:
                self.job("upgrade", self.item)
            else:
                self.job("install", (self.item, self.badge))


if __name__ == "__main__":
    main()
