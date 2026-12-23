"""Check the Switch-only install and public key picker."""

import base64
import runpy
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from client import core

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "apps/flopassh/flopaSSH.fap.py"


class SSHTests(unittest.TestCase):
    def setUp(self):
        self.api = runpy.run_path(str(APP))
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name).resolve()

    def test_key_format_and_links(self):
        folder = self.home / "Downloads/flopaDrop"
        folder.mkdir(parents=True)
        record = base64.b64encode(
            b"\x00\x00\x00\x0bssh-ed25519\x00\x00\x00\x20" + b"x" * 32
        ).decode()
        pub = "ssh-ed25519 " + record
        good = folder / "my.pub"
        good.write_text(pub + " Laptop\n")
        (folder / "linked.pub").symlink_to(good)
        (folder / "private.pub").write_text("-----BEGIN OPENSSH PRIVATE KEY-----")
        (folder / "options.pub").write_text("no-pty " + pub)
        (folder / "multi.pub").write_text(pub + "\n" + pub)
        (folder / "bad.pub").write_text("ssh-ed25519 " + "a" * 68)
        found = self.api["keys"](self.home)
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0][:2], ("my.pub", pub))
        self.assertEqual(len(found[0][2]), 43)

    def test_toggle_requires_second_press(self):
        app = self.api["App"]
        messages = []

        def rpc(action="status", **kw):
            messages.append(action)
            return dict(state="on", port=2222, ip="192.168.0.1")

        with patch.dict(app.__init__.__globals__, HOME=self.home, request=rpc):
            obj = app(lambda **kw: None, lambda: None)
            obj.press("\n", True)
            obj.press("\n", True)
            self.assertNotIn("stop", messages)
            obj.press("\n", False)
            obj.press("\n", True)
            self.assertIn("stop", messages)

    def test_030_install(self):
        info = core.store_release((ROOT / "store.json").read_bytes())
        api = runpy.run_path(str(ROOT / info["file"]))
        feed = api["catalog"]((ROOT / "flopanx.json").read_bytes(), is_nx=True)
        app = next(a for a in feed["apps"] if a["id"] == "flopassh")
        self.assertNotIn(b"flopaSSH", (ROOT / "catalog.json").read_bytes())
        self.assertFalse(api["compatible"](app, False))
        store = api["Store"](self.home)
        store.is_nx = True
        with patch.dict(
            store.install.__globals__,
            fetch=lambda url, n: (ROOT / app["file"]).read_bytes(),
        ):
            self.assertEqual(store.install(app, "Get"), "Network")
        self.assertEqual(
            (self.home / "Apps/Network" / APP.name).read_bytes(), APP.read_bytes()
        )
