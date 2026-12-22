"""Prepare an isolated FlopaLab session for the local storefront."""

import hashlib
import json
from pathlib import Path
import shutil

root = Path(__file__).resolve().parents[1]
lab = root.parent / "FlopaLab/dist"
source = root / "dist/lite"
dest = root / "dist/site/lite"


def pack():
    files = [
        "vendor/web.mjs",
        "vendor/_chunks/core.mjs",
        "vendor/unkernel.wasm",
        "vendor/LICENSE",
        "vendor/LICENSE-MIT",
        "vendor/THIRD-PARTY.md",
        "FLIPCTL-LICENSE",
    ]
    for name in files:
        (dest / name).parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(lab / name, dest / name)
    # Reorder 16 KiB extents by first use rather than requesting a full
    # megabyte for each scattered read. Unseen extents remain addressable.
    page = 16384
    per_chunk = 64
    with (source / "out.img").open("rb") as image:
        hdr = image.read(2048)
        assert hdr[1024:1028] == bytes.fromhex("e2e1f5e0")
        size = int.from_bytes(hdr[1060:1064], "little") << hdr[1036]
        count = (size + page - 1) // page
        pages = {}
        shared = None
        for trace in sorted(source.glob("*.trace")):
            reads = list(map(int, trace.read_text().split(",")))
            for n in reads:
                if 0 <= n < count:
                    pages.setdefault(n, len(pages))
            blocks = {pages[n] // per_chunk for n in reads if n in pages}
            shared = blocks if shared is None else shared & blocks
        preload = 0
        while shared and preload in shared:
            preload += 1
        warm_count = len(pages)
        for n in range(count):
            pages.setdefault(n, len(pages))
        chunks = []
        order = list(pages)
        for start in range(0, count, per_chunk):
            data = bytearray()
            for n in order[start : start + per_chunk]:
                image.seek(n * page)
                data.extend(image.read(page).ljust(page, b"\0"))
            sha = hashlib.sha256(data).hexdigest()
            chunks.append(sha)
            target = dest / (sha + ".bin")
            if not target.exists():
                target.write_bytes(data)
    manifest = dict(
        size=size,
        page=page,
        perChunk=per_chunk,
        chunks=chunks,
        preload=preload,
        lookup=[pages[i] for i in range(count)],
    )
    (dest / "root.json").write_text(json.dumps(manifest, separators=(",", ":")))
    print("Local EROFS", size, "bytes,", warm_count, "profiled pages")


if __name__ == "__main__":
    pack()
