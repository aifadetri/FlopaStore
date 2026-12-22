"""Platform separation for local, online, and cached FlipCTL listings."""

import json
from pathlib import Path
import runpy
import socket
import tempfile
import unittest
from unittest.mock import patch

from client import core
from client.ui import Shop
from client.icons import GLYPHS


ROOT = Path(__file__).resolve().parents[1]
NX = (ROOT / "flopanx.json").read_bytes()
FEED = core.catalog(NX, is_nx=True)
BT = next(a for a in FEED["apps"] if a["id"] == "bt-check")


class PlatformTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)

    def switch(self):
        for name in (".flopa-24/flipctl.sock", ".flopa-run/wifi.sock"):
            path = self.home / name
            path.parent.mkdir()
            s = socket.socket(socket.AF_UNIX)
            self.addCleanup(s.close)
            s.bind(str(path))
        return core.Store(self.home)

    def test_isolated_feeds_and_legacy_clients(self):
        for name in ("catalog.json", "games.json"):
            self.assertTrue(
                all(
                    core.compatible(a, False)
                    for a in core.catalog((ROOT / name).read_bytes())["apps"]
                )
            )
        with self.assertRaises(core.Problem):
            core.catalog(NX)
        with self.assertRaises(core.Problem):
            core.catalog(NX.replace(b'"flopaNX"', b'"invalid"'), is_nx=True)
        with self.assertRaises(core.Problem):
            core.catalog(NX.replace(b"flopastore-nx-v1", b"flopastore-v1"))

    def test_real_socket_checks_and_install_guard(self):
        for name in (".flopa-24/flipctl.sock", ".flopa-run/wifi.sock"):
            path = self.home / name
            path.parent.mkdir()
            path.touch()
        store = core.Store(self.home)
        self.assertFalse(store.is_nx)
        with patch.object(core, "fetch") as fetch:
            with self.assertRaises(core.Problem):
                store.install(BT, "Get")
            fetch.assert_not_called()
        self.assertFalse(store.path(BT).exists())

    def test_switch_endpoint_cache_and_shared_store(self):
        store = self.switch()
        with patch.object(core, "fetch", return_value=NX) as fetch:
            self.assertEqual(store.refresh(core.DEFAULT), FEED)
            fetch.assert_called_once_with(core.NX_CATALOG, core.MAX_INDEX)
        self.assertEqual(store.cache(core.NX_CATALOG).read_bytes(), NX)
        self.assertFalse(store.cache(core.DEFAULT).exists())
        other = "https://example.org/catalog.json"
        self.assertEqual(store.endpoint(other), other)

    def test_switch_browse_library_and_updates(self):
        store = self.switch()
        shop = Shop(
            store,
            lambda **kwargs: None,
            {(k, v): k for k in GLYPHS for v in (True, False)},
            lambda: None,
        )
        shop.feed = FEED
        shop.show_entries()
        self.assertNotIn(BT["name"], [r[0] for r in shop.rows()])
        shop.index = 1
        shop.choose()
        self.assertEqual(shop.group, "Switch only")
        self.assertIn(BT["name"], [r[0] for r in shop.rows()])
        self.assertTrue(all(r[3]["platform"] == "flopaNX" for r in shop.rows()[1:]))
        with patch.object(core, "fetch", return_value=(ROOT / BT["file"]).read_bytes()):
            self.assertEqual(store.install(BT, "Get"), "Test Tools")
        shop.show_entries()
        shop.tab = 1
        self.assertEqual(shop.rows()[0][1], "Ready")
        newer = dict(BT, version="2.0.0", sha256="1" * 64)
        shop.feed = {"apps": [newer]}
        shop.show_entries()
        shop.tab = 2
        self.assertEqual(shop.rows()[-1][1], "Update")

    def test_bt_check_readings(self):
        snapshot = runpy.run_path(str(ROOT / BT["file"]))["snapshot"]
        self.assertEqual(dict(snapshot(self.home))["Controller"], "Not detected")
        hci = self.home / "bluetooth/hci0"
        (hci / "hci0:1").mkdir(parents=True)
        for i, kind in enumerate(("bluetooth", "wlan")):
            rf = self.home / "rfkill" / f"rfkill{i}"
            rf.mkdir(parents=True)
            (rf / "type").write_text(kind)
            (rf / "soft").write_text("1")
            (rf / "hard").write_text(str(i))
        self.assertEqual(
            dict(snapshot(self.home)),
            {
                "Controller": "hci0",
                "Visible links": "1",
                "Software block": "Blocked",
                "Hardware block": "Clear",
            },
        )
