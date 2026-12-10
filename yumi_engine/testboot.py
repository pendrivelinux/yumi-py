"""YUMI Py engine - Test boot (QEMU).

Split out of yumi_gui.py (1.1.16) so the build compiles several
smaller modules in parallel. Code is unchanged; yumi_gui re-exports every
name, so yumi_gui.<name> still works.
"""
from .errlog import ignored
from .core import (  # noqa: F401
    IS_LINUX,
    IS_WINDOWS,
    List,
    Optional,
    PORTABLEEMU_DIR,
    Path,
    Tuple,
    _check_output,
    _popen,
    os,
    queue,
    shutil,
    subprocess,
    sudo_script,
    sys,
    tempfile,
    threading,
)
from .drives import (  # noqa: F401
    _guard_volume,
)


# ═════════════════════════════════════════════════════════════════════════
# SECTION 9: TEST BOOT (QEMU)
# ═════════════════════════════════════════════════════════════════════════
def _qemu_install_hint() -> str:
    """Best-effort, distro-aware install command for when QEMU isn't found.
    Package manager presence is a reasonable proxy for distro family, but
    this is a convenience hint, not a guarantee - Linux packaging varies
    enough (e.g. split qemu-kvm/qemu-utils packages, AUR helpers, immutable
    distros) that this won't be right for everyone."""
    if IS_WINDOWS:
        return ("Make sure a PortableEMU\\qemu-windows folder is present "
                "at the root of the selected drive (e.g. "
                "F:\\PortableEMU\\qemu-windows\\qemu-system-x86_64.exe).\n"
                "Learn more / download: https://yumiusb.com/yumi_py")
    if shutil.which("dnf"):
        cmd = "sudo dnf install qemu-kvm"
    elif shutil.which("pacman"):
        cmd = "sudo pacman -S qemu-full"
    elif shutil.which("zypper"):
        cmd = "sudo zypper install qemu-kvm"
    elif shutil.which("apk"):
        cmd = "sudo apk add qemu-system-x86_64"
    elif shutil.which("apt") or shutil.which("apt-get"):
        cmd = "sudo apt install qemu-system-x86 qemu-kvm"
    else:
        cmd = "install qemu-system-x86_64 via your distro's package manager"
    return (f"Try: {cmd}\n\n"
            "For advanced setup (KVM permissions, alternate builds, etc.), "
            "see the QEMU setup guide at https://yumiusb.com/yumi_py/")


def _find_qemu_binary(drive_path: Optional[Path] = None) -> Optional[Path]:
    """Prefer a system-installed QEMU (matches the old launch.sh convention
    on Linux, where distro-packaged QEMU is expected). Otherwise, check the
    selected USB drive itself: PortableEMU was designed to live on the same
    stick as YUMI/Ventoy so it travels with the drive across whatever
    computer it's plugged into, e.g. F:\\PortableEMU\\qemu-windows\\
    qemu-system-x86_64.exe - that's the only bundled location that matters,
    since build-onefile.bat/build-standalone.bat deliberately never bundle
    PortableEMU into (or next to) yumi_py.exe itself (130MB+ most users
    don't need). PORTABLEEMU_DIR is a script-relative dev-mode convenience
    only, for running yumi_gui.py unfrozen straight from source."""
    name = "qemu-system-x86_64.exe" if IS_WINDOWS else "qemu-system-x86_64"
    system_bin = shutil.which(name)
    if system_bin:
        return Path(system_bin)

    subdir = "qemu-windows" if IS_WINDOWS else "qemu-linux"
    candidates: List[Path] = []
    if drive_path is not None:
        candidates.append(Path(drive_path) / "PortableEMU" / subdir / name)
    if not (getattr(sys, "frozen", False) or getattr(sys, "__compiled__", False)):
        candidates.append(PORTABLEEMU_DIR / subdir / name)

    for bundled in candidates:
        if bundled.is_file():
            return bundled
    return None


def _find_qemu_img_binary(qemu_bin: Path) -> Optional[Path]:
    """qemu-img ships in the same folder as qemu-system-x86_64 in every
    PortableEMU/system-QEMU layout this app deals with, so this just checks
    there first instead of re-running _find_qemu_binary's whole drive/PATH
    search - falls back to PATH in case qemu-system-x86_64 was found there
    but qemu-img wasn't co-located for some reason (unusual, but cheap to
    handle)."""
    name = "qemu-img.exe" if IS_WINDOWS else "qemu-img"
    sibling = qemu_bin.parent / name
    if sibling.is_file():
        return sibling
    system_bin = shutil.which(name)
    return Path(system_bin) if system_bin else None


# A freshly qemu-img-created qcow2 is only a few hundred KB (just header +
# L1 table) until an OS is actually installed into it - qcow2 isn't
# preallocated, it grows as clusters get written. So a disk that exists but
# is still under this threshold almost certainly means an install was
# started and then cancelled/closed before it finished, not a real
# install. This is a heuristic (a genuinely minimal distro could in theory
# still land under it), not a guarantee - but far better than treating
# "file exists" alone as "OS is installed and bootable".
VM_DISK_MIN_INSTALLED_BYTES = 512 * 1024 * 1024  # 512 MiB


def _vm_disk_installed(vm_disk: Path) -> bool:
    try:
        return vm_disk.is_file() and vm_disk.stat().st_size >= VM_DISK_MIN_INSTALLED_BYTES
    except OSError:
        return False


def _whpx_available() -> bool:
    try:
        out = _check_output(
            ["powershell", "-NoProfile", "-Command",
             "(Get-WindowsOptionalFeature -Online -FeatureName HypervisorPlatform).State"],
            text=True, errors="replace", timeout=15).strip()
        return out == "Enabled"
    except Exception:
        return False


def _kvm_usable() -> bool:
    dev = Path("/dev/kvm")
    return dev.exists() and os.access(dev, os.R_OK | os.W_OK)


def _qemu_supports_io_uring(qemu_bin: Path) -> bool:
    try:
        out = _check_output([str(qemu_bin), "-drive", "help"],
                             text=True, errors="replace", timeout=10)
        return "io_uring" in out
    except Exception:
        return False


def _cpu_ram_autodetect() -> Tuple[int, int]:
    cores = max(1, (os.cpu_count() or 2) - 1)
    total_mb = 4096
    if IS_WINDOWS:
        try:
            out = _check_output(
                ["powershell", "-NoProfile", "-Command",
                 "[math]::Floor((Get-CimInstance Win32_ComputerSystem)."
                 "TotalPhysicalMemory/1MB)"],
                text=True, errors="replace", timeout=15).strip()
            total_mb = int(out)
        except Exception:
            ignored()
    else:
        try:
            with open("/proc/meminfo") as f:
                for line in f:
                    if line.startswith("MemTotal"):
                        total_mb = int(line.split()[1]) // 1024
                        break
        except Exception:
            ignored()
    mem_mb = min(8192, (total_mb * 3) // 4)
    return cores, mem_mb


def _mount_iso_windows(iso_path: Path) -> Optional[str]:
    try:
        out = _check_output(
            ["powershell", "-NoProfile", "-Command",
             f'(Mount-DiskImage -ImagePath "{iso_path}" -PassThru | '
             f'Get-Volume).DriveLetter'],
            text=True, errors="replace", timeout=30).strip()
        return f"{out[0]}:\\" if out else None
    except Exception:
        return None


def _dismount_iso_windows(iso_path: Path):
    try:
        _popen(["powershell", "-NoProfile", "-Command",
                f'Dismount-DiskImage -ImagePath "{iso_path}"'],
               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).wait(timeout=30)
    except Exception:
        ignored()


def _mount_iso_linux(iso_path: Path, q: queue.Queue) -> Optional[str]:
    mnt = tempfile.mkdtemp(prefix="yumi-isomnt-")
    rc = sudo_script(f'mount -o loop,ro "{iso_path}" "{mnt}"\n', q)
    if rc != 0:
        shutil.rmtree(mnt, ignore_errors=True)
        return None
    return mnt


def _umount_iso_linux(mnt: str, q: queue.Queue):
    sudo_script(f'umount "{mnt}" 2>/dev/null || true\n', q)
    shutil.rmtree(mnt, ignore_errors=True)


def _extract_casper_kernel(iso_path: Path, q: queue.Queue) -> Optional[Tuple[Path, Path]]:
    """Copies /casper/vmlinuz + /casper/initrd out of a Debian/Ubuntu-family
    live ISO so we can boot with -kernel/-initrd/-append and inject
    'persistent' directly - bypassing the ISO's own embedded GRUB menu.
    That bypass matters: Ventoy's persistence only works because Ventoy's
    *own* bootloader adds the 'persistent' flag when you pick that option
    in Ventoy's menu. Booting the ISO straight via -cdrom skips that
    entirely, so casper never even looks for the attached persistence
    drive - it silently boots non-persistent regardless of what's
    attached. Returns None for non-casper distros (Fedora/Arch-family
    live systems use a different live-boot mechanism, not handled here)."""
    out_dir = Path(tempfile.mkdtemp(prefix="yumi-casper-"))
    mnt = None
    try:
        if IS_WINDOWS:
            drive = _mount_iso_windows(iso_path)
            if not drive:
                return None
            src = Path(drive) / "casper"
        else:
            mnt = _mount_iso_linux(iso_path, q)
            if not mnt:
                return None
            src = Path(mnt) / "casper"

        if not src.is_dir():
            return None

        kernel = src / "vmlinuz"
        initrd = next((src / n for n in
                       ("initrd.lz", "initrd.gz", "initrd", "initrd.img")
                       if (src / n).is_file()), None)
        if not kernel.is_file() or not initrd:
            return None

        dest_kernel = out_dir / "vmlinuz"
        dest_initrd = out_dir / "initrd"
        shutil.copy2(kernel, dest_kernel)
        shutil.copy2(initrd, dest_initrd)
        return dest_kernel, dest_initrd
    except Exception:
        return None
    finally:
        if IS_WINDOWS:
            _dismount_iso_windows(iso_path)
        elif mnt:
            _umount_iso_linux(mnt, q)


def run_test_boot_qemu(body: dict, q: queue.Queue):
    """Boots a single installed ISO directly in QEMU - the Python-native
    replacement for the old PortableEMU run-emu.cmd/launch.sh scripts.
    Auto-detects WHPX/KVM acceleration (kernel-irqchip=off on WHPX is
    required, not optional - kernel-irqchip=on has a long-standing QEMU/
    WHPX bug that breaks MSI interrupt delivery and hangs the VM), wires
    up any YUMI .rw/.persistence sidecar file as a virtio-blk drive, and
    for casper/Ubuntu-family ISOs extracts the kernel/initrd so
    persistence actually activates (see _extract_casper_kernel)."""
    def log(msg, typ="log", pct=None):
        d = {"type": typ, "text": msg}
        if pct is not None:
            d["pct"] = pct
        q.put(d)

    iso_path     = Path(body.get("iso_path", ""))
    drive_path   = Path(body["drive_path"]) if body.get("drive_path") else None
    persist_file = body.get("persist_file") or None
    cancel_event: Optional[threading.Event] = body.get("cancel_event")
    vga          = body.get("vga") or "std"
    accel_mode   = body.get("accel_mode") or "auto"
    extra_append = body.get("extra_append") or ""
    rc_final = 1
    tmp_dir: Optional[Path] = None

    if not iso_path.is_file():
        log("ISO file not found.", "error")
        q.put({"type": "done", "rc": 1})
        return

    # A persistence file on the drive is opened writable by the VM.
    if persist_file and drive_path is not None and not _guard_volume(body, drive_path, q):
        q.put({"type": "done", "rc": 1})
        return

    qemu_bin = _find_qemu_binary(drive_path)
    if not qemu_bin:
        log("qemu-system-x86_64 not found (checked PATH and the selected "
            "drive's PortableEMU folder). " + _qemu_install_hint(), "error")
        q.put({"type": "done", "rc": 1})
        return

    auto_cores, auto_mem = _cpu_ram_autodetect()
    cores  = body.get("cores")  or auto_cores
    mem_mb = body.get("mem_mb") or auto_mem
    log(f"CPU cores: {cores}, RAM: {mem_mb} MB", pct=10)

    hw_available = _whpx_available() if IS_WINDOWS else _kvm_usable()
    use_hw = hw_available if accel_mode == "auto" else (accel_mode == "force hardware")

    if use_hw:
        accel = (["--accel", "whpx,kernel-irqchip=off"] if IS_WINDOWS
                 else ["--accel", "kvm"])
        log(f"Using {'WHPX' if IS_WINDOWS else 'KVM'} acceleration.")
    else:
        accel = ["--accel", "tcg,thread=multi"]
        if accel_mode == "force software":
            log("Software emulation forced - this will be slow.", "warn")
        else:
            log(("Windows Hypervisor Platform" if IS_WINDOWS else "/dev/kvm")
                + " not available - falling back to software emulation "
                  "(will be slow).", "warn")

    kernel_args: List[str] = []
    disk_args: List[str] = []

    if persist_file:
        log(f"Persistence file: {persist_file}", pct=25)
        kern = _extract_casper_kernel(iso_path, q)
        if kern:
            kernel, initrd = kern
            tmp_dir = kernel.parent
            append_line = "boot=casper persistent quiet splash"
            if extra_append:
                append_line += f" {extra_append}"
            kernel_args = ["-kernel", str(kernel), "-initrd", str(initrd),
                           "-append", append_line]
            log("Casper kernel/initrd extracted - persistence enabled.")
        else:
            log("Couldn't extract a casper kernel from this ISO (not an "
                "Ubuntu/Debian-family live image?) - booting normally. "
                "Persistence won't auto-activate; add 'persistent' "
                "manually at the boot menu if you want to try anyway.",
                "warn")

        aio = ("io_uring" if (IS_LINUX and _qemu_supports_io_uring(qemu_bin))
               else "threads")
        disk_args = [
            "-object", "iothread,id=io1",
            "-drive", f"file={persist_file},format=raw,if=none,id=rw0,"
                      f"cache=writeback,aio={aio}",
            "-device", "virtio-blk-pci,drive=rw0,iothread=io1",
        ]

    cmd = [str(qemu_bin), "-machine", "q35", *accel,
           "-smp", str(cores), "-m", str(mem_mb)]
    # The extracted vmlinuz/initrd only bootstrap the kernel - casper's init
    # still scans attached devices at boot to find /casper/filesystem.squashfs,
    # which lives on the ISO itself. -cdrom has to stay attached either way;
    # -kernel/-initrd just replaces which bootloader starts the kernel.
    cmd += ["-cdrom", str(iso_path)]
    if kernel_args:
        cmd += kernel_args
    else:
        cmd += ["-boot", "order=d"]
    # std (not virtio-vga): Ubuntu's bochs-drm kernel driver gives -vga
    # std real KMS mode-setting through a plain linear framebuffer, which
    # is what GNOME's Wayland session actually needs to display at all -
    # virtio-vga without 3D/virgl never signals a usable mode for it,
    # while Xfce/Xubuntu (no KMS requirement) worked either way. Now
    # adjustable per-boot via the Boot Options dialog since different
    # ISOs have already needed different values here.
    if vga == "std":
        vga_args = ["-vga", "std"]
    else:
        vga_args = ["-device", vga]
    cmd += vga_args
    cmd += ["-display", "sdl" if IS_WINDOWS else "gtk,gl=on",
            "-netdev", "user,id=n1", "-device", "virtio-net,netdev=n1",
            "-usb", "-device", "usb-tablet"]
    cmd += disk_args

    log("Launching QEMU ...", pct=50)
    try:
        proc = _popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception as exc:
        log(f"Failed to launch QEMU: {exc}", "error")
        if tmp_dir:
            shutil.rmtree(tmp_dir, ignore_errors=True)
        q.put({"type": "done", "rc": 1})
        return

    log("QEMU window opened - close it when you're done testing.", pct=80)
    while True:
        if cancel_event is not None and cancel_event.is_set():
            proc.terminate()
            rc_final = 2
            break
        try:
            proc.wait(timeout=1)
            rc_final = 0
            break
        except subprocess.TimeoutExpired:
            continue

    log("Testing session ended." if rc_final == 0 else "Cancelled.",
        "success" if rc_final == 0 else "warn")
    if tmp_dir:
        shutil.rmtree(tmp_dir, ignore_errors=True)
    q.put({"type": "done", "rc": rc_final})


def run_vm_boot_qemu(body: dict, q: queue.Queue):
    """Installs into (or boots from) a *persistent* per-ISO virtual disk -
    unlike run_test_boot_qemu, which only ever does a throwaway -cdrom live
    preview and discards everything on exit. The .vm.qcow2 disk is stored
    on the drive itself, right next to the ISO in the same category folder
    persistence .rw/.persistence sidecars already live in (see
    scan_installed_details), so it travels with the drive.

    First run for a given ISO creates the disk with qemu-img and boots the
    installer from the ISO (only device attached with bootindex=0 is the
    CD). Later runs against the same disk boot straight from it - and the
    ISO isn't attached at all on those runs, deliberately: relying on
    bootindex/-boot order=c,d to deprioritize an attached CD proved
    unreliable on q35 in practice, so the fix is to remove the second
    bootable device rather than keep tuning its priority. body["reset_disk"]
    discards an existing disk, and re-attaches the ISO, to start over
    instead of resuming.
    """
    def log(msg, typ="log", pct=None):
        d = {"type": typ, "text": msg}
        if pct is not None:
            d["pct"] = pct
        q.put(d)

    iso_path     = Path(body.get("iso_path", ""))
    drive_path   = Path(body["drive_path"]) if body.get("drive_path") else None
    vm_disk      = Path(body["vm_disk"])
    reset_disk   = bool(body.get("reset_disk"))
    disk_size_gb = int(body.get("disk_size_gb") or 40)
    cancel_event: Optional[threading.Event] = body.get("cancel_event")
    vga          = body.get("vga") or "std"
    accel_mode   = body.get("accel_mode") or "auto"

    if not iso_path.is_file():
        log("ISO file not found.", "error")
        q.put({"type": "done", "rc": 1})
        return

    qemu_bin = _find_qemu_binary(drive_path)
    if not qemu_bin:
        log("qemu-system-x86_64 not found (checked PATH and the selected "
            "drive's PortableEMU folder). " + _qemu_install_hint(), "error")
        q.put({"type": "done", "rc": 1})
        return

    # The VM disk lives on the USB drive and may be deleted/recreated below.
    if drive_path is not None and not _guard_volume(body, drive_path, q):
        q.put({"type": "done", "rc": 1})
        return

    booting_installer = reset_disk or not _vm_disk_installed(vm_disk)
    if booting_installer:
        qemu_img = _find_qemu_img_binary(qemu_bin)
        if not qemu_img:
            log("qemu-img not found next to qemu-system-x86_64 - can't "
                "create a new VM disk.", "error")
            q.put({"type": "done", "rc": 1})
            return
        if vm_disk.exists():
            # qemu-img create has no force-overwrite flag - it'll sit
            # waiting on a stdin confirmation prompt that never comes if
            # the target already exists, so always clear it first. This
            # fires either for an explicit reset, or for a disk that
            # exists but never reached VM_DISK_MIN_INSTALLED_BYTES (an
            # install that was started and then cancelled/closed early).
            why = "existing" if reset_disk else "incomplete (below install-detection size threshold)"
            log(f"Discarding {why} VM disk: {vm_disk.name}", "warn")
            vm_disk.unlink(missing_ok=True)

        try:
            free_bytes = shutil.disk_usage(str(vm_disk.parent)).free
        except Exception:
            free_bytes = None
        if free_bytes is not None and free_bytes < 1 * 1024**3:
            log(f"Only {free_bytes / (1024**3):.1f} GB free on the drive. "
                "qcow2 grows on demand rather than reserving the full "
                f"{disk_size_gb} GB up front, but the install may still "
                "run out of room as it writes data.", "warn")

        vm_disk.parent.mkdir(parents=True, exist_ok=True)
        log(f"Creating {disk_size_gb} GB virtual disk: {vm_disk.name} ...", pct=10)
        try:
            proc = _popen([str(qemu_img), "create", "-f", "qcow2",
                           str(vm_disk), f"{disk_size_gb}G"],
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          text=True, bufsize=1)
            for line in proc.stdout:
                stripped = line.rstrip()
                if stripped:
                    log(stripped)
            proc.wait()
            if proc.returncode != 0 or not vm_disk.is_file():
                log("qemu-img failed to create the virtual disk.", "error")
                q.put({"type": "done", "rc": 1})
                return
        except Exception as exc:
            log(f"Failed to run qemu-img: {exc}", "error")
            q.put({"type": "done", "rc": 1})
            return
    else:
        log(f"Reusing existing VM disk: {vm_disk.name}", pct=10)

    auto_cores, auto_mem = _cpu_ram_autodetect()
    cores  = body.get("cores")  or auto_cores
    mem_mb = body.get("mem_mb") or auto_mem
    log(f"CPU cores: {cores}, RAM: {mem_mb} MB", pct=20)

    hw_available = _whpx_available() if IS_WINDOWS else _kvm_usable()
    use_hw = hw_available if accel_mode == "auto" else (accel_mode == "force hardware")

    if use_hw:
        accel = (["--accel", "whpx,kernel-irqchip=off"] if IS_WINDOWS
                 else ["--accel", "kvm"])
        log(f"Using {'WHPX' if IS_WINDOWS else 'KVM'} acceleration.")
    else:
        accel = ["--accel", "tcg,thread=multi"]
        if accel_mode == "force software":
            log("Software emulation forced - this will be slow.", "warn")
        else:
            log(("Windows Hypervisor Platform" if IS_WINDOWS else "/dev/kvm")
                + " not available - falling back to software emulation "
                  "(will be slow).", "warn")

    # Only attach the ISO when it's actually needed (installer boot / reset).
    # On a reuse boot there is exactly one bootable device present (the
    # disk), which sidesteps boot-order selection entirely rather than
    # relying on bootindex/order=c,d to correctly deprioritize the CD -
    # that selection has proven unreliable in practice on q35, so removing
    # the ambiguity is more robust than tuning it. Explicit bus= is
    # mandatory here, not optional: q35's built-in AHCI controller exposes
    # buses ide.0-ide.5, each supporting exactly ONE device (unlike legacy
    # IDE's master/slave pairs) - and -device ide-hd/ide-cd with no bus=
    # specified just grabs "the first bus it finds" rather than checking
    # whether it's already taken. With two such devices and neither given
    # a bus, that's a collision: one silently loses out and becomes
    # effectively invisible to the installer because it never reliably
    # gets its own AHCI port.
    cmd = [str(qemu_bin), "-machine", "q35", *accel,
           "-smp", str(cores), "-m", str(mem_mb),
           "-drive", f"file={vm_disk},if=none,id=hd0,format=qcow2",
           "-device", "ide-hd,drive=hd0,bus=ide.0,bootindex=0"]
    if booting_installer:
        cmd += ["-drive", f"file={iso_path},if=none,id=cd0,format=raw,media=cdrom,readonly=on",
                "-device", "ide-cd,drive=cd0,bus=ide.1,bootindex=1"]

    if vga == "std":
        cmd += ["-vga", "std"]
    else:
        cmd += ["-device", vga]
    cmd += ["-display", "sdl" if IS_WINDOWS else "gtk,gl=on",
            "-netdev", "user,id=n1", "-device", "virtio-net,netdev=n1",
            "-usb", "-device", "usb-tablet"]

    log("Launching QEMU" + (" (installer boot)..." if booting_installer
                             else " (booting installed OS)..."), pct=50)
    try:
        proc = _popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception as exc:
        log(f"Failed to launch QEMU: {exc}", "error")
        q.put({"type": "done", "rc": 1})
        return

    log("QEMU window opened - close it when you're done.", pct=80)
    rc_final = 1
    while True:
        if cancel_event is not None and cancel_event.is_set():
            proc.terminate()
            rc_final = 2
            break
        try:
            proc.wait(timeout=1)
            rc_final = 0
            break
        except subprocess.TimeoutExpired:
            continue

    log("Session ended." if rc_final == 0 else "Cancelled.",
        "success" if rc_final == 0 else "warn")
    if rc_final == 0 and booting_installer:
        log(f"VM disk saved at {vm_disk} - click Install to VM again to "
            "boot straight into it next time.", "success")
    q.put({"type": "done", "rc": rc_final})


# Everything defined here, for yumi_gui's star import (names a failed
# optional import never bound are left out).
__all__ = [_n for _n in (
    '_qemu_install_hint',
    '_find_qemu_binary',
    '_find_qemu_img_binary',
    'VM_DISK_MIN_INSTALLED_BYTES',
    '_vm_disk_installed',
    '_whpx_available',
    '_kvm_usable',
    '_qemu_supports_io_uring',
    '_cpu_ram_autodetect',
    '_mount_iso_windows',
    '_dismount_iso_windows',
    '_mount_iso_linux',
    '_umount_iso_linux',
    '_extract_casper_kernel',
    'run_test_boot_qemu',
    'run_vm_boot_qemu',
) if _n in globals()]
