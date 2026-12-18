# facex

> Extract factory watch faces out of Xiaomi wearable firmware as **install-ready `.bin` files**, byte for byte.

[中文](README.md) · **[:globe_with_meridians: Live demo](https://dian-sen.github.io/facex/) · short link [is.gd/JqknZl](https://is.gd/JqknZl)** · [Format notes](docs/format.md) · [FAQ](docs/faq.md) · [Changelog](CHANGELOG.md)

![python](https://img.shields.io/badge/python-3.8%2B-3776ab) ![deps](https://img.shields.io/badge/dependencies-none-success) ![license](https://img.shields.io/badge/license-MIT-blue)

---

## The problem

Xiaomi band / watch firmware packs every factory watch face inside a Vela romfs called
`vela_resource.bin`. Most tools either dump PNGs (you can look, not install) or install without
being able to extract.

facex does one thing: pulls `/watchface/<id>/resource.bin` out **verbatim**. No re-encoding,
no repacking. The exported file is `sha256`-identical to the one inside the firmware,
which is exactly what installers expect.

## Features

- **Three firmware shapes**: official zip packages, bare `vela_resource.bin`, and bare yaffs2 images (Band 8 era)
- **Preview rendered alongside**: each face ships its own preview PNG, paired with the `.bin`
- **Rename in place**: file name defaults to the face name; `--rename` rewrites the 60-byte name field too
- **ID rewriting**: `--reid` / `--reid-base` so sideloaded faces coexist with the built-in ones
- **Pre-flight check**: `verify` mirrors what installers actually enforce; `--deep` walks the section tables
- **Zero dependencies**: the CLI is pure stdlib; the web UI is a single offline HTML file

## Quick start

```bash
git clone https://github.com/dian-sen/facex.git
cd facex

python3 facex.py list   firmware.bin              # list every face inside
python3 facex.py extract firmware.bin -o out      # export all (.bin + preview + zip)
python3 facex.py extract firmware.bin -o out --contains Sunrise --rename MyFace
```

Output:

```
out/
├── 表盘包_8个_2026-12-18.zip    # each face as name.bin + name.png
├── 光隙.bin
├── 光隙.png
└── faces.json                    # id / name / size / sha256 / verify result
```

### Web UI (online)

| | |
|---|---|
| Full URL | **https://dian-sen.github.io/facex/** |
| Short link | **https://is.gd/JqknZl** |

[![Scan to open the live demo](docs/qr-online.svg)](https://dian-sen.github.io/facex/)

Scan with a phone to open it directly (`docs/qr-online.png` is the bitmap version).

Open the URL above in a browser and drop a firmware in. Nothing to install.

### Web UI (offline, single file)

Open `facex-web.html` and drop a firmware in: cards with previews, tick the ones you want,
export. Everything runs in browser memory, nothing is uploaded.

```bash
python3 serve.py 8777     # optional: serve locally for a phone on the same LAN
```

## Supported inputs

| Firmware shape | Handling | Verified on |
|---|---|---|
| Official zip with `vela_resource.bin` | unzip → parse Vela romfs | Band 11 `q66cn`, Band 10 Pro `p67cn` |
| Bare `vela_resource.bin` | parse romfs directly | — |
| Bare yaffs2 image | carve on `5A A5 34 12`, size inferred from section tables | Band 8 `m66gl` |
| Zepp OS project package | exported as-is, id/name read from `app.json` | Band 7 era |

## Verified

| Firmware | Faces | Byte-identical to firmware | Deep check |
|---|---|---|---|
| Band 11 `q66cn` fw4.100.179 (66.7 MB) | 8 | 8/8 | 8/8 |
| Band 10 Pro `p67cn` fw4.103.053 (111.8 MB) | 17 | 17/17 | 17/17 |
| Band 8 `m66gl` fw2.1.8 (48.4 MB, bare yaffs2) | 7 | 7/7 | 7/7 |

The web UI and the CLI carve identical bytes (sha256 compared).

## CLI

| Command | Purpose |
|---|---|
| `list <fw>` | list all faces, `--json` for machine output |
| `extract <fw> -o <dir>` | export (see options below) |
| `inspect <face.bin>` | header dump + layout detection |
| `verify <face.bin> [--deep]` | installer-equivalent pre-flight check |
| `preview <face.bin> -o p.png` | dump just the embedded preview |

### `extract` options

| Option | Effect |
|---|---|
| `--id 12 34` | select by face ID |
| `--index 0-2,5` | select by `list` index |
| `--contains kw` | name / ID substring |
| `--rename name` | rewrite the face name (60-byte field at 0x68) |
| `--reid 900000001` | rewrite the ID so it does not replace a built-in face |
| `--reid-base 900000001` | batch, skipping IDs already used in the firmware |
| `--no-preview` | `.bin` only |
| `--deep` | deep check over section tables |
| `--manifest` | include `faces.json` in the zip |

### Output rules

| Selection | Result |
|---|---|
| one face, preview on (default) | `表盘包_1个_DATE.zip` with `name.bin` + `name.png` |
| one face, `--no-preview` | a single `name.bin`, no zip |
| several faces | `表盘包_N个_DATE.zip`, each face as `name.bin` + `name.png` |

Duplicate names get `(2)`, `(3)`…; nameless faces fall back to their ID.

## Installing

| Tool | Platform | Notes |
|---|---|---|
| [minstall](https://github.com/HyperionD/minstall) | Linux / Android | Rust, SPP/RFCOMM ch5 + authkey |
| [miband-hack](https://github.com/ptrinh/miband-hack) | browser | Web Serial / Web Bluetooth, nothing to install |
| [openmemeband](https://github.com/TouchTechClub/openmemeband) | Android | Kotlin, best protocol docs |
| AstroBox | multi | Device → Watch faces → `+` → local `.bin` |

> `miband-hack`'s own structural check refuses multi-style faces (`0x1C > 4`). That is a
> limitation of that installer, not a broken file — use minstall or AstroBox instead.

## Firmware sources

- [AstralSightStudios/MiWearFirmwareArchives](https://github.com/AstralSightStudios/MiWearFirmwareArchives)
- [hrk666666/firmware-archives-public](https://github.com/hrk666666/firmware-archives-public) (mirror)

## Development

```
facex.py                     CLI (pure stdlib)
facex-core.js                the same format logic for the web UI
_web_template.html           web UI template
build.py                     inline core into template -> facex-web.html
serve.py                     local static server
test_facex.py                Python regression tests (synthetic fixtures)
test/test-core.mjs           JS core tests (naming / CRC32 / zip / PNG)
docs/format.md               binary format notes
docs/faq.md                  FAQ
```

```bash
python3 test_facex.py        # Python side
node test/test-core.mjs      # JS side
python3 build.py             # rebuild facex-web.html
```

Neither suite needs real firmware; synthetic fixtures cover everything.

## Credits

Format findings were cross-checked against: band10-toolkit, openmemeband, miband-hack,
band11-lab, and miband11-watchface-maker (see [docs/format.md](docs/format.md) §6).

## License

MIT. Not affiliated with Xiaomi. Firmware and watch-face artwork remain the property of
their owners; this tool only parses files locally.