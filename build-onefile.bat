@echo off
setlocal enabledelayedexpansion
title YUMI GUI — Nuitka Windows Build Script

set "SCRIPT_DIR=%~dp0"
set "SOURCE=%SCRIPT_DIR%yumi_gui.py"

if not exist "%SOURCE%" (
    echo ERROR: yumi_gui.py not found in %SCRIPT_DIR%
    pause
    exit /b 1
)
:: !SCRIPT_DIR! (delayed expansion) so parens in the folder path can't break the block.
if not exist "!SCRIPT_DIR!yumi_engine\__init__.py" (
    echo ERROR: the yumi_engine folder is missing - it holds most of YUMI's code
    echo and must sit next to yumi_gui.py.
    pause
    exit /b 1
)

:: ── Add build folder to Defender exclusions ──────────────────────────────────
:: Defender sometimes briefly locks the output exe while Nuitka is embedding
:: icon/version resources, causing a harmless retry. Adding an exclusion for
:: the script directory prevents the lock. Silently ignored if Defender isn't
:: running or the user lacks permission.
PowerShell -Command "Add-MpPreference -ExclusionPath '%SCRIPT_DIR%' -ErrorAction SilentlyContinue" >nul 2>nul

:: ── Verify Python 3.12 ─────────────────────────────────────────────────────────
py -3.12 -c "import sys" >nul 2>nul
if %errorlevel% neq 0 (
    echo ERROR: Python 3.12 not found. Install it and try again.
    pause
    exit /b 1
)

:: ── Read APP_VERSION out of yumi_gui.py (single source of truth) ─────────────
:: so the exe's filename can never drift out of sync with the version the
:: running app reports in its title bar / About panel.
:: (Written out to a small temp .py file rather than a `py -c "..."` one-liner
:: because cmd.exe's own quote-counting parser -- which knows nothing about
:: Python string syntax -- gets confused by the nested quotes a one-liner
:: like that needs.)
set "VERPY=%TEMP%\_yumi_ver_%RANDOM%.py"
(
echo import sys
echo lines = [l for l in open(sys.argv[1], encoding='utf-8'^) if l.strip(^).startswith('APP_VERSION'^)]
echo ver = lines[0].split(chr(34^)^)[1] if lines else ''
echo print(ver^)
) > "%VERPY%"
set "APP_VER="
for /f "usebackq delims=" %%V in (`py -3.12 "%VERPY%" "%SOURCE%"`) do set "APP_VER=%%V"
del "%VERPY%" >nul 2>nul
if "!APP_VER!"=="" (
    echo ERROR: could not read APP_VERSION from %SOURCE%
    pause
    exit /b 1
)
echo Detected APP_VERSION: !APP_VER!
set "OUTPUT_EXE=yumi_py-!APP_VER!.exe"

:: ── Install/upgrade Nuitka silently ──────────────────────────────────────────
:: certifi is installed here (pip install) for the same reason it's in the
:: Linux builder scripts: _https_context() in yumi_gui.py prefers certifi's
:: CA bundle over the OS trust store. Without it, "Check for Updates" falls
:: back to Windows' own trust store, which on an unpatched/locked-down
:: Windows 10 box can be missing current roots and fail TLS verification
:: with a misleading generic "no internet connection" error rather than a
:: clear TLS failure. certifi sidesteps that dependency on the local
:: machine's cert store entirely.
:: NOTE: no --include-package-data=certifi flag needed below - Nuitka detects
:: the certifi.where() call in yumi_gui.py and bundles cacert.pem on its own.
:: Adding the flag too just bundles the same file twice, which Nuitka ignores
:: but warns about ("Duplicate data file 'certifi\cacert.pem' ... ignored").
:: pillow powers the custom Ventoy boot-theme image picker (Settings ->
:: Customize Ventoy Boot Menu). It's imported in a guarded try/except in
:: yumi_gui.py so a build missing it still runs - the picker just disables
:: itself - but ship it so the feature actually works in packaged builds.
py -3.12 -m pip install --quiet --upgrade nuitka ordered-set zstandard certifi pillow >nul 2>nul
:: websockify + segno in one pip call (each pip call is a network round trip
:: on every build). zstandard is already installed by the line above.
py -3.12 -m pip install --quiet --upgrade --no-deps websockify segno >nul 2>nul
:: --no-deps matters here: plain "pip install websockify" also pulls in
:: numpy, cryptography, redis, requests, cffi, etc. as declared
:: dependencies, even though yumi_lan_share.py never uses any of them
:: (numpy speeds up an optional code path inside websockify itself; the
:: rest are only used by websockify auth/token plugins this app never
:: touches). numpy alone is ~70MB unpacked - see the --nofollow-import-to
:: exclusions below for the second half of this fix.
:: segno = pure-Python QR code generator (BSD, no dependencies) for the LAN Share
:: "Phone access" QR codes. zstandard = unpacks .img.zst OS images for the
:: Windows "Install OS Image" feature.

:: ── Check tkinter ─────────────────────────────────────────────────────────────
py -3.12 -c "import tkinter" >nul 2>nul
if %errorlevel% neq 0 (
    echo ERROR: tkinter missing from this Python installation.
    pause
    exit /b 1
)

:: ── Assemble data file flags ──────────────────────────────────────────────────
:: All existence checks use single-line if (no parenthetical block) so that
:: parens in %SCRIPT_DIR% (e.g. "Downloads\yumi-py (1)\") never prematurely
:: close a block. Inside multi-line blocks, !SCRIPT_DIR! (delayed expansion)
:: is used for the same reason — it fires after block parsing.
set "DATA_FLAGS="

if exist "%SCRIPT_DIR%distros.json" (
    set DATA_FLAGS=!DATA_FLAGS! "--include-data-files=!SCRIPT_DIR!distros.json=distros.json"
) else echo WARNING: distros.json not found - it will not be bundled.

if exist "%SCRIPT_DIR%iso_sources.json" (
    set DATA_FLAGS=!DATA_FLAGS! "--include-data-files=!SCRIPT_DIR!iso_sources.json=iso_sources.json"
) else echo WARNING: iso_sources.json not found - Auto Download will have no automatic sources in this build.

if not exist "%SCRIPT_DIR%iso_resolver.py" echo WARNING: iso_resolver.py not found - Auto Download will have no automatic sources in this build ^(yumi_gui.py catches this import failing, so the build itself still succeeds^).

if exist "%SCRIPT_DIR%YUMI-Copying.txt" (
    set DATA_FLAGS=!DATA_FLAGS! "--include-data-files=!SCRIPT_DIR!YUMI-Copying.txt=YUMI-Copying.txt"
) else echo WARNING: YUMI-Copying.txt not found - it will not be bundled.
:: Third-party license notices (segno, websockify, ...) - required when shipping those libraries.
for %%F in (THIRD_PARTY_NOTICES.txt websockify-COPYING.txt) do (
    if exist "%SCRIPT_DIR%%%F" (
        set DATA_FLAGS=!DATA_FLAGS! "--include-data-files=!SCRIPT_DIR!%%F=%%F"
    ) else echo WARNING: %%F not found - it will not be bundled.
)

if exist "%SCRIPT_DIR%yumi_icon.png" (
    set DATA_FLAGS=!DATA_FLAGS! "--include-data-files=!SCRIPT_DIR!yumi_icon.png=yumi_icon.png"
) else echo WARNING: yumi_icon.png not found - the app window/header icon will fall back to the default Tk icon.

:: LAN Share (yumi_lan_share.py) is only imported when that tab is opened,
:: not at startup - Nuitka's static import-following can miss conditional
:: same-directory imports like that in onefile mode, so it's declared
:: explicitly here rather than relying on auto-detection. websockify is a
:: real dependency (bundled at build time - see yumi_lan_share.py's module
:: docstring for why it runs in-thread instead of as a subprocess).
:: yumi_engine\ (the non-UI code, split out of yumi_gui.py so its modules
:: compile in parallel) is followed from yumi_gui.py's imports anyway; it's
:: named here too so nothing in it can be missed.
set DATA_FLAGS=!DATA_FLAGS! "--include-package=yumi_engine"
set DATA_FLAGS=!DATA_FLAGS! "--include-module=yumi_lan_share"
set DATA_FLAGS=!DATA_FLAGS! "--include-package=websockify"
set DATA_FLAGS=!DATA_FLAGS! "--include-package=segno"
set DATA_FLAGS=!DATA_FLAGS! "--include-module=zstandard"

:: PIL/Pillow is behind a guarded try/except import (see the top of
:: yumi_gui.py), so the modules it needs are declared explicitly. Only those:
:: --include-package=PIL used to compile all ~100 Pillow modules (every image
:: format, Qt, screen grab ...) to C on every build - the slowest part of it.
:: YUMI uses Image/ImageDraw/ImageFilter/ImageTk (theme image picker and the
:: spinner), opens PNG/JPEG/BMP/GIF (the picker's file types) and saves PNG.
:: Anything those import is followed automatically.
for %%M in (Image ImageDraw ImageFilter ImageTk PngImagePlugin JpegImagePlugin BmpImagePlugin GifImagePlugin) do (
    set DATA_FLAGS=!DATA_FLAGS! "--include-module=PIL.%%M"
)

:: websockify declares numpy/cryptography/redis/requests/cffi as pip
:: dependencies it doesn't actually need for what this app calls into -
:: numpy in particular is only used inside a try/except in websockify's
:: own websocket.py (an optional perf path for high-frequency masking,
:: irrelevant at the single-viewer-per-session scale this feature runs
:: at), but Nuitka's static analysis can't know a try/except import will
:: fail at runtime, so it may bundle numpy (~70MB unpacked) anyway.
:: Excluded explicitly rather than relying on --no-deps alone above.
set DATA_FLAGS=!DATA_FLAGS! "--nofollow-import-to=numpy"
set DATA_FLAGS=!DATA_FLAGS! "--nofollow-import-to=cryptography"
set DATA_FLAGS=!DATA_FLAGS! "--nofollow-import-to=jwcrypto"
set DATA_FLAGS=!DATA_FLAGS! "--nofollow-import-to=redis"


:: NOTE: PortableEMU/ (the bundled QEMU test-boot feature) is deliberately
:: NOT included in DATA_FLAGS here. _find_qemu_binary() in yumi_gui.py
:: already checks for a PortableEMU folder sitting next to the built exe
:: itself on disk, so it can be dropped in post-build without a rebuild -
:: embedding it via --include-raw-dir would add 130MB+ to this onefile exe
:: for a feature most users won't need. See _find_qemu_binary()'s docstring.

:: NOTE: --include-data-dir silently drops .exe/.dll/.py files from a directory tree
:: (Nuitka treats them as "data", not data, and ignores them with no warning).
:: YUMI4Windows\tools contains mke2fs.exe / wimlib-imagex.exe, and Ventoy zips may
:: contain binaries too, so we use --include-raw-dir instead, which copies the
:: folder byte-for-byte with no filtering at all.
if exist "%SCRIPT_DIR%YUMI4Windows" (
    set DATA_FLAGS=!DATA_FLAGS! "--include-raw-dir=!SCRIPT_DIR!YUMI4Windows=YUMI4Windows"
) else echo WARNING: YUMI4Windows folder not found - it will not be bundled.

:: yumi_gui.py only touches YUMI4Linux\YUMIFILES on Windows (the YUMI boot-menu
:: theme assets it copies onto the drive). The rest of YUMI4Linux (Ventoy2Disk.sh,
:: the ventoy-<ver> Linux/aarch64/mips64el binaries, boot images) is Linux-only
:: and not used at runtime on Windows at all, so only YUMIFILES is bundled here
:: to keep the Windows binary footprint down.
if exist "%SCRIPT_DIR%YUMI4Linux\YUMIFILES" (
    set DATA_FLAGS=!DATA_FLAGS! "--include-raw-dir=!SCRIPT_DIR!YUMI4Linux\YUMIFILES=YUMI4Linux\YUMIFILES"
) else echo WARNING: YUMI4Linux\YUMIFILES folder not found - the YUMI boot-menu theme will not be bundled, so prepared drives will keep the stock Ventoy theme.

if exist "%SCRIPT_DIR%yumi.ico" (
    set DATA_FLAGS=!DATA_FLAGS! "--include-data-files=!SCRIPT_DIR!yumi.ico=yumi.ico"
)

if not exist "%SCRIPT_DIR%YUMI4Windows\tools\mke2fs.exe" echo WARNING: YUMI4Windows\tools\mke2fs.exe not found - persistence files will not be ext4-formatted.
if not exist "%SCRIPT_DIR%YUMI4Windows\tools\wimlib\wimlib-imagex.exe" echo WARNING: YUMI4Windows\tools\wimlib\wimlib-imagex.exe not found - VHD installs will use system DISM only.
if not exist "%SCRIPT_DIR%YUMI4Windows\AutoUnattend.xml" echo WARNING: YUMI4Windows\AutoUnattend.xml not found - VHD installs will skip unattended setup.

:: ── Fetch the latest official Ventoy for Windows ──────────────────────────────
:: fetch_ventoy.py downloads Ventoy's own ventoy-<ver>-windows.zip into
:: YUMI4Windows\tools (SHA-256 checked, older zips removed). yumi_gui.py globs
:: that file at runtime, so no version string lives anywhere in this script.
:: Offline? An existing zip is reused with a warning. Set YUMI_VENTOY_VERSION
:: to pin a version, or YUMI_SKIP_VENTOY_FETCH=1 to skip the download.
if not exist "%SCRIPT_DIR%fetch_ventoy.py" (
    echo ERROR: fetch_ventoy.py not found in %SCRIPT_DIR%
    pause
    exit /b 1
)
py -3.12 "%SCRIPT_DIR%fetch_ventoy.py" --windows --root "%SCRIPT_DIR%."
if errorlevel 1 (
    echo ERROR: no usable Ventoy Windows zip - see messages above.
    pause
    exit /b 1
)

:: NOTE: deliberately NOT passing --onefile-tempdir-spec below. A fixed spec
:: (e.g. "{CACHE_DIR}\YUMI\runtime", which resolves to %LOCALAPPDATA%\YUMI\runtime
:: on Windows) makes Nuitka reuse the same extracted-payload folder across
:: every launch for faster startup - but that means a rebuild with a newer
:: bundled Ventoy zip (or any other bundled data file) can silently keep
:: serving the OLD extracted copy indefinitely, since nothing forces that
:: cache folder to be invalidated just because the exe on disk changed.
:: Omitting the flag falls back to Nuitka's default: a unique per-process
:: temp dir, extracted fresh and cleaned up automatically on exit -
:: genuinely self-contained, nothing left behind on the host machine - at
:: the cost of a small extraction step on every launch instead of only the
:: first.

:: ── Build ─────────────────────────────────────────────────────────────────────
echo Building %OUTPUT_EXE% ...
cd /d "%SCRIPT_DIR%"
if exist "%OUTPUT_EXE%" del "%OUTPUT_EXE%"

:: Use a single-line if for the existence test so that (1) or other parens in
:: %SCRIPT_DIR% cannot prematurely terminate a parenthetical block at parse time.
:: Inside the second if block, !SCRIPT_DIR! (delayed expansion) is used for the
:: same reason — delayed expansion fires after block parsing, so parens inside
:: the path are never seen as block delimiters.
set "ICON_FLAG="
if exist "%SCRIPT_DIR%yumi.ico" set "ICON_FLAG=found"
if defined ICON_FLAG (
    set ICON_FLAG="--windows-icon-from-ico=!SCRIPT_DIR!yumi.ico"
    echo Using icon: !SCRIPT_DIR!yumi.ico
) else (
    echo WARNING: yumi.ico not found - exe will use the generic Windows icon.
)

:: --lto=no: link-time optimization of a module the size of yumi_gui.py
:: takes a long time for no difference you'd notice in a GUI app.
py -3.12 -m nuitka ^
    --onefile ^
    --lto=no ^
    --enable-plugin=tk-inter ^
    --windows-console-mode=disable ^
    --windows-uac-admin ^
    --windows-product-name="YUMI" ^
    --windows-company-name="YUMI Project" ^
    --windows-product-version="1.0.0.0" ^
    --windows-file-version="1.0.0.0" ^
    --windows-file-description="YUMI Multiboot USB Creator" ^
    !ICON_FLAG! ^
    --output-filename="%OUTPUT_EXE%" ^
    --assume-yes-for-downloads ^
    --show-progress ^
    --remove-output ^
    !DATA_FLAGS! ^
    "%SOURCE%"

if exist "%OUTPUT_EXE%" (
    echo.
    echo Done: %CD%\%OUTPUT_EXE%
    echo Run as Administrator or it will prompt for UAC elevation automatically.
    echo.
    echo Tip: if you ever suspect files are missing from the bundle again, rerun
    echo this script's nuitka command with --mode=standalone instead of --onefile,
    echo then compare the resulting yumi_gui.dist\YUMI4Windows folder file-for-file
    echo against the source YUMI4Windows folder ^(e.g. with a recursive dir /s /b
    echo or a diff tool^) before switching back to --onefile.
) else (
    echo.
    echo ERROR: Build failed - %OUTPUT_EXE% was not created.
)
pause
endlocal
