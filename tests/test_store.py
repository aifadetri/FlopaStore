from pathlib import Path
import tempfile
import json
import unittest
from unittest.mock import patch
from client import core
from client.ui import Shop
from client.icons import GLYPHS

BASE = Path(__file__).resolve().parents[1]
RAW = (BASE / "catalog.json").read_bytes()
OTHER = "https://example.org/store/catalog.json"


class StoreTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.store = core.Store(self.home)
        self.entry = core.catalog(RAW)["apps"][1]
        self.data = (BASE / self.entry["file"]).read_bytes()

    def install(self):
        with patch.object(core, "fetch", return_value=self.data) as req:
            self.store.install(self.entry, "Get")
            self.assertEqual(
                req.call_args.args[0],
                core.DEFAULT.rsplit("/", 1)[0] + "/" + self.entry["file"],
            )

    def test_all_packages(self):
        for entry in core.catalog(RAW)["apps"]:
            raw = (BASE / entry["file"]).read_bytes()
            core.check_script(raw, entry)
            with patch.object(core, "fetch", return_value=raw):
                self.store.install(entry, "Get")
            self.assertEqual(self.store.status(entry), "Ready")
            self.assertEqual(self.store.path(entry).read_bytes(), raw)

    def test_invalid_urls(self):
        for url in [
            "http://example.org",
            "file:///tmp/x",
            "https://evil@host",
            "https://a/%2e%2e/f",
            "https://host:90/",
            "https://a/../b",
            "https://x/#foo",
        ]:
            with self.assertRaises(core.Problem):
                core.source_url(url)

    def test_sources(self):
        self.store.select("https://example.org/store/")
        self.assertEqual(core.Store(self.home).url, OTHER)
        self.store.select(core.DEFAULT, remove=OTHER)
        self.assertEqual(core.Store(self.home).urls, [core.DEFAULT])

    def test_paths(self):
        for bad in [
            "../bad.fap.py",
            "https://test.org/x.fap.py",
            "/tmp/x.fap.py",
            "FlopaStore.fap.py",
            "bad.py",
            "a%2fb.fap.py",
            "hidden/.x.fap.py",
        ]:
            index = json.loads(RAW)
            index["apps"][0]["file"] = bad
            with self.assertRaises(core.Problem):
                core.catalog(json.dumps(index).encode())

    def test_bad_hash(self):
        with patch.object(core, "fetch", return_value=self.data[:-1] + b"x"):
            with self.assertRaises(core.Problem):
                self.store.install(self.entry, "Get")
        self.assertFalse(self.store.path(self.entry).exists())

    def test_header(self):
        for bad in [
            b"print(0)",
            b'# /// flipctl\n# name = "Foo"\n# ///\n',
            b'# /// flipctl\n# name = "Pulse"\n# ///\ninvalid!',
        ]:
            entry = dict(self.entry, size=len(bad), sha256=core.digest(bad))
            with self.assertRaises((ValueError, core.Problem, SyntaxError)):
                core.check_script(bad, entry)

    def test_reject_modified_file(self):
        self.install()
        path = self.store.path(self.entry)
        path.write_bytes(b"edited")
        self.assertEqual(self.store.status(self.entry), "Local")
        with patch.object(core, "fetch", return_value=self.data):
            with self.assertRaises(core.Problem):
                self.store.install(self.entry, "Get")
        self.assertEqual(path.read_bytes(), b"edited")

    def test_same_source_update(self):
        self.install()
        data = self.data + b"\n# next\n"
        nxt = dict(
            self.entry, size=len(data), version="2.0.0", sha256=core.digest(data)
        )
        self.store.select(OTHER)
        self.assertEqual(self.store.status(nxt), "Local")
        self.store.select(core.DEFAULT)
        self.assertEqual(self.store.status(nxt), "Update")
        with patch.object(core, "fetch", return_value=data):
            self.store.install(nxt, "Update")
        self.assertEqual(self.store.status(nxt), "Ready")
        self.assertEqual(self.store.status(self.entry), "Local")

    def test_symlink(self):
        (self.home / "Apps").symlink_to(self.home, target_is_directory=True)
        with self.assertRaises(core.Problem):
            self.install()
        self.assertFalse((self.home / "Local").exists())

    def test_cache_survives_bad_index(self):
        with patch.object(core, "fetch", side_effect=[RAW, b"not JSON"]):
            self.store.refresh(core.DEFAULT)
            with self.assertRaises(ValueError):
                self.store.refresh(core.DEFAULT)
        self.assertEqual(self.store.cache(core.DEFAULT).read_bytes(), RAW)

    def test_controller(self):
        props = {}
        controller = Shop(
            self.store,
            lambda **p: props.update(p),
            {(k, v): k for k in GLYPHS for v in (True, False)},
            lambda: None,
        )
        controller.feed = core.catalog(RAW)
        controller.show_entries()

        def key(c):
            controller.press(c, True)
            controller.press(c, True)
            controller.press(c, False)

        key("\uf701")
        key("\uf701")
        self.assertEqual(controller.index, 2)
        key("\n")
        key("\n")
        self.assertEqual(controller.view, "confirm")
        key("\b")
        self.assertFalse(self.store.folder.exists())
        key("\uf702")
        self.assertEqual(controller.tab, 3)
        key("\uf701")
        key("\n")
        self.assertEqual(controller.view, "keys")
        key("\n")
        self.assertEqual(controller.address, "1")
