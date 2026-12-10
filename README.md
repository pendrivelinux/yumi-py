# YUMI Py

Multiboot USB creator from [PendriveLinux](https://pendrivelinux.com) / [yumiusb.com](https://yumiusb.com), for Windows and Linux.

- `yumi_gui.py`: the app (UI)
- `yumi_engine/`: non-UI code; keep it next to `yumi_gui.py`
- `YUMI4Windows/`, `YUMI4Linux/`: files the app copies to the drive, plus Windows tools
- `build-onefile.bat` / `build-standalone.bat`: Windows builds
- `build-onefile.sh` / `build-manylinux2014.sh`: Linux builds

Ventoy is downloaded at build time by `fetch_ventoy.py`, so its archives are not kept in the repo.

See `CHANGELOG.md` for release notes and `license.txt`, `YUMI-Copying.txt` and `THIRD_PARTY_NOTICES.txt` for licensing.
