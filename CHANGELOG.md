# YUMI Py changelog

## 1.1.18
- Windows-on-VHD: official Windows 10 and 11 ISOs and customized Windows builds now install from one "Windows 10 and 11 from VHD" entry. When an ISO has several editions, YUMI uses Pro.
- The first start finishes setting up Windows and restarts once. Pick the VHD again from the YUMI menu and it opens at the desktop, signed in to a local Admin account.
- The VHD is set up to run from USB and stay small: portable mode, no hibernation, a fixed-size page file, no recovery image, and compressed Windows files.
- DISM's progress shows on the progress bar instead of filling the log.

## 1.1.17
- Windows-on-VHD: the ISO is mounted by Windows itself (no unpacking to a temp folder), and DISM applies the image straight from it: faster, and needs much less free space. A .zip holding the ISO still works; for a .7z or .rar, extract the .iso first. Needs Windows 8 or later.
- Debian-style persistence gets the same size slider as Ubuntu (it was fixed at 8, 16 or 32 GB), and is created at exactly the size you pick on Windows too, using mke2fs from e2fsprogs 1.47.4.
- Persistence files stay mountable by older live distros (kernels before 5.15), on Windows and Linux.
- Removed the bundled 7-Zip (from 2010), wimlib and the 8/16/32 GB persistence images, which YUMI no longer needs.

## 1.1.16
- Installed tab: sort by name, category or newest, and search by name or folder.
- Errors YUMI carries on from (a drive unplugged mid-scan, a busy file) are now noted in `errors.log` in YUMI's settings folder, and the latest ones are included in Copy diagnostics.
- Linux builds no longer print a "pkg_resources is deprecated" warning when YUMI starts.
- Eject (Windows) works like "Safely Remove Hardware": it now also works for USB drives Windows shows as "Local Disk", pauses YUMI's own drive checks while ejecting, and says what's blocking it (for example a File Explorer window) when Windows refuses.
- Fixed (Linux): links in YUMI didn't open in the built app. The browser now runs as you (not root, also when YUMI was started with pkexec) and without YUMI's bundled libraries.
- Fixed (Windows): reinstalling PendriveLinux OS over an existing OS partition could fail with "WriteFile failed: Incorrect function". YUMI now waits for Windows to pick up the new partition, and if Windows still refuses the write, tells you to unplug and replug the drive.
- Faster Windows builds: the non-UI code moved into the `yumi_engine` folder (keep it next to `yumi_gui.py`), and the build compiles only the parts of Pillow YUMI uses.

## 1.1.15
- Disks holding Windows, Linux or macOS, and the disk the computer is running from, are hidden from the drive list. Put an `ALLOWERASE` file on a disk to list it anyway.
- All disks are listed on Linux, including NVMe drives in USB enclosures.
- Erasing a disk that holds an operating system, or isn't a removable USB drive, needs ERASE typed to confirm.
- Copies are flushed to the drive as they go, so the speed shown is real and the final "flushing" step is quick.
- More reliable drag and drop on Linux.
- Windows-on-VHD: finds the Windows image wherever it is, opens archives that hold the ISO, and supports split images. Windows X-Lite and Phoenix LiteOS files are recognized by name, including .7z / .zip / .rar.
- Windows: the VHD being installed, and Windows disks during heavy disk activity, no longer appear in the drive list.

## 1.1.14
- Fixed (Windows): after Prepare, YUMI could write to the wrong partition; a blank drive made every drive look unformatted; a CD/DVD drive could be mistaken for Disk 0.
- YUMI checks the drive is still the one you picked before every write, and stops if it was swapped or reformatted.
- Before erasing, YUMI names any installed system or encryption it finds on the drive.
- New "Get started" steps on the Create tab for a drive that isn't set up yet.
- Erase warnings name the whole disk and its partitions; Remove names only the volume it touches.
- Drag and drop ISO, IMG and VHD(x) files onto the Create or Add Multiple tab.
- Checks for a new version at startup (can be turned off in About).
- Fixed: unknown ISOs were detected as a Windows 11 installer. Alpine Linux added.
- Installed.txt is rebuilt from what's actually on the drive; an interrupted copy never looks installed.

## 1.1.13
- One task at a time: the drive picker and drive-changing buttons are locked while a job runs.
- Prepared drives get a YUMIDRV lock file that blocks Prepare and Wipe until it's deleted.
- Status chip next to the drive picker, elapsed time and plain-words progress, and a result card with next steps.
- Fixed: the mouse wheel didn't scroll several lists.
- Linux builds: the two build scripts no longer share a cache.

## 1.1.12
- Prepare and Update open one dialog: filesystem, reserved space (with a live preview), Secure Boot and the safety snapshot.
- Fixed: no way to change Secure Boot on an up-to-date drive.

## 1.1.11
- Settings and logs live in your user folder; portable mode supported.
- Drive Tools (was Backup/Restore): save a copy, write an image, copy to another drive, test boot.
- Rewritten Write image for Windows and Linux.
- Install PendriveLinux OS to the drive, with a choice of which menu boots first.
- Tabs appear only when the selected drive can use them.
- Protection against erasing the drive YUMI runs from. Build scripts fetch the latest Ventoy.

## 1.1.10
- Ventoy 1.1.18, using Ventoy's own release files.
- LAN Share QR codes for phones and tablets.
- Third-party license notices in About.

## 1.0.1 – 1.0.9
- Auto Download, Backup/Restore/Clone, QEMU test boot with persistence and VM disks, LAN Share boot from a browser, Light/Dark themes, automatic selection of a YUMI drive at startup, and Windows detection fixes for ext4 drives.
