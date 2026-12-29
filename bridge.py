"""Private still-frame transport for DLSS5VKLayer Enhanced 0.8.2, SHM v38."""
import mmap
import os
from pathlib import Path
import platform
import signal
import struct
import subprocess
import tempfile
import time

# See common/shm_protocol.h. Aligned, little-endian 32-bit loads/stores on x86-64.
MAGIC, VERSION = 0x32524E47, 38
HEADER, REGION = 65536, 7680 * 4320 * 8
OUTPUT, TOTAL = HEADER + REGION, HEADER + 3 * REGION
STYLES = ("Default", "Natural", "Cinematic")
STATES = {1: "NVIDIA Vulkan device unavailable", 2: "NGX binaries missing",
          3: "NR model initialization failed", 5: "helper stopped"}


def launch_config():
    home = Path.home()
    cfg = Path(os.getenv("XDG_CONFIG_HOME", home/".config"))/"dlssnr/config.ini"
    if not cfg.is_file():
        raise RuntimeError(f"Configure DLSS5VKLayer Enhanced first. Missing {cfg}")
    fields = {}
    for line in cfg.read_text().splitlines():
        key, sep, val = line.partition("=")
        if sep:
            fields[key.strip()] = val.strip()
    if fields.get("runner_type") != "proton":
        raise RuntimeError("The Linux alpha needs a configured Proton runner.")
    runner = Path(fields.get("runner_path", "")).expanduser()
    data = home/".local/share/dlssnr"
    binaries = Path(fields.get("binaries") or data/"binaries").expanduser()
    prefix = data/"prefix"
    paths = [home/".local/lib/dlssnr/helper", Path("/usr/lib/dlssnr/helper"),
             Path("/usr/lib64/dlssnr/helper")]
    exe = next((p/"dlssnr_helper.exe" for p in paths if (p/"dlssnr_helper.exe").is_file()), None)
    if not exe or not runner.is_absolute() or not runner.is_file() or not os.access(runner, os.X_OK):
        raise RuntimeError("Missing installed dlssnr_helper.exe or executable Proton runner")
    if not (prefix/"pfx").is_dir() or not (binaries/"nvngx_dlssnr.dll").is_file():
        raise RuntimeError("Start your Enhanced helper once with a working Proton prefix and NR binaries.")
    env = {k:v for k,v in os.environ.items() if not k.startswith(("DLSSNR_", "VKLayer_DLSS5", "PYTHON"))
           and k not in ("VIRTUAL_ENV", "LD_LIBRARY_PATH", "LD_PRELOAD", "VK_INSTANCE_LAYERS")}
    env.update(PROTON_ENABLE_NVAPI="1", DLSSNR_SKIP_NVAPI="1", WINEDEBUG="-all",
               STEAM_COMPAT_DATA_PATH=str(prefix), WINEPREFIX=str(prefix),
               DLSSNR_BIN_DIR="Z:"+str(binaries.resolve()), DLSSNR_UID=str(os.getuid()),
               DLSSNR_DMABUF="0", DLSSNR_DX_BRIDGE="0")
    steam = next((p for p in (home/".local/share/Steam", home/".steam/root") if p.is_dir()), None)
    if steam:
        env["STEAM_COMPAT_CLIENT_INSTALL_PATH"] = str(steam)
    dxvk = Path(os.getenv("XDG_STATE_HOME", home/".local/state"))/"dlssnr/dxvk.conf"
    if dxvk.is_file():
        env["DXVK_CONFIG_FILE"] = str(dxvk)
    return [str(runner), "run", str(exe)], env


def exchange(buf, proc, rgba, w, h, style, intensity, structure, skin, cancel, timeout):
    # The helper initializes all defaults and publishes its own ABI before use.
    def get(offset):
        return struct.unpack_from("<I", buf, offset)[0]

    def put(offset, value):
        struct.pack_into("<I", buf, offset, value)

    def wait(ready):
        deadline = time.monotonic() + timeout
        while not ready():
            cancel()
            if proc.poll() is not None:
                raise RuntimeError(f"NR helper exited with status {proc.returncode}")
            if get(0) == MAGIC and get(4) != VERSION:
                raise RuntimeError(f"Unsupported NR helper protocol {get(4)}, expected {VERSION}")
            if get(176) in (1, 2, 3):
                raise RuntimeError(STATES[get(176)])
            if time.monotonic() >= deadline:
                raise TimeoutError("Timed out waiting for NR helper")
            time.sleep(.025)

    wait(lambda: get(0) == MAGIC and get(4) == VERSION and get(176) == 4)
    if get(8) or get(12):
        raise RuntimeError("Expected a fresh private frame buffer")
    for offset, value in ((16,w),(20,h),(24,1),(44,1),(48,1),(60,STYLES.index(style)),
                          (64,1),(1860,0)):
        put(offset, value)
    struct.pack_into("<ffff", buf, 68, intensity, 1.0, structure, skin)
    put(36, get(36)+1)
    put(40, get(40)+1)
    buf[HEADER:HEADER+len(rgba)] = rgba
    # The engine may need a short settle period before its first accepted frame.
    for seq in range(1, 5):
        cancel()
        put(8, seq)
        wait(lambda: get(12) == seq)
        if get(1872) == seq and get(180) == 1 and get(184) > 0:
            if (get(1884), get(1888)) != (w, h):
                raise RuntimeError("NR returned the wrong dimensions")
            return buf[OUTPUT:OUTPUT+len(rgba)]
        time.sleep(.15)
    raise RuntimeError("No verified neural evaluation. Refusing to save a pass-through frame.")


def render(rgba, w, h, *, style="Natural", intensity=1., structure=1., skin=-1.,
           cancel=lambda: None, timeout=120):
    if platform.system() != "Linux" or platform.machine() != "x86_64":
        raise RuntimeError("Requires x86-64 Linux")
    if not (320 <= w <= 7680 and 320 <= h <= 4320 and len(rgba) == w*h*4):
        raise ValueError("Expected an SDR RGBA8 frame, 320–7680 wide and 320–4320 high")
    if style not in STYLES or not (0 <= intensity <= 2 and 0 <= structure <= 2 and -1 <= skin <= 2):
        raise ValueError("NR settings out of bounds")
    cancel()
    cmd, env = launch_config()
    # A new worker for each still prevents temporal history leaking across photographs.
    with tempfile.TemporaryDirectory(prefix="comfy-nr-", dir="/tmp") as tmp:
        path = Path(tmp)/"frame.bin"
        log = Path(tmp)/"worker.log"
        env.update(DLSSNR_SHM=str(path), DLSSNR_LOG=str(Path(tmp)/"nr.log"))
        with path.open("x+b") as f, log.open("wb") as stream:
            f.truncate(TOTAL)
            # Back the actual frame regions before the shared writes to avoid SIGBUS on a full tmpfs.
            for start in (0, OUTPUT):
                os.posix_fallocate(f.fileno(), start, len(rgba) + (HEADER if not start else 0))
            with mmap.mmap(f.fileno(), TOTAL) as buf:
                proc = subprocess.Popen(cmd, cwd=tmp, env=env, stdout=stream, stderr=stream,
                                        start_new_session=True)
                try:
                    return exchange(buf, proc, rgba, w, h, style, intensity, structure, skin, cancel, timeout)
                except (RuntimeError, TimeoutError):
                    for name in (log, Path(tmp)/"nr.log"):
                        if name.is_file():
                            with name.open("rb") as src:
                                src.seek(max(0, name.stat().st_size-1800))
                                print("[DLSS5 NR]", src.read().decode(errors="replace"))
                    raise
                finally:
                    if struct.unpack_from("<II", buf) == (MAGIC, VERSION):
                        struct.pack_into("<I", buf, 28, 1)
                    try:
                        proc.wait(timeout=6)
                    except subprocess.TimeoutExpired:
                        try:
                            os.killpg(proc.pid, signal.SIGTERM)
                        except ProcessLookupError:
                            pass
                        try:
                            proc.wait(timeout=3)
                        except subprocess.TimeoutExpired:
                            proc.kill()
                            proc.wait()
