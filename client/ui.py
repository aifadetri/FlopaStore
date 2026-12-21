"""256 x 144 storefront. All interaction runs on the Slint event thread."""

import datetime
import os, tempfile
from pathlib import Path
import queue
import threading
import urllib.error

if "PANEL" not in globals():
    from client.core import DEFAULT, Store, Problem, catalog, source_url
    from client.icons import png, GLYPHS

    here = Path(__file__).parent
    PANEL = (here / "store.slint").read_text()
    SEED = (here.parent / "catalog.json").read_bytes()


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

    def load(self):
        try:
            self.feed = catalog(self.store.cache(self.store.url).read_bytes())
        except Exception:
            self.feed = (
                catalog(SEED)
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
            if kind == "sync":
                self.label = "Offline"
                self.draw()
            else:
                self.message(
                    "Could not finish", error, "Check the source and try again."
                )
            return
        try:
            if kind == "install":
                self.show_entries()
                self.message(
                    "Saved to Local",
                    self.item["name"],
                    "Close the store. Open Apps and select your new app.",
                )
            else:
                if kind == "source":
                    self.store.select(self.new_url)
                    self.index = self.tab = 0
                self.feed = result
                self.label = "Online"
                self.show_entries()
                self.view = "list"
                self.draw()
        except (OSError, ValueError, Problem):
            self.message(
                "Storage error",
                "Check the config folder",
                "Could not save your settings.",
            )

    def show_entries(self):
        self.entries = []
        for a in self.feed["apps"]:
            try:
                badge = self.store.status(a)
            except (OSError, Problem, ValueError):
                badge = "Local"
            self.entries.append((a["name"], badge, a.get("icon", "box"), a))

    def rows(self):
        if self.tab == 2:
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
        return [r for r in self.entries if not self.tab or r[1] in ("Ready", "Update")]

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
        if self.pending:
            state = ("Saving" if self.pending == "install" else "Loading") + "." * (
                self.step // 3
            )
        elif self.view == "list" and count and self.label == "Online":
            state = f"{self.index + 1} / {count}"
        self.render(heading=caption, status=state)
        if self.view == "list":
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
                footer="L/R   Tabs     OK   Select     Back   Exit",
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

    def detail(self):
        a = self.item
        size = str(max(1, (a["size"] + 1023) // 1024)) + " KB"
        self.view = "detail"
        action = {
            "Ready": "Installed  /  Open from Apps",
            "Update": "OK   Review update",
            "Local": "Local file protected",
            "Get": "OK   Review install",
        }[self.badge]
        self.card(
            a["name"] + "   v" + a["version"],
            a["category"] + "   /   " + size + "   /   " + a["author"],
            a["description"],
            action,
            a.get("icon", "box"),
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
        chunks = [url[p : p + 58] for p in range(0, len(url), 58)]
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
        if self.tab != 2:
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
            if key == "back" and self.pending != "install":
                self.quit()
            return
        if key == "back" or self.view == "message" and key == "ok":
            if self.view == "list":
                self.quit()
                return
            self.view = "list"
            self.draw()
        elif self.view == "keys":
            self.type_key(key)
        elif self.view == "source":
            url = self.new_url
            n = (len(url) + 57) // 58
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
                    self.view = "list"
                    self.load()
                else:
                    self.job("source", url)
                return
            self.source_details()
        elif self.view == "list":
            if key in ("left", "right"):
                self.tab = (self.tab + (1 if key == "right" else -1)) % 3
                self.index = 0
            elif key in ("up", "down"):
                self.index = (self.index + (1 if key == "down" else -1)) % max(
                    1, len(self.rows())
                )
            elif key == "ok":
                self.choose()
                return
            self.draw()
        elif self.view == "detail" and key == "ok" and self.badge in ("Update", "Get"):
            self.view = "confirm"
            title = "Update " if self.badge == "Update" else "Install "
            self.card(
                title + self.item["name"] + "?",
                urllib.parse.urlsplit(self.store.url).hostname,
                "Python apps run as you. Only install code you trust.",
                "OK   Confirm",
                "box",
                "Back   Cancel",
            )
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
            self.job("install", (self.item, self.badge))


if __name__ == "__main__":
    main()
