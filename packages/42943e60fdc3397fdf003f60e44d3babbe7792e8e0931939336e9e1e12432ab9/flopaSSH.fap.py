# /// flipctl
# name = "flopaSSH"
# icon = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAA4AAAAOCAYAAAAfSC3RAAAAOklEQVR4nGNgoBD8JxGjaCTFEgwOhonEaiRGM16n4tNM0I+4NFPfRrL8iK4JW/xRNx7J0khWkiMZAACC1T3Dvfw0XAAAAABJRU5ErkJggg=="
# ///
"""Control the local flopaNX SSH panel. The app only needs a public key."""

import base64
import datetime
import hashlib
import json
import os
import re
import socket
import tempfile
from pathlib import Path

HOME = Path.home()
PORTS = (2222, 2223, 8022)
TIMERS = (15, 30, 60)


def keys(home):
    found = {}
    for sub in ("Downloads/flopaDrop", "Documents/flopaDrop", "Downloads", "Documents"):
        folder = home / sub
        if not folder.is_dir() or folder.resolve() != folder:
            continue
        for path in sorted(folder.glob("*.pub")):
            try:
                if (
                    path.is_symlink()
                    or not path.is_file()
                    or path.stat().st_size > 4096
                ):
                    continue
                raw = path.read_bytes().strip()
                if b"\n" in raw:
                    continue
                kind, encoded, *_ = raw.split()
                if kind != b"ssh-ed25519" or not re.fullmatch(
                    rb"[A-Za-z0-9+/]{68}", encoded
                ):
                    continue
                blob = base64.b64decode(encoded, validate=True)
                if blob[:19] != b"\0\0\0\x0bssh-ed25519\0\0\0 ":
                    continue
                fp = (
                    base64.b64encode(hashlib.sha256(blob).digest()).decode().rstrip("=")
                )
                found[fp] = (path.name, "ssh-ed25519 " + encoded.decode(), fp)
            except (OSError, ValueError):
                continue
            if len(found) >= 50:
                return list(found.values())
    return list(found.values())


def request(action="status", **kwargs):
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_SEQPACKET) as conn:
            conn.settimeout(0.18)
            conn.connect(str(HOME / ".flopa-24/flopassh.sock"))
            conn.sendall(json.dumps(dict(action=action, **kwargs)).encode())
            data = json.loads(conn.recv(2048))
            if isinstance(data, dict) and data.get("state") in (
                "off",
                "on",
                "starting",
                "error",
            ):
                return data
            return {"state": "missing"}
    except (OSError, ValueError):
        return {"state": "missing"}


PANEL = r"""
import { Shell, AppKeys } from "@app/shell.slint";
export { AppKeys }
export component Console inherits Shell {
    in property <int> tab;
    in property <bool> online;
    in property <string> status;
    in property <string> heading;
    in property <string> detail;
    in property <string> note;
    in property <string> foot;
    in property <int> phase;
    Rectangle {
        x:0px;y:0px;width:256px;height:21px;background:black;
        for row[i] in [0,1,2,1,0]:Rectangle{
            x:6px+row*2px;y:5px+i*2px;width:3px;height:2px;background:white;
        }
        Rectangle{x:13px;y:13px;width:7px;height:2px;background:white;}
        Text{x:26px;width:93px;text:"flopaSSH";color:white;}
        Text{x:120px;width:116px;horizontal-alignment:right;text:root.status;color:white;}
        Rectangle{x:243px;y:7px;width:7px;height:7px;border-width:1px;border-color:white;
            background:root.online && root.phase < 3 ? white : black;}
    }
    for label[i] in ["Server","Key","Setup","Clients"]:Rectangle{
        x:3px+i*63px;y:24px;width:61px;height:18px;
        background:root.tab==i ? black : white;
        Text{text:label;horizontal-alignment:center;color:root.tab==i ? white : black;}
    }
    Rectangle{x:4px;y:47px;width:248px;height:25px;background:black;
        for i in [0,1,2,3]:Rectangle{
            x:6px+i*4px;y:8px;width:3px;height:10px;
            background:i==root.phase ? black:white;
        }
        Text{x:28px;width:215px;text:root.heading;color:white;overflow:elide;}
    }
    Text{x:7px;y:76px;height:21px;width:242px;text:root.detail;overflow:elide;}
    Text{x:7px;y:98px;height:21px;width:242px;text:root.note;overflow:elide;}
    Rectangle{y:123px;width:256px;height:1px;background:black;}
    Text{y:124px;width:256px;height:20px;text:root.foot;horizontal-alignment:center;overflow:elide;}
}
"""


class App:
    def __init__(self, render, quit):
        self.render = render
        self.quit = quit
        self.tab = self.index = self.timer = self.port = self.peer = 0
        self.items = keys(HOME)
        self.held = set()
        self.status = request()
        self.confirm = False
        self.tick = 0

    def poll(self):
        self.tick += 1
        if self.tick % 3 == 0:
            self.status = request()
            if self.status.get("state") != "on":
                self.confirm = False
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
            "b": "ok",
            "\b": "back",
            "z": "back",
        }.get(text)
        active = self.status.get("state") == "on"
        if key == "back":
            if self.confirm:
                self.confirm = False
            else:
                self.quit()
        elif key in ("left", "right"):
            self.confirm = False
            self.tab = (self.tab + (1 if key == "right" else -1)) % 4
        elif key in ("up", "down"):
            delta = 1 if key == "down" else -1
            if self.tab == 1 and not active and self.items:
                self.index = (self.index + delta) % len(self.items)
            elif self.tab == 2 and not active:
                self.timer = (self.timer + delta) % len(TIMERS)
            elif self.tab == 3:
                self.peer = (self.peer + delta) % max(
                    1, len(self.status.get("peers", []))
                )
        elif key == "ok":
            if self.status["state"] == "missing":
                self.status = request()
            elif active:
                if self.tab == 0:
                    if self.confirm:
                        self.status = request("stop")
                        self.confirm = False
                    else:
                        self.confirm = True
                else:
                    self.status = request("card")
            elif self.tab == 2:
                self.port = (self.port + 1) % len(PORTS)
            elif self.tab == 1 or not self.items:
                self.index = 0
                self.items = keys(HOME)
            elif self.tab == 0 and self.status["state"] != "starting":
                self.status = request(
                    "review",
                    key=self.items[self.index][1],
                    port=PORTS[self.port],
                    minutes=TIMERS[self.timer],
                )
        self.draw()

    def draw(self):
        data = self.status
        state = data["state"]
        active = state == "on"
        peers = data.get("peers", [])
        seconds = data.get("seconds", 0)
        status = f"ON   {seconds // 60:02}:{seconds % 60:02}" if active else "OFF"
        foot = "L/R Tabs   B Close"
        if state == "missing":
            heading = "Requires flopaNX 0.16"
            detail = "Open +  /  Updates on Switch"
            note = "Install the update and try again"
            foot = "A Retry   B Close"
        elif self.confirm and active:
            heading = "Stop SSH and SFTP?"
            detail = "All connections will close"
            note = "Save your work first"
            foot = "A Stop now    B Cancel"
        elif self.tab == 1:
            if active or self.items:
                fp = data["client"] if active else self.items[self.index][2]
                heading = (
                    "Active key  /  SHA256"
                    if active
                    else f"{self.index + 1}/{len(self.items)}  {self.items[self.index][0]}"
                )
                detail, note = fp[:22], fp[22:]
                foot = (
                    "A QR + Host key   B Close"
                    if active
                    else "U/D Select   A Reload   B Close"
                )
            else:
                heading = "No Ed25519 public key"
                detail = "Send a .pub file via flopaDrop"
                note = "Keep the private key on your PC"
                foot = "A Reload    B Close"
        elif self.tab == 2:
            heading = (
                "Session settings" if not active else "Settings locked while online"
            )
            detail = "Port   " + str(data["port"] if active else PORTS[self.port])
            note = (
                "Wi-Fi   /   Public key only"
                if active
                else f"Auto stop   {TIMERS[self.timer]} min"
            )
            foot = (
                "A QR + Host key   B Close" if active else "U/D Time   A Port   B Close"
            )
        elif self.tab == 3:
            heading = f"Connections   {len(peers)} / 4"
            detail = peers[self.peer % len(peers)] if peers else "No open connections"
            note = "Includes pending logins" if peers else "SSH + SFTP   /   Wi-Fi only"
            if active:
                foot = "U/D IP   A QR + Host key   B Close"
        elif active:
            heading = f"ssh -p {data['port']} flopa@{data['ip']}"
            detail = f"{len(peers)} open   /   SSH + SFTP"
            note = "Right + A for QR and host key"
            foot = "A Stop   B Run in background"
        elif state == "starting":
            heading, detail, note = "Starting SSH", "Checking Wi-Fi", "Please wait"
        elif state == "error":
            heading, detail, note = (
                "Server offline",
                data["message"],
                "Check Wi-Fi or change port",
            )
            foot = "A Retry    L/R Tabs   B Close"
        elif not self.items:
            heading = "Add your laptop key"
            detail = "flopaDrop   /   Inbox"
            note = "Send id_ed25519.pub only"
            foot = "A Reload   L/R Tabs   B Close"
        else:
            heading = "Ready   /   " + self.items[self.index][0]
            detail = f"Port {PORTS[self.port]}   /   {TIMERS[self.timer]} min"
            note = "Review your key on the Switch"
            foot = "A Start    L/R Tabs   B Close"
        self.render(
            status=status,
            online=active,
            tab=self.tab,
            heading=heading,
            detail=detail,
            note=note,
            foot=foot,
            phase=self.tick % 4 if active else 4,
        )


def main():
    import flipctl

    if not all(
        (HOME / p).is_socket()
        for p in (".flopa-24/flipctl.sock", ".flopa-run/wifi.sock")
    ):
        flipctl.Detail(
            rows=lambda: [
                flipctl.heading("flopaSSH"),
                flipctl.text("Requires flopaNX / FlipCTL 24"),
            ],
            buttons=["Close", "", "", "", ""],
        ).run()
        return
    import slint

    ui = Path(os.environ.get("FLIPCTL_UI", "/usr/share/flipctl/ui"))
    compiler = slint.native.Compiler()
    compiler.library_paths = {
        "flipctl": ui / "crates/flipper-ui/ui",
        "app": ui / "crates/flipctl-app/ui",
        "theme": ui / "theme.slint",
    }
    with tempfile.TemporaryDirectory() as work:
        script = Path(work) / "lab.slint"
        script.write_text(PANEL)
        built = compiler.build_from_path(script)
        for msg in built.diagnostics:
            print(msg, flush=True)
        page = built.component("Console").create()

        def render(**props):
            for name, value in props.items():
                page.set_property(name, value)

        lab = App(render, slint.quit_event_loop)
        page.set_global_callback("AppKeys", "key", lab.press)
        lab.draw()
        timer = slint.Timer()
        timer.start(
            slint.TimerMode.Repeated, datetime.timedelta(milliseconds=300), lab.poll
        )
        page.show()
        try:
            slint.run_event_loop()
        finally:
            page.hide()


if __name__ == "__main__":
    main()
