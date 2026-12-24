# YUMI Py (Your Universal Multiboot Installer)

**YUMI** is a free, open-source multiboot USB creator that lets you put multiple operating systems and tools on one bootable USB drive. Add Linux distributions, Windows installers, antivirus utilities and recovery tools, then choose what to boot from a single menu supporting both UEFI and BIOS systems.

**YUMI Py** is the cross-platform edition, built with Python to run natively on Windows and Linux. It lets you add, update, remove and manage multiple ISO files on the same USB drive, with tools for downloading, testing and maintaining your multiboot setup.

Developed by **[PendriveLinux](https://pendrivelinux.com/)**, YUMI is part of a family of bootable USB tools. Visit the [PendriveLinux YUMI project page](https://pendrivelinux.com/yumi-multiboot-usb-creator/) for project background and related tools.

**Download YUMI Py and read the user guide: [yumiusb.com/yumi_py](https://yumiusb.com/yumi_py/)**

<img src="https://yumiusb.com/wp-content/uploads/YUMI-Python.webp" alt="YUMI Py main window with a USB drive selected and the Create, Add Multiple, Auto Download, Installed and Drive Tools tabs" width="560">

## Features

- Add, update and remove ISOs on one drive, singly or several at once
- Download supported ISOs from inside the app, or queue current releases with Auto Download
- Persistence for supported Linux distributions
- Test boot the drive, or an installed ISO, in a virtual machine without restarting
- Drive Tools: back up, write images, clone and wipe drives
- LAN Share: serve your ISOs to other devices on your network
- Install [PendriveLinux OS](https://pendrivelinux.com/os/) alongside your other tools, and run YUMI from it
- Drive safety: disks with an operating system are hidden, and erasing one requires typing ERASE

## Screenshots

| Add several ISOs at once | Auto Download |
|---|---|
| <img src="https://yumiusb.com/wp-content/uploads/Yumi_py-add-multiple-iso.webp" alt="YUMI Py Add Multiple tab with several ISO files queued" width="380"> | <img src="https://yumiusb.com/wp-content/uploads/yumi-py-auto-download-tab.webp" alt="YUMI Py Auto Download tab with distributions queued to download" width="380"> |
| **Installed: remove, test boot or install to a VM** | **LAN Share** |
| <img src="https://yumiusb.com/wp-content/uploads/YUMI-Python-Remove-Installed.webp" alt="YUMI Py Installed tab with Remove, Run in QEMU and Install to VM" width="380"> | <img src="https://yumiusb.com/wp-content/uploads/YUMI-Py-LAN-Share.webp" alt="YUMI Py LAN Share tab serving ISO files to other devices on the network" width="380"> |

<img src="https://yumiusb.com/wp-content/uploads/YUMI-Py-Boot-menu.webp" alt="The YUMI Py boot menu" width="560">

## Download

Get the latest YUMI Py for Windows and Linux, with its checksums, from the [download section](https://yumiusb.com/yumi_py/#download-yumi).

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

**On GitHub:** `.github/workflows/build.yml` runs the same scripts on every change to `main`, on every `v*` tag, and from **Actions > build > Run workflow**. Get the builds from the run's **Artifacts**: the **release** artifact holds all three with a `SHA256SUMS` file, ready to upload to yumiusb.com.

## Bug reports and feedback

This repository doesn't take issues or pull requests. For bug reports and feedback, please use the [official YUMI Py page](https://yumiusb.com/yumi_py/). More from YUMI at [yumiusb.com](https://yumiusb.com/).

## Credits and license

YUMI is licensed under the GNU GPL v2 (see `license.txt` and `YUMI-Copying.txt`). It uses the official, unmodified [Ventoy](https://github.com/ventoy/Ventoy) boot engine. Third-party components and their licenses are listed in `THIRD_PARTY_NOTICES.txt`.

Release notes: [CHANGELOG.md](CHANGELOG.md)
