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
