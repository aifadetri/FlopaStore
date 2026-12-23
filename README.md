![FlopaStore — free apps for Flipper One](media/store.svg)

<p align="center">
  <strong><a href="https://aifadetri.github.io/FlopaStore/">Browse the store</a></strong>
  &nbsp; · &nbsp; <a href="https://github.com/aifadetri/FlopaStore/releases/latest/download/FlopaStore.fap.py">Download FlopaStore.fap.py</a>
  &nbsp; · &nbsp; <a href="https://github.com/aifadetri/FlopaStore/releases">Releases</a>
  &nbsp; · &nbsp; <a href="client/">Client source</a>
  &nbsp; · &nbsp; <a href="CONTRIBUTING.md">Publish an app</a>
  &nbsp; · &nbsp; <a href="CONTRIBUTING.md#host-a-compatible-store">Host a store</a>
</p>

**FlopaStore is a free community app store for FlipCTL.** Browse a live GitHub catalog on the 256 × 144 display, check what’s installed and choose which apps to update. Bring your own HTTPS catalog or use the included one. No account is required.

| Browse | Read release notes |
|:---:|:---:|
| ![Games on FlipCTL](website/screens/pgames.png) | ![Release notes](website/screens/pupdate.png) |

## Try an app in your browser

Open [Blackout](https://aifadetri.github.io/FlopaStore/apps/lights/) or [Dice Deck](https://aifadetri.github.io/FlopaStore/apps/dice/) and press **Try app**. Each listing has a direct link, controls, release notes and installation instructions. The embedded [FlopaLab](https://github.com/aifadetri/FlopaLab) preview launches the catalog's Python file in FlipCTL 24 on ARM64 Linux. The five buttons below the display follow the labels in the app.

Use desktop Chrome or Edge with WebAssembly JSPI. The first launch loads about 55 MiB. The session has no external network or persistent storage. [How it works and how to run it locally](preview/).

## Install the client

Download **[FlopaStore.fap.py](https://github.com/aifadetri/FlopaStore/releases/latest/download/FlopaStore.fap.py)**. You need FlipCTL and its [Python Runtime](https://github.com/flipperdevices/flipctl-apps/tree/dev/apps/python-runtime) with Python 3.11+ and the Slint bindings.

- **With flopaDrop** · On flopaNX 0.12 press **+ → X → Y**. Pair your browser on a trusted network, send the file as a **FlipCTL app** and leave the subfolder empty. Confirm on the device.
- **Manual install** · Copy the file to `~/Apps/Local/` inside the FlipCTL user home. From the flopaNX Linux host this is `/opt/flopa/home/user/Apps/Local/`.

Open **Apps → Local → FlopaStore**. Connect to the internet for new downloads. The list refreshes on launch and the last catalog stays available offline.

## Switch only

**Upgrading from 0.2.0?** Open **Updates → FlopaStore**, check for the new version and confirm the download. Close and reopen FlopaStore. No firmware update is needed.

On flopaNX with FlipCTL 24, open **FlopaStore → Browse → Switch only**. Starting with client 0.3.0, this section has its own catalog. Shared apps remain in the regular list. The [BT Check](apps/bt-check/) starter is bundled with the client and can be installed offline in **Apps → Test Tools**. It reads local controller visibility, software and hardware radio blocks, and the number of visible Bluetooth links. It does not pair with or scan for other devices.

[flopaSSH](https://aifadetri.github.io/FlopaStore/apps/flopassh/) opens temporary SSH and SFTP access on flopaNX 0.16. Install under **Apps → Network**, transfer an Ed25519 public key via flopaDrop and approve it on the Switch. Follow the [connection guide](apps/flopassh/) to verify both fingerprints.

[WiFi Lab NX](https://aifadetri.github.io/FlopaStore/apps/wifi-lab-nx/) installs under **Apps → Network**. Select a radio in **Link**, open **Hardware** and press **A** to save a local diagnostics report. See the [app guide](apps/wifi-lab-nx/) for optional tools and what the driver reports.

[Submit a Switch app](CONTRIBUTING.md#switch-only-apps) · [Browse Switch apps](https://aifadetri.github.io/FlopaStore/?platform=flopaNX#apps)

## On the shelf

| App and source | What it does |
|---|---|
| [flopaDrop](apps/flopadrop/) | Transfer files and Python apps between a browser and FlipCTL. [Modular source](https://github.com/aifadetri/flopaDrop/tree/v0.1.0) |
| [Pulse](apps/pulse/) | Watch CPU, RAM, storage and uptime on Linux. |
| [Focus](apps/focus/) | Set a countdown with Left and Right, pause with OK, reset with Up. |
| [Dice Deck](apps/dice/) | Roll up to six dice. Choose from D4 to D100. |
| [Blackout](apps/lights/) | Turn off all 16 lamps in a cross-toggle puzzle. |

<details>
<summary><strong>See the apps on FlipCTL</strong></summary>

| Pulse | Focus |
|:---:|:---:|
| ![System monitor](media/pPulse.png) | ![Countdown](media/pFocus.png) |
| **Dice Deck** | **Blackout** |
| ![Dice](media/pDiceDeck.png) | ![Toggle puzzle](media/pBlackout.png) |

</details>

## Controls

| Buttons | Action |
|---|---|
| Left / Right | Switch between **Browse**, **Library**, **Updates** and **Sources**. On a listing, page through the description and release notes |
| Up / Down | Select an app or source |
| OK · A on flopaNX | Open details, review the source, then confirm the download |
| Back · B on flopaNX | Cancel or return. From a list, close FlopaStore |

## Browse and update

Choose **Browse → Filter**. FlopaStore uses the [FlipCTL folder names](https://github.com/flipperdevices/flipctl-apps/blob/dev/apps.toml) under `~/Apps/`. **Games** contains Dice Deck and Blackout, **System** contains Pulse and Focus, and **Network** contains flopaDrop. A copy bundled with flopaNX stays in Local for its shortcut. Only populated categories appear.

| Choose a folder | Inspect an update | Play from the launcher |
|:---:|:---:|:---:|
| ![Categories](website/screens/pfolders.png) | ![Updates](website/screens/pupdates.png) | ![Native Games menu](website/screens/ppanel.png) |

**Get** installs an app. **Ready** means the file matches the catalog. **Local** protects an existing or modified file. Use **Library → Move** to confirm moving a managed older copy out of Local. Check the destination before proceeding. FlipCTL can assign a different working directory to an app when it moves. Only the script moves.

1. Choose **Updates → Check updates** to refresh the selected catalog and check the client. A client check also works directly from **Updates → FlopaStore**. Choose each external source in **Sources** to check its apps.
2. Select an **Update** entry. Use Left and Right for version notes. Confirm the download after reviewing the source. Updates require an unchanged installation made through the same catalog.
3. For the client, replace 0.1.0 once by copying the new file to `~/Apps/Local/FlopaStore.fap.py`. Starting with 0.2.0, use **Updates → FlopaStore**. Close and reopen the store after confirmation. No OS reboot is needed. The previous script is saved at `~/.config/flopastore/previous-client.py`.
4. The client always reads [store.json](store.json) from this project's GitHub repository, regardless of the active app source. It checks size, hash, Python syntax, name and version before replacing its file. The source must be trusted. The manifest and package share the same origin.

## Try another store

| Source manager | Play Shelf |
|:---:|:---:|
| ![Add and refresh sources](website/screens/psources.png) | ![Two games in a separate catalog](media/pplay.png) |

The [main catalog](catalog.json) and the [games-only Play Shelf](games.json) demonstrate two independent feeds served from this repository.

**From your phone** · Download [flopastore.txt](https://github.com/aifadetri/FlopaStore/releases/latest/download/flopastore.txt) and send it as a regular Inbox file using flopaDrop. In FlopaStore choose **Sources → Import from Inbox**. Check the URL with Left / Right and confirm. To use your own catalog, put its HTTPS URL on a single line in that file.

**From the panel** · Select **Sources → Add store URL**. The keyboard supplies `https://`. Enter a direct JSON path or a folder serving `catalog.json`, then choose **Add**. Choose a saved source to switch back. Up / Down on a saved custom source toggles the remove action. Press OK to confirm.

<details>
<summary>Keyboard and source confirmation</summary>

| Enter the URL | Inspect the address |
|:---:|:---:|
| ![Keyboard](website/screens/pkeyboard.png) | ![Source confirmation](media/ptrust.png) |

</details>

## Trust and compatibility

**Only install code you trust.** The app checks file size, SHA-256, Python syntax and the FlipCTL name before saving. A catalog operator controls both the package and its expected hash. These checks cannot establish whether the author is trustworthy. Installed Python apps run with the device user’s permissions. There is no automatic launch.

FlopaStore supports single-file FlipCTL Python apps up to 1 MiB. The client was tested with **FlipCTL build 24 on virtual ARM64 flopaNX 0.12 and 0.13 systems**. The screenshots are from these virtual systems. The update example uses a simulated older build and a local test catalog. Physical Switch and Flipper One testing is pending. This project is independent of Flipper Devices and Nintendo.

## Build and contribute

From a checkout with Python 3.11+ on Linux or macOS run

```sh
python3 build.py
python3 -m unittest discover -s tests -v
```

The build creates `dist/FlopaStore.fap.py`, the catalog, the update manifest and the static website. For interactive previews, [restore the runtime from the Pages branch](preview/#run-locally). Run `python3 preview/serve.py` and open [the preview](http://127.0.0.1:8734/).

### Submit an app

1. Fork the repo. Copy [Focus](apps/focus/) into a new folder under `apps/`. Give the script a unique filename and add your listing with a category and release notes.
2. Build and test. Include a short demo, tested FlipCTL build, permissions and distribution rights.
3. Submit the app folder in a pull request. Maintainers review it and regenerate the catalog. Keep the ID and filename on future submissions.

See [the full developer guide](CONTRIBUTING.md) for metadata, updates and third-party stores.

<p align="center">Made by <a href="https://github.com/aifadetri">@aifadetri</a> · Community project</p>
