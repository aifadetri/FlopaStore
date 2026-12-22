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
