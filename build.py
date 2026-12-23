"""Build the public feed and the portable client, entirely offline."""

import json
import base64
import shutil
from pathlib import Path
from client.core import (
    check_script,
    catalog,
    digest,
    VERSION,
    RELEASE_NOTES,
    FOLDERS,
    NX_FORMAT,
    store_release,
)
from client.icons import png
from preview.pages import pages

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
        if info["category"] not in FOLDERS or not info.get("notes"):
            raise ValueError(f"{p}: choose a native category and add release notes")
        check_script(data, info)
        entries.append(info)
        packages[info["file"]] = data
    entries.sort(key=lambda e: (e.get("order", 999), e["id"]))
    nx_raw = (
        json.dumps(dict(format=NX_FORMAT, name="FlopaStore", apps=entries), indent=2)
        + "\n"
    ).encode()
    catalog(nx_raw, is_nx=True)
    entries = [a for a in entries if a.get("platform", "all") == "all"]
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
    (root / "flopanx.json").write_bytes(nx_raw)
    games = [entry for entry in entries if entry["category"] == "Games"]
    second = (
        json.dumps(
            dict(format="flopastore-v1", name="Play Shelf", apps=games), indent=2
        )
        + "\n"
    ).encode()
    catalog(second)
    (root / "games.json").write_bytes(second)
    return raw, nx_raw


def build():
    raw, nx_raw = build_catalog()
    all_apps = catalog(nx_raw, is_nx=True)["apps"]
    starter = {
        a["sha256"]: (root / a["file"]).read_bytes()
        for a in all_apps
        if a["id"] == "bt-check" and a.get("platform") == "flopaNX"
    }
    # New online exclusives should not repack the released offline client.
    bundled = [
        a
        for a in all_apps
        if a.get("platform", "all") == "all" or a["sha256"] in starter
    ]
    seed = (
        json.dumps(dict(format=NX_FORMAT, name="FlopaStore", apps=bundled), indent=2)
        + "\n"
    ).encode()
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
            f"# https://github.com/aifadetri/FlopaStore · {VERSION}",
            source("core.py"),
            source("icons.py"),
            "SEED=" + repr(raw),
            "NX_SEED=" + repr(seed),
            "BUNDLED.update(" + repr(starter) + ")",
            "PANEL=" + repr(source("store.slint")),
            source("ui.py"),
        ]
    )
    compile(bundle, "FlopaStore.fap.py", "exec")
    out = root / "dist/FlopaStore.fap.py"
    out.parent.mkdir(exist_ok=True)
    out.write_text(bundle, encoding="utf-8")
    data = out.read_bytes()
    rel = dict(
        format="flopastore-client-v1",
        name="FlopaStore",
        version=VERSION,
        notes=RELEASE_NOTES,
        sha256=digest(data),
        size=len(data),
        file=f"packages/{digest(data)}/FlopaStore.fap.py",
    )
    index = (json.dumps(rel, indent=2) + "\n").encode()
    store_release(index)
    check_script(data, rel)
    (root / "store.json").write_bytes(index)
    package = root / rel["file"]
    package.parent.mkdir(exist_ok=True, parents=True)
    package.write_bytes(data)
    checks = []
    for name in ("FlopaStore.fap.py", "flopastore.txt"):
        if name.endswith(".txt"):
            shutil.copyfile(root / name, out.parent / name)
        checks.append(f"{digest((out.parent / name).read_bytes())}  {name}\n")
    (out.parent / "SHA256SUMS").write_text("".join(checks))
    site = out.parent / "site"
    shutil.copytree(root / "website", site, dirs_exist_ok=True)
    (site / "guide.json").write_text(
        json.dumps(
            dict(
                folders=FOLDERS,
                sample=json.loads((root / "apps/focus/app.json").read_text()),
            )
        )
    )
    for name in (
        "catalog.json",
        "flopanx.json",
        "store.json",
        "games.json",
        "flopastore.txt",
        "CONTRIBUTING.md",
    ):
        shutil.copyfile(root / name, site / name)
    for item in [*all_apps, rel]:
        dest = site / item["file"]
        dest.parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(root / item["file"], dest)
    pages(site, all_apps)
    print("FlopaStore", out.stat().st_size, "bytes,", len(all_apps), "apps")


if __name__ == "__main__":
    build()
