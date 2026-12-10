# YUMI Py

**YUMI (Your Universal Multiboot Installer)** is a free multiboot USB creator from [PendriveLinux](https://pendrivelinux.com). YUMI Py is the cross-platform version: one Python codebase that runs natively on Windows and Linux.

Put many Linux distributions, Windows installers, antivirus and rescue tools on one USB drive, then pick what to boot from a single menu (UEFI and BIOS).

**Official page and downloads:** [pendrivelinux.com/yumi-multiboot-usb-creator](https://pendrivelinux.com/yumi-multiboot-usb-creator/) · [yumiusb.com](https://yumiusb.com)

## Features

- Add, update and remove ISOs on one drive, singly or several at once
- Download supported ISOs from inside the app
- Persistence for supported Linux distributions
- Install [PendriveLinux OS](https://pendrivelinux.com/os/) alongside your other tools
- Drive safety: disks with an operating system are hidden, and erasing one requires typing ERASE
- Works when run from [PendriveLinux OS](https://pendrivelinux.com/os/) booted from the YUMI drive itself

## Repository layout

| Path | What it is |
|---|---|
| `yumi_gui.py` | The app (UI) |
| `yumi_engine/` | Non-UI code; keep it next to `yumi_gui.py` |
| `yumi_lan_share.py`, `yumi_dragdrop.py`, `iso_resolver.py` | LAN Share, drag and drop, ISO download sources |
| `distros.json`, `iso_sources.json` | Distribution list and download sources |
| `YUMI4Windows/` | Windows tools and files copied to the drive |
| `YUMI4Linux/YUMIFILES/` | Boot menu theme and files copied to the drive |
| `make-boot-stub.sh`, `plx-ventoy-firstboot*` | PendriveLinux OS boot stub and first-boot service |
| `build-*.bat`, `build-*.sh` | Build scripts |

## Running from source

Requires Python 3 with Tkinter. The build scripts list and install the other packages YUMI uses.

```
python3 yumi_gui.py      # Linux
py yumi_gui.py           # Windows
```

YUMI writes to disks, so it needs administrator (Windows) or root (Linux) rights.

## Building

- **Windows:** `build-onefile.bat` (single .exe) or `build-standalone.bat` (folder)
- **Linux:** `build-onefile.sh`, or `build-manylinux2014.sh` for the legacy build that runs on older distributions

Ventoy is downloaded at build time by `fetch_ventoy.py`, so it is not stored in this repository.

## Bug reports and feedback

This repository doesn't take issues or pull requests. For bug reports and feedback, please use the [official page](https://pendrivelinux.com/yumi-multiboot-usb-creator/).

## Credits and license

YUMI is licensed under the GNU GPL v2 (see `license.txt` and `YUMI-Copying.txt`). It uses the official, unmodified [Ventoy](https://github.com/ventoy/Ventoy) boot engine. Third-party components and their licenses are listed in `THIRD_PARTY_NOTICES.txt`.

Release notes: [CHANGELOG.md](CHANGELOG.md)
