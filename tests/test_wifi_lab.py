"""Offline checks for WiFi Lab NX and the released FlipCTL storefront."""

import runpy
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from client import core

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "apps/wifi-lab-nx/WiFiLabNX.fap.py"


class LabTests(unittest.TestCase):
    def setUp(self):
        self.api = runpy.run_path(str(APP))
        self.view = {}
        self.lab = self.api["Lab"](self.view.update, lambda: None)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()

    def press(self, key):
        self.lab.press(key, True)
        self.lab.press(key, False)

    def test_old_client_and_switch_only(self):
        info = core.store_release((ROOT / "store.json").read_bytes())
        api = runpy.run_path(str(ROOT / info["file"]))
        feed = api["catalog"]((ROOT / "flopanx.json").read_bytes(), is_nx=True)
        app = next(a for a in feed["apps"] if a["id"] == "wifi-lab-nx")
        self.assertNotIn(app["name"].encode(), (ROOT / "catalog.json").read_bytes())
        self.assertFalse(api["compatible"](app, False))
        store = api["Store"](self.home)
        store.is_nx = True
        with patch.dict(
            store.install.__globals__,
            {"fetch": lambda url, n: (ROOT / app["file"]).read_bytes()},
        ):
            self.assertEqual(store.install(app, "Get"), "Network")
        self.assertEqual(
            (self.home / "Apps/Network" / APP.name).read_bytes(), APP.read_bytes()
        )

    def test_link_and_band(self):
        link = self.api["parse_link"](
            " freq: 5180.0\n signal: -64 dBm\n tx bitrate: 86.7 MBit/s\n"
        )
        self.assertEqual(link, {"freq": 5180, "dbm": -64, "rate": 86.7})
        self.assertEqual(self.api["parse_link"]("Not connected."), {})
        self.assertEqual(
            list(map(self.api["channel"], [2412, 2484, 5180, 5955, 0])),
            [1, 14, 36, 1, None],
        )
        self.lab.update(dict(link, name="wlan0", up=True, rx=200, tx=20, t=1))
        self.lab.draw()
        self.assertEqual(self.view["values"][1], "36")
        self.assertEqual(self.view["bars"], 3)

    def test_traffic_and_keys(self):
        for i in range(32):
            self.lab.update(
                {"name": "wlan0", "up": True, "t": i * 2, "rx": 2048 * i, "tx": 100 * i}
            )
        self.assertEqual(len(self.lab.history), 28)
        self.lab.press("\uf703", True)
        self.press("\uf703")
        self.assertEqual(self.lab.tab, 1)
        self.assertEqual(self.view["detail"], "1.0 KiB/s")
        self.assertEqual(self.view["action"], "50 B/s")
        self.press("\n")
        self.assertTrue(self.lab.paused)
        self.press("\n")
        self.lab.update({"name": "wlan1", "up": True, "t": 80, "rx": 14, "tx": 11})
        self.assertEqual(self.lab.history, [(None, None, None)])

    def test_confirmation_does_not_start_download(self):
        with patch.dict(self.api["find"].__globals__, {"find": lambda *args: None}):
            self.press("\uf702")
            self.press("b")
            self.assertTrue(self.lab.confirm)
            self.press("\b")
            self.assertFalse(self.lab.confirm)
            self.assertFalse(self.lab.pending)

    def test_offline_input_only(self):
        folder = self.home / "Downloads/flopaDrop"
        folder.mkdir(parents=True)
        p = folder / "local.pcap"
        p.write_bytes(b"\xd4\xc3\xb2\xa1")
        (folder / "alias.pcap").symlink_to(p)
        calls = []

        def fake(exe, args, timeout, data):
            calls.append((args, data))
            return "1\t6\t\n2\t17\t\n3\t\t58\n4\t\t\n"

        with patch.dict(
            self.api["summarize"].__globals__,
            {"HOME": self.home, "find": lambda name: name, "invoke": fake},
        ):
            self.assertEqual(self.api["captures"](), [p])
            self.assertEqual(self.api["summarize"](p), [1, 1, 1, 1])
            args, data = calls[0]
            self.assertEqual(data, p.read_bytes())
            self.assertEqual(args[:3], ["-n", "-r", "-"])
            self.assertNotIn("-i", args)
            p.write_bytes(b"bad")
            with self.assertRaises(ValueError):
                self.api["summarize"](p)
            with p.open("wb") as stream:
                stream.truncate(self.api["LIMIT"] + 1)
            with self.assertRaises(ValueError):
                self.api["summarize"](p)
            self.assertEqual(len(calls), 1)

    def test_band_counts_and_mode_boundaries(self):
        raw = """Supported interface modes:
          * managed
          * AP
        Band 1:
          Frequencies:
            * 2412 MHz [1] (18 dBm)
            * 2412 MHz [1] (18 dBm)
            * 2437 MHz [6] (disabled)
            * 5180 MHz [36] (20 dBm)
            * 5955 MHz [1] (disabled)
        Supported commands:
          * start_ap
        """
        self.assertEqual(
            self.api["capabilities"](raw),
            (
                ["AP", "managed"],
                [("2.4 GHz", "1 / 2"), ("5 GHz", "1 / 1"), ("6 GHz", "0 / 1")],
            ),
        )
        self.assertEqual(self.api["capabilities"](""), ([], []))

    def test_hardware_report_and_controls(self):
        dev = self.home / "wlan1"
        for field, val in {
            "device/vendor": "0x14e4",
            "device/device": "0x43ec",
            "phy80211/name": "phy2",
            "statistics/rx_errors": "11",
            "address": "01:02:03:04:05:06",
            "ssid": "PrivateNetwork",
        }.items():
            file = dev / field
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_text(val)
        calls = []

        def info(exe, args, timeout):
            calls.append(args)
            return "Supported interface modes:\n * managed\n * AP\nBand 1:\n * 2412 MHz [1] (18 dBm)"

        fw = "7.35.0000-firmware-abcdef1"
        hardware = self.api["hardware"]
        with patch.dict(
            hardware.__globals__,
            {
                "HOME": self.home,
                "radios": lambda: [self.home / "wlan0", dev],
                "driver_info": lambda name: ("brcmfmac", "version", fw),
                "find": lambda name, *args: "iw",
                "invoke": info,
            },
        ):
            self.press("\uf702")
            self.press("\uf702")
            self.lab.report = hardware("wlan1")
            self.lab.draw()
            self.assertEqual(self.view["heading"], "Hardware Diagnostics")
            self.assertEqual(self.view["values"][0], "BCM4356")
            self.press("\uf701")
            self.assertEqual(self.view["heading"], "Driver")
            self.assertEqual(calls, [["phy", "phy2", "info"]])
            self.assertFalse((self.home / "Documents").exists())
            self.press("\n")
            self.assertEqual(self.view["heading"], "Report saved")
            file = self.home / "Documents" / self.lab.saved
            self.assertEqual(file.stat().st_mode & 0o077, 0)
            report = file.read_text()
            for item in [
                "wlan1 / phy2",
                "PCI 14e4:43ec",
                "Name: brcmfmac",
                "Firmware: " + fw,
                "Errors: 11",
                "Monitor: Not listed",
            ]:
                self.assertIn(item, report)
            for item in ["PrivateNetwork", "01:02:03:04:05:06", "wlan0"]:
                self.assertNotIn(item, report)
            self.press("\b")
            self.assertEqual(self.view["heading"], "Driver")

    def test_unknown_does_not_imply_unsupported(self):
        hardware = self.api["hardware"]
        devices = []
        with patch.dict(
            hardware.__globals__,
            {
                "radios": lambda: devices,
                "driver_info": lambda name: ("", "", ""),
                "find": lambda name: None,
            },
        ):
            self.assertIn("Not detected", str(hardware(None)))
            devices.append(self.home / "wlan0")
            self.assertIn("Disconnected", str(hardware("wlan1")))
            pages = dict(hardware(None)[1])
            self.assertIn(("Status", "Unknown"), pages["Capabilities"])
            self.assertNotIn("Reported modes", pages)
