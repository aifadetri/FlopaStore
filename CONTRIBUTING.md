[← FlopaStore](README.md)

# Publish a Python app

1. Fork the repository. Create a folder such as `apps/stopwatch/` with one self-contained `.fap.py` file and an `app.json`. Use the [Focus folder](apps/focus/) as a starting point.
2. Use a unique lowercase folder ID with letters, digits and hyphens. The package filename must be unique across the store. Stick to ASCII letters, numbers, underscores and hyphens before the `.fap.py` extension.
3. Set the same display name in the script and in the listing. Increase its three-part version for every update. Keep the ID and filename stable.
4. Pick one of the case-sensitive FlipCTL folders below. Write a short description of the app and separate release notes about what changed in this version. Set a license and include the distribution notices.
5. Run the build and tests with Python 3.11+. Open the local site, search for your entry, install on a test system and verify its launcher folder. Test upgrades from the previous release if applicable.
6. Commit your app folder only. [Open a pull request](https://github.com/aifadetri/FlopaStore/compare) with a short demo, tested FlipCTL version, required hardware, network access, file paths and distribution rights. Keep generated packages and catalogs out of the submission. A maintainer will review and publish them.

```sh
python3 build.py
python3 -m unittest discover -s tests -v
git add apps/stopwatch/
python3 -m http.server 8734 --bind 127.0.0.1 --directory dist/site
```

Preview at [127.0.0.1:8734](http://127.0.0.1:8734/). The installed client uses the public GitHub catalog. A local web preview does not publish an app.

### Switch-only apps

For an app that depends on Nintendo Switch hardware running flopaNX, add `"platform": "flopaNX"` to [app.json](apps/bt-check/app.json). Keep a normal category such as `Test Tools` to choose its launcher folder. Omit the platform field for a shared app. Unknown platform names fail the build.

Switch packages appear under **Browse → Switch only** in the default FlopaStore catalog on flopaNX with FlipCTL 24. The site gives these listings a dedicated section and a still image in place of the interactive preview. Include a screenshot and a list of required hardware with the pull request. Handle missing hardware in the script as users can sideload files manually. See [BT Check](apps/bt-check/BTCheck.fap.py) for an example.

The generated `flopanx.json` contains both shared and Switch apps and uses a separate format. Older clients and standard FlipCTL installations continue to use `catalog.json`. The client checks two flopaNX session sockets for compatibility. These checks guide installation and do not authenticate the device.

### Folder mapping

| Category | Examples |
| --- | --- |
| Games | Games and puzzles |
| Network | File transfers and network clients |
| System | System status, timers and utilities |
| Media | Audio, video and images |
| Test Tools | Hardware tests |
| USB | USB device tools |
| SDR | Radio applications |

Folder names match [the upstream catalog](https://github.com/flipperdevices/flipctl-apps/blob/dev/apps.toml). For example, a Games app installs in `~/Apps/Games/`. For older feeds the client maps Play to Games, Files to Network and Tools to System. Unknown categories in third-party feeds fall back to Local.

The client refreshes the selected feed when it starts. Once a change is merged to main and the raw GitHub files have propagated, users can refresh without updating FlopaStore. GitHub may briefly serve an older file. A checksum mismatch stops installation. Wait and refresh the catalog.

## Package metadata

```python
# /// flipctl
# name = "Stopwatch"
# ///
import flipctl
```

```json
{
  "name": "Stopwatch",
  "version": "1.0.0",
  "category": "System",
  "notes": "First release with a lap counter and a reset button.",
  "description": "Time laps on the panel.",
  "author": "example",
  "icon": "focus",
  "order": 10
}
```

Use at most 26 characters for the display name, 32 for the author, 160 for the description and 512 for the current release notes. Write notes for the person deciding whether to update. The listing must match the name in the script. Use a three-number version such as `1.0.1`. Change the version for every code change. Avoid changing folders because FlipCTL keys working directories by path.

## Maintainer checklist

Review the code and package permissions before running submitted scripts. Validate the license, filename, category, notes and version increase. Run the build and tests above in the reviewed checkout. For a new store release bump `VERSION` and update `RELEASE_NOTES` in `client/core.py` before building. Verify that `store.json` matches the built client and test an upgrade in a disposable guest. Commit the generated packages with `catalog.json`, `flopanx.json`, `games.json` and `store.json`. Publish the contents of a freshly built `dist/site/` to the root of the `gh-pages` branch, preserving existing content-addressed package folders. Check the [live site](https://aifadetri.github.io/FlopaStore/) and compare the download against `dist/SHA256SUMS`. The client checks its own release through a fixed first-party URL, independently of third-party catalogs.

Keep older package folders available so a cached catalog can still fetch the exact version it lists. The builder computes the package path, byte count and SHA-256 from the actual file. Use `box` as a generic icon or choose an existing key from [icons.py](client/icons.py). Listings use printable ASCII for the panel font. The current package limit is 1 MiB. The optional Play Shelf index includes apps with category `Games`.

## Host a compatible store

Copy the [catalog](catalog.json) and corresponding app files onto a direct HTTPS host, preserving their relative paths. For GitHub use the raw content URL for your branch. You can also fork this repository, edit the app folders, adjust the catalog name in [build.py](build.py) and run the build.

- Serve a JSON object with `format` set to `flopastore-v1`, a `name` and an `apps` array. The [two-app feed](games.json) is a working small example.
- Use direct HTTPS on port 443. Package links are relative to the index folder. Cross-host paths, absolute URLs, redirects, query strings and parent traversal are rejected. No API credentials are required.
- The limit is 256 listings per feed and 256 KiB for the JSON. The app ID, filename, version and source URL determine which installed packages can be updated.
- Users can enter the full JSON URL, or a folder URL for `catalog.json`. To distribute a new source, share a text file named `flopastore.txt` containing the HTTPS address on one line. The user must confirm the new source on the panel.

## Local data

Settings live in `~/.config/flopastore/sources.json`. The client also keeps a per-source catalog cache and an `installed.json` record of installations. Removing a source leaves its installed apps on the device. Changing or renaming an installed file may prevent automatic recognition.

Only submit code you have permission to share. Include license texts and attribution for dependencies. The copy of flopaDrop 0.1.0 includes the MIT notice for Project Nayuki's QR encoder. Its [modular source](https://github.com/aifadetri/flopaDrop/tree/v0.1.0) is maintained separately.
