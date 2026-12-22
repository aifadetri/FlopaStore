import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from client import core
from client.ui import Shop
from client.icons import GLYPHS


ROOT = Path(__file__).resolve().parents[1]
FEED = core.catalog((ROOT / "catalog.json").read_bytes())


class UpdateTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.store = core.Store(tmp.name)
        self.entry = next(a for a in FEED["apps"] if a["id"] == "lights")
        self.raw = (ROOT / self.entry["file"]).read_bytes()
        self.dest = self.store.path(self.entry)
        self.legacy = self.store.folder / self.dest.name
        self.store.folder.mkdir(parents=True)
        self.store.client.write_bytes(b"# current client")
        self.store.bind_client(self.store.client)

    def legacy_install(self, data):
        self.legacy.write_bytes(data)
        record = dict(
            id=self.entry["id"],
            sha256=core.digest(data),
            url=core.DEFAULT,
            version="1.0.0",
        )
        self.store.ledger.parent.mkdir(parents=True)
        self.store.ledger.write_text(json.dumps({self.legacy.name: record}))
        self.store = core.Store(self.store.home)

    def test_move_only_with_explicit_confirmation(self):
        self.legacy_install(self.raw)
        self.assertEqual(self.store.status(self.entry), "Move")
        self.assertTrue(self.legacy.is_file())
        with patch.object(core, "fetch", side_effect=AssertionError):
            self.store.install(self.entry, "Move")
        self.assertFalse(self.legacy.exists())
        self.assertEqual(self.dest.read_bytes(), self.raw)
        self.assertEqual(self.dest.parent.name, "Games")
        self.assertEqual(core.Store(self.store.home).status(self.entry), "Ready")

    def test_conflict_keeps_both_files(self):
        self.legacy_install(self.raw)
        self.dest.parent.mkdir()
        self.dest.write_bytes(b"other")
        with self.assertRaises(core.Problem):
            self.store.install(self.entry, "Move")
        self.assertEqual(self.dest.read_bytes(), b"other")
        self.assertEqual(self.legacy.read_bytes(), self.raw)

    def test_old_ledger_update_and_tamper(self):
        self.legacy_install(b"# old")
        self.assertEqual(self.store.status(self.entry), "Update")
        with patch.object(core, "fetch", return_value=b"incomplete"):
            with self.assertRaises(core.Problem):
                self.store.install(self.entry, "Update")
        self.assertEqual(self.legacy.read_bytes(), b"# old")
        with patch.object(core, "fetch", return_value=self.raw):
            self.store.install(self.entry, "Update")
        self.assertFalse(self.legacy.exists())
        self.assertEqual(self.dest.read_bytes(), self.raw)

    def test_linked_folder_and_category_injection(self):
        self.dest.parent.symlink_to(self.store.home)
        with self.assertRaises(core.Problem):
            self.store.install(self.entry, "Get")
        self.assertEqual(core.folder({"category": "../../oops"}), "Local")
        self.assertEqual(core.folder({"category": "Play"}), "Games")

    def test_bundled_drop_remains_in_local(self):
        drop = next(a for a in FEED["apps"] if a["id"] == "flopadrop")
        local = self.store.folder / "flopaDrop.fap.py"
        local.write_bytes((ROOT / drop["file"]).read_bytes())
        self.assertEqual(self.store.status(drop), "Ready")
        self.assertEqual(self.store.locate(drop), local)
        with self.assertRaises(core.Problem):
            self.store.install(drop, "Move")

    def test_ledger_failure_rolls_back(self):
        self.legacy_install(self.raw)
        real = core.atomic

        def fail(path, *args, **kwargs):
            if path == self.store.ledger:
                raise OSError("no space")
            real(path, *args, **kwargs)

        with patch.object(core, "atomic", side_effect=fail), self.assertRaises(OSError):
            self.store.install(self.entry, "Move")
        self.assertTrue(self.legacy.exists())
        self.assertFalse(self.dest.exists())

    def release(self, advertised="10.0.0", actual="10.0.0"):
        data = (
            '# /// flipctl\n# name = "FlopaStore"\n# ///\nVERSION = "' + actual + '"\n'
        ).encode()
        sha = core.digest(data)
        meta = dict(
            name="FlopaStore",
            format="flopastore-client-v1",
            version=advertised,
            size=len(data),
            sha256=sha,
            notes="New tools.",
            file="packages/" + sha + "/FlopaStore.fap.py",
        )
        with patch.object(core, "fetch", return_value=json.dumps(meta).encode()) as req:
            item = self.store.check_client()
            self.assertEqual(req.call_args.args[0], core.STORE_URL)
        return item, data

    def test_self_update_is_independent_of_custom_store(self):
        self.store.select("https://example.org/catalog.json")
        entry, data = self.release()
        with patch.object(core, "fetch", return_value=data) as req:
            self.store.update_client(entry)
            self.assertEqual(
                req.call_args.args[0],
                core.DEFAULT.rsplit("/", 1)[0] + "/" + entry["file"],
            )
        self.assertEqual(self.store.client.read_bytes(), data)
        self.assertEqual(
            (self.store.base / "previous-client.py").read_bytes(), b"# current client"
        )

    def test_refuse_downgrade_and_version_mismatch(self):
        for version in ("0.1.0", core.VERSION, "11.0.0"):
            item, data = self.release(version)
            with (
                patch.object(core, "fetch", return_value=data),
                self.assertRaises(core.Problem),
            ):
                self.store.update_client(item)
            self.assertEqual(self.store.client.read_bytes(), b"# current client")

    def test_keep_client_when_broken_or_modified(self):
        item, data = self.release()
        with (
            patch.object(core, "fetch", return_value=data[:-1]),
            self.assertRaises(core.Problem),
        ):
            self.store.update_client(item)
        self.assertEqual(self.store.client.read_bytes(), b"# current client")
        self.store.client.write_bytes(b"local edit")
        with (
            patch.object(core, "fetch", return_value=data),
            self.assertRaises(core.Problem),
        ):
            self.store.update_client(item)
        self.assertEqual(self.store.client.read_bytes(), b"local edit")

    def test_notes_and_filter(self):
        props = {}
        controller = Shop(
            self.store,
            lambda **p: props.update(p),
            {(k, v): k for k in GLYPHS for v in (True, False)},
            lambda: None,
        )
        controller.feed = FEED
        controller.show_entries()

        def key(x):
            controller.press(x, True)
            controller.press(x, False)

        key("\n")
        key("\uf701")
        key("\n")
        self.assertEqual(controller.group, "Games")
        self.assertEqual(
            {r[3]["id"] for r in controller.rows()[1:]}, {"dice", "lights"}
        )
        key("\n")
        key("\uf703")
        self.assertIn("What's new", props["sub"])
        key("\b")
        key("\uf703")
        key("\uf703")
        self.assertEqual(controller.rows()[0][0], "FlopaStore")

    def test_manifest_points_to_actual_bundle(self):
        meta = core.store_release((ROOT / "store.json").read_bytes())
        self.assertEqual(core.VERSION, meta["version"])
        core.check_script((ROOT / meta["file"]).read_bytes(), meta)
        with self.assertRaises(core.Problem):
            core.store_release(
                json.dumps(dict(meta, file="https://elsewhere.org/client")).encode()
            )
