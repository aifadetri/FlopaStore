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

DEFAULT = "https://raw.githubusercontent.com/aifadetri/FlopaStore/main/catalog.json"
MAX_APP = 1024 * 1024
MAX_INDEX = 256 * 1024
ICON_NAMES = (
    "flopadrop",
    "pulse",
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
    if url.startswith("https://raw.githubusercontent.com/"):
        # Avoid mixing cached GitHub responses across catalog revisions.
        url += "?store=" + str(int(time.time()) // 30)
    req = urllib.request.Request(
        url, headers={"User-Agent": "FlopaStore/0.1", "Cache-Control": "no-cache"}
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


def catalog(raw):
    require(len(raw) <= MAX_INDEX, "Catalog too large")
    obj = json.loads(raw)
    require(
        isinstance(obj, dict) and obj.get("format") == "flopastore-v1",
        "Unknown catalog",
    )
    text_field(obj["name"], 32)
    rows = obj["apps"]
    require(isinstance(rows, list) and len(rows) <= 256, "Invalid app count")
    names = set()
    ids = set()
    for a in rows:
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
        self.base = self.home / ".config/flopastore"
        self.folder = self.home / "Apps/Local"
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

    def refresh(self, url):
        url = source_url(url)
        raw = fetch(url, MAX_INDEX)
        obj = catalog(raw)
        atomic(self.cache(url), raw)
        return obj

    def path(self, entry):
        for ancestor in [self.folder.parent, self.folder]:
            require(not ancestor.is_symlink(), "Linked app folder")
        return self.folder / entry["file"].split("/")[-1]

    def status(self, entry):
        p = self.path(entry)
        if not os.path.lexists(p):
            return "Get"
        st = p.lstat()
        if not stat.S_ISREG(st.st_mode) or st.st_size > MAX_APP:
            return "Local"
        sha = digest(p.read_bytes())
        if sha == entry["sha256"]:
            return "Ready"
        record = self.records.get(p.name, {})
        if (
            record.get("sha256") == sha
            and record.get("url") == self.url
            and record.get("id") == entry["id"]
            and tuple(map(int, record["version"].split(".")))
            < tuple(map(int, entry["version"].split(".")))
        ):
            return "Update"
        return "Local"

    def install(self, entry, action):
        require(action in ("Get", "Update"), "Protected file")
        data = fetch(urllib.parse.urljoin(self.url, entry["file"]), entry["size"])
        check_script(data, entry)
        path = self.path(entry)
        self.folder.mkdir(parents=True, exist_ok=True)
        require(self.status(entry) == action, "File changed. Refresh first")
        atomic(path, data, replace=action == "Update")
        records = dict(self.records)
        records[path.name] = dict(
            id=entry["id"],
            url=self.url,
            sha256=entry["sha256"],
            version=entry["version"],
        )
        atomic(self.ledger, json.dumps(records, indent=2).encode())
        self.records = records
