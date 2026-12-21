"""Build the public feed and the portable client, entirely offline."""

import json
import base64
from pathlib import Path
from client.core import check_script, catalog, digest
from client.icons import png

root = Path(__file__).parent.resolve()


def build_catalog():
    entries = []
    packages = {}
    for p in (root / "apps").glob("*/app.json"):
        info = json.loads(p.read_text(encoding="utf-8"))
        (package,) = p.parent.glob("*.fap.py")
        data = package.read_bytes()
        info.update(
            id=p.parent.name,
            file=f"packages/{digest(data)}/{package.name}",
            size=len(data),
            sha256=digest(data),
        )
        check_script(data, info)
        entries.append(info)
        packages[info["file"]] = data
    entries.sort(key=lambda e: (e.get("order", 999), e["id"]))
    raw = (
        json.dumps(
            dict(format="flopastore-v1", name="FlopaStore", apps=entries), indent=2
        )
        + "\n"
    ).encode()
    catalog(raw)
    # Content-addressed paths keep an older feed valid during CDN propagation.
    for name, data in packages.items():
        dest = root / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        if dest.exists() and dest.read_bytes() != data:
            raise ValueError(f"Package conflict at {dest}")
        dest.write_bytes(data)
    (root / "catalog.json").write_bytes(raw)
    games = [entry for entry in entries if entry["category"] == "Play"]
    second = (
        json.dumps(
            dict(format="flopastore-v1", name="Play Shelf", apps=games), indent=2
        )
        + "\n"
    ).encode()
    catalog(second)
    (root / "games.json").write_bytes(second)
    return raw


def build():
    raw = build_catalog()
    icon = base64.b64encode(png("shop", menu=True)).decode()

    def source(name):
        return (root / "client" / name).read_text(encoding="utf-8")

    bundle = "\n".join(
        [
            "#!/usr/bin/env python3",
            "# /// flipctl",
            '# name = "FlopaStore"',
            '# icon = "data:image/png;base64,' + icon + '"',
            "# ///",
            "# https://github.com/aifadetri/FlopaStore · 0.1.0",
            source("core.py"),
            source("icons.py"),
            "SEED=" + repr(raw),
            "PANEL=" + repr(source("store.slint")),
            source("ui.py"),
        ]
    )
    compile(bundle, "FlopaStore.fap.py", "exec")
    out = root / "dist/FlopaStore.fap.py"
    out.parent.mkdir(exist_ok=True)
    out.write_text(bundle, encoding="utf-8")
    print("FlopaStore", out.stat().st_size, "bytes,", len(catalog(raw)["apps"]), "apps")


if __name__ == "__main__":
    build()
