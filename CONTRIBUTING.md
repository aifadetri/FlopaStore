[← FlopaStore](README.md)

# Publish a Python app

1. Fork the repository. Create a folder such as `apps/stopwatch/` with one self-contained `.fap.py` file and an `app.json`. Use the [Focus folder](apps/focus/) as a starting point.
2. Use a unique lowercase folder ID with letters, digits and hyphens. The package filename must be unique across the store. Stick to ASCII letters, numbers, underscores and hyphens before the `.fap.py` extension.
3. Set the same display name in the script and in the listing. Increase its three-part version for every update. Keep the ID and filename stable.
4. Run the build and tests, then commit the app folder and the refreshed indexes. Open a pull request with a short demo, tested FlipCTL version, required hardware, network access, file paths and distribution rights.

```sh
python3 build.py
python3 -m unittest discover -s tests -v
git add apps/stopwatch packages catalog.json games.json
```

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
  "category": "Tools",
  "description": "Time laps on the panel.",
  "author": "example",
  "icon": "focus",
  "order": 10
}
```

Commit the generated packages with the indexes. Keep older package folders available so a cached catalog can still fetch the exact version it lists. The builder computes the package path, byte count and SHA-256 from the actual file. Use `box` as a generic icon or choose an existing key from [icons.py](client/icons.py). Listings use printable ASCII for the panel font. The current package limit is 1 MiB. The optional Play Shelf index includes apps with category `Play`.

## Host a compatible store

Copy the [catalog](catalog.json) and corresponding app files onto a direct HTTPS host, preserving their relative paths. For GitHub use the raw content URL for your branch. You can also fork this repository, edit the app folders, adjust the catalog name in [build.py](build.py) and run the build.

- Serve a JSON object with `format` set to `flopastore-v1`, a `name` and an `apps` array. The [two-app feed](games.json) is a working small example.
- Use direct HTTPS on port 443. Package links are relative to the index folder. Cross-host paths, absolute URLs, redirects, query strings and parent traversal are rejected. No API credentials are required.
- The limit is 256 listings per feed and 256 KiB for the JSON. The app ID, filename, version and source URL determine which installed packages can be updated.
- Users can enter the full JSON URL, or a folder URL for `catalog.json`. To distribute a new source, share a text file named `flopastore.txt` containing the HTTPS address on one line. The user must confirm the new source on the panel.

## Local data

Settings live in `~/.config/flopastore/sources.json`. The client also keeps a per-source catalog cache and an `installed.json` record of installations. Removing a source leaves its installed apps on the device. Changing or renaming an installed file may prevent automatic recognition.

Only submit code you have permission to share. Include license texts and attribution for dependencies. The copy of flopaDrop 0.1.0 includes the MIT notice for Project Nayuki's QR encoder. Its [modular source](https://github.com/aifadetri/flopaDrop/tree/v0.1.0) is maintained separately.
