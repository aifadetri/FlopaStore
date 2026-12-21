![FlopaStore — free apps for Flipper One](media/store.svg)

<p align="center">
  <strong><a href="https://github.com/aifadetri/FlopaStore/releases/latest/download/FlopaStore.fap.py">Download FlopaStore.fap.py</a></strong>
  &nbsp; · &nbsp; <a href="https://github.com/aifadetri/FlopaStore/releases">Releases</a>
  &nbsp; · &nbsp; <a href="client/">Client source</a>
  &nbsp; · &nbsp; <a href="CONTRIBUTING.md">Publish an app</a>
  &nbsp; · &nbsp; <a href="CONTRIBUTING.md#host-a-compatible-store">Host a store</a>
</p>

**FlopaStore is a free community app store for FlipCTL.** Browse a live GitHub catalog on the 256 × 144 display, check what’s installed and choose which apps to update. Bring your own HTTPS catalog or use the included one. No account is required.

| Browse | Review before installing |
|:---:|:---:|
| ![Browse five apps on FlipCTL](media/pbrowse.png) | ![Pulse listing and version](media/pdetail.png) |

## Install the client

Download **[FlopaStore.fap.py](https://github.com/aifadetri/FlopaStore/releases/latest/download/FlopaStore.fap.py)**. You need FlipCTL and its [Python Runtime](https://github.com/flipperdevices/flipctl-apps/tree/dev/apps/python-runtime) with Python 3.11+ and the Slint bindings.

- **With flopaDrop** · On flopaNX 0.12 press **+ → X → Y**. Pair your browser on a trusted network, send the file as a **FlipCTL app** and leave the subfolder empty. Confirm on the device.
- **Manual install** · Copy the file to `~/Apps/Local/` inside the FlipCTL user home. From the flopaNX Linux host this is `/opt/flopa/home/user/Apps/Local/`.

Open **Apps → Local → FlopaStore**. Connect to the internet for new downloads. The list refreshes on launch and the last catalog stays available offline.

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
| Left / Right | Switch between **Browse**, **Library** and **Sources** |
| Up / Down | Select an app or source |
| OK · A on flopaNX | Open details, review the source, then confirm the download |
| Back · B on flopaNX | Cancel or return. From a list, close FlopaStore |

**Get** installs a new app. **Ready** means the local file matches the catalog. **Update** is available for a newer version managed by the same source. **Local** protects an existing or modified file. Your Library shows matching apps and available updates for the selected source. Launch installed apps yourself from **Apps → Local**.

| Library in FlopaStore | Installed apps in FlipCTL |
|:---:|:---:|
| ![The active store library](media/library.png) | ![FlipCTL showing the local app menu](media/local.png) |

## Try another store

| Source manager | Play Shelf |
|:---:|:---:|
| ![Add and refresh sources](media/psources.png) | ![Two games in a separate catalog](media/pplay.png) |

The [main catalog](catalog.json) and the [games-only Play Shelf](games.json) demonstrate two independent feeds served from this repository.

**From your phone** · Download [flopastore.txt](https://github.com/aifadetri/FlopaStore/releases/latest/download/flopastore.txt) and send it as a regular Inbox file using flopaDrop. In FlopaStore choose **Sources → Import from Inbox**. Check the URL with Left / Right and confirm. To use your own catalog, put its HTTPS URL on a single line in that file.

**From the panel** · Select **Sources → Add store URL**. The keyboard supplies `https://`. Enter a direct JSON path or a folder serving `catalog.json`, then choose **Add**. Choose a saved source to switch back. Up / Down on a saved custom source toggles the remove action. Press OK to confirm.

<details>
<summary>Keyboard and source confirmation</summary>

| Enter the URL | Inspect the address |
|:---:|:---:|
| ![Keyboard](media/pkeyboard.png) | ![Source confirmation](media/ptrust.png) |

</details>

## Trust and compatibility

**Only install code you trust.** The app checks file size, SHA-256, Python syntax and the FlipCTL name before saving. A catalog operator controls both the package and its expected hash. These checks cannot establish whether the author is trustworthy. Installed Python apps run with the device user’s permissions. There is no automatic launch.

The first release supports single-file FlipCTL Python apps up to 1 MiB. It was tested on **FlipCTL build 24 in an ARM64 flopaNX 0.12 virtual machine**. The screenshots are from that test system. Physical Switch and Flipper One testing is pending. This project is independent of Flipper Devices and Nintendo.

## Build and contribute

From a checkout with Python 3.11+ on Linux or macOS run

```sh
python3 build.py
python3 -m unittest discover -s tests -v
```

The build produces `dist/FlopaStore.fap.py` and refreshes the two JSON indexes from [apps/](apps/). The [contribution guide](CONTRIBUTING.md) covers app metadata, versioning and hosting a compatible store.

<p align="center">Made by <a href="https://github.com/aifadetri">@aifadetri</a> · Community project</p>
