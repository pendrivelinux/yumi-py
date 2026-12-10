#!/usr/bin/env python3
"""
Build-time helper: fetch the latest official Ventoy release so the build
scripts never need a hand-updated copy.

    fetch_ventoy.py [--root DIR] [--linux] [--windows]

Downloads Ventoy's own, unmodified release archives:
    YUMI4Linux/ventoy-<ver>-linux.tar.gz
    YUMI4Windows/tools/ventoy-<ver>-windows.zip
(neither flag = both). Older ventoy-*-linux.tar.gz / ventoy-*-windows.zip files
are removed once the new one is verified. Extracted ventoy-<ver> folders are
left alone here; the Linux build scripts drop any that don't match the
tarball when they stage the build.

How "latest" is found: GitHub redirects /releases/latest to /releases/tag/<tag>,
so no API (and no rate limit) is involved; the JSON API is only a fallback.
Every download is checked against the release's sha256.txt when it has one.

Environment:
    YUMI_VENTOY_VERSION=1.1.18   pin a version instead of taking the latest
    YUMI_SKIP_VENTOY_FETCH=1     don't touch the network; use what is in the folders

If the network is unavailable but a Ventoy archive is already present, the
build continues with it (with a warning). Exit status is 1 only when there is
no usable archive at all. Standard library only.
"""
import argparse
import hashlib
import json
import os
import re
import sys
import tarfile
import urllib.request
import zipfile
from pathlib import Path

RELEASES = "https://github.com/ventoy/Ventoy/releases"
API_LATEST = "https://api.github.com/repos/ventoy/Ventoy/releases/latest"
UA = {"User-Agent": "yumi-py-build/1.0"}


class ChecksumError(RuntimeError):
    """A download that doesn't match Ventoy's published hash is never a reason to
    quietly fall back to an older local copy - fail the build instead."""


def vkey(name):
    m = re.search(r"ventoy-(\d+(?:\.\d+)*)", name, re.IGNORECASE)
    return tuple(int(x) for x in m.group(1).split(".")) if m else ()


def open_url(url, timeout=60):
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout)


def latest_tag(releases_url):
    pinned = os.environ.get("YUMI_VENTOY_VERSION", "").strip().lstrip("v")
    if pinned:
        return None, pinned  # tag resolved later (v-prefixed or not)
    try:
        with open_url(releases_url + "/latest") as r:
            m = re.search(r"/tag/([^/?#]+)$", r.geturl())
            if m:
                tag = m.group(1)
                return tag, tag.lstrip("v")
    except Exception as e:
        print(f"  (redirect lookup failed: {e}; trying the API)")
    with open_url(API_LATEST) as r:
        tag = json.load(r)["tag_name"]
    return tag, tag.lstrip("v")


def read_sha256(releases_url, tag):
    try:
        with open_url(f"{releases_url}/download/{tag}/sha256.txt") as r:
            text = r.read().decode("utf-8", "replace")
    except Exception:
        return {}
    out = {}
    for line in text.splitlines():
        m = re.match(r"\s*([0-9a-fA-F]{64})\s+\*?(\S+)", line)
        if m:
            out[m.group(2)] = m.group(1).lower()
    return out


def download(url, dest, expected_sha):
    part = dest.with_name(dest.name + ".part")
    h = hashlib.sha256()
    try:
        with open_url(url, timeout=120) as r, open(part, "wb") as f:
            total = int(r.headers.get("Content-Length") or 0)
            done = 0
            while True:
                chunk = r.read(1 << 20)
                if not chunk:
                    break
                f.write(chunk)
                h.update(chunk)
                done += len(chunk)
                if total:
                    print(f"\r  {dest.name}: {done * 100 // total}% ({done >> 20}/{total >> 20} MB)",
                          end="", flush=True)
        print()
        if expected_sha and h.hexdigest() != expected_sha:
            raise ChecksumError(f"SHA-256 mismatch for {dest.name} (got {h.hexdigest()}, expected {expected_sha})")
        part.replace(dest)
    finally:
        if part.exists():
            part.unlink()


def sanity_check(path, kind):
    """Cheap structural check that this is really Ventoy's archive."""
    if kind == "linux":
        with tarfile.open(path, "r:gz") as tf:
            names = [n.replace("./", "", 1) if n.startswith("./") else n for n in tf.getnames()]
        if not any(re.match(r"ventoy-[\d.]+/Ventoy2Disk\.sh$", n) for n in names):
            raise RuntimeError(f"{path.name} doesn't look like an official Ventoy Linux tarball")
    else:
        with zipfile.ZipFile(path) as zf:
            if zf.testzip() is not None:
                raise RuntimeError(f"{path.name} is corrupt")
            if not any(n.lower().endswith("ventoy2disk.exe") for n in zf.namelist()):
                raise RuntimeError(f"{path.name} doesn't look like an official Ventoy Windows zip")


def local_best(folder, pattern):
    found = [p for p in folder.glob(pattern) if p.is_file()]
    return max(found, key=lambda p: (vkey(p.name), p.name), default=None)


def fetch_one(kind, folder, pattern, name_tpl, ver, tag, shas, releases_url):
    folder.mkdir(parents=True, exist_ok=True)
    fname = name_tpl.format(ver=ver)
    target = folder / fname
    if target.exists():
        try:
            sanity_check(target, kind)
            print(f"  {fname} is already present and valid.")
            return target
        except Exception as e:
            print(f"  Existing {fname} is unusable ({e}); re-downloading.")
            target.unlink()
    print(f"  Downloading {fname} ...")
    download(f"{releases_url}/download/{tag}/{fname}", target, shas.get(fname))
    if fname not in shas:
        print(f"  WARNING: no SHA-256 listed for {fname}; only a structural check was done.")
    try:
        sanity_check(target, kind)
    except Exception:
        target.unlink(missing_ok=True)
        raise
    for old in folder.glob(pattern):
        if old.is_file() and old != target:
            print(f"  Removing older {old.name}")
            old.unlink()
    return target


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", default=str(Path(__file__).resolve().parent))
    ap.add_argument("--linux", action="store_true")
    ap.add_argument("--windows", action="store_true")
    ap.add_argument("--releases-url", default=RELEASES, help=argparse.SUPPRESS)
    a = ap.parse_args()
    want_linux = a.linux or not a.windows
    want_win = a.windows or not a.linux
    root = Path(a.root)

    jobs = []
    if want_linux:
        jobs.append(("linux", root / "YUMI4Linux", "ventoy-*-linux.tar.gz", "ventoy-{ver}-linux.tar.gz"))
    if want_win:
        jobs.append(("windows", root / "YUMI4Windows" / "tools", "ventoy-*-windows.zip", "ventoy-{ver}-windows.zip"))

    online_ok = False
    errors = []
    if os.environ.get("YUMI_SKIP_VENTOY_FETCH"):
        print("Ventoy: YUMI_SKIP_VENTOY_FETCH is set - using the local files only.")
    else:
        print("Ventoy: checking the latest official release ...")
        try:
            tag, ver = latest_tag(a.releases_url)
            if tag is None:  # pinned version: tags are normally "v<ver>"
                tag = "v" + ver
            print(f"  Using Ventoy {ver} (release {tag})")
            shas = read_sha256(a.releases_url, tag)
            for kind, folder, pattern, tpl in jobs:
                fetch_one(kind, folder, pattern, tpl, ver, tag, shas, a.releases_url)
            online_ok = True
        except ChecksumError as e:
            print(f"ERROR: {e}")
            return 2
        except Exception as e:
            errors.append(str(e))
            print(f"  WARNING: could not fetch Ventoy: {e}")

    status = 0
    for kind, folder, pattern, tpl in jobs:
        best = local_best(folder, pattern)
        if best is None and kind == "linux":
            # An already-extracted ventoy-<ver> folder is also usable.
            if any(d.is_dir() for d in folder.glob("ventoy-*")):
                print(f"  Using the extracted ventoy-* folder already in {folder}.")
                continue
        if best is None:
            print(f"ERROR: no Ventoy {kind} archive in {folder} and none could be downloaded.")
            status = 1
        else:
            note = "" if online_ok else "  (not refreshed - network fetch skipped/failed)"
            print(f"  Ventoy {kind}: {best.name}{note}")
    return status


if __name__ == "__main__":
    sys.exit(main())
