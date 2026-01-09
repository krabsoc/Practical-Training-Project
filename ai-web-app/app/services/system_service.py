import ctypes
import time


try:
    _kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
except Exception:  # noqa: BLE001
    _kernel32 = None


class _FILETIME(ctypes.Structure):
    _fields_ = [("dwLowDateTime", ctypes.c_uint32), ("dwHighDateTime", ctypes.c_uint32)]


class _MEMORYSTATUSEX(ctypes.Structure):
    _fields_ = [
        ("dwLength", ctypes.c_uint32),
        ("dwMemoryLoad", ctypes.c_uint32),
        ("ullTotalPhys", ctypes.c_uint64),
        ("ullAvailPhys", ctypes.c_uint64),
        ("ullTotalPageFile", ctypes.c_uint64),
        ("ullAvailPageFile", ctypes.c_uint64),
        ("ullTotalVirtual", ctypes.c_uint64),
        ("ullAvailVirtual", ctypes.c_uint64),
        ("ullAvailExtendedVirtual", ctypes.c_uint64),
    ]


_last_cpu = {"idle": None, "kernel": None, "user": None}


def _filetime_to_int(ft):
    return (ft.dwHighDateTime << 32) | ft.dwLowDateTime


def _get_cpu_percent():
    if _kernel32 is None:
        return 0
    idle = _FILETIME()
    kernel = _FILETIME()
    user = _FILETIME()
    ok = _kernel32.GetSystemTimes(
        ctypes.byref(idle), ctypes.byref(kernel), ctypes.byref(user)
    )
    if not ok:
        return 0
    idle_val = _filetime_to_int(idle)
    kernel_val = _filetime_to_int(kernel)
    user_val = _filetime_to_int(user)
    last_idle = _last_cpu["idle"]
    last_kernel = _last_cpu["kernel"]
    last_user = _last_cpu["user"]
    _last_cpu["idle"] = idle_val
    _last_cpu["kernel"] = kernel_val
    _last_cpu["user"] = user_val
    if last_idle is None:
        return 0
    idle_delta = idle_val - last_idle
    total_delta = (kernel_val - last_kernel) + (user_val - last_user)
    if total_delta <= 0:
        return 0
    busy = max(total_delta - idle_delta, 0)
    return int(round((busy / total_delta) * 100))


def _get_memory_percent():
    if _kernel32 is None:
        return 0
    mem = _MEMORYSTATUSEX()
    mem.dwLength = ctypes.sizeof(_MEMORYSTATUSEX)
    ok = _kernel32.GlobalMemoryStatusEx(ctypes.byref(mem))
    if not ok or not mem.ullTotalPhys:
        return 0
    used = mem.ullTotalPhys - mem.ullAvailPhys
    return int(round((used / mem.ullTotalPhys) * 100))


def _get_uptime_hours():
    if _kernel32 is None:
        return 0
    ms = _kernel32.GetTickCount64()
    return int(ms // 1000 // 3600)


def get_system_stats():
    return {
        "cpu_percent": _get_cpu_percent(),
        "memory_percent": _get_memory_percent(),
        "uptime_hours": _get_uptime_hours(),
        "now": time.strftime("%H:%M:%S"),
    }
