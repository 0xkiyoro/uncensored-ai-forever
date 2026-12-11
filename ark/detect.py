"""Read the machine: graphics memory, normal memory, free disk. Nothing is sent anywhere."""
import ctypes
import os
import platform
import shutil
import subprocess


def os_key():
    return {"Windows": "windows", "Darwin": "macos"}.get(platform.system(), "linux")


def parse_nvidia(text):
    """nvidia-smi 'name, MiB' lines into [(name, bytes)]. Bad lines are skipped."""
    out = []
    for line in text.strip().splitlines():
        name, _, mib = line.rpartition(",")
        try:
            out.append((name.strip(), int(float(mib.strip())) * 1024 * 1024))
        except ValueError:
            continue
    return out


def nvidia_gpus():
    exe = shutil.which("nvidia-smi")
    if not exe:
        return []
    try:
        r = subprocess.run([exe, "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"],
                           capture_output=True, text=True, timeout=15)
    except (OSError, subprocess.SubprocessError):
        return []
    return parse_nvidia(r.stdout) if r.returncode == 0 else []


def ram_bytes():
    system = platform.system()
    try:
        if system == "Windows":
            class MEM(ctypes.Structure):
                _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                            ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                            ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                            ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                            ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
            m = MEM()
            m.dwLength = ctypes.sizeof(MEM)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
            return int(m.ullTotalPhys)
        if system == "Darwin":
            r = subprocess.run(["sysctl", "-n", "hw.memsize"], capture_output=True, text=True, timeout=10)
            return int(r.stdout.strip())
        with open("/proc/meminfo", encoding="utf-8") as f:
            for line in f:
                if line.startswith("MemTotal:"):
                    return int(line.split()[1]) * 1024
    except (OSError, ValueError, subprocess.SubprocessError, AttributeError):
        pass
    return 0


def free_disk(path):
    """Free bytes on the drive that holds path. Walks up to the first folder that exists."""
    p = os.path.abspath(os.path.expanduser(path))
    while not os.path.exists(p):
        parent = os.path.dirname(p)
        if parent == p:
            break
        p = parent
    try:
        return shutil.disk_usage(p).free
    except OSError:
        return 0


def machine():
    """One dict describing this computer. model_memory is what a chat model may use, in bytes."""
    gpus = nvidia_gpus()
    ram = ram_bytes()
    apple = platform.system() == "Darwin" and platform.machine() == "arm64"
    if gpus:
        name, vram = max(gpus, key=lambda g: g[1])
        return {"os": os_key(), "gpu": name, "vram": vram, "ram": ram, "where": "graphics card", "model_memory": vram}
    if apple:
        return {"os": os_key(), "gpu": "Apple silicon", "vram": 0, "ram": ram, "where": "unified memory",
                "model_memory": int(ram * 0.65)}
    return {"os": os_key(), "gpu": None, "vram": 0, "ram": ram, "where": "processor", "model_memory": int(ram * 0.5)}
