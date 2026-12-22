# FlopaLab app preview

[Try Blackout](https://aifadetri.github.io/FlopaStore/apps/lights/) or [browse all apps](https://aifadetri.github.io/FlopaStore/#apps). The catalog doesn't load the emulator until you press **Try app**. A dedicated worker starts the same Linux and FlipCTL stack used in [FlopaLab](https://github.com/aifadetri/FlopaLab). The first launch requests about 55 MiB, including the WebAssembly kernel and the parts of the read-only disk needed by the app.

## Run locally

From a clone of FlopaStore with Python 3.11+, restore the prebuilt runtime from the published gh-pages branch once. The static site and client build independently of this disk.

```sh
python3 -B build.py
git fetch origin gh-pages
git archive FETCH_HEAD lite | tar -xf - -C dist/site
python3 -B preview/serve.py
```

On macOS, Start.command opens the prepared site in Chrome. Keep the server running while testing. It listens only on 127.0.0.1.

Open http://127.0.0.1:8734/apps/dice/ in desktop Chrome with WebAssembly JSPI.
Select **Try app**. Use the on-screen keys or arrows, Enter (OK), and Escape (stop).
Z, X, C, V and B send Esc, View, Power, Edit and Run in screen order.
The active app decides which screen buttons have actions. Starting a session loads the FlopaLab runtime on demand.
The app file is checked against its catalog digest and launched by FlipCTL 24
in a fresh 512 MiB Linux guest. Closing or restarting discards guest changes.
No LAN or internet access is forwarded. Pulse reports guest state. The QR
code in flopaDrop cannot connect to your phone in this preview.

## Rebuilding the guest

The static site and the guest are separate builds. The prepared files live
in dist/site/lite. If only that folder is missing, run python3 -B preview/pack.py
to repack dist/lite/out.img. Optional traces in dist/lite prioritize startup reads.
The regular site build keeps this folder and can refresh listings independently.

To recreate the disk on the original Apple Silicon build workspace run bash preview/make-guest.sh.
This requires the workspace's sibling FlopaLab/dist, work/flopaNX-dev/bench,
work/led-apps, QEMU with HVF, xz, and access to Debian package downloads.
Only run the two .guest scripts through this builder in its disposable VM.
The generated disk, browser runtime and traces are local build products.
A clean checkout alone does not include them.

## Browser checks

With the server running and Chrome installed, run the following from the
project root. The test uses playwright-core from the project or the browser-qa workspace. Screenshots are saved in dist/lite.

    node preview/check.cjs 1380 dice lights focus pulse flopadrop
    node preview/check.cjs 390 lights
    STORE_URL=https://aifadetri.github.io/FlopaStore/ node preview/check.cjs 1380 lights

## Sources and credits

- [FlopaLab](https://github.com/aifadetri/FlopaLab) supplies the base Debian image, FlipCTL bundle and display protocol. [Build notes and upstream sources](https://github.com/aifadetri/FlopaLab/blob/main/docs/technical-notes.md).
- [FlipCTL](https://github.com/flipperdevices/flipctl) build 24 and the [Python runtime](https://github.com/flipperdevices/flipctl-apps/tree/dev/apps/python-runtime) are from Flipper Devices. [FlipCTL license](https://github.com/aifadetri/FlopaStore/blob/gh-pages/lite/FLIPCTL-LICENSE).
- [unkernel](https://github.com/pithings/unkernel/tree/61519ce) version 0.3.0-261129-61519ce provides Linux and the browser SDK. See [third-party notices](https://github.com/aifadetri/FlopaStore/blob/gh-pages/lite/vendor/THIRD-PARTY.md), [GPL](https://github.com/aifadetri/FlopaStore/blob/gh-pages/lite/vendor/LICENSE) and [MIT](https://github.com/aifadetri/FlopaStore/blob/gh-pages/lite/vendor/LICENSE-MIT).
